# Failure Domain Design, Missing Data, and Query Availability When a Component Fails

## 1. Scenario: Grafana Is Still Green, Yet a Region of Data Has Disappeared

An organization runs the `checkout`, `payment`, and `inventory` services across two availability zones (AZs). Each Prometheus scrapes metrics, writes to local WAL/TSDB, and sends remote write to a long-term storage backend. Grafana queries the centralized backend to display request rate, error ratio, and p95 latency, while Alertmanager receives alerts from the rule evaluators.

During an incident:

- The node hosting Prometheus A fails, while Prometheus B keeps running.
- One StoreAPI/Store Gateway becomes unreachable, even though part of the history still resides in another backend.
- The Grafana dashboard still returns HTTP 200 with the remaining data series.
- A query `sum(rate(http_requests_total[5m]))` drops abruptly, making it look as if traffic fell by half.
- On-call operators cannot tell whether the system truly has fewer requests or **a data domain has vanished from the answer**.

This is not merely an exporter or PromQL bug. It is a problem of **failure domain design**, **missing/incomplete data**, and **query availability when a component fails**.

This lesson belongs to the **HA and Scalability** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Its content directly connects knowledge of scraping, service discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, cardinality, and remote storage.

### Learning Objectives

After this lesson, you will be able to:

1. Identify failure domains across process, node, disk, AZ, region, network, control plane, receiver, and object storage.
2. Distinguish **scrape availability**, **sample completeness**, **freshness**, **query availability**, and **notification delivery**.
3. Design a Prometheus pair that scrapes the same targets, has independent TSDBs, uses consistent replica labels, and is monitored from outside the pair.
4. Understand when a load balancer, Thanos Query, Mimir, or Alertmanager actually provides redundancy for a failed component.
5. Distinguish a **partial response** returning incomplete data from a **query error** signaling that completeness cannot be guaranteed.
6. Correctly interpret `up=0`, absent series, stale series, samples not yet arrived at remote storage, and backend query errors.
7. Use PromQL to detect missing targets/series while avoiding turning "No data" into a fake zero.
8. Analyze HA deduplication/failover, gaps during replica switches, and double-counting risks.
9. Provision capacity, WAL retention, queue backlog, and query concurrency for situations where only one replica remains.
10. Build an incident matrix, runbook, test suite, and acceptance criteria grounded in realistic RPO/RTO/SLO targets.

## 2. Distinguishing Five Concepts Often Lumped Together as "Prometheus Is Alive"

| Concept | The Right Question | Can It Be Healthy When the Others Fail? |
| --- | --- | --- |
| **Scrape availability** | Is a process still sending HTTP scrapes to all required targets? | Yes; the query frontend may be down |
| **Ingestion durability** | Are scraped samples durably written locally/remotely? | Yes; Grafana may be unreachable |
| **Completeness** | Are all required services/shards/replicas contributing complete data? | Not necessarily; a 200 query may only be partial |
| **Freshness** | How long ago did the newest sample arrive at the query point? | Can be delayed even when historical data is complete |
| **Query availability** | Does the PromQL API return responses within SLO? | May return missing series or return errors |
| **Notification availability** | Are critical alerts evaluated and delivered to on-call engineers? | Can fail independently of PromQL dashboards |

Therefore, a check such as:

~~~text
GET /-/ready -> HTTP 200
~~~

only proves that **one endpoint reports ready according to its own semantics**. It does not replace checks for scrape coverage, end-to-end samples, completeness, remote freshness, or Alertmanager delivery.

### 2.1. Example Distinguishing Missing Data from Latency

~~~text
10:00  Checkout generates 10,000 requests/minute
10:01  Prometheus A scrapes and writes completely
10:01  Prometheus B still scrapes, but the remote receiver fails
10:02  The remote backend has not ingested B yet
10:02  Querying A shows the data; querying remote may be delayed or incomplete
10:04  Receiver recovers; B catches up by sending buffered samples if WAL still retains them
~~~

**Transmission delay** can create temporary gaps in remote queries; after catch-up, historical samples reappear at their original timestamps. **True data loss** occurs if samples were never scraped, if the WAL/queue can no longer replay them, or if they were dropped due to a permanent failure.

### 2.2. Correct Results Matter More Than Status Codes

A query API can:

- Return `200` with complete data.
- Return `200` with **partial data** accompanied by a `warnings` field depending on the backend/policy.
- Return an error/timeout when it cannot guarantee a complete read.
- Return a valid empty vector when the metric is genuinely absent.
- Return **stale** data while ingestion is lagging.

Do not treat "HTTP 200 + valid JSON" as the sole definition of success. For SLOs that calculate error budgets, missing data can be more dangerous than an explicit query error.

## 3. Architecture Diagram: Separating the Write Path, Read Path, and Alert Path

~~~mermaid
flowchart TB
    subgraph AZ1["AZ 1"]
      PA["Prometheus A<br/>Scrape + Local TSDB A"]
      PCA["Sidecar / remote sender A"]
      PA --> PCA
    end
    subgraph AZ2["AZ 2"]
      PB["Prometheus B<br/>Scrape + Local TSDB B"]
      PCB["Sidecar / remote sender B"]
      PB --> PCB
    end
    T["Shared Exporters / Targets"] -->|"Independent scrape"| PA
    T -->|"Independent scrape"| PB
    PCA --> R["Remote receiver / Thanos StoreAPI"]
    PCB --> R
    R --> S["Ingester / Object storage<br/>Long-term TSDB"]
    PA --> AM["Alertmanager HA peers"]
    PB --> AM
    R --> Q["Query API / Frontend<br/>Thanos Query or Mimir"]
    S --> Q
    Q --> G["Grafana / Consumers"]
    O["Independent monitoring"] --> PA
    O --> PB
    O --> R
    O --> Q
    O --> AM
~~~

The diagram intentionally places components along **logical paths**, without claiming that Thanos Sidecar and Mimir `remote_write` coexist in the same deployment. You can choose either a Thanos or Mimir architecture with different ingestion/query paths; verify against the actual product in use.

### 3.1. Write Path: Goal Is Preserving Samples

~~~text
Exporter -> Prometheus scrape -> local WAL/TSDB
         -> remote_write / Sidecar
         -> receiver/ingester
         -> blocks/object storage (depending on backend)
~~~

Components can fail independently:

- The target is healthy, but Prometheus fails to scrape it.
- Prometheus scrapes cleanly, but the local disk is full.
- Local TSDB still holds samples, but remote write has a backlog.
- The remote receiver accepts data, but object storage encounters an error.
- Ingestion is healthy, but the query frontend cannot return data.

### 3.2. Read Path: Goal Is Returning Complete Data on Time

~~~text
Grafana/PromQL
    -> Load balancer / query frontend
    -> Query engine / Querier
    -> Recent ingesters and/or StoreAPI/Store Gateway
    -> TSDB chunks/blocks/object storage
~~~

A query is only available when the dependencies **needed for the queried time range** can serve data. For example, a query covering the recent window may need ingesters/sidecars; a query from a week ago may need object storage + Store Gateway.

### 3.3. Alert Path: Not Identical to Grafana

~~~text
Rule evaluator(s) -> Alerts -> Alertmanager HA -> Notification receiver
~~~

A Grafana dashboard failing to query does not necessarily stop local Prometheus instances from evaluating alerts. Conversely, healthy queries do not prove that Alertmanager, webhooks, email/SMS, or paging providers are ready.

With Agent Mode, **the Agent does not evaluate alerting/recording rules itself**; you need a rule evaluator elsewhere. This is a failure domain to account for if choosing Agent for edge collection.

## 4. Mapping Failure Domains Instead of Just Counting Pods

A failure domain is a set of components that can **fail simultaneously from a single root cause**. Two replicas do not provide meaningful HA if they share a critical failure domain.

### 4.1. Failure Domain Hierarchy

~~~mermaid
flowchart TD
    REG["Region"] --> AZA["AZ A"]
    REG --> AZB["AZ B"]
    AZA --> NA["Node A"]
    AZA --> NX["Node X"]
    AZB --> NB["Node B"]
    AZB --> NY["Node Y"]
    NA --> PA["Prometheus A + PV A"]
    NB --> PB["Prometheus B + PV B"]
    PA --> CL["Shared dependencies:<br/>Kubernetes API, DNS, Network egress,<br/>Credentials, query backend, object storage"]
    PB --> CL
~~~

Merely placing Pods on two separate nodes does not eliminate the shared dependencies underneath.

| Failure Domain | Examples of Shared Causes | Design Mitigations |
| --- | --- | --- |
| Process | Bug, OOM, crash, bad flag | Two independent processes; readiness checks, staged rollouts |
| Node/VM | Kernel panic, disk controller, host networking | Replicas on different nodes, resource requests/limits |
| Persistent disk/PV | I/O error, volume detach, corruption | Separate TSDB volumes, backups/snapshots |
| AZ/rack | Power/network failure | Replicas in different AZs if target reachability aligns |
| Region | Regional outage | Multi-region collectors/query/receivers per RPO |
| Network gateway/egress | NAT, DNS, firewall, proxy down | Independent network paths or failover |
| Control plane/discovery | Kubernetes API, Consul, `file_sd` source failure | Cache/retry, target inventory monitoring |
| Credential/identity | Token/cert expires on both replicas | Staggered rotation, expiry monitoring |
| Software/config | Same bad rule/relabel pushed to both | Canary, schema tests, staged rollout |
| Remote receiver | Ingestion quota, 429/503, ingester crash | Replicated backend, capacity headroom, buffering |
| Read frontend | Query gateway/Querier down | Multiple replicas, LB health/readiness |
| Object storage | Bucket unavailable, permissions, consistency | HA/object storage SLO, retry, backup/recovery |
| Alertmanager/paging | Gossip partition, downstream notifier outage | HA peers, external notification checks |

### 4.2. Shared Dependencies Can Nullify HA

For example, A and B run on two different nodes, yet:

~~~text
A -> same NAT gateway -> exporters/remote receiver
B -> same NAT gateway -> exporters/remote receiver
~~~

If the gateway dies, both may stop scraping or remote writing. You must map the **actual traffic path**: Pod-to-Pod, cross-AZ ingress, service mesh sidecar, NetworkPolicy, DNS resolver, and load balancer.

Two machines on separate nodes that share **the same expired credentials** can also be rejected by every target or receiver at the same time.

### 4.3. "Different AZs" Is Not Enough If Targets Are Only Reachable From One AZ

Prometheus B in AZ2 must be able to reach **the exact same set of targets** as A in AZ1, or you need a region-appropriate collection/dedup design. If a network policy blocks B from scraping AZ1 targets, B is not an HA replica of A.

The ideal design depends on your SLO:

- **Cross-AZ replicated scrape:** each replica reaches every target.
- **Local per-AZ scrape + per-AZ replication:** suitable when network failures must be isolated, though global querying/sharding must be handled carefully.
- **Regional independence:** separate regions have their own receivers/queriers when surviving a regional outage is required.

There is no single optimal topology for every system; what matters is **keeping coverage, labels, RPO, and failure domains explicit**.

## 5. Defining SLOs When a Component Fails

### 5.1. RPO, RTO, and Completeness

- **RPO (Recovery Point Objective):** the maximum amount of data or historical time window that is acceptable to lose during recovery.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore functionality.
- **Query availability SLO:** the percentage of required queries that return policy-compliant results within the deadline.
- **Freshness SLO:** the maximum age of the newest data while the system is still collecting.
- **Completeness SLO:** the percentage of required data sources/shards/time ranges present in the result.
- **Notification SLO:** critical alerts must reach on-call engineers within the time bound.

Do not measure RPO using `up{job="prometheus"}`. A healthy Prometheus may still fail to receive samples from some targets, or the remote receiver may not store enough.

### 5.2. Illustrative Target Table

| Need | Hypothetical Target | What to Measure |
| --- | --- | --- |
| Detect a dead scraper | Within 60 seconds | Independent monitor scraping both replicas |
| Maintain collection when A dies | B continues scraping every 15 seconds | Target coverage and `up` on B |
| Current SLI queries | Complete results within 10 seconds | Query API latency + completeness |
| New data reaches backend | Delay no more than 2 minutes | Last-sent/ingested sample timestamp |
| Missing data during failover | No more than one scrape interval (if architecture supports it) | Raw per-replica queries and dedup |
| Production alerts | Page within 3 minutes | End-to-end synthetic alert/pager checks |
| Backend loses one store | Clear query error or partial with warning | Partial-response policy and warnings |

**All thresholds in this table are examples**, not defaults or guarantees of Prometheus, Thanos, or Mimir. Choose thresholds based on business risk, actual latency, and system capabilities.

### 5.3. Never Collapse Query SLO Into "API 200 Rate"

If a query returns 200 while silently dropping 20% of instances with no visible warning, it meets HTTP availability while failing **semantic completeness**.

Conversely, returning an explicit 503 may fit a "fail closed" policy for financial reporting or error-budget calculations, because incomplete numbers can lead to seriously flawed decisions. On an incident-investigation dashboard, **partial data with a clear warning** may be more useful than a blank screen. Policy must be chosen by the owners who consume the data.

## 6. Two Prometheuses Scraping the Same Targets: Collector Redundancy, Not Everything Redundant

### 6.1. No Leader/Follower, No Splitting Targets in Half

A true replicated-scraping HA pair:

~~~text
Exporter a,b,c  --> Prometheus A (TSDB A)
Exporter a,b,c  --> Prometheus B (TSDB B)
~~~

Both scrape **independently and concurrently on their own schedules**. When A dies, B **needs no takeover command**, because B already holds the prior series of samples.

By contrast:

~~~text
Exporter a,b --> A
Exporter c,d --> B
~~~

is **sharding**, not HA for the four targets. To achieve HA with two shards, you need two replicas **per shard**.

### 6.2. One TSDB per Prometheus

The two replicas must never share a writable `--storage.tsdb.path`. Each process owns its own local WAL, Head, chunks, and blocks:

~~~text
prom-a: /var/lib/prometheus -> Disk/PVC A
prom-b: /var/lib/prometheus -> Disk/PVC B
~~~

Using the same path string inside two Pods/VMs is valid **if the backing volumes are different**. Do not share an NFS/EFS or RWX shared directory for two processes to write concurrently. Local TSDB is single-writer, not a distributed shared database.

### 6.3. External Labels and Replica Identity

Example for **Thanos**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-a
    replica: prom-a
~~~

Instance B changes only `replica: prom-b` and keeps `cluster: production-a`. External labels are attached when communicating externally (remote write, federation, Alertmanager); they **do not automatically become labels on every sample when querying the local TSDB directly**.

With the **Mimir HA tracker**, the default replica label is `__replica__` and the default cluster label is `cluster`, which can be overridden on the backend. Mimir example:

~~~yaml
global:
  external_labels:
    cluster: production-a
    __replica__: prom-b
~~~

Label names and values must match the backend; do not copy both example configs at once and create label conflicts.

### 6.4. Both Members of a Pair Can Still Fail Together

Even if A and B are healthy, if the same `relabel_configs` accidentally drops a namespace or the same rule references the wrong metric name, both **lose the signal together**. Therefore, HA also requires:

- Configuration generated from a controlled source but rolled out via canary.
- Validation of configs/rules and target inventory.
- Monitoring `prometheus_config_last_reload_successful` on both A and B.
- Comparing target identities, not just comparing `count(up)`.
- Detecting metric families that vanish after an instrumentation release.

### 6.5. When One Replica Is Down, Queries to the Survivor Must Be Designed

A load balancer in front of A/B can pick B when A is down, but it **does not merge the histories of A and B**. Only Thanos Query or a remote backend with proper HA deduplication can unify two sources according to replica semantics.

A local replica does not automatically copy missing blocks from B back to A after A restarts. When you want to view the entire period during which A was down, you must query B or the HA query/remote-storage layer that holds B's data.

## 7. When a Component Fails, Which Path Do Queries Take?

### 7.1. Grafana Querying One Prometheus Directly

~~~text
Grafana -> Prometheus A -> local TSDB A
~~~

Pros: simple, easy to inspect. Cons: when A goes down, the datasource is lost even though Prometheus B is still scraping. Using B requires switching datasources or adding an HA endpoint/query layer.

### 7.2. Load Balancer Selecting One of Two Prometheuses

~~~text
Grafana -> Load balancer -> Prometheus A or B
~~~

An LB can route HTTP queries to the surviving instance, but:

- Each request reads only **one TSDB**.
- It does not merge samples from A and B to fill historical gaps.
- Panels may shift slightly when consecutive HTTP requests hit two servers with offset scrape schedules.
- The LB itself needs HA and health checks so it does not become a single point of failure.

This provides **endpoint redundancy**, not **HA data merging**.

### 7.3. Thanos Query Merging StoreAPIs

~~~mermaid
flowchart LR
    G["Grafana"] --> Q["Thanos Querier"]
    Q --> SA["Sidecar A / TSDB A"]
    Q --> SB["Sidecar B / TSDB B"]
    Q --> SG["Store Gateway"]
    SG --> OS["Object storage"]
~~~

Thanos Querier calls StoreAPI endpoints to fetch the samples needed for PromQL. When Sidecar A fails, Query can use Sidecar B if B has the data and the query/timeout/replica-dedup settings permit it.

When a Store Gateway fails, **historical** data residing in blocks served through that gateway may become unreadable, even while recent data via sidecars remains available. You must therefore monitor both **StoreAPI availability** and **completeness by time range**.

### 7.4. Grafana Mimir Has a Different Read Path

~~~mermaid
flowchart LR
    PA["Prometheus replicas"] --> D["Distributors / HA tracker"]
    D --> I["Ingesters / recent samples"]
    I --> OBJ["Object storage blocks"]
    OBJ --> SG["Store Gateways"]
    I --> Q["Querier"]
    SG --> Q
    G["Grafana"] --> F["Query Frontend"]
    F --> QS["Query Scheduler"]
    QS --> Q
    Q --> F
~~~

Roles:

- **Distributor/Ingester:** writes new data and serves recent samples.
- **Store Gateway:** reads persisted blocks from object storage.
- **Querier:** retrieves recent/historical samples and executes PromQL.
- **Query Frontend/Scheduler:** receives, splits, and schedules query requests depending on the deployment.

A Store Gateway failure can break **historical** queries while queries for the last few minutes continue working via ingesters. If an ingester or the ring fails, recent data queries or ingestion can be impacted depending on replication factor and backend state.

Current Mimir documentation describes the Querier checking that **expected blocks** have been completely fetched from Store Gateways; if blocks are still missing after retries, **the query fails** to protect accuracy. Do not assume Mimir shares the same partial-response behavior as Thanos.

### 7.5. Read-Path Matrix

| Failed Component | What May Still Work | Risk to Queries |
| --- | --- | --- |
| Prometheus A | Local B, Sidecar B, remote data | Clients pointing only to A will fail |
| LB node | A/B still scrape | Query ingress unreachable |
| Single Thanos Querier | Sidecars/Store Gateway still healthy | Query API down |
| Thanos Sidecar A | Sidecar B | Can use B's data if HA dedup and query policy align |
| Thanos Store Gateway | Recent sidecars, other stores | Historical queries incomplete or erroring |
| Mimir Query Frontend | Ingest/write path may be healthy | Query requests fail without frontend HA |
| Mimir Store Gateway shard | Recent queries may be healthy | Historical consistency checks may fail |
| Mimir Ingester | Historical blocks may remain | Ingest/recent queries depend on ring and replication |
| Object storage | Recent samples may remain in ingester/sidecar | Old block queries, compaction, and uploads fail |
| Shared tenant/auth component | Local TSDB remains | Remote queries/writes may fail completely |

Every **"may"** depends on routing, replica counts, timeouts, storage state, and version. No mechanism guarantees that every query remains accurate when any arbitrary component fails.

## 8. Partial Responses and Skewed Results When One Store Is Missing

### 8.1. A Query Returning a Number Might Be Missing an Entire Zone

Suppose the expression:

~~~promql
sum(
  rate(http_requests_total{job=~"checkout|payment|inventory"}[5m])
)
~~~

fetches data from three Stores:

~~~text
Store A: checkout -> 1,000 requests/s
Store B: payment  -> timeout
Store C: inventory -> 500 requests/s
~~~

If the query skips Store B, it may return **1,500 requests/s** even though real traffic is **2,200 requests/s**. A green chart showing a sharp traffic drop does not prove the application lost customers; the observability system may have just lost a data domain.

### 8.2. Thanos Has Partial-Response Policies

Thanos Query documentation defines strategies:

- **abort:** treats failures of required Stores as query errors, refusing to return a potentially incomplete result.
- **warn:** returns whatever could be queried along with warnings; prioritizes availability over completeness guarantees.

The Thanos API also exposes options such as:

~~~text
partial_response=true
partial_response=false
~~~

and `PartialResponseStrategy` in StoreAPI/QueryAPI. Flag names and defaults can change across versions; check actual startup flags and request parameters.

This is a **correctness vs. availability tradeoff**, not a UI display preference. For error-budget reports, revenue KPIs, or billing, returning an error can be safer than an incomplete number that looks valid.

### 8.3. Example Partial Response

An **illustrative JSON example, not a literal standard warning**:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "A StoreAPI timeout occurred; results may be incomplete"
  ]
}
~~~

When partial responses are enabled, the backend can return HTTP 200 with `warnings`. However, **not every warning means data was missing**; a failing Store might not have held any series relevant to the query.

What to do:

1. Inspect `warnings` and backend status.
2. Check StoreAPI health, endpoints, and time ranges.
3. Identify the exact unresponsive Store/shard/region.
4. Do not present partial results as a complete SLO measurement.
5. Keep a raw/backup verification path when numbers deviate significantly.

### 8.4. Mimir Prioritizes Checking Block Completeness for Historical Queries

According to Mimir Querier documentation, requests to Store Gateways include the list of block IDs to read; responses verify which blocks were actually fetched. If blocks are still missing after retries, the query **fails** rather than silently returning incomplete data.

Note that this does **not** mean every failure at every Mimir layer is detected by a single mechanism. You still need to monitor ingestion delays, missing live targets, and tenant misconfigurations beyond block completeness.

### 8.5. Choosing a Strategy by Consumer

| Consumer | Recommended Priority | Why? |
| --- | --- | --- |
| Incident investigation dashboard | Can allow partial, but warnings must be clearly visible | Partial visibility remains useful during a Store outage |
| Official SLO / error budget | Fail closed or enforce completeness guards | Avoid recording false numbers as complete |
| Billing / reconciliation | Explicit error when required sources are missing | Undercounted numbers have financial consequences |
| Cluster-wide error rate / latency alert | Require complete shards and required labels | Missing inputs cause false negatives/positives |
| Single-service debugging | Partial acceptable if that service is proven complete | A failing unrelated Store may not affect it |

**Do not apply a single policy to all consumers.** Explicitly document what "query success" means in your monitoring system's SLO.

### 8.6. Zero-Fill Can Mask Read-Path Failures

For example:

~~~promql
sum(rate(http_requests_total[5m])) or vector(0)
~~~

produces 0 when no series are present. If the reason no series are returned is that **all Stores are unreachable**, users see 0 requests/s and can completely misread the situation.

Only use a zero fallback when the metric is clearly defined as "absent means zero", data-source presence is verified, and no-data/errors/warnings are not hidden.

## 9. HA Deduplication Differs Between Thanos and Mimir

### 9.1. Two Scrapers Do Not Share Identical Timestamps

For example:

~~~text
Prometheus A: 10:00:00, 10:00:15, 10:00:30
Prometheus B: 10:00:06, 10:00:21, 10:00:36
~~~

Both scrape the same target, but they do not need to align to the millisecond. When A dies at 10:00:31, B still captures the 10:00:36 sample, provided B can reach the target.

### 9.2. Thanos Query Deduplicates at Read Time

A pair of series:

~~~text
http_requests_total{cluster="prod",replica="a",instance="checkout-a"}
http_requests_total{cluster="prod",replica="b",instance="checkout-a"}
~~~

can be treated as **one logical series** when Thanos Querier is configured with `--query.replica-label=replica` and deduplication is enabled.

Do not run:

~~~promql
sum without(replica) (rate(http_requests_total[5m]))
~~~

across two raw replica streams and call it deduplication: it **double-counts** traffic. Merging samples requires a deduplication engine that understands replica semantics.

Thanos also offers deduplication algorithms such as `penalty` and `chain`; how they handle gaps involves different tradeoffs and does not guarantee perfect sample-by-sample reconstruction.

### 9.3. Mimir HA Tracker Selects One Replica to Ingest

When the HA tracker is enabled for a tenant and receives the default `cluster` and `__replica__` labels, Mimir selects an elected replica; samples from the other replica are recognized as duplicates and **are not ingested as an independent stream** under the HA policy.

If the elected replica stops sending, the tracker switches to another replica after a timeout. Current Mimir documentation specifies a **30-second default**, which with a 15-second scrape interval can miss one scrape during failover. Recommending a `rate()` range of at least **4 × scrape interval** helps tolerate a missing sample around a switch (for example, 1 minute for a 15s scrape interval).

This is Mimir guidance, not a guarantee of zero data loss. You must measure actual elected-leader switches, remote lag, and SLI continuity.

### 9.4. The Two Deduplication Models Are Not Interchangeable

| Aspect | Thanos Query | Mimir HA Tracker |
| --- | --- | --- |
| Stage | Query / read time | Remote ingestion time |
| Both original copies | May both reside in different Stores | Backend elects one active replica |
| Replica labels | Query flag defines `replica` | Defaults to `cluster` and `__replica__` |
| One replica down | Query can read from the survivor | Tracker incurs a failover delay |
| Local scrape/TSDB | Both replicas still scrape/write | Both replicas still scrape/write |
| Risk | Partial queries, Store timeouts, label drift | Gap on leader switch, HA config drift |
| Testing | Query `dedup=false/true` and compare raw Stores | HA tracker metrics/leader and remote continuity |

Other backends have different designs. Never assume from "Prometheus HA pair" that every managed storage system automatically deduplicates.

### 9.5. Label Drift Breaks the Replica Concept

If A sees:

~~~text
up{job="checkout",instance="checkout-a:8080",cluster="prod",replica="a"}
~~~

while B sees:

~~~text
up{job="checkout",instance="10.1.2.3:8080",cluster="prod",replica="b"}
~~~

then the two streams **differ by more than just the replica label**. Query deduplication may fail to merge them, and a new series appears later instead of continuing the existing timeline.

You must synchronize scraping, discovery/relabeling, label mapping, and metric names. **Matching target counts do not prove matching target sets.**

### 9.6. Deduplication Cannot Fabricate Unscraped Samples

If neither A nor B can reach an exporter because of a shared network outage or a dead exporter, neither side produces valid samples. The query layer cannot predict metric values that were never collected.

HA increases the probability that at least one replica has data; it is not a way to reconstruct arbitrary history out of thin air.

## 10. Missing, Zero, Stale, Delayed, and Error Are Five Distinct States

### 10.1. Distinguishing the Semantics

| State | Example | What to Avoid |
| --- | --- | --- |
| **Zero** | Valid metric whose value is 0 | Do not treat as missing data |
| **Missing series** | Target dropped from discovery, metric not exposed | Do not automatically replace with 0 |
| **Stale** | Prometheus marks a series no longer present | Do not treat an old sample as current truth |
| **Delayed** | Samples still waiting in remote write | Do not conclude permanent loss |
| **Query error** | Querier, StoreAPI, tenant, or object storage error | Do not interpret as zero traffic |
| **Partial data** | Only a subset of Stores responded | Do not conclude the aggregate is complete |

An empty panel can stem from any of the six causes above as well as other query/syntax/label issues. Inspect **both the write path and the read path**, not just the PromQL return vector.

### 10.2. Staleness and Lookback

Prometheus instant vector selectors pick the most recent sample within the lookback window, **5 minutes by default**, unless changed via `--query.lookback-delta` or a query parameter.

When a target or series stops appearing, Prometheus can mark it **stale**, causing the series to stop being returned by instant queries after the marker even before five minutes have elapsed. Exporters providing client-generated timestamps can exhibit different semantics when metrics disappear.

Example:

~~~text
10:00:00 metric{instance="a"} = 100
10:00:15 metric{instance="a"} = 102
10:00:30 stale marker
10:01:00 instant query metric{instance="a"} -> empty
~~~

You cannot apply a blanket rule that "Prometheus always retains the last value for a full 5 minutes." Conversely, **range selectors** may still contain samples prior to the marker, allowing range functions to continue evaluating briefly; pay attention to window alignment.

### 10.3. `up=0` Does Not Detect Targets That Vanished

~~~promql
up{job="checkout"} == 0
~~~

only detects targets **still being scraped by Prometheus** whose scrape failed.

If `relabel_configs` drops a target or service discovery stops seeing it, Prometheus may **stop generating** `up` for that target altogether. An `up==0` rule can evaluate to empty and never fire while the target has quietly left monitoring.

### 10.4. `absent()` Detects Disappearance of an Entire Selector

~~~promql
absent(up{job="checkout"})
~~~

produces a result when **no** `up{job="checkout"}` series exists at evaluation time.

However, if a job has 30 instances and only one disappears, the expression stays empty because 29 instances remain. Detecting the loss of **a single** target requires a separate expected inventory or a target-specific selector.

### 10.5. `absent_over_time()` and Scrape Windows

~~~promql
absent_over_time(
  up{job="checkout",instance="checkout-a:8080"}[5m]
)
~~~

produces a result when there are no samples for the selector across the 5-minute window. It does **not** report scrape failures if `up=0` is still written on each scrape.

If the scrape interval is 60 seconds, a 30-second window will trigger scheduled false positives. Size the window based on scrape interval, jitter, timeouts, and SLO latency.

### 10.6. Expected-Target Inventory: How to Detect One Missing Instance

Suppose an independent system emits a metric:

~~~text
expected_scrape_target{job="checkout",instance="checkout-a:8080"} 1
expected_scrape_target{job="checkout",instance="checkout-b:8080"} 1
~~~

This is a **custom metric in this example**, not a Prometheus built-in. If the metric is collected over a sufficiently reliable monitoring path, you can find expected targets that are missing:

~~~promql
expected_scrape_target{job="checkout"}
unless on(job,instance)
up{job="checkout"}
~~~

Meaning: retain expected series for which no matching `job,instance` label set is found in `up`.

To distinguish targets that are still present but failing scrapes:

~~~promql
up{job="checkout"} == 0
~~~

And to check whether total target counts match expectations:

~~~promql
count by(job) (expected_scrape_target)
~~~

~~~promql
count by(job) (up)
~~~

Comparing counts is only a preliminary signal; **two different lists can have the same count**. Only an `unless` expression matching on identity labels identifies the exact missing instance.

### 10.7. Never Treat Zero-Fill as a Cure-All for No Data

Example:

~~~promql
sum(rate(payment_errors_total[5m])) or vector(0)
~~~

returns 0 when the left-hand expression is empty. Yet emptiness can mean the metric was never created, all targets are down, the receiver has not ingested it, a label filter is wrong, or the query is partial.

Only use a 0 fallback when there is **clear business semantics** that "no series means 0", paired with a coverage guard or a total-request metric showing that collection is still active. For SLOs and error budgets, prefer representing **Unknown/No data** explicitly.

### 10.8. Only Count Replica Streams When the Backend Has Not Deduplicated

In a query backend that still preserves raw A and B:

~~~promql
count without(replica) (up{job="checkout"})
~~~

can return 2 per logical target when both replica streams are present and differ only by `replica`. However, on **Mimir with HA deduplication enabled**, the backend may keep only one stream, so `count=1` is normal. On Thanos Query with dedup enabled, `count` can also return 1.

To measure HA **replica liveness**, it is better to use an independent monitoring Prometheus scraping A and B directly, or a raw backend with deduplication disabled in a debugging context.

### 10.9. Aggregating Incomplete Data Can Severely Distort Metrics

Suppose three services have request rates:

~~~text
checkout  = 700 req/s
payment   = 200 req/s
inventory = 100 req/s
True total = 1,000 req/s
~~~

If the Store holding `payment` goes down, a partial query returns 800 req/s. If total requests are used to compute an error ratio:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

missing series can shrink the numerator and denominator **disproportionately**, shifting the error ratio up or down independently of reality.

Do not try to fix this by swapping `sum` for `avg`; verify input series completeness, consult backup data, or fail closed.

## 11. Failure Matrix: Ingestion, Query, Alert Paths, and Sample-Loss Impact

| Incident | Local Scrape | Recent Query | Historical Query | Alerts | Risk of Missing Data |
| --- | --- | --- | --- | --- | --- |
| Prometheus A down, B healthy | B continues | Complete via B/HA query | B/remote per retention | B still evaluates | Gap in local A; global can use B |
| Both A and B down | Scraping stops | Missing new samples | Old blocks may still be readable | No rule evaluator in the pair | **Yes**, no samples created during outage |
| One target down | Both scrapers record `up=0` | Queries still run | History still readable | Target-down alerts can fire | App metrics from that target missing |
| Shared discovery drops target | Both scrapers lose target | Queries may return empty | Old history remains | `up==0` misses vanished target | **Yes**, target is not scraped |
| TSDB disk A full | B still scrapes | B has samples | A may error, B remains | B still runs rules | A fails to ingest; B can cover global view |
| Remote receiver 503 | A/B still scrape locally | Local queries work; remote delayed | Remote data depends on backend | Local rules can still fire | Possible loss if WAL loses replay window |
| Sidecar A failure | Local A still writes | Thanos can read B | Depends on Stores | Local rules still run | Queries may be incomplete if B is unreachable |
| Store Gateway failure | Scraping unchanged | Recent may remain | Part of history fails/incomplete | Depends on rule evaluator | Queries partial or erroring |
| Query frontend failure | Scraping may be normal | Unqueryable from clients | Unqueryable from clients | Local rules can still run | Underlying data may still be intact |
| Object storage failure | Local remains | Ingester/sidecar may remain | Historical queries impacted | Architecture-dependent | Not necessarily lost; may just be unavailable |
| Alertmanager cluster partition | Scraping unchanged | Queries unchanged | Queries unchanged | May send duplicate notifications | Does not imply sample loss |
| Shared DNS/credentials failure | A/B can both lose reachability | Both affected | Remote may fail | Downstream impacted | Can cause a correlated shared failure |

Do not treat this table as an absolute promise. Rows show **typical scenarios**; replication factor, query topology, RPO, network routes, and actual state retention determine the outcome.

### 11.1. Losing Prometheus A Differs From Losing an AZ

If Prometheus A fails while both A and B scrape targets across both AZs, B can maintain coverage. If **AZ A** goes down and the applications running there also go down, B will not generate request metrics for workloads that stopped running. In that case:

- Expected target counts may shift due to workload rescheduling.
- A missing target may lack `up` altogether rather than reporting `up=0`.
- Global SLI aggregates must account for service routing and traffic shifts.
- Pre-outage query data must remain available in remote/historical storage for investigation.

### 11.2. Surviving a Region Outage Takes More Than Two Pods

Two Prometheuses in different AZs **within the same region** can still be affected by a region-wide outage, a shared object storage bucket, tenant/key management, or a shared gateway.

If the organization requires surviving a region outage, design **independent regions** for the relevant layers: scraping, remote ingestion, querying, storage, alerting, and DNS failover. Do not say "Prometheus has two replicas" and assume multi-region HA.

## 12. Remote Write Outage: Local Data Exists, Yet Remote Queries Are Missing

### 12.1. WAL-Based Remote Write Is Not an Infinite Backlog

Prometheus server remote write typically reads the local WAL and feeds samples through shards/queues. When the receiver slows down or fails:

1. HTTP requests retry with backoff for recoverable errors.
2. Pending queues grow up to capacity.
3. The reader may pause reading WAL entries into shards because queues are full.
4. Local TSDB can still ingest as long as CPU and disk remain sufficient.
5. Backlog in the WAL continues growing beyond the in-memory pending queue.
6. When the WAL compacts/truncates, unsent samples that are too old **may lose the ability to replay automatically**.

Prometheus Remote Write Tuning documentation warns that a receiver outage **exceeding roughly two hours** can cause unsent samples to lose automatic replayability. This is not a minute-exact SLA and does not apply identically to every sender, Agent, or version.

### 12.2. 15-Day Local Retention Does Not Mean 15-Day Remote Backfill

A Prometheus server may retain local TSDB blocks for days, yet the sender **does not automatically scan all historical blocks** to resend old data once the WAL has been cleaned up.

Backfilling requires a backend-supported procedure that checks duplicates, out-of-order timestamps, label identity, tenants, and quotas. Never manually delete WAL files or copy TSDB blocks across products to patch a gap.

### 12.3. Three Types of Gaps in Remote Queries

| Type | Cause | When Backend Recovers |
| --- | --- | --- |
| **Never scraped** | All collectors down | No samples exist to replay |
| **Scraped, WAL intact** | Brief remote 503 and backlog still replayable | Can catch up with original timestamps |
| **Scraped, WAL gone** | Long outage / truncation / permanent failure | No automatic catch-up; requires separate backfill |
| **Backend has data, read path broken** | Querier / Store Gateway / query frontend failure | Queryable again once read path recovers |
| **Rejected by policy** | `write_relabel_configs` or `sample_age_limit` | Dropped data does not recover automatically |

### 12.4. Calculating Catch-Up Speed

Let:

~~~text
R_in  = new samples/s to send
R_out = samples/s sent successfully when receiver is healthy
B     = backlog of samples not yet acknowledged by receiver
~~~

If an outage of T seconds prevents the receiver from accepting samples:

~~~text
B ≈ R_in × T
~~~

After recovery:

~~~text
T_catch_up ≈ B / (R_out - R_in), if R_out > R_in
~~~

Example:

~~~text
R_in = 8,000 samples/s
20-minute outage -> B ≈ 8,000 × 1,200 = 9,600,000
R_out = 12,000 samples/s
Spare throughput = 4,000 samples/s
Catch-up ≈ 9,600,000 / 4,000 = 2,400s = 40 minutes
~~~

The receiver returning `200 OK` again **does not mean remote queries have immediately caught up**. If `R_out <= R_in`, the backlog never drains to zero. This is an estimation model that omits retries, metadata, histograms, timeouts, and WAL expiry.

### 12.5. Monitoring Pending Queue and Sent Lag

When these metrics are present in your Prometheus build:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Exact metric and label names depend on version. Timestamp lag must be read alongside incoming sample rate; if there are no new samples, the last-sent timestamp can stay frozen even when the receiver is healthy.

**Pending counts only enqueued samples**, which can plateau when the WAL reader blocks while total WAL backlog keeps growing.

### 12.6. Two HA Replicas Have Two Independent WALs and Backlogs

If both A and B remote-write to the same endpoint:

- A and B maintain **independent remote queues**.
- A may catch up faster than B.
- One replica may hit 401/auth errors while the other still returns 2xx, even though both scrape cleanly locally.
- The Mimir HA tracker elects a leader replica; differences in queue lag can influence when leader switches occur.
- A newly recovered sender may emit older samples; the receiver may enforce its own out-of-order or HA policy.

Therefore, measure per replica, per endpoint, and per tenant; never sum every `pending` queue onto one graph and declare global freshness.

## 13. Alerting When a Component Fails

### 13.1. Both Prometheuses Should Still Evaluate Rules

If A and B share the same alerting rules, when A fails B continues evaluating and sending alerts to Alertmanager. When a real target goes down, both servers can fire the same logical alert concurrently.

An external `replica` label can unintentionally make alerts look distinct. You can configure:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

This example assumes the HA replica label is `replica`; if using `__replica__` or another name, adjust the regex. Alert relabeling runs **after external labels are added and before sending to Alertmanager**. Drop only the label identifying the Prometheus instance, never labels like `cluster/service/instance/severity` that identify the incident.

### 13.2. Alertmanager HA Can Send Duplicates During a Partition

Alertmanager HA uses gossip to share silences and notification state. Alertmanager documentation explicitly specifies a **fail-open** design during network partitions: preferring duplicate alerts over missing a critical notification.

Configure each Prometheus to send to **all Alertmanager peers**, rather than through a load balancer picking one peer randomly. This improves notification redundancy; there is no exactly-once guarantee under every partition.

### 13.3. Local Alerting Can Survive Global Query Failure

Prometheus servers A and B evaluate alerts against **local TSDB**, so they do not need Thanos Querier to check `up{job="checkout"}` if the rule relies on local metrics. Even if Grafana and Thanos Query go down completely, local alerts can keep firing.

However, global alerts relying on data across multiple shards/regions and running on a central Ruler/Querier depend on that read path. When queries are partial or inputs are missing, SLO alerts can be inaccurate or fail to run.

**Do not conflate local target-availability alerts with global service SLO alerts** when their failure domains and data completeness guarantees differ.

### 13.4. External Monitor to Detect a Dead Prometheus

A Prometheus cannot alert on itself once its own process is dead. You need a third-party monitor or another Prometheus scraping HTTP `/metrics` on A and B:

~~~yaml
scrape_configs:
  - job_name: prometheus-ha
    scrape_interval: 15s
    static_configs:
      - targets: [prom-a:9090, prom-b:9090]
        labels:
          ha_group: production-a
~~~

And:

~~~promql
up{job="prometheus-ha"} == 0
~~~

If you rely on a failing remote backend to monitor the scraper pair, self-monitoring metrics can vanish right when needed; maintain an independent check path.

## 14. Monitoring HA From Multiple Vantage Points

### 14.1. Never Let a Failing System Be the Sole Source of Truth About Itself

If Grafana only queries Thanos Querier A, a failure in Querier A turns the entire dashboard to No data—even when every Prometheus and TSDB is healthy. If Querier health metrics are also ingested only through that broken path, on-call engineers lose diagnostic signals.

The design should include at least two layers:

- **Self-monitoring:** each Prometheus/Querier/Store/Alertmanager exposes `/metrics` and logs.
- **Independent vantage:** an external observer or separate monitoring cluster checks readiness, query canaries, expected targets, and notification flow.

The backup path does not need to store all metrics, but it must let you distinguish "app down" from "observability query path down."

### 14.2. Tier 1: Health of Each Individual Prometheus

Example queries on an independent monitor scraping Prometheus replicas:

~~~promql
up{job="prometheus-ha"} == 0
~~~

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(process_cpu_seconds_total[5m])
~~~

~~~promql
process_resident_memory_bytes
~~~

Depending on version, some self-metrics may differ in name or labels; verify on the actual `/metrics` endpoint. The key is **inspecting A and B separately** so HA deduplication does not hide an unhealthy instance.

### 14.3. Tier 2: Expected Target Coverage

On each Prometheus, check:

~~~promql
count by(job) (up{job=~"checkout|payment|inventory"})
~~~

and:

~~~promql
sum by(job) (up{job=~"checkout|payment|inventory"})
~~~

`count` counts targets still present; `sum(up)` counts targets with successful scrapes. Yet two different sets of targets can yield the same count; you must **compare label sets** (`job/instance/namespace/service`) against the actual expected inventory from discovery.

For instance, A sees `checkout-a,b,c` while B sees `checkout-a,b,x`. Both have `count=3`, yet coverage does not match.

### 14.4. Tier 3: Sent/Received Timestamps and Remote Backlog

On each sender:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

On the receiver, track ingestion rate, rejected samples, HA tracker leader, quotas, WAL/ring health, and received time ranges per backend. If the receiver is healthy while one sender stalls, global queries may still be complete because the backend uses the surviving replica. Even so, HA redundancy is reduced and should trigger a **degraded** alert.

### 14.5. Tier 4: Synthetic Query Canary

A simple query such as:

~~~promql
vector(1)
~~~

tests whether the PromQL API path and query engine respond, but **it does not prove StoreAPIs have data**. It reads no time series at all.

A better canary uses a synthetic test metric emitted regularly in every zone/tenant/shard, for example:

~~~text
observability_canary_timestamp_seconds{
  cluster="production-a",
  source_zone="zone-a"
} 1760000000
~~~

The number here is **illustrative**, not a live updated value. The real metric should expose the Unix seconds of the write or a heartbeat from a reliable source.

At the backend, you can check freshness:

~~~promql
time() - observability_canary_timestamp_seconds
~~~

Because this is a **source-emitted value**, ensure the exporter updates continuously, clocks are synchronized, and values are not improperly cached. If the metric disappears altogether, subtraction also returns empty—combine with `absent()` or an inventory check.

### 14.6. Tier 5: Query Completeness Against a Known Inventory

If the organization has three expected clusters:

~~~text
production-a
production-b
production-c
~~~

the expression:

~~~promql
count(count by(cluster) (
  observability_canary_timestamp_seconds
))
~~~

returns how many clusters currently have a canary present at query time. Expecting 3 works **only if** the canary is designed to emit one or more series per cluster and all of them must be present.

Do not rely solely on `count=3` if the list of expected clusters can change; one missing cluster plus one new cluster still gives `count=3`. Use a separate inventory to verify exact cluster names.

### 14.7. Monitoring Partial Warnings and Query Failures

Beyond API 5xx responses and timeouts, collect:

- Thanos Query warning and partial-response counts (if exported by the backend).
- StoreAPI endpoint health and unavailable Stores.
- Mimir Querier failed block-consistency requests and query frontend errors.
- Query latency percentiles and concurrent query saturation.
- Object storage errors/timeouts and bucket index latency.
- The percentage of canary queries returning all expected sources/series.
- Cache behavior right after backends recover (caches can delay chart updates temporarily).

Specific self-metric names vary by Thanos/Mimir version, so never copy an unverified metric name and assume it is standard across all deployments.

## 15. Preserving Query Availability: Capacity, Topology, and Security

### 15.1. When Only One Scraper Remains

With replicated scraping, both A and B **scrape all targets**. When A fails, B does not suddenly pick up additional targets, so B's scrape load stays roughly the same. However, B may have to absorb:

- All dashboard and API queries if a load balancer fails over to B.
- Heavy ad-hoc queries that were previously split between A and B.
- Rule evaluation and remote write that B was already performing.
- Increased incident/debugging query traffic during an outage.

Size B to handle **the full scrape workload** plus **the expected query surge when only one replica serves queries**. If global queries route through Thanos or Mimir, give the query pool its own HA rather than piling traffic directly onto B.

### 15.2. Query Frontends Also Need Multiple Replicas

Having two Prometheuses does not help when there is only **one Querier** or **one Query Frontend**. The API path needs HA at every stateful or routing tier:

~~~text
Grafana -> HA ingress/LB -> Query Frontend replicas
                        -> Query Scheduler/Querier pool
                        -> StoreAPIs/Ingester/Gateway replicas
                        -> Storage
~~~

When using Grafana Mimir, Query Frontend documentation recommends **at least two query-frontends** for higher availability; readiness reports OK once connected to at least one scheduler per component semantics. That does not prove all historical blocks are reachable.

Depending on your query SLO, separately test **a dead query frontend**, **a dead querier**, **a dead Store Gateway shard**, and **an object storage read failure**.

### 15.3. HA for Object Storage Differs From HA for Prometheus

Local Prometheus WAL survives process restarts, whereas long-term storage and historical queries depend on the object storage bucket and its access path. A broken bucket IAM/policy can block every Store Gateway and Compactor from reading or writing, even if they span multiple AZs.

Verify:

- Bucket/object storage availability SLO.
- IAM/service accounts and credential rotation.
- Prefix/tenant permissions and encryption keys.
- Block upload failures and compaction/downsampling backlogs.
- Object storage consistency guarantees and backend caching.
- Disaster recovery/backups in case a bucket is lost or deleted.
- Network egress routes from each AZ/region to storage.

Do not equate the number of Store Gateways with the number of **data replicas**; multiple gateways may simply cache and read from the same bucket, sharing a single failure domain.

### 15.4. Sharding Scales Capacity; HA Replicas Add Redundancy

~~~text
Replicated HA:
  Target set X -> prom-a + prom-b

Sharding without HA:
  X1 -> prom-0
  X2 -> prom-1

Sharding + HA:
  X1 -> prom-0a + prom-0b
  X2 -> prom-1a + prom-1b
~~~

To run two shards with HA, you need **4 Prometheuses** in the model above. With the Mimir HA tracker, each shard must use a **distinct HA group ID**, because two shards are not equivalent replicas. Sharing the same cluster HA ID can cause the receiver to mistake a different shard for a duplicate replica and drop legitimate samples.

### 15.5. Cardinality Is a Shared Failure Mode

If an application adds a dynamic `order_id` or `trace_id` label, both A and B suffer a series explosion simultaneously. This can:

- OOM both instances or fill both local TSDB disks.
- Swell remote write queues and backlogs.
- Increase query fan-out and Store Gateway CPU/cache pressure.
- Trigger HTTP 429 on both senders when receiver quotas kick in.
- Slow post-outage recovery because spare throughput shrinks.

HA does not solve unbounded labels. Fix instrumentation, bound label sets, disable unnecessary collectors, and design histogram buckets around your SLO.

### 15.6. Security and Tenant Failures Are System-Wide Failures

A `remote_write` configuration sharing an expired credential can cause both A and B to hit 401/403 at once. A tenant-routing mistake can send samples into the wrong tenant, leaving queries against the original tenant empty.

Check:

- Token/secret expiration, rotation, and rollback procedures.
- TLS CA/mTLS, proxies, DNS, and network policies.
- Tenant IDs/headers in remote write and query frontend.
- `external_labels` (`cluster`/`replica`) and collisions with application labels.
- Access controls on StoreAPI and Query API.
- Never placing secrets or sensitive IDs into metric labels or public logs.

An empty vector returned because of a **wrong tenant** must never be mistaken for zero application traffic.

## 16. Runbook: Query Returns Abnormally Low Numbers or Missing Region Data

### Phase 1 — Confirm Whether the Symptom Is Missing Data

Record:

~~~text
Time of incident:
Query expression:
Query interval/start/end/step:
Datasource URL / tenant:
Query response status:
Warnings / partial-response policy:
Expected services/clusters/shards:
Present services/clusters/shards:
Latest sample timestamp per source:
Business SLO affected:
~~~

Do not patch the query with `or vector(0)` before knowing the cause. Mark the panel **degraded/unknown** while results are incomplete.

### Phase 2 — Isolate Write Path vs. Read Path

Check in order:

1. Query **Prometheus A** and **Prometheus B** directly for the suspected missing targets.
2. Inspect `up`, `scrape_samples_scraped`, target discovery, and last scrape error.
3. If local TSDB has data but remote storage does not, inspect remote write queue/lag/failures, HA tracker, and receiver.
4. If the receiver reports ingestion succeeded yet remote queries lack data, check queriers, store gateways, object storage, tenant/labels, and partial warnings.
5. If data is missing locally on both A and B, inspect the exporter, shared network, discovery policies, and target availability.

**Evidence conclusion:** "A and B still scrape everything, only global Query is partial" is fundamentally different from "targets are not being scraped" and leads to different remediation.

### Phase 3 — Identify the Shared Failure Domain

Check whether the failing instances share:

- Node / AZ / region.
- LB / proxy / ingress.
- Kubernetes API / service discovery.
- Token, certificate, or IAM role.
- Remote write receiver / tenant.
- Store Gateway shard / bucket.
- Query frontend / Querier.
- Alertmanager peers.

If both replicas lost data together, look for a shared dependency first instead of blindly restarting each Prometheus one by one.

### Phase 4 — Recover According to Root Cause

| Evidence | Appropriate Action |
| --- | --- |
| A crashed, B healthy | Keep B running, fail over queries, fix A separately |
| Target dropped from discovery | Restore selector/RBAC/relabeling, verify inventory |
| HTTP scrape timeout on both A/B | Check exporter CPU, network, and endpoint |
| Remote write 503 | Restore receiver, measure backlog and catch-up |
| Remote write 401/403 | Fix credentials/tenant, investigate permanent failures |
| StoreAPI timeout | Restore StoreAPI/Store Gateway/route, enforce partial policy |
| Mimir block completeness failure | Restore Store Gateway/ring/object storage; do not force fake partial results |
| Single Query Frontend down | Fail over to another frontend; add frontend HA |
| Object storage read error | Check IAM, bucket/network, and storage provider |
| Alertmanager gossip partition | Check peers/network; accept fail-open duplicate notifications |

Never delete WAL/TSDB blocks or alter HA labels to hide a gap. Recovery operations that could affect data require backups and change approval.

### Phase 5 — Reconcile Data After Recovery

Compare using the same expression, time range, tenant, and cluster labels:

~~~promql
sum by(service) (
  rate(http_requests_total[5m])
)
~~~

Run this on local A, local B, and the query backend where possible. If local A has a gap during downtime while B has complete data, a properly deduplicated global query should remain continuous. If both A and B lack data, record an unrecoverable **scrape gap**.

For remote backlogs, wait for sent lag to drop and compare historical remote timestamps after receiver recovery. If the WAL window has already been lost, **do not claim automatic backfill will happen**. Use a backend-supported backfill process or record an RPO violation.

### Phase 6 — Close the Incident Based on SLO Criteria

Only mark the incident resolved when:

- Both A and B, or required HA capacity, are healthy.
- Expected target coverage matches and labels are consistent.
- Query frontends/Queriers/Stores cover the full SLO data scope.
- No partial warnings remain outside acceptable policy.
- Query canaries report all required zones/tenants/shards present.
- Remote write lag/failures are within bounds, or gaps have been formally documented.
- Local/global alerts and notification delivery are verified.
- Reports generated from partial data have been flagged for recomputation if needed.

## 17. Designing Safe Failure-Injection Tests

**Run these only in a lab or authorized staging environment with a rollback plan.** Never induce a production outage just to prove a lesson.

### 17.1. Controlled Test Matrix

| Test | Simulated Impact | What to Verify |
| --- | --- | --- |
| A process restart | Stop A, leave B untouched | B scrapes/rules/alerts; queries still use B |
| B process restart | Stop B, leave A untouched | True HA symmetry |
| A loses target reachability | Block A's scrapes in lab | B preserves target coverage; query dedup works |
| Both A/B lose discovery source | Simulate RBAC/discovery failure in lab | Coverage guard detects missing targets |
| Remote receiver 503 | Stop test receiver | Local scraping continues, lag rises, retries occur |
| Receiver recovers | Restart test receiver | Sent throughput exceeds input rate to drain backlog |
| Thanos Sidecar A loss | Disconnect test sidecar | Querier uses B; warnings/errors match policy |
| Thanos Store Gateway failure | Disconnect one test gateway | Historical queries behave as configured (partial/error) |
| Query Frontend failure | Stop one test frontend | LB shifts to healthy frontend; queries complete |
| Mimir ingester failure | Stop one permitted test ingester | Replication/ring meets expected SLO |
| Mimir HA leader loss | Stop elected test sender | Tracker switches replica; measure gap |
| Object storage read error | Fault-inject test bucket/proxy | Historical queries fail/partial with clear warning |
| Alertmanager peer partition | Split lab network | Notifications still send; duplicates expected |
| Wrong tenant token | Configure bad test token | 401/403 detected; never reports zero traffic |

### 17.2. Lab A — Replicated Scraping When One Server Goes Down

1. Start two Prometheuses on **two separate data directories**.
2. Configure identical targets and rules, with distinct replica IDs in `external_labels`.
3. Inspect `up{job="checkout"}` on both A and B.
4. Perform a controlled stop of A in the lab.
5. Query B across at least two scrape intervals.
6. If using Thanos Query, verify global queries still return the logical series.
7. Restore A; verify label identity and deduplication.
8. Record the missing samples in local A that are present in B.

**Pass criterion:** B continues scraping without takeover; users querying the proper backend retain data within SLO.

### 17.3. Lab B — Partial Responses Must Not Be Masked as Zero

1. Set up two StoreAPI sources in the lab, each holding a distinct metric.
2. Run a global `sum(rate(...[5m]))` query while both Stores are healthy.
3. Force a timeout on one lab StoreAPI.
4. Query with partial response allowed; check `warnings` and the lower value.
5. Query with partial response disallowed; verify an error is returned properly.
6. Restore the Store and compare before/after results.
7. Verify whether dashboards surface partial warnings clearly.

**Pass criterion:** incomplete results are never presented as a definitively accurate KPI.

### 17.4. Lab C — Distinguishing Missing vs. Zero

In the lab, reproduce these scenarios:

- Exporter returns an actual sample value of 0.
- Exporter temporarily loses connectivity while staying in discovery (`up=0`).
- Target is removed from discovery (`up` disappears).
- Remote receiver is slow: local data exists while remote query lags.
- StoreAPI query times out: API returns an error or partial response.

For each case, record the PromQL result, HTTP response status, and health metrics. Test `absent()`, `absent_over_time()`, expected inventory, and query canaries to see each signal's strengths and limits.

### 17.5. Lab D — Rollback and Readiness Verification

In staging:

1. Run `promtool check config` for each Prometheus.
2. Take one query frontend out of the pool and measure failover time.
3. Break a StoreAPI connection to validate timeout and partial policies.
4. Check readiness, and additionally evaluate **query data completeness**.
5. Recover, measure latencies and remote lag, and confirm no unexpected gaps remain.
6. Document findings as a runbook and rollout checklist.

Do not delete WAL/TSDB or reset metrics unnecessarily in the lab; the goal is observing failure behavior, not corrupting live state.

## 18. Scenario Exercises With Answers

### Question 1 — Two Replicas on the Same Node

Two Prometheuses run as two Pods on the exact same node. What happens if the node dies?

**Answer:** Both can die simultaneously because they share a failure domain. Separate them across nodes/AZs per SLO, and verify PVs and actual network paths.

### Question 2 — Do Both Servers Need Leader Election?

A and B both scrape the same 30 targets. When A fails, does B need a takeover command before continuing to scrape?

**Answer:** No. B always scrapes independently and already holds prior samples.

### Question 3 — Sharding or HA?

A scrapes targets `a,b,c`; B scrapes `d,e,f`. Is this HA replicated scraping?

**Answer:** No. That is sharding. If either server dies, data for the targets only it scraped is lost.

### Question 4 — Shared TSDB

Two processes write concurrently to a single RWX shared PVC. Does this safely save buying two volumes?

**Answer:** Unsafe. Prometheus TSDB is single-writer; each replica needs its own independent data path and volume.

### Question 5 — LB and Query Data

Grafana uses an LB selecting A or B. If A is missing yesterday's data while B has it, does the LB merge them automatically?

**Answer:** No. An LB only forwards HTTP requests. You need a query or remote backend supporting HA dedup/merging to combine them.

### Question 6 — Query Returning HTTP 200

A Thanos query returns HTTP 200 accompanied by a warning because one StoreAPI did not respond. Can you declare total traffic complete?

**Answer:** No. That may be a partial response; verify whether the failing Store holds relevant data and whether partial policy allows it.

### Question 7 — Missing Blocks in Mimir

Mimir Querier fails to fetch a historical block after retries and returns an error. Can you conclude the block was deleted?

**Answer:** No. It may still exist intact in object storage while the Store Gateway or read path is unavailable. Check backend consistency, gateways, and the bucket.

### Question 8 — Thanos Deduplication

Two replicas emit the same logical series differing by `replica`. Is `sum without(replica)` equivalent to HA deduplication?

**Answer:** No. `sum` adds the two streams together, double-counting traffic; use backend deduplication that understands replica semantics.

### Question 9 — Mimir HA Tracker

Mimir switches the elected replica when server A stops sending. Can a scrape gap occur?

**Answer:** Yes. Under the documented defaults, a ~30-second failover timeout with a 15-second scrape interval can miss one scrape; verify actual settings.

### Question 10 — Mismatched Label Names

Thanos Query is configured with `--query.replica-label=replica`, but Prometheus sends `__replica__`. Will deduplication work properly?

**Answer:** No, if the label names do not match. Configure the replica label to match actual data and the backend.

### Question 11 — Missing Target

A target vanishes from discovery. Will the rule `up{job="checkout"} == 0` detect it?

**Answer:** Not reliably. When a target is dropped before scraping, its `up` series may disappear completely. Use an expected-target inventory to detect missing targets.

### Question 12 — `absent` for a Whole Job

The `checkout` job has 10 targets; one disappears and nine remain. Will `absent(up{job="checkout"})` fire?

**Answer:** No. `absent()` only returns a sample when zero series match the selector.

### Question 13 — `absent_over_time`

`up=0` is recorded steadily across scrape failures; does `absent_over_time(up{job="checkout"}[5m])` detect scrape failures?

**Answer:** No. Samples with value `up=0` are still present in the window. Check `up==0` explicitly.

### Question 14 — Zero vs. Missing

You observe a valid sample `requests_per_second=0` versus an empty query vector. Are these two states equivalent?

**Answer:** No. A value of 0 is a valid observation; an empty vector can mean missing, stale, not yet ingested, or query/label issues.

### Question 15 — Staleness

There is a sample at 10:00 followed by a stale marker at 10:00:30. Will an instant query at 10:01 definitely retain the 10:00 sample thanks to the 5-minute lookback?

**Answer:** No. A stale marker can hide the series before the lookback window expires.

### Question 16 — Zero Fallback

A receiver outage leaves no input series. `sum(rate(requests_total[5m])) or vector(0)` returns 0. Can you report zero traffic?

**Answer:** No. The fallback can mask data loss; use completeness guards and distinguish Unknown from zero.

### Question 17 — Equal Count, Different Targets

A sees `a,b,c` and B sees `a,b,x`. Both report `count(up)=3`. Is the HA pair guaranteed to have identical coverage?

**Answer:** Not yet. Compare target identities and labels, not just counts.

### Question 18 — Monitoring Prometheus Itself

A goes down completely. Can A still generate `up=0` for process A to alert on itself?

**Answer:** No. You need another server or an external monitoring system scraping and checking A.

### Question 19 — Remote Write Lag

The receiver returns 503 for 10 minutes while local TSDB retains all samples and the WAL has not truncated. After recovery, can remote data reappear at those older timestamps?

**Answer:** Possibly, if retry/catch-up succeeds without drops or truncation. Verify via receiver queries rather than assuming a healthy sender implies caught-up data.

### Question 20 — WAL Truncated

Local Prometheus keeps 15 days of TSDB blocks, but the WAL containing unsent remote samples has already been truncated. Will it automatically backfill 15 days?

**Answer:** No. WAL-based remote write does not automatically scan persisted blocks to resend; you need backend-supported backfill.

### Question 21 — Catch-Up Math

A source produces 8,000 samples/s, the receiver is down for 20 minutes, and afterwards the sender ships 12,000 samples/s. Ignoring loss, how long does it take to clear the backlog?

**Answer:** Backlog = 8,000 × 1,200 = 9,600,000; spare throughput = 4,000/s; catch-up ≈ **2,400 seconds, or 40 minutes**.

### Question 22 — Receiver Lacks Capacity

A source generates 8,000 samples/s, while the receiver sustains only 7,000 samples/s. Will adding query frontends clear the backlog?

**Answer:** No. That is an ingestion/receiver bottleneck; query frontends only help the read path. Increase receiver capacity/quotas or reduce input in a controlled way.

### Question 23 — Historical Queries

One Store Gateway is down, while queries over the last 5 minutes via ingesters stay healthy. Are queries for 30 days ago guaranteed to be healthy too?

**Answer:** No. Historical queries may need blocks served only by that Store Gateway; check block availability and consistency.

### Question 24 — Alertmanager Split Brain

Alertmanager peers experience a network partition. Can you receive two notifications for one incident?

**Answer:** Yes. Alertmanager HA is designed fail-open and may send duplicate notifications to avoid missing an alert.

### Question 25 — Synthetic Query

`vector(1)` returns in 5 ms. Does this prove all Stores and clusters have complete data?

**Answer:** No. That query reads no time series; use canary series with source labels checked against an expected inventory.

### Question 26 — HA Tracker Confusing Shards

Two shards each have two replicas, yet all four use `cluster="prod"` as their HA group in Mimir. What is the risk?

**Answer:** The receiver may mistake streams from different shards for redundant replicas and drop valid data. Use a distinct HA group ID per shard.

### Question 27 — Degraded Yet Queries Are Healthy

Prometheus A is down, B still scrapes everything, and Grafana displays data. Is the system completely healthy?

**Answer:** No. Redundancy is lost; a subsequent failure of B will cause an outage. Alert on degraded HA and restore A within SLO.

### Question 28 — Object Storage Outage

Object storage suffers read errors while ingesters still hold recent samples. Does that mean all queries fail and all data has been deleted?

**Answer:** No. Recent queries may stay healthy while historical queries fail. Read unavailability does not mean permanent data loss.

### Question 29 — Losing an AZ

Exporters in AZ1 go down along with AZ1; Prometheus B in AZ2 survives. Can B reconstruct application samples that AZ1 workloads never emitted?

**Answer:** No. Replicated scrapers do not fabricate metrics for stopped workloads; distinguish an app outage from a collector outage.

### Question 30 — Wrong Tenant

A remote query returns an empty vector because the request sent the wrong tenant header. Can you conclude the service has no traffic?

**Answer:** No. Wrong tenant/permissions is a read-path identity problem. Check tenant headers, auth, labels, and backend query logs.

### Question 31 — Calculating Error Budgets During Partial Responses

Two sources must both contribute to a query, but one Store times out. Should error budgets still be computed using the partial result?

**Answer:** Refuse to treat partial results as complete or mark them Unknown; recompute once all sources recover per your defined policy.

### Question 32 — When Can an Incident Be Closed?

Store Gateway just recovered and Grafana returns HTTP 200. What else must be checked?

**Answer:** Verify no out-of-policy partial warnings remain, expected time ranges/blocks and canaries are present, remote lag has cleared, alerts work, and reports generated during the outage have been reconciled.

## 19. Failure-Domain Design and Acceptance Checklist

### Architecture and Ownership

- [ ] Documented diagrams exist for scrape path, local WAL/TSDB, remote write, receiver, query, and alert paths.
- [ ] Failure domains are mapped across process, node, disk, AZ, region, network, and shared dependencies.
- [ ] Both Prometheuses in an HA group scrape the **same expected target set** independently.
- [ ] Sharding is never confused with replicated scraping.
- [ ] Each Prometheus has its own writable TSDB/WAL path with no multi-writer sharing.
- [ ] Both replicas reside on nodes/failure domains aligned with SLOs.
- [ ] Each replica has network reachability to every target it backs up.
- [ ] Shared DNS, NAT, proxies, ingress, API discovery, and secrets are identified.
- [ ] Clear owners exist for scraping, receiver, query, and notification layers.
- [ ] Config/rule rollouts follow a canary policy to avoid common-mode failures.
- [ ] When sharding, each shard has at least two replicas if HA is required.
- [ ] Each HA shard uses a distinct group ID on receivers requiring an HA tracker.

### Data Semantics and Completeness

- [ ] Zero, missing, stale, delayed, query error, and partial response are clearly distinguished.
- [ ] Teams understand `up==0` does not detect targets dropped from discovery.
- [ ] A reliable inventory tracks exact expected targets/services/clusters.
- [ ] Target identities/labels are compared rather than just counting targets.
- [ ] `absent()` and `absent_over_time()` are used with proper selectors and windows.
- [ ] Staleness markers and lookback windows are accounted for in instant queries.
- [ ] No-data states potentially caused by observability outages are never zero-filled.
- [ ] Critical metrics have completeness guards or independent synthetic canaries.
- [ ] Global aggregates are computed from all required shards/series.
- [ ] Explicit rules govern how Unknown/partial states are handled in SLO/error-budget reporting.
- [ ] Operators can reconcile identical labels and time ranges across local A, local B, and the backend.

### HA Data and Querying

- [ ] External labels share cluster/group identity and differ by replica ID.
- [ ] External labels are not expected to appear automatically in raw local TSDB samples.
- [ ] Thanos/Mimir/backends are configured with exact matching replica label names.
- [ ] `sum without(replica)` is never used as HA deduplication.
- [ ] Load balancers are used knowing they do not merge local TSDB histories.
- [ ] Queriers and Query Frontends have HA if read-path SLOs require it.
- [ ] StoreAPI/Store Gateway reachability and object storage health are monitored.
- [ ] Teams know which queries rely on recent ingesters/sidecars versus historical blocks.
- [ ] Thanos partial-response policies are explicitly defined per consumer.
- [ ] Backends/clients expose and monitor warnings and query errors.
- [ ] Mimir block-consistency failures are never turned into fake zeros.
- [ ] Synthetic query canaries actually read data from required sources.
- [ ] `vector(1)` is never treated as end-to-end storage completeness verification.
- [ ] With Mimir HA tracker, elected replicas and failover windows are understood.
- [ ] Query `rate()` ranges fit scrape intervals and potential failover gaps.
- [ ] Metrics exist for query freshness, latency, and completeness beyond HTTP 200 rate.
- [ ] RPO/RTO/SLO targets are defined across different failure domains.

### Remote Write and Retention

- [ ] Pending/retried/failed/dropped samples are tracked **per sender and endpoint**.
- [ ] Operators know pending shard queues do not equal total WAL backlog.
- [ ] Teams account for remote catch-up potentially taking longer than the outage itself.
- [ ] Spare throughput `R_out - R_in` is measurable.
- [ ] WAL replay limits of the deployed sender/version are understood.
- [ ] Local TSDB retention is not mistaken for automatic historical remote backfill.
- [ ] A real backfill procedure exists if required by RPO, without ad-hoc raw file copying.
- [ ] Receivers have sufficient ingestion quotas/capacity for bursts and catch-up backlogs.
- [ ] Remote stream credentials, tenants, and TLS are monitored and rotated safely.
- [ ] Object storage permissions, availability, and recovery plans are verified.

### Alerting and Operations

- [ ] Both A and B evaluate equivalent alerting rules when running Prometheus server.
- [ ] Alert replica labels are normalized via `alert_relabel_configs` where needed.
- [ ] Labels identifying incidents (`cluster`, `instance`, `severity`) are preserved.
- [ ] Alertmanager HA peers receive alerts from Prometheus per documentation.
- [ ] Teams accept potential duplicate notifications during Alertmanager partitions.
- [ ] An independent monitor verifies scraper liveness and target coverage.
- [ ] Monitors cover query frontends, Queriers, StoreAPIs, Gateways, and object storage.
- [ ] Alerts fire when one replica is lost even if logical queries remain healthy (degraded HA).
- [ ] Each replica has enough CPU/RAM/disk to scrape the full workload.
- [ ] Headroom exists for query concurrency when traffic shifts to the surviving replica.
- [ ] Cardinality and scrape payload sizes are controlled at applications and exporters.
- [ ] Failover is tested symmetrically (A→B and B→A), not just one-way.
- [ ] Receiver 503s, StoreAPI timeouts, and query frontend failures have been tested in a lab.
- [ ] Partial vs. abort semantics and warning visibility have been tested.
- [ ] Runbooks isolate write-path vs. read-path vs. notification-path issues.
- [ ] Live WAL, chunks, or blocks are never manually edited/deleted to patch a query gap.
- [ ] Post-incident reviews reconcile missing, delayed, and lost data alongside impacted reports.
- [ ] Incidents close only when query results are **accurate and complete** per SLO, not merely HTTP 200.

**Remember:** HA is not just **two Prometheus Pods or a load-balanced endpoint**. You must design so a failure within a defined domain never eliminates your ability to **collect, store, query, or alert**. Missing data is not zero; HTTP 200 queries are not necessarily complete queries; one surviving replica does not mean HA is restored. A sound operational design requires **failure-domain maps, consistent replica identities, deduplication at the right layer, explicit partial-response limits, independent monitoring, and drills backed by clear RPO/RTO/SLOs**.

## References

- [Prometheus — Querying basics: staleness, lookback and selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: absent, absent_over_time, timestamp](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators: vector matching, unless, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Configuration: scrape, relabel, external_labels, alert_relabel](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Storage: TSDB/WAL and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote write tuning: backpressure, shards and WAL](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Alertmanager: routing, grouping, deduplication](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus — Alertmanager High Availability: fail-open and gossip](https://prometheus.io/docs/alerting/latest/high_availability/)
- [Thanos — Query: StoreAPI, deduplication, partial response and timeouts](https://thanos.io/tip/components/query.md/)
- [Thanos — Store Gateway and block data](https://thanos.io/tip/components/store.md/)
- [Grafana Mimir — Configure HA deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/)
- [Grafana Mimir — Querier: block consistency checking](https://grafana.com/docs/mimir/latest/references/architecture/components/querier/)
- [Grafana Mimir — Query Frontend: HA and scheduler](https://grafana.com/docs/mimir/latest/references/architecture/components/query-frontend/)
- [Grafana Mimir — Ingester: recent data/WAL and blocks](https://grafana.com/docs/mimir/latest/references/architecture/components/ingester/)
- [Kubernetes — Pod topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — StatefulSet and per-replica persistent storage](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
