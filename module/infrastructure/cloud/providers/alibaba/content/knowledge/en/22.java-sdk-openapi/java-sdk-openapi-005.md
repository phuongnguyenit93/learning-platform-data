# Configuring HTTP Connection Pools, Connect Timeouts, and Read Timeouts in Alibaba Cloud Java SDK/OpenAPI

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and run applications on Alibaba Cloud: spanning accounts, RAM, VPC, ECS, OSS, RDS, containers/serverless, and event integration, while safeguarding credentials, performance, observability, and cost. This lesson in the **Java SDK and OpenAPI** chapter explains how to design **HTTP connection pools**, set **connect/read timeouts**, and understand practical limits when a Java application calls **Alibaba Cloud OpenAPI** at high traffic.

Running scenario: a Spring Boot service on **ECS or ACK** uses **Alibaba Cloud SDK V2.0 for Java** to invoke ECS's `DescribeInstances` API, look up OSS/RDS resources, and fetch operational metadata. At low load, every call appears fine, yet under high concurrency, the app hits `Read timed out`, exhausts connection pools, spikes open sockets, degrades p95 latency, and floods retries. You cannot fix this properly by **raising all timeouts to 60 seconds** or creating a new SDK client per request.

**Core takeaway:** Connection pools, connect timeouts, read/response timeouts, **pool-acquisition timeouts**, retry budgets, and **business deadlines** are separate boundaries. You must know **which exact SDK family** you are using:

- **Alibaba Cloud Java SDK V2.0 synchronous (Darabonba/Tea)**: configured via `com.aliyun.teaopenapi.models.Config` and `com.aliyun.teautil.models.RuntimeOptions`, exposing `maxIdleConns`. Per V2 synchronous docs, this is the **maximum number of idle connections**, **not an API for setting total active connections**.
- **Alibaba Cloud Java asynchronous SDK (core/async gateway)**: configured via `ApacheAsyncHttpClientBuilder`, `ClientOverrideConfiguration`, and `RequestConfiguration`; provides **`maxConnections`, `maxConnectionsPerRoute`**, pool acquisition `connectRequestTimeout`, and `responseTimeout`.
- **Alibaba Cloud Java SDK V1.0 (Classic)**: uses `DefaultAcsClient`/`HttpClientConfig` with different method names.
- **Specialized SDKs such as the OSS Java SDK** have their own transports/builders; **never assume** Tea's `Config.maxIdleConns` governs all Java SDKs.

> **Reference baseline:** Alibaba Cloud docs for synchronous V2 were updated through **23/06/2026**, asynchronous SDK through **22/06/2026**, and the dedicated synchronous connection pool guide on **12/08/2024**. Lesson authored **29/11/2026**. Non-default numbers cited outside official docs are **hypothetical lab values**; tune to your library version, product/Region, quotas, network, and measurements. Illustrative code requires environment-matched dependencies/credentials/endpoints; never deploy to production unreviewed.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **HTTP connection reuse** from opening a new TCP/TLS connection per API call.
2. Trace the lifecycle of an OpenAPI call: DNS, waiting for a pool slot, TCP connect, TLS handshake, send, wait/read response, parse, and retry.
3. Explain **total connection pool size, per-route cap, idle cap, keep-alive, and idle timeout**, and why they are not interchangeable.
4. Compare **connect timeout**, **read/response timeout**, **pool-acquire timeout**, and **overall request deadline**.
5. Read synchronous Java SDK V2 defaults accurately: **connect 5,000 ms, read 10,000 ms, `maxIdleConns` 5**.
6. Know that **`RuntimeOptions > Config > defaults`** is the synchronous V2 timeout precedence order.
7. Set `Config.setConnectTimeout`, `setReadTimeout`, and `setMaxIdleConns` on the **client**, and `RuntimeOptions.connectTimeout/readTimeout` **per call**.
8. Recognize that **synchronous V2 exposes only `maxIdleConns`**; never hallucinate `setMaxConnections`/`setPoolAcquireTimeout` on `teaopenapi.models.Config`.
9. Read asynchronous SDK defaults accurately: **connect 10,000 ms, response 20,000 ms**, default pool **128 total / 128 per route**, and acquire timeout **30,000 ms**.
10. Configure `ApacheAsyncHttpClientBuilder.maxConnections`, `maxConnectionsPerRoute`, `connectRequestTimeout`, `connectionTimeout`, and `responseTimeout`.
11. Know async precedence: **`RequestConfiguration > ClientOverrideConfiguration > HttpClient > defaults`**.
12. Distinguish V1 `HttpClientConfig` from V2 `Config`, never mixing snippets across SDK families.
13. Reuse one long-lived client and cached/refreshing credentials provider instead of creating a client with static AccessKeys per request.
14. Estimate pool sizing using Little's Law, p95/p99, concurrency, connection reuse, and cloud quota limits.
15. Plan retry/backoff/deadline budgets, understanding **a timeout does not prove an API's side effects did not occur**.
16. Monitor **leased/available/pending pool slots**, DNS/connect/TLS/read latency, TCP sockets, retries/429s, and app thread usage.
17. Design tests with local mocks, sandboxes, and read-only OpenAPI calls; never flood live endpoints to "stress test."
18. Build a diagnostic runbook for connect timeouts, read timeouts, pool acquisition timeouts, connection resets, and SDK throttling.
19. Protect TLS, endpoints, and credentials; never disable certificate verification to bypass timeouts.
20. Plan operations around capacity, quotas, costs, and business SLOs for Spring Boot apps on Alibaba Cloud.

## 2. HTTP Lifecycle of an Alibaba Cloud OpenAPI Call

### 2.1. Request Flow Diagram

~~~mermaid
sequenceDiagram
  autonumber
  participant App as Spring Boot worker
  participant SDK as Alibaba Cloud SDK client
  participant Pool as HTTP connection pool
  participant Net as DNS / TCP / TLS
  participant API as Alibaba Cloud OpenAPI endpoint
  App->>SDK: DescribeInstances request
  SDK->>Pool: Lease reusable connection / wait
  alt Idle connection is reusable
    Pool-->>SDK: Existing keep-alive socket
  else Need new connection
    Pool->>Net: Resolve/connect/handshake
    Net-->>Pool: TCP+TLS ready
    Pool-->>SDK: New leased connection
  end
  SDK->>API: Authenticated HTTPS request
  API-->>SDK: Response headers + body
  SDK->>SDK: Decode / classify response
  SDK->>Pool: Release or close socket
  SDK-->>App: Response / exception
~~~

**This is a logical model.** Individual SDKs/HTTP transports handle DNS, TLS handshakes, HTTP/2, keep-alive, retries, and timeouts differently; **do not** infer from the diagram that every step falls under a single connect-timeout clock.

### 2.2. Stages Causing Latency

| Stage | Contended Resource / Bottleneck | Symptom |
| --- | --- | --- |
| **Waiting for connection pool** | Active connections hit cap, lease queue grows | Pending leases, threads/futures waiting without a socket |
| **DNS resolution** | Resolver/VPC DNS issue, stale cache | `UnknownHostException`, lookup latency |
| **TCP connect** | Route/security group/ACL/proxy/network path | `ConnectException`, connect timeout |
| **TLS negotiation** | Certificate chain, cipher, handshake, proxy inspection | `SSLHandshakeException`, handshake stalls |
| **Request write** | Large payload, network backpressure | Slow send, broken pipe |
| **Server processing** | Alibaba Cloud throttling, backend overload | High time-to-first-byte, HTTP 429/5xx |
| **Read response** | Large response body/slow stream, network jitter | Read/response timeout, socket reset |
| **Deserialize/handle** | JSON parsing, large object graphs, downstream Java work | High CPU/GC and end-to-end latency |
| **Retry/backoff** | SDK or app retries repeatedly | Extended p95, inflated API call count |
| **Business deadline** | Maximum time caller still accepts | Client timeout before HTTP transport errors |

If `connectTimeout=2s` and `readTimeout=5s`, that **does not** guarantee an API call always completes within **7 seconds**: pool wait, DNS/TLS, request writing, retries/backoff, and app processing all add up. Conversely, a keep-alive connection skips TCP connect—but can still hit read timeouts.

### 2.3. Four Timeouts Requiring Distinct Names

~~~mermaid
flowchart LR
  IN["Call invoked"] --> LEASE["Pool acquire wait"]
  LEASE --> CONNECT["TCP connect + TLS"]
  CONNECT --> WRITE["Send request"]
  WRITE --> READ["Wait/read response"]
  READ --> APP["Decode + app logic"]
  T1["Pool-acquire timeout"] -.-> LEASE
  T2["Connect timeout"] -.-> CONNECT
  T3["Read/response timeout"] -.-> READ
  T4["Overall deadline"] -.-> IN
  T4 -.-> APP
~~~

| Timeout | What It Starts/Controls | What It Does **Not** Guarantee |
| --- | --- | --- |
| **Pool-acquire / connection-request timeout** | Max wait for HTTP client to borrow a connection from pool | Not TCP connect or read |
| **Connect timeout** | Wait to establish a new connection (TLS/DNS inclusion depends on transport) | Does not cap server processing/read |
| **Read / response timeout** | Waiting for response/reading data once connected; exact meaning depends on HTTP client | Not necessarily **total wall-clock request deadline** |
| **End-to-end deadline** | Total budget including pool wait, connect, request, read, retries | Never automatic just from setting the first two timeouts |

Some transports define **socket read timeout** as **maximum idle gap between consecutive byte reads**, not a ceiling on the entire response stream. Others scope **response timeout** to receiving the response. **Check the exact API/transport version and verify in a lab** instead of treating every `readTimeout` as "total request time."

## 3. HTTP Connection Pooling: Benefits and Limits

### 3.1. Why Keep Connections?

Establishing a new HTTPS connection typically involves a TCP handshake and TLS negotiation, sometimes via DNS/proxies. For repeated OpenAPI calls to the same host, **reusing a keep-alive connection** provides:

- Lower handshake latency and CPU usage on client and server.
- Reduced socket churn, ephemeral port exhaustion, and `TIME_WAIT` accumulation.
- Lower proxy/load balancer and network path overhead.
- Better p50/p95 for workloads calling the same endpoint repeatedly.
- A place to manage active connection counts.

However, a pool **does not** make Alibaba Cloud backends faster or larger: **`DescribeInstances` quotas, RDS IOPS, or ECS control-plane throughput** still enforce limits and can throttle requests.

### 3.2. Terms That Must Not Be Conflated

| Property | Meaning | Example |
| --- | --- | --- |
| **Total max connections** | Sum of active + idle connections managed by HTTP client | Async `maxConnections=64` |
| **Max per route/host** | Connection cap per HTTP route/endpoint | Async `maxConnectionsPerRoute=16` |
| **Max idle connections** | Number of idle sockets kept open for reuse | Sync V2 `maxIdleConns=10` |
| **Idle timeout / max idle time** | Idle sockets older than policy are closed | Sync V2 docs state fixed 10 seconds |
| **Keep-alive** | Retains connection after response for reuse where permitted | Depends on server/proxy/SDK |
| **Acquire wait queue** | Requests waiting for a free connection slot | Async `connectRequestTimeout` |
| **Connection lifetime** | Max age of a connection regardless of recent use (if supported) | Check specific HTTP client |
| **Concurrency in application** | Number of in-flight business calls invoking the SDK | Bounded thread pool/semaphore |

**Crucial distinction:** `Config.setMaxIdleConns(10)` in **synchronous V2** **does not cap total HTTP connections at 10**. An app can open **more than 10 active connections** during bursts; that setting primarily limits how many **idle** sockets are retained. To **cap API concurrency**, enforce a bulkhead/executor in the application or use a transport supporting active connection caps.

### 3.3. Consequences of Oversized or Undersized Pools

| Setting | Positive Effect | Risk |
| --- | --- | --- |
| Idle cap too low | Fewer idle sockets/RAM/FDs | Frequent connection teardown, handshake overhead |
| Idle cap too high | More sockets ready immediately | High FD/idle sockets/NAT state, stale connections |
| Total/per-host max too low | Caps open sockets tightly | Rising acquire queues/latency/timeouts |
| Total/per-host max too high | Higher parallel request capacity | CPU/memory/GC pressure, ephemeral port depletion, backend throttling |
| Idle lifetime too long | Longer reuse | Server/LB/NAT drops idle sockets causing reset on reuse |
| Acquire timeout too long | Waits instead of rejecting | Thread/future pileup, p99 spike |
| Acquire timeout too short | Fails fast to protect app | False rejections during brief healthy bursts |

Connection pools partition by **HTTP endpoint/route** (transport level), not **business tenant**. If each tenant is limited to 10 concurrent requests, build a separate limiter keyed by **verified tenant ID**.

### 3.4. What Does Synchronous Java SDK V2 Officially Expose?

Per the official **Configure an HTTP connection pool** guide:

- Use `com.aliyun.teaopenapi.models.Config#setMaxIdleConns(int)`.
- Only the **maximum number of idle connections** can be tuned via that API.
- **Idle connection timeout is fixed at 10 seconds** in synchronous V2 pool docs.
- The 2026 common config table states **default `maxIdleConns=5`**.
- There is **no basis** for treating `maxIdleConns` as max active connections; do not attempt to call Apache HttpClient's `setMaxConnTotal` on `Config`.
- For strict concurrency control, use an application limiter/executor and verify supported HTTP transport customization for your **exact SDK version**.

**Note on doc discrepancies:** a broad advanced generic page mentions "configure pool size" in general terms; for **synchronous V2**, the dedicated pool page explicitly specifies **max idle only**. Rely on product docs and the actual dependency's method signatures to avoid misconfiguration.

## 4. Defaults and Precedence Across Java SDK Families

### 4.1. Non-Interchangeable Matrix

| SDK | Timeout Configuration | Published Defaults | Connection Pool Knobs |
| --- | --- | --- | --- |
| **Java SDK V2 synchronous** | `Config` / per-call `RuntimeOptions` | **Connect 5s, read 10s** | `maxIdleConns` **default 5**, fixed 10s idle timeout per docs |
| **Java asynchronous SDK** | `HttpClient` / `ClientOverrideConfiguration` / `RequestConfiguration` | **Connect 10s, response 20s** | `maxConnections=128`, `maxConnectionsPerRoute=128`, acquire 30s, idle 30s |
| **Java SDK V1 Classic** | `HttpClientConfig`/client/request per classic API | Defaults/knobs per V1 docs/version | `setMaxRequestsPerHost`, `setMaxIdleConnections`, and connection timeout |
| **Standalone OSS Java SDK** | OSS SDK client builder/configuration | Per product/version | Does not use Tea `Config` if separate runtime |

**Warning:** The Java asynchronous SDK also includes packages named `darabonba`, which **does not mean** it uses `com.aliyun.teautil.models.RuntimeOptions` or `com.aliyun.teaopenapi.models.Config`. Always verify client classes/dependencies before copying snippets.

### 4.2. Synchronous V2 Precedence Order

~~~text
Per API call: RuntimeOptions.connectTimeout/readTimeout
                |
                v (if explicitly set)
Client level:   teaopenapi.models.Config.connectTimeout/readTimeout
                |
                v (if unset)
SDK defaults:   connectTimeout=5000ms, readTimeout=10000ms
~~~

That is the official **`RuntimeOptions > Config > defaults`** precedence. If a client has a 10s read timeout while one report query sets 25s in `RuntimeOptions`, **only that single call** uses 25s. **Never mutate client config concurrently to swap timeouts per request**, as it causes races and violates the API contract.

### 4.3. Asynchronous SDK Precedence Order

~~~text
RequestConfiguration (one request)
    > ClientOverrideConfiguration (one async client)
    > HttpClient transport settings
    > SDK defaults
~~~

These are completely different classes and units from synchronous V2: the async SDK favors `Duration` over integer milliseconds in several builder APIs. **Never use `runtime.readTimeout=10000` expecting to configure an async request that uses `RequestConfiguration`.**

## 5. Synchronous Java SDK V2: Client-Level Configuration with `Config`

### 5.1. Preparing Dependencies and Identity

Most synchronous Alibaba Cloud V2 product SDKs rely on **Tea/Darabonba**. Reading ECS resources requires product SDK `com.aliyun:ecs20140526` along with transitive dependencies `tea-openapi`, `tea-util`, and `credentials-java`. **Get exact Maven versions from Maven Central/OpenAPI Portal at deployment time** rather than guessing an artifact version from an API date.

~~~xml
<!-- Illustrative POM fragment: replace VERSION_FROM_MAVEN with verified releases. -->
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>ecs20140526</artifactId>
  <version>VERSION_FROM_MAVEN</version>
</dependency>
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>credentials-java</artifactId>
  <version>VERSION_FROM_MAVEN</version>
</dependency>
~~~

**Never** embed a root Alibaba Cloud AccessKey in code. On ECS/ECI, use an **instance RAM role** with the Credentials default chain; on ACK, prefer **OIDC/RAM roles** or an Alibaba Cloud-supported cluster identity mechanism with verified trust policies. For local labs, use short-lived **read-only** env vars/user keys when no provider chain applies.

### 5.2. Client Example Configuring Pool and Global Timeouts

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsSyncV2TimeoutExample {
    public static void main(String[] args) throws Exception {
        String region = System.getenv("ALIBABA_CLOUD_REGION_ID");
        if (region == null || region.isBlank()) {
            throw new IllegalStateException("Set ALIBABA_CLOUD_REGION_ID");
        }

        // Uses default credential chain, including RAM role/STS/OIDC if configured.
        com.aliyun.credentials.Client credentials =
            new com.aliyun.credentials.Client();

        Config config = new Config();
        config.setCredential(credentials);
        config.setRegionId(region);

        // Client-wide settings, unit = MILLISECONDS.
        config.setConnectTimeout(2000);
        config.setReadTimeout(6000);
        config.setMaxIdleConns(10); // Max IDLE, NOT max ACTIVE.

        Client client = new Client(config); // Reuse across multiple requests.
        DescribeInstancesRequest request =
            new DescribeInstancesRequest().setRegionId(region);

        RuntimeOptions runtime = new RuntimeOptions();
        // Omit runtime timeouts to inherit Config 2000/6000 for this call.
        runtime.autoretry = false; // Lab: prevent retries from skewing measurements.

        try {
            DescribeInstancesResponse response =
                client.describeInstancesWithOptions(request, runtime);
            // Never log full instance inventory.
            System.out.println("DescribeInstances succeeded; inspect request metrics");
        } catch (com.aliyun.tea.TeaUnretryableException e) {
            // Network/retry exhaustion; classify, propagate/alert.
            System.err.println("OpenAPI transport/attempt failure");
            throw e;
        } catch (com.aliyun.tea.TeaException e) {
            // Product auth/quota/business error, not automatically a timeout.
            System.err.println("OpenAPI error code: " + e.getCode());
            throw e;
        }
    }
}
~~~

**Verify in practice:** check product client packages/API signatures for your exact `ecs20140526` version; official docs use `Client.describeInstancesWithOptions(DescribeInstancesRequest, RuntimeOptions)`. `setRegionId` can auto-resolve endpoints per **ECS/product/Region**; if using custom endpoints, supply **valid product endpoints** rather than arbitrary user-supplied domains (SSRF/credential leak). Configure the credential chain beforehand; locally without credentials, this cannot make live calls.

### 5.3. Why Keep a Long-Lived Client?

If every incoming Spring Boot HTTP request executes:

~~~java
// BAD pattern: constructs a new client per backend API call.
public void describe() throws Exception {
    Client temporary = new Client(config);
    temporary.describeInstancesWithOptions(request, new RuntimeOptions());
}
~~~

HTTP transport/pool/connection reuse cannot operate effectively compared to a **reused client**. Repeated SDK client instantiation drives up GC, DNS/TLS handshakes, socket churn, credential fetches, and resource leaks.

Use a **Spring singleton bean** or startup-managed client per product/endpoint/credential scope. For synchronous V2, do not assume every generated product client exposes a universal `close()` method; verify lifecycle behavior on the actual dependency. For asynchronous SDKs, **you must close HTTP client/event-loop resources** via their lifecycle APIs on service shutdown.

### 5.4. One `Config` Service-Wide, or Multiple Clients?

Separate clients when operational requirements diverge:

| API Group | Example | Reason for Separate Config |
| --- | --- | --- |
| Fast read-only | `DescribeInstances` | Connect 2s/read 6s, bounded retries |
| Slow control-plane operation | `BatchDescribe` or long-running tasks | Larger client/request read timeout with overall deadline |
| Different Region/endpoint | `ecs.ap-southeast-1.aliyuncs.com` vs. another Region | Clean connection pool/endpoint/credential boundaries |
| Different permission scopes | Read-only inventory vs. mutating ECS | Isolated client/credential roles |
| Distinct service transport | ECS OpenAPI vs. OSS Java native upload | Independent SDK configurations |
| Tenant-isolated credentials | Tenant A/B cross-account | Never share credentials/response caches across tenants |

In practice, keep **one client per endpoint/credentials/configuration** rather than mutating a global client per request. In multi-tenant workloads, avoid unbounded client proliferation without lifecycle/cache limits.

## 6. Synchronous Java SDK V2: Per-Request Timeouts with `RuntimeOptions`

### 6.1. Per-Call Override Beats `Config`

~~~java
// Assumes client was already built with Config connect=2000, read=6000 ms.
DescribeInstancesRequest request = new DescribeInstancesRequest()
    .setRegionId("ap-southeast-1");

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 1200; // ms, overrides Config for this call.
runtime.readTimeout = 3500;    // ms, overrides Config for this call.
runtime.autoretry = false;     // Keep test to a single attempt.

client.describeInstancesWithOptions(request, runtime);
~~~

**Never** store a shared static `RuntimeOptions` and mutate `readTimeout` per user, as mutable shared state races across concurrent callers. Instantiate a **fresh `RuntimeOptions` per call or per immutable policy**.

### 6.2. Example Two-Policy Setup

| Operation | Global Config | Per-Request `RuntimeOptions` | Effective Policy |
| --- | --- | --- | --- |
| Fast read-only `DescribeInstances` | connect 2s, read 6s | **Unset** | 2s / 6s |
| Potentially slow read-only summary | connect 2s, read 6s | connect 1.2s, read 12s | **1.2s / 12s** |
| Mutating control API | connect 2s, read 6s | connect 2s, read 8s | **2s / 8s**, retry per idempotency |
| Test call with `RuntimeOptions` 500/500 | connect 2s, read 6s | connect 0.5s, read 0.5s | 0.5s / 0.5s, may false-timeout |

No single default fits all operations. If a control-plane API returns an **`OperationId`** immediately and runs asynchronously, **raising the read timeout does not make the operation complete faster**; poll/subscribe per the API contract instead.

### 6.3. Data Types and Millisecond Notes

- Tea V2's `Config#setConnectTimeout`/`setReadTimeout` accept **integer milliseconds**, not `java.time.Duration`.
- `RuntimeOptions.connectTimeout`/`readTimeout` are also milliseconds.
- `5000` means **5 seconds**, not 5 minutes.
- **Never pass 0 or negative values** expecting "infinite" without verifying library semantics; special values differ across versions.
- Set lower bounds high enough to avoid false positives from real DNS/TLS/Region RTT.
- With the **async SDK**, builders typically take `Duration.ofMillis(...)`; the two APIs are not type-interchangeable.

### 6.4. What If the Caller Times Out Before the SDK?

A Spring MVC controller awaiting a `CompletableFuture`/SDK call can exceed the **inbound HTTP deadline** before the SDK read timeout fires. Returning 504 to the client/browser **does not automatically cancel** the in-flight SDK network call; threads/tasks may keep holding connections. Implement **deadline propagation**, proper cancellation/interruption per SDK API, and idempotency for mutating calls. Avoid thread pools with unbounded queues executing stale tasks after callers disconnect.

## 7. Java Asynchronous SDK: Total Pool, Per-Route, and Acquire Timeouts

### 7.1. Defaults Differ Completely from Tea Synchronous V2

Per Alibaba Cloud's **Java asynchronous SDK HTTP connection pool configuration (22/06/2026)** docs, `PoolingAsyncClientConnectionManager` defaults are:

| Parameter | Default | Meaning |
| --- | ---: | --- |
| `maxConnections` | **128** | Total pool connections |
| `maxConnectionsPerRoute` | **128** | Cap per HTTP route/endpoint |
| `maxIdleTimeOut` | **30,000 ms** | Max idle lifetime |
| `keepAlive` | **20,000 ms** | Idle/lifetime behavior per builder |
| `connectRequestTimeout` | **30,000 ms** | Wait time to borrow a connection from pool |
| `connectionTimeout` | **10,000 ms** | Connect timeout (per async timeout docs) |
| `responseTimeout` | **20,000 ms** | Response timeout (per async timeout docs) |

**Never cite these 128/30s defaults for Tea synchronous V2.** The synchronous pool doc exposes **max idle connections** only, unlike the async builder managing total/per-route pools.

### 7.2. `ApacheAsyncHttpClientBuilder` Example

~~~java
import java.time.Duration;

import com.aliyun.core.http.HttpClient;
import com.aliyun.httpcomponent.httpclient.ApacheAsyncHttpClientBuilder;

public final class AsyncTransportPolicy {
    // Create and reuse one transport per client/endpoint scope.
    public static HttpClient newLabHttpClient() {
        return new ApacheAsyncHttpClientBuilder()
            .maxConnections(64)                   // total HTTP pool
            .maxConnectionsPerRoute(24)           // per host/route cap
            .maxIdleTimeOut(Duration.ofSeconds(20))
            .keepAlive(Duration.ofSeconds(15))
            .connectRequestTimeout(Duration.ofMillis(750))
            .connectionTimeout(Duration.ofMillis(1500))
            .responseTimeout(Duration.ofMillis(4500))
            // Never configure ignoreSSL(true).
            .build();
    }
}
~~~

**Values 64/24/750/1500/4500ms are lab settings**; tune them to process concurrency, endpoint latency, thread/future queues, API throttling, and network RTT. **Do not crank `maxConnections=10000` chasing throughput**: product/backend quotas may be much lower, and the app will trigger connection storms.

### 7.3. Why Can `connectRequestTimeout` Matter Most Under Heavy Load?

When total pool=64 and all 64 connections are busy, request 65 **waits in the acquisition queue** before **TCP connect even begins**. A 1.5s connect timeout does **not** fail request 65 in 1.5s if acquire timeout remains 30s—it can sit for up to 30s before failing with a **pool acquisition timeout** (depending on HTTP client behavior).

With a 1-second latency SLO, a 30-second acquire timeout is unacceptable. Do:

- Set `connectRequestTimeout` below the remaining deadline, aligned with queue budgets.
- Cap concurrent requests at the application layer before entering the HTTP client.
- Monitor **pending-acquires/leased/available** where exposed by the transport.
- Bound retries and avoid resetting the entire deadline on each attempt.
- Never raise pool size when the cloud endpoint itself is throttling.

### 7.4. Async Client Using a Custom HTTP Transport

~~~java
// PSEUDOCODE assembly, based on documented APIs.
// Credential provider must be securely initialized per async SDK guide.
com.aliyun.core.http.HttpClient httpClient =
    AsyncTransportPolicy.newLabHttpClient();

darabonba.core.client.ClientOverrideConfiguration overrides =
    darabonba.core.client.ClientOverrideConfiguration.create()
        .setEndpointOverride("ecs.ap-southeast-1.aliyuncs.com")
        .setProtocol("HTTPS");

com.aliyun.sdk.gateway.pop.clients.CommonAsyncClient client =
    com.aliyun.sdk.gateway.pop.clients.CommonAsyncClient.builder()
        .httpClient(httpClient)
        .credentialsProvider(credentialProvider)
        .overrideConfiguration(overrides)
        .build();

// Reuse client for CommonRequest/read-only OpenAPI calls.
// Close client/transport via lifecycle API when Spring service shuts down.
~~~

Here `credentialProvider` is a **placeholder initialized per guide**; this snippet is not a standalone compiling Java class. `CommonAsyncClient` docs recommend a **singleton per credential + endpoint** because the async client is **thread-safe**. For product-specific `AsyncClient`s (e.g., SMS SDK), builder names vary, though `HttpClient`/`overrideConfiguration` concepts are similar per docs.

### 7.5. Per-Route vs. Per-Service, and "Max Connections" Is Not a Business Quota

With total=64 and per-route=24, an app calling **one ECS endpoint** cannot lease more than 24 connections to that endpoint even with 40 total slots free. Calling RDS/SLB via the same shared transport uses remaining slots. Exact **route grouping rules** depend on the HTTP transport (scheme/host/port/proxy), not business `RegionId` strings.

**Connection caps do not automatically cap requests/second**: if 24 connections complete 10 requests/s each, throughput exceeds 24 RPS. Enforce API quotas with an independent **token bucket/rate limiter**.

## 8. Java Asynchronous SDK: Connection vs. Response Timeout and Precedence

### 8.1. Three Override Tiers Plus Defaults

~~~java
// Transport level:
HttpClient httpClient = new ApacheAsyncHttpClientBuilder()
    .connectionTimeout(Duration.ofMillis(2000))
    .responseTimeout(Duration.ofMillis(8000))
    .build();

// Client-level override (overrides transport):
ClientOverrideConfiguration clientOptions =
    ClientOverrideConfiguration.create()
        .setConnectTimeout(Duration.ofMillis(1500))
        .setResponseTimeout(Duration.ofMillis(6000));

// Request-level override (highest precedence):
RequestConfiguration requestOptions =
    RequestConfiguration.create()
        .setConnectTimeout(Duration.ofMillis(900))
        .setResponseTimeout(Duration.ofMillis(3500));
~~~

**Required imports per docs**: `com.aliyun.core.http.HttpClient`, `com.aliyun.httpcomponent.httpclient.ApacheAsyncHttpClientBuilder`, `darabonba.core.client.ClientOverrideConfiguration`, and `darabonba.core.RequestConfiguration`. These snippets are **fragments**; pass `clientOptions` via `.overrideConfiguration(clientOptions)` and `requestOptions` into the specific request to take effect. Result: that request uses roughly 900/3500ms, not 2000/8000ms.

### 8.2. Async Request with `RequestConfiguration`

~~~java
// Invoking via CommonAsyncClient, ECS DescribeInstances metadata.
// Types follow the "Java asynchronous SDK generalized calls" page.
com.aliyun.sdk.gateway.pop.models.CommonRequest request =
    com.aliyun.sdk.gateway.pop.models.CommonRequest.builder()
        .product("ECS")
        .version("2014-05-26")
        .action("DescribeInstances")
        .path("/")
        .httpMethod(com.aliyun.core.http.HttpMethod.POST)
        .putQueryParameters("RegionId", "ap-southeast-1")
        .requestConfiguration(
            darabonba.core.RequestConfiguration.create()
                .setConnectTimeout(Duration.ofMillis(1200))
                .setResponseTimeout(Duration.ofMillis(5000))
        )
        .build();

java.util.concurrent.CompletableFuture<
    com.aliyun.sdk.gateway.pop.models.CommonResponse> future =
        client.callApi(request);

// Never block event-loop threads with join()/get().
// Use async completion, deadline/retry policy, and cancel when appropriate.
future.whenComplete((response, error) -> {
    if (error == null) {
        onSuccessWithoutLoggingSensitiveData(response);
    } else {
        onFailureWithClassification(error);
    }
});
~~~

`onSuccessWithoutLoggingSensitiveData` and `onFailureWithClassification` are **business placeholders**, not SDK methods. Calling `CompletableFuture.join()` on a servlet request thread turns an async HTTP call back into a blocking call; timeouts/deadlines and bounded concurrency remain mandatory.

### 8.3. Response Timeout Differs from Overall Business Deadline

Even after response headers arrive, body streaming, retries, and JSON decoding take extra time across the transport. If client requests must finish in 3 seconds, setting `responseTimeout=3000ms` is **not enough**. Enforce an **upper-level 3-second deadline** and decide whether to cancel or skip retries when time runs low.

### 8.4. Async Credentials and Thread Pools

- Create async clients **once** and reuse them; each client/transport holds event loops, pools, and schedulers.
- Credential providers should cache/refresh tokens rather than calling STS on **every API call**; refresh storms also hit timeouts and quotas.
- Future callbacks must never execute heavy CPU/SQL work on **HTTP IO/event-loop threads**; offload to bounded executors if needed.
- Shutdown must stop accepting new requests, wait within a budget for in-flight work, and close client/transport resources per your version's lifecycle API.
- In reactive WebFlux, never call the synchronous Tea SDK directly on a Reactor event loop; offload to a bounded elastic/worker pool or use the async SDK.

## 9. Classic Java SDK V1 and Standalone SDKs: Never Mix Configurations

### 9.1. SDK V1 Has Its Own `HttpClientConfig`

Older projects use **Classic SDK V1** with `com.aliyuncs.DefaultAcsClient`, `com.aliyuncs.profile.DefaultProfile`, and `com.aliyuncs.http.HttpClientConfig`. V1 **Configure an HTTP connection pool (02/07/2024)** docs show:

~~~java
import com.aliyuncs.DefaultAcsClient;
import com.aliyuncs.IAcsClient;
import com.aliyuncs.http.HttpClientConfig;
import com.aliyuncs.profile.DefaultProfile;

// V1 SAMPLE ONLY, never use with V2 com.aliyun.ecs20140526.Client.
DefaultProfile profile = DefaultProfile.getProfile(
    "ap-southeast-1",
    System.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID"),
    System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET")
);

HttpClientConfig http = HttpClientConfig.getDefault();
http.setMaxRequestsPerHost(6);
http.setMaxIdleConnections(20);
http.setConnectionTimeoutMillis(30000L);
profile.setHttpClientConfig(http);

IAcsClient client = new DefaultAcsClient(profile);
~~~

**Distinction:** `setMaxRequestsPerHost` in V1 refers to **requests per host**, whereas async V2 builders expose `maxConnectionsPerRoute`. Never assume identical underlying behavior without reading the corresponding transport source. The V1 sample reads env AccessKeys per docs; **production should prefer credential providers/roles** and eliminate long-lived keys where possible.

### 9.2. V1 Request-Level Timeouts Also Use a Different API

Classic SDKs use request/client/core-version-specific timeout methods (check the exact V1 product SDK). Never call V2's `RuntimeOptions.readTimeout` on a V1 `DescribeInstancesRequest` or mix Tea's `Config#setReadTimeout` with `DefaultAcsClient`.

**Detecting SDK family from imports:**

| Imports/Code Seen in Project | SDK Family | Guide to Follow |
| --- | --- | --- |
| `com.aliyun.ecs20140526.Client`, `com.aliyun.teaopenapi.models.Config` | **V2 synchronous** | `Config` + `RuntimeOptions` |
| `com.aliyun.sdk.gateway.pop.clients.CommonAsyncClient`, `darabonba.core.RequestConfiguration` | **Java async** | `HttpClient` + override/request config |
| `com.aliyuncs.DefaultAcsClient`, `com.aliyuncs.http.HttpClientConfig` | **V1 Classic** | `HttpClientConfig` and V1 request settings |
| `com.aliyun.oss.OSSClientBuilder` or OSS-specific client classes | **Standalone OSS SDK** | OSS product HTTP client settings |
| `java.net.http.HttpClient`, Apache HttpClient, OkHttp, WebClient | **Generic Java transport** | Separate config; does not necessarily govern Alibaba SDKs |

When debugging read timeouts, check the **Maven/Gradle effective dependency tree** (in an approved build pipeline), classpath, product client version, and HTTP transport actually loaded by the **live process**—not just a snippet in a blog post.

### 9.3. Redis/RDS Pools Are Not HTTP Pools

- **RDS MySQL HikariCP pool** holds **JDBC database connections**. Hikari's `maximumPoolSize` **does not** increase Alibaba Cloud OpenAPI HTTP connections.
- **Tair/Redis Lettuce pool** (if used) holds Redis TCP connections; it does not affect `Config.maxIdleConns`.
- **ApsaraMQ Kafka producer** manages its own protocol/client buffers, untouched by `teaopenapi.Config`.
- **OSS Java SDK** manages its own transfer manager/multipart uploads and HTTP connection configs per version.
- **Spring Boot embedded Tomcat worker threads** represent inbound server concurrency, not outbound OpenAPI HTTP transport connections.

When the backend bottlenecks, identify **which layer** is saturated so you don't resize the wrong pool and worsen failures.

## 10. Sizing Connection Pools Using Latency, Concurrency, and Quotas

### 10.1. Little's Law as a Starting Point, Not Magic

Near steady state:

\[
L=\lambda W,
\]

where:

- `L`: average number of concurrent in-flight/in-system requests.
- `λ`: throughput in requests/second.
- `W`: average duration (seconds) per request.

Suppose a Java app calls OpenAPI at **200 requests/s**, with mean HTTP call latency **150 ms**:

\[
L=200\times0.150=30\text{ concurrent calls (average)}.
\]

If the backend slows to **800 ms** at the same arrival rate:

\[
L=200\times0.800=160\text{ concurrent calls}.
\]

If the async pool allows only **64 total connections**, excess requests **queue** or fail with acquisition timeouts; without bounded admission in the client, queued futures grow. Still, **`L` measures average concurrent requests, not exact socket count** when HTTP/2 multiplexing, redirects, proxy routing, or local waits apply.

### 10.2. Dividing Capacity Across Pods

Suppose ACK runs **4 pods**, each an independent **process** with async pool `maxConnections=64`, `perRoute=24`. Calling one endpoint:

\[
\text{theoretical per-route active cap across pods}\leq4\times24=96.
\]

**This is not a coordinated global quota**: pools are local per pod, traffic skews across pods, HPA can scale pods to 8, and network policies or endpoint throttling may reject traffic sooner. If Alibaba Cloud caps QPS below your demand, 96 active sockets will not raise your API quota.

With synchronous V2 `maxIdleConns=10`/pod, **you cannot** compute `4×10=40` as maximum active connections; that figure is solely the **idle cap**.

### 10.3. Choosing Initial Values Responsibly

1. **Profile the operation mix:** read-heavy `DescribeInstances`, mutating control APIs, batch listings, OSS uploads have vastly different latencies and quotas.
2. **Measure baselines:** p50/p95/p99 end-to-end and connect/response latency; requests/second per endpoint/Region.
3. **Estimate average concurrency** with Little's Law, then load-test **burst/p99 headroom**.
4. **Set application in-flight limits** sized to CPU/memory and quotas instead of relying on an idle cap.
5. **Isolate per-route caps** in async clients so one noisy endpoint cannot starve others.
6. **Set pool acquire timeout** shorter than the business deadline to fail fast when slots run out.
7. **Vary connect/read timeouts** by Region, network path, and operation type.
8. **Track retries/429s:** when the gateway/service throttles, cut arrival concurrency rather than growing the pool.
9. **Test ACK HPA scale-up/scale-down**, as total outbound connections and credential refreshes scale with replica count.
10. **Monitor sockets/FDs/NAT** under high load or across many endpoints, especially if clients are not reused.

### 10.4. Hypothetical Sizing Matrix for Spring Boot on ACK

| Metric | Small Baseline | Load-Test Experiment | What to Observe |
| --- | ---: | ---: | --- |
| Incoming business RPS | 50 | 300 | Not every request calls OpenAPI |
| Outbound OpenAPI RPS | 20 | 180 | Per endpoint, never blended |
| Mean downstream latency | 100ms | 600ms | Concurrency demand rises |
| Async total pool/pod | 32 | 64 | Does it hit max connections? |
| Async per-route/pod | 16 | 24 | Any pending acquires? |
| Acquire timeout | 500ms | 750ms | Any false timeouts? |
| TCP connect timeout | 1500ms | 1500ms | Same network path |
| Response timeout | 4500ms | 4500ms | Is read budget exhausted at p99? |
| Max application in-flight | 24 | 32 | Absorbs app spikes |
| Retry limit | 0 in baseline | 1–2 for idempotent errors | Attempts/second |
| Endpoint 429 | Measured | Measured | Cloud quota reached? |

**All numbers in this table are suggested experiments**, not real benchmarks, Alibaba Cloud defaults, or production recommendations.

### 10.5. Large Pools Do Not Bypass Backend Quotas

If `DescribeInstances` has per-action/account/Region quotas, opening 200 connections to push 1,000 RPS triggers **throttling**, inducing client retries and wasting latency/bandwidth. Use:

- Application-side rate limiters/token buckets keyed by **action + Region + account**.
- Queues/bulkheads capping concurrent cloud control-plane calls.
- `DescribeInstances` caching with sensible TTLs where freshness permits.
- Contract-compliant batching/pagination to reduce call counts.
- Staggered batch schedules so all pods do not poll on the same minute.
- Cost/capacity analysis: frequent SDK polling creates load/metrics/log costs; API call volume does not equal business success.

### 10.6. When Prefer Lowering Concurrency Over Raising Timeouts?

Especially when:

- Pending pool acquires climb while connect/read latency on accepted calls stays flat.
- The client is already seeing 429 `Throttling` or 503 overload errors.
- JVM CPU/GC/FDs climb alongside active connection counts.
- Downstream RDS/messaging cannot keep up with incoming requests.
- SDK retries inflate actual request rates well above business traffic.
- p99 latency spikes sharply while p50 stays normal.

Raising timeouts just to keep requests queued longer usually **worsens backlogs and memory pressure**; apply load shedding, bounded queues, rate limiting, and error handling at the right layer.

## 11. Retries, Backoff, and End-to-End Timeout Budgets

### 11.1. A Timeout Is Not a Definitive Business Outcome

For read-only `DescribeInstances`, timeouts can usually retry with backoff within quota/SDK bounds. For APIs like **`CreateInstance`, `DeleteInstance`, `ModifyInstance`**:

~~~mermaid
sequenceDiagram
  participant A as Java SDK caller
  participant API as Cloud OpenAPI
  participant S as Cloud service control plane
  A->>API: Create resource request with business dedupe key
  API->>S: Operation accepted/executed
  S-->>API: Resource created / queued
  API--xA: Response lost: timeout
  Note over A: UNKNOWN OUTCOME
  A->>API: Query resource/operation state first
  API-->>A: Existing resource/task state
  Note over A: Retry only if operation supports safe idempotency
~~~

**A timeout does not prove the cloud operation failed.** If the API created the resource yet the response dropped, blind retries can spawn **two ECS instances**, two snapshot jobs, or unintended network/permission changes. Prefer **`ClientToken`/`IdempotencyToken`** where **actually supported by the operation**, or query by resource/task ID/request ID. **Never invent `ClientToken` on an API whose metadata lacks that field.**

### 11.2. Synchronous Java SDK V2 Retries

Per **V2 Java retry mechanism (14/10/2025)** docs:

- Default is **`autoretry=false`**.
- You can enable **`RuntimeOptions.autoretry=true`** and cap with `maxAttempts`.
- Docs specify retrying network exceptions, **not** business errors like invalid parameters or missing resources.
- For `maxAttempts=3`, docs describe limiting attempts/retries, yet naming can be ambiguous across SDK versions. **Measure actual HTTP attempts** or inspect your pinned dependency source to calculate deadlines accurately instead of guessing `n` vs. `n+1`.
- For mutating APIs, enable only after verifying **idempotency** in API metadata; otherwise keep false and resolve unknown outcomes via state queries.

~~~java
// For READ-ONLY API labs only; never blindly apply to Create/Delete.
RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 1500; // ms
runtime.readTimeout = 4000;    // ms
runtime.autoretry = true;
runtime.maxAttempts = 3;       // Verify exact semantics of your SDK version.
client.describeInstancesWithOptions(request, runtime);
~~~

**Never stack** SDK retries with Spring Cloud Gateway, Resilience4j, Feign, and UI retries simultaneously. If three layers each perform 3 total attempts (including initial), downstream can see **3×3×3 = 27 attempts** for 1 logical operation; if each layer runs **3 retries after the first**, the upper bound reaches **4³ = 64 attempts**. That is a worst-case bound, not every request.

### 11.3. Java Async SDK Retry Policies Differ from Sync

**Java asynchronous SDK retry policy (04/06/2026)** docs support `RetryPolicy.builder()` inside `ClientOverrideConfiguration`:

~~~java
// ASYNC SDK POLICY SAMPLE; requires AsyncClient/credential provider.
darabonba.core.policy.retry.RetryPolicy policy =
    darabonba.core.policy.retry.RetryPolicy.builder()
      .backoffStrategy(
          darabonba.core.policy.retry.backoff.BackoffStrategy.defaultStrategy())
      .retryCondition(
          darabonba.core.policy.retry.conditions.RetryCondition.defaultRetryCondition())
      .numRetries(2) // Two retries after initial request in this policy.
      .build();

darabonba.core.client.ClientOverrideConfiguration config =
    darabonba.core.client.ClientOverrideConfiguration.create()
      .setRetryPolicy(policy);
~~~

Async SDK docs describe retrying HTTP **408, 429, 500, 502, 503, 504**, specific exceptions, and **full-jitter** exponential backoff (base **100ms**, cap **20,000ms**), with a default policy of up to **3 retries** per the async page. **Never assume these async defaults apply to synchronous V2.** When endpoints send `Retry-After` or throttling hints, verify whether the SDK policy honors the header rather than assuming all clients read it.

### 11.4. Computing Multi-Attempt Deadlines

A rough upper-bound planning formula:

\[
T_{\text{upper}} \gtrsim
N_{\text{attempts}}
\cdot (T_{\text{pool wait}}+T_{\text{connect}}+T_{\text{response}})
+\sum_i T_{\text{backoff},i}
+T_{\text{other}},
\]

noting **this is only a conservative estimate**, not an exact guarantee across transports: stages overlap, reused connections skip connect, read timeouts may reset per chunk, and DNS/TLS are not always governed by the same clock.

For example, **3 total attempts**, each waiting 0.5s in pool, 1.5s connect, 4s response, plus backoffs 0.2s and 0.4s:

\[
T_{\text{budget approx}}=3(0.5+1.5+4)+0.2+0.4
=18.6\ \mathrm{s}.
\]

If the user-facing API has a 3-second SLO, this configuration clearly violates it. Enforce an overall deadline, fewer attempts, faster failure, and async jobs for inherently slow operations.

### 11.5. Distinguishing Retryable vs. Permanent Errors

| Error/Response | Usually Retry? | Condition |
| --- | --- | --- |
| Temporary DNS failure, network reset | Yes, bounded | If operation is idempotent or has key/state-check |
| TCP connect timeout | Possibly | Check security group/route; never retry endlessly if misconfigured |
| Read timeout | **Unknown outcome** | Read-only can retry; mutating must query state first |
| HTTP 429 `Throttling` | Yes, with **backoff** | Read quotas/hints; cut rate and concurrency |
| HTTP 503/504 | Conditionally | Matching operation/key/deadline |
| `InvalidParameter`/`InvalidRegionId` | No | Fix code/config |
| HTTP 401/403, `Forbidden` | No | Fix IAM/RAM/auth/STS expiration |
| `ResourceNotFound` | Do not retry blindly | Check consistency/window of the specific API |
| SSL certificate mismatch | No | Fix endpoint/truststore/proxy; **never disable TLS** |
| Pool acquisition timeout | Do not fix via network retries | Cut concurrency or resize pool after measuring |
| Client cancelled/deadline exceeded | No if deadline passed | Return unknown state and ensure reconciliation |

### 11.6. State Machine for Request Retries

~~~mermaid
flowchart TD
  START["OpenAPI call"] --> RES{"Response"}
  RES -->|"Success"| PASS["Record RequestId + finish"]
  RES -->|"Permanent 4xx/auth"| FAIL["Stop, fix permission/input"]
  RES -->|"429/5xx transient or transport"| IDEMP{"Idempotent or safe query?"}
  IDEMP -->|"No / mutating unknown"| CHECK["Query operation/resource state"]
  IDEMP -->|"Yes"| BUDGET{"Deadline + retry budget left?"}
  CHECK --> BUDGET
  BUDGET -->|"Yes"| BACKOFF["Exponential backoff + jitter"]
  BACKOFF --> START
  BUDGET -->|"No"| PENDING["Return retry-later / escalate; preserve operation key"]
~~~

**SDK retries are transport behavior, not a compensation protocol.** Your Alibaba Cloud account is the source of truth for resources; an API that already created an instance, snapshot, or task is never "undone" merely by cancelling a client-side `CompletableFuture`.

## 12. Spring Boot Apps on ACK/ECS: Client Reuse and Resilience

### 12.1. Singleton SDK Client per Operation Group

~~~java
// Spring Boot 3 skeleton - configure credential chain in environment.
@Configuration
public class AliyunSdkBeans {
    @Bean
    public com.aliyun.credentials.Client aliyunCredentials() throws Exception {
        // Handles token caching + refresh per Credentials SDK.
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public com.aliyun.ecs20140526.Client ecsSdkClient(
        com.aliyun.credentials.Client credentials
    ) throws Exception {
        com.aliyun.teaopenapi.models.Config config =
            new com.aliyun.teaopenapi.models.Config();
        config.setCredential(credentials);
        config.setRegionId("ap-southeast-1");
        config.setConnectTimeout(1500);
        config.setReadTimeout(5000);
        config.setMaxIdleConns(10);
        return new com.aliyun.ecs20140526.Client(config);
    }
}
~~~

A **singleton bean** does not solve everything: when 200 servlet threads call the client concurrently, the SDK still dispatches 200 HTTP requests. Add **Spring-side concurrency/bulkhead limits** aligned with cloud API quotas and polling patterns. Load regions/endpoints/limits from externalized environment config rather than hardcoding real Regions in production source.

### 12.2. Bounded Executors Instead of Unbounded Futures

Run the **synchronous SDK** inside a bounded thread pool when invoked from async/reactive APIs. In WebFlux, never block Reactor event loops. With the **async SDK**, avoid `future.join()` on event loops; prefer callback/completion chaining and bounded CPU executors for parsing/business logic.

Flow model:

~~~text
Inbound GET /admin/inventory
  -> Authorization (RAM app scope)
  -> Cache lookup (short TTL)
  -> Acquire application bulkhead slot
  -> Call ECS OpenAPI with bounded per-call timeout
  -> Release bulkhead slot in finally/completion
  -> Cache sanitized result if permitted
  -> Return response or classified 429/503/timeout error

If app bulkhead full:
  reject quickly or queue with explicit small capacity
  DO NOT spawn unlimited tasks waiting for SDK connection pool
~~~

### 12.3. Coordinating HPA and Outbound Connections

On ACK, if HPA scales from 3 pods to 12, **each pod keeps its own HTTP pool**. Total connections, token refreshes, and telemetry calls scale nearly linearly with pod count, while **Alibaba Cloud API quotas per account/Region do not automatically grow**.

Do:

- Cap per-pod concurrency and **aggregate polling rates**.
- Use distributed rate limiting or leader election for periodic inventory refreshes.
- Stagger crons/schedules with jitter; avoid every pod calling `DescribeInstances` at `:00`.
- Monitor CloudMonitor dashboards and API `Throttling` errors.
- Use caches/TTLs/event signals instead of 12 pods polling every second.
- Watch outbound network/NAT SNAT/FDs, especially with many endpoints and short-lived connections.

### 12.4. Health Checks Must Not Continuously Call OpenAPI

A liveness probe calling ECS `DescribeInstances` on every pod every 5 seconds creates a **control-plane flood**, introduces external network coupling, and triggers Kubernetes pod restarts whenever the cloud API slows down. Liveness should verify internal process health; readiness may reflect critical local dependencies without marking every pod unready over a brief 429 on an inventory API.

### 12.5. Deadline Propagation from Inbound Gateways

If the caller sends a 2-second HTTP deadline while the SDK read timeout is 10 seconds, server threads keep waiting after the caller gives up. Propagate request deadlines and set **per-call budgets shorter than remaining time**. For mutating control APIs, timeouts require an **operation key/status-check mechanism**, not just closing sockets hoping the backend rolls back.

### 12.6. An API Client Is Not a Queue

If users request 10,000 ECS resources per minute, do not fire 10,000 futures hoping `pool=128` handles it. The pool builds pending queues, triggers retries, spikes GC, and misses deadlines. Optimize with:

- Official API pagination/batching.
- Cached inventory snapshots in OSS/RDS with proper retention.
- Periodic sync jobs with concurrency/rate budgets.
- Work queues for slow tasks, returning `202 Accepted` if business workflows allow.
- Rate limiters before OpenAPI and circuit breakers when the control plane degrades.

## 13. Observability: Measuring Pools, Connections, Timeouts, and Retries at the Right Layer

### 13.1. Stage-by-Stage Metrics

| Group | Recommended Metrics | Meaning |
| --- | --- | --- |
| **Application inbound** | RPS, concurrent requests, p50/p95/p99, cancellation rate | Does the client even need a live OpenAPI call? |
| **Outbound calls** | Calls/s by action/product/Region, success/4xx/5xx, SDK retry attempts | Are outbound calls exceeding business requests? |
| **Pool total** | Leased/active, available/idle, pending acquires, cap | Is the pool starving or wasting sockets? |
| **Pool latency** | Acquire wait p50/p95/p99, acquire timeouts | Requests stalled before TCP connect |
| **DNS** | Lookup latency/errors, stale address symptoms | VPC resolver/DNS/cache |
| **TCP/TLS** | Connect latency/failures, TLS handshake/errors | Network/SG/cert/proxy |
| **Response** | Time-to-first-byte, read/response latency, bytes, parsing time | Slow cloud API vs. slow client |
| **Retry** | Retry rate, backoff duration, exhausted retries, 429 rate | Amplification/quota pressure |
| **JVM** | Blocked threads, executor queues, heap/GC, FDs, socket states | Resource exhaustion |
| **Infrastructure** | NAT/SNAT exhaustion, egress drops, VPC/SGs, ECS/ACK CPU | Network path saturation |
| **Business** | Inventory freshness, provisioning completion, duplicate creates | User outcome beyond HTTP |
| **Cost** | ECS/ACK sizing, NAT processing/egress, logs, CloudMonitor/SLS | Is performance tuning cost-effective? |

**Note:** SDKs/transports may **not export** every leased/available/pending metric out of the box. Combine HTTP client metrics where available, OpenTelemetry/Micrometer instrumentation, and OS socket stats—never pretend `Config.maxIdleConns` automatically publishes an `activeConnections` metric.

### 13.2. Tracing an OpenAPI Call

Each outbound call should record metadata:

~~~json
{
  "trace_id": "trace-lab-bc41",
  "operation": "Ecs.DescribeInstances",
  "region_id": "ap-southeast-1",
  "sdk_family": "Java-V2-synchronous",
  "configured_connect_timeout_ms": 2000,
  "configured_read_timeout_ms": 6000,
  "configured_max_idle_connections": 10,
  "attempt": 1,
  "client_elapsed_ms": 184,
  "result_category": "SUCCESS",
  "request_id": "redacted-cloud-request-id"
}
~~~

This is a **reference log schema**, not auto-generated SDK output. **Never log AccessKeys, STS tokens, raw `Authorization` headers, full ECS inventory, PII-bearing request bodies, or signed URLs.** When a failure receives no HTTP response, **no cloud `RequestId` may exist**: record your local trace/correlation ID and timestamp instead of fabricating a `RequestId`.

### 13.3. Splitting "Timeout" into Specific Categories

Avoid one opaque `sdk_timeout_total` metric hiding root causes. Split into at least:

- `pool_acquire_timeout`: failed to lease a connection from the pool.
- `connect_timeout`: failed to open a TCP connection within budget.
- `read_response_timeout`: response/bytes did not arrive as expected.
- `overall_deadline_exceeded`: business caller ran out of time.
- `retry_budget_exhausted`: exceeded allowed attempts.
- `client_cancelled`: caller aborted.
- `cloud_throttling_429`: endpoint reported quota exhaustion.
- `authentication_authorization_error`: 401/403/invalid token, never label as network timeout.
- `tls_cert_error`: trust/hostname/proxy error.

Exceptions are often wrapped in `TeaUnretryableException`/`CompletionException`; **inspect the cause chain** and response codes instead of string-matching only `e.getMessage()`.

### 13.4. CloudMonitor/SLS and Tracing on ACK

For ECS/ACK deployments:

1. Emit application metrics via Micrometer/OpenTelemetry where approved.
2. Monitor CPU, memory, and network/NAT/instance metrics in **Alibaba Cloud CloudMonitor**.
3. Ship structured logs with retention and PII masking to **Simple Log Service (SLS)**.
4. Link APM traces across user request → Spring service → OpenAPI action with safe **endpoint/product labels**.
5. Build dashboards per **client SDK family**, avoiding mixing synchronous idle-pool stats with async total-pool stats.
6. Define SLOs around **accepted useful responses** and latency, not just open connection counts.
7. Base alerts on **error budgets** and traffic windows to avoid paging on a single idle-hour timeout.
8. Check Billing/Cost Center to ensure extra pods/NAT/logging remain within budget.

## 14. Networking, TLS, and Endpoints on Alibaba Cloud

### 14.1. Public vs. VPC Endpoints

A Spring Boot app on ECS/ACK can call APIs via an **Internet endpoint** or a **VPC endpoint** where supported by product/Region:

| Route | Benefits | Risks / Notes |
| --- | --- | --- |
| **Public Internet endpoint** | Reachable from laptops/approved environments | Internet/NAT/proxy/firewall, egress billing/latency |
| **VPC endpoint** | Traffic stays on Alibaba Cloud's internal network, avoiding public paths | Must be **supported by product/Region**, with valid DNS/VPC routing and access policies |
| **Corporate HTTPS proxy** | Centralized outbound control | TLS inspection, proxy auth, added queue/connect/handshake time |
| **PrivateLink/VPC endpoint service** | Private network when provided by product | Not offered by all services; separate policies/quotas |

Per common `Config` docs, `Config.network="vpc"` resolves VPC endpoints for supported products; SLS specifically uses `intranet`/`accelerate`. **Never change `ecs.*.aliyuncs.com` to a guessed host**, and never switch to unencrypted HTTP to "avoid connect timeouts." Verify endpoints in **API Explorer/Product endpoint references**.

### 14.2. DNS/TCP/TLS Failures Can Look Alike in the Application

~~~text
Request -> DNS resolution -> connect to resolved IP:443
        -> TLS certificate hostname verification
        -> HTTP signed request
        -> service response
~~~

- **DNS error:** check resolvers, VPC DNS, network policies, and JVM DNS caching.
- **TCP connect timeout:** check Security Groups, VPC routes/NAT, outbound firewalls, endpoint host/port, and proxies.
- **TLS error:** expired/untrusted cert or hostname mismatch; **never set `ignoreSSL=true`**.
- **Read timeout:** transport connected, yet response is slow; check product quotas, server processing, or network jitter.
- **Connection reset:** server/LB/proxy closed an idle socket while client reused a stale one; tune idle eviction/keep-alive per transport.
- **Proxy path:** ensure `NO_PROXY`/`noProxy` covers private endpoints; misconfiguration routes private API traffic through corporate public proxies unintentionally.
- **IPv4/IPv6:** verify endpoint DNS family, egress support, and transport Happy Eyeballs behavior; never assume every Region supports IPv6 identically.

### 14.3. Never Use `ignoreSSL=true` to Fix Timeouts

~~~java
// Dangerous anti-pattern — NEVER deploy to production:
// config.setIgnoreSSL(true);
// runtime.ignoreSSL = true;
// asyncHttpClientBuilder.ignoreSSL(true);
~~~

Disabling TLS verification lets requests signed with AccessKeys/STS tokens traverse spoofed proxies/servers, leaking credentials and breaking integrity. If certificates fail:

1. Confirm you are calling the **right Alibaba Cloud product/Region endpoint**.
2. Check the truststore/JDK CA certs and corporate TLS inspection proxies.
3. Check machine clock, issuer, hostname/SNI, and HTTP vs. HTTPS.
4. Update truststore/cert policies through approved security channels.
5. Keep `ignoreSSL=false`/verification active.
6. Never log sensitive values during TLS debugging.

### 14.4. Credential Providers Have Their Own Timeouts

**Fetching STS tokens via ECS metadata/RAM roles/OIDC or `AssumeRole`** performs network calls separate from the main ECS API. Credentials SDKs cache/refresh, yet slow refreshes delay business OpenAPI calls **before HTTP transport even runs**. Therefore:

- Prefer **one long-lived, auto-refreshing credentials provider**.
- Never instantiate new providers per request, hammering metadata/STS.
- Separate **credential refresh latency** from ECS `DescribeInstances` latency.
- Check timeout settings on the **Credentials SDK** independently rather than assuming `Config.readTimeout` governs metadata/STS clients.
- On ACK/ECS, use IAM/RAM least privilege plus namespace/network isolation so unrelated pods cannot grab credentials.
- Avoid static root AccessKeys in pod env; use roles/OIDC where supported.

## 15. Troubleshooting: Symptoms, Causes, and Adjustments

### 15.1. Common Fault Lookup Table

| Symptom | Likely Cause | Remediation |
| --- | --- | --- |
| `connect timed out` on first request | Bad SG/firewall/NAT/endpoint, proxy | Verify DNS/TCP reachability, endpoint, and network path |
| `Read timed out` after connect | Slow service, large payload, network lag | Measure response latency, quotas, p95/p99; tune read budget |
| Async pool acquire timeout | Low `maxConnections`/`PerRoute`, sockets held long | Measure leased/pending, bound concurrency, tune pool via load test |
| Sync V2 `maxIdleConns=10` yet active >10 | `maxIdleConns` caps **idle** only | Do not treat as active cap; add semaphore/bulkhead |
| Timeouts after ACK scale-out | Aggregate clients/connections/requests rose | HPA/cron jitter, global rate limiter, quotas |
| p99 spikes, pool pending >0 | Pool handles normal RPS, struggles on bursts/hotspots | Per-route caps, batching, app admission, limited retries |
| CPU/GC spikes from per-request client creation | Pools/providers rebuilt continuously | Singleton clients and cached credentials |
| Too many sockets/FDs | Too many clients, bad idle caps/lifetimes, unbounded concurrency | Limit clients, close async resources, inspect sockets |
| Excessive `TIME_WAIT` | TCP/TLS churn from lack of reuse | Enable pool/keep-alive; stop per-request construction |
| Connection reset on idle reuse | Server/proxy dropped idle socket; stale reuse | Tune idle eviction/keep-alive per transport |
| `UnknownHostException` | Bad DNS/VPC resolver/config | Check DNS, VPC, endpoint metadata; never retry blindly |
| `SSLHandshakeException` | CA/SNI/hostname/proxy mismatch | Fix certs/truststore; preserve TLS verification |
| 401/403/`Forbidden` | Expired RAM/STS token or missing policy | Fix credentials provider/role/permissions, not timeouts |
| 429 `Throttling` | Account/Region/action API quota | Backoff/jitter, reduce rate, cache, check quota |
| 503/504 on slow OpenAPI | Control plane/LB/timeout path | Bounded retries + classify unknown mutating outcomes |
| Client fails with `SocketTimeoutException` inside wrapper | Cause chain/Tea error mapping | Inspect causes and `RequestId` if present |
| `Config` read=10s, per-call read=1s | `RuntimeOptions` takes higher precedence | Check overrides; never mutate shared `RuntimeOptions` |
| Async `HttpClient` response=20s, call times out at 5s | `RequestConfiguration` override | Check request/client/transport precedence |
| Synchronous V2 `Config` lacks `setMaxConnections` | API exposes `maxIdleConns` only | Use async SDK or app bulkhead |
| Duplicate ECS Create after timeout | API succeeded before client retried | Query resource state, use `ClientToken` if supported |
| Load test results defy expectations | Retries/batching/GC/network noise | Disable retries for baseline, count attempts, warm up |
| Enlarging pool yields no throughput gain | Cloud API quota/throttling | Cut concurrency, cache/batch, plan quotas |
| Read timeout only via proxy | Proxy queue/TLS inspect/idle timeout | Compare direct vs. proxy per policy; check proxy metrics |
| Slow OIDC/STS refresh while HTTP connects fine | Credential provider network/refresh | Separate metrics for credential acquisition |
| "Fixed" JDK TLS by disabling verification | Severe security bypass | Restore trust chain; never skip verification |
| Classic SDK code misbehaves with V2 | Different classes/packages, dependency conflicts | Verify SDK family, version, and docs |

### 15.2. 12-Step Investigation Procedure

1. Record **Region, product, action, endpoint, SDK family/version, and HTTP transport**.
2. Capture **trace ID/local correlation** and cloud **`RequestId`** if a response arrived.
3. Classify as **pool acquire**, **DNS**, **TCP connect**, **TLS**, **read/response**, **retries exhausted**, or **business error**.
4. Check for **per-request overrides**, especially `RuntimeOptions`/`RequestConfiguration`.
5. Check **pool state** matching the SDK: sync V2 max idle vs. async total/per-route/leased/pending.
6. Compare p50/p95/p99, leased connections, backlogs, and active Java threads/futures.
7. Check **OpenAPI quota/429 throttling** by account/Region/endpoint without flood testing.
8. Inspect VPC/SG/NAT/DNS/proxy/TLS, public/private endpoints, and credential refresh paths.
9. Audit **SDK retries + app retries**, backoff durations, and end-to-end deadlines.
10. If a mutating call timed out, **query resource/task state before retrying** to avoid duplicates.
11. Tune **one variable at a time** in a lab: acquire, connect, read, pool size, concurrency, retries.
12. Verify business correctness, rollback/recovery readiness, and log before/after metrics and runbooks.

### 15.3. When NOT to Increase Timeouts

- Requests are **stuck in pool acquisition**, not waiting on open connections.
- The cloud service returns **429**: longer deadlines just hold more requests in queues.
- Credentials return **403**: authorization fault, not networking.
- Endpoint/region is wrong: longer timeouts just delay failure detection.
- SSL trust/hostname mismatch: longer timeouts never make invalid certs valid.
- Business APIs need <2s responses while SDK retries can stall for 30s.
- Resource creation hit an unknown outcome: higher timeouts lower frequency but **never replace idempotency/reconciliation**.
- Load tests show p99 rises from GC/deserialization rather than networking.

## 16. Lab A: Controlled Local HTTP Timeouts

### 16.1. Objective and Prerequisites

This lab **makes no cloud API calls and requires no Alibaba credentials**. It uses **JDK `HttpServer` and `java.net.http.HttpClient`** to observe fast requests against an intentionally slow server. **This models generic JDK client total request timing; it does not directly measure Tea's `RuntimeOptions.readTimeout` or Alibaba async SDK's `connectRequestTimeout`.**

Prerequisites: **JDK 17+** or a modern JDK with `jdk.httpserver`; run on an authorized local/lab machine. Bind `127.0.0.1` only, never public Internet. Never deploy lab tools/ports to production.

### 16.2. Intentionally Slow Java Mini-Server

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class SlowLocalApi implements AutoCloseable {
    private final HttpServer server;
    private final ExecutorService workers = Executors.newFixedThreadPool(2);

    public SlowLocalApi() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(1500); // 1.5s server processing, lab only.
                byte[] body = "OK".getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set("Content-Type", "text/plain");
                exchange.sendResponseHeaders(200, body.length);
                try (java.io.OutputStream out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (java.io.IOException e) {
                // Client timed out and closed socket; expected in timeout test.
                exchange.close();
            } finally {
                exchange.close();
            }
        });
        server.setExecutor(workers);
    }

    public int start() {
        server.start();
        return server.getAddress().getPort();
    }

    @Override public void close() {
        server.stop(0);
        workers.shutdownNow();
    }
}
~~~

**Bind loopback only.** Exception handling is minimal for lab clarity; production servers need structured observability and graceful lifecycles.

### 16.3. Java `HttpClient` Demonstrating Connect vs. Total Request Timeout

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public final class TimeoutLocalDemo {
    public static void main(String[] args) throws Exception {
        try (SlowLocalApi local = new SlowLocalApi()) {
            int port = local.start();
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(300))
                .build();

            URI uri = URI.create("http://127.0.0.1:" + port + "/slow");
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofMillis(500)) // Overall JDK request timeout.
                .GET()
                .build();

            try {
                client.send(request, HttpResponse.BodyHandlers.ofString());
                throw new AssertionError("Expected timeout did not occur");
            } catch (HttpTimeoutException expected) {
                System.out.println("PASS: 500ms request timeout before 1500ms response");
            }
        }
    }
}
~~~

**Expected:** because the server sleeps 1.5s while the JDK request timeout is 0.5s, the client throws `HttpTimeoutException` (assuming normal scheduler timing). **Loopback TCP connect succeeds rapidly**, so `connectTimeout=300ms` is not the limiting factor. Changing `HttpRequest.timeout(Duration.ofSeconds(3))` typically lets the lab request succeed.

**Important:** **JDK `HttpClient`'s `HttpRequest.timeout`** governs that client's request timeout; do not treat it as proof of Alibaba Cloud SDK's `RuntimeOptions.readTimeout`. Real SDK tests require mock transports or approved staging adapters.

### 16.4. Additional Experiments

| Test | Action | Expected |
| --- | --- | --- |
| Fast endpoint | Server adds zero delay | Succeeds quickly |
| Slow endpoint (1.5s), request timeout 0.5s | As coded | `HttpTimeoutException` |
| Slow endpoint (1.5s), request timeout 3s | Edit lab request builder | Succeeds (on healthy machine) |
| Shut down server before call | Server not listening | `ConnectException`/`ConnectTimeout` depending on OS |
| N requests, 2 server worker threads | Send 5–10 concurrent requests | Server backlog increases p95 |
| Request cancelled | Cancel future in JDK async client | Local cancellation; never proves server stopped processing |

**Never induce real timeouts by firing requests at random Internet addresses.** Use team-managed dummy endpoints, fake transports, or approved lab network emulators to test network faults.

## 17. Lab B: Configuring the Alibaba Cloud SDK in an Authorized Environment

### 17.1. Preparing a Read-Only Lab

**No ECS creation, modification, or deletion is required** to practice connection pools and timeouts. You only need permission to call `Ecs:DescribeInstances` in one Region; RAM policies may use **`AliyunECSReadonlyAccess`** in a sandbox or a minimal custom policy scoped by API support.

| Component | Requirement |
| --- | --- |
| Environment | Approved ECS/ACK namespace/laptop |
| Region | Valid account Region, e.g., `ap-southeast-1` |
| Java | JDK compatible with chosen SDK version; lab recommends JDK 17 |
| Synchronous V2 SDK | ECS `ecs20140526` + Tea OpenAPI/Credentials dependencies |
| Optional async | `aliyun-gateway-pop` + async HTTP transport per docs |
| Credentials | RAM role/OIDC/STS via provider chain; local labs use short-lived read-only keys |
| Network | Valid ECS endpoint, TLS certificate verification |
| Quota/budget | Within ECS action quotas; never stress-test the control plane |
| Logging | Log only masked latency/status/`RequestId`; never print instance inventories |
| Cleanup | Stop tests, shut down dedicated lab resources; never delete shared roles/VPCs |

**Never load-test `DescribeInstances` at 500 RPS.** Cloud control-plane APIs enforce quotas that could disrupt the account; use **10–30 paced requests**, or switch to a mock adapter.

### 17.2. Step 1 — Verify SDK Versions First

- In your sandbox Java project, confirm imports `com.aliyun.ecs20140526.Client` and `com.aliyun.teaopenapi.models.Config`.
- Pick an `ecs20140526` release from **OpenAPI Portal/Maven Central**, keeping transitive Tea dependencies aligned.
- Verify the credentials provider resolves from IAM/RAM role/STS without printing secrets.
- Verify `RegionId` and endpoint against product docs; never invent non-Alibaba hostnames.
- Create the client **once**, never inside a benchmark loop.
- Run synchronous V2 and async SDK tests separately to avoid mixing defaults.

### 17.3. Step 2 — Call `DescribeInstances` with Global `Config`

Using the code in Section 5.2:

~~~text
Lab policy:
  Config.connectTimeout = 2000 ms
  Config.readTimeout    = 6000 ms
  Config.maxIdleConns    = 10
  RuntimeOptions.autoretry = false

Expected:
  Read-only ECS DescribeInstances call succeeds with authorized credential.
  Measured latency is recorded.
  Response is NOT dumped to shared log.
~~~

**Never hardcode a fixed latency target** like "always <200ms": network, Region, instance count, and cloud conditions vary. If the test fails with auth/permission errors, log it as a **permission error** rather than tweaking timeouts to force a PASS.

### 17.4. Step 3 — Test Per-Request Overrides

Reusing the same client, issue requests **sequentially**, not concurrently:

~~~text
Test A:  RuntimeOptions unset -> Config 2000/6000 ms.
Test B:  RuntimeOptions.connectTimeout = 1000;
         RuntimeOptions.readTimeout = 3000; -> request-level 1000/3000.
Test C:  RuntimeOptions.connectTimeout = 100;
         RuntimeOptions.readTimeout = 100; -> intentionally aggressive.
Test D:  RuntimeOptions unset again -> client-level remains 2000/6000.
~~~

Results A/B/D verify **per-call precedence**; test C **may** time out, though not necessarily, since reused connections and healthy endpoints often respond under 100 ms. **Do not mark FAIL if C happens to succeed**—record observed timings without artificially disrupting the Internet to force a failure.

### 17.5. Step 4 — Evaluate `maxIdleConns` Reuse

Keep one synchronous V2 client across 20 read-only calls spaced closely enough to reuse connections. Compare two `Config.maxIdleConns` values—**1 and 10**—creating a separate client for each config before sending:

- Record total latency, attempt counts, errors, and process socket stats if available.
- Never conclude `maxIdleConns=1` caps concurrency at 1.
- A client making sequential requests needs only **one** idle connection, so differences between 1 and 10 may **not be visible**.
- To observe differences, test bursty/concurrent workloads **against a mock endpoint**, never pushing cloud control planes past quotas.
- Observe idle sockets after ~10 seconds per synchronous V2 docs, verifying against your exact HTTP client version; OS `TIME_WAIT` is not an idle reusable socket.

### 17.6. Step 5 — Test Async Pool with Mock/Staging

With the Java async SDK and an authorized mock HTTP backend:

1. Create **one** async client backed by `ApacheAsyncHttpClientBuilder`.
2. Set `maxConnections=4`, `maxConnectionsPerRoute=2`, `connectRequestTimeout=500ms` for the lab.
3. Have the mock server take 2 seconds per request and submit 6 concurrent requests.
4. Measure leased/pending pool metrics (if exposed), elapsed time, and acquisition timeouts.
5. Raise `maxConnectionsPerRoute=4` keeping everything else constant; compare latency/throughput.
6. Adjust response timeout from 1s to 4s **in the lab only** and observe behavior.
7. Watch CPU/event-loops/FDs without blocking callbacks or logging sensitive payloads.
8. **Never assume** every call cuts off at exactly 500 ms: callback scheduling, HTTP client queue mechanics, and mock transport timing all contribute; verify via logs/metrics.

**Important caveat:** because OpenAPI involves signatures and metadata, **never** simply point an SDK endpoint at localhost expecting it to behave like a real cloud API. Local mocks require mock servers/adapters understanding the request shape—or test the HTTP transport layer separately and distinguish the scope. Never send credential-bearing signed requests to untrusted endpoints.

### 17.7. Step 6 — Record Evidence-Backed Results

| Run | SDK | Pool Config | Connect/Read/Response | Attempts | p50/p95 | Errors | Conclusion |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| A | V2 sync | Idle=10 | 2000/6000 ms | Measured | Measured | Measured | Baseline |
| B | V2 sync | Idle=10 | Runtime 1000/3000 | Measured | Measured | Measured | Request override |
| C | V2 sync | Idle=1 | 2000/6000 ms | Measured | Measured | Measured | Idle reuse |
| D | Async mock | Total=4, route=2 | Acquire=500, connect=1500, response=4000 | Measured | Measured | Measured | Pool wait |
| E | Async mock | Total=4, route=4 | Same as D | Measured | Measured | Measured | Per-route cap |

**Never fabricate measurements.** Across 10 requests, p95 is statistically noisy; real benchmarks need larger samples in stable mock/staging environments. For live cloud calls, prioritize **correctness and zero throttling**, never chasing benchmark numbers with request floods.

### 17.8. Step 7 — Finish Lab and Clean Up

- Close async SDK clients/transports properly; stop local mocks/load generators.
- Revoke test credentials/STS as needed and clear temporary secrets per policy without committing them to Git.
- Stop ECS/ACK resources **only** if they are dedicated authorized lab instances; never delete shared VPCs/NATs, RAM roles, or Log Projects.
- Archive a table of metrics/anonymized trace IDs, SDK versions, and configs used.
- Check Billing/Cost Center for any billable ECS/ACK/NAT/SLS/CloudMonitor resources.

## 18. Case Study: Spring Boot Inventory API Times Out as Pods Scale

### 18.1. Context

A Spring Boot service on Alibaba Cloud ACK calls `Ecs.DescribeInstances` to display learning infrastructure inventory. The ops team runs **8 pods**, each handling 100 inbound requests/second. **25%** of inbound requests call OpenAPI directly without caching, yielding **200 outbound calls/s** cluster-wide.

- The SDK is **synchronous V2**, yet the team assumed `setMaxIdleConns(10)` meant 10 active sockets/pod.
- Business p95 target is under **1.5 seconds**.
- Initially mean OpenAPI latency was **150 ms**, climbing to **800 ms** under load.
- One team enabled `autoretry=true, maxAttempts=3`, while the gateway also retries twice.
- Networking occasionally returns 429s and read timeouts, surfacing many `TeaUnretryableException`s.
- HPA scales pods from 8 to 16 while the Alibaba Cloud account keeps the same OpenAPI quota.
- Credentials providers are instantiated per request, generating STS metadata traffic.
- An ECS-creation operation shares the exact same retry policy as read-only `DescribeInstances`.

**All figures are hypothetical for the exercise**, not live Alibaba Cloud metrics.

### 18.2. Initial Calculations

Theoretical OpenAPI calls per second:

\[
8\times100\times25\%=200\ \mathrm{calls/s}.
\]

Average concurrency at 0.15s mean latency:

\[
L_1=200\times0.15=30\ \mathrm{calls}.
\]

At 0.8s mean latency while holding 200 calls/s:

\[
L_2=200\times0.8=160\ \mathrm{calls}.
\]

With **8 pods**, average load is **20 calls/pod** when slow; when HPA scales to 16 pods at the same 200 calls/s, average drops to 10 calls/pod, yet **each pod gets its own pool/client** and background polling jobs can double traffic—so total calls may not stay at 200 during scale-out.

**Never infer** from `maxIdleConns(10)` that a pod is limited to 10 concurrent HTTP connections. Switching to an async pool lets you configure total/per-route caps and acquisition timeouts, though you must still verify **Cloud API quotas**, load tests, and traffic prioritization.

### 18.3. Investigation Steps Required

1. Identify the **SDK family** via imports and Maven dependencies.
2. Check effective timeouts: whether `RuntimeOptions` overrides global `Config`.
3. Count **actual HTTP attempts**, not only business requests.
4. Separate 429 quota rejections from pool waits and read timeouts.
5. Measure per-pod/client counts, active calls, p95, `Retry-After`, and SDK retries.
6. Check how many clients/credential providers are created per second.
7. Check DNS/NAT/SG/proxies for connect timeouts; never raise read timeouts to fix DNS.
8. Establish a single-owner retry policy with zero blind retries on mutating ECS APIs.
9. Add a read cache/leader refresh instead of calling ECS on every dashboard view.
10. Enforce bounded per-process in-flight limiters and aggregate control-plane quotas.
11. Test under mock/staging slow/failed responses and verify idempotency.
12. Document SLOs, observability, rollback, and cleanup.

### 18.4. Revised Architecture

~~~mermaid
flowchart LR
  USER["Dashboard requests"] --> API["Spring Boot API on ACK"]
  API --> CACHE{"Inventory snapshot fresh?"}
  CACHE -->|"Yes"| RESP["Return cached sanitized data"]
  CACHE -->|"No"| JOB["Bounded refresh job"]
  JOB --> SEM["Per-pod bulkhead + global rate budget"]
  SEM --> CLIENT["Reused V2 SDK client + provider"]
  CLIENT --> ECS["ECS OpenAPI DescribeInstances"]
  ECS --> STORE["Refresh cache with TTL and timestamp"]
  STORE --> RESP
  METRIC["CloudMonitor + SLS traces"] -.-> SEM
  METRIC -.-> CLIENT
~~~

**Recommended strategy:**

- User-facing APIs serve a valid snapshot stamped with `lastRefreshedAt` and freshness status, rather than forcing browsers to wait on the cloud control plane.
- One background refresh job enforces a **concurrency cap/rate budget** and jittered retries.
- SDK clients and credential providers remain long-lived singletons rather than per-request creations.
- Read-only OpenAPI queries follow read-only policies; mutating calls follow dedicated idempotency/state-check policies.
- Set `Config.connectTimeout/readTimeout` from measurements, using `RuntimeOptions` for special operations without arbitrary resets.
- If total/per-route pool caps are needed, evaluate the **Java async SDK** or an application bulkhead—never invent unsupported APIs on synchronous V2.
- Align HPA/pod scaling with global quotas and keep health checks off frequent ECS OpenAPI calls.
- Monitor **result freshness, accepted/rejected calls, 429s, retries, p95/p99, pool-acquire/FD/CPU**, not just idle socket counts.

### 18.5. Case Study Rubric

| Criterion | Evidence |
| --- | --- |
| Correct SDK config | Sync V2 `maxIdleConns` is not a total cap |
| Timeouts | Distinguishes acquire/connect/read/deadline |
| Calculations | 200 calls/s, $L_1=30$, $L_2=160$ |
| Retry | No 2–3 layer stacking; idempotency on mutations |
| Credentials | Reused auto-refreshing RAM role/OIDC provider |
| Operational safety | No cloud control-plane floods, TLS stays enabled |
| Performance | Appropriate cache/bulkhead/quotas, p95 measured |
| Observability | Action/Region/client/pool/retry/error causes |
| Resilience | State query after mutating timeouts, recovery plan |
| Cost | ACK/ECS compute, NAT/logging, and quota constraints |

## 19. Self-Check Questions

1. Which costs of an HTTPS call does an HTTP connection pool reduce?
2. Does an idle connection cap equal maximum active connections?
3. What is the default synchronous V2 `Config.maxIdleConns`?
4. What is the fixed idle connection timeout documented for synchronous V2 pools?
5. What are the default synchronous V2 `Config.connectTimeout` and `readTimeout`?
6. In synchronous V2, which takes priority between `RuntimeOptions` and `Config`?
7. Why shouldn't a shared `RuntimeOptions` instance be mutated across threads?
8. What are the default total and per-route connection limits in the Java Async SDK?
9. How does async SDK's `connectRequestTimeout` differ from `connectionTimeout`?
10. What is the async SDK's default response timeout?
11. Are `maxIdleTimeOut` and `keepAlive` in the async builder the same as total pool size?
12. What is the precedence order among `RequestConfiguration`, `ClientOverrideConfiguration`, and `HttpClient` in async?
13. Why can't JDK `HttpClient`'s `HttpRequest.timeout` explain everything about Tea `RuntimeOptions.readTimeout`?
14. Does `HttpClientConfig` belong to Java SDK V1 or V2?
15. Can V1's `DefaultAcsClient` be used with V2's `teaopenapi.models.Config`?
16. Why does instantiating a new SDK client per API call hurt connection reuse?
17. What can creating a new Credentials provider on every call cause?
18. Does `connectTimeout=1s` and `readTimeout=3s` prove the whole call finishes under 4s?
19. Can a 30s pool-acquire timeout cause a 1s-SLO caller to fail even with a 1s connect timeout?
20. When a caller reuses a pooled socket, must a TCP connect happen?
21. Is a read/socket timeout always a wall-clock response deadline?
22. At 200 calls/s and 150ms mean latency, how many concurrent calls exist on average?
23. If mean latency rises to 800ms at the same arrival rate, how does concurrency change?
24. Does a per-pod pool enforce an Alibaba account-wide QPS limit?
25. Can `maxConnectionsPerRoute` block an endpoint even when the total pool still has free slots?
26. When hitting 429 `Throttling`, does raising total pool size increase OpenAPI quotas?
27. Why can HPA scaling pods increase control-plane polling?
28. When should `DescribeInstances` be cached instead of calling the API per browser request?
29. Why might an ECS creation API have succeeded even when the SDK threw a read timeout?
30. Before retrying an ECS creation API, which field/mechanism should you check in metadata?
31. Is Tea `autoretry` enabled or disabled by default?
32. What default backoff style is documented in the Java async SDK retry policy?
33. If client, gateway, and service each allow 3 total attempts, what is the worst-case multiplicative attempts?
34. When receiving a 403 `TeaException`, should you adjust timeouts or permissions?
35. Why shouldn't TLS verification be disabled just to bypass `SSLHandshakeException`?
36. How do public endpoints and VPC endpoints differ in operational risk?
37. Does a credential refresh failure necessarily mean an ECS OpenAPI connect timeout?
38. Why log cloud `RequestId` and local trace ID separately?
39. What harm can a liveness probe calling `DescribeInstances` continuously cause?
40. Is a 20-request live read-only load test enough to establish production p99 accurately?
41. Beyond total request latency, which metrics reveal connection pool exhaustion?
42. When a proxy/LB closes an idle socket, what error can appear on reuse?
43. For safe lab testing, where should slow backends be simulated instead of stressing real endpoints?
44. Why must connection pool tuning go hand in hand with retries, timeouts, and quotas?
45. Before upgrading a 2.x SDK to another release, what compatibility items must be verified?

**Answer hints:** (1) TCP/TLS handshakes/socket churn; (2) no; (3) 5; (4) 10 seconds per docs; (5) 5000/10000 ms; (6) `RuntimeOptions`; (7) mutable shared state/races; (8) 128/128; (9) pool wait vs. opening TCP; (10) 20000ms; (11) no; (12) `Request > Client > HttpClient > defaults`; (13) different client transports; (14) V1; (15) no; (16) pool/handshake churn; (17) metadata/STS refresh storms; (18) no, pool acquire/DNS/retries add time; (19) yes; (20) no; (21) not necessarily; (22) 30; (23) 160; (24) no; (25) yes; (26) no; (27) each pod polls independently; (28) read-heavy inventories tolerating slight staleness; (29) response may drop after server commit; (30) `ClientToken`/idempotency if supported plus state query; (31) false; (32) exponential full jitter in async policy docs; (33) 27; (34) permissions/credentials; (35) MITM risk; (36) network paths/routing/support; (37) no; (38) failed requests without HTTP responses lack `RequestId`; (39) quota load/false restarts; (40) no; (41) leased/available/pending/acquire latency; (42) connection reset; (43) loopback/mock/staging; (44) pools do not protect server quotas or deadlines; (45) class signatures, default configs, transport, retry semantics, credentials, and TLS.

## 20. Summary and Official Documentation

### 20.1. Key Principles to Remember

**Configuring one connection pool or two timeouts can never guarantee every API call succeeds.** On Alibaba Cloud, you must design HTTP clients, cloud quotas, retries, and business deadlines together:

1. **Choose the right SDK family.** Synchronous Java V2 uses `Config/RuntimeOptions`; async Java uses `ApacheAsyncHttpClientBuilder/ClientOverrideConfiguration/RequestConfiguration`; Classic V1 uses `HttpClientConfig`.
2. **Never treat `maxIdleConns` as a total cap.** Synchronous V2 docs expose max idle only; the async SDK provides `maxConnections` and `maxConnectionsPerRoute` per the transport guide.
3. **Connect timeout differs from pool-acquire timeout.** When the pool is full, requests wait for a socket; raising connect timeout will not fix pending acquires.
4. **Read/response timeout differs from overall deadline.** Retries/backoff/queues/DNS/TLS can stretch an operation far past the sum of those two timeouts.
5. **Defaults depend on the SDK.** Sync V2: 5s/10s, idle default 5; async: 10s/20s, pool 128/128, acquire 30s.
6. **Tune from data:** measure p95/p99/attempts/leased/pending/429s, sizing concurrency and timeouts to workloads and quotas.
7. **Reuse clients + credential providers**, especially on ACK/ECS as pods scale; never refresh tokens or instantiate HTTP clients per request.
8. **Never blindly retry mutating APIs after timeouts.** Query resource state first and use idempotency keys where supported.
9. **Protect TLS and endpoints.** Never use `ignoreSSL=true`, and never send signed OpenAPI requests to untrusted domains.
10. **Lab safely before production:** use local mocks for slow/timeout tests; real cloud APIs stay read-only within paced, approved budgets.
11. **Account for cost:** oversized pools, HPA, NAT egress, logs/monitoring, cloud quotas, and operation retries all carry costs.
12. **Do not equate "test code runs" with production readiness**; require compatibility checks, load tests, rollback/runbooks, and separate Content QA.

### 20.2. Alibaba Cloud Java SDK V2 Synchronous (Tea/Darabonba)

- [V2.0 Java SDK recommended — configuration classes, defaults, credentials and params (23/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/)
- [Configure a connection pool in Java V2 synchronous — maxIdleConns, 10s idle timeout (12/08/2024)](https://www.alibabacloud.com/help/en/sdk/developer-reference/connection-pool-of-an-http-client)
- [Configure Java V2 connect/read timeouts — RuntimeOptions/Config precedence](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration)
- [Java V2 retry mechanism — RuntimeOptions.autoretry/maxAttempts (14/10/2025)](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries)
- [Java V2 advanced configuration — pool, HTTPS, proxies, timeouts and retries (18/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-configuration/)
- [ECS Java SDK V2 code example — DescribeInstances (10/04/2026)](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java)
- [Java V2 managed credentials/RAM roles/STS/OIDC (21/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials)
- [Java SDK FAQ — connect/read timeout, network and exception diagnosis (2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq)

### 20.3. Alibaba Cloud Java Asynchronous SDK

- [Async Java HTTP pool — maxConnections, per-route, idle and acquire (22/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-http-connection-pool-configuration)
- [Async Java timeout configuration — 10s/20s, precedence and Duration (17/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration)
- [Async Java generalized calls — CommonAsyncClient, ApacheAsyncHttpClientBuilder](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-generalization-invocation)
- [Async Java retry policy — numRetries, exponential full jitter (04/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy)
- [Async Java advanced configuration — network, pool, security and timeouts](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-advanced-configuration/)
- [Async Java credentials providers and OIDC/ECS role (22/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials)

### 20.4. Classic V1 and System Principles

- [Classic Java SDK V1 — HttpClientConfig pool settings (02/07/2024)](https://www.alibabacloud.com/help/en/sdk/developer-reference/connection-pool-of-an-http-client-1)
- [Alibaba Cloud SDK — common Java dependencies and package boundaries](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/)
- [Oracle Java — HttpClient / HttpRequest timeout documentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Apache HttpComponents documentation — pool/acquire/timeout concepts](https://hc.apache.org/)
- [Alibaba Cloud RAM and least-privilege authorization](https://www.alibabacloud.com/help/en/ram/)
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/)

**When deploying to production**, always re-verify **product SDK/transport versions, exact `Config`/`RuntimeOptions` signatures, quotas per Action/Region/account, endpoint network compatibility, TLS trust, credential chains, retry semantics, and billing**, then measure real workloads in an authorized environment. **Never run stress tests, issue resource-mutating commands, or disable TLS verification in production** just to complete a lesson.
