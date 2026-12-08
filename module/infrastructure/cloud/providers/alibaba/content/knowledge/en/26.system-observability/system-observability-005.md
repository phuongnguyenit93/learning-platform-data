# Collecting Logs from ECS, Containers, and Java Applications

A Spring Boot service running on **Alibaba Cloud ECS** can throw HTTP 500 errors with logs scattered across multiple hosts. When moving to **Container Service for Kubernetes (ACK)**, Pod replacement makes `kubectl logs` insufficient for investigating past incidents. Meanwhile, on-call engineers need quick answers: which request failed, on which instance/Pod, whether the fault lies in Java code or RDS/OSS, and whether the error propagated to other services?

This lesson belongs to the **System Observability** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Aligned with building and operating Java applications on Alibaba Cloud—from VPC, ECS, OSS, and databases to containers, serverless, and events—it walks through standardizing Java logs, centralizing collection from ECS/containers with **LoongCollector** (the successor to Logtail), storing and analyzing with **Simple Log Service (SLS)**, correlating with **ARMS** tracing, and configuring alerts, retention, and cost guardrails.

Implementation guidance in this lesson prioritizes **Spring Boot 3.4+**, **SLF4J 2/Logback**, Java 17+, ECS Linux, and ACK using collector-supported containerd or Docker. For Spring Boot 3.0–3.3 or other collector/agent versions, adjust configurations per that version's documentation. Project, Logstore, namespace, and resource configurations in examples are illustrative only and do not exist by default in your account.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the path of a log event from a Java process to an ECS file or container stdout, through the collector, to an SLS Project/Logstore, and into queries/alerts.
2. Choose an appropriate collection approach for ECS, Docker/containerd, and ACK; distinguish **stdout**, **stderr**, **journald**, **application text files**, and **SDK push**.
3. Produce single-line JSON logs from Spring Boot, attaching `service`, `environment`, `requestId`, `traceId`, event codes, and structured errors without leaking secrets.
4. Set up LoongCollector, machine groups/collection rules, log parsing, indexing, queries, and heartbeat checks.
5. Handle Java stack traces, log rotation, restarts/rolling updates, high-throughput ingestion, and duplicate/missing log issues.
6. Correlate logs with traces/metrics to isolate ECS/ACK/RDS/OSS faults and define meaningful alerts.
7. Design RAM permissions, environment/tenant isolation, retention, masking, access auditing, and SLS cost controls.
8. Test the end-to-end collection pipeline, troubleshoot issues, and clean up sandbox resources after practice.

## 2. Logs, Metrics, and Traces Answer Different Questions

| Signal | Best at answering | Example |
|---|---|---|
| **Logs** | What happened at a specific step? | `payment_request_failed` with error code, `requestId` |
| **Metrics** | Are errors/latency rising across the system? | HTTP 5xx rate, JVM heap, RDS CPU/IOPS |
| **Traces** | Which services did a request traverse and where did it spend time? | HTTP API → order service → RDS → OSS |
| **Events/audit** | Who acted and what state did the system change? | Deployments, RAM policy changes, instance restarts |

Logs need enough detail for investigation without replacing metrics: counting errors by scanning every log line can be more expensive than using an appropriate counter. Traces may be sampled, so not every request has spans; logs may be filtered or delayed in collection, so they are not a complete record of every security event.

**Three layers must be observed together:** the Java application, the infrastructure running it (ECS/Pod/node), and dependent services (RDS, OSS, Redis/Tair, APIs). Seeing a Java stack trace without RDS CPU/connection state makes finding the root cause difficult.

## 3. Centralized Log Collection Architecture on Alibaba Cloud

~~~mermaid
flowchart TD
    subgraph Sources["Log sources"]
      J1["Spring Boot on ECS: JSON file"]
      OS["Linux/systemd/Nginx text logs"]
      J2["Spring Boot on ACK: stdout JSON"]
      POD["Container stderr / runtime logs"]
    end
    J1 --> C1["LoongCollector on ECS"]
    OS --> C1
    J2 --> C2["LoongCollector DaemonSet / sidecar"]
    POD --> C2
    C1 --> PIPE["Collection rule + parse/filter/mask"]
    C2 --> PIPE
    PIPE --> SLS["SLS Project / Logstore"]
    SLS --> IDX["Field indexes + Query/SQL"]
    IDX --> DASH["Dashboard + alert"]
    IDX --> INCIDENT["Investigate by requestId/traceId"]
    ARMS["ARMS tracing/metrics"] <--> INCIDENT
    SLS --> ARCH["Shipping/Archive per retention"]
~~~

**Core components:**

- **Simple Log Service (SLS)**: managed service for collection, storage, search, analytics, dashboards, and alerts.
- **Project**: regional management unit in SLS; contains multiple Logstores and related configurations.
- **Logstore**: log storage unit partitioned by data type, retention, shards/indexes/billing mode.
- **LoongCollector**: agent that collects host/container logs, preprocesses them, and sends them to SLS; the next generation of **Logtail**. Some screens/docs still use the name Logtail.
- **Machine group**: set of ECS/VM hosts bound to collection rules; heartbeats confirm collector connectivity to SLS.
- **Collection rule / pipeline**: specifies data source, filtering, parsing, and export target; must be applied to the right machine group/collector.
- **ARMS Application Monitoring**: tracing, JVM/app instrumentation, and trace/log correlation when properly configured; does not automatically replace SLS log ingestion.

An SLS Project does not automatically contain logs upon activation. **The application must emit logs**, the collector must be installed and properly configured, the Logstore must ingest data, and finally indexes/search enable querying.

### 3.1. Choosing the Path for Each Workload

| Workload | Preferred log source | Collection method | Notes |
|---|---|---|---|
| Spring Boot running directly on ECS Linux | JSONL file or stdout redirected cleanly to a file/journal | LoongCollector host file collector | Needs valid paths/read permissions and rotation |
| Nginx/reverse proxy on ECS | Access/error text files | LoongCollector host text collection | Separate access and error Logstores |
| Spring Boot containers on ACK | **stdout** as single-line JSON | LoongCollector DaemonSet | Independent of filesystem inside the Pod |
| Containers needing dedicated file collection | Files on properly mounted volumes | LoongCollector file collector or sidecar | Watch lifecycle/permissions and symlinks |
| Serverless containers / special workloads | stdout or files depending on product | Built-in collector or sidecar when supported | Do not assume nodes exist for DaemonSets |
| Java needing complex log enrichment | Logback/Log4j2 with context/tracing | JSON → collector; SDK push only when truly required | Direct SDK push can introduce network/backpressure into hot paths |

**Default recommendation:** on Kubernetes, have Java apps write logs to stdout; on ECS running as a host service, use a stable JSON file continuously tailed by the collector. Never collect both stdout and a file containing the same events, or logs will be duplicated.

## 4. Designing Projects, Logstores, and Data Boundaries

Before installing agents, decide where logs live, who can view them, and how long they are kept.

| Entity | Example name | Scope |
|---|---|---|
| Dev SLS Project | `myapp-dev-cn-hangzhou` | Logs from development environments |
| Production SLS Project | `myapp-prod-cn-hangzhou` | Isolates permissions and costs from dev |
| Application Logstore | `java-app-logs` | Spring Boot JSON logs |
| Ingress Logstore | `ingress-access-logs` | Nginx/ALB ingress (when source and flow match) |
| System Logstore | `ecs-system-logs` | Controlled syslog/journald export |
| Security/audit Logstore | `security-audit-logs` | Stricter read permissions than app logs |

Names are illustrative only. Not every control-plane or security log can be written freely into custom Logstores; some services use **dedicated Logstores** with specialized policies.

### 4.1. Choosing Logstore Type

Per current SLS documentation, **Standard Logstores** provide full search, SQL analytics, and dashboards/alerts; **Query Logstores** optimize costs when primarily performing keyword searches and come with analytical limitations. Choose based on required capabilities rather than picking the cheaper type and expecting full SQL support.

SLS offers billing models such as **pay-by-feature** (itemized usage components) and **pay-by-ingested-data** (based on raw ingestion volume with specific conditions/tiers). Features, quotas, and pricing vary by Region, time, and Logstore type. Do not hardcode prices in long-lived runbooks; consult current pricing tables and your actual account.

### 4.2. Retention and Independent Data Lifecycles

Example operational policy (not Alibaba Cloud defaults):

- Debug/staging logs: 3–7 days.
- Standard production app logs: 14–30 days.
- Audit/security logs: per regulatory, contractual, and organizational policies.
- Long-term archive: ship to OSS/appropriate storage when retention justifies it.

**Shortening retention in SLS does not automatically delete copies shipped to OSS/MaxCompute**, nor does it delete logs stored in APM, container runtimes, backups, or SIEMs. Each destination has its own retention, permissions, and deletion procedures.

### 4.3. Field Organization Principles

Standardize exploited fields across services:

| Logical field | Example | Notes |
|---|---|---|
| Timestamp | ISO-8601 UTC | SLS also maintains its own event time `__time__`; do not confuse with ingest time |
| `service` | `order-api` | Short, stable name |
| `environment` | `prod` | Prevent test/prod mix-ups |
| `level` | `INFO`, `WARN`, `ERROR` | Consistent casing |
| `event` | `order_created`, `db_timeout` | Low-cardinality, convenient for aggregation |
| `requestId` | `d8f1...` | Generated by trusted gateway/app; contains no PII |
| `traceId` / `spanId` | From trace context | Present only when tracing is active/injected |
| `tenantAlias` | Controlled internal tenant code | Avoid full customer names/emails |
| `errorCode` | `RDS_CONNECTION_TIMEOUT` | Standardized error codes |
| `durationMs` | `42` | Numeric for statistics |
| `instanceId` / `pod` | Collector metadata | Should not be self-declared by clients |
| `message` | Brief description | Never embed raw request bodies or secrets |

Separate application-emitted fields from collector metadata: a Java process on ECS does not need to fake `podName`; LoongCollector enriches node/Pod/container metadata in supported modes.

## 5. Standardizing Java Logs Before Collection

Free-form lines like `2026-11-29 10:00:00 ERROR ...` are searchable, yet hard to aggregate by field and brittle when Java exceptions span multiple lines. **JSON Lines (JSONL)—one JSON object per line**—lets parsers split every event cleanly.

Illustrative example:

~~~json
{
  "@timestamp": "2026-11-29T09:00:00Z",
  "level": "ERROR",
  "logger_name": "example.orders.OrderService",
  "thread_name": "http-nio-8080-exec-3",
  "service": "order-api",
  "environment": "sandbox",
  "event": "order_save_failed",
  "requestId": "r-6a8b9c",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "errorCode": "DB_TIMEOUT",
  "durationMs": 1500,
  "message": "Unable to persist order",
  "exceptionClass": "SQLTransientConnectionException"
}
~~~

The example JSON is formatted across multiple lines for readability; **actual output lines must be one JSON object per line**. Only populate `traceId` when a real span exists; do not assign a random UUID and call it a distributed trace ID. An application `requestId` differs from an Alibaba Cloud API `RequestId`; both can be logged under distinct fields.

### 5.1. Spring Boot 3.4+: Built-In Structured Logging

Starting with Spring Boot **3.4+**, the framework provides built-in structured console/file logging supporting formats such as `ecs`, `gelf`, and `logstash`. **Here `ecs` stands for Elastic Common Schema and is completely unrelated to Alibaba Cloud Elastic Compute Service (ECS).**

To easily query `level`, `message`, and MDC fields, this example uses **Logstash JSON**:

~~~yaml
spring:
  application:
    name: order-api
logging:
  structured:
    format:
      console: logstash
  level:
    root: INFO
    example.orders: INFO
~~~

A log line looks like (abbreviated):

~~~json
{"@timestamp":"2026-11-29T09:00:00Z","@version":"1","message":"Order created","logger_name":"example.orders.OrderService","thread_name":"http-nio-8080-exec-1","level":"INFO","level_value":20000,"requestId":"r-6a8b9c","event":"order_created"}
~~~

Spring Boot 3.0–3.3 does not include this exact group of structured logging properties; use a compatible **Logback JSON encoder** or **Log4j2 JSON layout**. Do not copy Spring Boot 3.4 properties into an older runtime and assume JSON logging is enabled.

If the project uses a custom `logback-spring.xml` or `log4j2-spring.xml`, verify whether the appender/encoder respects the structured logging configuration. In some setups, custom encoders completely override Boot's defaults.

### 5.2. Logging with SLF4J 2 Without Manual JSON Concatenation

~~~java
package example.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderService {

    private static final Logger log =
            LoggerFactory.getLogger(OrderService.class);

    public void markCreated(String orderId) {
        // Log only safely categorized internal IDs.
        log.atInfo()
                .addKeyValue("event", "order_created")
                .addKeyValue("orderId", orderId)
                .log("Order created");
    }

    public void markFailed(String errorCode, Throwable cause) {
        log.atError()
                .addKeyValue("event", "order_save_failed")
                .addKeyValue("errorCode", errorCode)
                .setCause(cause)
                .log("Order persistence failed");
    }
}
~~~

Some encoders/formatters turn key-value pairs into structured JSON fields, whereas others inline them into the message; **inspect the actual output** of your formatter. Never manually concatenate `"{\"message\":\"" + userInput + "\"}"`: inputs containing newlines or quotes break JSON or enable log injection. A proper encoder must escape strings.

Exceptions can appear inside JSON as a stack trace field containing escaped newline characters; that remains **a single log event**. If a formatter prints stack traces across multiple physical lines, the collector needs matching multi-line aggregation.

## 6. Attaching `requestId` and Trace Context in Java

### 6.1. Request ID at the Servlet Layer

Each request should have a correlation ID created by a **trusted ingress or backend**, placed in MDC so logs on the same thread carry that ID. Spring MVC example:

~~~java
package example.observability;

import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class CorrelationFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Demo: backend generates the ID itself without trusting client-sent values.
        String requestId = UUID.randomUUID().toString();

        MDC.put("requestId", requestId);
        response.setHeader("X-Request-Id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

Declare `CorrelationFilter` as a Spring bean so the filter is registered. If an API Gateway/ALB layer generates a trusted request ID, you may accept that header from a **trusted proxy** with format/length validation and an ingress stripping policy; never trust arbitrary values from browsers.

**Limitations:** MDC is bound to platform threads. With `@Async`, Reactor/WebFlux, virtual threads, and message consumers, you need proper context propagation; never assume `ThreadLocal` crosses thread hops automatically. For Servlet async dispatch, configure filters and tracing per framework rules and test end-to-end. An ID in MDC does not automatically propagate to RDS or Alibaba Cloud APIs.

### 6.2. Trace ID from ARMS/OpenTelemetry

- ARMS/OTel instrumentation can generate/extract `traceparent` and attach `traceId`/`spanId` to the tracing context.
- If the app and agent support MDC/log injection, include these fields in JSON logs.
- **Do not use a self-generated `requestId` to fake a W3C `traceId`**; log `traceId` only when an active real span exists.
- Do not blindly print all `traceparent`/baggage headers: baggage can hold sensitive data if misconfigured.
- When calling RDS/OSS/OpenAPI, log correlation IDs and cloud API error codes/`RequestId`s; never log access keys or signed URLs.
- Many traces are sampled, so a log containing `traceId` does not guarantee all spans exist in ARMS; check sampling and trace retention.

ARMS documentation describes integration with **Log4j, Log4j2, and Logback**; certain agent versions inject trace IDs automatically. Capabilities and setup depend on version and edition. **Prove it with a test request**: verify the log shows a real `traceId` and ARMS contains a trace with that exact ID before considering correlation operational.

## 7. Log Level Policy and Java Errors

| Level | When to use | When not to use |
|---|---|---|
| `TRACE` | Short-lived deep local debugging | Enabled broadly in production |
| `DEBUG` | Technical flows, retries, routing decisions with secrets redacted | Raw HTTP headers/bodies, SQL parameters containing PII |
| `INFO` | Major business/operational milestones, startup, deploy | Inside tight loops or per file byte |
| `WARN` | Recoverable errors, retries, abnormal configurations | Logging normal requests as warnings |
| `ERROR` | Real operational failures requiring investigation | Re-logging the same exception stack trace at multiple layers |

### 7.1. One Error Should Have One Primary Log Site

When an exception propagates repository → service → controller, avoid logging `ERROR` with the stack trace at all three layers. Ideally:

1. Lower layers propagate contextual error codes/exceptions.
2. The top-level boundary decides the HTTP response and emits **one primary error event**.
3. Trace metrics and upstream `RequestId`s enrich fields.
4. On retries, log attempts at an appropriate level and record the final outcome as one clear event.

Do not treat `exception.getMessage()` as safe by default: certain drivers/SDKs embed SQL parameters, endpoints, token fragments, or request bodies. Enforce exception filtering, redaction, and log read audits.

### 7.2. Multi-Line Java Stack Traces

Collectors may read files line-by-line, splitting exceptions like the following into multiple records:

~~~text
2026-11-29 09:00:00 ERROR OrderService - failed
java.lang.IllegalStateException: demo
    at example.orders.OrderService.save(OrderService.java:42)
    at example.orders.OrderController.create(OrderController.java:19)
~~~

Two solutions:

- **Preferred:** use a JSON encoder that outputs exceptions as an escaped string inside **one JSON line**, parsed by the collector's JSON plugin.
- **Legacy text:** configure multi-line parsing based on a **log start-line pattern** (e.g., timestamp + level) to merge `at ...` and `Caused by:` lines into the preceding event; verify limits, timeouts, and flush latency.

For LoongCollector container collection, docs note multi-line flush buffers and maximum log entry size limits; huge stack traces can be truncated or split. **Do not raise limits infinitely**: fix overly verbose log sources, curb deep recursion/output, and test with real exceptions.

## 8. ECS Linux: Writing Stable JSONL Files

For Spring Boot running directly as a service on ECS, you can configure JSON logs to write to a file **instead of console only**:

~~~yaml
spring:
  application:
    name: order-api

logging:
  file:
    name: /var/log/order-api/application.jsonl
  structured:
    format:
      file: logstash
  level:
    root: INFO
~~~

This applies to **Spring Boot 3.4+** using default logging configuration; ensure the directory exists and the Java user has write access. If both console and file outputs remain active, ensure the collector harvests **only one copy** of the app log stream.

### 8.1. Illustrative systemd Unit

~~~ini
[Unit]
Description=Order API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=order-api
Group=order-api
WorkingDirectory=/opt/order-api
LogsDirectory=order-api
ExecStart=/usr/bin/java -jar /opt/order-api/order-api.jar
Restart=on-failure
RestartSec=5
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
~~~

This is a **Linux systemd** template requiring the `order-api` user/group, JAR, and runtime to be provisioned beforehand. `LogsDirectory=order-api` creates a directory under `/var/log` via systemd, matching the example path when permissions allow. Never use `chmod 777` for log write access; avoid running Java as `root`.

If writing to console under systemd, logs may go to **journald**; SLS host file collectors do not automatically read journal entries by pointing at a nonexistent JSONL file. Configure an appropriate ingestion path (supported journal forwarding/agent input or rotated file redirection). Do not collect both journald and a file if they contain identical data.

### 8.2. Verify Source Logs Before Blaming SLS

On an ECS sandbox:

~~~bash
sudo systemctl status order-api
sudo journalctl -u order-api -n 50 --no-pager
sudo ls -lh /var/log/order-api/
sudo tail -n 5 /var/log/order-api/application.jsonl
~~~

`journalctl` shows stdout/stderr if captured by systemd; `tail` shows the app file if `logging.file.name` is active. If no logs exist at the **source**, installing LoongCollector cannot fix it.

### 8.3. Rotation and Permissions

Unbounded log growth can fill an ECS disk and crash the system. You should:

- Pick either a rolling file appender (Logback) or `logrotate`; avoid **two independent rotation mechanisms** operating on the same file without understanding their interaction.
- Keep file counts/days and total disk usage bounded; delete old files only after the collector has had time to read them.
- Verify the collector's `copytruncate`/rename semantics, especially under rapid rotation.
- Never place logs in temporary directories wiped on reboot or behind symlinks unsupported by the collector.
- Restrict the agent's read permissions; do not grant application users access to sensitive logs from other services.

LoongCollector normally collects **incremental new logs** after configuration and does not automatically ingest pre-existing files. For historical imports, use **one-time collection** or equivalent supported features; do not assume logs are missing simply because the file predates enabling the collector.

## 9. Configuring SLS for ECS: From Host to Logstore

### 9.1. Create Project and Logstore

In the SLS console:

1. Select the **same Region as your ECS** for same-region collection; use a dedicated dev/sandbox Project.
2. Create a Standard Logstore `java-app-logs` when SQL analytics/alerts are needed.
3. Configure retention, capacity/shards, and billing mode according to requirements and projected volume.
4. Enable/create indexes **after knowing the log schema**; enable full-text and/or field indexes for queried/SQL fields.

Do not use the root/primary account for daily operations; setup may require admin privileges, while log readers only need scoped read/query permissions.

### 9.2. Install LoongCollector and Machine Groups

Current documentation outlines the **Import Data → Text Log → Machine Group** wizard for ECS in the same account/Region:

1. Select the sandbox ECS instance in the wizard, automatically installing LoongCollector if absent.
2. Create or attach the host to a machine group, e.g., `ecs-order-dev`.
3. Verify **machine group heartbeat = OK**.
4. Create a **server text logs** collection rule pointing to `/var/log/order-api/application.jsonl` or matching file pattern.
5. Select the **JSON** parser, configure keys, filters, and destination Logstore.
6. **Apply the collection rule to the machine group** rather than merely creating the rule in the console.
7. Emit a new test Java event, then inspect data preview and query results in SLS.

If ECS and SLS reside in different accounts/Regions or on non-Alibaba Cloud hosts, agent installation, identification, and endpoint setup differ. Never store broad-privilege credentials inside shell scripts committed to Git.

### 9.3. Heartbeat OK Does Not Guarantee Proper Collection

Heartbeat confirms collector-to-SLS connectivity, **not** that your parser, path, or indexes are right. For example:

- Heartbeat OK, wrong path → file is never read.
- Heartbeat OK, wrong JSON parser → only raw content appears or parse errors occur.
- Ingestion works, no index configured → Query & Analysis returns no expected results.
- No new logs emitted → incremental collector has nothing new to read.
- Rule not applied to machine group → file remains uncollected.

Therefore, verify end-to-end: **source event → agent → Logstore data preview → index → query**.

## 10. Containers and ACK: Prefer Single-Line JSON on stdout

For containerized Spring Boot, configure:

~~~yaml
spring:
  application:
    name: order-api
logging:
  structured:
    format:
      console: logstash
  level:
    root: INFO
~~~

Do not write app logs to the container image filesystem expecting them to survive Pod deletion. Container runtimes keep/rotate stdout locally on nodes, but retention and history are limited. Centralized collection before Pods vanish is the primary purpose of SLS.

### 10.1. Illustrative Pod/Deployment Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: order-dev
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        team: payments
    spec:
      containers:
        - name: app
          image: registry.example.invalid/order-api:1.0.0
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "dev"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

`registry.example.invalid` is a placeholder only; manifests must reference real deployed images and existing namespaces. Never place AccessKeys/SLS secrets in plaintext manifests. The LoongCollector DaemonSet on nodes must be installed separately; the app deployment above **does not turn on SLS automatically**.

### 10.2. Verify from Kubernetes First

~~~bash
kubectl get pods -n order-dev -l app=order-api
kubectl logs -n order-dev deployment/order-api -c app --tail=20
kubectl logs -n order-dev deployment/order-api -c app --previous --tail=20
~~~

`--previous` helps when the current container restarted and previous instance logs remain on the node; it is not durable storage for deleted/replaced Pods. When multiple Pods exist and you need a specific one, run `kubectl logs pod/<pod-name>` instead of letting `deployment/...` pick one arbitrarily.

### 10.3. LoongCollector on ACK

LoongCollector supports:

- **DaemonSet:** agent per node collecting stdout/file logs for multiple Pods; typically the default choice for ACK.
- **Sidecar:** agent alongside the Pod, suitable for specific serverless/security/high-throughput/dedicated file-path scenarios.
- **Collection rules by namespace, Pod, container, label, and environment variable** to avoid harvesting unrelated workloads.
- **Metadata enrichment** with Pod, image, namespace, and host to pinpoint log origins.
- **Multi-line processing**, masking, and JSON parsing per selected pipeline.

Current SLS container docs describe support for Docker and containerd runtimes along with socket/driver/permission requirements. Do not apply identical configs to Docker and containerd if their stdout/file paths differ. **Never enable two overlapping configs on the same log source** unintentionally, as that causes double ingestion and extra charges.

### 10.4. Setup via ACK/SLS Console

General workflow:

1. In your sandbox ACK cluster, check if the LoongCollector/Logtail add-on is installed. On newer clusters/supported Regions, prefer LoongCollector.
2. Identify the same-Region SLS Project/Logstore and collector write permissions.
3. Create a collection configuration for **container stdout**; filter namespace `order-dev`, container `app`, label `app=order-api`.
4. Choose JSON parsing (one event per line) and enable metadata enrichment.
5. Apply the rule and verify the collector matched the intended Pods/containers in **container metadata preview**.
6. Emit a log with `event=collector_probe` and a unique `requestId`, and verify it arrives in the Logstore.
7. Roll the Pod and confirm new logs continue arriving with metadata distinguishing old and new Pods.
8. Run a negative test: a Pod not matching the filter is **not** shipped into `order-api`'s Logstore.

Do not equate the line limit shown in `kubectl logs` with what is stored in SLS; ACK console Pod viewing and centralized SLS storage are separate mechanisms.

## 11. Managing Collector Configs via CRD/GitOps

On ACK, SLS provides CRDs such as **ClusterAliyunPipelineConfig (AliyunPipelineConfig)** and **AliyunLogConfig**. Current documentation recommends `AliyunPipelineConfig` for pipeline-based configuration managed through Kubernetes/GitOps.

A declarative CRD skeleton:

~~~yaml
# Structural skeleton only, NOT a complete manifest ready to apply.
apiVersion: telemetry.alibabacloud.com/v1alpha1
kind: ClusterAliyunPipelineConfig
metadata:
  name: order-java-logs
spec:
  project:
    name: myapp-dev-cn-hangzhou
  config:
    inputs: []       # Must configure an input plugin matching runtime
    processors: []   # JSON parse/mask/filter as needed
    flushers: []     # Must configure flusher_sls with right region/logstore
~~~

The block above illustrates **overall schema** only and intentionally leaves `inputs`/`flushers` empty so it is not mistaken for a runnable config. When deploying, populate plugins matching your LoongCollector version per **AliyunPipelineConfig parameters** docs, specifying stdout/file inputs and `flusher_sls` pointing to the Project/Logstore. Run the commands below **only with a complete real manifest**:

~~~bash
kubectl apply -f order-java-logs.yaml
kubectl get clusteraliyunpipelineconfigs
kubectl get clusteraliyunpipelineconfigs order-java-logs -o yaml
~~~

Inspect `status.success` and `status.message` (when populated by the controller). When a collection rule is managed by a CR, **the CR is the source of truth**: console edits may be overwritten by the controller. Never manage the same rule simultaneously via the console and GitOps. Production collector changes require review because a broken parser can cause telemetry loss or ingestion spikes.

In labs, beginners may start with the console wizard; across multiple clusters, adopt CRDs once the team standardizes schemas and policies. Never copy legacy Logtail CRD templates into newer LoongCollector environments without checking API groups and plugin compatibility.

## 12. Collecting Container Text Files: When Is It Actually Necessary?

Sometimes Java must write log files inside a Pod to integrate with a legacy product or sidecar. In that case:

- Files must reside on a volume/mount readable by the collector.
- Configured paths must match the **physical path** rather than relying on symlinks if unsupported by the collector.
- LoongCollector needs access to node/container metadata and runtime mount points.
- Define file rotation/retention **inside the container and on the node**.
- Avoid feedback loops by never collecting the collector's own diagnostic log files.
- If stdout and the file contain identical events, collect only one source or deduplicate explicitly.

On ACK, **stdout** is usually simpler and least coupled to file lifecycles. Choose file collection only when it brings concrete value (legacy logs, access logs, multiple distinct log files) and test rotation/mounts thoroughly.

## 13. JSON Parsing, Indexing, and SLS Query & Analysis

Once the collector writes data into the Logstore, configure **indexes**. Per SLS docs, both keyword search and SQL analysis depend on proper indexes. For fields aggregated with `SELECT`, create **field indexes** with analytics enabled using the right data type (`text`/`long`/`double`).

### 13.1. Inspect Raw Data First

1. Open SLS Project → Logstore → **Query & Analysis**.
2. Select the correct time range and timezone (e.g., last 15 minutes).
3. Open Data Preview/Raw Logs to confirm JSON events are parsed into fields rather than sitting inside a single `content` string.
4. If indexes are missing, enable indexes for needed fields: `level`, `service`, `environment`, `event`, `requestId`, `traceId`, `durationMs`, `errorCode`.
5. Verify **actual** field names; Logstash JSON uses `level`, whereas Elastic Common Schema JSON may use `log.level`.
6. Run SQL only after field indexes and analytics are ready; newly enabled indexes do not automatically make old data fully queryable unless reindexed where supported.

### 13.2. Sample Queries

The queries below assume the collector parsed JSON into **top-level fields** and SLS indexed them accordingly:

**Find error logs:**

~~~text
level:ERROR
~~~

**Find by `requestId`:**

~~~text
requestId:"r-6a8b9c"
~~~

**Count logs by level in the selected time range:**

~~~sql
* | SELECT level, count(*) AS events
    GROUP BY level
    ORDER BY events DESC
~~~

**Top error codes:**

~~~sql
level:ERROR | SELECT errorCode, count(*) AS errors
              GROUP BY errorCode
              ORDER BY errors DESC
              LIMIT 10
~~~

**Error breakdown by service:**

~~~sql
level:ERROR | SELECT service, count(*) AS errors
              GROUP BY service
              ORDER BY errors DESC
~~~

**Check p95 of `durationMs` (assuming numeric field index):**

~~~sql
event:api_request_completed | SELECT approx_percentile(CAST(durationMs AS DOUBLE), 0.95) AS p95_ms
~~~

SLS's `approx_percentile` expects a `DOUBLE` argument; the cast prevents errors if `durationMs` was indexed as `LONG`. Field indexes and the SQL engine must still support that cast. These queries do not represent true p95 if the app logs requests via sampling, drops failed requests, or logs duration inconsistently.

If JSON logs remain unparsed inside `content`, parse them into fields first or switch to nested/JSON query syntax matching how SLS indexes them. **Never copy these queries and conclude "no logs exist" when your actual schema differs.**

### 13.3. Example Time-Series Query by Service

~~~sql
* | SELECT date_trunc('minute', from_unixtime(__time__)) AS minute,
           count(*) AS events
    WHERE service = 'order-api'
    GROUP BY minute
    ORDER BY minute
~~~

`__time__` is the SLS event time field used for storage/retrieval. Distinguish **event timestamp** inside JSON, host clock time, and ingest time, especially when ECS NTP drifts or logs experience buffering delays.

## 14. Combining Logs with ARMS Traces and Metrics

When a customer reports "order placement failed," investigate in sequence:

1. Obtain the `requestId` returned by ingress/backend or a real `traceId`.
2. SLS: find `order_request_failed`, service, Pod/instance, and `errorCode`.
3. ARMS trace: inspect HTTP spans, durations across RDS, OSS/OpenAPI, retries, and downstreams.
4. CloudMonitor/RDS/ACK: inspect CPU, memory, pod restarts, DB connections, QPS, and networking at the same timestamp.
5. Conclude whether the fault lies in code, connection pools, networking, or cloud services; file an incident with cross-referenced evidence.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant B as Spring Boot
    participant R as RDS
    participant O as OSS
    participant S as SLS
    participant A as ARMS
    C->>B: POST /api/orders
    B->>A: Trace spans
    B->>R: SQL
    R-->>B: timeout
    B->>S: JSON log {requestId, traceId, errorCode}
    B-->>C: 503 + X-Request-Id
    C->>B: Report requestId
    Note over S,A: Correlate log -> trace -> RDS metrics
~~~

The diagram depicts **logical observability targets**. With LoongCollector, Java writes to stdout/file first and the agent ships to SLS; applications do not necessarily push to SLS synchronously on every log event. Traces are typically shipped separately by an agent to ARMS.

### 14.1. Which Correlation ID Serves Which Purpose?

| ID | Created/verified by | Used for |
|---|---|---|
| Internal `requestId` | API Gateway/backend | Correlating logs of a single HTTP request |
| `traceId`/`spanId` | OpenTelemetry/ARMS tracing context | Following a distributed trace |
| OSS/RDS/OpenAPI `RequestId` | Returned by Alibaba Cloud services | Troubleshooting tickets with cloud support |
| `messageId`/`eventId` | Queue/event producer | Reconciling messages, retries, idempotency |
| `jobId` | Batch/scheduler | Grouping background task logs |

If a request ID stays only in the request thread without being passed into messages/jobs, async execution loses traceability. In event-driven workflows, carry correlation IDs in message metadata and restore context in the consumer.

## 15. Separating System, Container, and Application Logs

Not all logs belong in the same Logstore:

- **ECS host:** OS syslog/journald, sshd/security events, Nginx, Java service stdout/files.
- **ACK node/container:** node runtime, kubelet or container logs, app stdout, ingress access logs.
- **ACK control plane:** API server/audit/controller logs when supported by service/edition; typically go to dedicated Logstores.
- **Java app:** business events, exceptions, latency, connection pools, retries, request context.
- **Cloud services:** RDS audit/slow logs, OSS access logs, API Gateway/ALB access logs, RAM ActionTrail—each product has its own export mechanism and does not "appear" merely from installing LoongCollector on ECS.

When designing dashboards, know **which logs come from hosts** and **which come from managed services**. You cannot install a collector inside managed RDS/OSS instances as on ECS; use each product's native log integration.

## 16. Protecting Sensitive Data in Logs

Log sets can accumulate customer payloads, tokens, and identifiers if developers over-log. Even if original files/buckets were private, aggregating into SLS creates another store that must be secured.

### 16.1. What Never to Log

- `Authorization: Bearer ...`, API keys, AccessKeys, STS session tokens, cookies, passwords.
- Request/response bodies containing customer records, account numbers, health data, or sensitive attributes.
- **Full OSS presigned URLs** (query strings carry signatures and credentials).
- JDBC URLs containing passwords, environment dumps, Kubernetes Secret values.
- AI prompts/responses or RAG documents unless approved storage and retention workflows exist.
- Driver stack traces/errors that expose unredacted SQL parameters or request bodies.

### 16.2. Risk-Reduction Hierarchy

1. **Never emit sensitive data into logs**: logging policies, code review, structured field allowlists.
2. **Redact at the Java logging layer** when hard-to-control data arises.
3. **Mask/drop before entering the Logstore**, using version-compatible collector processing plugins (do not pin all security on one regex).
4. **RBAC/RAM on SLS** by project/Logstore and viewer role; audit access actions as needed.
5. **Encryption, network, retention, and archive policies** tailored by data classification.
6. **Test with synthetic data** to catch key/token leaks; add secret scanning in CI/log pipelines.

**Warning:** masking after logs are stored in SLS or after shipping does not remove originals elsewhere. The best design is **never logging sensitive data at the source**.

### 16.3. Least-Privilege RAM Permissions

Broad administrative policies such as `AliyunLogFullAccess` grant sweeping access to SLS; `AliyunLogReadOnlyAccess` grants broad account-wide read access within policy scope. Production should use **custom RAM policies** scoped by project/Logstore and actions appropriate to each operational role.

Separate at minimum:

- **Collector identity:** write logs / read needed configs for designated targets via supported integrations, with no account admin rights.
- **Developer:** query dev Logstores or approved production views.
- **SRE/on-call:** query logs and manage alerts per responsibility.
- **Security/audit:** access sensitive Logstores under approval and retention policies.
- **Automation:** create/update collection configs within authorized scopes; never grant full access across all Projects.

SLS provides **Permission Assistant** to craft granular policies. Carefully check `log:Get*`, `log:List*`, `log:*LogStore` actions and resource ARNs; permission to list projects does not grant read access to Logstore contents. For cross-account setups, apply appropriate access conditions/assume-role flows and avoid storing long-lived static AccessKeys in containers.

## 17. Retention, Indexing, Sampling, and Costs

### 17.1. An Illustrative Calculation

Suppose a service runs 10 Pods, each logging **25 events/second** at an average of **500 bytes/event**:

\[
10 \times 25 \times 500 = 125\,000 \text{ bytes/second}
\]

In one day:

\[
125\,000 \times 86\,400
= 10.8\ \text{GB/day (decimal, approximate)}
\]

Over 30 days: roughly **324 GB of raw data** before compression, indexing, metadata, copies, and billing factors. This is not an exact SLS bill estimate. Burst traffic, stack traces, and heavy access logs can push actual volumes much higher.

### 17.2. Cost-Management Levers

| Decision | Optimization | Risks to weigh |
|---|---|---|
| Log level | Production INFO/WARN/ERROR; time-boxed DEBUG | Too little logging hinders troubleshooting |
| Event schema | Avoid huge bodies and repetitive events | Loss of information if over-filtered |
| Field indexes | Index queried/analyzed fields instead of everything | Unindexed fields cannot be queried as fields |
| Retention | Choose days based on needs and compliance | Data purged before investigations finish |
| Logstore type | Standard for SQL analytics, Query for search-only | Query lacks full analytics |
| Tiering/archive | Use appropriate storage tiers/shipping | Not instantaneously queryable; must manage copy lifecycles |
| Multi-line | Merge stack traces into one event | Needs buffering and size caps; can add delay |
| Filtering | Drop successful healthchecks/routine heartbeats | Never strip away error evidence |
| Sampling | Cap debug or sample high-volume success events | Never sample away critical audit/failure events |

Do not look solely at "stored GB": depending on billing mode, charges may include **ingestion, index traffic, shards, operations, analytics, shipping, egress**, or other components. Verify current regional monthly pricing rather than relying on static numbers in articles.

### 17.3. Preserving Critical Events

You can throttle high-frequency success logs, but never sample indiscriminately:

- Mandatory security/audit events per policy.
- RAM permission or secret changes.
- Payment or hard-to-recover write failures.
- Cloud resource creation/deletion.
- Cross-tenant incidents or unauthorized data access.

For extreme throughput, solve capacity with telemetry pipeline design, quotas/shards, and appropriate storage—do not hide critical events just to cut costs.

## 18. Pipeline Monitoring: The Log Collector Must Also Be Observed

A logging pipeline can fail even while the application returns HTTP 200. Checkpoints to monitor:

| Stage | Metrics / signals | Consequence |
|---|---|---|
| Java source | Log counts, app errors, stdout/file size, logging exceptions | No input events emitted |
| ECS/Pod | Disk space, container restarts, file rotation, CPU/memory | Log files deleted or unwritten |
| LoongCollector | Agent heartbeat, CPU/memory, collection errors, retry queue | Drops/delays, parsing failures |
| SLS ingestion | Ingest bytes/events, rate, latency, write errors/throttling | Delayed or missing logs |
| SLS index/query | Index status, field types, time range | Data exists but cannot be found |
| Alert/delivery | Query execution, false positives, notification delivery | Failures occur without notifying anyone |

SLS docs describe **Basic Diagnostics** and **Advanced Diagnostics** for LoongCollector to inspect heartbeats, parse errors, file paths, speed, and blockages. An overloaded collector or high node churn can cause **log loss**; checkpoints reduce risk but do not guarantee exactly-once delivery across all sources.

### 18.1. End-to-End Latency

Using a probe event with a unique ID and source timestamp, measure:

- `T0`: Java writes the event.
- `T1`: collector reads the event.
- `T2`: event appears in the Logstore.
- `T3`: index is ready and queries return the event.
- `T4`: alert triggers (if applicable).

Do not treat `T2` and `T3` as simultaneous: data can be ingested before indexing completes. Alert windows should not be shorter than realistic pipeline lag plus evaluation intervals.

## 19. Alerting: Designing for Actionable On-Call Response

Common rules:

| Alert | Sample condition | Required context |
|---|---|---|
| HTTP 5xx burst | Error ratio exceeds threshold over 5 minutes | Service, environment, `errorCode`, dashboard |
| RDS timeout | `DB_TIMEOUT` spikes abnormally | Connection pool pending, RDS CPU/IOPS |
| OSS access denied | `OSS_ACCESS_DENIED` rises after deploy | Region, service, role, `requestId` |
| LoongCollector silent | No heartbeat/data within reasonable threshold | Machine group, node, last seen, ingestion lag |
| Container restart loop | Pod restarts rise while app emits no new logs | Namespace, pod, image version |
| Auth failure spike | Rising auth failures per service | PII-scrubbed source category, policy response |

Do not alert on `ERROR > 0` for every service when transient retries are normal; establish baselines and classify severities. A query counting logged errors goes blind when the collector stops shipping; **telemetry-loss alerts** must be independent of application error alerts.

### 19.1. Rapid Response Workflow

1. Alerts include **service, env, timestamp, dashboard/search links, and owner**.
2. On-call verifies whether the error is widespread or isolated to one instance/tenant.
3. Use `requestId`/`traceId` to correlate app, RDS, and OSS evidence.
4. Check deployments/config changes near the onset time.
5. Roll back, reduce concurrency, or recover dependencies once evidence supports it.
6. After resolution, record an incident timeline with **secret-scrubbed** logs; never paste raw SLS logs into public chats.

External notifications (email/webhook/IM) also store data: never send raw payloads, tokens, or PII in alert bodies.

## 20. Troubleshooting Missing Logs in SLS

### 20.1. Ordered Diagnostic Table

| Symptom | Priority checks | Remediation |
|---|---|---|
| No file on ECS | Logging config, directory permissions, app startup | Fix `logging.file.name`/systemd permissions |
| `kubectl logs` lacks JSON | Wrong Boot version/profile or custom Logback | Check runtime/config and encoder |
| Machine group heartbeat FAIL | Improper agent install, UID/IP/Region/endpoint/network | Use SLS heartbeat diagnostics; verify collector |
| Heartbeat OK but no data | Rule not applied, wrong path, file not updating | Check rule, path, emit new log |
| Container does not match | Wrong namespace/labels/container name filter | Inspect container metadata preview; fix selector |
| Logstore has data but search empty | Missing index, wrong field, wrong time range/timezone | Enable field index; select right window |
| JSON parse error | Multi-line logs, unstable encoder, oversized fields | Test JSON sample; tune parser/multi-line |
| Duplicate logs | Collecting both console and file, or two collection rules | Keep one source or deduplicate explicitly |
| Logs arrive slowly | Collector backlog, SLS throughput, network | Measure lag, inspect diagnostics, adjust pipeline capacity |
| Pod loses tail logs on restart | Rotation and node/container lifecycle, slow collector | Collect stdout centrally; tune buffer/size |
| Missing `traceId` | Agent not injecting MDC or no active trace | Check ARMS version, trace propagation, sampling |
| SLS query 403 | RAM only permits listing projects, not reading Logstore | Grant custom permissions for target Logstore |

### 20.2. Heartbeat and Endpoints

For ECS in the same account/Region, the LoongCollector wizard supports automatic setup; when heartbeat fails, verify:

- ECS and SLS Project share the same Region (unless custom cross-region setup is used).
- The agent is running and can reach the SLS endpoint (public/internal matching network topology).
- The machine group recognizes the host via IP or custom identifier.
- Agent user identifier/UID and RAM permissions are valid.
- Firewalls, security groups, proxies, or DNS are not blocking traffic.
- Collection rules are applied; initial startup may take a short time for heartbeats to stabilize.

SLS docs note viewing collector logs at `/usr/local/ilogtail/ilogtail.LOG` or bundled diagnostic files depending on version. Never edit or delete checkpoints without understanding the effect: the collector could re-read or skip data.

### 20.3. Log Format and Size Edge Cases

For Java, test all of these cases:

1. Normal short JSON event.
2. Exception with multiple `Caused by` clauses.
3. Messages containing Unicode and newline characters.
4. Events near the entry size limit.
5. Rolling file rename/truncate on ECS.
6. Pod restarts/rescheduling onto another node.
7. Several minutes of SLS disconnect followed by recovery.

Measure loss/duplication and latency rather than checking only a single simple log line.

## 21. Hands-On Lab: Observing Spring Boot on ECS and ACK

**Scenario:** an order management system runs one Spring Boot instance on ECS for testing and a two-Pod Deployment on ACK. Each order creation request touches RDS and saves an invoice to OSS. Goal: after triggering a simulated error, find the request and root cause in SLS without SSHing into hosts one by one.

### Part A — Standardize Java Logs

1. Enable Spring Boot 3.4+ Logstash JSON structured logging.
2. Emit `order_created`, `order_failed`, `invoice_stored`, and `collector_probe` events, each carrying `requestId` and an error code when applicable.
3. Use `CorrelationFilter` to generate `requestId` once per HTTP request and confirm MDC clears on completion.
4. Trigger a simulated exception; verify the stack trace is encapsulated inside a single-line JSON object.
5. Prove logs **never** contain `Authorization` headers, STS tokens, customer emails, raw request bodies, or presigned OSS URLs.

### Part B — Collect on ECS

1. Create an SLS Project and Standard Logstore in a sandbox Region.
2. Configure Java to write `/var/log/order-api/application.jsonl` under a non-root service account.
3. Install LoongCollector via the ECS wizard, create a machine group, and verify heartbeat.
4. Configure JSON file collection and apply it to the machine group.
5. Emit a new `collector_probe` event, verify it appears in SLS, and look it up by `requestId`.
6. Trigger log rotation, emit 20 more events, and count received events to detect losses or duplicates.

### Part C — Collect on ACK

1. Deploy Spring Boot writing single-line JSON to stdout in a sandbox namespace.
2. Install/enable the ACK-supported LoongCollector DaemonSet.
3. Create a collection rule filtering namespace/container/label, shipping to a dedicated Logstore or shared Logstore with metadata.
4. Confirm source output via `kubectl logs`, then locate `collector_probe` in SLS.
5. Perform a rolling restart of the Deployment; confirm new Pod logs carry updated metadata while historical logs remain queryable within retention.
6. Run another container not matching the filter and verify it is excluded from the application's Logstore.

### Part D — Queries, Alerts, and Incidents

1. Enable field indexes for `level`, `event`, `service`, `requestId`, `errorCode`.
2. Write queries to count `ERROR` by service, filter by `requestId`, and list top error codes.
3. Configure an alert when `order_failed` exceeds a test threshold.
4. Enable/verify trace correlation with ARMS if available on your account.
5. Perform a controlled LoongCollector interruption in sandbox; observe the telemetry-gap alert and recovery time.
6. Report estimated daily ingest GB, retention, read-role permissions, costs, and data-exposure risks.

### Completion Criteria

- **Right source:** ECS file and ACK stdout produce parseable JSON logs.
- **Right pipeline:** collector heartbeat and rules work, and SLS receives data.
- **Right search:** `requestId`/`traceId` and error codes are queryable via indexes.
- **Right security:** no secrets/raw PII in logs; least-privilege RAM enforced.
- **Right operations:** error and telemetry-gap alerts plus rotation/restart tests verified.
- **Right cost control:** retention, field indexes, and ingestion estimates governed.
- **Right cleanup:** remove only sandbox test objects/Pods/Logstores when done; never delete a production Logstore because **deleting a Logstore can permanently destroy logs without recovery**.

## 22. Test Matrix and Edge Cases

| ID | Setup | Expected outcome |
|---|---|---|
| T01 | JSON INFO log from Spring Boot | 1 event with `level`, `message`, `service` |
| T02 | HTTP request through `CorrelationFilter` | Thread logs share `requestId`; response includes header |
| T03 | Two consecutive requests reusing a thread | No stale `requestId` leak thanks to MDC cleanup |
| T04 | Multi-line Java exception | One JSON event or properly merged by collector without splitting |
| T05 | Message with Unicode/newlines | Valid JSON with no spurious split records |
| T06 | Simulated secret in input | Absent from SLS per masking policy |
| T07 | ECS LoongCollector rule not applied | No data despite running agent; applying rule starts flow |
| T08 | ECS app file rotates | No loss/duplication beyond defined tolerance |
| T09 | ACK Pod not matching selector | Excluded from the service's Logstore |
| T10 | ACK container restarts | New logs carry accurate Pod/container metadata |
| T11 | Collector stops shipping | Telemetry-gap alert fires within target time |
| T12 | Data present without index | Queries fail as expected; new data searchable after indexing |
| T13 | RAM role only has project list | Cannot read Logstore contents beyond permissions |
| T14 | Wrong Region/endpoint | Heartbeat fails; diagnostics surface error |
| T15 | Oversized log event | Collector truncates/rejects per limit; app bounds event size |
| T16 | Two rules reading same file/stdout | Duplicate ingestion detected; rule fixed |
| T17 | Trace sampling active | Logs with `requestId` still searchable even if trace unsampled |
| T18 | Retention expires | Old data purged from SLS; verify separate archive copies |
| T19 | Cost rises when DEBUG enabled | Ingest GB/day increases; alert or dashboard detects it |
| T20 | Sandbox cleanup | Only test resources deleted; production logs untouched |

## 23. Common Design Pitfalls

1. **Assuming creating a Logstore is enough.** Without an agent and rule, the Logstore stays empty.
2. **Using `kubectl logs` as historical storage.** Local logs vanish when Pods or nodes are replaced.
3. **Collecting the same event from both file and stdout.** Duplicates logs, skews counts, and increases cost.
4. **Logging request bodies and `Authorization` headers for "debugging."** Exposes sensitive data across SLS/APM.
5. **Failing to standardize a JSON schema.** Makes SQL analytics and correlation brittle.
6. **Skipping field indexes.** Data arrives, yet queries and analytics fail to behave as expected.
7. **Wrong time range or clock skew.** Creates the illusion that logs vanished.
8. **Ignoring RAM.** Every developer can read production logs carrying customer context.
9. **Omitting retention policies.** Storage and shipping keep accumulating charges.
10. **Never testing rotation or restarts.** Logs get lost when ECS disks fill or Pods rotate.
11. **Injecting randomly generated `traceId`s.** Cannot link to real traces in ARMS.
12. **Copying incompatible CRDs from older agent versions.** Controllers reject configs or parsers misbehave.
13. **Editing CRD-managed collection rules in the console.** Changes get overwritten by GitOps/controllers.
14. **Raising max log size indefinitely.** Collector buffers/throughput degrade, causing OOMs and higher costs.
15. **Alerting only on app ERRORs without collector silence alerts.** Logging pipelines break silently.
16. **Failing to separate ECS host logs from managed RDS/OSS logs.** Misses essential diagnostic data sources.
17. **Treating audit logs like application logs or vice versa.** Each needs distinct retention, security, and ownership.
18. **Deleting a production Logstore while cleaning up tests.** Deleted data is unrecoverable per SLS docs.

## 24. Production Deployment Checklist

- [ ] Identify all sources: ECS files/journald, container stdout, ingress, RDS/OSS managed logs, and owners.
- [ ] Pick SLS Project/Logstore matching Region, environment, data class, and RAM boundary.
- [ ] Enable Spring Boot 3.4+ structured logging or a compatible JSON encoder for older runtimes.
- [ ] Single JSON object per line, stable field schema, clear error/event codes.
- [ ] Include `requestId` and real `traceId` when traces are active; clean up and propagate MDC/context properly.
- [ ] Exclude tokens, passwords, signed URLs, raw PII, and prompts from logs.
- [ ] Install LoongCollector/Logtail at the right version and topology; never run two collectors on one source.
- [ ] Verify ECS machine group heartbeat OK and collection rules applied to the right hosts.
- [ ] Verify ACK namespace/container/label filters; justify DaemonSet vs. sidecar choice.
- [ ] Align JSON parser and field indexes with schema; verify Query & Analysis using a probe event.
- [ ] Test exception stack traces, rotation, container restarts, pod rollouts, and large logs.
- [ ] Configure alerts for both app errors **and** ingest/collector silence.
- [ ] Cross-reference ARMS/CloudMonitor using `requestId`/`traceId`/cloud `RequestId`.
- [ ] Enforce least-privilege RAM for log viewers; tighten controls on audit/security logs.
- [ ] Approve retention, SLS billing mode, indexes, ingest volume, and shipping archives.
- [ ] Maintain a diagnostic runbook from source → collector → Logstore → index → alert, plus recovery procedures.

## 25. Self-Check Questions

1. Why cannot `kubectl logs` replace SLS when investigating a Pod deleted yesterday?
2. What is the difference between ECS file collection and ACK container stdout collection?
3. What distinct roles do LoongCollector, Logtail, machine groups, collection rules, and Logstores play?
4. Why does a healthy heartbeat (`OK`) not guarantee logs are being collected properly?
5. Why should you use single-line JSON for Java exceptions rather than multi-line text stack traces?
6. When setting `logging.structured.format.console: ecs`, does `ecs` stand for Alibaba Cloud ECS or Elastic Common Schema?
7. Can a self-generated `requestId` replace an ARMS/OpenTelemetry `traceId`?
8. Why do `@Async` and message consumers lose MDC without explicit context propagation?
9. Data is present in SLS, yet `level:ERROR` returns nothing—what should you check?
10. How does a field index differ from a full-text index for SQL analysis?
11. If a collection rule is created by `ClusterAliyunPipelineConfig`, where should edits be made?
12. Why should you avoid collecting both stdout and a file for the same app when they hold identical events?
13. How does logging a presigned OSS URL differ in risk from logging an object key?
14. Does a 7-day SLS retention policy delete copies already shipped to OSS?
15. What limitations of the Query Logstore type make it unsuitable for SQL dashboards?
16. If a filter only logs errors and the collector stops running, what alert detects the outage?
17. Which cost items can increase if DEBUG is enabled across 50 Pods simultaneously?
18. Why must you test file rotation, container restarts, and network outages before trusting a pipeline?
19. What roles do ARMS traces, CloudMonitor RDS metrics, and SLS logs play when diagnosing a timeout?
20. Which resource boundary separates read permissions between production logs and dev logs?

## 26. References

Official documentation referenced against current products; support, component names, UI, and pricing may vary by Region/edition/version:

**Alibaba Cloud Simple Log Service and host collection:**

- [SLS — Collect and analyze ECS text logs using LoongCollector](https://www.alibabacloud.com/help/en/sls/getting-started) — quick start from ECS to Logstore, queries, and alerts.
- [SLS — Continuously collect text logs from hosts](https://www.alibabacloud.com/help/en/sls/host-text-log-collection-auto-install) — ECS hosts, machine groups, incremental collection, heartbeats, and file paths.
- [SLS — Kubernetes container log collection](https://www.alibabacloud.com/help/en/sls/kubernetes-cluster-container-log-collection-instructions) — stdout, files, metadata, DaemonSet/sidecar, and runtime limitations.
- [ACK — Collect container logs by LoongCollector DaemonSet](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/collect-kubernetes-cluster-text-logs-daemonset) — cluster collector integration.
- [SLS — Use CRs to manage Logtail configurations](https://www.alibabacloud.com/help/en/sls/use-crd-to-manage-collection-configurations/) — `AliyunPipelineConfig` and `AliyunLogConfig`, GitOps.
- [SLS — AliyunPipelineConfig parameters](https://www.alibabacloud.com/help/en/sls/kubernetes-cr-parameter-description) — input/processor/flusher schema and source-of-truth policy.

**Querying, permissions, retention, and troubleshooting:**

- [SLS — Query and analysis quick start](https://www.alibabacloud.com/help/en/sls/quick-guide-to-query-and-analysis) — indexes, SQL examples, and time range selection.
- [SLS — Query and analyze JSON logs](https://www.alibabacloud.com/help/en/sls/query-and-analyze-json-logs) — JSON field indexes and SQL analysis.
- [SLS — Manage a Logstore](https://www.alibabacloud.com/help/en/sls/manage-a-logstore/) — Standard/Query, retention, billing mode, tiering.
- [SLS — RAM access control](https://www.alibabacloud.com/help/en/sls/log-service-ram-access-control-permissions-configuration) — fine-grained permissions by Project/Logstore.
- [SLS — Troubleshoot heartbeat issues](https://www.alibabacloud.com/help/en/sls/troubleshooting-of-abnormal-heartbeat-problems) — agent installation, endpoints, UID/IP, heartbeats.
- [SLS — Troubleshoot LoongCollector collection issues](https://www.alibabacloud.com/help/en/sls/loongcollector-collection-exception-troubleshooting) — sources, parsers, rules, collection diagnostics.
- [SLS — Manage log retention](https://www.alibabacloud.com/help/en/sls/log-management) — data deletion, shipping, and archive lifecycles.

**Java structured logging, tracing, and agents:**

- [Spring Boot — Logging and structured logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — `logging.structured.format.console/file`, ECS/GELF/Logstash JSON.
- [Spring — Structured logging in Spring Boot 3.4](https://spring.io/blog/2024/08/23/structured-logging-in-spring-boot-3-4/) — JSON output examples for Logback/SLF4J.
- [Alibaba Cloud ARMS — Log analysis and trace ID correlation](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis) — linking Java logs with tracing.

**Key takeaway:** to collect ECS, container, and Java logs effectively, **standardize log sources first**, pick the right collector for ECS/ACK, verify the data path **source → heartbeat/rule → SLS ingest → index → query → alert**, and keep **permissions, secrets, retention, and costs** under control. A pretty dashboard does not prove good observability if collectors can drop logs or logs cannot be correlated to requests/traces.
