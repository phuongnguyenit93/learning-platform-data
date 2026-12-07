# JMX Exporter for JVM Applications Without a Prometheus Endpoint

A legacy Java application may run reliably and already be monitored via JConsole or JMX tools, yet **lack an HTTP endpoint** such as <code>/metrics</code>. To bring it into a Prometheus stack, you do not necessarily have to modify source code to add a client library: **Prometheus JMX Exporter** reads JVM JMX MBeans, converts attributes into metrics, and exposes an endpoint for Prometheus to scrape.

In the **Exporter** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson guides you through deploying JMX Exporter, verifying data flow from MBeans to TSDB, writing basic PromQL and alerting rules, connecting Grafana, resolving scrape failures, and controlling cardinality. The main scope is JVM applications without a Prometheus endpoint; JMX Exporter **does not replace** business instrumentation when the application itself does not emit the required signals.

Examples use **Prometheus JMX Exporter 1.7.0**, following the official documentation for that release. JAR names, flags, and config options may vary in other versions; in real deployments, pin a tested artifact and consult documentation for your exact version.

After this lesson, you will be able to:

- Explain JMX, MBeans, ObjectName, attributes, and how JMX Exporter maps them to metrics.
- Choose between **Java agent** and **standalone exporter**, understanding why the agent is usually easier to operate and safer than remote JMX/RMI connections.
- Attach the Java agent to an application without modifying source code, create a YAML config file, and inspect <code>/metrics</code>.
- Write scrape configs matching Prometheus's network namespace, using <code>up</code> and a heap metric to verify collection.
- Scope down MBeans/rules, name metrics with base units, avoid dynamic labels, and resolve config, port, permission, JMX/RMI, and timeout errors.
- Complete a hands-on lab, deployment checklist, and assessment of TSDB/alerting rule impact.

## 1. Where Does JMX Exporter Fit in Prometheus Architecture?

**Java Management Extensions (JMX)** is Java's management and monitoring framework. The JVM and many libraries and application servers expose **Managed Beans (MBeans)** reporting memory, garbage collection (GC), threads, caches, connection pools, and application-specific stats.

An MBean consists of:

- **ObjectName**: MBean identifier, such as <code>java.lang:type=Memory</code> or <code>java.lang:type=GarbageCollector,name=G1 Young Generation</code>.
- **Attributes**: readable properties, such as <code>HeapMemoryUsage</code>, <code>CollectionCount</code>, or <code>ThreadCount</code>.
- **Values**: numbers, strings, composite values (<code>CompositeData</code>), or other types. Not every attribute translates directly into a numeric metric.

JMX Exporter reads MBeans and applies **rules** to decide which attributes produce metrics, their metric names, Gauge/Counter types, units, help text, and labels. When running in HTTP mode, it serves an endpoint for Prometheus to **actively scrape**.

~~~mermaid
flowchart LR
    JVM["JVM Application<br/>MBeans: Memory, GC, Threads,<br/>application-specific"] --> JMX["JMX Exporter<br/>rules: name / type / labels"]
    JMX --> HTTP["HTTP :9404/metrics"]
    PROM["Prometheus Server<br/>scrape_configs"] -->|"GET /metrics"| HTTP
    PROM --> TSDB["Prometheus TSDB"]
    TSDB --> Q["PromQL / Recording & alerting rules"]
    Q --> GRAF["Grafana"]
    Q --> ALERT["Alertmanager"]
~~~

The diagram illustrates an HTTP pull model. In **Java agent** mode, JMX Exporter runs **inside the same JVM** and accesses internal MBeans directly; in **standalone** mode, the exporter runs as a separate process connecting to the JVM over JMX/RMI.

Key distinctions:

| Component | Role | Do not confuse with |
|---|---|---|
| JMX MBean | Internal management and telemetry source inside the JVM | Prometheus HTTP endpoint |
| JMX Exporter | Translates MBean data into Prometheus metrics | Prometheus Server itself |
| <code>/metrics</code> | HTTP endpoint scraped by Prometheus | JMX/RMI registry port |
| Prometheus Server | Schedules scrapes, writes TSDB, runs PromQL and rules | Direct JMX management tool |
| Grafana | Visualizes data queried from Prometheus | Component reading JVM MBeans directly |

**JMX Exporter does not "push" metrics into Prometheus** in the HTTP mode covered here. Without a configured target or working scrape connectivity, Prometheus receives no data even when the exporter is running.

## 2. Choosing Deployment Mode: Java Agent or Standalone Exporter?

JMX Exporter 1.7.0 supports Java agent, standalone, and OpenTelemetry/HTTP modes. To let Prometheus scrape a JVM app lacking <code>/metrics</code>, the two most common HTTP approaches are:

| Criterion | Java agent | Standalone exporter |
|---|---|---|
| Where does it run? | Inside the **monitored JVM process itself** | Separate JVM/process |
| How does it read MBeans? | Direct access to internal MBean server | Remote JMX/RMI connection |
| Requires app code changes? | No, if JVM startup flags can be modified or agent attached | No, though target JVM must enable remote JMX |
| Ports to open | Usually only the agent's HTTP metrics port | HTTP metrics port **plus** remote JMX/RMI ports |
| Typical network issues | HTTP port/bind, container namespace, policy | JMX registry/RMI callback port, advertised hostname, firewall, TLS/auth |
| Operational complexity | Usually lower | Usually higher |
| Preferred when | You can adjust the application's command/entrypoint | JVM startup cannot be altered, yet remote JMX is safely available |

**Recommended starting point: choose the Java agent whenever possible.** This is also the approach recommended by JMX Exporter documentation for most cases. Standalone mode helps for packaged third-party apps that only permit external JMX/RMI connections or require process isolation; in exchange, you must manage extra JMX credentials and networking.

### Do Not Confuse the Java Agent with the Prometheus Java Client

- **JMX Exporter Java agent**: adds <code>-javaagent:</code> to the JVM to read existing MBeans; requires zero code changes.
- **Prometheus Java client library**: the application explicitly instruments business counters, histograms, and gauges and serves an endpoint; requires code or framework integration.
- **OpenTelemetry Java agent**: a distinct instrumentation option with its own characteristics and export pipeline. Do not equate it with JMX Exporter just because both are called "Java agents."

A modern application can combine mechanisms, provided you avoid **duplicate metric names or double-measuring the same quantity across exporters** that would skew PromQL aggregations.

## 3. Prerequisites Before Attaching the Exporter

Before modifying JVM startup, verify:

1. **Exact JVM process**: app name, JDK/JRE version, and whether it runs under systemd, a wrapper script, a container, Kubernetes, or an application server.
2. **Startup modification access**: can you append <code>-javaagent</code> to the <code>java</code> command or managed JVM options?
3. **Matching JAR version**: download JMX Exporter Java agent 1.7.0 from the official release page; verify checksums/provenance per organizational standards.
4. **Config file path**: the exporter YAML file must exist and be **readable inside the JVM's filesystem**, especially inside containers.
5. **HTTP metrics port**: choose a free port such as 9404; verify whether Prometheus connects via loopback, internal DNS, or Pod IP.
6. **MBean availability**: confirm basic JVM MBeans exist; for app-specific stats, verify those exact MBeans actually exist at runtime.
7. **Security and resource impact**: metrics endpoints should not be public; MBean scope and rule complexity must be bounded.
8. **Rollback plan**: keep the original JVM command and a tested exporter YAML version so you can revert safely.

In production, test in staging first. **Starting a Java agent with a wrong JAR path, unreadable YAML file, or invalid configuration can prevent the application from starting**; that is an application outage, not merely a broken dashboard.

## 4. Quick Lab: Exposing an Endpoint with Java Agent 1.7.0

Suppose the application is <code>/opt/app/legacy-service.jar</code>, running normally on Java without a Prometheus endpoint.

**Step 1 — Prepare the artifact and configuration.**

Download the artifact named:

~~~text
jmx_prometheus_javaagent-1.7.0.jar
~~~

from the Prometheus JMX Exporter 1.7.0 release page. Place the JAR in <code>/opt/jmx/</code> and save <code>/opt/jmx/exporter.yaml</code> with minimal content:

~~~yaml
rules:
  - pattern: ".*"
~~~

The <code>.*</code> rule exports matching MBean attributes using **default metric formatting**. This is an exploratory/lab configuration, **not recommended for production**: it can pull excessive MBeans, produce unpredictable names, and inflate series count.

**Step 2 — Start the JVM with the exporter.**

~~~bash
java \
  -javaagent:/opt/jmx/jmx_prometheus_javaagent-1.7.0.jar=127.0.0.1:9404:/opt/jmx/exporter.yaml \
  -jar /opt/app/legacy-service.jar
~~~

With <code>-javaagent:JAR=HOST:PORT:CONFIG</code>, the exporter HTTP server binds only <code>127.0.0.1:9404</code> for local verification **on the JVM host**. Using the shorthand <code>=9404:/opt/jmx/exporter.yaml</code>, per JMX Exporter 1.7.0 docs, binds <code>0.0.0.0:9404</code>—a wider listening scope. Never accidentally expose exporter ports on all interfaces when loopback testing suffices.

Depending on OS, colons inside paths behave differently; the example uses a Linux path without colons. On Windows, check how agent arguments parse colons and prefer compatible config paths.

**Step 3 — Verify from the right network namespace.**

~~~bash
curl -fsS http://127.0.0.1:9404/metrics

# When promtool is available, validate output text formatting.
curl -fsS http://127.0.0.1:9404/metrics | promtool check metrics
~~~

Emitted metrics may include JVM/collector stats and exporter self-metrics; exact names and counts vary by version, live MBeans, and rules. Quick-start docs mention <code>jmx_config_reload_failure_total</code> for tracking config reload errors. Never assume a specific metric appears until you inspect the live endpoint.

**Lab step takeaway:** getting HTTP 200 with valid Prometheus exposition confirms **metrics emission works**. It **does not prove Prometheus can scrape it from where Prometheus runs**—that requires configuring the target next.

## 5. Narrowing Configuration for Readable JVM Metrics

A JMX Exporter config file can filter source MBeans, set naming rules, and transform values. Example focused on heap memory:

~~~yaml
# exporter.yaml — example for JMX Exporter 1.7.0
startDelaySeconds: 0
lowercaseOutputName: true
lowercaseOutputLabelNames: true

includeObjectNames:
  - "java.lang:type=Memory"

includeObjectNameAttributes:
  "java.lang:type=Memory":
    - HeapMemoryUsage

rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used: (.*)'
    name: legacy_jvm_heap_used_bytes
    value: '$1'
    type: GAUGE
    help: "Heap memory currently used by the JVM in bytes."
~~~

This file selects only the <code>HeapMemoryUsage</code> attribute on MBean <code>java.lang:type=Memory</code> and maps the composite <code>used</code> field to <code>legacy_jvm_heap_used_bytes</code>. **The name <code>legacy_jvm_heap_used_bytes</code> is chosen by this lesson** for clarity, not a universal mandatory exporter name.

Explanation:

| Field | Role | Why used in this example? |
|---|---|---|
| <code>includeObjectNames</code> | Selects which ObjectNames to query | Limits MBeans instead of scanning every domain |
| <code>includeObjectNameAttributes</code> | Selects only needed attributes | Cuts irrelevant values and complex object processing |
| <code>rules</code> | Ordered list of mapping rules | Emits metrics only when a rule matches |
| <code>pattern</code> | Regex matched against formatted MBean/attribute/value string | Captures the numeric value of <code>HeapMemoryUsage.used</code> |
| <code>name</code> | Prometheus metric name | Includes base unit <code>_bytes</code> |
| <code>value</code> | Constant or capture group to emit | <code>$1</code> is the captured number |
| <code>type</code> | Gauge/Counter/Untyped | Heap used rises and falls, so **GAUGE** |
| <code>help</code> | Metric description | Explains meaning to operators |

When the exporter reads a valid value, a sample looks like:

~~~text
# HELP legacy_jvm_heap_used_bytes Heap memory currently used by the JVM in bytes.
# TYPE legacy_jvm_heap_used_bytes gauge
legacy_jvm_heap_used_bytes 1.073741824E8
~~~

This is an **illustrative value**, not a real JVM measurement. Memory is expressed in **bytes** rather than megabytes; unit conversion for display belongs in Grafana or PromQL when needed.

**Be careful with rule patterns:** JMX Exporter constructs strings from domain, key properties, CompositeData paths, and attribute/value. JMX Exporter docs describe the format:

~~~text
domain<beanPropertyName1=beanPropertyValue1, ...><key1, ...>attrName: value
~~~

Exact property formatting and ordering on an MBean can affect regex matching. Never assume a pattern copied from another environment matches every app MBean. If a metric is missing, check the exact ObjectName, field name, data type, and rule order on your running exporter/JVM version.

### Adding a Rule for Millisecond Values

If an application MBean actually exposes an attribute named <code>ProcessingTimeMillis</code> returning milliseconds, convert to seconds with <code>valueFactor</code>:

~~~yaml
rules:
  - pattern: '.*ProcessingTimeMillis: (.*)'
    name: application_processing_time_seconds
    value: '$1'
    valueFactor: 0.001
    type: GAUGE
    help: "Processing time reported by JMX, in seconds."
~~~

This is an **illustrative pattern for an MBean with that attribute**, not a claim that every Java app provides <code>ProcessingTimeMillis</code>. If a value is a non-decreasing cumulative total time, Counter may fit better than Gauge; understand **attribute semantics** before choosing type and name.

## 6. Understanding <code>rules</code> and JMX Value Limits

Per official config docs, JMX Exporter evaluates rules **in order** and stops at the **first matching rule**. Attributes matching no declared rule are not emitted by those rules. Never put <code>pattern: ".*"</code> first if later specific rules need to assign standard names.

Example placing specific rules ahead of a fallback in a **test environment**:

~~~yaml
rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used: (.*)'
    name: legacy_jvm_heap_used_bytes
    value: '$1'
    type: GAUGE

  # Very broad fallback strictly for exploration/lab use.
  - pattern: '.*'
~~~

Other commonly used fields:

| Field | Meaning | Notes |
|---|---|---|
| <code>labels</code> | Label map for generated metric | Requires <code>name</code>; never turn user/session IDs into labels |
| <code>valueFactor</code> | Multiplier applied to numeric value | Converts ms→s, KB→bytes when source unit is certain |
| <code>cache</code> | Caches pattern match/non-match | **Do not enable** when rules match on **changing MBean values** |
| <code>attrNameSnakeCase</code> | Converts attribute names to snake_case before matching/default naming | Enable only after testing patterns and downstream consumers |
| <code>lowercaseOutputName</code> | Lowercases emitted metric names | Does not fix cardinality or semantics |
| <code>lowercaseOutputLabelNames</code> | Lowercases emitted label keys | Does not modify label values |
| <code>inferCounterTypeFromName</code> | Infers Counter type from names in supported cases | Does not replace verifying attribute monotonicity |

### JMX MBeans Are Not Perfect Prometheus Metrics

JMX was designed for JVM management, so not every value forms an ideal time series:

- Attributes measuring **instantaneous state** (heap used, active threads) fit **Gauge**.
- Attributes measuring **monotonically increasing counts** (request count, GC collection count) can fit **Counter**, provided you account for resets on JVM restart.
- Attributes returning strings, multi-key maps, dynamic ObjectNames, or composite structures require careful filtering; never dump all of them into labels.
- A single "latency" attribute does not produce a latency distribution histogram. JMX Exporter **cannot turn a scalar average into p95/p99**; proper histogram/bucket instrumentation is required for reliable quantiles.
- MBeans can appear and vanish dynamically over runtime lifecycle; corresponding metrics may not exist on all JVMs or at all times.

## 7. Connecting Prometheus to Scrape JMX Exporter

Assume Prometheus runs on the **same host and network namespace** as the Java agent bound to <code>127.0.0.1:9404</code>. Add a job:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: legacy-jvm
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ["127.0.0.1:9404"]
        labels:
          service: legacy-checkout
          environment: staging
          owner_team: platform
~~~

After validating with <code>promtool check config prometheus.yml</code>, reload Prometheus via your authorized mechanism (such as SIGHUP or HTTP <code>/-/reload</code> when lifecycle is enabled). Verify in **Status → Targets** that <code>legacy-jvm</code> is present and query:

~~~promql
# 1: Prometheus successfully scraped the exporter.
up{job="legacy-jvm",service="legacy-checkout"}

# Heap metric emitted by our example rule.
legacy_jvm_heap_used_bytes{
  job="legacy-jvm",
  service="legacy-checkout",
  environment="staging"
}

# Scrape duration in seconds.
scrape_duration_seconds{job="legacy-jvm"}

# Scraped sample count, useful for verifying exporter config changes.
scrape_samples_scraped{job="legacy-jvm"}
~~~

Here <code>up=1</code> proves the HTTP scrape succeeded, **not that every JMX rule matched**. If <code>legacy_jvm_heap_used_bytes</code> is missing while <code>up=1</code>, inspect ObjectName, attribute filters, regexes, and metric names rather than immediately editing firewall rules.

If a dashboard needs heap displayed in MiB:

~~~promql
legacy_jvm_heap_used_bytes{service="legacy-checkout"} / 1024 / 1024
~~~

The query output is MiB while the underlying metric preserves base unit bytes. Never rename the metric to <code>_mb</code> merely to change display units.

### Changing the Default HTTP Path

JMX Exporter 1.7.0 supports customizing the metrics path via:

~~~yaml
httpServer:
  metrics:
    path: /internal/jmx

rules:
  - pattern: ".*"
~~~

When using this, Prometheus must also set <code>metrics_path: /internal/jmx</code>. Continuing to scrape <code>/metrics</code> returns HTTP 404 even though the agent is running. HTTP mode **must still be enabled** via agent/standalone port arguments; setting <code>httpServer.metrics.path</code> alone does not start an HTTP server.

## 8. Docker and Kubernetes Networking: Localhost Is Not Always Right

A JMX Exporter inside a JVM container shares that JVM's **network namespace**. If Prometheus runs in another container, <code>127.0.0.1:9404</code> in scrape config points to the **Prometheus container's** loopback, not the JVM container.

Common topologies:

| Prometheus | Application + Java agent | Target to use |
|---|---|---|
| On same host, agent bound to host loopback | Native JVM on host | <code>127.0.0.1:9404</code> |
| Container service <code>prometheus</code> | Container service <code>legacy-app</code> on same Compose network | <code>legacy-app:9404</code> |
| Prometheus on host | JVM container publishing <code>127.0.0.1:19404:9404</code> | <code>127.0.0.1:19404</code> |
| Prometheus in separate Pod on Kubernetes | JVM + agent in app Pod | Pod IP:9404 or configured Service/ServiceMonitor |
| Prometheus outside cluster | JVM inside Kubernetes | Managed ingress/discovery/policy; do not use Pod IPs externally |

Illustrative Compose snippet for an application image **already bundling the app JAR and JMX exporter**:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports:
      - "127.0.0.1:9090:9090"

  legacy-app:
    image: your-org/legacy-app-with-jmx-exporter:your-tested-tag
    # Image must include app JAR, agent JAR, and matching exporter.yaml.
    command:
      - java
      - -javaagent:/opt/jmx/jmx_prometheus_javaagent-1.7.0.jar=0.0.0.0:9404:/opt/jmx/exporter.yaml
      - -jar
      - /opt/app/legacy-service.jar
    # No need to publish port 9404 to host if only Prometheus scrapes it.
~~~

Corresponding Prometheus scrape config:

~~~yaml
scrape_configs:
  - job_name: legacy-jvm
    static_configs:
      - targets: ["legacy-app:9404"]
        labels:
          service: legacy-checkout
          environment: staging
~~~

This is a **topology illustration**, not a prebuilt runnable image. Build your image around your real application, verify `command`/`entrypoint` compatibility, and ensure both agent JAR and config exist inside the container. Images with custom <code>ENTRYPOINT</code> logic may pass JVM flags differently.

Notice in Compose: the agent binds <code>0.0.0.0:9404</code> **inside the container** so the Prometheus container on the same network can reach it. The port is **not published** to the host; network access must still be managed, especially on multi-service networks.

### Kubernetes

For a JVM Pod running the Java agent, declare the container port:

~~~yaml
ports:
  - name: jmx-metrics
    containerPort: 9404
    protocol: TCP
~~~

Prometheus Operator can discover the metrics endpoint via <code>PodMonitor</code> or <code>ServiceMonitor</code> **if CRDs/operator are installed with matching selectors**. Declaring `containerPort` on a Pod **does not automatically make Prometheus scrape it**. Verify Service, port name, namespace selectors, RBAC, NetworkPolicy, and listener address.

Never use <code>localhost:9404</code> from Prometheus in a different Pod; loopback reaches only the local Pod. Containers **inside the same Pod**, however, share a network namespace and can communicate over localhost if the listener permits.

## 9. When Standalone Mode Is Required: Remote JMX/RMI

When JVM startup flags cannot be changed and the app exposes remote administrative JMX, run the standalone exporter as a separate process:

~~~bash
java -jar jmx_prometheus_standalone-1.7.0.jar 9404 exporter.yaml
~~~

Example <code>exporter.yaml</code>:

~~~yaml
# Target JVM must enable remote JMX/RMI per security policy.
hostPort: legacy-jvm.internal.example:9999

includeObjectNames:
  - "java.lang:type=Memory"

rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used: (.*)'
    name: legacy_jvm_heap_used_bytes
    value: '$1'
    type: GAUGE
~~~

Per JMX Exporter docs, <code>hostPort</code> constructs a JMX service URL:

~~~text
service:jmx:rmi:///jndi/rmi://legacy-jvm.internal.example:9999/jmxrmi
~~~

You can also specify <code>jmxUrl</code> explicitly; **never set both <code>hostPort</code> and <code>jmxUrl</code>**. In this example:

- Port **9999** is the remote JMX/RMI endpoint exposed by the application JVM.
- Port **9404** is the HTTP endpoint served by the **standalone exporter** for Prometheus to scrape.
- Prometheus must scrape **exporter:9404**, **not** <code>legacy-jvm.internal.example:9999</code> directly over HTTP metrics.

### Specific Warnings About JMX/RMI

Remote JMX relies on an RMI registry plus an actual RMI connection endpoint. If the RMI port or stub-advertised hostname differs from what the exporter can reach, connections fail even after reaching the registry. When operating remote JMX:

1. Configure the exact hostname/IP RMI advertises to clients; avoid returning unreachable loopback/private addresses across containers or NAT.
2. Pin registry and RMI ports via JVM flags; **never open wide random port ranges** just to troubleshoot.
3. Enable and test **authentication and TLS** for remote JMX; restrict allowed source addresses.
4. Store credentials in a proper secret manager; never commit raw credentials to Git or put them in metric labels.
5. Verify connectivity **from the exporter to the JVM**, then **from Prometheus to the exporter**; these are two separate network legs.

JMX Exporter supports top-level <code>username</code>, <code>password</code>, and <code>ssl</code> for remote JMX. Those fields do not configure HTTP authentication on <code>/metrics</code>. Where policy prohibits remote JMX, return to the Java agent or approved instrumentation rather than enabling unauthenticated RMI.

## 10. Securing the Metrics Endpoint and JMX Data

An exporter can reveal resource internals, classloaders, threads, caches, and internal application names. These details help SREs, yet should never be publicly accessible.

### Four Layers of Protection

1. **Listener/bind:** for a local-scrape Java agent on a host, bind <code>127.0.0.1:9404</code>. Across container networks, bind the appropriate interface and restrict ingress.
2. **Network controls:** firewall, security group, NetworkPolicy; allow only Prometheus or authorized management systems to reach the HTTP metrics port.
3. **Authentication/TLS:** JMX Exporter 1.7.0 supports Basic auth and TLS/mTLS on its HTTP server via <code>httpServer.authentication</code> and <code>httpServer.ssl</code>. Whenever using Basic auth, also use TLS so credentials are not sent in plaintext.
4. **Data minimization:** narrow <code>includeObjectNames</code>, rules, and labels; never turn user IDs, session keys, token-bearing URLs, or sensitive object names into labels.

Example reading HTTP username/password from environment variables **over an encrypted TLS channel or behind a secured proxy**:

~~~yaml
httpServer:
  authentication:
    basic:
      username: ${JMX_EXPORTER_USER}
      password: ${JMX_EXPORTER_PASSWORD}

rules:
  - pattern: ".*"
~~~

JMX Exporter supports environment variable substitution for these fields. Prometheus must configure matching credentials; otherwise scrapes receive HTTP 401. Never embed real passwords in documentation, committed YAML, or command lines visible in process listings. In production, prefer direct TLS or a reverse proxy, a secret manager, and strict access controls.

**Separate the two TLS settings:** <code>httpServer.ssl</code> secures **Prometheus → HTTP exporter**; standalone top-level <code>ssl</code> secures **standalone exporter → remote JMX/RMI**. Enabling TLS on one leg does not encrypt the other.

## 11. Controlling Cardinality and Naming Metrics Properly

JMX can expose huge numbers of MBeans, especially when every connection pool, request handler, consumer group, or entity creates its own ObjectName. Overly broad rules or dynamic ObjectName labels can generate thousands to millions of series.

Risk example:

~~~text
com.example:type=Session,name=user-001
com.example:type=Session,name=user-002
com.example:type=Session,name=user-003
...
~~~

If the exporter emits a label <code>session="user-001"</code> per user, cardinality grows with session count, straining memory, disk, scrape duration, remote write, and queries.

### Practical Design Rules

| Design | Prefer or avoid? | Reason |
|---|---|---|
| Heap used metric per instance | **Prefer** | Numeric Gauge; `instance` is managed by Prometheus |
| Name <code>legacy_jvm_heap_used_bytes</code> | **Prefer** | Clearly identifies quantity and base unit |
| GC collection count as Counter | **Prefer when semantically accurate** | Supports <code>rate()</code>; note resets on JVM restart |
| `pool` label from bounded pool list | **Acceptable** | Value set must be inventoried and stable |
| Labels `user_id`, `session_id`, `request_id` | **Avoid** | Unbounded and potentially sensitive |
| <code>pattern: ".*"</code> across all MBeans in prod | **Avoid as default** | Emits noisy metrics with uncontrolled names/labels |
| Selective <code>includeObjectNames</code>, attribute filters, and rules | **Prefer** | Cuts overhead and stabilizes the data contract |
| Naming a Gauge <code>..._total</code> | **Avoid** | Suffix <code>_total</code> is reserved for Counters |

**Distinguish cardinality from samples per scrape:** an exporter may emit many samples across few metric families, yet series count depends on **unique label sets**. Continuously rotating JMX ObjectNames also cause high churn even if active series at one instant look modest.

### Observing Signals in Prometheus

~~~promql
up{job="legacy-jvm"}

scrape_duration_seconds{job="legacy-jvm"}

scrape_samples_scraped{job="legacy-jvm"}

scrape_samples_post_metric_relabeling{job="legacy-jvm"}

scrape_series_added{job="legacy-jvm"}
~~~

After changing rules, compare sample counts, scrape duration, and series churn before and after. <code>metric_relabel_configs</code> in Prometheus filters samples before TSDB storage, yet **does not stop the exporter from reading MBeans or shrink network payload size**. Filter upstream at the exporter via rules and ObjectNames.

## 12. Interpreting JVM Metrics and Writing Accurate PromQL

Once custom metric <code>legacy_jvm_heap_used_bytes</code> is available, you can query:

~~~promql
# Current heap used per instance.
legacy_jvm_heap_used_bytes{service="legacy-checkout"}

# Total heap used across all production instances.
sum by (service, environment) (
  legacy_jvm_heap_used_bytes{
    service="legacy-checkout",
    environment="prod"
  }
)

# Change in heap used over 10 minutes (not request rate).
delta(legacy_jvm_heap_used_bytes{service="legacy-checkout"}[10m])
~~~

Since <code>legacy_jvm_heap_used_bytes</code> is a Gauge, **never apply <code>rate()</code> as with Counters** to mean "heap used per second" like traffic. To measure a Gauge's rate of change intentionally, use an appropriate function like <code>deriv()</code> and treat it as a trend rather than total memory allocated.

For a verified event-count JMX counter exported with a <code>_total</code> suffix, such as <code>legacy_jvm_gc_collections_total</code> **if you configured that metric yourself**, you can calculate:

~~~promql
sum by (service) (
  rate(legacy_jvm_gc_collections_total{
    service="legacy-checkout",
    environment="prod"
  }[5m])
)
~~~

This is a **PromQL example for a custom-configured metric**, not a claim that <code>legacy_jvm_gc_collections_total</code> exists out of the box or from the heap rule above. Inspect actual names on <code>/metrics</code> before adding them to dashboards.

### Heap Used Alone Does Not Prove a Memory Leak

Rising heap can stem from real traffic, deferred GC, intentional caches, or workload shifts. Also inspect:

- Heap used correlated with GC cycles and post-GC baseline.
- Committed/max heap data (if provided by the MBean, <code>max</code> can be a sentinel like <code>-1</code> when undefined).
- Allocation rate, GC pauses, and request latency from other instrumentation.
- CPU, container/host memory, OOM events, and version/deployment changes.

A rising Gauge over a short window **does not prove a memory leak**. JMX Exporter provides raw telemetry; diagnosis requires context and sufficient time span.

## 13. Recording Rules, Alerting Rules, and Grafana

For consistent dashboards and alerts, attach operational labels at scrape time: <code>service</code>, <code>environment</code>, <code>region</code>, <code>owner_team</code>. These come from service discovery or catalogs; never encode environment into metric names like <code>prod_legacy_jvm_heap_used_bytes</code>.

### Example Recording Rule

~~~yaml
groups:
  - name: legacy-jvm
    interval: 30s
    rules:
      - record: service:jvm_heap_used_bytes:sum
        expr: |
          sum by (service, environment, region, owner_team) (
            legacy_jvm_heap_used_bytes{environment="prod"}
          )
~~~

This rule produces a series summing service heap used by region and owning team, helpful for tracking aggregate memory footprint across JVMs. **Do not infer single-instance usage from summed heap**, and never mix production with staging.

### Example Alerting Rule

With **only** the heap-used metric from the lesson config, max heap is absent so a percentage cannot be calculated. An absolute threshold alert makes sense only when you know the heap limit for a specific JVM group. For example, a JVM whose approved alert threshold is 1 GiB:

~~~yaml
groups:
  - name: legacy-jvm-alerts
    rules:
      - alert: LegacyJvmHeapUsageHigh
        expr: |
          legacy_jvm_heap_used_bytes{
            job="legacy-jvm",
            environment="prod"
          } > 1073741824
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "High JVM heap on {{ $labels.instance }}"
          description: "Check JVM heap, GC behavior, and memory limits."
~~~

**Never apply a 1 GiB threshold uniformly across all JVMs.** An app configured with 512 MiB heap and one with 16 GiB heap do not share the same risk threshold. In production, also collect max/committed heap or configure per-service/per-environment thresholds, factoring in GC behavior and sustained duration.

### Grafana

A "JVM heap used" panel can use:

~~~promql
legacy_jvm_heap_used_bytes{
  service=~"$service",
  environment=~"$environment"
}
~~~

This is a **Grafana PromQL template**; <code>$service</code> and <code>$environment</code> are interpolated by Grafana, not valid verbatim in Prometheus's expression browser. Set display units to bytes/MiB/GiB, label instances clearly, and avoid <code>sum</code> when comparing individual JVMs.

## 14. Three-Layer Troubleshooting

When JVM metrics are missing, investigate in order: **Java agent / standalone → HTTP exporter → Prometheus scrape/TSDB**.

~~~mermaid
flowchart TD
    A["No JVM metrics visible"] --> B{"Is JVM app / exporter<br/>running?"}
    B -->|"No"| C["Check Java startup,<br/>JAR path, YAML, logs"]
    B -->|"Yes"| D{"Does direct /metrics call<br/>return valid HTTP 200?"}
    D -->|"No"| E["Check listener, auth/TLS,<br/>firewall, RMI if standalone"]
    D -->|"Yes"| F{"Is Prometheus target UP?"}
    F -->|"No"| G["Check Scrape URL, DNS,<br/>Last Error, timeout"]
    F -->|"Yes"| H{"Is expected metric<br/>inside /metrics?"}
    H -->|"No"| I["Check MBeans, include filters,<br/>patterns, rule order"]
    H -->|"Yes"| J["Check PromQL labels,<br/>metric relabeling, rules"]
~~~

| Symptom | Common causes | Remediation |
|---|---|---|
| JVM fails to start after adding <code>-javaagent</code> | Wrong JAR/path/config/port, permissions | Check stderr/stdout, roll back JVM flags, verify files and syntax |
| <code>curl localhost:9404</code> refused | Agent HTTP not running, wrong bind address, port busy | Inspect process/listeners in the same network namespace |
| HTTP exporter works yet Prometheus shows DOWN | Wrong host/port target, network policy, auth, TLS, timeout | Check Status → Targets, Last Error, test from Prometheus |
| HTTP 401/403 | Exporter enforces auth, Prometheus lacks credentials | Configure matching HTTP client auth/TLS |
| <code>up=1</code> yet no heap metric | Include filters/pattern mismatch; JVM lacks expected MBean | Check ObjectName/attribute, test narrower rule in lab |
| Standalone serves HTTP yet cannot fetch JVM MBeans | Remote JMX/RMI hostname/port, TLS/auth, firewall | Test standalone → JVM leg separately and read exporter logs |
| Metric names change after exporter upgrade | Default naming, rules, or version behavior changed | Pin version, diff <code>/metrics</code>, update consumers |
| Sample count spikes | Overly broad rules, dynamic MBeans, dynamic labels | Tighten includes/rules, check cardinality and churn |
| Target <code>up=0</code> due to timeout | Slow JMX MBean query, CPU/thread saturation, huge payload | Measure scrape duration, trim rules/MBeans, adjust timeout carefully |
| JVM metric rises steadily while app behaves normally | Cache/GC/traffic shift | Inspect GC, max heap, workload; avoid jumping to leak conclusions |

### Three Isolated Checks

~~~bash
# 1. Check endpoint from the exporter host or reachable container.
curl -v http://127.0.0.1:9404/metrics

# 2. Validate Prometheus config before reloading.
promtool check config prometheus.yml

# 3. Inspect target state from the active Prometheus server.
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

<code>curl localhost</code> on a laptop does not prove a separate Prometheus container can reach the exporter. Likewise, <code>promtool check config</code> passing only confirms valid Prometheus config structure; it never validates JMX regex logic, live MBeans, or network reachability.

### Two Special Failure Modes to Distinguish

**Failure A — <code>up=0</code>:** Prometheus recognizes the target, yet the last scrape failed. Inspect DNS/TCP/TLS/HTTP/timeouts and exporter logs.

**Failure B — <code>up=1</code> yet desired metric absent:** Prometheus scraped the endpoint successfully; the problem lies in non-matching JMX rules, missing MBeans, attribute filters, or Prometheus metric relabeling dropping samples. Never "fix" Failure B by blindly increasing scrape timeouts.

## 15. Safe Operations and Change Management

When a production JVM app has run for years, adding a Java agent must be managed as a startup change:

1. **Inventory versions:** Java runtime, application server, JMX Exporter artifact, container format, and resource limits.
2. **Choose mode and prepare rollback:** prefer agent if allowed; use standalone when remote JMX is approved. Save working images/flags/configs.
3. **Create scoped exporter YAML:** only required MBeans/attributes, consistent names/units, no dynamic label values.
4. **Test in staging:** JVM boots cleanly, app processes business traffic, exporter returns metrics, Prometheus target is UP.
5. **Measure load:** scrape duration, samples per scrape, JVM memory/CPU, application latency, TSDB cardinality.
6. **Security review:** port binding, network policy, HTTP auth/TLS, and JMX/RMI path if standalone; never expose metrics publicly.
7. **Staged rollout:** test on one replica/canary before expanding; verify service, namespace, environment, and owner labels.
8. **Post-change verification:** Prometheus Targets, <code>up</code>, heap metric, rules/alerts, Grafana panels, and live JVM health.
9. **Clear rollback:** if startup fails or overhead spikes, revert JVM flags/image and exporter config; confirm recovery.
10. **Manage upgrades:** pin JMX Exporter versions, diff outputs/names across versions, test PromQL/alerts before rolling out.

**Note on exporter YAML updates:** JMX Exporter supports configuration reloading and reload-failure metrics in supported versions, yet do not assume **every file edit** takes effect instantaneously. Verify version docs and live `/metrics` output; when certainty is required, perform a controlled rollout/restart.

## 16. End-to-End Lab and Completion Criteria

**Context:** a legacy JVM service runs in staging without <code>/metrics</code>. The goal is bringing heap used into Prometheus/Grafana without changing Java code.

### Part A — Emit Metrics

1. Download the right agent JAR and create a minimal exporter YAML with <code>rules: [{pattern: ".*"}]</code> for discovery.
2. Start the app with <code>-javaagent:...=127.0.0.1:9404:...</code> when Prometheus and JVM share a host; adjust listeners to match your network topology otherwise.
3. Check <code>/metrics</code>, HTTP headers, and sample values—not merely whether the TCP port is open.
4. Switch to a **scoped** exporter YAML using <code>includeObjectNames</code>, <code>includeObjectNameAttributes</code>, and the <code>legacy_jvm_heap_used_bytes</code> rule.
5. Confirm <code>legacy_jvm_heap_used_bytes</code> appears with sensible byte values before continuing.

### Part B — Scrape and Query

1. Add <code>scrape_configs</code> with the right target, <code>job_name: legacy-jvm</code>, and <code>service</code>/<code>environment</code> labels.
2. Run <code>promtool check config</code>, reload Prometheus via an authorized method, and check Status → Targets.
3. Run <code>up{job="legacy-jvm"}</code>, <code>legacy_jvm_heap_used_bytes{job="legacy-jvm"}</code>, and <code>scrape_samples_scraped{job="legacy-jvm"}</code>.
4. Create a Grafana panel for heap used per instance in bytes, and compare one timestamp against Prometheus's expression browser.
5. If adding an alert, choose a threshold tailored to the **staging service's** heap limit rather than a generic global threshold.

### Part C — Controlled Failure Drills

| Lab experiment | Expected observation | Conclusion |
|---|---|---|
| Point target to an unused port | <code>up=0</code>, Last Error connection refused/timeout | HTTP scrape path failure |
| Remove heap rule from exporter YAML and redeploy | Exporter stays UP, yet custom metric disappears | JMX collection config error, not network |
| Set <code>includeObjectNames</code> with no matching MBean | Endpoint responds yet selective metric is missing | Overly narrow/wrong MBean filter |
| Set wrong agent JAR path on a staging copy | Application fails to start | Startup failure requiring rollback, not a Grafana bug |
| Add a dynamic label from an MBean to a test metric | Series count/churn rises | Cardinality must be controlled |

**Final PASS criteria:**

- Application JVM runs normally with zero agent startup errors.
- HTTP <code>/metrics</code> works on the intended network path and is not publicly exposed.
- Prometheus target shows <code>up=1</code> steadily across scrapes.
- Custom heap metric lands in TSDB with accurate name, unit, and operational labels.
- Grafana displays matching data, and alerts target the right environment/team.
- Scrape duration and series count stay within bounds, with a tested rollback plan.

## 17. Self-Assessment Questions

**1. An application already exposes MBeans without <code>/metrics</code>. Must you edit source code to collect them?** Not necessarily. You can attach the JMX Exporter Java agent to read internal MBeans and serve HTTP metrics.

**2. When should standalone mode be chosen over the agent?** When you cannot attach an agent to the JVM, yet remote JMX/RMI is allowed and can be secured. You must then manage extra networking, TLS, authentication, and RMI hostnames.

**3. Is <code>hostPort: app:9999</code> in standalone mode the port Prometheus scrapes?** No. It is the remote JMX/RMI target; Prometheus scrapes the HTTP endpoint served by the standalone exporter, such as port 9404.

**4. Why should <code>pattern: ".*"</code> not be the production default?** It can pull excessive MBeans/attributes, create unpredictable metric names, and inflate sample count and cardinality; narrow scope via filters and explicit rules.

**5. Is <code>legacy_jvm_heap_used_bytes</code> a Counter or a Gauge?** A Gauge, because used heap rises and falls as the application allocates and GC runs.

**6. Prometheus shows <code>up=1</code> yet the heap metric is missing. Should you adjust firewall rules?** No—first check MBeans, include filters, patterns, rule order, and metric relabeling; HTTP scraping already succeeded.

**7. Can you derive p99 latency solely from a single MBean's <code>ProcessingTimeMillis</code>?** No, unless the source provides proper distribution buckets. A single scalar average or total cannot yield percentiles.

**8. Where does <code>=9404:exporter.yaml</code> bind by default in agent 1.7.0?** <code>0.0.0.0:9404</code>; use <code>=127.0.0.1:9404:exporter.yaml</code> when you only want loopback.

**9. Adding the agent causes JVM startup failure; can Prometheus fix the application?** No. That is a JVM/app startup failure; read logs and roll back JVM flags/config rather than adjusting Prometheus jobs.

**10. When the JVM runs in a different Compose container from Prometheus, is target <code>localhost:9404</code> right?** Usually not. Use the Compose service DNS name and container port, such as <code>legacy-app:9404</code>, over a reachable Compose network.

## 18. Official References

- [Prometheus JMX Exporter 1.7.0 — overview](https://prometheus.github.io/jmx_exporter/): goals, modes, and configuration flow.
- [JMX Exporter — Java agent](https://prometheus.github.io/jmx_exporter/deployment/java-agent/): artifacts, <code>-javaagent</code> syntax, host/port binding, and startup behavior.
- [JMX Exporter — Standalone exporter](https://prometheus.github.io/jmx_exporter/deployment/standalone/): <code>hostPort</code>, <code>jmxUrl</code>, TLS, and remote JMX/RMI.
- [JMX Exporter — Rules](https://prometheus.github.io/jmx_exporter/configuration/rules/): input pattern format, rule ordering, type, name, value, labels, and unit conversion.
- [JMX Exporter — Object Names and Attribute Filters](https://prometheus.github.io/jmx_exporter/configuration/object-names/): scoping MBeans/attributes and <code>excludeJvmMetrics</code>.
- [JMX Exporter — HTTP Server Configuration](https://prometheus.github.io/jmx_exporter/configuration/http-server/): metrics path, thread pool, and request timeout.
- [JMX Exporter — Authentication and SSL](https://prometheus.github.io/jmx_exporter/configuration/authentication/): HTTP Basic authentication; see also [SSL/TLS](https://prometheus.github.io/jmx_exporter/configuration/ssl/) for HTTP and remote JMX.
- [JMX Exporter — Configuration Reference](https://prometheus.github.io/jmx_exporter/reference/configuration/): key catalog and limits for version 1.7.0.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_configs</code>, static/discovery targets, and relabeling.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric/label conventions, base units, and cardinality.

**Conclusion:** for JVM applications lacking <code>/metrics</code>, JMX Exporter provides a practical bridge from MBeans into the Prometheus ecosystem. **Choose the Java agent when possible**, bind the HTTP port with tight network reachability, constrain MBeans and rules, verify <code>/metrics</code> first, and then confirm <code>up</code> and live metrics inside Prometheus. Across multiple JVMs, keep label conventions, units, cardinality, and security consistent so TSDB, PromQL, recording/alerting rules, and Grafana deliver trustworthy signals.