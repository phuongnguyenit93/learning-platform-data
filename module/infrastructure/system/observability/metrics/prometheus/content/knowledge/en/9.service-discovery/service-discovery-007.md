# Filtering Targets by Environment, Namespace, or Service Label in Prometheus

## 1. The Problem: Discovering Many Targets While Scraping Only the Right Ones

A Kubernetes cluster has namespaces `commerce`, `payments`, `development`, and `monitoring`. Among hundreds of Pods inside them, a Prometheus instance responsible for production should collect metrics only from workloads that have monitoring enabled, belong to the `production` environment, and run the `checkout` or `billing` services.

If Prometheus scrapes every target that service discovery finds, several issues arise:

- Accidentally collecting development/staging environments, giving production dashboards out-of-scope numbers.
- Scraping Pods without a `/metrics` endpoint, causing many `DOWN` targets and wasting resources.
- Collecting applications outside operational ownership, increasing scrape cost and TSDB series count.
- Duplicating targets or accidentally merging metrics across services, making alerting rules and recording rules hard to interpret.
- Picking the business HTTP port instead of the metrics exporter port.
- Pulling too much dynamic Kubernetes metadata into metric labels, increasing cardinality.

**Service discovery (SD)** helps Prometheus find scrapeable targets, while **target relabeling** is the essential layer to **keep or drop targets** based on environment, namespace, service label, and port metadata.

This lesson belongs to the *Service Discovery* chapter of the Prometheus operations module. The focus is designing **pre-scrape** filters, explaining application order, reading discovery labels, inspecting active/dropped targets, and building rules that operate safely.

### After This Lesson, You Can

1. Distinguish **discovered targets**, **active targets**, and **dropped targets**.
2. Identify metadata labels from Kubernetes discovery and regular labels provided by `static_configs` or `file_sd_configs`.
3. Use `relabel_configs` with `action: keep` or `action: drop` to filter by environment, namespace, application label, and port name.
4. Write logical **AND** conditions across multiple rules and **OR** inside regexes in the right places.
5. Use `namespaces.names` to scope Kubernetes discovery and understand how it differs from relabeling filters.
6. Retain necessary labels such as `env`, `namespace`, and `service` for PromQL queries while avoiding copying unnecessary metadata.
7. Diagnose missing targets, unscrapeable targets, duplicate targets, or misconfigured filters.
8. Estimate impacts on scrape cost, ingestion, cardinality, and alert quality.

## 2. Target Lifecycle and Filter Placement

```mermaid
flowchart TD
    A["scrape_configs: a job"] --> B["static_configs / file_sd_configs / kubernetes_sd_configs"]
    B --> C["Discovered targets: __address__, __meta_*, labels"]
    C --> D["relabel_configs in declared order"]
    D --> E{"keep / drop?"}
    E -->|"Drop"| F["Dropped target: not scraped"]
    E -->|"Keep"| G["Final target labels: job, instance, namespace, env, service"]
    G --> H["HTTP scrape /metrics"]
    H --> I["Merge target labels + exporter labels"]
    I --> J["metric_relabel_configs"]
    J --> K["TSDB → PromQL, Grafana, rules"]
```

Logical flow:

1. **Job definition:** An entry in `scrape_configs` sets `job_name`, scrape interval, timeout, and discovery source.
2. **Target discovery:** Static/file discovery or Kubernetes SD returns a list of endpoints along with descriptive info.
3. **Target relabeling:** Prometheus applies `relabel_configs` rules **in exact order**. A `keep` rule retains matching targets; `drop` removes matching targets.
4. **Target label finalization:** Surviving targets receive the labels used when scraping. Internal labels starting with `__` do not normally become metric labels after relabeling, except those with special internal semantics.
5. **Scrape and ingest:** Prometheus calls active endpoints, reads samples, applies `metric_relabel_configs`, and writes to TSDB.

**A target dropped in step 3 is never HTTP-scraped.** This is a major difference from metric relabeling: metric relabeling does not save network, response generation, and parsing costs for an already-scraped target.

Filters by namespace, environment, and service label usually belong in **target relabeling** because we want to select **which endpoints** to collect from, rather than discarding samples after collection.

## 3. Understanding Label Groups Used for Filtering

A target can carry several kinds of labels at discovery time.

| Label group | Example | Source | How is it used? |
| --- | --- | --- | --- |
| Internal target label | `__address__` | Discovery or static target | Holds initial/final connection address for scraping |
| Kubernetes metadata | `__meta_kubernetes_namespace` | Kubernetes SD | Filter/copy during target relabeling |
| Kubernetes Pod label | `__meta_kubernetes_pod_label_environment` | Pod's `environment` label | Filter `production`/`staging` |
| Kubernetes Pod label | `__meta_kubernetes_pod_label_app` | Pod's `app` label | Filter services like `checkout`/`billing` |
| Kubernetes port metadata | `__meta_kubernetes_pod_container_port_name` | Discovered container port name | Keep only the metrics endpoint |
| Regular labels | `env`, `service`, `team` | Static/file labels or relabeling | Used in PromQL after scraping |
| Job-generated label | `job` | `job_name`, may be relabeled | Distinguishes scrape groups |
| Address-generated label | `instance` | Usually final `__address__` if unset | Identifies a specific target |

### 3.1. `__meta_*` Metadata Exists Only During Target Relabeling

With Kubernetes discovery, Prometheus may receive:

```text
__address__="10.42.1.23:9090"
__meta_kubernetes_namespace="commerce"
__meta_kubernetes_pod_name="checkout-7c86cd4c89-abc12"
__meta_kubernetes_pod_label_environment="production"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_observability_scrape="true"
__meta_kubernetes_pod_container_port_name="metrics"
```

This is an **example of metadata on a discovered target**, not metrics emitted by an exporter at `/metrics`.

`__meta_*` labels are generated for target relabeling and are stripped from the target label set afterward unless copied. To query:

```promql
up{namespace="commerce",env="production",service="checkout"}
```

create `namespace`, `env`, and `service` from metadata using `replace` rules. Do not expect `__meta_kubernetes_namespace` to appear directly in TSDB.

### 3.2. Environment Is Not Default Kubernetes Metadata

Kubernetes always knows a Pod's namespace, but does not inherently know whether your business calls a workload `production` or `staging`. "Environment" may be organized via:

- Separate namespaces: `commerce-prod` and `commerce-staging`.
- Pod labels: `environment=production`.
- Namespace labels or deployment-system policies.
- A label attached in file/static discovery outside Kubernetes.

**You must establish a source of truth.** Never infer `production` from a Pod name or an unmanaged prefix. If filtering by a Pod label, Pods **must actually carry that label**.

## 4. How `keep`/`drop` and Regexes Work in `relabel_configs`

Typical structure:

```yaml
relabel_configs:
  - source_labels: [environment]
    action: keep
    regex: production
```

Prometheus performs:

1. Reads the values of labels in `source_labels`.
2. If there are multiple labels, joins values with `separator` (default `;`).
3. Matches the resulting string against `regex` (RE2 syntax).
4. With `action: keep`, **keeps only matching targets**; non-matching targets are dropped.
5. With `action: drop`, **drops matching targets**; non-matching targets are kept.

Relabeling regexes in Prometheus are **anchored at both ends** by default. Therefore `regex: production` matches `production` exactly, not `production-canary` or `preproduction`.

### 4.1. Filtering an Exact Single Value

```yaml
- source_labels: [environment]
  action: keep
  regex: production
```

Keeps only targets where `environment` exists and equals `production`.

### 4.2. Filtering One of Several Values (OR)

```yaml
- source_labels: [environment]
  action: keep
  regex: "(production|preproduction)"
```

This is **OR**: keeps targets whose environment is `production` **or** `preproduction`.

### 4.3. Combining Multiple Conditions (AND)

```yaml
- source_labels: [environment]
  action: keep
  regex: production

- source_labels: [service]
  action: keep
  regex: checkout
```

The two rules apply sequentially: only targets that are **both `production` and `checkout`** survive both rules. A later `keep` rule cannot "restore" a target already dropped by an earlier rule.

### 4.4. Filtering Related Pairs of Values

Suppose you only want:

- Namespace `commerce` with service `checkout`.
- Namespace `payments` with service `billing`.

You do not want `commerce/billing` or `payments/checkout`. Concatenate the two values and match **valid pairs**:

```yaml
- source_labels: [namespace, service]
  separator: ";"
  action: keep
  regex: "(commerce;checkout|payments;billing)"
```

Using two independent OR rules—"namespace is commerce or payments" and "service is checkout or billing"—would keep all four combinations. That is the difference between **OR within each dimension** and **a relational condition between two dimensions**.

### 4.5. How Should Missing Labels Be Handled?

If a source label does not exist, the value used when concatenating is normally an empty string. With `action: keep` and `regex: production`, a target **missing the label** fails to match and is dropped. This is usually desired when allowing scrapes only for explicitly labeled workloads.

If using a `drop` rule:

```yaml
- source_labels: [environment]
  action: drop
  regex: staging
```

a target missing the `environment` label **will not be dropped**. Therefore, for a requirement like "scrape only production," `keep production` is safer than merely `drop staging`, unless another mechanism already guarantees every source is classified.

## 5. Example 1: Filtering Environments with `static_configs`

First consider a static discovery source without Kubernetes dependencies.

```yaml
scrape_configs:
  - job_name: application-metrics
    scrape_interval: 30s
    static_configs:
      - targets:
          - "checkout-prod-01.internal:8080"
          - "checkout-prod-02.internal:8080"
        labels:
          environment: production
          service: checkout

      - targets:
          - "checkout-staging-01.internal:8080"
        labels:
          environment: staging
          service: checkout

      - targets:
          - "billing-prod-01.internal:8080"
        labels:
          environment: production
          service: billing

    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

      - source_labels: [service]
        action: keep
        regex: checkout
```

Outcome of the two consecutive rules:

| Target | environment | service | Outcome |
| --- | --- | --- | --- |
| `checkout-prod-01.internal:8080` | production | checkout | Kept |
| `checkout-prod-02.internal:8080` | production | checkout | Kept |
| `checkout-staging-01.internal:8080` | staging | checkout | Dropped by environment filter |
| `billing-prod-01.internal:8080` | production | billing | Dropped by service filter |

Kept targets can have labels:

```text
job="application-metrics"
instance="checkout-prod-01.internal:8080"
environment="production"
service="checkout"
```

Because `environment` and `service` are **regular labels** in `static_configs.labels`, they can already be used for filtering and will remain in the target's labelset unless removed or altered by another rule.

### 5.1. Avoid Creating a New Job per Instance

If instances share the same scrape policy, do not create a separate `job_name` for each machine. A single shared job with `service`, `environment`, and `instance` labels is better suited for service-level aggregation and per-instance drill-down.

If environments require different intervals, auth, or endpoints, splitting into separate jobs makes sense; however, job names and labels must remain consistent with dashboards/rules.

## 6. Example 2: Filtering Environment and Service with `file_sd_configs`

`file_sd_configs` lets Prometheus read target groups from JSON/YAML files without editing individual addresses in `prometheus.yml`. Target group label metadata is still available in target relabeling.

Scrape configuration:

```yaml
scrape_configs:
  - job_name: file-discovered-apps
    file_sd_configs:
      - files:
          - "/etc/prometheus/targets/apps.json"
        refresh_interval: 1m

    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

      - source_labels: [service]
        action: keep
        regex: "(checkout|billing)"
```

**Illustrative** content of `/etc/prometheus/targets/apps.json`:

```json
[
  {
    "targets": ["checkout-prod-01.internal:8080"],
    "labels": {
      "environment": "production",
      "service": "checkout",
      "team": "commerce"
    }
  },
  {
    "targets": ["checkout-dev-01.internal:8080"],
    "labels": {
      "environment": "development",
      "service": "checkout",
      "team": "commerce"
    }
  },
  {
    "targets": ["billing-prod-01.internal:8080"],
    "labels": {
      "environment": "production",
      "service": "billing",
      "team": "payments"
    }
  }
]
```

Both production targets belonging to checkout and billing are kept; the development target is dropped.

**Key takeaway:** file SD makes target lists dynamic via files, but does not inherently make file contents trustworthy. The file-generation workflow must validate labels, prevent duplicate targets, validate format, and restrict file write permissions. Prometheus watches file SD changes and updates targets when changes are detected; `refresh_interval` is part of periodic checking, not `scrape_interval`.

### 6.1. Using Internal `file_sd` Labels When Source Identification Is Needed

File SD can provide metadata about the source file for target relabeling (e.g., `__meta_filepath` per documentation and supported versions). Nevertheless, rely on explicit business labels such as `environment` and `service` managed by the file generator rather than inferring environment from paths or filenames.

## 7. Example 3: Filtering Kubernetes Pods by Namespace, Environment, and App

Suppose a cluster has many Pods. One Prometheus is responsible for scraping:

- Only namespaces `commerce` and `payments`.
- Only Pods with label `environment=production`.
- Only Pods with label `observability_scrape=true`.
- Only apps `checkout` or `billing`.
- Only the container port named `metrics`.
- Retain `namespace`, `env`, `service`, and `pod` labels for queries.

Here is an example **Pod discovery** configuration:

```yaml
scrape_configs:
  - job_name: kubernetes-app-pods
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics

    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - commerce
            - payments

    relabel_configs:
      # 1. Keep only production environment targets.
      - source_labels: [__meta_kubernetes_pod_label_environment]
        action: keep
        regex: production

      # 2. Pod must have metrics exposure enabled.
      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      # 3. Allow only permitted applications.
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: "(checkout|billing)"

      # 4. Select only the metrics port.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      # 5. Copy needed metadata into regular labels.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_label_environment]
        target_label: env

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

This configuration enables Prometheus discovery via the Kubernetes API, then filters targets before scraping. Internal `__meta_*` labels exist during relabeling; final `env` and `service` labels can be used in PromQL.

**Deployment prerequisites:** Pods must genuinely carry the Kubernetes labels named in the example, declare a container port named `metrics`, run an exporter listening on the discovered address/port, and Prometheus must have permission to read Pod objects via the Kubernetes API. If any assumption fails, targets may be dropped or scrapes may fail.

### 7.1. Which Pods Are Kept?

Suppose Kubernetes SD discovers these targets:

| Namespace | Pod label environment | Pod label app | observability_scrape | Port name | Outcome |
| --- | --- | --- | --- | --- | --- |
| commerce | production | checkout | true | metrics | Kept |
| commerce | staging | checkout | true | metrics | Dropped by environment |
| commerce | production | catalog | true | metrics | Dropped by app |
| payments | production | billing | true | metrics | Kept |
| payments | production | billing | false | metrics | Dropped by opt-in |
| payments | production | billing | true | http | Dropped by port name |
| development | production | checkout | true | metrics | Outside discovery namespace scope |

The last row differs from rows dropped by relabeling: because `namespaces.names` is scoped, the Pod in `development` is not included in the set supplied by Kubernetes SD for this job. For SD sources with upfront scoping, an object **that is not discovered** will not appear as a dropped target from target relabeling.

### 7.2. After Filtering, How Do `job` and `instance` Labels Form?

Suppose a kept Pod has the endpoint:

```text
10.42.1.23:9090
```

The target labelset can be:

```text
job="kubernetes-app-pods"
instance="10.42.1.23:9090"
namespace="commerce"
env="production"
service="checkout"
pod="checkout-7c86cd4c89-abc12"
```

`job` defaults to `job_name`. `instance` defaults to `__address__` after target relabeling if not explicitly set. `namespace`, `env`, `service`, and `pod` are copied from Kubernetes metadata.

**Note:** each Pod can produce multiple candidate targets across containers/ports described by Kubernetes discovery. The port-selection rule avoids accidentally scraping HTTP app, admin, or debug ports that do not expose metrics.

## 8. How Do Namespace Discovery Scoping and Target Relabeling Differ?

There are two common ways to restrict by namespace.

### 8.1. Scoping Directly at the Kubernetes SD Source

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [commerce, payments]
```

Kubernetes SD searches only objects in the configured namespaces. This narrows discovery scope, simplifies administration, and aligns with API access control if RBAC is designed accordingly.

### 8.2. Broad Discovery Followed by `keep` on Namespace

```yaml
kubernetes_sd_configs:
  - role: pod

relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: "(commerce|payments)"
```

This lets the source discover broadly and then drops non-matching targets during target relabeling. It is useful when flexible rules or combined conditions are needed, though it typically requires broader permissions and higher discovery volume.

| Criterion | Scoping with `namespaces.names` | `keep` via relabeling |
| --- | --- | --- |
| When limiting occurs | Right at the Kubernetes SD source | After Kubernetes SD returns targets |
| Can reduce watch/list scope? | Yes, depending on config and discovery mechanism | Does not reduce initial broad source discovery |
| Can combine with Pod labels? | Not a Pod label-filter mechanism | Yes, within the same `relabel_configs` |
| Out-of-scope targets shown in dropped targets? | Usually no, as they were never discovered | May appear as dropped targets, depending on UI/API |
| Relationship to RBAC | Must have permissions for listed namespaces | RBAC still governs what the Kubernetes API allows reading |

**Do not treat relabeling as an access-control mechanism.** Relabeling only decides whether to scrape an endpoint; it does not narrow Kubernetes API permissions granted to Prometheus.

## 9. Filtering by Kubernetes Service Labels

So far we filtered by the `app` label on **Pods**. However, "service label" can also mean a label placed directly on a Kubernetes **Service** object. These are two distinct kinds of metadata.

Example Kubernetes Service with:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: commerce
  labels:
    monitoring: enabled
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9090
      targetPort: metrics
```

A job with discovery `role: service` can use Service metadata:

```yaml
scrape_configs:
  - job_name: kubernetes-service-ports
    kubernetes_sd_configs:
      - role: service

    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        action: keep
        regex: commerce

      - source_labels: [__meta_kubernetes_service_label_monitoring]
        action: keep
        regex: enabled

      - source_labels: [__meta_kubernetes_service_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_service_name]
        target_label: service

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
```

Here `__meta_kubernetes_service_label_monitoring` and `__meta_kubernetes_service_name` belong to **Service** metadata. They are not automatically present under Pod discovery unless the corresponding info is part of Pod metadata exposed by that role.

### 9.1. Beware of Service VIPs and Per-Replica Metrics

Kubernetes `role: service` creates targets tied to Service addresses/ports. If a Service load-balances across multiple replicas, each scrape can land on a **different replica**. For per-process stateful counters, this can make data look like it resets or fluctuates erratically because Prometheus thinks it is observing a single logical target.

When you need accurate **per-replica** measurements, prefer Pod discovery or EndpointSlice/endpoint discovery with proper filtering and labels. When the target is a Service metrics endpoint genuinely providing stable aggregated data, scraping the Service address can be valid.

**Principle:** know whether a target represents **a single process/instance**, an aggregator endpoint, or a load-balanced Service before choosing a discovery mechanism. Do not treat roles as interchangeable merely because both have `service` in their names.

## 10. Combining Complex Conditions While Keeping Rules Readable

Consider four requirements:

1. Environment must be `production`.
2. Allowed namespaces are `commerce` or `payments`.
3. Service must be `checkout` or `billing`.
4. Scrape only when opt-in label `observability_scrape` equals `true`.

A clear filter set:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_environment]
    action: keep
    regex: production

  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: "(commerce|payments)"

  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: "(checkout|billing)"

  - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
    action: keep
    regex: "true"
```

Separate rules work well when each condition has an independent meaning, making them easy to read and debug.

### 10.1. Do Not Write Regexes Using Habits from Other Tools

Prometheus relabeling uses RE2 and matches the full string by default. Several patterns can be written simply:

| Intent | Suggested regex | Comment |
| --- | --- | --- |
| Production only | `production` | Matches one exact value |
| Production or staging | `(production|staging)` | OR of two values |
| Checkout or billing | `(checkout|billing)` | OR of two services |
| Any non-empty value | `.+` | Only when you truly want any present value |
| Contains substring `checkout` | `.*checkout.*` | Use only if substring matching is genuinely required |
| Namespace starting with `prod-` | `prod-.*` | Enforce naming conventions to avoid false positives |

Avoid overly broad regexes like `.*` for opt-in filters: it matches empty strings too, accidentally keeping targets missing the label. For a "production only" requirement, use an explicit allowlist rather than approximate matching.

### 10.2. Selecting Specific Namespace–Service Pairs

Suppose production only permits:

| Namespace | Valid service |
| --- | --- |
| commerce | checkout |
| payments | billing |

Rule:

```yaml
- source_labels:
    - __meta_kubernetes_namespace
    - __meta_kubernetes_pod_label_app
  separator: ";"
  action: keep
  regex: "(commerce;checkout|payments;billing)"
```

The joined value looks like `commerce;checkout` or `payments;billing`. Do not use two independent OR regexes when the intent is restricting to **specific pairs** rather than the Cartesian product of both lists.

### 10.3. Order of Filtering and Label Copying

You can place filters before copying metadata for readability, so only kept targets receive the output labels. However, if a later rule reads a label **created by an earlier rule**, ordering is mandatory.

Example:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_environment]
    target_label: env

  - source_labels: [env]
    action: keep
    regex: production
```

Swapping these two rules means `env` does not exist yet when `keep` runs (unless set by another source), so all targets could be dropped. Reading directly from `__meta_*` in filters keeps ordering simpler and less fragile.

## 11. Which Labels Should Be Kept After Filtering?

After selecting the right targets, typical labels needed for dashboards/alerts include:

| Output label | Source | Purpose |
| --- | --- | --- |
| `job` | `job_name` or relabeling | Identifies the scrape policy group |
| `instance` | Final `__address__` or chosen identifier | Drill-down to a specific target |
| `namespace` | `__meta_kubernetes_namespace` | Kubernetes scope breakdown |
| `env` | Pod `environment` label | Distinguishes production/staging when needed |
| `service` | Pod `app` label or role-appropriate Service metadata | Logical service grouping |
| `pod` | `__meta_kubernetes_pod_name` | Per-replica investigation |
| `team` (as needed) | Managed metadata | Dashboard/alert ownership |

Selective copy example:

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace

- source_labels: [__meta_kubernetes_pod_label_environment]
  target_label: env

- source_labels: [__meta_kubernetes_pod_label_app]
  target_label: service

- source_labels: [__meta_kubernetes_pod_name]
  target_label: pod
```

Avoid automatically copying every Pod label or annotation with a broad rule, as many labels contain deployment IDs, build SHAs, timestamps, config hashes, or high-cardinality data. Retain only dimensions operators genuinely query and have clear ownership for maintaining value sets.

### 11.1. Distinguishing Filter Labels from Stored Labels

A metadata label can **be used solely to decide whether to keep/drop a target** without appearing on every series. For instance, `observability_scrape=true` is an opt-in flag; there is usually no need to copy it as an `observability_scrape` label in TSDB since every kept target shares the same value.

Conversely, `namespace` and `service` are valuable for grouping data or routing alerts, making them worth storing.

### 11.2. When to Use `labelmap`?

`labelmap` can copy a group of discovery labels to regular labels using a regex over label names. However, copying all `__meta_kubernetes_pod_label_.*` pushes lots of metadata into TSDB.

In production, it is usually safer to create each needed label explicitly with `replace` as a deliberate allowlist. Use `labelmap` only after auditing possible Kubernetes labels and bounding cardinality.

## 12. Tricky Points in Kubernetes Discovery

Valid YAML does not guarantee targets will appear. Check metadata sources, roles, and Kubernetes API permissions as well.

### 12.1. Kubernetes API Permissions and RBAC

Kubernetes SD typically requires `get`, `list`, and `watch` permissions on objects matching the active role (such as pods, services, or endpointslices). If Prometheus's ServiceAccount lacks required permissions, discovery may return zero targets or log errors.

Scoping namespaces with `namespaces.names` does not automatically grant RBAC permissions. Access must be granted via Role/ClusterRole and RoleBinding/ClusterRoleBinding per your organizational model.

Design should follow **least privilege**: grant read access only to the resources, namespaces, and roles Prometheus actually needs. Target relabeling **is not** a security layer for restricting Kubernetes API reads.

### 12.2. Pod Labels Differ from Service Selectors

A Kubernetes Service uses `spec.selector` to pick Pods by label, but labels on the Service object and labels on Pods **are not a single unified label set**. For instance, a Service having `monitoring=enabled` does not mean every Pod behind it has Pod label `monitoring=enabled`.

If a job uses `role: pod` and filters by a Pod label, ensure the Pods themselves carry that label. To select based on Service labels, use a discovery role providing appropriate Service metadata or design a different discovery layer.

### 12.3. Normalized Label Names and `__meta_` Labels

Kubernetes label keys can contain dots or slashes, such as `app.kubernetes.io/name`. When Prometheus turns them into discovery labels, names are **normalized into valid Prometheus label names**.

Do not guess complex `__meta_*` names from label keys while troubleshooting. Open **Discovered Labels** for a target in Service Discovery or query the targets API to get the exact name for your running version.

The walkthrough uses simple labels `app`, `environment`, and `observability_scrape` so learners can clearly observe relationships.

### 12.4. Metrics Ports and Number of Targets per Pod

A Pod can declare multiple containers/ports. Kubernetes Pod discovery can create candidate targets per container port and corresponding metadata. The filter:

```yaml
- source_labels: [__meta_kubernetes_pod_container_port_name]
  action: keep
  regex: metrics
```

keeps targets whose container port is named `metrics`.

If an app omits the container port or uses another port name, expected targets can be dropped. Fix the manifest/exporter definition or design relabeling to build the right address and port; do not blindly remove the filter, or you may scrape the wrong port.

### 12.5. `Running` Phase Does Not Mean the Endpoint Is Ready

Filtering by Pod phase metadata fits some use cases, yet `Running` does not guarantee `/metrics` returns HTTP 200. If scraping fails, Prometheus records `up=0` for the active target. Distinguish between:

- **Target not selected**: no scrapes occur; usually no current `up` exists for that target.
- **Target selected yet endpoint fails**: active target exists with `up=0`.
- **Target selected, scrape healthy**: `up=1`, which does not guarantee all business logic is healthy.

Do not use filters to "hide" failing targets from dashboards unless that is an intentional policy. Dropping targets merely because they are unhealthy can silence `up==0` alerts instead of surfacing incidents.

## 13. Inspecting Active Targets and Dropped Targets

This is mandatory when designing filters. Do not look at a single PromQL query and conclude "there are no errors."

### 13.1. Checking Config Before Reloading

```bash
promtool check config /etc/prometheus/prometheus.yml
```

If `promtool` is not in `PATH`, invoke the binary by its actual path, such as `./promtool check config ./prometheus.yml`.

Config checking catches YAML mistakes and invalid relabeling rules. It **does not prove** Kubernetes API access works, metadata label values match, or endpoints scrape cleanly.

### 13.2. Inspecting from the Prometheus UI

In the Prometheus UI, check **Status → Targets** and **Service Discovery** (menu locations/names may vary by version). Compare:

- **Discovered labels**: metadata before target relabeling.
- **Target labels**: labels after relabeling on active targets.
- **Active targets**: targets kept that Prometheus will scrape.
- **Dropped targets**: targets discovered then removed by relabeling; displayed counts/details may be capped by configuration/version.
- **Last scrape / scrape error**: failure reason for active targets.

If a target appears in neither active nor dropped, inspect discovery source, namespace scope, RBAC, label selectors, and Kubernetes API state. The object may never have been discovered by Prometheus.

### 13.3. Using the Targets HTTP API

Example API query:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Depending on version and target type, the response provides fields like `activeTargets`, `droppedTargets`, `labels`, `discoveredLabels`, `scrapeUrl`, and `lastError`.

To inspect active targets only:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

To inspect dropped targets:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped'
```

Example questions when reviewing output:

1. Does `commerce/checkout` have `__meta_kubernetes_pod_label_environment="production"`?
2. Does discovery namespace scope include `commerce`?
3. Does the Pod carry `observability_scrape=true`?
4. Does the discovered endpoint have a port named `metrics`?
5. Which `keep` rule might have dropped this target?
6. For active targets, do `scrapeUrl` and `lastError` look right?

**Operational note:** in environments with many dropped targets, Prometheus may cap how many dropped objects are retained for display. Do not rely on the displayed dropped list as an exact inventory of every Pod in the cluster.

## 14. Verifying Results with PromQL

After filtering targets, PromQL verifies data is actually being scraped.

### 14.1. Viewing Active Target Status by Service

```promql
up{job="kubernetes-app-pods"}
```

Filter by namespace, service, and instance for investigation:

```promql
up{
  job="kubernetes-app-pods",
  namespace="commerce",
  service="checkout"
}
```

Each present `up` series normally corresponds to one target tracked by Prometheus at query time.

### 14.2. Counting Targets by Namespace and Service

```promql
count by (namespace, service) (
  up{job="kubernetes-app-pods"}
)
```

This expression counts all targets with an existing `up` series, **including targets that are DOWN (`up=0`)**. To count targets that scraped successfully:

```promql
count by (namespace, service) (
  up{job="kubernetes-app-pods"} == 1
)
```

Understand the difference between **selected** target count and **successfully scraped** target count.

### 14.3. Checking Whether Any Wrong Environment Slipped Through

```promql
count by (env) (
  up{job="kubernetes-app-pods"}
)
```

If the production filter works and every target has `env` copied, you should normally see only `env="production"`. However, this query sees only **kept** targets; it does not prove targets unreachable by discovery were handled properly.

You can run an active check:

```promql
count(
  up{
    job="kubernetes-app-pods",
    env!="production"
  }
)
```

If it returns a positive value, target labels contain targets not matching the desired environment (including cases missing `env`, per matcher semantics). When verifying filters, inspect configs and target status rather than relying on a single number.

### 14.4. Alerting When an Entire Group Disappears

```promql
absent(
  up{
    job="kubernetes-app-pods",
    namespace="commerce",
    service="checkout"
  }
)
```

This expression fires when **zero** `up` series match the specified group. However, if 5 replicas are expected and only 2 remain, `absent()` will not fire because targets still exist. When replica count guarantees matter, compare active target counts against an **expected inventory source** or independent Kubernetes metrics.

And remember: when a target is filtered out, it **does not automatically generate `up=0`**. Thus, `up == 0` alerts alone cannot detect overly aggressive filters or loss of an entire target group.

### 14.5. Aggregating Business Metrics After Filtering

Suppose the app exposes `http_requests_total`:

```promql
sum by (namespace, service) (
  rate(http_requests_total{
    job="kubernetes-app-pods"
  }[5m])
)
```

The `namespace/service` label set enables throughput aggregation without needing specific IPs or Pod names. That is the core value of copying the **right** metadata labels onto targets after filtering.

## 15. Performance and Cardinality: Where Do Filters Help?

A system has 1,000 Pods, but only 150 Pods belong to production, have monitoring enabled, and match the right app/port.

If scraping all 1,000 endpoints:

- Prometheus must issue far more HTTP requests.
- Exporters must build and transmit more samples.
- TSDB must process data from irrelevant environments.
- Series count, query cost, and remote write volume rise.

If target relabeling keeps only 150 endpoints, Prometheus **does not scrape** the 850 dropped endpoints, avoiding HTTP and ingestion work for them. Still, if Kubernetes SD discovers cluster-wide, Prometheus must receive and evaluate metadata before filtering. When appropriate, narrow namespace scope right at the SD source.

### 15.1. Filtering Does Not Replace Label Design

Even with only 150 Pods kept, a metric containing:

```text
http_requests_total{request_id="unique-for-every-request"}
```

can still explode series counts because `request_id` changes per request. Target filtering decides **which objects are collected**; label cardinality inside each endpoint remains a separate issue solved via instrumentation and metric design.

### 15.2. Estimating Scrape Load Changes

If a target returns an average of 500 samples per scrape on a 30-second interval:

```text
Before filter:
  1,000 targets × 500 samples / 30s
  ≈ 16,667 samples/second

After filter:
  150 targets × 500 samples / 30s
  = 2,500 samples/second
```

This is a theoretical calculation assuming successful scrapes, uniform sample counts per target, and excluding other self-generated metrics. The point is showing target reduction lowers **ingest** load, not promising a fixed savings percentage across every environment.

### 15.3. Do Not Use `drop` to Hide Exporter Errors

If a production Pod has a failing metrics endpoint, filtering it out of discovery removes the `up==0` signal for that failure. Filters should define **which objects belong in monitoring scope**, not "only currently healthy endpoints."

Investigate scrape errors via Targets, logs, and `up`; do not turn transient error symptoms into default target-exclusion criteria.

## 16. Common Configuration Mistakes and Fixes

| Symptom | Possible cause | How to investigate and fix |
| --- | --- | --- |
| No active targets despite Pods in cluster | `keep` reads missing metadata or regex is too strict | Inspect discovered labels, match exact `__meta_*` name/value |
| Staging targets are still scraped | Only `drop staging` used; other Pods lack environment label | Use `keep production` (explicit allowlist) |
| Right app targets, wrong namespace | Filter rule only checked app | Add namespace filter or `namespaces.names` |
| Over-filtered when adding two `keep` rules | Rules combine with AND, not OR | Put OR inside a single dimension's regex or list valid pairs |
| Wrong ports picked on the same Pod | Pod SD returns multiple candidate targets | Keep by `__meta_kubernetes_pod_container_port_name=metrics` |
| Service label does not match in Pod SD | Label is on the Kubernetes Service, not the Pod | Use metadata from the matching role or add needed Pod labels |
| Copied labels, yet `up{service="checkout"}` is empty | Copy rule after filter out of order, missing metadata, target not scraped | Inspect relabel chain, final labels, Targets, and unfiltered `up` |
| `up=1` yet counters seem to reset constantly when scraping Service | Service VIP load-balances across different replicas | Use per-instance Pod/EndpointSlice discovery or a real metrics aggregator |
| Target missing from dropped list | Object outside namespace discovery, blocked by RBAC, or UI dropped-target cap | Check SD source/Kubernetes API and logs |
| High CPU/ingest despite production filtering | Metrics still have high cardinality or scrape too fast | Inspect sample counts, labels, scrape interval, TSDB head series |
| Alert `up==0` does not report missing service | All targets dropped from discovery, no `up` series left | Add presence/expected-replica monitoring |
| After renaming label from `app` to `service`, dashboards lose data | Dashboard/rule matchers not updated | Audit recording/alerting rules, Grafana, and historical series |

### 16.1. Top-Down Verification Process

When a target fails to appear:

1. **Kubernetes API:** Does the Pod/Service exist, and does Prometheus have RBAC to read it?
2. **Discovery source:** Which `role` does the job use? Does `namespaces.names` include the target namespace?
3. **Metadata:** Is the `__meta_*` label name exact? Are `environment`, `app`, `observability_scrape`, and port name present?
4. **Relabeling:** Which `keep` rule dropped the target? Was AND/OR logic or rule order confused?
5. **Active target:** If kept, does `scrapeUrl` have the right port/path/TLS, and is there a scrape error?
6. **TSDB:** Is there an `up` series? Do `namespace`, `env`, and `service` labels appear?
7. **Dashboards/alerts:** Are query matchers too narrow or referencing outdated label names?

If `promtool check config` passes yet targets still vanish, do not assume the filter configuration is correct: valid syntax does not prove live metadata matches your filters.

## 17. Practice Exercise: Selecting the Right Production Pods Without Missing Services

### 17.1. Simulated Input Dataset

Suppose Kubernetes discovery supplies seven candidate targets:

| Target | namespace | environment | app | observability_scrape | port |
| --- | --- | --- | --- | --- | --- |
| A | commerce | production | checkout | true | metrics |
| B | commerce | production | checkout | true | http |
| C | commerce | staging | checkout | true | metrics |
| D | payments | production | billing | true | metrics |
| E | payments | production | billing | false | metrics |
| F | commerce | production | search | true | metrics |
| G | development | production | checkout | true | metrics |

Requirements:

- Only `commerce` and `payments`.
- Only `production`.
- Only `checkout` or `billing`.
- Only opt-in targets.
- Only the `metrics` port.

**Expected outcome:** A and D are kept. B is dropped by port; C by environment; E by opt-in; F by app; G is outside namespace scope.

### 17.2. Write the Configuration

Reference configuration:

```yaml
scrape_configs:
  - job_name: prod-business-apps
    scrape_interval: 30s
    scrape_timeout: 10s

    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [commerce, payments]

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_environment]
        action: keep
        regex: production

      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: "(checkout|billing)"

      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_label_environment]
        target_label: env

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Run `promtool check config`; verify RBAC and actual Pod labels before loading. After reloading, open Service Discovery/Targets to confirm A and D are active and relabel-filtered objects appear as dropped where displayed by the system.

### 17.3. Controlled Experiment

Perform on a test cluster or a namespace you are allowed to modify:

1. Ensure a Pod has all required labels and a `metrics` port. Verify it is active and `up=1` after a successful scrape.
2. Change the Pod label `environment` to `staging` via your deployment workflow. Observe the target leave active status in the production job.
3. Restore `environment=production` yet remove `observability_scrape`. Observe the allowlist rule drop the target.
4. Restore `observability_scrape=true` yet change `app` to a non-allowlisted value. Verify the target is dropped.
5. Check `count by (namespace, service)(up{job="prod-business-apps"})` and missing-service alerting conditions.
6. Restore manifests/labels after testing and confirm active target counts match inventory.

Do not run label-mutation experiments on production workloads serving live traffic without a change-control process.

### 17.4. Self-Assessment Questions

**Question 1.** A Pod has `environment=staging`, `app=checkout`. Will two rules `keep production` and `keep checkout` retain it?

*Answer:* No. Every `keep` rule must match; the logic is AND.

**Question 2.** Using `drop staging` when a Pod has no `environment` label: is that Pod kept or dropped?

*Answer:* With only that drop rule, a Pod without `environment` does not match `staging` and is therefore **kept**. To allow only production, use the allowlist `keep production`.

**Question 3.** What is the difference between `namespaces.names: [commerce]` and `keep` with `__meta_kubernetes_namespace=commerce`?

*Answer:* The former restricts scope right at the Kubernetes SD source; the latter drops targets after discovery. API/RBAC scope and dropped-target visibility can differ.

**Question 4.** Why can using `__meta_kubernetes_service_label_monitoring` inside Pod discovery empty all results?

*Answer:* That is Kubernetes Service metadata, not guaranteed to be supplied by the Pod role. Missing source labels evaluate to empty strings, failing the allowlist.

**Question 5.** Why do filtered-out targets not produce `up=0`?

*Answer:* Targets are dropped before scraping; Prometheus never runs an HTTP scrape and creates no current `up` series reflecting a scrape outcome for that target.

**Question 6.** To alert when service `checkout` expects 4 replicas yet only 2 active targets exist, is `absent(up{service="checkout"})` enough?

*Answer:* No. `absent` triggers only when zero matching series remain; you must compare against expected target counts using an inventory source or independent metric.

## 18. Key Points to Remember

- **Service discovery finds candidate targets; `relabel_configs` decides what to keep or drop before HTTP scraping.**
- `keep` retains only matching targets; `drop` removes matching targets. Consecutive `keep` rules form **AND** logic; use regex `(a|b)` for **OR** within one condition.
- Kubernetes namespaces can be restricted at the source with `namespaces.names` or during relabeling via `__meta_kubernetes_namespace`. Both differ in discovery and RBAC scope, even when yielding the same active targets.
- Pod labels `environment`, `app`, and `observability_scrape` become discovery labels such as `__meta_kubernetes_pod_label_environment`, `__meta_kubernetes_pod_label_app`, and `__meta_kubernetes_pod_label_observability_scrape`.
- **Pod labels differ from Service labels.** Choose the discovery role matching the metadata you need and the target you intend: per-replica Pod/endpoint or Service VIP.
- Filtering port `metrics` prevents scraping wrong ports, but works only when manifests declare the matching container port name.
- Selectively copy `namespace`, `env`, and `service` to regular labels to support PromQL, Grafana, and recording/alerting rules. Avoid bulk-copying metadata that causes high cardinality.
- Dropped targets **do not automatically get `up=0`**. To detect missing expected workloads, inspect discovery and/or reconcile against inventory rather than relying only on `up==0` alerts.
- Inspect **discovered labels**, **active/dropped targets**, `scrapeUrl`, `lastError`, and PromQL queries to verify filters. Syntactically valid config alone does not prove the right targets were selected.

### Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `relabel_configs`, `file_sd_configs`, and `kubernetes_sd_configs`.
- [Prometheus — Service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): Kubernetes roles and metadata labels.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `source_labels`, `regex`, `keep`, `drop`, `replace`.
- [Prometheus — HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): active/dropped targets and discovered labels.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): meaning of `job` and `instance` labels.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): choosing meaningful labels and bounding cardinality.
