# Asynchronous Cloud Service Calls and Bounded Concurrency in Java on Alibaba Cloud

## 1. Context and Problem Statement

An online learning platform uses **Spring Boot** on **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)**, or **Serverless App Engine (SAE)**; assignment submissions live in **ApsaraDB RDS**, files in **Object Storage Service (OSS)**, and grading or media processing runs in **Function Compute (FC)**, **Simple Message Queue (SMQ, formerly MNS)**, or **ApsaraMQ for RocketMQ**.

A class of 2,000 students submits assignments within a few minutes. Having the synchronous API call image processing, grading, and notification services sequentially stretches HTTP request times and exhausts the thread pool. Suppose a team moves everything into `CompletableFuture.runAsync(...)` thinking the problem is solved; in reality:

- `ForkJoinPool.commonPool()` gets shared across unrelated, unbounded workloads.
- Each API request spawns hundreds of futures; **in-flight cloud requests** scale unchecked with active users.
- OpenAPI SDKs hit `Throttling`, RDS connection pools choke, and FC hits concurrency quotas.
- The API returns `202 Accepted` while pending work lives strictly in **process RAM**, so an ACK rolling restart wipes tasks out.
- Cloud async invocation **queue acceptance** does not guarantee the function actually executed successfully.
- Retried callbacks or redelivered messages after timeouts trigger **duplicate** grading side effects.
- Retries in Java, EventBridge, and FC stack together, creating "retry amplification."
- Even with a per-Pod concurrency cap of 20, 10 ACK Pods concurrently generate **200 in-flight requests** against the same downstream target.

This lesson belongs to the **"Service Integration in Java"** chapter of **CLOUD_PROVIDERS_ALIBABA**. The module covers deploying and operating Alibaba Cloud across accounts, RAM, VPC, ECS, OSS, RDS, containers, serverless, events, and FinOps. The focus here is picking the right **async programming model** and designing **backpressure + concurrency/rate budgets + reliable delivery** in Java.

### 1.1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Distinguish **non-blocking I/O**, **asynchronous Java control flow**, **background thread pools**, **cloud async invocation**, and **message-driven processing**.
2. Know when to choose the **Alibaba Cloud Java Async SDK**, synchronous Java SDK V2.0, Spring `WebClient`, FC async invocation, or messaging.
3. Initialize `com.aliyun.sdk.service.ecs20140526.AsyncClient` with credential providers, region/endpoint, and timeout/retry policies.
4. Invoke `DescribeInstances` returning `CompletableFuture<DescribeInstancesResponse>` and handle success and failure cleanly.
5. Use a `Semaphore`, bounded queue, or limiter to cap **in-flight concurrency** instead of spawning unbounded futures.
6. Distinguish concurrency from **requests per second (RPS/QPS)** and **cloud service quotas**.
7. Apply Little's Law (`L ≈ λ × W`) to size concurrency from latency and throughput.
8. Enforce deadlines, timeouts, cancellation, retry/backoff/jitter, and circuit breakers without causing retry storms.
9. Design message consumers that **ACK after business commit** using idempotency keys, DLQs, and replays.
10. Monitor backlogs, pool utilization, FC throttles, credential refreshes, request rates, latency, and costs.
11. Allocate budgets across multiple ECS/ACK/SAE instances and handle shutdowns/rollouts without dropping work.
12. Complete three hands-on labs: Java Async SDK, offline bounded fan-out, and FC/queue worker architecture.

### 1.2. Scope and Principles

- Examples use **Java 17**; Java 21 virtual threads are discussed as an alternative option, not a requirement.
- Each cloud product has its own client, endpoints, quotas, and API contract. Never extrapolate ECS defaults onto OSS, RDS, FC, or RocketMQ.
- Concurrency, QPS, and timeout values in examples are **illustrative or lab settings**, not guaranteed Alibaba Cloud limits.
- Verify SDK availability, API versions, **regions**, quotas, and event/invocation modes on your specific account.
- Never use root AccessKeys, create/delete production resources, or deliberately stress-test to trigger throttling.
- Complete Java code examples are explicitly distinguished from **pseudocode** or **snippets needing extra setup**.
- Product details align with public documentation up to **2026-11-29**; behaviors may vary by edition.

## 2. "Asynchronous" Covers Four Distinct Concepts

### 2.1. Four Execution Models

| Model | Calling Thread Blocked? | Where Is Work Stored? | How Is Completion Observed? |
| --- | --- | --- | --- |
| **Sync SDK call** | Yes, waits for HTTP response | Thread + HTTP request | Java return/throw |
| **Sync SDK inside `CompletableFuture.supplyAsync`** | Caller HTTP thread is freed, yet **worker thread still blocks** | In-process executor | Future completion |
| **Native Java Async SDK** | Transport can be non-blocking, returning `CompletableFuture` | SDK async HTTP engine; in-process state | Future completion |
| **FC asynchronous invocation** | Java client waits only for *acceptance*, not function execution | **FC internal durable queue** once accepted | Task Mode, async result callback, app status |
| **SMQ/RocketMQ/EventBridge job** | Producer waits only for broker/queue ACK | Message broker (per retention/contract) | Consumer ACK + business store |

Wrapping calls in `CompletableFuture` **does not magically make external I/O non-blocking**. Conversely, FC async invocation enqueues work for later execution: **Java Future completion confirms only that the FC invoke API accepted the request**, not that the function finished running.

### 2.2. Diagrams of Both Async Models

~~~mermaid
sequenceDiagram
    participant WEB as Spring Boot HTTP Thread
    participant SDK as Java Async SDK
    participant API as Alibaba Cloud OpenAPI
    WEB->>SDK: describeInstances(request)
    SDK-->>WEB: CompletableFuture immediately
    SDK->>API: async HTTP request
    API-->>SDK: response / error
    SDK-->>WEB: complete future
    Note over WEB,API: Future completion = OpenAPI request outcome
~~~

~~~mermaid
sequenceDiagram
    participant USER as Student API
    participant FCAPI as Function Compute endpoint
    participant QUEUE as FC internal async queue
    participant FUNC as FC runtime
    participant STATE as Task Mode / result callback
    USER->>FCAPI: async invoke (request)
    FCAPI->>QUEUE: persist accepted work
    FCAPI-->>USER: acceptance
    Note over USER,FCAPI: Return now does not mean task succeeded
    QUEUE->>FUNC: dequeue later
    FUNC->>STATE: running/succeeded/failed/retrying
    STATE-->>USER: status query or callback
~~~

### 2.3. Distinguishing "Submitted", "Accepted", and "Done"

| Stage | Evidence | Risk If Conflated |
| --- | --- | --- |
| Java future created | Handed off to SDK/executor | Executor may reject or worker may crash |
| SDK future completed successfully | OpenAPI request succeeded | Downstream async job may not be done |
| FC async invocation accepted | FC accepted/persisted job into internal queue | Function may still time out, fail, or expire |
| Queue publish accepted | Broker stored the message | Consumer has not acked yet |
| Business transaction committed | RDS/authoritative store confirmed | External callbacks/notifications can still fail |
| Task terminal status succeeded | Function/worker reported success | Still verify critical side effects |

**Define "success" explicitly in your API contract.** For example, `POST /submissions` returns `202` once the submission + outbox commit to RDS, not after the student's confirmation email goes out.

## 3. Choosing the Right Tool for Each Workload

### 3.1. Decision Matrix

| Need | Solution | Guardrails |
| --- | --- | --- |
| Parallel **read-only OpenAPI** calls for inventory | Java Async SDK + bounded concurrency | Endpoints, RAM, per-API QPS, dedupe |
| Wrapping a **sync-only SDK** | Bounded Executor + `supplyAsync` | Worker threads still block; queue bounds |
| High-concurrency internal HTTP calls, reactive servers | Spring `WebClient`/Reactor | HTTP pool sizing + reactive concurrency |
| Long media processing without immediate HTTP return | FC **asynchronous invocation** or async tasks | TTL, retry policy, result callback, idempotency |
| Traffic spikes needing a durable backlog | SMQ/RocketMQ/EventBridge | Consumer ACK, visibility, DLQ, retention |
| Multi-step branching workflows, sagas | CloudFlow | Retry/Catch, compensation, state auditing |
| Many large OSS files | OSS SDK multipart/transfer tools | Memory, multipart concurrency, upload cleanup |
| RDS SQL transactions, JDBC | JDBC + bounded pool/executor (or supported reactive driver) | Blocking JDBC and transaction boundaries |

### 3.2. Do Not Use the Java Async SDK for Every OpenAPI

**Integrate an SDK (Java asynchronous)** docs (updated 2026-09-20) note:

- The Java **asynchronous SDK** belongs to **V2.0**.
- The Async SDK **does not support OpenAPI operations requiring file uploads or file URL parameters** in documented cases; use a compatible Java SDK instead.
- `AsyncClient` is thread-safe and should be shared as a singleton per **identity/endpoint**.
- It uses an underlying HTTP connection pool that requires tuning at high concurrency.

**This does not mean OSS uploads go through `ECS AsyncClient`.** The OSS data-plane SDK and transfer manager have their own architecture and are not replaced by ECS OpenAPI clients.

### 3.3. Do Java 21 Virtual Threads Make the Async SDK Obsolete?

Java 21 **virtual threads** allow running many blocking I/O calls with lower per-thread overhead, fitting synchronous SDKs and blocking JDBC/HTTP clients nicely.

However, virtual threads:

- Do not increase external service quotas.
- Do not make spawning unbounded `newVirtualThreadPerTaskExecutor` tasks safe without a concurrency cap.
- Do not make background work survive application restarts.
- Do not eliminate idempotency, retry, or transaction requirements.
- Still require checking thread pinning (`synchronized`/native calls) and library compatibility.

**Java 17** examples here use the Async SDK or bounded platform-thread executors. When upgrading to Java 21, you can swap executors while **keeping the same semaphores, queues, limiters, and deadlines**.

## 4. Concurrency, Throughput, Latency, and Queue Sizing

### 4.1. Sizing with Little's Law

In a relatively steady-state system:

\[
L \approx \lambda \times W
\]

where:

- `L`: average number of **in-flight** requests.
- `λ`: arrival/completion rate (`requests/s`).
- `W`: average latency (`seconds`).

For example, targeting **80 requests/s** at an average latency of **0.25 s**:

\[
L \approx 80 \times 0.25 = 20 \text{ in-flight requests}
\]

If p95 spikes to 2s while the app sustains 80/s, concurrency surges and can exhaust connection pools or FC instances. This formula is a **sizing approximation**, not a replacement for load testing or tail-latency analysis.

### 4.2. Concurrency Is Not RPS

| Control | Bounds | Does Not Bound |
| --- | --- | --- |
| `Semaphore(20)` | ≤20 concurrent in-flight tasks in one process | QPS, or multi-Pod bursts |
| `RateLimiter(50/s)` | ≤50 permits/s at the limiter scope | In-flight count when calls run slow |
| Bounded queue (100) | Up to 100 queued jobs awaiting workers | Durability across crashes |
| HTTP pool `maxConnections=50` | Active pooled sockets per implementation | Business backlog size or provider quotas |
| FC instance concurrency | Concurrent requests per FC instance | Total account instances or Java API quotas |
| FC reserved concurrency quota | Reserves/caps capacity per feature | Business correctness |

**You need both a rate cap and a concurrency cap** whenever downstream systems enforce separate throughput and in-flight limits.

### 4.3. Budgeting Across 12 ACK Pods

Suppose:

~~~text
Max in-flight per Pod       = 16
ACK Pods                    = 12
Potential total in-flight   = 12 × 16 = 192
Downstream safe concurrency = 80 (lab assumption)

=> Even though each Pod obeys local semaphore,
   the cluster can overload the target.
~~~

Mitigations: distributed rate/concurrency limiters, per-Pod budgets sized with headroom, durable queue buffering, or autoscaling tied to downstream capacity rather than CPU alone.

### 4.4. Queue Backlog Growth and Drain Time

If producers enqueue **150 jobs/s** while consumers process **100 jobs/s**, backlog grows at **50 jobs/s**. After 10 minutes:

\[
50 \times 600 = 30{,}000 \text{ jobs}
\]

Once producers stop and consumers hold 100 jobs/s, draining takes at least **300 seconds** (ignoring retries and throttling). Raising thread counts when downstream is already saturated makes performance worse.

### 4.5. Bursts, Saturation, and Backpressure

~~~mermaid
flowchart TD
    IN["Incoming submissions / tasks"] --> ADMIT{"Capacity and budget available?"}
    ADMIT -->|"Yes"| QUEUE["Bounded queue / durable broker"]
    ADMIT -->|"No, transient"| REJECT["429/503 or durable defer"]
    QUEUE --> C["Bounded concurrent workers"]
    C --> RL["Per-target rate limiter"]
    RL --> API["Alibaba Cloud API / FC / RDS"]
    API -->|"Success"| ACK["Commit, ACK, metrics"]
    API -->|"Transient failure"| RET["Bounded backoff + retry/queue"]
    API -->|"Permanent error"| DLQ["Quarantine/DLQ + alert"]
    RET --> C
~~~

Backpressure means **upstream cannot push work faster than downstream can sustain** over time. Never turn overload into an unbounded pile of `CompletableFuture`s in heap RAM.

## 5. Alibaba Cloud Java Async SDK: Right Generation, Right Client

### 5.1. Comparison Against the Synchronous V2.0 SDK

| Aspect | Java V2.0 Sync (Tea) | Java Asynchronous SDK |
| --- | --- | --- |
| ECS artifact | `com.aliyun:ecs20140526` | `com.aliyun:alibabacloud-ecs20140526` |
| ECS client | `com.aliyun.ecs20140526.Client` | `com.aliyun.sdk.service.ecs20140526.AsyncClient` |
| Request models | `com.aliyun.ecs20140526.models.*` | `com.aliyun.sdk.service.ecs20140526.models.*` |
| Request creation | `new DescribeInstancesRequest().set...` | `DescribeInstancesRequest.builder().regionId(...).build()` |
| API invocation | `describeInstancesWithOptions(...)` | `describeInstances(request)` |
| Response | Returns/throws on caller thread | `CompletableFuture<DescribeInstancesResponse>` |
| Credentials | `com.aliyun.credentials.Client` | `com.aliyun.auth.credentials.provider.*` |
| Retries | `RuntimeOptions.autoretry` | `RetryPolicy` on `ClientOverrideConfiguration` |
| Endpoint | Tea `Config.setEndpoint` | Async `RequestConfiguration`/`ClientOverrideConfiguration` |

**Never mix model, import, or credential packages between the two SDK generations.** Both target Alibaba Cloud OpenAPIs, yet their Java APIs and retry defaults differ.

### 5.2. Pinning Maven Dependencies

**Integrate an SDK (Java asynchronous)** docs (updated 2026-09-20) show ECS artifact `com.aliyun:alibabacloud-ecs20140526` at version **8.0.8**. Treat this as an **illustrative version**, not guaranteed latest; check SDK Center, Maven Central, and security advisories before production rollout.

~~~xml
<dependencies>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-ecs20140526</artifactId>
    <version>8.0.8</version>
  </dependency>
  <!-- aliyun-java-auth is generally a transitive dependency;
       inspect resolved versions in mvn dependency:tree. -->
</dependencies>
~~~

JDK 17 satisfies the SDK's JDK 8+ minimum. Because Spring Boot's BOM also manages HTTP/Gson/Jackson libraries, verify the **runtime classpath**, not merely that Maven compiles.

### 5.3. Safe Credential Providers

~~~java
import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;

DefaultCredentialProvider provider =
    DefaultCredentialProvider.builder().build();
~~~

Per **Manage access credentials for Java asynchronous SDK** (2026-06-22), the default provider chain checks JVM system properties, environment variables, OIDC RAM roles, CLI profiles, ECS instance RAM roles, and URL credential providers in documented order. Accordingly:

- **ECS:** attach an instance RAM role with auto-refreshing STS credentials.
- **ACK:** use RRSA/OIDC workload identity where supported rather than relying on node-level roles for every Pod.
- **SAE:** use SAE-supported role/STS integration; never assume ECS IMDS is present.
- **Local lab:** use short-lived STS credentials or a narrowly scoped test RAM user; never root AKs.
- Never log `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, STS tokens, or credential files.
- Instantiate the provider once to reuse token caching/refresh rather than creating one per request.

### 5.4. Async SDK Endpoints and Regions

Per **Endpoint configuration (2026-10-12)**, precedence order is:

1. `RequestConfiguration.setEndpointOverride(...)`.
2. `ClientOverrideConfiguration.setEndpointOverride(...)`.
3. `AsyncClient.builder().region(...)` via endpoint mapping/rules.

Singapore ECS example:

~~~java
import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import darabonba.core.client.ClientOverrideConfiguration;

DefaultCredentialProvider provider =
    DefaultCredentialProvider.builder().build();

AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .region("ap-southeast-1")
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride("ecs.ap-southeast-1.aliyuncs.com")
    )
    .build();
~~~

ECS Singapore VPC endpoint (when private routing exists): `ecs-vpc.ap-southeast-1.aliyuncs.com`. Endpoints do not replace RAM authorization; resource region and request `RegionId` must align. Never blindly guess `-vpc` suffixes for other products without checking docs.

### 5.5. Timeout Precedence Differs from the Tea Synchronous SDK

Java Async SDK timeout precedence (highest first):

~~~text
RequestConfiguration
    > ClientOverrideConfiguration
    > HttpClient
    > SDK defaults
~~~

Per **Async SDK Timeout configuration (2026-06-17)**, default connect timeout is **10,000 ms** and default response timeout is **20,000 ms**. In Tea synchronous V2.0, docs list **5,000/10,000 ms**—never confuse defaults across generations.

~~~java
import darabonba.core.RequestConfiguration;
import java.time.Duration;

RequestConfiguration reqOptions = RequestConfiguration.create()
    .setConnectTimeout(Duration.ofSeconds(3))
    .setResponseTimeout(Duration.ofSeconds(8))
    .setEndpointOverride("ecs.ap-southeast-1.aliyuncs.com");
~~~

This snippet builds a configuration object; attach `reqOptions` to the generated request builder and maintain a separate **end-to-end application deadline**.

### 5.6. Async SDK Retry Policy

Per **Retry policy configuration (2026-06-04)**:

~~~java
import darabonba.core.client.ClientOverrideConfiguration;
import darabonba.core.policy.retry.RetryPolicy;
import darabonba.core.policy.retry.backoff.BackoffStrategy;
import darabonba.core.policy.retry.conditions.RetryCondition;

ClientOverrideConfiguration override =
    ClientOverrideConfiguration.create()
        .setRetryPolicy(
            RetryPolicy.builder()
                .backoffStrategy(BackoffStrategy.defaultStrategy())
                .retryCondition(RetryCondition.defaultRetryCondition())
                .numRetries(3)
                .build()
        );
~~~

Docs specify the default Async SDK retry policy uses **exponential backoff with full jitter**, base **100 ms**, cap **20,000 ms**, matching HTTP statuses `408, 429, 500, 502, 503, 504` and policy-defined exceptions. Distinguish `numRetries` from **total attempts**: up to 3 retries after the first call means 4 total attempts, subject to exact SDK semantics.

**Do not confuse** this with Tea synchronous `RuntimeOptions.autoretry`, which defaults to `false`. If you wrap an outer Java retry loop around it, factor in **nested retry amplification**.

### 5.7. Pools, Resource Lifecycles, and Version Caveats

The Async SDK relies on an HTTP connection pool backed by a configurable Apache async HTTP transport. `CommonAsyncClient` docs illustrate a default `maxConnections` of 128; do not assume every product SDK and version shares identical defaults.

- Reuse one thread-safe `AsyncClient` per identity, product, region, and endpoint.
- Pool `maxConnections` is **not** a business concurrency cap or QPS quota.
- Never close the client right after dispatching a future; await in-flight completions or run graceful shutdown.
- Never run blocking JDBC or CPU-heavy work on SDK completion/I/O threads.
- Monitor active connections, pending leases, request latency, HTTP 429s, and RAM token refreshes.

## 6. Java Example: Single Async ECS OpenAPI Call

### 6.1. Complete Example Waiting for Completion Before Closing

Java 17 example using the async ECS SDK from Section 5 with read-only ECS RAM permissions in the target region:

~~~java
package com.example.learning.alibaba;

import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstancesResponse;
import darabonba.core.client.ClientOverrideConfiguration;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class AsyncDescribeInstancesLab {
    private AsyncDescribeInstancesLab() {}

    public static void main(String[] args) {
        DefaultCredentialProvider provider =
            DefaultCredentialProvider.builder().build();

        AsyncClient client = AsyncClient.builder()
            .credentialsProvider(provider)
            .region("ap-southeast-1")
            .overrideConfiguration(
                ClientOverrideConfiguration.create()
                    .setEndpointOverride(
                        "ecs.ap-southeast-1.aliyuncs.com"))
            .build();

        try {
            DescribeInstancesRequest req =
                DescribeInstancesRequest.builder()
                    .regionId("ap-southeast-1")
                    .build();

            CompletableFuture<DescribeInstancesResponse> future =
                client.describeInstances(req);

            CompletableFuture<Void> observed =
                future.thenAccept(response -> {
                    // Avoid dumping full ECS response metadata to logs.
                    System.out.println("DescribeInstances succeeded");
                });

            // CLI main must await; in Spring Boot keep client as a bean.
            observed.join();
        } catch (CompletionException e) {
            Throwable cause = e.getCause() == null
                    ? e : e.getCause();
            System.err.println("OpenAPI error type="
                + cause.getClass().getSimpleName());
            throw e;
        } finally {
            client.close();
        }
    }
}
~~~

Never call `join()` on a Spring WebFlux event-loop thread—it blocks the loop. A CLI `main` awaits completion so the JVM does not exit and close the client prematurely. In Spring Boot, register `AsyncClient` as a singleton bean closed on application shutdown after draining work.

### 6.2. Future Completion ≠ Cloud Task Completion

`client.describeInstances(req)` returns a future representing the **ECS OpenAPI HTTP call**. If an API means "start a background job," future success proves only **submission acceptance**, not job completion—for instance, FC async invocations or workflow launches returning a job ID.

### 6.3. Callbacks Must Not Swallow Errors

Wrong when callers need failure visibility or alerts:

~~~java
CompletableFuture<DescribeInstancesResponse> bad =
    client.describeInstances(req)
        .exceptionally(error -> {
            System.err.println("Failed");
            return null; // Converts failure into "successful null result".
        });
~~~

If downstream treats `null` as an empty instance list, misleading data gets surfaced as truth. To observe without swallowing exceptions:

~~~java
CompletableFuture<DescribeInstancesResponse> observed =
    client.describeInstances(req)
        .whenComplete((response, error) -> {
            if (error != null) {
                System.err.println("Request failed: "
                    + error.getClass().getSimpleName());
            }
        });
~~~

Use `whenComplete` for lightweight metrics/logging; when intentional recovery is required, return an explicit **typed fallback** carrying a stale flag rather than faking a clean result.

### 6.4. Closing the Client Too Early

~~~java
// ANTI-PATTERN: may close HTTP transport before the async request finishes.
CompletableFuture<DescribeInstancesResponse> result =
    client.describeInstances(req);
client.close();
// result may not have completed yet.
~~~

In Spring Boot, let the container manage `AsyncClient` as a bean instead of closing per controller call. On shutdown, stop admitting new tasks, drain in-flight futures up to a deadline, and then close. Use a durable broker for tasks that must survive process crashes.

### 6.5. Avoiding Unbounded Future Fan-Out

~~~java
// BAD: unbounded async fan-out.
List<CompletableFuture<?>> pending = new ArrayList<>();
for (String regionOrJob : manyInputs) {
    pending.add(client.describeInstances(createRequest(regionOrJob)));
}
CompletableFuture.allOf(
    pending.toArray(new CompletableFuture[0])).join();
~~~

This snippet illustrates an **anti-pattern** (`createRequest` is undefined and `manyInputs` is placeholder data). Fanning out thousands of calls at once overwhelms pools, retries, and quotas, piles results in RAM, and complicates error handling. Enforce a **pre-dispatch admission gate**, **bounded concurrency**, and **per-service rate caps**.

## 7. Capping In-Flight Async Calls Before Dispatch

### 7.1. Permits Must Be Acquired Before Creating the Future

~~~mermaid
flowchart TD
    SOURCE["New async cloud job"] --> A{"Local permit available?"}
    A -->|"No"| DEFER["Reject/defer or enqueue in DURABLE broker"]
    A -->|"Yes"| CALL["Acquire permit; invoke Async SDK"]
    CALL --> PENDING["CompletableFuture pending"]
    PENDING -->|"Completed successfully"| S["Record result + release permit"]
    PENDING -->|"Failed"| F["Classify error + release permit"]
    S --> NEXT["Admit next job"]
    F --> NEXT
~~~

**Never block on `Semaphore.acquire()` inside a Reactor/WebFlux event loop.** When out of capacity, fail fast cleanly (`429`/`503` per API contract), enqueue to a durable broker, or use an async bounded scheduler.

### 7.2. Java `InFlightGate`: Bounded Admission, No Unbounded Queue

~~~java
package com.example.learning.async;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class InFlightGate {
    private final Semaphore permits;
    private final int maxInFlight;

    public InFlightGate(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.maxInFlight = maxInFlight;
        this.permits = new Semaphore(maxInFlight, true);
    }

    public <T> CompletableFuture<T> invoke(
            Supplier<CompletableFuture<T>> operation) {
        Objects.requireNonNull(operation);

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException(
                    "Async cloud capacity exhausted"));
        }

        try {
            CompletableFuture<T> source =
                Objects.requireNonNull(operation.get());

            // Release AFTER the original cloud future completes.
            return source.whenComplete((value, failure) ->
                    permits.release());
        } catch (RuntimeException | Error ex) {
            permits.release();
            throw ex;
        }
    }

    public int inFlightEstimate() {
        return maxInFlight - permits.availablePermits();
    }
}
~~~

**Properties and limits:**

- With 8 permits, at most 8 SDK futures run concurrently **inside this process** through the gate.
- When permits are exhausted, it immediately returns an **exceptional future** instead of silently dropping work.
- Releases permits on both success and failure.
- Releases the permit if `operation.get()` throws synchronously before returning a future.
- Maintains no hidden queue; callers decide whether to reject or persist durably.
- `inFlightEstimate` is an approximate metric, never an atomic admission check.
- Avoid exposing or mutating the raw underlying `source` future externally; cancelling a wrapper future does not necessarily abort the HTTP transport. SDK transport timeouts and shutdown strategies must bound **real in-flight requests**.
- Any **internal SDK retries** execute within the future's lifetime yet still issue multiple network attempts, requiring a separate rate budget.

### 7.3. Wiring with the ECS Async SDK

~~~java
InFlightGate ecsGate = new InFlightGate(8); // LAB value

CompletableFuture<DescribeInstancesResponse> response =
    ecsGate.invoke(() -> client.describeInstances(
        DescribeInstancesRequest.builder()
            .regionId("ap-southeast-1")
            .build()));

response.whenComplete((value, failure) -> {
    if (failure != null) {
        // Lightweight metric/error classification; do not log secrets.
    }
});
~~~

An `InFlightGate` alone does not cap QPS: if each call finishes in 10 ms, 8 permits can fire hundreds of requests/sec. Pair it with a **rate limiter** scoped by `account/region/action` when calling ECS OpenAPI.

### 7.4. Per-Service Bulkheads

Illustrative lab policy:

| Target | Max In-Flight / App Replica (Assumed) | What to Monitor |
| --- | ---: | --- |
| ECS OpenAPI | 8 | Throttling, API request latency |
| OSS transfers | 4 | Bandwidth, multipart memory, connections |
| FC invoke API | 6 | Acceptance latency, FC async task backlog |
| Grading HTTP service | 12 | p99 latency, 429/503s, circuit breaker |
| RDS transactions | Bounded by Hikari pool & DB capacity | Active/pending connections, lock waits |

If every service shared one 8-permit gate, slow OSS transfers could **starve** ECS inventory reads. Isolate **bulkheads** while enforcing a global CPU/memory budget across the process.

## 8. Wrapping a Sync SDK in an Executor: Still Blocks Threads, Must Be Bounded

### 8.1. `supplyAsync` Is Not Native Non-Blocking Transport

When no native async SDK exists for a service, wrap the synchronous SDK inside a bounded `ThreadPoolExecutor`:

~~~mermaid
flowchart LR
    WEB["HTTP caller"] --> FUT["CompletableFuture.supplyAsync"]
    FUT --> Q["Bounded executor queue"]
    Q --> WORK["Platform worker thread (BLOCKS)"]
    WORK --> SYNC["Alibaba sync SDK call"]
    SYNC --> API["Cloud API"]
    API --> WORK
    WORK --> RESULT["Future completion"]
~~~

Only the caller HTTP thread is freed; **worker threads still block on sockets**. Queue depths and pools require strict backpressure when workloads spike.

### 8.2. Java 17 Bounded Executor Example

~~~java
package com.example.learning.async;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BlockingSdkAdapter implements AutoCloseable {
    private final Client ecs;
    private final ThreadPoolExecutor workers;

    public BlockingSdkAdapter(Client ecs) {
        this.ecs = ecs;
        this.workers = new ThreadPoolExecutor(
            4, 4,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());
    }

    public CompletableFuture<DescribeInstancesResponse>
            describeInstances(String region) {
        DescribeInstancesRequest req = new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageNumber(1)
            .setPageSize(10);

        // Rejects immediately if all 4 workers and 32 queue slots are full.
        return CompletableFuture.supplyAsync(() -> {
            try {
                RuntimeOptions runtime = new RuntimeOptions();
                runtime.connectTimeout = 3_000;
                runtime.readTimeout = 8_000;
                runtime.autoretry = false;
                return ecs.describeInstancesWithOptions(req, runtime);
            } catch (Exception error) {
                throw new CompletionException(error);
            }
        }, workers);
    }

    @Override
    public void close() {
        workers.shutdown();
    }
}
~~~

**Limitations of this example:**

- `PageNumber/PageSize` demonstrates a **single read-only request** to focus on executor mechanics; 2026 `DescribeInstances` docs recommend `NextToken/MaxResults` for full pagination.
- `Client` here is **Tea V2 synchronous**, not `AsyncClient`.
- `AbortPolicy` throws `RejectedExecutionException` when full. Callers must return `429`/`503` or defer durably—never catch and silently drop work.
- `close()` calls `shutdown()` without draining to a deadline. Production requires `awaitTermination`, shutdown hooks/rollout grace periods, and redrive of durable tasks if unfinished.
- `CallerRunsPolicy` can block **servlet request threads** under saturation; avoid it when protecting tail latency and caller responsiveness.
- Never allocate a new thread pool per HTTP request; share a singleton bean closed on shutdown.
- Size worker counts to **blocking thread budgets, RAM, and downstream capacity**, not ECS resource counts.

### 8.3. Why Unbounded Queues Are Dangerous

`Executors.newFixedThreadPool(4)` uses an unbounded `LinkedBlockingQueue` by default. Under a 100,000-task burst:

- Only 4 threads run while 99,996 tasks sit in heap RAM.
- Each queued closure holds lambdas, payloads, trace contexts, and references.
- `OutOfMemoryError` strikes before downstream recovers.
- A crash wipes all unpersisted queued jobs.
- Queue wait time dwarfs HTTP timeouts and SLOs.

Always use `ThreadPoolExecutor` with bounded queues and explicit rejection/backpressure. A huge in-memory queue never equals reliability.

### 8.4. Java 21 Virtual Threads Still Require Bounds

~~~java
// Concept for Java 21+, NOT Java 17:
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    // Use bounded admission/semaphore first.
    // Virtual threads reduce thread cost, not cloud API quotas.
}
~~~

Do not upgrade Java expecting "unlimited free requests." Always verify JDBC behavior, `synchronized` pinning, native code, metrics, and downstream rate limits.

## 9. Controlled Fan-Out / Fan-In Across Multiple Cloud Calls

### 9.1. Never Fan Out Arbitrarily Across Regions or Tenants

An aggregator querying Singapore, Tokyo, and Jakarta ECS inventories may dispatch **3 concurrent futures** when authorized for each region. Never allow an HTTP caller to submit 10,000 arbitrary endpoints and blindly fan out.

**Fan-out:** dispatch multiple independent calls.

**Fan-in:** await and combine results or return partial outcomes per contract.

Represent **partial success** with explicit per-region status/error fields instead of swallowing exceptions and returning an empty list as if an account owned zero ECS instances.

### 9.2. `allOf`: Awaits Everything Without Auto-Cancelling Siblings

~~~java
CompletableFuture<DescribeInstancesResponse> sg =
    ecsSingapore.describeInstances(requestSg);
CompletableFuture<DescribeInstancesResponse> jp =
    ecsTokyo.describeInstances(requestJp);
CompletableFuture<DescribeInstancesResponse> id =
    ecsJakarta.describeInstances(requestId);

CompletableFuture<Void> all =
    CompletableFuture.allOf(sg, jp, id);

// In a background worker or CLI only (blocking):
all.join();
~~~

`CompletableFuture.allOf` completes **exceptionally** if any child fails, and it does not cancel the remaining cloud HTTP requests. To still return Singapore data when Tokyo fails, **handle each child into a typed result**, rather than `exceptionally(ex -> null)` and reporting green.

### 9.3. Typed Per-Region Result

~~~java
import java.util.concurrent.CompletableFuture;

record RegionResult<T>(
    String region,
    boolean successful,
    T value,
    String errorCategory
) {}

static <T> CompletableFuture<RegionResult<T>> classify(
        String region, CompletableFuture<T> pending) {
    return pending.handle((value, error) -> {
        if (error == null) {
            return new RegionResult<>(region, true, value, null);
        }
        return new RegionResult<>(
            region, false, null, error.getClass().getSimpleName());
    });
}
~~~

When a dashboard permits partial results:

~~~java
var sgR = classify("ap-southeast-1", sg);
var jpR = classify("ap-northeast-1", jp);
var idR = classify("ap-southeast-5", id);

CompletableFuture<Void> allResults =
    CompletableFuture.allOf(sgR, jpR, idR);

// In a background worker, after all results are done:
allResults.join();
var rows = java.util.List.of(
    sgR.join(), jpR.join(), idR.join());
~~~

**Never leak raw SDK responses or credentials to unauthorized callers.** `RegionResult` exposes only a sanitized `errorCategory`; never forward raw exception messages to public API responses.

### 9.4. More Tasks Than Permits: Wave Batching vs. Work Stealing

Suppose a worker has 400 submissions and a target permits concurrency 10. Instead of firing all 400 futures:

~~~text
Wave 1: dispatch tasks 1..10, await all
Wave 2: dispatch tasks 11..20, await all
...
Wave 40: dispatch tasks 391..400
~~~

Wave batching is simple and keeps ≤10 in-flight, yet one slow task per wave creates **head-of-line blocking**. For higher sustained throughput, run a worker loop pulling from a bounded queue: **dispatch a new task as soon as any permit frees**, paired with a global rate cap.

### 9.5. Callback Execution and CPU-Heavy Work

`thenApply`/`whenComplete` often runs on **whichever thread completes the future**, frequently an SDK I/O thread. Never execute OCR, media transcoding, blocking JDBC, or 100 MB JSON parsing directly inside those callbacks.

~~~java
// Assumes bounded cpuExecutor and imported CompletableFuture.
CompletableFuture<MyDto> transformed =
    client.describeInstances(request)
        .thenApplyAsync(resp -> convertSummary(resp), cpuExecutor);
~~~

`convertSummary` and `cpuExecutor` are **application-defined**, not SDK utilities. `cpuExecutor` itself must be bounded with rejection handling—an unbounded queue simply shifts overload from HTTP I/O onto another pool.

### 9.6. Cancellation, Timeouts, and Idempotency

- `future.cancel(true)` is a **Java-layer cancellation signal**; the HTTP request may already have left or completed on the cloud side.
- `orTimeout`/`completeOnTimeout` complete the wrapper future, not necessarily the underlying network socket; releasing permits prematurely breaks real concurrency caps.
- Enforce SDK transport timeouts alongside application deadlines, and verify cleanup on cancel.
- Retrying write operations requires **idempotency keys**/client tokens or reconciliation.
- Never treat `CancellationException` as proof the cloud never received the request.

## 10. Function Compute Async Invocation: Durable Cloud Queuing ≠ Done

### 10.1. When to Use It

A student uploads a presentation video to OSS requiring:

1. Audio extraction.
2. Subtitle generation.
3. Content moderation.
4. Completion notification.

This pipeline takes minutes and must not block synchronous `POST /submissions`. Use FC **asynchronous invocation** or **async Task Mode** to respond quickly while FC processes from its internal queue.

### 10.2. Invoking an Async Function

Per **Function Compute: Asynchronous invocation (2026-10-29)**:

- HTTP triggers accept header `X-Fc-Invocation-Type: Async` (or `x-fc-invocation-type`).
- SDK/API calls support `InvocationType=Async`.
- FC **persists the request into an internal queue** and returns acceptance immediately without waiting for execution.
- Delayed invocation is configurable via `x-fc-async-delay` (seconds, >0 and <3600 per docs).

**Illustrative** HTTP request; obtain real endpoints, paths, and auth from your FC setup—never use fake hosts:

~~~http
POST /process-submission HTTP/1.1
Host: fc-lab.example.invalid
Content-Type: application/json
X-Fc-Invocation-Type: Async

{"eventId":"evt-submission-101","submissionId":"sub-101"}
~~~

**Never expose unauthenticated public FC HTTP triggers.** Enforce endpoint auth, RAM signing, or API Gateway / connection authentication per design.

### 10.3. FC Async Task Lifecycle States

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Enqueued: Task persisted
    Enqueued --> Processed: Dequeue/wait for instance
    Processed --> Running: Start executing
    Running --> Succeeded: Business function returns success
    Running --> Retrying: Retryable failure
    Retrying --> Running
    Running --> Failed: Error after retries
    Enqueued --> Expired: Queue age exceeds TTL
    Processed --> Stopped: Manual stop
    Running --> Stopped: Stop requested / supported
    Enqueued --> Invalid: Resource/function invalid
    Succeeded --> [*]
    Failed --> [*]
    Stopped --> [*]
    Expired --> [*]
    Invalid --> [*]
~~~

This diagram is a **conceptual summary**. FC Task Mode exposes observable states including **Enqueued, Processed, Running, Succeeded, Failed, Stopped, Expired, Invalid, and Retrying**; exact transitions depend on task configuration. Poll `GetAsyncTask`/`ListAsyncTasks` via the API/console rather than guessing state via `Thread.sleep`.

### 10.4. Retries, TTLs, and Failure Destinations

Per FC async (2026-10-29) and error-handling (2026-04-01) docs:

| Scenario | Documented Behavior (2026) | Required Design |
| --- | --- | --- |
| Sync invocation failure | **No automatic retries** | Caller manages bounded retries |
| Async invocation function error | Default **up to 3 retries**, configurable | Make handler idempotent |
| Async task retry setting | Max retries **0–8** per Task Mode docs | Align with business deadlines |
| Async queue max message lifetime | 1–604,800 seconds (default 86,400s) | Watch task age and expiration |
| FC concurrency limit exceeded | Exponential retries up to ~**5 hours** per docs | Scale/raise quotas; stop flooding |
| Terminal async task failure | Supports **failure destination / result callbacks** | DLQ, quarantine, and replay runbooks |

**Never add FC retries on top of SDK retries and claim "guaranteed exactly-once execution."** If a function commits work and then times out or errors, retries replay side effects.

### 10.5. Acceptance, Completion, and Result Callbacks

~~~text
POST accepted into FC async queue  -> job accepted
FC Task Mode status=Running       -> processing underway
FC Task Mode status=Succeeded     -> FC execution reported success
RDS grade record committed        -> authoritative business effect
Callback success/failure event    -> notification about execution result
~~~

Even `Succeeded` does not guarantee an external email/SaaS call committed if the function **returned 200 before persisting external side effects**. For business-critical grades, write an RDS ledger and query by `submissionId`.

**Result callbacks** can push outcomes to EventBridge, brokers, or downstream endpoints. Monitor callback delivery failures **separately**—never equate callback delivery with an RDS transaction commit.

### 10.6. Instance Concurrency and Provisioned Capacity

Per **Function Compute: Handle high-concurrency triggers (2026-09-09)**:

- **Instance concurrency:** requests handled concurrently within **one FC instance** when supported by runtime/mode.
- **Provisioned instances:** pre-warmed instances reducing cold starts.
- **Regional/account concurrency quotas:** check Quota Center rather than extrapolating from Java Pod counts.
- Raising instance concurrency improves utilization but demands **thread-safe** handlers since one instance handles concurrent requests.

**FC instance concurrency is not the Java producer's `Semaphore`.** If a Java producer holds 20 permits while FC has capacity for 5, FC queues or throttles; bumping Java to 500 does not speed FC up.

### 10.7. FC Task IDs and Idempotency

Where Task Mode supports custom unique task IDs, pass a **stable business event ID** to block duplicate job starts. Still, **do not rely on task IDs alone**: check the RDS processed-event ledger, version numbers, and external side effects.

Example key composition:

~~~text
tenant=school-demo
submission=sub-101
operation=grade-v2
businessEventId=evt-grade-sub-101-v2

Idempotency scope = (consumerName, businessEventId)
~~~

Never mint a fresh `UUID.randomUUID()` on retries of the same business event, or duplicates slip past deduplication.

## 11. SMQ / RocketMQ / EventBridge: Durable Backlogs and Backpressure

### 11.1. Broker-Based Integration Flow

~~~mermaid
sequenceDiagram
    participant USER as Student
    participant API as Spring Boot API
    participant DB as RDS
    participant PUB as Outbox Publisher
    participant MQ as SMQ or RocketMQ
    participant WORK as Bounded Java Workers
    participant RESULT as RDS Result
    USER->>API: Submit assignment
    API->>DB: Transaction submission + outbox
    DB-->>API: Commit
    API-->>USER: 202 Accepted with submissionId
    PUB->>DB: Claim outbox row
    PUB->>MQ: Publish event
    MQ-->>PUB: Broker ACK
    WORK->>MQ: Poll / receive bounded batch
    MQ-->>WORK: Messages
    WORK->>RESULT: Idempotent business commit
    RESULT-->>WORK: Commit
    WORK->>MQ: ACK/Delete successful messages
~~~

**Queue ACK to business commit** is a separate lifecycle from Java future completion. Producers cannot assume the broker executed consumer work.

### 11.2. Sizing Consumer Concurrency

If each message averages 0.4 s and the target is 100 messages/s:

\[
L \approx 100 \times 0.4 = 40 \text{ concurrent workers}
\]

Yet if RDS sustains only 20 concurrent writes and a downstream notification API caps at 10 in-flight:

- Setting consumer concurrency to 40 will not yield 100/s when downstream caps at 10.
- Size worker concurrency to the **lowest sustainable bottleneck** across dependencies.
- Add batching, SQL tuning, or connection pool expansion before raising concurrency.
- Autoscale consumers on backlog and latency while honoring global downstream limits.

### 11.3. SMQ/MNS: Visibility Timeout and `DeleteMessage`

For SMQ queues:

1. Consumers poll/receive a bounded batch.
2. Messages enter a **visibility timeout** with a receipt handle.
3. Workers execute an idempotent business transaction.
4. Only after **commit succeeds** do workers call `DeleteMessage`/ACK.
5. If a worker crashes beforehand, the message becomes visible again (**at-least-once**).
6. After max receives per policy, messages move to a **DLQ** for triage and replay.

If a worker pulls 100 messages while concurrency is 5, messages expire past visibility waiting in RAM and get redelivered as duplicates. **Never receive more messages than active worker capacity.** Use long polling, small batches, and properly sized visibility windows.

### 11.4. RocketMQ 5.x `SimpleConsumer`

Per **ApsaraMQ for RocketMQ consumption retries**:

- `SimpleConsumer` explicitly calls `receive(maxMessageNum, invisibleDuration)`.
- Messages stay invisible while processing; if work exceeds the duration, the broker redelivers.
- Call `ack(messageView)` strictly after durable commit.
- Call `changeInvisibleDuration` to extend leases for long jobs (when supported by SDK/conditions).
- `PushConsumer` handles retries and concurrency differently—never copy settings blindly.
- **Never intentionally fail processing as a rate-limiting trick.** If downstream slows down, throttle or pause `receive` instead of churning retries and DLQs.

**Pseudocode** illustration (verify exact imports and lifecycle per your SDK version):

~~~text
while running and healthy:
    available = localWorkerCapacity()
    if available == 0:
        wait_for_capacity()
        continue

    batch = simpleConsumer.receive(
        maxMessageNum=min(available, 10),
        invisibleDuration=processingBudget
    )
    for each message in batch:
        execute_with_bounded_workers:
            validate_schema_and_tenant(message)
            transactional_idempotent_business_write(message)
            simpleConsumer.ack(message)  # ONLY after business COMMIT
        on transient failure:
            do NOT ACK; observe invisibility/retry policy
        on permanent failure:
            quarantine with audit + policy; do not retry forever
~~~

**Note:** Consult RocketMQ 5.x Java SDK documentation for exact method signatures and concurrency tuning. Never assume **RocketMQ 4.x `PushConsumer`** semantics apply to 5.x `SimpleConsumer`.

### 11.5. EventBridge Delivery vs. Consumer Processing

**EventBridge buses/rules** route events to FC, SMQ, or HTTP targets; **EventStreams** manage source→target delivery with dedicated retry, fault tolerance, and DLQ policies.

Per EventBridge Message Integration docs (2026-08-25):

- **Backoff Retry**: up to 3 retries at random 10–20 s intervals.
- **Exponential Decay Retry**: up to 176 retries over 1 day, delays scaling up to 512 s.
- **Fault tolerance allowed**: after exhausting retries, send to DLQ if configured or **discard**.
- **Fault tolerance prohibited**: halts the task, potentially reverting to `Ready`.
- **Non-retryable config errors**: task enters `Startup Failed` / `Start Failed`.

These are **EventStream policies**—never confuse them with FC async retries, SMQ visibility, or Java SDK `RetryPolicy`.

### 11.6. DLQs and Poison Messages

| Failure | Retry? | Ownership |
| --- | --- | --- |
| RDS failover / transient network blip | Yes, bounded | Worker + broker redelivery |
| FC throttle / capacity limit | Yes, after backoff + admission control | Java + FC |
| Invalid JSON / bad schema | Not blindly | Quarantine; fix producer/contract |
| RAM role 403 | Not blindly | Fix permissions and auth config |
| Duplicate event | No extra side effects | Idempotent ACK |
| Out-of-order business state | Version-aware decision | Reject stale overwrites |
| Expired message visibility | Redelivery expected | Idempotent consumer + tune visibility |

**Having a DLQ does not automate recovery.** Every DLQ needs an owner, alerts, retention, canary replays, rate limits, reconciliation, and access controls for PII-bearing failed payloads.

## 12. Transactional Outbox and RDS Idempotency in Async Pipelines

### 12.1. The Dual-Write Hazard

Avoid:

~~~text
1. INSERT submission into RDS; COMMIT
2. Publish to SMQ/FC/EventBridge

Crash between 1 and 2 -> submission exists but job not published.
~~~

Likewise, never publish before RDS commit, or workers may execute jobs for rolled-back transactions.

### 12.2. Source Table and Outbox

~~~sql
-- RDS MySQL LAB only.
CREATE TABLE submission (
    id VARCHAR(100) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE integration_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload_json JSON NOT NULL,
    state VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    next_attempt_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    attempt_count INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

Insert both submission and outbox event in **a single RDS transaction**. Background publisher workers claim rows, send to broker/FC, and mark `PUBLISHED`. A crash after publishing and before marking `PUBLISHED` triggers re-publication, so **consumers must still be idempotent**.

### 12.3. Consumer Ledger

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (consumer_name,event_id)
) ENGINE=InnoDB;

CREATE TABLE submission_grade (
    submission_id VARCHAR(100) NOT NULL PRIMARY KEY,
    grade DECIMAL(6,2) NOT NULL,
    source_event_id VARCHAR(128) NOT NULL
) ENGINE=InnoDB;
~~~

Execution order:

~~~text
BEGIN TRANSACTION
    INSERT processed_event(consumer, eventId)  # Unique guard.
    INSERT/UPDATE submission_grade using valid business version.
COMMIT
ACK message (or report function success)
~~~

**Never commit the ledger in one transaction and the grade in another.** If a duplicate key hits `submission_grade` from a **different `eventId`**, do not ACK blindly as a duplicate of the same event—query the ledger to diagnose the conflict.

### 12.4. Async External Side Effects

If sending email after saving an RDS grade:

- An RDS rollback cannot unsend an email.
- Retries after ambiguous timeouts can send duplicate emails.
- Use a **notification outbox** and provider idempotency keys where supported.
- When providers lack deduplication, define reconciliation alerts and clear acceptance criteria.
- Never claim "exactly-once email" simply from using FC async Task Mode or RocketMQ.

## 13. Timeouts, Retries, Circuit Breakers, and End-to-End Bulkheads

### 13.1. Four Distinct Timeouts

| Timeout | Protects | Does Not Guarantee |
| --- | --- | --- |
| Connect timeout | TCP/TLS handshake time | Fast API replies or FC job completion |
| Response timeout | OpenAPI HTTP response wait | Async downstream job completion |
| Application deadline | Total time/attempts for a workflow | Cloud cancellation of accepted jobs |
| Queue visibility / FC lifetime | Age/redelivery window of accepted jobs | Exactly-once business effects |

If the HTTP deadline is 3s while SDK response timeout is 2s with 3 attempts and 500ms backoffs, **total elapsed time will breach 3s** without an end-to-end budget.

### 13.2. Classify Errors Before Retrying

| Error | Handling |
| --- | --- |
| 429 / `Throttling` | Shed load/rate, bounded cooldown with jitter |
| Transient 502/503/504 | Retry within deadline; circuit breaker |
| Socket reset / timeout | Retry only when safe; prior attempt may have landed |
| 400 invalid schema | Fix payload/quarantine; never blindly retry |
| 401/403 RAM/Auth failure | Fix identity/role; do not burn attempts |
| Wrong endpoint/region/DNS | Fix configuration/network |
| Duplicate business event | Idempotent no-op, ACK per contract |
| Cancelled after acceptance | Query FC/broker state; never assume unstarted |

### 13.3. Retry Amplification

Suppose a broker redelivers a message 4 times, the Java worker retries 3 attempts per delivery, and the SDK executes 3 retries **after the initial call**:

~~~text
4 broker deliveries × 3 app attempts × 4 SDK attempts
  = 48 potential OpenAPI attempts per business message
~~~

This is a **worst-case illustration**, not guaranteed Alibaba Cloud behavior. Never layer retries independently across SDK, app, and broker without bounding total attempts, deadlines, and ownership.

### 13.4. Full-Jitter Backoff for Application-Owned Retries

~~~java
package com.example.learning.resilience;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class Backoff {
    private Backoff() {}

    public static Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("Start retries at 1");
        }
        int power = Math.min(retryNumber - 1, 16);
        long capMs = Math.min(10_000L, 200L * (1L << power));
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMs + 1L));
    }
}
~~~

This helper is **not** the Async SDK's `darabonba.core.policy.retry.BackoffStrategy`; use it strictly for application-owned loops. Respect server `Retry-After` headers and quota hints when available.

### 13.5. Circuit Breakers

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold exceeded
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeded
    HALF_OPEN --> OPEN: Probe failed
~~~

- `CLOSED`: normal traffic flows.
- `OPEN`: fail fast or defer to a **durable queue** instead of hammering a failing target.
- `HALF_OPEN`: admit limited probe calls rather than flooding immediately.

Circuit breakers complement—never replace—concurrency gates, rate limiters, and durable queues.

### 13.6. Bulkheads and Global Budgets

**Illustrative design budget:**

~~~text
ECS API requests in-flight / Pod       <= 8
OSS transfers in-flight / Pod          <= 4
FC invocation submit / Pod             <= 6
Grading HTTP calls / Pod               <= 12
RDS writes / Pod                       constrained by HikariCP
Global process memory/thread budget    must be checked separately
~~~

Even if individual bulkheads stay bounded, 10 targets saturating at once can still OOM the JVM. Enforce an overarching process memory/thread budget, bounded queues, clear rejections, and monitoring.

### 13.7. Timeout Wrappers Rarely Cancel Underlying HTTP I/O

`CompletableFuture.orTimeout` completes the wrapper future exceptionally without guaranteeing the socket request stopped. Releasing a semaphore from a **wrapper future** lets actual in-flight HTTP calls exceed your cap. Instead:

- Tie permit release strictly to the original SDK transport future.
- Set real connect/response timeouts on the SDK client.
- Test cancellation propagation on your exact SDK version.
- Monitor orphaned/late completions and pending HTTP leases.
- Never mark a business task `CANCELED` merely because an HTTP client disconnected.

## 14. Integrating the Native Async SDK in Spring Boot

### 14.1. Singleton Beans and Configuration

~~~yaml
app:
  alibaba:
    ecs:
      region: ap-southeast-1
      endpoint: ecs.ap-southeast-1.aliyuncs.com
      max-in-flight: 8    # LAB only
      target-rps: 2       # LAB only, verify account quota
~~~

~~~java
package com.example.learning.cloud;

import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.example.learning.async.InFlightGate;
import darabonba.core.client.ClientOverrideConfiguration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CloudAsyncBeans {
    @Bean
    DefaultCredentialProvider cloudCredentials() {
        return DefaultCredentialProvider.builder().build();
    }

    @Bean(destroyMethod = "close")
    AsyncClient ecsAsyncClient(
            DefaultCredentialProvider provider,
            @Value("${app.alibaba.ecs.region}") String region,
            @Value("${app.alibaba.ecs.endpoint}") String endpoint) {
        // Production: validate endpoint against approved product catalog.
        return AsyncClient.builder()
            .credentialsProvider(provider)
            .region(region)
            .overrideConfiguration(
                ClientOverrideConfiguration.create()
                    .setEndpointOverride(endpoint))
            .build();
    }

    @Bean
    InFlightGate ecsGate(
            @Value("${app.alibaba.ecs.max-in-flight:8}") int max) {
        return new InFlightGate(max);
    }
}
~~~

**On shutdown**, Spring closes the bean, yet the application must stop new admissions and drain pending futures up to a deadline first. Never leave critical work purely in volatile memory without durable queues.

### 14.2. WebFlux Controller Without Blocking the Event Loop

~~~java
package com.example.learning.cloud;

import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstancesRequest;
import com.example.learning.async.InFlightGate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
import java.util.concurrent.RejectedExecutionException;

@RestController
public class EcsAsyncController {
    private final AsyncClient ecs;
    private final InFlightGate gate;

    public EcsAsyncController(AsyncClient ecs, InFlightGate gate) {
        this.ecs = ecs;
        this.gate = gate;
    }

    @GetMapping("/internal/cloud/ecs-read-check")
    public Mono<ResponseEntity<String>> readCheck() {
        DescribeInstancesRequest req =
            DescribeInstancesRequest.builder()
                .regionId("ap-southeast-1")
                .build();

        return Mono.fromFuture(() ->
                gate.invoke(() -> ecs.describeInstances(req)))
            .map(result -> ResponseEntity.ok("ECS read completed"))
            .onErrorResume(RejectedExecutionException.class, error ->
                Mono.just(ResponseEntity.status(429)
                    .body("Cloud capacity temporarily unavailable")));
    }
}
~~~

This is an **illustrative controller**. Production endpoints need **Spring Security AuthN/AuthZ** protecting infrastructure metadata, per-user/account rate limits, endpoint allowlists, sanitized errors, and quota telemetry. `Mono.fromFuture(Supplier)` defers execution until subscription rather than dispatching eagerly. Cancelling the reactive stream does not guarantee cancelling the underlying SDK HTTP call.

### 14.3. Reactor `flatMap` Concurrency Is Not a Cluster-Wide Quota

~~~java
// Snippet for approved requests only, not full Java class.
Flux.fromIterable(approvedRequests)
    .flatMap(req ->
        Mono.fromFuture(() ->
            gate.invoke(() -> ecs.describeInstances(req))),
        8);
~~~

Concurrency `8` bounds inner subscriptions inside **one `Flux`**, not across concurrent HTTP requests, ACK Pods, or internal SDK retries. You still need `InFlightGate` and a distributed rate budget.

### 14.4. Blocking Work and Context Propagation

- `thenApply` may execute on the SDK completion thread; never run blocking JDBC or CPU-heavy work there.
- Offload heavy callbacks via `thenApplyAsync(..., boundedExecutor)` or a bounded Reactor scheduler—never unbounded pools.
- `ThreadLocal`/MDC contexts do not automatically cross futures; pass correlation IDs explicitly or configure supported context propagation.
- Never store AccessKeys or STS tokens inside Reactor contexts, logs, or exception messages.
- In Spring MVC, returning `CompletableFuture<ResponseEntity<...>>` frees servlet threads without making background execution durable.

## 15. Security When Calling Multiple Cloud Services Concurrently

### 15.1. At Least Three Defense Layers

~~~mermaid
flowchart LR
    APP["Spring Boot on ECS/ACK/SAE"] --> CRED["RAM role / RRSA OIDC / STS"]
    CRED --> SDK["Alibaba Java Async SDK"]
    CATALOG["Approved region/endpoint catalog"] --> SDK
    SDK --> TLS["HTTPS + verified VPC/public routing"]
    TLS --> API["Alibaba Cloud service OpenAPI"]
    API --> IAM["RAM action/resource/conditions"]
    IAM --> RESOURCE["Regional cloud resources"]
~~~

- **Network:** VPC routes, Security Groups, DNS, proxies, TLS CA/hostname checks.
- **Authentication:** auto-refreshing STS credential providers where supported.
- **Authorization:** RAM actions/resources/conditions plus API-level tenant authorization.
- **Data residency:** target approved regional endpoints; never fail over across regions just to evade throttling.

A valid STS token does not validate network routing, and a VPC endpoint never grants RAM permissions on its own.

### 15.2. Credential Precedence and Refresh

If an ECS instance has an attached RAM role while `ALIBABA_CLOUD_ACCESS_KEY_ID` from staging lingers in the environment, the default provider chain may pick the environment key first. Long-lived async workers discover the mistake late when credentials expire or get revoked.

Recommendations:

1. Keep long-lived AKs out of production source code, container images, ConfigMaps, and shell history.
2. On ECS, use instance RAM roles with hardened IMDS access.
3. On ACK, use per-ServiceAccount RRSA/OIDC rather than letting every Pod inherit node roles.
4. On SAE, use the platform's supported identity integration.
5. Isolate credential providers per account/role scope rather than sharing an over-privileged client across tenants.
6. Monitor STS refresh failures, expiry warnings, and `InvalidAccessKeyId`/`SignatureDoesNotMatch` errors.
7. Never log secrets/tokens in exceptions; log only redacted principal/role scopes per policy.

### 15.3. User-Supplied Endpoints Are an SSRF Hazard

Never do:

~~~java
String endpoint = request.getParameter("endpoint");
AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride(endpoint))
    .build();
~~~

Signing OpenAPI calls against a user-controlled endpoint enables SSRF and credential/signature abuse. Always resolve against an **allowlist keyed by product, region, and network type**, enforcing tenant authorization across accounts/regions.

### 15.4. Limiting Sensitive Data in Futures and Logs

- Never hold 5,000 `CompletableFuture<byte[]>` instances containing large OSS blobs in RAM.
- Stream, batch, or use multipart transfers bounded by `maxMemory`, `maxConnections`, and `maxTasks`.
- Put opaque `submissionId` and OSS object keys in events—not student PII when avoidable.
- Protect DLQs carrying failed payloads with encryption, least privilege, and retention limits.
- Never return raw `Throwable.getMessage()` in public HTTP responses, as it may expose hostnames or request metadata.
- Propagate `traceId`/`correlationId` in logs and context, never AccessKeys or STS tokens.
- Client disconnect/cancel never proves a dispatched FC/SMQ job stopped.

### 15.5. Separating Producer, Worker, and Operator Privileges

| Principal | Least Privilege | Do Not Grant by Default |
| --- | --- | --- |
| Submission API | Write target RDS schema/outbox | ECS/FC/OSS admin |
| Outbox publisher | Publish to target SMQ/topic or invoke FC | Full account admin |
| ECS inventory reader | Scoped `ecs:DescribeInstances` | `ecs:DeleteInstance` |
| Grading worker | Consume target group + write grade schema | Unscoped access to all student data |
| DLQ replay operator | Read DLQ + publish to approved destination | Delete/modify arbitrary topics |
| Auditor | Sanitized logs/metrics/ActionTrail | Raw credentials or PII |

### 15.6. Quotas, Permissions, and Incident Response

If calls suddenly return `403`, never ramp up concurrency or retries. Inspect role trust/policies, action names, region/resource scopes, and credential resolution. On suspected credential compromise, revoke and rotate per incident protocol immediately rather than letting pending jobs drain on a leaked key.

## 16. Observability: Measuring True Completion

### 16.1. Core Metrics

| Suggested Metric | Definition | Why It Matters |
| --- | --- | --- |
| `cloud_async_admitted_total` | Jobs admitted past the gate | Inbound demand |
| `cloud_async_rejected_total` | Rejections when permits are full | Backpressure pressure |
| `cloud_async_inflight` | Active uncompleted SDK operations | Actual JVM concurrency |
| `cloud_async_oldest_job_age_seconds` | Age of oldest incomplete job | SLO aging |
| `cloud_async_queue_depth` | Durable pending jobs | Capacity deficit |
| `cloud_async_operation_duration_seconds` | Cloud API latency | p50/p95/p99 |
| `cloud_async_attempts_total` | Actual SDK/network attempts | Quota/retry amplification |
| `cloud_async_retry_total` | Extra retry attempts | Error/retry budget burn |
| `cloud_async_throttled_total` | HTTP 429 / FC / SDK throttles | Quota saturation |
| `cloud_async_circuit_open_total` | Circuit breaker trip count | Downstream health |
| `cloud_async_timeout_total` | Timeouts by layer | Transport vs. task timeout |
| `cloud_async_task_terminal_total` | FC `Succeeded`/`Failed`/`Expired` | Business execution outcomes |
| `cloud_message_redelivery_total` | Broker redeliveries | Idempotency / visibility health |
| `cloud_dlq_oldest_age_seconds` | Oldest message in DLQ | Recovery urgency |
| `cloud_business_completed_total` | Committed business outcomes | True completion gate |
| `cloud_credential_refresh_errors_total` | STS/OIDC provider errors | AuthN health |

**Never attach `eventId`, `submissionId`, `AccessKeyId`, raw `NextToken`, or `requestId` as metric labels**—both cardinality and privacy suffer. Keep those identifiers inside access-controlled structured logs.

### 16.2. Structured Logs: Distinguishing Three IDs

~~~json
{
  "timestamp": "2026-11-29T09:00:00Z",
  "service": "learning-grading-worker",
  "environment": "staging",
  "traceId": "trace-lab-101",
  "businessEventId": "evt-sub-101",
  "cloudProduct": "FunctionCompute",
  "regionId": "ap-southeast-1",
  "stage": "BUSINESS_COMMIT",
  "outcome": "SUCCESS",
  "attempt": 2,
  "concurrencySlot": "fc-grading",
  "durationMs": 460
}
~~~

- **Business event ID:** immutable across retries/replays; drives deduplication.
- **OpenAPI `RequestId`:** identifies a single HTTP call and changes across retries.
- **FC async `TaskId`:** tracks job/process execution lifecycle; may or may not map 1:1 to a business operation depending on API usage.
- **`TraceId`:** stitches distributed spans when explicitly propagated across queues.

Never lump all three together as "request ID" or use them interchangeably.

### 16.3. Observing FC and Brokers

**FC:** CloudMonitor tracks invocations, errors, throttles, instance/concurrency counts, async queue depth, duration, and Task Mode terminal statuses.

**SMQ:** tracks visible/invisible messages, receive/delete rates, oldest age, DLQ depth, worker latency, and visibility expirations.

**RocketMQ:** tracks consumer lag, retry/DLQ counts, message traces, consumer group health, and throughput.

**EventBridge:** tracks inbound/matched/delivered/failed events, Event Trace, EventStream task states, and DLQs.

**Application:** tracks RDS outbox pending age, processed-event ledgers, grade completion SLOs, and notification errors.

`publish_success` never proves consumer commit—always measure **business completion** separately.

### 16.4. Illustrative Fictional SLOs

| SLO | Example Target | Source of Truth |
| --- | --- | --- |
| Submission accepted | p99 < 500 ms | API + RDS source commit |
| Grading queued | 99.9% within 5 s | Broker/FC acceptance |
| Grading business complete | 99% within 120 s | Authoritative RDS grade |
| Critical jobs permanently lost | 0 | Source → outbox → processed reconciliation |
| Duplicate grade side effects | 0 | Unique constraints + audits |
| DLQ oldest age | < 15 minutes for critical paths | Queue/broker metrics |
| Async in-flight pressure | Within approved budget | App gate + SDK pool |
| Credential leaks | 0 | Log reviews / secret scans |

These are **not Alibaba Cloud SLAs**; teams define SLOs around business contracts measured from authoritative stores.

### 16.5. Alerts and Escalation

- In-flight usage ≥90% of cap for sustained intervals.
- Local gate rejections >0 during normally quiet periods.
- Rising FC throttles or async task age breaching deadlines.
- Broker lag climbing even as consumer Pods scale out.
- Spiking SDK 429/5xx errors or retry amplification exceeding budget.
- Growing RDS pending connection waits or deadlocks.
- DLQ oldest message nearing retention expiry.
- STS credential refresh failures.
- Task completion p99 breaching SLO even while API `202` latency stays green.

Each alert requires a **layer-specific runbook**, not blindly adding more worker threads.

## 17. FinOps: Concurrency, Retries, and Cost Amplification

### 17.1. Cost Impact of Raising Concurrency

Suppose an FC grading run averages **500 ms** at **40 requests/s**:

~~~text
Mean concurrency L ≈ 40 × 0.5 = 20

If downstream RDS latency rises to 2 s:
Mean concurrency ≈ 40 × 2 = 80

Without backpressure:
More FC instances/threads/queue wait and higher cost.
~~~

Numbers are **estimates**—benchmark real p95/p99, memory, CPU, network, and edition pricing. Raising per-instance concurrency can reduce instance count while increasing contention per instance.

### 17.2. Retries Multiply Invocations

Assume **100,000 jobs/day** with a 5% initial failure rate averaging two retries each:

~~~text
Initial function executions       = 100,000
Failed jobs needing retries       = 5,000
Extra invocations                 = 5,000 × 2 = 10,000
Total attempted executions        = 110,000/day
Amplification                     = 1.10 ×
~~~

FC bills different failure modes differently; **never multiply total attempts by a flat rate**. FC error-handling docs separate billed function errors from concurrency-limit errors (not billed as function executions per docs). Always check regional pricing and quota sheets.

### 17.3. Concurrency Affects More Than Request Counts

| Component | Cost / Limit Factors |
| --- | --- |
| ACK/SAE/ECS JVM | CPU, RAM, threads, sockets |
| Java Async SDK | HTTP pools, TLS handshakes, retries |
| FC | Invocations, duration, instances/provisioned capacity, logs |
| RDS | Connections, CPU/IOPS, transactions |
| SMQ/RocketMQ | Operations, storage, retries, DLQs |
| EventBridge | Event buses/streams, matched deliveries per billing |
| OSS | Requests, storage, multipart, egress |
| Networking | NAT, PrivateLink, cross-region/Internet egress |
| SLS/CloudMonitor/ARMS | Log ingestion, metric/trace retention |

### 17.4. Practical Cost Controls

- Never run with root AKs or without per-account budgets.
- Enforce bounded concurrency, queues, and max request deadlines.
- Cache ECS/OpenAPI reads instead of polling per HTTP request.
- Keep large OSS files out of event bodies; pass object references.
- Never retry poison events indefinitely.
- Use FC Task Mode / async for long jobs while monitoring TTLs, callbacks, and costs.
- Keep enough DLQ retention to recover without retaining forever.
- Set budgets/alerts across FC, queues, logs, NAT/PrivateLink, and regions.
- Autoscale strictly within **sustainable** downstream quotas.

### 17.5. When Does Async Increase Costs?

- Unbounded in-flight tasks trigger throttling and network retries.
- Events fan out to extra targets the business does not need.
- Un-deduplicated retries trigger duplicate emails or paid external APIs.
- Oversized FC provisioned capacity sits idle all day.
- Workers hold RDS connections open while waiting on slow cloud APIs.
- Logging full payloads on every retry balloons SLS ingestion.
- Multiple ACK Pods run the same periodic job concurrently without coordination.

## 18. Troubleshooting: Diagnose by Exact Stage

### 18.1. Decision Tree

~~~mermaid
flowchart TD
    START["Async job not completed"] --> A{"RDS source/outbox committed?"}
    A -->|"No"| SOURCE["Source transaction, authorization"]
    A -->|"Yes"| B{"SDK/cloud API accepted?"}
    B -->|"No"| SEND["Identity, region, endpoint, network, quota"]
    B -->|"Yes"| C{"FC/queue task running?"}
    C -->|"No"| CAP["Task Mode, broker lag, FC concurrency"]
    C -->|"Yes"| D{"Business committed?"}
    D -->|"No"| BIZ["RDS ledger, schema, timeout"]
    D -->|"Yes"| E{"ACK/callback completed?"}
    E -->|"No"| ACK["Redelivery, callback retry, DLQ"]
    E -->|"Yes"| DONE["Mark completed after reconciliation"]
~~~

### 18.2. Diagnostic Table

| Symptom | Where to Investigate |
| --- | --- |
| Future never completes | SDK timeouts, HTTP pool starvation, event-loop stalls |
| Future done, FC has not processed | Async acceptance vs. task terminal state |
| Gate rejects requests | Local permits full; expected backpressure |
| Executor rejects tasks | Bounded queue saturated; defer durably |
| RAM 403 | Principal/role/action/resource scope |
| STS token expired | Credential refresh / role trust failure |
| DNS/TLS failures | Endpoint, VPC routes, proxy, CA chain |
| 429 / Throttling | Account/region/action quota and retry budget |
| FC throttles | Instance concurrency / provisioned capacity / regional quota |
| FC task `Expired` | Exceeded queue message lifetime; backlog |
| FC task `Failed` | Function exception after exhausting retries |
| FC `Succeeded`, grade missing | Early 200 return or RDS ledger mismatch |
| RocketMQ redelivery | `InvisibleDuration` too short or missing/late ACK |
| SMQ DLQ growing | Poison payloads / max receives exceeded |
| `CompletionException` | Unwrap `getCause()` and check error class |
| `allOf` failed despite successes | Wrap children into typed per-child results |
| `thenApply` sluggish | Blocking JDBC/CPU running on completion thread |
| App restart loses jobs | In-memory futures used instead of durable queues |
| Duplicate business effects | At-least-once delivery without idempotency |
| Retry storm | Stacked SDK/app/FC/broker retries |
| Rising memory | Unbounded futures, queues, or cached blobs |
| Shutdown hangs | Undrained work without deadlines |
| Low CPU yet low throughput | Remote I/O latency, service quotas, or queue stalls |

### 18.3. Timeouts and Cancellation

- Distinguish connect timeouts, SDK response timeouts, app deadlines, and cloud task TTLs.
- Java `orTimeout` or `cancel` may not abort an already-accepted cloud task or HTTP call.
- Query FC Task Mode, queues, or business ledgers before retrying side-effecting jobs.
- Never call `join()` on the WebFlux event loop; wait only in worker/CLI code under deadlines.
- When one future in `allOf` fails, siblings may keep running on the cloud side.

### 18.4. Raising `maxInFlight` Does Not Always Raise Throughput

~~~text
Java maxInFlight:        8 -> 64
RDS Hikari pool:         still 16
FC instances/quota:      unchanged
Network rate/quotas:     unchanged
Result: more wait/timeout/retries, not higher throughput.
~~~

Profile the real bottleneck (p95 latency, RDS pools, FC throttles, broker lag) before raising Java concurrency.

### 18.5. Safe Fault Injection

Use offline fake futures or mock HTTP servers to simulate 503/429s, timeouts, cancellations, and error propagation. In cloud sandboxes, cap event counts, budgets, and owners; never flood production just to observe `Throttling`.

## 19. Lab A: Native Alibaba Cloud Java Async SDK with Read-Only ECS API

### 19.1. Objective

Using Java 17, `AsyncClient`, `CompletableFuture`, and a test RAM principal with `ecs:DescribeInstances`, verify:

- Async OpenAPI calls return a future without blocking synchronously.
- Bounded gates reject excess requests once permits are full.
- Success callbacks and exceptional completions take distinct paths.
- Client lifecycle is shared long-term rather than closed before futures settle.
- Single-JVM concurrency differs from account/region/action ECS quotas.

### 19.2. Prerequisites

| Attribute | Value |
| --- | --- |
| SDK | `com.aliyun:alibabacloud-ecs20140526` V2.0 async |
| Java | JDK 17, Maven |
| Region | `ap-southeast-1` Singapore |
| Endpoint | `ecs.ap-southeast-1.aliyuncs.com` |
| API | `DescribeInstances`, read-only |
| Identity | Test ECS RAM role / OIDC / STS |
| In-flight cap | 3 (lab setting) |
| Network | HTTPS 443 with working DNS/TLS |
| Safety | No root AK, no ECS creation/deletion |
| Monitoring | `RequestId`, elapsed time, error class |

### 19.3. Execution

1. Create a Maven project with the approved async ECS artifact and version.
2. Instantiate `DefaultCredentialProvider` once without hardcoding AccessKeys.
3. Build `AsyncClient` via `AsyncClient.builder()` with the verified region and endpoint.
4. Build `DescribeInstancesRequest.builder().regionId("ap-southeast-1").build()`.
5. Receive `CompletableFuture<DescribeInstancesResponse>`.
6. Attach `whenComplete` to log success/failure without turning errors into `null`.
7. Wrap dispatch in `InFlightGate(3)`—never spam live APIs to force throttling.
8. Close the client only after all futures settle at the end of the test program.
9. Emit redacted logs; never print full `DescribeInstancesResponse` network details.
10. To simulate high request bursts, use the offline fake SDK test in Lab B instead of hammering real cloud quotas.

### 19.4. Positive and Negative Tests

| Test | Condition | Expected |
| --- | --- | --- |
| A1 | Valid test RAM role permissions | Future completes successfully |
| A2 | No ECS instances in region | API succeeds with empty data |
| A3 | 3 requests holding permits | In-flight ≤ 3 in JVM |
| A4 | 4th request before completion | Gate rejects/defers admission |
| A5 | Response callback | Fires upon SDK response |
| A6 | Insufficient RAM role | 403 without infinite retries |
| A7 | Bad endpoint | DNS/network/SDK error |
| A8 | Network timeout | Exceptional future; investigate |
| A9 | Client shutdown | Drains first, then closes cleanly |
| A10 | Region outside allowlist | Fails fast before network I/O |

### 19.5. Worksheet

~~~yaml
# Lab A worksheet; not a real test result.
labA:
  region: ap-southeast-1
  endpointType: public
  operation: ECS.DescribeInstances
  sdk: JavaAsyncV2
  maxInFlight: 3
  results:
    readSucceeded: "<pass/fail>"
    futuresCompleted: "<observed>"
    rejectsWhenFull: "<pass/fail>"
    authFailureClassified: "<pass/fail>"
    noSecretsInLogs: "<reviewed>"
  owner: "<reviewer>"
~~~

## 20. Lab B: Testing a Bounded Future Gate Completely Offline

### 20.1. Objective

Verify concurrency gate logic **without calling Alibaba Cloud**: inject uncompleted fake futures, count admitted permits, and verify error paths.

### 20.2. Java 17 Fake Concurrency Test

~~~java
package com.example.learning.async;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;

public final class InFlightGateOfflineLab {
    public static void main(String[] args) {
        InFlightGate gate = new InFlightGate(2);
        List<CompletableFuture<Integer>> sources = new ArrayList<>();
        List<CompletableFuture<Integer>> results = new ArrayList<>();

        for (int i = 0; i < 5; i++) {
            CompletableFuture<Integer> returned = gate.invoke(() -> {
                CompletableFuture<Integer> source =
                    new CompletableFuture<>();
                sources.add(source);
                return source;
            });
            results.add(returned);
        }

        if (sources.size() != 2 || gate.inFlightEstimate() != 2) {
            throw new AssertionError("Expected exactly 2 admitted");
        }

        sources.get(0).complete(10);
        sources.get(1).complete(20);

        int successes = 0;
        int rejected = 0;
        for (CompletableFuture<Integer> result : results) {
            try {
                result.join();
                successes++;
            } catch (CompletionException e) {
                if (e.getCause() instanceof RejectedExecutionException) {
                    rejected++;
                } else {
                    throw e;
                }
            }
        }

        if (successes != 2 || rejected != 3
                || gate.inFlightEstimate() != 0) {
            throw new AssertionError("Wrong gate behavior");
        }
        System.out.println("PASS: 2 admitted, 3 rejected, 0 leaked");
    }
}
~~~

Uses `InFlightGate` from Section 7 and Java 17. Requires **no cloud credentials** or SDK network calls. `CompletableFuture.failedFuture` surfaces as a `CompletionException` wrapping `RejectedExecutionException` on `join()`.

### 20.3. Extended Test Cases

| Test | Fake Setup | Expected |
| --- | --- | --- |
| B1 | 5 calls / 2 permits | 2 admitted, 3 rejected |
| B2 | Complete normally | Permit released |
| B3 | Complete exceptionally | Permit released |
| B4 | Supplier throws at dispatch | Permit released |
| B5 | Never-completing future | Permit stays occupied |
| B6 | Cancel dependent future | Underlying source may still run |
| B7 | Two separate gates of 2 each | Combined concurrency up to 4 |
| B8 | Heavy blocking callback | Completion thread bottlenecks |
| B9 | SDK internal retry enabled | Actual network calls exceed app call count |
| B10 | Out of permits for critical job | Durable defer/reject; never silent drop |

### 20.4. Limits of Offline Tests

Testing a local `Semaphore` proves nothing about **FC capacity, OSS networking, STS refreshes, RPC permissions, or distributed limiters**. On 10 ACK Pods, a local limit of 2 per Pod still allows **20 concurrent calls** downstream. Enforce global budgets, central queues, or per-Pod allocation.

### 20.5. Retry Testing Without Flooding the Cloud

~~~text
One business event:
  Fake SDK call attempt 1 -> returns transient failure
  Retry attempt 2 -> returns success
  Same businessEventId used both times
  Actual fake calls = 2
  Permits acquired = 2 (one for each attempt)
  Business side effects = 1
~~~

Never fire `10,000 requests` at production ECS just to watch a limiter trip; use fake transports, test schedulers, and assertions.

## 21. Lab C: FC Async + Broker + Spring Boot End-to-End Recovery

### 21.1. Objective

Design an educational pipeline keeping grading off HTTP request threads, featuring:

- **RDS source transaction + outbox** before returning `202`.
- **FC asynchronous invocation** or **SMQ/RocketMQ** depending on available resources.
- Bounded Java/FC worker concurrency.
- Tracking **accepted → queued → running → business committed → terminal state**.
- Testing timeouts, duplicates, redeliveries, and DLQ recovery.
- Observing CPU, memory, queue depth, FC throttles, job age, retries, and costs.

**No live execution is required if your account lacks permissions or quotas:** run this as a desk exercise with simulated logs and state transitions, using live sandboxes only when authorized.

### 21.2. Architecture

~~~mermaid
flowchart LR
    STUDENT["Student HTTP request"] --> WEB["Spring Boot Submission API"]
    WEB --> RDS["RDS transaction<br/>submission + outbox"]
    RDS --> ACCEPT["202 Accepted, submissionId"]
    RDS --> PUB["Outbox worker<br/>bounded publisher"]
    PUB --> CHOICE{"Target integration"}
    CHOICE -->|"FC async"| FCQ["FC async queue / Task Mode"]
    CHOICE -->|"SMQ/RocketMQ"| MQ["Durable broker queue"]
    FCQ --> FC["FC grading function"]
    MQ --> JAVA["Java bounded consumer"]
    FC --> GRADE["RDS idempotent grade ledger"]
    JAVA --> GRADE
    GRADE --> RESULT["Status / callback / notification"]
    FC -. "Failure destination" .-> DLQ["DLQ / quarantine"]
    JAVA -. "Retry exhausted" .-> DLQ
~~~

### 21.3. Step C1 — Pick Modes and Caps

| Setting | Lab Value | Rationale |
| --- | --- | --- |
| Region | `ap-southeast-1` | Lab data hosted in Singapore |
| FC Task Mode | Enabled if available | Enables task status queries |
| FC max retries | 2 (lab example) | Prevents infinite retries |
| FC max message lifetime | 300s (lab example) | Surfaces `Expired` alerts |
| Java worker max in-flight | 4 (lab example) | Protects RDS |
| Outbox publisher max in-flight | 2 (lab example) | Protects broker / FC invoke API |
| Message receive batch | Never exceed active permits | Avoids visibility expirations |
| RDS connection pool | Sized from testing | Never hold connections across remote API calls |
| DLQ / Failure destination | Enabled where supported | Preserves failed events |
| Deadline | Per business SLO | Avoids unintended defaults |

Values above are **not FC/SMQ/RocketMQ defaults**; check real Console quotas and measure processing throughput.

### 21.4. Step C2 — Durable Source Transaction

~~~sql
-- RDS MySQL lab: illustrative transaction.
START TRANSACTION;

INSERT INTO submission(id,tenant_id,status)
VALUES ('lab-sub-101','school-demo','ACCEPTED');

INSERT INTO integration_outbox(
    event_id,aggregate_id,event_type,payload_json,state)
VALUES (
    'evt-lab-sub-101',
    'lab-sub-101',
    'AssignmentSubmitted',
    JSON_OBJECT('eventId','evt-lab-sub-101',
                'submissionId','lab-sub-101'),
    'PENDING'
);

COMMIT;
~~~

Return `202 Accepted` only after this transaction commits. The outbox publisher picks up and dispatches asynchronously afterward—not from volatile request RAM.

### 21.5. Step C3 — FC Async Invocation

1. Create a test function (using synthetic non-PII data).
2. If Task Mode is supported, enable task tracking with appropriate retention.
3. Dispatch test event `eventId=evt-lab-sub-101` via `InvocationType=Async` or `X-Fc-Invocation-Type: Async` on a secured HTTP trigger.
4. Record the acceptance reply and Task ID if returned.
5. Inspect **`GetAsyncTask`/`ListAsyncTasks`** transitions: `Enqueued → Running → Succeeded/Failed/Expired`.
6. Check the RDS processed-event ledger/grade before marking business completion.
7. Enable failure destinations / result callbacks where supported to catch errors.
8. Never block on Java `CompletableFuture` thinking it tracks function completion—it tracks only the invoke HTTP call.

### 21.6. Step C4 — Queue Consumer

When using SMQ or RocketMQ instead of FC:

1. Workers call `receive` only while permits are available.
2. Validate event schema, tenant ownership, and deduplication keys.
3. Insert processed ledger + grade in **the same RDS transaction**.
4. Send `ack` / `DeleteMessage` strictly after commit.
5. On transient errors, allow policy retries/redeliveries rather than ACKing and losing the event.
6. Quarantine/audit poison events into the DLQ per policy.
7. If tasks near visibility/invisibility expiry, extend leases via API where supported or reduce batch size.
8. Never equate "broker publish succeeded" with "grading finished."

### 21.7. Step C5 — Positive Tests

| Scenario | Expected | Evidence |
| --- | --- | --- |
| New submission | Atomic source + outbox | Two RDS rows |
| Outbox published | Broker/FC accepted | Response + `eventId` |
| FC task started | Task Mode `Running` | Task state trace |
| FC task succeeded | Function returned success | Function logs |
| Grade committed | One authoritative grade row | RDS ledger |
| Queue consumer finished | ACK after DB commit | Broker trace |
| Student polls status | `Accepted`/`Processing`/`Completed` accurate | API response |
| Completion notification | Sent once or reconciled | Notification ledger |

### 21.8. Step C6 — Negative / Fault Injection

| Fault | Expected Behavior |
| --- | --- |
| Web API crashes after RDS commit | Outbox stays `PENDING` and publishes later |
| Broker accepts, worker crashes before mark | Duplicate publish possible; consumer dedupes |
| FC function throws after RDS commit | FC retries; RDS grade is not duplicated |
| FC concurrency exhausted | Async queuing/retry behavior observed |
| FC task expires | `Expired` alerted; never falsely `Completed` |
| Worker crashes before ACK | Redelivered; ledger blocks second write |
| Client retries duplicate `businessEventId` | No duplicate grade row |
| Poison invalid JSON | Quarantined/DLQ'd with owner |
| Broker visibility too short | Redelivery climbs; adjust tuning |
| RAM 403 | Fails fast for repair; no retry storm |
| RDS unavailable | Skips ACK before commit; retries later |
| DLQ replay burst | Rate-capped canary before full batch |
| App rollout with work in RAM | Critical jobs survive in durable outbox/broker |
| One downstream service fails | Bulkhead keeps unrelated targets healthy |

### 21.9. Step C7 — Replay and Reconciliation

1. Collect `eventId`, `TaskId`/broker `MessageId`, `traceId`, and timestamps.
2. Separate transient from permanent failures; never replay poison payloads unfixed.
3. Fix the function, permissions, network, or schema.
4. Canary-replay **one event** keeping the **same `businessEventId`**.
5. Compare `processed_event` and `submission_grade` before and after replay.
6. Replay remaining events with bounded rate and concurrency.
7. Reconcile RDS source/outbox/completion totals against DLQ depth and save audit records.
8. Tear down the lab once zero backlog remains and delete test credentials/resources outside budget.

### 21.10. Worksheet

~~~yaml
# Lab C worksheet: no cloud resources were created by this lesson.
labC:
  service: "CLOUD_PROVIDERS_ALIBABA"
  topic: "Async cloud service integration"
  regionId: ap-southeast-1
  source:
    submissionAndOutboxAtomic: "<evidence>"
  target:
    mode: "<FCAsync/SMQ/RocketMQ>"
    accepted: "<evidence>"
    terminalStatusObserved: "<evidence>"
  concurrency:
    javaWorkerCap: 4
    publisherCap: 2
    globalBudgetReviewed: "<evidence>"
  reliability:
    ackAfterCommit: "<pass/fail>"
    duplicateGradeEffects: "<observed-count>"
    failureDestinationVerified: "<pass/fail>"
    safeReplayCanary: "<pass/fail>"
  operations:
    backlogMetrics: "<evidence>"
    credentialsRedacted: "<evidence>"
    budgetReviewed: "<evidence>"
    ownerApproved: false
~~~

Never set `ownerApproved=true` or `pass` without genuine verification evidence.

## 22. Common Misconceptions

**"`CompletableFuture` means the cloud job is finished."** False. Java futures often reflect only OpenAPI acceptance while FC tasks execute asynchronously later.

**"`supplyAsync` makes a blocking HTTP client fully non-blocking."** False. Executor worker threads still block on sync SDK socket I/O.

**"Using `AsyncClient` removes the need for concurrency limits."** False. Async transports still face pools, queues, memory pressure, and service quotas.

**"More futures mean faster throughput."** False once downstream saturates—it only drives timeouts and throttling.

**"`Semaphore(10)` enforces 10 requests/sec."** False. It caps in-flight concurrency, not request rate.

**"A per-Pod gate enforces a cluster-wide ACK limit."** False. 12 Pods × 16 permits equals up to 192 concurrent in-flight calls.

**"Connection pool `maxConnections` is Alibaba Cloud's service quota."** False. Local socket pools and cloud API quotas live on separate layers.

**"An unbounded queue keeps tasks from ever being dropped."** False. In-memory queues trigger OOMs and lose everything on crashes.

**"Returning HTTP 202 with an in-memory job is reliable."** False. Persist to a durable RDS outbox, SMQ, or FC async queue before ACKing `202`.

**"Broker acceptance means grading succeeded."** False. Consumers must still commit and ACK.

**"Task Mode `Succeeded` proves external emails were sent exactly once."** False if the function ACKs early or external providers lack commit semantics.

**"FC sync invocations retry automatically like async ones."** False. Docs specify synchronous invocations do not auto-retry.

**"FC concurrency quotas expand when the Java producer spawns more threads."** False. FC quotas and capacity are governed independently.

**"FC max message lifetime equals a Java HTTP timeout."** False. Async queue TTLs are separate from HTTP API waits.

**"Pulling lots of SMQ messages into RAM to queue for workers is safe."** False when visibility timeouts expire and cause redeliveries.

**"RocketMQ `SimpleConsumer` auto-ACKs on `receive`."** False. Applications must explicitly call `ack` after processing.

**"Failing RocketMQ messages intentionally is a smart rate-limiter."** False. Throttle or pause `receive` before fetching instead.

**"Retrying write APIs is always safe."** False. Ambiguous outcomes require idempotency keys and reconciliation.

**"`orTimeout` always cancels the network request."** False. Verify whether transport cancellation is actually propagated.

**"Cancelling a Java future proves the cloud never received the job."** False. It may already have been accepted.

**"`allOf` cancels remaining futures if one fails."** False.

**"`thenApply` always runs on a separate CPU executor."** False. It can execute on whichever thread completed the SDK future.

**"Calling `join()` inside a Spring WebFlux controller is non-blocking."** False. `join` blocks the event loop.

**"Virtual threads eliminate concurrency limits."** False. They lower thread overhead without raising cloud API quotas.

**"Java Async SDK `RetryPolicy` mirrors Tea `RuntimeOptions`."** False. Different SDK generations with distinct APIs and defaults.

**"SDK retries make a DLQ unnecessary."** False when async delivery failures persist or poison payloads arrive.

**"Outbox guarantees publishing to the broker once."** False—crashes after broker acceptance trigger republishing.

**"An RDS unique key rolls back already-sent emails."** False. External side effects require their own outbox or provider dedupe.

**"One authorized IAM role lets every tenant read all metadata."** False. Enforce tenant-level business authorization separately.

**"Adding replicas always increases throughput regardless of RDS/FC quotas."** False. It often worsens saturation.

**"Zero in-flight JVM metrics mean every business job finished."** False; jobs may still be sitting in broker backlogs or FC queues.

**"Logging AccessKeys or STS tokens to debug async auth is acceptable."** False. Redact logs and rotate compromised credentials.

**"On 403 errors, just add more retries."** False. Fix RAM roles, STS resolution, or identity config.

**"On 429 throttling, retry after 1 ms."** False. Respect server hints, quota windows, and jittered backoff.

**"FC failure destinations replay events automatically."** False. They capture failures; recovery requires runbooks, quarantine, and replays.

**"Learning async requires stress-testing production directly."** False. Use offline fake futures and budgeted sandboxes.

## 23. Production Go/No-Go Checklist

### 23.1. Choosing the Right Async Model

- [ ] Clearly distinguished sync calls, executor-wrapped sync SDKs, native Async SDK, and durable cloud async invocations.
- [ ] For the Java Async SDK, selected `alibabacloud-<product>` artifacts rather than Tea sync `<product>` artifacts.
- [ ] Async Java code imports `com.aliyun.sdk.service.*.AsyncClient` and request builders cleanly.
- [ ] Avoided Async SDK for unsupported file-upload OpenAPI operations.
- [ ] `CompletableFuture` completion is scoped strictly to the **API HTTP call**, not downstream job completion.
- [ ] FC async Task Mode/queue states can be queried and reconciled where business SLAs require.
- [ ] Critical jobs persist into durable outboxes, brokers, or FC async queues before returning HTTP `202`.
- [ ] Message consumers ACK strictly after durable business DB commits.
- [ ] Stable business `eventId`s, idempotency keys, and version guards survive retries and replays.

### 23.2. Concurrency, Backpressure, and Quotas

- [ ] Enforced an in-flight cap **before** every SDK dispatch.
- [ ] Bounded executors and queues wrap any synchronous SDK calls.
- [ ] Callbacks never execute blocking JDBC or heavy CPU work on transport I/O threads.
- [ ] Isolated per-target bulkheads alongside process-wide memory/thread budgets.
- [ ] Added dedicated **rate limiters** alongside semaphores; never conflate concurrency with QPS.
- [ ] Verified cloud service/API quotas per account, region, action, and edition.
- [ ] Multi-Pod ACK Deployments use distributed budgets or central coordinators where required.
- [ ] HPA autoscaling never pushes downstream FC/RDS/queues past capacity.
- [ ] Receive batch sizes and invisibility durations match worker capacity and tail latency.
- [ ] Capacity exhaustion returns explicit rejections or durable deferrals—never silent drops.
- [ ] Caching, batching, and event-driven triggers trim redundant OpenAPI calls.
- [ ] Budgets leave headroom for retries, traffic bursts, and operator/Console calls.

### 23.3. Reliability and Deadlines

- [ ] SDK connect/response timeouts and application deadlines configured separately.
- [ ] Verified Async SDK `RetryPolicy` differs from Tea sync SDK behavior.
- [ ] No stacked nested retries breaching attempt or deadline budgets.
- [ ] Error taxonomy separates throttling, transient 5xx, 403 auth, bad payloads/schemas, and cancellations.
- [ ] Exponential backoff with full jitter or server retry hints enforced.
- [ ] Circuit breakers degrade cleanly to fallbacks or durable deferrals.
- [ ] Transport permits are never released prematurely by wrapper timeouts before HTTP settles.
- [ ] Clear distinction between Java future `cancel` and FC task `stop`.
- [ ] Reviewed FC retries, TTLs, failure destinations, and Task Mode per product region.
- [ ] Configured and tested queue visibility, max receives, DLQs, and retention.
- [ ] Canary replays, rate caps, and reconciliation active; zero infinite replay loops.
- [ ] Rollouts and shutdowns drain cleanly under deadlines and redrive unfinished durable jobs.

### 23.4. Security, Observability, and FinOps

- [ ] Uses RAM roles, OIDC/RRSA, or STS credential providers—never root AccessKeys.
- [ ] No stale environment AccessKeys overriding ECS/ACK workload identities.
- [ ] Reviewed RAM actions/resources/conditions alongside API-level tenant authorization.
- [ ] Endpoints resolved strictly via allowlists per product/region/network with HTTPS/TLS verification on.
- [ ] User input never sets arbitrary hostnames on Async SDK clients.
- [ ] Logs redact credentials, signed headers, raw student submissions, and sensitive infra metadata.
- [ ] Dashboards track in-flight calls, rejections, retries, throttles, queue depth, FC terminal states, and business commits.
- [ ] `TraceId`, `businessEventId`, OpenAPI `RequestId`, and `TaskId` remain distinct.
- [ ] Alerts and owners cover DLQ age/depth and credential refresh failures.
- [ ] Cost budgets cover FC invocations, queues, egress/PrivateLink, RDS, and SLS ingestion.
- [ ] Load/chaos testing performed offline or in sandboxes without impacting production.
- [ ] Runbooks ready for SDK timeouts, FC `Expired` tasks, poison queue messages, and RDS outages.
- [ ] Change windows, approvals, and rollbacks documented for concurrency/quota updates.

### 23.5. Production Sign-Off Sheet

~~~yaml
# Educational readiness worksheet, NOT Alibaba Cloud API configuration.
goNoGo:
  module: CLOUD_PROVIDERS_ALIBABA
  chapter: "Service Integration in Java"
  topic: "Asynchronous cloud service calls and bounded concurrency"
  sdk:
    type: "Java Asynchronous V2.0"
    product: ECS
    artifactVersionPinned: "<evidence>"
    credentialsMode: "<ECS-RAM-role/ACK-OIDC/STS>"
    endpointRegionValidated: "<evidence>"
  budgets:
    maxInFlightPerPod: "<reviewed-value>"
    maxInFlightCluster: "<reviewed-value>"
    requestRatePerAccountRegionAction: "<reviewed-value>"
    sdkRetryPolicyReviewed: "<evidence>"
    applicationDeadline: "<duration>"
    queueBatchSize: "<reviewed-value>"
  correctness:
    submissionAndOutboxAtomic: "<pass/fail>"
    brokerAckAfterCommit: "<pass/fail>"
    duplicateProcessingNoExtraEffects: "<pass/fail>"
    fcTaskStatusDistinguishedFromAcceptance: "<pass/fail>"
    dlqReplayCanaryVerified: "<pass/fail>"
  operations:
    cloudApiSuccessFailureMetrics: "<evidence>"
    throttlingAndBacklogAlarms: "<evidence>"
    gracefulShutdownDrill: "<evidence>"
    piiAndSecretsRedacted: "<reviewed>"
    costBudgetApproved: "<evidence>"
    owner: "<required>"
    decision: "PENDING"
~~~

Keep `decision: "PENDING"` until genuine test evidence and authorized sign-off exist. **This lesson provisions no live cloud resources and does not certify any production SLA.**

## 24. Self-Assessment Questions and Applied Problems

1. What distinguishes a synchronous SDK, `supplyAsync`, and a native Async SDK?
2. Does `CompletableFuture` completion guarantee a cloud business job finished?
3. Why can FC async invocation return acceptance before the function runs?
4. What is the difference between FC Task Mode `Running` and `Succeeded`?
5. When should you prefer FC async over an in-RAM Java future?
6. What durability does SMQ/RocketMQ provide that `CompletableFuture` lacks?
7. When do you choose CloudFlow over simple event fan-out?
8. How does the Java async ECS artifact differ from the Tea sync artifact?
9. Which class and package define `AsyncClient`?
10. Does the Async SDK use `com.aliyun.credentials.Client` like Tea sync?
11. Which sources make up the default credential provider chain?
12. On ACK, why is OIDC/RRSA workload identity needed for least privilege?
13. How do `RequestConfiguration` and `ClientOverrideConfiguration` prioritize endpoints and timeouts?
14. What are the Async SDK default connect and response timeouts per 2026 docs?
15. Which HTTP status codes trigger the default Async SDK `RetryPolicy`?
16. Why cannot Tea sync `RuntimeOptions.autoretry` be applied to the Async SDK?
17. Why should you not close `AsyncClient` immediately after calling `describeInstances`?
18. How do `whenComplete` and `exceptionally` differ in error propagation?
19. What is the risk of running JDBC inside a completion thread callback?
20. Does `Semaphore(10)` cap traffic at 10 QPS?
21. If 12 ACK Pods each hold 16 permits, what is the cluster's maximum potential in-flight count?
22. How does Little's Law (`L ≈ λ × W`) guide concurrency sizing?
23. Why can raising concurrency increase timeouts instead of throughput?
24. How can an unbounded executor queue trigger `OutOfMemoryError`?
25. What risk does `CallerRunsPolicy` pose to HTTP servlet threads?
26. Do Java 21 virtual threads eliminate global quota management?
27. Why does `CompletableFuture.allOf` not provide partial success automatically?
28. Why does cancelling a Java future not guarantee cancelling a cloud task?
29. How does an application deadline differ from a response timeout?
30. Why can retrying after an ambiguous outcome create duplicate business effects?
31. What is retry amplification across SDK, app, and broker layers?
32. On HTTP 403 errors, what should you fix instead of raising retries?
33. On HTTP 429 throttling, what must accompany retries?
34. How do circuit breakers differ from rate limiters and concurrency gates?
35. How do per-Pod `maxInFlight` and FC instance concurrency differ?
36. What failure category does an FC async task `Expired` state represent?
37. What is the default FC max message lifetime per docs?
38. How does RocketMQ `SimpleConsumer` coordinate `invisibleDuration` and `ack`?
39. Why must workers avoid calling `receive` for more messages than local capacity?
40. Why should broker ACKs wait until after RDS transactions commit?
41. Why can an outbox publisher still emit duplicate messages?
42. Should the processed-event ledger and business write share one transaction or two?
43. Why do external emails still need a notification outbox or provider idempotency?
44. Which metrics distinguish accepted requests from completed business effects?
45. Why are raw `TaskId`, AccessKeys, or PII unsuitable as metric labels?
46. When scaling consumers on backlog, which downstream limits stay fixed?
47. Why do FC provisioned instances not guarantee business exactly-once?
48. What evidence should Go/No-Go review require around credential rotation, quotas, and recovery?

**Short answer hints:** (1) Caller/worker blocking vs. native non-blocking transport; (2) no; (3) persisted to internal queue for async execution; (4) executing vs. terminal success reported; (5) long-running/durable workloads; (6) durable broker retention; (7) stateful multi-step workflows; (8) `alibabacloud-ecs20140526` vs. `ecs20140526`; (9) `com.aliyun.sdk.service.ecs20140526.AsyncClient`; (10) no, uses `com.aliyun.auth.credentials.provider`; (11) system props/env/OIDC/CLI/ECS role/URL; (12) Pod-level isolation; (13) per-request takes highest precedence; (14) 10s/20s; (15) 408, 429, 500, 502, 503, 504 and policy exceptions; (16) different SDK generations; (17) futures are still running; (18) observe vs. recover/transform; (19) blocks I/O/completion threads; (20) no; (21) 192; (22) concurrency ≈ throughput × latency; (23) downstream saturation; (24) unbounded RAM backlog; (25) blocks HTTP caller threads; (26) no; (27) any child failure fails `allOf`; (28) remote task may already be accepted; (29) end-to-end budget vs. single HTTP hop; (30) commit-before-ACK lost response; (31) multiplied attempts across layers; (32) fix RAM principal/policy; (33) rate/quota budgeting; (34) target health vs. QPS vs. in-flight concurrency; (35) client-side local vs. FC runtime; (36) queue TTL expiration; (37) 86,400s; (38) lease/redelivery window and post-commit ACK; (39) visibility expires while queued in RAM; (40) prevents lost work; (41) crash after broker accept before DB mark; (42) same transaction; (43) side effects outside RDS ACID; (44) FC task state + authoritative RDS; (45) privacy and cardinality explosion; (46) scale workers while keeping DB/API caps; (47) only reduces cold starts / manages capacity; (48) real lab evidence and owner sign-off.

## 25. Official Documentation and References

Sources verified against Alibaba Cloud documentation published in **2026**. Verify **region, edition, SDK versions, Java compatibility, API error models, and real account quotas** before production rollout.

### 25.1. Alibaba Cloud Java Asynchronous SDK

- [Integrate an SDK (Java asynchronous V2.0)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-async-integrated-sdk) — product artifacts, `AsyncClient`, `CompletableFuture`, JDK compatibility, singletons; updated 2026-09-20.
- [Java async SDK: Manage access credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials) — default chain, ECS RAM roles, ACK OIDC/RRSA, STS/refresh; updated 2026-06-22.
- [Java async SDK: Endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration) — request override, client override, region resolver; accessed 2026-10-12.
- [Java async SDK: Retry policy configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — `RetryPolicy`, full jitter, HTTP 408/429/5xx; updated 2026-06-04.
- [Java async SDK: Timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration) — per-request precedence, 10s/20s defaults; updated 2026-06-17.
- [Java async SDK: Advanced configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-advanced-configuration/) — connection pools, proxies, TLS, timeouts, retries.
- [Java async SDK: Generalized calls](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-generalization-invocation) — `CommonAsyncClient`, generic OpenAPIs, pool tuning.
- [Java SDK V2.0 synchronous retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — contrasting Tea `RuntimeOptions` with Async `RetryPolicy`.
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — troubleshooting dependencies, authorization, timeouts; updated 2026-10-22.
- [Maven Central: asynchronous ECS SDK](https://central.sonatype.com/search?q=alibabacloud-ecs20140526) — verify published versions and transitive dependencies.

### 25.2. Function Compute Async, Concurrency, and Errors

- [Function Compute: Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — async queue, invocation type, retries, message lifetime, callbacks; updated 2026-10-29.
- [Function Compute: Retry mechanism for invocation errors](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — sync vs. async retries, concurrency limit handling, billing behavior; updated 2026-04-01.
- [Function Compute: Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — Task Mode statuses, `GetAsyncTask`/`ListAsyncTasks`, observability; updated 2026-08-04.
- [Function Compute: Synchronous invocations](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations) — concurrency semantics and quotas; updated 2026-09-09.
- [Function Compute: Handle high-concurrency triggers](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests) — instance concurrency and provisioned instances; updated 2026-09-09.

### 25.3. Brokers / EventBridge and Java / Spring

- [ApsaraMQ for RocketMQ 5.x: Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — `PushConsumer` vs. `SimpleConsumer`, `invisibleDuration`, retries/DLQ.
- [ApsaraMQ for RocketMQ 5.x: Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — `SimpleConsumer` `receive`/`ack` examples, ordering caveats.
- [EventBridge Message Integration: Retry policies and DLQ](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues) — backoff/exponential retries, fault tolerance, DLQs; updated 2026-08-25.
- [EventBridge: Fault tolerance, retries and DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — EventStream error-handling controls; updated 2026-03-11.
- [Spring Framework: CompletableFuture and async return values](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html) — HTTP async handling in MVC.
- [Project Reactor: Handling errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — reactive error propagation and backpressure.
- [Java 17 `CompletableFuture` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — future stages, cancellation, completion semantics.
- [Java 17 `ThreadPoolExecutor` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — bounded queues and rejection policies.
- [Java 17 `Semaphore` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html) — in-flight concurrency control.

### 25.4. Conclusion

**Asynchronous programming is a discipline for coordinating work, not a license to issue unlimited concurrent requests.** In Java services on Alibaba Cloud, select the right **native Async SDK, bounded executor, FC async invocation, or SMQ/RocketMQ**, cap **in-flight concurrency and QPS** to downstream capacity, persist critical work in **durable outboxes/queues** against restarts, and separate **acceptance** from **business completion**. Pair retries with deadlines and idempotency, keep callbacks off blocking paths on I/O threads, and monitor FC task states, queue lag, RAM credentials, VPC/TLS, RDS transactions, and FinOps budgets together. With these guardrails, Spring Boot workloads on ECS, ACK, and SAE handle asynchronous cloud integrations safely, scalably, and cost-effectively.
