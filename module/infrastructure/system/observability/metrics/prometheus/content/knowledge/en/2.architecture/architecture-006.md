# Each Prometheus Instance Manages Local Data and How That Shapes Redundancy Design

Prometheus is designed around the principle that **each server owns its own collection, storage, and query lifecycle**. One server discovers targets, scrapes metric endpoints, writes samples to its own on-disk TSDB, and executes PromQL, recording rules, and alerting rules. If you deploy two Prometheus servers monitoring the same set of services, **they do not automatically synchronize TSDB blocks, WAL files, or scrape histories with one another**.

This lesson belongs to the **Architecture** chapter of **OBSERVABILITY_METRICS_PROMETHEUS**. It forms the foundation for operating Prometheus across discovery, relabeling, labels, rules, TSDB, PromQL, Grafana, performance tuning, and cardinality management. The goal is to explain what happens when a Prometheus server or its disk fails and how to select redundancy appropriately for **collection, historical data, querying, and alerting**.

## 1. Data Lifecycle of a Standalone Prometheus Server

~~~mermaid
flowchart TB
  SD["Service discovery / static targets"] --> REL["Target relabeling"]
  REL --> SCR["Prometheus A: scrape /metrics"]
  SCR --> MREL["Metric relabeling"]
  MREL --> HEAD["A's TSDB Head + WAL"]
  HEAD --> BLOCK["A's Blocks / index / retention"]
  BLOCK --> QUERY["PromQL / recording rules"]
  QUERY --> GRAF["HTTP API / Grafana"]
  QUERY --> ALERT["Alerting rules / Alertmanager"]
  HEAD --> RW["Remote write if configured"]
  RW --> REMOTE["External remote storage"]
~~~

A single collection cycle passes through these primary steps:

1. **Discover targets:** use static config, Kubernetes service discovery, or supported discovery mechanisms to find endpoints to monitor.
2. **Relabel targets:** keep/drop targets, rewrite addresses, or attach labels based on metadata before scraping.
3. **Scrape:** send HTTP requests to the application or exporter and receive time-series samples. One target can expose many series sharing a metric name with different labels.
4. **Relabel metrics:** optionally drop or adjust scraped samples before ingestion.
5. **Local ingestion:** write samples into active in-memory structures and the on-disk WAL; data blocks are created, compacted, and managed according to retention.
6. **Query/rule evaluation:** PromQL and rules read the dataset residing on that server itself.
7. **External communication:** send alerts to Alertmanager, ship samples via remote write, or serve HTTP API responses to Grafana.

If Prometheus B exists, B repeats **that entire cycle independently** with its own scrape schedule, RAM, CPU, WAL, TSDB, network failures, discovery permissions, and retention. Metric names and labels may match between A and B, yet recorded samples are not byte-for-byte synchronized copies.

### 1.1. Local Does Not Mean Single Physical Disk Only

Local refers to **data ownership by one Prometheus process**:

- The storage directory is determined by the **--storage.tsdb.path** flag.
- Head/WAL hold recent data; blocks, index, and metadata serve storage and queries.
- Time- or size-based retention applies per TSDB.
- A server can use a persistent volume (PVC) in Kubernetes, but **each replica requires its own dedicated volume**.
- A query running on Prometheus A does not automatically query blocks located on machine B.

Never let two running Prometheus processes write to the same TSDB path or shared PVC expecting them to form a cluster. Local TSDB is not designed as a multi-writer store; doing so risks lock failures, corrupted data, or silent errors.

### 1.2. Why Don't A and B Have Identical Samples?

Suppose `checkout` exposes the Counter **http_requests_total**. A scrapes at 12:00:00 when the value is 1,000, while B scrapes at 12:00:04 when the value is 1,005. Fifteen seconds later, both machines receive slightly different values again. Even when scraping the exact same target, **timestamps and sample values per scrape can differ**. Running **rate()** on both servers can return slightly different results without any error.

~~~text
checkout:8000/metrics
   |                       |
   +-- scrape 12:00:00 --> Prometheus A --> TSDB A
   |
   +-- scrape 12:00:04 --> Prometheus B --> TSDB B

TSDB A: counter=1000 at 12:00:00
TSDB B: counter=1005 at 12:00:04
~~~

Consequently, a unified query system must recognize that these two series represent the same observed target and know how to **deduplicate** or select an appropriate replica. Naively adding **rate()** outputs from both A and B would double-count application traffic.

## 2. What Does Local TSDB Store?

| Component | Function | During an Incident |
|---|---|---|
| **Head** | Recent data currently being ingested and queried | Data not yet flushed to blocks requires recovery after a restart |
| **Write-ahead log (WAL)** | Logs writes to recover head data after certain crashes | WAL enables recovery if the volume survives; cannot recover data if the whole volume is lost |
| **Block** | Stores chunks, index, and metadata by time window; blocks are compacted | Losing the volume risks losing local history not backed up elsewhere |
| **Retention** | Limits data retention duration or size | Older data is pruned per each instance's policy |
| **Query engine** | Reads series present in local TSDB | Does not automatically fetch data existing only in another machine's TSDB |

WAL is a **local** recovery mechanism, not a WAL replication stream to Prometheus B. The fact that A can recover recent samples after a restart **does not** mean A receives all the samples B scraped while A was down. If a disk fails completely, both the WAL and blocks on that disk can be lost.

Three important architectural boundaries:

- **No default peer-to-peer replication** between standalone Prometheus TSDBs.
- **No leader election/quorum across local TSDBs** to agree on a single series stream.
- **No automatic backfill from B to A** after A crashes and comes back online.

Federation, remote write, backups, and systems like Thanos or Grafana Mimir can assist querying/redundancy in their own ways, but they do not alter these three boundaries unless those components are explicitly configured.

## 3. Which Layers Are Affected by a Failure?

| Incident | Prometheus A | Prometheus B | Consequence |
|---|---|---|---|
| A stops for 10 minutes, B stays up | Cannot scrape, query, or evaluate rules while down | Keeps scraping and evaluating rules on B | Monitoring continues via B; A has its own gap |
| A restarts, volume intact | Can recover recent data from WAL/blocks | Continues independently | B does not backfill A's missed history |
| Entire volume A lost | Samples stored only on volume A are lost | History on volume B survives if independent | Data durability relies on B or external backups/backend |
| Both on the same node, node fails | Stops | Stops | Two processes provide no HA against node failure |
| `checkout` target fails | Sees **up=0** if target remains configured | Typically sees **up=0** similarly | Prometheus HA does not fix a broken target |
| Network path A → target fails | May see **up=0** | May see **up=1** | Metrics reflect two distinct network paths |
| Remote write endpoint unavailable | TSDB A can still ingest locally | TSDB B can still ingest locally | External store misses/lags samples even while local TSDB stays healthy |

Separate four operational goals:

- **High availability:** if one server fails, is a working query/alert path still available?
- **Durability:** if a disk fails, how much historical data survives?
- **Continuity:** can graphs be viewed seamlessly during failover without gaps?
- **Alert reliability:** are incidents still detected and delivered without unnecessary duplication?

**Dual-scraping with two Prometheus servers only solves part of these goals**. If Grafana points only to A, A failing breaks Grafana even though B is alive. If A and B run identical rules but send alerts carrying different replica labels, Alertmanager may treat them as two separate alerts.

## 4. Basic HA Design: Two Prometheus Servers Dual-Scraping

The standard pattern uses **two independent replicas scraping all targets**. Place each machine and volume in separate failure domains whenever infrastructure allows.

~~~mermaid
flowchart TB
  subgraph T["Shared targets"]
    X["checkout-1 /metrics"]
    Y["checkout-2 /metrics"]
  end
  subgraph AA["Node / zone A"]
    PA["Prometheus A"] --> DA[("TSDB A")]
  end
  subgraph BB["Node / zone B"]
    PB["Prometheus B"] --> DB[("TSDB B")]
  end
  X --> PA
  X --> PB
  Y --> PA
  Y --> PB
  PA --> Q["Query / failover / dedup layer"]
  PB --> Q
  Q --> GF["Grafana"]
  PA --> AM["Alertmanager"]
  PB --> AM
~~~

Requirements for this design to work effectively:

1. A and B both receive target lists from reliable discovery sources, with consistent scrape and relabeling configurations.
2. Each replica has its **own storage path and PVC**, avoiding shared nodes or zones if surviving zone failures is required.
3. Each replica evaluates the rules requiring redundancy; alert deduplication rules must be defined.
4. Grafana or API consumers need a **query failover** path—ideally a query layer that understands **HA dedup** if unified time series are desired.
5. You must accept **higher scrape/ingestion load**: every target serves both A and B; each server stores its own copy of all series.

### 4.1. Example prometheus-a.yml

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prom-a

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8000
          - checkout-2:8000
        labels:
          service: checkout
          environment: production

  - job_name: linux_nodes
    static_configs:
      - targets:
          - node-1:9100
          - node-2:9100
~~~

B's configuration has the **same jobs, targets, and rule files**, changing only the replica label:

~~~yaml
# This shows only the differing section in B's config, not a complete file.
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prom-b
~~~

Hostnames in the example are illustrative; real deployments need DNS and network policies permitting both scrapers to reach targets. Validate configs with **promtool check config** and inspect **Status → Targets** on **each** replica.

### 4.2. Purpose of external_labels

The two labels play different roles:

- **cluster=production-vn:** the logical HA group the data belongs to.
- **replica=prom-a/prom-b:** identifies the specific scrape source so external systems can distinguish replicas.

**external_labels** are added when Prometheus communicates with external systems such as remote storage, federation, and compatible alerting paths. They **do not automatically appear when running PromQL against the local TSDB**, unless the labels are also attached via another path. Thus, inspecting **up{job="checkout"}** on a local Prometheus may not show **replica**; however, when samples ship to a backend performing HA dedup, the replica label identifies the origin.

If the same metric from A and B enters a centralized store with two different label sets, the store sees two time series prior to deduplication. An expression **sum(rate(http_requests_total[5m]))** over both sources without dedup can **double-count actual requests**. Stripping the replica label before ingesting into a receiver not designed for HA samples risks sample collisions or out-of-order timestamp errors. The right setup depends on the backend and must align **external labels + HA receiver/query config**.

### 4.3. HA Differs from Sharding

**HA scraping:** A and B **both scrape every target** so that if one fails, the other still collects everything.

**Sharding:** A scrapes target group X and B scrapes target group Y to split load. When A fails, group X loses its scraper unless extra replicas are deployed.

~~~text
HA:
  prom-a --> targets X, Y
  prom-b --> targets X, Y

Plain sharding:
  prom-a --> targets X
  prom-b --> targets Y

Sharding + HA:
  shard-X: prom-x1 and prom-x2 both scrape X
  shard-Y: prom-y1 and prom-y2 both scrape Y
~~~

Never use the phrase "two replicas" to claim HA if each server actually collects only half the targets. Choosing shard counts and replicas per shard depends on load, failure boundaries, and collection continuity requirements.

## 5. Querying and Visualization When One Server Fails

Suppose Grafana points its data source to **http://prom-a:9090**. If A stops, dashboards can fail to load data even while B is running. B's mere existence does not rewrite Grafana's URL or data source config.

| Deployment Approach | What It Solves | Limitations |
|---|---|---|
| Manually switch data source to B | Restores queries via operator action | Depends on manual intervention; A/B histories are not identical |
| Load balancer with health checks | Keeps one URL and fails over to live replica | Only picks a source; does not merge history or deduplicate |
| Query layer with HA dedup | Merges series across replicas for Grafana/API | Requires additional service and replica label config |
| Remote backend with query API and HA ingestion | Queries long-term data across multiple sources | Requires managing backend durability and cost |

A plain reverse proxy or load balancer **is not a TSDB merge engine**. When A and B hold slightly different historical segments, switching from A to B can alter chart shapes or expose a past gap where A had been offline.

### 5.1. External Components for Scaling the Architecture

- **Thanos Sidecar, Store, Query, and object storage:** can unify data across multiple Prometheus servers and store long-term blocks; the query layer provides deduplication based on replica labels when properly configured.
- **Thanos Receive or a remote write backend:** receives samples from Prometheus for storage/querying outside local TSDB.
- **Grafana Mimir and compatible systems:** provide centralized or distributed storage and querying, with HA handling on the receiver side depending on deployment.

These products have their own architectures. They do not make two Prometheus processes share a single WAL or cause A to automatically pull missing samples from B.

### 5.2. Federation Is Not a Backup

Prometheus federation lets another server scrape **a selected subset of series** from the **/federate** endpoint. It helps aggregate metrics across regions or monitoring tiers, but does not transfer full historical blocks and does not recover all samples missed during a source server's downtime. Never replace a TSDB backup plan with a federation job.

## 6. Recording Rules and Alerting Rules in a Redundant Setup

### 6.1. Recording Rules Are Evaluated on Each Replica

A recording rule running on A writes its **resulting series to TSDB A**. The same rule on B writes separately to **TSDB B**. Results can differ slightly due to scrape timing and received samples.

~~~yaml
groups:
  - name: checkout-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

If A fails, recording rule evaluation on A stops; B continues computing from the samples it holds. When shipping recorded series to a central store, the receiver must recognize these can be **two copies of the same recording rule** to prevent double-counting. Never assume a rules file deployed in two places is evaluated only once.

### 6.2. Avoiding Duplicate Alerts When Two Replicas Send to Alertmanager

Suppose both replicas run an alerting rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Unable to scrape checkout target"
~~~

When a target fails, both A and B can generate an alert. Alertmanager deduplicates based on **the label set of received alerts**. If A sends **replica=prom-a** while B sends **replica=prom-b**, the two alerts have distinct label sets and may be treated as two separate alerts.

A common pattern keeps the replica label when shipping samples to remote storage, yet **drops the replica label on the alert path**:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
~~~

This example applies when HA alerts are genuinely equivalent. You must inspect **the complete final label set** of the alert; labels like **cluster**, **service**, and **severity** must still be kept for accurate routing. If two replicas observe two distinct failures (such as a network partition on one side), keeping separate alerts may be useful to identify the exact source of the fault.

**Alertmanager HA is a separate concern.** Two Prometheus servers sending to a single Alertmanager still depend on that Alertmanager's availability. For alerting HA, deploy an Alertmanager cluster and configure appropriate connections and routing.

## 7. Remote Write, Snapshots, and Retention Solve Different Needs

### 7.1. Remote Write Is Not Peer-to-Peer TSDB Sync

Each Prometheus server can simultaneously write to local TSDB and ship samples elsewhere via **remote_write**:

~~~yaml
global:
  external_labels:
    cluster: production-vn
    replica: prom-a

remote_write:
  - url: https://metrics-backend.example.net/api/v1/write
    queue_config:
      max_shards: 20
      capacity: 5000
~~~

The URL and queue parameters are examples and must be tuned to your backend, throughput, and Prometheus version.

The remote write path typically uses queues, retries, and WAL data to transmit samples outward. If the external backend is disrupted, backlog grows; during prolonged outages or once local data drops out of retention needed for sending, **samples may be lost at the receiving system**. Local querying can continue operating if Prometheus keeps ingesting and disk space permits.

Never infer that if A loses its disk, remote write will **automatically download data back into TSDB A**. Remote write is an egress path; TSDB bootstrap/restore and remote read are separate mechanisms if needed.

### 7.2. Snapshots for Recovery After Disk Loss

Prometheus exposes an administrative endpoint to create TSDB snapshots; the admin API must be enabled to use it:

~~~bash
# Illustrative Prometheus startup:
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.enable-admin-api

# Create a snapshot via API from an authorized client:
curl -X POST http://localhost:9090/api/v1/admin/tsdb/snapshot
~~~

Snapshots are created inside Prometheus's storage directory; creating a snapshot **is not yet a safe backup** while it remains on the same volume at risk of failure. Copy snapshots to independent storage, restrict access to the admin API, and **test restoration** in an appropriate environment. For the most recent data in the head block, understand whether the API option includes the head in the snapshot, as that impacts RPO.

Arbitrarily copying files out of the TSDB directory while the server is actively writing can produce an inconsistent backup. Use the snapshot API or a filesystem snapshot mechanism designed to ensure consistency, and test restores.

### 7.3. Retention on Each Server

Example running Prometheus with a 15-day local retention policy:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=15d
~~~

Prometheus A has its own retention policy and disk usage; B does too. Once old data is pruned from A, **it can no longer be queried on A**. If the system needs multi-month visibility, configure sufficient retention on the queried system or a dedicated long-term storage backend.

Retention can also be bounded by size depending on version capabilities; when configuring it, leave safety headroom for WAL, head, compaction, and cardinality spikes. Never allocate exactly the estimated block size and let the filesystem fill up.

## 8. Selecting Redundancy Based on RTO, RPO, and Failure Domains

- **RTO (Recovery Time Objective):** maximum acceptable duration without query/alert capability before recovery.
- **RPO (Recovery Point Objective):** maximum amount of recent data acceptable to lose during an incident.
- **Failure domain:** blast radius that can fail together, such as a process, node, volume, availability zone, or cross-region network.

Suppose an organization requires that losing a single machine still allows querying metrics within minutes. Dual-scraping Prometheus servers placed in different nodes/zones with query failover fit better than two processes on the same node. However, requiring **zero historical data loss if both volumes are wiped** requires additional protection via a long-term backend/backups and isolated failure domains.

| Option | Loss of One Prometheus Process | Loss of One Volume | Historical Querying |
|---|---|---|---|
| **Single Prometheus + local TSDB** | Scraping/queries/rules stop | Risk losing history stored solely on that volume | Bounded by local retention |
| **Two Prometheus + independent volumes** | Surviving replica keeps scraping and evaluating rules | Copy on surviving replica may remain | Data and retention can differ slightly across replicas |
| **Two Prometheus + query HA/dedup** | Can query via healthy replica | Can serve data from surviving replica | Requires ensuring query layer and data sources stay available |
| **HA scraping + long-term storage backend** | Can continue ingesting/querying if backend is also available | Samples shipped/stored externally depend on backend durability | Can extend beyond local retention |
| **Periodic snapshot backups** | Does not automatically keep queries/scrapes continuous | Can restore from backup | Only accessible after restoring via proper procedure |

**RPO example:** if snapshots are backed up only every 6 hours and a volume is lost just before the next backup, samples newer than the latest snapshot cannot be recovered from that backup. Having B actively scrape reduces monitoring availability risk, yet does not automatically imply RPO = 0 for every failure scenario.

## 9. How Redundancy Increases Load and Cost

Approximate sample ingestion rate for one Prometheus server:

~~~text
samples_per_second ≈ sum across jobs of
  (target_count × active_series_per_target) / scrape_interval_seconds
~~~

For example, with **100 targets**, each exposing roughly **500 series**, scraped every **15 seconds**:

- One server holds about **50,000 active series** assuming stable labels and targets.
- One server ingests roughly **3,333 samples/second**, equivalent to **288 million samples/day**.
- Two replicas dual-scraping generate roughly **576 million samples/day across two TSDBs**, excluding recording rules, label churn, or complex sample types.

This is a **planning estimate**, not an actual measurement. Actual storage size depends on compression, WAL/head, index, churn, retention, label counts, and sample types. **Native histogram samples** can embed many buckets in a single sample, so you should not apply one fixed bytes/sample constant across all metrics.

Scaling considerations:

1. **Label cardinality:** labels like **user_id**, **request_id**, dynamic URLs, and emails multiply series counts; two replicas double ingestion cost for those series.
2. **Scrape interval:** cutting from 30 seconds to 15 seconds roughly doubles sample count over time if everything else stays constant.
3. **Recording rules:** new series generated by rules also consume local TSDB and may be remote written.
4. **Remote storage and HA dedup:** two replicas generate two write streams; the backend needs capacity and matching deduplication policies.
5. **Failure domains:** two volumes on the same node provide far less protection against node failure than independent volumes in distinct zones.
6. **Kubernetes:** StatefulSets can provision separate PVCs per replica; pair with topology spread/anti-affinity to limit shared failures. Scheduler rules do not replace query-path or external storage HA.

## 10. Monitoring Prometheus Itself to Catch Failures Early

A Prometheus server cannot reliably send an alert when **its own process has stopped completely**. You need another scraper or independent monitoring system checking liveness, connectivity, or API responses.

Operational metrics worth watching:

| Metric | Meaning |
|---|---|
| **up{job="prometheus"}** when scraped by another Prometheus | Is the monitored server still serving metrics? |
| **prometheus_tsdb_head_series** | Is the head series count spiking unexpectedly? |
| **prometheus_tsdb_head_samples_appended_total** | Is the ingestion rate rising or dropping abnormally? |
| **scrape_duration_seconds** | Are scrapes approaching timeout? |
| **scrape_samples_scraped** | How many samples does each target return? |
| **prometheus_remote_storage_samples_pending** | Is remote write building a backlog? |
| **process_resident_memory_bytes** | How much resident RAM is the process using? |

Depending on Prometheus version, internal metric names and labels can vary; check the **/metrics** endpoint of the deployed version.

Suggested queries:

**Count failing `checkout` targets on each Prometheus:**

~~~promql
sum by (job) (1 - up{job="checkout"})
~~~

**Rate of samples ingested into head over 5 minutes:**

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Track local head cardinality:**

~~~promql
prometheus_tsdb_head_series
~~~

**Track remote write queue when configured:**

~~~promql
prometheus_remote_storage_samples_pending
~~~

Note that **up{job="checkout"}** shows the scrape status of `checkout` targets from the perspective of the queried Prometheus. Meanwhile, **up{job="prometheus"}** must come from an independent scraper to detect when another Prometheus server goes down.

### 10.1. Runbook: Grafana Shows No Data After A Fails

1. Identify whether Grafana queries **A, B, a load balancer, or a query layer**.
2. Verify Prometheus B is alive and that **Status → Targets** and B's API endpoint work.
3. Check whether `checkout` targets on B show **up=1** and expected series appear.
4. If the query layer returns duplicate or empty data, inspect external labels, replica sets, and HA/dedup config.
5. Verify Prometheus A still has its volume/WAL and sufficient disk and RAM before restarting; never delete the WAL casually.
6. If using remote write, inspect backlog/errors and whether the backend accepts data.
7. Check alerting rules running on B and Alertmanager connectivity. Compare final label sets if duplicate notifications appear.

The runbook separates **target**, **scraper**, **TSDB**, **query path**, and **alert path** faults; each category requires a different fix.

## 11. Common Misconceptions and Design Mistakes

| Misconception or Mistake | Consequence | Fix |
|---|---|---|
| "Sharing one PVC between two Prometheus instances gives automatic HA" | TSDB write lock conflicts, corruption risk | Give each Prometheus its own storage path and volume |
| "Having replica B means restarting A fills missing data automatically" | Gap in A's local TSDB remains | Use a query layer/external backend if reading history collected by B is needed |
| "Putting a load balancer in front merges data" | HA histories and samples remain separate | Use a query layer supporting deduplication if needed |
| "No need for a replica label in a shared backend" | Risk of series collisions or double-counting | Design external labels and matching HA receiver/query rules |
| "HA scraping is the same as sharding" | Losing one shard stops collecting part of the targets | Every shard needs redundant replicas if fault tolerance is required |
| "Federation equals TSDB backup" | Only pulls selected series; does not copy full history | Use snapshots or purpose-built long-term storage |
| "Two Prometheus servers alone mean alerting HA" | A single Alertmanager remains a single point of failure; alerts can duplicate | Design Alertmanager HA and alert deduplication separately |
| "WAL can recover a lost disk" | The WAL is lost along with the volume | Back up outside the failure domain and test restores |
| "15-day retention still allows querying 1 year thanks to HA" | Both replicas hold data under separate retention limits | Add long-term storage if 1-year querying is required |

## 12. Lab Exercise: Simulating HA and Local TSDB Limits

**Context:** two `checkout` application instances, two Prometheus servers, and one Grafana instance. Each Prometheus scrapes the same `checkout` endpoints and uses its own dedicated volume.

### 12.1. Preparation and Verification

1. Run A with **--storage.tsdb.path=/data/prom-a** and **replica=prom-a**; run B with **/data/prom-b** and **replica=prom-b**.
2. Configure identical scrape jobs and recording/alerting rules on both machines.
3. Check **up{job="checkout"}** on A and B during normal application operation.
4. Compare timestamps and values of **http_requests_total** across both servers. Small differences are expected due to scrape schedules.
5. If using a query layer, verify it recognizes both replicas and deduplicates when computing aggregated **rate()**.

### 12.2. Failure Simulation

**Experiment A — stop Prometheus A:**

- Let B keep scraping while stopping A for much longer than several scrape cycles.
- Verify B continues serving queries and evaluating rules; A no longer responds to API calls while stopped.
- Restart A with its old volume; confirm earlier history still exists and **the outage gap when A did not scrape is not automatically backfilled by B**.

**Experiment B — switch query source:**

- Point Grafana exclusively at A and stop A: observe data failure.
- Switch to B or a failover-capable query layer to see how continuity depends on the query path.
- If a query layer reads both sources, compare **sum(rate(http_requests_total[5m]))** with and without HA dedup; note the double-counting risk.

**Experiment C — verify alerting:**

- Configure the same alert on A and B, then simulate `checkout` becoming unscrapeable.
- Check which labels Alertmanager receives and whether two alerts appear due to the `replica` label.
- Test configuring **alert_relabel_configs** appropriately so equivalent alerts share the same label set.

**Experiment D — test restore on lab data:**

- Create a snapshot and copy it **off volume A**.
- In a separate test environment, simulate losing volume A; confirm creating a new Prometheus A does not automatically pull history from B.
- Run the snapshot restore procedure and verify which data returns and which data falls outside the backup RPO.

Never test deleting volumes or WALs on a live production system. Recovery drills must only use reproducible lab environments and test data.

### 12.3. Self-Assessment Questions

1. **Why don't two servers scraping one endpoint produce byte-identical TSDBs?** Because scrapes occur at different timestamps and application states, and each server processes and stores independently.
2. **If A dies, does B still scrape?** Yes, if B is healthy and still reaches targets/discovery; B does not need A to scrape.
3. **If A restarts, does B automatically backfill the downtime gap into A?** Not automatically.
4. **Why is the `replica` external label useful?** External systems identify the HA sample source to manage copies and deduplicate correctly.
5. **Are two servers each scraping half the targets HA?** No; that is sharding, and each shard needs its own replicas if fault tolerance is needed.
6. **Do snapshots replace real-time HA?** No; snapshots restore data as of backup time, while real-time HA requires multiple active scrapers and working query/alert paths.

**Completion criteria:** ability to trace sample paths into independent TSDBs, deploy two Prometheus servers with separate volumes, explain WAL/retention boundaries, configure replica labels and query paths, plan redundancy around RTO/RPO, and diagnose losing one Prometheus server.

## Takeaways

- **Each Prometheus server independently manages TSDB, WAL, retention, scraping, and rule evaluation.**
- **Dual-scraping with two replicas provides collection redundancy**, but does not synchronize history or backfill downtime automatically.
- **HA, data durability, query continuity, and alert deduplication are distinct requirements**; architecture must address each explicitly.
- **Replicas must use independent storage**, ideally in separate failure domains.
- **external_labels and HA dedup** help external backends distinguish copies; Alertmanager requires controlling final alert labels to prevent duplicate pages.
- **Remote write, snapshots, federation, and query layers** serve separate roles. Choose according to RTO/RPO, retention, cardinality, and actual cost.

## References

- [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, retention, snapshots.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): external labels, scrape, alert relabeling, remote write.
- [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): sample shipping, backlog, and queue operations.
- [Prometheus – Federation](https://prometheus.io/docs/prometheus/latest/federation/): purpose and scope of federation.
- [Prometheus – Alertmanager high availability](https://prometheus.io/docs/alerting/latest/alertmanager/#high-availability): HA model for the alerting path.
- [Thanos – Documentation](https://thanos.io/tip/thanos/getting-started.md/): querying, sidecar, long-term storage, and HA data handling.
