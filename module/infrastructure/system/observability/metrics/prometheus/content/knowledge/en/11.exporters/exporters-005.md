# Multi-Target Exporter Pattern and Target Parameter Passing

In a Prometheus system, not every service exposes a **/metrics** endpoint providing internal metrics. For a website, external API, TCP endpoint, DNS server, or TLS certificate, you sometimes need to know **whether the target is reachable and responds as expected** rather than reading Counters/Gauges emitted by the application itself. This is the problem solved by the **multi-target exporter**: a single exporter receives the **address to check** via an HTTP parameter, actively probes that target, and returns metrics for Prometheus to scrape.

The most common example is **Prometheus Blackbox Exporter**. When Prometheus wants to check multiple websites, it does not send HTTP scrapes directly to those websites expecting Prometheus exposition back. Instead, Prometheus calls **/probe?target=...&module=...** on Blackbox Exporter; the exporter performs the HTTP/TCP/DNS/ICMP probe against the target.

This lesson belongs to the **Exporter** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects the scrape model, service discovery, relabeling, label design, PromQL, recording/alerting rules, Grafana, and cardinality operations into a complete deployment workflow. **The core goal** is understanding how target addresses are passed into the **target** query parameter, avoiding confusing the exporter address with the probed target address, and designing monitoring that distinguishes **exporter failures** from **target system failures**.

After this lesson, you will be able to:

1. Explain the **one exporter → many probe targets** architecture, as opposed to **one exporter per service**.
2. Configure a Blackbox Exporter job in the exact order **__address__ → __param_target → instance → exporter __address__**.
3. Use **module** to select the probe type and interpret **probe_success**, **probe_duration_seconds**, and **up**.
4. Combine static/file-based discovery, service/team labels, PromQL, and alerting rules for real operational goals.
5. Identify latency, concurrency load, SSRF, cardinality, and single-point-of-failure risks on the exporter.

## 1. Why Do We Need a Multi-Target Exporter?

### 1.1. Direct Scraping vs. Probing Through an Exporter

**Direct scrape:** the application is Prometheus-instrumented or has a sidecar exporter beside it.

~~~text
Prometheus  ──GET /metrics──>  checkout:9090
            <──Counter/Gauge/Histogram samples──
~~~

**Probing many targets through one exporter:**

~~~text
                               ┌── HTTP GET https://shop.example.org/health
Prometheus ──GET /probe──────> │
            ?target=...        ├── TCP connect db.example.org:5432
            &module=...        │
                               └── DNS query dns.example.org
                         Blackbox Exporter
Prometheus <── probe_success, probe_duration_seconds, ... ──
~~~

In the second model, Prometheus **scrapes the exporter**, not the target URLs. The exporter selects the protocol, timeout, and checks according to the module.

~~~mermaid
flowchart LR
  P["Prometheus"] -->|"GET /probe?target=URL&module=http_2xx"| B["Blackbox Exporter :9115"]
  B -->|"HTTP probe"| T1["Website / API"]
  P -->|"GET /probe?target=host:port&module=tcp_connect"| B
  B -->|"TCP connect"| T2["TCP service"]
  B -->|"Metrics exposition"| P
  P --> TS[("Prometheus TSDB")]
  TS --> G["PromQL / Grafana / alerting"]
~~~

**One scrape probes one destination for one configured target.** A single exporter serves many probe requests (potentially concurrently); it does not mean that when Prometheus calls **/metrics** on the exporter, the exporter automatically scans all websites configured in Prometheus.

### 1.2. Distinguish Three Target Concepts

| Term | Example | Role |
|---|---|---|
| **Probe target** | **https://shop.example.org/health** | The actual URL/host being checked |
| **Exporter endpoint** | **blackbox-exporter:9115** | The service receiving `/probe` requests and performing checks |
| **Prometheus scrape target** | Combined URL **http://blackbox-exporter:9115/probe?module=http_2xx&target=...** | The HTTP endpoint Prometheus actually calls during a scrape |

Prometheus still refers to each entry in a scrape job's **targets** list as a target. In the multi-target pattern, that entry before relabeling is typically the **address to probe**; after relabeling, **__address__** becomes the **exporter address**, while the probed URL is preserved in **__param_target**.

Without separating these three roles, common mistakes arise: mistakenly scraping websites as Prometheus metrics, setting **instance** to the exporter instead of the website, or firing exporter-error alerts when a website itself is down.

### 1.3. When Is It Appropriate?

- **Blackbox HTTP:** verifies a URL returns expected HTTP status codes, TLS/redirects/latency as expected.
- **TCP:** verifies a connection can be opened to host:port; does not prove SQL queries or internal business logic work.
- **ICMP:** tests network reachability via ping when required privileges exist; blocked ICMP does not always mean service failure.
- **DNS:** sends configured DNS queries; distinguishes query success from answer content quality.
- **SNMP exporter:** another multi-device pattern where the exporter receives a target or device parameter and scrapes devices over SNMP; endpoint and module syntax differ from Blackbox Exporter.

**Do not use blackbox probes as a full replacement for internal instrumentation.** Probes measure reachability from an observation vantage, whereas in-app metrics measure request rate, error rate, CPU, queues, latency histograms, and business events. Combine both to separate external access-path failures from internal processing errors.

## 2. API Mechanics: /probe and the target Parameter

Blackbox Exporter commonly serves HTTP on port **9115**. The exporter's self-monitoring endpoint is **/metrics**; the endpoint executing destination probes is **/probe**.

An illustrative request:

~~~text
GET http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fshop.example.org%2Fhealth
~~~

Two key query parameters:

| Parameter | Example | Purpose |
|---|---|---|
| **target** | **https://shop.example.org/health** | Destination address for the exporter to check |
| **module** | **http_2xx** | Module name defined in exporter config, selecting prober and check rules |

You can invoke it manually with **curl**:

~~~bash
curl -G \
  --data-urlencode "module=http_2xx" \
  --data-urlencode "target=https://shop.example.org/health" \
  http://blackbox-exporter:9115/probe
~~~

Using **--data-urlencode** or letting Prometheus construct the URL avoids issues when targets contain **:**, **/**, **?**, or **&**. In Prometheus config files, write the URL unencoded in **static_configs.targets**; do not manually percent-encode URLs in target lists.

The response may contain:

~~~text
# HELP probe_success Displays whether or not the probe was a success
# TYPE probe_success gauge
probe_success 1

# HELP probe_duration_seconds Returns how long the probe took to complete in seconds
# TYPE probe_duration_seconds gauge
probe_duration_seconds 0.134

probe_http_status_code 200
~~~

These numbers are illustrative. Exact metric names and sets vary by module, exporter, and version. A failed probe **usually still returns a successful HTTP response from the exporter itself with probe_success 0**; never rely on HTTP 200 from **/probe** to conclude a website is healthy.

### 2.1. /metrics Differs from /probe

~~~bash
# Monitor the exporter process itself:
curl http://blackbox-exporter:9115/metrics

# Perform an HTTP probe against a website:
curl -G --data-urlencode "module=http_2xx" \
     --data-urlencode "target=https://shop.example.org/health" \
     http://blackbox-exporter:9115/probe
~~~

- **/metrics** reports internal exporter metrics, such as Go runtime, process, and exporter-supported stats.
- **/probe** produces metrics about probing one specific target and is scraped by Prometheus per target.
- **Do not configure a probe job with metrics_path: /metrics** if your goal is checking websites. A separate `/metrics` job is useful for monitoring Blackbox Exporter as a service.

### 2.2. Blackbox Exporter Does Not Inherently Know the Target List

The list of endpoints is managed via **Prometheus static_configs/file_sd/kubernetes_sd or another discovery source**. Each target triggers a **/probe** call per scrape interval. The exporter only learns the target from the request's `target` parameter.

Example:

~~~text
Targets in Prometheus:
https://shop.example.org/health
https://payments.example.org/ready
https://accounts.example.org/login

HTTP requests to one Blackbox Exporter:
GET /probe?target=https://shop.example.org/health&module=http_2xx
GET /probe?target=https://payments.example.org/ready&module=http_2xx
GET /probe?target=https://accounts.example.org/login&module=http_2xx
~~~

This decouples the **lifecycle of the monitored service list** from the **exporter binary deployment**. Adding a new website only requires updating Prometheus discovery, not spinning up a dedicated exporter per website.

## 3. Configuring Blackbox Exporter: Declaring Modules

Blackbox Exporter reads a separate config file (e.g., **blackbox.yml**). This file is **different from** Prometheus's **prometheus.yml**. Below is a basic module example:

~~~yaml
modules:
  http_2xx:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: [] # Accepts 2xx codes by default.
      preferred_ip_protocol: ip4

  tcp_connect:
    prober: tcp
    timeout: 5s
~~~

- **prober: http:** checks HTTP communication against the input URL.
- **prober: tcp:** attempts a TCP connection to host:port.
- **timeout:** caps module probe execution time, also bounded by the scrape timeout passed by Prometheus.
- **valid_status_codes: []** in the HTTP prober uses the default **2xx** success range; accepting other codes must be configured deliberately rather than treating all errors as success.
- **preferred_ip_protocol:** can prefer IPv4 when IPv6 is unavailable, though this choice should match actual networking.

The exporter must be started pointing to its configuration, for example:

~~~bash
blackbox_exporter --config.file=/etc/blackbox_exporter/blackbox.yml
~~~

Paths, binary names, container deployments, or service managers may vary in your environment. Do not run this command on production while learning; use an authorized sandbox/lab.

### 3.1. Probe Steps and Results

An HTTP probe can:

1. Resolve DNS for the hostname in the URL.
2. Open a TCP connection to the target address.
3. Perform a TLS handshake if HTTPS.
4. Send the HTTP request as configured.
5. Handle redirects and validate response/status/body/headers per module.
6. Emit metrics, where **probe_success** indicates whether module criteria were met.

**probe_success=1** only states that **from the exporter's vantage, with that module, at that moment**, the check passed. It **does not prove full user experience or that every application replica is healthy**.

For example, **http_2xx** may succeed while the home page returns 200 even though checkout fails. Deeper business verification requires properly designed readiness/health endpoints or request-level metrics and distributed tracing.

### 3.2. Choosing Modules by Target Type

| Target to check | Suggested module | How to write target | Meaningful outcome |
|---|---|---|---|
| HTTPS website | **http_2xx** | https://site.example.org/health | HTTP response satisfies module criteria |
| API readiness | **http_2xx** | https://api.example.org/ready | Readiness endpoint is reachable |
| TCP port | **tcp_connect** | db.example.org:5432 | TCP connection established |
| DNS resolver | A specifically declared **dns** module | DNS server expected by prober | DNS query succeeds per criteria |
| ICMP to host | A declared **icmp** module | host.example.org | ICMP probe succeeds if network/permissions allow |

**Do not pass an https://... URL to tcp_connect**, which expects `host:port`. Conversely, HTTP modules require a full URL with scheme per config. Target format and module must match for probes to make sense.

Some probe types require OS privileges, network namespaces, DNS policies, and firewall rules; for example, ICMP often requires raw socket capabilities or equivalent. Never broaden privileges unnecessarily just for an exercise.

## 4. Configuring Prometheus: Passing Targets via Relabeling

This is the centerpiece of the multi-target exporter pattern. A Prometheus job uses **metrics_path: /probe** together with **relabel_configs** to move each destination address into a query parameter and rewrite the scrape destination to Blackbox Exporter.

~~~yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s

    params:
      module: [http_2xx]

    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
          - https://accounts.example.org/login
        labels:
          environment: production
          team: platform

    relabel_configs:
      # 1. Initial __address__ holds the target URL.
      - source_labels: [__address__]
        target_label: __param_target

      # 2. Keep the target URL under the instance label for later querying.
      - source_labels: [__param_target]
        target_label: instance

      # 3. Prometheus must actually scrape Blackbox Exporter.
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**The three rules must stay in order**, because rule 1 must read **__address__** while it **still holds the real website URL**. Rewriting **__address__** to the exporter too early causes later rules to set **target=blackbox-exporter:9115**, making the exporter probe itself or the wrong address.

### 4.1. Label Progression Across the Three Rules

For the first target **https://shop.example.org/health**:

| Stage | **__address__** | **__param_target** | **instance** |
|---|---|---|---|
| Discovery/static target | https://shop.example.org/health | Not set | Not auto-assigned yet |
| After rule 1 | https://shop.example.org/health | https://shop.example.org/health | Not set |
| After rule 2 | https://shop.example.org/health | https://shop.example.org/health | https://shop.example.org/health |
| After rule 3 | **blackbox-exporter:9115** | https://shop.example.org/health | https://shop.example.org/health |

Prometheus then issues a request logically equivalent to:

~~~text
http://blackbox-exporter:9115/probe
  ?module=http_2xx
  &target=https%3A%2F%2Fshop.example.org%2Fhealth
~~~

In the **final time series**:

~~~text
probe_success{
  job="blackbox-http",
  instance="https://shop.example.org/health",
  environment="production",
  team="platform"
} 1
~~~

**__param_target and __address__ are internal labels** used to construct the HTTP scrape request; they are not persisted as labels in TSDB. **instance** is set intentionally to preserve the probed target's identity in the metric.

### 4.2. Why Not Only Rewrite __address__?

If you only write:

~~~yaml
relabel_configs:
  - target_label: __address__
    replacement: blackbox-exporter:9115
~~~

Prometheus scrapes **/probe** **without a target parameter**. The exporter does not know which URL to check. Even with `params.module` configured, a missing **target** is an invalid probe request.

If you populate **__param_target** properly but omit setting **instance**, Prometheus defaults `instance` to the final scrape address, namely **blackbox-exporter:9115**. Multiple URLs probed via the same exporter then become indistinguishable by **instance**, or even collide in series identity when other labels match. Always preserve the target URL in a durable label like **instance** or a well-governed **probe_target** label.

### 4.3. Common Failure When Leaving the Website as Final Scrape Address

If you forget the rule rewriting **__address__** to the exporter, Prometheus may attempt to scrape:

~~~text
https://shop.example.org/health/probe?module=http_2xx&target=...
~~~

or an ill-formed URL combining the job's scheme/path. Regular websites do not serve Prometheus metrics there, so scraping fails or returns invalid content. Always inspect **Scrape URL** under **Status → Targets** rather than relying only on reading YAML.

### 4.4. Internal Labels for URLs vs. Metric Labels for PromQL

| Label | When used? | Meaning |
|---|---|---|
| **__address__** | Target relabeling and HTTP request construction | Final exporter address to call |
| **__param_target** | Target relabeling, query parameter construction | Value of `/probe`'s **target** parameter |
| **__param_module** | Target relabeling, if set | Value of `/probe`'s **module** parameter |
| **__metrics_path__** | Target relabeling | Scrape path, here **/probe** |
| **instance** | Retained in time series | Actual probe address or target identifier |
| **job** | Retained in time series | Scrape job name |
| **team**, **environment** | Target labels | Operational grouping |

Labels prefixed with **__** are internal and normally dropped before final label creation, except those with special roles in the pipeline. **Never write PromQL using __param_target** to search for probes: it does not persist in TSDB; use **instance** or a stored target label.

## 5. Passing Module Per Target

A job with **params.module: [http_2xx]** applies one default module to every probe. When checking both HTTPS and TCP, you can split into **two jobs** for simpler administration, or use **__param_module** to pick the module from each target's labels.

### 5.1. Two Separate Jobs: Simple and Easy to Verify

~~~yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115

  - job_name: blackbox-tcp
    metrics_path: /probe
    params:
      module: [tcp_connect]
    static_configs:
      - targets:
          - db.example.org:5432
          - cache.example.org:6379
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Advantages:** with two jobs, each module, target group, scrape interval, timeout, and label set is managed independently. Queries can select **job="blackbox-http"** or **job="blackbox-tcp"** directly. The trade-off is repeating three relabel rules, usually acceptable for a small number of modules.

### 5.2. One Job, Multiple Modules via the probe_module Label

~~~yaml
scrape_configs:
  - job_name: blackbox-mixed
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s
    params:
      module: [http_2xx]

    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
        labels:
          probe_module: http_2xx
          team: web

      - targets:
          - db.example.org:5432
          - cache.example.org:6379
        labels:
          probe_module: tcp_connect
          team: platform

    relabel_configs:
      # Accept only operationally approved modules.
      - source_labels: [probe_module]
        regex: "http_2xx|tcp_connect"
        action: keep

      # Override default module parameter using target label.
      - source_labels: [probe_module]
        target_label: __param_module

      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

At runtime:

- Target **https://shop.example.org/health** has **probe_module=http_2xx**; the scrape URL contains **module=http_2xx**.
- Target **db.example.org:5432** has **probe_module=tcp_connect**; the scrape URL contains **module=tcp_connect**.
- **probe_module** is a regular label retained on the final series unless dropped; useful for dashboards or alert routing.
- **__param_module** is an internal label controlling the URL parameter and does not appear in TSDB.

**Never accept arbitrary module names from untrusted sources.** Module names must exist in **blackbox.yml**, and module selection dictates which network actions the exporter performs. The `keep` rule above provides one layer filtering unwanted values; network controls and endpoint protection remain mandatory.

### 5.3. How Do Module Timeout and Scrape Timeout Interact?

Suppose module **http_2xx.timeout=5s** and Prometheus **scrape_timeout=10s**. The practical goal is for the probe to finish within the tighter limit while leaving enough time for the exporter to serialize and return the HTTP response.

If you set **module.timeout=15s** with **scrape_timeout=5s**, Prometheus gives up waiting before the exporter replies; **up=0** occurs due to scrape timeout, and **probe_success** may lack a sample for that cycle.

Some Blackbox Exporter versions use the remaining scrape timeout sent via Prometheus headers as the effective probe cap. Therefore, never treat module timeout and scrape timeout as additive. Design so that:

- **scrape_timeout** is less than or equal to **scrape_interval** as required by configuration rules.
- **module timeout** sits meaningfully below scrape timeout to leave headroom for overhead and networking.
- Headroom accounts for DNS, TCP, TLS, redirects, and concurrency load.
- Alerting uses an appropriate **for** duration to avoid noise from isolated brief timeouts.

### 5.4. Preserve Module Semantics When Designing Dashboards

Do not compare `probe_success` across HTTP, TCP, and ICMP as if they verify the same condition. A **successful TCP connect** only confirms a socket opened; a **successful HTTP 2xx probe** additionally verifies the HTTP response satisfies module criteria.

In summary charts, group by **job**, **probe_module**, **service**, or **team** and document success criteria. If a target runs multiple probe types, keep a label distinguishing modules so TSDB series identities never collide.

## 6. From Static Targets to File-Based / Service Discovery

Target lists grow and shrink with deployments. You should never have to modify the Blackbox Exporter binary for individual URLs. Prometheus provides discovery mechanisms; here we illustrate **file_sd_configs** for ease of verification, then connect to Kubernetes and dynamic environments.

### 6.1. Discovery Files List Real Targets, Not the Exporter

Example **discovery file contents** managed outside the main config:

~~~yaml
- targets:
    - https://shop.example.org/health
    - https://payments.example.org/ready
  labels:
    environment: production
    team: web
    service: checkout

- targets:
    - https://staging.example.org/health
  labels:
    environment: staging
    team: web
    service: checkout
~~~

This is **illustrative data** for `file_sd`, not a file to create in this lesson's repository. Place the file where Prometheus can read it, with proper update workflows and file permissions.

Prometheus job:

~~~yaml
scrape_configs:
  - job_name: blackbox-http-file-sd
    metrics_path: /probe
    params:
      module: [http_2xx]
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/blackbox-http.yml

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Subtle detail:** the **environment=production** rule runs **before rewriting the scrape address**. Staging targets are dropped **before any HTTP request**, so they are never probed by this job. If staging also needs monitoring, create a dedicated job or adjust the `keep` policy intentionally.

### 6.2. How Does File SD Handle Target Changes?

When a new URL is added to `file_sd`, Prometheus loads the updated targets via file service discovery and scrapes them through the exporter. When a URL is removed, Prometheus stops scraping it in that job; historical series remain until retention expires.

Thus, monitor both aspects:

- **Probe failure:** the target remains in Active targets, **up** is usually 1, yet **probe_success=0**.
- **Target dropped from discovery / by relabeling:** current **up/probe_success series may disappear**, because Prometheus no longer scrapes that target.

A complete health inventory needs an external reference for expected target counts; checking **probe_success == 0** alone will not detect targets dropped from discovery.

### 6.3. Tips for Kubernetes Discovery

In Kubernetes, probe destinations can come from Services, Ingresses, or custom discovery. In **relabel_configs**, you typically:

1. Select the intended objects, namespaces, or annotations to probe.
2. Assemble hostname, scheme, and path into the **target URL** following a safe convention.
3. Place that URL into **__param_target**.
4. Preserve it in **instance** or a stable **probe_target** label.
5. Rewrite **__address__** to the Blackbox Exporter Service/Pod.
6. Retain only labels such as **namespace**, **service**, and **environment** needed for dashboards and alerts.

Never copy all Kubernetes labels unconditionally onto metrics: rollout-specific metadata creates **cardinality/series churn**. If endpoint URLs embed dynamic Pod-UID hostnames, consider probing stable Services/DNS names or explicitly scoping per-Pod probes.

### 6.4. Domains, IP Addresses, and Network Placement

Target addresses must be **reachable from where Blackbox Exporter runs**. Prometheus does not connect directly to the website during probing; therefore:

- Prometheus needs connectivity **to exporter:9115**.
- The exporter needs DNS, routing, proxies/firewalls, and TLS trust to reach **the target**.
- If the exporter runs inside an internal-only cluster, probing an external Internet site may fail even if applications reach it via another egress proxy.
- If the exporter runs outside the cluster, probe success reflects **external reachability**, not internal Pod-to-Pod connectivity.

**Exporter placement defines monitoring semantics.** To measure reachability across multiple networks, deploy exporters in multiple locations and attach a **probe_location** label per vantage; preserve distinct series identities whenever multiple exporters probe the same URL.

## 7. Meaning of up vs. probe_success: Two Different Signals

This is the single most important distinction when operating a multi-target exporter.

- **up**: metric **generated by Prometheus** showing whether scraping **Blackbox Exporter /probe** succeeded at the scrape/parse/ingest level.
- **probe_success**: metric **generated by Blackbox Exporter** showing whether **probing the actual target** satisfied module criteria.

| Scenario | up | probe_success | Correct conclusion |
|---|---:|---:|---|
| Exporter returns valid metrics; website returns HTTP 200 matching module | 1 | 1 | Both scrape path and target probe succeeded |
| Exporter returns valid metrics; website returns HTTP 503 | 1 | 0 | Exporter was scraped, but target failed HTTP probe |
| Exporter returns valid metrics; target DNS fails | 1 | 0 | Probe failed due to target resolution/connection error |
| Exporter unreachable, `/probe` returns HTTP error, or scrape times out | 0 | Often missing for failed cycle | Scrape/exporter/config failure |
| Target removed from discovery | No new series for target | No new series | No scrape/probe occurred for that target |
| Exporter returns valid metrics; TCP connects while SQL query fails | 1 | 1 for `tcp_connect` | TCP port is open; does not prove SQL business health |

**Never assume a website returning HTTP 503 causes up=0.** In most cases Blackbox Exporter still returns a valid metrics payload with **probe_success=0**. Certain exporter errors (like an invalid module name or missing required parameters) can cause the HTTP scrape itself to fail, so inspect **Last Error** in the Targets UI.

### 7.1. Probe Health Queries

~~~promql
probe_success{job="blackbox-http"}
~~~

Series with **value=1** satisfied the module; **value=0** did not. Group by `instance`, `service`, or `environment` to locate failing URLs.

**Targets failing probes:**

~~~promql
probe_success{job="blackbox-http"} == 0
~~~

**Failed exporter scrapes:**

~~~promql
up{job="blackbox-http"} == 0
~~~

These two expressions complement each other; neither replaces the other. Missing metrics caused by targets vanishing from discovery require separate monitoring via inventory or expected series/target counts.

### 7.2. Probe Duration

~~~promql
probe_duration_seconds{job="blackbox-http"}
~~~

**probe_duration_seconds** reports probe duration in seconds and acts as a **Gauge**, not a Counter. Never write **rate(probe_duration_seconds[5m])** and call it "average duration."

To compute average duration over a window across **probes that yielded samples**:

~~~promql
avg_over_time(
  probe_duration_seconds{job="blackbox-http"}[10m]
)
~~~

Maximum probe duration observed in the window:

~~~promql
max_over_time(
  probe_duration_seconds{job="blackbox-http"}[10m]
)
~~~

These summarize **sampled probe checks**, not latency percentiles of real user requests. To compute production p95 latency, use Histogram instrumentation inside the application or an appropriate measurement system.

### 7.3. Probe Success Ratio Over a Window

~~~promql
avg_over_time(
  probe_success{job="blackbox-http"}[30m]
)
~~~

Since **probe_success** is typically 0 or 1, the 30-minute average gives the ratio of **sampled probes in the window** that succeeded. For example, 18 successes and 2 failures yield **0.9**.

**Warning:** if the exporter could not be scraped, those cycles may **have no probe_success sample** and thus drop out of the denominator. Dashboards and alerts must also monitor **up** or a dedicated scrape-health indicator. Never blindly treat **avg_over_time(probe_success)** as an exact user-facing SLA.

### 7.4. Detailed HTTP Metrics

Depending on HTTP module and exporter version, the exporter may emit:

~~~promql
probe_http_status_code{job="blackbox-http"}
~~~

~~~promql
probe_http_duration_seconds{job="blackbox-http",phase="connect"}
~~~

~~~promql
probe_http_duration_seconds{job="blackbox-http",phase="tls"}
~~~

Phases such as resolve, connect, tls, processing, and transfer help separate DNS/handshake/server-response latency when available. Do not assume every prober emits HTTP metrics; **tcp_connect** will not produce these series.

**Do not use**:

~~~promql
histogram_quantile(0.95, probe_duration_seconds)
~~~

because **probe_duration_seconds** is a per-probe duration Gauge, not histogram buckets. Likewise, do not treat **increase(probe_success[5m])** as a Counter.

## 8. Recording Rules, Alertmanager, and Grafana Dashboards

A probe dashboard should separate at least **two layers**: exporter scrape health and target probe results. Showing a single "Availability" panel backed only by **up** can stay completely green while every monitored website is returning HTTP 503.

### 8.1. Recording Rules for Success Ratio and Latency

Example rule file loaded via Prometheus **rule_files**:

~~~yaml
groups:
  - name: blackbox-observability
    interval: 30s
    rules:
      - record: blackbox_target:probe_success:ratio30m
        expr: |
          avg_over_time(
            probe_success{job="blackbox-http"}[30m]
          )

      - record: blackbox_target:probe_duration_seconds:max10m
        expr: |
          max_over_time(
            probe_duration_seconds{job="blackbox-http"}[10m]
          )
~~~

Both recording rules produce **float** series carrying the PromQL result's labels. Recording an expression does not turn the input metric into a Counter or Histogram. **30m success ratio** is computed over probes with samples, excluding failed exporter scrapes or targets dropped from discovery.

**TSDB load note:** with thousands of URLs, recording rules saved **per instance** create thousands of extra time series. Persist only recording rules actually used by dashboards/alerts; avoid creating copies for every 1m/5m/10m/30m window without a clear use case.

### 8.2. Separate Alerts for Probe Failures and Scrape Failures

~~~yaml
groups:
  - name: blackbox-alerts
    interval: 30s
    rules:
      - alert: BlackboxProbeFailed
        expr: |
          probe_success{job=~"blackbox-http|blackbox-tcp"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Probe failed: {{ $labels.instance }}"
          description: "Check module type, DNS/TCP/TLS/HTTP, and exporter placement."

      - alert: BlackboxExporterScrapeFailed
        expr: |
          up{job=~"blackbox-http|blackbox-tcp"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape /probe: {{ $labels.instance }}"
          description: "Check Blackbox Exporter, network, timeouts, or /probe configuration."
~~~

**BlackboxProbeFailed** signals that **the target failed its probe** while the exporter returned samples. **BlackboxExporterScrapeFailed** signals that **Prometheus failed to collect probe metrics** from the exporter; in that state you cannot tell whether the real target is healthy.

Both alerts may fire together during complex failures or state transitions. Configure **Alertmanager grouping, inhibition, and routing** operationally to avoid alert spam without hiding real root causes.

### 8.3. Alerting on Targets Disappearing from Discovery

**probe_success == 0** **cannot detect a target that stopped producing series**. When monitoring a critical endpoint from a controlled list, define an alert naming the exact instance:

~~~yaml
groups:
  - name: blackbox-inventory-alerts
    rules:
      - alert: CriticalCheckoutProbeMissing
        expr: |
          absent_over_time(
            probe_success{
              job="blackbox-http",
              instance="https://shop.example.org/health"
            }[5m]
          )
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Probe results missing for critical checkout website"
~~~

This checks for **no samples within the window**, without distinguishing exporter outage, discovery drop, or selector mismatch. It fits **explicitly configured critical URLs**; it will not automatically enumerate all previously known URLs that disappeared.

For thousands of dynamic URLs, maintain an **expected source inventory** or check discovery counts/coverage. Do not try to use **absent_over_time** with wildcard matchers to list removed targets without a reference catalog.

### 8.4. Aggregate Success Rate and Its Limits

To check the fraction of probe targets succeeding at a point in time:

~~~promql
avg(probe_success{job="blackbox-http"})
~~~

This is the **fraction of currently sampled probe series** equal to 1 at query time. It is not a "% of successful user traffic" SLO, because a site handling one million requests carries the same weight as a rarely visited site.

Similarly, **avg_over_time(probe_success[30m])** per target does not automatically compute a system-wide success rate when scrape counts differ across targets. For SLO reporting, define weighting, valid attempt counts, probe locations, and missing-sample handling.

### 8.5. Recommended Grafana Panels

| Panel | Suggested PromQL | Operational question |
|---|---|---|
| **Target status** | `probe_success{job="blackbox-http"}` | Which URLs are failing? |
| **Exporter scrape status** | `up{job="blackbox-http"}` | Can Prometheus still reach the exporter? |
| **Probe latency** | `probe_duration_seconds{job="blackbox-http"}` | Which endpoints are slow from the probe vantage? |
| **HTTP status** | `probe_http_status_code{job="blackbox-http"}` | What HTTP response codes are returned? |
| **Success ratio 30m** | `avg_over_time(probe_success{job="blackbox-http"}[30m])` | Ratio of sampled probes succeeding in window |
| **TLS certificate age** | `(probe_ssl_earliest_cert_expiry - time()) / 86400` | Days left until observed certificate expires |

**probe_ssl_earliest_cert_expiry** is a Unix timestamp (seconds) emitted by some HTTP/TLS probes. Use this expression only when the metric actually exists and reflects the intended certificate; it may be absent for non-TLS HTTP or failed TLS handshakes. Where strict certificate chain/hostname validation is required, configure module TLS settings and test directly.

To alert before certificate expiry, consider:

~~~promql
(probe_ssl_earliest_cert_expiry - time()) / 86400 < 14
~~~

Add conditions verifying the TLS probe actually produced samples and labels match expectations, avoiding misreading a vanished series as a valid cert. The 14-day threshold is illustrative; choose according to your organization's certificate renewal policy.

## 9. Security: The `/probe` Endpoint Can Be Abused

Because Blackbox Exporter takes **target** from an HTTP query parameter and opens outbound connections to it, **/probe** can act as a **remote network access tool** if exposed openly without controls. This resembles **Server-Side Request Forgery (SSRF)**.

### 9.1. Risk Scenario

An exporter running inside a private network may reach internal services inaccessible from the public Internet. If anyone can invoke:

~~~text
/probe?target=http://127.0.0.1:...&module=http_2xx
/probe?target=http://internal-service:...&module=http_2xx
~~~

unauthorized callers can force the exporter to probe internal addresses. Even without full response bodies, **metrics, HTTP codes, timings, and errors** can leak network state.

Never use this example to scan unauthorized internal addresses. In production, treat **/probe** as a sensitive outbound-connection interface, not a harmless public metrics page.

### 9.2. Guardrails to Implement

1. **Restrict who can call `/probe`:** allow only authorized Prometheus servers/jobs via firewalls, private services, reverse proxies, and authentication.
2. **Restrict where the exporter can connect:** enforce network policies, egress ACLs, DNS policies, proxies, and network segmentation per architecture.
3. **Disallow arbitrary module selection:** define only needed modules and constrain `module` label values from discovery.
4. **Govern target lists:** review `file_sd`/SD sources or Kubernetes resources that can inject URLs.
5. **Never embed secrets in target URLs:** `user:password`, query-string tokens, or sensitive paths end up in labels, logs, and metric storage if targets become **instance**.
6. **Cap resources:** set appropriate timeouts, concurrency, CPU/memory limits, target counts, and scrape intervals to prevent exporter overload.
7. **Protect exporter config:** if HTTP probes require bearer tokens, basic auth, TLS private keys, or custom headers, manage them via secret stores and RBAC; keep sensitive values out of docs and discovery files.

**Never rely on Prometheus relabel filtering as your sole security boundary.** Anyone able to reach the exporter directly bypasses Prometheus filters. Enforce network and access controls at the exporter itself.

### 9.3. Watch Out for Redirects and DNS Changes

A seemingly safe hostname may return redirects or resolve to different IP addresses over time. When enforcing domain/URL allowlists, account for:

- DNS resolutions performed by the exporter on its live network.
- Policies for redirects, HTTP proxies, and permitted CIDRs.
- IPv4/IPv6 handling, DNS rebinding, and egress controls.
- Which hosts/ports TCP/HTTP modules can reach.

A `keep` rule matching **team="platform"** does not inspect whether a URL resolves to a private IP. Network policies must be enforced at an authoritative network layer.

### 9.4. Securing Metric Data

If a URL contains a query string like **?access_key=...** and is stored in **instance**, that secret flows into TSDB, WAL, remote write, and dashboards. Instrument **health/ready endpoints that require no URL secrets**. When authentication is unavoidable, configure it inside the exporter module or a secure proxy and ensure logs/traces do not leak it.

Never put full HTTP response bodies into metric labels. Prometheus is a time-series metrics system, not a store for response payloads or PII.

## 10. Capacity Planning: Many Targets Sharing One Exporter

One exporter can serve many probe requests, but its capacity is not unlimited.

### 10.1. Estimating Probe Rate

Suppose **600 URLs**, each scraped once every **30 seconds**:

~~~text
600 URLs / 30 seconds = average 20 probes/second
~~~

If each probe averages **0.2 seconds**, ideal average concurrent probes is roughly:

~~~text
20 probes/second × 0.2 seconds/probe ≈ 4 concurrent probes
~~~

This is an idealized throughput-duration estimate, **not a guarantee** that concurrency never exceeds 4. Prometheus may schedule scrapes in bursts; during slow DNS or simultaneous 5-second timeouts, concurrent waiting probes spike sharply.

### 10.2. What Overloads an Exporter?

- Large target counts within a short scrape interval.
- Slow targets, long timeouts, many redirects, or expensive TLS handshakes.
- Slow DNS resolvers or unstable networking.
- Multiple HA Prometheus servers sending probes to the same exporter.
- Multi-step modules or heavy queries.
- Insufficient CPU, memory, file descriptors, or outbound connection limits.
- Firewalls/proxies in front of the exporter enforcing connection limits.

**Symptoms:** rising scrape duration, rising probe duration across many targets, higher exporter CPU/RAM, **up=0** from timeouts/throttling, and simultaneous `probe_success` drops from the same vantage.

### 10.3. Reducing Single Points of Failure and Distributing Load

A single Blackbox Exporter can become a **single point of failure**. If it crashes, many websites lose probe telemetry simultaneously even while staying up.

Mitigations:

- Run **multiple exporter replicas** and shard targets or deploy per location.
- Assign distinct **probe_location** / **exporter_id** labels when multiple exporters probe the same URL to prevent TSDB series collisions.
- Place exporters at meaningful vantages: inside the VPC, on the Internet, across regions.
- Monitor the exporter itself via **/metrics** and **/probe** availability.
- Tune intervals, timeouts, and target counts empirically rather than raising timeouts indefinitely.

**HA note:** if Prometheus A and B probe targets via the *same* exporter, Prometheus is HA while the exporter remains a shared SPOF. If exporters sit in two different networks, `probe_success` can differ by network path—that is not duplicate data to strip with HA deduplication.

### 10.4. Cardinality and TSDB

Suppose each HTTP probe produces an average of **15 samples**, across 600 URLs with unique label sets:

~~~text
600 targets × 15 series/target ≈ 9,000 float series
9,000 / 30 seconds ≈ 300 samples/second
~~~

This is a rough example excluding self-monitoring, dynamic labels, additional metrics, or per-module variations. Adding **probe_location** with 3 independent locations roughly triples series count if all 3 probe every URL.

**URLs with dynamic query strings** or **token/session-based instance labels** cause series count to climb on every discovery update even on the same domain. Keep targets stable and labels bounded; put per-request details in logs/traces.

### 10.5. Observing the Exporter and Prometheus Ingestion

Add a separate job scraping the exporter's own metrics:

~~~yaml
scrape_configs:
  - job_name: blackbox-exporter-self
    static_configs:
      - targets: ["blackbox-exporter:9115"]
~~~

This job hits the default **/metrics**, not **/probe**. It monitors exporter liveness and Go/process runtime metrics independently of target probe outcomes.

On the Prometheus side, monitor:

~~~promql
up{job="blackbox-exporter-self"}
~~~

~~~promql
scrape_duration_seconds{job="blackbox-http"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="blackbox-http"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Do not treat **scrape_samples_post_metric_relabeling** as a Counter; it is the sample count of a single scrape. Estimate samples/second from samples per scrape divided by scrape interval, or read Prometheus ingestion Counters. Also do not assume the exporter is overloaded solely from `probe_success=0` when a target website is genuinely down.

## 11. Runbook When Probes Fail

Diagnose strictly in order: **discovery → relabeling → HTTP scrape to exporter → /probe → network from exporter to target → module criteria**.

| Symptom | Causes to check | Remediation |
|---|---|---|
| URL missing from Active targets | Discovery or relabel keep/drop | Inspect discovered/dropped labels in Status → Targets |
| Scrape URL points straight to website | Forgot to rewrite `__address__` | Set final address to `blackbox-exporter:9115` |
| `/probe` URL missing `target` parameter | Missing `__param_target` or wrong rule order | Copy original `__address__` to `__param_target` before overwriting |
| Every `instance` is the exporter address | Forgot to assign `instance` from target URL | Copy `__param_target` to `instance` |
| `up=0`, `probe_success` missing | Failed `/probe` scrape, invalid module, timeout | Check Last Error, HTTP, DNS, port, scrape timeout |
| `up=1` yet `probe_success=0` | Target probe did not pass criteria | Check DNS, TCP, TLS, HTTP response, module |
| TCP probe passes yet app is broken | TCP does not verify business logic | Add HTTP health endpoint or application metrics |
| All probes fail at once | Exporter overloaded/down or network to exporter broken | Check exporter `/metrics` job, resources, connectivity |
| URL disappears without alerting | `probe_success==0` does not catch missing series | Use expected target inventory and absence alerts for critical URLs |
| Remote storage sees doubled data | HA replicas not deduplicated | Check external labels and remote backend HA config |

### 11.1. Layer-by-Layer Testing

~~~bash
# Exporter self-monitoring endpoint:
curl -sS http://blackbox-exporter:9115/metrics

# Probe URL through exporter, not the website's /metrics:
curl -G \
  --data-urlencode "module=http_2xx" \
  --data-urlencode "target=https://shop.example.org/health" \
  http://blackbox-exporter:9115/probe
~~~

If the target URL still fails, test from the **exporter's network/vantage**. Success from your laptop does not prove the exporter shares the same DNS, egress proxy, firewall, or TLS trust store.

In lab environments, pass **debug=true** to inspect probe logs on Blackbox Exporter versions supporting it. Never enable debug on regular Prometheus scrape jobs, as debug text breaks exposition format or leaks infrastructure info.

~~~bash
curl -G \
  --data-urlencode "module=http_2xx" \
  --data-urlencode "target=https://shop.example.org/health" \
  --data-urlencode "debug=true" \
  http://blackbox-exporter:9115/probe
~~~

Inspect DNS resolution, TCP connect, TLS handshake, redirects, HTTP status, and timeouts. Fix the underlying cause; never relax HTTP/TLS rules just to force **probe_success=1**.

### 11.2. Post-Fix Verification

Run:

~~~promql
up{job="blackbox-http"}
~~~

~~~promql
probe_success{job="blackbox-http"}
~~~

~~~promql
probe_duration_seconds{job="blackbox-http"}
~~~

After recovery, confirm the target remains in inventory, Scrape URL shows the right module/target, **instance** series stay consistent, alerts resolve, and Grafana displays accurate data. If only remote storage lacks metrics, inspect **write_relabel_configs**, remote write queues, and the remote backend rather than changing the exporter.

## 12. Hands-On Lab: One Exporter Probing Both HTTP and TCP

### 12.1. Context and Requirements

The lab has one Blackbox Exporter, one Prometheus server, two web URLs, and one authorized TCP endpoint. Requirements:

1. Use **one exporter** for all three targets.
2. HTTP module checks two URLs; TCP module checks `host:port`.
3. Attach **probe_location=lab-vn** and **team** labels, keeping the target URL in **instance**.
4. Configure a separate job monitoring the exporter itself.
5. Configure independent alerts for **probe fail** and **scrape fail**.

Addresses below are illustrative. Replace them with authorized endpoints in your test network; never scan unauthorized third-party systems.

### 12.2. Blackbox Exporter Configuration

Example **blackbox.yml**:

~~~yaml
modules:
  http_2xx:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: []
      preferred_ip_protocol: ip4

  tcp_connect:
    prober: tcp
    timeout: 5s
~~~

The HTTP module requires a 2xx response by default; the TCP module confirms opening a connection. In real systems, TLS policies, redirects, proxies, IPv4/IPv6, permissions, and timeouts must align with actual network architecture.

### 12.3. Prometheus Configuration

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: blackbox-lab
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /probe
    params:
      module: [http_2xx]

    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
        labels:
          probe_module: http_2xx
          probe_location: lab-vn
          team: web
      - targets:
          - db.example.org:5432
        labels:
          probe_module: tcp_connect
          probe_location: lab-vn
          team: platform

    relabel_configs:
      - source_labels: [probe_module]
        regex: "http_2xx|tcp_connect"
        action: keep

      - source_labels: [probe_module]
        target_label: __param_module

      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: blackbox-exporter:9115

  - job_name: blackbox-exporter-self
    static_configs:
      - targets:
          - blackbox-exporter:9115
~~~

These two config files configure **two separate processes**. Ensure Prometheus can reach **blackbox-exporter:9115**, and the exporter can reach the target URLs/hosts. Validate Prometheus config before applying:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

### 12.4. Verification Steps

1. From an authorized environment, check **http://blackbox-exporter:9115/metrics** to confirm the exporter is running.
2. Open Prometheus **Status → Targets**, locate job **blackbox-lab**, and confirm three targets appear after relabeling.
3. For the first URL, verify Scrape URL has **/probe**, **module=http_2xx**, and URL-encoded **target=https://shop.example.org/health**.
4. For the TCP target, verify **module=tcp_connect** and **target=db.example.org:5432**.
5. Query **probe_success{job="blackbox-lab"}** and verify **instance** and **probe_module** labels have sensible values.
6. In the lab, point one URL to a test endpoint returning HTTP 503 or a closed TCP port; observe **up=1, probe_success=0** while the exporter returns valid metrics.
7. Stop the lab exporter; observe **up=0**, no new `probe_success` samples, and errors on the exporter-self job.
8. Restore the exporter/URLs, wait a few scrape cycles, and confirm alerts resolve and Grafana panels recover.

Never flood targets with requests, stop shared production exporters, or scan unauthorized addresses. Use isolated lab infrastructure to test failure modes.

### 12.5. Review Questions

**Q1.** When Prometheus probes a website in the example above, which host actually receives the HTTP scrape request?

**Answer:** Prometheus calls **Blackbox Exporter `/probe`**; the exporter then opens the connection to the website.

**Q2.** What does **__param_target** do?

**Answer:** Passes the URL/host:port from discovery into the **target** query parameter sent to the exporter.

**Q3.** If **__address__** is overwritten with the exporter before copying the original URL into **__param_target**, what happens?

**Answer:** The `target` parameter becomes wrong or missing; the exporter may probe itself, hit the wrong destination, or return an error. Preserve the original URL before rewriting **__address__**.

**Q4.** Why assign the **instance** label from **__param_target**?

**Answer:** So each series identifies the real probed destination, keeping URLs/ports distinct behind one exporter and letting alerts pinpoint the broken target.

**Q5.** What is the difference between **up=0** and **probe_success=0**?

**Answer:** `up=0` means scraping the exporter failed; `probe_success=0` means the exporter returned metrics and the target failed probe criteria. The two require different runbooks and alerts.

**Q6.** Does a passing TCP probe prove a database executes SQL reliably?

**Answer:** No. It only proves a TCP socket opened; use application-layer probes or database instrumentation separately.

**Q7.** To compute average probe duration over 10 minutes, is **rate(probe_duration_seconds[10m])** correct?

**Answer:** No. `probe_duration_seconds` is a Gauge; use **avg_over_time(probe_duration_seconds[10m])** across available samples.

**Q8.** Does a target disappearing from `file_sd` trigger **probe_success == 0**?

**Answer:** Not reliably; once a target stops being scraped, no current series exists. Maintain an expected target inventory and monitor coverage.

**Q9.** A website looks healthy from a laptop yet fails probes from the cluster; what should you compare?

**Answer:** DNS, egress, firewall, proxy, TLS trust, and network path **from the exporter**, not from the laptop.

**Q10.** If a target URL includes an access token in its query string and becomes **instance**, what is the risk?

**Answer:** The token is persisted in time-series labels, TSDB/WAL, remote write, and dashboards; use secret-free health endpoints and configure authentication securely.

### 12.6. Extension: Probing from Two Locations

Suppose the same URL **https://shop.example.org/health** is probed from **vn** and **sg**:

~~~text
probe_success{instance="https://shop.example.org/health",probe_location="vn"} 1
probe_success{instance="https://shop.example.org/health",probe_location="sg"} 0
~~~

When one location fails, investigate that network path separately before declaring a global outage. **probe_location** is a meaningful dimension and must not be stripped by misplaced deduplication. As locations grow, factor in probe traffic and label cardinality.

## 13. Pre-Production Checklist and Conclusion

- [ ] Clearly scoped probe goals without blindly replacing internal application metrics.
- [ ] **/probe** used for target checks and **/metrics** used for exporter self-monitoring.
- [ ] Every target matches the format expected by its declared HTTP/TCP/DNS/ICMP module.
- [ ] **__param_target** captures the original URL/host:port before overwriting **__address__**.
- [ ] **instance** accurately identifies the target URL rather than defaulting to the exporter address.
- [ ] **__param_module** or **params.module** selects only approved probe types.
- [ ] Final Scrape URL points to the exporter with properly encoded query parameters.
- [ ] Alerts separate **probe_success=0** from **up=0**, with checks for targets missing from discovery.
- [ ] **probe_location**, **team**, and **service** labels are bounded and cardinality-controlled.
- [ ] Timeouts, scrape intervals, concurrency, CPU/RAM, and egress traffic are evaluated.
- [ ] Exporter is protected against arbitrary `/probe`/SSRF abuse via egress policies and credential management.
- [ ] URLs/labels contain no secrets, session IDs, or user data.
- [ ] Backup exporter/location plan exists or single-point-of-failure trade-offs are explicitly accepted.
- [ ] Configs validated with **promtool**, tested on canary, and paired with a rollback plan.

**Conclusion:** in the multi-target exporter pattern, Prometheus owns **the schedule and target list**, while the exporter owns **module-driven probing logic**. The three essential relabel steps are **__address__ (original URL) → __param_target → instance → __address__ (exporter)**. Done right, one exporter monitors many URLs/ports while Prometheus keeps per-target series cleanly separated. Done wrong, you probe the wrong URL, merge time series, or mistake exporter failures for website outages.

**Completion criteria:** independently configure HTTP and TCP probes, verify the post-relabel Scrape URL, interpret **up/probe_success**, design safe alerts/dashboards, and diagnose discovery, exporter connectivity, module, or real target failures.

## References

1. [Prometheus – Multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): passing targets via relabeling and separating exporter from destination.
2. [Prometheus Blackbox Exporter – README](https://github.com/prometheus/blackbox_exporter): modules, `/probe` endpoint, and configuration examples.
3. [Prometheus Blackbox Exporter – Example config](https://github.com/prometheus/blackbox_exporter/blob/master/example.yml): HTTP/TCP options and timeouts.
4. [Prometheus – Configuration: scrape_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): `metrics_path`, `params`, static/file SD, intervals, and scrape timeouts.
5. [Prometheus – Configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `__address__`, `__param_*`, `__metrics_path__`, RE2, and actions.
6. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): the **up** metric and scrape-generated metrics.
7. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): building alerts with `for` and annotations.
8. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `avg_over_time`, `max_over_time`, `absent_over_time`.
9. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): label hygiene and cardinality control.
10. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL storage impact and retention.