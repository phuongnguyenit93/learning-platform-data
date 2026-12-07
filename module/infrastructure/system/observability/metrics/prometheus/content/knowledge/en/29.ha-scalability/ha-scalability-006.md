# Distinguishing Replication for Redundancy from Target Sharding for Load Distribution

## 1. The Problem: We Added Two Prometheus Instances, So Why Didn't Load Drop?

An operations team collects metrics from 400 targets with Prometheus. The current Prometheus manages roughly 600,000 active series, evaluates recording/alerting rules, serves Grafana dashboards, and writes to a local TSDB. When CPU/RAM rise, they spin up a second Prometheus with **the same scrape configuration** and are surprised that **each machine still scrapes all 400 targets**. Total requests to exporters nearly double; ingestion load per machine **is not halved at all**.

In another incident, a team splits 400 targets into two sets: Prometheus A scrapes 200 and Prometheus B scrapes 200. Load per machine drops; yet when B dies, **all 200 targets on B lose collection**. They **split load**, without creating **redundancy**.

Two actions that look identical—"add a Prometheus"—actually serve **two different goals**:

- **Replication for redundancy (HA replication):** two or more **independent** Prometheus instances collect **the same target set**; if one instance fails, the other still holds data for that set.
- **Target sharding for load distribution (target sharding):** partitioning the full target set into **disjoint subsets**; each Prometheus handles a slice of ingestion, reducing series/CPU/RAM/WAL per process.

An architecture needing both high target scale and single-instance fault tolerance typically combines **at least two HA replicas per shard**. However, query paths, rules, Alertmanager, source labels, and spare capacity must be designed properly.

This lesson belongs to the **HA and Scalability** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Concepts connect to scraping/discovery/relabeling, time-series identity, PromQL, recording/alerting rules, local TSDB, federation/remote storage, Grafana, cardinality, and operations.

**After this lesson, learners will be able to:**

1. Explain accurately how HA replication differs from target sharding.
2. Calculate Prometheus process counts and scrape/ingestion costs for an \(S\) shards × \(R\) replicas topology.
3. Determine blast radius and data-loss exposure when an instance, shard, or entire fault domain fails.
4. Design target ownership via static config, service discovery, target relabeling, or `hashmod`.
5. Understand `cluster`/`shard`/`replica` in `external_labels` and their effect on series identity.
6. Distinguish **query-layer HA dedup** from **Alertmanager notification dedup**.
7. Avoid summing two replicas into double traffic or missing a shard while reporting falsely healthy SLIs.
8. Place recording/alerting rules appropriately across local shards and the global query tier.
9. Run a lab featuring **two exporters, four shard Prometheus instances, and one global Prometheus**.
10. Plan migrations, failover tests, capacity headroom, and operational runbooks.

## 2. Three Scaling Forms Often Confused

### 2.1. Single Prometheus

~~~mermaid
flowchart LR
    T["400 targets"] --> P["Prometheus P0"]
    P --> TS[("TSDB P0")]
    TS --> G["Grafana / alerts"]
~~~

All targets depend on P0. Simple and easy to operate, yet:

- One instance failure stops scraping/rule evaluation across all targets.
- Head cardinality, WAL, compaction, and query working set concentrate on one process/volume.
- To grow capacity, you can **scale up** CPU/RAM/IOPS, yet a single failure domain remains without HA.

### 2.2. Two HA Replicas: Identical Data

~~~mermaid
flowchart TB
    T["400 targets"] --> A["Prometheus A (replica=a)"]
    T --> B["Prometheus B (replica=b)"]
    A --> VA[("TSDB A")]
    B --> VB[("TSDB B")]
    VA --> Q["Query / HA dedup per backend"]
    VB --> Q
~~~

**Each replica still scrapes all 400 targets.** Replicas have separate local TSDBs and should run in independent fault domains. When A dies, B keeps scraping—**provided** B can reach the exporters and does not suffer the same shared failure.

HA never means two processes writing to one WAL or one `/prometheus` directory. Sharing a writable filesystem **is not HA** and risks corrupting the TSDB.

### 2.3. Two Shards: Each Machine Holds Part of the Data

~~~mermaid
flowchart TB
    T["400 targets"] --> PART["Ownership / partition split"]
    PART -->|"200 targets"| S0["Prometheus shard 0"]
    PART -->|"200 targets"| S1["Prometheus shard 1"]
    S0 --> V0[("TSDB shard 0")]
    S1 --> V1[("TSDB shard 1")]
    V0 --> Q["Global query / federation / remote backend"]
    V1 --> Q
~~~

Each shard handles fewer targets and series. However:

- If shard 0 dies, **shard 0's 200 targets lose collection** without an HA replica.
- Querying shard 1 shows only **a subset of data**, not the whole system.
- To aggregate across all targets, you need a query layer/aggregation tier capable of seeing all shards.

### 2.4. Direct Comparison Table

| Criterion | HA Replication | Target Sharding |
| --- | --- | --- |
| **Goal** | Availability, surviving loss of an instance | Ingestion capacity/scale-out, reducing load per instance |
| **Target set** | Replicas of a shard **overlap completely** | Shards are **distinct**, ideally disjoint |
| **Samples/series per Prometheus** | Roughly equal to one original server for the same dataset | Roughly the assigned slice, depending on distribution |
| **Total load on exporters** | **Increases** due to scrapes by multiple replicas | Does not necessarily increase if each target has one owner |
| **System-wide ingest CPU/disk** | Scales up with replica count | Does not reduce total ingestion itself, plus operational overhead |
| **If one instance fails** | Sibling replica continues scraping the same targets | Failed shard's targets lose scraping unless redundant |
| **Query path** | Requires dedup when combining replicas | Requires fan-out/aggregation to cover all shards |
| **Alerting** | Must handle duplicate notifications | Must scope rules properly across shard/global tiers |
| **Historical data** | Each replica keeps its own local history | Each shard keeps local history of its own targets |
| **Can be combined?** | Yes | Yes |

**Key takeaway:** *Adding an identical copy* creates redundancy **without splitting load**. *Splitting targets* distributes load **without automatically creating redundancy**.

## 3. Looking at the Time-Series and Local TSDB Level

### 3.1. One Target Scraped by Two Replicas

Service `api-a` exposes a Counter:

~~~text
http_requests_total{
  job="checkout-api",
  instance="api-a:8000",
  method="GET",
  status="200"
} 42000
~~~

Prometheus A and B scrape that target every 15 seconds. They store:

~~~text
TSDB A: metric labels as above; samples at t=0,15,30,... (with real phase offset)
TSDB B: metric labels as above; samples at t=2,17,32,... (with real phase offset)
~~~

**Each replica holds an independent time series**; timestamps may differ, and Counter values may differ slightly due to scrape timing. Replicas do not need millisecond alignment for HA to work. However, aggregating across both without dedup produces **two observations of the exact same business load**.

### 3.2. Two Shards Splitting Targets

~~~text
Shard 0: api-a, api-c, api-e
Shard 1: api-b, api-d, api-f
~~~

Running on shard 0:

~~~promql
sum(rate(http_requests_total{job="checkout-api"}[5m]))
~~~

returns **the RPS of `api-a`, `api-c`, and `api-e`**, not the total across all six instances. Using it as a cluster-wide SLO while forgetting shard 1 yields wrong results even though PromQL returns valid numbers.

### 3.3. Local Labels and External Labels

Set on Prometheus `shard0-a`:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    shard: "0"
    replica: a
~~~

`cluster` denotes the cluster; `shard` denotes target ownership partition; `replica` distinguishes copies of **the same shard**.

Note that `global.external_labels` are normally attached **when interacting externally** such as federation, remote write, or alerting, rather than automatically appearing on local raw TSDB series. Querying `shard0-a` directly may **not display `replica`** on an application series; once shipped to the query tier, those labels appear. Always verify actual data paths before writing selectors.

### 3.4. Replica Identity Is Both Useful and Dangerous

When the query layer sees:

~~~text
http_requests_total{cluster="prod-east",shard="0",replica="a",instance="api-a:8000"}
http_requests_total{cluster="prod-east",shard="0",replica="b",instance="api-a:8000"}
~~~

it can tell both belong to **the same logical data source**. Yet if you run:

~~~promql
sum without (replica) (
  rate(http_requests_total{cluster="prod-east"}[5m])
)
~~~

PromQL **adds both rates**, roughly doubling real traffic; `without(replica)` only drops the label from the **grouping key** and is not HA dedup.

An HA-dedup-capable query tier must explicitly configure **which label distinguishes replicas** and **which remaining labels identify the same source**. Independent Prometheus instances do not form a cluster-wide dedup layer simply by setting external label `replica`.

### 3.5. Why Not Share a TSDB Between Replicas?

Local TSDB manages Head, WAL, chunks, block compaction, retention, and locks. Two Prometheus instances opening **the same writable data directory** simultaneously is not a supported replication model. Safe layout:

~~~text
Prometheus shard0-a → dedicated volume shard0-a
Prometheus shard0-b → dedicated volume shard0-b
Prometheus shard1-a → dedicated volume shard1-a
Prometheus shard1-b → dedicated volume shard1-b
~~~

They scrape their corresponding datasets without **sharing a writable filesystem**. Snapshot/backup/remote storage tools have different semantics and do not waive this requirement.

## 4. HA Replication: Designing Properly for Fault Tolerance

### 4.1. Minimum Conditions for an HA Pair

For A and B to provide true redundancy:

1. **Identical scrape dataset:** matching service discovery, target filters, metric relabeling, and application label contracts.
2. **Independent processes:** no shared local TSDB, and never turn one into a passive slave that skips scraping.
3. **Appropriate fault domains:** separate nodes/availability zones when aiming to survive node/AZ loss.
4. **Independent capacity:** the surviving replica must have enough resources for its scrape/query/rule workload when its partner is lost.
5. **Observable data paths:** detect which instance is missing, not merely that one replica still responds to queries.
6. **Clear alerting/query topology:** HA notification dedup differs from metrics query dedup.

Two replicas on the same host, volume, NIC, or AZ may **fail** to survive an outage of that host/AZ. The word "HA" alone does not guarantee zero missed metrics.

### 4.2. Active-Active, Not "Non-Scraping Standby"

The standard Prometheus HA model is **two replicas scraping simultaneously**:

~~~text
Exporter /metrics ← scrape ← Prometheus A
                 ← scrape ← Prometheus B
~~~

When A dies, B needs no command to begin scraping: B is already scraping. That is why HA reduces scrape gaps on instance loss, at the cost of:

- Extra HTTP scrape requests to exporters and network traffic.
- CPU/Head/WAL/chunks/storage on **each** replica.
- Extra remote-write egress or query/federation input when feeding both replicas to aggregation.
- Added complexity for rule evaluation and alert dedup.

**Never say two replicas "split the load" merely because two Prometheus Pods exist.** If both select all targets, each pod holds the entire dataset.

### 4.3. Limits of HA and Availability

HA cannot protect against shared failures:

- Source exporter DOWN → neither replica gets new data.
- Shared broken network policy/DNS → both lose scrapes simultaneously.
- Broken relabeling config rolled out simultaneously → both drop targets together.
- Shared Alertmanager/remote receiver failure → notifications/queries still break.
- Data schema/cardinality explosion → both OOM together despite HA.

Hence, test **common-mode failures**, use canary configs, enforce change management, and monitor externally.

### 4.4. Alertmanager Deduplicates Only Alerts with Identical Identity

Two HA Prometheus replicas can independently evaluate **the same alerting rules** and send alerts to Alertmanager. To prevent duplicate notifications, Alertmanager deduplicates by alert labelset/fingerprint. If `external_labels.replica` differs and appears in outgoing alert labels, the two alerts may **not share an identity**.

Deliberate configuration pattern on replicas:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager-a:9093"
            - "alertmanager-b:9093"
~~~

Meaning: **strictly on outgoing alerts**, drop `replica` so the same logical alert yields the same label fingerprint. Keep all labels distinguishing `cluster`/`shard`/`service` per design. This config **does not strip `replica` from remote-write samples** or deduplicate PromQL queries.

This is a skeleton; verify alert rule labels, external labels, Alertmanager HA routing/grouping, and actual scrape targets. If both replicas evaluate differing populations or retain differing labels, they will still send distinct alert identities even after dropping `replica`.

### 4.5. Notification Dedup Does Not Fix Data Double Counting

| Problem | Tool / Mechanism |
| --- | --- |
| Two identical alert instances produce two notifications | Alertmanager grouping/dedup, matching alert labels after alert relabeling |
| Two HA metric series of the same Counter double `sum(rate)` | Query layer/backend with HA dedup or proper replica selection |
| An entire shard dies and SLO computes over only the surviving shard | Coverage/inventory checks, querying all shards, HA replicas per shard |
| One process dies and loses its scrape targets | HA replication of **that exact shard**, across independent fault domains |

Never say "dedup" without specifying whether it is **metric sample** dedup or **notification** dedup.

## 5. Target Sharding: One Owner per Logical Target

### 5.1. What Is the Right Unit of Division?

A Prometheus scrape target is identified via service discovery, `__address__`, scheme/metrics path, and post-relabel labels. To split load, define an assignment function or rule:

\[
\mathrm{owner}(t)\in\{0,\ldots,S-1\}
\]

for each logical target \(t\) and \(S\) shards.

**Target-set requirements:**

- **Coverage:** every expected target is assigned to at least one shard.
- **No overlap outside HA:** a target must not be scraped by two **different shards** due to a faulty partitioning rule.
- **Identical results inside an HA pair:** both replicas of shard 0 must compute `owner(t)=0` for the exact same targets.
- **Reasonable stability:** as targets scale up/down or shard counts change, ownership shifts remain predictable.
- **Observable:** verify target counts, samples/s, Head series, and series churn per shard.

"Each target in exactly one shard" **does not mean only one Prometheus process scrapes the target** when a shard has two HA replicas; in that case, **both replicas of that shard** scrape it.

### 5.2. Approach 1: Explicit Assignment via a Target Label

With four targets:

~~~yaml
scrape_configs:
  - job_name: demo-app
    static_configs:
      - targets: ["app-a:8000", "app-b:8000"]
        labels:
          owner_shard: "0"
      - targets: ["app-c:8000", "app-d:8000"]
        labels:
          owner_shard: "1"
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "0"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

This config runs on **shard 0**. Shard 1 uses the same list/discovery but changes `regex: "1"`. Replicas A and B of the same shard share **the exact same `keep` rule**.

Notes:

- `owner_shard` is a target label used for partitioning; `labeldrop` removes it from sample labels prior to ingest if not needed for identity.
- Partitioning labels can be kept if required by the data contract, but must never change value per scrape.
- In dynamic systems, derive metadata from discovery (team/service/namespace/shard assignment) rather than static lists.
- If another team modifies `owner_shard` in discovery, targets can jump shards; monitor both old and new targets and plan rollbacks.

### 5.3. Approach 2: Partitioning with `hashmod` in Target Relabeling

Example for **shard 0 of two shards**:

~~~yaml
scrape_configs:
  - job_name: demo-app
    # Service discovery or static_configs must supply the exact same target universe
    # to every shard.
    static_configs:
      - targets:
          - app-a:8000
          - app-b:8000
          - app-c:8000
          - app-d:8000
    relabel_configs:
      - source_labels: [__address__]
        modulus: 2
        target_label: __tmp_shard
        action: hashmod
      - source_labels: [__tmp_shard]
        regex: "0"
        action: keep
~~~

On **shard 1**, change only `regex: "1"`. `hashmod` hashes the source labels and takes modulo 2; `__tmp_shard` is a temporary label stripped by Prometheus before ingest rather than stored as a normal metric label.

Pros: no manual per-target assignment. Cons:

- **No guarantee** two targets land in different buckets; both may hash to the same bucket.
- Balancing **target count** does not guarantee balancing **samples/s, series cardinality, scrape duration, or network bytes**.
- If `__address__` is unstable because Pod IPs change, targets shift shards.
- Changing `modulus` from 2 to 3 shifts ownership of **many targets**; this is a **migration**, not a side-effect-free scaling tweak.
- Does not create HA replicas automatically. Both replicas of a shard must share identical modulus/label inputs/keep regexes.

### 5.4. Hash on Address or Logical Identity?

If IP/port changes frequently while a workload has a stable service identity, consider hashing normalized discovery labels. Conversely, hashing solely on `service` can dump all targets of a huge service onto one shard.

**Good design needs data:** list targets, samples/s, scrape duration, active series, and churn per logical service, then pick partition keys/weights. Do not pin an entire team emitting millions of series onto one shard solely because their team name is fixed.

### 5.5. Partitioning Differs from Query-Time Label Filtering

A shard using target `keep` **never scrapes** the dropped targets. It holds zero raw samples for them. Running:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

on shard 0 evaluates only its subset; filtering `{shard="1"}` cannot pull shard 1's data out of shard 0's TSDB. Aggregation must reach **multiple sources** or a central backend holding all data.

### 5.6. Equal Target Counts Do Not Equal Balanced Load

| Target | Samples/s | Active Series |
| --- | ---: | ---: |
| `db-exporter` | 5,000 | 100,000 |
| `app-a` | 200 | 3,000 |
| `app-b` | 200 | 3,000 |
| `app-c` | 200 | 3,000 |

Two shards with "two targets each" will be wildly skewed if `db-exporter` lands alongside `app-a`. Distribute by **series/cardinality, ingestion throughput, query/rule load, and disk I/O**, while keeping stability. Cardinality does not always scale linearly with samples/s or CPU; a high-series target scraped infrequently differs in profile from a low-series target scraped every second.

### 5.7. Shard Scaling Changes Ownership, Not Just Machine Count

When scaling from 2 to 3 shards:

1. Snapshot inventory, target counts, and samples/s by current owner.
2. Select new partitioning and forecast which targets shift owners.
3. Provision new shards with volumes/permissions/limits and HA as required.
4. Test the new config on a canary before shifting traffic.
5. Time the cutover to avoid **zero shards scraping** or **unintended multi-shard duplicate scraping**.
6. Verify source labels/recording rules/Alertmanager and the query layer.
7. Measure coverage/double counting, not merely `up=1` on new pods.

Brief dual scraping during migration may be **intentional** to protect coverage, provided label identities or query/dedup isolate it to avoid skewed totals. Never claim "zero data loss" without checking timestamps/gaps.

## 6. Combining Both Goals: \(S\) Shards × \(R\) Replicas

### 6.1. 2 Shards × 2 Replicas Topology

~~~mermaid
flowchart TB
    T["System-wide target set"] --> OWN["Ownership partition"]
    OWN -->|"shard=0"| T0["Group 0 targets"]
    OWN -->|"shard=1"| T1["Group 1 targets"]
    T0 --> P0A["shard0-a"]
    T0 --> P0B["shard0-b"]
    T1 --> P1A["shard1-a"]
    T1 --> P1B["shard1-b"]
    P0A --> D0A[("TSDB 0a")]
    P0B --> D0B[("TSDB 0b")]
    P1A --> D1A[("TSDB 1a")]
    P1B --> D1B[("TSDB 1b")]
    D0A --> Q["HA-aware global query/backend"]
    D0B --> Q
    D1A --> Q
    D1B --> Q
    Q --> G["Grafana / global alerts"]
~~~

Each target belongs to **one shard**, yet is scraped by **all \(R\) replicas of that shard**. A 2×2 topology runs **4 Prometheus processes and 4 TSDB volumes**.

| Component | Target Set | Role |
| --- | --- | --- |
| `shard0-a` | Group 0 | Replica A of shard 0 |
| `shard0-b` | Group 0 | Replica B of shard 0 |
| `shard1-a` | Group 1 | Replica A of shard 1 |
| `shard1-b` | Group 1 | Replica B of shard 1 |

Each HA pair runs in parallel; if `shard0-a` dies, `shard0-b` still scrapes group 0. If **both `shard0-a` and `shard0-b` die**, group 0 loses collection. Shard 1 does not take over group 0 automatically without a **dedicated reassignment/failover mechanism**.

### 6.2. Process Count

With \(S\) shards and \(R\) replicas per shard:

\[
N_\mathrm{Prometheus}=S\times R.
\]

For example, 3 shards × 2 replicas = **6 Prometheus processes**. If the query tier runs a dedicated Prometheus or another backend, **do not count it as a shard scrape replica**.

### 6.3. Ingestion per Process and System-Wide

Let \(I\) be samples/second from targets if scraped **once**, excluding overhead. When split evenly:

\[
I_\mathrm{per\ process}\approx\frac{I}{S},
\]

and because each shard has \(R\) HA replicas:

\[
I_\mathrm{total\ local\ TSDB}\approx R\times I.
\]

**Assumptions:** all targets share the same cadence, sample load splits evenly, no drops/duplicates outside HA, and excluding self-scraping, recorded samples, query tier, or remote-write storage.

**Example:** \(I=80{,}000\) samples/s, \(S=4\), \(R=2\):

~~~text
8 Prometheus processes = 4 shards × 2 replicas
Each process ingests ≈ 20,000 samples/s
Total appended samples/s across 8 processes ≈ 160,000 samples/s
Total logical raw source metric throughput remains ≈ 80,000 samples/s
~~~

Whereas a single Prometheus ingested 80,000 samples/s, each new process ingests only ~1/4; **yet the system as a whole writes two copies for HA**. Remote write from each replica also creates extra egress and backend load unless destination HA dedup exists.

### 6.4. Scrape Request Rates

With \(T\) targets, each scraped once every \(s\) seconds by \(R\) replicas:

\[
\mathrm{scrapes/s}_\mathrm{system-wide}
\approx\frac{T\times R}{s}.
\]

Example \(T=600\), \(s=15\), \(R=2\):

~~~text
40 scrapes/s for one logical copy
80 scrapes/s when running 2 HA replicas
~~~

Changing \(S\) from 2 to 4 **does not alter total scrapes/s** across the same target set; changing \(R\) from 1 to 2 nearly doubles total scrapes/s. If scrape intervals differ across jobs, compute per job and sum.

### 6.5. RAM/CPU and Disk Do Not Scale Strictly Linearly

Ingestion splits by \(1/S\) per process, yet:

- Every Prometheus runs a Go runtime, scrape/rule schedulers, and baseline overhead.
- Query load can concentrate on specific shards or fan out across all replicas.
- Head series/series churn distributes unevenly, affecting RAM and WAL metadata.
- TSDB block compaction, caches, and restart/replay profiles depend on series shapes.
- Per-shard recording rules run across replicas, creating extra series; global rules carry separate query cost.

Therefore, never promise "doubling shards cuts CPU/RAM per machine by exactly 50%." Measure under planned peak load and reserve headroom.

### 6.6. An Illustrative Availability Formula

Suppose each replica's probability of being unavailable at observation time is \(p\), failures across replicas are **completely independent**, and each shard has \(R\) replicas. In this idealized model, the probability that all \(R\) replicas of one shard are down simultaneously is:

\[
P(\mathrm{shard\ down})=p^R.
\]

If all \(S\) shards are also independent, the probability that every shard group retains at least one live replica is:

\[
P(\mathrm{full\ scrape\ coverage})=(1-p^R)^S.
\]

Example \(p=0.01\), \(S=3\), \(R=2\):

\[
(1-0.01^2)^3\approx99.97\%.
\]

**Never use this number as a production SLA.** DNS, exporters, network policies, shared AZs, config bugs, and storage backends cause **correlated/common-mode failures**; two replicas are never truly independent. The formula illustrates only the theoretical redundancy effect of replica counts, not a replacement for fault-injection tests and telemetry-derived SLOs.

## 7. Blast Radius: Distinguishing "Lost Replica" from "Lost Shard"

### 7.1. Scenario Table for a 2×2 Topology

| Incident | Do Targets Still Have at Least One Scraping Replica? | Remaining Risks |
| --- | --- | --- |
| `shard0-a` stops | Yes: `shard0-b` | Query tier/dedup must see B; alerts must continue |
| Both `shard0-a` and `shard0-b` stop | **No** for group 0 | Group 0 targets lost; global SLO missing population |
| `shard1-a` stops | Yes: `shard1-b` | Remote/query load may shift; alert routing must stay stable |
| Group 1 source exporter dies | Both A/B still scrape, reporting `up=0` | HA Prometheus does not revive applications |
| Node/AZ holding both `shard0-a`/`shard0-b` fails | **No** for group 0 | Placing replicas in the same fault domain is dangerous |
| Global query tier dies | Shards keep scraping | Dashboards/global rules fail without an HA query tier |
| Shared Alertmanager dies | Local Prometheus may still evaluate alerts | Notifications fail to reach on-call |
| Broken discovery drops a target from shards | **No** for that target | Needs independent target-coverage/inventory checker |
| Both replicas of a shard OOM on labels | **No** for that shard | Correlated failure; fix instrumentation/cardinality |

### 7.2. Surviving on One Replica Differs from Uninterrupted Data

If `shard0-a` fails, `shard0-b` still scrapes the same targets, yet queries can still return "No data" if the datasource is **pinned to A**. The query tier must support fan-out/failover/dedup or Grafana datasources must fail over properly.

HA adds end-to-end value only when the **scrape → storage → query/alerts** path is redundantly designed. "Two Ready pods" does not prove Grafana and on-call still have data access.

### 7.3. Data Gaps Can Still Occur

Two replicas have independent scrape schedules, clock skew, and network paths. When one replica stops, the surviving replica's data may show phase/cadence offsets; query-layer dedup/failover may show transient shifts depending on implementation. Define scrape coverage and query SLOs against real measurements rather than promising absolute zero gaps.

### 7.4. Missing Source Differs from Value 0

If shard 1 stops and a global query runs:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

it may still return a positive number from shard 0. Traffic did not drop 50%; **part of the measured population disappeared**.

For accurate SLO reporting, maintain an expected-source inventory, alert whenever a shard/replica disappears, verify numerator/denominator completeness before summing, and distinguish "0 requests" from "No data."

## 8. Querying Data After Sharding or Replication

### 8.1. One Local Prometheus Does Not See All Shards

In a 2×2 topology, querying `http_requests_total` on `shard0-a` returns only group 0 targets; on `shard1-a`, only group 1 targets. Querying one replica locally is not a cluster-wide query.

With a Global Prometheus scraping federation from every shard/replica:

~~~yaml
scrape_configs:
  - job_name: federate-shards
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets:
          - shard0-a:9090
          - shard0-b:9090
          - shard1-a:9090
          - shard1-b:9090
~~~

Source Prometheus instances include `external_labels` (such as `shard` and `replica`) in federation output. `honor_labels: true` preserves source `job`/`instance` labels when they collide with Global's target labels. Global stores **the selected samples** at its own federation scrape cadence.

This **collects data together**, yet **does not automatically deduplicate HA replicas**. Keeping both A and B gives Global two copies of each series for the same logical target.

### 8.2. Double Counting When Running PromQL Directly

Suppose:

~~~text
shard0-a: real RPS group 0 ≈ 2
shard0-b: real RPS group 0 ≈ 2  (replica)
shard1-a: real RPS group 1 ≈ 4
shard1-b: real RPS group 1 ≈ 4  (replica)
~~~

On Global **without HA dedup**:

~~~promql
sum(rate(demo_business_requests_total[2m]))
~~~

returns roughly **12 RPS**, while total logical traffic is only **6 RPS**. That is **HA double counting**, not real traffic growth.

In a lab while both `a` replicas are healthy, a controlled comparison:

~~~promql
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
)
~~~

returns close to **6 RPS**. However, selector `{replica="a"}` **does not fail over to B when A dies**, so **never use it as a production HA query solution**. With a dedup-aware query layer, rely on that backend's dedup configuration to select/fail over replicas.

### 8.3. Why Is `max without(replica)` Only a Situational Approximation?

Some dashboards try:

~~~promql
max without (replica) (
  rate(demo_business_requests_total[2m])
)
~~~

Across series sharing identical non-`replica` labels, this picks **the maximum rate** among replicas rather than summing both. On steady data, it can look close to one source. Yet it **is not general HA dedup**, because:

- Replicas experience scrape jitter, offset Counter resets, staleness, and gaps.
- `max` can pick different replicas across timestamps, introducing spikes or distorted trends.
- For Gauges or Histograms with different semantics, "take max" is not equivalent to choosing a consistent stream.
- If another replica is an independent logical source lacking a shard/cluster label, it can merge **erroneously**.

Never equate PromQL aggregation operators with purpose-built storage/query deduplication on replica identity and timestamps.

### 8.4. Keeping SLI Inputs Accurate

To measure error ratio:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

If both replicas of every shard are counted twice **uniformly**, the ratio might still look right because numerator and denominator both double. Never rely on such luck:

- One replica of shard 0 drops out while shard 1 still has two → group weights skew.
- One replica suffers scrape gaps, Counter resets, or missing series.
- An entire shard drops out → ratio reflects only surviving shards.
- Clusters differ in error ratio and traffic volume; uneven duplication breaks the result.

Therefore, **deduplicate or logically select one copy per source** before computing global SLIs, and verify expected-source coverage.

### 8.5. Global Alerts and Recording Metrics Need the Full Population

If a rule generates:

~~~yaml
groups:
  - name: global-slo
    rules:
      - record: global:http_requests:rate5m
        expr: |
          sum(
            rate(http_requests_total[5m])
          )
~~~

on a non-deduplicating Global federation, the recorded metric stores **the double-counted sum**. Downstream queries selecting `replica` or deduplicating later **cannot undo an aggregate already computed wrong**.

Choose an **HA-aware query/recording data view** before writing cross-shard aggregate metrics. Recording must run only on normalized data.

### 8.6. When to Use Federation, Remote Write, or a Query Layer?

| Need | Suitable Direction | Cautions |
| --- | --- | --- |
| A few aggregated KPIs per shard | Federation with narrow `match[]` | Honor labels, replica double counts, data resolution |
| Querying raw metrics across shards | Fan-out query layer | Dedup and source availability; network/query cost |
| Multi-cluster, long retention | Remote write to dedicated long-term backend | Receiver quotas, backlog, HA dedup, storage cost |
| Inspecting one shard during an incident | Direct local Prometheus of that shard | Does not see targets on other shards |
| Service-wide HA dashboards | HA-aware query layer + coverage checks | Never pin to a single replica |

**Federation is not automatic Thanos/Mimir/Cortex**: scraping `/federate` merely pulls selected samples into Global's local TSDB. A simple federation layer does not automatically perform HA query dedup.

## 9. Alerting and Recording Rules in a Multi-Shard/Multi-Replica Topology

### 9.1. Division of Responsibilities

| Rule Type | Where to Run? | Why |
| --- | --- | --- |
| Target exporter-down alert | Every HA replica of the shard owning the target | Detects target DOWN; Alertmanager deduplicates notifications |
| App instance CPU/latency alert | HA replicas of the corresponding shard | Local data suffices for per-target evaluation |
| Per-service recording within one shard | Local shard, if scope is well-defined | Cuts expensive global queries |
| Cluster-wide SLO spanning multiple shards | HA-aware query/aggregation tier | Requires full population and dedup |
| Alert that a shard/replica disappeared | **Independent** monitoring with expected inventory | A dead shard cannot reliably alert on itself |
| Remote-write queue lag | Appropriate sender/receiver monitoring | Protects data freshness at the query tier |

A local rule:

~~~yaml
groups:
  - name: per-target-health
    interval: 30s
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="demo-business"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Application target scrape failed"
~~~

can run on replicas A and B of a shard. If one replica dies, its partner keeps evaluating alerts for that shard's targets. Still, Alertmanager must remain reachable from both, and alert identity/labels must be normalized appropriately.

### 9.2. Never Put a Global Alert on Each Shard Assuming Completeness

For instance, each shard running:

~~~promql
sum(rate(http_requests_total[5m]))
/
sum(rate(http_requests_total{status=~"5.."}[5m]))
~~~

Even **inverts numerator/denominator** relative to an error ratio. Even once fixed to:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

on shard 0 it is only **shard 0's error ratio**, not the whole service if targets span multiple shards. Compute proper numerators/denominators across the full population at the global query tier, and test when a shard goes missing.

### 9.3. Recording Rule Outputs Can Multiply

Suppose `shard0-a` and `shard0-b` run the same recording rule:

~~~yaml
groups:
  - name: service-rates
    rules:
      - record: shard:demo_business_requests:rate2m
        expr: |
          sum by (job) (
            rate(demo_business_requests_total[2m])
          )
~~~

When federating/remote-writing from both replicas, two versions of the same logical metric arrive (typically carrying `replica=a/b`). If Global runs `sum` over both, the recorded series **still double-counts**. Apply HA-aware selection/dedup or ingest one logical recording source with clear failover. Never rename recording metrics per replica and sum them as independent metrics.

### 9.4. Alert Identity, External Labels, and Alertmanager

Example alert labels in an HA pair:

~~~text
alertname="CheckoutTargetDown"
cluster="prod-east"
shard="0"
instance="api-a:8000"
replica="a"
~~~

Replica B differs only in `replica=b`. If Alertmanager sees both as distinct alert identities, duplicate notifications occur. Use `alert_relabel_configs` **to drop only the replica label for alert dedup**, following security/routing contracts and verifying in the Alertmanager UI.

**Do not arbitrarily drop `shard`** from alerts if shards can share `instance` names; conversely, do not retain `replica` in fingerprints when aiming for a single notification per HA pair.

### 9.5. Alertmanager HA Also Differs from Prometheus HA

Running multiple Alertmanager instances adds redundancy to **notification delivery**; it does not make Prometheus scrape more targets, split Prometheus TSDB, or merge metrics. Configure the Alertmanager mesh/peers/receivers for your environment and test dedup/notifications, especially when replicas fire simultaneously.

### 9.6. When Alerting Loses Input Data

If a shard dies, a global SLO alert evaluating across surviving shards may remain **silent** because the surviving subset looks healthy. Therefore, maintain a **separate availability alert path for Prometheus shards/replicas**:

- Track expected replica inventory from an independent source.
- Track scrape/federation/remote-write success per shard.
- Track data freshness per logical target group.
- When coverage falls short, flag **No data / observability degraded** instead of silently treating missing inputs as `traffic=0` or `error ratio=0`.

A monitoring system cannot rely solely on rules running inside a dead instance to report that the instance stopped running.

## 10. Capacity Planning for HA, Sharding, and Query Aggregation

### 10.1. Baseline Metrics to Measure Before Designing

From each Prometheus:

~~~promql
# Active series in Head.
prometheus_tsdb_head_series

# Samples appended/second.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# New series identities/second.
rate(prometheus_tsdb_head_series_created_total[5m])

# CPU cores/second used by process.
rate(process_cpu_seconds_total[5m])

# RSS bytes.
process_resident_memory_bytes

# Scrape duration and size per job/target.
scrape_duration_seconds
scrape_samples_scraped
~~~

Also inspect: rule evaluation duration/missed iterations, query range latency/QPS, WAL/compaction, disk free/IOPS, and remote-write queues. Specific self-metrics vary by version; check `/metrics` on your running instance before alerting on them.

### 10.2. An Illustrative Baseline Sizing Table

Suppose initially:

| Single Prometheus Metric | Measured / Assumed Value |
| --- | ---: |
| Targets | 800 |
| Samples/s | 60,000 |
| Active series | 1,200,000 |
| Peak CPU | 7.5 cores |
| Peak RSS | 22 GiB |
| Local retention | 15 days |

If split into **4 shards**, **2 HA replicas** per shard, under idealized even distribution:

| Metric | Per Process (Estimate) | System-Wide |
| --- | ---: | ---: |
| Prometheus processes | — | **8** |
| Targets/process | 200 | **1,600 target memberships across both replicas** |
| Samples/s | 15,000 | **120,000 samples/s written across processes** |
| Active Head series | 300,000 | **2,400,000 series copies** |
| Peak CPU | **Do not assume exact** 7.5/4 | Per-process baseline and rule/query overhead apply |
| Peak RSS | **Do not assume exact** 22/4 | Head + runtime/query/page-cache per process |
| Retention | 15 days per volume if required | Data duplicated across HA pairs |

The system has 800 logical targets, yet because two replicas scrape each target, total target memberships across processes equal ~1,600. The "2.4 million series copies system-wide" figure counts **across separate TSDBs**, not 2.4 million distinct metric identities after dedup.

### 10.3. Avoid Naive Division for RAM/CPU

Do not forecast "22 GiB / 4 = 5.5 GiB RAM" and set a 6 GiB limit per process. Runtime, Go heap/GC, Head indexes, mmap page caches, queries/recording rules, remote-write buffers, and uneven cardinality make cost non-linear.

Load-test each shard **with all replicas running**, and verify whether query traffic/alert routing shifting onto the survivor during single-replica loss causes resource pressure. Also test RTO/WAL replay on a shard.

### 10.4. Multiply Disk and Network Across the Right Components

With \(R=2\), each target normally receives two scrape HTTP requests per cadence. Local TSDB sample storage (before compression/retention) across HA replicas roughly doubles the logical dataset.

Remote-write egress can also double if **both replicas** push to the backend; whether the backend offers HA dedup/ingest dedup depends on product/configuration. Never assume remote writes from both replicas bill/store only once.

The query layer may fan out to \(S\times R\) backends for global raw queries; query results can be deduplicated by replica labels if supported. That feature consumes its own CPU/memory/network; it is not free.

### 10.5. Four Stress/Failure Scenarios to Verify

1. **Baseline:** all shards/replicas running; measure Head/RSS/CPU/IOPS/network and query SLOs.
2. **Peak/growth:** samples/s, series churn, and query QPS scaled to forecast; verify zero missed rules/scrapes.
3. **Single replica loss:** stop `shard0-a`, confirm B keeps scraping and global queries/alerts reroute properly.
4. **Full shard outage:** stop both A and B of shard 0, confirm the system **reports degraded coverage** instead of falsely healthy SLOs.

Where needed, add **AZ failure** or **remote storage outage** to check correlated failures. Never run destructive stress tests, induce storage errors, or generate unbounded labels in production.

### 10.6. Scale-Out Thresholds Must Be Measured Performance Thresholds

Sharding makes sense when:

- Single-process Head series/churn/CPU/RAM exceed benchmarks at planned peak even after optimizing labels and queries.
- WAL/compaction/volume IOPS and restart/replay RTO on a single TSDB grow too large.
- Failure isolation is needed across service groups or clusters.
- Query CPU cannot be isolated via a query tier/limits despite sufficient ingest headroom.
- Forecasted growth exceeds headroom within capacity-expansion lead time.

Conversely, if the sole problem is **a single Prometheus process crash causing outages**, evaluate **HA replication** first; adding shards alone simply creates more partitions vulnerable to data loss without redundancy.

Figures like 70–75% CPU/75% memory serve as **optional internal guardrails**, not "Prometheus hard limits." Maximum series count is likewise never a universal constant across versions/metric schemas.

## 11. When Do Query and Retention Architectures Need to Change?

### 11.1. Sharding Does Not Automatically Provide Query Federation

Sharding splits **scrape/ingest** load, yet a Grafana datasource pointing to one shard sees only that shard's slice. Choose explicitly:

- Direct per-shard querying for local debugging, filtering logical `shard`.
- Federation pulling **bounded recorded metrics**, recognizing lack of HA dedup and resolution limits.
- A dedicated query tier/backend with fan-out, HA dedup, caching/scaling, and retention policies.
- Remote write pushing from every shard/replica to a remote backend built for large-scale/long-term queries.

Never call just any queryable endpoint an "HA-aware dedup layer." Prove it recognizes `replica`, handles gaps, and prevents double counting.

### 11.2. Remote Write Is Not Sharding and Does Not Shrink Local Head

If both `shard0-a` and `shard0-b` remote-write:

~~~yaml
remote_write:
  - url: https://metrics-backend.example.invalid/api/v1/write
~~~

each process still scrapes shard 0 targets and still appends to local TSDB. Remote write adds queues/buffers, serialization CPU, network egress, and load on the receiver/long-term backend. **Enabling remote write does not split ingest load between 2 replicas**, nor does it eliminate local retention/TSDB headroom needs.

### 11.3. Multi-Tier Federation Thins Data Resolution

For example, source scrapes at 10s, regional federation at 30s, global federation at 60s. Global does not receive all 10s raw samples; it receives only samples sampled by each federation hop. Short-window SLO recording/alerting should therefore run close to the source or in a query tier preserving needed data and semantics.

### 11.4. New Shards Do Not Inherit Old Local History

When moving target ownership from shard 0 to shard 1, shard 1 **does not automatically inherit historical blocks** previously stored on shard 0. A 30-day Grafana query against shard 1 sees history only from cutover onward. Long-term queries require a storage/query architecture spanning ownership changes or supported data migration.

Never copy an open TSDB from an old shard to a new shard leaving both writing to the same directory. Never delete blocks/WAL to "clean up" after migration without following official snapshot/retention procedures.

## 12. Docker Compose Lab: Two Targets, Two Shards, Two HA Replicas/Shard

### 12.1. Goals and Practical Topology

The lab builds a minimal model, **not a performance benchmark**:

~~~mermaid
flowchart TB
    E0["Exporter0: 2 RPS"] --> P0A["shard0a"]
    E0 --> P0B["shard0b"]
    E1["Exporter1: 4 RPS"] --> P1A["shard1a"]
    E1 --> P1B["shard1b"]
    P0A --> GL["Global Prometheus /federate"]
    P0B --> GL
    P1A --> GL
    P1B --> GL
    GL --> R["PromQL: ~12 RPS naive vs ~6 RPS one logical copy"]
~~~

**Total 7 containers:** 2 Python exporters, 4 Prometheus scrape processes (two HA replicas per shard), and 1 Global Prometheus observing all replicas. Each Prometheus gets its **own named TSDB volume**. Host resources must handle multiple processes; skip running if your machine has limited RAM/CPU or another Prometheus occupies those ports.

The lab uses **static `owner_shard` labels** instead of `hashmod` to ensure `exporter0` lands on shard 0 and `exporter1` on shard 1 every run. `hashmod` was covered in section 5 and is good to test separately; with just two targets, `hashmod` **does not guarantee** one target per bucket.

**What the lab proves:**

1. Replicas A and B in **the same shard** both hold data for their assigned exporter.
2. Shard 0 **does not** scrape `exporter1`; shard 1 **does not** scrape `exporter0`.
3. Global federation receives **4 series sets** distinguished by `shard`/`replica`.
4. `sum(rate(...))` on Global **double-counts** traffic without HA dedup.
5. Stopping one replica leaves the exporter scraped; stopping an entire shard loses collection.
6. A Global query reading only present series can **silently omit a missing shard**.

Do not extrapolate production CPU/RAM sizing or HA uptime from this lab. The code avoids high-cardinality explosions, never fills disks, and accesses the Internet only to pull images/packages.

### 12.2. Files and Directory Layout

Create seven files **in a dedicated lab directory**:

~~~text
ha-vs-sharding-lab/
  app.py
  shard0a.yml
  shard0b.yml
  shard1a.yml
  shard1b.yml
  global.yml
  compose.yaml
~~~

`shard0a.yml` and `shard0b.yml` differ only in `replica`; `shard1a.yml` and `shard1b.yml` similarly. Keeping them separate avoids templating tools or environment variable substitution that Prometheus runtime configs do not universally handle.

### 12.3. Synthetic Values and Expected SLI

Each exporter increments a Counter every 5 seconds:

| Exporter | HTTP 200/tick | HTTP 500/tick | Total/tick | Logical RPS |
| --- | ---: | ---: | ---: | ---: |
| `exporter0` (shard 0) | 9 | 1 | 10 | **2 RPS** |
| `exporter1` (shard 1) | 18 | 2 | 20 | **4 RPS** |
| **Total** | **27** | **3** | **30** | **6 RPS** |

Overall logical error ratio:

\[
\frac{3}{30}=10\%.
\]

With two HA replicas per shard, **each replica observes the full Counter of its shard's exporter**. Non-deduplicated Global sees RPS:

~~~text
shard=0, replica=a: 2 RPS
shard=0, replica=b: 2 RPS
shard=1, replica=a: 4 RPS
shard=1, replica=b: 4 RPS
-------------------------
Naive sum:          12 RPS (double-counted)
Logical traffic:     6 RPS
~~~

The naive error ratio still reads **10%** because numerator and denominator double identically. This is a **critical trap**: an accurate-looking ratio **does not prove the dataset is deduplicated**. Once an HA replica or full shard drops out, weights skew and the ratio breaks.

### 12.4. `app.py`: Exporter with Counter and Gauge

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "0")
if PROFILE not in ("0", "1"):
    raise ValueError("PROFILE must be 0 or 1")

EVENTS_PER_TICK = {
    "0": {"200": 9, "500": 1},
    "1": {"200": 18, "500": 2},
}

requests = Counter(
    "demo_business_requests",
    "Synthetic requests for comparing HA and target sharding.",
    ["status"],
)
queue_depth = Gauge(
    "demo_business_queue_depth",
    "Synthetic bounded queue depth.",
)

ok = requests.labels(status="200")
errors = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
tick = 0
while True:
    tick += 1
    ok.inc(EVENTS_PER_TICK[PROFILE]["200"])
    errors.inc(EVENTS_PER_TICK[PROFILE]["500"])
    queue_depth.set((tick + int(PROFILE)) % 11)
    time.sleep(5)
~~~

The Prometheus Python client exports Counter `demo_business_requests` as `demo_business_requests_total`. Status labels take only `"200"` and `"500"`; the Gauge carries no request ID label. To prove which exporter emitted data, use `instance` attached by the target scrape config.

### 12.5. `shard0a.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "0"
    replica: a

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "0"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

This file scrapes only `exporter0`; both targets exist in the input config, yet `keep` filters out `exporter1` **before scraping**. `owner_shard` serves only partitioning and is dropped from target labels prior to ingest. `shard="0"` is an **external label** helping the query tier distinguish logical datasets; it need not be attached as a raw application metric label in local TSDB.

### 12.6. `shard0b.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "0"
    replica: b

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "0"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

Compared to `shard0a.yml`, **only `replica` differs**. These are two Prometheus HA replicas sharing identical target ownership. If one file used `regex: "1"`, it would **no longer** be a valid replica of shard 0.

### 12.7. `shard1a.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "1"
    replica: a

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "1"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

Differs from shard 0 in **`external_labels.shard="1"`** and `keep regex "1"`. Replica A of shard 1 scrapes only `exporter1`.

### 12.8. `shard1b.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "1"
    replica: b

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "1"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

`shard1a`/`shard1b` share target ownership and differ only in external label `replica`. On `/targets`, both must show **the same `exporter1` target UP** while not scraping `exporter0`.

### 12.9. `global.yml`: Federation Does Not Automatically Dedup HA

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: global-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: federate-shards
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 15s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{__name__=~"demo_business_.*"}'
    static_configs:
      - targets:
          - "shard0a:9090"
          - "shard0b:9090"
          - "shard1a:9090"
          - "shard1b:9090"
~~~

**Why `honor_labels: true`?** Source Prometheus instances export `job="demo-business"` and `instance="exporter0:8000"` or `exporter1`. Global scrape targets `shard0a:9090`... carry `job="federate-shards"`; with `honor=false`, business labels would rename to `exported_job`/`exported_instance`, breaking queries.

When sources include `external_labels={cluster,shard,replica}` on `/federate`, Global stores **four distinct series identities** for the two logical exporters. This is deliberate so you can observe **double counting**. Global is a local Prometheus TSDB, **not an HA-aware query layer**.

### 12.10. `compose.yaml`

~~~yaml
services:
  exporter0:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: "0"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  exporter1:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: "1"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  shard0a:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard0a.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard0a.yml:/etc/prometheus/shard0a.yml:ro
      - data-shard0a:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on: [exporter0, exporter1]

  shard0b:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard0b.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard0b.yml:/etc/prometheus/shard0b.yml:ro
      - data-shard0b:/prometheus
    ports:
      - "127.0.0.1:19091:9090"
    depends_on: [exporter0, exporter1]

  shard1a:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard1a.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard1a.yml:/etc/prometheus/shard1a.yml:ro
      - data-shard1a:/prometheus
    ports:
      - "127.0.0.1:19092:9090"
    depends_on: [exporter0, exporter1]

  shard1b:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard1b.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard1b.yml:/etc/prometheus/shard1b.yml:ro
      - data-shard1b:/prometheus
    ports:
      - "127.0.0.1:19093:9090"
    depends_on: [exporter0, exporter1]

  global:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/global.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./global.yml:/etc/prometheus/global.yml:ro
      - data-global:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on: [shard0a, shard0b, shard1a, shard1b]

volumes:
  data-shard0a:
  data-shard0b:
  data-shard1a:
  data-shard1b:
  data-global:
~~~

The lab provisions **five separate TSDB volumes for five Prometheus processes**. No pair shares a volume. Host ports bind strictly to `127.0.0.1`, and exporter ports are not published directly. `latest` tags, runtime `pip install`, and 6h retention simplify learning; production requires pinned versions/digests, secret management, authenticated Prometheus HTTP APIs, backups/restores, and storage sizing.

**Lab limitation:** running five Prometheus processes simultaneously has noticeable CPU/RAM overhead relative to two tiny exporters. Avoid running on resource-constrained shared machines. You can scale down targets or skip Grafana to keep testing safe; avoid uncontrolled stress or filling volumes.

### 12.11. Starting Up and Validating Configs

In the directory with all seven files:

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=50 exporter0
docker compose logs --tail=50 exporter1
docker compose logs --tail=50 shard0a
docker compose logs --tail=50 shard0b
docker compose logs --tail=50 shard1a
docker compose logs --tail=50 shard1b
docker compose logs --tail=50 global
~~~

Check Prometheus config syntax:

~~~bash
docker compose exec shard0a \
  promtool check config /etc/prometheus/shard0a.yml
docker compose exec shard0b \
  promtool check config /etc/prometheus/shard0b.yml
docker compose exec shard1a \
  promtool check config /etc/prometheus/shard1a.yml
docker compose exec shard1b \
  promtool check config /etc/prometheus/shard1b.yml
docker compose exec global \
  promtool check config /etc/prometheus/global.yml
~~~

**Browser UIs/APIs:**

~~~text
Global query: http://127.0.0.1:9090/
Shard 0 A:    http://127.0.0.1:19090/
Shard 0 B:    http://127.0.0.1:19091/
Shard 1 A:    http://127.0.0.1:19092/
Shard 1 B:    http://127.0.0.1:19093/
~~~

Docker Compose `depends_on` controls startup order only and **does not** wait for exporters to finish installing `prometheus-client` or Prometheus sources to become Ready. A few initial `up=0` scrapes do not mean sharding is broken; check container logs, `/targets`, and wait for enough samples before evaluating `rate[2m]`.

### 12.12. Step A — Verify Target Ownership

On `shard0a` and `shard0b`:

~~~promql
up{job="demo-business"}
~~~

Expect **only**:

~~~text
{job="demo-business",instance="exporter0:8000",...} 1
~~~

On `shard1a` and `shard1b` with the same expression, expect only:

~~~text
{job="demo-business",instance="exporter1:8000",...} 1
~~~

Also run:

~~~promql
# On shard0a/shard0b: must be empty.
up{job="demo-business",instance="exporter1:8000"}

# On shard1a/shard1b: must be empty.
up{job="demo-business",instance="exporter0:8000"}
~~~

**Interpretation:** `up=1` confirms a target is actively scraped. An empty query for a target filtered out by `relabel_configs` `keep` means that shard **does not own that target**, **not** that the exporter is down. To check whether `exporter1` is DOWN/UP, query shard 1, which owns it.

### 12.13. Step B — HA Replicas Scraping the Same Target Together

On both `shard0a` and `shard0b`:

~~~promql
demo_business_requests_total{job="demo-business"}

sum(
  rate(demo_business_requests_total{job="demo-business"}[2m])
)
~~~

Expect close to **2 RPS** on **each** shard0 replica. Similarly, on both `shard1a` and `shard1b`, close to **4 RPS** on each replica.

Similar values do not mean they share one TSDB. Opening `/status`, `/targets`, or inspecting Compose volumes confirms each process stays independent. Counter timestamps can differ slightly due to unsynchronized scrapes.

### 12.14. Step C — External Labels Flowing into Global Federation

On Global query (port 9090):

~~~promql
demo_business_requests_total
~~~

Expect distinct series:

~~~text
{cluster="ha-lab",shard="0",replica="a",instance="exporter0:8000",status="200",...}
{cluster="ha-lab",shard="0",replica="b",instance="exporter0:8000",status="200",...}
{cluster="ha-lab",shard="1",replica="a",instance="exporter1:8000",status="200",...}
{cluster="ha-lab",shard="1",replica="b",instance="exporter1:8000",status="200",...}
~~~

Each exporter also emits `status="500"`, so expect **8 Counter series on Global** (2 exporters × 2 HA replicas × 2 status values), plus Gauge series if queried separately. `job="demo-business"` from the source must stay preserved thanks to `honor_labels: true`.

Check series count by shard/replica:

~~~promql
count by (shard, replica) (
  demo_business_requests_total
)
~~~

Expect **2 Counter series** per shard/replica once ingestion stabilizes; this is the **time-series count**, not request count or samples/s.

### 12.15. Step D — Observe Double-Counted Total RPS

On Global:

~~~promql
# WRONG query if presented as total logical business RPS.
sum(
  rate(demo_business_requests_total[2m])
)
~~~

Expect roughly **12 RPS** while all four replicas are healthy.

~~~promql
# Accurate *in this lab while both replica=a instances are healthy*.
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
)
~~~

Expect roughly **6 RPS**. Selecting only replica A is an **arithmetic verification**, not automatic failover.

Break down:

~~~promql
sum by (shard, replica) (
  rate(demo_business_requests_total[2m])
)
~~~

Expected:

~~~text
{shard="0",replica="a"} ≈ 2 RPS
{shard="0",replica="b"} ≈ 2 RPS
{shard="1",replica="a"} ≈ 4 RPS
{shard="1",replica="b"} ≈ 4 RPS
~~~

**Why might values fluctuate?** Exporters increment Counters every 5s, sources scrape every 10s, Global scrapes every 15s; replicas are out of phase, and `rate()` extrapolates and requires at least two samples in the window. Read steady trends rather than expecting exact two-decimal figures immediately after startup.

### 12.16. Step E — Error Ratio Can Look Accurate Despite Double Counting

On Global:

~~~promql
# Naive; both replicas are doubled equally when healthy.
sum(
  rate(demo_business_requests_total{status="500"}[2m])
)
/
sum(
  rate(demo_business_requests_total[2m])
)
~~~

Expect roughly **10%**. Using logical single-replica selection A:

~~~promql
sum(
  rate(demo_business_requests_total{
    status="500",replica="a"
  }[2m])
)
/
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
)
~~~

also gives roughly **10%**. Never conclude "the ratio looks right so the pipeline is deduplicated." Vary error ratios/traffic per shard or drop a replica and weighting skews, breaking the ratio. **Verify numerator, denominator, and logical series count**, not just the final ratio.

### 12.17. Step F — Stop One Replica of Shard 0

In the **isolated lab**:

~~~bash
docker compose stop shard0a
~~~

On `shard0b` (port 19091):

~~~promql
up{job="demo-business"}

sum(rate(demo_business_requests_total[2m]))
~~~

Expect `exporter0` **to remain scraped** with group 0 RPS near 2. On Global:

~~~promql
# Check federation reachability to each source Prometheus.
up{job="federate-shards"}

# Total federation sources UP in the lab out of 4 static targets.
sum(up{job="federate-shards"})
~~~

After one scrape cycle, `up{instance="shard0a:9090",job="federate-shards"}` reads 0 while the remaining three read 1; total ≈ **3**.

Once `shard0a` samples age out of `rate[2m]`, the naive Global sum drops toward **10 RPS** (shard0-b 2 + shard1-a 4 + shard1-b 4). Yet real business traffic did not fall; `exporter0` is still running. Replica A's series simply went stale/lacked samples.

The `replica="a"`-only query from section 12.15 now **misses shard 0**, returning ~**4 RPS** once old A series expire. This proves it is **not an HA failover query**.

Recover:

~~~bash
docker compose start shard0a
~~~

Once startup and scrape/federation stabilize, verify target `up` and series counts per `shard,replica` return. `shard0a`'s old local TSDB persists in its named volume; it retains a gap during downtime rather than auto-backfilling.

### 12.18. Step G — Stop **Both** Replicas of Shard 0

~~~bash
docker compose stop shard0a shard0b
~~~

`exporter0` keeps running, yet **no Prometheus scrapes it** in the lab topology. On `shard1a`/`shard1b`, `exporter1` still has data. On Global, once group 0 samples drop out of range:

~~~promql
sum(up{job="federate-shards"})

sum by (shard, replica) (
  rate(demo_business_requests_total[2m])
)
~~~

Expect UP federation sources to drop to **2**, and naive RPS to drop to ~**8** (two copies of `exporter1` × 4 RPS); logical system traffic is still 6 RPS, yet Global **no longer measures `exporter0`**. Relying solely on RPS of present series could fool you into thinking workload changed while missing a telemetry outage.

Recover:

~~~bash
docker compose start shard0a shard0b
~~~

**This is the difference between HA and sharding:** stopping one replica keeps the target group scraped; stopping all replicas of one shard leaves that group completely unscraped.

### 12.19. Step H — Exporter DOWN Differs from Prometheus Replica DOWN

Once all shard processes have recovered, stop `exporter0`:

~~~bash
docker compose stop exporter0
~~~

On `shard0a` and `shard0b`:

~~~promql
up{job="demo-business"}
~~~

Expect `up{instance="exporter0:8000"}=0` after a failed scrape. Yet on Global:

~~~promql
up{job="federate-shards"}
~~~

still reads **all 1s** because all four source Prometheus instances are running and `/federate` responds. These are **two different health layers**. The lab Global config federates only `demo_business_*`, **not upstream `up`**, so Global federation target health cannot reveal `exporter0`'s status.

Recover:

~~~bash
docker compose start exporter0
~~~

`exporter0`'s Counter resets when the Python process restarts; `rate()` handles Counter resets. That is not an HA replication bug.

### 12.20. Step I — Trying a Replica Fallback Expression in the Lab

An **illustrative PromQL expression, not a substitute for dedicated HA dedup**:

~~~promql
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
  or on (cluster, shard, job, instance, status, service, environment)
  rate(demo_business_requests_total{replica="b"}[2m])
)
~~~

The `or on(...)` operator prefers **the left-hand series** whenever a matching identity exists on the specified labels; it falls back to B only when A **is absent** at the instant query time. With this simple Counter and consistent labels, it keeps the sum near 6 RPS once A leaves the rate window.

**Important limitations:**

- Does not merge samples/timestamps between replicas or pick the fresher copy if A exists yet is stale or incomplete.
- Lacks dedicated HA dedup handling for native histograms, resets, freshness, or downsampling.
- Omitting one key label from `on(...)` breaks matching; missing label contracts hide bugs.
- Does not detect losing **both replicas** of a shard; Global still sums only surviving shards.

Thus, this is strictly a **set-operator semantics exercise**, not a recommended production query setup. Use an HA-aware query layer/remote backend and coverage monitoring in production.

### 12.21. Step J — Observing Scrape Load and Head Series

On each shard Prometheus:

~~~promql
scrape_samples_scraped{job="demo-business"}

scrape_duration_seconds{job="demo-business"}

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(process_cpu_seconds_total[5m])

process_resident_memory_bytes
~~~

Expect `shard0a` and `shard0b` to have **nearly identical samples/scrape** because they hit the same exporter; similarly for `shard1a`/`shard1b`. Total Head series includes self-metrics, any recorded outputs, and runtime specifics; **do not** expect it to equal exactly 2 Counter series.

With just two exporters, the lab is far too small to extrapolate production CPU/RAM/IOPS; the goal is proving **ownership and replication**. Never benchmark storage saturation by creating unbounded labels.

### 12.22. Finishing the Lab

~~~bash
docker compose down
~~~

`docker compose down` **does not delete named volumes** by default. Restarting immediately may show old data within the 6h retention window, including prior stop/restart tests. Delete volumes only after confirming it is **disposable lab data**, never applying live WAL/Head/block deletion habits to production.

## 13. Conclusions Drawn from the Lab

### 13.1. Table of Observed Distinctions

| Test | What Changed | What Did Not Change |
| --- | --- | --- |
| Adding `shard0b` alongside `shard0a` | Added local TSDB copy and scrape requests | Target set per replica stayed `exporter0` |
| Adding `shard1a/b` | `exporter1` scraped by shard 1 | Shard 0 did not scrape `exporter1` |
| Global federating both A/B | Query exposes `replica=a/b` | No automatic HA dedup |
| Naive Global sum | RPS ~12 | Logical business traffic ~6 RPS |
| Selecting replica A while A/B UP | Result ~6 RPS | No automatic failover when A dies |
| Stopping `shard0a` | One federation source DOWN | `shard0b` still scrapes `exporter0` |
| Stopping `shard0a+b` | Group 0 loses full scrape path | `exporter0` may still be running |
| Stopping `exporter0` | Both shard 0 replicas see source target DOWN | All four Prometheus processes keep running |

### 13.2. **Invalid** Conclusions

- "Two Prometheus instances with identical configs mean each scrapes half the targets."
- "Two shards automatically give HA because two processes exist."
- "`up=1` on a federation target proves every exporter in that source is UP."
- "`sum without(replica)` is HA dedup."
- "A valid-looking error ratio after a naive sum proves data is not double-counted."
- "Stopping one shard while Global queries still return numbers proves system-wide SLOs are fine."
- "Remote writing to a backend means local TSDB no longer needs RAM/WAL."
- "Increasing `hashmod.modulus` leaves ownership untouched and needs no migration plan."

### 13.3. When Does a Lab Fail to Prove Real HA?

The lab runs all containers on **one host** sharing a Docker daemon/network, so if the host/Docker dies, everything stops. It demonstrates **process and local-volume independence**, not true fault domains. Production needs anti-affinity/multi-node/multi-AZ placement, protected networking/Alertmanager/query tiers, and failure-mode drills on representative infrastructure.

## 14. Plan for Migrating from One Prometheus to 2 Shards × 2 HA Replicas

### 14.1. Never Change Topology in One Blind Step

A migration must preserve **source coverage, time-series identity, alert semantics, and query continuity**. Target state:

~~~text
Before:
    Single Prometheus → 100% targets, one TSDB.

After:
    Shard0-a/b → ~50% targets, two independent TSDBs.
    Shard1-a/b → ~50% targets, two independent TSDBs.
    HA-aware query/backend → 100% logical dataset, zero double counting.
~~~

Simply launching four Prometheus instances and pointing Grafana at one of them **misses the other shard's targets**. Pointing Grafana at a Global federation pulling both replicas without dedup **doubles metrics**.

### 14.2. Phase 0 — Inventory and Data Contract Verification

Document:

- Expected targets from service discovery/CMDB, including transient targets.
- Target cardinality/samples/s/scrape duration per job, not just target count.
- Metric/label contracts: `job`, `instance`, `cluster`, `environment`, `service`, `replica`, `shard`.
- Recording/alerting rules: local per-target vs. global SLO?
- Grafana datasources, dashboards, `query_range` patterns, alert routing, long-term retention.
- CPU/RAM/IOPS/network/compaction and WAL replay RTO at planned peak.
- Desired fault domains: process, node, AZ, or region.

Do not split targets alphabetically if one massive exporter holds most active series. Quantify partition load using telemetry first.

### 14.3. Phase 1 — Provision Shards and HA Pairs

1. Build shard configs sharing the same target universe, assigning each target to **exactly one shard**.
2. Give A and B of each shard identical `keep` rules and distinct `replica` external labels.
3. Use **independent volumes** per process; configure retention/disk headroom and resource limits.
4. Spread replicas across independent nodes/AZs per availability requirements.
5. Verify scrape target ownership via `/targets` and `up` queries per shard.
6. Verify secrets, network policies, and TLS/SD access work on **both** replicas.

A config looking clean in a ConfigMap while B cannot reach exporters across AZs/network policies is **fake HA**. Test both replicas explicitly.

### 14.4. Phase 2 — Controlled Dual Run

You can keep the old Prometheus running while new shards begin scraping to establish a baseline comparison. However:

- Both old and new scrape targets → extra HTTP load on exporters.
- If both old and new remote-write to a backend without source identity/dedup policy, metrics may **double**.
- If both send alerts simultaneously, **duplicate notifications** can fire if labels/routing differ.
- Queries spanning both old and new must separate sources rather than `sum`ming all copies.

Isolate canaries/datasources, test small metrics, keep `external_labels` and source IDs clear. **Shut down the old instance only after all logical targets, alerts, and queries are verified.**

### 14.5. Phase 3 — Cut Over Queries and Alerts

- For **per-target alerts**, ensure ownership matches shards, both replicas run identical rules, and Alertmanager dedup works.
- For **global alerts**, move to an HA-aware query view seeing all shards; avoid running identical rules at multiple tiers without a label/routing strategy.
- Point Grafana to a query tier fanning out across all shards and deduplicating replicas, or validated recorded metrics.
- Compare global RPS, error ratio, latency SLIs, and source coverage before/after cutover.
- Test losing `shard0-a`, losing the full `shard0` pair, and losing a query endpoint; record outcomes against SLOs.

### 14.6. Phase 4 — Protecting History and Rollback

When targets shift from the old Prometheus to new shards, historical data remains in the old TSDB. Options depend on backend:

- Keep the old TSDB **read-only/queryable** until retention expires for historical comparison, without sending duplicate alerts.
- Have the query layer read both old and new with time-aware source selection, avoiding overlap duplicates.
- Use long-term storage or a **backend-supported** migration/backfill tool, checking metadata/labels.
- Record the cutover timestamp and document historical dashboard handling.

Rollback is not merely flipping `keep` regexes back: ownership changes create two historical series streams, splitting labels/data. Never copy WAL/chunks/blocks manually, and never assume remote write auto-backfills data predating its enablement.

### 14.7. A Rebalance Plan Can Change the `shard` Label

When sources attach `external_labels.shard="0"`, moving a target to shard 1 causes new samples at the query tier to carry `shard="1"`. If the backend treats `shard` as part of **metric identity** (rather than normalizing it in logical views), the logical time series splits into **two historical identities**.

Decide upfront:

- Is `shard` infrastructure metadata for finding/monitoring owners, or a business query dimension?
- Does the query/dedup backend support stripping/normalizing ownership labels for logical views?
- Do recording rules with `by(shard)` break continuity after rebalancing?
- How will historical data be queried across ownership shifts?

**Never attach a `shard` label assuming shard moves are invisible to PromQL.** HA replica labels and shard ownership labels carry distinct semantics.

## 15. Observability for the HA/Sharding Layer Itself

### 15.1. Four Independent Measurement Requirements

A 2×2 system must verify:

1. **Coverage:** does every expected target have a valid shard owner and at least one scraping replica?
2. **Replica health:** are all replicas alive/Ready, with healthy TSDB appends/rules/queries?
3. **Workload balance:** how are samples/s, Head series/churn, CPU/RAM/IOPS/queries distributed across shards?
4. **Global correctness:** does the query tier see all shards, deduplicate replicas, and alert on population loss?

Each requires its own telemetry source; a single `up` chart on one Prometheus cannot prove all four.

### 15.2. From Local Prometheus: Key Self-Metrics

~~~promql
# Series count in Head on each instance.
prometheus_tsdb_head_series

# Samples appended per second.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Rate of new series creation, version-dependent.
rate(prometheus_tsdb_head_series_created_total[5m])

# Average CPU cores per real second.
rate(process_cpu_seconds_total[5m])

# RSS memory bytes.
process_resident_memory_bytes

# Rule group duration and missed iterations if available.
prometheus_rule_group_last_duration_seconds
rate(prometheus_rule_group_iterations_missed_total[5m])
~~~

These are common self-metrics; exact names/labels vary by release. Check `/metrics` before building alerts on them. These metrics alone cannot verify target inventory completeness; pair them with an expected target list.

### 15.3. Comparing A and B Within the Same Shard

When both replicas share target sets and configs:

~~~text
UP targets on shard0a ≈ shard0b
Samples/s on shard0a ≈ shard0b
Head series on shard0a ≈ shard0b
Scrape duration may fluctuate slightly
Rule durations may differ due to CPU/cache/phase
~~~

Major divergence between A and B can indicate:

- One replica missed a scrape config update during rollout.
- Special network policy/AZ blocks one replica from reaching exporters.
- Heavy remote write/queries hitting only one replica.
- Differing versions/feature flags/metric relabel rules.
- One replica recently restarted and lacks full Head/history.

Do not demand **identical byte-for-byte CPU/RSS**; aim for sample coverage and capacity SLOs, not matching chart curves.

### 15.4. Comparing Load Across Shards

If shard 0 has 800,000 Head series while shard 1 has 100,000, despite 200 targets each, the partition is skewed. Measure per shard:

| Signal | What to Check |
| --- | --- |
| `targets/shard` | Are target counts balanced? |
| `samples/s/shard` | True ingestion share |
| `head_series/shard` | Cardinality/RAM pressure |
| `series_created/s` | Churn/rollouts or label explosion |
| `scrape_samples_scraped` | Which exporter is heaviest |
| `scrape_duration_seconds` | High HTTP/network exporter cost |
| CPU/RSS/quota | Which process saturates first |
| WAL/compaction/disk | Sufficient Head/retention/failover margin |
| Rule duration/misses | Is alerting keeping up with schedule |

One heavier shard does not require immediate rebalancing if both meet SLOs/headroom and rebalancing incurs historical split cost. Trigger changes based on forecasts and lead times, not visual chart symmetry.

### 15.5. Global Federation Health in the Lab

~~~promql
# How many source Prometheus instances Global scrapes (4 static targets).
sum(up{job="federate-shards"})

# Whether each source is DOWN or UP.
up{job="federate-shards"}

# Distribution of business series across shard/replica.
count by (shard, replica) (
  demo_business_requests_total
)
~~~

In the lab, `sum(up)==4` shows all four federation HTTP endpoints scrape cleanly; **it is insufficient** to prove `exporter0`/`exporter1` are UP when Global pulls only business samples without upstream `up`. To inspect business source health, query shard owners directly or federate an explicitly scoped subset of upstream health metrics.

### 15.6. Example Replica-Down Alert

On Global lab:

~~~yaml
groups:
  - name: replication-health
    rules:
      - alert: PrometheusShardReplicaUnreachable
        expr: up{job="federate-shards"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Unable to contact a Prometheus replica"
~~~

This is an **example alert rule if Global is configured with rule files**; `global.yml` in section 12.9 omitted rule files, so it does not activate automatically. In production, the query layer/monitoring must track expected replicas via inventory. A target **dropping out of discovery** leaves no `up=0` to alert on; use expected inventory/heartbeats or external monitoring.

### 15.7. A Minimum Coverage Alert Indicator

Because the lab declares exactly four static federation targets:

~~~promql
sum(up{job="federate-shards"}) < 4
~~~

The threshold `4` **applies strictly to this fixed lab topology**. In dynamic environments, as replica counts scale, `4` breaks. Use an authoritative **expected replica count**, ideally per shard/cluster, or a controller confirming assigned target lists. Never treat this check as proof of exporter-level data completeness.

### 15.8. Detecting Sources Missing Completely from Discovery

In Prometheus, `up` exists only for scrape targets currently managed/seen in the query window. If discovery accidentally drops all shard 0 targets, `sum(up)` drops without naming **which targets are missing**. You need:

- Expected inventory/desired target count from Kubernetes/SD/CMDB.
- Diffing assigned inventory targets against actually scraped targets.
- Health of both replicas per shard.
- Series-absence alerts via `absent_over_time` when a source is known to be mandatory.

Never use `absent_over_time(metric{shard="0"}[5m])` if local metrics lack `shard` and receive it only at federation/remote layers; verify the label schema of **where PromQL runs**.

## 16. Distinguishing Adjacent Architectural Problems

### 16.1. Query Isolation Is Not Target Sharding

If ingest/samples/s are healthy yet long `query_range` dashboards stall CPU/rules, consider **query isolation** or concurrency limits first before splitting into more scrape shards. Sharding complicates cluster-wide raw queries via fan-out/dedup overhead.

### 16.2. Application HA Differs from Prometheus HA

If `checkout` runs 10 replicas behind load balancing/failover, that **does not make Prometheus HA**. Conversely, two Prometheus replicas do not make `checkout` more available. Measure availability per layer: business service, exporter, Prometheus scraping, query tier, Alertmanager, and remote storage.

### 16.3. Cluster Partitioning Differs from Target Partitioning

Running one Prometheus pair per cluster is sharding **along cluster boundaries** when target sets differ. Yet a massive single cluster can still require **multiple scrape shards inside it**. Keep `cluster`/`shard`/`replica` distinct so global queries and alerts never confuse logical scopes.

### 16.4. Horizontal Pod Autoscaler Does Not Partition Target Ownership

Scaling a Deployment from 1 to 3 replicas **does not hand each replica a slice of targets**. If all three share the same config, you just created **three identical scrape copies**. Sharding requires explicit target assignment (target relabeling, operator shard assignment, or a coordinator).

When using Prometheus Operator or a shard manager, check **version-specific features** and generated runtime configs rather than assuming all controllers share one stable hash algorithm.

### 16.5. Alertmanager and Query-Tier Failover Serve Different Goals

| HA Component | What It Protects |
| --- | --- |
| Prometheus scrape replicas | Continues scraping/local rule evaluation when one scrape process dies |
| Query-tier replicas | Gives Grafana/APIs a live entrypoint when one query node dies |
| Alertmanager HA | Reduces risk of losing notification processing/delivery |
| Remote store replicas | Availability/long-term data persistence per backend design |
| Exporter/app HA | Keeps business services and instrumentation sources running |

Each layer protects a different segment of the observability pipeline. Never slap "HA" onto the whole system while a critical failure domain remains unprotected.

## 17. Security, Authorization, and Boundaries Across Multi-Replica/Shard Deployments

### 17.1. More Prometheus Instances Mean More Endpoints to Protect

Scaling from one Prometheus to 4 scrape processes plus a global query tier multiplies internal HTTP endpoints: `/metrics`, `/targets`, `/api/v1/query`, `/federate`, `/-/reload` (if enabled), config/status APIs, and version-specific endpoints.

Risks:

- Unauthenticated query endpoints expose labels containing business/internal metadata.
- Users running expensive PromQL against individual shards saturate CPU/RAM/query working sets.
- Unencrypted/unauthenticated `remote_write` exposes data/identity in transit.
- An exporter accidentally emits `user_id`, `email`, raw URLs, or tokens in labels, replicating them across multiple TSDBs and remote stores.
- Admin endpoints exposed across improper network boundaries allow unauthorized tampering/shutdowns.

**HA/sharding does not provide security isolation.** Plan networking, TLS, authentication, authorization, quotas, and auditing per component.

### 17.2. A `tenant` Label Is Not Sender Proof

If an exporter emits:

~~~text
http_requests_total{tenant="finance",cluster="prod-east"} 50
~~~

you cannot trust `tenant="finance"` as a credential or authorization proof. Unauthenticated sources can spoof labels, and federation/remote write can propagate forged labels to the query tier. Enforce tenant access control at a trusted identity/proxy/backend layer and audit label ownership.

### 17.3. Restricting Access and Secrets

For TLS/authenticated scraping:

~~~yaml
scrape_configs:
  - job_name: service-secure
    scheme: https
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/scrape-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    static_configs:
      - targets: ["service.internal.example:443"]
~~~

This is an environment-specific skeleton. Never hardcode secrets into Git/Markdown; mount from a secret manager, restrict read permissions, and rotate regularly. Replicas across AZs must **all receive valid credentials**, otherwise an HA pair may scrape cleanly from only one side. Never set `insecure_skip_verify: true` to bypass production certificate errors.

### 17.4. Label Cardinality and PII Multiply Across Replication

A metric carrying a per-request `session_id` spawns unbounded time series, and with \(R=2\) replicas Head/WAL/metadata pressure hits **both**. Sharding lowers series per process yet **never fixes source cardinality bugs**; HA multiplies total local TSDB consumption.

To mitigate risk, use bounded label domains (route template, method, status class, service, environment), push request/session identifiers to tracing/logging, and review high-cardinality metric families before scaling out.

### 17.5. Alert Routing and Protecting On-Call

If alerts from two replicas differ in `replica`, Alertmanager can send two notifications. If too many labels (e.g., `cluster`/`service`) are dropped to force dedup, distinct incidents collapse together.

Rules:

1. Define **logical alert identity** with appropriate service/target/cluster/shard labels.
2. Drop **only** the replica label identifying redundant copies when HA dedup is desired.
3. Verify routes, `group_by`, `repeat_interval`, and receiver permissions in Alertmanager.
4. Test both single-replica failure and full-pair failure: do alerts reach the right team?

Never assume two Prometheus alert senders guarantee on-call delivery if both share a severed link to one Alertmanager.

### 17.6. Fault Domains and Storage

Placing `shard0-a` and `shard0-b` in separate availability zones while backing both with one writable shared storage/NFS creates a dangerous SPOF and **is not a supported TSDB HA design**.

Each process needs its own writable local TSDB, disk headroom, and backup/restore plan. Remote long-term storage aids historical querying, yet brings its own HA/retention/repair semantics rather than replacing local ingestion protection on each replica.

## 18. Troubleshooting and HA/Sharding Incident Runbooks

### 18.1. Symptom → Suspected Cause → First Check Matrix

| Symptom | Suspected Cause | First Check |
| --- | --- | --- |
| Added 2nd Prometheus yet CPU didn't drop | Both scrape all targets → HA, not sharding | `/targets`, scrape configs, target count per process |
| After load splitting, Grafana shows half RPS | Datasource points to one shard | Query tier/backend, logical coverage |
| After enabling HA, RPS doubles | Query sums both replicas A/B | `sum by(shard,replica)(rate(...))` |
| Error ratio still right despite 2x RPS | Numerator/denominator both doubled | Inspect raw numerator/denominator and logical series |
| Half RPS vanishes when one replica dies | Query selects only replica A | Query failover/dedup, datasource endpoints |
| Both replicas of a shard die, Global still returns RPS | Only surviving shard data remains | Expected-shard coverage, source health |
| Replicas report different target counts | Config/discovery/network policy drift | Compare `/targets` A/B, labels, relabeling |
| Shard 0 RAM much higher than shard 1 | Ownership skewed active series/churn | Head series, samples/s, heavy exporters |
| `hashmod` places two targets in same bucket | Modulo hash doesn't balance tiny sets | Inspect dropped/kept targets |
| Changing modulus moves many targets | Hash mapping changed | Dry-run/new ownership map, migration |
| HA alerts send two notifications | `replica` remains in alert identity | Alertmanager labels, `alert_relabel_configs` |
| Alerts from two incidents merge | Mistakenly dropped `cluster/shard/service` | Alert labels/Alertmanager routing |
| Global SLO wrong after shard migration | Missing population, double-counted old/new | Source inventory, cutover timestamps, labels |
| Historical chart starts on shard-change date | Old local TSDB stayed on prior shard | Query tier/historical migration plan |
| Global federation `up=1` yet app DOWN | Source Prometheus healthy, exporter down | Per-shard upstream `up` |
| Shard sees series yet Global shows No data | Federation selector/filter/lag | `/federate`, `match[]`, external labels |
| Remote-write storage holds two copies | Both A/B send without destination HA dedup | Remote labels/receiver policy |
| Global rule miscalculates error ratio | Query tier sees only subset of shards | Expected source inventory |
| Whole HA pair OOMs | Common-mode cardinality explosion | Metric labels, Head created-series rate |
| One replica runs old rules due to rollout drift | Inconsistent config/version | Rule files, `/rules`, versions, logs |
| Replica B Ready yet lacks fresh samples | Target network/SD/trust failure | `up` and sample freshness on B |
| Queries/alerts collapse when query tier fails | Non-HA query tier or pinned endpoints | Query endpoint failover topology |

### 18.2. Incident: "Lost One Replica"

Procedure:

1. Identify which replica is lost (cluster/shard/replica identity, timestamps).
2. Verify the sibling replica in the same shard retains `up`/raw samples and rule evaluations.
3. Confirm global query/remote storage/query tier still uses the surviving copy **without double counting**.
4. Verify Alertmanager notifications stay intact per service identity.
5. Inspect logs, OOM/disk/network/config of the failed replica; do not edit WAL/blocks manually.
6. Recover process/volume via proper restart/replay and monitor resync/freshness.
7. Query once both replicas return: zero series collisions/duplicates.
8. Document root cause and plan to prevent common-mode failure.

**Do not shift target ownership from shard 0 to shard 1** merely because `shard0-a` died if `shard0-b` is an active HA replica still scraping. Arbitrary moves create duplicates/unexpected labels.

### 18.3. Incident: "Lost an Entire Shard"

Scenario where both `shard0-a` and `shard0-b` die:

1. Declare an **observability coverage degraded** incident; do not report lowered business traffic as normal.
2. List expected shard 0 targets to identify services lacking telemetry.
3. Check common-mode failures: AZ, network, credentials, config, cardinality/OOM, disk.
4. Assess **restoring the HA pair** or failing over ownership per approved runbook.
5. Before reassigning targets to another shard, verify the receiving shard's capacity/headroom, external labels, and query identity.
6. Warn that global SLOs may **lack sufficient inputs**; rely on external monitoring and flag data gaps.
7. After recovery, inspect timestamp gaps/series churn and TSDB/remote store history.
8. Investigate why both replicas failed simultaneously; improve fault-domain separation.

**Do not dump all targets onto shard 1** if shard 1 is near RAM/IOPS limits, risking a cascading outage across the entire system.

### 18.4. Incident: "HA Failed to Fail Over on Dashboards"

If A dies while B still scrapes:

- If Grafana points directly to A, the datasource stays tied to A.
- If Global federates A/B, Global may hold B yet queries filtering `replica="a"` drop B.
- If the remote backend misconfigures HA dedup/failover, results go empty or double-count.

Fix the **query path/routing** with a supported backend, rather than launching a Prometheus C with the same config. Adding C does not fix dashboards pinned to A.

### 18.5. Incident: "RPS 2x After Rollout"

Test at the query tier:

~~~promql
sum by (cluster, shard, replica) (
  rate(http_requests_total[5m])
)
~~~

If A and B of the same shard show similar rates, summing across all replicas doubles logical totals. Check:

1. Actual replica count and external labels.
2. Is backend HA dedup enabled?
3. Did an **old single Prometheus** also send duplicates during dual-run?
4. Does the query select the right logical datasets?
5. Were recording rule outputs already pre-summed erroneously before reaching dashboards?

Never patch by dividing **every** final KPI by 2, because when one replica drops out, replication is uneven and results break again. Fix duplication at the source selection/dedup layer.

### 18.6. Incident: "Lost Targets After Increasing Shards"

With `hashmod`:

1. Confirm all shards use **the same target universe** from discovery.
2. Confirm `modulus` uses **the exact same integer** and keep regexes match shard IDs.
3. Confirm hash `source_labels` are stable, especially `__address__`/UID.
4. Confirm A and B of each shard share identical configs.
5. Compare expected inventory against the union of observed target sets.
6. Verify each target lands in **exactly one shard** with full HA replicas.
7. Before rolling back, calculate cutover/historical label impact.

Never use `count(up)` on a single shard to conclude "no missing targets," because targets dropped before scraping have no `up` series to count.

### 18.7. Incident: "Global Recording/Alerts Differ from Before"

Possible causes:

- A rule moved from a full single-process dataset to one shard's **partial dataset**.
- Global query lacked replica dedup, doubling recorded metrics.
- Adding `shard` altered `group by` outputs after shard transitions.
- Skewed evaluation cadence/scrape windows left rate windows short of samples.
- Alert relabeling dropped too many labels or kept `replica`.

Compare **raw numerators/denominators and labels per shard/replica**, then check recorded outputs and alert labels. Do not compare only the final ratio, since numerator and denominator can double together.

### 18.8. 12-Step Runbook When Deciding to Scale

1. Record current workload and growth forecast: targets, active series, samples/s, churn, rule/query QPS.
2. Classify the bottleneck: **availability**, **ingestion capacity**, or **query isolation**.
3. Measure CPU/RAM/IOPS/network headroom and WAL replay RTO.
4. If primarily availability, design HA pairs with independent fault domains.
5. If primarily scrape/TSDB overload, design target shards balanced by series/throughput.
6. If both, choose an \(S\times R\) topology and reserve per-process capacity.
7. Confirm source/external labels and HA dedup/alert routing contracts.
8. Separate local per-target rules from global SLO rules requiring full population.
9. Run isolated dual-run/canaries; avoid mixing old and new metrics.
10. Fault-inject one replica and one full shard in a safe environment.
11. Compare query correctness/coverage, alert notifications, storage, and replay SLOs.
12. Roll out with rollback plans, owners, and scheduled next review monitoring.

**Desired outcome:** know why each new Prometheus exists, which targets each owns, and which failures it protects against. Until you can answer all three, you are not ready to scale safely.

## 19. Self-Test Questions and Exercises

1. How do "replication for redundancy" and "target sharding for load distribution" differ in primary goal?
2. When adding Prometheus B with **identical** scrape configs to A, how many targets does each process handle compared to before?
3. Why can HA replication nearly double HTTP scrape traffic to exporters?
4. When splitting 400 targets into two shards of 200 targets each, what happens if shard 1 dies without HA?
5. If four Prometheus processes exist, is that enough to conclude they represent 4 shards?
6. How do local TSDBs of two HA replicas differ from a shared filesystem?
7. Time-series identity is defined by metric name and what else?
8. If A and B scrape the same exporter into two independent local TSDBs, must their timestamps match?
9. Why is `sum without(replica)(rate(metric[5m]))` not HA dedup?
10. What does the `replica` external label denote in an HA pair?
11. What does the `shard` external label denote?
12. What uniqueness/ownership contract should `cluster`, `shard`, and `replica` follow?
13. Why might local queries on `shard0-a` omit labels declared only in `global.external_labels`?
14. What issue arises if replica A sends alerts with `replica=a` and B sends `replica=b`?
15. Does using `alert_relabel_configs` to drop `replica` on outgoing alerts deduplicate PromQL metric data too?
16. Which layer does Alertmanager HA protect, and can it replace Prometheus scrape HA?
17. Do two replicas on the same node/AZ survive failure of that node/AZ?
18. Name three common-mode failures affecting an entire HA pair despite running two processes.
19. What is the goal of target ownership in sharding?
20. Why does "each target in one shard" not mean "each target scraped by only one process"?
21. Which sequence in `relabel_configs` makes shard 0 retain targets with `owner_shard=0`?
22. What role does `action: labeldrop` after `keep` play in the lab example?
23. Does `hashmod` on `__address__` guarantee two targets land evenly in two shards?
24. Why must increasing `modulus` from 2 to 3 be treated as a migration?
25. Why can splitting by equal target counts still yield uneven RAM/samples/s?
26. With \(S=4\), \(R=2\), how many Prometheus scrape processes exist?
27. If raw logical ingestion \(I=80{,}000\) samples/s splits evenly across 4 shards, roughly how much does each process ingest?
28. Using question 27's numbers, roughly how many samples/s append across all 8 local Prometheus processes combined?
29. With 600 targets scraped every 15s and 2 HA replicas, roughly how many total HTTP scrape requests/s occur?
30. Does increasing \(S\) from 2 to 4 with the same targets and \(R=2\) increase total scrape requests/s?
31. How does increasing \(R\) from 1 to 2 with identical targets and intervals change total scrape requests/s?
32. Which key assumption does \(P(\mathrm{shard\ down})=p^R\) require?
33. Why can't the idealized availability formula serve as a production SLA?
34. When `shard0-a` dies while `shard0-b` survives, must targets be moved to shard 1?
35. If a Grafana datasource is pinned to `shard0-a`, is `shard0-b` surviving enough for Grafana queries to succeed?
36. When both replicas of shard 0 die, can Global still return RPS values—accurate or not? Why?
37. What is the difference between "exporter DOWN" and "Prometheus replica DOWN"?
38. In the lab, which Prometheus instances scrape `exporter0`?
39. In the lab, which Prometheus instances scrape `exporter1`?
40. In the lab, `exporter0`'s Counter rises by 9 OK + 1 error every 5s; what is logical RPS?
41. With `exporter1` rising by 18 OK + 2 errors every 5s, what is logical RPS?
42. What are total logical RPS and error ratio across the lab?
43. When Global federates all four HA replicas without dedup, what RPS does naive `sum(rate(...))` expect?
44. Why can naive error ratio in the lab still equal 10% even when RPS doubles?
45. In the lab, when does selecting `{replica="a"}` give a close result, and what does it lack?
46. What problem does `or on(...)` between replicas A and B solve, and what does it **not** solve?
47. When `shard0a` stops, what remains on `shard0b`? How does Global federation `up` change?
48. When both `shard0a` and `shard0b` stop, how does Global misrepresent the population?
49. Why doesn't `up=1` on a federation target prove exporters inside that shard are healthy?
50. Why can moving a target to a new shard split metric history into two identities?
51. What happens when a global recording rule computes over **un-deduplicated** data?
52. How does Alertmanager dedup differ from query-layer HA dedup?
53. If all of shard 1 disappears from discovery, will querying `sum(rate(...))` alone detect it?
54. Why must live WAL/blocks never be deleted or a shared writable TSDB used for HA?
55. State five minimum steps for a safe rollout from a single Prometheus to 2 shards × 2 replicas.

**Guided Answers:**

- (1) Availability vs. reducing ingestion/Head load per process. (2) Both A and B still scrape all targets. (3) Each replica performs its own HTTP scrapes.
- (4) Shard 1 stops scraping 200 targets. (5) No: they could be 4 replicas of one dataset. (6) Each replica has its own WAL/Head/blocks/volume rather than writing one shared path.
- (7) Full set of label pairs. (8) No, scrape schedules are out of phase. (9) `sum` adds both replica rates even after dropping the label from grouping.
- (10) Replica ID within the same shard. (11) Target ownership partition ID. (12) `cluster` separates clusters, `shard` partitions targets, `replica` distinguishes A/B—stable and non-colliding.
- (13) External labels attach during external communication and do not automatically populate local raw series. (14) Alerts get different fingerprints and can duplicate notifications.
- (15) No, it alters only outbound alert labels. (16) Protects notification delivery, does not scrape exporters for Prometheus.
- (17) Does not survive node/AZ failure. (18) Shared network/DNS, shared broken config, cardinality/OOM, or shared exporter/backend failure.
- (19) Ensure every expected target goes to the right shard without gaps or non-HA overlap. (20) Each shard has \(R\) HA replicas scraping identical targets.
- (21) `source_labels:[owner_shard], regex:"0", action:keep`. (22) Drops the partitioning label from ingested business series if unneeded.
- (23) No. (24) Changing modulus shifts ownership of many targets. (25) Exporters differ in series count, cadence, and payload.
- (26) \(4\times2=8\). (27) \(80{,}000/4=20{,}000\) samples/s. (28) \(2\times80{,}000=160{,}000\) samples/s, excluding overhead.
- (29) \(600\times2/15=80\) scrapes/s. (30) No, while \(R\), targets, and cadence stay constant. (31) Roughly doubles.
- (32) Independent replica failures, accurate \(p\), and \(R\) replicas. (33) Common-mode failures, network/AZ/config, and query/alert dependencies remain.
- (34) No, B already scrapes group 0. (35) No, query endpoint failover or a proper query tier is needed.
- (36) May return a number from surviving shards, yet **incomplete** for the whole cluster. (37) Exporter DOWN → upstream `up=0` on both replicas; process DOWN → federation source endpoint unreachable.
- (38) `shard0a` and `shard0b`. (39) `shard1a` and `shard1b`. (40) 10/5=2 RPS.
- (41) 20/5=4 RPS. (42) 6 RPS; 3/30=10% errors. (43) 12 RPS. (44) Numerator and denominator double proportionally when both replicas are healthy and balanced.
- (45) While A replicas of every shard are healthy; does not fail over to B automatically. (46) Falls back when A is **absent** on matching labels; does not dedup history, fix freshness/gaps, or survive full shard loss.
- (47) B keeps scraping `exporter0`; Global `up` for `shard0a` turns 0. (48) Group 0 vanishes completely while Global still counts `shard1`.
- (49) Source Prometheus can be healthy while its scraped exporter is DOWN. (50) `shard` or new source identity forms part of metric identity in query/backends.
- (51) Recorded metrics save doubled values; downstream dedup cannot undo an invalid sum. (52) Alert dedup by labels/fingerprint vs. raw metric replica dedup by series identity/timestamps.
- (53) No, queries sum only present series; expected inventory is required. (54) TSDB concurrency/recovery/data loss risks; use separate volumes/proper backup workflows.
- (55) Inventory; partition plan; HA pairs in independent fault domains; canary data/query/dedup/alerts; failure tests, cutover/rollback, and historical retention plan.

## 20. HA and Sharding Design Checklist

### 20.1. Before Adding Prometheus Instances

- [ ] Identified whether the primary problem is **availability**, **ingestion/TSDB capacity**, or **query isolation**.
- [ ] Measured baseline targets, samples/s, Head series/churn, CPU/RAM/IOPS/network, and rule/query SLOs.
- [ ] Built an expected target inventory independent of live `up` series.
- [ ] Documented growth forecast, fault-domain/RTO/RPO requirements, and rollout budget/timeline.
- [ ] Avoided treating word-of-mouth max series numbers as a hard Prometheus limit.

### 20.2. HA Replication

- [ ] Two replicas of each shard share target ownership, scrape jobs, relabel rules, and metric label semantics.
- [ ] Replicas use dedicated TSDB volumes; never share WAL/Head/blocks.
- [ ] Replicas sit on independent nodes/AZs/fault domains sufficient for target failure modes.
- [ ] Each replica has enough CPU/RAM/disk/network to scrape and evaluate rules for its full shard.
- [ ] `external_labels.cluster/shard/replica` follow a consistent identity contract.
- [ ] Query/backend implements real HA dedup/failover, never `sum without(replica)` as dedup.
- [ ] Alertmanager receives consistent alert identity from replicas, dropping only the replica label where appropriate.
- [ ] Tested stopping each replica and verified end-to-end data/notifications.

### 20.3. Target Sharding

- [ ] Every expected target is assigned to **exactly one logical shard**, barring controlled intentional overlaps.
- [ ] Replicas of the same shard share identical partition keys/hashes/keep regexes.
- [ ] `hashmod`/discovery outputs dry-run and checked for distribution by samples/s and active series.
- [ ] Scaling modulus up/down has a cutover plan because ownership shifts.
- [ ] Target assignments avoid constantly changing IDs unless a migration policy exists.
- [ ] Per-shard monitoring tracks targets, samples/s, cardinality, churn, CPU/RAM, and WAL.
- [ ] Plan exists to recover or reassign targets on full shard loss after checking capacity headroom.
- [ ] Global service-level rules never run on a single shard's partial dataset pretending to cover the system.

### 20.4. Queries, Recording, Alerts, and SLIs

- [ ] Grafana/global APIs see **all shards** and **one logical copy per source**.
- [ ] Query labels `job/instance/cluster/shard/replica` have a clear contract, with `honor_labels` properly set on federation.
- [ ] Zero duplicates from running both old Prometheus and new shards during dual-run.
- [ ] SLO numerators/denominators compute over the same deduplicated population without zero-filling missing shards.
- [ ] Double-counted recorded metrics are never downstream-"fixed" by arbitrary division by two.
- [ ] Local per-target alerts and global aggregate alerts have clear owners and execution tiers.
- [ ] Alertmanager routing/grouping and duplicate notifications tested even during single-replica loss.
- [ ] Independent monitoring detects complete loss of Prometheus or the query tier.

### 20.5. Storage, Security, and Migration

- [ ] Retention/backup/replay plans exist per TSDB; no shared writable volumes.
- [ ] Volumes/networks/TLS/auth/secrets configured equivalently across all HA replicas.
- [ ] External labels contain no tokens/PII, and self-declared labels are never used for authorization.
- [ ] Remote-write queues and backend HA/retention/dedup benchmarked if used.
- [ ] Plan covers querying/migrating/rolling back historical data across shard or source label changes.
- [ ] Unisolated canaries never double-count production metrics/alerts.
- [ ] Tested single-replica loss, full-shard outage, exporter outage, and query-tier outage.
- [ ] Post-rollout data accuracy, alerts, scrape coverage, and resource headroom re-measured.

## 21. References and Conclusion

Consult documentation matching your exact deployed software versions:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, `external_labels`, `relabel_configs`, `hashmod`, `alert_relabel_configs`, timeouts, and limits.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]`, `honor_labels: true`, hierarchical federation.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — time-series identification by metric name and labels.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/) — `job` and `instance` labels, scrape targets.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — recording metrics, scope, and evaluation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, alert labels, and rule configuration.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, inhibition, silences, duplicate notifications, and HA deployment.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by/without`, `or on`, and vector matching.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, and counter resets.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — Head, WAL, chunks, blocks, retention, TSDB limitations.
- [Prometheus — Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations) — remote write/read, shipping metrics to backends.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queues/shards/retries, WAL, and shipping overhead.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — metric label cardinality and source responsibility.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — HTTP/API trust boundaries and authentication.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — datasource setup and multi-tier PromQL querying.

**Conclusion:** **HA replication** means **multiple Prometheus instances collecting the same target set for redundancy**; it increases total scrape/TSDB costs and requires query/alert dedup. **Target sharding** means **each shard owning a disjoint target set to cut ingestion/Head load per process**; it does not provide redundancy if a shard dies. To achieve both, design \(S\) shards × \(R\) replicas with independent TSDBs per instance, consistent `cluster/shard/replica` labels, complete and balanced target partitioning, a query layer seeing **all shards and one logical copy per HA pair**, Alertmanager notification dedup on proper identities, plus coverage alerting on full shard loss. **Success is not measured by Prometheus Pod count**, but by complete data, accurate SLOs/alerts, single failures not breaching observability commitments, and ingestion load truly distributed as planned.
