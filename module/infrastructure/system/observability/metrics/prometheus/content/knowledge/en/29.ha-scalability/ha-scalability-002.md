# Two Prometheus Machines Independently Scraping the Same Target Set

## 1. The Problem: When One Prometheus Stops, Who Keeps Scraping?

A payment system has two services, `checkout` and `payment`, running across multiple instances. Currently, a single Prometheus collects request rates, HTTP errors, latency, CPU, and JVM metrics. When the Prometheus machine is upgraded or its disk fails, the applications continue running, yet **no process remains to collect samples**. After Prometheus restarts, it cannot retroactively reconstruct all missed scrape intervals.

A basic HA solution is to run **two independent Prometheus servers**:

- **Prometheus A** and **Prometheus B** share the same scrape policy and the same set of monitored targets.
- Both **perform independent HTTP scrapes** and write samples to their **own TSDB/WAL**.
- Each machine keeps collecting, evaluating rules, and sending alerts if the other fails.
- Data from the two replicas must be handled properly at the query/remote storage layer to avoid double counting.
- Identical alerts must be deduplicated when sent to Alertmanager to prevent duplicate notifications.

This topic belongs to the **HA and Scalability** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. The lesson connects scraping, service discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality control to an architecture for **HA through replicated scraping**.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain why two Prometheus instances scraping together are **not leader/follower** and do not split target load.
2. Configure a pair of servers with equivalent scrape/rule policies but distinct replica-identifying external labels.
3. Provision two independent data directories/volumes and failure domains, strictly never sharing a writable TSDB path.
4. Distinguish labels in local TSDB from `external_labels` when sending alerts, remote writing, or federating.
5. Understand why separate deduplication is needed at the query layer, remote receiver, and Alertmanager.
6. Verify fault tolerance when machine A fails without interrupting scraping on B.
7. Estimate increased costs: request load on exporters, CPU/RAM, TSDB disk, and remote write.
8. Monitor **scrape coverage**, **config drift**, **alerting**, and **replica liveness**.
9. Distinguish replicated scraping from horizontal sharding and recognize limitations of a two-machine architecture.
10. Execute canary/rolling upgrades, failover testing, and safe incident runbooks.

## 2. The Two Independent Collectors Model

~~~mermaid
flowchart TB
    E1["checkout-a:8080 /metrics"]
    E2["checkout-b:8080 /metrics"]
    E3["payment-a:8080 /metrics"]
    A["Prometheus A<br/>Scrape + Rules<br/>TSDB/WAL A"]
    B["Prometheus B<br/>Scrape + Rules<br/>TSDB/WAL B"]
    E1 -->|"Direct scrape"| A
    E1 -->|"Direct scrape"| B
    E2 -->|"Direct scrape"| A
    E2 -->|"Direct scrape"| B
    E3 -->|"Direct scrape"| A
    E3 -->|"Direct scrape"| B
    A --> AM["Alertmanager HA<br/>Dedup notifications"]
    B --> AM
    A --> Q["HA query/remote layer<br/>Thanos Query or Mimir"]
    B --> Q
    Q --> G["Grafana / API consumers"]
~~~

Arrows from every target to **both A and B** are the defining characteristic. Both Prometheus instances have **the same target coverage**, not:

~~~text
Wrong for independent HA:
  checkout-a -> Prometheus A only
  checkout-b -> Prometheus B only
~~~

That would be splitting the target set—i.e., **sharding**—and when A is lost, the targets scraped only by A also lose data. Both techniques can be combined into multiple shards with two replicas per shard, but they must not be equated.

### 2.1. No Built-In Leader Election Between Two Servers

Prometheus servers A and B have no built-in consensus/leader-election mechanism where one actively scrapes while the other stands by. Each machine:

1. Runs its own service discovery.
2. Builds its target list after `relabel_configs`.
3. Sends scrape requests on its own `scrape_interval`.
4. Parses, metric-relabels, and appends to its local TSDB.
5. Evaluates recording/alerting rules on its own evaluation schedule.
6. Sends alerts/remote write if configured.

A does not ask B before scraping. Target ownership is not handed off by a failover command; because B **is always scraping**, it already holds parallel data before A fails.

### 2.2. Why Must Both Scrape Simultaneously?

If A operates normally while B merely waits, when A fails B only then begins scraping. During detection/cutover, many samples can be missed, and B's time series/rule states lack sufficient prior history.

With replicated scraping, B already has prior samples, so B's query engine can still compute `rate(metric[5m])` and many alerting rules immediately when A leaves the system. This reduces **single points of failure** at the collection tier.

### 2.3. HA Does Not Rescue Every Cause of Lost Metrics

| Fault | How Two Prometheus Help | Limitations |
| --- | --- | --- |
| A crashes/restarts | B continues scraping/rules/alerts | Requires query/alerting routed to B |
| Disk A fails | B retains an independent TSDB | Does not automatically recover A's disk/TSDB |
| Node A loses network | B still scrapes if it has connectivity | If A and B share a faulty network, both are affected |
| Target `checkout-a` down | Both A/B see `up=0` | Does not make the application healthy |
| Misconfigured SD on both | Both drop the same target erroneously | HA does not fix shared configuration errors |
| Exporter returns bad metrics | Both record bad data | Replication does not guarantee correctness |
| Remote receiver down | Both A/B may queue backlog | Remote receiver and WAL recovery have their own limits |
| Single Alertmanager fails | Both Prometheus still evaluate, yet notify path breaks | Requires HA Alertmanager and proper send config |
| Entire zone/region fails | Both A and B may be lost | Must separate failure domains per SLO requirements |

**HA reduces the risk of losing a single collector; it does not replace application availability, metric sources, or query/alerting backends.**

## 3. Organizing Two Processes, Two Disks, and Two Failure Domains

### 3.1. Each Prometheus Must Own Its Own TSDB

Example on two separate VMs:

~~~text
VM prom-a:
  Prometheus binary
  --storage.tsdb.path=/var/lib/prometheus
  Dedicated local disk/PV A

VM prom-b:
  Prometheus binary
  --storage.tsdb.path=/var/lib/prometheus
  Dedicated local disk/PV B
~~~

Using the exact same **path inside the VM** is completely valid because the two machines have separate filesystems. What matters is never letting two processes write to **one shared physical directory**.

If running on the same machine for testing:

~~~bash
# Illustrates only two processes with independent paths in a lab.
prometheus --config.file=/lab/prom-a.yml \
  --web.listen-address=:9090 \
  --storage.tsdb.path=/lab/prom-a-data

prometheus --config.file=/lab/prom-b.yml \
  --web.listen-address=:9091 \
  --storage.tsdb.path=/lab/prom-b-data
~~~

Running on the same host proves only configuration logic; **there is no HA if that host fails**.

### 3.2. Why Can't Two Processes Write to the Same TSDB Path?

Local Prometheus TSDB uses a WAL, Head, chunks/index/block compaction, and a single-writer lock mechanism. It is not a multi-writer distributed database.

Two processes writing to shared storage can cause:

- Contended writes to WAL/checkpoints.
- Inconsistent chunks/index or block metadata.
- Lock conflicts, startup failures, or corruption.
- Hard-to-recover data loss.

Even if NFS/shared PVs support RWX, multi-node mounting **does not make TSDB multi-writer**. Prometheus does not support NFS/EFS for local TSDB due to consistency/corruption risks.

### 3.3. Choosing Failure Domains

Minimum production goals:

- A and B reside on **two different nodes/VMs**.
- If the SLO requires it, place them in **two availability zones** with routes to targets.
- Each machine has **its own storage, CPU, and memory budget**.
- Avoid making both replicas depend on a single manager process, single disk, or single network gateway where possible.
- Provide credentials, certificates, and network reachability for **both** to reach all targets.
- When deploying on Kubernetes, consider pod anti-affinity/topology spread and **PVC per replica**.

Two Pods on the same node using ephemeral volumes do not provide reliable HA when the node dies.

### 3.4. Long-Term Storage and HA Query Options

Typically, two independent local TSDBs pair with one of these options:

1. **Querying A/B directly via a load balancer:** simple, but each request reads only one side and does not merge gaps.
2. **Thanos Query + sidecars/store APIs:** merges multiple Prometheus instances and deduplicates by replica labels.
3. **Remote write to a backend such as Grafana Mimir:** the backend provides a matching HA tracker/dedup mechanism.
4. **Another query/ingestion mechanism with explicit HA support:** verify semantics rather than assuming dedup exists.

Do not confuse "two Prometheus instances sending to the same remote" with "the remote automatically knows they are replicas and deduplicates them." Metadata and dedup features must be configured on the backend.

## 4. Configuring a Prometheus Pair with Identical Target Coverage

Using two separate files in the example makes clear what **must match** and what **must differ**. These are simulated configurations; paths, credentials, rules, and endpoints must be replaced with real, verified values.

### 4.1. Prometheus A: `prom-a.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-a
    replica: prom-a

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          team: payments

  - job_name: payment
    metrics_path: /metrics
    static_configs:
      - targets:
          - payment-a:9000

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
~~~

### 4.2. Prometheus B: `prom-b.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-a
    replica: prom-b

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          team: payments

  - job_name: payment
    metrics_path: /metrics
    static_configs:
      - targets:
          - payment-a:9000

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
~~~

### 4.3. Conditions for Both Files to Yield Equivalent Collection

| Component | A and B | Reason |
| --- | --- | --- |
| `job_name` | Identical | Same job identifier |
| Scrape targets | Same desired set | Overlapping coverage for redundancy |
| `metrics_path`, scheme, params | Identical | Do not collect different endpoints |
| Service discovery config/filter | Identical | Select the same target candidates |
| `relabel_configs` | Identical | Same target label identity |
| `metric_relabel_configs` | Identical | Do not produce two different metric family sets |
| `scrape_interval/timeout` | Usually identical | Easier data comparison and dedup |
| `evaluation_interval` and rule files | Identical for replicated rules | Evaluate the same alert conditions |
| `external_labels.cluster` | **Identical** within HA group | Identifies them as the same replica group |
| `external_labels.replica` | **Different** | Backend/sidecar distinguishes the replicas |
| Local TSDB path/PV | **Different physical storage** | Avoid write contention and shared failure |
| Local endpoint/listener | Distinct per process | Can be monitored and connected to independently |

**Note:** The rule file path in the example must have actual files present. If `/etc/prometheus/rules/*.yml` does not exist or rules are invalid, `promtool` checks may fail depending on version. The example omits remote credentials and is not yet a complete production manifest.

### 4.4. Checking Configuration Before Running

~~~bash
promtool check config /etc/prometheus/prom-a.yml
promtool check config /etc/prometheus/prom-b.yml
~~~

This tool checks syntax and specified rules; it does not prove A and B produce **identical dynamic discovery results**, network reachability, or receiver dedup.

In production, both configs are usually generated from **a single controlled template/Helm values**, differing only in replica identity and mandatory infrastructure parameters.

## 5. Service Discovery and Series Labels Must Be Consistent

### 5.1. Identical Config Does Not Guarantee Identical Targets at Every Instant

With static targets, equivalence is obvious. With Kubernetes, Consul, `file_sd`, or cloud discovery:

- Each replica maintains its own discovery connection/cache.
- One replica may temporarily lose access to the API server/registry.
- Differing RBAC/credentials yield different target lists.
- Different relabeling or service discovery selectors cause config drift.
- A Pod may appear slightly earlier on A than on B for a few cycles.

The goal is **not exact millisecond timestamp alignment**, but the same **expected target set** and same label semantics once discovery stabilizes.

### 5.2. Target Identity Includes Post-Relabel Labels

Example:

~~~text
up{job="checkout",instance="checkout-a:8080",team="payments"}
up{job="checkout",instance="checkout-b:8080",team="payments"}
~~~

Both A and B should produce matching label sets in **local TSDB**. If A rewrites `instance` to a pod IP while B keeps the service DNS name, backend dedup may treat them as **two different series**, even though both scrape the same exporter.

With service discovery, inspect the `Targets` and `Service Discovery` UIs **on both A and B**, and compare labels after target relabeling.

### 5.3. Do Not Try to Force Millisecond-Synchronized Scraping

Two replicas may start at different times and experience different scheduling jitter, latency, and target distribution. Therefore:

~~~text
A: 10:00:00 sample=1200
B: 10:00:07 sample=1205
A: 10:00:15 sample=1215
B: 10:00:22 sample=1222
~~~

These represent **phenomenologically equivalent** data, not necessarily identical timestamps or sample values. Backend HA dedup must use a proper mechanism rather than naively dropping samples "within 1 second of each other" without understanding rates/counter resets.

### 5.4. Target Scrapes on Both Sides Must Not Hit an Ambiguous Load-Balanced Endpoint

If both Prometheus instances scrape `metrics-lb:9000`, yet the load balancer picks **a different exporter** each time, the same `instance="metrics-lb:9000"` label can represent different physical sources over time. That is a target-identity design flaw regardless of HA.

Prefer scraping stable endpoints of each exporter/instance; when using a proxy/blackbox exporter, configure the `instance` label to reflect the actual measured target.

## 6. External Labels Identifying the HA Replica

### 6.1. Role of `global.external_labels`

Configuration:

~~~yaml
global:
  external_labels:
    cluster: production-a
    replica: prom-a
~~~

attaches identification when time series/alerts are **communicated to external systems** such as remote write, federation, or Alertmanager (except where a label already exists/collides per configuration semantics).

**Important:** `external_labels` **are not added by default to every sample in local TSDB**. For instance, on A:

~~~promql
up{job="checkout"}
~~~

may still return:

~~~text
up{job="checkout",instance="checkout-a:8080",team="payments"} 1
~~~

rather than **automatically** returning a sample carrying `replica="prom-a"` in a local query. If checking `up{replica="prom-a"}` directly on Prometheus A yields empty, do not conclude external labels were ignored at the remote layer.

### 6.2. Label Pairs Must Match the Receiver

Model:

~~~text
A external: {cluster="production-a", replica="prom-a"}
B external: {cluster="production-a", replica="prom-b"}
~~~

The two remote time series are distinguished by `replica` while `cluster` preserves group semantics. Thanos Querier can use `replica` as the dedup key if configured with `--query.replica-label=replica`.

**Grafana Mimir HA tracker** defaults to `cluster` and `__replica__` (different from `replica` in the example). If choosing Mimir, you must either **rename the external label to `__replica__`** or **change the HA label name setting in Mimir** to match; otherwise, the backend may fail to deduplicate properly.

### 6.3. Avoiding Unintended Label Collisions

If a metric source already emits an application `replica` label, an external label of the same name may not apply as expected when communicating externally. Choose a dedicated, controlled HA replica label name, or drop/rename the colliding label after understanding query and remote dedup requirements.

Do not use `labeldrop replica` in `metric_relabel_configs` to "solve" HA: external labels happen at a different stage, and deleting a metric's label can destroy identity. Distinguish label dropping for **alerts** from labels that must be retained for **remote write**.

## 7. Alerting HA: Two Machines Evaluating Rules Without Paging Twice

If both Prometheus instances load the same rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutInstanceDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Unable to scrape checkout target {{ $labels.instance }}"
~~~

then A and B **independently evaluate** that expression against their own TSDB. When a real target goes down, both can fire simultaneously. That is desirable for **rule evaluation availability**, yet if misconfigured, on-call may receive two nearly identical notifications.

### 7.1. Why Does the External Replica Label Make Two Alerts Differ?

Pre-send label model:

~~~text
Prometheus A alert:
  alertname=CheckoutInstanceDown
  instance=checkout-a:8080
  cluster=production-a
  replica=prom-a
  severity=page

Prometheus B alert:
  alertname=CheckoutInstanceDown
  instance=checkout-a:8080
  cluster=production-a
  replica=prom-b
  severity=page
~~~

Alertmanager sees **different label sets** because `replica` differs, and thus may treat them as two distinct alert instances despite representing the same physical target. You must normalize labels across both copies **when sending alerts to Alertmanager**.

### 7.2. `alert_relabel_configs` Strips Replica from Outgoing Alerts

Both configurations in section 4 included:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
~~~

Per Prometheus documentation, **alert relabeling runs after adding external labels** and **before sending to Alertmanager**. Pair A/B now send alerts with identical labels aside from any other differences:

~~~text
alertname=CheckoutInstanceDown
instance=checkout-a:8080
cluster=production-a
severity=page
team=payments
~~~

**Remove only the label identifying the Prometheus replica from alerts at this stage.** Keep meaningful labels such as `cluster`, `namespace`, `service`, `instance`, and `severity` so distinct incidents are not accidentally merged. If the backend uses HA label `__replica__`, the alert relabel regex must also be adjusted accordingly.

Do not remove `replica` from remote-write series merely to reduce duplicate notifications: that is a separate pipeline and can break metrics deduplication.

### 7.3. Do Not Hardcode Replica Labels into Rule Output Unnecessarily

If a rule has:

~~~yaml
labels:
  replica: prom-a
~~~

hardcoded per replica, the two alerts will differ right at rule evaluation or create unintended conflicts; even with `alert_relabel_configs`, additional label handling and inconsistency risks arise. Rule labels should represent **the incident to be handled** (cluster, service, instance, severity), not **which collector detected it**.

If the two replicas run different expressions/rules, dropping the replica label does **not** make them truly equivalent alerts. Config/rule drift must be kept under control.

### 7.4. Alertmanager Also Needs HA, Which Is a Separate Layer

A single Alertmanager remains a single point of failure for notification delivery. With multiple Alertmanager peers:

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

Each Prometheus **should send to the list of all Alertmanager instances**, not point a load balancer at a random member. Alertmanager HA uses **gossip** to share silences and notification state, and each instance can receive alerts independently.

Key distinctions:

| Mechanism | Purpose | What It Does Not Solve |
| --- | --- | --- |
| Two Prometheus scraping independently | Continue collection/rule evaluation if one server is lost | Does not automatically provide Alertmanager HA |
| Alert relabel drop replica | Produce equivalent alert identities | Does not fix rule drift or differing target labels |
| Alertmanager gossip cluster | HA notifications and dedup/group state | Does not automatically backfill missed metrics |
| Thanos/Mimir data dedup | Deduplicate metric time series | Does not replace Alertmanager notification dedup |

During a **network partition** of the Alertmanager cluster, **duplicate notifications** can still occur; HA notifications are not a strictly exactly-once protocol.

### 7.5. Rule Verification Commands

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
promtool check config /etc/prometheus/prom-a.yml
promtool check config /etc/prometheus/prom-b.yml
~~~

These commands check the specified files in lab/production as authorized. They do not confirm Alertmanager is gossiping with peers or deduplicating notifications properly; you must test firing an alert in staging and verify actual notifications.

## 8. Deduplicating Metrics at the Query Layer: A Load Balancer Is Not Thanos Query

### 8.1. Why a Load Balancer in Front of Prometheus Is Not Enough

Suppose Grafana uses a single URL:

~~~text
https://prometheus-query.example.com
       |
       +---- Prometheus A
       |
       +---- Prometheus B
~~~

A load balancer can route each HTTP request to a healthy server. When A dies, the next request goes to B. This provides **HA for an HTTP endpoint**, yet:

- It **does not merge** samples from the two TSDBs.
- A 24-hour query routed to A sees only A's history; routed to B, only B's history.
- If A has a gap while B does not, the load balancer cannot fetch B's data to patch the same query.
- Grafana panels may jump between slightly different results due to differing scrape/rule evaluation schedules.

Using a load balancer is a simple choice when accepting that each query reads an arbitrary replica; it is **not a dedup/merge engine**.

### 8.2. If Both Replicas Appear in Results, Double Counting Can Occur

For example, the backend returns both series:

~~~text
http_requests_total{job="checkout",instance="a",replica="prom-a"} 1000
http_requests_total{job="checkout",instance="a",replica="prom-b"} 1005
~~~

If you execute:

~~~promql
sum by(job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**while the read layer has not deduplicated**, `sum` can add contributions from **both replicas**, nearly doubling the actual request rate. Some HA backends keep only the leader replica at ingest, while some query frontends merge replicas per configuration; **you cannot determine this solely from the presence or absence of the `replica` label in a single panel**.

Do not try to patch it with:

~~~promql
sum without(replica) (http_requests_total)
~~~

because `sum without(replica)` is **aggregation**, not HA dedup. It adds both copies instead of semantically selecting/merging data.

### 8.3. Thanos Query: Read-Time Dedup

A common architecture:

~~~mermaid
flowchart LR
    A["Prometheus A + Sidecar"] -->|"StoreAPI"| T["Thanos Querier<br/>replica label dedup"]
    B["Prometheus B + Sidecar"] -->|"StoreAPI"| T
    T --> G["Grafana"]
    T --> API["PromQL API clients"]
~~~

With two replicas carrying external label `replica`, Thanos Query can be configured with:

~~~bash
thanos query \
  --http-address=0.0.0.0:9090 \
  --query.replica-label=replica \
  --endpoint=thanos-sidecar-a:10901 \
  --endpoint=thanos-sidecar-b:10901
~~~

This **illustrates the main query-related flags**, not a complete production Thanos deployment. Sidecars need proper Prometheus/StoreAPI configuration, authentication, discovery, and storage flags according to the chosen architecture. Two local endpoints alone as shown do not include object storage, store gateways, or query HA.

When dedup is enabled and the replica label is configured properly, Thanos can present **one logical series** for two replicas sharing the same cluster/identity, while leveraging the surviving copy's samples to improve continuity.

### 8.4. Dedup Does Not Mean Both Scrapes Are Identical

Data from two replicas normally have offset timestamps. Thanos supports multiple dedup algorithms, such as `penalty` and `chain` in current documentation, with different trade-offs around gaps. There is no promise that merging reconstructs exact sample values as if only a single Prometheus existed.

Dedup requires:

- Same metric name and target labels after stripping replica labels.
- The replica label **actually declared** on Query.
- Reachability to valid StoreAPI endpoints.
- Timeouts/partial-response bounds aligned with policy.
- Inspecting panels/SLIs, especially counter resets and short-window rates.

### 8.5. Why Can Queries Still Have Gaps When Only One Replica Fails?

If querying both A and B, yet:

- Thanos Querier cannot reach B;
- Partial responses are blocked by policy;
- A failed before B had enough samples for the range selector;
- The two replicas lack identical label sets;
- Both lost network connectivity to the exporter;

then an HA query can still return a gap or error. This is an architectural limitation, not a PromQL bug.

### 8.6. Practical Dedup Verification Exercise

In a lab/backend supporting dedup options:

1. Query `up{job="checkout"}` **with dedup disabled** and observe whether two replicas appear.
2. **Enable dedup** and observe one remaining logical series per expected target.
3. Stop Prometheus A in a controlled manner.
4. Verify B still has samples and queries still return results, while evaluating actual gaps/lag.
5. Restore A and ensure no duplicate series or unexpected label losses occur.
6. Cross-check raw per-replica data when debugging an incident; do not completely hide both copies in SRE tooling.

## 9. Remote Storage HA: Mimir Does Not Deduplicate Like Thanos Query

### 9.1. Both A and B Can Remote-Write Together

Example added to the config of **both** machines:

~~~yaml
remote_write:
  - url: https://mimir.example.com/api/v1/push
    remote_timeout: 30s
~~~

This is a placeholder lacking proper tenant/auth/TLS settings. Each Prometheus has its own WAL and queue manager, so when the remote backend goes down, both A and B accumulate backlogs independently.

Do not assume two identical outbound streams mean "the receiver will automatically pick one" unless the corresponding HA tracker mechanism is enabled.

### 9.2. Mimir HA Tracker: One Replica Is Elected for Ingestion

Grafana Mimir includes a **distributor HA tracker** that identifies replica pairs via **cluster label** and **replica label**, then elects one leader replica per HA group. Samples from the non-elected replica are typically discarded at the receiver layer to avoid duplicate storage.

When the leader replica stops sending, the tracker can fail over to the remaining replica after a timeout. Per current Mimir documentation, **the default failover timeout is roughly 30 seconds**; with a 15-second scrape interval, roughly one scrape may still be lost around the switch. This is neither instantaneous failover nor absolute RPO=0.

Implications:

- A and B **still scrape simultaneously**.
- A and B **still send remote-write traffic simultaneously** to the receiver.
- Mimir HA tracker **may ingest only one stream** on the backend.
- The replica label is typically stripped once the backend accepts HA samples to represent a single logical series.
- When the leader switches, timestamps/rates may show a small gap that must be accounted for in range selectors.

### 9.3. Mimir's Default Labels Differ from the Thanos Example

Grafana Mimir documentation defaults to:

~~~yaml
global:
  external_labels:
    cluster: production-a
    __replica__: prom-a
~~~

and on machine B:

~~~yaml
global:
  external_labels:
    cluster: production-a
    __replica__: prom-b
~~~

If choosing the label name `replica` as in the initial example, you must change the **HA replica label name** in Mimir rather than expecting the backend to guess.

Conditions for Mimir dedup to work:

- HA tracker is enabled on distributors and for the target tenant.
- Cluster/replica labels are sent in remote-write requests.
- Both machines share **the same cluster ID** and have **different replica IDs**.
- Cluster/replica label names match backend configuration.
- Data within batches complies with the HA label consistency required by the receiver.
- `write_relabel_configs` does not accidentally drop HA labels.
- Endpoints/tenants and external labels are not overwritten by proxies or other receivers.

Mimir exposes metrics prefixed with `cortex_ha_tracker_` and an HA tracker status page depending on deployment; consult backend documentation to verify leader election, failover, and rejected/accepted samples.

### 9.4. Mimir HA Dedup Does Not Change Local TSDB Cost

Even when Mimir ingests only the leader:

~~~text
Prometheus A -> Local TSDB A -> remote write A -+
                                              +-> Mimir HA tracker -> one stream
Prometheus B -> Local TSDB B -> remote write B -+
~~~

Both machines still must scrape, maintain Head/WAL, and maintain their own local TSDBs. Mimir HA tracker **does not halve local CPU/disk**; it reduces duplicate data stored in the remote backend according to the dedup policy.

### 9.5. What If the Backend Lacks HA Dedup?

You may observe:

- Duplicate series present with different replica labels.
- Aggregate SLI queries double-counted.
- Remote ingest/storage and query costs scaling roughly with replica count.
- If the replica label is improperly stripped via write relabeling, samples with the same label set and skewed or overlapping timestamps can trigger duplicate/out-of-order errors at the receiver.

Therefore, never delete the replica label to "turn two series into one." You need **a dedup mechanism with clear semantics**, or intentional scoping of remote write usage.

## 10. Quantifying the Cost of Two Prometheus Instances

### 10.1. Scrape Traffic Increases

Suppose each target returns 10,000 samples every 15 seconds, across 30 targets:

~~~text
One Prometheus:
  30 targets × 10,000 samples / 15s
  = 20,000 samples/second (estimated ingest)

Two Prometheus instances:
  A ≈ 20,000 samples/s
  B ≈ 20,000 samples/s
  Total ≈ 40,000 samples/s collected across both
~~~

This result **does not mean 40,000 unique logical series/samples must be stored in a deduplicating backend**. It describes total collection work prior to dedup.

Each exporter receives **two scrape requests per ~15-second cycle** instead of one, modulo timing/error variations. Scraping can also consume application CPU to gather and serialize metrics.

### 10.2. Local TSDB/WAL Usually Roughly Doubles Total Resources

With two independent machines:

- Each machine needs CPU for scraping, relabeling, rule evaluation, and TSDB compaction.
- Each machine needs memory for Head series, chunks, index/caches, and queries if served.
- Each machine has its own WAL and historical blocks.
- If remote write is enabled, there are two remote queues, retries, and network egress streams.

Total disk/CPU **is typically roughly doubled** compared to a single similarly configured server, though not an exact 2x factor due to scrape phasing, data compression, noise, and rule evaluation differences.

Size **each** machine for the full target workload; never halve CPU/RAM assuming "the HA pair will handle 50% each."

### 10.3. Volume Sizing Example

Suppose one Prometheus needs an average of 12 GiB of local TSDB per day with 15-day retention.

~~~text
Base data per replica: 12 × 15 = 180 GiB
Two replicas: roughly 2 × 180 = 360 GiB total raw data
~~~

This excludes WAL/checkpoints, compaction headroom, filesystem overhead, growth, and cardinality fluctuations. **Never** allocate 90 GiB per machine just because there are two copies—each machine retains its own full history.

Retention size must include headroom; Prometheus docs note that local TSDB requires reserve space for WAL and compaction. Measure against actual staging/production telemetry and adjust accordingly.

### 10.4. Exporter CPU Must Also Be Accounted For

Two Prometheus instances requesting `/metrics` from a heavy exporter can cause:

- Higher exporter CPU usage.
- Longer render times on the metrics endpoint.
- GC/heap pressure in Java services.
- Increased scrape timeouts.
- Both A and B reporting `up=0` simultaneously if the exporter cannot handle the load.

Therefore, inspect `scrape_duration_seconds` and application metrics before and after deploying HA; if an exporter is too heavy, optimize instrumentation/collectors or revisit scrape intervals per SLO rather than dropping samples **after scraping** to rescue exporter CPU.

### 10.5. HA Does Not Solve High Cardinality

If an application creates `user_id`, `order_id`, or `trace_id` as labels, both Prometheus instances will **both ingest millions of series**. Cardinality even multiplies total memory and remote-write pressure across the pair.

Reducing cardinality at the source, normalizing route templates, and proper label design remain prerequisites for operable HA.

## 11. Monitoring the Health of Two Prometheus Instances and Scrape Coverage

An HA setup is considered healthy only when you can observe:

1. **Is A alive and properly configured?**
2. **Is B alive and properly configured?**
3. **Do both share the same expected target coverage?**
4. **Is the query/remote backend deduplicating properly?**
5. **Are alerts still delivered without unintended notification duplication?**
6. **When one machine stops running, does the surviving one have enough resources to operate independently?**

### 11.1. Placing an External Monitor Outside the A/B Pair

A straightforward approach is a third Prometheus/monitor (potentially part of platform monitoring) scraping both A and B:

~~~yaml
scrape_configs:
  - job_name: prometheus-ha-replicas
    scrape_interval: 15s
    static_configs:
      - targets:
          - prom-a:9090
          - prom-b:9090
        labels:
          ha_group: production-a
~~~

This config belongs to **an independent monitoring system**, not an exercise turning A/B into three replicas. That way, when A dies, the monitor still sees:

~~~promql
up{job="prometheus-ha-replicas",instance="prom-a:9090"} == 0
~~~

If you only monitor A from A and B from B, a dead process cannot report its own failure through its own pipeline. External monitoring detects failures at the scraper layer.

### 11.2. Checking Config Reloads and Rule Evaluation

From each Prometheus instance's metrics:

~~~promql
prometheus_config_last_reload_successful
~~~

If this metric exists and equals `0`, the most recent reload failed. **Do not** equate a successful reload with accurate target discovery or identical rule expressions on both machines.

Monitor evaluation failures:

~~~promql
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Filter by actual `instance/job/replica` and verify metric names on the running version. If rule evaluation fails on A while B is healthy, HA may partially mask the issue, but A must still be fixed so no hidden weakness remains.

### 11.3. Measuring Active Series and Scrape Pressure per Replica

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
process_resident_memory_bytes
~~~

~~~promql
rate(process_cpu_seconds_total[5m])
~~~

~~~promql
sum by(job) (scrape_samples_scraped)
~~~

~~~promql
max by(job) (scrape_duration_seconds)
~~~

Run these PromQL expressions against **each server individually** or a datasource that does not hide replicas via dedup, since you want to compare A with B. If one replica has significantly fewer Head series, check for discovery drift, relabeling differences, scrape failures, or metric family discrepancies.

**Note:** `prometheus_tsdb_head_series` is the series count for the entire Prometheus instance; it does not directly carry a `replica` label simply because `external_labels` are set. If shipping self-metrics to a third system attaching target labels `source_prometheus="prom-a"` and `source_prometheus="prom-b"`, you can compare by that label.

### 11.4. Comparing Target Counts on Each Instance

On A:

~~~promql
count by(job) (up{job=~"checkout|payment"})
~~~

Run **the same query** on B. Ideally, target counts match when the system is stable. However, matching counts **do not guarantee** they are the exact same instances; inspect labels in the Targets/Service Discovery UI.

Example:

~~~text
A: checkout-a, checkout-b, checkout-c => 3 targets
B: checkout-a, checkout-b, checkout-x => 3 targets
~~~

Both return `count=3`, yet target coverage has drifted. Use the targets API or query `up` by label sets to cross-check.

### 11.5. Observing Raw Replicas on a Non-Deduplicating Backend

In a backend storing both replica labels (or Thanos Query with dedup temporarily disabled for debugging):

~~~promql
count by(cluster,replica) (
  up{job="checkout"}
)
~~~

Each replica should ideally have the same target count. To check whether a target is present on both:

~~~promql
count without(replica) (
  up{job="checkout"}
)
~~~

Expected values may be **2** per series label set if both streams are genuinely stored and differ only by `replica`. **Do not run this check on Mimir with HA dedup enabled**, because Mimir may store only one stream and strip the replica label, making `1` the expected result.

If both replicas simultaneously lose a target from discovery, that series **is absent from the vector**; `count` will not automatically detect "missing on both." You need an expected target inventory or independent blackbox monitoring.

### 11.6. `max without(replica)(up)` Is Not Universal Dedup

If the backend holds two series:

~~~text
up{job="checkout",instance="a",replica="prom-a"} 1
up{job="checkout",instance="a",replica="prom-b"} 0
~~~

then:

~~~promql
max without(replica) (
  up{job="checkout"}
)
~~~

returns 1, expressing "at least one collector scraped the target." However, this is not valid dedup for **all metrics**, especially counters, histograms, and rates.

Similarly:

~~~promql
min without(replica) (
  up{job="checkout"}
)
~~~

returns 0, expressing "at least one replica failed scraping," **not** the application's status in a unified HA view.

For querying business metrics, prefer the official dedup layer appropriate for your backend.

### 11.7. Monitoring Remote Write Independently

If both A and B remote-write, check on each machine:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

These metrics depend on version; check the actual `/metrics` endpoint. When the receiver fails, the two remote queues may accumulate different backlogs. The query layer may still read local B while the receiver lacks fresh data, but that behavior must be explicitly designed rather than assumed.

## 12. Runbook: One Prometheus Drops Out of the HA Pair

### 12.1. Step 1 — Verify the Failing Machine

Example alert from the third monitor:

~~~text
up{job="prometheus-ha-replicas",instance="prom-a:9090"} = 0
up{job="prometheus-ha-replicas",instance="prom-b:9090"} = 1
~~~

Check:

- Did process A crash, or is only the HTTP UI unreachable?
- Are A's pod/VM/node/disks/network healthy?
- Is B still scraping all expected targets?
- Is B still evaluating rules and sending alerts?
- Are query frontends/backends failing over to B?

**Do not rush to restart both A and B simultaneously** just because one machine failed. The immediate priority is keeping B healthy.

### 12.2. Step 2 — Ensure B Still Has Capacity

B was already scraping the entire target set, so **it does not take on extra target load** when A fails. However, B may absorb additional **query traffic** if the load balancer shifts all requests to B, or handle more alerting/API consumers.

Check B's CPU/memory/TSDB disk:

~~~promql
process_resident_memory_bytes
~~~

~~~promql
prometheus_tsdb_head_series
~~~

and query concurrency/latency dashboards for the actual deployment.

### 12.3. Step 3 — Verify Continuity at the Right Query Layer

If Grafana points to a load balancer picking one Prometheus, ensure the load balancer removes A from the pool and queries B. Keep in mind the distinction between continuity from B and **merging history** from A/B.

If Grafana points to Thanos Query/Mimir:

- Check sidecar/StoreAPI health or the Mimir HA tracker.
- Verify one logical series per target after dedup.
- Compare SLIs/PromQL before and after A went down.
- If the remote backend elected A as leader, wait for the backend to detect loss and fail over to B per timeout.
- Do not change cluster/replica labels during failover; HA identity must stay stable.

### 12.4. Step 4 — Verify Alerting

While A is down, B must continue evaluating rules and sending to **all configured Alertmanager peers**. Check Alertmanager UI/metrics and test firing an alert **only in an authorized environment**.

If alerts from B carry `replica="prom-b"` while earlier alerts from A carried `replica="prom-a"`, they risk becoming two alert instances. Check `alert_relabel_configs` and Alertmanager labels.

### 12.5. Step 5 — Recover A

1. Diagnose A's failure via logs, disk, config, and memory/CPU.
2. On TSDB corruption, prefer approved backup/snapshot and recovery procedures; never arbitrarily delete WAL/blocks.
3. Ensure A's data path remains its **own volume**, never mounting B's volume.
4. Ensure A keeps external label `replica=prom-a`, not colliding with `prom-b`.
5. Start A and observe WAL replay/TSDB startup.
6. Inspect A's target list and labels; compare against B.
7. Verify Alertmanager/Thanos/Mimir show no duplicate notifications/series.
8. Evaluate the period when A was down; intervals A did not scrape will not automatically appear in **A's local TSDB**, even if B has them completely.

If the long-term remote system holds B's data, that is why the HA architecture has value. However, never manually copy TSDB blocks from B to A without a supported procedure.

### 12.6. Step 6 — Close the Incident

Conclude the HA pair is recovered only when:

- Both A and B scrape expected targets.
- Configs/rules and label sets are consistent, differing only in replica identity.
- Both have separate TSDBs with no WAL/compaction errors.
- Query/data dedup functions accurately.
- Alerting notifications do not duplicate unintentionally.
- Remote receivers/StoreAPIs are healthy if used.
- Evidence documents whether historical data had gaps or met the SLO.

## 13. Rolling Upgrades and Avoiding Intentional Downtime

### 13.1. Never Upgrade Both Machines Simultaneously

General safe procedure:

1. Check release changelogs/compatibility and backup procedures for the target version.
2. Verify B is healthy with full targets/rules.
3. Drain A from the HTTP load balancer/query pool if required by the architecture.
4. Upgrade/restart A, then verify config, Targets, and rule evaluation.
5. Reintroduce A to the pool; observe remote dedup, labels, and alerts.
6. Only after A stabilizes, upgrade B.
7. Verify performance, TSDB/retention, and query consistency after the full rollout.

Exact steps depend on architecture: with Thanos Query, temporarily losing one sidecar may produce partial responses depending on config; with Mimir, account for HA leader switches. Rollouts do not guarantee zero gaps without testing.

### 13.2. Label/Schema Changes Must Be Coordinated Across Replicas

If A changes label `uri` to a route template while B still emits raw paths, two scrapes of the same target can generate different series sets, causing:

- Thanos inability to deduplicate series with differing labels.
- Mimir leader switches causing labels/data to shift.
- Recording/alerting rules producing differing outputs.
- Grafana displaying both old and new metrics simultaneously.

For instrumentation changes, coordinate exporter/service deployments and test queries so both Prometheus instances see the same semantics; brief lag across a few cycles may occur, but prolonged config drift must be resolved.

### 13.3. Config Reloads May Not Synchronize to the Second

A and B are not a consensus cluster. Pushing new configs to both nearly simultaneously can still leave one replica running old config briefly. Establish a rollout/verification workflow, track config version/checksum in your management system, and alert on reload failures.

**Do not** delete both configs to "sync"; record the config source and execute canary rollouts.

### 13.4. Proactive Failover Testing

In staging or an authorized maintenance window:

- Stop A in a controlled manner.
- Verify B continues scraping and alerting.
- Query from Grafana/backend and measure failover time and gaps.
- Bring A back and verify dedup and Alertmanager.
- Repeat with B to avoid assuming B is always standby.
- Document shared failure modes: both losing the discovery endpoint, shared expired tokens, or shared receiver outages.

Results must yield **real metrics** for failover time, RPO, and notification duplication—not merely a checkbox reading "HA deployed."

## 14. HA with Sharding: When Two Machines Are No Longer Enough for Performance

### 14.1. HA Is Replication; Sharding Is Splitting Targets

| Technique | Allocation | Goal |
| --- | --- | --- |
| Replicated scraping HA | Both A and B scrape all targets | Survive loss of one scraper |
| Sharding | A scrapes shard 0, B scrapes shard 1 | Split load, increase capacity |
| Sharding combined with HA | Two replicas for **each** shard | Both split load and survive failures |

Example with 2 shards and 2 replicas/shard:

~~~text
Targets shard 0 -> prom-s0-a + prom-s0-b
Targets shard 1 -> prom-s1-a + prom-s1-b
~~~

Total **4 Prometheus servers**. Both replicas **within the same shard** must scrape the same targets, while shard 0 and shard 1 scrape disjoint subsets.

### 14.2. Identifying HA Groups per Shard Is Crucial

If using a backend like Mimir HA tracker where `cluster` identifies the **HA group**, never assign all four servers across two shards to **one single HA tracker cluster**, otherwise the backend may treat streams from the other shard as replicas and drop non-duplicate data.

For example, use:

~~~text
prom-s0-a -> ha_group/cluster="prod-shard-0", replica="a"
prom-s0-b -> ha_group/cluster="prod-shard-0", replica="b"

prom-s1-a -> ha_group/cluster="prod-shard-1", replica="a"
prom-s1-b -> ha_group/cluster="prod-shard-1", replica="b"
~~~

On the remote backend, retain a shared environment label like `environment="production"` for system-wide aggregate queries. Actual names for `cluster` and `replica` must match the backend vendor's requirements.

### 14.3. When to Add Shards Instead of Only Adding HA Replicas

If the workload already exceeds a single Prometheus instance's CPU/memory/cardinality limits, adding a third replica **still leaves every replica scraping all targets**. It increases redundancy **without reducing per-machine load**.

When the bottleneck is ingest capacity:

1. Eliminate redundant high-cardinality labels/metrics at the source.
2. Optimize scrape intervals and metric relabeling where appropriate.
3. Design consistent target sharding.
4. Provision HA replicas within each shard according to the SLO.
5. Verify global query/remote dedup labels accurately.
6. Monitor skew across shards and replicas.

Never shard without tracking expected target inventory: a target can be **lost completely** if partitioning/discovery logic is flawed.

## 15. Common Mistakes and How to Fix Them

| Mistake | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| Only B scrapes after A dies | Introduces delay and incomplete hot history | Both scrape continuously |
| A scrapes half the targets, B scrapes the other half, called "HA" | That is sharding | Each shard needs at least two replicas for HA |
| Two Prometheus writing to one TSDB PV | Multi-writer is unsupported | Separate PVCs/data paths |
| Two Pods on the same node called HA | The node is an SPOF | Anti-affinity/topology spread |
| Identical external label `replica` on A/B | Backend cannot distinguish replicas | Distinct replica IDs |
| Different cluster labels for the same HA group | Cannot dedup as the same group | Same HA group label |
| Using `sum without(replica)` to dedup | It **adds** both streams | Use official backend dedup |
| Putting only an LB in front of A/B and claiming merged queries | LB picks a backend, does not merge history | Use Thanos/Mimir/appropriate query HA |
| Assuming Mimir defaults to `replica` | Mimir defaults to `__replica__` | Align label names/backend config |
| Dropping replica label in remote write | Risks duplicates/out-of-order and loses HA identity | Keep labels per backend HA protocol |
| Sending alerts with differing replica labels | Alertmanager may treat them as separate alert instances | Alert relabel drop replica after external labels |
| Dropping `cluster` from alerts as well | Merges incidents from two clusters mistakenly | Drop only the dedicated HA replica label |
| Using only one Alertmanager instance | Notification single point of failure | Alertmanager HA peers and send to all |
| Placing an LB between Prometheus and Alertmanager peers | Violates HA client behavior | Configure the full list of Alertmanagers |
| Seeing `up{replica="a"}` empty on A and assuming external labels broke | External labels are not added to local samples by default | Inspect outgoing labels/backend |
| Counting targets via `count(up)` alone to claim equal coverage | Different target sets can yield the same count | Compare target identities |
| One replica showing `up=1` taken as target healthy everywhere | Replicas have different network vantage points | Check each replica and blackbox/SLOs |
| Querying raw rates across 2 replicas then summing | Causes double counting | Dedup first, aggregate after |
| Recovering A by copying B's TSDB files into A's running directory | Corruption/identity/conflicts | Restore via supported procedures |
| Upgrading both simultaneously | Loses HA during maintenance | Rolling upgrade A then B |
| Adding a third replica to lower per-scraper load | Every replica still scrapes all targets | Sharding is required |
| Assuming alert dedup is always exactly-once | Partitions can cause duplicate notifications | Monitor/identify and accept semantics |
| Not checking remote-write backlog per replica | One queue may stall independently | Monitor A and B independently |
| Not checking exporter CPU after HA | Double scraping increases source load | Benchmark exporters and scrape duration |

## 16. Hands-On Lab for Deployment and Fault-Tolerance Testing

**Run service-stop actions only in authorized labs/staging.** Never stop production Prometheus, Alertmanager, or receivers to prove HA without formal change-management procedures.

### 16.1. Lab A — Two Prometheus Instances Collecting the Same Targets

Prepare:

- One exporter `demo-exporter:9100`.
- Two separate Prometheus instances A and B.
- Two separate data directories, not shared.
- Identical scrape/rule configs differing only in `external_labels.replica`.
- At least one PromQL panel or HTTP API client per instance.

Example job:

~~~yaml
scrape_configs:
  - job_name: demo
    scrape_interval: 15s
    static_configs:
      - targets:
          - demo-exporter:9100
~~~

Run `promtool check config` on **both configs**, then open the Targets UI on A and B. Run on each server:

~~~promql
up{job="demo"}
~~~

~~~promql
scrape_samples_scraped{job="demo"}
~~~

Verify target labels match. Sample timestamps/values may differ slightly; what matters is that **both scrape independently**.

### 16.2. Lab B — Comparing Target Lists via HTTP API

With A/B endpoints reachable from the lab:

~~~bash
curl --fail --silent --show-error \
  'http://prom-a:9090/api/v1/targets?state=active' \
  | jq -r '.data.activeTargets[] | [.labels.job,.labels.instance,.health] | @tsv'
~~~

~~~bash
curl --fail --silent --show-error \
  'http://prom-b:9090/api/v1/targets?state=active' \
  | jq -r '.data.activeTargets[] | [.labels.job,.labels.instance,.health] | @tsv'
~~~

The output lets you compare **job/instance identities**, not just counts. If health differs, inspect scrape errors/reachability/relabel rules on each instance. Do not print tokens or sensitive data into shared output.

To automate comparisons, normalize/sort tuples and diff locally in the lab, but do not treat a single target health difference as proof of config drift: distinguish **target-set differences** from transient network errors.

### 16.3. Lab C — Stop A, B Keeps Scraping

While both A and B are healthy:

1. Record the value and timestamp of `up{job="demo"}` on B.
2. Stop A in a controlled manner in the lab.
3. Keep querying B every scrape cycle.
4. Confirm B still scrapes the target, showing `up=1` when the exporter is healthy.
5. Confirm `process_start_time_seconds` on B does not change.
6. Verify the query frontend picks B or deduplicates without endpoint A causing errors.
7. Restore A.
8. Verify A resumes scraping and data dedup remains accurate.

**Pass criteria:** When A stops, B requires no takeover command and retains its own sample stream. Do not expect A's local TSDB to automatically contain samples B scraped while A was offline.

### 16.4. Lab D — Deduplicating Raw HA Series

If the test backend supports querying raw A+B, prior to enabling dedup:

~~~text
up{job="demo",instance="demo-exporter:9100",replica="prom-a"} 1
up{job="demo",instance="demo-exporter:9100",replica="prom-b"} 1
~~~

After enabling dedup on the backend/config, expect **one logical series** for that `job/instance`. Do not run `sum without(replica)` to "hide" the copy; it yields 2 instead of 1 for `up=1`.

Simulate failing A and observe the backend switching to B's samples within an appropriate interval, then inspect for gaps. If Mimir retains only the elected replica, inspect HA tracker metrics/status separately; raw queries may already show only one stream from the start.

### 16.5. Lab E — Alertmanager Dedup

In the lab:

1. Configure identical `CheckoutInstanceDown` alerting rules on A and B.
2. Configure `alert_relabel_configs` to drop the replica label on alerts only.
3. Send to two clustered Alertmanager peers.
4. Trigger a controlled demo target failure without affecting production.
5. Verify a single logical alert identity is received from both sources.
6. Observe Alertmanager notifications, group states, silences, and logs.
7. Stop A and verify B keeps sending alerts.
8. Recover the target and verify resolution behavior.

**Pass criteria:** One incident produces a valid alert identity; neither cluster nor instance is dropped; notifications do not duplicate under normal HA conditions. Under a network partition, duplicate notifications may still occur.

### 16.6. Lab F — Sharding with HA

Split 20 mock targets into two shards using a **stable** rule. Deploy:

~~~text
shard 0: prom-s0-a + prom-s0-b
shard 1: prom-s1-a + prom-s1-b
~~~

Verify each target belongs to exactly one shard while appearing on **both replicas of that shard**. If using the Mimir HA tracker, each shard must be a separate HA group to avoid dropping the other shard's data.

## 17. Review Questions and Answers

### Question 1 — Do Two Prometheus Instances Take Turns Scraping?

In HA replicated scraping, do A and B automatically elect a leader so only one machine scrapes?

**Answer:** No. A and B **both scrape continuously** and independently to protect collection and rule evaluation when one machine fails.

### Question 2 — HA vs. Sharding

A scrapes the first 50 targets, B scrapes the next 50; when A dies, 50 targets are lost. Is this proper HA?

**Answer:** No. That is **sharding**. To survive losing a scraper, each shard must have another replica scraping the same shard targets.

### Question 3 — TSDB Path

Can two Pods share one RWX volume and both use `--storage.tsdb.path=/data`?

**Answer:** No. Local TSDB does not support multiple writers. Independent volumes/paths are required per Prometheus.

### Question 4 — External Labels in Local PromQL

A declares `external_labels: {replica: prom-a}`. Will a local query `up{replica="prom-a"}` definitely return results?

**Answer:** No. External labels are applied to data/alerts sent to external systems and are not added by default to samples in local TSDB.

### Question 5 — Two Critical Labels

A uses `cluster=production-a,replica=prom-a`, while B uses `cluster=production-b,replica=prom-b`. Does the backend treat them as the same HA group?

**Answer:** Typically **no**, because `cluster` differs. Two replicas in the same HA group need the same cluster ID and distinct replica IDs.

### Question 6 — Duplicate Replica IDs

Both A and B declare `replica=prom-a`. What is the consequence?

**Answer:** Query/remote backends cannot properly distinguish the two copies; HA dedup and source tracking may break. Each replica must have a unique ID.

### Question 7 — Same Count, Different Target Set

A has targets `a,b,c`; B has `a,b,x`. Both report `count(up)=3`. Has HA coverage been achieved?

**Answer:** Not yet. You must compare **target identities/labels**, not merely counts.

### Question 8 — Scrape Timestamps

A scrapes at 10:00:00, B scrapes at 10:00:07. Is one of the two misconfigured?

**Answer:** Not necessarily. The two Prometheus instances schedule independently; scrape times can differ.

### Question 9 — Duplicate Alerts from Two Replicas

Two alerts differ only in external label `replica`. Where should this be fixed?

**Answer:** Use `alert_relabel_configs` to drop the replica label **after external labels, before Alertmanager**, keeping all incident-describing labels intact.

### Question 10 — Single Alertmanager Instance

Two Prometheus instances send alerts to one single Alertmanager. When Alertmanager goes down, does the system still have HA notifications?

**Answer:** No. Alertmanager HA peers are required, with each Prometheus configured to send to the full list of instances per documentation.

### Question 11 — LB and Gaps

Grafana uses a load balancer pointing to A or B. A missed a window of data that B has completely. Does the LB automatically merge A's missing window?

**Answer:** No. The LB only selects an endpoint. Merging/deduplicating history requires a query/remote backend designed for that task.

### Question 12 — Sum Without Replica

A backend keeps both `up=1` streams. Does `sum without(replica)(up)` return logical `up=1`?

**Answer:** No. It adds 1+1 to produce 2; it is not HA dedup.

### Question 13 — Thanos Replica Label

Does Thanos Query need to know which label represents the replica to deduplicate?

**Answer:** Yes, for example `--query.replica-label=replica` when both streams differ only by `replica` and all other labels match.

### Question 14 — Mimir Defaults

Which replica label name does Mimir HA tracker use by default?

**Answer:** Per current Mimir documentation, the default is **`__replica__`**, paired with `cluster`. Other names can be configured, provided sender and backend match.

### Question 15 — Does Mimir Stop Sending Duplicates?

If Mimir deduplicates by electing one replica to ingest, does B stop scraping and stop remote-writing?

**Answer:** No. A and B keep scraping and sending. Mimir reduces **data ingested** at the backend via the HA tracker, not the initial scraper/egress cost.

### Question 16 — Mimir Failover

Leader A stops sending, and Mimir switches to B. Can a small scrape gap occur?

**Answer:** Yes, depending on failover timeout and scrape interval. Do not assume HA dedup guarantees absolute zero-gap continuity.

### Question 17 — Cost of Two Replicas

30 targets × 10,000 samples every 15 seconds. What is the estimated rate per Prometheus? Across the pair?

**Answer:** Roughly **20,000 samples/s** per replica; roughly **40,000 samples/s** combined across both machines prior to dedup.

### Question 18 — Capacity of Each Machine

A Prometheus needs 8 GiB RAM to scrape all targets. When running A and B, can you allocate 4 GiB each and still achieve HA?

**Answer:** Not by splitting resources in half. Each machine still scrapes **all targets** and must be sized for the full workload with headroom.

### Question 19 — Exporter Load

Why did `scrape_duration_seconds` increase on both instances after adding B?

**Answer:** The exporter must serve twice as many requests, increasing CPU/serialization/GC/network load. Measure at the source and optimize collectors/metrics and scrape intervals per SLO.

### Question 20 — HA Does Not Fix Metric Cardinality

Does running two Prometheus instances reduce the series count caused by an `order_id` label?

**Answer:** No. Both suffer the high cardinality; instrumentation/labels must be fixed at the source.

### Question 21 — A Fails

A abruptly goes down while B is scraping healthily. Does B need a target takeover command before collecting the next samples?

**Answer:** No. B was already scraping independently and continues on its schedule.

### Question 22 — Alerting Rules Drift

A and B use the same metric, yet A evaluates a 5% error threshold while B uses 10%. Does dropping the replica label before Alertmanager make the alerts accurately identical?

**Answer:** No. Rule/config semantics must be synchronized; relabeling alters only outgoing label identity, not differing expressions.

### Question 23 — Shard HA Grouping

You have two shards with two replicas each, yet configure Mimir with the same `cluster=prod` for all four. What is the risk?

**Answer:** The HA tracker may treat the two different shards as **the same replica group** and drop one shard's data. Each shard needs a separate HA group ID, alongside a shared environment label for aggregate queries.

### Question 24 — Monitoring from A

If A scrapes itself at `prom-a:9090`, will it automatically send `up=0` for itself when A fails?

**Answer:** No. An external monitor, or B/a third party scraping A, is needed to detect liveness, paired with an expected inventory.

### Question 25 — Recovering Local History

A is down for an hour while B keeps scraping. Does restarting A automatically backfill B's scraped intervals into A's local TSDB?

**Answer:** No. The two TSDBs are independent; A does not pull history from B. Query HA/backends can serve B's data if configured.

### Question 26 — Alertmanager Split-Brain

When the Alertmanager cluster experiences a network partition, can duplicate notifications occur?

**Answer:** Possibly. HA gossip/dedup does not guarantee exactly-once delivery across all network partitions.

## 18. Acceptance Checklist for HA Replicated Scraping

- [ ] At least two truly independent Prometheus instances exist.
- [ ] Both A and B scrape **all expected targets of the same HA group**.
- [ ] Sharding is not confused with replicated scraping.
- [ ] No "standby only scrapes when primary dies" mechanism is used if hot HA is required.
- [ ] Service discovery/scrape paths/target relabels/metric relabels are equivalent.
- [ ] Target **identities** are compared, not just counts.
- [ ] Both `up` and scrape durations are checked on both instances.
- [ ] Each replica has its own writable TSDB/WAL path and dedicated PVC/disk.
- [ ] NFS/EFS is not used as a shared writable TSDB.
- [ ] Both replicas reside in failure domains appropriate for the SLO.
- [ ] Each replica has sufficient CPU, RAM, and disk for the full workload.
- [ ] Exporters are verified to handle double the scrape load.
- [ ] `cluster` stays identical across replicas in the same HA group.
- [ ] `replica`/`__replica__` differs across replicas.
- [ ] No assumption is made that external labels appear in local TSDB.
- [ ] No collisions exist with application/exporter-emitted replica labels.
- [ ] Query/remote backend has appropriate HA dedup enabled.
- [ ] Thanos and Mimir replica label names match their respective backends.
- [ ] `sum without(replica)` is not used as a metric dedup method.
- [ ] If using Mimir HA tracker, elected replica/failover and tenant settings are verified.
- [ ] If using Thanos Querier, StoreAPI health and dedup behavior are verified.
- [ ] If using a load balancer, it is understood not to merge TSDB histories.
- [ ] Both instances run identical recording/alerting rules.
- [ ] Alert relabeling handles the replica label **after external labels**.
- [ ] Cluster/instance/service/severity labels are preserved on alerts.
- [ ] Alertmanager is deployed as HA peers if notification SLOs require it.
- [ ] Each Prometheus sends alerts to **all** Alertmanager instances directly, not via an LB between peers.
- [ ] Risk of duplicate notifications during Alertmanager partitions is accepted/monitored.
- [ ] Independent monitoring detects individual Prometheus downtime or lost target coverage.
- [ ] Config reloads, rule failures, and resource pressure are monitored per replica.
- [ ] Remote-write pending/errors/lag are monitored on both A and B if used.
- [ ] Tested stopping A in a lab and confirmed B continues scraping/rules/alerts.
- [ ] Tested stopping B in a lab to verify the reverse direction.
- [ ] Measured actual query continuity, remote HA failover delay, and SLI gaps.
- [ ] Rolling upgrades performed on A then B, never both simultaneously.
- [ ] TSDB files are never manually copied from the surviving replica to a failed replica.
- [ ] If sharded, each shard has its own HA group ID on the receiver.
- [ ] Label cardinality and metric families are bounded at the application rather than endlessly adding replicas.
- [ ] Runbooks, owners, capacity budgets, RPO/SLO targets, and backup/restore procedures exist.
- [ ] Configs/rules validated with `promtool` and actual behavior verified in staging before production.

**Remember:** **Two Prometheus machines in HA replicated scraping do not split the work and need no leader election: each machine continuously collects the same target set and maintains its own TSDB.** This protects data and rule evaluation against single-machine failure, while increasing exporter load, CPU/RAM/disk, and remote-write overhead. For a complete operational experience, configure **replica identity**, **query/remote dedup**, and **Alertmanager HA/dedup** properly. When workload exceeds one machine's capacity, add **sharding with at least two replicas per shard**, rather than merely adding more replicas expecting per-machine ingestion to drop.

## References

- [Prometheus — Configuration: external_labels, relabeling, and alert_relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Alertmanager: deduplication, grouping, HA, and sending alerts to every peer](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus — Alertmanager High Availability: gossip, peer flags, and client behavior](https://prometheus.io/docs/alerting/latest/high_availability/)
- [Prometheus — Alerting rules: rule evaluation and annotations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Storage: local TSDB and filesystem limitations](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — PromQL basics: range vectors, labels, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Command-line promtool check config/rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Thanos — Query: deduplication by replica labels, algorithms, and partial responses](https://thanos.io/tip/components/query.md/)
- [Grafana Mimir — High-availability deduplication and HA tracker](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/)
- [Grafana Mimir Helm — Configure HA deduplication labels](https://grafana.com/docs/helm-charts/mimir-distributed/latest/run-production-environment-with-helm/configure-helm-ha-deduplication/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — StatefulSet and persistent storage per replica](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
