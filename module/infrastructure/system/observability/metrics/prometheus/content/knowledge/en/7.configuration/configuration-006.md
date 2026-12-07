# Scope of external_labels When Communicating With External Systems

A Prometheus server can collect and store data entirely locally, yet a real-world observability setup must also send samples to long-term storage, federate metrics up to a higher-level Prometheus, send alerts to Alertmanager, and serve an API for Grafana queries. In those flows, **external_labels** is a mechanism for attaching context to data **when Prometheus communicates with external systems**, not a way to bulk-add labels to every series stored in the local TSDB.

For example, suppose a company runs two independent Prometheus instances both scraping a checkout service. To let an external receiver know which production cluster and replica samples came from, you can configure **cluster** and **prometheus_replica** under **global.external_labels**. On the local Prometheus, querying **up** may still not show those two labels; when sent over remote write or exposed via federation, they are added if no label with the same name already exists. This property shapes how you write PromQL, recording/alerting rules, HA deduplication, and cross-cluster data management.

This lesson belongs to the **Configuration** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, supporting learning objectives on time series, scraping, discovery/relabeling, PromQL, TSDB, Grafana, recording/alerting rules, performance, and cardinality. After studying it, you will be able to distinguish where external labels apply across data paths, avoid label collisions, test configuration behavior, and resolve common errors when integrating with external systems.

## 1. Concept and Core Configuration

### 1.1. Where Does external_labels Live?

Prometheus defines **external_labels** at the **global** level of the main configuration file:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    prometheus_replica: prom-a
    region: vn-south

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
~~~

This is an illustrative configuration; hostnames must exist in your deployment environment. Labels in **external_labels** are defined **once for the entire Prometheus server**, not for a specific scrape job.

Do not confuse:

- **global.external_labels:** labels attached when the server exports data or alerts to external systems via supported mechanisms.
- **scrape_configs[].static_configs[].labels:** target labels added to **scraped series belonging to those targets** before writing to the TSDB.
- **scrape_configs[].relabel_configs:** modifies or selects targets before scraping; can create labels on local series.
- **scrape_configs[].metric_relabel_configs:** modifies or drops samples before TSDB ingestion; does not apply to scrape-generated series such as **up**.
- **remote_write[].write_relabel_configs:** modifies or drops samples **before sending to a remote endpoint**, applied **after external_labels**.
- **alerting.alert_relabel_configs:** modifies alerts **before sending to Alertmanager**, applied **after external_labels**.

Thus, placing **external_labels** inside each **scrape_configs** entry is the wrong configuration scope. If you want every local query on a job to carry a **team** label, use target labels or an appropriate input labeling mechanism, not external labels.

### 1.2. The Most Important Rule: Only Add Missing Labels

Prometheus adds a label from **external_labels** **only when the time series/alert does not already have a label with the same name** at the communication boundary. If the label already exists, the existing value is kept and the corresponding external label **does not overwrite it**.

Example:

~~~yaml
global:
  external_labels:
    cluster: production-vn
    region: vn-south
    prometheus_replica: prom-a
~~~

Suppose a local series carries:

~~~text
http_requests_total{job="checkout",instance="checkout-1:8080",region="vn-central"} 1500
~~~

When exported through a channel applying external labels, the logical label set becomes:

~~~text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  region="vn-central",
  cluster="production-vn",
  prometheus_replica="prom-a"
} 1500
~~~

**region="vn-central" is preserved** because the series already had a `region` label. There is no guarantee that the external label **region="vn-south"** will replace it.

Operational consequence: if a **cluster** label is set in both instrumentation and **external_labels** with conflicting values, the backend may receive data with an unexpected cluster value. To prevent errors, agree on **label namespace ownership**: for instance, **cluster** and **prometheus_replica** are provided by the monitoring platform, while **service/route/method** are provided by applications or discovery.

### 1.3. The Nature of External Labels

Three statements must always be kept distinct:

1. **They are not metadata automatically written into every sample in the local TSDB.** Scraped data lacking a **cluster** label will still lack that label when querying the local Prometheus directly.
2. **They are included in supported outbound communication flows**, such as federation, remote storage/write, Alertmanager, and remote read interactions described later.
3. **They do not replace source identification or deduplication mechanisms.** Simply adding a **prometheus_replica** label does not automatically make a backend or Grafana deduplicate two scrape streams.

~~~mermaid
flowchart TB
  Target["Application / exporter"] --> Scrape["Scrape + target relabeling"]
  Scrape --> MetricRelabel["Metric relabeling"]
  MetricRelabel --> Local["Local TSDB: metric name + intrinsic labels"]
  Local --> LocalQuery["Local PromQL / direct Grafana"]
  Local --> Remote["Remote write"]
  Local --> Fed["Federation /federate"]
  Local --> Rule["Local rule evaluation"]
  Rule --> Alert["Alerts sent to Alertmanager"]
  Ext["global.external_labels"] -. "Added outbound if missing" .-> Remote
  Ext -. "Added outbound if missing" .-> Fed
  Ext -. "Added on alert dispatch if missing" .-> Alert
  Ext -. "Does not alter local TSDB" .-> Local
~~~

**One observational exception:** if a higher-level Prometheus **scrapes** the **/federate** output, labels exported by the source become part of the **new series stored in the higher-level Prometheus**. That does not mean the original TSDB was modified.

## 2. Scope Table: Where Do External Labels Appear?

| Context | Are External Labels Applied? | How to Interpret |
|---|---|---|
| **Direct application/exporter scrape** | Not automatically added to local samples | Target and metric labels enter TSDB; external labels apply at outbound paths |
| **Local TSDB/WAL** | Not automatically written into stored series | Does not alter local series identity merely by declaring external labels |
| **Local instant/range PromQL** | Not automatically visible on scraped data | Expressions must select labels actually present in local TSDB |
| **Recording rules** | Local results keep the labels produced by the rule | External labels are not automatically attached to recorded series |
| **Alerting rule evaluation** | Expressions use labels present in local results | External labels can be referenced in templates and added when sent out |
| **Sending alerts to Alertmanager** | Yes, if the alert lacks a label of the same name | Followed by **alert_relabel_configs** before sending |
| **Remote write** | Yes, if the sample lacks a label of the same name | Followed by **write_relabel_configs** before sending |
| **Federation /federate** | Yes, when exporting time series externally | Receiving Prometheus should use **honor_labels: true** to preserve source labels |
| **Remote read** | Affects both directions | Labels and matchers follow the remote read API; see Section 6 |
| **Grafana pointing to local Prometheus** | Does not automatically see external labels | Dashboards may differ from queries against an external backend |
| **Grafana pointing to centralized storage** | May see received labels | Depends on what the backend ingested and how the query layer deduplicates |

Read this table from the perspective of **one specific Prometheus instance**. If Prometheus A sends data to Prometheus B via federation, B has **its own local TSDB** and may store the exported source labels; at that point, those labels are **no longer "outbound-only" external labels for B**, having become sample labels ingested by B.

### 2.1. Example: Local PromQL Does Not See `cluster`

Suppose both checkout targets are scraped as:

~~~text
up{job="checkout",instance="checkout-1:8080"} 1
up{job="checkout",instance="checkout-2:8080"} 1
~~~

Even though the configuration has **global.external_labels.cluster=production-vn**, running on local Prometheus:

~~~promql
up{job="checkout"}
~~~

returns the two series **as shown above**, without automatically adding **cluster**. Therefore:

~~~promql
up{cluster="production-vn"}
~~~

typically **does not return those two series**. Not because external_labels "isn't working", but because this query reads the local TSDB and those series **do not have a `cluster` label**.

Exception: if target/discovery, metric relabeling, or a recording rule already created a `cluster` label on local series, local queries can see `cluster`. Always check the **actual source creating the label**, rather than guessing from label names alone.

### 2.2. Do Not Confuse external_labels With Alerting Rule Labels

An alerting rule can attach its own labels, for example:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Cannot scrape checkout {{ $labels.instance }}"
~~~

The **severity** and **team** labels are produced by the rule. They exist on the evaluated alert object; adding **cluster** and **prometheus_replica** from `global.external_labels` happens when dispatching the alert externally, and can be further processed by **alert_relabel_configs**. You do not need to duplicate **cluster** into every rule just to send it to Alertmanager if a consistent external labels policy is already in place.

## 3. Effect on Remote Write

**Remote write** sends samples from Prometheus to an external receiver, such as a protocol-compatible long-term storage system. Because the backend may ingest data from dozens of Prometheus instances, labels like **cluster**, **region**, and **prometheus_replica** help identify the source.

~~~mermaid
flowchart LR
  A["Prometheus A / local TSDB"] --> EA["Add external labels A"]
  B["Prometheus B / local TSDB"] --> EB["Add external labels B"]
  EA --> WRa["write_relabel_configs A"]
  EB --> WRb["write_relabel_configs B"]
  WRa --> RX["Remote write receiver"]
  WRb --> RX
  RX --> Store["Remote storage / query backend"]
~~~

### 3.1. Example Configuration

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: production-vn
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
~~~

**This is only an example**; destination URL, security, and authentication must match your actual backend. Do not assume every receiver supports the same API path, remote write version, or HA policy.

If the local TSDB contains:

~~~text
http_requests_total{job="checkout",instance="checkout-1:8080"} 1234
~~~

then the remote write stream may carry labels:

~~~text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  cluster="production-vn",
  prometheus_replica="prom-a"
} 1234
~~~

Prometheus A itself still stores and queries the local series **without the external labels added outbound**. If the backend ingests the data successfully, queries on the backend can filter by **cluster**; results also depend on the backend's deduplication config and policies.

### 3.2. Processing Order: Write Relabel Runs After External Labels

With the configuration:

~~~yaml
remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [cluster]
        regex: production-vn
        action: keep
~~~

Samples reaching **write_relabel_configs** already have **cluster** attached if it was not present earlier. Thus, the **keep** rule can filter by cluster on the outbound path.

**Warning:** if a metric already carried **cluster=staging**, external label **production-vn** does not overwrite it; the rule above will drop the staging metric from the outbound stream. This illustrates how label collisions can cause missing data in an external backend.

To exclude a metric from remote storage while keeping it in the local TSDB, filter by metric name:

~~~yaml
remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

That **drop** rule affects only that remote write stream; it **does not delete the metric from the local TSDB**. If samples must be dropped before local storage, that is a separate choice under **metric_relabel_configs**, not **write_relabel_configs**.

### 3.3. Relationship to Cardinality and TSDB

Because external labels are added on outbound communication paths, they **do not automatically multiply series counts in the local TSDB**. However, at the centralized backend:

- **A and B with different replica labels**: can create two physical series, one per source.
- If a query sums both sources **without deduplication**, traffic counts may be **doubled**.
- If external labels are missing or collide improperly, the backend may fail to distinguish sources, creating risks of duplicate-timestamp samples, out-of-order samples, or misgrouped data depending on the receiver.
- A label like **deployment_id** changing on every rollout can cause **series churn in remote storage** when placed in external labels; prefer stable labels and naming conventions.

Never pick a label just because it looks nice in Grafana. **The label set at the remote-write boundary is part of the data-identity contract** between scraper and backend.

## 4. Effect on Federation

Federation allows a higher-level Prometheus to collect **selected series** from the **/federate** endpoint of a source Prometheus. This is Prometheus-to-Prometheus communication: the source exports samples with missing external labels added; the receiver scrapes and ingests those samples into its own TSDB.

~~~mermaid
flowchart LR
  Apps["Checkout targets"] --> P1["Prometheus region A"]
  Apps --> P2["Prometheus region B"]
  P1 -->|"GET /federate?match[]..."| PC["Higher-level Prometheus"]
  P2 -->|"GET /federate?match[]..."| PC
  PC --> DB[("Higher-level TSDB")]
~~~

### 4.1. Testing Federation Output at the Source

With Prometheus A configured with:

~~~yaml
global:
  external_labels:
    monitoring_cluster: region-a
    prometheus_replica: prom-a
~~~

and local series **up{job="checkout",instance="checkout-1:8080"}**, calling:

~~~bash
curl -G \
  --data-urlencode 'match[]=up{job="checkout"}' \
  http://prometheus-a:9090/federate
~~~

produces output logically resembling:

~~~text
up{job="checkout",instance="checkout-1:8080",monitoring_cluster="region-a",prometheus_replica="prom-a"} 1
~~~

This example shows only the **relevant labels**; actual federation payloads also follow exposition formatting and timestamps per protocol choice. **match[]** selects series from data at the source; do not assume you can use an external label absent from local TSDB as the selector.

### 4.2. Receiving Prometheus Needs `honor_labels: true`

The higher-level Prometheus can scrape the federation endpoint:

~~~yaml
scrape_configs:
  - job_name: federate-regional
    scrape_interval: 30s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{job="checkout"}'
        - '{__name__=~"job:.*"}'
    static_configs:
      - targets:
          - prometheus-a:9090
          - prometheus-b:9090
~~~

**honor_labels: true** preserves labels published by the source Prometheus, especially **job**, **instance**, and source-identifying labels. With the default **honor_labels: false**, whenever a payload label collides with a label attached by the federation scrape job, the scraper may rename the source label to **exported_job**, **exported_instance** and use the destination's label instead. That destroys the original source grouping semantics.

Do not conflate two separate mechanisms:

- **honor_labels** belongs to the **receiving server's scrape step**, deciding how to resolve collisions between source labels and target job labels.
- **external_labels** belongs to the source server, added **when the source exports data**, following the **only when missing** rule. **honor_labels** does not alter that rule.

Once the receiving server ingests federated data, the received labels become **local labels on the receiving server**. Therefore, queries on the higher-level Prometheus **can see `monitoring_cluster`**, even though querying the same metric directly on the source Prometheus does not show that external label.

### 4.3. Federation Does Not Automatically Deduplicate HA

If Prometheus A and B both scrape checkout and both are federated to a higher-level server, the higher-level server may ingest **two distinct series** distinguished by **prometheus_replica**. Running:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

over duplicated series **can double-count**, unless you design proper source selection or deduplication. **Federation is not an automatically deduplicating HA query layer**, nor is it a full TSDB backup method.

Federation works well for selected aggregated metrics, provided you define fan-in rules, source labels, continuity when a replica fails, and whether summations combine semantically duplicate streams. For merging historical HA data and long-term retention, consider query/storage systems with native deduplication.

## 5. Effect on Alertmanager

Prometheus evaluates alerting rules locally. When an alert must be sent to Alertmanager, **external labels are added if the alert does not already carry a label with the same name**, and then **alert_relabel_configs** is applied to normalize or drop alert labels **before dispatch**.

~~~mermaid
flowchart LR
  Expr["PromQL evaluates rule"] --> AL["Alert labels from rule"]
  AL --> Ext["Add missing external_labels"]
  Ext --> AR["alert_relabel_configs"]
  AR --> AM["Alertmanager: group, dedup, route"]
  AM --> N["Notification"]
~~~

### 5.1. Complete Alertmanager Configuration Example

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

When both A and B evaluate alerting rules, you typically want to ensure the **final labels of equivalent HA alerts match** so Alertmanager can deduplicate them. For instance, if A has external label **prometheus_replica=prom-a** and B has **prometheus_replica=prom-b**, a **labeldrop** step on the outbound alert path removes that difference.

**Do not drop `monitoring_cluster`** if it distinguishes genuinely separate clusters. Unconditionally stripping both cluster and instance can collapse two separate incidents into one alert, hiding critical operational signals.

### 5.2. Distinguishing `alert_relabel_configs` From Alertmanager Target `relabel_configs`

This configuration:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

modifies **labels on outbound alerts**.

By contrast, this field:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
      relabel_configs:
        - source_labels: [__address__]
          regex: 'alertmanager-1:9093'
          action: keep
~~~

is used to **select/adjust the list of Alertmanager endpoints**, not to strip **prometheus_replica** from alerts. Placing alert deduplication logic in the wrong block will not achieve your goal.

### 5.3. Alert Labels Sharing a Name With External Labels

If an alerting rule creates:

~~~yaml
labels:
  severity: critical
  monitoring_cluster: special-lab
~~~

while `global.external_labels` declares **monitoring_cluster=production-vn**, the alert already has **monitoring_cluster=special-lab**, so the external label does not overwrite it. That may be intentional, though usually it is safer to standardize **platform-owned cluster identifier labels** to prevent misrouted alerts.

Deduplication depends on the **final label set**, not on annotation text or whether two Prometheus servers share the same expression. If an alert from A has **team="checkout"** and from B has **team="payments"**, dropping the replica label alone still leaves them distinct.

### 5.4. Distinguishing `$labels` and `$externalLabels` in Templates

Prometheus lets you reference configured external labels when constructing annotations or labels via the **$externalLabels** variable:

~~~yaml
groups:
  - name: demo-alerts
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Cannot scrape checkout: {{ $labels.instance }}"
          monitoring_origin: "Monitoring source {{ $externalLabels.monitoring_cluster }}"
~~~

Inside templates:

- **$labels** holds labels of the evaluated sample/alert, such as **job**, **instance**, **service**.
- **$externalLabels** retrieves `global.external_labels` values for source context or display.

The fact that templates can read external labels **does not mean PromQL expressions contain them in the local TSDB**. Do not write **up{monitoring_cluster="production-vn"}** as an alerting condition over data that only receives external labels outbound.

## 6. Remote Read: Often Overlooked, Yet Also Affected

**Remote read** allows Prometheus to query samples from a storage system compatible with the remote read API. Unlike remote write (sending data out), remote read is a **data retrieval path at query time**. External labels affect both sides under the remote read API and can produce empty query results when misconfigured across sides.

### 6.1. Prometheus Serving Remote Read

When a Prometheus instance serves the **/api/v1/read** endpoint, it can **add external labels to the time series in its response** without rewriting those labels into its TSDB. Appropriate matchers are handled so TSDB queries still work.

### 6.2. Prometheus Consuming Remote Read

Per the Prometheus remote read API documentation, the requesting side can use its own external labels as **additional equality matchers**, then strip them from responses per processing rules. Under **remote_read**, the field:

~~~yaml
remote_read:
  - url: https://remote-storage.example.net/api/v1/read
    filter_external_labels: true
~~~

determines whether external labels are applied as filters against the remote read endpoint; **true** is the default in the corresponding configuration documentation.

**Consequence:** if the querying Prometheus has **monitoring_cluster=production-vn** while the backend lacks that label or only has **monitoring_cluster=staging**, the filter can make remote read return no data. When diagnosing, compare external label settings on both sides and check which labels remote data was actually written with, rather than immediately blaming network or TSDB failure.

The remote read API also carries version-specific stability and support caveats; check your version and specific backend before relying on it as a default long-term query path. **Do not confuse remote read with remote write**, and do not assume a healthy remote write stream guarantees remote read queries share the same labels, retention, or data.

## 7. Designing External Labels for an HA Prometheus Pair

An **active-active** Prometheus pair typically scrapes the same targets and writes to independent local TSDBs. For an external backend to distinguish both sources, you need a shared group label and a differing label between replicas.

### 7.1. Example A and B

**Prometheus A**:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: checkout-prod-vn
    prometheus_replica: prom-a
~~~

**Prometheus B**:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: checkout-prod-vn
    prometheus_replica: prom-b
~~~

Scrape jobs and rules on A/B can be identical; each instance uses its own TSDB. When samples are forwarded externally:

~~~text
# A
http_requests_total{
  job="checkout", instance="checkout-1:8080",
  monitoring_cluster="checkout-prod-vn",
  prometheus_replica="prom-a"
}

# B
http_requests_total{
  job="checkout", instance="checkout-1:8080",
  monitoring_cluster="checkout-prod-vn",
  prometheus_replica="prom-b"
}
~~~

These are **two observation sources of the same target**. Counter values and timestamps may also differ slightly due to scrape schedules. If an external query system is configured to **deduplicate by `prometheus_replica` within the same `monitoring_cluster`**, it can present a single logical series. However, **Prometheus itself does not know how those two external label sets should be deduplicated**.

### 7.2. Backend Note: There Is No Universal Dedup Flag

Systems such as **Thanos**, **Grafana Mimir**, and other HA-capable backends define **cluster/replica labels** and ingest/query policies differently. Some deduplicate at query time, while others accept HA streams and drop duplicates on the ingestion path or via equivalent mechanisms per configuration.

Therefore, never point to a Prometheus `external_labels` YAML snippet and claim **HA dedup is enabled**. Always check the **receiver/query configuration** of the exact product you operate.

For Grafana:

- **Datasource pointing directly to Prometheus A:** sees A's local data, typically without external labels as part of the original series.
- **Datasource pointing directly to Prometheus B:** same, from B.
- **Datasource pointing to a shared query backend:** may see `monitoring_cluster`, `prometheus_replica`, or a deduplicated result without the replica label, depending on the backend and query mode.

A `sum(rate(http_requests_total[5m]))` chart returning double the expected value when querying the shared backend is a sign to check **deduplication**, not a reason to add a divide-by-2 factor in PromQL.

### 7.3. Naming and Keeping Labels Stable

Choose semantically clear labels:

| Illustrative Label | Appropriate Scope | Notes |
|---|---|---|
| **monitoring_cluster** | Logical Prometheus cluster | Same value across replicas in one HA cluster |
| **prometheus_replica** | Individual Prometheus replica | Differs across replicas to distinguish; stable across restarts |
| **region** | Region of monitoring server or data source | Use only if it accurately describes exported data |
| **environment** | prod/staging/dev | Think twice if one server scrapes multiple environments |
| **tenant** | Backend partitioning key if required by design | Never treat as authorization; labels do not replace authentication |

Using a Pod UID as **prometheus_replica** that changes on every restart creates **churn in remote storage**. Use a stable replica identifier, such as a StatefulSet ordinal/name, when appropriate for the architecture.

Do not accidentally give two Prometheus instances **with different sources rather than HA replicas** the exact same external labels if the backend must distinguish them. Conversely, do not attach an overly specific **cluster** label that changes on every deployment, as historical data at the backend will fragment across identities.

## 8. Common Label Mistakes and Consequences

### 8.1. Using a Global External Label to Describe Multi-Environment Data

Suppose Prometheus A scrapes both **checkout-prod** and **checkout-staging**, yet sets:

~~~yaml
global:
  external_labels:
    environment: production
~~~

If staging series lack an **environment** label, exporting them externally appends **environment=production** to them as well. This is **semantically wrong labeling**.

Better approach: attach the workload **environment** label per target/job via discovery, and reserve global external labels to describe the **monitoring server/cluster** such as **monitoring_cluster** and **prometheus_replica**. Example:

~~~yaml
global:
  external_labels:
    monitoring_cluster: central-scrapers
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout-prod
    static_configs:
      - targets:
          - checkout-prod-1:8080
        labels:
          environment: production

  - job_name: checkout-staging
    static_configs:
      - targets:
          - checkout-staging-1:8080
        labels:
          environment: staging
~~~

When sent to an external backend, each series retains its accurate environment; `monitoring_cluster` describes where data was collected. Do not confuse the **Prometheus cluster** with the **application cluster** when one scraper serves multiple target groups.

### 8.2. Collisions Across Label Sources

Review this table:

| State | `external_labels` | Label on Local Series/Alert | When Exported Externally |
|---|---|---|---|
| Label missing | `cluster=prod` | No `cluster` | `cluster=prod` is added |
| Label exists and matches | `cluster=prod` | `cluster=prod` | Keeps `cluster=prod` |
| Label exists with different value | `cluster=prod` | `cluster=lab` | Keeps `cluster=lab` |
| Local series has label from target discovery | `region=vn-south` | `region=vn-north` | Keeps `region=vn-north` |
| Alert rule attached its own label | `team=platform` | `team=checkout` | Keeps `team=checkout` |
| `write_relabel_configs` runs after `external_labels` | `cluster=prod` | No `cluster` | After adding, relabel can still modify/drop it outbound |

If an external backend reports a missing expected label, do not inspect only **global.external_labels**; check whether local TSDB series already carried a colliding label or **write_relabel_configs** stripped/renamed it outbound.

### 8.3. Changing External Labels Leaves Local History Untouched, Yet Changes Backend Identity

Suppose before a rollout, Prometheus A sent:

~~~text
up{job="checkout",monitoring_cluster="prod-old",prometheus_replica="prom-a"}
~~~

After changing `external_labels` to **prod-new**, new samples are sent as:

~~~text
up{job="checkout",monitoring_cluster="prod-new",prometheus_replica="prom-a"}
~~~

The backend treats the two label sets as **two distinct series**. There is no automatic rewrite of all historical samples from **prod-old** to **prod-new**. Dashboards filtering by **monitoring_cluster="prod-old"** may stop showing new data, even while the local Prometheus scrapes cleanly.

Therefore, **plan label changes** like schema migrations:

1. Inventory label consumers: Grafana variables/panels, recording rules, alerts, retention policies, HA dedup, and backend authorization.
2. Determine whether changing label names/values creates new series or causes the backend to treat data as another cluster.
3. Update dashboards/rules in sync with the rollout; consider a transition window querying both old and new values.
4. Monitor ingestion, churn, and queries on the external backend immediately after the change.
5. Document the change and keep replica identifiers stable across subsequent restarts.

Do not blindly drop the replica label using **write_relabel_configs**: if the backend relies on it to distinguish HA scrape streams, dropping it can make both sources collide into one series, triggering backend-dependent duplicate/out-of-order handling and breaking deduplication.

### 8.4. Never Use External Labels as an "Access Control Substitute"

Labels like **tenant**, **team**, or **cluster** are metadata for identification and filtering. They do not provide authentication, authorization, or encryption. If a backend uses labels for tenant partitioning, the receiving system must still enforce real **tenant authentication and authorization**.

Never put **passwords**, **access tokens**, emails, PII, or user details into `external_labels`. They can be transmitted to remote storage, federation endpoints, and alerting systems.

### 8.5. Distinguishing From External URL

The Prometheus flag **--web.external-url** describes the public URL of the web UI, useful for building links in alerts. It is **completely different** from **global.external_labels**:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.external-url=https://prometheus.example.net/
~~~

Changing the web external URL does not add cluster/replica labels to samples; changing `external_labels` does not fix web links. Never treat the two features as interchangeable.

## 9. Pre-Production Design Checklist for external_labels

### 9.1. Scoping Questions

Before picking labels, answer:

- Does this Prometheus scrape **one or multiple application clusters/environments**?
- Will data go out via **remote write, federation, Alertmanager, or remote read**? Is there an extra query layer?
- How must **cluster** and **replica** be distinguished at the backend layer?
- Is this label set **unique where it must be unique** and **identical across HA sources that require dedup**?
- Could instrumentation or discovery already emit labels with the same names?
- Does the external backend have **HA dedup**, and which exact label names does it expect?
- Does Alertmanager need to **drop the replica label** from final alerts for deduplication?
- Do any dashboards or rules assume external labels exist in **local PromQL**?
- When a replica moves nodes/pods, does its identifier label **remain stable**?
- Is there a plan to update consumers when **changing an external label value**?

A label like **monitoring_cluster=prod** can make sense when the entire server monitors only production, yet is wrong if the same server scrapes multiple environments and that label was meant to describe workload origin. Define "source" clearly in your design.

### 9.2. Choosing Label Names and Values

Keep names **short, stable, clear, and consistent**. Label names must follow Prometheus naming rules. Avoid misusing `__`-prefixed internal labels, which are reserved for internal metadata/relabeling.

Suggested template:

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a
    monitoring_region: vn-south
~~~

If your backend specifically requires **cluster** and **replica**, follow your product's contract; **monitoring_cluster** and **prometheus_replica** above are illustrative. Choosing different names will not enable dedup when the backend is configured for other names.

Do not place dozens of dynamic fields into `external_labels`. Although external labels do not alter the local TSDB, frequently changing fields still cause churn at external receivers.

## 10. Validating Configuration and Proving Scope by Observation

Inspect **YAML formatting**, **actual local TSDB labels**, **federation payload labels**, **records in external backends**, and **dispatched alerts**. Checking only one layer leads to false conclusions.

### 10.1. Validating Configuration

Before applying changes on a running system:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool` checks the configuration according to the running version's capabilities; it does not verify that external backends received data, HA dedup labels are right, or local queries have external labels.

After applying configuration via your team's reload/restart workflow, inspect the **currently loaded** config in the UI under Status → Configuration or via the API:

~~~bash
curl -s http://localhost:9090/api/v1/status/config
~~~

**Protect access** to admin/status endpoints since configuration can expose sensitive infrastructure details and references. Never upload raw production configs to public tools for "debugging".

### 10.2. Comparing Local PromQL and Federation

**Step A — local:** on Prometheus A with external label **monitoring_cluster=production-vn**, query:

~~~promql
up{job="checkout"}
~~~

If the label exists only in `external_labels`, each series result will not show **monitoring_cluster**.

**Step B — query with the external label:**

~~~promql
up{job="checkout",monitoring_cluster="production-vn"}
~~~

May return empty on local Prometheus — this matches the design when local series lack that label.

**Step C — federation at the source:**

~~~bash
curl -G \
  --data-urlencode 'match[]=up{job="checkout"}' \
  http://localhost:9090/federate
~~~

Observe **monitoring_cluster=production-vn** and **prometheus_replica=prom-a** in the payload. Also test a series that already carried a colliding label from the start to verify the keep-local-value rule.

**Step D — receiving system:** if you have a higher-level Prometheus or query backend, query the corresponding metric there and inspect ingested labels. Do not treat a source federation response as proof that data definitely reached the final backend.

### 10.3. Checking Remote Write Without Confusing It With Scrape Errors

If local Prometheus has data while the external backend is missing it:

1. Verify targets scrape successfully (**up**, target status).
2. Inspect local metric names, **job/instance** labels, and actual **global.external_labels**.
3. Check whether **write_relabel_configs** filters or modifies labels.
4. Inspect remote write queues, send errors, backlog, and receiver health.
5. Query the external backend directly using the **expected cluster/replica labels**, and also query without filtering on those labels to spot collisions.
6. Compare counts from A and B before toggling dedup so you do not misread a doubled request rate.

A healthy local series **does not guarantee** remote write sent/delivered it or the backend indexed it successfully. Conversely, a backend missing a label does not prove the local TSDB recorded data incorrectly.

### 10.4. Testing HA Alerting

In a safe lab environment:

1. Configure two Prometheus servers A/B with the same **monitoring_cluster** and different **prometheus_replica** values.
2. Create an alerting rule identical in name and labels, and trigger it to fire against a test target.
3. Inspect the alerts in Alertmanager or the alerts API; check the final labels.
4. If the two alerts differ **only by `prometheus_replica`**, apply **alert_relabel_configs labeldrop** on both A and B per HA design.
5. Verify Alertmanager treats equivalent alerts as the same identity while still distinguishing incidents from **two different clusters**.
6. If A/B carry differing labels other than replica, check **source labels** and rules; do not strip arbitrary labels just to force deduplication.

Seeing an Alertmanager receive alerts from one running Prometheus does not prove HA/dedup works; test both **both replicas sending** and **one replica stopped**.

## 11. Troubleshooting by Symptom

| Symptom | Common Cause | Resolution |
|---|---|---|
| Local PromQL **up{monitoring_cluster="production-vn"}** is empty | `monitoring_cluster` is only an external label, absent from local TSDB | Query locally using actual labels; check federation/remote output |
| Backend data lacks **monitoring_cluster** | Config not loaded; write relabel dropped label; series had colliding label | Check active config, local labels, relabel order, payload/ingestion |
| Backend has wrong `monitoring_cluster` | Metric/target/rule already had that label and external did not overwrite | Standardize label ownership; fix upstream labels |
| Query on backend returns double traffic | Two replicas scraping without dedup | Check replica labels, dedup config, and query setup |
| Federating both A and B double-counts | Federation receives two HA series without dedup | Choose source/aggregation per architecture or use HA query layer |
| Identical alert appears twice | Final labels differ between the two alerts (usually replica) | Use `alert_relabel_configs` in proper scope while keeping incident-distinguishing labels |
| Wrong cluster on alert | Rule label overrode semantics or global label scoped incorrectly | Identify label owner, inspect full label set |
| Remote read returns empty while local query has data | Query-side external label filter mismatches backend | Check `filter_external_labels`, matchers, and remote data |
| Dashboards lose new data after changing external label | Backend sees a new series identity; panels still filter old label | Plan label migration, update dashboards and rules |
| Replica label changes on every restart | Unstable pod name/UID used | Use stable replica identifier to control churn |
| `honor_labels` set yet external label still does not overwrite | `honor_labels` only governs conflicts at scrape time | Remember external labels rule: only added when missing |
| Confused external URL with `external_labels` | Two options have completely different purposes | Keep `--web.external-url` and `global.external_labels` separate |

**Practical diagnostic sequence:** check *loaded config → actual local labels → outbound channel → channel relabel step → labels at receiver/query → impact on rules and Grafana*. This workflow prevents arbitrary label edits that cause mass series identity shifts in remote storage.

## 12. Hands-On Lab: One Metric, Four Perspectives

**Context:** the system has two HA Prometheus servers, a checkout app, a remote-write backend, an Alertmanager, and a Grafana dashboard. The goal is to understand external labels accurately at each point.

### 12.1. Preparing Lab Configuration

Configuration for **Prometheus A**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    monitoring_cluster: lab-checkout
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-1:8080"]

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

Configure **Prometheus B** identically to A for scrapes/rules/Alertmanager, except with **prometheus_replica: prom-b** and an **independent data directory/volume**. This is a hypothetical lab: the remote write backend is omitted because endpoints depend on your environment; add `remote_write` only if you have a compatible test receiver you are permitted to send data to.

### 12.2. Questions and Verification Tests

**Test 1 — local TSDB:** on A run:

~~~promql
up{job="checkout"}
~~~

Inspect the label set. Unless the series already received `monitoring_cluster` from the target, it will not appear in local PromQL. Then run:

~~~promql
up{monitoring_cluster="lab-checkout"}
~~~

If empty, explain **why this does not prove `external_labels` is broken**.

**Test 2 — federation:** call:

~~~bash
curl -G \
  --data-urlencode 'match[]=up{job="checkout"}' \
  http://prometheus-a:9090/federate
~~~

Compare labels with the local query. Note which labels were added on the federation path, and test a case where the target already carried a colliding label.

**Test 3 — remote write:** if you have a lab receiver, add `remote_write` config to A and B. On the backend:

- Confirm data carries **monitoring_cluster=lab-checkout**.
- Verify A and B are distinguished by **prometheus_replica**.
- Compute request rate with and without dedup configured where supported.
- Document which condition causes double-counting instead of mistaking it for real traffic.

**Test 4 — HA alerting:** trigger a scrape failure on checkout so both replicas alert. Inspect final alert labels after **alert_relabel_configs** and how Alertmanager groups/deduplicates them. Do not drop **monitoring_cluster**; it keeps monitoring clusters distinct.

**Test 5 — label collision:** create a lab series carrying **monitoring_cluster=some-other-cluster** right at the source. Observe through remote write/federation whether the same-named external label overwrites it. Expect the **existing label to be kept**, then examine label ownership setup.

**Test 6 — renaming source:** in the lab environment only, change **monitoring_cluster** on A, reload configuration, and inspect the new label on outbound data. On the remote backend, compare series identity before and after the change; do not assume history gets rewritten.

### 12.3. Self-Assessment Questions

1. **With `external_labels.cluster=prod`, why can local `up{cluster="prod"}` be empty?** Because external labels are not automatically added to locally stored series.
2. **Can remote write filter by external label `cluster`?** Yes, because `write_relabel_configs` runs after external labels are added on the outbound path.
3. **If an exporter already emits `cluster=staging` and `external_labels.cluster=prod`, what value goes out externally?** `cluster=staging` is kept, because the same-named label already exists.
4. **Does `honor_labels: true` make external labels overwrite source labels?** No. `honor_labels` resolves conflicts between scraped data labels and scrape-target labels; it does not alter `external_labels` rules.
5. **Are two Prometheus servers with different replica labels enough for HA dedup?** No. You also need backend/query support and configuration matching the exact label names and HA grouping.
6. **Which relabel step strips the replica label from alerts sent to Alertmanager?** `alerting.alert_relabel_configs`, after adding external labels.
7. **If you change external label `cluster`, might backend dashboards need updating?** Possibly yes, because the new series identity at the receiver may differ from historical series labels.
8. **Does remote read always ignore the querying side's external labels?** No. Depending on API/configuration, they can be used as matchers to filter data, and mismatches can yield empty results.

### 12.4. Completion Criteria

Learners are done when they can:

- State accurately the **scope of `global.external_labels`** and the **only add missing labels** rule.
- Demonstrate how **local TSDB/PromQL** differs from **remote write** and **federation** regarding visible labels.
- Distinguish **write_relabel_configs**, **metric_relabel_configs**, **alert_relabel_configs**, and **honor_labels**.
- Design stable **monitoring_cluster/replica** labels for two HA Prometheus servers and explain when backends need deduplication.
- Diagnose and fix colliding labels, mismatched remote read matchers, duplicate alerts, and dashboards missing data after label changes.
- Write a checklist to validate label changes before production rollout.

## Quick Takeaways

- **`external_labels` belongs in `global` and applies when communicating with external systems**, not as a way to attach labels to every series stored in the local TSDB.
- **Only added if the label does not already exist**; external labels do not overwrite same-named values on series/alerts.
- **Remote write adds external labels before `write_relabel_configs`**; **outbound alerts add them before `alert_relabel_configs`**.
- **Federation exports source labels at `/federate`**, while the receiver should use **`honor_labels: true`** to keep source-published labels. These are two distinct mechanisms.
- **Remote read can use external labels as matchers**, so mismatches can yield empty query results.
- **HA requires both replica labels and backend/query deduplication**, not just adding a YAML field.
- **Changing an outbound external label can alter series identity in external stores**; plan migrations across dashboards, alerts, retention, and receivers.

## References

1. [Prometheus – Configuration: global.external_labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): external label definition, scrape options, alert/write relabel order, and remote read options.
2. [Prometheus – Federation](https://prometheus.io/docs/prometheus/latest/federation/): `/federate` behavior and `honor_labels` examples.
3. [Prometheus – Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): how external labels affect remote read serving/querying.
4. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): labels, annotations, and `$externalLabels` in templates.
5. [Prometheus – Template reference](https://prometheus.io/docs/prometheus/latest/configuration/template_reference/): `$labels`, `$externalLabels`, and external URL variables.
6. [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): creating new series from evaluation results.
7. [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queues, memory, backlog, and operational conditions.
8. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query endpoints and inspecting loaded configuration.
