# Distinguishing relabel_configs, metric_relabel_configs, and write_relabel_configs

In Prometheus, **relabeling** is the process of transforming, keeping, or dropping labels/objects using declarative rules. Three rule placement locations that are commonly confused are **relabel_configs**, **metric_relabel_configs**, and **write_relabel_configs**. They use a fairly similar set of actions, but **when they run, what objects they act on, and where data remains after being dropped are completely different**.

This lesson belongs to the **Relabeling** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Understanding the three types of relabeling helps operate the pipeline **service discovery → scrape → TSDB → PromQL/recording and alerting rules → remote write/Grafana**, while controlling cardinality, protecting data needed for alerting, and distinguishing missing-target issues from missing-metric issues.

**Key takeaways:**

- **relabel_configs:** processes **targets before scraping**; can keep/drop entire targets and change scrape address, scheme, path, and target labels.
- **metric_relabel_configs:** processes **samples from targets after scraping but before local TSDB ingestion**; can keep/drop metric samples or modify series labels, affecting local data.
- **write_relabel_configs:** processes **samples sent to a remote_write endpoint** after external labels are added; only modifies data on that outbound path and **does not alter the local TSDB**.

## 1. Diagram of the three relabeling positions

~~~mermaid
flowchart TB
  SD["Service discovery / static_configs"] --> T["Target metadata and internal labels"]
  T --> TR["relabel_configs"]
  TR -->|"keep"| SC["HTTP scrape /metrics"]
  TR -->|"drop"| DIS["Target dropped, no scrape performed"]
  SC --> PARSE["Read/parse samples and merge target labels"]
  PARSE --> MR["metric_relabel_configs"]
  MR -->|"keep"| TSDB[("Local TSDB + WAL")]
  MR -->|"drop"| NOLOCAL["Do not ingest dropped samples into TSDB"]
  TSDB --> QUERY["Local PromQL, Grafana, recording/alerting rules"]
  TSDB --> E["Add external_labels for remote path"]
  E --> WR["write_relabel_configs per remote_write"]
  WR -->|"keep"| R["Remote write receiver"]
  WR -->|"drop"| NOREMOTE["Do not send this sample to receiver"]
~~~

The diagram reflects the **logical flow**. Prometheus also has mechanisms such as scrape error handling, sample/label limits, rule evaluation, and remote write queues; they do not change the critical boundaries between the three relabeling types.

| Criterion | relabel_configs | metric_relabel_configs | write_relabel_configs |
|---|---|---|---|
| Where is it placed? | **scrape_configs[].relabel_configs** | **scrape_configs[].metric_relabel_configs** | **remote_write[].write_relabel_configs** |
| Object | Discovered target | Sample from scraped target metric | Sample selected for export via a remote write |
| Timing | **Before HTTP scrape** | **After scrape, before local TSDB** | **After external_labels, before sending remotely** |
| Can it use discovery labels **__meta_***? | **Yes**, at the appropriate discovery step | Usually **no**: __meta_ labels have already been dropped unless copied to regular labels | Does not automatically have __meta_ unless already converted to regular labels |
| What does dropping do? | Does not scrape the target | Does not store samples of the dropped metric in local TSDB | Does not send samples to that remote endpoint |
| Effect on auto-generated **up**? | If the target is dropped, it is not scraped so no up is generated for it | **Not used to filter auto-generated scrape series** such as up | Can filter up on the remote outbound path |
| Does local PromQL see the data? | Only from remaining targets | Only samples remaining after filtering | **Does not change** local data |
| Best used for | Discovery, target selection, modifying target address/labels | Dropping unneeded storage metrics, cleaning labels before ingest | Data delivery policies per backend/tenant |
| Remaining cost | Dropped targets incur no scrape/ingest cost | Exporter still builds payload and Prometheus still scrapes/parses | Prometheus still scrapes, ingests into TSDB, and runs local rules |

**Memory aid:** filter **which hosts are collected** = target relabel; filter **which samples are kept locally** = metric relabel; filter **which samples are sent out** = write relabel.

## 2. Foundations: structure of a relabel rule

A relabeling rule typically looks like:

~~~yaml
- source_labels: [job, environment]
  separator: ";"
  regex: "checkout;production"
  action: keep
~~~

Important fields:

| Field | Role |
|---|---|
| **source_labels** | List of label names whose values to read, in order |
| **separator** | String used to join source label values; default **;** |
| **regex** | RE2 regular expression matched against the joined string, typically **anchored to the entire string** |
| **action** | Action to perform; default **replace** |
| **target_label** | Target label for applicable actions, e.g. replace, hashmod, lowercase, uppercase |
| **replacement** | Replacement value, default **$1**, can reference capture groups |
| **modulus** | Divisor required for **hashmod** |

When a label name in **source_labels** does not exist, the value used for joining is typically an empty string. Rules are applied **in exact top-to-bottom configuration order**; later rules see the remaining result of earlier rules. With **keep** or **drop**, when the condition is met or not met depending on the action, the object may be dropped and not proceed further.

### 2.1. RE2 and the "full-string match" principle

Prometheus uses RE2 for relabel regexes. For common actions such as **keep**, **drop**, **replace**, **labelkeep**, and **labeldrop**, the expression is anchored to the **entire string**, unlike regex habits that search for substrings.

~~~yaml
# Keep exact production environment:
- source_labels: [environment]
  regex: production
  action: keep

# Match values containing "production" anywhere:
- source_labels: [environment]
  regex: ".*production.*"
  action: keep
~~~

Do not expect **regex: production** to match **nonproduction** or **production-canary**. Use **production|staging** when selecting one of two exact values. Use proper grouping and escaping when expressions are complex.

**RE2 does not support constructs like lookbehind or backreferences inside the pattern**. You can use capture groups in **replacement** with **$1**, **$2** syntax; that is not a backreference inside the pattern.

### 2.2. Example of replace and action ordering

~~~yaml
relabel_configs:
  - source_labels: [__address__]
    regex: "([^:]+):([0-9]+)"
    target_label: node
    replacement: "$1"
    action: replace

  - source_labels: [node]
    target_label: observed_node
    action: replace
~~~

With **__address__=checkout-1:8080**, the first rule creates **node=checkout-1**; the second rule creates **observed_node=checkout-1**. If the two rules are swapped, **observed_node** will receive a different value or no desired result because **node** has not been created yet.

The simple regex pattern above illustrates typical hostname:port format; do not apply it verbatim to parse IPv6 or every address format containing colons.

### 2.3. Key actions

| Action | Main effect | Example usage |
|---|---|---|
| **replace** | Create/modify a target label when regex matches | Convert discovery label into **namespace** |
| **keep** | Keep object if source string matches regex | Scrape production only |
| **drop** | Drop object if regex matches | Drop debug metrics or unwanted targets |
| **labelkeep** | Keep **label names** matching regex, remove others | Keep only an intentional set of labels, use with great care |
| **labeldrop** | Delete **label names** matching regex | Remove unneeded labels when it causes no collision |
| **labelmap** | Apply regex to **label names**, create new labels based on capture groups | Convert some __meta_kubernetes_* labels into regular labels |
| **hashmod** | Hash source values then take modulo | Deterministically shard targets across multiple servers |
| **lowercase**, **uppercase** | Normalize label values | Standardize region/team labels with consistent conventions |
| **keepequal**, **dropequal** | Compare joined source value against **target label value** | Keep/drop objects based on label equality |

Some actions like **keepequal/dropequal** have specific syntax constraints on allowed fields. When configuring, validate with **promtool** for your deployed Prometheus version instead of using an arbitrary YAML snippet.

**labeldrop/labelkeep operate on label names, not label values.** To drop metrics with **debug="true"**, normally use **drop** with **source_labels: [debug]**, not **labeldrop**. Deleting labels can cause two distinct series to collide in identity.

## 3. relabel_configs: selecting and modifying targets *before scraping*

Target relabeling is applied after service discovery provides targets and metadata, **before sending HTTP requests**. This is the right place to:

- Keep or drop entire targets by namespace, annotation, service, or environment.
- Select or rewrite scrape address **__address__**, scheme **__scheme__**, path **__metrics_path__**, and query params **__param_***.
- Convert internal discovery labels **__meta_*** into stable labels attached to time series.
- Attach target labels such as **service**, **team**, **cluster**, **namespace**, **pod**, after controlling value cardinality.
- Shard targets using hashmod if the system intentionally adopts a sharding model.

### 3.1. Internal metadata and its lifecycle

Before target relabeling, Prometheus uses several special labels:

| Label | Meaning |
|---|---|
| **__address__** | Target host:port address used for scraping |
| **__scheme__** | HTTP or HTTPS |
| **__metrics_path__** | Metrics endpoint path |
| **__param_xxx** | URL parameter value used for scraping |
| **__meta_...** | Metadata provided by the service discovery mechanism |
| **__tmp_...** | Temporary label naming convention to hold intermediate state during relabeling |
| **job** | Job name or configured target label |
| **instance** | Target identifying label; typically populated with scrape address if not explicitly set |

Labels starting with **__** are used internally. After target relabeling, internal labels not in the retained set **are dropped**; therefore **__meta_kubernetes_namespace** does not automatically appear in the local TSDB. If you want **namespace**, you must create a regular label before those internal labels disappear.

### 3.2. Selecting only production targets

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-prod-1:8080"]
        labels:
          environment: production
          service: checkout
      - targets: ["checkout-staging-1:8080"]
        labels:
          environment: staging
          service: checkout

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
~~~

Result:

- **checkout-prod-1:8080** remains in the target list and will be scraped.
- **checkout-staging-1:8080** is removed from the job's active targets by this rule, **no HTTP scrape** for the staging target.
- On this Prometheus instance, there will be no new **up** series for the dropped staging target because it is not scraped.

This is **not** a way to fetch metrics from staging and selectively discard samples. Once a target is dropped, you cannot observe metrics from that target in this job.

### 3.3. Using Kubernetes service discovery

Example configuration to scrape only pods annotated with **prometheus.io/scrape=true**, while turning metadata into regular labels:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
        action: replace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
        action: replace

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
        action: replace
~~~

The example assumes the Kubernetes cluster, RBAC permissions, and pod metrics ports are properly configured; discovery with **role: pod** can generate multiple targets across containers/ports. To avoid wrong or duplicate scrapes, a real system also needs port/annotation handling or clear target selection rules.

After relabeling, local series can carry **namespace**, **pod**, **app**, rather than the source **__meta_kubernetes_*** labels. Copying all pod labels with unrestricted **labelmap** can create excessive labels and cardinality; keep only labels that genuinely serve queries/alerts.

### 3.4. Changing the scrape address/path

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
    regex: "(/.+)"
    target_label: __metrics_path__
    replacement: "$1"
    action: replace
~~~

When an annotation declares a path like **/custom-metrics**, Prometheus uses that path. This rule does not change metric names or sample labels; it changes the **HTTP URL scraped**. To avoid introducing untrusted URLs into the scrape path, check whether annotations are controlled by trusted teams and maintain network/RBAC restrictions.

For the Blackbox Exporter model, **__param_target** and **__address__** are typically relabeled to turn the destination address into a probe parameter; this is still target relabeling, not metric relabeling.

### 3.5. Target sharding differs from high availability

If two Prometheus instances split targets in half, you can use:

~~~yaml
relabel_configs:
  - source_labels: [__address__]
    modulus: 2
    target_label: __tmp_shard
    action: hashmod

  - source_labels: [__tmp_shard]
    regex: "0"
    action: keep
~~~

The other Prometheus shard uses **regex: "1"**. Each target address is typically assigned to exactly one shard by hash. **This model splits load rather than providing redundancy**: if shard 0 fails, shard 0's targets will not automatically be scraped by shard 1.

If you need both sharding and HA, each shard needs its own standby replica or another mechanism meeting recovery objectives. Do not change the modulo value in production without accounting for target redistribution and series history impact.

### 3.6. Verification signs for target relabeling

In Prometheus UI **Status → Targets**:

- **Active targets** contains the retained targets and their final scrape URLs.
- **Dropped targets** may display dropped targets, depending on configuration for retaining dropped target info.
- Inspect **labels** and **discovered labels** to see source metadata and final labels.
- If a target was dropped, raising `sample_limit` or editing `metric_relabel_configs` **will not bring it back**; you must fix **relabel_configs/discovery**.

A target not scraped due to **target relabel** does not mean **up=0**. The **up=0** metric can only represent a target that was actually attempted for scraping and failed.

## 4. metric_relabel_configs: selecting samples *before local TSDB*

**metric_relabel_configs** runs after a target has been scraped and samples already carry scrape-assigned labels, but **before they are written to the local TSDB**. It is suitable when you still need to scrape the target and some of its metrics, but **do not want to store everything the exporter emits**.

Each rule applies to **samples provided by the target**; typically it **does not apply to Prometheus auto-generated scrape series** such as **up**, **scrape_duration_seconds**, **scrape_samples_scraped**. This is a critical debugging distinction: you can drop all application metrics in metric relabeling and still see **up=1** because the HTTP scrape succeeded.

### 4.1. Dropping an entire debug metric family

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-1:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

If the **/metrics** endpoint outputs:

~~~text
http_requests_total{route="/checkout"} 1530
debug_heap_objects{phase="temp"} 680
debug_experimental_latency_seconds{operation="x"} 0.42
~~~

then **http_requests_total** is kept, while samples with metric names starting with **debug_** are dropped **before writing to local TSDB**. Consequently, local PromQL, recording rules, alerting rules, and Grafana pointing directly to Prometheus can no longer query those two debug metrics.

Dropping metrics here **does not change the HTTP payload** emitted by the exporter. Prometheus still has to connect, receive, and parse the response before deciding not to store those samples.

### 4.2. Keeping only intentional metrics

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_requests_total|http_request_duration_seconds_(bucket|sum|count)"
    action: keep
~~~

This rule lets only metric names matching the list pass through. **Careful:** an overly narrow allowlist can accidentally drop new business metrics, error Counters, memory/GC metrics, and series required for alerting. It is only appropriate when the metric list is explicitly governed.

This is also an example of full-string regex matching. **http_request_duration_seconds_bucket** matches; **http_request_duration_seconds_created** does not match, and **http_request_duration_seconds** carrying native histogram samples does not match either. When client instrumentation changes metric types, the allowlist must be reviewed.

### 4.3. Assigning a new label to metric samples

~~~yaml
metric_relabel_configs:
  - source_labels: [status]
    regex: "5[0-9][0-9]"
    target_label: error_group
    replacement: server_error
    action: replace
~~~

For a sample with **status="503"**, the rule adds **error_group="server_error"**. Other samples not matching the regex remain unchanged.

However, the rule **does not delete the original status label**, so the series count does not necessarily decrease; it may even increase index/label cost. To control cardinality, design **status_class** directly in the application or create aggregated metrics via recording rules. Do not delete **status** after grouping if doing so causes multiple distinct samples to end up with **the same metric name and labelset within a single scrape**, leading to duplicate samples or incorrect semantics.

### 4.4. Should URL paths be normalized via metric relabeling?

Suppose an exporter emits:

~~~text
http_request_duration_seconds_count{path="/orders/1001"} 1
http_request_duration_seconds_count{path="/orders/1002"} 1
~~~

You could normalize paths into templates, but if both **path** values are rewritten to **/orders/{id}** right in metric relabeling, both transformed series can **collide on labels and timestamps** in the same scrape. Prometheus does not sum independent Counters during relabeling to merge them safely.

**Preferred direction:** the application/exporter should emit **route="/orders/{id}"** from the start and increment a single aggregated Counter. **metric_relabel_configs** is a label filtering/rewriting tool, **not a query engine** or metric aggregation mechanism.

### 4.5. Relationship with sample_limit, cardinality, and retention

- **sample_limit** of a scrape job is evaluated on samples **after metric relabeling**. For example, if an exporter returns 7,000 samples, metric relabeling drops 3,000, leaving 4,000; with **sample_limit=5000**, sample_limit alone is not exceeded.
- **body_size_limit** checks the HTTP response body after decompression; dropping samples in metric relabeling **does not reduce the HTTP size already transferred/read**.
- Dropping a metric from the local TSDB starting from a change **does not immediately erase prior history**; old series can remain within retention, though they stop receiving new samples.
- A job with millions of samples across many different targets can still exceed total TSDB capacity even if each target is individually under `sample_limit`.
- A label like **request_id** causing continuous series churn cannot be "cured" merely by increasing the scrape interval or raising `sample_limit`.

### 4.6. When *not* to use metric_relabel_configs?

Do not use it to:

- **Drop an entire target** from discovery (use `relabel_configs`).
- **Change the scrape endpoint URL** (modify **__address__**/**__metrics_path__** in target relabeling).
- **Hide a metric only from a remote backend** while local dashboards/alerts still need it (use `write_relabel_configs`).
- **Sum/merge histogram buckets or Counters across multiple labels** (design proper instrumentation, recording rules, and PromQL).
- **Modify metadata only on Alertmanager** (see `alert_relabel_configs`).

## 5. write_relabel_configs: filtering *specifically on the remote write path*

**write_relabel_configs** is declared **inside each remote_write entry**, running on samples prepared for sending to that endpoint **after external labels are added**. It does not touch samples stored in the local TSDB, does not change local PromQL results, and does not prevent local recording/alerting rules from using that data.

A Prometheus instance can have multiple `remote_write` endpoints. Each entry has its own `write_relabel_configs` list, so **the same local sample can be sent to backend A while not sent to backend B**.

### 5.1. Sending only certain metric families to an external backend

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*|internal_.*"
        action: drop
~~~

This example drops metrics starting with **debug_** or **internal_** from **the remote write stream above**, while they can still exist in the local TSDB if not previously dropped by metric relabeling.

The URL is only an example; a real backend requires a compatible endpoint, authentication, TLS, and remote write configuration. If remote write fails, local Prometheus can still scrape and query normally within its resource limits.

### 5.2. Filtering based on external_labels

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [monitoring_cluster]
        regex: production-vn
        action: keep
~~~

Because **external_labels are added before write_relabel_configs**, the rule can inspect **monitoring_cluster**. However, an external label **is only added if the sample does not already have a label with the same name**. If a local sample already carries **monitoring_cluster="staging"**, it is not overwritten by **production-vn**, and the **keep** rule will drop that sample.

Therefore, **local PromQL not seeing an external label** is not proof that `write_relabel_configs` cannot see it. These are two different stages.

### 5.3. One Prometheus, two remote endpoints with different policies

~~~yaml
remote_write:
  - url: https://metrics-platform.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

  - url: https://metrics-billing.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "business_transactions_total|business_revenue_total"
        action: keep
~~~

In this example:

- Backend **metrics-platform** receives samples except debug metrics.
- Backend **metrics-billing** receives only the two selected business metrics.
- **The local TSDB is not modified by these two remote filters**.
- If a metric was dropped by **metric_relabel_configs initially**, it **no longer exists in the local TSDB** for any normal remote write path to export.

Note the distinction between **data policy** and **access control**: filtering by metric name does not replace backend security/authentication. Financial/PII metrics require stronger controls than regex filtering alone.

### 5.4. Modifying labels at remote can create collisions

For example:

~~~yaml
write_relabel_configs:
  - regex: "prometheus_replica"
    action: labeldrop
~~~

If two HA Prometheus instances scrape the same target and both send to one storage backend while both drop the replica label on the outbound path, the backend may receive **two distinct streams of samples carrying the same name/labels**, causing duplicate or out-of-order errors depending on how the backend ingests data. Drop the replica label only when the backend is specifically designed to handle HA that way.

**Principle:** in a remote backend, **cluster/replica** labels are part of the data identification contract. HA deduplication must match the mechanism of Thanos, Grafana Mimir, or the chosen backend; **write_relabel_configs is not arithmetic merging**.

### 5.5. write relabel does not reduce application or TSDB load

Suppose an exporter returns 10,000 samples, the local TSDB retains all 10,000, but `write_relabel_configs` sends only 2,000:

- The exporter still builds **10,000 samples**.
- The HTTP scrape still receives and parses **10,000 samples**.
- The local TSDB still stores **10,000 samples** (barring other filtering steps).
- Only the corresponding remote backend receives roughly **2,000 samples**.

If the goal is to reduce local TSDB RAM/disk, you must reduce series at the source, adjust target scope, or use appropriate `metric_relabel_configs`. Write relabeling alone cannot solve that.

## 6. A combined example with all three rule sets

Suppose Prometheus A scrapes two checkout targets with different `environment` labels. Only production targets are scraped; debug metrics are excluded from the TSDB; however, the internal metric **checkout_internal_cache_items** is kept locally for investigation and not sent remotely.

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    monitoring_cluster: prod-observability
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-prod-1:8080"]
        labels:
          environment: production
          service: checkout
      - targets: ["checkout-staging-1:8080"]
        labels:
          environment: staging
          service: checkout

    # Only production targets perform HTTP scrape.
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

    # Only debug samples are excluded from local TSDB.
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    # Remaining local TSDB samples are selected for sending.
    # External labels have already been added by this step.
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_internal_.*"
        action: drop
~~~

### 6.1. Tracing data across the three stages

Suppose the production target exposes the following metrics (and the exporter responds validly):

~~~text
checkout_requests_total{route="/checkout"} 200
checkout_internal_cache_items 11
debug_request_detail{label="x"} 1
~~~

| Object | Target relabel | Metric relabel | Local TSDB | Write relabel / remote |
|---|---|---|---|---|
| **checkout-staging-1:8080** | **Dropped**, not scraped | Does not run for this target | No samples from this job | No samples |
| **checkout_requests_total** production | Target kept | Sample kept | **Present** | **Sent** with external labels if no conflict |
| **checkout_internal_cache_items** production | Target kept | Sample kept | **Present** | **Not sent** due to checkout_internal_.* |
| **debug_request_detail** production | Target kept | **Dropped** | **Not ingested** | **No remaining source to send** |
| **up of production target** | Target kept | Metric relabel does not drop up | **Present** if scrape ran | Can be sent, because current write regex does not drop up |

### 6.2. Different observations between local and remote

**On local Prometheus A:**

~~~promql
checkout_internal_cache_items{job="checkout-api"}
~~~

Can return data because the metric is kept locally.

~~~promql
debug_request_detail{job="checkout-api"}
~~~

Empty for new samples because it was filtered out before local TSDB, although old history may remain within retention if the policy was changed mid-stream.

~~~promql
checkout_requests_total{monitoring_cluster="prod-observability"}
~~~

May be empty on the local TSDB if **monitoring_cluster** is only configured in `global.external_labels`, not as a local label.

**On the remote backend:** **checkout_requests_total** can be queried with **monitoring_cluster** and **prometheus_replica**; **checkout_internal_cache_items** will not have new samples from the outbound path above. If the backend has other sources or historical data from before the rule change, some older or external samples may still be visible.

### 6.3. What if we move the drop position?

Suppose you move the **checkout_internal_.* action: drop** rule from `write_relabel_configs` to `metric_relabel_configs`:

- The internal metric will **no longer be written to the local TSDB**.
- Local dashboards/rules needing that metric will receive no new samples.
- Remote will also receive no new samples.
- Local TSDB storage decreases compared to dropping only at remote, though the exporter still sends this metric in the scrape payload.

If you move it to `relabel_configs` with a regex on **__name__**, the rule will not do what you want because **the target has not been scraped yet**, so individual metric **__name__** labels do not exist yet. Target relabel cannot decide to drop a specific metric family based on content not yet fetched.

## 7. Ordering, regexes, and labels determine actual outcomes

### 7.1. Same action names, not interchangeable at will

Even though all three use **drop** and **keep**, they cannot be swapped arbitrarily:

| Operational requirement | Which step to use? | Reason |
|---|---|---|
| Do not scrape any pod in the dev namespace | **relabel_configs** | Drops the entire target before the HTTP request |
| Still scrape the pod, but do not store debug metrics in local TSDB | **metric_relabel_configs** | Selects samples after HTTP scrape, before ingestion |
| Keep internal metrics for local Grafana, do not send to remote storage | **write_relabel_configs** | Filters only the outbound copy of data |
| Change /metrics endpoint to /custom-metrics | **relabel_configs** | Controls the target's **__metrics_path__** label |
| Attach namespace from Kubernetes discovery as a label on all target metrics | **relabel_configs** | Converts __meta_ to a regular label before it is dropped |
| Drop series labeled debug_mode=true from local TSDB | **metric_relabel_configs** | Decides on already-scraped samples |
| Export only metrics of the production cluster to backend A | **write_relabel_configs** | Checks external label after it is added |
| Drop replica label on alerts sent to Alertmanager | **alert_relabel_configs** | Alerting path, separate from the main three groups |

### 7.2. Rule for joining source_labels

~~~yaml
- source_labels: [environment, team]
  separator: ";"
  regex: "production;payments"
  action: keep
~~~

With **environment=production**, **team=payments**, the source string is **production;payments** and the rule keeps the object.

If **team** is missing, the string becomes **production;**, which **does not match**. If you swap the order of `source_labels`, the string is **payments;production**, which also does not match. Missing `source_labels` on a sample or target can cause unexpected drops.

### 7.3. A keep rule followed by a drop rule

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "checkout_.*"
    action: keep

  - source_labels: [route]
    regex: "/health"
    action: drop
~~~

The first step keeps only metric names starting with **checkout_**. The second step drops samples with **route="/health"**. A sample dropped in the first step cannot be "recovered" by a subsequent rule. Placing **keep** in a later step to discard everything non-matching requires deliberate testing of ordering and results.

### 7.4. labeldrop can cause duplicates

Suppose input samples are:

~~~text
checkout_requests_total{route="/pay",status="200"} 100
checkout_requests_total{route="/pay",status="201"} 50
~~~

Applying:

~~~yaml
metric_relabel_configs:
  - regex: status
    action: labeldrop
~~~

both become:

~~~text
checkout_requests_total{route="/pay"} 100
checkout_requests_total{route="/pay"} 50
~~~

**This is not addition yielding 150.** Two samples with the same identity after relabeling produce duplicate/invalid data rather than a valid total Counter. If you need a total per route, use:

~~~promql
sum by (route) (
  rate(checkout_requests_total[5m])
)
~~~

or instrument an aggregated Counter from the start. Use **labeldrop** only when guaranteed not to cause harmful collisions among otherwise distinct series.

## 8. Resource costs and scope limits

Relabeling helps reduce load, but you must be clear about the objective: reducing **HTTP scrapes**, **samples ingested into local TSDB**, **RAM/WAL** usage, or samples **sent remotely**.

### 8.1. Quantitative example

Suppose 200 targets, each emitting 1,500 samples every 15 seconds:

~~~text
No filtering:
200 × 1,500 / 15 = 20,000 samples/second local

Metric relabel drops 300 samples/target:
200 × (1,500 - 300) / 15 = 16,000 samples/second local

Write relabel sends only half of what was kept locally:
16,000 / 2 = 8,000 samples/second sent to remote endpoint
~~~

This is an estimate assuming all targets scrape successfully, excluding auto-generated series, recording rules, sparse samples, or native histograms. Points to remember:

- **metric_relabel_configs** reduces local samples and can lower TSDB/WAL/remote costs; **the exporter still builds the full initial payload**.
- **write_relabel_configs** reduces the remote stream, while **local still ingests 16,000 samples/second** in the example.
- **relabel_configs** dropping 50 targets stops HTTP scrapes to those targets; it reduces costs while simultaneously **losing visibility** into them in this job.

You cannot move a rule from write relabel to metric relabel just to save more if local Grafana or alerts still require those samples.

### 8.2. Distinguishing from scrape limits

**sample_limit** is evaluated on samples after metric relabeling for a target/scrape. However, **body_size_limit** checks the decompressed HTTP response body. An exporter returning a 12 MB response, even if metric relabel drops nearly all samples, can still be blocked by **body_size_limit=8MB** because the response must be read before metric filtering.

**label_limit**, **label_name_length_limit**, and **label_value_length_limit** also protect label structure, and do not limit total distinct series across Prometheus. A short `request_id` label with millions of values still creates **series churn**. Fixing metric instrumentation and controlling labels at the source is generally better than adding many relabel rules.

### 8.3. HA Prometheus and cardinality

Two HA Prometheus servers with identical target/metric relabeling can scrape the same data set, each writing its own TSDB. For the two replicas to stand in for each other during failures, verify consistency of filtering rules, limits, and discovery.

External labels such as **monitoring_cluster** and **prometheus_replica** help the backend distinguish sources; write relabel does not automatically **deduplicate** streams A/B. An aggregated query without HA deduplication can double-count traffic. Frequently changing labels like pod UID or deployment ID can cause churn in remote storage, even when local metric names are stable.

## 9. Runbook: missing targets, missing metrics, or missing remote data?

| Symptom | First suspect | Check |
|---|---|---|
| Target missing from Active targets | Discovery, **relabel_configs** | Status → Targets: check discovered labels, dropped targets, keep/drop |
| Target present but **up=0** | HTTP, timeout, parse, scrape limit | Check Last Error and scrape URL |
| Target **up=1** but metric X missing locally | Exporter not emitting X or **metric_relabel_configs** dropped it | Compare /metrics and local PromQL; check regex |
| Wrong scrape URL | **relabel_configs** modifying **__address__**, **__scheme__**, **__metrics_path__** | Check final URL in Targets |
| Metric exists locally but missing remotely | **write_relabel_configs**, queue, or receiver | Check remote labels and remote write status |
| Backend shows wrong cluster label | Label collision with **external_labels** | Check source label; external does not overwrite existing labels |
| Remote query double-counts traffic | Both replicas sending without deduplication | Check replica labels and backend HA setup |
| Duplicate samples after **labeldrop** | Two series collapsed into the same labelset | Fix label schema, do not treat relabel as aggregation |
| All data disappeared after **keep** | Non-matching regex or missing `source_labels` | Join source string, check RE2 full match |
| Alerts stopped firing after dropping local metric | Recording/alerting rules depend on dropped series | Check rules and roll back change |
| Dropped replica label in write relabel, alerts still duplicate | Alerting uses separate **alert_relabel_configs** | Check final label set in Alertmanager |

### 9.1. Safe investigation procedure

1. Verify whether the target was **discovered** or dropped before scraping.
2. Check **up**, scrape errors, endpoint, scheme/path, and **scrape_samples_scraped**.
3. Compare the specific metric at the **/metrics** endpoint against local PromQL.
4. Check **metric_relabel_configs**, regexes, and rule ordering if missing locally.
5. Check whether dashboards and recording/alerting rules still have sufficient data after filtering.
6. If missing only in the backend, check **external_labels**, **write_relabel_configs**, remote write queue, and receiver.
7. For HA, verify both sources have identical semantics and backend deduplication is configured properly.

Do not edit **write_relabel_configs** to rescue a metric already dropped earlier by `metric_relabel_configs`. Do not edit **metric_relabel_configs** when a target is missing due to a **keep** rule at the discovery stage.

### 9.2. Verification PromQL

**Healthy targets:**

~~~promql
up{job="checkout-api"}
~~~

**Samples before metric relabeling:**

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

**Samples after metric relabeling:**

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

**Number of series with instant data for a metric:**

~~~promql
count(checkout_requests_total{job="checkout-api"})
~~~

**Rate of new series creation in head:**

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

The metrics **scrape_samples_scraped** and **scrape_samples_post_metric_relabeling** are per-scrape gauges, not Counters of samples/second. They should not be passed directly into **rate()** to estimate ingestion speed. Inspect dedicated TSDB metrics or the TSDB status API to investigate cardinality.

## 10. Configuration verification and rollout

### 10.1. Validating YAML and loaded configuration

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

This command catches many configuration errors, but **does not prove the regex will keep the intended targets**. A YAML-valid `keep` rule can still drop all targets.

When the configuration is applied in an accessible environment, check:

~~~bash
curl -s 'http://localhost:9090/api/v1/targets?state=any'
curl -s 'http://localhost:9090/api/v1/status/config'
~~~

These endpoints return infrastructure data; restrict access appropriately. In the Targets UI, observe **Active/Dropped targets**, discovered labels, and relabeled URLs. The number of dropped targets displayed may be capped by retention settings and may not necessarily list every target ever dropped.

### 10.2. Testing regexes across multiple cases

~~~yaml
# Keep exact production only:
- source_labels: [environment]
  regex: production
  action: keep

# Keep production or staging:
- source_labels: [environment]
  regex: "production|staging"
  action: keep

# Drop metric names starting with debug_:
- source_labels: [__name__]
  regex: "debug_.*"
  action: drop
~~~

If the `environment` label is missing, a `keep` rule requiring exact `production` will drop that object. If you need a safe default, explicitly decide **whether to keep or drop when a label is missing** rather than assuming the label always exists.

### 10.3. Canary and rollback

To avoid losing production metrics:

1. Document the target counts and metric families that must be kept, especially metrics used for alerts.
2. Test on a small group of targets or a canary Prometheus instance.
3. Compare **Active targets**, **up**, pre/post metric relabel sample counts, and **head series**.
4. If using remote write, verify actual metrics/labels at the backend and outbound backlog.
5. Check recording rules, alerting rules, and Grafana panels.
6. Roll back the filter if critical metrics are affected; do not delete TSDB/WAL to fix bad relabeling.
7. When changing identifying labels like `cluster/replica`, plan query/rule migrations on the external backend since series identity may change.

## 11. Practice exercise: predicting data across three stages

### 11.1. Problem

Given three targets:

| Target | Environment | Metrics |
|---|---|---|
| checkout-prod-1:8080 | production | checkout_requests_total, checkout_cache_items, debug_trace_samples |
| checkout-prod-2:8080 | production | checkout_requests_total, checkout_cache_items |
| checkout-stage-1:8080 | staging | checkout_requests_total, debug_trace_samples |

Requirements: **scrape production only**, **do not store debug locally**, **keep cache locally**, **send only requests_total remotely**, and include external labels for cluster/replica.

### 11.2. Solution configuration

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: checkout-prod
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-prod-1:8080", "checkout-prod-2:8080"]
        labels:
          environment: production
      - targets: ["checkout-stage-1:8080"]
        labels:
          environment: staging

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: checkout_requests_total
        action: keep
~~~

The hostnames and remote endpoint are illustrative; replace them with an accessible lab environment and appropriate TLS/authentication configuration.

### 11.3. Verification answers

**One:** How many targets are scraped? **Two** production targets; staging is dropped before HTTP scrape.

**Two:** Is the debug metric in the local TSDB? **No new samples** after the drop rule; any prior history before the change still follows retention.

**Three:** Can `checkout_cache_items` be used for local Grafana? **Yes**, because the metric is kept in the local TSDB.

**Four:** Is `checkout_cache_items` sent remotely? **No**, because remote write keeps only `checkout_requests_total`.

**Five:** Do external labels make local queries carry `monitoring_cluster`? **Not automatically**, unless the label already existed from the source/target/rule.

**Six:** Does `checkout_requests_total` sent remotely have the external labels? **Yes if those label names were missing**, because external labels are added before write relabeling.

**Seven:** What if you move the debug filter from metric relabel to write relabel? Debug can exist locally; it is not sent remotely per that endpoint's rule. In this exercise, remote **keep** retains only `checkout_requests_total`, so other metrics are still excluded on the outbound path.

**Eight:** If you move `keep production` into `metric_relabel_configs`, is staging HTTP-scraped? **Yes**, and auto-generated series such as **up** can still exist; only exporter samples are filtered before TSDB.

**Nine:** Can you use `labeldrop` to add two Counters differing only by `status` into one total Counter? **No**. Relabel does not sum values; use instrumentation or PromQL aggregation.

**Ten:** Does adding a `replica` label automatically enable HA deduplication? **No**, the backend/query layer must be configured to recognize replicas.

### 11.4. Practical verification steps

1. Run a test exporter with at least one metric in each group.
2. Run Prometheus without relabeling and record targets and metrics.
3. Add target relabeling, inspect Active/Dropped targets.
4. Add metric relabeling, compare **scrape_samples_scraped** with **scrape_samples_post_metric_relabeling** and local metrics.
5. Add remote write in a test environment, verify metrics kept locally but filtered at the backend.
6. Intentionally change the `production` regex to a non-matching value and verify targets are dropped; roll back.
7. Test a label set prone to collisions when using `labeldrop` to illustrate why it is not aggregation.
8. Confirm dashboards/alerts do not lose critical metrics after restoring the configuration.

## 12. Checklist and conclusion

Before approving a relabeling change, check:

- [ ] Is the target goal **target**, **local sample**, or **remote sample**?
- [ ] Does the source label exist at **the right stage** (**__meta_*** before scrape or **__name__** after scrape)?
- [ ] Does the RE2 regex match the entire string as intended? Should you use **keep** or **drop**?
- [ ] Do sequential rules depend on the output of earlier rules?
- [ ] Is there any risk of **labeldrop/labelkeep** creating duplicate series?
- [ ] Are dropped metrics used by alerts, recording rules, or Grafana?
- [ ] Are external labels and backend HA deduplication configured consistently?
- [ ] Have `sample_limit`/`body_size_limit` thresholds and cardinality budgets been measured and verified?
- [ ] Are canary testing, live config readback, runbook, and rollback ready?

**Key takeaways to remember:**

- **relabel_configs** determines **which targets are scraped** and their scrape URLs/target labels.
- **metric_relabel_configs** determines **which samples are stored in the local TSDB**.
- **write_relabel_configs** determines **which samples are sent to a remote_write endpoint** after external labels.
- All three share similar syntax, but **moving a rule's position can turn a remote data change into local data loss or stop scraping targets entirely**.
- Address cardinality in instrumentation and service discovery rather than abusing `labeldrop` and causing collisions.
- Verify via the Targets UI, local PromQL, and external backend queries to know precisely where data was modified.

**Completion criteria:** learners can classify the three relabel types, trace the impact flow of a YAML file, test real target/metric/remote pipelines, calculate basic resource costs, and troubleshoot missing targets, missing metrics, or missing remote data without impacting other layers.

## References

1. [Prometheus – Configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `source_labels`, `separator`, `regex`, and actions.
2. [Prometheus – Configuration: scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): `relabel_configs`, `metric_relabel_configs`, discovery, and scrape limits.
3. [Prometheus – Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write): `write_relabel_configs` and external labels.
4. [Prometheus – Federation](https://prometheus.io/docs/prometheus/latest/federation/): preserving labels when pulling data from another Prometheus.
5. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): metric naming, labels, and cardinality.
6. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): limiting overly expensive metrics/labels.
7. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, and retention.
8. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): targets API and config/TSDB status.
9. [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): throughput and backlog when sending samples.
