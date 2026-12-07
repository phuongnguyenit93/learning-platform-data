# Sharding Targets by Job, Region, or `hashmod` and Implications for Querying

Suppose a system has **12,000 targets** running across three regions. Previously, a single Prometheus had sufficient CPU, RAM, and disk, yet now it must scrape millions of series every 15 seconds; global dashboard queries begin slowing down, WAL and TSDB head grow, and exporter timeouts occur frequently. The operations team decides to shard targets across multiple Prometheus instances. After deployment, CPU per instance indeed drops, yet <code>sum(rate(http_requests_total[5m]))</code> on a single instance displays **only a fraction of traffic**, and system-wide error-ratio alerts misfire. One replica restarting makes data from a shard vanish from the query source.

This is a common consequence of confusing **sharding** (splitting data load), **replication/HA** (collection redundancy), and **global querying** (aggregating data across sources). Partitioning targets cleanly does not automatically create a global PromQL dataset; you must concurrently design ingestion paths, labels, query layers, recording/alerting rules, and storage lifecycles.

This lesson belongs to the **HA and Scalability** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting scrape/discovery/relabeling, PromQL, metric design, TSDB, Grafana, recording/alerting rules, and cardinality. The focus is **three target sharding approaches—by job, region, or <code>hashmod</code>**—along with their verifiable implications for data, queries, and reliability.

> **Scope:** addresses, series counts, and service names in examples are illustrative only. Scrape target configuration changes should be tested in a sandbox or deployed via approved GitOps. Never run TSDB deletion commands or modify production Prometheus merely to verify theory.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **scaling up**, **target sharding**, **HA replicas**, **federation**, and **query federation/global query layers**.
2. Explain why sharding by job, region, and hash differs in load balance, ownership, and failure domains.
3. Use target relabeling <code>hashmod</code> combined with <code>keep</code>, understanding <code>modulus</code>, <code>source_labels</code>, and temporary <code>__tmp_...</code> labels.
4. Configure two **non-overlapping** partition shards and verify a target belongs to exactly one shard when HA replicas are not applied.
5. Understand when hashing by <code>__address__</code>, service identity, or namespace/pod is stable, and why changing modulus triggers **reshuffling**.
6. Read the Prometheus Operator <code>shards × replicas</code> model and distinguish <code>__tmp_hash</code> from <code>__tmp_disable_sharding</code>.
7. Estimate costs by target count, sample ingestion, histogram payload, TSDB head series, and actual scrape load.
8. Analyze query implications on a single shard: <code>sum</code>, <code>avg</code>, <code>count</code>, <code>rate</code>, error ratio, and p95 when a source is missing.
9. Choose between PromQL global querying via Thanos Querier/compatible query layers, Remote Write to a central backend, and hierarchical federation.
10. Design recording/alerting rules across local/global scopes; never compute rate over summed Counters or average per-shard p95s.
11. Manage external labels including <code>cluster</code>, <code>region</code>, <code>shard</code>, and <code>replica</code> to prevent duplicate or colliding data.
12. Understand the impact of scaling from N to N+1 shards: no automatic migration of TSDB history, and data gaps if the query path excludes old shards.
13. Monitor target counts, scrape failures, samples/s, head series, rule/query latency, and missing-data rates per shard.
14. Execute canary rollouts, fault tests, and rollbacks without silently losing SLO metrics.

## 2. One Diagram, Three Different Concepts

~~~mermaid
flowchart TB
    subgraph Sources["Source targets"]
        T1["Targets job API, region VN"]
        T2["Targets job API, region SG"]
        T3["Targets batch / node"]
    end
    subgraph Partition["Sharding: splitting responsibility"]
        S0["Shard 0<br/>part of targets"]
        S1["Shard 1<br/>remaining targets"]
    end
    T1 --> S0
    T2 --> S1
    T3 --> S1
    subgraph HA["HA: redundancy per shard"]
        R0["Shard 0 / replica A"]
        R0B["Shard 0 / replica B"]
        R1["Shard 1 / replica A"]
        R1B["Shard 1 / replica B"]
    end
    S0 -. "same target set" .-> R0
    S0 -. "same target set" .-> R0B
    S1 -. "same target set" .-> R1
    S1 -. "same target set" .-> R1B
    R0 --> Q["Global query / remote backend"]
    R0B --> Q
    R1 --> Q
    R1B --> Q
    Q --> G["Grafana / SLO / global alerting"]
~~~

This diagram illustrates concepts; on a managed cluster, each shard replica is an **independent Prometheus process** with its own WAL/TSDB. The query path is valid only if the query layer knows how to query **all shards** and handle **HA duplicates** properly.

| Concept | What Changes | What Does Not Happen Automatically |
|---|---|---|
| **Vertical scaling** | Upgrading CPU/RAM/disk of one Prometheus | Does not create redundancy when that instance fails |
| **Target sharding** | Each Prometheus scrapes a **subset** of targets | No copy of other shards' data |
| **HA replication** | Two or more replicas scrape **the same targets** | Does not split scrape load; total ingest cost rises |
| **Query federation** | One endpoint queries multiple Prometheus/backends | Does not automatically fix duplicate labels or lost history |
| **Remote Write** | Sends samples from multiple Prometheus instances to a receiver | Does not automatically guarantee backend dedup/HA/retention unless configured |
| **Scrape federation <code>/federate</code>** | Upstream Prometheus pulls selected current series | Does not copy full raw sample history |

With **two shards and two replicas per shard**, there are four Prometheus processes. If each shard holds half the targets with two HA replicas, each normal target is scraped **twice** (once by each replica of its shard), neither once nor four times.

## 3. Sizing Math Before Deciding to Shard

Given all targets:

~~~text
N    = number of targets
S_i  = series count of target i (average per scrape)
I_i  = scrape interval of target i (seconds)
R    = HA replicas per shard
K    = number of shards

Samples/s on one unsharded replica:
  ~= Σ_i(S_i / I_i)

If split evenly across K shards, per replica:
  ~= system total / K

Total samples/s across the entire HA fleet:
  ~= R × system total
~~~

Example: **12,000 targets × 1,000 series**, scraped every 30s:

~~~text
Total active series (excluding HA): 12,000,000
Samples/s on one Prometheus:        12e6 / 30 = 400,000
4 shards, no HA:                    ~100,000 samples/s per shard
4 shards × 2 HA replicas:           ~100,000 samples/s per replica
Total samples/s across HA fleet:    ~800,000
~~~

Even division is only an **assumption**. Certain targets like JMX exporters or classic histograms can emit 20,000 series and take 8 seconds to scrape, while other targets emit 50 series in 0.1 seconds. Splitting **target count evenly** does not imply equal CPU, bytes, head series, and disk.

In practice, also measure: <code>scrape_samples_scraped</code>, <code>scrape_duration_seconds</code>, head series, chunks/WAL, free disk, CPU/memory, remote-write queues, and rule evaluation latency.

## 4. Sharding by Job: Simple, with Clear Ownership

When workloads differ in nature, partition by <code>job_name</code> or functional group:

| Prometheus | Assigned Jobs | Characteristics |
|---|---|---|
| <code>prom-apps</code> | <code>checkout</code>, <code>billing</code>, <code>api</code> | HTTP requests/latency, critical SLIs |
| <code>prom-platform</code> | <code>node</code>, <code>kubelet</code>, <code>coredns</code> | Infrastructure, cluster dashboards |
| <code>prom-batch</code> | <code>batch</code>, <code>jmx</code>, <code>db-exporter</code> | Slow scrapes, heavy collectors |

**Pros:** each group has clear ownership and tailored `sample_limit`/`scrape_timeout`/retention settings; alerting boundaries and blast radius are easy to explain. When `db-exporter` slows down, the batch Prometheus absorbs pressure while API monitoring stays isolated.

**Cons:** very hard to balance if `job="api"` consumes 80% of total samples, or if a job's pod cardinality fluctuates rapidly. In that case, add shards **within the job** or shard by region.

### Conceptual Config Snippet for an Apps Shard

~~~yaml
# prometheus.yml containing only jobs owned by the apps shard.
global:
  scrape_interval: 30s
  external_labels:
    cluster: prod-vn
    shard: apps
    replica: a

scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout-1:8080", "checkout-2:8080"]
  - job_name: billing
    scrape_interval: 15s
    static_configs:
      - targets: ["billing-1:8080", "billing-2:8080"]
~~~

This is **not** a unified file run on every Prometheus. Platform and batch shards maintain separate configs, ensuring they do not accidentally scrape these targets too unless intentionally configured as HA replicas.

## 5. Query Implications When Sharding by Job

On <code>prom-apps</code>:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

can be valid for `checkout` if this job is collected **completely and exclusively on one shard**. However:

~~~promql
sum(rate(process_cpu_seconds_total[5m]))
~~~

on <code>prom-apps</code> alone reflects only CPU of apps held on that instance, **omitting CPU from other shards**. Global queries require a backend or query layer aggregating across all partitions.

A dashboard can expose multiple datasources for per-job drill-down, yet **a panel computing <code>sum by(environment)(...)</code> across all jobs** cannot be solved by querying one single shard datasource. You need a unified query across verified scope.

## 6. Sharding by Region: Aligned with Topology and Failure Domains

Systems spanning multiple AZs, regions, or datacenters often place Prometheus **close to where targets run**:

~~~text
Region VN      Prometheus VN      → only VN targets
Region SG      Prometheus SG      → only SG targets
Region EU      Prometheus EU      → only EU targets

                              Global query / remote storage
                                         ↓
                                   Multi-region SLO
~~~

**Benefits:** reduces cross-region scrape traffic, prevents losing all monitoring when inter-region links break, separates quotas/costs/security, and aligns with regional owners/incidents.

**Limitations:** one region can far outsize others; with only one Prometheus per region, the largest region still overloads. Combine **intra-region** `hashmod` splitting with HA replicas per shard.

### Why Retain the <code>region</code> Label?

~~~promql
# Globally meaningful only if the query layer sees all shards/regions.
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

The <code>region</code> label clarifies provenance. If every region emits <code>http_requests_total{service="checkout",instance="api:8080"}</code> without distinguishing cluster/region, a central backend risks **label collisions** or blended data.

At the same time, <code>region</code> alone does not guarantee accuracy: one region's data may be missing when scrapes or query links fail. Global dashboards must surface **partial responses** and individual source health.

## 7. Do Not Use Network Addresses as Absolute Region Identifiers

Filtering targets by CIDR/address or assigning `region` by IP fails when:

- Service discovery returns a proxy/load balancer IP in a different region from the pod.
- DNS changes, pod IPs get reassigned, or NAT breaks address-to-workload mapping.
- Kubernetes metadata lacks <code>topology.kubernetes.io/zone</code> or stale labels are misread.
- Unintended cross-zone scraping occurs after pod rescheduling.

When sharding by zone, rely on **verified** topology metadata and pod/shard scheduling policies rather than ad-hoc IP regexes. When a zone has few targets yet heavy CPU load, combine zone partitioning with **hash filtering** inside the zone.

**Tricky case:** a target shifts zones during deployment. Filtering strictly by region transfers ownership from Prometheus A to B; monitor both to prevent gaps or duplicate scrapes during rollouts. Changing the series `region` label also spawns a new series identity.

## 8. How Does <code>hashmod</code> Partition Targets?

<code>hashmod</code> is a **target relabeling action**. It:

1. Reads values of <code>source_labels</code> in order.
2. Joins them using <code>separator</code> (default semicolon <code>;</code>).
3. Computes the **MD5 hash** of the concatenated string in current Prometheus implementations.
4. Takes the remainder modulo <code>modulus</code> (a positive integer).
5. Writes the result into <code>target_label</code>, typically a temporary label like <code>__tmp_hashmod</code>.
6. Uses a <code>keep</code> rule matching <code>shard ID</code> to retain only one slice of targets.

~~~text
key(target) = concat(source_labels, separator)
bucket(target) = MD5(key) % K
keep target if bucket(target) == shard_id
~~~

With K=4, buckets are 0, 1, 2, 3. This rule is **deterministic for identical inputs and modulus**, yet does not guarantee all four buckets share **equal series counts, bytes, or scrape durations**.

## 9. Two-Shard Pattern Using <code>hashmod</code> + <code>keep</code>

Suppose **two independent Prometheus processes** share a `scrape_configs` pointing to the same discovery list, differing only in their `keep` rule:

~~~yaml
# Configuration for SHARD 0, used in sandbox.
global:
  scrape_interval: 30s
  external_labels:
    cluster: lab-vn
    shard: "0"
scrape_configs:
  - job_name: api-targets
    static_configs:
      - targets:
          - "api-a:8080"
          - "api-b:8080"
          - "api-c:8080"
          - "api-d:8080"
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        separator: ";"
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "0"
~~~

On **SHARD 1**, use **the exact same target set and hash inputs/modulus**, changing only:

~~~yaml
global:
  external_labels:
    cluster: lab-vn
    shard: "1"
scrape_configs:
  - job_name: api-targets
    static_configs:
      - targets: ["api-a:8080", "api-b:8080", "api-c:8080", "api-d:8080"]
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        separator: ";"
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "1"
~~~

**Invariant:** both shards must see **the exact same discovery target list and key algorithm**. If shard 0 hashes `[job,__address__]` while shard 1 hashes `[__address__]`, targets can land on both shards or on neither.

`__tmp_shard` is a temporary label used only for relabeling and stripped after this stage; **it is not** a `shard` label automatically stored on every metric. `global.external_labels.shard` is attached on external communication (remote write/federation/alerts) and does not automatically exist on raw local TSDB series.

## 10. <code>hashmod</code> Splits by Target, Not by Individual Metric

Keep in mind: target relabeling executes **before HTTP scraping**. Once a target lands on shard 0, shard 0 scrapes **every metric** from that endpoint (except samples dropped later by metric relabeling). `hashmod` on `__address__` never automatically splits one 50,000-series exporter into 25,000 series per shard.

| Goal | Achievable via Target <code>hashmod</code>? | Proper Solution |
|---|---|---|
| Every target scraped by exactly one shard | Yes, with consistent config | Hash + keep |
| Split one exporter endpoint into two metric halves | Not automatically | Split endpoints/collectors or refactor instrumentation |
| Balance target count roughly evenly | Approximately, over many random-like keys | Measure actually, choose appropriate shard count |
| Balance load by series/payload/CPU | Not guaranteed | Measure + isolate heavy workloads into dedicated jobs |
| Keep the same target on two Prometheus for HA | Not via two distinct buckets | Run two replicas sharing the same shard assignment |
| Global querying once all targets are split | Not automatically | Querier/federation/remote backend |

If a single JMX exporter takes 15 seconds and returns 100,000 series, hashing places **that entire cost** onto one shard. Hash-balanced target counts can still leave one shard hot while others sit idle.

## 11. Choosing Stable <code>source_labels</code> for Sharding

A partition key must be **unique per unit being divided** and **stable across service discovery cycles**.

| Hash Input | Pros | Risks |
|---|---|---|
| `__address__` | Built-in on targets, typically distinct host:port | Pod IP/port changes on rollout; targets jump shards |
| `job,__address__` | Distinguishes same endpoint appearing in multiple jobs | Renaming a job changes every key; can scrape targets redundantly |
| `namespace,pod_name` from Kubernetes `__meta_...` | Stable across container IP changes | Replica/rolling pods rename; unavailable outside applicable SD |
| `namespace,service,endpoint` | Fits service-ownership models | Many endpoints sharing one key clump onto one shard |
| `region,service` | Co-locates targets by service/region | Prone to **skew**: huge services overload one bucket |
| `instance` | Easy to recognize after scrape | May be reassigned; during target relabeling check whether it exists yet |
| Random per scrape | None | **Never use**: causes churn and target flapping |

**Relabeling timing note:** `__meta_*` labels exist only during **target relabeling** supplied by service discovery; temporary labels starting with `__` disappear from TSDB samples after scraping. Therefore, hash metadata **before those metadata labels are stripped**.

### Example Selecting a Key via Kubernetes Metadata

~~~yaml
# relabel_configs snippet inside a scrape job using kubernetes_sd_configs.
relabel_configs:
  - action: hashmod
    source_labels:
      - __meta_kubernetes_namespace
      - __meta_kubernetes_pod_name
    separator: "/"
    modulus: 4
    target_label: __tmp_shard_bucket
  - action: keep
    source_labels: [__tmp_shard_bucket]
    regex: "2"
~~~

This YAML is only the **relabeling fragment**; real Kubernetes discovery, RBAC, ports/paths, and selectors are required. If a pod exposes multiple ports/containers sharing namespace + pod name, **all endpoints of that pod land in the same shard**—either intentional or a source of skew.

## 12. Relabeling Order Can Alter Sharding Outcomes

Relabel rules run **sequentially**; each rule's output feeds the next. The same target lands in a different shard if you rewrite `__address__` before hashing:

~~~yaml
relabel_configs:
  # Illustrative example: rewrite address from metadata.
  - source_labels: [__meta_kubernetes_pod_ip, __meta_kubernetes_pod_container_port_number]
    separator: ":"
    regex: "(.+):(.+)"
    replacement: "$1:$2"
    target_label: __address__
    action: replace

  # Hash __address__ AFTER rewriting it.
  - source_labels: [job, __address__]
    separator: ";"
    modulus: 4
    target_label: __tmp_shard_bucket
    action: hashmod

  - source_labels: [__tmp_shard_bucket]
    regex: "2"
    action: keep
~~~

If another shard hashes **before** rewriting `__address__`, assignments diverge. All shards must align algorithm, rule order, separators, regexes, and discovery lists.

**Never hand-edit separate relabel rules per shard.** Generate from a single template/GitOps source of truth, parameterizing only `shard_id` and `modulus`, and test resulting target sets before rollout.

## 13. <code>hashmod</code> Is Not Consistent Hashing

With N shards:

~~~text
bucket = MD5(key) % N
~~~

Changing N from 4 to 5 alters the modulo remainder for **many keys**, even when keys stay identical. That is **resharding**: targets transfer ownership across Prometheus instances. Unlike a consistent-hash ring attempting to minimize key movement.

| Change | Expected Impact |
|---|---|
| Keep key and modulus unchanged | Stable assignment, barring discovery changes |
| Change `modulus: 4` → `5` | Many targets switch buckets |
| Change input `__address__` → `pod_name` | Nearly all hash keys change mapping |
| Change separator `;` → `/` | Hash input bytes change; buckets can shift |
| Rename `job_name` when key includes `job` | Target assignments shift |
| Replica B uses different config from A | HA pair scrapes different target sets, losing redundancy |

Resizing shards is a **topology change risking continuity**, not simply bumping an integer. Test via canary, query coverage, old storage access, and alerting before cutting over.

## 14. Shard Identity and Replica Identity Are Two Different Labels

Illustrative label model:

~~~text
{cluster="prod-vn", shard="0", replica="a"}  ← shard 0, replica A
{cluster="prod-vn", shard="0", replica="b"}  ← shard 0, replica B
{cluster="prod-vn", shard="1", replica="a"}  ← shard 1, replica A
{cluster="prod-vn", shard="1", replica="b"}  ← shard 1, replica B
~~~

**`shard`** specifies which partition a series belongs to; **`replica`** specifies which HA instance collected the same target set.

- For global queries, **keep all shards** to retain full metric coverage.
- For replicas of **the same shard**, apply the proper HA dedup mechanism at the query/backend layer.
- Never deduplicate across shards using an overly broad label like `cluster` alone.
- Never drop `shard` to "save cardinality" if the query path relies on it for source identity and provenance.
- Never treat `replica` as a business SLI dimension; keep it in data/metadata only up to the dedup stage.

In practice, Thanos, Cortex/Mimir, VictoriaMetrics, and compatible systems each have **distinct replica-label declarations and HA tracker/dedup implementations**. There is no safe PromQL function that "drops `replica` and magically removes duplicates" in all scenarios.

## 15. Prometheus Operator: <code>shards × replicas</code>

Prometheus Operator supports declaring:

~~~yaml
# Conceptual fragment of a Prometheus CR in Kubernetes:
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-prod
  namespace: monitoring
spec:
  shards: 4
  replicas: 2
  # Selectors, storage, RBAC, image, and resources must be
  # defined per your actual CRD and deployment.
~~~

Per Operator docs, the StatefulSet count equals `shards` and total Prometheus pods equal **`shards × replicas`**: e.g., 4×2 = **8 pods**. Both replicas of a shard **scrape the same targets** owned by that shard; other shards scrape disjoint subsets.

In Operator-generated sharding configs, default hash inputs are typically:

| Resource | Default Key Documented by Operator |
|---|---|
| `ServiceMonitor` | `__address__` |
| `PodMonitor` | `__address__` |
| `ScrapeConfig` | `__address__` in supported Operator versions |
| `Probe` | `__param_target__` |

This is **Prometheus Operator** behavior, not a setting core Prometheus reads from `spec.shards` in `prometheus.yml`. Without Operator, you must generate scrape configs/relabel rules and manage lifecycle yourself.

### Version Note

Fields like `shardingStrategy`, `shardRetentionPolicy`, and feature gates for topology-aware/retained shards do not exist in every CRD version. When using Operator, **check the deployed API schema/Operator version** instead of copying fields from the latest docs onto an older cluster expecting Kubernetes to accept them.

## 16. Operator Custom Sharding: The <code>__tmp_hash</code> Label

Inside a `ServiceMonitor` or `PodMonitor`, Operator lets you set temporary label `__tmp_hash` to **supply the input key** for shard assignment. This is **different** from computing an integer bucket yourself via `hashmod`.

~~~yaml
# Conceptual ServiceMonitor: shard by namespace/pod rather than address.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: monitoring
spec:
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      relabelings:
        - sourceLabels:
            - __meta_kubernetes_pod_namespace
            - __meta_kubernetes_pod_name
          separator: "/"
          targetLabel: __tmp_hash
~~~

Operator feeds `__tmp_hash`'s value as the **input key** into its sharding hash instead of the default key when provided. Never set `__tmp_hash` to a constant like `"checkout"` across all pods if balance is desired; every pod sharing that key will **pile onto one shard**.

This snippet assumes the ServiceMonitor endpoint actually exposes pod metadata and port cleanly. Not all resources/service discoveries expose identical `__meta_...` labels; verify via target discovery and Operator-generated configs.

## 17. Operator: When Should Every Shard Scrape a Target?

Per Operator docs, setting temporary label `__tmp_disable_sharding` to a **non-empty** value makes **all shards** scrape that target:

~~~yaml
# ServiceMonitor endpoints/relabelings fragment, not a complete config:
endpoints:
  - port: metrics
    relabelings:
      - targetLabel: __tmp_disable_sharding
        replacement: "true"
~~~

**This is a deliberate exception**, not a default for normal metrics. It fits certain singleton exporters needed locally on every shard, yet consider:

- With K shards and R replicas, such a target gets scraped **K×R times**, multiplying series copies and network/exporter load.
- If global queries **sum** all copies, requests/s or node metrics get **multiplied by K**.
- HA replica dedup **does not remove** copies duplicated across different shards.
- An alternative is scraping the singleton on one shard only and querying it via the global query layer for global rules.

**Never enable `__tmp_disable_sharding` broadly** just to patch a single-shard dashboard missing a metric; fix **query architecture** or source permissions properly.

## 18. Topology-Aware Sharding Is a Separate Operator Feature

Newer Operator releases introduce **topology-aware sharding** by zone/region values, with several capabilities marked **Beta and gated by feature gates**. It places Prometheus pods in matching zones and keeps target scrapes within-zone to cut cross-zone traffic.

Comparison:

| Type | Distribution Input | When Needed |
|---|---|---|
| Address hashing | `__address__` or probe target | Near-random target balancing |
| Custom hashing | `__tmp_hash` from metadata | Keeping affinity to a workload key |
| Topology-aware | Zone labels + scheduling rules | Reducing cross-zone network/cross-failure-domain dependencies |

Topology-aware **does not mean** every zone has equal targets/samples. If zone A has 20,000 series/target while zone B has 500 series/target, zone A can still overload even with two Prometheus instances per zone.

Never copy topology fields from newer docs when your Operator version/CRD does not support them. Check the compatibility matrix and test manifests in staging.

## 19. Why Doesn't Sharding Provide HA?

With two shards without replicas:

~~~text
Targets A ──> Shard 0
Targets B ──> Shard 1
~~~

If Shard 1 fails, all Targets B **have zero Prometheus scraping them**; data stops until Shard 1 returns or failover/resharding runs. A healthy Shard 0 **cannot observe** Targets B.

With 2 HA replicas per shard:

~~~text
Targets A ──> Shard 0 / replica a
         └──> Shard 0 / replica b
Targets B ──> Shard 1 / replica a
         └──> Shard 1 / replica b
~~~

If one replica fails, the surviving replica of **the same shard** keeps scraping that target set. Still, if both replicas share a node, PVC, or failure domain, one infrastructure failure kills the pair. Configure pod anti-affinity/zone spread, separate volumes, readiness, and networking properly.

**HA is not strictly zero-gap**: failover and query-layer dedup can incur small sample offsets, clock skew, or timestamp shifts. Test failover and evaluate effects on `for` alerts, native histograms, and SLOs.

## 20. Local Shard Queries Differ from Global Queries

Suppose shard 0 holds 60% of API pods and shard 1 holds 40%:

~~~text
Shard 0: requests/s = 600; errors/s = 12
Shard 1: requests/s = 400; errors/s =  4
~~~

Running on **shard 0 alone**:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

returns ~**600 requests/s**, not 1,000. Treating this silently as global under-reports traffic by 40%. Querying error ratio on shard 0 alone yields 12/600 = 2%, whereas the true global ratio is:

~~~text
(12 + 4) / (600 + 400) = 16/1000 = 1.6%
~~~

Service, code, and region labels in the example are simplified for illustration. In production, add proper selectors to avoid mixing 4xx/5xx or unrelated applications.

**Never "fix" by multiplying shard 0's output by 2**; target hashing never balances traffic evenly, jobs/regions vary, and changing shard counts breaks the multiplier further.

## 21. Three Ways to Build a Global Query Layer

Three common approaches exist, each with trade-offs:

| Approach | Where Global Query Executes | Strengths | Limitations |
|---|---|---|---|
| **Thanos Querier + sidecars/StoreAPI** | Querier reads from all shards, performing HA replica dedup when configured properly | Preserves raw labels, global PromQL, optional object storage | Requires operating sidecars, StoreAPIs, cache/availability, and dedup |
| **Remote Write to a central backend** | Centralized backend like Mimir/Cortex/VictoriaMetrics or compatible service | Centralized ingest, retention/query, and multi-cluster | Requires managing remote queues, HA dedup, tenancy, cost, series identity |
| **Hierarchical federation <code>/federate</code>** | Top Prometheus pulls selected current series from sources | Fits small sets of regional/service recorded metrics | Does not copy full raw history; subject to scrape cadence, labels/timestamps, and cardinality |

Never assume "having Thanos" automatically deduplicates right. For instance, Thanos Querier configures **replica labels**; if misconfigured to strip `shard` too, queries silently lose data. For Remote Write backends, backends may require specific cluster/replica labels or HA trackers; **read the specific product's documentation**.

### Mandatory Verification Checkpoints

1. Does the source set cover **all active shards**?
2. Which label identifies HA replicas? Does dedup run **strictly within each shard**?
3. Does the system distinguish raw series from shard 0 vs. shard 1 before/after resharding?
4. When one StoreAPI/remote receiver is unavailable, do queries return **partial results with warnings** or fail explicitly?
5. Can the query layer read historical data from shards that have already been scaled down?
6. Does the remote-backend write path preserve required samples/tenants/timestamps and native histogram types?

Never deploy global SLO alerts to production without clear answers to these questions.

## 22. Global PromQL: Always Run <code>rate</code> Before <code>sum</code>

Suppose Counters are scraped independently across multiple pods/shards:

~~~promql
# RIGHT: detects resets per individual Counter series before summing.
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)

# WRONG ORDER across multiple Counters that can reset:
rate(
  (sum by (service) (http_requests_total{environment="prod"}))[5m:]
)
~~~

The wrong subquery in the second example fabricates a virtual "summed Counter": when a single pod resets, the sum dips and `rate` misinterprets it as a reset of the entire sum. With sharding, pods moving ownership during resharding break it even worse.

**Prerequisite for accurate global expressions:** raw data from **every required shard** must be present, and HA replicas must be deduplicated per contract. If only shard 0 is visible, PromQL runs cleanly yet the result **omits part of the service**.

## 23. Global Error Ratio Must Sum Numerator and Denominator

With HTTP status codes:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Never take `avg(shard_error_ratio)` for a system-wide error ratio when shard traffic volumes differ.

Example:

| Shard | Requests/s | Errors/s | Error Ratio |
|---|---:|---:|---:|
| 0 | 900 | 9 | 1% |
| 1 | 100 | 9 | 9% |
| **Global** | **1,000** | **18** | **1.8%** |

Averaging the two shard ratios gives **5%**, wrong compared to **1.8%** because shard 0 handles nine times the traffic. Sum the rates first, then divide once.

If the denominator is missing or 0, do not default **No data to healthy 0%**. On global alerts, add dedicated alerts for **missing shards/scrape data** and define zero-traffic semantics per SLO.

## 24. Global Average and p95 Are Not Averages of Shard Results

### Average

If shard 0 has 900 requests averaging 0.2s latency and shard 1 has 100 requests averaging 1.0s latency:

~~~text
Global average = (900×0.2 + 100×1.0) / (900+100)
               = 0.28 seconds

Simple average of shard averages = (0.2+1.0)/2
                                 = 0.6 seconds (WRONG)
~~~

With histogram `_sum` and `_count`, compute from rates of **total sum / total count**:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

### P95 Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

This sums **bucket rates** across all shards before computing the quantile. **Never** average per-shard p95s and call it global p95.

### P95 Native Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Requires query engine/storage support for native histograms and validly aggregatable histogram schemas. When mixed or incompatible schemas occur, inspect annotations/warnings and raw data rather than assuming numeric outputs are always valid.

## 25. Recording Rules per Shard: Compute Only What the Shard Truly Sees

A rule on each shard:

~~~yaml
groups:
  - name: shard-local-slis
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

Each recorded series here is a **partial shard aggregate**, not the full service rate if the service spans multiple shards. When shipping to a global query/backend, preserve **shard identity** in external labels or an equivalent ingest contract so partial values from different shards never overwrite the same time-series identity.

Once the query layer has **deduplicated replicas** and sees all shards:

~~~promql
# Global request rate:
sum by (service) (service:http_requests:rate5m)

# Global 5xx ratio:
sum by (service) (service:http_requests_5xx:rate5m)
/
sum by (service) (service:http_requests:rate5m)
~~~

Never wrap `rate(service:http_requests:rate5m[5m])` a second time: the recorded metric is already a **per-second rate**, and calling `rate()` again turns it into a "derivative of a rate."

### Warning on the `shard` Label

`global.external_labels` apply during outbound transport (Remote Write/federation/sidecar) and **do not automatically populate local TSDB series**. Thus, two shards running identical recording rules produce partial series with **identical labelsets inside their own local TSDBs**. They stay safe only when the global side **attaches/preserves shard identity before merging** and dedup drops only **matching replicas**. If the backend fails to separate shards, partial series collide or get mistaken for duplicates.

## 26. Where Should Recording Rules and Alerting Rules Live?

| Rule Type | Appropriate Evaluation Tier | Why |
|---|---|---|
| Pod/container CPU or memory | Local shard scraping the target | Holds full pod series for that shard; fast detection |
| Scrape failure `up==0` | Local shard + independent monitoring of Prometheus itself | Distinguishes pod failure from full shard loss |
| Per-shard recording rates and histogram bucket rates | Local shard | Cuts raw data volume sent globally |
| Service-wide 5xx ratio | Global query layer/Ruler/backend holding all shards | Avoids missing part of traffic |
| Multi-region SLO / system-wide p95 latency | Global query/Ruler | Requires total numerators/denominators or buckets across regions |
| Shard availability and missing coverage | Monitoring/queries outside the monitored shards | A dead shard cannot reliably alert on itself |

If two HA replicas evaluate local alert rules, Alertmanager receives notifications from both; **design external labels/Alertmanager dedup** so one incident does not trigger multiple pages. Equally, never strip labels so aggressively that distinct sources collapse into one alert.

**A local rule can be syntactically valid PromQL yet semantically wrong in scope.** For instance, a global threshold like `sum(rate(errors_total[5m])) > 100` must not run independently on each shard assuming it catches system-wide totals.

## 27. When One Shard Disappears, Queries Can Fail Silently

Imagine after a network fault:

~~~text
Global source inventory: shards 0, 1, 2, 3
Currently queryable:     shards 0, 1, 3
Unreachable:             shard 2
~~~

A query such as:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

may **still return a number** if the query engine returns partial data rather than failing. That number reflects only three shards, falsely depressing traffic and distorting error ratios, while charts show no obvious error.

### Guarding Against "Partial Success"

1. Track **which Prometheus/StoreAPI/shard instances are queried** against expected inventory.
2. Check HTTP API warnings/annotations/partial-response semantics for your **actual query product/version**.
3. For critical SLOs, favor **explicit failure over silent partial results**, or display incomplete-data warnings prominently.
4. Alert whenever a shard drops out or goes stale; run independent monitoring per instance.
5. Test killing one source in a sandbox and verify whether Grafana/alerts/recording rules detect missing data.

Never apply `or vector(0)` as a blanket fix for missing shards: it converts missing telemetry into "0 errors," hiding outages.

## 28. Querying Across Multiple Shards and HA Replicas: Double Counting

Suppose shards 0 and 1 each have replicas A and B:

~~~text
Shard 0A: 600 requests/s
Shard 0B: 600 requests/s  ← B scrapes the same targets as A
Shard 1A: 400 requests/s
Shard 1B: 400 requests/s  ← B scrapes the same targets as A
~~~

If the query backend returns all samples **without HA dedup**:

~~~text
sum(...) = 600 + 600 + 400 + 400 = 2,000 req/s  (WRONG)
~~~

Accurate values after replica dedup:

~~~text
shard 0 = 600 req/s
shard 1 = 400 req/s
global  = 1,000 req/s
~~~

**Never use `max by(service)` to "dedup"** because if distinct shards carry 600 and 400, `max` keeps only 600, also wrong. HA dedup identifies **replica pairs of the same series**, not an arbitrary aggregation across distinct metrics.

## 29. Duplicate Labels When Remote Writing from Multiple Shards

External identity pattern:

~~~yaml
global:
  external_labels:
    cluster: prod-vn
    shard: "0"
    replica: "a"
~~~

Across different replicas/shards, update `shard` and `replica` accordingly. The remote backend needs to know:

- Preserve `shard` so partial aggregates from different partitions **are never treated as one series**.
- Deduplicate `replica` **within the same shard** per the backend's HA mechanism.
- `cluster` prevents collisions between two clusters sharing `instance` or `job` names.
- Never drop `shard` and `replica` labels arbitrarily in `write_relabel_configs`; doing so risks duplicate timestamps/out-of-order errors or double counting.

Notably, a backend with an HA tracker often expects a **specific cluster/replica label pair** per its config, which may differ from Thanos Querier's replica labels. **Read backend documentation** instead of assuming every system deduplicates automatically just because a label is named `replica`.

## 30. Sharding by Region: Pitfalls of Putting System-Wide Alerts at Each Source

Example:

~~~text
VN:  5xx errors / total requests = 2 / 100 = 2%
SG:  5xx errors / total requests = 8 / 100 = 8%
~~~

If the global threshold is `error ratio > 5%`, VN does not fire while SG fires. Yet global ratio = (2+8)/(100+100) = 5%, which **does not exceed 5%** in this example.

A **per-region** alert may be valid and needed to investigate SG; just never name/label a rule querying SG alone as "GlobalHighErrorRatio."

Solution:

- Keep per-region alerts at the source with explicit local scope.
- Keep global alerts on a Ruler/query layer holding data from both regions.
- When one region disconnects, emit a dedicated **missing region data** signal rather than computing global ratios over the remaining region pretending it is complete.
- Add labels like `scope=region` or `scope=global` if your alert contract permits, preventing confusion for on-call.

## 31. Scaling Shards Does Not Move TSDB History Automatically

Prometheus stores local data in each process's TSDB/WAL. When changing `shards: 2` to `shards: 3`:

1. Operator or controller updates target relabel assignments.
2. Many targets switch shards because `hash % 3` differs from `hash % 2`.
3. New shards start scraping their newly assigned targets **from now on**.
4. Historical raw samples already written on old shards **do not copy** to new shards.
5. Global historical queries must still reach the old sample stores (old shard TSDBs, object storage, or retaining backends).

Per Prometheus Operator docs, scaling shards up/down **does not reshard historical data**. When scaling down, pods of retired shards may no longer be queryable; some Operator versions support an experimental/Beta **shard retention policy** to keep old data queryable for a configured duration, subject to feature gates/version checks.

### Before and After Ownership Transfer

~~~text
Before changing 2 → 3 shards:
  Target X → shard 1, historical data 12:00–13:00 in shard 1 TSDB

After changing:
  Target X → shard 2, new data 13:01 onward in shard 2 TSDB

If queries point only to shard 2:
  history before 13:01 appears EMPTY even though it still sits in shard 1
~~~

Also, if external label `shard` forms part of series identity on the global backend, a target moving shards can appear as **a new series** (`shard="1"` → `shard="2"`). Account for this when evaluating `rate()` across windows spanning the migration timestamp.

## 32. The Handoff Window Can Cause Gaps or Double Scrapes

Resharding is not necessarily an atomic transition across every Prometheus replica/shard. If:

~~~text
12:00:00  Old shard still scrapes Target X.
12:00:02  New shard also starts scraping Target X.
12:00:05  Old shard loads new config and stops scraping X.
~~~

brief **overlap** of a few scrapes occurs. Conversely, if the old shard stops before the new shard starts, a **gap** occurs. Both affect TSDB/queries:

| Phenomenon | Impact |
|---|---|
| Old/new shard overlap | Two series at the same time with differing shard labels; global `sum` can double-count |
| Ownership gap | `rate` windows lack samples or must wait for two points on the new shard |
| Changed `shard` label | Historical queries grouping by `shard` see a boundary |
| App Counter reset during rollout | `rate` must detect per-instance resets, never sum raw Counters |
| New shard lacks rule files yet | Recorded rates at global tier may briefly drop out |
| Old shard scaled down immediately | History becomes unqueryable without remote backups or retention |

**Never cite a temporary "traffic dip" on a dashboard as proof that the app lost requests** during a shard resize. Cross-check source inventory, target assignments, and query warnings.

### Record the Cutover Timestamp

Log the UTC timestamp, config version, shard/replica counts, per-shard sample rates, old/new owners of canary groups, which sources the query layer reads, and before/after coverage windows. When reporting weekly/monthly SLIs, document any migration gap or double-count window.

## 33. Controlled Process for Scaling from 2 to 3 Shards

| Phase | Action | PASS Gate |
|---|---|---|
| **Inventory** | List real targets and cost per job/region | Zero unowned targets |
| **Capacity** | Measure series/target, samples/s, scrape duration, disk head, remote queues | Clear justification and budget for adding a shard |
| **Query readiness** | Confirm global querier/backend reads all old/new shards | Verified accurate HA dedup |
| **Historical plan** | Object storage/retained shards/backups per version | History never lost silently |
| **Config** | Same hash key, new modulus, shard IDs 0..N-1, HA replica configs | No missing or duplicate `keep` rules |
| **Canary/simulation** | Compare before/after target assignments on sample targets | Reshuffle/overlap scope understood |
| **Rollout** | Coordinate Operator/GitOps per runbook | Runtime configs and target health read back |
| **Observe** | Scrape success, no-data, sample rates, series/churn, query warnings | No overload or signal loss |
| **Alerting** | Test local/global rules and Alertmanager dedup | No false paging |
| **Handover** | Record cutover UTC and query contract | Dashboard/SLO owners sign off |
| **Rollback** | Old config plus read path to data already written on new shards | Neither current nor historical coverage lost |

With Operator, changing `spec.shards` edits a CRD without migrating WAL or blocks. With manual `hashmod`, **every shard** must receive the updated modulus and shared key together; never update a single file and call the topology complete.

## 34. Avoiding Missing or Duplicate Partitions

With 4 shards ID 0,1,2,3, the desired invariant for **any normal target** is:

~~~text
count(shards_that_keep(target)) = 1
~~~

With R replicas per shard:

~~~text
count(prometheus_replicas_that_scrape(target)) = R
~~~

Explicit exceptions (targets intentionally scraped by all shards, like `__tmp_disable_sharding`) must be tagged separately and excluded from normal assertions.

A solid validation compares post-relabel target sets across shards:

~~~text
Union of assigned targets across shards = expected target inventory
Intersection between distinct shards     = empty (barring exceptions)
Assignment per HA replica of one shard   = identical
~~~

**Never rely solely on total target count.** If two shards each report 100 targets against an inventory of 200, yet 20 targets run on both and 20 targets run on neither, the sum still reads 200 while coverage is broken.

## 35. Query Coverage Checks Need an Independent Inventory Source

A query such as:

~~~promql
# Scrape success rate among currently present up series.
avg by (shard) (up{job=~"api.*"})
~~~

sees only **target series already ingested** into the backend/query layer. If an entire shard disconnects, **no row** appears for that shard while surviving shards stay green.

To detect a missing shard:

- Maintain an expected configuration inventory (K shards × R replicas, with expected owner endpoints).
- Monitor each Prometheus process externally (blackbox/self-scrape from an independent observability stack).
- Count healthy sources/StoreAPI endpoints at the query layer against inventory.
- Run Alertmanager/Ruler in a separate failure domain if outages must be caught while primary Prometheus is down.
- Diff snapshots of discovered/active/dropped targets per shard to spot target gaps.

Example per-shard check when **`shard` labels already exist at the global backend**:

~~~promql
# Inspects which shards are currently present.
count by (shard) (up{job="api-targets"})

# Scrape success rate among up series that actually exist.
avg by (shard) (up{job="api-targets"})
~~~

**Do not treat row counts from this query as a complete source inventory**: series from a vanished shard drop out of the vector and go uncounted; expected shard IDs must come from an independent management source.

## 36. Metrics and APIs to Read Actual State

On **each Prometheus shard/replica**, use read-only queries/GET calls:

~~~bash
# READ-ONLY: build/version.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: effective config, including target relabeling.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: active targets and lastScrape/health/lastError.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'

# READ-ONLY: dropped targets, if supported by API/version.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped'
~~~

Essential metrics:

~~~promql
# Scrape health of targets still tracked by discovery.
up

# Last scrape duration per target.
scrape_duration_seconds

# Samples returned per scrape.
scrape_samples_scraped

# Samples remaining after metric relabeling.
scrape_samples_post_metric_relabeling

# Total samples/s appended to the process's TSDB head.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Process Head series.
prometheus_tsdb_head_series

# Series created/s.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

On Thanos/corresponding backends, monitor **store endpoint health, query warnings/partial responses, dedup settings, object-store/remote queue lag, and global recording-rule evaluation**. Exact metric names on Thanos/Mimir/remote backends differ from Prometheus; check version-specific dashboards rather than inventing unverified metric names.

## 37. TSDB, Network, and Cardinality Implications

Sharding lowers load **per shard**, yet total fleet data does not automatically shrink:

~~~text
Shards K=4, replicas R=2
Normal target X belongs to one shard

Each time target X emits 1,000 samples:
  replica A ingests ~1,000 samples
  replica B ingests ~1,000 samples

Total across HA fleet ~2,000 samples per single scrape
~~~

If Remote Write on **both replicas** sends data and the remote backend lacks ingest dedup, network/storage scales by R. Even with backend HA-tracker dedup, sender bandwidth/queue overhead remains even though downstream keeps one copy.

Furthermore, cardinality is more than target counts:

- Classic histogram buckets multiply series by label/bucket layouts.
- `pod_uid`, `request_id`, raw paths, or dynamic labels trigger high churn.
- A single target emitting huge series counts cannot be split via target `hashmod`.
- `metric_relabel_configs` cuts ingest **after HTTP scrape**, without saving exporter/network cost.
- Recording rules and alert states generate extra series; adding shards replicates them across local TSDBs.

A solid design tracks **p95 scrape duration, active series, samples/s, bytes/sample, remote queues, and retention** per shard rather than looking only at `Targets: 500/500 UP`.

## 38. Lab A — Choosing Among Job, Region, and `hashmod` Using a Scenario Table

No Prometheus runtime required. Consider three workloads:

| Group | Targets | Series/Target | Scrape Interval | Estimated Samples/s |
|---|---:|---:|---:|---:|
| Critical APIs, region VN | 300 | 8,000 | 15s | 160,000 |
| Node exporters, region SG | 600 | 500 | 60s | 5,000 |
| Batch/JMX, multi-region | 100 | 4,000 | 120s | ~3,333 |
| **Total** | **1,000** | — | Varying | **~168,333** |

### Problem 1: Splitting into Three Prometheus Instances by Job

Each Prometheus takes one group above. **Clear ownership**, yet the VN API shard absorbs **160,000 samples/s** while the node shard handles 5,000: **severely imbalanced** load.

### Problem 2: Splitting by Region

Fits network/failure domains, yet 300 API targets stay concentrated in VN, failing to resolve CPU/memory exhaustion if VN exceeds budget. Add **intra-region `hashmod` inside VN**.

### Problem 3: Splitting the VN API Group into Four Buckets

Assuming uniform targets and series within the group, each API shard averages:

~~~text
300 targets / 4 = ~75 targets/shard
160,000 samples/s / 4 = ~40,000 samples/s/shard
~~~

This expects reasonably uniform hash distribution; in practice `hashmod` ignores per-target cost. Collect `scrape_samples_scraped` per target and verify real load.

**PASS Lab A** when the learner explains why job/region sharding gives clean operations yet skews easily, and why `hashmod` reduces target skew **without fixing an overly heavy exporter's cardinality**.

## 39. Lab B — Two Shards Using `hashmod`, Auditing Disjoint Targets

**Scope:** this lab uses **two independent sandbox Prometheus instances** sharing fixture targets, never production endpoints. Without a sandbox, read the YAML and perform the set math on paper.

### Step 1 — Configure Two Variants

~~~yaml
# Common target set used across both sandboxes.
scrape_configs:
  - job_name: demo-api
    scrape_interval: 30s
    static_configs:
      - targets: ["demo-a:9100", "demo-b:9100", "demo-c:9100", "demo-d:9100"]
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 2
        target_label: __tmp_hashmod
      - action: keep
        source_labels: [__tmp_hashmod]
        regex: "0"
~~~

On shard 1, keep **everything identical** except:

~~~yaml
# Replacement final keep rule (shard 1):
- action: keep
  source_labels: [__tmp_hashmod]
  regex: "1"
~~~

This snippet is specifically for shard 1's `relabel_configs`; **do not paste a floating rule into root config**. If both Prometheus instances keep `regex: "0"`, both scrape the exact same bucket and shard 1's half is missed.

### Step 2 — Validate Before Applying

~~~bash
# On a machine/sandbox with Prometheus promtool.
promtool check config /etc/prometheus/prometheus.yml
~~~

### Step 3 — Readback After Sandbox Reload

~~~bash
# READ-ONLY on SHARD 0:
curl -fsS 'http://SHARD0_HOST:9090/api/v1/targets?state=active'
curl -fsS 'http://SHARD0_HOST:9090/api/v1/targets?state=dropped'

# READ-ONLY on SHARD 1:
curl -fsS 'http://SHARD1_HOST:9090/api/v1/targets?state=active'
curl -fsS 'http://SHARD1_HOST:9090/api/v1/targets?state=dropped'
~~~

Compare `activeTargets[].discoveredLabels.__address__` or the target label returned by your version. If relabeling alters the address, pick a **normalized identifying key** to compare inventories rather than merely counting `up` metrics.

### Step 4 — Compute Set Operations

~~~text
E = {demo-a, demo-b, demo-c, demo-d}  (expected)
A = targets retained on shard 0
B = targets retained on shard 1

PASS when:
  A ∪ B = E
  A ∩ B = ∅
  Every target is assigned to exactly one shard
~~~

**Do not require `|A|=|B|=2`.** `hashmod` does not promise exact 50/50 splits over four targets. Proving **full coverage without overlap** matters more than forcing two items per bucket.

## 40. Lab C — Adding HA Replicas Without Doubling SLOs

**Goal:** deploy a conceptual **2 shards × 2 replicas** setup in staging, or analyze the CRD configuration if no cluster is available.

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: lab-prometheus
  namespace: monitoring
spec:
  shards: 2
  replicas: 2
~~~

This YAML is a **fragment**, omitting standard Prometheus CRD fields (monitor selectors, storage, permissions, image, etc.). Never apply verbatim to production.

Expected layout:

~~~text
Shard 0 replica A: T0
Shard 0 replica B: T0   (same target set)
Shard 1 replica A: T1
Shard 1 replica B: T1   (same target set)

T0 ∩ T1 = ∅
T0 ∪ T1 = all expected targets
~~~

Checks:

1. Does Operator create pods matching 2×2?
2. Do both replicas of **the same shard** have identical post-relabel target lists?
3. Are the two shards' target sets disjoint barring exceptions?
4. Does global querying properly **HA-dedup** replica pairs?
5. Query request rate with/without dedup in sandbox; expect roughly double totals if replicas are summed twice.
6. Temporarily stop **one replica** in staging using authorized admin tools; does the surviving replica keep scraping/serving data?
7. Stop an entire shard in an **isolated environment** fault test; observe how global queries report incomplete/No data.

**PASS Lab C** when the learner distinguishes **losing a replica != losing a shard**, preserves full target coverage, and prevents global double counting.

## 41. Lab D — Testing Global Ratio and p95 with Numbers

An **HA-deduplicated** dataset contains:

| Shard | Requests/s | 5xx/s | Total Latency (seconds/s) | Observations/s |
|---|---:|---:|---:|---:|
| A | 900 | 9 | 180 | 900 |
| B | 100 | 9 | 100 | 100 |

Results:

~~~text
Global Requests/s = 1,000
Global 5xx/s      = 18
Error ratio       = 18 / 1,000 = 1.8%
Mean latency      = (180 + 100) / (900 + 100) = 0.28s
~~~

If both replicas are queried without dedup, all counts double; the 5xx ratio in this uniform example **still equals 1.8%**, so checking the ratio alone **fails to spot** duplication. Yet traffic totals, SLO event counts, and other calculations are wrong.

**Global p95 cannot be derived from average latency.** To compute global p95, gather raw observations or histogram buckets/schemas across all shards, sum distributions properly, and only then evaluate the quantile.

**PASS Lab D** when explaining error-ratio weighting, weighted means, and why "averaging shard p95s" is statistically invalid.

## 42. Lab E — Simulating Resizing from 2 to 3 Shards

**Never change `modulus` in production for a lab exercise.** Use a sandbox or synthetic targets to compare before/after states:

~~~text
Before:
  K=2, buckets 0 and 1
  each target has old_owner = hash(key) % 2

After:
  K=3, buckets 0, 1, and 2
  each target has new_owner = hash(key) % 3
~~~

### Questions to Answer

1. How many targets changed owners? Do not assume only targets moving to the new shard shifted.
2. Do old shards still hold queryable **historical blocks**?
3. During handoff, did any target see scrape overlaps or gaps?
4. Does the remote backend show differing `shard` labels on the same raw series across the transition?
5. Do recording rules on new shards already have at least two raw samples in their rate window?
6. When shutting down old shards, do historical dashboards turn blank on days before cutover?
7. Does rolling back K=2 move targets again and create a second gap?

### Submission Table

~~~text
Target key | owner K=2 | owner K=3 | source scrape count | history readable? | notes
...
~~~

**PASS Lab E** when reporting old/new ownership, preserving a query path to old historical data, and never masking missing windows via `or vector(0)`.

## 43. Lab F — Measuring Real Imbalance Instead of Target Count Alone

Suppose after hashing 200 targets across two shards:

| Metric | Shard 0 | Shard 1 |
|---|---:|---:|
| Active targets | 100 | 100 |
| Head series | 4,000,000 | 800,000 |
| Samples/s appended | 90,000 | 18,000 |
| Scrape p99 | 7s | 0.4s |
| CPU | 90% | 25% |

Target counts look **balanced 50/50**, yet real cost is skewed **5× in series and samples/s**. Likely cause: high-cardinality JMX/histogram jobs or a massive exporter response landed on shard 0.

Reasonable remediation plan:

1. Identify hot targets via `scrape_samples_scraped` and scrape duration.
2. Audit Metric/Label design at the source: raw user IDs, pod churn, excessive buckets.
3. Isolate heavy exporters into a dedicated job/pool with its own quotas.
4. Increase K or change hash keys only after evaluating resharding/history/query impacts.
5. Re-measure samples/s, head series, CPU, and duration after canarying.

**PASS Lab F** when never equating target counts with balanced load, and prioritizing source cardinality reduction before adding Prometheus instances indefinitely.

## 44. Case Study — Two Shards Scraping the Same Target Set

A team runs two independent `hashmod` configs, yet when copying the file forgot to change `regex: "0"` to `regex: "1"` on the second shard.

~~~yaml
# WRONG: both SHARD 0 and SHARD 1 run this rule.
- action: hashmod
  source_labels: [job, __address__]
  modulus: 2
  target_label: __tmp_hashmod
- action: keep
  source_labels: [__tmp_hashmod]
  regex: "0"
~~~

Consequences:

- Both instances scrape **the same bucket 0**.
- No instance owns bucket 1; monitoring for half the targets is lost in the idealized model.
- If each shard attaches a different external label, the backend sees two copies of bucket 0 and **double-counts**.
- `up` on both shards reads 1 for bucket 0 targets, fooling operators into thinking everything is healthy.
- Local dashboards querying only bucket 0 look fine while bucket 1 data **does not exist**, despite normal-looking active scrape totals.

**Investigation:** fetch `/api/v1/targets?state=active` from **both instances**, compare `__address__` against expected inventory, and verify identical modulus, hash key, separator, relabel order, and `keep` regex. Never rely solely on `config reload successful` or equal target counts.

**Fix:** update shard 1 to keep bucket 1, validate config, roll out cleanly, and monitor across several scrape cycles. Samples never scraped during the misconfiguration **cannot be regenerated retroactively** by fixing the keep rule.

## 45. Case Study — Global Traffic Drops After One Shard Disconnects

A query layer reads shards 0–3. Shard 2 loses networking, yet the query UI still returns HTTP 200 with **partial data**. Dashboard:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

suddenly drops from 10,000 to 7,500 requests/s. Operations thinks traffic plunged due to a backend bug or campaign ending, when in reality ~25% of targets are simply unqueried.

### Resolution Workflow

1. Check whether the dashboard/query API returned **warnings/partial response**.
2. Inspect StoreAPI/remote backend/Prometheus sources against expected shard IDs, not just query outputs.
3. Check Shard 2's CPU/memory/TSDB health and network path to the query layer.
4. Check Shard 2's HA replica B: if still alive, why isn't the query layer routing to it?
5. If the full shard is lost, declare a **monitoring coverage** incident rather than converting missing series into healthy 0.
6. During investigation, clearly flag dashboards/SLOs as **incomplete** so business decisions account for missing coverage.
7. After recovery, verify series counts/samples/s, timestamps, and alert state before closing the incident.

**Lesson:** a query returning numbers does not mean all sources are present; sharding creates a duty to detect **missing partitions** globally.

## 46. Case Study — Scaling Down Shards Loses Dashboard History

From `shards: 4`, operations scales down to `shards: 2` after peak hours and deletes the extra two StatefulSets. Last-30-day dashboards suddenly lose portions of older days' data.

### Mechanism

Historical blocks for targets previously on shards 2 and 3 **are not automatically moved** to shards 0 and 1. Once pods/PVCs/StoreAPIs for old shards are removed without object storage or a retention policy, the query layer loses access to part of history.

### Lessons and Recovery

- Before scaling down, verify historical blocks from all old shards remain accessible.
- If using an Operator version with support, evaluate **retained shards policy** per official docs (often Beta and feature-gated).
- If using long-term object storage, confirm blocks uploaded cleanly and the query layer discovers them.
- Never assume deleted PVCs can be recovered from WAL; follow backup/restore runbooks.
- Never bump retention on surviving shards expecting old shards' history to materialize there.
- If data is genuinely lost, document exact timestamp/series scope and SLO impact; restore from backup or long-term storage if available.

**Lesson:** shard count is a **storage and query topology**, not just a CPU-balancing knob.

## 47. Runbook for Troubleshooting Query Discrepancies After Sharding

### Step 1 — Identify Which Question Is Being Answered

Is a `sum by(service)(...)` query **local**, **regional**, or **global**? Which datasource serves it? Does it apply HA dedup? Never debug query labels before confirming data scope.

### Step 2 — Check Shard and Replica Inventory

~~~text
Expected shards: 0,1,2,3
Expected replicas/shard: a,b
Expected sources: 8 Prometheus processes

Actual active sources: ...
Actual query-visible stores: ...
Actual errors/warnings: ...
~~~

Which datasets are missing from queries? Which sources return errors? Cross-check against target ownership tables.

### Step 3 — Inspect Identifying Labels

Check `cluster`, `region`, `shard`, `replica`, `job`, `instance`, and whether external labels attach **after local ingestion**. Avoid dropping labels in ways that cause collisions or mimic HA duplicates.

### Step 4 — Verify Query Math

- Counters: `rate` per series before `sum`.
- Error ratio: sum of error rates divided by sum of request rates.
- Mean latency: sum of `_sum` rates divided by sum of `_count` rates.
- Histogram quantile: sum bucket rates/native histograms before computing quantile.
- Recorded rates: never call `rate()` a second time.
- No data: never fill with 0 to mask a missing shard.

### Step 5 — Check Rollout/Reshard Timestamps

Did `modulus`, hash key, region mapping, or `cluster` label change recently? A target moving shards can lose continuity locally while historical blocks sit on the old shard. Verify cutover UTC times.

### Step 6 — Check Performance/Retention

CPU overload, scrape timeouts, pending remote queues, or small local retention can all drop selected data. Inspect `scrape_samples_scraped`, head series, disk, and query warnings.

### Step 7 — Fix One Cause at a Time

When troubleshooting, do not simultaneously tweak modulus, labels, relabel order, query dedup, and `or vector(0)`. Pick **one** evidence-backed hypothesis, canary it, measure before/after, and preserve a rollback path.

### Step 8 — Close the Incident Only with Coverage Evidence

Close only once **all expected targets/shards are queried completely**, HA dedup is accurate, recording/global alerts use proper scope, and historical horizons remain intact. Low CPU or a chart showing some number is insufficient for PASS.

## 48. Quick Diagnostic Reference Table

| Symptom | Possible Cause | What to Check |
|---|---|---|
| One shard at 90% CPU, another at 20% | Hash balances target counts, not scrape cost | Samples/target, exporter duration, hist buckets |
| Two shards scrape the same targets | Identical keep regex or differing hash key/order | Intersection of active targets |
| A group of targets is unscraped | Missing bucket keep, discovery mismatch, or relabel drop | Expected vs. union of active targets |
| Global requests/s lower than real local sum | Missing shard or partial query | Query-visible sources, warnings |
| Global requests/s doubled | Un-deduplicated HA replicas or shared target across shards | Replica labels / disable-sharding exceptions |
| Rate spikes around rollout | Target switched shards, Counter resets, or overlap window | Cutover timestamp, raw per-series |
| Global 5xx ratio differs from true value | Averaged shard ratios ignoring traffic weight | Sum numerator / sum denominator |
| Global p95 differs from expected | Averaged shard p95s or bucket/schema mismatch | Raw buckets/native histogram aggregation |
| `avg` query too high | Averaged averages ignoring counts | Sum of `_sum` / sum of `_count` |
| Global alert fires only in SG | Rule runs locally in SG | Rule scope, datasource |
| One Prometheus replica lost yet data complete | HA surviving replica works | Query dedup, target coverage |
| Full shard lost and data disappears | Sharding without HA fallback | Expected sources and independent monitoring |
| History vanishes after scale-down | Old shard blocks unqueryable | Retained policy/object storage/backups |
| Scaling K→K+1 triggers series churn | Modulus/hash assignment changed | Old/new ownership, external labels |
| Query on one shard is empty | Target belongs to another shard | Hash bucket ownership |
| Target scraped K×R times | `__tmp_disable_sharding` | Generated relabel configs/targets |
| Custom Operator sharding piles onto one shard | Constant `__tmp_hash` or wrong key | SD metadata, distribution |
| Queries missing `shard` locally | Declared only in `external_labels` | Query at backend/federation, not local |
| Remote-write series collision | Wrongly dropped shard/replica/cluster | `write_relabel` + backend HA config |
| Backend holds data yet UI shows no partial warning | Query partial-response policy | API warnings/sidecar health |
| Adding shards increases total WAL | HA replicas/extra rules/remote writers | Fleet total samples/s and queues |
| Target counts equal yet bytes skewed | Heavy exporters/histograms/cardinality | Payload/network/TSDB metrics |

## 49. Self-Assessment Exercises with Answers

**1. How does sharding differ from HA replication?**

**Answer:** sharding splits targets into partitions; HA replication creates redundant copies scraping the same targets within each partition. Another shard does **not** back up targets of a failed shard.

**2. With 4 shards and 2 HA replicas per shard, what is the total number of Prometheus processes?**

**Answer:** **8**, following `K × R`.

**3. How many times is a normal target scraped per interval in that model?**

**Answer:** **2 times**, once by each HA replica of its assigned shard.

**4. Does `hashmod` operate on targets or individual metric samples?**

**Answer:** on **target labels during target relabeling**, prior to HTTP scraping; it never splits an endpoint's sample payload.

**5. How are the hash key and bucket calculated?**

**Answer:** join `source_labels` with `separator`, hash (MD5 in common Prometheus implementations), then compute `hash % modulus`.

**6. When `modulus: 4`, what are the valid shard bucket values?**

**Answer:** **0, 1, 2, 3**.

**7. Is `modulus: 0` valid for `hashmod`?**

**Answer:** **no**, `modulus` must be a positive integer.

**8. Must `source_labels` and `separator` match across all shards?**

**Answer:** **yes**, if each target must belong to exactly one shard. Differing hash keys cause overlaps/gaps.

**9. Why is `__tmp_shard` usually absent from raw local TSDB samples?**

**Answer:** it is an internal temporary relabeling label; labels starting with `__` are stripped from the target labelset afterward.

**10. Is using `__address__` as key stable when Pod IPs change?**

**Answer:** not necessarily. Changing Pod IPs shifts keys/hash buckets; consider stable metadata identity if affinity matters.

**11. Does increasing `modulus` from 4 to 5 move only a few new targets to shard 4?**

**Answer:** no. Modulo remainders change for **many existing keys**, causing resharding.

**12. Does `hashmod` automatically split samples/second evenly across shards?**

**Answer:** no. It splits by hashed target key, ignoring series count, scrape duration, bytes, or CPU.

**13. Why is job-based sharding sometimes easier to operate than `hashmod`?**

**Answer:** clear ownership, isolated policies/rules/scrape intervals, and functional failure domains; though load skews if one job dominates.

**14. What benefits does sharding by region offer besides target balance?**

**Answer:** reduces cross-region traffic, keeps scrapers near exporters, separates failure domains and data ownership; does not keep a large region light on CPU.

**15. If one region holds 80% of series, is one Prometheus for that region enough to scale?**

**Answer:** not necessarily. Measure and consider multiple shards **inside that region**, or cut cardinality/ingest.

**16. Which default hash key does Prometheus Operator use for ServiceMonitor/PodMonitor?**

**Answer:** typically `__address__`, per current Operator docs; check your exact CRD/Operator version.

**17. Which key do Operator Probe resources typically shard on?**

**Answer:** `__param_target__` (the probed target).

**18. In Operator, what does `__tmp_hash` do?**

**Answer:** supplies **the input key Operator uses for shard assignment** when set in target relabeling, rather than acting as the final bucket ID itself.

**19. What does `__tmp_disable_sharding: "true"` do?**

**Answer:** per Operator docs, the target is scraped **by every shard**, requiring care around duplicates/cost and HA replicas.

**20. Is topology-aware sharding available in every Operator version?**

**Answer:** no. Some releases treat it as **Beta/feature-gated**, requiring version, CRD, and zone verification.

**21. Does querying `sum(rate(http_requests_total[5m]))` on shard 0 measure the entire service?**

**Answer:** only if all targets belong to shard 0; normally it reflects only **a subset**.

**22. How is a global query built?**

**Answer:** Thanos/compatible query layer reading all shards, remote write into a central backend, or federating selected recorded series; each needs its own dedup/coverage handling.

**23. When querying Counters globally, should `rate` come before or after `sum`?**

**Answer:** **`rate` before `sum`**, so Counter resets are handled per individual series.

**24. Two shards have error ratios of 1% and 9%; can you average 5% as the global ratio?**

**Answer:** no, if traffic differs. Sum error rates first, then divide by summed request rates.

**25. How is global mean latency computed from a histogram?**

**Answer:** `sum(rate(_sum[W])) / sum(rate(_count[W]))` with matching labels and scope, not an unweighted mean of shard means.

**26. Can global p95 be computed as `avg(p95_shard)`?**

**Answer:** no. Aggregate bucket rates/native histograms across all shards first, then call `histogram_quantile`.

**27. If one shard fails yet global queries still return numbers, is the system still complete?**

**Answer:** no. Check warnings/partial responses and expected shard inventory.

**28. Is using `or vector(0)` to "fix" missing shards right?**

**Answer:** no; it hides **No data** and fabricates false health.

**29. How can failing to dedup HA replicas distort requests/s?**

**Answer:** typically multiplies roughly by replica count when replicas scrape identical targets and all copies get summed. Deduplicate **within each shard, per series**.

**30. Can `max by(service)` deduplicate across all shards and replicas?**

**Answer:** no; `max` drops partial aggregates from other shards, under-reporting global totals.

**31. Why is the `shard` label needed when federating/remote-writing partial recording rules?**

**Answer:** preserves provenance and avoids collisions across partial shard series, while still allowing backend dedup on `replica`.

**32. Does declaring `external_labels.shard` make local PromQL show `shard` on every raw metric?**

**Answer:** no. External labels attach on outbound export; local TSDB retains raw labels.

**33. After scaling from 2 to 3 shards, is old history moved to new shards automatically?**

**Answer:** **no**. Old TSDBs/object stores still hold old blocks; the query layer must query the proper sources.

**34. During handoff, if two shards scrape the same target for a few seconds, what happens?**

**Answer:** overlapping samples can cause double counting if queries do not separate/dedup properly; track cutover timestamps and target owners.

**35. What are the three most important invariants when checking partitioning?**

**Answer:** **union** of shards equals expected inventory; **intersection** between shards is empty normally; **replicas within the same shard** have identical target sets.

**36. If two shards have equal target counts yet head series differ fivefold, is sharding balanced?**

**Answer:** no. Measure samples/s, scrape latency, CPU/memory/disk, and series/cardinality drivers, not target counts alone.

**37. Can a local alert on the SG shard represent global error ratio?**

**Answer:** no, if the service has traffic across multiple shards/regions; use a global ruler/query or explicitly scope it `scope=region`.

**38. When a shard goes completely down, what should detect it?**

**Answer:** an independent monitoring system/query layer checking expected sources or an external monitor outside that shard's failure domain, never expecting a dead shard to alert on itself.

**39. Why does scaling down shard counts risk losing dashboard history?**

**Answer:** scaled-down shards may become unqueryable while historical blocks were never copied to remaining shards.

**40. When starting to shard, what must be done before editing YAML?**

**Answer:** measure baselines and inventory, establish target ownership/HA/query contracts, estimate budgets, verify backup/historical paths, and prepare canaries/rollback.

## 50. Sharding, HA, and Query Acceptance Checklist

| Category | Question / Evidence Required |
|---|---|
| **Scope** | Clearly specified local, regional, or global query scope for every dashboard/alert? |
| **Inventory** | Authoritative expected list of all targets/jobs/regions and owners? |
| **Sharding method** | Job, region, or `hashmod` justified by capacity/network/failure domains? |
| **Shard count** | K chosen from samples/s, head series, scrape duration, CPU/disk, not target count alone? |
| **Hash key** | `source_labels`, `separator`, and `modulus` match across shards; key is stable? |
| **Coverage** | Union of active targets equals expected list; intersection across shards is empty barring exceptions? |
| **Replicas** | All replicas of a shard have identical target sets? |
| **HA fault domain** | Replicas have appropriately independent infrastructure, volumes, and failure domains? |
| **Operator** | CRD/version supports `shards`, `replicas`, topology/retention if used? |
| **Operator overrides** | `__tmp_hash` supplies key; `__tmp_disable_sharding` used strictly for exceptions? |
| **Identity** | Cluster/region/shard/replica labels consistent at global query/backend? |
| **Dedup** | Deduplicates only HA replicas **within the same shard**, never dropping other shards? |
| **Missing shard** | Queries warn on partial/incomplete results; SLOs never convert missing to 0? |
| **Counters** | `rate` runs per raw series before `sum`; cutover/resets accounted for? |
| **Error ratio** | Summed numerator rates divided by summed denominator rates with matching labels/windows? |
| **Average** | Summed `_sum` divided by summed `_count`, never unweighted avg of averages? |
| **P95** | Summed histogram buckets/native histograms across all shards before calling quantile? |
| **Recording** | Local partial values carry shard provenance and roll up properly globally? |
| **Alerting** | Local/global rules and Alertmanager dedup clearly separated? |
| **Historical data** | Old shard TSDBs/object storage remain queryable after resizing/scale-down? |
| **Cutover** | UTC timestamp, overlap/gap plan, and historical discontinuity checks documented? |
| **Network** | Cross-zone/region scrape traffic within budget and security rules? |
| **Cardinality** | Histogram buckets/churn/dynamic labels and head measured per shard? |
| **Remote Write** | Proper HA semantics/queues/lag if using a centralized backend? |
| **Readback** | `/api/v1/targets`, configs, self-metrics, and global queries backed by evidence? |
| **Canary** | Tested single-replica loss, full-shard loss, resize, and rollback in sandbox? |
| **Rollback** | Old config, read paths to old/new blocks, owners, and triggers clearly defined? |
| **Handover** | SLO/dashboard/capacity teams sign off on topology and data limitations? |

If evidence is missing for any critical item, record **not accepted**, rather than treating Running pods as proof of accurate global data.

## 51. Official References and Further Reading

Always consult documentation matching your exact running versions of Prometheus, Prometheus Operator, and query backends, particularly for Operator Beta/feature-gated features:

- [Prometheus — Configuration and relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `relabel_configs`, `hashmod`, `modulus`, `source_labels`, internal labels, `external_labels`, scrape intervals/timeouts.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job/instance`, `up`, scrape metrics, and target identification.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label matchers, range/instant selectors, lookback, and staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `histogram_avg`, and native histograms.
- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `avg`, `count`, label grouping.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): local partial aggregates, evaluation intervals, and recording names.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expression scope, `for`, and missing-data risks.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service federation, scraping selected current series.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): queues/WAL, remote backends, and ingestion costs.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB/WAL/blocks/retention and historical data.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets`, `/api/v1/status/config`, and query APIs for readback.
- [Prometheus Operator — Sharding](https://prometheus-operator.dev/docs/platform/sharding/): `spec.shards × spec.replicas`, hash defaults, `__tmp_hash`, `__tmp_disable_sharding`, Beta topology-aware sharding, and retained shards policy.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): checking exact CRD fields/versions, `shardingStrategy`, `shards`, `replicas`, ServiceMonitor/PodMonitor relabelings.
- [Thanos — Querier](https://thanos.io/tip/components/query.md/): global queries, StoreAPI, replica dedup, and partial-response modes; check docs matching Thanos release.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): connecting local Prometheus TSDB to global query/storage, external labels.
- [PromLabs — Hashing and sharding on label values](https://training.promlabs.com/training/relabeling/writing-relabeling-rules/hashing-and-sharding-on-label-values/): `hashmod`/`keep` examples and MD5/modulus bucket calculation.
- [Grafana Labs — Relabeling and hashmod](https://grafana.com/blog/how-relabeling-in-prometheus-works/): illustrating temporary labels, hashing, and target-level filtering.

No commands modifying Prometheus CRDs, relabeling, remote storage, or production were executed while authoring this lesson. Hostnames `SHARD0_HOST`, `demo-a:9100`, error rates, and series counts are purely illustrative fixtures.

## 52. Conclusion

**Sharding targets by job** provides clear ownership and functional isolation; **sharding by region** respects network/failure domains; **`hashmod`** splits large target sets via a hash key and modulus combined with per-shard `keep` rules. All three can be combined, yet each trades off load skew, label identity, operational complexity, and stability when target addresses change. Target hashing never automatically splits an oversized exporter or fixes dynamic label cardinality.

The core takeaway: **sharding and HA are two orthogonal dimensions**. Sharding assigns a target to one subset; HA replication scrapes the same targets across multiple replicas of that subset. With Prometheus Operator, pod count scales as `shards × replicas`, custom keys use `__tmp_hash`, and special targets can be scraped by all shards via `__tmp_disable_sharding` when justified. HA replicas require series-level deduplication **without ever deduplicating away other shards**.

A single local Prometheus sees data **only from its owned shard**. Global SLOs require a query layer/backend reading all shards, deduplicating HA replicas, and alerting on partial data; math must stay accurate: `rate` before `sum`, error ratios from **summed numerators/summed denominators**, means from sum/count, and p95 from **aggregated histogram buckets/native histograms**. Placing global alerts on a single shard yields out-of-scope results.

Finally, changing shard counts alters **topology and historical query paths**, not just CPU. Changing modulus reshuffles targets, creates overlaps/gaps, and splits continuity; historical blocks on old shards **do not move automatically**. Keep query paths to history intact, measure actual samples/series/CPU, validate union/intersection coverage, canary failover/reshards, and prepare rollback before rollout. A successful topology is not just healthy pods: it **preserves full telemetry, prevents double counting, queries accurately, and recovers when a component fails**.
