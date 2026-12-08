# Chaos Testing and Dependency Failure Drills on Alibaba Cloud

## 1. Why Proactively Drill Failures?

In the `CLOUD_PROVIDERS_ALIBABA` module, learners build applications on **Alibaba Cloud** spanning accounts, **RAM** permissions, **VPC**, **ECS**, **OSS**, databases, **ACK** containers, serverless, and event integration. A Spring Boot application may run smoothly while every service is healthy, yet suffer a cascading outage simply because a call to RDS, OSS, Redis/Tair, or an external payment gateway stalls for a few seconds.

**Chaos testing** is the practice of verifying system behavior under deliberately induced, **controlled** failure conditions. **Chaos engineering** goes further: formulating hypotheses about stability, defining steady state, injecting bounded faults, measuring system behavior, and using findings to improve fault tolerance. The goal is never to cause real outages, but to gather evidence that protection controls actually work.

This lesson belongs to the **Reliability Design** chapter, directly addressing **"Chaos testing and dependency failure drills."** After completing it, learners will be able to:

1. Build a **dependency map** from Java APIs to RDS, OSS, Redis/Tair, queues, HTTP services, ACK/ECS, and VPC.
2. Formulate a **testable hypothesis** specifying steady-state metrics, fault rates, blast scope, and test duration.
3. Design safe fault injection at the **application stub/proxy** layer, and understand controlled expansion using **ChaosBlade**, **AHAS**, or **Cloud Assistant ECS fault drills**.
4. Configure **timeouts, retry budgets, circuit breakers, bulkheads, fallbacks, and idempotency** tailored to different dependency types.
5. Evaluate system health using **CloudMonitor, ARMS, SLS, traces**, alerts, saturation, and business metrics—not merely checking whether containers are running.
6. Execute **preflight, stop conditions, rollback, cleanup, and post-verification**, archiving results as repeatable reliability tests.

**Running context:** `order-api` runs on ACK alongside a Java worker on ECS. The API reads stock via HTTP `inventory-api`, writes orders to **ApsaraDB RDS MySQL**, stores invoices on **OSS**, caches via **Tair/Redis**, and publishes events through a queue. Each dependency carries distinct criticality, failure impacts, and recovery paths.

> **Safety principle:** all commands and configurations in this lesson are **instructional examples**, never authorization to touch production infrastructure. Inject faults strictly on resources owned or authorized by your team. Start with **mocks/stubs locally or in isolated staging**, with active monitoring and recovery plans; never drill kernel panics, wide network partitions, disk exhaustion, or real data deletion in production.

## 2. Distinguishing Chaos, Load, Failover Testing, and DR Drills

| Practice | Deliberate change | Question answered | What not to conclude |
| --- | --- | --- | --- |
| **Unit/integration fault test** | Mock HTTP returning 503, timeouts, exceptions | Do a single client/service's fallbacks and retries behave properly? | That real ACK/VPC/RDS infrastructure handles faults well |
| **Chaos testing** | Time-bounded fault injection into a narrow dependency/process/network scope | Does the system preserve expected functions under fault? | That every possible outage mode is covered |
| **Load/stress testing** | Increased request volume and resource pressure | How do capacity and latency behave under load? | That retries/fallbacks behave cleanly under specific faults |
| **Fault-tolerance/HA drill** | Controlled loss of an instance, Pod, or zone | Do replicas, health checks, and failovers operate? | That logical data loss can be recovered |
| **Disaster recovery drill** | Simulating cluster/region loss or backup restores | Actual RTO/RPO and end-to-end recovery | That Pod self-restarts equal complete DR |
| **Security exercise** | Testing anomaly detection/response | Do detection and incident response work? | That approval gates can be skipped during fault injection |

A strong chaos test always specifies **a hypothesis, measurable steady state, blast-radius constraints, and a recovery plan**. Running `kubectl delete pod` and watching a replacement spawn is insufficient if you don't check user errors, dropped requests, duplicate queues, and alert delivery.

### 2.1. Follow Two Sequential Testing Tiers

1. **Application tier:** use fakes, stubs, service virtualization, or dedicated lab-scoped proxies. Inject HTTP 5xx, latency, connection resets, malformed responses, and stale data. Low risk and fast to iterate.
2. **Infrastructure tier:** once baselines, namespace/admission isolation, and permissions exist, test Pod restarts, node/resource contention, or network faults in staging. Tools affecting kernels/runtimes require strict safeguards.

Increase realism gradually only after proving stop conditions and recovery paths. Never jump straight into multi-region or destructive resource drills in automated chaos schedules.

## 3. Mapping Dependencies and Business Impact

### 3.1. Hypothetical System Diagram

```mermaid
flowchart LR
    U["Client / ALB"] --> API["order-api (Spring Boot on ACK)"]
    API --> INV["inventory-api over HTTP"]
    API --> DB["RDS MySQL - order store"]
    API --> CACHE["Tair / Redis - cache"]
    API --> OSS["OSS - invoice files"]
    API --> MQ["Queue / event service"]
    MQ --> WORK["Java worker on ECS"]
    WORK --> EXT["Payment / email provider"]
    API -.-> OBS["ARMS / SLS / CloudMonitor"]
    WORK -.-> OBS
    INV -.-> OBS
```

An `inventory-api` stall can pin API threads until timeout; without client timeouts, threads exhaust. Unbounded retries pile load onto the broken dependency. Lost RDS connectivity blocks order commits. OSS 503s block invoice generation **yet shouldn't necessarily block listing existing orders**.

### 3.2. Critical vs. Optional Dependencies

| Dependency | Business classification | Failure example | Safety policy |
| --- | --- | --- | --- |
| **RDS MySQL – order creation** | Critical, authoritative write | DB connection timeout | **Fail closed** on order writes; never return "created" without verified commit |
| **Inventory HTTP – stock check** | Critical at checkout, optional on display | 503 or high latency | Show **UNKNOWN** in UI; never assume in-stock or finalize orders unverified |
| **Redis/Tair – catalog cache** | Optional / read optimization | Cache unavailable | Cache miss → rate-limited origin read; prevent cache stampede |
| **OSS – invoice upload** | Async-capable if business permits | Upload 5xx/timeout | Idempotent outbox/job retries; expose `PENDING` status, never claim file exists |
| **Queue/Event service** | Critical for async delivery per contract | Publish timeout, broker down | Transactional outbox, idempotent consumer, monitor DLQ and backlog |
| **Payment provider** | Critical external side effect | Client timeout after charge call | Never blindly retry POST; query payment status via idempotency key |
| **SLS/monitoring** | Observability dependency | Agent/endpoint failure | Don't block business requests over brief log lag; alert separately on blind spots |
| **ACR** | Deploy/scale dependency | `ImagePullBackOff` | Running Pods continue serving; new rollouts/scale-outs break |

**Not every dependency warrants a fake-data fallback.** For read-only UIs, "status unknown" may be valid; faking success on payments or order creation is a severe data-integrity bug.

### 3.3. Defining Specific Failure Modes

In checklists, specify exact fault modes rather than vague notes like "RDS fails":

- **Latency:** +100–1,500 ms or exceeding client deadlines.
- **Errors:** HTTP 429, 500, 503; SQL transient connection timeouts; OSS 5xx.
- **Availability:** connection refused, DNS failures, TLS handshake failures, broker unavailable.
- **Partial availability:** 10% errors on one instance, single AZ lost, specific shard slow.
- **Stale data:** stale cache entries, replica lag.
- **Resource exhaustion:** saturated thread/connection pools, CPU throttling, stalled disk/IO.
- **Data consistency:** server committed while client timed out; duplicate event delivery.

Each failure mode needs its own hypothesis. For instance, HTTP 503 is far easier to spot than a hung socket without timeouts; test individual fault modes before combining them.

## 4. Formulating Hypotheses and Steady-State Metrics

### 4.1. Example Testable Hypothesis

Hypothesis for `inventory-api`:

> **When 20% of staging-canary stock checks receive HTTP 503 for 3 minutes, `order-api` continues serving the order-list page with ≥99% success rate and p95 < 400 ms; stock confirmation steps must explicitly return an "unknown" status, prevent overselling, and avoid exhausting connection pools.**

Assuming thresholds derive from **lab environment** baselines rather than universal SLAs, a solid hypothesis defines:

1. **Target:** specific endpoint/dependency, deployment, namespace, and canary cohort.
2. **Steady state:** pre-fault SLIs, measurement window, and minimum baseline traffic.
3. **Fault model:** fault type, percentage, delay, duration, and injection technique.
4. **Expected behavior:** which APIs stay up vs. fail fast cleanly.
5. **Guardrails:** abort thresholds, max duration, authorized stoppers, and rollback steps.
6. **Telemetry:** metrics/logs/traces, alert targets, correlation IDs.
7. **Recovery:** halt fault, wait for circuit breaker half-open recovery, verify.
8. **Evidence:** before/during/after comparison table and PASS/FAIL/INCONCLUSIVE verdict.

### 4.2. Selecting SLIs and Error Budgets

| SLI | How measured | Illustrative lab target |
| --- | --- | --- |
| Read endpoint availability | Contract-valid HTTP responses / total valid requests | ≥ 99% over 3-min active traffic window |
| Business write error rate | Corrupt/duplicate/unsettled orders / total test orders | **0 data corruption errors** in test |
| Latency p95/p99 | Percentile latency from ARMS/PTS/metrics or clients | Read p95 ≤ 400 ms per baseline |
| Retry amplification | Total downstream attempts / original user requests | ≤ 2 attempts/request on read-only test calls |
| In-flight requests | Requests/connections awaiting dependency | Remains within pool bounds |
| Circuit breaker state | CLOSED, OPEN, HALF_OPEN, and rejected counts | Trips OPEN on breach; heals when healthy |
| Saturation | CPU, heap, thread pools, HikariCP connections, queues | No sustained exhaustion or spillover |
| Alert latency | Time from qualifying fault until right owner paged | ≤ defined on-call target |
| Recovery time | From stopping injection until SLIs normalize | E.g. ≤ 2 min in staging |

An **SLO** might be "99.9% valid requests over a month," with an **error budget** for permitted misses. A 3-minute chaos window cannot prove monthly SLOs, yet validates resilience under specific faults. Never relax p95 targets artificially just to make a test "look green"—benchmark first.

### 4.3. Capturing a Real Pre-Injection Baseline

Run a steady workload over a sufficient window in staging:

```text
Baseline window: 10 minutes
Traffic: 50 requests/second via test client (example)
Read order success rate: 99.95%
Read order p95: 160 ms
Inventory calls: 1 request per user request
DB pool active connections: 8/30
Memory/CPU: stable within bounds
Alerts: zero error alerts

Simulated baseline values illustrating format,
not actual measurements from Alibaba Cloud.
```

Keep **workload, dataset, image digests, config revisions, and timing** steady during tests so fault effects can be isolated cleanly. Concurrent HPA scaling, DB migrations, or flaky staging networks invalidate conclusions.

## 5. Preflight and Blast-Radius Controls

### 5.1. Mandatory Pre-Injection Checklist

- **Environment:** start locally or in staging; double-check resource IDs, RAM account, region, ACK cluster, and namespace. Never touch `kube-system` or shared production nodes.
- **Scope:** restrict to 1 Pod/canary label, 1 test-only dependency, or requests bearing a specific header—never target wildcard IPs/Pods/users.
- **Data:** use sandbox accounts and synthetic data; never inject faults into real payments, production DBs, or customer objects.
- **Bounds:** enforce max duration, fault ratio, concurrency caps, and a *hard stop* timeout/abort.
- **Fallback:** verify cleanup scripts/commands beforehand, ensuring stop controls don't depend on the faulted network path.
- **Visibility:** confirm live dashboards, ARMS/SLS/CloudMonitor feeds, and on-call acknowledgment.
- **Approval:** ticket, service/dependency owners, safety officer, and designated stop operator.
- **Deployment freeze:** avoid overlapping release, backup, or maintenance windows; hold images and schemas steady during measurements.
- **Rollback:** know exact manifest/network/rule/process reverts—never assume "faults just fade away."
- **Early abort:** halt immediately if impact leaks beyond the cohort, data invariants break, unexpected 5xx surge, or telemetry drops.

### 5.2. Explicit Stop Conditions

**Illustrative training thresholds** (calibrate to real baselines and SLOs):

| Condition | Abort threshold | Why |
| --- | --- | --- |
| Out-of-scope endpoint error rate | > 2% over 60 s with adequate samples | Prevent cascade to unrelated workloads |
| Key endpoint p95 latency | > 800 ms over 60 s | Catch cascading latency early |
| HikariCP active/maximum | > 90% over 30 s | Prevent DB pool starvation |
| Queue backlog | > 2× baseline and rising | Prevent unrecoverable backlog buildup |
| Duplicate orders/payments | **Any confirmed occurrence** | Immediate stop due to data-integrity breach |
| Metrics/alerts unreadable | Telemetry blind > 30 s | Never fly blind during fault injection |
| Any production traffic impacted | > 0 confirmed out-of-scope requests | Immediate stop if lab isolation leaked |
| Injection duration | Max 3 minutes | Time-bound blast radius |

**Stop conditions are not passive alerts.** Maintain authorized abort controls reachable via an out-of-band path even if the fault cuts network traffic under test.

## 6. Chaos Engineering Tools on Alibaba Cloud

### 6.1. Tool Matrix

| Tool | Best-suited fault layer | Strengths | Prerequisites/limitations |
| --- | --- | --- | --- |
| **Mocks/stubs/WireMock/MockServer** | HTTP 4xx/5xx, delayed responses, malformed payloads | Cheap, isolated, CI-friendly | Does not test real cloud networking |
| **Staging fault proxies** (e.g. Toxiproxy) | Per-connection latency, resets, TCP timeouts | Tests real client timeouts/pools better than stubs | Must ensure apps route strictly to test proxy |
| **Open-source ChaosBlade** | Pod/container/node/network/CPU/IO/JVM per executor | CLI/Operator and rich fault catalog | Requires elevated privileges, ACK/runtime compatibility, narrow selectors |
| **AHAS Chaos Engineering** | Agent/probe drills, topology, orchestration where available | Console-integrated ECS/ACK workflow | Verify current product status, edition, region, enabled modules |
| **ECS Cloud Assistant fault drills** | CPU, memory, network, process, disk, instance | Official ECS plugin/sandbox scenarios | Can cause downtime; never run on ECS with important data |
| **Kubernetes/ACK primitives** | Replica loss, scheduling, drain/canary | Built-in, visible via Kubernetes Events | Covers limited fault types; mistakes impact cluster |
| **PTS/load generators** | Steady background load and latency measurement | Measures latency/throughput under fault | Requires pairing with fault tools to break dependencies |
| **ARMS/SLS/CloudMonitor** | Observability and alerting | Captures before/during/after evidence | Does not inject faults or validate business rules |

**AHAS note:** documentation still describes **Chaos Engineering** and ECS/ACK probes, though several legacy AHAS modules were migrated or retired. Never assume every historical AHAS, Sentinel, or traffic-protection module sits in the same UI. Verify current docs, console availability, and account/region eligibility; use MSE/Microservices Governance for migrated capabilities where appropriate.

### 6.2. ECS Cloud Assistant Fault Drills

Alibaba Cloud ECS documentation updated 2026 covers **Cloud Assistant** plugins executing scenarios like high CPU, OOM, packet loss, latency, IO load, and downtime. Plugins expose **inject** and **recover** actions, conceptually:

```text
# Plugin interface illustration; NOT a runnable command to execute verbatim.
CloudAssistantFaultPlugin(
  target = one-authorized-disposable-ECS,
  scenario = "network-latency" or "high-cpu",
  action = "inject",
  bounded_params = reviewed-test-values
)

CloudAssistantFaultPlugin(
  target = same-ECS,
  action = "recover"
)
```

Docs for the `ecsgo-scarlet` plugin explicitly warn **never run on production or machines holding important data**. Some kernel-panic drills reboot hosts and are **unsuitable** for introductory labs. For ECS drills, use **disposable instances**, isolated backups/networks, verify Cloud Assistant health, and follow exact parameters/recovery commands for your installed **plugin version**.

### 6.3. ChaosBlade on ACK

ChaosBlade / ChaosBlade Operator injects faults across Nodes, Pods, Containers, Network, Processes, CPU, Memory, or Disk. Certain Kubernetes scenarios mutate PodSpecs, DNS, or resource limits and can hit multiple Pods if selectors are broad. Check:

1. Isolated staging cluster/namespace and compatible Kubernetes/runtime versions.
2. Operator/CRD and executors installed per **version-pinned** project instructions.
3. Least-privilege RBAC and admission policies blocking system namespaces.
4. Reviewed label selectors and exact target Pods/Deployments.
5. Experiment TTLs, status queries, **destroy/recover** steps, and Kubernetes verification checks.
6. API server reachability and abort controls outside the failure scope.

Never run `blade create` targeting production nodes—network/DNS/disk faults can hit unrelated workloads. Introductory labs work cleanly with mocks/test proxies and **do not require** installing ChaosBlade.

## 7. Designing a Reviewable Experiment Manifest

For internal automation, experiment metadata can be standardized. **This is a custom team schema**, not an official AHAS or ChaosBlade CRD/API:

```yaml
apiVersion: training.example/v1
kind: ChaosExperimentPlan
metadata:
  name: inventory-503-canary
  owner: order-platform
  ticket: "CHAOS-LAB-007"
spec:
  environment: staging
  account: "sandbox-only"
  region: ap-southeast-1
  target:
    service: inventory-api
    namespace: order-staging
    cohortHeader: "X-Chaos-Lab: inventory-503-007"
  hypothesis: "Read API remains available; inventory is UNKNOWN"
  steadyState:
    requestRateRps: 50
    readSuccessRateMinimum: 0.99
    readP95MsMaximum: 400
  fault:
    type: http-503
    ratio: 0.20
    maxDurationSeconds: 180
  abortConditions:
    unrelatedEndpointErrorRateMaximum: 0.02
    paymentDuplicateCountMaximum: 0
    lostTelemetrySecondsMaximum: 30
  evidence:
    - application-metrics
    - arms-traces
    - structured-logs
    - business-consistency-report
  cleanup:
    method: "disable-fault-on-test-stub"
    owner: "sre-oncall"
```

This schema requires a dedicated validator before automation. A YAML field under `metadata` **does not enforce blast radius on its own**; injectors, admission controllers, networking, and IAM permissions must enforce real bounds. `arms-traces` is an illustrative evidence tag, not an ARMS API identifier.

### 7.1. Experiment Review Gate

Every experiment PR should verify:

- Target sits strictly in a **sandbox/staging namespace** without cross-account/cross-region wildcards.
- Fault carries a short TTL and tested cleanup steps.
- **Steady-state metrics**, minimum sample sizes, and abort conditions are specified.
- Owner and on-call responder are confirmed available.
- Out-of-scope data, PII, live payments, and production RDS writes are protected.
- Telemetry distinguishes **loss of observability** from "zero errors."
- Config rollback steps post-experiment are clear.

## 8. Application Resilience Layer: Timeouts, Retries, Circuit Breakers, Bulkheads, and Fallbacks

### 8.1. Which Control Solves Which Fault?

| Control | Purpose | Common pitfall |
| --- | --- | --- |
| **Timeout/deadline** | Stop hung dependencies from draining request threads | Setting gateway timeouts while leaving HTTP clients unbounded |
| **Bounded retries** | Recover transient 5xx/network blips | Retrying non-idempotent POSTs or stacking multi-layer retries into storms |
| **Exponential backoff + jitter** | Space attempts and avoid synchronized waves | Every client retrying after exactly 1 second |
| **Circuit breaker** | Open circuit to fail fast when error/slow ratios spike | Returning fake success fallbacks or using tiny sample windows |
| **Bulkhead** | Cap concurrency and isolate pools | Letting one broken dependency drain shared thread pools |
| **Rate limiter** | Cap upstream/downstream traffic within budgets | Setting limits below normal demand and delaying all users |
| **Fallback/graceful degradation** | Keep non-critical UX alive in constrained mode | Using stale data for payment or inventory commitments |
| **Outbox/idempotency** | Prevent duplicate side effects on retry/replay | Assuming HTTP timeout means the server never committed |
| **Load shedding/backpressure** | Shed excess load before cascading | Queuing infinitely until memory/queues blow up |

A **3-layer** call chain where each layer retries 3 times can hit **27 attempts** at the leaf backend—hence enforcing **end-to-end retry budgets** rather than local retry counts.

### 8.2. Deadline Budgeting

Example targeting a **1,000 ms** client response:

```text
Gateway total deadline           = 1000 ms
Request validation/auth          = 100 ms
Inventory HTTP client timeout    = 300 ms
RDS operation reserve            = 350 ms
Serialization/queue margin       = 150 ms
Remaining buffer                 = 100 ms

A second 300 ms retry no longer fits once most of the deadline is spent.
```

This illustrates time budgeting rather than live measurement. With **parallel calls**, elapsed time isn't simply the sum of branches; propagate **remaining deadline** from request context, check connection-acquire timeouts, and prevent thread pool queueing.

### 8.3. Method-Specific Retry Rules

- `GET /inventory/{sku}` (read-only): may retry **once** on transient faults if truly idempotent and free of side effects.
- `POST /payments`: retry only if the provider supports **idempotency keys** and contractual status checks; timeouts never prove a charge didn't occur.
- `PUT OSS object`: verify ETags/versions/checksums, request idempotency, and multipart session state rather than blindly re-uploading duplicates.
- `INSERT order`: if the client times out post-commit, look up the order by request ID/idempotency key before inserting again.
- Queue publishes: include event IDs and consumer-side deduplication.

## 9. Spring Boot 3 + Resilience4j: Protecting an HTTP Dependency

### 9.1. Dependency Setup

In Java 21 + Spring Boot 3, use a compatible **Resilience4j** version aligned with your project's BOM:

```xml
<!-- Illustrative dependencies; versions/BOM managed at project level. -->
<dependencies>
  <dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-spring-boot3</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
</dependencies>
```

Pick a `resilience4j-spring-boot3` release matching Spring Boot 3 via `dependencyManagement`. For **WebFlux/Reactor**, include `resilience4j-reactor` and follow reactive rules; the sample below targets **blocking Spring MVC**.

### 9.2. Per-Dependency Configuration

Example `application.yaml`:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 350ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        registerHealthIndicator: false
  retry:
    instances:
      inventoryRead:
        maxAttempts: 2
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - java.io.IOException
          - org.springframework.web.client.ResourceAccessException
  bulkhead:
    instances:
      inventoryRead:
        maxConcurrentCalls: 12
        maxWaitDuration: 0ms

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

Thresholds are staging examples requiring workload tuning. **Never expose Actuator metrics to the public Internet unauthenticated.** `registerHealthIndicator: false` keeps an OPEN circuit breaker from failing Kubernetes liveness probes—restarting Pods on upstream outages worsens cascades.

**Configure HTTP client timeouts separately.** `CircuitBreaker` and `Bulkhead` do not enforce socket/read timeouts. For synchronous blocking I/O, avoid slapping on `TimeLimiter` expecting it to interrupt blocked sockets; set connect/read/response timeouts directly on `RestClient` / the HTTP client.

### 9.3. Java Code: Read Fallback Without Faking Orders

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryReadClient {
    private final RestClient restClient;

    public InventoryReadClient(RestClient.Builder builder) {
        // Base URL must point to the staging inventory stub
        // or authorized inventory service in production.
        this.restClient = builder
            .baseUrl("http://inventory-api.order-staging.svc.cluster.local")
            .build();
    }

    public enum Availability { AVAILABLE, UNAVAILABLE, UNKNOWN }

    public record InventoryView(String sku, Availability availability) {}

    @Retry(name = "inventoryRead")
    @CircuitBreaker(name = "inventoryRead", fallbackMethod = "fallback")
    @Bulkhead(name = "inventoryRead")
    public InventoryView getForDisplay(String sku) {
        // Strictly for display reads; RestClient must also configure
        // connect/read timeouts externally.
        return restClient.get()
            .uri("/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryView.class);
    }

    private InventoryView fallback(String sku, Throwable error) {
        // Never treat UNKNOWN as AVAILABLE when confirming an order.
        return new InventoryView(sku, Availability.UNKNOWN);
    }
}
```

**Example limitations:** the URL targets a **staging namespace** strictly for lab use; production should pull from properties/Service Discovery/HTTPS. This compiles with RestClient and dependencies present, though socket timeouts and refined exception handling are omitted. `fallback` currently catches any `Throwable`—production should restrict caught exceptions to preserve visibility into malformed payloads or bugs and log bounded telemetry. **Never use `UNKNOWN` to approve checkout**; this snippet is strictly for read-only display.

### 9.4. Pitfall: Annotation Ordering and Retry Counting

Resilience4j applies aspect ordering by configuration/version; stacking `@Retry`, `@CircuitBreaker`, and `@Bulkhead` **does not automatically enforce your desired execution order**. Depending on order, the breaker may count every attempt vs. each logical call, or fallback may fire before retries run. Measure in practice:

- How many downstream attempts fire per user request?
- Are 503s/timeouts recorded by the breaker or swallowed by fallback?
- Does OPEN trip after `minimumNumberOfCalls` as expected?
- Does the bulkhead reject cleanly at concurrency cap?
- When healthy again, does HALF_OPEN probe and transition back to CLOSED?

When strict ordering is critical, prefer **functional decoration** over annotations or verify explicit aspect-order settings per docs—never trust YAML alone.

## 10. Experiment 1: Inventory HTTP Errors and Latency

### 10.1. Designing a Safe Test

**Target:** `inventory-api` is a **dedicated stub in staging**; staging `order-api` points to this stub rather than real services. The injector modifies **stub** behavior solely for requests carrying `X-Chaos-Lab`, leaving all other traffic untouched.

Steps:

1. Verify namespaces, endpoints, and client configs so real dependencies have no DNS/route changes.
2. Drive steady `GET /orders` and `GET /inventory` traffic for 10 minutes to record a baseline.
3. Confirm the staging stub serves normal responses to requests lacking the test header.
4. For **3 minutes**, have the stub return 503 on 20% of lab-cohort calls; then test a fixed 1,200 ms delay exceeding the 300 ms timeout.
5. Watch API p95, retry counts, circuit state, HikariCP/HTTP pools, and error logs.
6. End by **disabling stub test mode**; confirm traffic returns to baseline and circuits close.
7. Archive request counts, retries/failures, alerts, recovery time, and verdict against the hypothesis.

```mermaid
sequenceDiagram
    autonumber
    participant C as Test client
    participant A as order-api staging
    participant I as inventory-api test stub
    participant O as ARMS/SLS
    C->>A: GET /inventory/SKU-1 (X-Chaos-Lab)
    A->>I: GET /inventory/SKU-1
    I-->>A: 503 or delay exceeding timeout
    A->>O: retry/circuit-breaker metrics & traces
    A-->>C: UNKNOWN (display only)
    Note over A,I: After TTL, stub returns to healthy state
    C->>A: GET /inventory/SKU-1
    A->>I: GET /inventory/SKU-1
    I-->>A: 200 with real availability
    A-->>C: Dependency result
```

### 10.2. Expected PASS/FAIL Outcomes

**PASS when:**

- Read APIs return `UNKNOWN` or contract-approved degraded payloads **without hanging indefinitely**.
- Zero orders or payments succeed based on unverified stock.
- Retries stay within budget without amplification storms.
- Circuit breakers transition cleanly at sample thresholds and bulkheads cap concurrency.
- Recovery returns circuits to CLOSED automatically without restarting Pods.
- Alerts and dashboards surface the fault within target latency without leaking secrets.

**FAIL when:** request threads exhaust, 5xx spills onto unrelated endpoints, timeouts fail to fire, order state corrupts, circuits stay stuck OPEN post-recovery, or telemetry is missing.

**INCONCLUSIVE when:** traffic volume is too low to trip breakers, metrics drop, test headers miss the stub, or the injector fails to inject faults. Never mark "PASS" just because no errors were visible.

## 11. Experiment 2: Slow RDS/MySQL or Exhausted Connection Pools

### 11.1. Why This Differs From HTTP 503s

Slow RDS queries hold **DB connections**; concurrent load triggers pool starvation even at low app CPU. Retrying transactions without understanding commit semantics creates duplicates or worsens deadlocks.

Never throttle production RDS or lock huge tables to "test." In staging, use:

- **Fake repositories / JDBC proxies** throwing `SQLTransientConnectionException` or simulating connection drops.
- Small datasets with controlled slow queries inside a **dedicated staging DB**.
- Isolated test containers / local MySQL instances for integration suites.
- Strict concurrency and duration caps so shared resources stay safe.

### 11.2. Hypothesis

> When a subset of staging RDS stock queries exceed 300 ms, `order-api` enforces query timeouts and pool limits and returns clear business errors. DB-free endpoints like `GET /health/readiness` remain responsive within bounds, and zero transactions report success without confirmed commits.

**Observe:** HikariCP active/idle/pending counts, connection acquire timeouts, JDBC latencies, RDS QPS/CPU/IOPS, safe thread dumps, HTTP p95, rollback counts, and dependency alerts—never judge solely by `pod Ready=TRUE`.

### 11.3. Expected Behavior

- Proper **connection timeouts**, query/read timeouts, and bounded pool sizes/queues.
- Retries never open unbounded extra connections.
- Unhealthy dependencies **fail fast** with client-retryable read errors where contracted.
- Writes evaluate **commit outcomes** prior to retrying via idempotency keys and unique constraints.
- Once faults clear, pools recover and latencies return to baseline without endlessly scaling ECS/ACK replicas.
- Results document **whether backup/PITR is needed**—connection timeouts rarely require DB restores unless corruption occurred.

## 12. Experiment 3: OSS 503s or Upload Timeouts

### 12.1. Distinguishing Downloads vs. Uploads

| Operation | Simulated fault | What to prove |
| --- | --- | --- |
| `GET Object` | 503/throttling/latency | Bounded retries, clear read failure status, unrelated APIs unaffected |
| `PUT Object` | Client timeout after upload may have succeeded | Verify object/version/checksum before re-uploading |
| Multipart upload | Single part failure | Idempotent SDK part retries; abort stale multipart uploads per policy |
| `List Objects` | API throttled | Pagination, backoff, avoid repeatedly listing entire buckets |
| OSS credentials/KMS denied | 403/`AccessDenied` | Zero infinite 403 retries; check RAM/KMS and halt safely |

Where invoicing can run **asynchronously**, commit the order with status `INVOICE_PENDING`, enqueue outbox work, retry boundedly, and route failures to DLQ. **Never return a successful file URL** before confirming the object exists.

### 12.2. Lab Scenario

1. Use a **fake OSS adapter** in integration tests or a synthetic staging bucket—never alter production bucket policies.
2. Inject 503 on 20% of `GET`s and client upload timeouts on select `PUT`s inside the adapter.
3. Verify SDK `RetryPolicy`, attempt counts, and file metrics.
4. Cross-check **version ID/ETag/checksum** against DB metadata for every object.
5. Confirm zero duplicate objects per business ID and zero orphaned multipart uploads left uncleaned.
6. Disable faults, run reconciliation, and verify **exactly one logical invoice** exists.

**Do not confuse ETags with full checksums in all cases**, especially for multipart uploads; verify checksum mechanisms supported by OSS and your SDK.

## 13. Experiment 4: Tair/Redis Cache Unavailable or Stale

### 13.1. Cache Outages Can Overload Databases

When Redis/Tair drops, apps often fall back to RDS. If **1,000 req/s** simultaneously query the same missing key, RDS absorbs unanticipated load, cascading into failure. Guard **DB fallbacks** with:

- **Per-key request coalescing / single-flight** or concurrency caps.
- Rate limiting and TTL jitter to blunt cache stampedes.
- Dedicated bulkheads isolating DB fallback reads.
- Pre-measured RDS pool, QPS, and p95 capacity before enabling fallbacks broadly.
- Stale cache serving **only** for non-financial/non-transactional data with an explicitly declared max age.

### 13.2. Lab Exercise

- Inject connection refused/timeouts into a **test Redis endpoint** or fake `CacheRepository` in staging.
- Hold catalog endpoint traffic steady; monitor cache hit/miss ratios, RDS QPS, and request latency.
- Confirm the cache circuit breaker trips OPEN without draining RDS pools.
- Restore cache, verify clean reconnection, cache warm-up, and no serving of expired stale entries.

**Never run `FLUSHALL`, purge live Tair/Redis data, or shut down instances** just to simulate faults—destructive data testing isn't required to validate basic fault tolerance.

## 14. Experiment 5: Queue/Event Timeouts and Duplicate Delivery

### 14.1. Real-World Failure Cases

- Producer publishes successfully yet **misses the ACK**, risking retries and duplicates.
- Consumer commits its business transaction then crashes **before ACKing**, triggering redelivery.
- Broker goes unreachable, backlogs climb, and ECS/ACK workers restart.
- DLQs overflow or retry delays are tuned too tight.
- Message ordering shifts across partitions/consumer groups depending on service and mode.

### 14.2. Data Integrity Hypothesis

> Even if an `order.created` event is delivered twice, the system produces **one** business effect (one shipment record, one payment), and within 2 minutes of the simulated broker recovering, backlogs drain back to baseline within budget.

A sample consumer enforces **idempotency keys** and transactional/unique constraints:

```text
receive(event):
    require event.id and event.business_key
    begin transaction
      if processed_events contains event.id:
          commit no-op
          ack message
          return
      perform business operation with unique business_key constraint
      record processed_events(event.id)
    commit transaction
    ack message

If commit finishes yet ACK fails, redelivery hits
processed_events/unique constraints and prevents duplicate impact.
```

This is pseudocode: commit/ACK ordering must align with your broker and consumer; external calls (payments/emails) need partner idempotency keys or separate status checks. Never claim **exactly-once business semantics** simply because a broker advertises transport-level features.

### 14.3. Metrics to Collect

**Publish successes/timeouts, consumer lag, DLQ depth, retries, processing age, duplicate suppressions, error budgets, and business reconciliation.** Once faults clear, backlogs may take minutes to drain—stopping the injector **does not mean service has fully recovered**.

## 15. Experiment 6: Losing a Pod or ECS Worker

### 15.1. Purpose

Unlike HTTP dependency faults, testing replica loss checks whether **high availability, scheduling, readiness, PDBs, anti-affinity, node capacity, and SLB/ALB health checks** work as designed.

**Low-risk scenario:** in an isolated ACK staging cluster, pick a deployment with ≥2 Pods and spare capacity. Using authorized chaos tooling, disrupt **one canary Pod** for a bounded duration without deleting namespaces or touching control-plane nodes.

### 15.2. Safe Inspection Commands

```bash
# Read-only commands in staging with verified kubeconfig context.
kubectl config current-context
kubectl get pods -n order-staging -l app=order-api -o wide
kubectl get deployment -n order-staging order-api
kubectl get poddisruptionbudgets -n order-staging
kubectl get events -n order-staging --sort-by=.lastTimestamp
kubectl top pods -n order-staging
```

Execute fault/termination actions strictly via **ChaosBlade/AHAS or approved methods** with exact selectors, TTLs, and verified recovery. **PodDisruptionBudgets** govern voluntary disruptions via the Kubernetes Eviction API—**they never prevent direct Pod deletes, process crashes, or node deaths**. Never mistake Pod count alone for cross-AZ spread.

### 15.3. Verification

1. ALB/SLB stops routing requests to unready Pods.
2. Minimum healthy endpoints needed for SLO remain active.
3. Scheduler spawns replacement Pods, pulls images cleanly from ACR, and retains valid ServiceAccounts/Secrets.
4. In-flight requests honor timeouts/termination grace without duplicating data.
5. Workers resume cleanly via checkpoints/idempotency upon restart.
6. Record 5xx, p95, HPA activity, alerts, and recovery times.

Alibaba Cloud classifies modifying network/kernel/CSI/SLB-managed resources on ACK as **high-risk operations**. Never use them in introductory labs even with `cluster-admin` privileges.

## 16. Observability and Before–During–After Evidence

### 16.1. Three-Perspective Dashboard

**User experience (RED):** requests, errors, durations by endpoint and cohort. **Resources (USE):** utilization, saturation, and errors for CPU, memory, pools, and networking. **Business:** committed orders, confirmed payments, issued invoices, suppressed duplicates, and queue lag.

On Alibaba Cloud combine:

- **ARMS Application Monitoring:** dependency topologies, JVM stats, HTTP/RPC latencies, errors, traces, and dependency call metrics once instrumented.
- **CloudMonitor:** ECS CPU/memory/disk/network, ALB/SLB/RDS/OSS metrics and product alarms.
- **Simple Log Service (SLS):** structured JSON logs holding `trace_id`, `fault_experiment_id`, `service`, and `environment` (never log tokens or PII).
- **PTS or test clients:** steady load generation and per-cohort p95/p99 and error breakdowns.
- **Kubernetes:** Events, Pod readiness, rollouts, autoscaling, resource pressure, restart counts.
- **Application data:** row counts/idempotency ledgers, payment confirmations, OSS checksums, and DLQs.

### 16.2. Correlation IDs and Timelines

**Simulated** log sample:

```json
{
  "timestamp": "2026-11-29T07:31:04.000Z",
  "service": "order-api",
  "environment": "staging",
  "trace_id": "f7ce32fb5d144a10b7b3a02771c1a983",
  "experiment_id": "CHAOS-LAB-007",
  "dependency": "inventory-api",
  "operation": "readStock",
  "outcome": "fallback_unknown",
  "attempts": 2,
  "duration_ms": 315,
  "circuit_state": "OPEN",
  "message": "Inventory unavailable, read-only fallback applied"
}
```

Log **exact injector start/stop timestamps**, Git commits/image digests, test cohorts, injected faults, and **telemetry scrape lag**. ARMS aggregates on intervals—faults lasting only a few seconds can vanish in dashboards. Size experiment windows and query ranges accordingly.

### 16.3. Simulated Comparison Table

| SLI | Pre-fault | During fault | Post-fault | Verdict |
| --- | ---: | ---: | ---: | --- |
| Read API success | 99.95% | 99.4% | 99.96% | PASS if meeting 99% bar |
| Read API p95 | 160 ms | 340 ms | 165 ms | PASS if under 400 ms |
| Inventory downstream failure | 0% | 20% | 0% | Confirms injection took effect |
| Retry attempts/request | 1.0 | 1.18 | 1.0 | PASS if within retry budget |
| DB pool max saturation | 27% | 41% | 28% | Zero cascading exhaustion |
| Duplicate payments/orders | 0 | 0 | 0 | Integrity preserved |
| Time to recover | — | — | 48 seconds | PASS if under 2 minutes |

This table **merely illustrates reporting format**, not live system output. **Missing alerts** when alerts should have fired is **a defect to fix**, never a sign of success.

## 17. Executing a Controlled Chaos Drill

### 17.1. Timeline Runbook

```mermaid
flowchart TD
    R["Review hypothesis, blast radius, and ticket"] --> B["Baseline: traffic + metrics + service health"]
    B --> G{"Guardrails, rollback, on-call ready?"}
    G -->|No| STOP["Do not inject; complete preflight"]
    G -->|Yes| INJ["Inject fault in staging/canary, short TTL"]
    INJ --> WATCH["Watch SLIs, alerts, data, dependencies"]
    WATCH --> AB{"Abort condition hit?"}
    AB -->|Yes| REC["Stop immediately, recover injector, log evidence"]
    AB -->|No| END{"TTL expired?"}
    END -->|No| WATCH
    END -->|Yes| REC
    REC --> VERIFY["Verify circuits/pools/queues/data + SLOs"]
    VERIFY --> POST["Review hypothesis; file remediation tickets"]
```

**Phase 0 – Approval:** scope, owner, test environment, stop operator, SLOs, and deadlines.

**Phase 1 – Baseline:** confirm healthy dependencies, steady load, pinned image digests/Git SHAs, sandbox data, active dashboards/alerts, and on-call contacts.

**Phase 2 – Fault injection:** enable TTL-bounded faults via stub/proxy and log experiment ID. Inject one fault type on one cohort for initial runs—never turn drills into chaotic unmeasured clicking.

**Phase 3 – Observe:** watch user-facing SLIs, saturation, downstream attempts, idempotency/replays, and blast radius. Confirm faults actually fired; if not, mark **INCONCLUSIVE**.

**Phase 4 – Stop/recover:** turn off injection via out-of-band controls and confirm configs/routes/processes/namespaces match pre-test state. **Deleting an experiment record in a UI isn't enough** if mutated resources remain.

**Phase 5 – Verification:** monitor until backlogs drain, circuits close, metrics normalize, and business checks pass.

**Phase 6 – Review:** archive evidence, root causes, and action items with owners/deadlines; decide whether to expand test scope or iterate in staging.

### 17.2. Cleanup Checklist

- [ ] Faults disabled/destroyed; zero mock rules or test proxies targeting production.
- [ ] Network policies, routes, and SGs match pre-test baseline.
- [ ] No stuck Pods, lingering CPU load generators, temporary limits, or active ChaosBlade experiments.
- [ ] Circuit breakers, HTTP pools, and HikariCP returned within normal ranges.
- [ ] Queues show no lingering abnormal backlogs or DLQs.
- [ ] Zero lost or duplicated business events tagged by idempotency keys.
- [ ] Test secrets, headers, and tokens disposed per policy.
- [ ] Dashboards and alerts returned to normal without permanent silences left active.
- [ ] Results, action items, and cleanup evidence archived internally.

## 18. Common Resilience Bugs Uncovered by Chaos Testing

| Symptom | Likely root cause | Fix direction |
| --- | --- | --- |
| One slow HTTP dependency spikes overall API p95 | Read timeout too long or missing | Configure connect/read timeouts + global deadlines |
| Retries amplify downstream 5xx/CPU | Unbounded or stacked multi-layer retries | Budgets, backoff/jitter, idempotency, circuits |
| Circuit breaker never opens | Sample count too low or fallback swallows errors | Verify aspect ordering and per-instance metrics |
| OPEN circuit triggers continuous Pod restarts | Liveness tied to dependency state | Keep liveness strictly internal; tune readiness per policy |
| Cache outage overwhelms RDS | Cache stampede | Bulkheads, single-flight, rate limits, bounded fallbacks |
| Queue recovery produces duplicate orders | At-least-once delivery + non-idempotent consumer | Outbox, deduplication, unique constraints |
| OSS upload times out yet DB marks invoice READY | Object outcome unverified | Metadata state machine + checksum/version reconciliation |
| Single Pod death breaks the whole app | Replicas on one node/AZ, low capacity, bad readiness | Anti-affinity/topology spread, PDBs, autoscaling review |
| API returns 200 without persisting payment | Fallback fakes business success | Fail closed on writes, explicit statuses, reconciliation |
| Zero alerts fired during fault | Alerts watch infra only, ignoring business SLIs | Add ARMS/SLS/API error-rate alerts with min samples |
| Fault hit few requests yet report claims "100% PASS" | Cohort mismatch or unmeasured exposure | Tag cohorts, count exposures, verify fault delivery |
| Failures persist after `destroy` | Leftover network rules, workers, or backlogs | Post-cleanup checklists and verification sweeps |
| Unable to halt injector | Stop control shares the faulted dependency path | Out-of-band controls, TTLs, named stop operator |

## 19. Security, Cost, and Governance of Chaos Experiments

### 19.1. Least Privilege

- **RAM:** separate roles for metric readers, experiment operators, and network/ECS admins—never use root AccessKeys for chaos automation.
- **Kubernetes RBAC:** scope experiment controllers by namespace and resource kind. ChaosBlade Operator can require elevated permissions, so audit cluster-wide impact carefully.
- **Data protection:** use sandbox data only; mask `Authorization`/cookies/PII; never log sensitive payloads or generate live payment traffic.
- **Networking:** isolate injectors in staging VPCs with restricted egress; never mutate shared security groups, SLBs, or ACK control-plane configs.
- **Auditing:** retain tickets, Git PRs, API audit logs (ActionTrail), service events, UTC timestamps, identities, and scopes.
- **Separation of duties:** distinct owners for proposing faults, approving experiments, and pulling the stop switch.
- **Kill switch:** enforce technical TTLs and active aborts so experiments auto-expire even if console access fails.

### 19.2. Cost Accounting

Costs include staging/canary compute, test traffic, ALB, OSS/RDS API calls, CloudMonitor/ARMS/SLS ingestion/storage, PTS, ChaosBlade pods, or AHAS subscriptions. An unguarded retry storm inflates API/write bills, while unbounded load tests drive log-ingestion spikes.

Estimate:

```text
experiment_cost ≈
  environment_compute_minutes
  + test_traffic_and_egress
  + downstream_api_requests_and_storage
  + monitoring_log_ingest_and_retention
  + tool_subscription_if_any
  + engineering_and_recovery_time
```

Enforce **budget/time caps**, bounded test datasets, and billing anomaly alerts. Tear down experiment-specific ECS/RDS resources afterward without touching similarly named unrelated resources.

### 19.3. Gradual Integration Into CI/CD

1. **Per-PR:** fast unit/integration fault tests mocking 503s, timeouts, and duplicate deliveries without cloud credentials.
2. **Nightly staging:** controlled canary drills using test proxies/stubs and focused metrics with archived reports.
3. **Pre-release:** validate rollbacks, circuit breakers, and queue idempotency on the exact image digest slated for promotion.
4. **Quarterly game days:** on-call drills including staging infrastructure faults, testing runbooks, RTO/MTTR, and escalation.
5. **Controlled production experiments:** consider only at high organizational maturity with dedicated sign-offs, error-budget guardrails, tiny canaries, and proven kill switches—**not required for this lab**.

## 20. Labs, Acceptance Criteria, and Review Questions

### 20.1. Lab A — Dependency Map

Draw the `order-api` dependency graph per Section 3; for each dependency document:

- Read/write or side-effect? Synchronous or asynchronous?
- **Critical** or **optional** per endpoint?
- Possible failure modes: 503, timeout, lag, stale data?
- Timeout and retry budgets?
- Safe fallback available? If none, what status returns?
- Metrics/alerts and IDs enabling business reconciliation?

### 20.2. Lab B — Controlled 503s in Staging

1. Deploy a test-only `inventory-api` stub and ensure production never routes to it.
2. Run a 10-minute baseline using read APIs and synthetic data.
3. Inject 20% HTTP 503s via the stub for requests carrying the test header for 3 minutes.
4. Verify `@Retry`, `@CircuitBreaker`, and `@Bulkhead` via metrics and traces; confirm actual downstream attempt counts.
5. Disable faults, wait for half-open/closed recovery, and measure recovery time.
6. Score **PASS/FAIL/INCONCLUSIVE** against the hypothesis—never judge by HTTP 200 alone.

### 20.3. Lab C — Timeouts and Critical Data

1. Delay inventory HTTP responses past the client deadline; measure thread/connection usage.
2. Simulate a payment accepted by the provider while the client timed out; design idempotency keys and status-lookup APIs **without real charges**.
3. Simulate duplicate `order.created` event delivery; prove unique constraints/outboxes prevent duplication.
4. Verify **zero fake successes** occur when dependencies are unavailable.

### 20.4. Lab D — Safe ACK/ECS Reliability

1. Inspect Pods, Deployments, PDBs, replicas, and capacity in the staging namespace.
2. Draft an experiment plan taking one canary Pod unready briefly via authorized tools—**do not execute** without approval.
3. Specify metrics to track across ALB/Services, readiness, p95, scheduling, and recovery.
4. Review official ECS Cloud Assistant fault drill guides and pick a scenario suited to a **disposable ECS**; never crash OS kernels on hosts carrying important data.
5. Document recovery/cleanup commands and responsible owners before starting.

### 20.5. Lab E — Reporting and Iteration

Use template:

```yaml
experiment_id: CHAOS-LAB-007
owner: order-platform
environment: staging
target: inventory-api-test-stub
fault: "20% HTTP 503 for 180 seconds"
hypothesis: "Read API remains usable; no false order success"
baseline:
  error_rate_pct: 0.05
  p95_ms: 160
during_fault:
  error_rate_pct: 0.6
  p95_ms: 340
after_fault:
  error_rate_pct: 0.04
  p95_ms: 165
data_integrity:
  duplicate_orders: 0
  false_success: 0
result: PASS  # Record only after actual measurement and verification
cleanup_verified: true
followups:
  - "Make HTTP connect/read timeout explicit"
  - "Add alert on missing dependency telemetry"
```

Template holds **illustrative data**; real reports must attach dashboard/trace links, Git revisions, time windows, and sign-off names.

**Pass requirements:** dependency map, testable hypothesis, baseline, scope/stop conditions, evidenced fault injection, before/during/after metrics, recovery procedure, and **at least one owned improvement ticket**. Without live ACK/ECS clusters, complete at the **simulation/integration test** level—never claim "live infrastructure drilled."

### 20.6. Review Questions

1. How does chaos testing differ from load testing and DR drills?
2. Must a dependency returning HTTP 503 always fail order creation? What about display endpoints?
3. Why doesn't `@CircuitBreaker` replace client socket timeouts?
4. How do retry storms emerge when multiple layers retry together?
5. If a payment request times out after the provider already charged, what can retrying the POST cause?
6. Why is falling back to `AVAILABLE` during an inventory outage dangerous?
7. How do you prove a circuit breaker tripped OPEN at the right threshold and healed via `HALF_OPEN`?
8. Why don't HPA/PDBs prevent disruption across every Pod/node failure mode?
9. Why must stop conditions and abort controls sit outside the faulted scope?
10. Does ending fault injection mean queue backlogs and business consistency have already recovered?
11. Why is Kubernetes `Synced/Healthy` insufficient to conclude user experience is healthy?
12. Which conditions make an experiment result **INCONCLUSIVE** rather than PASS?

## 21. References

- [Alibaba Cloud Well-Architected Framework — Stability design and fault drills](https://www.alibabacloud.com/help/en/well-architected/design-scheme.md): stability principles, fault injection, DR, and game days.
- [Alibaba Cloud ECS — Fault drills](https://www.alibabacloud.com/help/en/ecs/user-guide/fault-drill/): scenario groups and Cloud Assistant inject/recover mechanics.
- [Alibaba Cloud ECS — High CPU utilization fault drill](https://www.alibabacloud.com/help/en/ecs/user-guide/drills-on-cpu-resources-drills-on-cpu-resources): CPU scenarios via Cloud Assistant on test ECS.
- [Alibaba Cloud ECS — High I/O load drills](https://www.alibabacloud.com/help/en/ecs/user-guide/high-io-load-drills): I/O injection/recovery and operational limits.
- [Alibaba Cloud ECS — ecsgo-scarlet fault drills](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-cloud-assistant-plug-in-ecsgo-scarlet-to-perform-ecs-fault-drills): warning against running on production or hosts with critical data.
- [Alibaba Cloud ACK — High-risk operations](https://www.alibabacloud.com/help/en/ack/product-overview/before-you-start): ACK operations carrying major disruption risk.
- [Alibaba Cloud AHAS — Manage probes](https://help.aliyun.com/en/ahas/user-guide/manage-probes): ECS/ACK probes and chaos engineering.
- [Alibaba Cloud AHAS — Product overview](https://help.aliyun.com/en/ahas/product-overview/what-is-ahas): current features and capabilities migrated to MSE.
- [Alibaba Cloud AHAS — Product announcements](https://help.aliyun.com/en/ahas/product-overview/announcements/): module migration and deprecation notices.
- [Alibaba Cloud ARMS — Alert metrics for application monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/alert-rule-metrics): dependency call errors, JVM, latency, and metrics.
- [Alibaba Cloud ARMS — Alert event analysis](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/alarm-event-analysis): evaluating false alerts and minimum samples.
- [ChaosBlade Operator — official repository](https://github.com/chaosblade-io/chaosblade-operator): Pod/Node/Container fault scopes, installation, and experiment state.
- [ChaosBlade — official releases](https://github.com/chaosblade-io/chaosblade/releases): supported versions and syntax (avoid legacy flags by default).
- [Resilience4j — Spring Boot 3 getting started](https://resilience4j.readme.io/docs/getting-started-3): retry, circuit breaker, bulkhead, time limiter, and annotations.
- [Resilience4j — official project](https://github.com/resilience4j/resilience4j): resilience patterns for Java and Spring Boot.
- [Spring Cloud CircuitBreaker — Resilience4j reference](https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html): configuration, health, and metrics.

*Compiled against references current through **November 29, 2026**. Versions of ACK, AHAS/MSE, ChaosBlade, Cloud Assistant plugins, Resilience4j, quotas, and pricing may change. Always confirm regional/edition availability and test in sandboxes before operations. This is the Markdown authoring step; academic Content QA runs separately in the next step.*
