# DNS-Based Discovery and the Impact of Changing Addresses or Records

## 1. Why Does Prometheus Need DNS-Based Target Discovery?

In the **OBSERVABILITY_METRICS_PROMETHEUS** architecture, Prometheus proactively makes HTTP calls to `/metrics` endpoints every `scrape_interval`. If applications have fixed addresses, a `static_configs.targets` list suffices. However, when deploying additional replicas, replacing servers, or changing IP addresses or exporter ports, static lists quickly become outdated.

**DNS service discovery** (`dns_sd_configs`) allows Prometheus to periodically query one or more DNS names to build the list of **scrape targets**. When lookup results change, the target set updates without operators having to edit individual IP addresses in `prometheus.yml`.

This is a mechanism for **discovering where to scrape**, not a mechanism for writing metrics, synchronizing configuration between Prometheus and applications, or automatically load-balancing user requests. After discovery, Prometheus still performs target relabeling, scraping, metric relabeling, and writes time series into the TSDB.

```mermaid
flowchart LR
    DNS["DNS resolver<br/>A / AAAA / SRV"] -->|"Returns addresses/records"| SD["Prometheus DNS SD<br/>refresh_interval"]
    SD --> REL["Target relabeling<br/>__address__ and metadata"]
    REL --> SCR["Scrape /metrics<br/>scrape_interval"]
    SCR --> TSDB[("Prometheus TSDB<br/>series: metric + labels")]
    TSDB --> UI["PromQL / Grafana / Rules"]
    APP1["app-1 exporter"] -->|"HTTP response"| SCR
    APP2["app-2 exporter"] -->|"HTTP response"| SCR
```

In the diagram, arrows from exporters to the scrape step indicate the path of the **HTTP response**: Prometheus itself actively initiates the connection and fetches metrics. DNS tells Prometheus **which targets are advertised**; `up` and actual metrics show whether scraping succeeded.

### Lesson Outcomes

Learners can:

- Choose **A/AAAA** or **SRV** records depending on the exporter address and port model.
- Write `dns_sd_configs` together with `relabel_configs`, understanding internal `__meta_dns_*` labels.
- Explain how changes to **IP, hostname, port, record count, and TTL** affect targets, the `instance` label, old/new series, and cardinality.
- Diagnose issues caused by DNS resolvers, DNS caches, invalid records, network/TLS, and load balancers.
- Verify end-to-end from DNS to Prometheus using `dig`/`nslookup`, Targets, Service Discovery, PromQL, and alerting rules.

## 2. DNS Record Types Supported by Prometheus

Per Prometheus configuration, DNS SD supports basic queries for **A, AAAA, MX, NS, and SRV**. It does **not implement the full RFC 6763 DNS-Based Service Discovery protocol**; querying SRV records should not be confused with full DNS-SD service registration/advertisement.

| Type | Content received | Where does the scrape port come from? | Use case |
| --- | --- | --- | --- |
| **A** | IPv4 addresses for a DNS name | Must configure `port` in `dns_sd_configs` | Exporters using the same port across multiple IPv4 addresses |
| **AAAA** | IPv6 addresses | Must configure `port` | IPv6 exporter infrastructure |
| **SRV** | Target hostname and port, plus DNS priority/weight | **Taken from the SRV record**; do not declare `port` in DNS SD | Exporters on instances that may use different ports |
| **MX** | Mail exchange server hostnames | Requires configuring `port` | Specialized host monitoring scenarios |
| **NS** | Authoritative DNS server names | Requires configuring `port` | Specialized name server monitoring scenarios |

In this lesson, **A** and **SRV** are the two primary choices. AAAA follows the same principle as A but uses IPv6. MX/NS are supported but rarely used for listing application metric instances.

Example hypothetical internal domain records:

```text
; A: one service name pointing to two IPv4 addresses.
metrics.orders.example.internal. 30 IN A   10.20.1.11
metrics.orders.example.internal. 30 IN A   10.20.1.12

; SRV: each instance advertises its own metrics endpoint.
_metrics._tcp.orders.example.internal. 30 IN SRV 10 10 9100 orders-1.example.internal.
_metrics._tcp.orders.example.internal. 30 IN SRV 10 10 9200 orders-2.example.internal.
```

The lines above are **DNS zone examples**, not `prometheus.yml` syntax. The trailing dot represents an FQDN in DNS; actual zone syntax and management tools depend on the DNS provider. `example.internal` and 10.20.x.x IPs are illustrative and must be replaced by your running system's domains/addresses.

### SRV Priority and Weight Are Not Scrape Priority Settings

An SRV record has the logical structure `priority, weight, port, target`. Some DNS clients use priority/weight to choose **one** server to handle a request. However, Prometheus DNS SD's goal is **discovering targets to scrape**, not applying traffic-distribution algorithms via SRV weights. Do not rely on SRV weight to assume Prometheus scrapes a replica only 10% of the time.

## 3. A Record Configuration Example: Same Port, Multiple IPs

Suppose the `orders-api` application runs its `/metrics` exporter on port 9100, and `metrics.orders.example.internal` holds two IPv4 addresses:

```text
10.20.1.11
10.20.1.12
```

Configuration in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: orders-dns-a
    metrics_path: /metrics
    scrape_interval: 15s
    dns_sd_configs:
      - names:
          - metrics.orders.example.internal
        type: A
        port: 9100
        refresh_interval: 30s
    relabel_configs:
      # Label for querying by logical DNS name.
      - source_labels: [__meta_dns_name]
        target_label: dns_name
```

When the resolver returns two A records, Prometheus can discover two scrape addresses:

```text
http://10.20.1.11:9100/metrics
http://10.20.1.12:9100/metrics
```

When `instance` is not overridden, this label defaults to the final `__address__`, here corresponding to `10.20.1.11:9100` and `10.20.1.12:9100`. The `job` label is `orders-dns-a`; `dns_name` is copied from discovery metadata for convenient group queries.

A sample may be stored as:

```text
http_requests_total{job="orders-dns-a",instance="10.20.1.11:9100",dns_name="metrics.orders.example.internal",method="GET"} 120
```

Labels originating from targets are also part of **time-series identity**. If an IP changes and `instance` remains based on `IP:port`, Prometheus begins writing a **new series identity** for the new address, even if the application metric keeps the same name and business labels.

**Note:** When using `type: A`, `port` is required because A records carry addresses without ports. For `type: AAAA`, use similar syntax where the resolver returns IPv6 addresses and Prometheus formats the target address appropriately for IPv6.

## 4. SRV Configuration Example: Discovering Host and Port per Record

When instances use **different ports**, SRV is often more convenient than A because DNS directly returns `target hostname` and `port`.

Example:

```text
_metrics._tcp.orders.example.internal SRV 10 10 9100 orders-1.example.internal.
_metrics._tcp.orders.example.internal SRV 10 10 9200 orders-2.example.internal.
```

Configuration:

```yaml
scrape_configs:
  - job_name: orders-dns-srv
    metrics_path: /metrics
    scrape_interval: 15s
    dns_sd_configs:
      - names:
          - _metrics._tcp.orders.example.internal
        type: SRV
        refresh_interval: 30s
    relabel_configs:
      # Queried record name, identical across the group.
      - source_labels: [__meta_dns_name]
        target_label: dns_name

      # Target hostname provided by SRV; useful for debugging.
      - source_labels: [__meta_dns_srv_record_target]
        target_label: srv_target
```

The target list may correspond to:

```text
orders-1.example.internal:9100
orders-2.example.internal:9200
```

Prometheus must then **resolve the hostnames** of the SRV targets to perform scrape connections. Unlike A SD, the final SRV target address can be stored as **hostname:port**, while the actual IP used in the connection is determined by the DNS resolver at connection time.

### Metadata Available for Relabeling

| Internal label | Content |
| --- | --- |
| `__meta_dns_name` | DNS name that produced the target |
| `__meta_dns_srv_record_target` | `target` field of the SRV record |
| `__meta_dns_srv_record_port` | `port` field of the SRV record |
| `__meta_dns_mx_record_target` | `target` field of the MX record |
| `__meta_dns_ns_record_target` | `target` field of the NS record |

Labels starting with `__meta_` exist **only during target relabeling**. Afterward, Prometheus strips internal labels starting with `__` from the regular label set unless explicitly copied to public label names like `dns_name` or `srv_target`.

For example, to retain the SRV port for inspection:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_srv_record_port]
    target_label: exporter_port
```

The `exporter_port` label adds a dimension to series identity. Retain it only if dashboards/alerts genuinely need to distinguish ports; copying every metadata label can unnecessarily increase cardinality and churn.

## 5. DNS Discovery, Target Relabeling, and Scraping Are Three Separate Steps

To diagnose errors, you need to know what happens at each step:

1. **DNS SD:** periodically queries the names in `names` by `type` and produces a candidate target set.
2. **Target relabeling (`relabel_configs`):** transforms/filters targets using internal labels such as `__meta_dns_name`, `__address__`, `__scheme__`, and `__metrics_path__`.
3. **Scrape:** Prometheus sends HTTP/HTTPS requests to each remaining target. Results generate `up` and samples pass through metric relabeling before being written to the TSDB.

```mermaid
flowchart TD
    A["DNS returns 2 addresses / 2 SRV targets"] --> B["DNS SD builds candidate targets"]
    B --> C{"Target relabel_configs"}
    C -->|Keep| D["Scrape resolved target"]
    C -->|Drop| E["Do not scrape target"]
    D --> F{"Scrape succeeds?"}
    F -->|Yes| G["up=1, record samples"]
    F -->|No| H["up=0, scrape error"]
    G --> I["Metric relabeling -> TSDB"]
```

Example filtering only SRV records with port 9100:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_srv_record_port]
    regex: "9100"
    action: keep
```

Targets on port 9200 are then dropped **before scraping**, even though they remain in DNS. If expected instances do not appear in Targets, inspect both **Service Discovery** and relabeling rules rather than immediately assuming DNS has not updated.

**Distinction from `metric_relabel_configs`:** this configuration only processes samples **after scraping and before ingestion**; it cannot select targets based on DNS metadata during discovery. Do not expect metric relabeling to stop Prometheus from connecting to a target.

## 6. When A Records Change: New IPs Usually Create New Targets and Series

Consider an `orders-dns-a` job watching two addresses:

```text
T0 - DNS A records
  metrics.orders.example.internal -> 10.20.1.11
  metrics.orders.example.internal -> 10.20.1.12

T1 - One replica replaced
  metrics.orders.example.internal -> 10.20.1.12
  metrics.orders.example.internal -> 10.20.1.13
```

After Prometheus performs a successful DNS refresh and receives the new result set:

- Target `10.20.1.11:9100` is removed from the discovered target set.
- Target `10.20.1.13:9100` is added and begins scheduled scrapes.
- Target `10.20.1.12:9100` remains unchanged if other labels do not change.
- `instance="10.20.1.11:9100"` and `instance="10.20.1.13:9100"` are **two different label identities**.

If metric `http_requests_total{method="GET"}` had 500 requests on IP .11 and after rollout has 10 requests on IP .13, **do not add 500 and 10 and treat them as a continuous counter of the same replica**. They are two separate series; to calculate total service rate:

```promql
sum by (job) (
  rate(http_requests_total{job="orders-dns-a"}[5m])
)
```

`rate()` evaluates per counter series, handles per-series resets, and then `sum` aggregates across instances. During rollouts, results depend on observed samples and evaluation windows. Once the old target stops emitting data, the old series eventually becomes **stale** for instant queries, though historical data remains in the TSDB until retention expires or it is separately deleted.

### Illustrative Timeline Table

| Time | DNS result Prometheus receives | Scraped targets | Query impact |
| --- | --- | --- | --- |
| 10:00 | .11, .12 | .11:9100 and .12:9100 | Two `instance` series per metric combination |
| 10:01 | External DNS changed; Prometheus/resolver has not seen it | Possibly still .11, .12 | May not update immediately; depends on polling/cache |
| 10:02 | .12, .13 | .12:9100 and .13:9100 | .11 series stops receiving samples; .13 begins receiving samples |
| 10:03 | .12, .13 | .12:9100 and .13:9100 | Instant queries typically see current targets; range queries may still contain .11 samples |

Times in the table are **an illustrative scenario only**, not a guarantee that DNS updates within a fixed number of minutes.

## 7. When SRV Records or Addresses Behind SRV Change

With `type: SRV`, distinguish **two types of changes**.

### A. SRV Record Changes Hostname or Port

```text
Before:
_metrics._tcp.orders... SRV 10 10 9100 orders-1.example.internal.

After:
_metrics._tcp.orders... SRV 10 10 9200 orders-3.example.internal.
```

When discovery updates, Prometheus sees target `orders-1...:9100` replaced by `orders-3...:9200`. `__address__` changes, so the default `instance` label changes as well; metrics from the new host/port become new series. If `__meta_dns_srv_record_target` was copied to `srv_target`, that label changes too.

### B. SRV Keeps the Same `hostname:port`, Only the Target Hostname's A/AAAA Record Changes

```text
SRV stays unchanged:
  orders-1.example.internal.:9100

Address of orders-1 changes:
  10.20.1.11 -> 10.20.1.13
```

The target supplied by SRV discovery **can remain the same `hostname:port`**. Thus, the `instance` label and series identity **can stay the same**, even though actual HTTP connections move to a different IP once DNS resolution updates.

This case requires extra care with **Counters**: if the hostname points to a new process, counter values can reset even though series identity did not change. `rate()` can handle an observed reset, but if DNS or load balancing alternates between **multiple different processes under the same identity**, metrics can mix and cause erratic spikes or wrong results. Ensure a `hostname:port` corresponds to **one stable metric source at a time**, or add an appropriate source-distinguishing label.

**A stable identifier** does not always imply **an unchanged measurement source**. For Prometheus, the post-relabeling labels define the series, not the actual IP the socket connected to on each scrape.

## 8. Refresh Interval, DNS TTL, Caching, and Detection Latency

Two timing mechanisms are often confused:

| Concept | Belongs to | Controls |
| --- | --- | --- |
| `refresh_interval` | Prometheus DNS SD | Interval to **re-query DNS** for updating the target list (default 30 seconds) |
| **DNS TTL** | DNS record / resolver | Duration a record may be cached by intermediate resolvers |
| `scrape_interval` | Prometheus scrape job | Interval to sample **already-discovered targets** |
| `scrape_timeout` | Prometheus scrape job | Time limit for a single scrape |

Example:

```yaml
scrape_configs:
  - job_name: orders-dns-a
    scrape_interval: 15s
    scrape_timeout: 10s
    dns_sd_configs:
      - names: ["metrics.orders.example.internal"]
        type: A
        port: 9100
        refresh_interval: 30s
```

Suppose the DNS record has a 60-second TTL. Prometheus may re-query DNS after 30 seconds, yet the resolver can **still return cached results** if the TTL has not expired. Hence, you cannot conclude "`refresh_interval: 30s` guarantees a new target appears within at most 30 seconds."

Observed detection latency may include:

```text
Latency ≈ wait until next DNS refresh
        + DNS cache / propagation effect
        + time for target to enter scrape pool and run first scrape
```

This formula is a **qualitative breakdown**, not a fixed SLA: actual results depend on authoritative DNS, resolvers, caches, network environment, query errors, and scrape schedules.

### Which DNS Resolver Is Used?

Prometheus DNS SD uses the **DNS resolver configured in its runtime environment**, with DNS servers read from `/etc/resolv.conf` on Linux/container environments. Therefore, running a DNS lookup on **your laptop** does not prove Prometheus running in Docker/Kubernetes receives the same answer:

- Docker may provide internal DNS for containers.
- Kubernetes commonly uses CoreDNS with namespace/search domain configurations and network policies.
- Multi-VPC/cluster environments may use **split-horizon DNS**, where the same name returns different IPs.

To investigate, check results **from the same network environment and resolver that Prometheus uses**, not just from an external machine.

## 9. Does a DNS Record Change Mean Prometheus Needs a Reload?

**No.** Once `dns_sd_configs` is validly configured, Prometheus periodically refreshes DNS names per `refresh_interval`. If only **A/SRV record contents in DNS change**, there is no need to edit `prometheus.yml` or send SIGHUP solely to pick up the new DNS values.

Conversely, the following are **Prometheus configuration changes** and require validation and reload:

- Adding/removing names in `dns_sd_configs.names`.
- Changing `type` from A to SRV, or changing `port` for A/AAAA.
- Changing `refresh_interval`, `scrape_interval`, or `metrics_path`.
- Adding/removing a `relabel_configs` rule affecting target labels or target selection.

Procedure:

```bash
promtool check config /etc/prometheus/prometheus.yml

# On Linux, send SIGHUP to the exact Prometheus PID after validation:
kill -HUP "$PROMETHEUS_PID"
```

Or use `POST /-/reload` **only if** the server was started with `--web.enable-lifecycle` and the endpoint is secured. After reloading, inspect logs, `prometheus_config_last_reload_successful`, the target list, and PromQL. A valid reload **does not prove DNS records or target scrapes are healthy**.

## 10. Load Balancer DNS A Record: The Data-Mixing Trap

A serious design mistake is scraping the DNS of a **load balancer** instead of **each instance's** exporter.

Suppose:

```text
metrics.orders.example.internal A 10.20.9.10

10.20.9.10 is a load balancer VIP.
  /metrics request 1 -> backend A
  /metrics request 2 -> backend B
  /metrics request 3 -> backend A
```

Prometheus sees **a single target**, `10.20.9.10:9100`, with a stable `instance` label. However, if the backends return different counters, results may look like:

```text
10:00  http_requests_total{instance="10.20.9.10:9100"} 100  (backend A)
10:15  http_requests_total{instance="10.20.9.10:9100"} 450  (backend B)
10:30  http_requests_total{instance="10.20.9.10:9100"} 115  (backend A)
```

These three samples are placed into **one series**, despite coming from different measurement sources. `rate()` can interpret the drop in value as a reset and return wrong results. Merely adding a `backend` label exposed by each backend does not automatically make alternating scrapes complete: each scrape still samples only whichever backend happened to be chosen.

**Solution:** DNS SD must list **every metrics endpoint**, such as a set of A records containing each backend's IP, or a set of SRV records pointing to each instance's host/port. If you need to test availability **of a single load-balanced address**, use the Blackbox Exporter to probe the service URL while still scraping **internal metrics of each instance** separately.

### DNS Round-Robin and Multi-IP A Records

Multi-record DNS A entries can help Prometheus discover multiple targets, but you must verify that the resolver consistently returns the **expected set of endpoints**. Some DNS proxies, GSLBs, or geo-DNS services return a **subset/selected address** per requester rather than all replicas.

Do not rely on A record ordering or DNS round-robin to infer scrape distribution. Prometheus aims to observe **every required metric source**; if DNS only returns a VIP or an alternating subset, use appropriate discovery (per-instance DNS SRV, file SD, Kubernetes SD, Consul SD, etc.) as supported by your infrastructure.

## 11. Stable Labels, Series Identity, and Cardinality

One metric to watch during rollouts is **how many series identities change** when the target list changes.

Suppose an exporter has 80 metric/label combinations per target:

```text
Before rollout: 3 A-record targets × 80 series/target = 240 active series
During rollout: 2 old targets + 2 new targets = 4 × 80 = 320 potentially active series
After rollout:  3 new/retained targets × 80 = 240 active series
```

Even if the final active series count remains 240, constantly changing `instance` addresses creates **series churn**: many old series become stale and many new identities begin. The TSDB must still manage metadata/indexes for historical series within retention.

### Should `instance` Be Overridden with a Stable DNS Name?

The following example **should not be used** when multiple endpoints return different data:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_name]
    target_label: instance
```

When all IPs belong to the same `metrics.orders.example.internal` record, they would share the **same `instance`**. If other labels also match, multiple exporters are forced into the same series identity, leading to duplicate samples or ambiguous data. The default `instance` from `__address__` keeps each target distinct; override it only when you have proven a **unique, stable source key** for each instance.

If a logical group name is needed, **add another label**:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_name]
    target_label: discovery_name
```

Then aggregate in PromQL:

```promql
sum by (discovery_name) (
  rate(http_requests_total{job="orders-dns-a"}[5m])
)
```

The `discovery_name` label does not replace `instance`; it allows querying by group name while keeping sources distinct.

**Do not attach fluctuating IPs, UUIDs, or request IDs to business labels unnecessarily.** `instance` from discovery is a necessary dimension for per-endpoint monitoring; `request_id` or `session_id` causes cardinality to explode without helping aggregate queries.

## 12. Hands-On Verification End-to-End from DNS to Prometheus

### Step 1 — Check DNS Records Where Prometheus Runs

On a Linux environment with `dig`:

```bash
dig +short A metrics.orders.example.internal
dig +short AAAA metrics.orders.example.internal
dig +short SRV _metrics._tcp.orders.example.internal
```

On Windows PowerShell, you can use:

```powershell
Resolve-DnsName metrics.orders.example.internal -Type A
Resolve-DnsName _metrics._tcp.orders.example.internal -Type SRV
```

The names here are **example names**; in real infrastructure, replace them with registered names. To compare authoritative and recursive resolvers, use `dig @<dns-server> ...` when authorized and the server is known. Inspect **TTL**, returned addresses, and ports, not just whether the name resolves.

In Docker or Kubernetes, check the resolver **from the same network namespace/pod** that Prometheus uses, or from a test container/pod with equivalent network/DNS configuration. Do not assume the shell inside the Prometheus image includes `dig`.

### Step 2 — Validate Configuration Before Reloading

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Verify `type`, `names`, `port` (if not SRV), `refresh_interval`, and relabeling rules. `promtool` checks **structure**, not whether resolvers will return the right IPs in the future.

### Step 3 — Check Service Discovery and Targets

In the Prometheus UI, check **Status → Service Discovery** to see candidate targets and discovery/relabeling labels, then **Status → Targets** to view scraped endpoints and recent errors. You can query via API:

```bash
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

In the API response, inspect fields such as `discoveredLabels`, `labels`, `scrapeUrl`, `health`, and `lastError` inside `data.activeTargets`. With appropriate parameters, the API can also show dropped targets. Content and API access depend on version/web configuration.

If the DNS query returns two IPs but only one target appears, check:

- Does the resolver in Prometheus's environment return the same set of IPs?
- Did a `relabel_configs` rule drop a target?
- Did two targets produce the same label set after relabeling, causing an identity collision?
- Did DNS return a load balancer VIP instead of individual IPs for the two exporters?

### Step 4 — Query Target Count and Scrape Status

```promql
# Number of targets currently monitored by Prometheus in the A-record job
count(up{job="orders-dns-a"})

# Target count by discovery name label
count by (dns_name) (up{job="orders-dns-a"})

# Which targets have failed scrapes?
up{job="orders-dns-a"} == 0

# Targets with high scrape duration?
scrape_duration_seconds{job="orders-dns-a"}

# Samples received from targets
scrape_samples_scraped{job="orders-dns-a"}
```

When discovery completely removes a job from the target set, the selector `up{job="orders-dns-a"}` can **return an empty set**; that is not `up=0`. Therefore, check **both expected target count and scrape errors**.

### Step 5 — Controlled DNS Change Test

In a lab with DNS administrative access, try this workflow:

1. Record current A records and active `instance` values.
2. Add a running, reachable exporter endpoint (e.g., `10.20.1.13:9100`) to the A record set.
3. Observe `dig`/`Resolve-DnsName` at Prometheus's resolver and wait for the discovery/scrape cycle.
4. Verify the new target in API/Targets, then query `up` and business metrics.
5. Remove the old endpoint from DNS once a replacement is ready; watch it disappear from the target set and stop generating new samples.
6. Compare series counts, historical data, and dashboard states during the change.

**Do not manipulate production DNS** solely as an exercise without a rollout/rollback plan and authorized administrators.

## 13. Alerting: Distinguishing Missing Targets from Scrape Failures

A system with **at least two replicas** needs two types of alerts:

1. **Target present but scrape fails**: `up=0`.
2. **DNS discovery returns too few or zero targets**: the number of `up` series is lower than the expected replica count, even when all remaining targets have `up=1`.

Example alert group:

```yaml
groups:
  - name: dns-service-discovery
    rules:
      - alert: OrdersDnsTargetScrapeFailed
        expr: up{job="orders-dns-a"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} failed to scrape"

      - alert: OrdersDnsMissingTargets
        expr: |
          (count(up{job="orders-dns-a"}) or vector(0)) < 2
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "DNS discovery has fewer than 2 targets for orders-dns-a"
```

Explanation of the second expression:

- `count(up{job="orders-dns-a"})` counts all present targets, including targets with `up=0`.
- When there are no targets and `count` returns an empty vector, `or vector(0)` supplies a **label-less** 0 value so the threshold comparison still evaluates.
- The threshold `2` is only accurate for a system **requiring at least two targets**. If replicas can scale down or shards change, tie the threshold to desired replicas or check divergence against an orchestration source.

This alert only indicates missing targets per **current discovery results**; it does not identify whether DNS, target relabeling, or the orchestrator is the cause. Combine Targets API, DNS lookups, and logs to investigate.

To alert when **all targets fail** while still present in discovery:

```promql
count(up{job="orders-dns-a"} == 1) == 0
```

This expression can **return empty** when no `up` series exist at all, so it does not replace a missing-target alert. Write separate conditions or use the target-threshold alert above to cover the zero-target case as well.

## 14. Troubleshooting When DNS Changes but Prometheus Has Not Updated

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Authoritative DNS changed, yet Targets still show old IPs | Resolver cache, TTL, `refresh_interval` not yet reached | Query DNS inside Prometheus environment, inspect TTL, watch refresh cycle |
| DNS lookup works on laptop, fails in Prometheus | Different DNS resolver, search domain, split-horizon, or network | Check `/etc/resolv.conf` and lookups from an equivalent container/pod |
| No targets discovered from A record | Missing `port`, wrong `type`, wrong record name, or DNS query error | `promtool`, `dig A`, logs, and Service Discovery |
| SRV provides port, yet target still fails | SRV target does not resolve or exporter port is not serving HTTP | `dig SRV`, resolve A/AAAA of SRV hostname, test TCP/HTTP from Prometheus network |
| Target appears but `up=0` | DNS succeeded, yet connection, TLS, auth, or exporter failed | Check `lastError`, `scrapeUrl`, firewall/TLS/HTTP status |
| `up=1` but metrics missing | Exporter not emitting metric, metric relabeling drop, wrong query labels | Read `/metrics`, compare selectors and rules |
| SRV points to new host, yet series keep old name | Overridden `instance`/other label or viewing historical series | Inspect final labels and query timestamp |
| After rollout, `rate()` fluctuates abnormally | Counter reset, DNS alternates backends behind one hostname/VIP | Verify each target maps to a consistent metric source |
| Cardinality grows after IP change | Each `IP:port` creates new series, possibly with dynamic metadata | Monitor `prometheus_tsdb_head_series` and new series rate |
| SRV prefers one backend, yet both are scraped | Confusing priority/weight with scrape selection | Remember SRV SD enumerates targets, not load balancing metrics |

### DNS Changes IP, but TLS Reports a Certificate Mismatch

When using `type: A` and `scheme: https`, the final target may be `IP:port`, whereas the server certificate is only valid for a **hostname**. Result: DNS SD works, but scraping fails due to hostname verification.

If all exporters present valid certificates for the same service hostname, you can configure `tls_config.server_name` to specify the name used to verify the certificate:

```yaml
scrape_configs:
  - job_name: secure-orders-dns
    scheme: https
    dns_sd_configs:
      - names: ["metrics.orders.example.internal"]
        type: A
        port: 9443
    tls_config:
      server_name: metrics.orders.example.internal
      # ca_file: /etc/prometheus/certs/internal-ca.pem
```

Only use settings matching your system's certificates and trust chain. Do not resolve errors with `insecure_skip_verify: true` as a permanent production setting. If each instance has its own certificate for its own hostname, SRV with `hostname:port` or another discovery method may make more sense.

## 15. When to Choose DNS SD, and When to Use Another Mechanism?

| Infrastructure / goal | DNS SD fits when | Consider alternatives |
| --- | --- | --- |
| VMs/bare metal with internal DNS | DNS explicitly lists exporter IPs (A/AAAA) or per-host/port (SRV) | File SD if rich custom target labels are needed |
| Containers with per-instance DNS | DNS returns every metrics endpoint | Docker SD / Swarm SD depending on orchestrator |
| Kubernetes | DNS SRV/A provides the exact metrics endpoint set | **Kubernetes SD** is usually better when pod/service metadata, namespace, labels, or readiness are needed |
| Services behind VIP/load balancer | Checking availability of a single endpoint | Blackbox probe the VIP **and** scrape individual backends via other discovery |
| Fleets with Consul/Nomad | DNS only covers minimal needs | Consul SD / Nomad SD usually offer richer metadata and filtering |
| Multi-region split-horizon DNS | Acceptable for each Prometheus to see region-local targets | Design discovery, external labels, and remote aggregation carefully |

The primary decision criterion is **whether DNS actually returns every metric source you need to observe**. Do not pick DNS SD merely because a domain name exists; user-facing DNS is usually meant for load balancing rather than listing per-replica exporters.

## 16. Exercises and Answers

### Exercise 1 — A Record Changes and Series Identity

Job `orders-dns-a` currently scrapes `10.20.1.11:9100` and `10.20.1.12:9100`. DNS removes .11 and adds .13. Each exporter emits a Counter `orders_total{status="ok"}`.

**Question:** How many active `instance` identities remain after the update? What happens to .11's data?

**Answer:** Typically two `instance` values remain: .12:9100 and .13:9100, assuming DNS refresh, relabeling, and scraping behave normally. .11's series stops receiving new samples and becomes stale for instant queries; historical data is not deleted immediately. .13 creates a new series. Range queries spanning the rollout window can still include samples from multiple instances.

### Exercise 2 — Missing Target or Scrape Failure?

Two replicas are expected. The Targets page shows one target `up=1`; the other replica was removed from DNS and no longer appears.

**Question:** Will `up == 0` fire? Which alert is appropriate?

**Answer:** Not necessarily; a target removed from discovery no longer has a current `up` series to compare to 0. Use a target-count threshold: `(count(up{job="orders-dns-a"}) or vector(0)) < 2`, combined with a separate `up == 0` alert for targets still being monitored.

### Exercise 3 — TTL and Refresh Interval

A record has a 120-second TTL; `refresh_interval: 30s` and `scrape_interval: 15s`. An operator changes the A record and expects Prometheus to definitely see the new IP after 30 seconds.

**Answer:** There is no such guarantee. The resolver can return cached records per TTL, and DNS networking can introduce delay. Check the resolver Prometheus uses, returned data at each point in time, and when the target is added to scraping.

### Exercise 4 — One VIP Returning Metrics from Multiple Backends

A DNS A record points only to a load balancer; three scrapes alternate between backends with Counters 100, 450, and 115.

**Answer:** This is not a single monotonically increasing Counter. Prometheus can mix samples from multiple backends under the same `instance` label, leading to false reset detection and wrong rates. Each metric source needs its own target, or semantically proper aggregation at the source—do not put exporters behind a random LB.

### Exercise 5 — Write an SRV Config with Metadata

**Requirement:** Discover exporters under `_metrics._tcp.orders.example.internal`, refresh every 45 seconds, and store the group label as `discovery_name`.

**Answer:**

```yaml
scrape_configs:
  - job_name: orders-srv
    dns_sd_configs:
      - names: ["_metrics._tcp.orders.example.internal"]
        type: SRV
        refresh_interval: 45s
    relabel_configs:
      - source_labels: [__meta_dns_name]
        target_label: discovery_name
```

No `port` is needed in DNS SD because SRV records include the port. For the target to be `up=1`, each SRV target's hostname must resolve and the exporter port must accept connections from Prometheus.

## 17. Checklist When Bringing DNS SD to Production

1. Confirmed DNS records **list each exporter to scrape**, not just a load-balanced VIP?
2. Chosen the correct `type` (A/AAAA/SRV) and specified `port` when required by the record type?
3. Verified DNS names, DNS resolvers, and `/etc/resolv.conf` **inside the Prometheus environment**?
4. Understood `refresh_interval` does not equal DNS TTL and does not guarantee a fixed cutover time?
5. Checked `__meta_dns_name` and SRV metadata in **Service Discovery**?
6. Checked whether any relabeling rules drop targets or cause two targets to share identical final labels?
7. Do `job`/`instance` and public labels maintain **distinct source identities** across replicas?
8. Tested DNS rollouts: adding targets, removing targets, changing IPs, changing SRV ports, changing A behind SRV?
9. Distinguished `up=0`, `probe_success=0`, and **absence of an `up` series**?
10. Have alerts checking **expected target count** and separate alerts checking scrape failures?
11. Verified TLS, authentication, and network policies from Prometheus to exporters?
12. Monitored cardinality, series churn, sample counts, and TSDB performance after changes?
13. If pod/namespace/ready-state metadata is needed, evaluated Kubernetes/Consul/file SD instead of pure DNS?
14. Have a DNS record rollback plan and a way to verify targets return to operation?

**Conclusion:** DNS SD helps Prometheus maintain its scrape endpoint list as infrastructure changes, but **DNS is only a target discovery source**. Operational success requires three layers to align: **accurate DNS records visible to the resolver; final target labels preserving each source's identity; and scrape/PromQL/alerting confirming real data**. In particular, **changing an A record usually changes the target `IP:port`**, whereas **changing the IP behind a fixed SRV hostname may not change series identity** — an important distinction when analyzing Counter resets, staleness, cardinality, and Grafana charts.

### Official References

- [Prometheus – Configuration: DNS service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#dns_sd_config)
- [Prometheus – Service discovery and target relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus – Data model: series identity](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – PromQL basics and lookback/staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – HTTP API: targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
