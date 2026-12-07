# source_labels, separator, regex, replacement, and target_label

In a Prometheus system, service discovery might return a target with the label <code>__meta_kubernetes_pod_label_app="checkout"</code>, while dashboards and alerting rules require a stable label <code>service="checkout"</code>. How do you transfer information from a source label to a target label? Why does a rule that looks valid still fail to set a label, or accidentally make all targets disappear from the scrape list?

Those are the problems addressed by **relabeling**, specifically the five configuration fields <code>source_labels</code>, <code>separator</code>, <code>regex</code>, <code>replacement</code>, and <code>target_label</code>. Within the **Relabeling** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson helps you understand the exact meaning of each field, how Prometheus processes them in order, and how to use them to standardize labels before collecting metrics, storing in the TSDB, writing PromQL, creating recording/alerting rules, or feeding data into Grafana.

After this lesson, you will be able to:

- Read a <code>relabel_config</code> and calculate the **output label value** yourself without guessing intuitively.
- Distinguish source labels, the joined input string via separator, RE2 regular expressions, and capture groups <code>$1</code>, <code>$2</code>.
- Know when <code>target_label</code> is needed, when a non-matching <code>regex</code> leaves labels unchanged, and when other actions actually drop targets.
- Apply rules to static labels, Kubernetes/service discovery metadata, technical labels like <code>__address__</code>, and metric labels like <code>__name__</code>.
- Validate rules using <code>promtool</code>, the Service Discovery/Targets UI, and PromQL; minimize cardinality errors, naming collisions, and post-deploy data loss.

## 1. What does relabeling do and where does it run?

Relabeling is a mechanism for **transforming a label set according to ordered rules**. In a scrape context, targets are discovered with an initial set of labels; rules in <code>relabel_configs</code> are applied sequentially **before executing the HTTP scrape**. Prometheus can keep, drop, modify labels, or change the destination address/port/path to scrape.

~~~mermaid
flowchart LR
    SD["Service discovery<br/>regular labels + __meta_*"] --> R1["Relabel rule 1<br/>create/modify label"]
    R1 --> R2["Relabel rule 2<br/>uses output of rule 1"]
    R2 --> T{"Keep target?"}
    T -->|"No"| D["Dropped target<br/>do not scrape"]
    T -->|"Yes"| S["HTTP scrape<br/>/metrics"]
    S --> MR["Metric relabeling<br/>before ingest"]
    MR --> DB["TSDB"]
    DB --> Q["PromQL / Alerts / Grafana"]
~~~

Important terminology:

- **Target relabeling:** configured in <code>scrape_configs[].relabel_configs</code>, runs on **target labels** before scraping.
- **Metric relabeling:** configured in <code>scrape_configs[].metric_relabel_configs</code>, runs on **each sample's labels** after scraping, before ingestion. Does not apply to Prometheus-generated series such as <code>up</code>.
- **Write relabeling:** <code>remote_write[].write_relabel_configs</code>, processes sample labels before sending via remote write; runs after adding external labels in the remote write pipeline.
- **Alert relabeling:** <code>alert_relabel_configs</code>, processes alert labels before sending to Alertmanager.

These contexts use **the same relabeling configuration format** but differ in timing and input label sources. This lesson focuses on how the five fields work in the <code>replace</code> action and how to apply them safely to targets; actions such as <code>keep</code> and <code>drop</code> are compared to prevent confusion.

## 2. The five core fields and default values

In Prometheus, a rule typically takes the form:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [env, app]
    separator: ";"
    regex: 'prod;([a-z0-9_-]+)'
    replacement: '$1'
    target_label: service
~~~

Fields and default values:

| Field | Meaning | Default / condition |
|---|---|---|
| <code>source_labels</code> | List of **source label names**, read in declared order | Optional; non-existent source labels are read as empty strings |
| <code>separator</code> | String joining **values** retrieved from <code>source_labels</code> | <code>;</code> |
| <code>regex</code> | **RE2** regular expression used to match the joined string | <code>(.*)</code>; anchored at **both ends** |
| <code>replacement</code> | Value written to the target label when regex matches; may reference capture groups | <code>$1</code> |
| <code>target_label</code> | **Target label name** receiving the value in the <code>replace</code> action | Required for <code>replace</code> |

Besides those five fields, <code>action</code> decides **what to do**; the default is <code>replace</code>. Therefore, if you omit <code>action</code> while specifying <code>target_label</code>, Prometheus still treats it as replacing the value when the regex matches.

**Do not confuse label names with values:** <code>source_labels: [env, app]</code> specifies the names of two keys present on the target. Specific values such as <code>prod</code> and <code>checkout</code> are read **when the rule executes**, not written inside the <code>source_labels</code> array.

## 3. Step-by-step processing mechanism

Suppose a target's initial labels are:

~~~text
__address__="api-1.internal:8080"
job="api-exporter"
env="prod"
app="checkout"
region="ap-southeast-1"
~~~

And the rule is:

~~~yaml
- action: replace
  source_labels: [env, app]
  separator: ";"
  regex: 'prod;([a-z0-9_-]+)'
  replacement: '$1'
  target_label: service
~~~

Prometheus executes the logic:

1. **Retrieve values** <code>env="prod"</code> and <code>app="checkout"</code>, preserving the order in <code>source_labels</code>.
2. **Join** with <code>separator: ";"</code> to form <code>prod;checkout</code>.
3. **Match the entire string** with RE2 <code>prod;([a-z0-9_-]+)</code>.
4. Regex matches; the parenthesized group captures <code>checkout</code> as **group 1**.
5. Substitute <code>$1</code> with <code>checkout</code>, then **write the value to the <code>service</code> label**.

Result after the rule:

~~~text
__address__="api-1.internal:8080"
job="api-exporter"
env="prod"
app="checkout"
region="ap-southeast-1"
service="checkout"       # New label from relabel
~~~

Original labels **are not automatically deleted**; this rule only adds or overwrites <code>service</code>. To remove <code>env</code> or <code>app</code>, you must intentionally design another step while verifying it does not break uniqueness among series.

### Same rule, multiple input sets

| <code>env</code> | <code>app</code> | Joined string | Regex matches? | Result |
|---|---|---|---|---|
| <code>prod</code> | <code>checkout</code> | <code>prod;checkout</code> | Yes | <code>service="checkout"</code> |
| <code>prod</code> | <code>identity-api</code> | <code>prod;identity-api</code> | Yes | <code>service="identity-api"</code> |
| <code>staging</code> | <code>checkout</code> | <code>staging;checkout</code> | No | Does not modify <code>service</code> |
| <code>prod</code> | *(label absent)* | <code>prod;</code> | No | Does not modify <code>service</code> |
| *(label absent)* | <code>checkout</code> | <code>;checkout</code> | No | Does not modify <code>service</code> |
| <code>prod</code> | <code>CheckOut</code> | <code>prod;CheckOut</code> | No | Does not modify <code>service</code> |

With the <code>replace</code> action, **a non-matching regex does not mean dropping the target**; Prometheus simply skips that rule's replacement. To scrape only production targets, intentionally use the <code>keep</code> action rather than expecting <code>replace</code> to filter.

## 4. <code>source_labels</code>: ordering and missing labels

<code>source_labels</code> is an **ordered list**. The rule:

~~~yaml
source_labels: [env, app]
~~~

reads differently from:

~~~yaml
source_labels: [app, env]
~~~

With <code>separator: ";"</code>, the inputs are <code>prod;checkout</code> and <code>checkout;prod</code> respectively. Swapping the order while keeping the regex <code>prod;(.+)</code> will cause the rule to stop matching.

### Missing labels are treated as empty strings

Prometheus does not raise an error simply because a key in <code>source_labels</code> does not exist. It substitutes an empty string <code>""</code>:

~~~text
source_labels: [environment, region]
environment = ""          (absent)
region = "ap-southeast-1"
separator = ";"
input = ";ap-southeast-1"
~~~

If you use the default <code>regex: (.*)</code>, **an empty string also matches**. Thus, an unguarded label-copying rule can write an empty value or behave unexpectedly.

To write a label only when the value has at least one character, commonly use:

~~~yaml
- source_labels: [__meta_kubernetes_pod_label_app]
  regex: '(.+)'
  target_label: service
  replacement: '$1'
  action: replace
~~~

When the <code>app</code> metadata is absent, <code>regex: '(.+)'</code> **does not match** and the rule does not alter any existing value of <code>service</code>. This does not automatically turn missing metadata into a scrape error; a separate policy is needed to detect and fix missing metadata.

### Do not infer label availability from key names alone

Some source labels are provided by target discovery: <code>__meta_kubernetes_namespace</code>, <code>__meta_kubernetes_pod_label_app</code>, <code>__meta_consul_service</code>, etc. They **do not exist** in all discovery types. If a configuration uses <code>static_configs</code> and reads <code>__meta_kubernetes_pod_label_app</code>, the input is typically empty because no corresponding Kubernetes metadata exists.

Inspect **actual discovered labels** before writing rules instead of copying YAML from a different discovery system.

## 5. <code>separator</code>: joining values before regex processing

When multiple <code>source_labels</code> are specified, Prometheus joins the values using a separator string. The default separator is a semicolon <code>;</code>.

~~~yaml
- source_labels: [env, region]
  # Default separator: ';'
  regex: 'prod;([a-z0-9-]+)'
  replacement: '$1'
  target_label: production_region
~~~

With <code>env="prod"</code> and <code>region="ap-southeast-1"</code>, the rule produces:

~~~text
joined source  = "prod;ap-southeast-1"
capture group1 = "ap-southeast-1"
production_region = "ap-southeast-1"
~~~

### Changing separator to build a parseable string

~~~yaml
- source_labels: [namespace, app]
  separator: "/"
  regex: '([a-z0-9-]+)/([a-z0-9-]+)'
  replacement: '$1/$2'
  target_label: workload
~~~

With <code>namespace="payments"</code> and <code>app="checkout"</code>:

~~~text
joined = "payments/checkout"
capture 1 = "payments"
capture 2 = "checkout"
workload = "payments/checkout"
~~~

What to watch out for: if a source value **already contains the separator**, a regex relying on that separator may parse incorrectly. For instance, an `app` containing a slash while the regex expects a single slash will fail to match. If the source lacks a controlled schema, standardize values first or use unambiguous rules rather than picking an arbitrary separator.

The separator is a plain character string; it is **not automatically escaped** into regex syntax. If you use a dot <code>.</code> as a separator and place it in a regex, remember that a dot in RE2 means "any single character" unless escaped.

## 6. <code>regex</code>: RE2 and full-string matching

The <code>regex</code> field accepts an expression in **RE2** syntax. Prometheus **anchors the expression at both ends of the input string** for relabeling, so:

~~~text
input = "checkout-api"
regex = "checkout"         -> DOES NOT match
regex = "checkout.*"       -> matches
regex = ".*checkout.*"     -> matches
regex = "(checkout)-api"   -> matches, $1 = checkout
~~~

This difference is often overlooked by learners accustomed to substring-matching regex APIs. If you only want to check whether a name contains <code>checkout</code> anywhere, use <code>.*checkout.*</code>; if you want it to start with `checkout`, use <code>checkout.*</code>. There is no need to add <code>^</code>/<code>$</code> to every expression when the match is already full-string.

### Common symbols

| Regex | Meaning in this lesson | Matching example |
|---|---|---|
| <code>(.*)</code> | Matches 0 or more characters, default | Empty string or <code>checkout</code> |
| <code>(.+)</code> | Matches at least one character | <code>checkout</code>, but not empty |
| <code>(prod\|staging\|dev)</code> | One of three allowed values | <code>staging</code> |
| <code>([a-z0-9_-]+)</code> | Matches lowercase letters, digits, underscores/hyphens | <code>checkout-api</code> |
| <code>prod;(.+)</code> | Accepts only prod environment, captures the rest | <code>prod;checkout</code> |
| <code>.+\.internal</code> | Name with literal suffix <code>.internal</code> | <code>api.internal</code> |

<code>regex</code> is RE2, **not all PCRE features**. Expressions relying on lookahead/lookbehind or backreferences inside the **pattern** are not supported by RE2. Capture groups in the pattern can still be used in <code>replacement</code>.

To avoid YAML backslash-escaping errors, you can use **YAML single quotes** for regexes, for example:

~~~yaml
- source_labels: [__address__]
  regex: '(.+)\.internal:([0-9]+)'
  replacement: '$1.metrics.svc:$2'
  target_label: __address__
  action: replace
~~~

In this example, only addresses whose host ends with <code>.internal:PORT</code> are rewritten; if the regex does not match, the address stays unchanged. The resulting address and DNS must actually be reachable from Prometheus. The example illustrates **address transformation**, not a guarantee that networking is configured.

## 7. <code>replacement</code>: literals and capture groups <code>$1</code>, <code>$2</code>

After the regex matches, <code>replacement</code> determines the **new value**. It can contain literal text, capture groups, or a combination of both.

~~~yaml
- source_labels: [namespace, app]
  separator: ";"
  regex: '(.+);(.+)'
  replacement: '$1/$2'
  target_label: workload
~~~

With input <code>payments;checkout</code>:

| Component | Value |
|---|---|
| Original string | <code>payments;checkout</code> |
| <code>$1</code> | <code>payments</code> |
| <code>$2</code> | <code>checkout</code> |
| Interpolated replacement | <code>payments/checkout</code> |
| Result | <code>workload="payments/checkout"</code> |

Other examples:

~~~yaml
# Normalize legacy name "production" to "prod" on exact match.
- source_labels: [env]
  regex: 'production'
  replacement: prod
  target_label: environment

# Create fixed prefix and interpolate capture group.
- source_labels: [app]
  regex: '([a-z0-9_-]+)'
  replacement: 'svc_$1'
  target_label: service_id

# Copy app value only when non-empty.
- source_labels: [app]
  regex: '(.+)'
  target_label: service
  # replacement defaults to '$1'
~~~

In replacement, Prometheus supports both <code>$1</code> and <code>${1}</code> syntax. The braced syntax is especially useful when adjoining a capture group with adjacent text; for instance <code>${1}_api</code> avoids being misinterpreted as a different variable/capture name. The <code>$</code> sign here is **Prometheus regex group substitution syntax**, not a shell variable.

When generating YAML through a shell, Helm, or a template engine, watch out for **external interpolation layers**: the final content loaded into Prometheus must preserve the desired capture group notation. Do not let the shell expand <code>$1</code> if you build files in a way prone to shell expansion.

## 8. <code>target_label</code>: written labels and special labels

With the <code>replace</code> action, <code>target_label</code> is the **key name** that receives the value produced by `replacement`, not the name of a source label. For example:

~~~yaml
- source_labels: [__meta_kubernetes_pod_label_app]
  regex: '(.+)'
  replacement: '$1'
  target_label: service
  action: replace
~~~

The target label <code>service</code> will exist after target relabeling if the regex matches and the value is valid. If <code>service</code> already existed, the rule can **overwrite** it; determine which metadata source is authoritative and plan rule order accordingly.

### Special target labels

Before scraping, Prometheus has internal keys with special meanings:

| Internal key | Effect when assigned via target relabeling |
|---|---|
| <code>__address__</code> | The `host:port` address used for scraping |
| <code>__scheme__</code> | Scrape protocol, typically <code>http</code> or <code>https</code> |
| <code>__metrics_path__</code> | HTTP path to metrics |
| <code>__param_&lt;name&gt;</code> | Corresponding query parameter value used in scraping |
| <code>__meta_*</code> | Temporary metadata injected by discovery, depending on mechanism |
| <code>__tmp*</code> | Intermediate label created by rule authors when needed |

Example of rewriting the address to a fixed metrics port:

~~~yaml
# IPv4 example in Kubernetes: take pod IP, turn into IP:8080.
- source_labels: [__meta_kubernetes_pod_ip]
  regex: '(.+)'
  replacement: '$1:8080'
  target_label: __address__
  action: replace
~~~

After the rule, Prometheus scrapes the new address; if the <code>instance</code> label was not assigned beforehand, it usually defaults to the post-relabeling <code>__address__</code> value. Do not rewrite <code>__address__</code> to an unresolvable arbitrary hostname, because a target can have neat labels yet scrape <code>DOWN</code>. IPv6 requires proper bracketed address handling; this example assumes IPv4 for illustration.

A way to replace path based on an annotation:

~~~yaml
- source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
  regex: '(/.+)'
  replacement: '$1'
  target_label: __metrics_path__
~~~

Accepts only non-empty paths starting with <code>/</code>. The annotation metadata above assumes the cluster uses the key <code>prometheus.io/path</code>; not every Kubernetes cluster has that annotation.

**Important:** labels starting with <code>__</code> are typically stripped from final target labels after target relabeling. To keep metadata in the TSDB for querying, **copy it to a regular label name** such as <code>service</code>, <code>namespace</code>, or <code>region</code> before relabeling finishes.

## 9. Working configuration: combining all 5 fields with static_configs

The example below does not require Kubernetes. Both targets share labels <code>app</code>, <code>env</code>, and <code>region</code> assigned by <code>static_configs</code>. The goal is to create meaningful, stable <code>service</code>, <code>environment</code>, and <code>scope</code> labels.

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-exporter
    static_configs:
      - targets:
          - api-a.internal:8080
          - api-b.internal:8080
        labels:
          app: checkout
          env: prod
          region: ap-southeast-1

    relabel_configs:
      # 1) Copy non-empty app to service only.
      - source_labels: [app]
        regex: '(.+)'
        target_label: service
        replacement: '$1'
        action: replace

      # 2) Standardize known environment enum.
      - source_labels: [env]
        regex: '(dev|staging|prod)'
        replacement: '$1'
        target_label: environment
        action: replace

      # 3) Join two dimensions using a custom separator.
      - source_labels: [environment, region]
        separator: "/"
        regex: '(prod)/([a-z0-9-]+)'
        replacement: '$1/$2'
        target_label: scope
        action: replace
~~~

Expected effective labels on both targets:

~~~text
job="checkout-exporter"
app="checkout"
env="prod"
region="ap-southeast-1"
service="checkout"
environment="prod"
scope="prod/ap-southeast-1"
instance="api-a.internal:8080"   # or api-b.internal:8080
~~~

**Rule ordering matters:** rule 3 reads <code>environment</code> created by rule 2; if the order is reversed, that value does not exist yet and the input string may become <code>/ap-southeast-1</code>, causing the regex not to match. Rule 3 uses <code>separator: "/"</code> instead of the default <code>;</code>, so the regex must also use a slash.

The addresses <code>api-a.internal</code> and <code>api-b.internal</code> are **illustrative DNS names**. If they cannot be resolved or no exporter is listening on port 8080, the config can still load, though scrapes will report <code>up=0</code>. Do not equate a valid relabel rule with a guaranteed reachable endpoint.

In production, keeping both <code>env</code> and <code>environment</code> simultaneously is a transitional decision that must be managed. If two names represent the same dimension, in the long run there should be only one standard label contract after verifying dashboards/rules no longer depend on the old name.

## 10. Kubernetes discovery: using temporary <code>__meta_*</code> labels

Kubernetes pod discovery can provide labels such as <code>__meta_kubernetes_namespace</code> and <code>__meta_kubernetes_pod_label_app</code>. Rules often look like:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      # Scrape only pods opted in via annotation.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: 'true'

      # Keep namespace for querying/alerting.
      - source_labels: [__meta_kubernetes_namespace]
        regex: '(.+)'
        replacement: '$1'
        target_label: namespace

      # Convert temporary app name into stable service label.
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: '(.+)'
        replacement: '$1'
        target_label: service

      # If path annotation exists, change __metrics_path__.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        regex: '(/.+)'
        replacement: '$1'
        target_label: __metrics_path__
~~~

**Prerequisites to understand before using this example verbatim:**

- The cluster must actually have the pod label <code>app</code> and annotation <code>prometheus.io/scrape</code>; these are organizational instrumentation conventions, **not automatically present on every pod**.
- <code>role: pod</code> can discover multiple containers/ports; real configurations typically need rules to select the metrics port, filter unsuitable targets, and handle TLS/auth and Kubernetes policies.
- If the scrape annotation does not exist, the <code>keep</code> rule drops the pod from scrape targets; no <code>up=0</code> is created for dropped pods.
- <code>__meta_*</code> labels are meaningful only during target discovery/relabeling; ingested metrics no longer retain those internal labels.

### Distinguishing <code>replace</code> and <code>keep</code>

~~~yaml
# If app label exists, write service; if absent, do not write.
- source_labels: [__meta_kubernetes_pod_label_app]
  regex: '(.+)'
  target_label: service
  action: replace

# Keep only targets whose scrape annotation is exactly "true".
- source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
  regex: 'true'
  action: keep
~~~

The first rule **does not drop the target** when `app` is missing; the second rule **drops the target** if the annotation does not match <code>true</code>. Both use <code>source_labels</code> and <code>regex</code>, but differ in **action**. You cannot look only at the first two fields to deduce the effect.

## 11. Distinguishing <code>replace</code> from other actions

The five fields of this lesson are not used the exact same way by every action:

| Action | Data matched against | Role of the fields |
|---|---|---|
| <code>replace</code> | Joined values of <code>source_labels</code> | Regex matches → use <code>replacement</code> to write <code>target_label</code> |
| <code>keep</code> | Joined values of <code>source_labels</code> | Keep target/sample only when regex matches; no <code>target_label</code> needed |
| <code>drop</code> | Joined values of <code>source_labels</code> | Drop target/sample when regex matches |
| <code>lowercase</code> / <code>uppercase</code> | Joined value | Write lowercase/uppercase to <code>target_label</code>; does not rely on regex captures like <code>replace</code> |
| <code>hashmod</code> | Joined value | Hash and take modulus, write result to <code>target_label</code>; used when sharding targets |
| <code>labelmap</code> | **Names of existing labels**, not string from <code>source_labels</code> | Regex selects source name, <code>replacement</code> builds **new label name**, copies value |
| <code>labeldrop</code> / <code>labelkeep</code> | Label names | Delete labels by name; watch out for losing series distinction |

Example of <code>labelmap</code>:

~~~yaml
- action: labelmap
  regex: '__meta_kubernetes_pod_label_(app|environment|team)'
  replacement: '$1'
~~~

If metadata has <code>__meta_kubernetes_pod_label_app="checkout"</code>, the rule creates label <code>app="checkout"</code>. **Unlike <code>replace</code>**, <code>regex</code> in <code>labelmap</code> matches **key names**, not the value <code>checkout</code>; <code>replacement</code> determines **the new label name**, not a new value.

Do not apply <code>labelmap</code> too broadly with <code>regex: '__meta_kubernetes_pod_label_(.+)'</code> if pods have numerous dynamic labels, unsuitable labels, or sensitive data. Keep only keys that genuinely serve queries and operations.

## 12. Sequential rules: using intermediate <code>__tmp*</code> labels

One step can create a label for a subsequent step to read. Prometheus reserves the <code>__tmp</code> prefix for intermediate labels not used by the system for other purposes.

~~~yaml
relabel_configs:
  # Step 1: join namespace and app.
  - source_labels: [__meta_kubernetes_namespace, __meta_kubernetes_pod_label_app]
    separator: "/"
    regex: '(.+)/(.+)'
    replacement: '$1/$2'
    target_label: __tmp_workload

  # Step 2: accept only workloads in the payments namespace.
  - source_labels: [__tmp_workload]
    regex: 'payments/(.+)'
    replacement: '$1'
    target_label: service
~~~

If namespace is <code>payments</code> and app is <code>checkout</code>:

~~~text
Before rule 1: __meta_kubernetes_namespace="payments"
               __meta_kubernetes_pod_label_app="checkout"
After rule 1:  __tmp_workload="payments/checkout"
After rule 2:  service="checkout"
~~~

After the **target relabeling** stage, internal labels starting with <code>__</code> such as <code>__tmp_workload</code> are removed from the stored label set. This is how multiple steps are chained without introducing temporary labels into the TSDB.

**Do not confuse with filtering:** in the example above, if namespace is not `payments`, rule 2 simply **does not set service**, and the target still remains. If the requirement is to scrape **only** the `payments` namespace, you must add an appropriate <code>keep</code> action (and verify its impact on target discovery).

### When target_label collides with an existing key

~~~yaml
- source_labels: [__meta_kubernetes_pod_label_team]
  regex: '(.+)'
  replacement: '$1'
  target_label: owner_team
~~~

If <code>owner_team</code> was already assigned from a catalog in an earlier rule, this step can overwrite it with the pod label. Changing rule order can change **which team receives alerts**. Define a single **source of truth** for each label, and overwrite only when intentional.

## 13. Metric relabeling: same syntax, different input data

For <code>metric_relabel_configs</code>, a source label can be any label from **a metric sample**, including the virtual metric name <code>__name__</code> used to select by metric name:

~~~yaml
scrape_configs:
  - job_name: app
    static_configs:
      - targets: ["app:8080"]
    metric_relabel_configs:
      # Drop debug metrics if not needed in TSDB.
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop

      # Assign stable operation label for samples having op label.
      - source_labels: [op]
        regex: '(.+)'
        replacement: '$1'
        target_label: operation
        action: replace
~~~

Key differences:

- Target relabeling changes **the scrape target** and target labels before the HTTP request.
- Metric relabeling processes **already-scraped samples**, so it cannot fix DNS errors, HTTP 404, or scrape timeouts.
- Metric relabeling can reduce the number of series/samples **ingested**, but generally **does not reduce** the data volume sent over the network by the exporter or payload parsing cost.
- Series auto-generated during scraping like <code>up</code> are not affected by <code>metric_relabel_configs</code>.
- Target relabeling normally does not have the metric label <code>__name__</code> to match against; to filter by **metric name**, use metric relabeling at the appropriate stage.

Distinguishing example:

~~~text
up{job="app"} = 1
debug_queue_length{job="app"} does not appear in TSDB
~~~

Both can be true at once: the scrape succeeded, yet <code>debug_queue_length</code> was dropped by <code>metric_relabel_configs</code>.

## 14. Validating rules: from config to real target labels

A verification workflow needs both **valid configuration** and **actual runtime results**.

### Step 1 — Check before applying

~~~bash
promtool check config prometheus.yml
~~~

This command detects many syntax errors and configuration constraints, but **does not prove** that <code>__meta_*</code> labels actually exist or that target DNS/HTTP endpoints work.

On versions with service discovery support commands, you can run:

~~~bash
# Job name must match job_name in prometheus.yml.
promtool check service-discovery prometheus.yml kubernetes-pods
~~~

This queries the job's service discovery and reports results **including relabeling**. It may require access to Kubernetes/cloud APIs, credentials, and corresponding network connectivity; an empty result cannot be assumed to be a regex bug if the discovery source returns no targets.

### Step 2 — Compare before/after relabeling

In Prometheus, open **Status → Service Discovery** to view metadata and relabeling status, then **Status → Targets** to inspect active targets, endpoints, and labels after relabeling. Via the API:

~~~bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

In the response, fields such as <code>discoveredLabels</code>, <code>labels</code>, <code>scrapeUrl</code>, and <code>health</code> help cross-check:

~~~text
Discovered labels:
  __meta_kubernetes_namespace="payments"
  __meta_kubernetes_pod_label_app="checkout"

Active target labels:
  namespace="payments"
  service="checkout"
  job="kubernetes-pods"
  instance="10.0.2.15:8080"
~~~

The information above is illustrative. Actual addresses, label counts, and DNS depend on the environment. If a target **is missing** from active targets, check dropped targets and <code>keep/drop</code> rules; it is not necessarily an <code>up=0</code> scrape error.

### Step 3 — Verify results in PromQL

~~~promql
up{job="kubernetes-pods",service="checkout"}

count by (namespace, service) (
  up{job="kubernetes-pods"}
)

sum by (service) (
  rate(http_requests_total{job="kubernetes-pods"}[5m])
)
~~~

The first query confirms the target is still scraped and carries the <code>service</code> label. The second checks label distribution. The third only returns results if the exporter actually provides the counter <code>http_requests_total</code>; missing that metric **does not prove relabeling is wrong**.

Remember that <code>up=1</code> measures scrape success, not whether the application is serving business traffic properly. Never artificially attach <code>environment="prod"</code> to targets with unclear environments just to force them onto dashboards; fix the metadata source and label contract instead.

## 15. Common errors and fixes

| Symptom | Common cause | How to check/fix |
|---|---|---|
| <code>replace</code> rule does not create <code>service</code> | Wrong key name in <code>source_labels</code> or regex does not match full string | Compare discovered labels, joined string, and regex |
| Matching <code>env=prod</code> fails | Used regex <code>production</code> or wrong case | Confirm input enum; use full regex with standard case |
| Missing <code>;</code> in regex | Forgot default separator with multiple labels | Recalculate source string in order; set explicit separator |
| Regex <code>api</code> fails to match <code>checkout-api</code> | Relabel regex is anchored to full string | Use <code>.*api.*</code> if substring matching is truly needed |
| Output is empty | Source absent, regex <code>(.*)</code> matches empty, or wrong capture group | Use <code>(.+)</code> and add metadata checks |
| Used <code>target_label</code> yet target disappeared | Another <code>keep</code>/<code>drop</code> rule filtered it out | Inspect **all** rules in order and dropped targets list |
| Queries do not see <code>__meta_*</code> | Internal labels are dropped after target relabeling | Copy to regular labels like <code>service</code> |
| All targets across two jobs share the same <code>instance</code> | Incorrect static overwrite of `instance` | Check distinguishing labels and series identity |
| TSDB cardinality spikes after rollout | Bulk-copied pod labels, request IDs, or unstable versions | Restrict keys/values, monitor series churn and TSDB |
| <code>up=1</code> yet metric missing | <code>metric_relabel_configs</code> filtered sample or exporter does not emit it | Compare raw exporter vs TSDB, pre/post relabel sample counts |
| Config valid yet target DOWN | <code>__address__</code>, <code>__scheme__</code>, or path rewritten incorrectly | Inspect Scrape URL, Last Error, test from Prometheus network |
| Alert routed to wrong team | <code>owner_team</code> overwritten by a later rule | Check metadata sources, relabel order, and alert labels |

### Three simple debugging checks

1. **Write out the actual input string** by substituting each source label with the value found in discovered labels. Do not guess from key names.
2. **Match the regex against the entire input**: including separators, case sensitivity, and special characters; distinguish <code>.*</code> from <code>.+</code>.
3. **Walk through each rule in order**: the output of the previous rule is the input of the next; also check actions that can drop, overwrite, or change the scrape address.

## 16. Migration, cardinality, and safety boundaries

Relabeling can rename a series without changing exporter code, yet it is **a change to observable data**. If <code>service</code> changes from <code>checkout-v2</code> to <code>checkout</code>, Prometheus treats it as a **different label set**; a new time series starts at rollout time while old data persists until retention expires.

A sound migration approach:

1. **Document the label contract:** new key name, authoritative source, accepted regex, and expected value list.
2. **Audit consumers:** PromQL, recording rules, alerting rules, Grafana dashboards, remote write, and Alertmanager routers.
3. **Test against real discovered data:** check targets with missing labels, unusual names, different namespaces, malformed IP/ports, and labels with special characters.
4. **Pilot on one job/cluster:** inspect target counts and new labels after relabeling; do not just review the YAML file.
5. **Monitor scrape success and series counts:** compare <code>up</code>, <code>scrape_samples_scraped</code>, pre/post labels/cardinality; check whether rules split groups unexpectedly.
6. **Update consumers and end the compatibility period:** avoid keeping multiple synonymous keys indefinitely.

Exercise extra caution when using:

- <code>target_label: __address__</code> or <code>__scheme__</code>: one wrong value can break **all scrapes**.
- <code>labeldrop</code>/<code>labelkeep</code>: dropping a label that distinguishes two series can make their identities collide.
- <code>labelmap</code> with an overly broad regex: brings numerous pod labels or dynamic metadata into the TSDB, increasing cardinality.
- <code>owner_team</code>, <code>environment</code>, <code>region</code>: wrong metadata can misroute alerts, aggregate across wrong environments, or hide regional failures.
- Sensitive labels: never copy user IDs, emails, tokens, or secrets into series just because they appear in metadata; labels can be persisted and exported to many systems.

Do not use relabeling as a "band-aid" for every source error. If a service label is consistently wrong on pods, prefer fixing the catalog or deployment metadata first, then use verified relabeling to normalize where needed.

## 17. Practice exercises with answers

### Exercise 1 — Calculate output label from the five fields

Target has <code>env="prod"</code>, <code>app="search-api"</code>. Rule:

~~~yaml
- source_labels: [env, app]
  regex: 'prod;(.+)'
  target_label: service
~~~

**Answer:** default separator <code>;</code> forms <code>prod;search-api</code>, regex matches, default replacement <code>$1</code> sets <code>service="search-api"</code>. Default action is <code>replace</code>.

### Exercise 2 — Swap source order

Same data above, but change to <code>source_labels: [app, env]</code> and keep the same regex. **Answer:** input becomes <code>search-api;prod</code>, does not match <code>prod;(.+)</code>; <code>service</code> is not updated. Target **is not automatically dropped**.

### Exercise 3 — Non-existent source label

Rule uses <code>source_labels: [namespace, app]</code>, separator <code>/</code>, regex <code>(.+)/(.+)</code>, but `namespace` is missing. **Answer:** input is <code>/search-api</code>; the first group requires at least one character so it does not match. Missing metadata must be populated rather than assuming `app` as `namespace`.

### Exercise 4 — <code>regex</code> anchored at both ends

Input <code>payment-service</code>. Which regex matches when you want to match any string containing the word `service`?

~~~yaml
regex: '.*service.*'
~~~

**Answer:** bare regex <code>service</code> does not match because Prometheus matches the full string; use <code>.*service.*</code> if substring matching is the goal.

### Exercise 5 — Using two capture groups

Given <code>namespace="billing"</code> and <code>app="worker"</code>. Create <code>workload="billing-worker"</code>:

~~~yaml
- source_labels: [namespace, app]
  separator: ";"
  regex: '(.+);(.+)'
  replacement: '$1-$2'
  target_label: workload
~~~

**Answer:** input <code>billing;worker</code>, <code>$1=billing</code>, <code>$2=worker</code>, produces <code>workload="billing-worker"</code>.

### Exercise 6 — Replace is not a filter

A <code>replace</code> rule has regex <code>prod;(.+)</code>, and a staging target does not match. Is the target dropped? **No.** If policy dictates scraping production only, use <code>action: keep</code> on <code>env</code> with regex <code>prod</code> after confirming that dropping other targets is intentional.

### Exercise 7 — Where does <code>__name__</code> appear?

Want to drop metrics whose names start with <code>debug_</code> while keeping the target and other metrics. **Answer:** use <code>metric_relabel_configs</code>, <code>source_labels: [__name__]</code>, <code>regex: 'debug_.*'</code>, <code>action: drop</code>. Do not use target relabeling to filter unscraped metric names directly.

### Exercise 8 — Rule order and alert owner

Two rules both write <code>owner_team</code>: the first uses catalog, the second uses pod label. Which source provides the final result? **If the second rule matches and executes replace, the final label comes from the pod label.** Therefore, if catalog is the source of truth, fix the rule order/logic and test alerts before deploying.

## 18. Official references

- [Prometheus – Configuration / relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): exact definitions of <code>source_labels</code>, <code>separator</code>, <code>regex</code>, <code>replacement</code>, <code>target_label</code>, actions, and default values.
- [Prometheus – Configuration / metric_relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#metric_relabel_configs): post-scrape, pre-ingest placement and exception for auto-generated series.
- [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code> and discovered/active target details.
- [Prometheus – promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>check config</code> and <code>check service-discovery</code>.
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): stable label design, consistency, and cardinality control.
- [Prometheus – Use file-based service discovery](https://prometheus.io/docs/guides/file-sd/): discovery and relabeling examples with dynamic target lists.

**Conclusion:** read a <code>replace</code> rule as a sequential transformation: **fetch values in order from <code>source_labels</code> → join with <code>separator</code> → full-string match with RE2 <code>regex</code> → interpolate <code>replacement</code> → write to <code>target_label</code>**. If the regex does not match, nothing is written and targets are not automatically dropped; filtering requires the appropriate action. Only by applying correct rule ordering, valid metadata sources, and verifying actual post-relabeling labels will Prometheus maintain a stable time series set for PromQL, alerting rules, TSDB, and Grafana.
