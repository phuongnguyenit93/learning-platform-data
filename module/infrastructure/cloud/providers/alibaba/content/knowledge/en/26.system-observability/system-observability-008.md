# ARMS and APM for Java Applications on Alibaba Cloud

## 1. Learning Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to build, deploy, and operate applications on Alibaba Cloud across ECS, VPC, OSS, databases, containers, permissions, monitoring, and cost control. This lesson belongs to the **System Observability** chapter and focuses on **ARMS and APM for Java applications**: how to collect performance signals, identify bottlenecks, and troubleshoot Spring Boot applications running on ECS or Container Service for Kubernetes (ACK).

After this lesson, learners will be able to:

1. Distinguish **Application Performance Monitoring (APM)** from merely watching CPU/RAM or reading logs.
2. Explain the relationships among **Application Real-Time Monitoring Service (ARMS)**, **Application Monitoring**, **Managed Service for OpenTelemetry**, Prometheus, and Simple Log Service (SLS).
3. Connect a Java/Spring Boot application to ARMS using a manual Java agent or automatic injection in ACK.
4. Interpret latency, throughput, error rate, JVM metrics, application topology, and distributed traces.
5. Build a workflow from alert to root cause while accounting for permissions, sensitive data, costs, and performance overhead.

**Running scenario:** an e-commerce system has `api-gateway`, `order-service`, `inventory-service`, and a database. Customers report that placing an order occasionally takes over 2 seconds. ECS/ACK still reports normal CPU. You need to pinpoint whether the bottleneck lies in the HTTP layer, the inventory service call, SQL queries, the JVM, or the network.

## 2. What Is APM and Why Does Java Need It?

Infrastructure monitoring answers: *does the machine still have resources?* APM answers: *where is a specific transaction slow or failing, which services are involved, and how are users affected?*

| Signal | Example | Value during investigation |
| --- | --- | --- |
| Metrics | Requests/second, p95 latency, error rate, GC pauses | Establishes **when**, **severity**, and **trends** of an incident |
| Traces | One request traversing gateway → order → inventory → DB | Pinpoints **the call path and time-consuming steps** |
| Logs | Exceptions, synthetic order IDs, business context | Explains **error details**; link with `traceId` for fast lookup |
| Profiling/JVM | Heap, GC, threads, CPU profiles | Identifies execution bottlenecks inside the JVM, if supported by edition/agent |

The three classic observability pillars are **metrics, traces, and logs**. Profiling adds code- and runtime-level visibility. No single signal suffices for every incident: low RAM does not rule out slow I/O, an error log does not show how long upstream waited, and sampled traces do not replace full aggregate counts.

### 2.1. RED and JVM/USE

For endpoints or services, the **RED** indicators are commonly useful:

- **Rate:** throughput, such as requests/second (RPS/QPS).
- **Errors:** count or percentage of failed requests, with an agreed failure definition (HTTP 5xx, exceptions, timeouts, business errors, etc.).
- **Duration:** request processing time, emphasizing p95/p99 alongside averages.

For resources, apply **USE** (Utilization, Saturation, Errors) such as CPU usage, thread pool saturation, or connection errors. In Java specifically, watch heap/non-heap memory, GC frequency and pause time, thread counts, JDBC connection pools, deadlocks, and timeouts.

Illustrative formulas over a fixed observation window:

```text
error_rate (%) = failed_requests / total_requests * 100
availability (%) = successful_requests / total_requests * 100

Example: 10,000 requests, 120 failed requests -> error_rate = 1.2%
```

**Note:** `p95 = 900 ms` means roughly 95% of observations had latency no greater than 900 ms in that dataset; it does not mean 95% of requests took exactly 900 ms. Units, time windows, and sampling policies must align when comparing numbers.

## 3. ARMS in the Alibaba Cloud Ecosystem

**ARMS (Application Real-Time Monitoring Service)** is Alibaba Cloud's application observability platform. Within it:

| Component | Primary role | When to choose |
| --- | --- | --- |
| **ARMS Application Monitoring** | Application APM; agents collect topology, APIs, errors, slow transactions, JVM, and version-dependent diagnostics | Java/Spring Boot, Dubbo, apps needing deep performance analysis |
| **ARMS Managed Service for OpenTelemetry** | Ingests, searches, and analyzes distributed traces via open protocols/tooling | Polyglot stacks, OpenTelemetry SDK/Collector usage, trace standardization |
| **Managed Service for Prometheus** | Collects and queries time-series metrics including infra/Kubernetes and apps | System-wide metric dashboards and alerts |
| **Simple Log Service (SLS)** | Collects, stores, and queries logs | Filtering exceptions, auditing, and correlating logs with traces |
| **Grafana/Alert Management** | Visualization and alert routing (per product/setup) | Tracking SLIs/SLOs and routing alerts to responders |

Do not equate *ARMS* with a single agent JAR: ARMS is the platform/service; the **Java agent** is the component attached to the JVM to perform *instrumentation*. Likewise, do not equate SLS with tracing: logs are event records, whereas traces capture parent–child relationships across calls.

### 3.1. Typical Data Flow

```mermaid
flowchart LR
  U[User] --> G[API Gateway]
  G --> O[order-service<br/>Spring Boot]
  O --> I[inventory-service]
  O --> DB[(RDS / MySQL)]
  I --> DB
  O -. Java agent .-> A[ARMS Application Monitoring]
  I -. Java agent .-> A
  G -. Trace context .-> O
  A --> T[Topology / Trace Explorer / APM metrics]
  O -. Application logs .-> S[Simple Log Service]
  I -. Application logs .-> S
  P[Prometheus / Cloud Monitoring] --> M[Metrics & Alerts]
```

Dashed arrows indicate collection/correlation flows. They **do not** imply ARMS automatically harvests every log or system metric; corresponding data sources must be enabled and configured.

An order-creation request typically shares a single **trace ID**, while each unit of work is a **span**: HTTP handling, REST/RPC calls, JDBC queries, and so on. Each span records start time, duration, attributes, and its parent relationship. For end-to-end traces, participating services must be instrumented and propagate trace context over supported protocols.

### 3.2. Two Implementation Approaches

**Approach A – ARMS Java agent:** automatically instruments supported frameworks via agent/bytecode injection with minimal code changes. Ideal for Java-centric stacks seeking JVM, SQL, and profiling visibility where supported.

**Approach B – OpenTelemetry:** instruments via SDK/Java agent/Collector and exports to a compatible backend. Ideal for polyglot architectures, open standards, or custom business spans. ARMS can also ingest OpenTelemetry traces; choose based on needed capabilities and data models. Avoid attaching two auto-instrumentation agents on the same JVM without verifying compatibility, as that can create duplicate spans/metrics and extra overhead.

## 4. Preparing for Real Deployment

Suppose our sample application is:

- Java 17, Spring Boot 3, packaged as `order-service.jar`.
- Running on ECS Linux or inside an ACK pod, calling `inventory-service` over REST and RDS MySQL via JDBC.
- Proper permissions to view/configure ARMS, permissions to install agents where the app runs, and network connectivity from runtime to the **region**-specific ingestion endpoint.
- Test traffic to exercise endpoints and a staging environment before production rollout.

**Compatibility check:** ARMS agents and supported JDKs evolve by version; consult the current framework/JDK compatibility matrix rather than assuming all Spring Boot, Servlet container, or JDBC driver versions are instrumented identically. Alibaba Cloud docs list Java 8/11/17/21 and newer versions depending on agent version; Java 7 is end-of-support on newer agent lines. For this example, pick Java 17 and a matching agent.

**Memory threshold:** ARMS installation guides require a minimum JVM heap of roughly 256 MB (the ACK/ACS page specifies `-Xmx` greater than 256 MB). Inside containers, reserve extra memory beyond `-Xmx` for metaspace, thread stacks, and agent overhead; `-Xmx` is not total pod RAM usage.

**Secret management:** ARMS `LicenseKey` authenticates agent data reporting. Obtain it only through official account/region channels; never place real keys in Markdown, Dockerfiles, source code, screenshots, or logs. On ECS, inject via controlled secret/config management; on ACK, prefer cluster-standard authorization and injection mechanisms.

## 5. Method 1 – Manual Java Agent Installation on ECS/VMs

This fits Spring Boot apps launched via `java -jar` on ECS, VMs, or environments without auto-injection.

### 5.1. Download the Region-Specific Agent and Verify Paths

In **ARMS Console → Integration Center → Java Application Monitor → Manual Installation**, pick your region's instructions/download URL and download `AliyunJavaAgent.zip`. Never reuse an arbitrary OSS URL from a different region, as endpoints and licenses may mismatch.

After downloading the ZIP package from the console:

```bash
# Example on ECS Linux; agent package downloaded from ARMS Console
sudo mkdir -p /opt/arms
sudo unzip AliyunJavaAgent.zip -d /opt/arms
test -f /opt/arms/AliyunJavaAgent/aliyun-java-agent.jar
```

The path above applies to current packages containing `AliyunJavaAgent/aliyun-java-agent.jar`. Older agent versions may use different folder/JAR names; always inspect the extracted contents before launching.

### 5.2. Starting Spring Boot with the Agent

```bash
# Load LicenseKey from a secret store; never commit real values.
# ARMS_LICENSE_KEY should be provisioned by the deployment mechanism.
test -n "$ARMS_LICENSE_KEY" || { echo "Missing ARMS_LICENSE_KEY"; exit 1; }

java \
  -javaagent:/opt/arms/AliyunJavaAgent/aliyun-java-agent.jar \
  -Darms.licenseKey="$ARMS_LICENSE_KEY" \
  -Darms.appName=order-service \
  -jar /opt/apps/order-service.jar
```

Explanation:

- `-javaagent:...`: loads instrumentation bytecode into the JVM before starting the app; must come **before** `-jar`.
- `-Darms.licenseKey`: authenticates the agent; must match your account/region per console instructions.
- `-Darms.appName`: application name displayed in ARMS; instances of the same service typically share this name.
- `-jar`: the Spring Boot application to monitor.

Using an environment variable avoids hardcoding credentials in the command line, yet **values passed via JVM system properties can still appear in process listings or diagnostic dumps**. Restrict host/log access and use proper secret mechanisms in production. If the agent version supports a config file, restrict file permissions to the service user; do not confuse config files with secret encryption.

If the agent was attached but no data appears, verify the running process actually includes `-javaagent`:

```bash
ps -ef | grep '[j]ava'
```

Note that this check can display JVM arguments; never share verbatim output containing `LicenseKey`. Next inspect agent startup logs, network connectivity, and data status in the ARMS Console.

### 5.3. Verifying Operation

1. Restart the application after configuring the agent.
2. Send real requests or test traffic to application endpoints.
3. Open **Application Monitoring → Application List** and select `order-service`.
4. Verify the application overview shows request counts and response times, open a trace, and confirm at least the HTTP server span appears.
5. If connected to a DB or downstream service with supported frameworks, inspect JDBC/HTTP client spans, dependencies, and instance JVM metrics.

Official docs note that data typically starts reporting after about one minute; actual timing depends on network connectivity and active traffic. Apps display **No Data** when no traffic occurs or data fails to reach the backend.

## 6. Method 2 – Automatic Agent Injection for Java on ACK/ACS

On **Container Service for Kubernetes (ACK)** or **Container Compute Service (ACS)**, Alibaba Cloud recommends installing **`ack-onepilot`** to automatically instrument Pods carrying matching labels. This replaces the legacy `arms-pilot`; deploy and authorize it per cluster type rather than merely adding labels.

Workflow:

1. In the ACK Console, open cluster → **Add-ons** and install `ack-onepilot`.
2. Configure ARMS permissions for the cluster as documented; on ACK managed clusters, check secret `addon.arms.token` in namespace `kube-system`. Never fabricate fake tokens.
3. Add labels under the Deployment's **`spec.template.metadata.labels`** so new Pods receive injection.
4. Apply the manifest, wait for rollout, and send requests to verify telemetry.

Example Deployment snippet (adjust image/namespace per environment):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop-observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
        armsPilotAutoEnable: "on"
        armsPilotCreateAppName: "order-service"
        aliyun.com/app-language: java
    spec:
      containers:
        - name: order-service
          image: registry.example.com/shop/order-service:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
```

**Common mistake:** `armsPilotAutoEnable`, `armsPilotCreateAppName`, and `aliyun.com/app-language` belong in **pod template labels**, not Deployment-level `metadata.labels`. Labels in the wrong block leave the app running normally without APM data.

Verify the rollout:

```bash
kubectl -n shop-observability rollout status deployment/order-service
kubectl -n shop-observability get pods -l app=order-service
kubectl -n shop-observability get deployment order-service -o yaml
```

This example assumes the namespace exists, image pull permissions are configured, `ack-onepilot` is active in the cluster, and the image runs a compatible Java app. `registry.example.com` is an illustrative placeholder, **not a runnable image**. After rollout, inspect Pod descriptions/agent logs if injection fails, and check ARMS Application List to confirm data arrives.

Avoid combining a manual `-javaagent` flag inside the image with `ack-onepilot` auto-injection unintentionally, as double instrumentation can occur.

## 7. Testing with a Small Spring Boot App

The goal is to generate fast, slow, and failing traffic to learn how charts respond. The sample uses Spring Boot Web 3.x on Java 17; project setup and build are assumed ready.

```java
package com.example.orders;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/demo")
public class DemoController {

    @GetMapping("/fast")
    public String fast() {
        return "ok";
    }

    @GetMapping("/slow")
    public String slow() throws InterruptedException {
        Thread.sleep(800); // Simulates latency for learning environments only
        return "slow-ok";
    }

    @GetMapping("/error")
    public String error() {
        throw new ResponseStatusException(
            HttpStatus.INTERNAL_SERVER_ERROR, "simulated failure");
    }
}
```

Exercise each group of endpoints in a non-production environment:

```bash
for i in 1 2 3 4 5; do curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://localhost:8080/demo/fast; done
curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://localhost:8080/demo/slow
curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://localhost:8080/demo/error
```

In ARMS, expect `/demo/fast` to be faster than `/demo/slow` and `/demo/error` to register failures. Exact values depend on environment, warm-up, agent, and backend aggregation. `Thread.sleep` serves only for measurement demos, never for handling asynchronous work in production.

**Practical extension:** have `order-service` call `inventory-service` over a REST client and query RDS MySQL via JDBC. When both services are instrumented and context propagates properly, traces reveal whether REST calls or SQL queries dominate latency.

## 8. Reading Dashboards and Analyzing Distributed Traces

### 8.1. Starting from Overview Charts

Open **Application Monitoring → Application List → order-service** and inspect:

- **Response Time:** is latency rising across all APIs or only one endpoint?
- **Requests/Throughput:** do errors occur during load spikes or even at low traffic?
- **Errors/Exceptions:** is there a matching spike in 5xx responses or exceptions?
- **Instances:** does the issue affect every instance or only one specific pod/ECS host?
- **Dependencies/SQL:** is a downstream service or DB showing elevated latency?
- **JVM metrics:** are GC pauses, heap, threads, or CPU behaving abnormally?

Example: p95 jumps from 200 ms to 1.4 s while RPS stays flat and heap is steady. This points toward a slow dependency or query rather than immediate CPU exhaustion; open traces to test the hypothesis.

### 8.2. Reading Span Trees and Waterfalls

Illustrative hypothetical trace of `POST /orders`:

```text
Trace ID: abc123...  |  Total duration: 1,280 ms
api-gateway      POST /orders                    1,280 ms
└─ order-service POST /orders                    1,210 ms
   ├─ inventory-service POST /reserve               95 ms
   ├─ JDBC SELECT inventory                         40 ms
   └─ JDBC INSERT orders                           910 ms
```

In this example, **`JDBC INSERT ~910 ms`** is the prime suspect. Spans can nest or run in parallel, so **never sum all span durations to get total latency**. Inspect start/end timestamps, parent/child structure, pool wait times, and DB health; 910 ms on a JDBC span does not prove the SQL query ran for 910 ms on the DB server itself, because round-trip network and driver/instrumentation overhead are included.

Typical investigation workflow:

1. Select the time window matching the incident and filter endpoint `POST /orders`.
2. Locate slow/failing traces in **Trace Explorer**.
3. Open the waterfall and identify the span dominating the critical path.
4. Correlate dependencies, DB monitoring, connection pool wait times, logs matching the trace ID, and resource changes.
5. Form a testable hypothesis, e.g., "INSERT is slow due to lock waits."
6. Confirm via DB metrics/`EXPLAIN`/lock logs before tuning queries, indexes, or pools.
7. Compare latency and error rate before and after deploying the fix under comparable load.

When downstream spans are missing, check whether that service has an agent installed, whether the propagation protocol is instrumented, or whether sampling dropped spans. Never assume an uninstrumented component does not exist.

### 8.3. JVM and Profiling for Java Incidents

Common patterns:

| Symptom | Hypothesis to test | Additional verification |
| --- | --- | --- |
| Heap climbs steadily, frequent GC | Allocation pressure or retained references | Heap/GC time series, allocation profiles, safe heap dumps |
| RPS drops, waiting threads climb | Thread pool saturation or blocking I/O | Thread views/dumps, pool queues, dependency latency |
| CPU spikes while network/DB stay normal | Compute-heavy code or hot loops | Continuous profiling/flamegraphs if supported |
| Slow SQL span, RDS shows lock waits | Locks or missing indexes | RDS metrics, slow query logs, `EXPLAIN` on real data |
| Errors on a single instance only | Uneven configuration or resources | Compare instances/pods, release versions, GC, network |

Features like continuous profiling, thread profiling, or Arthas diagnostics depend on edition, agent, JDK, and permissions; verify availability in the console rather than assuming they are enabled everywhere.

## 9. Designing Alerts from APM

Useful alerts focus on **user-impacting symptoms**, carrying sufficient context and remediation steps. For `order-service`, start with sample rules like:

| Indicator | Illustrative learning threshold | First action |
| --- | --- | --- |
| Error rate of `POST /orders` | `> 2%` continuously for 5 minutes, evaluated only with sufficient traffic | Compare HTTP 5xx, exceptions, and upstream dependencies |
| p95 latency of `POST /orders` | `> 1,000 ms` for 5 minutes | Open slow traces in the same time window |
| Abnormal JVM heap/GC pauses | Relative to the app's own baseline | Identify affected instances; inspect GC and profiling |
| Reporting instance count drops | Fewer than expected deployed instances | Check health/rollouts/agents/network before declaring the app down |

These thresholds are **learning examples**, not Alibaba Cloud defaults or universal SLOs. In production, set targets based on business criticality, error sensitivity, hourly traffic patterns, sampling policies, and alert costs.

Conceptual SLO example:

```text
SLI = successful order creation requests under 1 second
      / total eligible order creation requests

Pilot SLO = SLI >= 99% over 30 days
```

This SLO defines success and latency in business terms; clearly decide whether client-cancelled or invalid requests are excluded. Standardize stable dimensions such as `service`, `route`, `environment`, and `region`. Avoid placing user IDs, order IDs, or trace IDs in metric labels due to extreme cardinality.

### 9.1. Alert Response Runbook

1. **Determine scope:** environment, version, region, affected instances, and APIs.
2. **Quantify impact:** request volume, p95/p99, and error rate over the same period.
3. **Go from symptoms to traces:** open slow traces and inspect dependencies and JVM.
4. **Correlate evidence:** search logs by trace ID (if correlation is enabled) and check RDS/ACK/ECS metrics.
5. **Mitigate impact:** consider rolling back a bad release, shedding load, or handling failing dependencies per runbook.
6. **Verify outcome:** compare SLIs after the change, document root cause, and record preventive actions.

## 10. Safe Operations, Overhead, and Cost Control

**Permissions and secrets.** Grant only required RAM permissions to read/configure ARMS for users and workloads; separate permissions for test vs. production. Store `LicenseKey`/tokens in secret managers, rotate them, and never commit them to Git. Be mindful of JVM system properties showing up in process inspection tools or diagnostic exports.

**Sensitive data.** Trace attributes, HTTP headers, URL query strings, SQL bind parameters, and exception logs can contain phone numbers, emails, access tokens, or order contents. Define masking/dropping policies before collecting and transmitting data; retain only diagnostic necessities with appropriate retention and read permissions. For `/orders/{id}`, normalize routes to `/orders/{id}` in metric dimensions rather than creating a series per ID.

**Performance.** Instrumentation introduces CPU, memory, I/O, and network overhead. Benchmark baselines with and without the agent in staging under representative load; inspect p95/p99, GC, RSS memory, startup time, and telemetry volume. Never blindly enforce 100% sampling on high-traffic systems; align sampling, retention, and instrumentation depth with diagnostic requirements.

**Cost.** ARMS may bill based on ingested observability data volume; different components use distinct pricing models and free quotas can change. Consult current regional/edition pricing, set budgets, and monitor ingest volume. Sampling changes stored traces while aggregate metrics may flow separately; never multiply sampled trace counts directly to compute total RPS.

**Region and network.** Ensure agent and backend match the configured region, verifying outbound paths from ECS/VPC/pods, proxies/firewalls, and DNS. Environments outside Alibaba Cloud may need public endpoints and secured transport; never assume a VPC endpoint from one region works everywhere.

## 11. Common Issues and Isolation Steps

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| App missing from ARMS | JVM did not load agent, wrong `LicenseKey`/region, zero traffic, blocked egress | Check startup flags, agent logs, endpoints, Application List |
| App exists but shows **No Data** | No incoming requests or interrupted telemetry | Send test requests; compare timestamps, connectivity, agent logs |
| ACK labels added but no auto-injection | Labels on wrong block, `ack-onepilot` uninstalled, or missing permissions | Verify `spec.template.metadata.labels`, add-on, permissions, rollout/pods |
| Only HTTP root span visible | Unsupported framework/client, uninstrumented downstream, lost trace context | Check compatibility matrix, HTTP/RPC headers, and both sides |
| Duplicate spans | Two agents or SDKs instrumenting the same step | Audit `-javaagent`, `JAVA_TOOL_OPTIONS`, auto-injection, OTel auto-instrumentation |
| JVM CPU/RAM jumps after integration | Agent overhead, heavy sampling, excessive instrumentation | Compare baseline, inspect agent version, tune policies per docs |
| Data appears under wrong app name | Inconsistent `arms.appName` or ACK labels | Standardize naming by service and environment; avoid ad-hoc renames |

Agent logs can be inspected inside the extracted directory (manual install) or at the log path documented by your installation method. Paths vary by version and install mode; consult "FAQs about ARMS agent installation" and startup logs rather than assuming a fixed path.

## 12. Hands-On Lab with Completion Criteria

**Task:** monitor a Spring Boot `order-service` on ECS **or** ACK, reproduce slow requests and HTTP 500s, and explain root causes in ARMS.

**Inputs:** Java 17, an application with the three demo endpoints from Section 7, an Alibaba Cloud account with ARMS, and at least one test deployment environment. Never use production credentials for labs.

**Steps:**

1. Choose ECS for manual agent install or ACK for `ack-onepilot`; document your rationale and region.
2. Verify JDK/agent compatibility, configure permissions and networking, deploy the app, and generate traffic.
3. Capture overview figures: RPS, error rate, p95 latency, and instance count over a time window.
4. Exercise `/demo/fast`, `/demo/slow`, and `/demo/error` in turn; observe changes in charts and Trace Explorer.
5. For `/demo/slow`, identify the HTTP span and measured duration; for `/demo/error`, verify recorded error status/exception.
6. Add an HTTP downstream call or JDBC query if your environment permits and identify the slowest span.
7. Propose an alert, justify the threshold, and explain how to test for false positives.
8. Write a brief report on telemetry costs and sensitive-data protections.

**Acceptance criteria:** ARMS displays the app and at least one trace; the learner distinguishes slow requests from failing requests, explains why a slow span is an investigative clue rather than proof of root cause on its own, and identifies at least two operational risks (such as `LicenseKey` exposure and ingest volume growth).

**Self-check questions:**

1. Why can `POST /orders` p95 spike while ECS CPU looks normal?
2. In ACK, what is the difference between a Deployment's `metadata.labels` and `spec.template.metadata.labels`?
3. If `order-service` has the agent while `inventory-service` is uninstrumented, what information will traces lack?
4. Why should you not use sampled trace counts as total requests to calculate error rates?
5. When a trace shows a slow JDBC span, which additional data should you inspect before tuning SQL?
6. When should you pick ARMS Application Monitoring vs. Managed Service for OpenTelemetry, and when should you combine them?

## 13. Official References

Product docs and console screens can change over time, by region, and by agent version. Use these links to check parameters during actual deployment:

1. [Application Real-Time Monitoring Service – Overview](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms).
2. [Application Monitoring – APM Overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/overview-9).
3. [Manually install the ARMS agent for Java applications](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/manually-install-arms-agent-for-java-applications).
4. [Install the ARMS agent for Java applications in ACK and ACS via ack-onepilot](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/install-arms-agent-for-java-applications-deployed-in-ack-and-acs).
5. [Java components and frameworks supported by ARMS](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/developer-reference/java-components-and-frameworks-supported-by-arms).
6. [Use OpenTelemetry to import trace data from Java applications](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/use-opentelemetry-to-import-trace-data-from-java-applications).
7. [Differences between Application Monitoring and Managed Service for OpenTelemetry](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/differences-between-arms-and-opentelemetry).
8. [FAQs about ARMS agent installation](https://www.alibabacloud.com/help/en/arms/application-monitoring/support/faqs-about-agent-integration).

**Takeaway for real projects:** choose an agent matching your JDK/frameworks and deployment platform; verify telemetry with sample traffic; investigate incidents following metrics → traces → dependencies/logs/JVM; and evaluate overhead, sensitive data, and costs before enabling monitoring broadly.
