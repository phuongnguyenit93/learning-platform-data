# Function Compute Increased Cold Starts or Exceeded Concurrency Limits

In Alibaba Cloud, **Function Compute (FC)** lets applications run on demand without manually operating ECS instances. A real-world flow can start from API Gateway/HTTP Trigger, Object Storage Service (OSS), EventBridge, ApsaraMQ for RocketMQ, or a scheduled task; Function Compute starts Java/Python/Node.js code or a Spring Boot web application, then connects to RDS, OSS, VPC, and internal services. When traffic surges abruptly, users may encounter **increased p95/p99 latency**, long instance initialization wait times, or **HTTP 429 / `ResourceExhausted`** due to insufficient concurrency capacity.

This lesson belongs to the **Troubleshooting** chapter in the `CLOUD_PROVIDERS_ALIBABA` module. In the context of integrating applications on Alibaba Cloud across accounts, RAM, VPC, ECS, OSS, and databases through containers, serverless, events, security, monitoring, and cost management, we build a workflow to **distinguish cold starts, saturation inside a single instance, concurrency limits, and slowness in downstream dependencies** before changing any configuration.

**Two distinct symptoms that can appear together:**

- **Increased cold starts:** a request must wait for a new function instance to be prepared, the runtime to start, and the application to load dependencies. It increases latency, **yet does not automatically mean** a quota has been reached.
- **Exceeded concurrency limits:** concurrent requests exceed the number of instances/CPU/memory FC can create or the configured ceiling. Requests can be throttled **even when the Java code has no bugs** and without ever entering the handler.

> **Remediation principle:** do not simultaneously increase memory, instance concurrency, max instances, and retry count without understanding the bottleneck. Look for data proving **which stage slowed the request** and **which limit was exceeded**. Raising FC concurrency can push load down onto RDS; enabling minimum instances can reduce cold starts but increases idle-running costs.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain Function Compute cold starts and distinguish **platform preparation → runtime initialization → application initialization → invocation duration**.
2. Read Function Compute **request-level metric logs, instance-level metrics, monitoring, SLS, and traces** to determine cold-start ratio, initialization duration, and errors.
3. Distinguish **instance concurrency**, per-function instance count, account/region quotas, scale-out speed, and CPU/memory resources from queue/backlog behavior.
4. Appropriately configure **Minimum Instances** for CPU elastic functions and **Provisioned Instances** for supported GPU functions; understand billing, warm-up, and the boundary between the two mechanisms.
5. Select startup optimizations for ZIP/JAR, custom runtime/container image, and Spring Boot; assess impacts on thread safety, DB connection pools, and VPC.
6. Design timeouts, retry/backoff/jitter, idempotency, backpressure, and async invocation to avoid turning 429s into a retry storm.
7. Build a diagnostic runbook and fault-injection tests with explicit success, rollback, and cost guardrails.

## 1. Reference Architecture: FC Serving HTTP and OSS Events

Suppose an e-commerce platform has two functions in an approved region:

- `shop-api`: **Web Function** running Spring Boot in a **Custom Runtime**, receiving requests via HTTP Trigger/API Gateway, reading RDS MySQL, and writing metadata to OSS.
- `image-processor`: Event Function or Task Function triggered when new objects arrive in OSS; processes images and stores results back to OSS. For long processing, asynchronous invocation is used according to trigger capabilities.
- CloudMonitor/SLS and ARMS or OpenTelemetry observe the function, requests, dependencies, and downstream systems.

~~~mermaid
flowchart LR
  U[User] --> G[API Gateway / HTTP Trigger]
  G --> F[FC: shop-api<br/>Custom Runtime Spring Boot]
  F --> R[(ApsaraDB RDS)]
  F --> O[(OSS)]
  O --> E[OSS Trigger / EventBridge]
  E --> I[FC: image-processor]
  I --> O
  M[FC Monitoring + CloudMonitor] -. metrics .-> F
  M -. metrics .-> I
  S[SLS logs / request metrics] -. logs, cold-start fields .-> F
  S -. logs .-> I
  T[ARMS / tracing] -. dependency latency .-> R
~~~

During off-peak hours, `shop-api` may have no warm instances left, causing the first request to hit a cold start. On promotional sales days, request volume and OSS object arrivals can spike rapidly, forcing FC to create new instances. If multiple functions in the same account/region share pools/quotas, both flows can affect each other.

### 1.1. Symptoms and First Questions

| Symptom | Possibilities to Check | Distinguishing Evidence |
|---|---|---|
| First request after idle period is slow, subsequent requests are fast | Cold start | `isColdStart=true` in request-level metrics, startup logs, first-request latency |
| Every request is slow, including warm ones | App or dependency slowness, CPU/memory saturation | Instance-level CPU/memory, SQL/HTTP traces, application duration |
| Traffic surge causes 429/`ResourceExhausted` | Function max instances, account/region quota, or scale-out speed | FC invocation errors, concurrent requests/instances, Quota Center, scaling events |
| 429 returned by the application | App rate limiter or downstream dependency | Request reached handler and returned status; app log/trace contains code 429 |
| 503 after deploying a new image | Image pull, startup command, readiness/port, service not ready | Init logs, container startup failures, deployment diff |
| Many timeouts when RDS connection pool is full | Downstream bottleneck, per-instance concurrency too high | Hikari metrics, RDS connection count, ARMS SQL latency |
| OSS event backlog grows while HTTP API stays healthy | Async trigger throughput/retries/instance quota | Async invocation events/queue age, function metrics, and trigger errors |
| Only one alias/version fails | Specific config or release, different minimum instance policy | Dimensions by qualifier, code hash, image digest, and schedule policy |

**Do not assume every 429 originates from FC.** API Gateway, RAM/IAM, the application, SDK calls to OSS/RDS, or the trigger service can also return throttling errors. Record the exact **component emitting the response**, error code, Alibaba Cloud request ID, and correlated trace data.

### 1.2. Defining Reliability

The product team may set an illustrative SLO: 99.9% of valid requests to `shop-api` succeed, with p95 latency under 500 ms and p99 under 1,200 ms at peak hours. That is an **example target**, not a default FC SLA. For `image-processor`, the SLO may measure **time from object creation to processing completion** and failure/dead-letter queue (DLQ) rate rather than HTTP latency.

**Note:** p99 is not a standalone measurement of cold starts. Total latency can include client network, gateway, queue/wait, instance preparation, application execution, and downstream calls. Analysis must separate the observable components.

## 2. Cold Starts: Where Is Time Actually Spent?

### 2.1. Instance and Request Lifecycle

According to Function Compute documentation, a new instance is initialized when no ready instance is available or the system needs to scale out. Steps can include:

1. **Instance create / platform preparation:** allocate resources, download code package/layers or pull container image, mount/configure runtime and required networking.
2. **Runtime init:** launch Java runtime/JVM, Python interpreter, Node.js, or the custom runtime's HTTP server.
3. **User/app init:** load classes, dependency injection, Spring Boot context, logging config, KMS/secret/DB clients, custom initializer, models, or files from NAS/OSS.
4. **Invoke:** function processes the request, calls downstream services, and returns a response.
5. **Reuse:** eligible instances can handle subsequent requests; when demand drops, elastic instances may transition to idle/shallow hibernation or be reclaimed under service policies.

~~~mermaid
sequenceDiagram
  participant C as Client
  participant FC as FC routing / scheduler
  participant I as New instance
  participant DB as RDS / OSS
  C->>FC: Invoke request
  alt No available instance
    FC->>I: Create, load artifact/image
    I->>I: Runtime / JVM init
    I->>I: Spring Boot / Initializer
    Note over FC,I: Cold-start overhead
  end
  FC->>I: Dispatch request
  I->>DB: Query / SDK operation
  DB-->>I: Response
  I-->>FC: Business response
  FC-->>C: HTTP response
~~~

A function that is **infrequently invoked** is prone to repeated cold starts because elastic instances are reclaimed. However, actual reclamation schedules can vary with delayed release mechanisms, hibernation states, and platform updates; do not hardcode an idle timeout as a guarantee.

### 2.2. Separating Cold-Start Latency from Execution Latency

Suppose the same endpoint experiences two request profiles:

| Type | Platform/Runtime Init | Business Execution | Total Observed at FC (Simulated) |
|---|---:|---:|---:|
| Warm request | 0 ms | 85 ms | ~85 ms + overhead |
| Cold request | 700 ms | 90 ms | ~790 ms + overhead |
| Warm with overloaded RDS | 0 ms | 1,100 ms | ~1,100 ms + overhead |
| Cold with overloaded RDS | 700 ms | 1,100 ms | ~1,800 ms + overhead |

These durations are **simulated data**. Looking only at overall p99 can mistake overloaded RDS for cold starts; looking only at `isColdStart` without measuring duration fails to reveal whether cold starts are the main latency contributor.

### 2.3. Factors That Slow Down Initialization

| Group | Example | Interventions to Benchmark |
|---|---|---|
| **Large artifact** | ZIP/JAR with unused dependencies; multi-layer container image, slow image pull. | Shrink artifacts, multi-stage builds, optimize layers, co-located registry region when appropriate. |
| **Runtime/JVM** | Spring Boot scanning many packages, class loading, reflection, GC setup. | Profile Spring startup, selective lazy loading, trim dependency graph, evaluate AOT/native where suitable. |
| **CPU/memory** | Too few vCPUs slows JVM startup; memory pressure. | Benchmark higher specs; weigh cost against cold-start reduction. |
| **Initializer** | Opening many DB connections, loading large configs, slow dependency API calls. | Put only strictly necessary work in init, apply bounded timeouts/budgets and caching. |
| **VPC/network** | DNS, vSwitch IP exhaustion, security group/route, NAS mount, or OSS access. | Verify endpoints, available vSwitch IPs, connectivity, and dependency timings. |
| **External model/config** | Downloading model/NAS/OSS objects per instance, long TLS handshakes. | Control sizes, use local ephemeral cache and pre-warm when appropriate; never store sole business state on local ephemeral disk. |
| **Release/configuration** | Version/alias change forces fresh instances; min-instance policy inactive. | Compare pre-/post-deploy, alias configuration, and cold-start ratio. |

**Note on Initializers:** hooks move heavy setup into the initialization phase before invocation, **yet do not make CPU work free**; initialization work can still affect readiness when new instances spawn. Only conclude that p99 improved after measuring real requests and startup metrics.

### 2.4. Easily Confused Terms in 2026 FC Documentation

Updated 2026 documentation draws clear distinctions:

- **CPU elastic functions:** use **Minimum Instances** above 0 to keep prepared resources ready and reduce cold-start probability; can combine with dynamic elastic policies by schedule or metric.
- **GPU functions:** in addition to elastic instances, support **Provisioned Instances** (resident/dedicated resource pool) and mixed mode, reserving capacity per supported options.
- **Instance concurrency:** number of requests processed concurrently on **a single instance**, if the runtime supports it; not the minimum instance count and does not automatically eliminate cold starts.
- **Max instances / quotas:** limits on instance creation per function/account/region. Raising instance concurrency does not raise physical CPU/memory or vCPU quotas.
- **Shallow hibernation:** service-managed idle state with its own billing rules; not identical to "zero instances exist."

Older documentation pages may use the term "provisioned concurrency" when describing minimum instances. For **CPU functions under the September 2026 UI and instance-type tables**, look for **Minimum Instances/Elastic Policy** rather than assuming you can buy a dedicated Provisioned pool like GPU functions.

## 3. Concurrency: Which Limit Is Being Exceeded?

### 3.1. Four Levels to Check

1. **Single-instance concurrency (`C`):** requests one instance handles simultaneously. Per 2026 FC docs, **Custom Runtime/Custom Container** allows configuring **1–200**; built-in runtimes do not support tuning instance concurrency this way.
2. **Function-level max instances (`I_max`):** ceiling on instances one function may use. If a function has a lower cap than demand, it can hit 429 even when account quota has headroom.
3. **Account/region quotas and scale-out rate:** multiple functions in the same account/region share capacity; instantaneous instance capacity and **per-minute instance growth rate** are two distinct limits.
4. **Resources and downstream systems:** vCPU/memory quota, vSwitch IPs for VPC connectivity, RDS max connections, network throughput, and external API rate limits. When these are saturated, raising `C` sometimes just shifts errors downstream.

### 3.2. Estimating Theoretical Capacity

Suppose a custom-runtime instance can serve up to \(C\) concurrent requests, and \(I\) instances are available:

\[
K_{\mathrm{theory}} = I \times C
\]

This is the **ceiling on concurrent in-flight requests at the FC layer**, not throughput (requests/second), and does not guarantee each request finishes within SLO. If the service is CPU-bound or uses a small connection pool, useful effective concurrency can be far lower.

For steady-state modeling, apply **Little's Law** to estimate:

\[
L \approx \lambda \times W
\]

- \(L\): average number of concurrent in-flight requests;
- \(\lambda\): average arrival rate (requests/s);
- \(W\): average processing duration (s).

For example, with \(\lambda=160\) requests/s and \(W=0.4\) s, \(L \approx 64\) concurrent requests. If `C=8`, you need at least \(\lceil64/8\rceil=8\) instances **arithmetically**. Allowing headroom for bursts/p99, you might choose 12 prepared instances **in a lab exercise**, then validate CPU/RAM/DB and cost.

**Do not mechanically substitute p99 for average duration in Little's Law.** To size burst headroom, measure arrival rates over short windows, peak concurrency, duration distribution, scale-out delay, and SLO. An illustrative 12-instance figure is not a universal standard.

### 3.3. Overly High Concurrency Can Cause Overload

If a Java web function sets `C=100` on a small instance specification:

- 100 HTTP requests contend for CPU, heap, threads, file descriptors, and event loops.
- HikariCP may cap at 10 connections; the remaining 90 requests wait on the pool, inflating latency and triggering timeouts.
- If each instance keeps a pool of 20 connections and FC scales to 50 instances, total open capacity reaches **1,000 connections**—potentially exceeding RDS limits.
- Concurrent requests share Java singletons/fields/caches. Non-thread-safe mutable request state stored in instance fields causes race conditions and cross-tenant data leaks.
- Memory leaks or full GCs affect many requests simultaneously; one large instance can become a bottleneck.

Therefore, raise `C` **only after benchmarking** alongside thread safety, connection pooling, async I/O, backpressure, and p95/p99 measurement. For CPU-bound workloads, `C=1` or low values can perform better; for I/O-bound workloads with CPU and downstream headroom, `C>1` is typically more efficient.

### 3.4. 429: Absolute Quota or Scale-Out Rate?

September 2026 FC documentation lists separate limits for:

- **Burst instance count:** new instances creatable during an immediate traffic surge.
- **Instance growth rate:** instances that can be added per minute.
- **Regional/account capacity:** aggregate resource cap, including effective vCPU/memory or instance quota.
- **Function max instances:** operator-configured ceiling for a single function.

Typical load path:

~~~mermaid
flowchart LR
  A[Traffic spike] --> B{Idle instance available?}
  B -->|Yes| C[Dispatch to ready instance]
  B -->|No| D{Can scale out?}
  D -->|Yes, within burst/rate limit| E[Create elastic instance]
  E --> F[Cold start then execute]
  D -->|Exceeds burst/rate/instance quota| G[429 / ResourceExhausted]
  G --> H[Rate limit + bounded retry / async buffer]
~~~

A 429 can occur **during scale-out**, even before total instance count hits the account/region ceiling. Conversely, raising total quota without addressing **growth rate** limits may still hit throttling during steep bursts. For unpredictable workloads, consider timely pre-warming and upstream trigger/producer rate control.

**Reference limit figures:** some FC docs cite defaults around 100 on-demand instances per account/region and region-specific burst/growth rates; however, **Quota Center and the current limits on your account/function are authoritative**. Never hardcode default numbers into IaC or capacity plans, especially for GPU workloads, custom-quota accounts, or multi-function regions.

## 4. Collecting Evidence: Function Compute, CloudMonitor, SLS, and ARMS

When receiving a "high FC cold starts" or "FC throttling" alert, the first step is **identifying the function, alias/version, region, and time window**. Do not edit configuration from a single CPU chart without knowing which requests failed.

### 4.1. Telemetry Matrix

| Source | Fields/Metrics to Inspect | Question Answered |
|---|---|---|
| **FC Monitoring / CloudMonitor** | Invocations, errors, duration, latency, instance count, concurrency, throttles, async event/queue metrics where enabled. | When did load and errors rise? Is the platform throttling requests? |
| **FC request-level metric logs** | `isColdStart`, `instanceEvent`, request duration, error type, request ID, qualifier, instance ID per actual schema. | Are p99 requests actually cold starts? |
| **FC instance-level metrics** | vCPU usage, memory, network, **concurrent request count** per instance/function, when enabled. | Are specific instances saturated on CPU/memory/concurrency? |
| **SLS application logs** | Spring startup, Java exceptions, dependency timeouts, init steps, runtime errors, custom business metrics. | Is slowness in app code/init or downstream? |
| **ARMS / OpenTelemetry** | Traces HTTP → FC → RDS/OSS; p95/p99 per dependency, connection pool wait. | Which hop actually dominates latency? |
| **Quota Center / FC configurations** | Regional quota, function max instances, vCPU/memory, regional burst/scale-out rate docs. | Is a configured quota or regional limit blocking scaling? |
| **RDS, OSS, VPC** | RDS connection count/CPU/SQL, OSS API 429/5xx, vSwitch free IPs/route/SG/NAT. | Would raising FC concurrency overload dependencies? |
| **ActionTrail / deployment history** | Code/image changes, memory/vCPU, alias, scaling policy, roles, and VPC configuration. | Did the incident correlate with a change? |

Per August 2026 FC docs, **request-level metrics** and **instance-level metrics** have distinct schemas and only expose fields/features that are enabled. The `isColdStart` field flags requests that experienced instance creation. Event types can vary by version; do not assume every request carries `instanceEvent`.

**Avoid conflating metrics:**
- `InvokeCount` or total request metrics do not equal required instance count.
- `Instance concurrency` is the per-instance request cap; `Concurrent requests` is actual utilization.
- Handler `Duration` does not by default include platform instance allocation time.
- An app returning HTTP 429 **already executed its handler**; an FC platform throttle may **never start the handler**.

### 4.2. Console Inspection Workflow

1. Open **Function Compute console → select region → Functions → select function**; record exact function name/qualifier, runtime, specs, and traffic-receiving alias/version.
2. In **Monitoring Metrics** or the detailed monitoring view, pick the incident window and correlate **Invocation/Error/Duration**, **Instances/Concurrency**, and **Cold Start** charts; compare before and after over matching time-of-day windows.
3. In **Logs/Log Monitoring**, check the configured SLS Project/Logstore, platform logs, invocation logs, request-level metrics, and runtime init logs. If logs are missing, first verify feature enablement, RAM permissions, and ingest path.
4. Read **instance-level metrics** to see whether individual instances hit CPU/memory/network/active-concurrency saturation while aggregates look normal.
5. Inspect **Scaling Policy**: minimum instances, scheduled/threshold elastic policies, max instance quota, and actual instance concurrency; remember **qualifiers/aliases** may differ from `LATEST`.
6. Open **Quota Center** (and FC limits pages where applicable) to verify account/region/function quotas. Record figures and screenshots with sensitive IDs masked.
7. Cross-reference **Deployments/ActionTrail** and traffic from OSS triggers/EventBridge/API Gateway to see if errors began before or after a release/campaign.
8. Check RDS/OSS networking and outbound calls from the function so downstream bottlenecks are not missed.

Menu names vary across UI updates. The goal is **collecting the corresponding evidence**, not assuming every tenant sees identical menu paths.

### 4.3. Cold-Start Metrics to Calculate

Over an observation window \(T\):

\[
\mathrm{ColdStartRatio} =
\frac{\mathrm{Requests\ with\ isColdStart=true}}
     {\mathrm{Requests\ observed\ with\ known\ flag}}
\]

Explicitly record how many requests **lack `isColdStart`** or were not logged; if logs are sampled, the ratio does not automatically represent 100% of traffic.

Alongside the ratio, measure:

- p50/p95/p99 **end-to-end latency** separately for cold and warm requests.
- p95 **init/startup duration** where logs separate phases; correlate with artifact size and CPU/memory.
- Cold-start ratio grouped by **alias/version, region, time bucket, and trigger type**.
- Instances created/reclaimed per minute and minimum-instance scaling events.
- Error rate for 429/`ResourceExhausted` and share of requests that entered the handler.
- Requests following deployments or long idle gaps, plus baseline vs. peak deltas.

**Illustrative survey table (simulated):**

| Cohort | Requests | Cold Starts | p95 Latency | Preliminary Conclusion |
|---|---:|---:|---:|---|
| Pre-deploy | 8,000 | 80 (1%) | 180 ms | Stable baseline. |
| 15 min post-deploy | 8,000 | 1,600 (20%) | 890 ms | Correlates with release/instance churn; check init logs. |
| Traffic doubled | 16,000 | 2,000 (12.5%) | 1,200 ms | Likely scaling plus downstream impact. |
| After pre-warm | 8,000 | 120 (1.5%) | 230 ms | Evaluate error rate, cost, and downstream health too. |

This table is **not real-world benchmark proof** and does not represent Alibaba Cloud performance commitments. Lowering cold-start ratio is insufficient if warm p95 remains high due to RDS.

### 4.4. SLS Queries for Investigation

Query the indexed fields in your **actual** Logstore. Conceptual query example:

~~~sql
-- SLS Search/Analysis: conceptual illustration only.
-- Verify actual index names, field types, and SQL syntax in your Logstore.
* | SELECT
      count(*) AS observed_requests,
      sum(CASE WHEN "isColdStart" = true THEN 1 ELSE 0 END) AS cold_requests,
      sum(CASE WHEN "errorType" IS NOT NULL THEN 1 ELSE 0 END) AS error_requests
~~~

If `isColdStart` is ingested as a **string** instead of boolean, filter with `'true'` or an explicit cast matching the schema. If nested JSON fields are not indexed, configure and test extraction first—never copy a query, get 0 results due to field mismatch, and conclude "there are no cold starts."

For per-request inspection:

~~~text
time_utc        = 2026-11-29T07:01:11.123Z
function        = shop-api
qualifier       = prod-v3
request_id      = <FC-request-id>
instance_id     = <instance-id>
isColdStart     = true
instanceEvent   = ColdStart
business_route  = GET /api/orders/{id}
app_startup_ms  = 810  # Application-side timer, not total FC cold start.
status          = 200
duration_ms     = <observed>
trace_id        = <trace-id>
~~~

This is a **simulated unified event**, not an official FC log payload format. In production systems, request-level logs and app logs are often **separate records**; correlate them via request ID, trace ID, and timestamp.

### 4.5. Locating Where 429 Originates

1. At ingress, capture **HTTP status, error code, request ID, and upstream response**. Distinguish 429 emitted by WAF/API Gateway/app rate limiters from FC.
2. If FC returns `ResourceExhausted` or a limit error, inspect invocation logs. Missing handler-start logs are a helpful signal, though inconclusive if logging failed.
3. Check function max instances, regional quota, CPU/memory limits, scale-out rate, and traffic from **other functions in the same account/region**.
4. If the handler ran and returned 429, inspect the **application rate limiter**, connection pools, and outbound SDK throttling. Raising FC quota will not fix that.
5. If an event trigger invokes FC asynchronously, inspect **async queue state/retries/max message lifetime/destinations** rather than only the producer's HTTP status.
6. Assign **evidence confidence**: do you have an explicit FC code/error, or are you inferring from p99? If metrics are missing, fix monitoring or run a synthetic probe first.

## 5. Runbook RB-FC-COLD: Rising Cold Starts After Deploy or Idle

**Trigger:** p95/p99 spikes, higher `isColdStart=true` share, frequent new instance creation, or prolonged init logs; user-visible latency breaches SLO. **Owner:** service owner + platform/serverless SRE.

### 5.1. Diagnose in Least-Disruptive Order

1. **Locate:** function/qualifier/region, code version, image digest, specs, instance concurrency, minimum instances, and latest deploy timestamp.
2. **Segment requests:** cold vs. warm. If warm requests are also slow, pivot to RB-FC-DEPENDENCY/CONCURRENCY instead of only pre-warming.
3. **Break down phases:** image/artifact download, runtime/JVM startup, application init/initializer, dependency calls, invocation; read event logs and profilers before raising memory.
4. **Check resources:** insufficient vCPU/memory? Any OOMs, timeouts, or heavy GC? Repeated init crashes and retries look like recurring cold starts.
5. **Check networking:** does init block waiting on DB/OSS/KMS/secrets? Did VPC routes/SGs/DNS/NAS mounts change?
6. **Check scaling:** is minimum instances 0, scheduled policy inactive, wrong alias targeted, or surge larger than ready capacity?
7. **Make one controlled change:** roll back faulty image/config; shrink artifact; increase CPU/memory with measurement; or enable minimum instances with a budget cap.
8. **Measure post-change:** cold-start ratio, startup phase duration, warm/cold p95/p99, error rate, instance count, and idle cost.
9. **Keep rollback ready:** if extra memory gives no benefit or breaches budget, revert specs; if pre-warm hits the wrong version/alias, fix the policy before adding more instances.

**Stop conditions:** data corruption/loss risks, key/secret errors, incompatible runtime changes, missing permissions, or an active regional outage. Never take reckless actions like trying to kill all instances manually or deleting and recreating a production function to test.

### 5.2. Optimizing Artifacts and Runtime

**ZIP/JAR:**
- Audit dependencies and size breakdown; strip test fixtures, unused SDKs, duplicate logging bridges, and unused resources.
- For Spring Boot, measure startup before and after each tweak; narrow component scans and unnecessary auto-configuration where safe.
- Large Spring Boot apps perform heavy reflection/class loading; consider Spring AOT/native images only after verifying compatibility, build pipelines, dependencies, and operational behavior.
- Shrinking the package is insufficient if app init still opens hundreds of DB connections; time dependency initialization separately.

**Custom Container:**
- Optimize image layers, pick an appropriate base image, use multi-stage builds, and exclude build tools from the runtime image.
- Use a registry, VPC/network path, and region suited to the deployment; avoid oversized images or fetching models over the public Internet on every start.
- Verify startup command/port/readiness; a custom runtime must start an HTTP server matching the FC contract.
- Pin immutable image digests and verify alias/traffic rollback; do not tweak multiple parameters without measured root cause.

**CPU/Memory:**
- For Java runtimes, adequate vCPU/memory speeds class loading, JIT, and GC, though larger specs raise unit pricing.
- Benchmark 2–3 spec tiers under identical lab/traffic; compare **end-to-end p99 + cold init + cost per 1,000 requests**, not one metric in isolation.
- Do not confuse virtual memory printed in app logs with FC instance memory metrics.

### 5.3. Initializer, PreStop, and Resource Reuse

Function Compute provides **Initializer** and **PreStop** lifecycle hooks in supported runtimes:

- Initializer runs during instance preparation and should only initialize shared clients, small config caches, or bounded DB connection pools.
- PreStop helps close connections and flush telemetry/buffers before instance reclamation. Never treat PreStop as the sole durable transaction persistence point.
- Objects retained in memory **can be reused** across requests; do not rely on them as a durable database or consistent distributed cache.
- With multi-concurrency, reused objects must be **thread-safe**; avoid request-specific state in static/singleton mutable fields.
- Unavailable dependencies during init can fail instance startup: enforce bounded timeouts, capped retries, and clear startup failure signals.

### 5.4. Java/Spring Boot Example Measuring Application Startup Time

The snippet below **only measures user-code JVM startup** from entering `main` to `ApplicationReadyEvent`. It **does not measure** FC resource allocation, artifact/image download, or JVM bootstrap prior to `main`. Emit this metric in app logs alongside FC request-level metrics.

~~~java
package com.example.shop.fc;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;

@SpringBootApplication
public class ShopFunctionApp {
    private static final Logger LOG =
            LoggerFactory.getLogger(ShopFunctionApp.class);
    private static final AtomicLong BOOT_STARTED = new AtomicLong();

    public static void main(String[] args) {
        BOOT_STARTED.set(System.nanoTime());
        SpringApplication.run(ShopFunctionApp.class, args);
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onReady() {
        long begun = BOOT_STARTED.get();
        if (begun != 0L) {
            long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - begun);
            LOG.info("event=app_startup_ready startup_ms={}", elapsedMillis);
        }
    }
}
~~~

**Measurement limitations:**
- `System.nanoTime()` only measures elapsed time **within one process**; do not compare across instances or pass it via HTTP headers.
- `ApplicationReadyEvent` indicates the Spring Boot context is ready, **not automatically** that RDS/OSS connections work or business traffic can succeed. Use dedicated synthetic health/business checks.
- When configured as a **Custom Runtime web function**, you must still align entrypoint, HTTP port, startup timeout, container image, or ZIP layout with the corresponding Function Compute runtime guide.
- Never dump environment variables or access tokens to "debug startup"; use RAM roles/STS and protected secret injection.

### 5.5. Scoped Minimum Instances for CPU Functions

For p99-sensitive CPU web/API functions, open **Function Compute → Function details → Scaling Policy**:

1. Identify the exact **qualifier/alias** serving production traffic, not merely `LATEST`.
2. Inspect current `Minimum Instances` and active dynamic policies. When multiple policies apply, FC takes the maximum across active policies per documentation.
3. Set minimum > 0 during required windows, e.g., **2 instances** during peak hours (lab value only, not an FC standard).
4. For predictable schedules, use a **scheduled elastic policy** with the correct timezone; **pre-warm before** peak rather than setting the trigger at peak start and expecting instant readiness.
5. For metric-driven workloads, evaluate threshold-based policies on instance-concurrency/memory utilization where applicable.
6. Keep **Max Instances** high enough for elastic overflow; do not set `minimum=2` and assume two instances cover a 20x surge.
7. Monitor **cold-start ratio, ready capacity, p99, and idle instance billing**; establish rollback and cost alerts.

**Billing note:** 2026 FC billing charges for idle/shallow-hibernation instances under policy rules when minimum > 0, with hourly minimum charge/delayed release behavior in applicable regions/rollouts. Keeping minimum > 0 24/7 can improve latency yet increases off-peak cost. Do not rely on periodic cron pings every few minutes to prevent cold starts; warm pings **cannot reserve aggregate burst capacity** and burn budget without solving surges.

### 5.6. GPU: Provisioned Instances Differ from CPU Minimum Instances

For **GPU functions** loading large models, September 2026 instance-type docs describe **Provisioned Instances** using a dedicated resource pool for supported GPU types, plus **Mixed Mode** combining dedicated and elastic pools.

- Provisioned resources are pre-allocated, reducing/eliminating cold starts for requests **within reserved capacity**.
- Requests beyond provisioned capacity can be throttled or routed to elastic overflow depending on mode and config; overflow still incurs cold starts.
- Calculate \(I_\mathrm{provisioned}\times C\), GPU model, memory, throughput, and subscription/resident pool cost.
- Do not map dedicated GPU pool concepts onto CPU functions as if they were identical SKUs; CPU functions use **Elastic + Minimum Instances** per current docs.
- Model/image updates still require measuring load times and planning rollback—never claim "provisioned GPU = zero latency ever."

## 6. Runbook RB-FC-429: Concurrency or Scale-Out Limits Exceeded

**Trigger:** FC returns `HTTP 429`, `ResourceExhausted`, or a confirmed throttling error; request throughput lags, instance count/quota caps out, or event queue backlog grows. **Owner:** platform/serverless SRE, service owner, on-call; coordinate with DBA if RDS is impacted.

### 6.1. Classify Before Raising Quotas

| Investigation Finding | Interpretation | Priority Action |
|---|---|---|
| Function `Max Instances` is lower than demand while regional quota has room | **Intentional or stale function-level cap**. | Review why the cap exists (DB/cost protection), raise with approval and load test. |
| Total account/region instances/vCPU/memory hits quota | **Account/region capacity limit**. | Shed/buffer load, inspect Quota Center, request quota increase with capacity plan. |
| Aggregate cap not reached yet 429 happens during sharp spike | **Burst/growth rate limit** or slow provisioning. | Pre-warm, throttle producers, lengthen ramp, check scale-out speed. |
| Very high CPU/memory with high per-instance concurrency | **Intra-instance saturation**, not simply lack of instances. | Lower C, upgrade spec, or add instances per benchmark; reduce thread/blocking contention. |
| FC invocation succeeded; handler logs show 429 | **Application rate limit** or downstream 429. | Inspect app/API gateway/downstream; raising regional FC quota will not help. |
| FC instance count low yet vSwitch lacks free IPs or network errors occur | **VPC/network capacity** preventing instance creation. | Check vSwitch CIDR/free IPs, routes, SGs, region; expand network capacity after review. |
| Async queue grows while sync HTTP stays clean | **Producer outpaces consumer** or prolonged async retries. | Throttle triggers, cap async concurrency, process DLQ/TTL, scale consumers carefully. |
| 429 appeared only after raising `C` | Indirect amplification from code/RDS; check exact error source. | Test concurrency + resource behavior; do not mislabel high-C failures as account quota exhaustion. |

**Never cite a single function's instance-count chart as proof that the account still has quota.** Functions in the same account/region share regional pools; vCPU/memory and scale-out velocity can throttle even below advertised instance counts.

### 6.2. First 15 Minutes Workflow

1. **Ack, locate, and set severity:** function/alias/region, trigger type, error code, and timestamp. High SEV if checkout/payment, uploads, or events are lost/delayed.
2. **Isolate the 429 source:** FC, gateway, app, or downstream dependency. Capture request IDs, response bodies, and request-level errors.
3. **Preserve evidence:** time series of traffic, concurrency, instance count, CPU/mem, regional quotas, scaling policies, deployments, and queue lag. Never delete logs or cut retention to hide errors.
4. **Shed storm-inducing load:** enable upstream rate limits/admission control, prioritize critical paths, pause batch/OSS backfill jobs; never kill critical transaction flows blindly.
5. **Prevent retry storms:** inventory retries across client/API Gateway, SDK, trigger, queue, and app. Enforce bounded retry budgets with backoff/jitter and deadlines; do not let every layer blindly retry 3x.
6. **Verify quotas/limits:** function max instances, live Quota Center account/region limits, scale-out rate, vCPU/memory, and networking; name the exact limit reached.
7. **Apply minimal mitigation:** raise min instances to pre-warm scheduled bursts; raise function max if DB has headroom; tune `C` if CPU/mem permits; request quota increase when quota is proven blocking.
8. **Observe post-change:** 429s, user-visible SLOs, attempt counts, CPU/mem, RDS connections, OSS errors, queue age, and billing. Roll back immediately if you merely turned 429s into DB timeouts.
9. **Escalate:** for unresolvable regional limits, outages, or data-integrity risks, engage the incident commander and Alibaba Cloud support via official channels.

### 6.3. Avoid Confusing Different Quota Knobs

There are at least three distinct changes:

- **Increasing Function Maximum Instances:** lifts the function's self-imposed cap, **without** raising total account quota or regional scale-out rate.
- **Requesting a Quota Center increase:** expands managed service quotas upon approval, **without** proving RDS/OSS/downstream systems can absorb the load.
- **Increasing Instance Concurrency:** packs more requests onto one instance, reducing new-instance demand **when workload characteristics allow**; adds zero vCPUs and can increase contention/memory usage.
- **Increasing Minimum Instances / Provisioned GPU capacity:** raises warm baseline capacity to cut cold starts, carrying **fixed/idle cost** and not automatically absorbing every burst.

If you do not know which limit broke, do not change all four simultaneously. Before each change, document **hypothesis → expected metric → rollback condition → approval**, and canary on an appropriate alias/test function.

### 6.4. Quick Capacity Planning for Traffic Spikes

Suppose `shop-api` receives **240 requests/s** at peak with average execution time **0.25 s** on a stably measured system:

\[
L = 240 \times 0.25 = 60\ \text{concurrent requests}
\]

With custom runtime `C=10`, at least \(\lceil 60/10\rceil=6\) instances are theoretically required. Accounting for peaks and overhead, the team might evaluate **8 minimum instances** before an event while keeping elastic scale-out within regional quota and DB limits. However:

- If p99 nears 2 s or arrivals jump to 600/s within a single minute, 8 instances will be entirely insufficient.
- If each instance only has 0.5 vCPU, 10 concurrent CPU-heavy requests can raise latency, feeding a feedback loop in both \(W\) and \(L\).
- If each instance maintains a Hikari pool of 15 connections, 8 instances can open up to **120 connections**; scaling elastically to 40 instances can open **600 connections** under saturation.
- If the function shares account/region quotas with other functions, cost and remaining quota must be shared.

**Right approach:** load-test with realistic request shapes; measure CPU/mem/network/DB, 429s, and p99; treat Little's Law purely as a **first-pass estimate**, never an SLA.

## 7. Async Invocation and Triggers: Don't Turn 429 into an Event Storm

Functions can be triggered by OSS events, EventBridge, API Gateway, RocketMQ, or invoked via synchronous/asynchronous APIs. Retry behavior **depends on invocation mode**—you cannot copy HTTP retry rules blindly onto every event source.

### 7.1. Synchronous vs. Asynchronous Invocation

Per 2026 Function Compute **Configure a retry mechanism** and **Asynchronous invocation** docs:

| Mode | Documented Default Behavior | Operational Implication |
|---|---|---|
| **Synchronous invocation** | FC **does not automatically retry** failed requests. | If the client retries, enforce idempotency, deadlines, and backoff. |
| **Asynchronous function errors** | Retries automatically, defaulting to up to **3 retries** for handled/unhandled invocation errors; configurable under task mode. | Requires idempotent handlers, DLQ/failure destinations, and duplicate side-effect protection. |
| **Async concurrency limit exceeded** | Docs describe exponential backoff retrying for up to **5 hours** on concurrency-exceeded errors. | Delayed execution risk; evaluate **message lifetime** and business deadlines. |
| **Async internal/platform errors** | Error-specific behavior; some cases do not retry. | Never assume every failure is re-queued by the service. |
| **Callback to destination failed** | Retry policy differs by callback/error type; consult docs. | The handler may have succeeded even though destination delivery failed. |

For async invocations, **Maximum Retries** and **Maximum Message Lifetime** must match business rules. 2026 documentation notes configurable task-mode Maximum Retries from 0 to 8 (default 3) and Maximum Message Lifetime in seconds (default **86,400 seconds**) within supported bounds. **Never assume** a payment event remains valid for replay 24 hours later.

For OSS events or external triggers, examine the trigger source's own delivery/retry semantics too. You may have **two retry layers**: event source plus FC async queue. Handlers must enforce durable deduplication via event IDs/idempotency keys whenever producing side effects.

### 7.2. Upstream Backpressure and Async Backlog

~~~mermaid
flowchart TD
  A[OSS / EventBridge / client events] --> B[Admission / rate control]
  B --> C[FC async invocation queue]
  C --> D{FC capacity available?}
  D -->|Yes| E[Invoke worker]
  D -->|No| F[Backoff / queue / throttling]
  F --> C
  E --> G{Success?}
  G -->|Yes| H[Ack / completion]
  G -->|Transient error| I[Bounded retry per policy]
  I --> C
  G -->|Permanent error / TTL expired| J[Failure destination / DLQ / audit]
~~~

This diagram is **conceptual**, not an exact depiction of every internal hop inside OSS triggers or FC queues. Never assume triggers deliver exactly once.

**Handling 1,000 OSS objects arriving in seconds:**

1. **Measure arrival rate and backlog:** new events, oldest queued message age, retries, DLQ/failure destinations, and worker throughput.
2. **Partition workloads:** quick small objects can finish rapidly; large objects belong in task/async mode with bounded limits and timeouts rather than 30-minute synchronous HTTP calls.
3. **Choose suitable concurrency:** for CPU-bound image transforms, overly high `C` saturates CPU; more instances with lower `C` can outperform.
4. **Bound downstream DB writes/calls:** cap in-flight downstream operations; checkpoint progress for long jobs.
5. **Isolate poison events:** malformed payloads must not retry indefinitely; route them to a failure destination or DLQ with an assigned owner.
6. **Idempotency:** if the same object event replays, construct a key from object key + version/event ID per source semantics and persist completion state durably to avoid duplicate outputs or billing.
7. **Drain backlogs safely:** do not jump from 10 to 1,000 workers instantly if RDS or an external API caps out at 100 writes/s; rate-limit at the sink.
8. **Monitor cost:** retries, redundant work, and long message lifetimes increase both spend and completion time.

### 7.3. Edge Failure Scenarios

**Function Error vs. throttling:** a handler hit by `FunctionOOMError` on large images will not be cured by raising function max instances. Inspect memory usage, image size, batch size, and algorithm; retrying an OOM payload only increases spend.

**Function timeout:** extending execution timeout does not cure blocked networks, deadlocks, or runaway SQL queries. Measure latency, pool waits, API timeouts, and enforce business deadlines.

**Asynchronous destination failure:** the function finished processing, yet callback delivery to EventBridge/RocketMQ failed. Callback retries can redeliver the success payload; downstream consumers must be idempotent with correlation IDs.

**Quota exhausted while payloads remain queued:** verify queue retention/maximum message lifetime and event states—never claim "no events were lost" without evidence. Events may be dead-lettered or discarded depending on config.

## 8. Downstream and VPC: Concurrency Extends Beyond FC

### 8.1. RDS Connection Budget

In Java Spring Boot, each FC instance typically holds a **HikariCP** pool. During rapid scale-out, potential connections scale as:

\[
\mathrm{DBConnPossible} \approx
I_{\mathrm{active}}\times \mathrm{PoolMaxPerInstance}
+ \mathrm{OtherClients}
\]

For example, 30 instances with max pool size 12 plus 80 connections from other services yields:

\[
30\times12+80=440\ \text{connections}
\]

If RDS has a lower ceiling, startups/requests receive `Too many connections` or time out. Slow requests can trigger even more FC instances, worsening the connection storm.

Compact HikariCP **lab example** (not universal defaults):

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 4
      minimum-idle: 0
      connection-timeout: 1000
      validation-timeout: 1000
      max-lifetime: 1200000
~~~

- `maximum-pool-size` must account jointly for max FC instances, query latency, and sibling services sharing RDS.
- `connection-timeout` bounds **waiting for a pool connection**, not SQL execution timeout; enforce JDBC query/transaction timeouts separately.
- `minimum-idle: 0` avoids idle open connections when quiet, though initial requests incur connection setup latency; benchmark both cold and warm paths.
- Under high per-instance concurrency, too small a pool inflates queue wait; do not blindly shrink the pool if SLO/throughput requires otherwise.
- If startup/Initializer opens connections eagerly, pre-warming many instances creates a connection burst before user traffic even arrives.

### 8.2. VPC, vSwitch, IPs, NAT, and Outbound APIs

Function Compute often joins a VPC to reach RDS/NAS/ECS or private endpoints. When scaling instance counts:

1. Verify **VPC/vSwitch/SG** match region, AZ, and permitted routes; never open `0.0.0.0/0` merely to work around connection timeouts.
2. Check **available IP addresses** in the vSwitch. FC instance concurrency docs note requiring at least **two available IPs** when using VPC; high-scale deployments must size subnet capacity far above that minimum.
3. If outbound traffic uses NAT/EIP to reach the Internet, check SNAT port exhaustion, NAT throughput, DNS, and proxies/certs; these issues slow both cold and warm invocations.
4. For OSS/Alibaba Cloud APIs, evaluate region/VPC-supported endpoints, authenticate via RAM roles/STS, and preserve least privilege.
5. For ACR image pulls, NAS mounts, or OSS remote model loads, inspect the init-time network path and latency.
6. Execute any VPC/vSwitch/SG changes through change review, checking subnet routing and sibling production functions rather than flipping multiple paths at once.

### 8.3. JVM, Thread Safety, and Resource Sharing

When increasing `Instance Concurrency` > 1:

- Never store `currentUser`, `orderId`, raw request bodies, or tokens in mutable static/singleton fields. Concurrent requests will overwrite them, causing **cross-tenant data leakage**.
- Use singleton DI only for **thread-safe clients** and immutable config; isolate per-request context cleanly and clear it when the request completes.
- Audit connection pools, HTTP keep-alive reuse, thread pools, blocking I/O, JVM heap/direct memory, and GC; running multiple requests per instance does not grant extra CPU cores.
- For CPU-heavy image processing, benchmark throughput and p99 at `C=1/2/4` instead of setting 200.
- Protect secrets via RAM/STS/KMS and avoid caching expired credentials long-term; function lifecycles give no guarantee an instance lives forever.
- Never trust the instance's local filesystem as durable storage; temporary files vanish on reclamation. Use OSS/RDS/NAS according to persistence needs.

### 8.4. When Lowering Concurrency Beats Raising FC Quota

Suppose RDS usefully supports 150 concurrent queries. With 50 FC instances at `C=10` calling RDS per request, up to **500 concurrent requests contend for the DB**. Raising FC max instances to 100 may briefly relieve FC queue pressure while causing RDS latency to skyrocket, followed by retry storms.

Coordinate controls across layers:
- **Function max instances / instance concurrency** as the FC-side guardrail;
- **Hikari max pool and query timeouts** to protect the DB;
- **Rate limiting / semaphores / bulkheads** around dependencies;
- **Circuit breakers** when RDS degrades so requests stop piling up;
- **Async buffering** for deferrable work;
- **SLO prioritization**: checkout outranks batch image metadata when sharing RDS.

There is no universal `C` or max-instances setting. The objective is **completing meaningful requests within SLO while keeping dependencies stable**, not merely achieving zero FC 429s.

## 9. Integrated Decision Tree and Runbook RB-FC-DEPENDENCY

When an alert shows both latency and 429s rising, isolate the **primary cause** from symptoms:

~~~mermaid
flowchart TD
  A[FC timeouts / latency / 429s rising] --> B{FC throttling code / ResourceExhausted?}
  B -->|Yes| C[Quota Center + max instances + burst/growth]
  C --> D{FC limit reached?}
  D -->|Yes| E[RB-FC-429: load shape, quota, prewarm, producer rate]
  D -->|Unconfirmed| F[Check gateway/app/OSS/RDS 429s]
  B -->|No| G{isColdStart rises alongside p99?}
  G -->|Yes| H[RB-FC-COLD: artifact/init/memory/min instances]
  G -->|No| I[Measure warm latency and downstream traces]
  I --> J{DB/OSS/network or app CPU slow?}
  J -->|Yes| K[RB-FC-DEPENDENCY]
  J -->|Unclear| L[Add metrics, synthetic tests, traces, align timeline]
  H --> M[Canary + measure cold/warm + cost]
  E --> M
  F --> M
  K --> M
  M --> N{SLO, correctness, and cost all pass?}
  N -->|Yes| O[Close after observation]
  N -->|No| P[Rollback / escalate]
~~~

### 9.1. RB-FC-DEPENDENCY: High Warm Latency Without Cold-Start Proof

**Trigger:** p99 degrades even with `isColdStart=false`, high instance CPU/memory/queue wait, or slow RDS/OSS/HTTP dependencies. **Owner:** service owner + DBA/network/platform per dependency.

1. Compare **warm** vs. **cold** p95/p99, segmented by HTTP route and workload. If warm requests already miss SLO, min instances only mask part of the problem.
2. Inspect ARMS traces or app instrumentation: RDS query time, pool acquisition wait, OSS request time, DNS/TLS handshakes, event processing, and GC.
3. Inspect instance-level CPU/memory/concurrent request count; if `C` increased recently, test lowering `C` on a canary alias instead of blindly raising Max Instances.
4. For RDS, measure connection count, active sessions, slow SQL, pool pending threads, lock waits, and max connections; check for connection storms from newly spawned instances.
5. For networking, verify VPC/vSwitch, free IPs, SGs/routes/NAT, and registry/OSS endpoints; distinguish container init errors from runtime request errors.
6. Apply **concurrency limiters/bulkheads** at callers, bounded retries, and caching where business-safe; avoid retrying writes/charges when timeouts occur after commits might have succeeded.
7. If degradation started after a release, roll back the image/config/alias per data-compatibility plans; never rush risky schema or secret edits.
8. After mitigation, verify **request errors, latency, RDS pool health, network errors, CPU/heap, and data correctness**. Turning FC 429s into RDS timeouts fails verification.

### 9.2. Stopping Risky Changes Early

Responders should **halt and escalate** if:

- Signs of duplicate writes/charges appear (e.g., request committed server-side while client timed out).
- Switching an alias or container image risks schema or serialization incompatibility.
- Someone proposes multiplying FC concurrency while RDS is already saturated.
- Broad quota changes are requested before confirming whether 429 comes from gateway, FC, or downstream.
- Remediation involves widening RAM/KMS/VPC security groups or opening public access.
- Telemetry is missing while critical transactions are impacted.
- Raising minimum/maximum instances breaches the approved budget cap.

In these cases, prioritize **shedding non-essential traffic, preserving evidence, and alerting the incident commander and data owners**. Never assume an action is safe merely because the pipeline has a rollback button.

## 10. Retries, Timeouts, and Preventing Retry Storms

### 10.1. Never Retry 429 Blindly

An FC 429 often signals scaling limits under pressure. If every client immediately retries while incoming load grows exponentially, recovery becomes harder.

**Minimum policy for synchronous GETs or proven-idempotent operations:**

- Cap at **two total attempts including the initial call** in this example (not an FC default).
- Retry only eligible transient failures (selected 429/502/503/504 and network errors); never retry 400/401/403 or validation errors.
- Apply **exponential backoff + full jitter** within the remaining deadline.
- Honor `Retry-After` when valid, yet never retry if doing so exceeds the caller deadline.
- Enforce a **route/dependency-wide retry budget**—for example, at most 5% extra retry attempts per window plus burst caps—rather than unbounded budgets per Pod.
- Pass an `operation_id`/idempotency key and verify post-conditions for write/async side effects.
- Rate-limit upstream triggers so load does not keep spiking faster than scaling can catch up.

SDK-independent pseudocode example:

~~~text
invokeWithBudget(operation, deadline):
    attempt = 1
    while attempt <= 2:
        if deadlineExpired() or operationCancelled():
            return DEADLINE_EXCEEDED

        result = invokeFcWithPerAttemptTimeout(min(remainingBudget(), attemptCap))
        if result.success:
            return result
        if not retryable(result.code):
            return result
        if not operation.isIdempotentOrProtected:
            return NEEDS_RECONCILIATION
        if attempt == 2:
            return result

        jitter = randomBetween(0, min(200ms, remainingBudget()))
        if not globalRetryBudget.tryConsumeOneToken():
            return RETRY_BUDGET_EXHAUSTED
        if remainingBudget() <= jitter + minimumUsefulAttemptTime + responseReserve:
            return DEADLINE_EXCEEDED

        sleep(jitter)
        attempt = attempt + 1
~~~

This pseudocode illustrates **principles**, not runnable FC SDK code. If a trigger or SDK already performs automatic retries, include them in the total budget; never wrap an outer retry loop around an inner retry loop silently.

### 10.2. Idempotency for OSS Events, Order Writes, and Payments

**Example:** OSS emits `ObjectCreated` for `invoices/INV-001.pdf`; `image-processor` completes work then times out before ACKing. The event is redelivered. If the handler writes results and sends emails without deduplication, customers receive duplicate emails.

Design:

1. Construct a stable **business operation key**: e.g., `bucket + object key + object version/event identifier` per source and versioning semantics; never generate a fresh timestamp key per retry.
2. Track `NEW → PROCESSING → COMPLETED` in durable storage with uniqueness constraints/transactions or compare-and-swap, plus lease recovery for crashed workers.
3. If already `COMPLETED`, skip duplicate side effects while returning success per trigger contract.
4. If an external side effect succeeded but local ACK state was lost, query the external provider using the idempotency key/transaction ID before retrying.
5. Enforce business deadlines, message lifetimes, DLQs, and audits; avoid bulk-replaying expired events.
6. Protect shared storage against concurrent workers with DB unique constraints/locks/fencing tokens—never an in-memory boolean.

**Exactly-once delivery cannot be assumed.** Design for **at-least-once delivery and replays**, especially when triggers or the platform retry automatically.

### 10.3. Shaping Upstream Bursts

For API Gateway or application traffic:

- Rate-limit by route/tenant/priority and return `Retry-After` where appropriate.
- Separate max concurrency between critical requests and batch work so batch traffic cannot starve checkout's RDS pool.
- Offload deferrable work to async invocations/queues with TTLs, failure destinations, and backpressure rather than turning all HTTP endpoints into unbounded long-running jobs.
- Stagger scheduled campaigns over time instead of firing 10,000 timers at the exact same second.
- Set a **load-shedding threshold** to reject new events when queue age breaches SLO, preventing unrecoverable backlogs.

For OSS/EventBridge:

- Check trigger service rate/quotas, delivery errors, and whether FC runs synchronously or asynchronously.
- When large object bursts arrive together, insert an approved intermediate queue/buffer to smooth load where architecture permits; never emit duplicate events to force throughput.
- Before raising parallelism, verify downstream capacity including RDS, NAS, OSS API limits, and FC account/region quotas.

## 11. Observability, Alerting, and Controlled Changes

### 11.1. Production Function Dashboard Layout

Split dashboards into five panels sliced by **alias/version + region + trigger type** so distinct traffic flows are never mixed:

| Group | Metrics / Questions | Usage |
|---|---|---|
| **User impact** | RPS, success rate, 4xx/5xx, p50/p95/p99 latency, synthetic checks. | Are real users hitting errors or slowness? |
| **Cold starts** | `isColdStart` ratio, startup stage durations, instance creation/churn. | Are cold starts driving tail latency? |
| **FC capacity** | Concurrent requests, active instances, min/max, throttled requests, function/regional quotas. | Which ceiling is closest? |
| **Instance health** | vCPU/memory/network, OOMs, function timeouts, initialization failures. | Are instances overloaded or failing startup? |
| **Downstream + cost** | RDS pool wait, SQL latency, OSS errors, async queue lag, billed instance duration/cost. | How does FC scaling impact dependencies and spend? |

**Suggested metric names (not default FC metric names):**
`fc_cold_start_ratio`, `fc_throttled_requests_total`, `fc_instance_concurrent_requests`, `fc_app_startup_ms`, `fc_downstream_pool_wait_ms`, `fc_async_oldest_event_age_seconds`, and `fc_billed_idle_instance_hours`. Document the actual mapping to FC logs/CloudMonitor/ARMS/SLS in implementation; do not assume FC emits these exact names automatically.

### 11.2. Sample Alert Rules

| Alert | Illustrative Lab Condition | Action |
|---|---|---|
| High cold-start latency | `cold_ratio > 10%` and p95 > SLO for 10 min with sufficient request count. | RB-FC-COLD; compare cold/warm, deploys, and scaling policy. |
| FC throttling | FC `ResourceExhausted` > 1% of requests over 5 min. | RB-FC-429; inspect quotas/function max/burst before raising caps. |
| Instance CPU/memory saturation | Sustained CPU > 85% or memory > 90% alongside rising latency. | RB-FC-DEPENDENCY; inspect `C`/spec/GC. |
| RDS connection storm | Rising Hikari pending count and RDS nearing max connections after FC scale-out. | Enforce rate/concurrency limits and follow DB runbook. |
| Async queue deadline risk | Oldest event age > 80% of processing SLA. | Throttle producers, inspect batch/poison events. |
| Logging gap | Request-level metrics missing despite active ingress traffic. | Repair SLS ingest/permissions/telemetry; rely on synthetic fallback checks. |
| Cost anomaly | Minimum instances > 0 off-hours while traffic is near zero. | Verify schedule, SLO, and idle billing; do not scale to 0 blindly if production needs it. |

These are **illustrative design thresholds**, not Alibaba Cloud specifications. If 1 of 5 requests is cold, the ratio is 20%, which is too small a sample to declare a major outage. For low-QPS critical endpoints, pair synthetic checks and on-call context with rate alerts.

### 11.3. Treating Configuration Changes as Experiments

Every change (memory, `C`, min instances, max instances, image, initializer, alias) needs:

1. **Baseline:** current config, alias, code hash, region/quota, RPS, cold ratio, p99, 429s, and billing.
2. **Hypothesis:** e.g., "cold requests spend 800 ms in Spring startup; raising vCPU will cut cold p99 by 30%."
3. **Change scope:** canary alias/version or lab, changing **one parameter group at a time** where possible, with bounded resource/cost limits.
4. **Load shape:** consistent warm/cold mix, identical HTTP/OSS path and payload sizes, enough iterations.
5. **Verification:** lower cold starts **without** degrading warm latency or 429s; downstream health and security controls hold.
6. **Rollback:** revert to known-good image/spec/policy on regression; save change ID and request/log evidence.
7. **Promotion:** full rollout only after observation and approval; test separate accounts/regions individually because quotas and VPC capacity differ.

**Important:** when increasing `Minimum Instances`, wait until instances actually become ready before sampling latency. When increasing `Max Instances`, bound synthetic load so testing does not saturate RDS connections.

## 12. Cost vs. Latency Tradeoffs

Function Compute bills by **resource specification × usage duration and instance state**, plus ancillary services such as SLS, network, OSS, RDS, and monitoring. 2026 billing docs describe active/idle (shallow hibernation) billing, minimum-instance policies, and delayed release/minimum hourly charges in supported regions/modes.

### 12.1. Minimum Instances Cut Cold Starts, Not Cost

Suppose a CPU function with `min=0` gets only 20 requests in an hour. Setting `min=2` around the clock keeps capacity warm to reduce cold starts, **while idle instance time still incurs charges under service pricing rules**. Because unit rates vary by vCPU/memory/region/state and billing mode, you cannot multiply "2 instances × 24 hours" by an arbitrary rate to claim exact bills.

Teams should track:

- Cold-start ratio and user-visible p99 **before vs. after** enabling minimum instances.
- Active/idle/shallow-hibernation instance hours, spec tier, and policy-held counts.
- Cost delta per **1,000 successful requests**, including downstream and retry overhead.
- Business value: did lower tail latency or fewer errors actually meet the SLO?
- Behavior of scheduled policies on weekends, holidays, and across user timezones.

For business-hours APIs, you can **schedule `minimum > 0` ahead of working hours** and scale back to 0 overnight if off-hours cold starts are acceptable. For 24/7 webhook receivers with strict SLOs, avoid scale-to-zero solely because average traffic is low.

### 12.2. System-Wide Optimization Tradeoffs

| Adjustment | Potential Improvement | Cost / Risk |
|---|---|---|
| Shrink ZIP/JAR/image | Faster artifact fetch/init, lower storage/network. | Requires dependency testing and reproducible builds. |
| Raise vCPU/memory | Faster JVM startup and execution. | Higher per-spec unit rate; won't fix network bottlenecks. |
| Enable CPU minimum instances | Fewer cold starts within baseline capacity. | Idle/hibernation charges and quota consumption. |
| Use GPU provisioned pool | Eliminates model cold starts within reserved capacity. | Subscription/resident pool cost and GPU quota. |
| Raise instance concurrency | Fewer new instances and cold starts for I/O-bound workloads. | CPU/heap/thread contention and DB pool saturation. |
| Raise function max instances | Runs more concurrent instances if regional quota allows. | Higher downstream QPS/connections and spend; doesn't speed scale-out rate. |
| Buffer async events | Absorbs bursts and avoids synchronous 429s. | Higher queue latency, TTL/DLQ management, storage, complexity. |
| Increase retries | Recovers certain transient errors. | Amplifies load and spend; duplicate side effects. |
| Split accounts/regions architecturally | Isolates quotas and blast radius. | Harder data consistency, networking, IAM, DR, and billing governance. |

Optimize jointly for **SLO + correctness + cost**. A "zero cold starts" setup that burns high fixed spend while still overloading RDS is not a good architecture.

## 13. Hands-On Lab: Resolving Cold Starts and 429s for Spring Boot FC

**Scenario:** `shop-api` is a Function Compute Web Function running Java/Spring Boot in Custom Runtime in a lab region, calling RDS MySQL or a mock DB and shipping logs to SLS. `image-processor` processes mock objects from an OSS trigger. Goals: keep latency within a simulated SLO, avoid duplicate writes on retry, and stay within budget.

**Safety boundaries:** use only an **Alibaba Cloud lab account** and synthetic data; never load-test production functions, RDS, domains, or OSS buckets. Establish a budget cap, owner, teardown time, and rollback plan. Simulate throttling only via **mocks/stubs or approved lab function quotas**—never intentionally exhaust shared regional account quotas.

### 13.1. Preparing Two Functions and Telemetry

1. Create `shop-api-lab` as a **Web Function** in **Custom Runtime** using CPU elastic instances, a least-privilege RAM role, and VPC/vSwitch/SG if the mock RDS lives in VPC.
2. Deploy a Spring Boot app with two routes:
   - `GET /health`: returns 200 when ready, touches no DB, and performs zero writes.
   - `GET /catalog/sample`: returns mock data; includes a lab-only flag to simulate occasional slow calls or 503s.
3. Enable **Function Compute monitoring**, SLS logs, and request-level metrics; log `event=app_startup_ready startup_ms=...`.
4. Build a dashboard tracking request count, `isColdStart` ratio, p95/p99, 429s, instance concurrency/CPU/memory, and alias-filtered logs.
5. Create `image-processor-lab` with an OSS trigger or approved direct async invocation; add stable idempotency keys/event IDs and a failure destination/DLQ where supported.
6. Snapshot baseline configuration: function max instances, instance concurrency `C`, vCPU/memory, minimum instances, code/image digest, version, VPC, and Quota Center limits.
7. Confirm RDS/OSS/test endpoints hold zero real PII, no tokens/AccessKeys appear in logs, and a cleanup plan is documented.

### 13.2. Verification Test Matrix

| Test | Lab Action | Evidence to Capture | Expected Outcome |
|---|---|---|---|
| **T01 Cold baseline** | Set `Minimum=0`; invoke after an idle period. | `isColdStart`, startup log, p95, instance ID. | Cold vs. warm clearly separated without guesswork. |
| **T02 Warm request** | Send steady requests after instance is warm. | Cold flag, execution duration, dependency trace. | Lower latency on warm path when startup was the bottleneck. |
| **T03 CPU prewarm** | Set `Minimum=2` on lab alias, wait until ready, test same shape. | Cold ratio, p99, idle cost, instance count. | Cold-start tail drops within the 2-instance capacity. |
| **T04 Version change** | Deploy small JAR/image bump with updated startup marker. | Alias/digest, time to ready, cold ratio. | Detects startup regressions per release. |
| **T05 CPU/memory** | Compare two approved specs under identical input/traffic. | Startup, CPU/heap, cost per request. | Pick balanced spec on latency + cost, not blindly max spec. |
| **T06 Instance concurrency** | Compare `C=1`, `4`, `10` on Custom Runtime. | In-flight count, p99, vCPU/memory, 429s, DB pool pending. | Demonstrates I/O-bound vs. CPU-bound tradeoffs. |
| **T07 Function max cap** | Set low lab function max-instances with light load. | FC error code, instance count, non-handler errors. | Distinguishes FC throttling from app-level 429s. |
| **T08 Regional quota** | Check Quota Center and simulate quota responses via mock. | Quotas, request errors, scaling history. | Avoids blind quota bumps or exhausting real account limits. |
| **T09 Scale-out spike** | Step RPS upward cautiously with a stop condition. | Burst instances/growth rate, latency, 429s. | Distinguishes scale-out velocity limits from total quota. |
| **T10 RDS bottleneck** | Inject 700 ms DB delay stub with a small pool limit. | Hikari pending, warm latency, DB load. | Prevents blaming cold starts for downstream delays. |
| **T11 VPC/IP issue** | Simulate broken network path or mock socket timeout. | VPC error, free IPs, connection errors. | Shows min instances cannot fix network/permission bugs. |
| **T12 Async OSS burst** | Upload 50 mock objects with controlled trigger settings. | Async queue age, retries, completion IDs. | Zero lost events or duplicate business side effects. |
| **T13 Poison event** | Inject one malformed mock payload. | Error type, retries, failure destination. | Stops per retry/TTL policy and lands in manual review path. |
| **T14 Lost response** | Mock server-side commit paired with client timeout. | Idempotency store and object IDs. | Retries never generate duplicate invoices/files. |
| **T15 Billing** | Compare `min=0` vs. `min>0` over matching windows. | Active/idle billed duration, instance count, bill. | Evidence-backed cost vs. savings report. |
| **T16 Rollback** | Revert canary config to pre-change baseline. | Prior alias/config, metrics, health. | SLO and downstream stability preserved after rollback. |

If any test lacks complete logs/metrics, record **INCONCLUSIVE**—never mark PASS by assumption.

### 13.3. k6 Script Example for Lab GET Route Only

Use k6 or an equivalent tool **only when installed and approved by the environment owner**. This **read-only, credential-free** example uses a short ramp for small lab environments. Never point it at production endpoints.

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    lab_ramp: {
      executor: 'ramping-arrival-rate',
      startRate: 1,
      timeUnit: '1s',
      preAllocatedVUs: 10,
      maxVUs: 30,
      stages: [
        { target: 3, duration: '30s' },
        { target: 10, duration: '1m' },
        { target: 3, duration: '30s' },
        { target: 0, duration: '10s' },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.05'],
  },
};

const base = __ENV.LAB_FUNCTION_URL;

export default function () {
  if (!base || !base.startsWith('https://')) {
    throw new Error('LAB_FUNCTION_URL must be a trusted HTTPS lab endpoint');
  }

  const r = http.get(base + '/catalog/sample', {
    timeout: '3s',
    tags: { experiment: 'fc-cold-concurrency-lab' },
  });

  check(r, {
    'status 200 or expected throttling': (x) =>
      x.status === 200 || x.status === 429,
  });
  sleep(0.1);
}
~~~

**Lab safety notes:**
- The script does not verify the hostname against a real allowlist; operators **must verify manually** that `LAB_FUNCTION_URL` is an authorized lab resource.
- Allowing 429 in `check` only avoids failing early during measurement—**it does not mean 429 is a successful lab result**. Track 429 rate against acceptance criteria separately.
- Load-test clients or gateways may perform hidden retries; audit configs before comparing attempt counts.
- Keep RPS low and abort immediately on rising errors, shared-RDS impact, budget overrun, or regional quota warnings.
- If the URL contains tokens/signatures, never print it in logs/scripts/reports and never commit environment variables to repositories.

### 13.4. Sample Acceptance Report

~~~yaml
# Report template, NOT an FC deployment config.
experiment_id: "FC-LAB-2026-11-29-01"
environment: "lab"
region: "<approved-region>"
function: "shop-api-lab"
qualifier: "canary"
changes:
  before:
    instance_concurrency: 1
    minimum_instances: 0
  after:
    instance_concurrency: 4
    minimum_instances: 2
observations:
  requests: "<measured>"
  cold_ratio_before: "<measured>"
  cold_ratio_after: "<measured>"
  p95_before_ms: "<measured>"
  p95_after_ms: "<measured>"
  fc_429_before: "<measured>"
  fc_429_after: "<measured>"
  max_rds_connections: "<measured>"
  cost_per_1000_requests: "<measured>"
  duplicate_business_side_effects: 0
acceptance:
  user_slo_met: "<true-or-false>"
  no_throttle_regression: "<true-or-false>"
  downstream_stable: "<true-or-false>"
  budget_ok: "<true-or-false>"
  rollback_test_passed: "<true-or-false>"
status: "INCONCLUSIVE"
~~~

This is a **reporting schema** for learners to populate with real measurements; `duplicate_business_side_effects: 0` represents the expected target to prove. Flip `status` to `PASS` only when full evidence exists and an accountable owner approves it.

### 13.5. Lab Completion Criteria

- Correctly distinguish FC platform 429 from app/downstream 429 using **error codes + requests/logs/traces**.
- Compute cold-start ratio from request-level metrics while documenting missing/sampled data.
- Test CPU Minimum Instances/Instance Concurrency on the proper runtime without confusing them with GPU Provisioned pools.
- Produce a capacity plan grounded in measured QPS/latency/concurrency and constrained by DB/CPU/regional quotas.
- Verify post-optimization p95/p99, error rate, 429s, DB connections, and spend stay within thresholds.
- Ensure async event retries and message lifetimes neither drop nor duplicate business effects.
- Document canary, rollback config, incident notes, and escalation path.
- Avoid runaway spend; clean up lab resources and disable unused scaling policies/test triggers.

## 14. Common Mistakes

**"Cold starts increased, so Function Compute is having an outage."** Cold starts are normal behavior on instance creation. Intervene only when SLOs suffer with supporting evidence; distinguish cold starts from init or network failures.

**"Increasing `Memory` always eliminates cold starts."** More vCPU/memory can speed JVM startup, yet does not fix slow image pulls, dependency timeouts, or faulty startup commands. Benchmark and track costs.

**"Setting `instance concurrency=200` processes 200 requests/s."** That is **concurrent requests per instance**, not throughput. RPS depends on latency, CPU, request shape, and downstream systems; excessive `C` can worsen p99.

**"Every runtime supports multi-concurrency."** In 2026 FC docs, built-in runtimes do not support single-instance concurrency tuning the way Custom Runtime/Custom Container do.

**"Minimum Instances and Provisioned Instances are the same SKU."** CPU elastic functions use Minimum Instances; dedicated Provisioned pools in current instance-type docs apply to supported GPU functions.

**"Raising regional quota stops all 429s."** If the bottleneck is burst growth rate, function max-instance cap, or RDS throttling, a higher regional ceiling solves nothing.

**"HTTP 429 proves application code ran."** FC can reject requests before entering the handler; gateways/apps can also emit 429. Always identify the emitter.

**"On 429, immediately retry every request."** Synchronized retries amplify load, especially when event triggers also retry. Enforce bounded backoff/jitter and idempotency.

**"Having an async queue means events are never lost."** Message lifetime, failure destinations, DLQs, trigger semantics, and permissions can all cause drops or skips; monitor and audit end to end.

**"Scaling out makes RDS healthier."** More instances open more DB connections and can cause connection storms; measure downstream headroom before scaling FC.

**"Adding `Thread.sleep` in Initializer avoids cold starts."** It only stretches initialization time, solves nothing, and risks breaching startup timeouts.

**"Periodic pings keep a function warm forever."** Pings incur cost, cannot pre-warm all instances or versions, and do not replace Minimum Instances policies.

**"FC instances store state on local disk like ECS."** Elastic instances can be reclaimed at any time; local ephemeral disks are never durable storage.

**"No logs means no errors."** FC platform throttling can trigger prior to handler execution, and SLS ingest/permission bugs can drop logs. Configure no-data alerts and secondary metrics.

**"Reducing cold-start ratio is enough to close the incident."** Verify user-visible SLOs, async completion, downstream health, data correctness, and billing too.

## 15. Production-Ready Checklist

- [ ] Correct function name, alias/version, region, runtime, and trigger type identified.
- [ ] Defined latency/error SLOs and/or async completion targets with assigned owners and on-call.
- [ ] FC request-level metric logs (`isColdStart`), instance-level metrics, and CloudMonitor/SLS correlation enabled.
- [ ] Cold vs. warm latency, startup duration, errors, 429s, concurrent requests, and instance counts tracked.
- [ ] Function/account/region quotas, burst/growth limits, vCPU/memory, and VPC IP capacity verified.
- [ ] Source of 429s clearly isolated among FC, gateway, application, and downstream.
- [ ] Custom Runtime/Container concurrency load-tested for CPU/memory/DB pools and thread safety.
- [ ] CPU Minimum Instances configured on the proper alias and schedule with cost caps and rollback.
- [ ] GPU Provisioned Instances (if used) sized for capacity, regional/hardware support, and billing.
- [ ] Artifact/image/init durations measured; startup code has no unbounded network or DB waits.
- [ ] Deadlines, bounded retries, jitter, retry budgets, and idempotency enforced on writes/events.
- [ ] Async invocations/triggers configured with message lifetimes, retries, failure destinations/DLQs, and queue-age alerts.
- [ ] FC max instances capped within RDS/OSS/network tolerance.
- [ ] Appropriate VPC SGs/routes, RAM role/STS, secrets hygiene, and SLS retention/audit in place.
- [ ] Canary/change review, before–after measurement, and stop conditions defined for SLO/cost/downstream degradation.
- [ ] Tested cold-after-idle, post-deploy, peak-burst, quota cap, 429, OOM, timeout, async replay, and rollback.
- [ ] Escalation runbook and support ticket template capturing error code, request ID, region, timestamp, and quota evidence ready.
- [ ] Cleanup plan for lab/test functions, temporary minimum-instance policies, triggers, and test storage.

## 16. Official References

The Function Compute references below reflect **limits and terminology published in 2026**. Before implementation, always check the docs for your exact runtime/function type, region, Quota Center, IAM policies, and account status. Never hardcode default quotas into production designs.

1. [Function Compute — Best practices for optimizing cold starts](https://www.alibabacloud.com/help/en/functioncompute/best-practice-for-reducing-cold-start-latencies) (26/06/2026): cold-start causes, package size, memory, minimum instances, and latency.
2. [Function Compute — Why infrequently used functions take longer to invoke](https://www.alibabacloud.com/help/en/functioncompute/why-infrequently-used-functions-take-a-longer-period-of-time-to-invoke-1) (01/04/2026): invoking when no instance is warm.
3. [Function Compute — Instance types and specifications](https://www.alibabacloud.com/help/en/functioncompute/instance-types-and-specifications) (24/09/2026): CPU Elastic, GPU Provisioned/Mixed Mode, memory/CPU, and billing.
4. [Function Compute — Configure elastic policies for minimum instances](https://www.alibabacloud.com/help/en/functioncompute/configure-launch-snapshot-and-auto-scaling-rules) (08/07/2026): minimum instances, scheduled/threshold-based policies, and billing notes.
5. [Function Compute — Configure instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance) (21/08/2026): C=1–200 for supported runtimes, VPC/IPs, and `ResourceExhausted`.
6. [Function Compute — Instance scaling limits and elastic policies](https://www.alibabacloud.com/help/en/functioncompute/instance-scaling-restrictions-and-rules) (04/09/2026): burst/rate limits, function maximum, and dynamic scaling.
7. [Function Compute — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage) (2026): regional/vCPU/memory quotas and function resource limits.
8. [Function Compute — Request-level metric logs](https://www.alibabacloud.com/help/en/functioncompute/request-level-metric-logs) (2026): `isColdStart`, `instanceEvent`, and error types.
9. [Function Compute — Instance-level metrics](https://www.alibabacloud.com/help/en/functioncompute/instance-level-metrics) (04/08/2026): per-instance CPU/memory/network/concurrency.
10. [Function Compute — Instance lifecycle hook methods](https://www.alibabacloud.com/help/en/functioncompute/lifecycle-hooks-for-function-instances-4-1) (01/04/2026): Java Initializer and PreStop.
11. [Function Compute — Create a web function](https://www.alibabacloud.com/help/en/functioncompute/creating-a-web-function) (02/09/2026): Custom Runtime, Spring Boot web apps, specs, startup, logging, and networking.
12. [Function Compute — Custom Runtime principles](https://www.alibabacloud.com/help/en/functioncompute/principles-1) (01/04/2026): startup command/port and runtime initialization.
13. [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) (29/10/2026): retry behavior, message lifetime, and destinations.
14. [Function Compute — Configure a retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) (01/04/2026): no auto-retry for sync vs. error-specific async retries.
15. [Function Compute — Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc) (31/08/2026): active/idle billing, minimum instances, and costs.
16. [Function Compute — Changes to billing and delayed instance release](https://www.alibabacloud.com/help/en/functioncompute/product-change-description-on-optimizing-function-billing-mode) (2025–2026): idle/shallow hibernation, delayed release, and minimum hourly charges.
17. [Function Compute — Technology selection](https://www.alibabacloud.com/help/en/functioncompute/selection-of-method-to-create-functions) (09/09/2026): function types, built-in/custom runtime/container, and instance concurrency.
18. [Function Compute — Handle concurrent trigger events](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests) (09/09/2026): instance concurrency, prepared capacity, and scale-out limits.
