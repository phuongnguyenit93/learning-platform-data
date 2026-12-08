# Dependency Observability and Mitigating Cascading Failures in Spring Cloud Alibaba Microservices

A customer opens the checkout page of a Spring Boot application on Alibaba Cloud. The request flows through API Gateway or ALB to **order-service**, which then calls **inventory-service**, **pricing-service**, **payment-service**, and RDS. When a payment-service instance responds slowly, waiting requests inside order-service exhaust thread and connection pools; the gateway begins timing out; continuous client retries dump extra load onto RDS, payment-service, and otherwise healthy services. A fault starting inside a single dependency escalates into a **cascading failure**.

To respond effectively, teams must answer two questions simultaneously: **Which dependency is genuinely causing errors or elevated latency?** And **where should protections sit so healthy business paths remain available?** Spring Cloud Alibaba provides Nacos and Sentinel; Alibaba Cloud adds **ARMS Application Monitoring / Managed Service for OpenTelemetry**, **Microservices Engine (MSE) Microservices Governance**, CloudMonitor, Simple Log Service (SLS), and observability across RDS/ACK/ALB. These tools complement rather than replace one another.

This lesson belongs to **Microservices with Spring Cloud Alibaba** in the **CLOUD_PROVIDERS_ALIBABA** module: building and operating Alibaba Cloud workloads across RAM/VPC/ECS/ACK, RDS, containers, serverless, and events with security, availability, observability, and cost control. Examples use **orders-api on ACK or ECS, Nacos service registration/discovery, OpenFeign HTTP calls, RDS transactions, and RocketMQ async post-processing**.

> **Reference scope 2026-11-29.** Compatibility matrices, SDK configs, product names, and billing vary by release, JDK, Region, edition, and account. Configurations and commands below are **lab templates** with placeholders, not production manifests or policies to copy verbatim. Run network faults, throttling, and fault injection strictly in authorized environments—never run destructive experiments against production.

## 1. Learning Objectives

After this lesson, learners can:

1. Map a **runtime dependency graph** along the request path through OpenFeign, RDS, caches, MQ, and external APIs.
2. Use **ARMS topology, trace explorer, spans, p95/p99, error rates, SLS logs, and CloudMonitor metrics** to pinpoint critical paths, bottlenecks, and root causes.
3. Contrast **static dependency inventories** against traffic-observed edges, spotting gaps from sampling, async context drops, service naming, or missing agents.
4. Analyze **thread/connection exhaustion, retry amplification, fan-out, queue saturation, and partial outages**.
5. Configure **end-to-end deadlines, per-hop timeouts, bounded retries, circuit breakers, rate limits, bulkheads/isolation, and fallbacks** aligned to business rules.
6. Apply **Sentinel 1.8.x** and/or **MSE Microservices Governance** within appropriate scope; understand Flow, Degrade, ParamFlow, and isolation rules plus Nacos rule persistence.
7. Build **Spring Cloud Alibaba 2025.x** services with a consistent BOM without mixing Spring Boot 3/4 or legacy Nacos Config bootstrap artifacts.
8. Define **observability contracts** across HTTP, RDS transactions, RocketMQ producers/consumers, Nacos registries, and ACK/ECS deployments.
9. Implement **honest fallbacks**, idempotency, transactional outboxes, and Saga compensations to halt cascades without masking monetary, stock, or data errors.
10. Conduct fault-injection labs measuring **SLOs, error budgets, p99, retry rates, breaker transitions, and queue lag**, and author runbooks and rollbacks.

## 2. Microservices Fail as a Dependency Graph

### 2.1 Typical Request Path

~~~mermaid
flowchart TD
  USER["Web / Mobile Client"] --> GW["ALB / API Gateway"]
  GW --> ORDER["orders-api / Spring Boot"]
  ORDER --> NACOS["Nacos service discovery"]
  ORDER --> INV["inventory-service"]
  ORDER --> PRICE["pricing-service"]
  ORDER --> PAY["payment-service"]
  ORDER --> REDIS["Tair / Redis cache"]
  ORDER --> RDS["RDS canonical order database"]
  INV --> STOCKDB["RDS stock database"]
  PAY --> PSP["External payment provider"]
  ORDER --> MQ["RocketMQ order events"]
  MQ --> NOTI["notification-service"]
  MQ --> ANALYTICS["Analytics / OSS"]
  ORDER -. "ARMS agent spans" .-> ARMS["ARMS / OTel topology"]
  PAY -. "ARMS agent spans" .-> ARMS
~~~

Nacos **resolves where service instances live**—it neither keeps inventory-service healthy nor manufactures fallbacks when RDS runs out of connections. Likewise, **ARMS observes faults** without blocking traffic, while **Sentinel/MSE shapes traffic** without guaranteeing an order charged exactly once.

### 2.2 Types of Dependency Edges

| Edge type | Example | Failure mode | How to observe |
| --- | --- | --- | --- |
| **Sync HTTP/RPC** | order → inventory OpenFeign | Timeouts, HTTP 5xx, pool exhaustion | Client/server spans, endpoint p99/error |
| **Database** | order → RDS MySQL | Lock waits, deadlocks, too many connections | JDBC spans, RDS metrics, slow SQL |
| **Cache** | order → Tair | Latency spikes, miss storms, stale reads | Redis/Tair client metrics, hit rate |
| **Registry/config** | order → Nacos | Stale discovery, config refresh failures | Nacos health/status, registry events |
| **Message broker** | order → RocketMQ → notification | Consumer lag, backlogs, duplicates, DLQ | Producer receipts, lag, trace links |
| **External API** | payment → PSP | Network/TLS faults, 429s, ambiguous charges | HTTP spans, provider idempotency lookups |
| **Infrastructure** | ACK node, vSwitch, NAT | Pod restarts, packet drops, DNS failures | ACK events, VPC/NAT stats, host/JVM metrics |
| **Control plane** | MSE/Nacos config/rule pushes | Stale policies, transient control-plane loss | Config versions, agent status, reconciliation |

**Hard vs. soft dependency status is a business property**, not line thickness on a topology chart: inventory reservation and payment capture are typically hard checkout dependencies, whereas marketing emails or analytics are soft dependencies.

### 2.3 Critical Path Model

Suppose a checkout request calls inventory, pricing, and payment sequentially:

~~~text
Gateway          15 ms
inventory         65 ms
pricing           40 ms
payment          280 ms
RDS commit        45 ms
framework/serialization 25 ms
--------------------------------
Approximate latency: 470 ms
~~~

If inventory and pricing execute **safely in parallel**, that segment takes roughly **max(65, 40)** ms instead of 105 ms, though concurrent fan-out consumes more downstream connections. Never sum per-service p99 values claiming that equals end-to-end p99—**distributions and correlations** govern tail latency. Use distributed traces to identify the true critical path.

### 2.4 Static Graphs vs. Runtime Graphs

- **Static:** inspects modules, manifests, Feign interfaces, Nacos configs, client SDKs, K8s Services, and mesh routes to list potential dependencies.
- **Runtime:** ARMS/OTel observes edges actually invoked with trace context during the measurement window.
- **Business dependencies:** separates transaction-blocking edges from fallback-eligible edges.
- **Deployment dependencies:** an API might not hit Nacos on every HTTP request, yet failed discovery during rollouts still stalls startup.

**An edge missing from topology does not prove it doesn't exist.** Branches may have seen zero traffic, head sampling dropped them, custom HTTP clients lacked instrumentation, MQ dropped context, or agents shared a `service.name`.

## 3. How One Failing Dependency Propagates Cascades

### 3.1 The Cascade Feedback Loop

~~~mermaid
flowchart LR
  A["Payment latency climbs 100 ms → 3 s"] --> B["Orders API threads block"]
  B --> C["Thread pool + connection pool exhaust"]
  C --> D["Gateway timeouts + HTTP 5xx"]
  D --> E["Clients / services retry"]
  E --> F["Load onto payment/RDS climbs"]
  F --> A
  C --> G["Healthy endpoints degrade too"]
~~~

The **latency → concurrency → retries → load** feedback loop turns one degraded dependency into system-wide outage. Auto scaling afterward can **push even more traffic** downstream while failing to help if new replicas share the same connection-starved RDS.

### 3.2 Understanding Concurrency via Little's Law

For steady-state arrival rate **λ** and mean residence time **W**, average concurrent requests approximate **L = λ × W**.

~~~text
Normal:
  200 requests/second × 0.08 second = ~16 in-flight

When payment becomes slow:
  200 requests/second × 2.5 seconds = ~500 in-flight

If order-service max processing slots = 150:
  Requests pile up, queue grows, timeouts and 5xx follow.
~~~

This is an **illustrative model**, not a capacity benchmark. During outages, systems leave steady state as λ and W swing rapidly; monitor **active threads, pending requests, in-flight connections, queues, and p99**.

### 3.3 Retry Amplification

~~~text
Client: 1 request, up to 3 attempts
Gateway: 1 request, up to 2 attempts
Order → Payment: 1 request, up to 3 attempts

Worst-case attempts reaching payment:
  3 × 2 × 3 = 18 attempts per one business operation.
~~~

Independent retries at every tier multiply downstream calls exponentially. Establish **one end-to-end retry budget** with clear layer ownership. Retrying non-idempotent actions like **payment capture** also risks duplicating side effects.

### 3.4 Partial Outages Are Harder Than Total Outages

One degraded payment-service instance in AZ-A stalling for 15 seconds alongside healthy siblings creates **p99 spikes** while leaving aggregate error ratios too low to trip a global breaker. Monitor **per endpoint, instance, zone, version, and deployment**, never cluster averages alone. Likewise, a stale RDS read replica can return HTTP 200 across the board while breaking **business correctness**.

## 4. Tech Stack and Spring Cloud Alibaba Versions

Per official **Spring Cloud Alibaba Release Notes 2025.x**:

| SCA train | Spring Cloud | Spring Boot | Nacos client | Sentinel | Recommendation |
| --- | --- | --- | --- | --- | --- |
| **2025.0.0.0** | 2025.0.0 | 3.5.0 | 3.0.3 | 1.8.9 | Lab selects Java/Spring Boot 3.5 where deps match |
| **2025.1.0.0** | 2025.1.0 | 4.0.0 | 3.1.1 | 1.8.9 | Lab selects Java/Spring Boot 4 after verifying starters/plugins |

Patch versions evolve after publication; **always cross-check the latest active BOM** at [Spring Cloud Alibaba Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/). This guide bases examples on the **2025.0.x train** without claiming Boot 2.x/2022.x snippets compile cleanly on Boot 3.5.

### 4.1 Component Layers

| Component | Role | Common pitfall if misunderstood |
| --- | --- | --- |
| Spring Boot / Actuator | HTTP endpoints, metrics, health | Exposing all Actuator routes publicly |
| Spring Cloud OpenFeign | Declarative HTTP client | Leaving default timeouts / connection pools unconfigured |
| Nacos Discovery | Service registry & instance lookup | Linking liveness to Nacos, triggering Pod restart storms |
| Nacos Config | Central config store | Expecting `bootstrap.yml` config loading in SCA 2025.1.x |
| Sentinel | Resource flow control & breakers | Relying on ephemeral Dashboard rules without persistence |
| MSE Microservices Governance | Managed traffic governance, isolation, breakers | Stacking MSE agent + OSS Sentinel unverified |
| ARMS Application Monitoring | Traces, topology, JVM/SQL diagnostics | Treating runtime topology as a complete static inventory |
| Managed Service for OpenTelemetry | OTel instrumentation/collectors & trace analysis | Losing traces when MQ drops context propagation |
| CloudMonitor / ARMS Prometheus | Infra & application metrics | Lacking p99 histogram buckets or per-dependency labels |
| SLS | Logs, correlation, search, retention | Printing sensitive PII, tokens, or raw SQL params |

### 4.2 Never Turn Everything On Blindly

**Separate two governance approaches:**

1. **OSS Spring Cloud Alibaba + Sentinel**: application bundles starters and owns rule/datasource management; fits labs and code-level control.
2. **Alibaba Cloud MSE Microservices Governance**: onboards apps/agents for centralized traffic policies via MSE; fits centralized ops with eligible editions/billing.

2026 MSE docs warn that apps bundling OSS Sentinel's **`SentinelFeignAutoConfiguration`** can conflict when onboarding MSE. **Never stack both blindly on the same app.** Assign one circuit-policy owner, test in staging, and review [MSE ACK onboarding](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster).

## 5. Alibaba Cloud Observability Map

### 5.1 From Infrastructure to Business Outcomes

| Layer | Alibaba Cloud tool | Questions answered |
| --- | --- | --- |
| Edge | ALB / API Gateway logs & metrics | Where at ingress are 5xx and latencies climbing? |
| App | ARMS Application Monitoring | Which service is slow/failing; where is the long call chain? |
| OTel | ARMS Managed Service for OpenTelemetry | How do traces cross languages, agents, and collectors? |
| Metrics | ARMS Prometheus / CloudMonitor / Grafana | How do RPS, errors, p99, JVM, and saturation shift? |
| Logs | SLS + structured `traceId` | Which exceptions tie to failing executions? |
| JVM | ARMS profiling, GC, thread dumps | Which threads wait on DB/HTTP/locks; is heap hitting full GC? |
| Database | RDS metrics, slow SQL | Are SQL locks, pools, or IOPS throttling throughput? |
| Container | ACK events, kube-state metrics | Are Pod OOMs, rollouts, readiness drops, or node pressure occurring? |
| Discovery / Governance | MSE / Nacos / Sentinel | How are routes, registries, breakers, and flow rules behaving? |
| Business | Custom business metrics / RDS checks | Are orders dropped, double-charged, or oversold? |

ARMS Application Monitoring 2026 includes **Application Topology, Dependencies, Trace Explorer, Exception Analysis, SQL Analysis, and Java profiling**. While it auto-instruments standard HTTP, Spring Cloud, Dubbo, and JDBC paths, teams must still audit coverage and add custom spans around business steps. See [ARMS overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/overview-9) and [Application Monitoring features](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/).

### 5.2 Observability Is More Than APM

**Metrics** tell you when trouble started, **traces** locate which hop failed or stalled, **logs** capture execution details, and **business reconciliation** verifies actual data correctness. A green trace does not mean an order cleared if a downstream API returned HTTP 200 carrying `PAYMENT_PENDING`.

### 5.3 Reading Topology Data

~~~text
UI Request POST /orders      p99=2.8s, error 14%
  └─ orders-api               p99=2.7s
       ├─ inventory-service   p99=70ms, error 0.2%
       ├─ pricing-service     p99=35ms, error 0.1%
       └─ payment-service     p99=2.5s, error 28%
            └─ partner PSP    p99=2.4s, error 33%
~~~

These are **hypothetical numbers**. The prime suspect sits at the PSP; scaling `inventory-service` simply because global 5xx rose wastes resources. Inspect **payment HTTP client p99, pool waits, status codes, and retries**, then address the PSP or its network path.

## 6. Building Dependency Topologies with ARMS

### 6.1 Onboarding Java Apps on ACK via `ack-onepilot`

September 2026 ARMS docs recommend **`ack-onepilot`** over the legacy `arms-pilot` component:

1. Enable ARMS Application Monitoring per billing policies.
2. In ACK Console Add-ons, install **`ack-onepilot`** and grant required ARMS permissions.
3. On managed ACK, verify **ARMS Addon Token** integration where offered instead of creating long-lived AccessKeys when role/token mechanisms exist.
4. Add **three labels under `spec.template.metadata.labels`** (not Deployment-level `metadata.labels` alone).
5. Roll out services sequentially, confirming healthy Pods and loaded agents.
6. Send synthetic traffic through Gateway → order → inventory → payment and inspect **ARMS → Application Monitoring → Application Topology**.
7. Verify every service registers a **consistent display name** with full dependency span coverage.

~~~yaml
# ACK lab Deployment Pod template snippet ONLY.
# Preserve existing app/selector labels in your live manifests.
spec:
  template:
    metadata:
      labels:
        app: orders-api
        armsPilotAutoEnable: "on"
        armsPilotCreateAppName: "orders-api-staging"
        aliyun.com/app-language: java
~~~

**These labels must appear on each monitored Java Deployment**, rather than applying namespace-wide automatically. Agents require compatible JDKs, sufficient heap headroom, and network egress to ARMS. If data stays missing, check **`ack-onepilot` logs, JVM flags, ARMS enrollment, Region, permissions, and private egress** instead of opening broad Internet access. [ARMS ack-onepilot 2026](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/install-arms-agent-for-java-applications-deployed-in-ack-and-acs).

### 6.2 Onboarding ECS and Non-ACK Workloads

For standalone JARs on ECS, use ARMS Integration Center or attach the **Java agent**:

~~~text
java -javaagent:<APPROVED_ARMS_AGENT_JAR_PATH> \
     -jar orders-api.jar
~~~

**Additional flags identifying app name, Region, and license key/token** must come from the ARMS Console matching your agent release rather than invented settings. Watch startup script compatibility and JDK versions, safeguard tokens, and check [Manual ARMS Java agent installation](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/manually-install-arms-agent-for-java-applications).

### 6.3 Inspecting Topology Across Incident Windows

Do not glance at topology only when healthy. During incidents, filter by **exact time range, Region, application, deployment version, namespace, and error/latency**:

- **Provided Services:** HTTP/RPC endpoints exposed by the app.
- **Dependencies:** downstream HTTP, Redis/RDS, MQ, and external APIs captured by agents.
- **Traces / Trace Explorer:** individual call paths, critical spans, error flags, and `service.name`.
- **Instance details:** JVM CPU/memory, threads, GC, profiling, and SQL breakdowns.
- **Application state:** Normal/Slow/Failed/No Data are telemetry states—not business SLOs.

**Dynamic topologies come from sampled telemetry.** When missing traffic, low sampling, or uninstrumented clients hide edges, cross-check against static dependency inventories.

## 7. Distributed Tracing: Following One Request Across Services

### 7.1 A Single Trace Contains Multiple Spans

~~~mermaid
flowchart TD
  TRACE["traceId: abc123 (illustrative)"] --> EDGE["server span: POST /orders"]
  EDGE --> VALID["internal span: validateOrder"]
  EDGE --> INV["client span: GET inventory-service"]
  INV --> INVSERVER["server span: GET /inventory/check"]
  EDGE --> PAY["client span: POST payment-service"]
  PAY --> PSP["external HTTP span: PSP charge"]
  EDGE --> JDBC["DB span: INSERT orders"]
~~~

**Trace ID** correlates all spans across one request; **Span ID** marks an individual operation linked via parent-child edges or span links. Prefer standard **W3C `traceparent`/`tracestate`** headers where supported rather than generating unpropagated custom trace IDs per hop.

### 7.2 Healthy Metrics Can Hide Broken Trace Context

| Scenario | Trace symptom | What to check |
| --- | --- | --- |
| Instrumented HTTP client calling uninstrumented server | Client span exists with no downstream server span | Server agent/SDK, networking, sampling |
| `CompletableFuture` spawns without context wrap | Child spans start detached root traces | Propagate OTel context into Executor |
| RocketMQ send without consumer `traceparent` extraction | Producer and consumer traces split apart | Message property mapping and span links |
| Gateway strips trace headers | Traces begin mid-stack at `orders-api` | Gateway propagation/header rules |
| Aggressive head sampling | Rare tail errors absent, sparse graph | Tail/error-based sampling where supported |
| Duplicate `service.name` tags | Distinct apps collapse into one topology node | Resource attributes and namespaces |
| Missing `db.system` / `db.operation` | Blank RDS spans | JDBC instrumentation version / semantic conventions |

Across **async MQ**, timing differs from synchronous RPC: producers publish at T0, consumers run at T1, and retries multiply attempts. Propagate **trace context inside message properties** where supported, attach **span links** cleanly, and carry `eventId`/`correlationId` rather than expecting unbounded single trace lifespans.

### 7.3 Custom Instrumentation for Business Steps

ARMS Java agents auto-instrument Spring MVC, Feign, and JDBC cleanly, yet cannot guess custom internal routines like **fraud checks** or **payment reconciliation**. Add OpenTelemetry Java SDK custom spans following ARMS docs:

~~~java
// Illustrative snippet assuming OTel API sits in the dependency tree.
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidationService {
    private static final Tracer tracer =
        GlobalOpenTelemetry.getTracer("orders-api");

    public void validate(String orderId) {
        Span span = tracer.spanBuilder("order.validate").startSpan();
        try (Scope ignored = span.makeCurrent()) {
            // Never attach raw card numbers or personal data to spans.
            span.setAttribute("order.validation.rule", "allowed-transitions");
            validateBusinessRules(orderId);
        } catch (RuntimeException ex) {
            span.recordException(ex);
            throw ex;
        } finally {
            span.end();
        }
    }

    private void validateBusinessRules(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}
~~~

This snippet requires matching **OTel API/SDK/agent compatibility**; **never spin up a duplicate exporter** when the ARMS agent already ships traces. Per September 2026 ARMS docs, bind custom instrumentation cleanly into the agent's context ([ARMS OTel custom instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications)).

### 7.4 Trace Sampling, Cardinality, and PII

- **Head sampling:** decides at ingress—simple, though prone to dropping rare errors.
- **Tail / error-aware sampling:** retains anomalous/error traces where pipeline and edition support it, trading collector memory/latency and cost.
- **Attributes:** stick to bounded values (`service.name`, `deployment.environment`, `http.route`, `net.peer.name`, `exception.type`).
- **Never stick `orderId`, `userId`, or `sessionId` into metric labels**; store transaction IDs only in access-controlled trace/log fields.
- **Never attach tokens, passwords, card PANs, sensitive query params, or raw SQL literals** to traces.
- **Trace retention** does not satisfy long-term financial audits; store audit trails in business ledgers, ActionTrail, and SLS under formal retention rules.

## 8. Metrics: From RED/USE to Dependency SLOs

### 8.1 RED per Service and Dependency

| RED | Meaning | Example unit |
| --- | --- | --- |
| **Rate** | Requests per second by route/service | requests/s |
| **Errors** | Failed operations / total attempted | 5xx ratio or business failure rate |
| **Duration** | Latency distribution (p50/p95/p99) | milliseconds |

**Separate server-side and client-side RED metrics.** An `orders-api` HTTP 200 may hide `PAYMENT_PENDING`, making business failures diverge from HTTP 5xx. Also compare **physical attempts vs. unique logical operations** to expose retry amplification.

### 8.2 USE for Resources

| USE | Examples |
| --- | --- |
| **Utilization** | CPU, JVM heap, RDS connections used vs. max |
| **Saturation** | Thread queue depth, waiting requests, Hikari pending, MQ lag |
| **Errors** | OOMs, pool timeouts, JDBC deadlocks, dropped packets |

A service showing 25% CPU can still be **frozen** if every thread blocks on remote I/O. Alerting solely on CPU misses exhaustion—monitor **active threads, pending HTTP connections, and downstream latency**.

### 8.3 Sample SLO Definition

~~~yaml
# Internal design template, not a CloudMonitor API payload.
service: orders-api
slo:
  availability_30d: 99.9
  request_p99_ms: 1000
  business_success_rate: 99.95
signals:
  - http_server_error_rate
  - http_server_p99_latency
  - payment_dependency_p99_latency
  - payment_dependency_timeout_rate
  - feign_client_inflight_requests
  - hikari_pending_connections
  - outbox_oldest_pending_age_seconds
  - rocketmq_consumer_lag_seconds
  - unexpected_payment_compensations
~~~

This is a **hypothetical SLO**, not an Alibaba Cloud SLA. Define **good events, eligible total events, rolling windows, and planned-maintenance exclusions** cleanly. Never call an order needing 8 retries healthy—infrastructure load and tail latency still suffer.

### 8.4 Error Budgets

A 99.9% 30-day availability SLO allows **0.1%** of eligible time or requests to miss target per your SLI spec. **Do not convert request-based SLIs mechanically into downtime minutes**—in high-QPS traffic, failing request ratio matters far more than raw minutes. Pair **multi-window burn-rate alerts** catching both sudden outages and slow degradation.

### 8.5 Histograms and p99

**Histogram buckets must bracket your SLO**: for a 500 ms target, place buckets around 0.1, 0.25, 0.5, 1, and 2.5 s. Reporting only mean latency hides **1% of requests taking 10 seconds** behind 99% fast hits—use p99/p99.9 histograms alongside tail traces.

## 9. Log Correlation and Simple Log Service (SLS)

### 9.1 Minimum Structured JSON Log Fields

~~~json
{
  "timestamp": "2026-11-29T05:30:00Z",
  "service": "orders-api",
  "environment": "staging",
  "traceId": "trace-demo-001",
  "spanId": "span-demo-001",
  "requestId": "req-demo-001",
  "httpRoute": "POST /orders",
  "dependency": "payment-service",
  "retryAttempt": 2,
  "latencyMs": 870,
  "result": "TIMEOUT",
  "errorCode": "PAYMENT_TIMEOUT"
}
~~~

**IDs above are illustrative, not fixed-length W3C formats**; read `traceId`/`spanId` from MDC/OTel instrumentation at runtime. Keep service/environment/route naming uniform and ensure **NTP clock sync** so traces and logs align accurately.

### 9.2 Query by `traceId` Rather Than Generic Exception Text

1. Locate a failing request in ARMS **Trace Explorer**; copy `traceId` and the slow span name.
2. Query SLS logs for `orders-api` matching that `traceId` and timestamp window.
3. Pull `payment-service` logs sharing the same `traceId`—if missing, investigate propagation/sampling.
4. Overlay RDS/PSP metrics matching that timestamp or `operationId`.
5. Form an evidence-backed **causal hypothesis**: PSP latency rose first, retries multiplied second, thread pools saturated third.

Grepping the entire fleet for `"TimeoutException"` blurs gateway symptoms with the true downstream root cause.

### 9.3 Logging Without Amplifying Load

- Avoid dumping full debug payloads across production bursts—excess logging burns CPU, disk I/O, and SLS ingest bills.
- Configure async appenders with bounded queues and intentional drop/flush policies.
- Redact `Authorization` headers, cookies, payment tokens, secrets, and sensitive SQL parameters.
- Enforce per-log-type retention, access controls, minimal indexed fields, and access audits.
- Never blind yourself by turning off all telemetry during an outage; dial sampling and verbosity selectively.

## 10. Dependency Inventory and Risk Register

**A topology graph alone is not an operational action plan.** Annotate every edge with business criticality and failure rules:

| Dependency edge | Criticality | Timeout budget | Failure behavior | Owner |
| --- | --- | --- | --- | --- |
| orders → inventory | Hard | 150 ms | Reject order confirmation with clear error | Inventory team |
| orders → pricing | Hard unless price locked | 120 ms | Never guess prices or discounts | Pricing team |
| orders → payment | Hard | 350 ms | `PAYMENT_RECONCILING`, zero double charges | Payments team |
| orders → recommendation | Soft | 60 ms | Render page without recs, flag degraded | Personalization team |
| orders → notifications MQ | Soft for checkout | Async | Write outbox, retry asynchronously | Messaging team |
| orders → RDS | Hard | 180 ms | Fail fast and guard ledger | Data platform |

Values are **illustrative timeouts**, not production defaults. Invoke soft-dependency fallbacks **strictly when business semantics allow**: skipping recommendations is harmless, whereas **faking "payment succeeded"** when the PSP is unreachable causes financial loss.

### 10.1 Classifying Dependencies

- **Hard dependency:** failure must block completion or pause in pending verification (payment capture, unique order persistence).
- **Soft dependency:** safely skipped or delayed without breaking the core transaction (recommendations, marketing emails).
- **Conditional dependency:** critical only on specific branches (high-value order fraud checks).
- **Shared-fate dependency:** shared RDS cluster, Redis, Nacos, or NAT whose outage creates blast radius wider than any single edge.

**An endpoint's `/health` can stay green while a critical hard dependency is dead**; design readiness/availability probes to reflect real business capability without turning discovery-network blips into restart storms.

## 11. Disciplined Spring Cloud Alibaba Configuration

### 11.1 Maven BOM: Preventing Dependency Drift

Example targeting **Spring Boot 3.5.0 + Spring Cloud 2025.0.0 + SCA 2025.0.0.0** per published release notes (study baseline only; apply vetted security patches independently):

~~~xml
<!-- pom.xml excerpt, not a complete build file. -->
<properties>
  <java.version>17</java.version>
  <spring-cloud.version>2025.0.0</spring-cloud.version>
  <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>2025.0.0</version>
      <type>pom</type><scope>import</scope>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-alibaba-dependencies</artifactId>
      <version>2025.0.0.0</version>
      <type>pom</type><scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
  </dependency>
  <dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
  </dependency>
  <dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
~~~

**Real Maven builds also need Spring Boot parent/pluginManagement, repositories, security, and test dependencies.** Never bump Nacos client or Sentinel versions independently past the BOM without integration tests ([SCA release compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/)).

### 11.2 `application.yml` with Nacos, Feign, and Actuator

~~~yaml
# Replace PLACEHOLDER values with actual lab settings.
spring:
  application:
    name: orders-api
  cloud:
    nacos:
      discovery:
        server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
        namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
    sentinel:
      transport:
        dashboard: SENTINEL_DASHBOARD_HOST_PLACEHOLDER
        port: 8719
  lifecycle:
    timeout-per-shutdown-phase: 30s

feign:
  sentinel:
    enabled: true

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus

server:
  shutdown: graceful
~~~

This setup targets **OSS Sentinel**. If using MSE Governance, review/exclude Feign-Sentinel autoconfiguration per MSE docs rather than running both stacks concurrently. Keep `/actuator/prometheus` restricted inside monitoring networks—never expose Actuator endpoints to the Internet.

### 11.3 Nacos Config Using `spring.config.import`

Spring Cloud Alibaba 2025.1.x **drops `bootstrap.yml`/`bootstrap.properties`** for Nacos Config, and 2025.0.x likewise recommends **`spring.config.import`**:

~~~yaml
spring:
  application:
    name: orders-api
  cloud:
    nacos:
      config:
        server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
        namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
        group: ORDERS_GROUP
  config:
    import:
      - nacos:orders-api-prod.yml?group=ORDERS_GROUP
~~~

**Do not mark critical configs `optional:nacos:`** if missing them causes wrong payment logic. Fail fast on mandatory auth/business configs, use optional only for benign overrides, and never push dynamic payment timeout/rate-limit changes cluster-wide without canaries and rollbacks ([Nacos Config 2025.x advanced guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/)).

### 11.4 Nacos Faults and Kubernetes Probes

Per Nacos 2025.x docs, **Nacos Config/Discovery health indicators default to disabled** because enabling them alters `/actuator/health`. Wiring that aggregate health endpoint into a **Kubernetes liveness probe** causes brief Nacos connectivity blips to mark every Pod DOWN, triggering cluster-wide ACK restarts that turn minor jitter into major outages.

~~~text
Recommended conceptual probes:
  /actuator/health/liveness
    - verifies internal process vitality only
    - MUST NOT depend on Nacos/RDS network reachability

  /actuator/health/readiness
    - verifies ability to accept traffic
    - align dependencies to business rules and avoid restart loops

  separate dependency dashboard:
    - Nacos registry/client status
    - RDS connection pool health
    - HTTP downstream availability
~~~

**Readiness may check RDS** if the service truly cannot function without it, provided rollout and recovery impacts are tested. Keep **liveness strictly process-local**, never checking Nacos over the network ([Nacos health-indicator caveat](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/)).

## 12. Designing Deadlines and Timeout Budgets

### 12.1 End-to-End Deadlines Before Per-Hop Timeouts

With a **1,000 ms** user-facing p99 budget, reserve headroom for gateway ingress, serialization, RDS commits, and network jitter:

~~~text
Budget example:
  Ingress + auth                           80 ms
  Inventory + pricing (parallel)          160 ms
  Payment                                 350 ms
  RDS commit                              180 ms
  Safety buffer                           230 ms
  ---------------------------------------------
  Total                                  1000 ms
~~~

**Never configure 3-second Feign timeouts** inside an API capped at 1 second externally. Constrain calls and retries by remaining deadline where client libraries support it so expired requests never start fresh retries.

### 12.2 Timeout Categories

| Timeout | Meaning | Risk when omitted |
| --- | --- | --- |
| **Connect timeout** | Limit for establishing TCP connection | Hangs on dead endpoints/firewalls |
| **Read/response timeout** | Limit waiting for downstream payload | Worker threads clog on slow targets |
| **Connection acquisition timeout** | Wait for free pool socket | Hidden backlog before network call even starts |
| **Total request deadline** | End-to-end operation cap including retries | Hops breach outer SLOs |

Sample OpenFeign config:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 100
            readTimeout: 180
          payment-service:
            connectTimeout: 100
            readTimeout: 350
~~~

**`connectTimeout`/`readTimeout` accept milliseconds** in standard OpenFeign setups, while pool waits and transport-specific timers vary across Apache HttpClient5 / OkHttp ([Spring Cloud OpenFeign docs](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html)).

### 12.3 Mismatched Timeout Example

~~~text
Gateway timeout:     1.0 second
Order Feign timeout: 3.0 seconds
Payment work time:   2.5 seconds

At 1.0s client receives 504.
Order continues waiting until 2.5s, payment may still commit.
Client retries, possibly creating a second charge attempt.
~~~

**HTTP/gateway cancellation does not roll back a remote payment commit.** Reconcile ambiguous states prior to retrying.

### 12.4 Timeout Observability Signals

- Remaining deadline entering downstream calls.
- Pool acquisition wait, DNS, TCP connect, TLS, and read durations.
- Work finishing server-side after caller timeout.
- Per-attempt latency, retry counts, and cancellations.
- Volume of operations in **`PAYMENT_RECONCILING`** after timeouts.

## 13. Retry Budgets, Backoff, Jitter, and Idempotency

### 13.1 Retry Rules

| Scenario | Auto-retry? | Rationale |
| --- | --- | --- |
| GET inventory hits transient connection reset | Yes, narrowly capped | Idempotent read + transient fault |
| HTTP 429 with `Retry-After` | Yes, if within deadline | Gives downstream recovery window |
| HTTP 503 during brief rollout | Yes, if budget allows | Transient endpoint drain |
| HTTP 400 validation | No | Deterministic client bug won't vanish |
| HTTP 401/403 | Never blindly | Auth/permission issue |
| `POST /capture` payment timeout | **Never without idempotency key + status query** | Charge may already have committed |
| DB deadlock on idempotent transaction | Transaction retry allowed | Must roll back cleanly with same `operationId` |
| MQ consumer failure | Per broker redelivery rules | Requires dedupe, DLQ, version guards |

Define **one clear end-to-end retry budget** rather than letting client, gateway, and Feign each retry 3 times into 27 downstream calls. Gate every retry on **remaining deadline**, exponential backoff + jitter, and circuit/downstream headroom.

### 13.2 Sample Backoff

~~~text
Attempt 1: immediately
Attempt 2: ~100 ms + jitter
Attempt 3: ~200 ms + jitter

Overall: maximum 2 retries (3 attempts)
Stop if remaining request deadline < minimum useful call timeout.
~~~

**Never retry every `RuntimeException` blindly**—distinguish transient transport faults, deterministic business errors, and ambiguous commits. Retrying against an OPEN Sentinel circuit merely inflates rejections and load.

### 13.3 Feign Retries Are Not Sentinel's Job

Sentinel decides **whether an invocation may proceed**, not business retry schedules. Spring Cloud OpenFeign defaults differ from core Feign and vary by version/client. Assign **one retry owner** (HTTP client or orchestration layer), emit attempt indices in ARMS spans, and verify exact call counts under tests.

### 13.4 Database-Backed Idempotency in RDS

~~~sql
-- Lab schema: one logical payment operation records at most once.
CREATE TABLE payment_operations_demo (
  operation_id VARCHAR(128) PRIMARY KEY,
  order_id VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  provider_transaction_id VARCHAR(128) NULL,
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
);

-- Retries preserve the exact operation_id.
-- Query existing status/transaction ID before calling capture again.
~~~

Where providers support idempotency keys, reuse **the exact key across all attempts**. Never treat a timeout as proof of failed charge—record **`PAYMENT_RECONCILING`**, call status lookup APIs, or reconcile.

### 13.5 Transactional Outbox

~~~mermaid
flowchart LR
  API["orders-api"] --> TX["RDS local transaction"]
  TX --> ORD["INSERT orders"]
  TX --> OUTBOX["INSERT outbox event"]
  OUTBOX --> RELAY["Outbox relay / CDC"]
  RELAY --> MQ["RocketMQ"]
  MQ --> NOTIF["notification worker"]
  MQ --> ANALYT["analytics worker"]
~~~

If RocketMQ blips right after order commit, the relay publishes later cleanly. Because **outboxes can still publish duplicates** on lost broker ACKs, downstream consumers must enforce unique `eventId` constraints—never skip DB durability for a best-effort "send message" call.

## 14. Bulkhead: Isolating Resources Against Slow Downstreams

Like watertight compartments on a ship, a bulkhead keeps one flooded dependency from starving unrelated services.

### 14.1 Isolation Layers

| Layer | Example | Why |
| --- | --- | --- |
| **Semaphore / concurrency cap** | Max 20 in-flight calls to recommendations | Protects caller threads and downstream capacity |
| **Thread-pool bulkhead** | Dedicated pool for partner APIs | Isolates blocking I/O and queues |
| **HTTP connection pool** | Per-host `maxConnections` | Prevents one target hogging sockets |
| **Hikari pool** | `maximumPoolSize` + acquisition timeout | Protects RDS session limits |
| **ACK resource isolation** | Separate Deployments, node pools, quotas | Isolates online APIs from batch jobs |
| **MQ queue/consumer caps** | Worker concurrency + DLQ | Buffers spikes without unbounded fan-out |

**Unbounded thread pools and unbounded queues are anti-bulkheads**, inviting memory bloat, GC stalls, queue delays, and OOMs. Proper bulkheads enforce **bounded queues, crisp rejections, metrics, and fallbacks**.

### 14.2 Java Semaphore Guard for a Soft Dependency

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class RecommendationGuard {
    private final Semaphore permits = new Semaphore(20, true);
    private final RecommendationClient client;

    public RecommendationGuard(RecommendationClient client) {
        this.client = client;
    }

    public String recommend(String sku) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(20, TimeUnit.MILLISECONDS);
            if (!acquired) return "RECOMMENDATION_UNAVAILABLE";
            return client.lookup(sku); // Must enforce HTTP timeouts.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return "RECOMMENDATION_UNAVAILABLE";
        } finally {
            if (acquired) permits.release();
        }
    }

    interface RecommendationClient {
        String lookup(String sku);
    }
}
~~~

**Use fallbacks strictly when business rules permit.** A rejected permit on payment must never yield PAID. Remember 20 permits per Pod × 10 Pods allows 200 concurrent calls cluster-wide—size against global downstream capacity.

### 14.3 MSE Isolation and Sentinel Thread Rules

MSE Enterprise supports **isolation rules** capping concurrent threads per interface/dependency, and Sentinel **`FlowRule` with `FLOW_GRADE_THREAD`** likewise bounds in-flight calls. Never treat low CPU as proof of health—blocking HTTP waits can exhaust threads while CPU sits idle ([MSE isolation rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1)).

## 15. Sentinel: Flow Control, Circuit Breakers, and Fallbacks

### 15.1 Sentinel Mechanisms

| Mechanism | Trigger | Action | When to use |
| --- | --- | --- | --- |
| **QPS flow control** | QPS exceeds limit | Reject, throttle, or warm up | Traffic spikes |
| **THREAD flow control** | Concurrent threads exceed limit | Reject excess requests | Slow or hanging dependencies |
| **Slow-request ratio breaker** | Slow call fraction exceeds threshold | OPEN, then HALF_OPEN post-cooldown | Elevated downstream latency |
| **Error-ratio breaker** | Exception ratio exceeds threshold | OPEN → HALF_OPEN → CLOSED | Persistent dependency errors |
| **Error-count breaker** | Absolute error count in window | OPEN | Sharp failure bursts |
| **Hot parameter flow** | Individual argument/key saturates | Throttle per parameter | Hot SKUs or noisy tenants |
| **System protection** | Host load/RT/CPU exceeds threshold | Shed node traffic | Process/JVM distress |

Since 1.8.0, Sentinel circuit breaking supports **slow request ratio, error ratio, and error count** ([Sentinel Circuit Breaking](https://sentinelguard.io/en-us/docs/circuit-breaking.html)) cycling **CLOSED** (sampling), **OPEN** (fast fail), and **HALF_OPEN** (probe recovery). **Distinguish Sentinel `BlockException` rejections from downstream business failures** inside dashboards.

### 15.2 Lab QPS `FlowRule`

~~~java
import com.alibaba.csp.sentinel.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import java.util.List;

public final class SentinelLabRules {
    public static void installFlowRule() {
        FlowRule rule = new FlowRule();
        rule.setResource("recommendations.lookup");
        rule.setGrade(RuleConstant.FLOW_GRADE_QPS);
        rule.setCount(30);
        FlowRuleManager.loadRules(List.of(rule));
    }
}
~~~

**30 QPS applies per process/instance under local rule scope**, not as a global cluster quota across 10 replicas. Match rules carefully to either **inbound API routes or outbound dependency calls** rather than reusing ambiguous names.

### 15.3 Error-Ratio `DegradeRule`

~~~java
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.degrade.circuitbreaker.CircuitBreakerStrategy;
import java.util.List;

public final class DependencyCircuitRules {
    public static void installLabRule() {
        DegradeRule rule = new DegradeRule("recommendations.lookup");
        rule.setGrade(CircuitBreakerStrategy.ERROR_RATIO.getType());
        rule.setCount(0.50);          // 50% exception threshold.
        rule.setMinRequestAmount(10); // Prevent tripping on tiny samples.
        rule.setStatIntervalMs(10000);// 10-second sliding statistic window.
        rule.setTimeWindow(15);       // Open circuit for ~15 seconds.
        DegradeRuleManager.loadRules(List.of(rule));
    }
}
~~~

**Lab config for Sentinel 1.8.x only.** 50% / 10 calls / 15 s are not universal production targets; tune against traffic baselines and error budgets, and check how HTTP 429 Sentinel blocks interact with downstream error tracking.

### 15.4 `@SentinelResource` with `blockHandler` and `fallback`

~~~java
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import org.springframework.stereotype.Service;

@Service
public class RecommendationService {
    private final RecommendationHttpClient client;

    public RecommendationService(RecommendationHttpClient client) {
        this.client = client;
    }

    @SentinelResource(
        value = "recommendations.lookup",
        blockHandler = "blocked",
        fallback = "failed")
    public String lookup(String sku) {
        return client.lookup(sku);
    }

    public String blocked(String sku, BlockException e) {
        return "RECOMMENDATION_UNAVAILABLE";
    }

    public String failed(String sku, Throwable e) {
        // Log dependency failure as degraded; never silently report success.
        return "RECOMMENDATION_UNAVAILABLE";
    }

    public interface RecommendationHttpClient {
        String lookup(String sku);
    }
}
~~~

**`blockHandler`** handles Sentinel `BlockException`s while **`fallback`** catches method exceptions; avoid wiring controller fallbacks over business validation errors. Verify Sentinel AOP proxy activation and avoid Spring self-invocation bypasses via automated tests.

### 15.5 Fallback Is Not Business Success

Returning **empty/unavailable recommendations** keeps checkout healthy when recommendations degrade. Never return `stockAvailable=true` if inventory fails, or **`CAPTURED`** when payment times out. Surface **`degraded=true` / `dependency_unavailable`** in payloads and metrics so dashboards never report illusory 100% success.

## 16. Rule Persistence, Nacos, and Rollout Policies

### 16.1 Ephemeral Dashboard Rules Are Insufficient

Rules pushed from Sentinel Dashboard live in memory only unless backed by a durable store—vanishing across Pod restarts and arriving out of sync during rollouts. Store rules in a **Nacos datasource or approved policy store** with versioning, reviews, and rollbacks.

### 16.2 Sample Nacos Sentinel Datasource

~~~yaml
# Requires starter/BOM-compatible sentinel-datasource-nacos.
# Endpoints, namespaces, and data-ids are lab placeholders.
spring:
  cloud:
    sentinel:
      datasource:
        recommendation-flow:
          nacos:
            server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
            namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
            data-id: orders-sentinel-flow.json
            group-id: ORDERS_GOVERNANCE
            data-type: json
            rule-type: flow
        recommendation-degrade:
          nacos:
            server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
            namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
            data-id: orders-sentinel-degrade.json
            group-id: ORDERS_GOVERNANCE
            data-type: json
            rule-type: degrade
~~~

Sample JSON rule file:

~~~json
[
  {
    "resource": "recommendations.lookup",
    "grade": 1,
    "count": 30,
    "limitApp": "default"
  }
]
~~~

**`grade=1` selects QPS flow control** in BOM Sentinel releases; do not reuse this enum in `DegradeRule`s. Enforce **CI-controlled Nacos Config** as the single source of truth instead of making conflicting edits in Dashboard UI. Per [SCA Sentinel advanced guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/), datasources support flow, degrade, authority, system, and param-flow rules.

### 16.3 Rules Need Canary Rollouts Too

1. Store rules in Git/CI tagged by environment and owner.
2. Record baseline p95/p99, error rates, and rejections.
3. Canary in staging or 1–5% traffic instead of pushing cluster-wide immediately.
4. Track impacts on HTTP codes, business completion, retries, and downstream load.
5. Verify Pods reload identical rule revisions cleanly after restarts.
6. Revert Nacos data ID revisions immediately if unexpected blocks appear.
7. Retain change tickets auditing who modified rules and when.

### 16.4 Silent Risk When Sentinel Datasources Fail to Load

Per SCA docs, **failing to load a datasource may only log a warning and still start the app**, leaving Pods **unprotected**. Ahead of production:

- Export **effective rule counts and versions** on startup.
- Alert immediately whenever loaded policies diverge from expectations.
- Test Nacos unavailability during both Pod startup and live traffic.
- Never place secrets inside unprotected Nacos rule JSONs.

### 16.5 Choosing MSE Over OSS Sentinel

MSE Microservices Governance provides **throttling, isolation, circuit breaking, hot parameters, tag routing, graceful start/shutdown, and zone affinity** per edition:

- Onboard ACK/ECS workloads per [MSE governance instructions](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/).
- Verify MSE microservice namespace (independent of K8s namespace), Region, and instance ID.
- Put circuit breakers on **weak dependencies**; fail explicitly or verify state on hard dependencies.
- Eliminate **`SentinelFeignAutoConfiguration`** conflicts before onboarding MSE agents.
- Benchmark graceful shutdown, retries, rules, and agent memory overhead before full production enablement.

## 17. OpenFeign Fallbacks: Honoring Truthful Business Contracts

### 17.1 Limit Fallbacks to Soft Dependencies

When `recommendations-service` fails, `orders-api` can still render checkout with **`degraded=true`** so clients know why suggestions vanished:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
    name = "recommendations-service",
    fallback = RecommendationsFallback.class)
public interface RecommendationsClient {
    @GetMapping("/internal/recommendations")
    RecommendationResponse lookup(@RequestParam("sku") String sku);
}

record RecommendationResponse(
    java.util.List<String> productIds,
    boolean degraded,
    String reason) {}
~~~

~~~java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class RecommendationsFallback implements RecommendationsClient {
    @Override
    public RecommendationResponse lookup(String sku) {
        return new RecommendationResponse(
            List.of(), true, "RECOMMENDATIONS_UNAVAILABLE");
    }
}
~~~

**Prerequisites:** compatible OpenFeign/Sentinel starters plus **`feign.sentinel.enabled=true`** on OSS Sentinel. SDK behavior across connection drops, 5xx, 429, and timeouts varies by version—test every fault directly. On MSE, verify MSE's own graceful degradation mechanics rather than assuming Feign annotations suffice ([SCA Sentinel Feign integration](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/)).

### 17.2 Using `FallbackFactory` to Inspect Causes

To distinguish **Sentinel blocks, open circuits, timeouts, 404s, and 500s**, inspect `Throwable` via `FallbackFactory`:

~~~java
// Pseudocode interface/implementation: check exact package and registration
// against your SCA + Feign release train.
class RecommendationsFallbackFactory
    implements org.springframework.cloud.openfeign.FallbackFactory<RecommendationsClient> {

    @Override
    public RecommendationsClient create(Throwable cause) {
        String reason = classify(cause);
        return sku -> new RecommendationResponse(
            java.util.List.of(), true, reason);
    }

    private String classify(Throwable cause) {
        // Map BlockException, RetryableException, timeout, HTTP 5xx...
        // Never leak raw stack traces into HTTP responses.
        return "RECOMMENDATIONS_DEGRADED";
    }
}
~~~

**Notes before compiling:** register the factory as a Spring Bean, point `@FeignClient(fallbackFactory = ...)` to it, and match exact library signatures. Track **fallback invocation rate** separately from true success—90% HTTP 200s backed by degraded fallbacks still signals severe trouble.

### 17.3 Hard Dependencies Must Fail Closed

| Dependency | Acceptable fallback | Dangerous fallback |
| --- | --- | --- |
| Recommendations | Empty list + `degraded` flag | Stale catalog with no TTL |
| Tax calculation | Cached rates only if legally compliant | Hardcoding zero tax |
| Inventory | `PENDING_STOCK_CHECK` | Fabricating `stockAvailable=true` |
| Pricing | "Unable to calculate price" | Charging unconfirmed stale prices |
| Payment | `PAYMENT_RECONCILING` | Returning `PAID` when PSP times out |
| Email notification | Queue to outbox, send later | Blocking checkout forever on SMTP |

**Fallback is a business policy**, not a trick to hide 5xx counts from dashboards.

## 18. Circuit Breakers and Recovery Boundaries

### 18.1 Three States

~~~mermaid
stateDiagram-v2
  [*] --> CLOSED
  CLOSED --> OPEN: error/slow ratio exceeds threshold
  OPEN --> HALF_OPEN: cooldown elapsed
  HALF_OPEN --> CLOSED: probe succeeds
  HALF_OPEN --> OPEN: probe fails
~~~

**CLOSED:** admits traffic while tracking errors/latency. **OPEN:** rejects fast to relieve downstream pressure. **HALF_OPEN:** lets bounded probes test recovery. Under MSE, also track rule revisions, blocked counts, and trip reasons in the governance console.

### 18.2 Should Every Dependency Have a Circuit Breaker?

No. MSE recommends breakers for **soft dependencies** where degraded unavailability is acceptable. For hard dependencies, combine fast-fail concurrency caps with **honest business error/pending states**—an OPEN breaker must never translate "unverified payment" into "paid."

### 18.3 Choosing Breaker Granularity

| Scope | Advantages | Risks |
| --- | --- | --- |
| Whole dependency (`payment-service`) | Shields service early on widespread faults | One bad instance blocks healthy siblings |
| Per instance / AZ | Isolates faulty AZ or Pod | High rule/metric cardinality |
| Per API method | Keeps healthy endpoints serving | More resource names and owners |
| Per tenant / parameter | Stops noisy tenants | Fairness limits and high cardinality |

MSE and Sentinel editions support specific granularities only—design around real supported resource mappings, API tags, and topology rather than assuming every scope exists as a toggle.

### 18.4 Avoiding Recovery Stampedes

Once cooldown expires, never unleash 10,000 queued callers simultaneously. Combine **bounded half-open probes**, admission controls, exponential backoff, and warmup. If one probe passes while RDS pools stay 100% saturated, circuits flap OPEN/CLOSED—tune **hysteresis, minimum request counts, and monitoring**.

### 18.5 Conceptual Execution Order

~~~text
Request arrives
  → authentication and route validation
  → rate limit
  → bulkhead admission
  → circuit state check
  → send HTTP with deadline/connect/read timeout
  → classify result and update breaker statistics
  → business fallback or explicit failure
~~~

Actual interceptor ordering inside frameworks varies—verify empirically with traces and tests across your SCA/Sentinel/MSE version.

## 19. Gateway Protections vs. Client-Side Protections

### 19.1 Why Both Layers Are Needed

**Ingress rate limiting** at API Gateway / MSE Gateway shields `orders-api` from external bursts, while **client-side concurrency/bulkheads** inside `orders-api` stop fan-out/retries from drowning `payment-service` and RDS. Gateway rate caps alone cannot prevent 1 inbound request from amplifying into **10 downstream calls**.

~~~mermaid
flowchart LR
  USERS["Public clients"] --> GWL["API Gateway / MSE ingress limit"]
  GWL --> APP["orders-api"]
  APP --> BHEAD["Per-dependency bulkhead"]
  BHEAD --> CB["Circuit breaker"]
  CB --> PAY["payment-service"]
  APP --> RDS["RDS"]
~~~

### 19.2 Picking Honest HTTP Status Codes

| Condition | Suggested status | Notes |
| --- | --- | --- |
| Caller exceeds API quota | **429 Too Many Requests** | Include `Retry-After` guidance where valid |
| Temporary unavailability | **503 Service Unavailable** | Never imply business completed |
| Gateway timed out waiting upstream | **504 Gateway Timeout** | Gateway status; verify backend state |
| Business validation failed | **400 / 422** per contract | Do not retry as transient infra fault |
| Out of inventory | **409 / 422** per contract | Business rejection, not 503 |
| Ambiguous async payment outcome | **202 + `status=PENDING/RECONCILING`** | Never fake `PAID` |

**Sentinel `BlockException` mappings** (429 vs. custom responses) depend on Servlet/Gateway adapter rules—align status codes with Gateway and SDK clients so 429/503 responses don't trigger blind retry storms.

### 19.3 Per-Instance vs. Global Rate Limits

Sentinel QPS rules operate **per process/instance**, not as global distributed quotas: protecting a PSP capped at **300 global TPS** across 10 Pods at 300 QPS each allows 3,000 TPS. Enforce global limits at supported Gateway/MSE layers or distributed limiters with well-defined outage failure modes.

### 19.4 Graceful Startup and Shutdown

During ACK rollouts:

1. Warm JIT, caches, and DB pools via **graceful start** traffic ramping.
2. On `SIGTERM`, flip **readiness false** immediately so ingress stops sending fresh requests while draining.
3. Complete in-flight HTTP work, close MQ consumers cleanly, and finish DB commits.
4. Avoid dual Nacos registration races routing to dying Pods.
5. Track time-to-ready, in-flight drains, 5xx spikes, and stale Nacos endpoints.

MSE provides **graceful start/shutdown and zone affinity** for supported Spring Cloud/Dubbo tiers; test Nacos disconnect scenarios to avoid mass re-registration storms ([MSE traffic governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/)).

## 20. RDS, Caches, and Shared-Fate Dependencies

### 20.1 RDS Can Bottleneck Before Showing Red in Topology

Requests often stall in **Hikari pending connections** before JDBC spans even open—making DB queries look fast while connection acquisition burns the budget. Monitor:

- Hikari **active/idle/pending** counts and acquisition timeouts.
- RDS **CPU, active/max connections, IOPS, lock waits, slow queries, and transaction spans**.
- Java blocked threads, GC pauses, and stalled futures.
- Total pool capacity summed across all Pods, not per-Pod values alone.

~~~text
10 Pods × max Hikari pool size 40 = 400 possible DB sessions.
RDS max allowed for application = 300.
Already oversized even before batch jobs, failover or admin sessions.
~~~

Numbers are **illustrative**—size per-Pod pools against DB limits, traffic, query latency, and ops headroom. **Scaling Pods up accelerates DB pool exhaustion.**

### 20.2 Cache Outages and Stampedes

If Tair/Redis drops connections and misses fall straight through to RDS simultaneously:

~~~mermaid
flowchart LR
  CACHE["Tair cache unavailable"] --> MISS["All requests miss cache"]
  MISS --> DB["RDS overload"]
  DB --> API["API 5xx / timeout"]
  API --> RETRY["Clients retry"]
  RETRY --> DB
~~~

Controls:

- Enforce **bounded DB fallbacks** and per-key request coalescing.
- Allow **stale-while-revalidate** strictly for low-sensitivity data with explicit TTLs and flags.
- Never serve stale stock levels or payment states as authoritative truth.
- Add **TTL jitter** so thousands of keys don't expire simultaneously.

### 20.3 Nacos as a Shared Control-Plane Dependency

Run Nacos Registry/Config in edition-appropriate HA over private VPCs with locked-down credentials and namespaces. Rely on **local SDK discovery caches** cleanly rather than blindly asserting every call survives extended Nacos loss; **never wire Nacos health into Pod liveness restarts**.

### 20.4 Seata Does Not Replace Resiliency Patterns

Seata coordinates supported distributed DB transactions, yet **cannot wrap external HTTP payment providers or email into RDS ACID**:

- Track coordinator/TM/RM health and global transaction timeouts.
- Keep slow HTTP calls outside lock-holding global transactions.
- Plan compensation paths and RDS lock overhead.
- Never infinitely retry non-idempotent global transactions.

For third-party payment callbacks, pair **Saga + idempotency + reconciliation** instead of expecting full DB rollback.

## 21. Offloading Soft Dependencies via RocketMQ

### 21.1 Synchronous for Core Decisions, Asynchronous for Follow-Up

~~~text
User submits order
  → Validate business rules
  → Reserve inventory
  → Verify/capture payment
  → Commit RDS order + outbox
  → Return business outcome

Outbox relay → RocketMQ
  → Email notification consumer
  → Search index consumer
  → Analytics consumer
~~~

**Never block `POST /orders` waiting on SMTP**, yet never offload payment validation asynchronously while returning `PAID`. Hard dependencies stay synchronous (or explicitly pending via contract).

### 21.2 MQ Decouples Availability While Shifting Failure Modes

| Sync HTTP | Async RocketMQ |
| --- | --- |
| Slow downstream stalls caller | Slow downstream grows consumer lag/backlog |
| Direct request timeouts | Retries, DLQ, retention windows |
| Immediate API error | Post-202/200 background failures |
| Clear in-caller TX scope | Requires outbox, idempotent consumers, replay |
| Easy parent-child trace | Must propagate trace context/`eventId` via properties |

MQ shifts *when* and *where* failures surface rather than eliminating them. Measure **oldest pending outbox age, producer errors, queue lag, retries, DLQ depth, and convergence delay**.

### 21.3 Idempotent Consumer

~~~sql
-- Lab MySQL schema preventing duplicate consumption via unique key.
CREATE TABLE consumed_events_demo (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
);
~~~

Insert into `consumed_events_demo` **inside the same DB transaction as the business write** before ACKing RocketMQ—preventing redelivery after lost ACKs from re-sending SMS messages or double-crediting wallets.

### 21.4 Ordering and DLQs

Assign per-order events one **MessageGroup** (RocketMQ 5.x) or ordering key. Guard against **poison messages** blocking groups or entering DLQs, and verify **`aggregateVersion`** so late events never overwrite newer states.

### 21.5 Producer Backpressure

When consumers lag, throttling outbox dispatch batch sizes and alerts prevents overflowing brokers; never declare downstream notifications `COMPLETED` prior to durable handoff.

## 22. Nacos Outages, Rollouts, and ACK Probes

### 22.1 How Control-Plane Jitter Escalates into Outage

~~~mermaid
flowchart TD
  N["Nacos connectivity jitter"] --> H["Nacos health indicator DOWN"]
  H --> L["Kubernetes liveness mistakenly tied to /actuator/health"]
  L --> RESTART["Hundreds of Pods restart"]
  RESTART --> REG["Re-register + cold JVM/DB pool"]
  REG --> LOAD["Nacos/RDS traffic spike"]
  LOAD --> N
~~~

A 3-second Nacos blip combined with miswired `/actuator/health` liveness triggers mass restarts, pounding Nacos and RDS with cold JVM/pool reconnect storms.

### 22.2 Distinguishing Startup, Liveness, and Readiness Probes

| Probe | Purpose | Never do this |
| --- | --- | --- |
| **`startupProbe`** | Gives slow JIT/cache startup breathing room | Kill healthy warming Pods prematurely |
| **`livenessProbe`** | Verifies JVM process isn't deadlocked internally | Check remote Nacos, RDS, or PSP reachability |
| **`readinessProbe`** | Gates whether Pod accepts load-balanced traffic | Eject all Pods globally over one soft dependency |

Enabling Boot Actuator probes exposes `/actuator/health/liveness` and `/actuator/health/readiness`—audit **exactly which `HealthIndicator`s bind to each group**.

### 22.3 ACK Deployment Probe Fragment

~~~yaml
# Partial ACK lab manifest, not a full Deployment.
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: YOUR_PRIVATE_REGISTRY/orders-api:LAB_VERSION
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
~~~

Tune thresholds to startup latency, GC, CPU throttling, and `terminationGracePeriodSeconds`; match separate management ports if configured, and **never expose Actuator health endpoints on public ALBs** solely for Kubelet probes.

### 22.4 Nacos Config Update Failures

- Missing/invalid Sentinel JSON logs an error while apps run unprotected with empty/old rules.
- Wrong namespace, group, or data ID leaves updates unread.
- Dynamic refreshes altering retries/timeouts globally at once risk overload.
- Rotated Nacos credentials leave registrations stale.

Runbook: check **Data ID, group, namespace, revision, credentials, client logs, and effective config**, rolling/reverting service by service rather than mass-restarting Pods blindly.

## 23. VPC, Availability Zones, and Service Discovery Under Network Faults

### 23.1 Separating Network vs. Application Errors

| Symptom | Suspect | Evidence |
| --- | --- | --- |
| `UnknownHostException` | DNS/CoreDNS, wrong domain/registry | DNS stats, client logs |
| `ConnectException` refused | Port not listening, Pod terminating | Service endpoints, target port, stale registry |
| Connect timeout | SG/ACL/routes/NAT/dropped SYNs | VPC routes, SYN retries |
| Read timeout | Slow server, pool waits, GC | Server spans, JVM/RDS telemetry |
| TLS handshake error | Cert/CA/SNI mismatch | TLS error logs, cert validity |
| LB 502/503 | Missing healthy backends / target failures | ALB health checks, ACK readiness |
| AZ-A-only errors | Zone-local network/node/provider outage | Zone labels, replica placement |
| Post-rollout errors | New image/config regression | Deployment revision, canary telemetry |

**Never open `0.0.0.0/0` security groups** or attach `AdministratorAccess` "to test networking." Verify exact ports/routes using read-only diagnostics and change control.

### 23.2 Zone Affinity and Fault Domains

MSE zone-aware routing keeps traffic in-zone to cut latency and cross-AZ egress—unless one remaining unhealthy instance in AZ-A traps zone traffic. Combine **readiness, health checks, and outlier/failover policies**, testing simulated AZ loss in labs.

### 23.3 Shared NAT Gateway Exhaustion

Multiple services reaching external PSPs through a shared NAT Gateway/EIP can exhaust **SNAT ports**—an invisible shared-fate failure outside Java topology maps. Inspect NAT metrics and failed SYNs; **never add retries** when sockets cannot bind.

### 23.4 Canarying Resilience Rules

1. Tag `deployment` version and AZ in traces and metrics.
2. Load/fault-test dynamic rules in staging first.
3. Canary to 1–5% traffic where supported while verifying business accuracy.
4. Roll back code and config revisions if p99 spikes or trace propagation breaks.
5. Change one variable at a time (code vs. Nacos config vs. Sentinel rules).

## 24. Cascading Failure Investigation Runbook

### 24.1 Eight-Step Triage

~~~text
1. Establish end-to-end symptoms:
   API route, 5xx %, business failure %, p99, onset timestamp
               ↓
2. Open ARMS topology + error/slow traces in exact time window
               ↓
3. Locate earliest dependency span showing latency/error spike
               ↓
4. Correlate server-side telemetry (JVM / RDS / MQ / network)
               ↓
5. Audit retry amplification, pool waits, breaker/rule events
               ↓
6. Contain blast radius: rate limit, bulkhead, safe fallback, or rollback
               ↓
7. Verify business correctness & recovery (RDS / outbox / DLQ)
               ↓
8. Close incident: timeline, root cause, prevention, cost delta, owners
~~~

**Never mistake Gateway 504 for the root cause**—it is frequently the final downstream symptom of payment timeouts, RDS locks, or retry storms.

### 24.2 Symptom Reference Matrix

| Symptom | Likely root cause | Next action |
| --- | --- | --- |
| Order p99 climbs sharply | Slow payment/DB span | Trace critical path + downstream telemetry |
| Fleet-wide 503 after Nacos blip | Liveness tied to Nacos | Isolate liveness, halt restart storm, inspect indicators |
| 429 spikes after enabling Sentinel | Tight FlowRule or traffic jump | Check effective rule, per-Pod vs. global QPS |
| Circuit stuck OPEN | Persistent faults, low min samples, failed probes | Inspect rule stats, recovery windows, safe fallbacks |
| RDS sessions maxed | Excessive Pods × Hikari pool or slow SQL | Compute total pool budget, trace locks |
| Feign `RequestTimeout` | Pool wait, read timeout, network drop | Compare client vs. server spans and pool configs |
| MQ lag climbing | Slow consumer targets or poison message | Inspect lag, retries, DLQ, consumer saturation |
| ARMS topology misses a service | Unexercised route, missing agent, sampling | Check agent labels/startup, network, HTTP instrumentation |
| ARMS shows No Data post-deploy | Broken agent/egress or renamed app | Inspect `ack-onepilot`/javaagent logs and app identity |
| App OOM after debug logs enabled | Log queue/heap exhaustion | Check heap, SLS volume, trim log verbosity |
| All Pods lose readiness simultaneously | Hard dependency check in probe | Check probes, rollouts, target health |
| HPA scale-out worsens errors | Shared DB/NAT bottleneck | Curb retries, fix shared capacity |
| Duplicate payments | Retry after ambiguous timeout | Audit ledger, query PSP, compensate safely |

### 24.3 Read-Only ACK Lab Inspection Commands

~~~bash
# Lab namespace + read-only credentials only.
kubectl -n orders-lab get deploy,pods,services,endpointslices
kubectl -n orders-lab describe deployment orders-api
kubectl -n orders-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n orders-lab top pods
kubectl -n orders-lab logs deployment/orders-api --tail=100

# Inspect a specific lab Pod's details:
kubectl -n orders-lab describe pod YOUR_ORDERS_POD
~~~

**Read-only observation only**—never scale, patch, or delete production workloads from triage snippets. Mask logs before attaching to tickets and prefer read-only RBAC over `cluster-admin`.

### 24.4 Separating Root Cause from Amplifiers and Symptoms

~~~text
Incident timeline illustration:
  09:00:01 PSP latency climbs to 2.5 seconds
  09:00:03 Order Feign in-flight increases
  09:00:05 Gateway starts returning 504
  09:00:06 Mobile clients retry 3x
  09:00:08 RDS pool wait begins
  09:00:10 Healthy inventory requests see 5xx

Likely root: PSP latency incident.
Amplifiers: no deadline, unbounded retries, shared pool.
Symptoms: gateway 504, inventory 5xx, RDS wait.
~~~

Remediation goes well beyond raising Gateway timeouts: enforce **per-hop deadlines, bounded retries, bulkheads, payment idempotency, circuit breakers, and PSP incident response**.

## 25. Lab A — Observing Dependencies and Critical Paths

**Goal:** Connect three Spring Boot services in ACK/ECS labs generating multi-hop traces inside ARMS using synthetic orders and no live payment provider.

### 25.1 Lab Architecture

~~~mermaid
flowchart TD
  G["ALB or localhost ingress"] --> O["orders-api"]
  O --> I["inventory-service"]
  O --> P["payment-simulator"]
  O --> R["RDS MySQL lab"]
  O -. "ARMS spans" .-> A["ARMS Trace Explorer"]
  I -. "ARMS spans" .-> A
  P -. "ARMS spans" .-> A
~~~

**Prerequisites:** shared VPC, least-privilege SGs, working Nacos discovery, unique `spring.application.name` values, matching BOM versions, ARMS agents on all three apps, monitoring permissions, and budget sign-off.

### 25.2 Procedure

1. Deploy `inventory-service` and `payment-simulator` to the lab namespace.
2. Deploy `orders-api` with OpenFeign clients and conservative initial timeouts.
3. Fire 10–100 synthetic requests to `POST /orders-lab` returning dummy `orderId`s.
4. Open ARMS **Application Topology** and verify **`orders → inventory → payment-simulator`** edges match calls made.
5. Pick the slowest trace or lookup a known `traceId` from logs/headers.
6. Examine client/server spans to compute total duration and critical path.
7. Query SLS by `traceId` to correlate logs across all three services.
8. Record baseline p50/p95/p99, 5xx rates, JVM threads, RDS pools, and retry counts.

### 25.3 PASS Criteria

| Check | PASS condition |
| --- | --- |
| Topology | Every real dependency appears or missing edges are diagnosed accurately |
| Trace propagation | Identical `traceId` spans Gateway/Feign/HTTP services |
| Duration | Slowest span and critical path evidenced with trace screenshots/IDs |
| Metrics | RED rates/errors/p95/p99 captured over the identical window |
| Logs | SLS retrieves cross-service records by `traceId` without secrets |
| Business | Synthetic order state stays consistent with zero duplicates |

### 25.4 Diagnosing a Missing `payment-simulator` Edge

Check whether traffic actually hit the route, whether the agent attached to that Deployment, whether `spring.application.name` collided with inventory, whether the HTTP client is instrumented, whether `traceparent` propagated, and whether sampling skipped low traffic. **Never draw fake manual edges to pass.**

## 26. Lab B — Injecting Downstream Slowness and Stopping Cascades

**Goal:** Measure in-flight pileups and p99 during slow downstream dependencies, then apply **timeouts, bulkheads, rate limits, and breakers** to prove containment. Run faults strictly against **`payment-simulator`**, never real PSPs or production RDS.

### 26.1 Profile-Gated Latency Simulator Endpoint

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/_lab")
public class SimulatedPaymentController {
    private final boolean enabled;

    public SimulatedPaymentController(
            @Value("#{environment.acceptsProfiles('lab')}") boolean enabled) {
        this.enabled = enabled;
    }

    @GetMapping("/payment")
    public String charge(@RequestParam(defaultValue = "0") long delayMs,
                         @RequestParam(defaultValue = "false") boolean fail)
            throws InterruptedException {
        if (!enabled) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (delayMs < 0 || delayMs > 3000) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        Thread.sleep(delayMs);
        if (fail) {
            throw new ResponseStatusException(
                HttpStatus.SERVICE_UNAVAILABLE, "simulated failure");
        }
        return "LAB_PAYMENT_ONLY";
    }
}
~~~

**Never expose this in public production.** Gate behind Spring profiles, private routes, IAM/auth, and network policies (or use an external stub service); synthetic strings confirm zero real fund movement.

### 26.2 Four Test Rounds

| Round | Parameters | Observed effect |
| --- | --- | --- |
| **Baseline** | `delay=40ms`, `fail=false` | Nominal p99 and throughput |
| **Degraded** | `delay=1500ms`, `fail=false` | In-flight requests, pool waits, and gateway timeouts surge |
| **Timeout + Bulkhead** | Feign `readTimeout` < SLO + concurrency cap | Tail latency capped cleanly; explicit 503/degraded signals |
| **Circuit Breaker** | Controlled 5xx exceeding min samples | OPEN cuts downstream load; HALF_OPEN probes post-cooldown |

Ramp load gently (**5 → 20 → 50 req/s** or smaller per lab quota), documenting duration, Region, and replica counts.

### 26.3 Before/After Metrics

~~~text
Expected qualitative evidence:
  Without controls:
    payment latency ↑
    orders in-flight ↑
    requests waiting ↑
    gateway 504 ↑
    retries ↑

  With controlled fail-fast:
    payment outbound attempts ↓
    orders thread saturation ↓
    latency tail bounded
    explicit degraded / 503 responses may ↑
    healthy unrelated API routes stay available
~~~

**Rising 503 counts under fail-fast are not a regression** compared to 10-second hangs ending in timeouts, provided business contracts stay accurate and healthy endpoints remain responsive. Never treat raw HTTP 200 counts as the sole goal.

### 26.4 Negative Tests

- Concurrently hammer an unrelated endpoint **not calling payment** and verify bounded latency.
- Inject invalid-payment client errors (400); verify retries/breakers do not fire multiple times.
- Observe HALF_OPEN admitting strictly limited probes without stampedes.
- Confirm recommendation fallbacks include `degraded=true` and increment fallback metrics.
- Verify payment timeouts yield `RECONCILING`/`PENDING` rather than fake `PAID`.

### 26.5 Rollback & Cleanup

Disable fault toggles, verify breakers return CLOSED, and confirm p99/errors settle back to baseline. Revert tight Nacos/MSE rules cleanly instead of masking symptoms by restarting Pods; archive before/after trace IDs and rule revisions.

## 27. Lab C — Nacos Outages and Kubernetes Probes

**Goal:** Demonstrate probe-induced restart amplification safely in `orders-lab` without bringing down shared managed Nacos.

### 27.1 Setup

- Target `orders-lab` namespace and a lab-owned Nacos test endpoint / mock health indicator.
- Enable Nacos Config/Discovery health indicators on one lab Deployment if feasible.
- Record current probes, replica counts, and reconnect configs.
- Watch ACK restart counts and p99 latency in ARMS.

### 27.2 Scenario A: Misconfigured Liveness

~~~text
Bad:
  Kubernetes liveness path = /actuator/health
  /actuator/health includes Nacos network check
  Nacos test endpoint temporarily fails
  Probe returns DOWN
  Kubernetes restarts healthy Java process
~~~

**Never break production Nacos networking.** Simulate faults via a lab-only mock health indicator or approved lab vSwitch rule.

### 27.3 Scenario B: Properly Separated Probes

~~~text
Better:
  liveness path = /actuator/health/liveness
  readiness path = /actuator/health/readiness
  Nacos remote health monitored separately
  service discovery failure alerts owner
  healthy Java processes do not restart for short registry jitter
~~~

### 27.4 PASS Criteria

| Check | PASS condition |
| --- | --- |
| Liveness | Stays UP when simulated Nacos endpoint drops |
| Pod restarts | Zero restart storms during synthetic discovery outage |
| Registry | Alerts catch Nacos client disconnect/stale state |
| Requests | Services use verified SDK local registry caching properly |
| Recovery | Registrations and traffic heal cleanly on restore |
| Security | Health test endpoints block anonymous public access |

### 27.5 Key Takeaway

**Probes never replace dependency observability.** Liveness tracks internal process health, readiness governs traffic acceptance, and ARMS/MSE/Nacos metrics expose control-plane/downstream health—never fuse all three behind one `"Nacos reachable?"` check.

## 28. Lab D — RDS Saturation, Cache Outages, and MQ Lag

**Goal:** Contrast how three shared-fate dependencies propagate stress.

### 28.1 RDS Connection Budget

1. Inspect lab RDS `max_connections` and baseline sessions.
2. Multiply ACK replicas × Hikari `maximumPoolSize` across orders/inventory/payments.
3. Compute **potential max sessions**, leaving reserve for admin, replication, and monitoring.
4. Generate light synthetic SQL latency against lab tables while stepping up concurrency.
5. Watch Hikari `active`/`pending`/timeouts, RDS CPU/IOPS/locks, and p99.
6. Lower pool/concurrency caps and apply bulkheads until RDS stays within headroom.

**Never inject long row locks or heavy queries on production DBs.**

### 28.2 Cache Miss Storm

1. Seed synthetic keys in lab Tair/Redis behind a bounded RDS read fallback.
2. Simulate synchronized TTL expiry inside the lab without disrupting shared caches.
3. Watch cache hit rate, RDS read spikes, latency, and fallback concurrency.
4. Enable TTL jitter, per-key coalescing, and bounded fallbacks.
5. Verify **stale reads never serve stock or payment accuracy paths**.

### 28.3 RocketMQ Consumer Lag

1. Emit 100–1,000 synthetic events with stable `eventId`s from a lab producer/outbox.
2. Throttle consumer concurrency low so backlog climbs smoothly.
3. Observe producer receipts, queue lag, consumer retries, and DLQs.
4. Restore worker concurrency safely and watch backlog drain without duplicates.
5. Inject one schema-invalid poison event and ensure newer versions cannot corrupt RDS order state.
6. Confirm `eventId` unique constraints and timestamps within retention windows.

### 28.4 Final Rubric

| Domain | Required outcome |
| --- | --- |
| Orders | Zero duplicate orders or payments across retries |
| RDS | Total connection budgets calculated cleanly without lab overload |
| Cache | Bounded fallback prevents RDS stampedes |
| MQ | Backlogs observed/drained safely; DLQs actively handled |
| Observability | Every scenario backed by metrics, traces, logs, and owners |
| Cleanup | Lab resources, fault toggles, and temp rules safely reverted |

## 29. Alerting: Catching Faults Before Full Cascades

### 29.1 Pairing Symptom Alerts with Root-Cause Alerts

| Alert | Illustrative trigger | First owner |
| --- | --- | --- |
| API availability | Fast error-budget burn (5–15 min) | Orders on-call |
| API latency | p99 > 1 s with significant traffic | Orders on-call |
| Critical dependency latency | Payment client p99 exceeds budget | Payments team |
| Circuit breaker open | Rising OPEN trips or prolonged OPEN | Dependency owner |
| Bulkhead rejections | Spiking resource rejections | App / SRE |
| Nacos config/registry | Disconnects or failed config/rule reloads | Platform / MSE |
| RDS saturation | Sessions near max or rising Hikari pending | DBA / data platform |
| MQ backlog | Oldest message age exceeds SLO | Messaging owner |
| Consumer DLQ | DLQ depth > 0 on critical order topics | Consumer owner |
| Payment reconciliation | `PAYMENT_RECONCILING` exceeds SLA | Payments / business |
| Telemetry health | ARMS agent no-data or trace ingest drop | Observability owner |

**Thresholds are illustrative, not Alibaba Cloud defaults.** Calibrate alerts to baselines and SLOs; avoid paging on isolated CPU spikes lacking user impact, while paging immediately on any **duplicate payment**.

### 29.2 Alert Grouping and Correlation

When a PSP stalls for 5 minutes, 15 upstream services can error at once. Prevent paging storms with **dependency/trace-aware root-cause grouping**, deduplication, severities, and correlated timelines—keeping downstream symptoms as diagnostic context.

### 29.3 SLO Dashboard Spec

~~~yaml
# Policy spec only, not a CloudMonitor API payload.
service: orders-api
region: ap-southeast-1
window: 30d
objectives:
  user_success_rate: 99.9
  p99_ms: 1000
  duplicate_payment_events: 0
dependency_budgets:
  inventory_p99_ms: 150
  payment_p99_ms: 350
alerts:
  - api_error_budget_burn
  - critical_dependency_timeout_rate
  - feign_retry_amplification
  - circuit_open_duration
  - hikari_connection_pending
  - rocketmq_oldest_pending_age
  - payment_reconciliation_age
~~~

These signal names describe **what to instrument**, not fixed CloudMonitor metric names. Check ARMS/Prometheus/SLS quotas, retention, and costs before adding high-cardinality dimensions.

### 29.4 Alert Quality Gate

An alert passes review only with an assigned **owner, severity, runbook, evidence links, escalation path, and clear recovery criterion**—pretty dashboards without active on-call routing fail operationally.

## 30. Pricing Observability and Resiliency on Alibaba Cloud

### 30.1 Cost Drivers

| Component | Cost driver | Safe cost controls |
| --- | --- | --- |
| **ARMS Application Monitoring** | Trace/APM ingest, retention, profiling | SLO-aligned sampling, strip bulky/sensitive payloads, sane retention |
| **ARMS Managed OpenTelemetry** | Trace ingestion/storage and processing | Drop redundant spans, clean collector pipelines |
| **ARMS Prometheus / Grafana** | Active series, samples, high-cardinality labels | Standardized low-card labels, recording rules, trimmed retention |
| **SLS** | Log ingestion, indexing, storage, queries | Keep essential JSON fields, tune log levels, strip PII |
| **MSE Governance** | Governed instances/hours/edition | Enable only on workloads using governance, match edition |
| **ACK / ECS** | Replicas, CPU/RAM, networking | Load-based sizing, HPA capped below RDS/downstream limits |
| **RDS / Tair** | Sessions, IOPS, storage, specs | Query optimization, pool budgets, TTL tuning |
| **RocketMQ** | Messages, storage, retries/DLQ | Batch outbox relays, stable `eventId`s, stop retry storms |
| **Network** | Cross-AZ/Region egress, NAT/EIP, ALB | In-zone affinity, avoid unneeded cross-Region hops |
| **Fault tests & DR** | Lab nodes, storage, replay volume | Time-boxed schedules, resource tags, strict cleanup |

Per [ARMS product overview](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms) and [MSE Microservices Governance](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/), each component bills separately by edition and Region. **Never lump ARMS APM, Managed OTel, and MSE under one flat rate**; check Billing Center / Pricing Calculator for Regional pricing and free quotas.

### 30.2 The Price of Retry Amplification

Suppose healthy orders call payment once, whereas uncoordinated client (3×), Gateway (2×), and Feign (3×) retries hit payment up to 18× per failure:

~~~text
Without coordinated retry:
  1 logical order → up to 18 payment attempts

At 5,000 logical orders/hour:
  Up to 90,000 payment API attempts/hour
  instead of 5,000 attempts/hour.

Potential extra:
  ARMS spans/logs, FC/ECS CPU, RDS reads,
  outbound network, partner API charges,
  exception/reconciliation work.
~~~

**This worst-case model is illustrative.** A coordinated retry budget of 2 cuts load sharply when paired with idempotency and deadlines; blindly saying "retries improve availability" ignores downstream overload costs.

### 30.3 Coverage vs. Cost Trade-Offs

- **100% tracing** works temporarily for low-traffic labs or approved short incidents, though billing climbs fast at scale.
- **Over-aggressive head sampling** drops rare payment failures.
- **Tail/error-based sampling** preserves critical diagnostics where supported, with collector/storage trade-offs.
- **Logging every SQL parameter** raises both PII exposure and ingest spend.
- **Never cut costs by shutting off production alerts/telemetry**; trim cardinality and verbose debug retention first.

### 30.4 Unit Economics

~~~text
Cost per verified successful order =
  (Compute + RDS + RocketMQ + ARMS + SLS + MSE + network
   + retries + incident recovery + compensation)
  / Number of correctly finalized and reconciled orders
~~~

Divide by **verified finalized orders**—degraded HTTP 200 responses or unresolved pending payments do not earn unit revenue.

## 31. Design Scenarios and Guided Solutions

### A. `payment-service` Slows Down While `inventory-service` Is Healthy

`orders-api` calls inventory then payment. When payment p99 climbs to 4 seconds, Gateway returns 504s while `inventory-service` sees surging RPS.

1. Why did inventory RPS surge despite inventory being healthy?
2. How do you isolate root cause in ARMS?
3. How should Gateway timeout, Feign timeout, and total deadlines align?
4. If clients retry `POST /orders`, what guards are needed?
5. What business state should breakers/fallbacks return?

**Guidance:** Slow payments stall threads, causing upstream timeouts and client retries that replay inventory calls; fix with traces, bounded single-owner retries, payment idempotency, and `RECONCILING` state rather than fake `PAID`.

### B. Nacos Jitter Triggers Full ACK Pod Restarts

Nacos hits 5-second jitter; Spring Boot Actuator flags Nacos DOWN. Since Kubernetes liveness calls `/actuator/health`, 200 Pods restart simultaneously.

1. Should liveness probe remote Nacos?
2. How do liveness and readiness differ?
3. When should a dependency indicator feed readiness?
4. Which Nacos logs/configs and ACK events should you audit?
5. How do you prevent restart feedback loops going forward?

**Guidance:** Restrict `/actuator/health/liveness` strictly to internal process checks; monitor Nacos health separately, gate readiness selectively by business need, and enforce restart budgets.

### C. Scaling ACK Replicas Exhausts RDS Connections

Before rollout, 5 Pods × Hikari `maxPoolSize=40` fit inside RDS's 250-session cap. HPA scales to 12 Pods and 5xx errors surge.

1. Compute potential DB sessions before and after scaling.
2. Did HPA "fail"?
3. Why inspect Hikari `active`/`pending` alongside RDS `max_connections`?
4. Propose pool budgets, query tuning, and admission controls.
5. How do you size HPA without triggering connection storms?

**Guidance:** Potential sessions jumped from **200 to 480**, breaching 250; HPA amplified compute into a shared RDS bottleneck. Enforce cluster-wide connection budgets, tighter pools, and backpressure.

### D. Sentinel Circuit Breaker Trips Immediately Post-Deploy

Ops configures error ratio 5%, `minRequestAmount=1` on cold traffic at 2 req/s. One timeout trips OPEN, rejecting everything.

1. What roles do `minRequestAmount` and `statIntervalMs` play?
2. Is the breaker scoped to the exact intended resource?
3. How should rules canary and roll back?
4. Should callers hammer retries against OPEN breakers?
5. How do you assign rule ownership between MSE and OSS Sentinel?

**Guidance:** `minRequestAmount=1` creates false trips under low traffic; calibrate against baselines/error budgets, never retry straight into OPEN circuits, and use Nacos/staged canaries.

### E. Feign Fallback Turns Dashboard Green While Corrupting Payments

A fallback for `payment-service` returns `PaymentResult(status=CAPTURED)` on timeout. HTTP 200 hits 99.99%, yet PSP never received payments.

1. Why is this a severe correctness failure?
2. How do hard and soft dependencies differ here?
3. Which HTTP/API statuses are truthful?
4. How should reconciliation and idempotency work?
5. Should degraded fallbacks count toward business success SLIs?

**Guidance:** Never fabricate `CAPTURED`; return `PAYMENT_RECONCILING` (202 or explicit contract failure), query PSP status asynchronously, and count fallbacks separately as degraded.

### F. RocketMQ Subscriber Failures Trigger Duplicate Emails

Email consumer sends an email, crashes before ACKing, and RocketMQ redelivers while checkout APIs look healthy.

1. Does MQ provide exactly-once external email delivery automatically?
2. Where should unique `eventId` checks reside?
3. How handle email APIs lacking native idempotency?
4. What thresholds suit DLQ and consumer lag alerts?
5. How carry trace context and correlation IDs over MQ?

**Guidance:** Pair outboxes with durable `consumed_events` deduplication, provider idempotency where offered, and reconciliation—order API 200s never prove emails went cleanly.

### G. Trace Topology Omits External PSP Edges

ARMS shows `orders → payment-service` with no PSP node because payment calls an uninstrumented custom HTTP client.

1. Does a missing edge prove the PSP wasn't called?
2. How do you audit HTTP client instrumentation and propagation?
3. Which attributes belong on custom spans?
4. How do sampling and no-data skew topologies?
5. Which PII/security rules apply to trace attributes?

**Guidance:** Add OTel client instrumentation or custom spans keeping W3C context, tagging PSP latency/status safely without raw payment tokens.

### H. Cache Outage Slows RDS, Impacting Unrelated Services

Tair goes down for 30 seconds; misses flood RDS shared by both `order-service` and `profile-service`.

1. Why must cache-to-DB fallbacks be bounded?
2. Which data suits stale-while-revalidate safely?
3. Which metrics rise ahead of RDS 5xx errors?
4. Where do bulkheads and load shedding go?
5. How prevent synchronized TTL expirations?

**Guidance:** Apply TTL jitter, single-flight coalescing, and bounded DB fallbacks; never treat stale stock or balances as authoritative truth.

### I. Sentinel Dashboard Rules Vanish After Restart

An engineer tweaks QPS caps in Sentinel Dashboard; everything works until next morning's 50-Pod ACK rollout drops the unpersisted rule and overwhelms downstream.

1. Why did rules vanish on rollout?
2. How does a Nacos datasource specify data ID, group, and type?
3. Why can apps still start when datasource loading fails?
4. How audit effective rule revisions across all Pods?
5. What canary/rollback flow protects rule changes?

**Guidance:** Manage versioned rules inside Git → Nacos/CI with startup effective-policy verification instead of ephemeral dashboard edits.

### J. Mixing MSE Governance with OSS Sentinel Feign

An app running Feign + OSS Sentinel tries enabling MSE Governance agents directly, leaving Pods disconnected from governance.

1. What does MSE warn regarding `SentinelFeignAutoConfiguration`?
2. Why inspect the Maven dependency tree before attaching agents?
3. How should you choose one policy owner?
4. Which metrics validate migrating OSS Sentinel policies to MSE?
5. How execute a clean rollback?

**Guidance:** Check compatibility matrices, remove conflicting OSS Sentinel Feign autoconfigs when picking MSE, test via staging canaries, and verify effective rules.

## 32. Pitfalls to Avoid

| Misconception | Correction |
| --- | --- |
| "Nacos knows instance locations, so it keeps services healthy." | Discovery != monitoring or fault tolerance |
| "ARMS topology displays every dependency automatically." | Runtime graphs reflect traffic, agents, context, and sampling |
| "Low CPU proves the app isn't stalled." | Threads may block silently on HTTP or RDS pools |
| "Gateway 504 means the gateway caused the outage." | Usually signals slow downstreams |
| "A 3 s Feign timeout works universally." | Per-hop timeouts must fit inside end-to-end deadlines |
| "Adding more retries always boosts availability." | Multi-layer retries amplify overload and duplicate writes |
| "`POST /payment` timeout means no charge happened." | Capture may have committed; check idempotency/status |
| "Sentinel `QPS=100` caps cluster-wide QPS across ACK at 100." | Default QPS applies per resource per instance unless distributed |
| "Sentinel `BlockException` is a business validation error." | It's traffic governance rejection—track separately |
| "Circuit OPEN removes instances from Nacos." | Breakers block outbound calls while discovery entries may remain |
| "Wrap every hard dependency with a breaker returning fake success." | Hard dependencies must fail closed or enter pending/reconcile |
| "Fallbacks don't need a `degraded` flag." | Hiding degraded responses corrupts availability metrics |
| "Bulkheads just mean spawning large unbounded thread pools." | Bulkheads require bounded concurrency/queues, rejections, and monitoring |
| "Scaling ACK replicas solves any 5xx spike." | Can breach RDS, NAT, or MQ quotas faster |
| "When Tair drops, fall straight back to RDS unconditionally." | Triggers cache stampedes and DB collapse |
| "Kill Java processes when Nacos health dips." | Liveness probes must never depend on remote Nacos |
| "Liveness and readiness should share identical `HealthIndicator` sets." | Each probe serves a distinct lifecycle contract |
| "Feign fallback HTTP 200 proves checkout cleared." | Fallbacks frequently return degraded/pending placeholders |
| "RocketMQ gives automatic once-only email side effects." | At-least-once delivery requires consumer idempotency |
| "`traceId` jumps across MQ and async thread pools automatically." | Propagate context/links and carry `eventId` explicitly |
| "Sampled topology missing PSP proves PSP wasn't called." | Missing instrumentation, traffic, or sampling hides edges |
| "Sentinel Dashboard edits persist across Pod restarts." | Back rules with durable datasources |
| "MSE Governance and OSS Sentinel coexist without testing." | Autoconfiguration conflicts—especially `SentinelFeignAutoConfiguration`—break behavior |
| "Higher-cardinality metric labels are always better." | High cardinality bloats billing and collector load |
| "ARMS/SLS redact PII automatically." | Implement strict scrubbing, RBAC, and retention |
| "Seata rolls back remote HTTP/PSP side effects." | Distributed DB coordination excludes non-transactional external calls |
| "Zero 5xx means zero incidents." | Financial corruption or duplicate charges happen silently under HTTP 200 |

## 33. Production Readiness Checklist for Observability and Resiliency

**Architecture and Dependency Contracts**

- [ ] Both static and runtime dependency graphs exist and stay updated across deployments.
- [ ] Every edge documents an owner, criticality, timeout, retry policy, fallback contract, and cost.
- [ ] Hard, soft, conditional, and shared-fate dependencies (RDS, Nacos, NAT, Redis, MQ) are mapped.
- [ ] Business SLOs and error budgets rely on p99 histograms rather than raw averages.
- [ ] Synchronous fan-outs have capacity models and per-hop deadline propagation.
- [ ] Exactly one tier owns retries per path—no multi-tier stacked retries.
- [ ] Mutating operations carry `operationId`s, idempotency keys, ledgers, and reconciliation.
- [ ] Every fallback signals `degraded` status and never fakes financial or inventory success.

**Spring Cloud Alibaba, Sentinel, and MSE**

- [ ] Spring Boot, Spring Cloud, SCA, Nacos, and Sentinel versions match an official BOM.
- [ ] Nacos Config uses `spring.config.import` (2025.x) rather than legacy `bootstrap.yml`.
- [ ] Liveness probes stay independent of remote Nacos/RDS; readiness aligns with business rules.
- [ ] Sentinel Flow/Degrade/Param rules come from versioned Nacos/CI sources of truth with rollback plans.
- [ ] Effective rule loading is verified on startup and tested against Nacos outages.
- [ ] Breakers define `minRequestAmount`, windows, cooldowns, and HALF_OPEN probes.
- [ ] Bulkheads enforce bounded queues/permits with clear rejection metrics and valid fallbacks.
- [ ] Onboarded MSE apps eliminate conflicting OSS Sentinel Feign autoconfiguration.
- [ ] Traffic rules deploy via canaries gated by error, latency, and correctness checks.

**Telemetry and Security**

- [ ] ARMS agents / OTel SDKs are active with distinct app identities per Java Deployment.
- [ ] Trace context traverses gateway, HTTP, async pools, and MQ (with span links where appropriate).
- [ ] ARMS topology reconciles regularly against static dependency lists to spot uninstrumented hops.
- [ ] RED metrics track RPS/errors/p95/p99 by route, dependency, version, and AZ.
- [ ] USE metrics track JVM threads/GC, connection pools, ACK CPU/memory, and RDS saturation.
- [ ] Business metrics track duplicate payments, pending reconciliations, outbox age, and DLQ counts.
- [ ] SLS logs correlate via `traceId`/`spanId`/`requestId` with zero secrets, PII, or payment tokens.
- [ ] High-cardinality IDs (`orderId`, `userId`) stay out of metric tags.
- [ ] Retention, sampling, and billing are audited; Alert Management routes cleanly to on-call teams.
- [ ] Least-privilege RAM protects ARMS/MSE/SLS over private networks/TLS with access audits.

**Resiliency and Operations**

- [ ] Feign connect/read timeouts sit comfortably below overall request deadlines including RDS commits.
- [ ] Fault drills cover HTTP 429/503, network timeouts, slow RDS SQL, cache outages, and Nacos jitter.
- [ ] ACK startup/liveness/readiness probes prevent cascading restart storms.
- [ ] Graceful shutdown drains requests/MQ work and deregisters stale Nacos endpoints cleanly.
- [ ] RocketMQ consumer idempotency, ordering, retries, DLQs, lag, and replays are verified.
- [ ] Ambiguous PSP outcomes route to status lookups and `MANUAL_REVIEW` rather than blind re-charges.
- [ ] RDS session budgets span every Pod and service, guarding HPA limits.
- [ ] Runbooks provide read-only triage commands, ARMS/SLS correlation steps, and RCA timelines.
- [ ] Alerts catch SLO burn, dependency spikes, stuck OPEN circuits, pool waits, and business invariant breaks.
- [ ] Code, Nacos config, and governance rule rollbacks are rehearsed in staging.
- [ ] Labs enforce budget tags and cleanup, ensuring zero debug logs or fault toggles reach production.

## 34. Official Documentation and References

Links were verified through **November 2026**. Ahead of real implementations, re-verify **JDKs, Spring Cloud Alibaba BOMs, editions, Regions, agent versions, OpenFeign/Sentinel integrations, and billing**.

### Spring Cloud Alibaba, Nacos, and Sentinel

- [Spring Cloud Alibaba 2025.x Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot 3.5/4.0, Nacos, Sentinel, RocketMQ, Seata compatibility matrix.
- [SCA 2025.x Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — discovery/config and import behavior.
- [SCA 2025.x Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — `spring.config.import`, health indicators, and liveness caveats.
- [SCA 2025.x Sentinel Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/) — starter, `@SentinelResource`, `blockHandler`/`fallback`.
- [SCA 2025.x Sentinel Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/) — OpenFeign integration, dashboard, Nacos rule datasources.
- [Sentinel Flow Control](https://sentinelguard.io/en-us/docs/flow-control.html) — QPS/thread rules and control modes.
- [Sentinel Circuit Breaking](https://sentinelguard.io/en-us/docs/circuit-breaking.html) — slow-request/error-ratio/error-count rules and recovery.
- [Sentinel How to Use (GitHub Wiki)](https://github.com/alibaba/Sentinel/wiki/How-to-Use) — Java rules, exception/resource semantics.
- [Spring Cloud OpenFeign Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html) — client configs, timeouts, Feign capabilities.

### Alibaba Cloud ARMS, OpenTelemetry, and Monitoring

- [ARMS Application Monitoring overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/overview-9) — auto-instrumentation and service topologies.
- [ARMS Application Monitoring applications/features](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — provided services, dependencies, traces, JVM/SQL.
- [ARMS Application Topology](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application-topology) — runtime graphs and application metrics.
- [Install ARMS Java agent in ACK/ACS with ack-onepilot](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/install-arms-agent-for-java-applications-deployed-in-ack-and-acs) — labels, tokens/RAM, agent injection (09/2026).
- [Manually install ARMS Java agent](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/manually-install-arms-agent-for-java-applications) — ECS/manual agent onboarding.
- [ARMS custom OpenTelemetry instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications) — OTel spans and context (09/2026).
- [Import Java OTel traces into ARMS](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/use-opentelemetry-to-import-trace-data-from-java-applications) — Java agent/SDK/collector routing (10/2026).
- [ARMS end-to-end tracing best practices](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/alibaba-cloud-end-to-end-link-tracing-best-practices) — gateway/Java/DB/MQ trace propagation.
- [ARMS product overview and billing](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms) — Application Monitoring, OTel, Prometheus, SLS/Alert Management.

### Microservices Engine and Traffic Governance

- [MSE Microservices Governance](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/) — applications, microservice namespaces, central governance.
- [MSE Traffic Protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/) — flow control, isolation, circuit breakers.
- [MSE Circuit Breaking Rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1) — weak dependencies, OPEN/HALF_OPEN/CLOSED (08/2026).
- [MSE Isolation Rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1) — concurrent thread limits and edition prerequisites.
- [MSE Traffic Governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/) — graceful start/shutdown, zone affinity, canaries.
- [MSE onboard Java applications in ACK/ACS](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster) — agent onboarding and `SentinelFeignAutoConfiguration` conflicts.
- [MSE Microservices Namespace Management](https://www.alibabacloud.com/help/en/mse/user-guide/how-to-organize-microservices-on-mse) — separating governance rules by environment.
