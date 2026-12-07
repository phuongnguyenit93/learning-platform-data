# Thanos, Mimir, or Compatible Systems in Long-Term Storage Architectures

## 1. Why Doesn't a Single Prometheus Solve Long-Term Storage Alone?

Throughout the **OBSERVABILITY_METRICS_PROMETHEUS** module, learners have progressed from scraping, service discovery, relabeling, metric and label design, PromQL, and recording/alerting rules to TSDB, Grafana, and performance/cardinality tuning. All of that can still run well on **a single Prometheus server** when volume and availability requirements are modest. However, organizations spanning multiple regions or thousands of services often set additional goals:

- Retain metrics for **90 days, 1 year, or longer** without keeping every block on one Prometheus disk.
- Query data from **multiple Prometheus instances** through a single Prometheus-compatible Query API.
- Survive loss of a Prometheus/host/zone without dashboards and critical alerts disappearing completely.
- Decouple **ingestion throughput, query concurrency, retention, compaction, and object-store bandwidth** into independently scalable domains.
- Support multiple teams/tenants with explicit quotas and data isolation.
- Lower historical query cost via caching, compaction, and occasionally downsampling; object storage has a different cost model than local disk.
- Preserve Counter, histogram, staleness, label identity, recording/alerting rule, and PromQL semantics in a distributed environment.

**Thanos, Grafana Mimir, or a Prometheus-compatible backend** are ways to solve this problem. They **are not interchangeable clones** and do not automatically provide HA merely by running one container next to Prometheus. Each system has its own data path, query path, object-storage contract, dedup/replication mechanism, and operational boundaries.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why **local Prometheus TSDB + retention** differs from a **distributed long-term metrics backend**.
2. Distinguish **Thanos Sidecar/Receive/Store Gateway/Querier/Query Frontend/Compactor/Ruler**.
3. Understand **Mimir distributor, ingester, store-gateway, compactor, query-frontend, querier, ruler, tenant**, and both Mimir 3.x architectures.
4. Recognize **VictoriaMetrics** and other systems supporting Prometheus remote-write/Query APIs without **assuming they share identical storage formats**.
5. Design remote-write **WAL → queue → receiver** and Thanos **Prometheus blocks → Sidecar → object store → Store Gateway** pipelines.
6. Distinguish **ingest replication**, **HA scraping/dedup**, **query availability**, **object-store durability**, and **disaster recovery**.
7. Choose `cluster`, `replica`, and `tenant` labels plus query rules to prevent collisions or double counting.
8. Evaluate retention, downsampling, histograms, cardinality, capacity/cost, and access control.
9. Run a lab with **Prometheus + Thanos Sidecar + Thanos Querier + MinIO + Store Gateway**, verifying recent queries and conditions for historical block shipping.
10. Build an ingest/query/compaction incident runbook, migration checklist, and practice exercises with answers.

## 2. Three Distinct Data Paths: Never Use Interchangeably

```mermaid
flowchart LR
  X["Exporters /metrics"] --> S["Prometheus scrape"]
  S --> L["Local TSDB: head + WAL + blocks"]
  L --> W["remote_write WAL queue"]
  W --> R["Remote-write receiver / backend"]
  L --> SC["Thanos Sidecar"]
  SC -->|"Upload completed TSDB blocks"| O[("Object storage")]
  O --> SG["Thanos Store Gateway"]
  SC --> Q["Thanos Query / StoreAPI"]
  SG --> Q
  Q --> G["Grafana / PromQL API"]
  R --> B["Backend-native Query API"]
  B --> G
```

The diagram depicts **two distinct long-term ingest models**:

1. **Remote-write path:** Prometheus reads its WAL and ships ingested samples through an asynchronous queue to a receiver implementing the protocol.
2. **Thanos Sidecar block shipping:** Prometheus builds TSDB blocks; Sidecar uploads **completed/uncompacted blocks** to an object store; Store Gateway reads historical blocks and Querier coordinates queries.

A system may use one or combine them carefully. **Never assume Sidecar uploads each sample immediately upon scrape**, nor assume `remote_write` uploads full TSDB index/chunk blocks. The two paths differ in latency, recovery, and retention.

### A Third Dimension: Read/Query

- **Prometheus Query API**: `/api/v1/query` and `/api/v1/query_range` return PromQL results.
- **Thanos Querier**: aggregates StoreAPI data from Sidecar/Store Gateway/Receive and executes PromQL, exposing a compatible API.
- **Mimir query-frontend/querier**: accepts PromQL requests and fetches recent/historical data from authoritative components.
- **Remote read**: lets Prometheus queries fetch raw samples/chunks from a remote endpoint; not a remote-write receiver.

A backend may support remote write while **lacking** Prometheus remote-read protocol support, or support Query APIs with version-specific profiles. Verify each interface individually rather than judging merely from `/api/v1/...` URLs.

## 3. HA and Scalability Are Four Problems, Not One Checkbox

| Goal | Question to Answer | Components Involved |
| --- | --- | --- |
| **HA scraping** | If one scraper dies, are targets still scraped? | Prometheus replicas, scraper sharding/HA |
| **HA ingestion** | If one receiver/zone fails, are accepted samples durable? | Replication, Kafka/ingester quorum, durable WAL |
| **HA querying** | If one query/store node fails, can dashboards still query? | Querier/frontend replicas, StoreAPI redundancy |
| **Long-term durability** | Once data ages off local disk, does it persist in object storage? | Object-store replication, retention, compactor, backups |
| **Horizontal ingest scale** | How are millions of samples/second ingested? | Distributors, sharding, Receive hashrings, vminsert |
| **Horizontal query scale** | How do long-range PromQL and many concurrent users scale? | Query frontend/scheduler/cache, store-gateway sharding |
| **Operational recovery** | During prolonged outages, what data can be recovered? | WAL buffers, replay, object-store consistency, runbooks |

For example, adding two **Prometheus replicas** improves HA scraping, yet if both push identical samples to a backend **lacking dedup**, throughput charts double-count. Conversely, a **replicated object store** protects historical durability yet cannot save **recent-data** dashboards if query or ingest paths go down.

### Failure Domains to Separate

- **Exporter/target**: application stops exposing metrics.
- **Scraper**: Prometheus cannot reach/scrape exporter.
- **WAL/queue**: sample ingested locally yet hasn't reached receiver.
- **Receiver/ingester/Kafka**: remote writes rejected or stalled.
- **Object store/block shipper**: historical blocks not yet uploaded or discovered by gateway.
- **Compactor**: old blocks not compacted/downsampled/retired on schedule.
- **Query frontend/querier/store gateway**: queries slow, erroring, or partial.
- **Ruler/Alertmanager**: queries have data yet alerts/rules stop evaluating/routing.

Proper diagnosis pinpoints **which path failed** before tweaking timeouts, shards, or retention.

## 4. Thanos Overview Architecture: Scaling Prometheus via Decoupled Components

```mermaid
flowchart TB
  subgraph C1["Cluster North"]
    P1["Prometheus A/B"] --> SC1["Thanos Sidecar(s)"]
  end
  subgraph C2["Cluster South"]
    P2["Prometheus A/B"] --> SC2["Thanos Sidecar(s)"]
  end
  SC1 -->|"Blocks"| S3[("S3 / GCS / Azure / compatible object store")]
  SC2 -->|"Blocks"| S3
  S3 --> ST["Store Gateway(s)"]
  S3 --> CO["Compactor: compact / downsample / retention"]
  SC1 --> TQ["Thanos Query"]
  SC2 --> TQ
  ST --> TQ
  TQ --> QF["Query Frontend"]
  QF --> GA["Grafana / PromQL clients"]
  TQ --> RU["Thanos Ruler (optional)"]
  RU --> AM["Alertmanager"]
```

### Core Components and Contracts

| Component | Role | Notes |
| --- | --- | --- |
| **Prometheus** | Scrape, local TSDB, optional local rules | Still needs persistent disk to avoid losing recent head data |
| **Sidecar** | Bridges StoreAPI to recent Prometheus data; optionally uploads blocks | Shares lifecycle with Prometheus; carries external labels |
| **Receive** | Accepts Prometheus remote write, stores TSDB, can upload blocks | No Sidecar needed for series ingested through Receive |
| **Store Gateway** | Serves historical blocks from object store via StoreAPI | Caches/index headers accelerate queries |
| **Compactor** | Compacts/downsamples/enforces retention on the bucket | Must run with proper bucket/compaction group ownership |
| **Querier / Query** | PromQL engine fanning out to StoreAPI; deduplicates by replica labels | Does not alter ingest sources |
| **Query Frontend** | Splits/caches/schedules requests per configuration | Speeds up queries; does not hold TSDB |
| **Ruler** | Evaluates recording/alerting rules over Thanos data | Must design dependencies/freshness/Alertmanager |

Each component has its own versions, HTTP/gRPC ports, and CLI flags; never assume they share `prometheus.yml`. Consult Thanos component/CLI docs matching the exact container image version when deploying.

## 5. Thanos Sidecar: Bridging Recent Data and Historical Blocks

Sidecar performs **two independently deployable jobs**:

1. **StoreAPI for recent data**: Querier calls Sidecar to read samples from the Prometheus source, including data still in local head/chunks, without waiting for block uploads.
2. **Block uploader**: when configured with object storage, Sidecar uploads **completed, uncompacted Prometheus TSDB blocks** as they are produced. A standard block creation interval is roughly **2 hours**, not per-scrape uploads.

### Difference Between the Two Time Horizons

```text
12:00 sample scraped successfully
12:00+ Thanos query sees recent sample via Sidecar StoreAPI
~14:00 block becomes eligible for creation/upload per TSDB lifecycle
After upload Store Gateway discovers block and serves historical queries
```

Timestamps are illustrative; actual flush/ship timing depends on Prometheus version, block duration, volume, lifecycle, object storage, and Store Gateway sync. There is no guarantee a block uploads strictly on the round 2-hour clock mark.

### Why Does Prometheus Still Need a Persistent Local Disk?

Sidecar **does not** replace Prometheus WAL durability. If the source Pod/VM loses an ephemeral disk before data is cut into a block and uploaded, **recent head/WAL** is lost. In production, plan PVC/replica/AZ layout and enough local retention for shipper recovery—**never** run Prometheus stateless simply because "S3 is configured."

### When Sidecar Uploads Blocks

Thanos documentation recommends setting:

```text
--storage.tsdb.min-block-duration=2h
--storage.tsdb.max-block-duration=2h
```

on Prometheus to prevent local compaction of already-uploaded blocks from conflicting with Thanos Compactor. This setting is **specifically for sidecar block shipping** and is unnecessary on servers using Sidecar solely for StoreAPI. For newer flags and TSDB formats, always verify compatibility matrices for your exact Thanos/Prometheus releases.

### Local Retention and Bucket Retention Differ

Prometheus local retention (e.g., `24h`) governs how long raw samples stay on the node. Thanos object-store retention belongs to **Compactor/retention policies**, not automatically matching local disk. If Sidecar fails to upload for too long and local retention deletes blocks, historical data in the bucket develops unrecoverable gaps.

## 6. Thanos Receive: The Remote-Write Path Instead of Block Shipping

Thanos Receive accepts samples from Prometheus/Agent instances via the **Prometheus Remote Write protocol**:

```mermaid
flowchart LR
  S["Prometheus / Agent"] -->|"remote_write WAL queues"| RI["Thanos Receive ingress"]
  RI --> R["Receive TSDB + WAL"]
  R -->|"Completed blocks"| O[("Object storage")]
  RI -->|"Replication / routing if configured"| RR["Receive peers"]
  R --> Q["Thanos Query StoreAPI"]
  O --> G["Store Gateway"]
  G --> Q
```

### When Is Receive Worth Considering?

- Scraping collectors run near targets and **remote-write** to a central hub.
- Running a Sidecar next to every Prometheus instance is undesirable/impractical.
- Consolidating many Prometheus Agents/servers into one centralized ingest plane.
- Designing **hashring, replication, tenant ownership, and failure recovery** inside Receive.

**Never treat a single Receive container as HA storage.** It can store data yet remains a single point of failure lacking replication/retention/compactor, risking data loss on WAL/disk/receiver failure. Receive replication, sharding, 2-phase write behavior, and quotas must match your Thanos version.

### Can Thanos Sidecar and Receive Share the Same Metrics?

If both Sidecar block-shipping and remote-writing to Receive carry **the exact same logical series**, queries can see two overlapping storage paths. Query dedup is not guaranteed to reconcile them cleanly in every scenario. Pick **one authoritative ingest path per metric stream** or establish a verified dedup/label contract.

## 7. Thanos Store Gateway, Compactor, and Query Frontend

### Store Gateway

Store Gateway reads metadata/indexes/chunks from object storage and serves them over **Thanos StoreAPI**. It is not a simple Prometheus remote-read endpoint and does not "download old data back onto local Prometheus." It uses index-header caching and tuning options to reduce object-store API calls.

### Compactor

Compactor manages the object store:

- Compacts eligible blocks sharing compaction groups/label identities.
- Optionally builds **downsampled blocks** for fast long-range queries per retention/resolution policy.
- Enforces retention policies across supported block resolutions.
- Cleans up blocks and deletion markers across their lifecycle.

**Never run two compactors concurrently against the same compaction group/bucket without supported coordination.** In basic topologies, run **one Compactor owner** per bucket. Object-store deletion/retention destroys historical data permanently, requiring backups/recovery and change reviews.

### Thanos Query and Query Frontend

Thanos Query is a PromQL engine that **fans out across StoreAPI endpoints** (Sidecar, Store Gateway, Receive, Ruler, etc.) and applies replica-label dedup per configuration. Query Frontend sits in front to cache/split requests, giving users and Grafana **a single Prometheus-compatible HTTP API**.

**Partial response** is a key operational choice: if a store fails, returning partial results keeps dashboards showing data yet masks missing clusters; aborting throws an explicit error rather than silently returning incomplete numbers. Pick different policies for exploratory dashboards vs. alerts/SLO reporting, paired with data-completeness monitoring.

## 8. Grafana Mimir: A Distributed Metrics Backend, Not Renamed Thanos

Grafana Mimir is a multi-tenant metrics system offering **Prometheus-compatible ingestion and query interfaces**. Mimir typically receives data from Prometheus/Agent/Grafana Alloy via **remote write**, distributing samples across a horizontally scalable component architecture.

```mermaid
flowchart LR
  P["Prometheus / Agent / Alloy"] -->|"remote_write"| D["Mimir Distributor(s)"]
  D --> K{"Mimir architecture"}
  K -->|"Ingest storage"| KA["Kafka / Kafka-compatible log"]
  K -->|"Classic"| I["Stateful ingester ring"]
  KA --> IC["Read-path ingesters"]
  I --> O[("Object store: TSDB blocks")]
  IC --> O
  O --> SG["Store Gateway"]
  I --> Q["Querier"]
  IC --> Q
  SG --> Q
  Q --> F["Query Frontend / Scheduler"]
  F --> G["Grafana / PromQL"]
```

The diagram shows **two distinct architectural modes**; a single deployment does not run both write paths as one pipeline. Component behavior/versions follow whichever architecture is chosen.

### Two Mimir Architectures Since 3.0

| Aspect | **Ingest storage architecture** (preferred from Mimir 3.0) | **Classic architecture** |
| --- | --- | --- |
| Write path | Distributor → Kafka log | Distributor → ingesters via ring/quorum |
| Write ACK point | When Kafka commits per durability config | When ingester replica quorum is reached |
| Ingester role | Consumes Kafka, serves recent queries, builds blocks | Accepts direct writes, stores WAL/head, serves queries |
| Read/write decoupling | Stronger via Kafka bridge | Query load can impact ingester write path |
| Recovery after ingester downtime | Catches up from Kafka while offsets/log remain | Relies on local WAL/replication and missed-data limits |
| Operational prerequisites | Kafka-compatible infrastructure and topology | Stateful ingester replication/rings |

**Historical note:** Mimir 2.x docs/articles generally presented *classic distributor → ingester quorum* as the sole architecture. In Mimir 3.x, Kafka-based ingest storage is **preferred/stable**, while classic carries support/deprecation lifecycles to track. Never base a new Mimir cluster's durability/ACK policies on an outdated diagram. See https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/ .

## 9. Mimir Write Path: Distributors, Kafka/Ingesters, and Tenant Limits

### Distributor as the Ingestion Entry Point

Mimir Distributor accepts remote-write requests, validates series/labels/timestamps per version rules, **enforces per-tenant limits**, and routes samples according to the architecture's sharding/replication scheme. It typically runs multiple replicas behind an **HTTP load balancer or gateway** distributing requests evenly.

Sample Prometheus `remote_write` snippet:

```yaml
remote_write:
  - name: mimir-central
    url: https://metrics.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /run/secrets/metrics-write-token
```

This is an **illustrative endpoint behind a gateway**, not a universal URL for every Mimir deployment. Some setups use `/api/v1/push`, yet gateway/ingress prefixes and auth differ; use the endpoint supplied by your platform. `example.invalid` is intentionally non-routable, so never use `curl` results against it for diagnostics.

### In Classic Architecture

```text
Prometheus remote_write
  → Mimir Distributor
  → sharded by series hash / ingester ring
  → replication factor (commonly 3 in reference configs)
  → ingest quorum ACK
  → in-memory TSDB + WAL + blocks on ingesters
  → blocks uploaded to object store
```

With RF=3, common quorum requires **2/3 ingesters** to succeed for a write ACK. **Never** assume every cluster uses RF=3 or that every ACK implies object-store durability: semantics depend on configuration, write-path mode, and failure domains.

### In Ingest Storage Architecture (Mimir 3.x)

```text
Prometheus remote_write
  → Distributor
  → Kafka partition(s)
  → ACK upon Kafka commit per persistence/replication config
  → ingester(s) consume Kafka
  → recent data served to queries
  → TSDB blocks → object store
```

The write path **terminates at Kafka**. Outages in read-path ingesters do not necessarily stop write throughput while Kafka/distributors remain up, yet recent queries can lag until ingesters catch up. Strict read-after-write consistency is not automatic: evaluate freshness and consistency policies per version/Query API.

### Backpressure Never Vanishes

When the remote backend stops accepting writes:

- Prometheus senders maintain **WAL-reading `remote_write` queues**, increasing pending/retried/failed samples per semantics.
- The gateway may return **429**, **5xx**, timeouts, or other errors.
- Mimir enforces **per-tenant limits** such as ingestion rate, active series, label counts, query cost, and retention.
- If an outage outlasts the sender's WAL before samples drain, unsent remote data can be **permanently lost**, even though the sender scraped it cleanly.

Raising `max_shards` endlessly on Prometheus **cannot solve** tenant quotas or Kafka/object-store capacity limits; it can worsen backend overload.

## 10. Mimir Read Path: Recent Data, Object-Store History, and Query Frontend

Evaluating a query:

```promql
sum by (cluster, service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

may need to fetch:

- **Recent samples** from ingesters serving queries.
- **Older samples** from object-storage blocks via Store Gateways.
- Metadata/indexes matching selectors, timeouts, and tenant scope.

Query Frontend receives PromQL requests and can **split range queries, cache results, and manage queues/limits**. Querier runs PromQL over series pulled from stores. Query Scheduler is an optional component distributing queries and managing queues per topology.

### When Writes Succeed Yet Queries Don't See Data Yet

With Kafka-based ingest storage, a remote-write ACK can arrive **before** an ingester consumes the message and makes samples queryable. Normally latency is short, yet during Kafka/ingester lag, recent Grafana queries lag behind live data.

Mimir supports **strong read consistency** in certain modes/versions via a header such as:

```text
X-Read-Consistency: strong
```

when queries must observe writes committed prior to the request; this can **increase query latency** and risk timeouts if ingesters cannot catch up. Never inject this header blindly across every dashboard or assume identical behavior between classic and ingest-storage modes across all gateways.

### Query Fan-Out and Caching Cannot Fix Bad Data

Frontend caching accelerates queries, yet cannot repair:

- Colliding `cluster/replica/tenant` label identities.
- Two HA scrapers double-counting data.
- Counter resets aggregated out of order.
- Remote-write samples dropped before reaching the receiver.
- Data deleted by retention or missing series due to quotas.

Data pipeline quality remains an end-to-end responsibility.

## 11. Mimir Multi-Tenancy: Security and Operational Boundary

Mimir organizes data by **tenant**. In multi-tenant deployments, requests typically carry a tenant ID via:

```text
X-Scope-OrgID: team-observability
```

Gateways/auth proxies must **authenticate users and map authorized tenants**, never trusting a self-asserted client header in shared deployments. Mimir out of the box does not replace an identity provider or full proxy authorization.

### Two Settings Never to Equate

**On a Prometheus sender**, you might use:

```yaml
remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/push
    headers:
      X-Scope-OrgID: team-observability
```

This is solely a **technical header example for a trusted internal lab**; in multi-tenant production, never let users choose arbitrary tenant IDs without an authorization layer. Mimir servers offer modes/flags to toggle multitenancy in trusted environments; exact configs depend on version.

### A Tenant Is Not a Prometheus Label

`tenant="team-a"` inside series labels **is not** equivalent to backend header/identity access control. If two teams share write access to one tenant, label collisions and shared quotas occur; if tenants are split while metric names overlap, query clients must target the proper tenant scope. Data isolation **is a security and operations design**, not merely adding a PromQL label dimension.

### Per-Tenant Cost Controls

- Ingestion samples/s and burst limits.
- Active series/cardinality limits.
- Series label count/length, exemplar/native histogram policies.
- Query lookback/time range, max series/chunks fetched.
- Concurrent queries/queues.
- Retention windows and object-storage usage.
- Ruler/Alertmanager resources, if enabled.

Limit names/thresholds vary across versions and deployment modes; only share uniform defaults across tenants when telemetry proves it safe.

## 12. Mimir Components: Distinct Responsibilities, Not Interchangeable Services

| Component | Data Path Role | Operational Concerns |
| --- | --- | --- |
| **Distributor** | Write ingress, validation, per-tenant limits, sharding | HTTP load balancing, rate limits, rejections |
| **Kafka / ingest storage** | Durable write bridge in preferred architecture | Broker/partition capacity, lag, retention/replication |
| **Ingester** | Recent query data, WAL/blocks, uploads | Memory, active series, WAL, consume lag, replication |
| **Store-gateway** | Historical block queries | Index caches, bucket listings, sharding, I/O |
| **Compactor** | Block compaction, retention/deletion | Scratch disk, delete delays, tenant compaction |
| **Querier** | Fetches raw series and executes PromQL | Memory/chunk scans, timeouts, cardinality |
| **Query-frontend** | Splits/caches/queues queries | Cache correctness, fairness, fan-out |
| **Query-scheduler** | Optional scheduling/fairness | Scheduler capacity, worker connectivity |
| **Ruler** | Backend recording/alert rules | Rule dependencies, evaluation lag, missed iterations |
| **Alertmanager** | Alert grouping/routing/silencing | Routing secrets, tenant isolation, HA notifications |
| **Gateway / auth proxy** | HTTP ingress, auth, tenant mapping | TLS, rate limits, audit logs |

A single Mimir binary can run **monolithically** for learning/testing, or as **microservices/distributed** for production. A single monolithic container does not automatically become HA; even if it accepts Remote Write and answers PromQL, a process/host outage takes down both read and write paths.

## 13. VictoriaMetrics and Other "Compatible" Backends

VictoriaMetrics provides Prometheus remote-storage integration and Prometheus-compatible query APIs, yet **does not implement Thanos Sidecar block format/StoreAPI as a Thanos clone**. It offers **single-node** and **cluster** architectures featuring `vminsert`, `vmstorage`, and `vmselect`, alongside ecosystem tools `vmagent` and `vmalert`.

Example remote-write snippet for **single-node** VictoriaMetrics:

```yaml
remote_write:
  - name: vm-single
    url: http://victoriametrics:8428/api/v1/write
```

This is the single-node path per VictoriaMetrics docs; **cluster ingest endpoints differ** (depending on `vminsert` tenant/path). Never swap the host to `vminsert` while keeping the same path expecting it to work.

### Compatibility Must Be Verified Aspect by Aspect

| Contract | Questions to Verify |
| --- | --- |
| **Remote write** | V1/v2 protobuf, native histograms, exemplars, metadata, time ordering? |
| **Query API** | PromQL/MetricsQL semantics and functions, `query_range`/series/labels APIs? |
| **Authentication/tenant** | Headers, tokens, gateways, tenant paths? |
| **Retention** | Configured by time/size, per tenant or per cluster? |
| **High availability** | Actual replication/dedup/failover semantics? |
| **Storage format** | Reads Thanos object-storage blocks or uses a separate native format? |
| **Operational scale** | CPU/RAM/disk, partitioning, backups, upgrades? |

**"Prometheus-compatible" does not mean byte-for-byte identical block formats, remote-read APIs, or every PromQL edge case.** When using native histograms, UTF-8 metric names, OOO samples, or new features, test end-to-end against your exact versions.

## 14. Decision Matrix: Thanos, Mimir, and VictoriaMetrics

| Requirement / Trait | Thanos | Mimir | VictoriaMetrics |
| --- | --- | --- | --- |
| Keep existing Prometheus servers and scale queries | **Strong** via Sidecar + Query | Can ingest via remote write | Via remote write / query API |
| Block shipping from local Prometheus TSDB | Supported via Sidecar | Not Mimir's default architectural path | Not native path |
| Centralized remote-write ingress | Thanos Receive | Mimir Distributor | VictoriaMetrics / `vminsert` |
| Long-term object-storage blocks | Core component | Core component | Do not assume Thanos/Mimir-like format/semantics |
| Horizontal scale | Query/store/receive topology per design | Microservices separating ingest/query | Cluster `vminsert`/`vmstorage`/`vmselect` |
| Multi-tenancy | Possible via Receive/Store/compaction/labels/gateway, requires design | Explicit integrated tenant model | Depends on single-node/cluster/tenant path |
| HA query dedup | Thanos Query deduplicates replica labels | HA tracker on Distributor and topology | Own mechanism; consult docs |
| Downsampling | Supported by Thanos Compactor | Do not assume identical to Thanos; separate cache/query features | Engine-specific |
| Ruler/alerts | Thanos Rule | Mimir Ruler, optional Alertmanager | `vmalert` / vm ecosystem |
| Complexity | Many small components, needs bucket/label discipline | Many services, Kafka/tenants/caches/HA at large scale | Varies by single-node vs. cluster |

**This is an architectural orientation table, not a performance or total-cost ranking.** Versions and workloads can flip trade-offs; benchmark with real sample ingestion, series churn, query concurrency, SLO latencies, and failure injection.

## 15. Choosing an Architecture Based on Concrete Requirements

### Option A — "Already Run Prometheus Servers, Need Long History and Global Queries"

Thanos Sidecar + object storage + Store Gateway + Querier is often a natural starting point because it minimally disrupts existing scrape pipelines. Pay close attention to block shipping and HA replica labels.

### Option B — "Many Agents Remote-Writing to a Central Hub"

Thanos Receive, Mimir, or a remote-write-compatible backend fits well. Design tenant isolation, receiver scaling/replication, WAL retry limits, object-store durability, and query frontends.

### Option C — "Multi-Tenant Metrics as a Platform"

Mimir or a multi-tenant-designed backend often fits better when needing per-tenant quotas, query fairness, distributed rule evaluation, and access governance. Mimir 3.x ingest storage requires treating Kafka **as a production-critical component**.

### Option D — "Small Application, 30 Days of Data"

A single Prometheus server with proper disk/retention can be simpler and more reliable than a multi-component distributed stack. **Do not add complexity just to adopt a product with "HA" in its name.**

### Option E — "Historical SLOs and Alerts Must Stay Accurate When Losing a Region"

Pair a suitable backend with **data-completeness semantics, multi-region failover, dedup, rule evaluation, and alerts**. Never pick a product solely from query latency benchmarks when the main requirement is **not masking a lost region**.

## 16. Object Storage Holds Blocks, Yet "Cheap" Does Not Mean Free

Thanos/Mimir generally use object storage for long-term TSDB blocks. Each block stores metadata, index, chunks, plus optional label/time/resolution metadata. **Object stores do not serve PromQL directly**; Store Gateways/Queriers/read services must locate, download, and process series.

### Cost Structure

\[
\text{Total Cost} \approx
\text{Object bytes}
+\text{API requests}
+\text{egress}
+\text{cache/disk}
+\text{query CPU/RAM}
+\text{compaction}
+\text{replication}.
\]

With millions of series, **index and metadata churn** can rival sample bytes in cost. A 1-year query with broad matchers forces Store Gateway workers to scan indexes, fetch chunk ranges, and generate heavy egress.

### Compaction, Downsampling, and Retention

- **Compaction** merges eligible blocks to reduce block/index count and speed up queries.
- **Downsampling** lowers resolution of older data where supported, accelerating long-range queries at the cost of precision/results under small steps.
- **Retention** deletes expired data; it is not just local Prometheus TTL.
- **Independent object-store lifecycle rules** can delete objects before the TSDB backend compacts/queries them, causing data loss. Never apply bucket TTLs blindly outside Compactor without understanding interactions.

### Do Not Confuse Downsampling with "Original Raw Data Intact"

If raw resolution retention is shorter than downsampled retention, a narrow-window `p99` query on year-old data will lack fine resolution compared to recent data. Evaluate **resolutions, steps, lookbacks, and downsampling policies** for every SLO and compliance report.

## 17. `cluster`, `replica`, and External-Label Contracts

A `checkout` service across two clusters may expose:

```text
http_requests_total{job="checkout",instance="10.0.0.5:8080",code="200"}
```

Shipping both to a central backend with identical metric names/labels lets the receiver collide/out-of-order them into one series or mis-sum totals. Prometheus `global.external_labels` typically add dimensions identifying **the metric stream's source** on outbound integrations:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-north
    replica: prometheus-a
```

### Local Queries Differ from Global Queries

On local Prometheus, raw scraped series **do not automatically carry external labels** merely because `external_labels` is configured. Once data is remote-written or Thanos Sidecar adds block metadata, those labels distinguish sources. If a metric already carries an instrumentation `cluster` label, an external label of the same name **is not guaranteed to override it**. Verify final labelsets on Querier/backend.

### Distinguishing Cluster from Replica

| Label | Intended Meaning | Dropped During Dedup? |
| --- | --- | --- |
| `cluster` | Distinct logical cluster/site | **No**, unless genuinely one logical source |
| `environment` | Production/staging/dev | Never merge two environments |
| `replica` | Scraper copy for the same logical targets | Can be Thanos Query dedup label under standard topology |
| `job`/`instance` | Target identity | Never drop arbitrarily |
| `service`/`namespace` | Business/workload dimensions | Query-dependent, not dedup identity |
| `tenant` | Customer/access scope | Never replaces backend auth/tenant headers |

### HA Replicas in Thanos Query

Suppose North runs two Prometheus replicas scraping the same target set:

```yaml
# Prometheus A
global:
  external_labels:
    cluster: prod-north
    replica: a
```

```yaml
# Prometheus B
global:
  external_labels:
    cluster: prod-north
    replica: b
```

Thanos Query can be configured with **`--query.replica-label=replica`** to deduplicate logical streams emitted by equivalent sources. This is not byte-by-byte overwriting ignoring timestamps; implementations apply version-specific heuristics/semantics to select samples during failover. Never use a dedup label to merge **two distinct clusters** or sources recording different numbers.

### Mimir HA Tracker

Mimir Distributor includes an **HA tracker** capable of deduplicating writes from Prometheus HA pairs per configured labels, whereas Thanos typically performs **query-time dedup** in Querier. These intervene at different points:

- **Ingest dedup**: bounds replica samples stored as the receiver processes writes.
- **Query dedup**: backend may retain separate replicas and merge on read.

Do not assume identical storage costs or failure modes. Test your exact topology, especially failover and single-replica loss.

## 18. Partial Responses, Data Completeness, and Alerting

Suppose North receives 10 req/s and South receives 6 req/s:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

When South's Store Gateway fails, a Query layer permitting **partial responses** may return **10 req/s**, making viewers think system-wide traffic fell from 16 to 10. PromQL syntax isn't broken; inputs are missing.

### Two Common Policies

1. **Partial allowed**: dashboards keep returning surviving data; display API warnings/annotations and store endpoint health.
2. **Partial rejected/abort**: queries fail explicitly instead of reporting incomplete KPIs; safer for SLOs/alerts requiring full inputs.

Neither policy fits every consumer. NOC exploratory dashboards may favor availability; SLO compliance reports typically require warning on missing data or marking results unknown.

### Data Completeness Checklist

- List of **expected clusters/tenants/stores** maintained independently of currently discovered endpoints.
- Query frontend/querier expose metrics and logs for store failures, partial responses, and request timeouts.
- Alerts for missing metrics or pipeline heartbeats are not unconditionally masked with `or vector(0)`.
- HA dedup never accidentally merges two logical sources that should contribute separately.
- Ruler/alert evaluation is monitored separately with data-freshness dependencies.

### Why `up=1` Is Not Enough

`up{job="prometheus"}=1` only shows a scrape target responded; it does not prove TSDB blocks uploaded to S3, Store Gateway discovered them, queries carry full cluster labels, or tenant routing works. Each layer needs **evidence at that specific layer**.

## 19. Sizing Capacity by Sample Rate and Retention

A simple planning model:

- `S` = active series count.
- `I` = scrape interval in seconds.
- `D` = retention days.
- `B` = effective bytes/sample after compression/index overhead, an **empirical assumption** per workload.

Sample count:

\[
N = S\times\frac{86400D}{I}.
\]

Estimated storage:

\[
\mathrm{StorageBytes} \approx N\times B.
\]

Suppose **2,000,000 active series**, **30-second** interval, **90-day** retention, and **2 bytes/sample** *solely for an assumed compression model*:

\[
N=2{,}000{,}000\times(90\times86400/30)
 = 518{,}400{,}000{,}000\ \text{samples}.
\]

\[
N\times2\ \mathrm{B} \approx 1.0368\ \mathrm{TB}.
\]

This covers **estimated sample payloads only**, excluding indexes/labels, WAL, overlapping blocks during compaction, replication, downsampling, caches, multipart uploads, object-store API fees, query scratch/egress, and series growth. **Never treat 2 bytes/sample as a guaranteed Prometheus constant**; benchmark against real data and retention.

### What If Ingestion Comes from Multiple Replica Sources?

With HA replicas and **no ingest dedup**, object-store footprint can scale near the replica multiplier prior to compaction/downsampling, depending on backend. Query dedup **does not mean avoiding storage costs for replica samples**.

### Network and Queue Capacity

From `S=2,000,000` and `I=30s`:

\[
\mathrm{IngestionRate}\approx66{,}667\ \mathrm{samples/s}.
\]

If the receiver goes down for 20 minutes:

\[
66{,}667\times1200\approx80{,}000{,}000\ \text{samples}.
\]

Remote-write queues/WAL recovery do not hold infinite space; operators must measure remote-write backlog age, timeouts/retries, drain throughput, and receiver capacity. For **Sidecar uploads**, evaluate local retention length and block upload eligibility timing.

## 20. Multi-Region Production Architecture: Never Put Everything in One AZ

```mermaid
flowchart TB
  subgraph NA["Region North"]
    N1["Prometheus A"] --> NS1["Sidecar A"]
    N2["Prometheus B"] --> NS2["Sidecar B"]
  end
  subgraph SA["Region South"]
    S1["Prometheus A"] --> SS1["Sidecar A"]
    S2["Prometheus B"] --> SS2["Sidecar B"]
  end
  NS1 --> O[("Object storage - durable lifecycle")]
  NS2 --> O
  SS1 --> O
  SS2 --> O
  O --> SG1["Store Gateway A"]
  O --> SG2["Store Gateway B"]
  NS1 --> Q1["Querier A"]
  NS2 --> Q1
  SS1 --> Q2["Querier B"]
  SS2 --> Q2
  SG1 --> Q1
  SG2 --> Q2
  Q1 --> F["Query Frontend / LB"]
  Q2 --> F
  F --> G["Grafana/Ruler"]
```

This diagram illustrates only separation and redundancy; it **does not automatically supply dedup or highly available object storage**. Configure replica labels, service discovery, query endpoints, StoreAPI TLS/auth, object-store backend replication, compaction ownership, and real deployment topology.

### Resource Allocation by Workload

- **Scrapers** close to targets, with local TSDB/WAL and compatible network paths.
- **Sidecar/Receive** near source/ingest planes; never expose StoreAPI gRPC to the Internet unauthenticated.
- **Object-store buckets** with isolated lifecycle/retention/replication policies and access roles.
- **Store Gateway** with caching and I/O limits to avoid object-store request storms.
- **Querier/Frontend** scaled for concurrent query load, memory/chunk scans, and cache hit ratios.
- **Compactor** with scratch disk/CPU/bucket access, run as singleton/compaction groups per docs.
- **Ruler** evaluating rules on schedule with failure/lag monitoring; Alertmanager routing protected.

### Failure Injection Must Have Boundaries

Test stopping one Query replica, one Sidecar, one Store Gateway, or disconnecting object storage **in lab/staging**, observing behavior. Never run shutdowns, query floods, or block deletions in production just to prove HA.

## 21. Backups, Disaster Recovery, and Retention Are Distinct Concepts

**Retention** answers "how long is data kept." **High availability** answers "when one component fails, does the service stay up." **Backup/restore** answers "can data be recovered after human error, corruption, accidental deletion, ransomware, or regional storage loss."

### Object Storage Is Durable, Not Automatically a Backup

A replicated bucket replicates **accidental deletions or broken retention configs too**. If compliance requires point-in-time recovery, add versioning/immutability, cross-region backups, IAM guardrails, or supported snapshot strategies compatible with your object store/backend.

### Block Lifecycles Belong to Compactor

Never manually delete random `ULID` blocks in object storage during query errors without understanding index metadata, overlaps, deletion marks, and compactor expectations. "Delete and re-upload" risks **data loss or query inconsistency**.

### Calculate RPO/RTO per Layer

| Layer | RPO / RTO Question |
| --- | --- |
| Prometheus local WAL/head | If node and disk are lost before block upload, how much recent data is lost? |
| Remote-write sender WAL | Can a long receiver outage outlast the recovery window? |
| Mimir Kafka/classic ingester | Where does write ACK durability sit? What replay/replication exists? |
| Object-store blocks | Are block uploads verified complete? Bucket replication/backups? |
| Query layer | Query availability if one store/Gateway/AZ fails? |
| Ruler/alerts | Under partial query data, do alerts remain accurate/complete? |

An SLA reading "99.9% Prometheus UP" cannot replace RPO/RTO for metric history.

## 22. Metrics System SLOs: Ingest, Freshness, Query, and Completeness

Recommended four distinct target groups:

| SLO Group | Example Indicators | Notes |
| --- | --- | --- |
| **Ingest** | Accepted/rejected writes ratio, samples received | Do not treat all HTTP 2xx as immutable historical durability |
| **Freshness** | Age of latest expected sample on backend | Must handle missing series and clock skew |
| **Query** | p95 latency, error rate, timeouts, partial responses | Distinguish query API UP from complete query results |
| **Historical availability** | Share of expected time ranges/blocks queryable | Inspect object store/Store Gateway/retention |

### A Simple Freshness Test

With a service emitting a steady Gauge:

```promql
time() - timestamp(
  demo_temperature_celsius{cluster="course-lab"}
)
```

This metric measures **the age of the sample picked by the instant selector**, not just network lag. If the source metric disappears, the query returns an empty vector rather than growing infinitely. Use expected inventory or `absent` to catch missing series, and track receiver/ingester/querier lag via dedicated metrics.

### Distinguish Data Plane from Control Plane

A Query Frontend can stay healthy while Store Gateway loses its index cache, slowing historical queries drastically. A Distributor can be healthy while Kafka is down, causing writes to fail. A Compactor broken for hours may not break queries immediately, yet long-term swells block counts/costs and retention backlogs. Tune alert severity and time horizons per component.

## 23. End-to-End Lab: Prometheus + Sidecar + MinIO + Store Gateway + Thanos Query

This lab deliberately picks the **Thanos Sidecar path** instead of deploying a multi-component Mimir production cluster. Reason: learners can clearly observe all three data domains—**local Prometheus**, **object storage**, and **query layer**—without standing up Kafka or tenant gateways. HA/durability/label principles carry over to Mimir, yet **operational commands are not interchangeable**.

```mermaid
flowchart LR
  E["Python demo exporter :8000"] --> P["Prometheus :9090\nTSDB local on prom-data"]
  P --> S["Thanos Sidecar\nStoreAPI :10901"]
  S -->|"Completed blocks"| M[("MinIO bucket thanos")]
  M --> SG["Thanos Store Gateway\nStoreAPI :10901"]
  S --> Q["Thanos Querier\nPromQL :9090"]
  SG --> Q
  Q --> G["curl / Grafana / browser"]
  M --> C["Thanos Compactor\nSingleton in lab"]
```

### What Gets Verified in a Short Lab Session?

1. Prometheus scrapes the exporter and stores `demo_longterm_requests_total` in **local TSDB**.
2. Sidecar connects to Prometheus and advertises **StoreAPI**.
3. Thanos Querier immediately queries **recent samples via Sidecar** even while the bucket holds zero TSDB blocks.
4. MinIO provides a **separate object-store bucket** with S3-compatible config, isolated from Prometheus's TSDB volume.
5. Store Gateway serves blocks from the bucket once blocks are uploaded.
6. Compactor can operate on the bucket with **a single owner** once eligible blocks exist.

### Practical Time Boundaries

**During the first minutes after startup, the bucket will be completely empty.** Prometheus cuts TSDB blocks roughly every **2 hours** (default/min=max=2h in the lab). Sidecar uploads **completed blocks**, not individual samples upon scrape. Therefore:

- **Immediate recent-query tests** PASS via Sidecar right away.
- **Historical-query tests via Store Gateway** can truly be tested only after the bucket contains completed blocks.
- Never claim Store Gateway is serving historical data merely because Thanos Query returns recent samples.
- Never shrink block duration to a few seconds, delete WAL, or force production TSDB compaction just to get blocks "faster."

In a short class session without hours of history, check Store Gateway health/empty bucket and document **how the path works once blocks ship**. To exercise historical behavior, use a **valid pre-generated block dataset** or observe a longer-lived lab deployment rather than mutating Prometheus semantics unsafely.

### Safety Boundaries

This lab has **no** production-grade TLS, authentication, HA, IAM isolation, tenant quotas, bucket versioning, or backups. All published host ports bind to `127.0.0.1`. **Never reuse lab credentials in real environments**, and never expose admin/StoreAPI gRPC endpoints onto the Internet.

## 24. Creating the Lab Directory and File Structure

On Linux/macOS or a POSIX terminal with Docker Compose V2:

```bash
mkdir -p prometheus-thanos-longterm-lab/config
mkdir -p prometheus-thanos-longterm-lab/exporter
cd prometheus-thanos-longterm-lab
```

File structure to create:

```text
prometheus-thanos-longterm-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── bucket.yml
└── exporter/
    └── exporter.py
```

On Windows PowerShell use `New-Item -ItemType Directory` or File Explorer to build the same layout. The `docker compose` commands below do not require Python on the host because the exporter runs inside a container.

### Illustrative Image Versions

| Image | Role | Notes |
| --- | --- | --- |
| `prom/prometheus:v3.5.0` | Local Prometheus TSDB | Pinned tag for demo |
| `quay.io/thanos/thanos:v0.42.4` | Sidecar, Query, Store, Compactor | Thanos release tag published in 2026 |
| `quay.io/minio/minio:RELEASE.2025-09-06T17-38-46Z` | S3-compatible lab object store | Not production managed S3 |
| `minio/mc:latest` | Initial bucket creation only | **Unpinned**; pin a tested digest for reproducibility |
| `python:3.12-alpine` | Demo exporter | Requires no extra libraries |

Do not assume these tags are always secure or match every CPU architecture. Before production, verify registries, release notes, TSDB format compatibility (including XOR/XOR2, histograms), image digests, and security patch policies.

### Ports and Storage

| Service | Host Port | Container Port | Storage |
| --- | --- | --- | --- |
| Thanos Query | `127.0.0.1:9090` | `thanos-query:9090` | Stateless query |
| Prometheus | `127.0.0.1:9091` | `prometheus:9090` | `prom-data` |
| MinIO S3 API | `127.0.0.1:9000` | `minio:9000` | `minio-data` |
| MinIO Console | `127.0.0.1:9001` | `minio:9001` | Shared MinIO volume |
| Sidecar | Not published | `thanos-sidecar:10901` gRPC | Mounts `prom-data` to read blocks and write shipper metadata |
| Store Gateway | Not published | `thanos-store:10901` gRPC | `store-cache` |
| Compactor | Not published | Internal HTTP diagnostics | `compact-data` |

**Each service has one role.** Specifically, the MinIO object store is not `--storage.tsdb.path` and holds no live WAL/head files via Sidecar uploads.

## 25. Python Exporter Generating Steady Counter and Gauge

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()


def exposition():
    seconds = max(0, int(monotonic() - START))
    total_get = 7 * seconds
    total_post = 2 * seconds
    lines = [
        "# HELP demo_longterm_requests_total Synthetic completed requests.",
        "# TYPE demo_longterm_requests_total counter",
        (
            'demo_longterm_requests_total{service="checkout",method="GET"} '
            + str(total_get)
        ),
        (
            'demo_longterm_requests_total{service="checkout",method="POST"} '
            + str(total_post)
        ),
        "# HELP demo_longterm_queue_depth Synthetic queue depth.",
        "# TYPE demo_longterm_queue_depth gauge",
        'demo_longterm_queue_depth{service="checkout"} 5',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        payload = exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Metric names and labels are **demo data**, free of user IDs/raw URLs, with low cardinality. Counters rise with process uptime, so restarting resets them; Prometheus `rate` handles per-series resets provided enough raw samples exist.

### Checking Semantics

- `demo_longterm_requests_total` is a **Counter**; do not sum instant raw values across replicas to measure QPS.
- `demo_longterm_queue_depth` is a **Gauge** equal to 5; do not apply `rate` as with a Counter.
- When Prometheus scrapes, it attaches `job="demo-exporter"` and `instance="demo-exporter:8000"` under the same data model.
- Prometheus external labels (such as `cluster`, `replica`) serve Thanos StoreAPI/block identity rather than automatically appearing in local raw scrape TSDB queries.

## 26. Prometheus Config: Local TSDB and External Labels

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: course-lab
    replica: prometheus-a

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-exporter
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]
```

### Why Are `external_labels` Required?

Sidecar uses external labels to **identify the source/owner of TSDB blocks** in object storage and StoreAPI. Never reuse identical `cluster`/`replica` label sets across two Prometheus instances holding different data just to "avoid editing configs"; doing so risks block overlaps/collisions or wrong dedup.

This lab runs **one** Prometheus scraper; `replica=prometheus-a` illustrates convention **without providing real HA**. Thanos Query can configure the replica label name, yet with one source there are no two series to deduplicate.

### Why No `remote_write`?

This lab focuses on **Thanos Sidecar block shipping** to highlight differences from remote-write ingestion. Enabling remote write simultaneously for the same samples into Thanos Receive/Mimir adds a second ingest path, complicating source attribution and risking double counting/overlaps. In production, combine both paths only under explicit data ownership and dedup policies.

## 27. MinIO Bucket Configuration for Thanos

Create `config/bucket.yml`:

```yaml
type: S3
config:
  bucket: thanos
  endpoint: minio:9000
  access_key: lab-access-key
  secret_key: lab-secret-key-change-before-production
  insecure: true
```

This configures **S3-compatible MinIO over HTTP inside the Docker Compose network**—never for the Internet, shared staging, or production. In production:

- Enable TLS and proper auth; `insecure: true` is strictly for isolated labs.
- Never commit real secret keys to Git; use IAM/workload identity/secrets managers.
- Configure encryption, least-privilege bucket access, auditing/versioning/replication.
- Separate buckets/permissions per environment or tenant when needed.

### Why `endpoint: minio:9000`?

Thanos containers reach MinIO via **Docker service DNS**. `127.0.0.1:9000` inside a Thanos container refers to **that Thanos container's loopback**, not MinIO. Host port `9000` is published only so learners can reach the API/console from the host.

### Who Can Create/Delete Buckets?

The lab uses a simple MinIO root account for initialization, **not a production IAM model**. A `minio-init` job creates the bucket idempotently. Sidecar/Store/Compactor share access in the lab, whereas production separates read/write/delete permissions by role and retention policy.

## 28. Docker Compose: Decoupled Thanos Components

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prom-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --storage.tsdb.min-block-duration=2h
      - --storage.tsdb.max-block-duration=2h
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

  minio:
    image: quay.io/minio/minio:RELEASE.2025-09-06T17-38-46Z
    restart: unless-stopped
    environment:
      MINIO_ROOT_USER: lab-access-key
      MINIO_ROOT_PASSWORD: lab-secret-key-change-before-production
    command: server /data --console-address ":9001"
    ports:
      - "127.0.0.1:9000:9000"
      - "127.0.0.1:9001:9001"
    volumes:
      - minio-data:/data

  minio-init:
    image: minio/mc:latest
    entrypoint: ["/bin/sh", "-c"]
    command: >
      until mc alias set lab http://minio:9000
      lab-access-key lab-secret-key-change-before-production;
      do sleep 2; done;
      mc mb --ignore-existing lab/thanos
    depends_on:
      - minio
    restart: "no"

  thanos-sidecar:
    image: quay.io/thanos/thanos:v0.42.4
    restart: unless-stopped
    volumes:
      - prom-data:/prometheus
      - ./config/bucket.yml:/etc/thanos/bucket.yml:ro
    command:
      - sidecar
      - --tsdb.path=/prometheus
      - --prometheus.url=http://prometheus:9090
      - --objstore.config-file=/etc/thanos/bucket.yml
      - --grpc-address=0.0.0.0:10901
      - --http-address=0.0.0.0:10902
    depends_on:
      prometheus:
        condition: service_started
      minio-init:
        condition: service_completed_successfully

  thanos-store:
    image: quay.io/thanos/thanos:v0.42.4
    restart: unless-stopped
    volumes:
      - ./config/bucket.yml:/etc/thanos/bucket.yml:ro
      - store-cache:/var/thanos/store
    command:
      - store
      - --data-dir=/var/thanos/store
      - --objstore.config-file=/etc/thanos/bucket.yml
      - --grpc-address=0.0.0.0:10901
      - --http-address=0.0.0.0:10902
    depends_on:
      minio-init:
        condition: service_completed_successfully

  thanos-query:
    image: quay.io/thanos/thanos:v0.42.4
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    command:
      - query
      - --http-address=0.0.0.0:9090
      - --grpc-address=0.0.0.0:10901
      - --endpoint=thanos-sidecar:10901
      - --endpoint=thanos-store:10901
      - --query.replica-label=replica
    depends_on:
      - thanos-sidecar
      - thanos-store

  thanos-compact:
    image: quay.io/thanos/thanos:v0.42.4
    profiles: ["historical"]
    restart: unless-stopped
    volumes:
      - ./config/bucket.yml:/etc/thanos/bucket.yml:ro
      - compact-data:/var/thanos/compact
    command:
      - compact
      - --data-dir=/var/thanos/compact
      - --objstore.config-file=/etc/thanos/bucket.yml
      - --http-address=0.0.0.0:10902
      - --wait
      - --wait-interval=5m
    depends_on:
      minio-init:
        condition: service_completed_successfully

volumes:
  prom-data:
  minio-data:
  store-cache:
  compact-data:
```

### Why Use `profiles: ["historical"]` for Compactor?

Compactor is unnecessary to verify **recent queries via Sidecar**. It is a long-term component best started once learners understand buckets/blocks. Placing it under a profile means default `docker compose up -d` **does not run compactor**; once blocks exist in the lab:

```bash
docker compose --profile historical up -d thanos-compact
```

In production, monitor compaction/retention continuously with clear ownership; toggling Compactor in a lab **does not** simulate production availability.

### Why Does Sidecar Mount `prom-data` Writable?

Sidecar reads TSDB blocks and writes **shipper metadata** inside the storage path, tracking which blocks have been uploaded. That **does not** mean running two Prometheus TSDB writers on one volume: only Prometheus writes the TSDB, while Sidecar performs its own shipper metadata role. Never mount a shared volume across two Prometheus processes.

### Completion Condition of `minio-init`

This job waits until MinIO accepts credentials and creates bucket `thanos`; depending on `minio/mc` version, verify `--ignore-existing` (and pin image digest) so execution is idempotent. In the lab, if init fails, **do not ignore it** or assume Sidecar has a bucket: inspect logs and confirm the bucket exists before proceeding.

```bash
docker compose logs minio-init
```

### Never Infer Production HA from Compose

- One MinIO container with one named volume **is not production S3**.
- One Prometheus + one Sidecar + one Query + one Store Gateway **is not an HA quorum**.
- The Compactor profile is off by default, so initial startup tests do not verify long-term retention/compaction.
- No TLS/auth protects ports inside the Docker network. Host binds are loopback-only; never expose this config on the Internet.
- `depends_on` does not guarantee full service readiness or data correctness. Validate the pipeline via APIs/logs/samples after startup.

## 29. Validating and Starting the Lab Layer by Layer

Inside `prometheus-thanos-longterm-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

To inspect exact Thanos flags supported by the image:

```bash
docker compose run --rm --no-deps \
  --entrypoint=/bin/thanos thanos-query \
  query --help
```

**Binary path `/bin/thanos` depends on the image/build**, so if "file not found" appears, swap in `--entrypoint=thanos` or check image docs. This command **checks CLI flags only**, not runtime behavior. Never copy flags across Thanos releases without checking.

### Start Core Services

```bash
docker compose up -d
docker compose ps
```

Inspect logs as needed:

```bash
docker compose logs --tail=80 prometheus
docker compose logs --tail=80 thanos-sidecar
docker compose logs --tail=80 thanos-store
docker compose logs --tail=80 thanos-query
docker compose logs --tail=80 minio-init
```

### Readiness and Health

```bash
curl -fsS 'http://127.0.0.1:9091/-/ready'
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

Prometheus `/-/ready` indicates the local server is ready; Thanos Query `/-/ready` indicates the querier is ready per its checks. **Neither** endpoint certifies that the bucket contains historical blocks. Inspect Store Gateway, Sidecar shipper metrics, object-store contents, and live queries.

### MinIO Console

Open `http://127.0.0.1:9001` in a host browser using the **lab credentials** from `compose.yaml`. Verify bucket `thanos` exists. An empty bucket right after startup is **normal**.

If MinIO/Sidecar hit auth errors, verify bucket name/endpoint/credentials in `bucket.yml` and confirm `minio-init` succeeded; never disable all TLS checks in production.

## 30. Experiment 1: Local Prometheus Holds Data, Querier Reads Immediately via Sidecar

### Check SOURCE Local TSDB

```bash
curl -fsSG \
  --data-urlencode 'query=demo_longterm_queue_depth{job="demo-exporter"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Expect Gauge value **5**, with labels `job="demo-exporter"`, `instance="demo-exporter:8000"`, and `service="checkout"`.

Query Counter rate:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by(method)(rate(demo_longterm_requests_total[1m]))' \
  'http://127.0.0.1:9091/api/v1/query'
```

Once enough raw samples accumulate, expect GET ≈ 7 requests/s and POST ≈ 2 requests/s.

### Check Thanos Query API

```bash
curl -fsSG \
  --data-urlencode 'query=demo_longterm_queue_depth{cluster="course-lab"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect value **5** via Thanos Querier, carrying external label `cluster="course-lab"`; `replica` is stripped from query output if dedup via `--query.replica-label=replica` is active. Local source queries typically **lack `cluster`** because external labels attach at integration/StoreAPI boundaries.

Query Counter rate on Thanos:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by(method)(rate(demo_longterm_requests_total{cluster="course-lab"}[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

If results are empty immediately after startup, inspect Prometheus scrape targets, Sidecar health, and Querier endpoints; recent data does not wait 2 hours for blocks before becoming queryable.

### Diagram Explanation

```text
demo-exporter → Prometheus head/WAL → Sidecar StoreAPI → Querier
                                              ↑
                                no MinIO block needed yet
```

**Success here does not prove historical data has uploaded.** It proves only that Querier reads recent data through Sidecar.

### `replica` Label and a Single Source

The lab has only one Prometheus. Enabling `--query.replica-label=replica` does not truly test deduplicating two copies. Testing HA dedup requires **two equivalent Prometheus scrapers** with identical external labels except `replica`, two Sidecar StoreAPIs, and querying both `dedup=true` and `dedup=false` per policy. Never fake a second source by duplicating samples inside one exporter.

## 31. Experiment 2: Distinguishing Recent Sidecar vs. Historical Store Gateway

### A. Right After Startup: An Empty Bucket Is Not an Error

Check `minio-init` and bucket `thanos` in the MinIO Console. When Prometheus has run for only a few minutes, **no completed TSDB block** is eligible for shipping yet; an empty bucket is expected.

### B. Observing Sidecar, Store Gateway, and Query

```bash
docker compose logs --tail=80 thanos-sidecar
docker compose logs --tail=80 thanos-store
docker compose logs --tail=80 thanos-query
```

In the Thanos Query UI, inspect **Stores**/StoreAPI endpoint statuses (exact UI path depends on release). Healthy Sidecar and Store Gateway without historical blocks simply mean **the read path exists while the bucket holds no blocks yet**.

Inspect `/metrics` on Sidecar and Store Gateway for shipper upload, block metadata sync, and StoreAPI read metrics. Verify **exact metric names/labels on your running version** rather than guessing metric names for production alerts.

### C. Once Completed Blocks Ship

After Prometheus runs long enough to cut a block at `min/max block-duration=2h`:

1. Prometheus writes a completed/uncompacted TSDB block under `prom-data`.
2. Sidecar detects the eligible block and uploads objects and metadata to bucket `thanos`.
3. MinIO Console shows block objects/metadata.
4. Store Gateway updates block metadata and serves historical samples over StoreAPI.
5. Querier can query shipped data even after local retention later ages it off the source.

**Never copy a live WAL/head directory manually into a bucket** expecting a valid TSDB block. Sidecar and Compactor rely on proper block metadata/indexes/chunks and lifecycle handling.

### D. Verifying the Historical Source

Query a time range **within an uploaded block** and inspect Store Gateway request metrics/logs. While local Prometheus still retains that range, Sidecar can also serve it; **seeing Querier return a vector alone does not prove Store Gateway served it**.

In an isolated lab and **only after valid blocks exist**, you can temporarily remove Sidecar from Query endpoints and query the historical range via Store Gateway. Never try this in production or against an empty bucket.

### E. Storage Map

| Component | Data / Role | When Component Goes Down |
| --- | --- | --- |
| Prometheus `prom-data` | Head/WAL/local blocks | Durability depends on TSDB/PVC |
| Sidecar | Recent StoreAPI and shipper metadata | Recent queries via Sidecar fail; uploads pause |
| MinIO `minio-data` | Historical block objects | Historical queries/shipping depend on bucket |
| Store Gateway `store-cache` | Index/metadata caches | Restart refills cache; queries slow |
| Query | Stateless PromQL fan-out | Single Query down causes API outage |
| Compactor `compact-data` | Scratch/compaction state | Compaction/retention lags |

## 32. Experiment 3: Downsampling and Retention Are Not Instantaneous

### Query Range Matching Real Data Windows

```bash
curl -fsSG \
  --data-urlencode 'query=sum by(service)(rate(demo_longterm_requests_total{cluster="course-lab"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

These timestamps **only illustrate syntax**; replace them with the actual window when your lab ran. `query_range` returns PromQL **evaluation points** along `step`, not newly ingested samples at each step.

### `max_source_resolution`

Thanos Query supports `max_source_resolution` (such as `0` for raw only, `5m`, `1h`, or `auto` depending on release). Without downsampled blocks yet, passing `5m` in the first minute **does not prove** downsampling was tested.

### Downsampling Can Increase Storage Footprint

Thanos downsampling primarily cuts **read cost on long-range queries**. Retaining raw, 5m, and 1h resolution blocks simultaneously can **increase** total object-store bytes; storage shrinks only when retention deletes old raw blocks and you accept losing fine zoom detail. Thanos docs note raw blocks must age sufficiently (~40 hours) to downsample to 5m, and 5m blocks (~10 days) to produce 1h, depending on version.

### Thanos Compactor Retention

```text
--retention.resolution-raw
--retention.resolution-5m
--retention.resolution-1h
```

Leaving these unset or zero typically means **keep data forever**, not auto-deleting after local Prometheus's 15-day retention. Test any policy that deletes historical blocks on an isolated bucket with backups/versioning—never directly in production during a learning exercise.

## 33. Experiment 4: Failing Sidecar, Store Gateway, and MinIO

**Run only in a dedicated lab; never stop production components.** Record query results, target/store statuses, and logs before and after each fault.

### A. Sidecar Down

```bash
docker compose stop thanos-sidecar
```

Prometheus can still scrape the exporter and answer **local `:9091`** queries if TSDB/source is healthy. However, Querier loses StoreAPI access to recent samples. With an empty bucket, Thanos Query returns partial/error/empty depending on query policy; do not mistake this for exporter downtime.

```bash
docker compose start thanos-sidecar
```

After recovery, verify the StoreAPI endpoint in Querier and query the raw Gauge.

### B. Store Gateway Down

```bash
docker compose stop thanos-store
```

Before historical blocks exist, recent Queries via Sidecar may appear unaffected. Once historical blocks live solely in the bucket, Querier loses historical reads. Watch **partial-response warnings/errors**, not merely HTTP status codes.

```bash
docker compose start thanos-store
```

### C. MinIO Down

```bash
docker compose stop minio
```

Sidecar cannot upload blocks, and Store Gateway cannot fetch uncached historical data. Recent queries via Sidecar still work, yet **do not prove historical data durability**. Recover:

```bash
docker compose start minio
```

Check bucket readiness, shipper retries, Store Gateway metadata sync, data gaps, and object-store errors. If an outage outlasts local source retention, unshipped blocks may have been pruned; never assume every historical sample auto-recovers.

### D. What the Lab Does Not Prove

- No HA scrapers/receivers or Kafka/object-store replication.
- No proof of AZ/region fault tolerance.
- Compaction is untested while the `historical` profile stays off.
- No proof of RPO=0, exactly-once durability, or full PromQL edge-case compatibility.
- Never delete production TSDB/WAL/buckets to "reset" a cluster.

## 34. Experiment 5: HA Query Dedup Requires Two Real Logical Replicas

The default lab runs **one Prometheus source**. Testing HA requires expanding to:

```text
                ┌─ Prometheus A + Sidecar A (cluster=lab, replica=a) ─┐
Exporter -------┤                                                     ├─ Thanos Query
                └─ Prometheus B + Sidecar B (cluster=lab, replica=b) ─┘
```

### Test Conditions

1. A and B scrape **the same logical target set**, label contract, and metric coverage.
2. External label `cluster` matches, while `replica` carries **distinct, stable** values.
3. Query sets `--query.replica-label=replica` and connects to both Sidecar StoreAPIs.
4. Compare Query API `dedup=true` vs. `dedup=false` per version/API.
5. Stop one replica in the lab and verify the logical series remains continuous within tolerable semantic gaps.
6. Check min/max labels and chunk overlaps in object storage if both replicas ship blocks.

### When Dedup Is Misconfigured

A real target receives **9 requests/s**, scraped by two HA Prometheus replicas. If Query sees two ~9/s series and dashboards sum them directly, throughput reads **~18/s**—double counting.

Thanos query-time dedup merges **logical HA replicas** by the `replica` label, yet algorithms like `penalty`/`chain` do not guarantee identical sample reconstruction as a single scraper; test failover, gaps, and counter reset handling across versions/topologies.

**Never use `replica` to merge distinct workloads like North and South.** Keep a distinct `cluster/region` label so dedup does not erase real data.

### Mimir Deduplicates Differently

Mimir HA tracker can drop redundant writes **at Distributor** per HA conventions, impacting ingest/storage volume. Thanos Query dedup usually runs **at query time**, while object storage may retain blocks from both replicas. Never assume both paths share identical storage costs or failure trade-offs.

## 35. Migration Plan from Local Prometheus to a Long-Term Backend

### Phase 1 — Inventory and Requirements

- List `scrape_configs`, active series, scrape intervals, ingest samples/s, TSDB size, retention, recording/alerting rules.
- Define SLOs: remote ingest acceptance, freshness, query latency/error rate, historical retention, RPO/RTO.
- Standardize `cluster`, `replica`, `environment`, `tenant`, and time-series identity.
- Assess native histogram/exemplar/OOO sample/UTF-8 metric support and PromQL compatibility.
- Verify networking, IAM, TLS, reverse proxies, object-store replication, and storage budget.

### Phase 2 — Select the Ingestion Path

**Thanos Sidecar:** preserve Prometheus server/scraping and local queries; add Sidecar + object store + Store Gateway/Querier; ensure PVCs, valid external labels, and min/max block durations.

**Thanos Receive, Mimir, VictoriaMetrics:** use `remote_write` from Prometheus/Agent; plan receiver ingress limits, WAL retries, HA dedup/replication, tenant policies, and compatible Query APIs.

Never run both Sidecar block uploads and remote writes for the exact same stream into two Thanos Query sources without an explicit ownership/dedup contract; duplicates/overlaps will result.

### Phase 3 — Canary and Metric Parity Checks

1. Pick a small subset of targets/tenants instead of migrating every cluster at once.
2. Verify raw sample parity, expected labelsets, and Counter reset semantics.
3. Verify new data on the backend, then verify historical blocks/queries **beyond local retention**.
4. Compare `rate`, error ratio, and histogram p95/mean between Prometheus and backend.
5. Test loss of query nodes, Sidecar/receivers, and object storage **in staging**.
6. Verify data-quality alerts, partial-response handling, and rule ownership.
7. Measure object-store bytes/requests, query memory, p95 latency, concurrency, and cost.

### Phase 4 — Grafana and Rule Cutover

Switch Grafana datasources to **Thanos Query / Mimir Query API** only once the backend holds adequate series/time coverage and compatible labels. A dashboard working for the last 15 minutes does not prove historical blocks are ready. Local rules do not automatically migrate to Thanos Ruler/Mimir Ruler; test dependencies, absent data, `for`, and Alertmanager routing.

### Phase 5 — Rollback and Historical Data

Do not delete local Prometheus TSDBs right upon cutover. `remote_write` **does not automatically backfill blocks predating its enablement**. Sidecar block shipping also requires checking historical blocks prior to enabling the uploader and handling already-compacted blocks. Use official backfill/import/backup tools with correctness checks; never copy live WAL/head files directly into a bucket.

### Mimir Classic → Ingest Storage Architecture

Mimir 3.x defines its own migration workflow, potentially running two clusters in parallel with **temporary duplicate writes**. That increases ingest/storage cost during migration, and cutover must prove Kafka durability, rule evaluation, and freshness/query parity. Never simply toggle `ingest-storage.enabled=true` on a classic cluster assuming data migrates automatically.

## 36. A Mimir Deployment Scenario: From Remote Write to Query API

The main lab demonstrated **Thanos Sidecar block shipping**. With **Mimir**, the primary path starts with **Prometheus `remote_write`**. You can build a dedicated proof-of-concept using monolithic or microservices Mimir, yet never take the Thanos Compose file and simply rename services to Mimir.

### Step 1 — Prometheus Sender `remote_write` Configuration

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-north
    replica: prometheus-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8080"]

remote_write:
  - name: mimir-central
    url: https://mimir-gateway.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /run/secrets/mimir-remote-write-token
```

This is an **illustrative fragment with no running receiver**. The gateway must genuinely expose the write endpoint and map credentials to the proper tenant per policy. `example.invalid` is a placeholder.

### Step 2 — Tenants and Authentication

Multi-tenant Mimir setups normally pass `X-Scope-OrgID` internally behind an auth proxy to identify the tenant. Never let unauthenticated clients pick arbitrary tenants via headers without RBAC/permission checks. Single-tenant/dev modes may use different configs per version; never deploy public no-auth demo settings onto Internet-facing clusters.

### Step 3 — Choose the Real Mimir Architecture

**Mimir 3.x Ingest Storage:**
- Distributor receives HTTP remote writes.
- Kafka-compatible log accepts writes, ensuring persistence/replication per config.
- Read-path ingesters consume from Kafka.
- Store gateways serve historical object-store blocks.
- Query frontend/querier handle PromQL; ruler/Alertmanager deploy as needed.

**Mimir Classic:**
- Distributor routes writes to ingesters via ring/quorum.
- Ingesters hold WAL/head and upload blocks.
- Query frontend/querier read recent data from ingesters and historical blocks from store gateways.

The two paths do not share **the same meaning of an HTTP 2xx write ACK**. Consult documentation for your exact architecture/version to define durability, retries, and freshness SLOs.

### Step 4 — Monitoring and Acceptance Thresholds

| Observation Point | Questions |
| --- | --- |
| Sender `remote_write` queue | Are there pending/retries/failures? |
| Distributor | Requests rejected 4xx/429/5xx? Valid tenant? |
| Kafka or ingester ring | Do write ACKs meet durability/quorum? |
| Ingester | Recent data queryable? Consume lag or WAL pressure? |
| Store Gateway | Historical blocks discovered? Read path healthy? |
| Object store | Uploaded blocks, API errors, capacity, and retention? |
| Query Frontend/Querier | Query duration/partial/errors, concurrency/queues? |
| Ruler/Alertmanager | Evaluations succeeding? Alerts routed properly? |

### Step 5 — Verify Metrics

On the **gateway-published** Query API, compare:

```promql
count by (cluster, job) (
  up{job="checkout"}
)
```

```promql
sum by (cluster) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Then inspect historical ranges stored in object-storage blocks, per-cluster data completeness, and HA dedup. Querying `/api/v1/query` on Mimir/backends **differs** from pushing samples to `/api/v1/push`; never use the same URL for both.

### When Not to Use Monolithic Lab Mimir as a Production Design

A monolithic Mimir binary helps learn protocols and configs, yet lacks **replicated distributors/queriers/ingesters, a Kafka cluster, multi-AZ object storage, a tenant gateway, and backups**. Never call it production HA merely because it speaks PromQL and remote write.

## 37. Runbook: Ingest, Object-Store, and Query Failures on Long-Term Backends

| Symptom | Suspected Failure Domain | First Verification |
| --- | --- | --- |
| Prometheus target DOWN | Exporter/scrape/network | Local `up`, scrape URL/errors |
| Local Prometheus has data, remote Mimir empty | Remote-write queue/receiver/auth | Pending/retried/failed, HTTP status |
| Remote write 401/403 | Credentials, tenant gateway | Auth proxy, secret mounts, RBAC |
| Remote write 429 | Ingest quota/rate limit | Per-tenant limits and saturation |
| Remote write 400 | Invalid label/timestamp/duplicate | Receiver logs and sample contract |
| Remote write 413 | Body/batch size limit | Proxy, max samples per send |
| Remote write 5xx/timeout | Receiver/Kafka/network/ingester | Endpoint health, retry/backoff |
| Pending `remote_write` climbing | Remote down/slow | WAL retention, send concurrency, backend capacity |
| Sender WAL truncated during receiver outage | Unsent sample loss risk | Timestamps/range gaps, recovery policy |
| Thanos Query sees recent yet MinIO empty | Sidecar serves recent; block not yet cut | Local block age, shipper metrics |
| Bucket has blocks yet Store Gateway empty | Bucket config/access/sync/index | Bucket name, endpoint, access policy |
| Sidecar upload failing | Credentials, object store, block lifecycle | Shipper logs, min/max block flags, disk |
| Query 404 | Wrong Query URL/path or wrong service | Query API vs. StoreAPI/proxy |
| Query returns partial despite HTTP success | One or more StoreAPI endpoints failing | Warnings and partial-response policy |
| Query latency jumps from 2s to 60s | Store Gateway cache/cold starts | Query stats, bucket API, indexes |
| Querier OOM on histogram query | Broad matchers/cardinality | Chunk/series limits, schemas, caches |
| Queries see only one cluster | External labels/query filter/dedup | Final `cluster`/`replica` labels |
| Throughput double-counted | Un-deduplicated HA replicas | Thanos replica label / Mimir HA tracker |
| `replica` missing in Query output | Thanos Query dedup enabled | Expected; do not assume data loss |
| Historical retention not deleting | Compactor stopped / retention set to zero | Compactor health + resolution flags |
| Historical data vanishes prematurely | Object-store lifecycle or wrong retention | Bucket versioning, delete marks, configs |
| Compactor reports block overlap | Shipper duplicate/metadata conflict | External labels, source block flags |
| Mimir Kafka healthy yet Query stale | Ingester consume lag | Partition ownership/offsets/read consistency |
| Mimir queries healthy yet writes rejected | Distributor/tenant/quota | Ingest path is independent of read path |
| Grafana works yet critical alerts lost | Ruler evaluation/Alertmanager routing | Rules API, evaluation failures, delivery |
| Native histograms query differently than Prometheus | Protocol/feature compatibility | Sender/receiver schemas and versions |
| 1-year queries painfully slow | Object-store scans/resolution/cache | Query frontend, downsampling, step |

### Step 1 — Confirm the Active Data Path

Before editing configs, trace the exact path:

```text
Thanos Sidecar: scrape -> Prom TSDB blocks -> Sidecar -> bucket -> Store -> Query
Thanos Receive: scrape -> remote_write WAL -> Receive -> bucket -> Store -> Query
Mimir classic: scrape -> remote_write -> Distributor -> Ingester -> bucket -> Query
Mimir ingest storage: scrape -> remote_write -> Distributor -> Kafka -> Ingester -> bucket -> Query
```

Each path has **distinct ACK/durability points**. Never tell someone to "check the Sidecar shipper" on a Mimir-only cluster.

### Step 2 — Verify Source Series/Labels

On source Prometheus, query raw metrics and verify `job/instance`. Outbound, verify external labels and tenant mapping. If `metric_relabel_configs` dropped a sample, nothing remains to remote-write or ship (barring independent recorded metrics).

### Step 3 — Check Ingest or Ship

Remote write:
```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])
```

Metric names vary by version; verify raw self-metrics before deploying production alerts. Pending/retries do not automatically equal data loss, yet prolonged outages risk exceeding WAL recovery.

Sidecar:
- Inspect Prometheus TSDB min/max block duration and volume.
- Check Sidecar shipper logs/metrics and object-store access.
- Inspect completed block directories and bucket objects via official tools.
- Never manually edit `meta.json`, partial uploads, or delete source WALs.

### Step 4 — Check the Historical Path

Does Store Gateway discover blocks and serve read requests? Are object-store bucket read/metadata/index permissions valid? Is Compactor running on the right bucket/compaction group without unexpected delete marks or retention policies?

### Step 5 — Check Query/Dedup/Partial

On the backend Query API, run:

```promql
demo_longterm_queue_depth{cluster="course-lab"}
```

Compare `dedup=true` vs. `dedup=false` when HA replicas exist. Inspect warnings/partial policy and spot missing clusters. If Grafana uses cached results, check freshness/TTLs and query parameters.

### Step 6 — Check Alerting and Data Completeness

Does Ruler evaluate cleanly where data lives? Do Query/Store outages silence alert conditions? Do data-quality alerts catch missing clusters/stale samples? If only one region retains data, never present global error rate as complete.

### Step 7 — Monitor Recovery

After remediation:
- Sender backlog drains and latest timestamps advance.
- Backend receives accurate metric families/labels/tenants.
- Both recent Query API and historical Query API succeed.
- Store Gateway/Compactor produce no errors.
- HA dedup avoids double counting/collisions.
- Grafana/rules preserve proper semantics.
- Document **whether samples were lost or merely delayed**, along with affected windows/clusters.

### Step 8 — Regression Tests

Add tests covering external label changes, adding clusters, retention changes, Prometheus/Thanos/Mimir upgrades, Kafka partitioning shifts, bucket IAM policies, and histogram formats. Specifically verify that when one component disappears, queries **do not silently report "prettier" global metrics** due to partial inputs.

## 38. Practice Exercises with Answers

### Exercise 1 — How Does Long-Term Storage Differ from Local TSDB?

A Prometheus keeps 15 days on local disk. Does that count as durable multi-region long-term storage?

**Answer:** **not yet**. Local TSDB provides 15-day retention bound to that node/disk's failure domain. Long-term/multi-region requires durable backend/object storage, a query layer, HA/backups/retention, and explicit operations.

### Exercise 2 — When Does Sidecar Upload?

An exporter was scraped 10 seconds ago; has Sidecar already uploaded that sample into MinIO as a historical block?

**Answer:** **not by default**. Sidecar uploads **completed Prometheus TSDB blocks** once created, typically on ~2-hour cycles, rather than sample-by-sample right after scraping.

### Exercise 3 — Where Does Querier Read Recent Data?

In the first 10 minutes while the bucket is empty, Thanos Query still returns `demo_longterm_queue_depth`. Why?

**Answer:** Querier fetches recent samples via **Sidecar StoreAPI**, reading Prometheus's head/local TSDB; it does not yet prove Store Gateway served data.

### Exercise 4 — What Does Store Gateway Do?

Is Store Gateway a Prometheus instance scraping exporters?

**Answer:** **no**. It serves historical blocks from object storage over **Thanos StoreAPI**, using metadata/index caching. Prometheus/Agent/Receive are ingest sources.

### Exercise 5 — What Does Compactor Do?

Name three responsibilities of Thanos Compactor.

**Answer:** **compacting blocks**, creating **downsampled resolutions** when enabled, and enforcing **retention/deletion** on object-store data.

### Exercise 6 — Compactor and Multiple Replicas

Should two Compactors run concurrently managing the same bucket/compaction group without coordination?

**Answer:** **no**. Singleton ownership or version-supported sharding/locking is required; overlapping compactors risk conflicts/data corruption.

### Exercise 7 — Sidecar Data Path vs. Remote Write

Is the same sample transferred in the same format by both mechanisms?

**Answer:** **no**. Sidecar ships **TSDB blocks**, whereas `remote_write` ships time-series samples over binary protocol/WAL queues to a receiver. Timing and persistence differ.

### Exercise 8 — When Does Receive Replace Sidecar?

A system has many edge Agents lacking full Prometheus TSDB blocks for a sidecar to upload. Which Thanos component is an appropriate ingest choice?

**Answer:** **Thanos Receive** via remote write (or another remote-write-compatible backend), with proper hashring/replication/object-store design.

### Exercise 9 — External Labels

Why do two Prometheus HA replicas need matching `cluster` yet different `replica`?

**Answer:** `cluster` identifies the logical workload, while `replica` identifies the collector instance for query/ingest dedup. Without distinct identities, collisions or double counting occur.

### Exercise 10 — Is Dedup Ingest Replication?

Thanos Query enables `--query.replica-label=replica`. Does that ensure both replicas are durably persisted in object storage?

**Answer:** **no**. Query-time dedup affects query results, not ingest/storage replication or durability.

### Exercise 11 — Double-Counting Throughput

A workload serves 100 req/s scraped by two HA Prometheus replicas. Querying without dedup and summing both replica rates gives what?

**Answer:** potentially **200 req/s** even though actual traffic is **100 req/s**. A proper HA contract/dedup or query scope is required.

### Exercise 12 — Can Dedup Merge Two Independent Clusters?

North and South handle different traffic. Can both share the same `cluster` and be treated as two replicas for Thanos Query dedup?

**Answer:** **no**. They are two distinct logical sources and must keep distinct `cluster/region` labels. Erroneous dedup discards real data.

### Exercise 13 — Mimir Classic Write Path

In Mimir classic, where does Distributor send writes before returning ACK?

**Answer:** to **stateful ingesters via the sharding/replication ring**, awaiting configured quorum. ACK **does not imply objects are uploaded to S3 yet**.

### Exercise 14 — Mimir 3 Ingest Storage

In the preferred Mimir 3.x architecture, which component terminates the write path?

**Answer:** **Kafka/Kafka-compatible ingest storage** behind Distributor; ACK depends on Kafka commit durability. Ingesters consume from it to serve queries and build blocks.

### Exercise 15 — Read-After-Write

Why might a remote-write ACK succeed on Mimir ingest storage yet recent queries lack the sample?

**Answer:** Ingesters consume Kafka **asynchronously**; consumer lag exists. Evaluate query consistency and freshness; depending on mode, strong read consistency can be used at a latency cost.

### Exercise 16 — Tenant Header

Is client-supplied `X-Scope-OrgID` complete authorization security in multi-tenant Mimir?

**Answer:** **no**. Gateways/auth proxies must authenticate and map allowed tenants; never trust headers clients can spoof.

### Exercise 17 — Does VictoriaMetrics Read Thanos Blocks?

Does a backend supporting Prometheus remote write and Query API automatically read Thanos StoreAPI object-store block formats?

**Answer:** **never assume that**. Verify storage/protocol compatibility; VictoriaMetrics uses its own format and architecture.

### Exercise 18 — Long-Range Queries

How does Query Frontend splitting/caching accelerate 90-day queries?

**Answer:** splits time ranges and reuses valid cached sub-results, reducing Querier/Store Gateway load and scaling concurrent queries; it does not fix missing inputs or bad label identities.

### Exercise 19 — Downsampling Storage

When Thanos keeps raw, 5m, and 1h blocks simultaneously, is object storage guaranteed to be cheaper thanks to downsampling?

**Answer:** **no**. Keeping multiple resolutions can increase storage bytes; the main benefit is faster long-range queries. Cutting storage requires retention policies that accept dropping old raw detail.

### Exercise 20 — Compactor Retention

If `--retention.resolution-raw` is unset, does Thanos automatically delete raw blocks after local Prometheus's 15-day retention?

**Answer:** **no**. Object-store retention is independent; leaving retention unset retains forever per docs/version; set explicit policies.

### Exercise 21 — Sample Count Math

2 million active series, 30s scrape, 90-day retention. Approximate total samples?

**Answer:** `2,000,000×90×86,400/30=518,400,000,000`, roughly **518.4 billion samples**. Excludes index/replication bytes.

### Exercise 22 — Ingress Rate Math

With 2 million series and a 30s scrape interval, approximate ingestion samples/second?

**Answer:** `2,000,000/30≈66,667 samples/s` in a steady model.

### Exercise 23 — Outage Backlog

A sender ingests 66,667 samples/s and the receiver is unavailable for 20 minutes. Roughly how many samples accumulate?

**Answer:** `66,667×1,200≈80 million samples`. Never assume all can retry forever; WAL/queue recovery is finite.

### Exercise 24 — Partial Query

Thanos Query returns 200 with North data only while South StoreAPI is down. Can you conclude business traffic dropped?

**Answer:** **no**. That may be a **partial response**. Inspect warnings/store health and expected clusters rather than treating partial global sums as full business KPIs.

### Exercise 25 — Backups vs. Replication

Object storage has cross-region replication enabled. Could critical data still need backups/immutability?

**Answer:** depending on RPO/compliance, **yes**. Replication replicates deletions, corruption, and misconfigurations too, and does not automatically provide point-in-time restores.

### Exercise 26 — Query Lag and Ingest Lag

A service shows `up=1` on source Prometheus yet backend data lags 10 minutes. What should you inspect?

**Answer:** sender remote-write pending/retries or Sidecar shipper, receiver/Kafka ingest lag, Store Gateway availability, data freshness, series labels, and query time range. Identify the active ingest path first.

### Exercise 27 — Lab Query Showing Gauge 5

Thanos Query returns Gauge 5 carrying `cluster="course-lab"` 1 minute after startup. Does that prove MinIO holds historical blocks?

**Answer:** **no**; recent queries via Sidecar suffice. Inspect bucket blocks and the historical Store Gateway path separately.

### Exercise 28 — Compactor Profile

With plain `docker compose up -d`, is `thanos-compact` running in the lab?

**Answer:** **no**, because the service sits under the `historical` profile. Running it requires the explicit profile/command after verifying data/bucket ownership.

### Exercise 29 — Requiring Full Long-Term SLOs

An enterprise needs 365-day metric retention, low query p95, and zero silent omissions of any cluster. Which criteria must be verified?

**Answer:** retention/backups, source labels, ingest durability, query availability, partial-response policy, data freshness, Store Gateway/compactor health, HA dedup, tenant auth, query concurrency/cost, historical completeness past local retention, and RPO/RTO failure injection.

### Exercise 30 — Architecture Decision

Only one application with a few hundred series and 30-day retention exists. Should you mandate deploying Mimir Kafka, Thanos Compactor, and multiple Store Gateways?

**Answer:** **no**. A single Prometheus server with proper disk/retention/backups can be simpler and more reliable. Distributed architectures should solve **concrete requirements**, not add complexity for popular product names.

## 39. Checklist for Designing, Deploying, and Operating a Long-Term Backend

### A. Requirements and Architecture

- [ ] Verified a concrete reason for a long-term backend rather than just expanding local retention.
- [ ] Separated **HA scraping**, **HA ingestion**, **HA querying**, **long-term durability**, and **backup/DR**.
- [ ] Selected the right ingestion path: **Sidecar block shipping** vs. **`remote_write` receiver**.
- [ ] Avoided running two ingest paths for the same logical metric stream without an ownership/dedup contract.
- [ ] Recognized Thanos Sidecar runs near the source, while Mimir/Receive are backend receivers with distinct semantics.
- [ ] Decided which Query API/Grafana datasource is authoritative.
- [ ] Mapped failure domains across scrapers, WAN, receivers/Kafka, buckets, queries, rulers, and Alertmanager.
- [ ] Understood backend query compatibility does not guarantee **identical TSDB block formats**.
- [ ] Defined RPO, RTO, retention, and legal deletion targets for metric data.
- [ ] With Mimir 3.x, verified **ingest storage vs. classic** before deploying or describing write ACKs.
- [ ] With VictoriaMetrics or alternatives, tested protocols, tenant paths, and PromQL/MetricsQL semantics.

### B. Prometheus Sources and Data Labels

- [ ] Scrape targets are UP and raw samples valid on source Prometheus.
- [ ] Metric names/units/Counter/Gauge/Histogram contracts consistent across clusters.
- [ ] `cluster` identifies logical source; `replica` identifies HA scraper without merging independent clusters.
- [ ] `external_labels` verified on outbound/backend rather than inferred from local queries.
- [ ] Avoided `user_id`, `request_id`, raw URL queries, or unbounded label values.
- [ ] Checked limits: active series, sample rates, label counts/lengths, histograms/exemplars, and OOO samples.
- [ ] Verified native histograms, UTF-8 labels/names, and protocol compatibility on both ends.
- [ ] HA replicas backed by real dedup policies, not merely sharing `cluster`.
- [ ] Avoided blindly dropping `instance/replica` to prevent double counting; checked collision risks.
- [ ] Recording/alerting rule ownership and evaluation intervals defined.

### C. Thanos Sidecar and Object Storage

- [ ] Prometheus local TSDB uses a persistent volume matching failure-domain needs.
- [ ] Sidecar can reach the Prometheus URL and expose StoreAPI gRPC.
- [ ] If uploading blocks, `--objstore.config-file` points to the right bucket/backend.
- [ ] `--storage.tsdb.min-block-duration` and `max-block-duration` follow Thanos recommendations for block shipping.
- [ ] Local retention exceeds potential shipper/object-store outages to handle upload backlogs.
- [ ] Sidecar has permissions to read TSDB blocks and write shipper metadata, with no second Prometheus writer on the volume.
- [ ] Metrics/logs alert on block upload delays and object-store errors.
- [ ] Bucket objects/metadata verified to hold valid completed blocks.
- [ ] Store Gateway discovers blocks with adequate index/cache/disk budgets.
- [ ] Compactor owner/compaction group free from competing concurrent jobs.
- [ ] Separate retention policies configured for raw/5m/1h resolutions, distinct from local TSDB retention.
- [ ] Understood downsampling can **increase bucket bytes**; main gain is faster long-range queries.
- [ ] Never manually delete blocks/delete marks or edit `meta.json` on errors without a recovery plan.

### D. Remote Write, Receive, and Mimir

- [ ] Sender `remote_write` endpoint/path/HTTP protocol confirmed with backend.
- [ ] Secure TLS/auth/tenant mapping and secret handling in place.
- [ ] If using multi-tenant Mimir, `X-Scope-OrgID` authenticated/enforced by a trusted gateway.
- [ ] Pending/retried/failed/succeeded remote-write samples and send freshness monitored.
- [ ] Understood retries are not instant loss, yet outages outlasting WAL recovery risk losing unsent samples.
- [ ] Receiver/Distributor quotas, shard capacity, networking, storage, and HTTP 4xx/5xx monitored.
- [ ] Mimir classic configured with appropriate RF/quorum/ingester WAL durability.
- [ ] Mimir ingest storage monitors Kafka partitioning/replication/retention and consumer lag.
- [ ] Recognized ingest-storage ACKs do not guarantee immediate queryability of recent samples.
- [ ] Verified reads across both recent ingesters and historical Store Gateways.
- [ ] If using Receive replication/hashring, tested node failures, tenant assignment, and write durability.
- [ ] Classic→ingest-storage migration has a dedicated rollout plan rather than flipping modes blindly without parity checks.

### E. Querying, Alerting, and Data Quality

- [ ] Querier/Query Frontend configured with proper concurrency, timeouts, caching, and max series limits.
- [ ] Explicit policy for **partial responses**; dashboards/alerts never report partial data as full KPIs silently.
- [ ] StoreAPI statuses, query warnings, historical availability, and query error rates monitored.
- [ ] Query/ingest HA dedup verified with two real replica sources and parity checks.
- [ ] Query-time dedup never confused with block/ingest replication or exactly-once delivery.
- [ ] Queries apply `rate` per Counter before `sum`; never average regional p95s or unweighted percentages.
- [ ] Data-freshness signals and expected inventory cover critical clusters/tenants/services.
- [ ] Missing series are not defaulted to zero when data might simply be missing.
- [ ] Ruler/Alertmanager placed properly, with evaluation failures and missed iterations monitored.
- [ ] Drill-down path exists from global dashboards down to regional/raw sources for debugging.
- [ ] Long-range queries beyond local Prometheus retention tested against real historical blocks.
- [ ] Downsampled vs. raw resolutions validated for SLO/quantile accuracy.

### F. Security, Cost, and Historical Data

- [ ] Prometheus admin, Thanos StoreAPI gRPC, and MinIO S3 endpoints are never exposed publicly without auth.
- [ ] TLS/mTLS/gateway auth and least-privilege IAM cover object store and read/write paths.
- [ ] Credentials reside in secrets managers/workload identity, never committed to Git.
- [ ] Object-store versioning/replication/backups and bucket lifecycle rules align with Compactor retention.
- [ ] Budget accounts for object-store bytes, API requests, egress, caches, scratch disks, and replication.
- [ ] "Bucket holds data" is never mistaken for "tested point-in-time restore backups."
- [ ] Upgrade/compatibility tested across Prometheus TSDB chunk formats and Thanos/Mimir versions.
- [ ] Capacity planned by series × scrape interval × retention plus burst/churn headroom.
- [ ] Canary rollout, query cutover/rollback plan, and migration/backfill procedures documented.
- [ ] Never test deleting/rewriting production buckets or WALs for a lab exercise.

### G. Lab Completion Criteria

- [ ] `docker compose config` and `promtool check config` PASS in the learner environment.
- [ ] Demo exporter shows UP in local Prometheus scrapes.
- [ ] Local Prometheus Query API exposes Counter and Gauge.
- [ ] Thanos Query returns recent samples via Sidecar StoreAPI.
- [ ] Bucket `thanos` created properly with local-lab-only MinIO credentials.
- [ ] Empty MinIO bucket during the first minutes understood as **normal**.
- [ ] Once eligible blocks ship, objects, shipper metrics, and Store Gateway metadata checked.
- [ ] Compactor runs only under the explicit `historical` profile in the lab.
- [ ] Sidecar down vs. Store Gateway down observed to impact **different** query horizons (recent vs. historical).
- [ ] HA dedup is not claimed tested since the default lab runs one scraper.
- [ ] All published host ports bind loopback, volumes stay isolated, and no real data is deleted.
- [ ] Observations/caveats recorded if the lab did not run long enough to generate historical blocks.

## 40. Official Docs, Closing the Lab, and Principles to Remember

### Thanos Documentation

- **Thanos — Getting Started / Components:** https://thanos.io/tip/thanos/getting-started.md/
- **Thanos — Sidecar:** https://thanos.io/tip/components/sidecar.md/
- **Thanos — Receive:** https://thanos.io/tip/components/receive.md/
- **Thanos — Store Gateway:** https://thanos.io/tip/components/store.md/
- **Thanos — Query (Querier, dedup, partial-response):** https://thanos.io/tip/components/query.md/
- **Thanos — Compactor/retention/downsampling:** https://thanos.io/tip/components/compact.md/
- **Thanos — Query Frontend:** https://thanos.io/tip/components/query-frontend.md/
- **Thanos — Object Storage & Data Format:** https://thanos.io/tip/thanos/storage.md/
- **Thanos — Design and architecture:** https://thanos.io/tip/thanos/design.md/

### Grafana Mimir Documentation

- **Grafana Mimir architecture / supported modes:** https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/
- **Mimir ingest storage architecture:** https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/about-ingest-storage-architecture/
- **Mimir classic architecture:** https://grafana.com/docs/mimir/latest/get-started/about-grafana-mimir-architecture/about-classic-architecture/
- **Mimir Distributor:** https://grafana.com/docs/mimir/latest/references/architecture/components/distributor/
- **Mimir Ingester:** https://grafana.com/docs/mimir/latest/references/architecture/components/ingester/
- **Mimir Kafka backend:** https://grafana.com/docs/mimir/latest/configure/configure-kafka-backend/
- **Mimir configuration parameters:** https://grafana.com/docs/mimir/latest/configure/configuration-parameters/
- **Mimir migration classic → ingest storage:** https://grafana.com/docs/mimir/latest/set-up/migrate/migrate-ingest-storage/

### Prometheus and Compatible Backends

- **Prometheus storage/TSDB:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus remote write configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus remote write tuning:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Remote Write 1.0 spec:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote Write 2.0 spec:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **PromQL functions/histograms:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **VictoriaMetrics Prometheus integration:** https://docs.victoriametrics.com/victoriametrics/integrations/prometheus/

### Why Read Version-Specific Documentation?

Thanos releases can change CLI flags, chunk encodings, dedup algorithms, and backend compatibility. Mimir 3.0+ uses Kafka-based ingest storage with operational requirements differing from classic. VictoriaMetrics uses distinct endpoints/tenant paths. Therefore, **never copy a Compose file or config snippet from an older release onto a newer cluster without verifying schemas, images, migrations, and feature support**.

### Stopping the Lab While Preserving Volumes

Inside `prometheus-thanos-longterm-lab`:

```bash
docker compose down
```

This stops/removes containers and networks while preserving **named volumes** by default. Prometheus raw TSDB, MinIO objects, and caches persist across restarts. To start completely fresh, use a **new Compose project/volumes** or clean up **strictly lab-owned volumes**; never run `docker compose down --volumes` in production or projects holding unauthorized data.

### Summary of 10 Principles

1. **A healthy Prometheus does not equal HA/durable long-term storage.**
2. **Thanos Sidecar reads recent data from Prometheus and uploads completed TSDB blocks**; it does not upload individual samples on scrape.
3. **Thanos Receive/Mimir `remote_write`** is a distinct ingest pipeline with its own queue/WAL/quorum/Kafka semantics.
4. **Store Gateway reads historical object-store blocks; Querier executes PromQL and can deduplicate logical HA replicas.**
5. **Object-store compaction/retention and local Prometheus retention are independent policies.**
6. **Mimir 3.x ingest storage uses Kafka** to decouple write and read paths; classic differs in ACK/quorum semantics.
7. **"Prometheus-compatible" does not guarantee identical TSDB formats, remote-read protocols, or every PromQL edge case.**
8. **External labels, tenant auth, and HA dedup must be verified contracts.**
9. **Partial responses keep dashboards populated yet distort global metrics if a store/cluster is missing.**
10. **Historical completeness, freshness, query correctness, and disaster recovery must be proven with real evidence, not readiness endpoints alone.**

**Conclusion:** **Thanos, Grafana Mimir, and Prometheus-compatible backends** scale metrics architectures beyond a single local TSDB, yet each makes distinct architectural trade-offs. Thanos offers **Sidecar → object storage → Store Gateway/Querier** alongside Receive for remote-write ingest; Mimir provides distributed ingestion, per-tenant limits, query frontends, and Kafka-based ingest storage since 3.0, while VictoriaMetrics uses its own storage/query architecture. **Long-term storage does not automatically solve HA scraping, dedup, multi-tenancy, RPO/RTO, or data completeness.** Reliable design starts with **source labels and metric semantics**, selects **one authoritative ingest path**, monitors pending/backlog/upload lag, protects object storage, observes Compactor/Store Gateway/Querier, and tests **both recent and historical queries**. When a component or region disappears, the system must **explicitly surface incomplete data** rather than disguising an observability outage behind falsely green metrics.
