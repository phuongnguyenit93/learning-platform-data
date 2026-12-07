# Collection Redundancy Goals and Query Continuity on Node Loss

## Learning Objectives and Scope

Prometheus is designed to operate independently: each Server proactively performs **service discovery, scraping, relabeling, TSDB/WAL storage, and PromQL and rule evaluation**. This independence makes the system easy to deploy and reduces network dependencies, but **the local TSDB is not a distributed or self-replicating storage system**. When a Prometheus machine fails, samples that exist only on that machine's disk do not automatically appear on another machine.

Therefore, **high availability (HA)** for Prometheus must be broken down into distinct requirements:

- **Collection redundancy:** When one Prometheus process/node dies, another process continues scraping the same targets to keep recording metrics.
- **Query availability maintenance:** Grafana, CLI tools, and applications using PromQL can access data through an operational query endpoint.
- **Data continuity:** Queries still see the proper samples for the requested time range, without gaps or duplication when switching across replicas.
- **Alert continuity:** Rules continue to be evaluated, alerts reach Alertmanager, and notifications are neither lost nor uncontrollably duplicated.
- **Historical data durability:** Disk/node failures do not cause history loss exceeding the agreed RPO; this is a different responsibility from having two scrapers.
- **Scalability:** When a single Prometheus hits limits on memory, CPU, cardinality, ingest, or query load, there is a sharding and layering plan, not merely adding more HA replicas.

This lesson belongs to the **HA and Scalability** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting the scrape model, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality with the goal of **continuing collection and querying when a machine is lost**.

After this lesson, you will be able to:

1. Express HA goals as verifiable **SLIs/SLOs, RTO, RPO, and failure domains**.
2. Describe an **independent active–active scraping** Prometheus pair and the limitations of local TSDB.
3. Design two replicas with equivalent scrape configs, valid label data, and `external_labels` distinguishing the source.
4. Choose between **direct querying via a load balancer**, query federation, or a **query layer with HA deduplication**.
5. Analyze double counting, timestamp differences between replicas, and gaps when a source is lost.
6. Distinguish HA for **scraping**, **querying**, **alert evaluation**, and **Alertmanager**.
7. Explain why two replicas on the same machine/PVC/availability zone do not satisfy the corresponding fault-tolerance requirement.
8. Practice checking `/-/ready`, `up`, `prometheus_build_info`, `/api/v1/targets`, and recovery capability before/after a simulated failure.
9. Write a runbook to verify failover without losing data or masking errors via partial responses.
10. Distinguish **HA replication** from **sharding for scale**, and identify cost trade-offs.

**Important limitation:** Two Prometheus Servers with the same scrape configuration **do not automatically form a clustered TSDB**, **do not automatically merge samples**, **do not provide an HA query endpoint**, and **do not automatically back up data for one another**. These capabilities must be designed at the appropriate layers.

## 1. The First Two Questions: What Is Lost and What Must Remain?

### 1.1. "Losing a Machine" Has Multiple Levels

| Incident | Example | Scope of Impact |
|---|---|---|
| Prometheus process crash | Container OOMKilled, segmentation fault, kill | Single process; PV may remain |
| Physical node/VM failure | Unresponsive host, dead NIC | All containers on the same node |
| Disk/PV failure | Block device error, PVC fails to mount | Data only on that volume |
| AZ/rack outage | Rack power or AZ outage | Multiple nodes/PVs in the same failure domain |
| Network partition | One replica cannot reach targets or receiver | May lose only one network direction |
| Load balancer/proxy failure | Query gateway does not route | Loss of query path even though replicas are alive |
| Query/storage backend failure | Thanos Query/remote storage/querier down | Aggregation layer cannot serve queries |
| Target/exporter failure | Application does not expose `/metrics` | Both scrapers have no new data |
| Shared configuration error | Both replicas load broken YAML or drop targets | HA cannot protect against correlated errors |
| Expired credentials | Shared TLS token expired, same secret | Replicas fail simultaneously |

Therefore, asking "do we have two pods yet?" is not enough. You must ask **which failure types the two pods are independent against** and **whether the query path depends on a single component**.

### 1.2. Four Criteria to Define Separately

**Scrape continuity:** At least one replica successfully scrapes the monitored target within the observation window.

**Query availability:** A valid PromQL request through the query entrypoint returns a result meeting the deadline/SLO (not merely an empty HTTP 200).

**Data completeness:** Relevant time series retain sufficient samples within the time range and are not double-counted due to HA.

**Alert continuity:** An incident can be detected and properly notified via the rule evaluator and Alertmanager when a component dies.

Hypothetical example:

~~~text
Scrape interval per replica:        15s
Scrape continuity target:           no more than 2 scrape cycles lost due to single-machine failure
Query availability SLO:             99.9% over 30 days
Query failover RTO:                 <= 60s after losing one replica
RPO for historical metric samples:  evaluated separately by backend/backup
Notification duplication:           must be measured and bounded during HA failover
~~~

The values above are **illustrative targets**, not a Prometheus standard or a guarantee automatically achieved with two replicas. RTO is service recovery time; RPO describes the data interval that may be lost. Having two replicas scraping together reduces risk, but **does not turn RPO into zero** when targets, volumes, or networks fail simultaneously.

### 1.3. Distinguishing "Still Queryable" from "Query Returns Complete Data"

A load balancer can route `/api/v1/query` requests from Prometheus A to B when A dies, because both have a query API. However, if B had scrape errors during 10:00–10:05, B **does not have samples** for that window simply because A collected them. After failover, an HTTP query may return 200, yet **the data in the result has a gap**.

A query layer can fan out to multiple sources and deduplicate data between two replicas. However, if no source has a sample in a given interval, the query layer **cannot reconstruct samples that were never recorded**. HA query ≠ zero-gap promise under all failures.

### 1.4. Practical Assurance Levels

| Goal | Two Servers Scraping Together | What Else Is Needed for Strict Requirements |
|---|---|---|
| One operational scraper remains when one dies | Possible, if independent and able to scrape targets | Placement/health/SD and failover testing |
| PromQL HTTP endpoint stays operational | Each replica has its own API | LB/failover DNS or an HA query frontend |
| Query across combined data from both replicas | **Not automatic** | Query layer/remote backend with dedup |
| No double counting of two equivalent sources | **Not automatic** | Configured/tested replica label and dedup |
| History of A exists on disk of B | **No** | Appropriate backend/replication/backup |
| Alert produces exactly one notification | Cannot be inferred from Server HA alone | Alertmanager HA and alert-label consistency |
| Survives AZ failure | Not guaranteed | Replicas, storage, query, and AM in separate failure domains |
| Doubles ingest capacity | No when both scrape the same targets | Sharding/partitioning |

## 2. Basic Architecture: Two Prometheus Servers Scraping Together

### 2.1. Active–active independent replicas

A common HA model:

~~~mermaid
flowchart TB
  subgraph T["Targets / Exporters"]
    E1["api-1 /metrics"]
    E2["api-2 /metrics"]
  end
  subgraph ZA["AZ A"]
    PA["Prometheus A<br/>Scrape + Rules + TSDB A"]
    DA[("Persistent Volume A")]
    PA --- DA
  end
  subgraph ZB["AZ B"]
    PB["Prometheus B<br/>Scrape + Rules + TSDB B"]
    DB[("Persistent Volume B")]
    PB --- DB
  end
  E1 --> PA
  E2 --> PA
  E1 --> PB
  E2 --> PB
~~~

Both A and B run simultaneously rather than waiting for failover to begin scraping. Each process has its **own storage**, its own scheduler, and its own samples. Because scrape interval alignment, network latency, and target response timing differ, the two sample sets **usually do not have strictly identical timestamps**.

The Prometheus FAQ documentation recommends running **identically configured Prometheus Servers on two or more separate machines** to achieve collection HA. <https://prometheus.io/docs/introduction/faq/>

### 2.2. Why Active–Active Is Usually Simpler Than Active–Passive

If only one replica actively scrapes:

- Passive may lack sufficient TSDB history at failover time.
- A leader election/cutover mechanism is required to start scraping in time.
- A metrics gap can occur while passive warms up.
- Transferring write ownership to a shared storage directory risks locking/single-writer issues.

Two independent scrapers do not need shared leader coordination and already have data before A dies. In exchange, they **double scrape traffic, samples, and TSDB cost**, unless the backend deduplicates or the workload is split for another purpose.

### 2.3. Independence Is More Than Pod Count

Two Prometheus instances on the same machine or in the same AZ share failures at that layer. With Kubernetes, consider:

- Placing both replicas on **different nodes/zones** via appropriate anti-affinity/topology spread.
- Giving each replica its **own PVC**; never mount a shared directory for both writers.
- Setting sufficient resource requests/limits so both do not OOM under load spikes.
- Having a PodDisruptionBudget and rollout strategy so both are not killed simultaneously.
- Ensuring one slow instance due to high-cardinality scrapes does not freeze the other via shared node CPU/disk.
- Ensuring both have RBAC, DNS, and network access to exporters in their required scope.
- Testing shared configs/relabels to avoid **simultaneous failure**.

HA protects against independent component failures; shared configuration, target, network policy, or credential errors require measures to reduce **correlated failures**.

### 2.4. Do Not Copy a Live WAL/TSDB to "Replicate"

Local Prometheus storage is not clustered/replicated and must be operated as a **single-node database**. Do not let two processes write to the same `storage.tsdb.path`/PVC, do not attach a shared writable NFS share to "share metrics," and do not arbitrarily sync `wal/`/`chunks_head/` files while the TSDB is running.

If backups are needed, use consistent snapshot/restore procedures per storage guidelines. If long-term querying across multiple replicas is needed, choose an appropriate backend/query layer. **Collection redundancy and storage replication are two different problems.**

## 3. Two-Replica Configuration Model

### 3.1. Replica A

Minimal lab example:

~~~yaml
# prometheus-a.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-east
    replica: a

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

### 3.2. Replica B

Replica B runs an **equivalent** config, differing in the replica label:

~~~yaml
# prometheus-b.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-east
    replica: b

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

**Example warning:** hostnames are placeholders in a lab network; `prod-east` is an illustrative label, not a real cluster name. Rule files are not created automatically in this lesson. Both replicas must have access to the exporters and Alertmanagers.

### 3.3. Distinguishing Scrape Labels and External Labels

- `job`, `instance`, and `service` from scrape/target relabeling are labels of **raw local time series**.
- `global.external_labels` are attached when communicating with external systems (e.g., remote write, federation under appropriate conditions), and are used by Thanos Sidecar to identify the source.
- Do not assume `replica` in `external_labels` automatically appears in **every local PromQL query** on Prometheus A itself. Raw local TSDB series may not carry that external label.
- The backend/query layer must recognize the `replica` label when performing HA dedup. Otherwise, it may display two separate series.

Do not arbitrarily drop metric labels to give both replicas the same identity at a remote receiver if the backend **does not properly support HA sample dedup/out-of-order handling**.

### 3.4. Should Replicas Be Configured with the Same Metric Relabeling?

If A drops a metric while B keeps it, the two sources are no longer equivalent. Queries during failover may see metrics disappear or change shape. Similarly, if A scrapes `checkout-1` while B scrapes only `checkout-2`, they are no longer **two replicas of the same target set**.

Keep:
- The same jobs and discovery logic for the same HA scrape group.
- The same intervals, timeouts, metric paths, auth/relabeling, and the rules required for HA.
- Source-identifying labels and appropriate query dedup configuration.
- Compatible versions/feature flags, especially when native histograms or TSDB semantics changes are involved.

**Intentional** differences are typically `replica`, listen addresses, TSDB paths, and pod/node identifiers; never copy volume IDs or hostnames directly.

### 3.5. Validating Configuration Before Rollout

~~~bash
promtool check config prometheus-a.yml
promtool check config prometheus-b.yml
~~~

These are example commands for validating files in the lab. After deployment, you must still verify **the config actually loaded**, not just the YAML in the repository:

~~~bash
curl -fsS http://prometheus-a:9090/api/v1/status/config
curl -fsS http://prometheus-b:9090/api/v1/status/config
curl -fsS http://prometheus-a:9090/api/v1/targets
curl -fsS http://prometheus-b:9090/api/v1/targets
~~~

Do not just compare raw YAML strings: the config dump may strip comments/reformat. Compare **semantic job sets/labels/intervals**, flags, and active targets. Keep configuration output in a secure area because it may expose topology or secret metadata.


## 4. Collection Redundancy: When Prometheus A Dies, What Does B Do?

### 4.1. Active–Active Needs No "Scrape Ownership" Transfer

Suppose both A and B are scraping `checkout-api` every 15 seconds.

~~~text
10:00:00  A scrape OK      B scrape OK
10:00:15  A scrape OK      B scrape OK
10:00:30  A stops running  B scrape OK
10:00:45  A down           B scrape OK
10:01:00  A down           B scrape OK
10:01:15  A recovers       B scrape OK
~~~

The timestamps are illustrative examples and do not require both replicas to scrape at the same timestamp. **B has already been scraping independently**, so when A dies there is no waiting for election/cutover. However, data **that existed only on A** still does not automatically transfer to B.

When A recovers, TSDB A opens the data/WAL on A's disk; it does not automatically import samples collected by B while A was stopped. A **query layer unifying both sources** can display a less interrupted series if B has samples during A's downtime.

### 4.2. Minimum Verification on Each Replica

~~~promql
up{job="checkout-api"}
~~~

~~~promql
count by (job) (up)
~~~

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

These queries must be run **separately on A and B** when comparing scrape status before dedup. `up=1` means the current scrape succeeded; it **does not prove** that expected application metrics exist, that sample history is complete, or that the HA query front-end is healthy.

If the target genuinely fails, both A and B may report `up=0`; this is **not evidence that the HA scrape configuration failed**.

### 4.3. The Scrape Path Also Needs Failure Domain Separation

Two replicas may be in different AZs yet traverse the same:

- NAT gateway/egress firewall.
- Failing Kubernetes DNS instance.
- Single Service/Ingress in front of exporters.
- Recently revoked credentials secret.
- Non-HA scrape load balancer.
- Failing exporter endpoint itself.

When these shared dependencies die, both scrapers may stop collecting. Therefore, to truly satisfy "survive losing one machine and keep scraping," you must ensure **B can still reach targets** after machine A fails, and avoid correlated failures from simultaneous config changes.

### 4.4. Target Discovery Timing Is Not Always Synchronized

If A and B use Kubernetes/file SD, target lists are not necessarily updated in the same millisecond. One replica may have just added a new target while the other still holds the old target.

Consequently, during failover:

- Queries for target series may briefly appear/disappear differently.
- `up` for a new target may not yet exist on B if discovery/scrape has not completed.
- Having the same job name does not guarantee identical target sets at every instant.
- Label relabeling discrepancies cause drift and can prevent dedup.

Monitor active target counts, scrape errors, and discovery changes **per replica**; do not assess HA solely by the number of Ready replicas.

### 4.5. What Active–Active Does Not Solve

- Does not automatically fix a downed exporter or mis-instrumented metrics.
- Does not guarantee A and B have identical samples/timestamps.
- Does not automatically restore data on disk A if volume A is deleted.
- Does not automatically create a unified query endpoint.
- Does not automatically keep dashboards/rules uninterrupted if they are pinned only to A.
- Does not replace backups, receiver HA, or Alertmanager HA.
- Does not increase ingest capacity of a scrape group in the manner of sharding: **both process the same workload**, increasing total cost.

## 5. Simple Query Redundancy: Query Failover via a Load Balancer

### 5.1. A Single Query Endpoint in Front of A and B

~~~mermaid
flowchart TD
  G["Grafana / API clients"] --> LB["Query reverse proxy / Load balancer"]
  LB --> A["Prometheus A /api/v1/query"]
  LB --> B["Prometheus B /api/v1/query"]
  A --> DA[("TSDB A")]
  B --> DB[("TSDB B")]
~~~

If A is no longer Ready, the load balancer routes new requests to B. This approach can provide **query endpoint availability** for simple needs without immediately requiring a distributed query layer.

**However:** the response comes from **a single chosen replica**. A standard LB **does not merge** data from A and B, does not deduplicate samples, and does not protect against gaps when B lacks samples.

### 5.2. Prometheus Health Checks Must Be Accurate

Prometheus exposes:

~~~bash
curl -i http://prometheus-a:9090/-/healthy
curl -i http://prometheus-a:9090/-/ready
~~~

According to the Management API documentation:

- `/-/healthy` returns 200 to check endpoint health.
- `/-/ready` returns HTTP 200 when Prometheus is ready to serve queries.

If `/-/healthy` is used for LB upstream readiness, the proxy may route to a process that has opened HTTP while TSDB is not yet query-ready because it is replaying WAL. Therefore, **readiness is more appropriate than pure health** for query routing, with proper timeout/failure thresholds and a plan for when all backends are unavailable.

### 5.3. Limitations of LB Failover

| Situation | Standard LB |
|---|---|
| A dies, B is still query-ready | Can route new requests to B |
| A goes down mid-query | In-flight query may fail/timeout; retry depends on client/proxy |
| A had samples that B did not collect | LB does not fetch those samples from A |
| A and B have offset scrape timestamps | May cause "jitter" when consecutive requests hit different replicas |
| Current query sent to A, query 5 minutes ago sent to B | Both responses may differ due to different head/samples |
| B process is alive but query-overloaded | Ready may still return 200; requires separate overload/circuit-breaker policy |
| Grafana uses sticky sessions | When A dies, timeouts/failover and connection cleanup are still required |
| Loss of the LB itself or DNS name | Query endpoint is a single point of failure if LB is not HA |
| Query needs merged history across an incident | LB is insufficient if each replica has different gaps |

**HTTP 200 does not mean a complete query:** a query returning an empty vector can still return HTTP 200. LB health checks are one layer; end-to-end testing with **PromQL returning expected series** is another.

### 5.4. The Query Gateway Must Also Be HA

If all of Grafana calls a reverse proxy on **the same node A**, losing node A destroys both the gateway and A. Then B remains alive, yet there is no **entrypoint** left to query.

An HA query endpoint may require:

- Multiple gateway/LB instances or a managed service with its own SLA.
- DNS/service discovery routing to at least one healthy gateway.
- Proper TLS, auth, timeouts, connection draining, and health checks.
- Safe/idempotent retry rules for HTTP GET query requests.
- Concurrent query limits to prevent the remaining node from overloading when 50% capacity is lost.
- Tracking availability/latency of **the endpoint users actually call**, not just Prometheus B's health.

### 5.5. When a Simple LB Is Sufficient

LB failover may be appropriate when:

- The primary requirement is that dashboards/queries "still open" after losing a machine.
- Slightly different histories and limited gaps per replica are acceptable.
- Grafana panels do not require strict sample-level dedup between two sources.
- A separate query mechanism exists for long-term retention if needed.
- Operations prioritize fewer components.

If the SLO demands **a unified time-series view with minimal gaps and no double counting across replicas/clusters**, an HA-dedup-capable query layer/remote backend is required.

## 6. Unified Query Layer: HA Dedup Instead of an LB Picking One Machine

### 6.1. Fan-Out and Merge

A query layer like **Thanos Querier** can query multiple Prometheus Servers via StoreAPI sidecars/other stores, then perform **HA dedup** based on the configured replica label.

~~~mermaid
flowchart TB
  G["Grafana / API / Rule clients"] --> Q["HA-aware Query Layer"]
  Q --> SA["StoreAPI / Sidecar A"]
  Q --> SB["StoreAPI / Sidecar B"]
  SA --> PA["Prometheus A TSDB"]
  SB --> PB["Prometheus B TSDB"]
  Q --> O["Store Gateway / long-term blocks<br/>optional"]
~~~

When A is lost, Query can use data from B. When both A and B have an equivalent series, the query layer recognizes the **replica label** and returns only one logical series after dedup (per backend algorithm).

**Important:** This is not an automatic feature of merely installing two Servers. You must install and operate the query layer/sidecars/stores, external labels, HA replica-label configuration, permissions, and appropriate query policies.

### 6.2. Replica Labels Must Not Be Guessed

For example, A and B have external labels:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    replica: a
~~~

and:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    replica: b
~~~

At the query layer, configuration specifies that `replica` is **the label distinguishing replicas belonging to the same logical scrape group**. With Thanos Query, a common configuration is:

~~~bash
thanos query \
  --query.replica-label=replica \
  --endpoint=<storeapi-a:port> \
  --endpoint=<storeapi-b:port>
~~~

This syntax **illustrates flag structure**, not a command to paste verbatim (`<...>` addresses must be replaced and versions/flags verified). Do not take two targets from **different clusters** and assume only a replica label is needed to merge them; keep source-identifying labels such as `cluster` so they are not mistakenly deduplicated.

### 6.3. Query Dedup Keeps One Logical Series, Without Doubling

Suppose the backend sees:

~~~text
http_requests_total{cluster="prod-east",replica="a",job="api"} ...
http_requests_total{cluster="prod-east",replica="b",job="api"} ...
~~~

If the query engine is configured to treat `replica` as an HA label, the two series can be returned under one logical identity so `sum by(job)` avoids doubling.

Do not write:

~~~promql
sum without (replica) (
  rate(http_requests_total[5m])
)
~~~

to "self-dedup." `sum` **adds both copies**, because each replica scrapes the same work, so the result is typically **doubled**; the aggregation does not know they are replicas, does not pick the best source, and does not patch gaps.

Similarly, `max without(replica)` is not general HA dedup: counter resets, histogram types, sampling alignment, and gaps can make taking the max at each evaluation step semantically wrong. Use **HA-aware dedup** in a query backend designed for this problem.

### 6.4. Unsynchronized Timestamps and Gaps

A scrapes at 10:00:00 and B scrapes at 10:00:04, so each series has different sample times. Simple equality/last-value is insufficient to merge accurately; the query engine handles staleness/lookback, rate, and gap-filling according to its own algorithm/semantics.

For example, if A dies at 10:01 while B continues scraping, the query layer can splice valid samples from B. However:

- The backend must see and be able to query B.
- B must scrape **the same logical target/labels** sufficiently for merging.
- If both A and B lose samples, there is no data to splice.
- If B lags, a temporary gap or warning may appear.
- Metric types (counters/histograms) and query engine versions can affect dedup.

Never promise "zero gap" simply because dedup is enabled.

### 6.5. Partial Response: Availability or Accuracy?

A fan-out query layer can have a policy when one StoreAPI disconnects:

- **Abort/error:** if a required source fails, the entire query fails.
- **Partial/warn:** return data from surviving sources along with a warning/indicator.

Both have trade-offs:

| Policy | When One Store Fails | Risk |
|---|---|---|
| Abort | Client receives an explicit error | Lower query availability |
| Partial | Keeps dashboards alive | Returned data is **incomplete despite HTTP 200** |
| Dedup across surviving replica | HA series may still have sufficient samples | Only if replica is healthy and equivalent |
| Partial across sharded sources | An entire partition is missing | May silently omit critical metrics |

For exploratory dashboards, partial responses can be useful. For billing/SLOs/critical error counts, never assume HTTP 200 means **complete data**; monitor query warnings, backend availability, and per-request-type policies.

### 6.6. The Query Layer Must Also Be Redundant

A single Thanos Querier/remote query frontend on the same node A remains a single point of failure. A complete HA design may include:

- Two or more Query frontends/Queriers across different failure domains.
- Discovery to A/B sidecars or remote stores.
- An HA query LB/API gateway.
- Independent storage/query backends per SLO requirements.
- TLS/auth, query concurrency limits, and tiered timeouts.
- Canary query monitoring and warnings/partial response tracking.
- Deliberate selection of **fail fast vs. partial results** policy.

A multi-component solution must account for **the HA of each newly added component**, not merely slap "Thanos" onto the stack and assume SPOFs are gone.


## 7. Data Correctness During Failover

### 7.1. Two Series from Two Replicas Are Not Two Different Traffic Sources

If HA dedup is not enabled, the backend may return:

~~~text
http_requests_total{cluster="prod-east",replica="a",job="checkout-api",instance="checkout-1:8080"}
http_requests_total{cluster="prod-east",replica="b",job="checkout-api",instance="checkout-1:8080"}
~~~

These are two scrapes of **the same application target**, not two independent application instances.

If you run:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
~~~

on a backend without dedup, the result can be nearly **double** the true requests/s. That is a data correctness bug, not just an ingest cost issue.

### 7.2. Why Not Use sum/avg/max to "Deduplicate"?

PromQL aggregation operators operate on samples by value and **do not know** which series are HA copies:

- `sum` adds two streams representing the same thing, potentially doubling values.
- `avg` cannot fix resets/gaps; the result might only coincidentally be close.
- `max` picks the largest number at each evaluation timestamp rather than running a historical merge algorithm; counter resets and scrape skew distort results.
- `topk` only ranks series, not dedup.

An HA-aware query layer must identify **replica labels** and apply merge/dedup with clear semantics. With Thanos, configure `--query.replica-label` on the Query node; with other remote backends, verify that backend's HA dedup policy.

### 7.3. Gaps Do Not Automatically Mean Zero

When A dies, B misses samples, or a target stops exposing a metric:

~~~promql
rate(http_requests_total{job="checkout-api"}[5m])
~~~

may return an empty vector, a value from fewer remaining samples, or a temporary gap. Do not arbitrarily use `or vector(0)` or Grafana null-to-zero just to make dashboards "look continuous"; doing so can mask a telemetry outage and turn an error rate into a false zero.

### 7.4. Instant Vectors Do Not Confirm a Recent Scrape

Prometheus uses lookback/staleness when selecting the nearest sample. A query still returning a series does not prove the sample was collected right at query time.

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

helps reveal the age of the **currently selected** sample. However, when a series disappears completely, the expression may also return no series. Detecting total source loss requires a target inventory, external monitoring, and separate absent handling.

### 7.5. Counter Resets and Scrape Offset Differences

A scrapes at 10:00:00, B at 10:00:04. When the query layer switches sources during an exporter restart/counter reset, `rate()` and `resets()` can look different depending on the sample-splicing algorithm. To distinguish:

1. Compare raw counters and timestamps on A and B.
2. Check exporter/deployment logs and reset timestamps.
3. Verify the query backend has dedup enabled on the right label.
4. Cross-check time range/step/lookback and query warnings.
5. Do not conclude a spike in `rate()` is a real traffic spike if it coincides with failover.

### 7.6. Correctness Needs Its Own Test Criteria

An HA test must simultaneously verify:

- The query endpoint still returns results within deadline/SLO.
- Logical series count after dedup matches the target inventory.
- Total requests/s does not double when both replicas are healthy.
- Warning/partial-response indicators trigger when a required source is lost.
- Raw series and sample timestamps around failure time T satisfy the RPO goal.
- Recording rules/SLIs do not produce false values from double counting.
- Grafana datasources use the right query layer and HA dedup setting.

HTTP 200 is a necessary condition, but **insufficient** for query correctness.

## 8. Alerting Redundancy: Prometheus Rules and Alertmanager HA

### 8.1. Two Independent Rule Evaluators

A and B can run the same alerting rule:

~~~yaml
groups:
  - name: service-availability
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Unable to scrape checkout-api"
~~~

The two rule evaluators maintain separate `for` states and may fire/resolve at slightly different times due to scrape alignment, restarts, or target visibility. They do not automatically share pending state.

### 8.2. External Replica Labels Can Give Alerts Different Identities

If A has `external_labels.replica=a` and B has `replica=b`, when alerts are sent externally, their labels may differ:

~~~text
CheckoutUnavailable{cluster="prod-east",replica="a",...}
CheckoutUnavailable{cluster="prod-east",replica="b",...}
~~~

Alertmanager deduplicates based on **alert label identity**. Because `replica` differs, it may treat them as two separate alerts.

Prometheus provides `alert_relabel_configs`, applied **after external labels**; the configuration documentation explicitly describes using this so an HA pair sends **identical alerts**.

Example **applied identically on both A and B**:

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

Drop `replica` **only on outgoing alerts**; do not strip the replica label from remote-write metrics or sidecar identity. Keep `cluster` and labels that distinguish real incidents so alerts from two clusters are not accidentally merged.

Be careful: if a business rule also sets a `replica` label with a different meaning, dropping it may lose useful identity. Use a consistent HA-specific name and review alert routing/grouping/silences.

### 8.3. Alertmanager Must Also Run as a Cluster

Alertmanager supports clustering via gossip, syncing silences and notification logs across peers:

~~~mermaid
flowchart LR
  PA["Prometheus A"] --> AM1["Alertmanager 1"]
  PA --> AM2["Alertmanager 2"]
  PA --> AM3["Alertmanager 3"]
  PB["Prometheus B"] --> AM1
  PB --> AM2
  PB --> AM3
  AM1 <-.-> AM2
  AM2 <-.-> AM3
  AM3 <-.-> AM1
  AM2 --> N["Notifications"]
~~~

According to official documentation, **each Prometheus should send alerts to the list of all Alertmanager instances**, not solely through a single load balancer in front of the Alertmanager cluster.

The gossip cluster has mechanisms to avoid sending duplicate notifications when the network is healthy, but may still send duplicates during partitions. This is intentionally **fail-open**: prioritizing not missing critical alerts over strict exactly-once delivery.

### 8.4. What AM HA Cannot Do

Alertmanager HA:

- Does not replicate Prometheus WAL/blocks.
- Does not scrape metrics or evaluate PromQL.
- Does not store Prometheus `for` pending state.
- Does not turn two alerts with **different labels** into identical alerts.
- Does not guarantee zero duplicate notifications during a network partition.
- Does not replace an HA query endpoint or properly configured rules.

For alert continuity, test **rule evaluation, alert labels, delivery to AM peers, gossip, notification routing**, and external monitoring.

### 8.5. Verifying the Alert Path

1. While both A/B are healthy, inspect `/api/v1/rules` and `/api/v1/alerts` on each Server.
2. Compare outgoing alert label sets after `alert_relabel_configs`.
3. Ensure Prometheus sends to **all** AM peers in the list properly.
4. Inspect cluster status and gossip connectivity on the AM instances.
5. In a lab, make A unavailable: verify B continues evaluating/sending.
6. Verify notification receipt and duplication rate per policy.
7. Try isolating one AM peer in the lab to observe fail-open behavior.
8. Record fire/resolve timestamps and analyze the impact of process restarts.

Never send fake incidents to production channels just to test. Use lab-dedicated rules and receivers, or an authorized chaos test procedure.


## 9. Historical Data and Durability: HA Scraping Is Not Yet Backup

### 9.1. Local TSDB Does Not Replicate

The Prometheus Storage documentation confirms local TSDB has no automatic clustering/replication. It is a single-node database requiring persistent storage, snapshots/backups, or external storage if durability beyond a single machine is desired.

Suppose:

~~~text
10:00–10:10    Prometheus A scrapes successfully
               Prometheus B loses network connectivity to targets
10:10          Disk A fails unrecoverably
10:11          B is still Ready and answers PromQL
~~~

B cannot automatically contain the data A collected while B was not scraping. An LB directing Grafana to B preserves **query API availability** but can return **historical gaps**. A query layer also cannot reconstruct samples if they no longer exist in any source.

### 9.2. What Do WAL, Head, and Persisted Blocks Solve?

Each Server has a **TSDB head, WAL, chunks/index, and persisted blocks**, with its own compaction/retention.

- The WAL recovers head data for **that specific process/volume** after restart/crash, within filesystem limits and written record state.
- Persisted blocks contain the history of **that replica**.
- Losing the entire PV means WAL and blocks on that PV are gone.
- Snapshots/backups must follow consistent procedures; arbitrarily copying live directories risks incomplete backups.
- Another surviving replica can provide history **that it collected itself**, which does not imply it holds all samples from the lost machine.

HA increases the probability of having **at least one data source**, rather than guaranteeing every source is strictly identical.

### 9.3. Remote Write Is Another Persistence Path, Not Infinite Replication

A Server can configure `remote_write` to send samples to central storage. Remote-write queues read the WAL and perform retries/backpressure when the receiver fails. Per Remote Write tuning docs, when the destination is down longer than the WAL/truncation window, **unsent** samples may be lost (roughly two hours in common documentation models).

Therefore:

~~~text
Prometheus A local query OK
    does not imply
Remote backend has received all data from A
~~~

You must measure remote pending, send failures, retries, receiver ingest, and freshness. When both A and B remote-write, the backend must have a matching HA replica label/dedup policy, otherwise duplicate data or sample conflicts will occur.

### 9.4. Object Storage + Thanos Sidecar Does Not Store Every Sample Instantly Either

Thanos Sidecar can upload persisted TSDB blocks to object storage once Prometheus cuts a block (typically around 2 hours for a base block), while recent samples are queried via live sidecars/other sources.

If the host dies before the head is cut into a block and uploaded, recent samples may exist only in the local TSDB/WAL. **Persistent volumes remain important** even when deploying object storage.

When designing, distinguish:

- **Hot/recent** data on live Prometheus/receivers.
- **Uploaded blocks** in object storage.
- Compactor/Store Gateway, index, retention, and object-store availability.
- Time gaps between live queries and archived queries.
- Data copies actually persisted durably, not merely a running upload job.

### 9.5. Measuring RTO, RPO, and Data Freshness

| Criterion | Evidence to Collect |
|---|---|
| Scrape RTO | Time from losing A until B has a valid new sample for the target |
| Query RTO | Time from losing A until the query entrypoint returns **correct results** from B |
| Hot-data RPO | Query around T on A/B/backend; compare raw samples/timestamps |
| Historical RPO | Even if a PV is lost, required blocks can still be restored/queried |
| Query freshness | `time() - timestamp(...)` and canary/absence alerts |
| Alert continuity | B continues evaluating and at least one AM receives alerts |
| Query completeness | No missing logical targets/gaps/partial warnings outside policy |
| Backup quality | Successful restore test performed, not merely checking backup file existence |

An "RPO < 1 minute" requirement is not proven just because two pods are Ready. You must prove new samples reached an independent, durably backed source **before the failure occurred**.

## 10. SLOs and Availability Probability: HA Helps When Failures Are Independent

### 10.1. Illustrative Formula

Suppose each independent replica has probability `p` of being **query-ready** at a given moment. If the query entrypoint can always select a surviving replica, the probability that at least one replica is alive is:

\[
P(\mathrm{at\ least\ one})=1-(1-p)^2.
\]

With `p=0.99`:

\[
1-(1-0.99)^2=0.9999=99.99\%.
\]

This is a **hypothetical probability model**, not an SLO Prometheus automatically achieves. It ignores correlated failures, gateways, DNS, networks, targets, auth, query timeouts, and data correctness.

### 10.2. When Failures Are Correlated, the Math Can Be Meaningless

If A and B reside in the same AZ/disk/network or share broken credentials, failure probabilities are not independent. A shared outage can kill both simultaneously, regardless of the `99.99%` formula above.

Adding HA replicas without fixing a **single point of failure** in the gateway, config pipeline, credentials, or remote backend may fail to improve the corresponding query SLO.

### 10.3. A Downtime Budget Calculation

If the required query SLO is `99.9%` over 30 days (30 × 24 × 60 = 43,200 minutes), the theoretical downtime budget is:

\[
43{,}200 \times (1-0.999)=43.2\ \text{minutes}.
\]

If `99.99%` is required over the same period:

\[
43{,}200 \times 0.0001=4.32\ \text{minutes}.
\]

The number is meaningful once a **real SLI** is defined: for example, the percentage of canary PromQL queries through the entrypoint returning valid metrics with data within the deadline. Measuring only `/-/healthy` on each replica does not reflect query correctness or Grafana's dependency on the gateway.

### 10.4. Query Capacity When Losing 50% of Nodes

Normally, two replicas each serve around 50% of queries via load balancing. When A dies, B may have to handle **all** concurrency.

If B was provisioned with CPU/memory barely sufficient for 50% load, query RTO may spike or B may OOM, triggering a cascading failure. HA capacity planning must reserve enough headroom or appropriate auto-scaling for N-1 workload.

Similarly, if the query layer runs two instances but both overload when one is lost, "having two frontends" does not guarantee the query SLO.

### 10.5. An SLO Summary Table

| Proposed SLO | Success Condition | What to Monitor |
|---|---|---|
| Scrape continuity | A replica continues recording samples within X seconds | Per-replica target `up`, timestamps |
| Query availability | Query entrypoint responds within deadline | External synthetic PromQL tests |
| Data completeness | Logical target data is complete in the range | Canary series, sample counts, warnings |
| Alert continuity | Critical alerts reach receivers within deadline | End-to-end synthetic alerts, AM peers |
| Historical durability | PV loss can be restored within RPO | Backup tests, object-store/backend ingest |
| N-1 capacity | Losing one node does not overload the remainder | CPU/RSS, concurrent queries, queues, latency |

These metrics are **reference templates**; each system selects its own threshold X and frequency according to business SLOs, as there is no single Prometheus default threshold.

## 11. HA Replication Is Not Horizontal Scaling via Sharding

### 11.1. Two Replicas Scraping Together Double the Cost

Suppose a Server scrapes 100,000 series every 15 seconds:

~~~text
One Server:
  100,000 samples every 15s ≈ 6,667 samples/s

Two HA replicas scraping all targets:
  A ≈ 6,667 samples/s
  B ≈ 6,667 samples/s
  Total scrape/ingest cost ≈ 13,334 samples/s
~~~

These values are hypothetical examples; histograms/native histograms and labels alter actual cost. **Each instance still processes ~6,667 samples/s**, so HA does not reduce per-instance ingest/TSDB pressure.

### 11.2. Sharding Differs in Purpose

Sharding partitions targets:

~~~mermaid
flowchart TB
  TA["Targets group A"] --> PA["Prometheus Shard 1"]
  TB["Targets group B"] --> PB["Prometheus Shard 2"]
  PA --> Q["Global Query"]
  PB --> Q
~~~

If each shard collects 50,000 series, per-node workload decreases. However, when Shard 1 dies, **all of group A stops being scraped** unless there is a separate shard replica/failover.

Sharding scales ingest **but does not automatically provide HA for a target**.

### 11.3. Sharded HA: Each Shard Has Two Replicas

A model combining scale and HA:

~~~mermaid
flowchart LR
  TA["Targets A"] --> A1["Shard 1 - Replica A"]
  TA --> A2["Shard 1 - Replica B"]
  TB["Targets B"] --> B1["Shard 2 - Replica A"]
  TB --> B2["Shard 2 - Replica B"]
  A1 --> Q["Global Query / HA dedup"]
  A2 --> Q
  B1 --> Q
  B2 --> Q
~~~

Two sharding groups × two HA replicas = **four Prometheus processes**. Each group has its own scrape redundancy; the query layer merges shards and deduplicates replicas using appropriate labels.

### 11.4. Rules for Replica vs. Partition Labels

- `cluster`, `shard`, `namespace`, or labels identifying **different partitions** must generally be preserved so they are not mistakenly deduplicated.
- `replica` identifies **copies of the same scrape partition** and is typically configured as the HA dedup label.
- Do not treat `shard` and `replica` as the same kind of label.
- If two shards scrape different subsets, the query layer must not treat shard 1 and shard 2 as the same series simply because they share a job name.

Each backend/query engine has its own semantics for partition/replica labels; verify the exact configuration rather than judging solely by nice-looking label names.

### 11.5. Aggregating Across Multiple Shards

A query such as:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

yields a system-wide SLI only if:

1. The query layer sees all required shards.
2. HA replicas are properly deduplicated.
3. No target is scraped redundantly **across two shards** or omitted due to faulty partitioning.
4. The `service` label has consistent meaning.
5. Partial response warnings are handled per the correctness policy.

A query returning a row in Grafana does not prove all shards were included.

### 11.6. When Should You Shard?

Consider sharding when bottlenecks stem from:

- Active series/cardinality exceeding what a single Server can handle.
- Sample ingestion throughput exceeding CPU/disk/WAL capacity.
- Too many targets/concurrent scrape connections.
- Query workloads that can be distributed by cluster/tenant/job.
- Wanting to isolate operational scale and failure domains.

Before sharding, inspect unbounded labels, sample intervals, histograms, and relabeling, because label-design mistakes multiply cost across shards too. HA and sharding must be **designed together**, without conflating the concepts.


## 12. Observing HA: Do Not Look Only at Replica Count

### 12.1. Four Signal Sets That Belong on an Operations Dashboard

| Signal Set | Examples | To Detect |
|---|---|---|
| **Process/TSDB** | `up` self-scrape from another monitor, process start time, head series, WAL errors | Prometheus crash/restart/OOM/storage |
| **Scrape/targets** | `up{job="checkout-api"}`, scrape duration, samples scraped, target count | Exporter/discovery/scrape error on one replica |
| **Query frontend** | Query success, latency, backend endpoints, partial warnings | Gateway/querier not serving properly |
| **Alerting** | Rule evaluations, alertmanager peers, notification errors | Lost alert pipeline or duplicate notifications |
| **Data freshness** | Canary/sample timestamps by target and cluster | Gaps even while HTTP server is alive |
| **Storage durability** | PV health, remote-write pending, block upload lag, backup age | Risk of data loss on disk failure |

A common issue: the main Grafana dashboard **depends on the very Prometheus cluster that is failing**. When the entire metrics plane dies, the dashboard disappears. Deploy an **external synthetic monitor** checking the query endpoint, scrape endpoints, or backend from outside the failure domain.

### 12.2. Checking That Both Replicas Are Truly Operational

If an independent monitoring Prometheus scrapes `/metrics` of Servers A and B:

~~~promql
up{job="prometheus-server"}
~~~

~~~promql
count by (cluster) (
  up{job="prometheus-server"} == 1
)
~~~

The second expression counts self-scrape targets currently equal to 1 among present metrics; compare this against **the expected replica count from inventory**, rather than assuming "count=1 means at least one is up so HA is healthy."

If a target series disappears completely, a query counting `up==1` may also miss the absent replica; an external target inventory and `absent`/`absent_over_time` on known labels help detect it. If A/B are scraped by the same monitor that fails, an out-of-band check must exist.

### 12.3. Each Replica Has Its Own Scrape Data

Query `/api/v1/targets` on each Server:

~~~bash
curl -fsS 'http://prometheus-a:9090/api/v1/targets?state=active'
curl -fsS 'http://prometheus-b:9090/api/v1/targets?state=active'
~~~

The JSON returns target health, last scrape, last error, and labels. When automating comparisons, extract only needed fields and handle actual schemas/versions; never post raw discovered labels containing sensitive information in tickets.

Compare:

- Target counts, health, and last errors per job.
- Job/instance sets after relabeling.
- Scrape intervals/timeouts from the loaded config.
- Raw `up` on A/B at the same time T, accounting for scrape offset.
- `cluster`/`replica` labels across remote/query backends.

### 12.4. Probing the Query Entrypoint with a Canary

An external monitor can call:

~~~bash
curl -G -fsS 'https://query.example.invalid/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}'
~~~

The URL `example.invalid` is a safe placeholder and does not point to a real service. The probe should verify:

1. HTTP 2xx and JSON body `status="success"`.
2. Expected series/logical targets are present, not unexpectedly empty.
3. Metrics/query complete within a latency bound.
4. Presence/absence of warnings or partial data.
5. Data is fresh enough relative to the scrape interval.
6. Logical series count does not double when both replicas return.

If the backend has a partial-response policy, use `jq` to extract warnings:

~~~bash
curl -G -fsS 'https://query.example.invalid/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  | jq '{status, error, warnings, infos, resultCount:(.data.result|length)}'
~~~

`warnings`/`infos` fields may vary by query implementation/version. **A 200 response with an abnormally low resultCount** can indicate a data outage; do not treat the probe as PASS merely because the server responded.

### 12.5. The Probe Source Must Not Depend Solely on the Monitored Target

Scenario:

~~~text
External monitor --GET /query--> query gateway
                                      |
                                 Thanos Querier
                                  /         \
                           Prometheus A   Prometheus B
~~~

If this monitor runs on **node A** and A is lost, the monitor dies too. Place the probe outside the A/B failure domain with an independent alert route; consider how probe metrics themselves are scraped and out-of-band alerting if the entire metrics pipeline dies.

### 12.6. Sample Freshness and Windows Without Samples

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

indicates the age of the sample currently selected by the instant selector, but is insufficient for series that have gone absent. You can inspect raw sample counts over a window:

~~~promql
count_over_time(up{job="checkout-api"}[10m])
~~~

`count_over_time` counts **samples in the range** of each series, not HTTP requests. When switching query layers/dedup backends, verify raw time-series and sampling semantics before comparing counts across replicas.

### 12.7. Comparing HA Data Before and After Failure

Record a clear evidence table:

~~~text
Timestamp UTC:
Active A?  Ready A?  Active targets A:
Active B?  Ready B?  Active targets B:
Query gateway healthy:
Query replica dedup enabled:
Query warnings:
Expected logical targets:
Observed logical targets:
Canary last sample timestamp:
External probe result:
Rule evaluation / alert path:
Remote write / object store status:
~~~

Distinguish **sample time** from **the time the HTTP query ran**; the two differ due to lookback and ingest delay.

## 13. Runbook When One Prometheus Machine Goes Down

### 13.1. Step 1 — Isolate Blast Radius and Avoid Causing a Second Failure

- Identify the failing node/process/PV, UTC timestamp, and network zone/AZ.
- Verify B is a replica of **the same scrape group**, not a different shard.
- Verify B is still Ready and able to scrape required targets.
- Do not delete A's WAL/TSDB to "bring it up quickly"; this can cause loss of unbacked-up data.
- Avoid deploying a new config/secret change simultaneously onto B while B is the surviving source.

**Prioritize keeping the remaining source healthy** before trying to fix A.

### 13.2. Step 2 — Verify the Query Endpoint

- Run an external synthetic query through the path Grafana actually uses.
- Check LB/query-layer health and StoreAPI endpoints A/B.
- If the query layer returns partial results, identify which source is missing and inspect `warnings`.
- Run canary/SLI queries to verify correct series/timestamps.
- If the LB still routes to A, adjust health checks/connection draining per the gateway runbook.
- Do not manually swap all Grafana datasources if the HA query layer can still serve B.

**Never declare recovery on an HTTP 200 if the query is empty or missing data.**

### 13.3. Step 3 — Verify Scraping on B

~~~bash
curl -i 'http://prometheus-b:9090/-/ready'
curl -fsS 'http://prometheus-b:9090/api/v1/targets?state=active'
~~~

Run on B:

~~~promql
up{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

If B is alive but targets show `up=0` due to a shared network failure, HA replica count cannot save ingestion. Check network policies/firewalls/DNS/exporters and avoid introducing further misconfiguration.

### 13.4. Step 4 — Verify the Alertmanager Path

- Is B still evaluating the `CheckoutUnavailable` rule?
- Do alerts after relabeling have identities compatible with AM dedup?
- Can B connect to at least one AM peer?
- Are AM cluster health/gossip/notifications stable?
- Are notifications reaching the actual receiver or hitting timeouts/retries?
- Is there duplicate noise due to an AM partition? Record per the fail-open policy.

Avoid haphazardly toggling alert rules during an incident; prioritize restoring the delivery path and placing silences according to authorization/procedure.

### 13.5. Step 5 — Assess Data Loss and Whether A Needs Restore

- Was it only a process crash on A, or was the PV lost?
- Is WAL replay feasible when A restarts?
- Were samples on B sufficient during A's downtime?
- Which critical data windows did the remote backend/object store receive?
- Were there query warnings from a missing source, or was only one redundant copy lost?
- Is the current RPO meeting or violating targets?

If restoring A, use a verified, version-compatible backup/snapshot—never mount B's PV onto A to "let A see data." When A returns, verify label identity, targets, and duplicate sample behavior.

### 13.6. Step 6 — Restore Replica Count and Capacity

- Place A/the new replica on a different node/failure domain from B.
- Verify the new replica's PVC/TSDB path.
- Confirm sufficient CPU/RAM/disk for workload and WAL replay.
- Ensure loaded config, feature flags, and rules match B.
- Ensure the query layer/LB recognizes A is Ready without routing too early.
- Once both are healthy, verify queries still **do not double-count**.
- Verify retention impact and ensure historical gaps are not masked by dashboards.

### 13.7. Step 7 — Record Actual Results

An incident closure record:

~~~text
Failure domain and root cause:
Failure start (UTC):
Time B continued scraping successfully:
Time query entrypoint resumed serving accurately:
Scrape RTO:
Query RTO:
Observed data gaps / RPO:
PromQL/SLI errors during failover:
Alerting path outcome:
Partial response/warnings:
Duplicate notifications:
Recovered replicas / PVs:
Follow-up actions:
~~~

Do not claim "zero downtime, zero loss" unless data proves it against the defined SLIs/RPO.

## 14. Controlled Failover Testing in a Lab

### 14.1. Prerequisites

Tests should run in a **dedicated lab environment with disposable data**. Required:

- Two Prometheus Servers configured with the same scrape targets and separate data paths.
- An exporter with test counters/gauges.
- A query entrypoint: LB or dedup-capable query layer.
- If testing alerts: a test Alertmanager cluster and test notification receiver.
- Observation path from an external monitor.
- Authorization to deploy/pause **only** the test instance.

This lesson **does not execute destructive commands**. In production, a change/rollback/maintenance plan and proper approval are required before conducting any chaos drill.

### 14.2. Baseline Before Injecting Faults

On each replica:

~~~bash
curl -fsS 'http://prometheus-a:9090/api/v1/status/buildinfo'
curl -fsS 'http://prometheus-a:9090/api/v1/status/config'
curl -fsS 'http://prometheus-a:9090/api/v1/targets?state=active'

curl -fsS 'http://prometheus-b:9090/api/v1/status/buildinfo'
curl -fsS 'http://prometheus-b:9090/api/v1/status/config'
curl -fsS 'http://prometheus-b:9090/api/v1/targets?state=active'
~~~

In the query backend, record `up`, `rate(http_requests_total[5m])`, logical series count, query warnings/partial status, timestamps, and current labels. Inspect rule evaluation/AM peers if testing the alert pipeline.

### 14.3. Simulating Loss of A

**In the lab only**, pause or stop **Prometheus A** without stopping the exporter/B/gateway. For example, if the Compose service is named `prometheus-a`:

~~~bash
docker compose stop prometheus-a
~~~

This is a **disruptive operation** and should only be run in an authorized lab. In Kubernetes staging, you may delete a test pod per the runbook, but do not copy production commands into the lesson to avoid accidental execution.

### 14.4. While A Is Down

- Does B still return `/-/ready` HTTP 200?
- Does B continue scraping `up{job="checkout-api"}` on cadence?
- How quickly do query frontend/Grafana queries for `up` and SLIs succeed?
- If the query layer deduplicates, is there still exactly one logical series/target?
- Do warnings appear when StoreAPI A disappears? Do partial/abort policies behave as intended?
- Are recording/alert rules still evaluated and sent via AM peers?
- Is there a sharp CPU/query pressure spike on B or the query frontend?

Record T0 and T-query-recovered; if a query returns 200 with the wrong series count, **do not count it as recovered**.

### 14.5. Recovering A

In the lab:

~~~bash
docker compose start prometheus-a
~~~

Afterward:

- Confirm A is Ready and WAL replay/recovery logs show no critical errors.
- Confirm A resumes scraping targets; a data gap on A during downtime is normal.
- Confirm the query frontend detects A's return without causing double counting.
- Confirm external labels and backend HA replica labels remain intact.
- Confirm Alertmanager does not send a burst of false duplicate notifications when A returns.
- If using object storage/remote receivers, check history and ingest lag.

### 14.6. What the Lab Results Must Answer

| Question | Evidence |
|---|---|
| Did A down stop scraping for the entire service? | Raw `up`/lastScrape on B |
| Did querying remain operational? | Successful query entrypoint canary |
| Were queries complete? | Expected series, data freshness, warnings |
| Was there double counting? | Service rate before/after, dedup label set |
| Did alerts continue? | Rule/AM/notification tests |
| Was there a historical gap? | `query_range` across failure T |
| Were there issues when A returned? | Readiness, head/TSDB, labels, sample correctness |
| Were RTO/RPO/SLOs satisfied? | Predefined timestamps/thresholds |

A lab that merely **kills one process and checks that Grafana still opens** is insufficient to prove the full HA design.


## 15. Choosing an HA Approach for Specific Needs

### 15.1. Single Prometheus Server

~~~text
Targets --> Prometheus Server --> Grafana
                      |
                 Alertmanager
~~~

Pros: fewer components, direct query/rules/local TSDB, suitable for labs and small systems. Cons: a single process/node/PV is an SPOF for scraping and querying. Acceptable when HA SLOs are not yet required and proper backup/restore exists.

### 15.2. Two Servers + an HA Query LB

~~~text
Targets --> A (TSDB A) --\
                          +--> Query LB --> Grafana
Targets --> B (TSDB B) --/
A/B alerts ---------------------> Alertmanager cluster
~~~

Pros: scrape redundancy, relatively simple HTTP query failover. Cons: LB **does not merge history** from A/B; switching backends on queries can introduce gaps/delays/counter differences. The LB itself must be HA.

### 15.3. Two Servers + HA-Aware Query Layer

~~~text
Targets --> A + sidecar --\
                           +--> HA-aware Query --> Grafana/ruler
Targets --> B + sidecar --/
A/B alerts ---------------------> Alertmanager cluster
~~~

Pros: the query layer can merge logical series and perform HA dedup, reducing gaps when a replica is lost. Cons: requires operating sidecars/stores/query backends, external labels, replica labels, partial response policies, and HA for Queriers/gateways.

### 15.4. HA Scrapers + Remote-Write Backend

~~~text
Targets --> Scraper A --remote_write--\
                                      +--> HA receiver/storage --> Query
Targets --> Scraper B --remote_write--/
                                      +--> Central rules/alerts
~~~

Pros: centralized storage/querying, easier coordination across multiple clusters or shards, backend can deduplicate by replica. Cons: queue/backpressure/receiver HA, ingest delay, RPO, and backend cost.

If scrapers run in **Prometheus Agent mode**, they still provide discovery/scraping/remote write, but **have no local PromQL/rules**. If the WAN/central backend goes down, Agents cannot serve fallback queries or evaluate local alerts.

### 15.5. Decision Table

| Criterion | Single Server | Two Servers + LB | HA-Aware Query | Remote Backend |
|---|---|---|---|---|
| One scraper dies, another source remains | No | Yes | Yes | Yes, if scrape replicas exist |
| One query backend dies, live endpoint remains | No | Yes, if LB is HA | Yes, if Query is HA | Yes, if backend is HA |
| Merge history from A/B | No | No | Yes, when configured properly | Depends on backend |
| Avoid double counting | Direct | LB picks one source/request | HA replica dedup | Requires dedup policy |
| Long-term retention beyond one PV | Needs backup | Not automatic | Depends on object store/backend | Depends on storage HA |
| Local query if WAN breaks | Yes, if Server alive | Yes, if LB path intact | Depends on live source/path | Possibly not if remote-only |
| Local querying/alerting | Yes | Yes on A/B | Yes on A/B or central | Needs separate backend/ruler |
| Scaling ingest via sharding | No | No when targets match | Needs additional partitions/shards | Possible, depending on design |
| Complexity | Low | Medium | Higher | High, backend-dependent |

**Do not choose an architecture based on container count.** Choose based on RTO/RPO, data completeness, failure domains, N-1 query capacity, and whether the operations team can sustain it.


## 16. Diagnostic Scenarios and Common Design Mistakes

### 16.1. A Lost, Grafana Returns HTTP 200 but Some Metrics Vanish

The LB failed over to B. B is Ready, yet `rate(http_requests_total[5m])` is empty for some targets.

**Likely cause:** B did not scrape those targets during the queried interval, has different discovery/config, or only has a single sample in the range. LBs do not merge TSDBs A/B. Check raw `up`, lastScrape, labels, and config on B against the expected target inventory.

### 16.2. Query Throughput Nearly Doubles After Adding HA

Two remote streams carry `replica=a/b`. Backend query `sum(rate(...))` nearly doubles even though actual traffic is unchanged.

**Likely cause:** HA dedup is disabled or the replica label is misconfigured. Compare raw series and query settings, testing before/after enabling dedup. **Do not divide results by 2**: when one replica goes down, dividing by 2 cuts metrics in half.

### 16.3. Duplicate Alerts Even Though Alertmanager Runs Normally

Two outgoing alerts have identical content but differ only in `replica`. Alertmanager may treat them as two distinct alerts.

**Check:** `alert_relabel_configs` on A/B, consistency of alertname/cluster/job/instance/severity, and AM gossip. Do not drop all labels; drop only the exact HA label on **the alert path**.

### 16.4. Both Prometheus Pods Die Together on a Node Failure

They were scheduled on the same node/AZ or shared the same PVC. `replicas: 2` only multiplies container count; it does not guarantee fault isolation. Check placement, anti-affinity/topology spread, PV class/failure domain, CPU/OOM, and shared secret/network dependencies.

### 16.5. Query Layer Returns Partial Results When One Store Goes Down

A fan-out query may return HTTP 200 while missing a shard/group. With two HA replicas of the same target, results may remain complete if the sibling source is healthy. With sharded targets, losing a shard loses an entire metric subset.

**Check:** warnings, partial-response policy, expected partitions, StoreAPI health, and canary series. Do not declare an "incident resolved" simply because Grafana renders a chart.

### 16.6. Receiver Down While Both Prometheus Instances Still Query Locally

This may be a **forwarding/backend** failure rather than a scrape failure. Inspect remote-write pending/failures, ingest receivers, WAL queues, auth/TLS, and data freshness; local samples may still be queryable on A/B while central queries go stale.

### 16.7. Shard 1 Dies, Shard 2 Remains Healthy

If shards 1 and 2 manage **different targets**, shard 2 will not scrape shard 1's targets. Surviving shard loss requires HA replicas within each shard or an active resharding/failover mechanism.

### 16.8. Quick Troubleshooting Table

| Symptom | Suspected Issue | What to Check |
|---|---|---|
| A/B Ready, Grafana 503 | Query LB/gateway/Querier failure | External query probe, DNS, TLS, upstreams |
| A down, B Ready, query missing range | B lacks samples | Raw query on B, target lastScrape |
| Grafana uses only A despite B healthy | Pinned datasource or LB missing B | Query endpoint config and routing |
| HTTP 200 query but missing a cluster | Partial response | Warnings, partition inventory |
| Double traffic after HA | Missing HA dedup | Replica labels/backend policy |
| Metrics from two clusters merged | Misconfigured cluster label | External labels/grouping |
| A/B fail to dedup | Labels differ beyond replica | Compare metric/job/instance/cluster identity |
| `rate()` fluctuates during failover | Scrape offset/reset/merge algorithm | Raw counters/timestamps |
| B missing some targets from A | Discovery/config drift | Individual `status/config` and `/targets` |
| Both Servers fail scrapes together | Shared exporter/network/cert | Failure domains, shared dependencies |
| Both pods lost together | Same node/AZ/storage | Placement, PV, OOM |
| Two replicas on different shards, one shard down | Mistook sharding for HA | Shard-to-replica mapping |
| A disk fails, B queries incomplete | TSDB not replicated | Backup/remote/object-store checks |
| Central missing recent samples | Remote write pending/receiver lag | Sender queues and data freshness |
| Object store missing recent data | Block upload not finished | Sidecar/live source and upload lag |
| `/-/healthy` 200 but query times out | Ready/query load differs from health | `/-/ready`, CPU, query concurrency |
| Notifications sent twice | Alert labels/gossip split-brain | Alert relabel, AM peer status |
| B alive but no alerts | Rule drift/AM connectivity | `/rules`, `/alerts`, AM URLs |
| Same binary version but different query results | Config/flags/data differ | Buildinfo, loaded config, and raw query |
| Dashboard shows 0 during telemetry loss | Filling no-data with 0 | External probe and absent logic |
| Query P99 degrades after A dies | B lacks N-1 capacity | CPU/RSS/concurrent queries/latency |
| Query SLO met yet history lost | Availability ≠ durability | RPO evidence/restore drill |
| Backup file exists yet restore fails | Version/consistency untested | Restore on test data |

### 16.9. First Eight Questions for On-Call

1. Which **query entrypoint** is Grafana hitting, and is it returning the right series?
2. Is the remaining replica Ready and successfully scraping critical targets?
3. Does the query have **warnings/partial data**?
4. Are results **double-counted** or missing shard/cluster labels?
5. Are rules and the Alertmanager path still functioning?
6. Are samples around failure time T present on B or in remote storage?
7. Do the query gateway and B have sufficient **N-1 capacity**?
8. Did any config change, deploy, secret update, DNS change, or network event coincide with the failure?

Without evidence, record **UNKNOWN** rather than assuming "HA is fine" from Ready pod counts.


## 17. Practice Exercises with Answers

### Exercise A — What Does Scrape Redundancy Mean?

Prometheus A and B run on two independent machines, both scraping job `checkout-api`. A dies at 10:00; B keeps scraping the targets. What kind of HA is this?

**Answer:** **Scrape redundancy**. B keeps collecting samples for B's own TSDB. That alone does not guarantee query endpoint HA, historical durability, or alerting path continuity.

### Exercise B — Do Two Servers Replicate WALs Automatically?

A holds local WAL/blocks on PV A. Does B automatically receive copies of those files merely by scraping the same target?

**Answer:** **No.** Two Prometheus Servers write separate TSDBs/WALs with no built-in clustered replication. If A loses its PV, you must evaluate what B collected and what the backend/backup retains.

### Exercise C — Does LB Failover Merge Data?

A has a sample at 10:02 that B lacks. A dies at 10:03; the LB fails over queries to B. Will A's sample automatically appear in queries to B?

**Answer:** No. A standard LB only picks one backend and **does not merge TSDB histories**. A query layer/remote store holding the corresponding data or a backup/restore is needed to access samples exclusive to A.

### Exercise D — Role of Readiness

During startup A is replaying WAL: `/-/healthy` returns 200 while `/-/ready` returns 503. Which endpoint should the LB use to decide whether A receives queries?

**Answer:** `/-/ready` is better suited for query routing because it returns 200 only when the Server is marked ready to serve queries. `healthy` does not guarantee query-readiness.

### Exercise E — Why Two Pods Aren't Enough for Node Failure

Two Prometheus pods run on the same worker node and use the same storage class whose volume resides on that node. The node dies. Can both go down?

**Answer:** Yes. Surviving a node failure requires **separate placement/failure domains**, dedicated PVs, and checks for shared dependencies. `replicas:2` alone does not provide HA against this failure mode.

### Exercise F — What Are External Labels?

Replica A has `external_labels: {cluster:prod-east,replica:a}`, and B has `replica: b`. Is local PromQL on A guaranteed to always see `replica=a`?

**Answer:** No. `external_labels` are added when communicating with external systems/sidecars per their respective semantics; they are not added by default to every stored local raw series when querying Prometheus A directly.

### Exercise G — Two Replicas and Double Counting

A remote query returns two series for the same target, differing only by the `replica` label. The sum of `rate(http_requests_total[5m])` across both equals 800 rps, while actual traffic is ~400 rps. Should you always divide by 2 (`800/2`)?

**Answer:** No. When one replica goes down or lags, dividing by 2 returns wrong numbers. You must use backend **HA dedup** on the proper replica label and verify correctness.

### Exercise H — Is `max without(replica)` Enough to Replace Dedup?

Someone chooses `max without(replica)` at each timestamp T to merge two counters. Does that guarantee proper handling of counter resets and gaps?

**Answer:** No. `max` is a value-level operator, not an HA merge algorithm. Resets, scrape offset, and staleness can lead to wrong results. Use a query backend with dedup designed for replicas.

### Exercise I — Does HTTP 200 Mean Complete Data?

Thanos Query uses a partial-response policy; one StoreAPI is down, yet it returns HTTP 200 with warnings and results from other stores. Can the "data completeness" SLI be marked PASS?

**Answer:** Not yet. You must check warnings, expected target/shard inventory, and data freshness. With an entire shard missing, the response may omit critical data despite HTTP success.

### Exercise J — Query Layer Missing the Replica Label

A/B use external label `replica=a/b`, but Query is not configured with `query.replica-label=replica`. Will Thanos automatically deduplicate properly?

**Answer:** No. You must configure the query backend to recognize the HA replica label while preserving partition labels that distinguish different clusters/shards.

### Exercise K — Two HA Replicas Sending Alerts Yet Still Getting Two Notifications

Alert labels from A/B differ only in `replica=a/b`. Which stage needs adjustment so Alertmanager can treat them as the same alert?

**Answer:** Use `alert_relabel_configs` (applied **after external labels**) to drop **the HA replica label on outgoing alerts** on both A and B, while preserving `cluster` and incident labels. Do not drop this label from remote metrics just to fix alerts.

### Exercise L — Does Alertmanager Evaluate PromQL?

Two Prometheus instances use Agent mode with no rule evaluator; 3 Alertmanager peers are deployed. Will `up==0` alerts be generated automatically?

**Answer:** No. Alertmanager receives/routes/deduplicates alerts; it does not run PromQL rule evaluation. You need a Prometheus Server/ruler where data is queryable.

### Exercise M — Does AM Gossip Promise Exactly-Once Notifications?

Two Alertmanager peer groups suffer a network partition, and each group sends one notification. Is this definitely a bug?

**Answer:** Not necessarily. Alertmanager HA favors **fail-open** behavior; duplicate notifications during a partition are an intentional trade-off to avoid losing alerts. Check gossip after partition recovery, and treat it as a bug only if it violates policy or expected behavior.

### Exercise N — Availability Math

Each replica has query-ready probability `p=0.99` and completely independent failures. What is the probability that at least one stays alive?

**Answer:**

\[
1-(1-0.99)^2=1-0.0001=99.99\%.
\]

This is an idealized model excluding LB/query gateway/target/network and correlated failures.

### Exercise O — 99.9% SLO over 30 Days

How many minutes of downtime budget does a hypothetical 30-day month have at a `99.9%` SLO?

**Answer:** `30×24×60=43,200` minutes; `43,200×0.001=43.2` minutes. You must define the SLI using real user queries, not merely pod status.

### Exercise P — HA and Sharding

There are two Prometheus instances: A scrapes namespace X, B scrapes namespace Y. When A dies, B keeps running. Is namespace X still being collected because there are two instances?

**Answer:** No. That is **sharding**, not per-shard HA. Keeping namespace X scraped requires a replica of shard X or explicit resharding/failover.

### Exercise Q — Sizing Two Shards with 2 Replicas Each

A system has two target shards and requires each shard to survive the loss of one replica. How many Prometheus processes are needed at minimum?

**Answer:** `2 shards × 2 replicas/shard = 4` processes, assuming both replicas in each shard are equivalent, storage/failure domains are properly separated, and query dedup is properly configured.

### Exercise R — Remaining Capacity When Losing One Query Node

Two Prometheus instances split query load 50/50, and each node has capacity for only 60% of total load. When A dies, can B satisfy 100% of query requests?

**Answer:** No. B can sustain only 60% of total load per the assumption; you need **N-1 capacity planning**, load shedding/circuit breakers, or additional resources, otherwise failover may trigger a cascading overload.

### Exercise S — Object Storage Uploads and Recent Data

Thanos Sidecar last uploaded a persisted block 90 minutes ago. A loses its disk and B is also missing some samples during those 90 minutes. Can you assert the bucket holds all hot data?

**Answer:** No. Head/WAL data not yet cut into a block or uploaded may exist only locally. You must assess live sources, receivers/hot storage, the object store, and backups against the true RPO.

### Exercise T — Remote Write Outage

Both local A and B are queryable, yet central queries stop updating after the receiver is down for a long period. Can you conclude scrape HA is healthy while the data pipeline is unhealthy?

**Answer:** Possibly, **if** fresh raw `up`/samples are verified on A and B. Inspect remote-write queues/retries/WAL truncation and the receiver; healthy local scraping does not guarantee central data completeness.

### Exercise U — Which Check Confirms Successful Query Failover?

After stopping A, `/api/v1/query` through the LB returns HTTP 200 but an empty vector for `up{job="checkout-api"}`. Can Query RTO be recorded as 0?

**Answer:** No. The Query SLI requires **accurate results matching the target inventory**, not merely HTTP 200. Record recovery only when the query endpoint serves valid data, while also measuring gaps/warnings.

### Exercise V — Testing Alerts Outside the Failure Domain

A monitor runs on node A itself scraping self-metrics of A/B. When node A dies, the monitor dies too. What design is better?

**Answer:** Place an external synthetic monitor outside the A/B failure domain with an independent alert route or separate monitoring tier, so loss of the entire metrics plane is detected. Avoid relying solely on self-monitoring on the failing node.

### Exercise W — On an HA Pair Losing A, Is Data Complete?

Suppose B scrapes identically to A and the HA-aware dedup backend is healthy. Can **zero data loss** be promised under every failure mode?

**Answer:** No. Both scrapers may lose network/exporter access simultaneously, data may not yet be durably persisted, or both PVs may be lost. Dedup only merges **existing samples**; it does not fabricate uncollected samples. RPO must be measured and accepted.

### Exercise X — Which Metric Reflects Availability vs. Correctness?

Suppose an external query canary reports 99.99% HTTP success, yet 2% of requests return warnings and omit one shard. Can the query data-completeness SLO be claimed at 99.99%?

**Answer:** No. HTTP availability and **data completeness** are two distinct SLIs. Partial responses must be excluded/counted per policy and compared against expected partitions/series.


## 18. Production Checklist: HA Scraping and Querying on Single-Machine Loss

### 18.1. Goals and Fault-Tolerance Scope

- [ ] **Separate** SLIs/SLOs defined for scrape continuity, query availability, and data completeness.
- [ ] Concrete RTO/RPO defined, without confusing query recovery time with tolerable data loss window.
- [ ] Failure domains enumerated: process, node, disk/PV, AZ, network, gateway, backend, credentials.
- [ ] Replicas are **independent** against the target failure modes, not merely `replicas:2`.
- [ ] N-1 query capacity documented for single-replica loss so the surviving replica does not overload.
- [ ] **Correlated failure** risks identified across shared configs, SDKs, secrets, targets, or networks.
- [ ] External monitor running outside the monitored failure domain itself.
- [ ] Query capability determined when WAN/central backend is lost, if required.

### 18.2. Scrape Redundancy and Separate TSDBs

- [ ] Two Prometheus Servers scrape **the same target set** for an HA group.
- [ ] Scrape configs/discovery/relabeling/intervals/timeouts are equivalent, with no unintended drift.
- [ ] Clear `cluster` and `replica` identifying labels configured for remote/sidecar use.
- [ ] No assumption that `external_labels` always appear on raw local PromQL series.
- [ ] Key targets verified via `/api/v1/targets` and raw `up` **on each replica**.
- [ ] Two replicas placed on different nodes/AZs per topology SLO.
- [ ] Each replica has its own PVC/`storage.tsdb.path`; no multi-writer share.
- [ ] CPU, RAM, disk, and PV capacity sufficient for workload when another component fails.
- [ ] Startup/readiness/liveness probes accommodate TSDB WAL replay.
- [ ] Automated rollouts/restarts cannot take down both replicas simultaneously.
- [ ] Tested that when one machine is lost, the remaining replica still reaches exporters.

### 18.3. Query Continuity and Correctness

- [ ] Identified the actual query entrypoint used by Grafana/API clients.
- [ ] Query LB/gateway or Query frontend itself is HA.
- [ ] Query backend health check uses `/-/ready` or equivalent readiness policy, not just TCP/health.
- [ ] If using an LB, understood that it **does not merge history** between A and B.
- [ ] If merged history is required, an HA-dedup-capable query layer/remote backend is present.
- [ ] HA replica label recognized by the backend, while **partition labels** are preserved so clusters/shards are not mis-deduped.
- [ ] When both A and B are alive, queries do not double-count traffic/series.
- [ ] `sum/avg/max without(replica)` are not used as general-purpose dedup.
- [ ] Query partial-response policy decided based on completeness SLO, rather than blindly accepting partial results.
- [ ] Query warnings and StoreAPI/receiver health stored/monitored.
- [ ] Canaries/queries check expected logical series and sample freshness, not just HTTP 200.
- [ ] When A goes down and recovers, queries do not double-count or lose key labels.
- [ ] Grafana no-data/null policy does not turn data gaps into false zeros.

### 18.4. Alerting HA

- [ ] Both A and B evaluate alerting rules requiring redundancy, validated with `promtool check rules`.
- [ ] Impact of external `replica` labels on alert identity checked.
- [ ] Consistent `alert_relabel_configs` configured (where needed) so outgoing HA-pair alerts share the same labels.
- [ ] Labels such as cluster, service, and instance needed to distinguish real incidents are not dropped.
- [ ] Prometheus sends alerts to **all Alertmanager peers**, not solely one LB in front of the AM cluster.
- [ ] Alertmanager peers connected via gossip with verified consistent routing/silences and notification state.
- [ ] Fail-open/duplicate-notification behavior during AM partitions understood and accepted.
- [ ] Tested that when A's rule evaluator goes down, B still generates proper alerts.
- [ ] Independent monitoring covers the Alertmanager/API/notification receiver path.
- [ ] AM HA is not mistaken for proof that local TSDB or query endpoints are HA.

### 18.5. Storage, Scaling, and Durability

- [ ] Understood that local Prometheus TSDB is **not clustered or replicated**.
- [ ] Backups/snapshots/restores **practically verified**, not merely file copies.
- [ ] Two Prometheus processes never write to the same live TSDB directory.
- [ ] Recognized that WAL and recent head samples are not necessarily uploaded to object storage immediately.
- [ ] If using Sidecar/blocks/object storage, block upload lag measured and live-to-historical gaps checked.
- [ ] If using remote write, pending queues, retries, receiver lag, and outage RPO monitored.
- [ ] Backend storage retention policy and RPO evaluated against requirements, not mistaking retention for an HA guarantee.
- [ ] If sharded, **each shard has HA replicas or explicit failover**, never confusing two shards with two replicas.
- [ ] Replica labels are not confused with shard/partition labels in the query layer.
- [ ] Memory, CPU, TSDB cardinality, WAL, query concurrency, and network capacity-planned for N-1.
- [ ] Two active–active replicas scraping the same group accounted as **multiplying ingest cost**, not load-splitting scale-out.

### 18.6. Runbook and Evidence-Backed Drills

- [ ] Runbooks exist to identify process/node/disk/AZ/network/gateway/backend failures.
- [ ] Test stopping one Prometheus conducted in a **dedicated lab**, without accidentally touching production.
- [ ] While A is down, measured that B continues scraping and the query endpoint serves valid data.
- [ ] Checked `query warnings`/partial responses during StoreAPI loss.
- [ ] Checked double counting and counter/SLI correctness before/after failover.
- [ ] Tested alert path from B through at least one AM peer and test notification receiver.
- [ ] Tested receiver/remote-write outage separately, verifying backlog and catch-up capability.
- [ ] Baseline raw queries and UTC timestamps recorded when A went down/recovered.
- [ ] Scrape RTO, Query RTO, and observed data gaps/RPO recorded for every drill.
- [ ] Upon recovering A, verified WAL replay/readiness, loaded config/targets, and HA labels.
- [ ] Never deleted WAL/TSDB blocks merely to speed up failover.
- [ ] Post-incident reviews update SLOs, topology, capacity, monitoring, and runbooks.

**Summary:** To "keep measuring and keep viewing metrics when losing a machine," at minimum you need **two independent Prometheus Servers scraping together** and **a query path with failover**. If a consistent data view across replicas is required, you must have an **HA-aware dedup/query layer or backend**. If alerting and durable history are needed, add **rule evaluators + Alertmanager HA + storage/backups**. HA does not mean zero data loss, does not automatically mean data correctness, and does not mean scaling ingest via sharding; each goal must be measured with its own SLI/RPO.

## 19. Official References

1. [Prometheus FAQ — Can Prometheus be made highly available?](https://prometheus.io/docs/introduction/faq/)
2. [Prometheus Storage — Local TSDB lacks clustering/replication, snapshots, and remote storage](https://prometheus.io/docs/prometheus/latest/storage/)
3. [Prometheus Configuration — external_labels, scrape_configs, alert_relabel_configs, Alertmanager destinations](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
4. [Prometheus Management API — health, readiness, reload](https://prometheus.io/docs/prometheus/latest/management_api/)
5. [Prometheus HTTP API — query, targets, rules, alerts, and status](https://prometheus.io/docs/prometheus/latest/querying/api/)
6. [Prometheus Alertmanager high availability — gossip, fail-open, notification dedup, and multi-peer destinations](https://prometheus.io/docs/alerting/latest/high_availability/)
7. [Prometheus Alertmanager — grouping, inhibition, dedup, and routing](https://prometheus.io/docs/alerting/latest/alertmanager/)
8. [Prometheus Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
10. [Prometheus Federation — /federate and limitations of federation sources](https://prometheus.io/docs/prometheus/latest/federation/)
11. [Prometheus Remote Write tuning — WAL reader, shards, queue backlog, and data loss window](https://prometheus.io/docs/practices/remote_write/)
12. [Prometheus Querying basics — lookback, staleness, time selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
13. [Prometheus Query functions — rate, timestamp, absent, count_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
14. [Prometheus Query operators — aggregation, sum, max, and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
15. [Prometheus Data model — time series labels and identity](https://prometheus.io/docs/concepts/data_model/)
16. [Thanos Query — HA replica dedup, QueryAPI, partial response strategies](https://thanos.io/tip/components/query.md/)
17. [Thanos Sidecar — StoreAPI, object-store block uploads, and local persistent storage requirement](https://thanos.io/tip/components/sidecar.md/)
18. [Prometheus Command-line promtool — check config, check rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
19. [Prometheus Agent Mode — comparing Server HA with Agent/remote-write scrapers](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)

**Version note:** This lesson uses current Prometheus and Thanos documentation verified as of 06/12/2026. Flag/field names, query-layer partial-response behavior, and HA dedup semantics may vary by deployed release; prioritize inspecting **build version, loaded config, HTTP responses, and the actual backend's documentation**. SLO measurements, outage timelines, hostnames, and configs in this lesson are **illustrative learning examples**, not measurements from a specific production system.
