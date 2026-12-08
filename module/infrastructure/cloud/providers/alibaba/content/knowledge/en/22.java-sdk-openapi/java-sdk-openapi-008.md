# Retry with Exponential Backoff and Jitter in Alibaba Cloud Java SDK/OpenAPI

## 1. Context: OpenAPI Throttling During Infrastructure Scaling

A learning platform running Spring Boot applications on Alibaba Cloud needs to periodically read ECS state, manage OSS, monitor CloudMonitor, and adjust certain resources via OpenAPI. During a scaling wave, 100 workers call the API within a short window. Some requests return `Throttling.User` or HTTP 429; others encounter timeouts, HTTP 503, or dropped connections. If every worker retries **immediately**, API traffic climbs further and creates a **retry storm**. If you replace that with a fixed 1-second sleep, all workers wake up at the exact same moment, causing another traffic spike.

**Exponential backoff** makes each failed attempt wait longer than the previous one; **jitter** randomizes wait durations so clients do not synchronize their retry cadence. Yet a more important question is: *is the API safe to retry at all?* If a `RunInstances` call times out after the cloud already created the VM, retrying with a new request that lacks an idempotency key can launch **two ECS instances and incur duplicate charges**.

In the **SDK and OpenAPI for Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson analyzes retries across each **official Java SDK line**, along with deadline design, idempotency, throttle-aware pacing, Spring Boot configuration, RAM/VPC security, observability, and FinOps. Examples focus on the **read-only ECS `DescribeInstances` API** to avoid accidentally creating or deleting resources; APIs with side effects are illustrated conceptually and mocked in labs.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **retryable transport errors**, **throttling**, **service unavailable**, **business/permission errors**, and **unknown outcomes**.
2. Explain exponential backoff, capping, **full jitter**, **equal jitter**, and **decorrelated jitter**, as well as how to apply them at high client concurrency.
3. Differentiate Alibaba Cloud **Java SDK V2.0 (synchronous)**, **Java asynchronous SDK**, and **Java SDK V1.0**: different configuration classes, defaults, and APIs.
4. Design retries only when operations are idempotent or protected by **ClientToken/operation reconciliation**, preventing duplicate side effects.
5. Interpret server-side throttling/quota hints and HTTP `Retry-After` if provided by an API, and distinguish them from client-side rate limiting.
6. Bound retries using **maxRetries, attempt timeout, total deadline, retry budget, concurrency cap**, and backpressure.
7. Implement a **testable** Java retry utility with injectable clock/sleeper/random, proper handling of `InterruptedException`, and overflow protection.
8. Integrate SDK V2.0 `RuntimeOptions`, Java async `RetryPolicy`, or SDK V1.0 throttling policies **without stacking retries**.
9. Build metrics/traces with `product, action, region, errorCode, requestId, attempt` and operate safely on ACK/ECS.
10. Practice fault injection for HTTP 429/503/timeouts, retry storms, idempotency, total deadlines, and cost analysis.

**Key takeaway:** Retry is a mechanism for **recovering from transient failures**, not a way to bypass quota limits and **never proof that the previous attempt did not execute**. Jitter desynchronizes retries; idempotency and reconciliation protect correctness.

## 2. Where Can an OpenAPI Call Fail?

```mermaid
sequenceDiagram
    participant A as Spring Boot / ACK worker
    participant C as Alibaba Cloud Java SDK
    participant P as OpenAPI gateway / product
    participant R as ECS/RDS/OSS resource
    A->>C: DescribeInstances(request)
    C->>P: Signed HTTPS request
    alt Throttled
        P-->>C: 429 / Throttling.User
        Note over C: Backoff + jitter if policy allows
        C->>P: Retry same logical operation
    else Temporary network loss
        C-xP: Connection/read timeout
        Note over C: Request may or may not have been applied
    else Successful
        P->>R: Query
        R-->>P: Result
        P-->>C: 200, RequestId
        C-->>A: Typed response
    end
```

A request can fail across multiple layers:

| Layer | Examples | What to verify |
| --- | --- | --- |
| DNS/TLS/connect | `UnknownHostException`, handshake/connection timeout | Endpoint/Region, VPC, proxy, TLS, credentials/CA |
| HTTP gateway | `429 Too Many Requests`, `503 ServiceUnavailable`, `504` | Quota per product/API/identity, `Retry-After` if present |
| SDK/OpenAPI error | `Throttling.Api`, `Throttling.User`, `InternalError`, `InvalidParameter` | Error `Code`, HTTP status, `RequestId` |
| Service state | `IncorrectInstanceStatus`, resource not found, async task pending | API-specific contract, current state, eventual consistency |
| Client budget | Read timeout, application deadline exceeded | Do not retry past deadline, avoid holding threads |
| Business effect | ECS instance created but response lost | ClientToken, query resource/operation status |

### 2.1. Retrying Does Not Mean Changing the Request

For read-only `DescribeInstances`, you can repeat an identical query after a transient error. For `RunInstances`, each attempt must carry the **same business request parameters and the same `ClientToken`** so the server recognizes **a single logical operation**. Do not generate a new `ClientToken` on each retry, because that makes each attempt look like **a brand-new action**.

### 2.2. Four Outcomes to Distinguish

```text
SUCCESS        : server returned a success response and it was parsed
RETRYABLE      : transient failure and the operation was evaluated as safe to retry
NON_RETRYABLE  : input/permission/quota policy/business conflict requiring root-cause fix
UNKNOWN        : timeout/lost response; cannot confirm whether side effects occurred
```

For read operations, `UNKNOWN` can usually be retried safely. For resource create/delete/modify operations, you must know **whether the API supports an idempotency token** and be able to **query current state** to decide between retrying and compensating. Classification must evaluate **product/action/version**, not a blanket HTTP rule for every API.

## 3. Three Java SDK Families to Distinguish Before Configuring Retries

| SDK family | Typical retry configuration | Documented default | Documented algorithm |
| --- | --- | --- | --- |
| **Alibaba Cloud Java SDK V2.0 synchronous** (Darabonba/Tea) | `com.aliyun.teautil.models.RuntimeOptions`: `autoretry`, `maxAttempts` | **Retry disabled**; when enabled without a number, docs cite up to 3 retries | Does not guarantee **full jitter** by default like the async SDK |
| **Java asynchronous SDK** (Darabonba Core AsyncClient) | `ClientOverrideConfiguration.setRetryPolicy(RetryPolicy)`, `numRetries`, `BackoffStrategy` | Default policy 3 retries, **full jitter** | Full jitter, base 100 ms, cap 20,000 ms per 06/2026 docs |
| **Java SDK V1.0 classic** (`aliyun-java-sdk-core`) | `RetryPolicy.builder()` on client/request, `maxNumberOfRetries`, throttling control | Newer docs state retry **disabled by default** | **EqualJitter** exponential; advanced throttling is a separate feature |

**Important:** Do not conflate `maxAttempts` (V2), `numRetries` (async), and `maxNumberOfRetries` (classic). Parameter names and counting semantics can differ; in labs, **count observed HTTP attempts** to verify. With `numRetries(3)`/`maxNumberOfRetries(3)`, this normally means **at most three retries after the initial call**, but do not assume identical contract across every SDK just because V2 has a `maxAttempts` field.

Official references to verify against:

- V2.0 Java SDK retry (10/2025): <https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries>
- Java async SDK retry policy (06/2026): <https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy>
- Java SDK V1.0 retry (classic docs): <https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1>
- Classic advanced throttling backoff (09/2026): <https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy>

### 3.1. Choose a Single Retry Owner

If the SDK already retries 3 times, and the Spring Boot application wraps the SDK with Resilience4j `maxAttempts=4`, a single logical operation can trigger up to **4 × (1 + 3) = 16 HTTP attempts** in the worst case. If an outer CloudFlow or queue worker retries on top of that, amplification grows even larger.

**Policy:** Each API call boundary should have **one clearly designated retry owner**. Either let the SDK manage the failures it understands, or disable SDK retries so an application-level policy can enforce full jitter, total deadline, and business classification. When multiple layers genuinely need retries, establish a coordinated budget and document why.

## 4. Exponential Backoff: Formula and Meaning

Let:

- `baseDelay` be the base duration, e.g., 100 ms.
- `retryIndex` start at **0** for the first retry and increment by 1 for subsequent retries.
- `cap` be the maximum wait per retry, e.g., 20,000 ms.

Uncapped vs. capped exponential delay **without jitter**:

\[
d_k = \min(\mathrm{cap}, \mathrm{baseDelay} \times 2^k)
\]

Example with 100 ms base and 1,600 ms cap:

| Retry index `k` | Delay without jitter |
| ---: | ---: |
| 0 | 100 ms |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 1,600 ms (capped) |

Without a cap, retry 20 could wait thousands of seconds; without a total deadline, an API call could outlive the incoming HTTP request lifecycle, queue worker ACK visibility timeout, or workflow deadline.

### 4.1. Why Exponential Backoff Alone Still Causes Synchronization

Suppose 1,000 Pods all receive 429 at `12:00:00`. Without jitter, they retry at `12:00:00.1`, `12:00:00.3`, `12:00:00.7`... Even as the server starts recovering, all Pods still hit the exact same timestamps and can trigger another 429 wave. **Jitter breaks synchronization** by spreading retry attempts across a window.

### 4.2. Cap Does Not Equal Deadline

`cap=20s` means no single sleep exceeds roughly 20 seconds; it **does not** mean the entire API call finishes within 20 seconds. Total elapsed time includes:

```text
attempt_1_network_duration
 + retry_sleep_1
 + attempt_2_network_duration
 + retry_sleep_2
 + ...
 + final_attempt_network_duration
```

Therefore, you still need an **overall operation deadline**, per-attempt timeouts, and max attempts.

## 5. Jitter: Full, Equal, and Decorrelated

Let `d_k = min(cap, base × 2^k)`, and let `U(a,b)` denote a uniform random number in `[a,b)`.

| Variant | Formula | Characteristics |
| --- | --- | --- |
| No jitter | `sleep=d_k` | Simple, but clients easily stay in lockstep |
| **Full jitter** | `sleep=U(0,d_k)` | Broad dispersion, expected wait around `d_k/2` |
| **Equal jitter** | `sleep=d_k/2+U(0,d_k/2)` | Guarantees minimum wait `d_k/2`, expected around `0.75 d_k` |
| **Decorrelated jitter** | `sleep=min(cap,U(base,previousSleep×3))` | Depends on previous delay; highly randomized, does not rise monotonically |

**Full jitter** is typically well suited when many clients retry concurrently while a server recovers, because it reduces simultaneous spikes. **Equal jitter** prevents retrying too immediately by preserving a minimum wait floor. **Decorrelated jitter** fits certain adaptive schedulers, though it requires maintaining state, bounds, and thorough tests. Never pick an algorithm by name alone; choose based on **quota, tail latency, failure recovery behavior, and call budget**.

### 5.1. Full Jitter Calculation Example

With `base=200ms` and `cap=3,200ms`, the upper bounds for successive retries are **200, 400, 800, 1,600, and 3,200 ms**. If the random sampler yields ratios `0.70, 0.20, 0.65, 0.40, 0.85`, the corresponding sleeps are:

```text
retry 1: [0..200ms)    × 0.70 = 140ms
retry 2: [0..400ms)    × 0.20 = 80ms
retry 3: [0..800ms)    × 0.65 = 520ms
retry 4: [0..1600ms)   × 0.40 = 640ms
retry 5: [0..3200ms)   × 0.85 = 2720ms
```

**Sleep times do not necessarily increase monotonically** under jitter; what increases is the **upper bound** of the random sampling interval. If a real system requires minimum spacing, full jitter can produce delays close to 0; consider server hints, a minimum floor, or equal jitter.

### 5.2. Dispersion Diagram and Herd Effect

```mermaid
flowchart LR
    F["1000 requests fail at t0"] --> N["No jitter: same retry timestamps"]
    F --> J["Full jitter: distributed retry timestamps"]
    N --> B["Repeated burst -> 429 again"]
    J --> S["Smoother load, better chance of recovery"]
```

Jitter only **reduces the probability of concurrent collisions**—it does not increase your quota. If the server permits 10 requests/s and 10,000 workers must call the API, you need **queues, a client-side token bucket, concurrency limiters**, and schedule adjustments rather than just randomizing sleep intervals.

## 6. When to Retry? Alibaba Cloud OpenAPI Error Matrix

**Do not apply a naive "retry every 5xx and 429" rule while ignoring API semantics.** Retry decisions must combine **error class + operation semantics + idempotency + budget + server guidance**.

| Scenario | Default response | Reason |
| --- | --- | --- |
| `Throttling`, `Throttling.User`, `Throttling.Api` / HTTP 429 | Slow down, jittered backoff, honor server quota hints | Server is protecting QPS; immediate retries worsen overload |
| HTTP 408 / request timeout | Retry read-only; mutations need token/reconciliation | Unknown whether the server received the request |
| HTTP 500 `InternalError` | Bounded retry per product API | May be transient; mutation side effect may already have committed |
| HTTP 502/503/504 | Conditional retry within deadline | Proxy/service temporarily unavailable, but outcome can be ambiguous |
| DNS glitch / connection reset | Bounded retry if network transient | Connect failures often happen before server receipt; read failures can happen after commit |
| `InvalidParameter`, `MissingParameter` / 400 | **Do not retry** | Request will not become valid after sleeping |
| `SignatureDoesNotMatch`, `InvalidAccessKeyId` / 401 | **Do not retry same request indefinitely** | Inspect credentials, signing, and clock skew |
| `Forbidden.RAM`, permission denied / 403 | **Do not retry** | Requires RAM/role/ACL fix |
| `InvalidRegionId` or endpoint mismatch | **Do not retry** | Fix Region/endpoint configuration |
| Resource not found / 404 | Usually do not retry; check specific eventual consistency | Likely wrong ID; sleeping rarely makes it appear |
| `InsufficientBalance`, `QuotaExceeded` | Usually do not retry immediately | Billing/quota/business policy requiring owner intervention |
| `IncorrectInstanceStatus`, conflict / operation in progress | Wait/query state or use documented waiters | Do not launch a new operation while an existing one is in flight |
| `IdempotentParameterMismatch` | **Stop and fix logic**; do not auto-generate a new token | Same ClientToken with different payload is a programming/contract bug |

**HTTP status note:** Many Alibaba Cloud OpenAPIs return **service-specific error codes** in the error body (such as `Throttling.User`), and not every product maps them to the same HTTP status. On SDK V2.0, inspect `TeaException.getCode()` for classification instead of looking solely at 429. Especially for 400/403 responses carrying quota/throttling errors, the **product API reference** is the authoritative source.

### 6.1. Principle of Never Retrying Business Errors

A `DescribeInstances` call returning `InvalidRegionId` will remain invalid even after 100 retries. A `CreateDisk` call rejected with `Forbidden.RAM` needs permission or role updates, not a flood of retries spamming audit logs. A `RunInstances` failure due to exhausted zone capacity may require **evaluating alternative zones/instance types**, which is an **approved resource fallback strategy**, not replaying the exact same request.

### 6.2. Beware Overly Broad Exception Classifiers

The Java async SDK default retry condition documented in 06/2026 covers **HTTP 408, 429, 500, 502, 503, 504** or `AliyunException`/`IOException`. That is an **SDK-level policy**, not proof that every mutating API is idempotent. If stricter rules are required, implement a **custom `RetryCondition`** by operation/case, or disable retries for unsafe mutations. For generic `AliyunException`, verify which subclasses/status codes the library raises so business exceptions are never retried merely because they inherit from the base type.

## 7. Quotas and `Retry-After`: How Long Does the Server Ask You to Wait?

Alibaba Cloud OpenAPI enforces quotas by **product/API operation/identity/region** and time window, expressed for example as **5 requests / 1 second** or **200 requests / 60 seconds**. OpenAPI Explorer lists quota info, and Quota Center displays **API Rate Limits**. A specific CloudMonitor API has its own limit; never apply ECS limits to CloudMonitor calls.

Per [Throttling and quota management](https://www.alibabacloud.com/help/en/openapi/throttling-and-quota-management) updated 06/2026, verify **per-operation quotas** and distinguish QPS limits from request payload size, concurrent async operations, or resource quotas.

### 7.1. `Retry-After` Is an HTTP Hint, Not Guaranteed on Every Alibaba Cloud API

When a server returns a valid `Retry-After` header, it may appear as delta-seconds:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

or as an HTTP-date:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Sun, 29 Nov 2026 09:30:00 GMT
```

**Do not assume** every OpenAPI returns this header or that the Java V2 SDK applies it automatically. Handle it only if the response actually includes it and the SDK/client exposes the header; otherwise fall back to exponential backoff + jitter. For dates, use UTC clock/standard parsing and clamp negative values to zero; avoid waiting indefinitely due to malformed dates or clock skew.

### 7.2. Combining Server Hints with Jitter Without Retrying Too Early

An illustrative application policy:

```text
jitterMs = fullJitter(retryIndex)
minServerDelayMs = parseRetryAfterSafely(response) or 0
delayMs = max(jitterMs, minServerDelayMs)

if delayMs > maxAllowedWait or remainingDeadline:
    stop and surface throttling/timeout
else:
    wait delayMs, then retry same logical operation
```

`max(jitter, Retry-After)` prevents retrying before the server's requested time, though multiple clients receiving the same `Retry-After` may still wake up together at that minimum boundary. To reduce herd collisions **without violating the minimum wait**, add a **small nonnegative dispersion** above the minimum while staying within deadline/budget, such as `serverMin + U(0,100ms)`. **Never** shrink `Retry-After` randomly when the header specifies a minimum wait.

### 7.3. V1 Classic Throttling-Based Backoff Is a Separate Feature

Java SDK **V1.0 classic** core **4.6.0+** includes the option `enableAliyunThrottlingControl(true)`, which uses server-side throttling metadata to adjust backoff timing. Alibaba Cloud documentation updated **09/09/2026** notes:

- When **not throttled**, it uses EqualJitter exponential backoff like a standard policy.
- When throttled, the retry wait is **max(remaining throttling cycle, EqualJitter delay)**.
- If the required wait exceeds **max retry delay**, it can skip retrying/throw an exception and record throttling state to temporarily restrict requests.
- **Not all APIs support** this mechanism; check the **Quotas Info** section of the action.

Therefore, never write a blanket rule across all SDKs claiming they "automatically understand server quotas and circuit-break clients." This is a **classic advanced mode** requiring explicit opt-in and API/product support, with its own failure modes.

### 7.4. Retry Is Not Rate Limiting

If an API allows only **50 queries/s** and the application emits a steady **300 queries/s**, exponential jitter shifts request timestamps slightly but **cannot solve sustained load exceeding quota**. You need to:

1. Reduce producer/worker concurrency or batch requests (if supported by the API).
2. Cache read-only results with an appropriate TTL and invalidation strategy.
3. Use a **distributed token bucket / central scheduler** when multiple ACK Pods share a RAM identity quota.
4. Check Quota Center and request a quota increase if appropriate.
5. Buffer non-urgent work in a queue with retention/expiry.

## 8. Java SDK V2.0 Synchronous: `RuntimeOptions` and `maxAttempts`

Per [Java SDK V2.0 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) (10/2025), retry is **disabled by default**. To enable it for a call:

```java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.autoretry = true;
runtime.maxAttempts = 3; // Per V2 guide: up to 3 auto-retries

runtime.connectTimeout = 1500; // milliseconds, lab example
runtime.readTimeout = 3000;    // milliseconds, lab example
```

**Configuration precedence:** per-request `RuntimeOptions` > client-level `Config` > defaults (for timeouts). The **Java SDK V2.0 configuration** docs list default `readTimeout` as 10,000 ms and default `connectTimeout` as 5,000 ms. However, **3 × readTimeout** is not the total wall-clock cap, because network setup, backoff, retries, queuing, and credential refreshes also add latency. Enforce an **end-to-end budget** at the service layer.

### 8.1. ECS `DescribeInstances` Sample — Read-Only, Default Credential Chain

```java
import com.aliyun.credentials.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsReadOnlyRetryExample {
    public static void main(String[] args) throws Exception {
        // Configure a region that the lab account has read permission for.
        String region = System.getenv("LAB_REGION");
        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException("Set LAB_REGION");
        }

        // Reuse credential provider & SDK client across calls; no raw AK in code.
        Client credentials = new Client(); // default credential chain
        Config config = new Config();
        config.setCredential(credentials);
        config.setRegionId(region);
        com.aliyun.ecs20140526.Client ecs =
            new com.aliyun.ecs20140526.Client(config);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.autoretry = true;
        runtime.maxAttempts = 3;
        runtime.connectTimeout = 1500;
        runtime.readTimeout = 3000;

        DescribeInstancesRequest request = new DescribeInstancesRequest()
                .setRegionId(region)
                .setPageSize(10);

        try {
            DescribeInstancesResponse response =
                ecs.describeInstancesWithOptions(request, runtime);
            System.out.println("DescribeInstances succeeded");
            // Log only redacted count/RequestId; do not dump full instance data.
        } catch (TeaUnretryableException networkExhausted) {
            System.err.println("SDK transport retries exhausted");
            // Keep lastRequest details in restricted incident logging only.
            throw networkExhausted;
        } catch (TeaException apiError) {
            System.err.println("API error code=" + apiError.getCode());
            // Preserve RequestId for OpenAPI Diagnostics.
            throw apiError;
        }
    }
}
```

**Scope:** This example can invoke the **real read-only API** given valid credentials and a Region; the lesson **has not executed it**. The reference Maven dependency from ECS Java SDK V2.0 docs (04/2026) is `com.aliyun:ecs20140526:5.3.0`; pick a version approved by your BOM/security policy in the lab. Credentials tooling may require `com.aliyun:credentials-java` if not already in the dependency graph—use a current compatible version. Run with a **RAM role/STS or read-only RAM user**, never a root AK. In production, register the client as a Spring singleton bean and measure attempts/timeouts.

### 8.2. Do Not Assume V2 `RuntimeOptions` Uses Full Jitter

V2 documentation describes `autoretry/maxAttempts`, but **does not state** that it uses the same `FullJitterBackoffStrategy` as the Java async SDK. If you require an exact full jitter algorithm and custom endpoint policies, choose an SDK that exposes policy configuration **or** wrap your own logic at the application layer **after disabling SDK auto-retry**, and test against the actual version. Never wrap full jitter outside an SDK that also has auto-retry enabled without accounting for the combined budget.

## 9. Java Asynchronous SDK: `RetryPolicy` and FullJitter

The Java asynchronous SDK provides an `AsyncClient` builder and `ClientOverrideConfiguration`. Documentation [Configure Retry Policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) updated **04/06/2026** defines the default policy:

| Property | Value/behavior per async docs |
| --- | --- |
| `numRetries` | Default maximum **3 retries** |
| `BackoffStrategy.defaultStrategy()` | **Exponential backoff + full jitter** |
| Base delay | **100 ms** |
| Max backoff time | **20,000 ms** |
| Retry statuses | **408, 429, 500, 502, 503, 504** |
| Retry exceptions | `AliyunException`, `IOException` |

### 9.1. Client-Level Retry Policy

```java
// Fragment from Java asynchronous SDK API; assumes AsyncClient and provider
// are imported/initialized properly per the generated product SDK.
AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        darabonba.core.client.ClientOverrideConfiguration.create()
            .setRetryPolicy(
                darabonba.core.policy.retry.RetryPolicy.builder()
                    .backoffStrategy(
                        darabonba.core.policy.retry.backoff.BackoffStrategy.defaultStrategy()
                    )
                    .retryCondition(
                        darabonba.core.policy.retry.conditions.RetryCondition.defaultRetryCondition()
                    )
                    .numRetries(3)
                    .build()
            )
    )
    .build();
```

**This fragment reflects the async API pattern**; `AsyncClient` and `provider` come from the generated service SDK and compatible credential provider, and must be verified per product/version. Do not import `com.aliyun.teautil.models.RuntimeOptions` expecting it to replace `AsyncClient`'s `ClientOverrideConfiguration`.

### 9.2. Customizing `FullJitterBackoffStrategy`

```java
darabonba.core.policy.retry.backoff.BackoffStrategy strategy =
    darabonba.core.policy.retry.backoff.FullJitterBackoffStrategy.builder()
        .baseDelay(java.time.Duration.ofMillis(200))
        .maxBackoffTime(java.time.Duration.ofMillis(10000))
        .build();
```

This snippet assumes `FullJitterBackoffStrategy` is a subtype of `BackoffStrategy` matching your dependency version. Set `200ms/10s` according to SLOs; do not blindly apply `100ms/20s` to every operation. For APIs with minute-based quotas, a 100 ms base may be too short; if the server returns `Retry-After` or 30 seconds remain in the quota cycle, use a longer delay or **do not retry within the synchronous request**.

### 9.3. Custom Retry Conditions Can Replace Defaults

The Java async SDK supports `StatusCodeCondition`, `ExceptionsCondition`, and combining them with `OrRetryCondition`/`AndRetryCondition`. Documentation emphasizes that specifying a custom condition **replaces** the default set rather than appending to it. If you pass only `StatusCodeCondition(503)`, then 429 or `IOException` may no longer be retried by default. Write unit tests with mock statuses, and **exclude unsafe business mutations** even when the HTTP status is technically retryable.

### 9.4. Async Does Not Automatically Bound Concurrency

An `AsyncClient` returning `CompletableFuture`/async responses does not make 5,000 concurrent calls safe against a 50 QPS quota. You still need **in-flight semaphores, queues, rate limiters, and cancellation**. Avoid blocking event-loop threads with `Thread.sleep` if implementing custom retry scheduling; use nonblocking scheduling supported by your framework.

## 10. Java SDK V1.0 Classic: EqualJitter and Throttling Policy

The legacy `com.aliyuncs.*` SDK line has its own `RetryPolicy`; starting in `aliyun-java-sdk-core` **4.6.0+**, it supports retry policies and advanced throttling control. Per classic documentation, retry is **disabled by default**, and **per-request rules take precedence** over client-level rules.

### 10.1. Configuring Retry Policy (Legacy)

```java
// Legacy SDK V1 fragment; assumes request is com.aliyuncs.AcsRequest
// and RetryPolicy is imported from aliyun-java-sdk-core 4.6.0+.
RetryPolicy policy = RetryPolicy.builder()
    .maxNumberOfRetries(3)
    .maxDelayTimeMillis(20 * 1000)
    .enableAliyunThrottlingControl(true)
    .build();

request.setSysRetryPolicy(policy);
```

`enableAliyunThrottlingControl(true)` takes effect only with **API-specific support** noted in Quotas Info. If an API lacks support, advanced hints may not apply. Documentation also warns that enabling this mode on an unsupported API can alter behavior later when **the API adds support in the future**; track changelogs and maintain regression tests.

### 10.2. Classic EqualJitter vs. Async FullJitter Are Different

Classic `RetryPolicy` docs describe **EqualJitter** exponential backoff, whereas async Java SDK docs describe **FullJitter**; do not swap the names while assuming identical delay distributions. Given the same upper bound `d=2,000ms`:

```text
Classic EqualJitter: sleep ∈ [1000ms, 2000ms)
Async FullJitter:    sleep ∈ [0ms, 2000ms)
```

These intervals illustrate the **algorithms**; actual timing also depends on caps, quota hints, clock granularity, and SDK implementation. A system migrating from V1 to async may observe **earlier retry attempts** because of full jitter; run load tests rather than merely copying `maxRetries=3`.

### 10.3. Do Not Mix V1 and V2 Client Classes

| V1 classic | V2.0 sync | Async Java |
| --- | --- | --- |
| `com.aliyuncs.DefaultAcsClient` | `com.aliyun.ecs20140526.Client` | Generated `AsyncClient` |
| Classic `RetryPolicy` | `RuntimeOptions` | Darabonba Core `RetryPolicy` |
| `maxNumberOfRetries` | `maxAttempts` | `numRetries` |
| EqualJitter + throttling controls | SDK-specific retry runtime | `FullJitterBackoffStrategy` |

When a project pulls in multiple SDK dependencies, **fully-qualified class names** and a dependency lock/BOM prevent importing the wrong `RetryPolicy`. Do not copy V1 code into V2 and merely swap the client name; lifecycle, error types, credentials, and retry semantics differ.

## 11. Implementing Capped Exponential Backoff + Full Jitter in Java

In many projects, **built-in SDK retry** is the best choice. Still, you need to understand the algorithm to test it or build an adapter with a **custom policy** (for example, retrying a read-only API under a global budget and metrics). If you wrap retries yourself, **disable the SDK's auto-retry** to prevent stacking.

### 11.1. The Algorithm Must Resist Overflow

Never compute `baseDelay * (1L << retryIndex)` for arbitrary `retryIndex`: Java bit shifts mask the shift distance modulo bit width, and multiplication can overflow `long`. Use **saturating multiplication** against the cap:

```java
package example.retry;

public final class BackoffMath {
    private BackoffMath() {}

    // retryIndex = 0 for the first retry.
    public static long cappedExponentialMs(
            long baseDelayMs, long maxDelayMs, int retryIndex) {
        if (baseDelayMs <= 0 || maxDelayMs <= 0 || retryIndex < 0) {
            throw new IllegalArgumentException("Invalid backoff policy");
        }
        long delay = Math.min(baseDelayMs, maxDelayMs);
        for (int i = 0; i < retryIndex && delay < maxDelayMs; i++) {
            delay = delay > maxDelayMs / 2 ? maxDelayMs : delay * 2;
        }
        return Math.min(delay, maxDelayMs);
    }
}
```

This snippet **performs pure math** and makes no cloud calls. With `baseDelayMs=100`, `maxDelayMs=10_000`, `retryIndex=0,1,2,3` produces upper bounds `100,200,400,800`. Once delay exceeds `maxDelayMs/2`, doubling saturates to the cap without overflowing.

### 11.2. Sampling Random Jitter

```java
package example.retry;

import java.util.random.RandomGenerator;

public final class Jitter {
    private Jitter() {}

    // Practical maxDelayMs should be moderate (e.g., 10_000/20_000).
    public static long fullJitterMs(long upperBoundMs, RandomGenerator random) {
        if (upperBoundMs < 0 || upperBoundMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid upper bound");
        }
        return random.nextLong(upperBoundMs + 1); // [0, upperBoundMs]
    }

    public static long equalJitterMs(long upperBoundMs, RandomGenerator random) {
        if (upperBoundMs < 0 || upperBoundMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid upper bound");
        }
        long floor = upperBoundMs / 2;
        return floor + random.nextLong(upperBoundMs - floor + 1);
    }
}
```

**`RandomGenerator` here is for load dispersion, not secrets/cryptography.** In production, seed independently per process; in unit tests, inject a deterministic generator or fake sampler so assertions are never flaky. The code above uses integer intervals **inclusive of `upperBoundMs`**, whereas the theoretical formula earlier used `[0, d)`; a 1-millisecond difference has no operational significance, though tests must align with the chosen implementation.

### 11.3. Retry Runner with Max Attempts and Total Wait Budget

This is a pure Java 17 pattern separating `Operation`, `RetryClassifier`, and `Sleeper` for testability. It **does not preemptively cancel a blocking SDK call** if the deadline expires mid-call; the caller must configure connect/read timeouts on `RuntimeOptions` accordingly.

```java
package example.retry;

import java.util.concurrent.TimeUnit;
import java.util.random.RandomGenerator;

public final class RetryRunner {
    @FunctionalInterface
    public interface Operation<T> {
        T execute() throws Exception;
    }

    @FunctionalInterface
    public interface RetryClassifier {
        boolean isRetryable(Exception failure);
    }

    @FunctionalInterface
    public interface Sleeper {
        void pause(long millis) throws InterruptedException;
    }

    public record Policy(
            int maxAttempts, // TOTAL attempts: includes the first call
            long baseDelayMs,
            long maxDelayMs,
            long totalBudgetMs) {
        public Policy {
            if (maxAttempts < 1 || baseDelayMs <= 0
                    || maxDelayMs < baseDelayMs
                    || totalBudgetMs <= 0) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    private final RandomGenerator random;
    private final Sleeper sleeper;

    public RetryRunner(RandomGenerator random, Sleeper sleeper) {
        this.random = java.util.Objects.requireNonNull(random);
        this.sleeper = java.util.Objects.requireNonNull(sleeper);
    }

    public <T> T call(Policy p, Operation<T> operation,
                      RetryClassifier classifier) throws Exception {
        long startedNanos = System.nanoTime();
        for (int attempt = 1; attempt <= p.maxAttempts(); attempt++) {
            if (elapsedMillis(startedNanos) >= p.totalBudgetMs()) {
                throw new java.util.concurrent.TimeoutException(
                        "Retry budget exhausted before next attempt");
            }
            try {
                return operation.execute();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception failure) {
                if (!classifier.isRetryable(failure)
                        || attempt == p.maxAttempts()) {
                    throw failure;
                }
                long remainMs =
                    p.totalBudgetMs() - elapsedMillis(startedNanos);
                long ceilingMs = BackoffMath.cappedExponentialMs(
                    p.baseDelayMs(), p.maxDelayMs(), attempt - 1);
                long jitterMs = Jitter.fullJitterMs(ceilingMs, random);

                if (remainMs <= 0 || jitterMs >= remainMs) {
                    throw failure; // No budget to safely wait and retry.
                }
                try {
                    sleeper.pause(jitterMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted; // Never swallow cancellation.
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static long elapsedMillis(long sinceNanos) {
        return TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - sinceNanos);
    }
}
```

Example usage when **SDK auto-retry is disabled** and the operation is strictly read-only:

```java
RetryRunner runner = new RetryRunner(
    java.util.random.RandomGenerator.getDefault(),
    millis -> Thread.sleep(millis));

RetryRunner.Policy policy = new RetryRunner.Policy(
    4,     // total attempts: initial + at most 3 retries
    200,   // base backoff milliseconds
    3000,  // cap each delay
    8000   // total budget, including calls and waits
);

RuntimeOptions runtime = new RuntimeOptions();
runtime.autoretry = false;       // Do not let the SDK add extra retries.
runtime.connectTimeout = 1000;
runtime.readTimeout = 1500;

DescribeInstancesResponse response = runner.call(
    policy,
    () -> ecs.describeInstancesWithOptions(request, runtime),
    failure -> isRetryableReadOnlyOpenApiFailure(failure)
);
```

`isRetryableReadOnlyOpenApiFailure` is an **application-implemented classifier**, not a built-in Java SDK utility. The classifier must interpret `TeaException.getCode()` and network exceptions (detailed in section 12). The example assumes `ecs`/`request` were created earlier as in section 8; it is not a standalone compilable Java file if copied in isolation.

### 11.4. Known Limitations of the Illustrative Runner

1. **TotalBudget** checks remaining budget before attempts and sleeps, but **does not preempt** an in-flight blocking SDK call. For a **hard deadline**, enforce timeouts/cancellation at the HTTP transport or async API level; do not spawn a worker thread and assume `Future.cancel(true)` rolls back a cloud mutation.
2. `jitterMs=0` is valid under full jitter and can trigger an immediate retry. If the API returns a server minimum wait, combine it with a **floor/hint** as in section 7.
3. This snippet lacks a **central retry budget**, metrics, or token bucket. Production systems should wrap those around it with meaningful limits.
4. Real tests must validate retry classification and `RuntimeOptions` wiring in the generated SDK, not just backoff math.
5. If `classifier` throws, the runner propagates that exception; keep the classifier **pure/total** and free of additional cloud API calls.

## 12. Exception Classifier for Java SDK V2: Never Guess Outcomes from Message Strings

Per [Java SDK V2.0 Exception Handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) updated 06/2026:

- `TeaUnretryableException` typically signals network failures after retries can no longer continue; exposes `getLastRequest()` for diagnosis.
- `TeaException` represents an OpenAPI error, exposing `getCode()`, `getMessage()`, and `getData()`; `RequestId` may appear in the message/body.
- Never log all of `getLastRequest()` or `getData()` when they contain request parameters, credentials, or sensitive payloads.

### 12.1. Classifier Pseudocode Guarded by API Operation

```java
// Illustrative policy only, NOT a standard Alibaba Cloud classifier.
boolean isRetryableReadOnlyOpenApiFailure(Exception failure) {
    if (failure instanceof com.aliyun.tea.TeaException tea) {
        String code = tea.getCode();
        if (code == null) return false;
        return java.util.Set.of(
            "Throttling", "Throttling.User", "Throttling.Api",
            "InternalError", "ServiceUnavailable"
        ).contains(code);
    }
    if (failure instanceof com.aliyun.tea.TeaUnretryableException) {
        // Inspect root cause and operation deadline; by default DO NOT
        // stack additional retries after the SDK already exhausted attempts.
        return false;
    }
    return failure instanceof java.io.IOException;
}
```

Depending on the generated client, a `TeaException` may carry an HTTP status in `data` while using a different error code. The set above is only a **sample for an approved read-only API**, not exhaustive; build a structured decision like `RetryDecision(product, action, code, status, transportCause, isIdempotent, remainingBudget)`. In async wrappers, exceptions may be wrapped in `CompletionException`/`ExecutionException`; unwrap with a depth limit while preserving root cause and trace IDs.

### 12.2. Priority Stop Rules

1. **Authorization/signature/input error:** STOP even if masked as HTTP 5xx by a proxy or caught by a generic SDK retry policy.
2. **Deadline expired:** STOP; do not sleep just to finish a retry loop.
3. **Non-idempotent mutation:** STOP or reconcile—**never** automatically retry.
4. **Server wait exceeds budget:** STOP and reschedule asynchronously.
5. **Throttling/transient service error on an idempotent action:** RETRY within budget and delay bounds.

### 12.3. Timeouts Leave Mutations in an Ambiguous State

A `ReadTimeoutException` means the client **did not receive a response within the wait window**—it does not prove the server never processed the call. For `CreateDisk`, `RunInstances`, `ModifyInstance`, or `CreateSnapshot`, replaying a request without a token or with altered parameters can trigger duplicate actions and charges. **Reconcile resource state** before retrying, and preserve the exact `ClientToken` if the operation supports it.

## 13. Idempotency with ECS `ClientToken`: Protecting Resource Mutations

Per ECS documentation **How to ensure idempotence** updated **10/04/2026**, many operations (such as `RunInstances`, `CreateInstance`, `CreateDisk`, and `CreateSnapshot`) support `ClientToken` to prevent duplicate creation when clients retry after timeouts or internal errors.

### 13.1. `ClientToken` Rules

- `ClientToken` is a **case-sensitive string**, up to **64 ASCII characters** per ECS documentation.
- Same token + same logical request parameters → the service avoids executing twice and returns a matching response per contract.
- Same token with different parameters → may return `IdempotentParameterMismatch`; this is a **bug to fix**, not a reason to swap tokens automatically.
- Generate the token **once per business operation**, persist it alongside the request fingerprint, and reuse it across all retries/restarts until the outcome is known.
- Server deduplication/token retention lifetimes must be checked against the **specific API contract**; never assume tokens live forever.
- `ClientToken` does not replace `RequestId`: the token is a **caller-supplied business dedup key**, while `RequestId` identifies **a single API call** for diagnostics.

### 13.2. Do Not Confuse `SignatureNonce` with `ClientToken`

ECS documentation emphasizes that when retrying a signed request, `SignatureNonce`, `Timestamp`, and `Signature` must change on each attempt to satisfy replay-protection checks. Meanwhile, `ClientToken` **stays identical** so the cloud recognizes the same logical action. Normally you let the SDK re-sign each attempt rather than reusing a raw signed HTTP request or `Authorization` header during retries.

```text
Logical operation: create-disk-job-1001
  ClientToken:       123e4567-e89b-12d3-a456-426655440000   [same]
  Parameters hash:   sha256(disk spec + region + zone + ...)  [same]
  API attempt #1:    RequestId A, SignatureNonce A
  API attempt #2:    RequestId B, SignatureNonce B
  Final resource:    same DiskId if supported + accepted
```

### 13.3. Ledger Schema to Prevent Duplicate Resource Creation

```sql
-- MySQL example: create on a lab RDS instance, do not run blindly on production.
CREATE TABLE cloud_operations (
  operation_id VARCHAR(80) PRIMARY KEY,
  service_name VARCHAR(40) NOT NULL,
  action_name VARCHAR(80) NOT NULL,
  region_id VARCHAR(40) NOT NULL,
  client_token VARCHAR(64) NOT NULL,
  request_sha256 CHAR(64) NOT NULL,
  status VARCHAR(24) NOT NULL,
  resource_id VARCHAR(80) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_service_action_token
    (service_name, action_name, client_token)
) ENGINE=InnoDB;
```

Within a workflow/task, insert `PENDING` + stable token + hash **before calling OpenAPI**; if the API times out, transition to `UNKNOWN`, query resources/operations using available metadata, and retry with **the same token/same parameters** if supported by the API and within budget. Mark `SUCCEEDED` only when a response confirms success or the authoritative resource is verified—not merely because an intermediate wrapper returned without throwing.

### 13.4. Not Every API Supports `ClientToken`

A `DeleteX` API may be idempotent in the sense that "the resource is already gone," or it may return a not-found error after an earlier deletion. A `SendSms` or custom `CreateOrder` API may **not** provide an equivalent cloud dedup token. Always inspect the **API parameter list** before enabling automatic retries; without server-side idempotency, rely on an application ledger/outbox, query reconciliation, or manual review for high-impact side effects.

### 13.5. Case Study: Creating an ECS Instance After a Timeout

1. The controller receives a request to create an ECS instance, generates `operationId` and a stable `ClientToken`, and saves the spec hash in the DB.
2. The dispatcher calls `RunInstances` with that token. The server may create the instance while the response is lost in transit.
3. The dispatcher times out and records `UNKNOWN`; it **never issues a new token**.
4. Query authoritative state via authorized resource/operation APIs and reconcile, or replay with the exact same token/spec while the token contract remains valid.
5. Transition to `SUCCEEDED` only once `InstanceId` is confirmed; if ambiguity persists, escalate to manual review.
6. Audit attempts, request IDs, and any instance cost; never blindly terminate an ECS instance before confirming ownership.

## 14. Total Deadline, Per-Attempt Timeouts, and Cancellation

A safe retry policy requires more than `maxRetries=3`. If an incoming HTTP request to Spring Boot only has 2 seconds before the API Gateway times out, an SDK read timeout of 10 seconds plus three retries can keep working **long after the caller has disconnected**. This ties up application threads, consumes CPU/IO, and risks unmonitored side effects.

### 14.1. Different Timeouts and Budgets

| Timeout / duration | What it covers | Example |
| --- | --- | --- |
| **Connect timeout** | Establishing TCP/TLS connection per client semantics | 1,000 ms |
| **Read/response timeout** | Waiting for data/response on a single attempt | 2,000 ms |
| **Backoff wait** | Sleeping between attempts | 0–800 ms, capped |
| **Total operation deadline** | Start to finish of the entire logical call | 5,000 ms |
| **Caller HTTP deadline** | Timeout imposed by Gateway/browser | 7,000 ms |
| **Async job TTL** | Whether the job still holds business value | 10 minutes |
| **Idempotency retention** | How long tokens/ledgers stay valid to suppress duplicates | Per API/business policy |

Numbers are illustrative. **Do not require** the caller deadline to exceed the sum of every possible attempt timeout; instead, ensure new attempts **never exceed remaining budget**, and refuse to initiate risky mutations when insufficient time remains to process/reconcile.

### 14.2. Worst-Case Estimation Formula

If `maxRetries=3` (**1 initial + 3 retry attempts**), each attempt has a 2,000 ms read timeout, and sleeps reach at most `200+400+800=1,400ms`:

```text
Upper estimate = 4 × 2,000 + 1,400 = 9,400ms
                + TCP/TLS/credential/proxy overhead
```

This is an **illustrative upper bound** prior to implementation specifics; it clearly cannot fit inside a 5-second gateway deadline. With full jitter, expected sleep is lower than the upper bound, but you **must never** budget hard deadlines using expected random delays.

### 14.3. Deadline Propagation in Spring Boot

```text
Request enters Orders at t0 with deadline t0+5s
 -> validate auth/parameters: 0.1s
 -> read DB: 0.2s
 -> remaining for OpenAPI: 4.7s
 -> attempt timeout <= remaining budget minus safety margin
 -> if insufficient: fail/accept async, do not start a long retry chain
```

Across multiple upstream/downstream hops, propagate an **absolute deadline** or `remainingMs` minus a safety margin. If accepting an `X-Deadline` header from public clients, validate and clamp it to server policy; never allow callers to request multi-hour deadlines.

### 14.4. Cancellation and `Thread.interrupt()`

In synchronous Java, `Thread.sleep` throws `InterruptedException`. **Never swallow it**; restore the interrupt flag and exit promptly. With `CompletableFuture.cancel(true)`, canceling the future **does not prove the underlying HTTP socket call was aborted or that server-side resources were not created**. For cloud mutations, always **query/reconcile** after timeouts or cancellations, especially once an operation may have been accepted.

### 14.5. When to Move Work to a Queue?

If quota allows only 10 requests/s, the backlog holds 100,000 jobs, and the caller deadline is 1 second, synchronous retries cannot help. Return `202 Accepted` **after persisting the job durably** (RDS jobs/outbox or confirmed broker acceptance), enqueue work for workers that pace calls within rate limits, and expose operation state through a status endpoint. Use RocketMQ/SMQ/CloudFlow for orchestration if appropriate, keeping in mind that each has its **own retry/TTL/DLQ semantics** that must not stack blindly with SDK retries.

## 15. Java `Retry-After` Parser for HTTP-Date and Delta-Seconds

This is a pure Java 17 utility for applications that have access to **HTTP `Retry-After` headers**. It is not part of SDK V2 `RuntimeOptions`, nor does every generated SDK expose raw HTTP response headers on `TeaException`. Use it when your client or HTTP adapter exposes the header.

```java
package example.retry;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.ZonedDateTime;
import java.util.OptionalLong;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static OptionalLong parseMillis(
            String header, Instant now, long safeMaxMs) {
        if (header == null || header.isBlank() || safeMaxMs < 0) {
            return OptionalLong.empty();
        }
        String value = header.trim();
        long delayMs;
        try {
            // delta-seconds: only nonnegative ASCII digits.
            if (value.matches("[0-9]+")) {
                long seconds = Long.parseLong(value);
                delayMs = Math.multiplyExact(seconds, 1000L);
            } else {
                Instant when = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME
                ).toInstant();
                delayMs = Math.max(0L, Duration.between(now, when).toMillis());
            }
        } catch (NumberFormatException
                 | ArithmeticException
                 | DateTimeParseException invalid) {
            return OptionalLong.empty();
        }

        // Return empty if server asks to wait longer than this call permits.
        return delayMs > safeMaxMs
            ? OptionalLong.empty()
            : OptionalLong.of(delayMs);
    }
}
```

**Java API note:** In Java, `NumberFormatException` is a subclass of `IllegalArgumentException`, not `ArithmeticException`; the exceptions in the multi-catch block above **do not inherit from one another**, so compilation is valid. However, real servers may send malformed or unparseable `Retry-After` timestamps; when that happens, fall back to your backoff policy or **halt under your application's safety rules** rather than firing immediate mass retries.

This snippet uses `OptionalLong.empty()` for both **absent header** and **header exceeding `safeMax`**. In production, distinguish `Absent`, `Invalid`, and `TooLong` so you never confuse "server asked to wait 2 minutes against a 5s budget" with "no header present" and retry prematurely.

### 15.1. When the Header Exceeds Budget: STOP

```text
429 Retry-After: 120 seconds
remaining logical deadline: 4 seconds

Correct: fail fast with retry scheduling / enqueue later.
Incorrect: sleep 4 seconds then retry even though server asked for at least 120 seconds.
```

In automated systems, defer/schedule asynchronously instead of parking a Java thread for 120 seconds; use a durable job scheduler/queue backed by an idempotent ledger rather than a volatile in-memory `ScheduledExecutorService` inside a Pod that can restart.

## 16. Spring Boot: Managing Retry Policy at the Service Boundary

### 16.1. Separate Application Config from SDK Internals

```yaml
# application.yml - application-defined config, NOT standard SDK properties.
app:
  aliyun-openapi:
    ecs-describe:
      max-total-attempts: 4       # initial + 3 retries
      base-backoff: 200ms
      max-backoff: 3s
      total-deadline: 8s
      connect-timeout: 1s
      read-timeout: 1500ms
      operation-type: READ_ONLY
    ecs-create:
      max-total-attempts: 1       # default: no blind retry
      requires-client-token: true
      requires-reconciliation: true
    shared-quota:
      max-qps: 20                 # example policy; from actual quota review
      max-inflight: 10
```

This is a **custom application schema**; the SDK does not provide `spring.aliyun-openapi.*` out of the box. Bind via `@ConfigurationProperties`, validate `max-total-attempts >= 1`, positive durations, and per-action profiles. **Never apply a single global retry policy** to both `DescribeInstances` and `RunInstances`.

### 16.2. Choosing SDK-Owned vs. Application-Owned Retry

| Policy owner | When appropriate | Must do |
| --- | --- | --- |
| **SDK V2 `RuntimeOptions`** | Read-only APIs, simple needs, SDK retry defaults acceptable | Set `autoretry=true` + explicit max attempts/timeouts, measure actual attempts |
| **Async SDK `RetryPolicy`** | Java async client, configurable full jitter needed, status/exception conditions | Set `numRetries`, strategy, `retryCondition`, and in-flight cap |
| **Classic V1 `RetryPolicy`** | Legacy apps unable to migrate immediately | Explicitly configure policy, check EqualJitter/advanced throttle support |
| **Application wrapper** | Need per-operation idempotency, deadline, classification, and budget | **Disable SDK retries**, implement logging, tests, cancellation, and quota |
| **Resilience4j Retry/RateLimiter/CircuitBreaker** | Spring ecosystem standardized on Resilience4j with metrics | Never accidentally stack with SDK retries; verify decorator ordering |

Never combine Spring `@Retryable` on the controller **and** Resilience4j retry on the service **and** SDK retries simultaneously without an overarching budget. Each layer can multiply attempts by the product of the others.

### 16.3. Bean Reuse, Credential Refresh, and HTTP Connection Pools

SDK clients and credential providers should be instantiated **once per service** or via an appropriate managed lifecycle—never `new Client()` on every REST request. Credentials tooling provides **caching and automatic refresh** for STS/RAM roles; recreating clients repeatedly increases calls to metadata/STS endpoints and can trigger throttling. On ECS/ECI/ACK with supported RAM role/OIDC workload identity, use **temporary credentials** rather than hardcoded root AccessKeys.

For the HTTP connection pool, monitor `maxIdleConns`, connect/read timeouts, and request concurrency. Increasing `maxRetries` when the pool is already exhausted only piles up more waiting threads and calls; place capacity guards **before entering the SDK**.

### 16.4. Handling Synchronous REST Endpoints

Consider `GET /admin/ecs-instances` on Spring Boot:

1. An authenticated admin sends a request via APIG/ALB.
2. The service calls **read-only `DescribeInstances`** with a deadline and retry policy.
3. If throttled and near deadline, return `429/503` per the application contract with an appropriate `Retry-After` (do not fake `200 []`).
4. On success, return data filtered/masked per RAM/user permissions.
5. Log `RequestId` and error code on failure; **never** log raw instance metadata or credentials.

If provisioning a resource takes many seconds or minutes, return **an operation resource + `202`**, backed by a durable ledger and reconciliation, rather than blocking the HTTP request through prolonged retries.

## 17. Client-Side Rate Limiting, Concurrency, and Retry Budgets

### 17.1. Token Buckets and Semaphores Solve Different Problems

```text
Token bucket:      limits requests/s or burst tokens against quota.
Semaphore:         limits concurrent in-flight OpenAPI calls.
Retry budget:      limits the proportion/number of requests that may be retries.
Exponential jitter: decides when to retry after a failure.
```

A token bucket without a semaphore could admit 10 RPS into an API where each call hangs for 30 seconds → roughly 300 in-flight calls, exhausting pools. A semaphore without a QPS limit can continuously blast thousands of calls/s when the API fails fast with 429. **Combine both** when needed.

### 17.2. Local vs. Distributed Rate Limiting on ACK

If the API quota is **50 QPS per RAM user** and you run **5 ACK Pods**, a local 50 QPS limiter per Pod allows up to 250 QPS total—still exceeding quota. Choose among:

- **Central quota manager / Redis token bucket** with atomic updates/TTL/HA, or a shared queue dispatcher.
- **Static per-Pod split** with headroom if replica count is fixed and traffic is balanced (inaccurate under HPA autoscaling).
- **Distributed coordination** or a single-owner workload for low-throughput administrative APIs.
- **Quota Center increase request** when legitimate baseline demand exceeds limits.

**Never rely on jitter alone** to enforce cluster-wide quotas. Jitter smooths out instantaneous spikes; **average offered load** must still stay within server capacity.

### 17.3. Retry Budgets to Prevent Load Amplification

For example, an application policy allows at most **10 retry attempts per 100 initial calls** within a sliding window, with a small emergency reserve; this is an **illustrative policy**, not an SDK default. During a widespread 503 outage, once the retry budget drains, fail fast or enqueue rather than issuing 100 × 3 extra calls onto an overloaded service.

```text
Offered API requests = initial calls + retry calls

Initial rate: 40/s
Retry ratio: 10% of initial
Offered rate ≈ 44/s  < hypothetical quota 50/s
```

**Do not assume 40 initial calls/s will always succeed** if quotas use per-minute/burst windows or if other jobs share the same identity. Measure `Throttling.User`, in-flight count, and actual quota usage instead of trusting a back-of-the-envelope formula.

### 17.4. How Should Circuit Breakers and Retries Compose?

A circuit breaker stops calls when an upstream dependency is down; a rate limiter protects quota; retry recovers from transient failures. In Spring Boot/Resilience4j, **decorator order** matters critically: if the rate limiter wraps the outside of retry, a logical call acquires one token while three inner retries **bypass QPS accounting**, emitting 3× more physical calls than intended. Placing the limiter **around each physical attempt** forces every retry to acquire a fresh token. Always test the actual execution order rather than assuming annotation order matches.

## 18. Observability: Logging `RequestId`, `errorCode`, and Attempts

### 18.1. Why Counting Only Request Success Is Insufficient

A logical operation may succeed only after **4 HTTP attempts**, consuming several times more latency and quota. A dashboard showing only `businessSuccess=1` hides the fact that the API throttled three times. Separate **logical calls** from **physical attempts**:

| Metric | Meaning |
| --- | --- |
| `openapi_logical_calls_total` | Business-level API invocations |
| `openapi_attempts_total` | Physical HTTP/API request attempts |
| `openapi_retries_total` | `attempts - initialCalls` |
| `openapi_retry_delay_ms` | Distribution of wait durations |
| `openapi_throttled_total` | Count of 429 / `Throttling.*` |
| `openapi_retry_exhausted_total` | Budget or max attempts exhausted |
| `openapi_attempt_latency_ms` | Latency per individual attempt |
| `openapi_logical_latency_ms` | Total time from start to final outcome |
| `openapi_inflight` | Concurrent in-flight API attempts |
| `openapi_retry_budget_available` | Remaining retry budget tokens |
| `openapi_unknown_outcomes_total` | Mutation timeouts requiring reconciliation |
| `openapi_idempotency_conflict_total` | Token/spec mismatches |

These are **illustrative application metric names**, not defaults emitted by the Alibaba Cloud SDK. With Micrometer, OpenTelemetry, or ARMS, restrict labels to **low-cardinality** dimensions like `product, action, region, result, errorClass, policyVersion`. Never attach raw `RequestId`, `ClientToken`, instance IDs, or user IDs as Prometheus labels; put those in **structured logs/traces** subject to retention and access policies.

### 18.2. Sample Structured Log (Secrets Stripped)

```json
{
  "service": "cloud-inventory-admin",
  "operation": "DescribeInstances",
  "product": "ECS",
  "region": "cn-hangzhou",
  "logicalCallId": "call-lab-001",
  "attempt": 2,
  "maxTotalAttempts": 4,
  "errorCode": "Throttling.User",
  "httpStatus": 429,
  "requestId": "request-id-redacted-example",
  "retryable": true,
  "backoffMs": 410,
  "totalElapsedMs": 620,
  "policyVersion": "retry-v3"
}
```

If the SDK retries internally without exposing per-attempt hooks, measure logical duration and final error; **never fabricate attempt counts**. Use supported SDK diagnostics, interceptors, HTTP client instrumentation, or integration tests for measurement. Maintain a `logicalCallId` to group multiple `RequestId` values (each physical attempt gets its own `RequestId`).

### 18.3. Using `RequestId` for Diagnostics

Alibaba Cloud **OpenAPI Explorer/Troubleshoot** lets you inspect `RequestId`, error codes, quotas, and permission diagnostics. Documentation updated **28/08/2026** notes that `RequestId` normally appears in the response/error body, and ActionTrail can audit control-plane calls where applicable. **Never** paste raw API requests containing AKs, STS tokens, or signatures into public tickets. For 403 errors, inspect `AuthAction`/RAM policies rather than increasing retries.

### 18.4. Combine Ratio and Absolute Threshold Alerts

- 429 ratio above baseline over 5 minutes → inspect quotas, pacing, or traffic spikes.
- Rising retry amplification (attempts / logical calls) despite high success → hidden latency/cost growth.
- Rising p95/p99 logical latency or deadline exceeded errors → tune budgets and reduce concurrency.
- Any `IdempotentParameterMismatch` error → **correctness alert**, do not auto-retry.
- Missing `RequestId` or failures spanning multiple Regions simultaneously → network or client-signing issue.
- Unreconciled `UNKNOWN` ledger rows aging past SLA → operator reconciliation, never blindly provision a new resource.

Thresholds are **illustrative** and must be calibrated from SLOs, quotas, and product criticality; a single 429 across millions of reads may be normal if handled gracefully, whereas a single duplicate resource creation may warrant immediate escalation.

## 19. Security and Reliability in Alibaba Cloud ACK/ECS Environments

### 19.1. Credentials, RAM, and Idempotency Are Three Distinct Layers

| Layer | What does it protect? | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? | STS temporary credentials/role, signed HTTPS |
| **Authorization** | Which actions/resources are allowed? | Read-only RAM policy for ECS `DescribeInstances` |
| **Idempotency** | Does repeating the call create extra side effects? | ECS `ClientToken` + stable request fingerprint |

A role authorized for `ecs:RunInstances` without a `ClientToken` can still create duplicate instances on retry. Likewise, a valid `ClientToken` **never bypasses** RAM denial. A valid `RequestId` **never substitutes** for a business idempotency key.

### 19.2. Choosing Safe Credential Mechanisms

- **ECS/ECI:** prefer instance RAM roles/STS and auto-refreshing credentials providers.
- **ACK:** use workload identity/RAM role mapping or STS mechanisms supported by your account, ACK edition, and security policy; avoid storing root AKs in Kubernetes manifests.
- **Local developer:** default credential chain with least-privilege RAM user or STS; never commit secrets.
- **CI/CD:** approved secret managers, temporary roles, or OIDC federation; never print tokens in logs.
- **V2 Java:** `com.aliyun.credentials.Client` default chain passed to `com.aliyun.teaopenapi.models.Config.setCredential(credentialClient)`.

**Never** enable `ignoreSSL=true` to "fix" TLS retry failures in production. When TLS or certificates fail, resolve the endpoint, trust store, CA/proxy, or DNS issue properly. Retrying across an untrusted TLS handshake wastes time and risks exposing data to a misconfigured proxy.

### 19.3. Endpoint and Region

The OpenAPI endpoint must match the product, Region, and network type. When running inside ACK/ECS in the same VPC, choose **VPC/private endpoints when supported by the product** to reduce public exposure and potentially lower egress latency. Explicitly configure `Config.regionId` and `endpoint`; never retry `InvalidRegionId` or host resolution errors caused by bad config by randomly cycling across Regions.

### 19.4. Credential Refresh Can Also Be Throttled

Creating a new `credentials-java Client` on every Spring Boot request can trigger frequent STS/metadata refreshes, increasing latency and quota pressure. Per the 06/2026 Java credentials documentation, **reuse a singleton** to benefit from caching and automatic refresh. Verify ECS/ECI metadata access (IMDSv2 where supported), network policies, and role bindings. Never cache a static STS token past expiration and blindly retry `ExpiredToken`.

### 19.5. Safe Logging

Log only `product, action, region, errorCode, RequestId, attempt, policyVersion`, along with masked identifiers. Never log AccessKey Secrets, SecurityTokens, signed `Authorization` headers, raw `LastRequest` objects, or OSS signed URLs containing query signatures. When contacting support, supply `RequestId` and UTC timestamps rather than dumping full request credentials.

## 20. Performance and FinOps: Retries Increase Both Latency and Cost

### 20.1. Retry Amplification

Suppose you make `10,000` logical API calls per minute, `10%` suffer transient errors, and each failing call needs an average of `2` retries to succeed:

```text
Initial calls:       10,000 / minute
Additional attempts: 10,000 × 10% × 2 = 2,000 / minute
Physical calls:      12,000 / minute
Amplification:       12,000 / 10,000 = 1.20x
```

If 3 independent retry layers exist, **worst-case amplification** can be the product of each layer's attempts. Conversely, full jitter **does not change the attempt limit** of a policy; it distributes attempts more evenly over time, which can improve success rates and reduce wasted retry cycles.

### 20.2. Latency Trade-offs

| Policy | Success probability after transient error | Latency p95/p99 | Risk |
| --- | --- | --- | --- |
| No retry | Lower on brief glitches | Low and predictable | Users see transient errors |
| Immediate retry | Minor recovery | Low when errors are rare | Retry storms, synchronized herd |
| Fixed delay | Easy to reason about | Predictable per attempt | Clients remain in lockstep |
| Exponential no jitter | Progressively longer waits | Can grow high and still burst | Thundering herd |
| Capped full jitter | Strong dispersion at scale | Random, requires SLO budgeting | Can sample very short delays |
| Capped equal jitter | Fewer premature retries | Guarantees minimum wait floor | Can recover slower than full jitter once server heals |
| Throttle-aware / server hints | Honors quota cycles when supported | Can wait longer | Depends on SDK/API support and staleness |

No single policy is universally "best." With a 2-second user-facing HTTP deadline, you might allow only **1 short retry**; for a 15-minute background reconciliation job, you can allow more retries backed by durable scheduling.

### 20.3. Cost Drivers

| Resource | Why retries affect cost | How to reduce cost |
| --- | --- | --- |
| OpenAPI control-plane calls | One logical action generates many calls/throttled attempts | Coalesce, cache, batch, token bucket |
| ECS/ACK Java compute | Long-lived threads/futures plus TLS/signing CPU overhead | Bounded concurrency, pooled HTTP clients |
| STS/credentials | Recreating credential clients triggers excessive refreshes | Singleton provider, auto refresh |
| RDS/PolarDB | Retries can multiply writes/queries and lock contention | Idempotent ledger, query optimization |
| OSS | Retrying GET/PUT/LIST increases request counts and traffic | Checksums, conditional operations, backoff |
| SLS/ARMS/CloudMonitor | Per-attempt logs/metrics amplify ingestion volume | Low-cardinality labels, sampling, redaction |
| Network/egress | Re-downloading payloads repeatedly, especially cross-Region | Correct Region/VPC endpoint, avoid replaying large bodies |
| Resource creation | Timeout + un-tokenized retry launches duplicate ECS/disks | `ClientToken` and reconciliation |
| Operator incidents | Debugging retry storms, quota hits, and permission errors | Runbooks + `RequestId` + budget alerts |

**Pricing** for OpenAPI, compute, and storage varies by service, Region, and billing model; never assume a fixed USD figure. Use Billing/Cost Management, the Pricing Calculator, and **actual usage metrics** to estimate; failed retries may not be billed identically to successful calls. However, **duplicate ECS instances still accrue compute and storage charges** even if the second call was merely a "retry" from the caller's perspective.

### 20.4. Suggested Policies by API Group

| Use case | Illustrative starting max retries | Base / cap | Deadline / guard |
| --- | --- | --- | --- |
| Read-only `DescribeInstances` from dashboard | 1–2 | 100–200ms / 1s | UI deadline 2–5s, cache/limit |
| Scheduled inventory cron of cloud resources | 2–3 | 200ms / 5s | Job budget 30s, central QPS limit |
| Batch CloudMonitor metrics | 2–3 | 500ms / 10s | Queue/circuit breaker, respect 50 QPS example quota |
| ECS `RunInstances` | **0 blind auto-retries** until token/reconcile design is in place | Per API-specific policy | Stable `ClientToken`, operation ledger |
| OSS multipart upload | Retry individual parts with checksums/idempotency per API | OSS SDK policy, inspect multipart state | Avoid duplicate object versions / data loss |
| Admin mutation without `ClientToken` | **0** by default | N/A | Manual review / reconciliation |

Values in this table are **not SDK defaults** and **not copy-paste production recommendations**. Derive actual parameters from endpoint quotas, error rates, transaction semantics, failure cost, and SLOs.

## 21. Troubleshooting: API Still Returns 429 After Enabling Jitter or Creates Duplicate ECS Instances

### 21.1. Diagnostic Decision Tree

```mermaid
flowchart TD
    S["OpenAPI call failed"] --> E{"Error Code / HTTP status?"}
    E -->|"Throttling / 429"| Q["Inspect Quota Center, per-action QPS, attempts"]
    E -->|"5xx/timeout"| I{"Read-only or mutation?"}
    E -->|"400/401/403"| C["Fix params/credential/RAM; no retry storm"]
    Q --> R{"Offered load > quota?"}
    R -->|Yes| L["Token bucket, reduce concurrency, batch, quota request"]
    R -->|No| H["Inspect client burst, Retry-After/server quota hints"]
    I -->|Read-only| B["Bounded retry + jitter + deadline"]
    I -->|Mutation| T{"ClientToken/reconcile supported?"}
    T -->|Yes| TOKEN["Retry same token/spec after state check"]
    T -->|No| MAN["Manual/business status reconciliation"]
    H --> B
    B --> OBS["RequestId, trace attempts and p99"]
    TOKEN --> OBS
```

### 21.2. Incident Troubleshooting Table

| Symptom | Root cause | Remediation |
| --- | --- | --- |
| Continuous 429 despite full jitter | Sustained offered QPS exceeds quota | Rate limiter / distributed token bucket, batch/cache, quota increase |
| 429 spikes exactly every minute | Fixed-window quota rollover, synchronized cron jobs | Stagger schedules, jitter initial launch, inspect API rate window |
| `Throttling.User` even with low single-service traffic | Shared RAM principal across multiple Pods/products | Aggregate calls per identity/Region/API |
| V2 retry appears inactive | `RuntimeOptions.autoretry` defaults to false | Enable explicitly and check actual error category |
| Async SDK retries more than expected | `numRetries` + app wrapper + queue redelivery | Designate single retry owner and budget |
| Java V1 advanced mode fails to ease throttling | API lacks quota hints support or flag disabled | Check Quotas Info and `enableAliyunThrottlingControl` |
| `maxAttempts=3` mistaken for 3 total attempts | Confused with `numRetries` | Verify exact SDK docs, measure HTTP attempt count |
| `TeaUnretryableException` after 3 retries | Persistent network issue or SDK attempts exhausted | Inspect `getLastRequest` with redaction, check DNS/TLS/VPC |
| HTTP 503 causes 5-minute app retry loop | Missing total deadline / operation TTL | Cap attempt/read timeout, total deadline, and retry count |
| `Forbidden.RAM` gets retried | Overly broad classifier | Stop retrying, grant minimal required permission per diagnostics |
| DNS/TLS error on endpoint | Wrong Region/CA/proxy configuration | Fix Config/network; never disable TLS verification |
| HTTP 200 yet two ECS instances created | Mutation retried without `ClientToken` | Persist stable token + identical payload + reconcile |
| `IdempotentParameterMismatch` | Token reused with modified parameters | Stop, inspect request hash and operation ledger |
| Retries hang when thread interrupted | Caught `InterruptedException` and swallowed it | Restore interrupt flag, propagate/cancel |
| Raising retries degrades p99 latency | Added sleeps + repeated read timeouts | Reduce retries, tighten deadlines or move to async pipeline |
| Metrics only show logical success | SDK retries hidden beneath client | Add attempt diagnostics where supported and ratio metrics |
| AK/STS leaked in logs | Logged raw `TeaException` data or `lastRequest` | Redact, revoke/rotate credentials, and audit |

### 21.3. Runbook: `Throttling.User` in an Inventory Job

1. Record **UTC timestamp, Region, Product, API action, account/RAM principal, error `Code`, and `RequestId`**.
2. Check **Quota Center → API Rate Limits** for the quota window and consumption; do not assume another API's limit applies.
3. Measure **physical attempts per second**, including SDK/app/queue retries, relative to **initial logical calls**.
4. If offered load exceeds quota, cut worker/cron concurrency and enforce a central token bucket; never increase `maxRetries` to "push through."
5. Check `Retry-After`/server hints if supported by the API, ensuring clients wait long enough with jitter.
6. If sustained demand exceeds quota, review batching/caching and **submit a quota increase request** for the specific product API.
7. Once QPS sits below budget, canary the updated policy while tracking 429 ratio, p95/p99 latency, total retries, and operation completion.
8. Document root cause, new policy, cost/SLO impact, and alert thresholds.

### 21.4. Runbook: Unknown Outcome on `RunInstances`

1. Pause uncontrolled retries; preserve `operationId`, `ClientToken`, spec hash, Region, known `RequestId` values, and timestamps.
2. Verify whether the prior request created an ECS/`InstanceId` using authorized **API/resource state/operation ledger** queries.
3. If retrying is required, confirm `RunInstances` supports `ClientToken` and pass the **exact same token and parameters**; the SDK will re-sign the new attempt.
4. On `IdempotentParameterMismatch`, halt and find the code path mutating parameters. **Never swap tokens** just to force the request through.
5. If state remains ambiguous, move to `MANUAL_REVIEW`; do not let another worker spin up a second instance.
6. Reconcile billing/ECS inventory and resource ownership/tags; clean up duplicates only with approval so you never delete another workload's resources.

### 21.5. Runbook: `Retry-After` Longer Than Deadline

1. Verify the header is present and parse `delta-seconds` or HTTP-date properly.
2. If the server requests 120s while the HTTP caller has 4s remaining, abort synchronous retries immediately.
3. For deferrable work, persist status `THROTTLED_WAITING` and reschedule **no earlier than the server minimum**.
4. Keep the idempotency key, cap total re-drive duration, and alert when job age approaches TTL.
5. Never block a Java request thread for 2 minutes under a 5-second API gateway timeout.

## 22. Unit Testing: Proving Jitter and Budgets Deterministically

### 22.1. Unit Tests Without Calling Alibaba Cloud

Using **JUnit 5** and the `BackoffMath`, `Jitter`, and `RetryRunner` classes from section 11, verify:

- Capped backoff raises the upper bound `100→200→400→cap`.
- No overflow occurs when `retryIndex` is very large.
- Full jitter stays within `[0, upper]`; EqualJitter is never below `upper/2`.
- Retryable error failing twice then succeeding on the 3rd try → exactly 3 calls, 2 waits.
- Non-retryable `InvalidParameter` → exactly 1 call, 0 waits.
- `maxAttempts=1` → zero retries.
- `InterruptedException` in the sleeper → propagates and preserves the interrupt flag.
- Exhausted deadline → prevents starting another attempt.

### 22.2. JUnit Snippets

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.*;
import org.junit.jupiter.api.Test;

class RetryRunnerTest {
    @Test
    void cappedBackoffSaturatesWithoutOverflow() {
        assertEquals(100, BackoffMath.cappedExponentialMs(100, 800, 0));
        assertEquals(200, BackoffMath.cappedExponentialMs(100, 800, 1));
        assertEquals(400, BackoffMath.cappedExponentialMs(100, 800, 2));
        assertEquals(800, BackoffMath.cappedExponentialMs(100, 800, 3));
        assertEquals(800, BackoffMath.cappedExponentialMs(100, 800, 1000));
    }

    @Test
    void succeedsAfterTwoTransientFailures() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        List<Long> sleeps = new ArrayList<>();
        RetryRunner runner = new RetryRunner(
            java.util.random.RandomGenerator.getDefault(),
            sleeps::add);

        String result = runner.call(
            new RetryRunner.Policy(4, 100, 1000, 10_000),
            () -> {
                if (calls.incrementAndGet() <= 2) {
                    throw new java.io.IOException("temporary failure");
                }
                return "OK";
            },
            e -> e instanceof java.io.IOException
        );

        assertEquals("OK", result);
        assertEquals(3, calls.get());
        assertEquals(2, sleeps.size());
        assertTrue(sleeps.get(0) >= 0 && sleeps.get(0) <= 100);
        assertTrue(sleeps.get(1) >= 0 && sleeps.get(1) <= 200);
    }

    @Test
    void nonRetryableStopsImmediately() {
        AtomicInteger calls = new AtomicInteger();
        RetryRunner runner = new RetryRunner(
            java.util.random.RandomGenerator.getDefault(),
            millis -> fail("should not sleep"));

        assertThrows(IllegalArgumentException.class, () -> runner.call(
            new RetryRunner.Policy(4, 100, 500, 10_000),
            () -> {
                calls.incrementAndGet();
                throw new IllegalArgumentException("InvalidParameter");
            },
            e -> e instanceof java.io.IOException
        ));
        assertEquals(1, calls.get());
    }
}
```

**Java/JUnit note:** `BackoffMath`, `Jitter`, and `RetryRunner` must reside in the same package or be imported properly; appropriate JUnit Jupiter and Maven Surefire dependencies are required. These tests do not yet validate real SDK HTTP status mapping—that belongs in **integration tests using a mock server**. Because `AtomicInteger` inside the lambda and the local `List<Long>` run sequentially here, there are no concurrent write hazards.

### 22.3. Testing the `Retry-After` Parser

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    @Test
    void parsesDeltaSeconds() {
        assertEquals(3000L,
            RetryAfterParser.parseMillis("3", Instant.EPOCH, 10000)
                .orElseThrow());
    }

    @Test
    void refusesExcessiveServerWait() {
        assertTrue(RetryAfterParser.parseMillis("120", Instant.EPOCH, 5000)
            .isEmpty());
    }

    @Test
    void parsesHttpDateInUtc() {
        assertEquals(5000L, RetryAfterParser.parseMillis(
            "Thu, 01 Jan 1970 00:00:05 GMT", Instant.EPOCH, 10000
        ).orElseThrow());
    }
}
```

These are **pure unit tests**—avoiding the system clock keeps them deterministic. In production, never surface raw `Date`/`Retry-After` values as user-facing timestamps without accounting for client clock skew; enforce max waits, policies, and audits.

## 23. Hands-On Lab: SDK Retries Against Mock 429, 503, and Timeout

### 23.1. Goals and Environment

The lab goal is to **demonstrate** that a logical OpenAPI call retries appropriately when needed, never retries infinitely, never creates duplicate cloud resources, and stays within deadline. Prefer a **mock HTTP server** (WireMock/MockWebServer or a custom local handler) for 429/503 faults; use **read-only ECS `DescribeInstances`** solely to verify real credentials and endpoint connectivity if authorized.

```text
Language:              Java 17+ / Spring Boot (optional)
SDK main path:         Alibaba Cloud Java SDK V2.0
Additional comparison: Java asynchronous SDK, classic V1.0 (optional)
Mock API server:       localhost/private network; no public target
Testing:               JUnit 5 + mock server + metrics recorder
Live optional call:    ECS DescribeInstances, read-only, approved Region
Permissions:           ECS describe/read-only RAM policy (lab only)
Credentials:           default credential chain / STS / IAM RAM role
Resource creation:     NONE by default
Safety:                capped concurrency, <= few requests/sec in live test
Business mutation:     test only with in-memory fake resource service
```

**Never run real `RunInstances`, `CreateDisk`, or `DeleteInstance` calls** just to simulate unknown outcomes without explicit approval, budget, and a cleanup plan; test idempotency against a fake server/state ledger. This lab is a guide and **was not executed** during authoring of this lesson.

### 23.2. Step A — Inspect Exact Java SDK Line and Policy

1. Inspect Maven dependencies to confirm whether the project uses `com.aliyun.ecs20140526.Client` (V2 sync), `AsyncClient`, or `com.aliyuncs.DefaultAcsClient` (V1 classic).
2. List the retry configuration parameters for that line: `RuntimeOptions.maxAttempts`, `numRetries`, or `maxNumberOfRetries`.
3. Document **whether retry is enabled or disabled by default** per the docs for your exact version.
4. Record **base delay/cap and jitter variant** if exposed by the SDK. Never claim V2 uses full jitter unless the documentation says so.
5. Check for application-level retries in Spring Retry, Resilience4j, controllers, queue handlers, or workflows.
6. Diagram the **retry owner**: whether physical attempts belong to the SDK or the application wrapper, along with the total budget.

### 23.3. Step B — Verify FullJitter/EqualJitter via JUnit

Run the JUnit tests in section 22 after arranging packages and dependencies. Add a distribution test:

```java
// JUnit pseudocode: 10_000 samples on a 1000ms upper bound.
long upper = 1000L;
long sum = 0L;
for (int i = 0; i < 10_000; i++) {
    long delay = Jitter.fullJitterMs(upper, random);
    assertTrue(delay >= 0 && delay <= upper);
    sum += delay;
}
double empiricalMean = sum / 10_000.0;
// Expect roughly 500ms, with reasonable statistical tolerance.
```

Because this is a **statistical test** with random variance, use a seeded generator in CI and assert a wide tolerance rather than an exact mean. Repeat with `Jitter.equalJitterMs` to observe a mean near **750ms** and zero delays below 500ms; verify the distribution rather than a single sample.

### 23.4. Step C — Mock 503 Followed by Success

Configure a mock HTTP endpoint to respond sequentially with:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"Code":"ServiceUnavailable","Message":"temporary"}
```

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"Code":"ServiceUnavailable","Message":"temporary"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":true,"requestId":"lab-request-003"}
```

With `maxTotalAttempts=4`, a classifier treating 503 as retryable, and sufficient remaining deadline, **expect 3 attempts**, 2 backoff waits, and logical outcome `success=true`. When the application wrapper runs with SDK auto-retry disabled, the mock receives exactly three HTTP requests. If both layers have retries enabled simultaneously, attempts increase unexpectedly and the test should **FAIL** the contract check.

### 23.5. Step D — Mock 429 with `Retry-After`

1. Have the mock return `429`, `Code=Throttling.User`, `Retry-After: 2`, followed by 200.
2. Verify the application policy parses the header and **does not send the second attempt before 2 seconds**, adding small nonnegative jitter if multiple clients share load.
3. Repeat with `Retry-After: 120` and a **5-second total deadline**: verify synchronous retries halt and defer asynchronously if allowed by business rules.
4. Repeat with a malformed header: log a warning and fall back to safe backoff policy; do not retry unboundedly.
5. Repeat with an HTTP-date GMT value: verify UTC parsing, negative clamping, and server/client clock skew measurement.

**Do not claim Alibaba Cloud V2 SDK parses this header automatically**; this mock validates an **application wrapper** with access to raw HTTP responses or client interceptors, not a built-in `RuntimeOptions` feature.

### 23.6. Step E — Do Not Retry 400/401/403

Mock `InvalidParameter`, `InvalidAccessKeyId`, and `Forbidden.RAM` sequentially. Expectations:

| Error | HTTP attempts | Outcome |
| --- | ---: | --- |
| `InvalidParameter` | 1 | Fail fast; require fixing input |
| `InvalidAccessKeyId` | 1 | Stop; fix/rotate credentials |
| `Forbidden.RAM` | 1 | Stop; inspect policy/`RequestId` |
| `IdempotentParameterMismatch` | 1 | Stop; inspect request hash/token |

**Do not** add retries just to improve failure percentages on a dashboard; zero retries on permanent errors is the desired behavior.

### 23.7. Step F — Timeouts Creating `UNKNOWN` State

Create a mock service holding `instances` state:

1. Receive logical `CreateMockResource(ClientToken=A, specHash=X)`.
2. Persist a single resource ID keyed by `(ClientToken, specHash)`, then **deliberately delay or drop the HTTP response**.
3. Caller times out and records operation state `UNKNOWN`.
4. Retry with the **same `ClientToken=A` and `specHash=X`** → mock returns the **same resource ID**, resource count = 1.
5. Retry with `ClientToken=A` but `specHash=Y` → `IdempotentParameterMismatch`, no second resource created.
6. Run a variant **without `ClientToken`** against the mock to demonstrate duplicate creation risk; never test this against real `RunInstances`.

This simulates the *contract* of ECS idempotency rather than testing real cloud product endpoints. Real token retention windows and operation status semantics must be verified in the API reference.

### 23.8. Step G — Exhausted Deadline or Thread Interrupt

1. Configure `totalBudgetMs=1000`, attempt timeout 800ms, and have the mock always time out; verify **no new attempt starts once budget is exhausted**.
2. Use a fake `Sleeper` throwing `InterruptedException`, asserting that the runner propagates it and restores the thread interrupt flag.
3. On the async path, cancel the future/task and verify the application **does not mark the operation rolled back** merely because the future was canceled.
4. For fake mutations, require querying resource state after timeout before retrying or compensating.
5. Verify that zero-delay full jitter samples can happen without causing an infinite busy loop because `maxAttempts` still bounds iterations.

### 23.9. Step H — 1,000-Client Storm (Simulation Only, No Cloud Calls)

Build an in-memory simulation:

```text
clients:                  1000
all first attempts fail:  HTTP 429 at t=0
retry count:              3
base delay:               100ms
cap:                      1600ms
strategies compared:      none, fixed 100ms, exponential, full jitter, equal jitter
metrics:                  attempts/100ms time bucket, max burst, p50/p95 recovery
```

**Expected findings:** no jitter and fixed delay produce massive spikes in specific buckets; full/equal jitter smooth out attempts despite random variance. Add a **50 QPS total** token bucket to prove jitter **alone cannot** keep average offered load under quota. Never fire 1,000 burst calls at a live OpenAPI endpoint.

### 23.10. Step I — Read-Only Live ECS Call (If Authorized)

Only when lab credentials and Region are available:

1. Select a read-only IAM/RAM identity; never use a root AK.
2. Build/run `EcsReadOnlyRetryExample` with a valid `LAB_REGION` and SDK-resolved HTTPS endpoint.
3. Call `DescribeInstances` **1–3 times** within quota; never intentionally trigger 429 in a live environment.
4. Record `RequestId` for successes/failures, latency, and region; strip instance metadata from logs.
5. Test an invalid `Region` in a **mock unit test** rather than spamming real errors; confirm the classifier marks it non-retryable.
6. Clean up temporary credential state/secrets from the environment; **no cloud resources need deletion** when running strictly read-only.

### 23.11. Lab Report Template

```text
Alibaba Cloud SDK line / artifact version / Java version:
Operation name, Region, endpoint type, credential mode:
Retry owner: SDK / app wrapper / async / queue:
maxRetries vs maxTotalAttempts semantics:
baseDelay / cap / jitter variant / Retry-After handling:
connect/read timeout / total deadline / client SLA:
Mock scenarios (429, 503, 400, 403, timeout):
Observed logical calls / HTTP physical attempts / delays:
Throttling ratio / retry success rate / p95-p99 latency:
Idempotency token and request fingerprint (redacted):
Mock resource count after ambiguous outcome and retries:
Interrupted/scheduled-retry cancellation outcomes:
1000-client simulation bucket histogram / peak load:
Read-only ECS result if executed (RequestId masked):
RAM/VPC/TLS/security verification and cost/cleanup:
Unresolved failures / prevention actions:
```

**Reported outcomes must reflect what was actually executed.** If SDK dependencies or lab accounts are unavailable, report **expected outcomes / not executed**—never fabricate PASS results.

## 24. Acceptance Matrix and Architectural Anti-Patterns

### 24.1. 45-Scenario Acceptance Matrix

| ID | Test/Design Item | PASS Criterion |
| --- | --- | --- |
| T01 | SDK line | Distinguishes V2 sync, Java async, and classic V1 |
| T02 | V2 retry defaults | Knows `autoretry` defaults to off and configures `RuntimeOptions` |
| T03 | V2 attempts | Does not confuse `maxAttempts` with `numRetries` |
| T04 | Async policy | Uses `ClientOverrideConfiguration` and `RetryPolicy` from the proper SDK line |
| T05 | Async FullJitter | Base 100ms / cap 20s per docs; configurable override |
| T06 | Classic V1 EqualJitter | Does not mislabel EqualJitter as FullJitter |
| T07 | Classic advanced throttling | Relies on hints only when supported by API/edition and explicitly enabled |
| T08 | Retry owner | One clear owner/policy, no accidental stacking |
| T09 | No-jitter burst | Simulation demonstrates synchronized timestamps |
| T10 | Exponential cap | Delay caps at max cap without overflow |
| T11 | Full jitter bounds | Within `[0, cap]` with wide distribution |
| T12 | Equal jitter bounds | Maintains floor near half of upper bound |
| T13 | Decorrelated jitter | Understands previous sleep dependency, cap, and state |
| T14 | HTTP 429 | Backoff with jitter, no immediate retry |
| T15 | `Throttling.User` | Verifies quota per API, identity, and Region |
| T16 | HTTP `Retry-After: 2` | Does not retry before 2s when header is valid |
| T17 | HTTP-date `Retry-After` | Parses UTC, handles clock skew/negative values |
| T18 | `Retry-After` exceeds deadline | Halts/schedules async rather than retrying early |
| T19 | HTTP 503 → 503 → 200 | Exactly 3 physical attempts and 2 waits |
| T20 | HTTP 400 / `InvalidParameter` | 0 retries, fixes request |
| T21 | HTTP 401/403 | 0 retries, diagnoses credentials/RAM |
| T22 | Wrong endpoint/Region | Does not trigger a retry storm |
| T23 | Exception classifier | Checks code/status/root cause per product |
| T24 | `TeaException` | Extracts code/`RequestId` accurately with sanitized logging |
| T25 | `TeaUnretryableException` | Does not blindly wrap additional retries |
| T26 | `RuntimeOptions` precedence | Per-call timeout overrides client `Config` default |
| T27 | Total deadline | Stops when budget expires rather than waiting forever |
| T28 | `InterruptedException` | Propagates and restores interrupt flag |
| T29 | Mutations vs. reads | Does not blindly retry non-idempotent mutations |
| T30 | ECS `ClientToken` reuse | Identical token and payload across all retries |
| T31 | `SignatureNonce` distinct from token | Each attempt re-signed; logical token stays fixed |
| T32 | Idempotent mismatch | Halts on `IdempotentParameterMismatch` |
| T33 | Ambiguous timeout | Marks state `UNKNOWN`, reconciles resource |
| T34 | Operation ledger | Persists `ClientToken`/requestHash/status durably |
| T35 | Local vs. global rate limit | Multiple ACK Pods stay within shared quota |
| T36 | Concurrency cap | Bounded in-flight calls including async futures |
| T37 | Retry budget | Prevents unbounded load amplification |
| T38 | SDK client reuse | Pools credentials/providers rather than instantiating per request |
| T39 | Credentials | Least-privilege STS/RAM, no hardcoded root AKs |
| T40 | VPC/TLS/Region | Correct endpoint, TLS validation kept enabled |
| T41 | Metrics | Distinguishes logical calls from HTTP attempts |
| T42 | Observability | Traces carry `RequestId`/`Code`/attempt/`policyVersion` |
| T43 | Jitter simulation | Reduces peak retry bucket vs. no jitter |
| T44 | FinOps | Evaluates duplicate resource and amplification cost |
| T45 | Cleanup | Lab stays read-only or cleans up fake resources |

### 24.2. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Better choice |
| --- | --- | --- |
| Catching `Exception` and retrying everything | Retries 400/403, business errors, and bugs | Product/API-aware classifier |
| `while(true)` + `Thread.sleep(1000)` | Infinite loop, blocked threads, lockstep load | Bounded attempts/deadline + jitter |
| 3 SDK retries + 3 Spring retries + 3 worker retries | Multiplicative attempt explosion | Single retry owner/budget, measure physical attempts |
| Treating `maxAttempts` like `numRetries` blindly | More or fewer calls than intended | Verify exact SDK/version semantics |
| Mixing V1 `RetryPolicy` with V2 `RuntimeOptions` | Wrong imports/config or no-op settings | Isolate modules/SDK compatibility |
| Calling it FullJitter while using fixed delays | Clients still burst concurrently | Verify distribution and algorithm |
| Forgetting cap and overflowing shift | Unexpected negative/tiny delays | Saturating multiplication and cap |
| Full jitter sleeping near 0 on 429 | Retries before server recovery | Honor `Retry-After`/quota cycles |
| Ignoring server `Retry-After` | Retries before quota window resets | Parse/wait sufficiently or enqueue |
| Using `Retry-After` with no deadline | HTTP workers sleep for minutes | Async scheduler / operation status |
| 50 QPS quota with 10 Pods each capped at 50 | Up to 500 QPS offered load | Shared rate limiter/scheduler |
| Retrying `RunInstances` with a new `ClientToken` | Duplicate ECS instances and charges | Stable token/spec/reconciliation |
| Retrying `RunInstances` with an old raw signed request | Replay protection / timestamp signature errors | Let SDK re-sign each attempt, keep token fixed |
| Reusing token while altering `ImageId`/`ZoneId` | `IdempotentParameterMismatch` | Stable spec hash per operation |
| Catching `TeaUnretryable` and retrying immediately | Compounds retries on exhausted attempts | Classify, diagnose network, enforce total budget |
| Treating HTTP 200 after timeout as guaranteed success | Masks ambiguous mutation outcomes | Query authoritative resource state |
| Assuming `Future.cancel(true)` rolls back server work | Side effects may already have occurred | Reconcile and compensate per API |
| Instantiating credential client per call | STS/metadata throttling, high latency | Reuse singleton credentials provider |
| Setting `ignoreSSL=true` on TLS failures | MitM and credential leakage risks | Fix CA/endpoint/proxy |
| Using `RequestId` as a Prometheus metric label | Cardinality explosion | Keep `RequestId` in logs/traces, not metric labels |
| Raising `maxRetries` when quota is saturated | Worsens retry storms | Reduce offered load, request quota increase |
| Firing 1,000 burst calls at live APIs | Quota exhaustion, costs, abuse flags | Mock/simulate locally |

## 25. Production Checklist: Measurable, Bounded, and Recoverable Retries

### 25.1. SDK and Policy

- [ ] Inventory SDK clients and versions, distinguishing **V2 sync / Java async / classic V1**.
- [ ] Document retry defaults, base delay/cap/jitter, and API-specific retry conditions.
- [ ] Understand `maxAttempts`, `numRetries`, and `maxNumberOfRetries` with integration tests asserting attempt counts.
- [ ] Ensure each logical operation has a clear **retry owner** or reviewed coordinated budget.
- [ ] Implement specific classifiers for `Code`/HTTP status/transport errors per **product + action**.
- [ ] Never retry input/permission/signature errors or permanent business conflicts.
- [ ] Auto-retry mutating actions only when **idempotent with verified token/reconciliation design**.
- [ ] Use tested full/equal jitter with overflow-safe capped exponential backoff.
- [ ] When SDK/API exposes `Retry-After`/quota hints, honor minimum waits without assuming every API provides them.
- [ ] Enforce explicit `maxRetries`/`maxTotalAttempts`, total deadlines, per-attempt timeouts, and cancellation semantics.
- [ ] Never let retry delays outlive business/request deadlines; enqueue or defer asynchronously when waits exceed deadlines.
- [ ] Enforce retry budgets to prevent amplification during widespread outages.

### 25.2. Idempotency and Reliability

- [ ] Give every business mutation an `operationId`, a stable `ClientToken` if supported by the API, and a request hash.
- [ ] Keep `ClientToken` fixed across retries while allowing the SDK to re-sign `SignatureNonce`/`Timestamp`.
- [ ] Treat `IdempotentParameterMismatch` as a correctness bug—never auto-swap tokens.
- [ ] Treat timeout/connection drops as potentially `UNKNOWN` and run reconciliation.
- [ ] Maintain an authoritative source of truth for resource/operation state plus manual review for unresolved ambiguity.
- [ ] Ensure queue/CloudFlow redeliveries never trigger a fresh mutating request with a new token.
- [ ] Establish cleanup/compensation workflows and approvals for accidentally provisioned resources.
- [ ] Test duplicate creation strictly against **mocks**, never against Production accounts.

### 25.3. Infrastructure, Security, and Quotas

- [ ] Configure the exact Alibaba Cloud Region, endpoint, and public-vs-VPC mode per product.
- [ ] Keep TLS verification enabled; never ship `ignoreSSL` to Production.
- [ ] Source credentials via default chain, STS, RAM roles, OIDC, or Secrets Manager per policy—never root AKs.
- [ ] Reuse SDK clients and credential providers safely with automatic refresh instead of instantiating per request.
- [ ] Enforce RAM least privilege by action and resource (Describe vs. Create vs. Delete).
- [ ] Apply token buckets and concurrency limiters matched to shared RAM identities and OpenAPI rate quotas.
- [ ] Account for ACK HPA scaling so local Pod caps are never mistaken for global quota limits.
- [ ] Schedule, coalesce, cache, or batch high-volume read-only operations.
- [ ] Never use backoff as a substitute for quota planning; escalate through Quota Center when needed.

### 25.4. Observability, Operations, and FinOps

- [ ] Separate **logical calls** from **physical attempts** in metrics alongside retry ratios, p95/p99 latency, and delay distributions.
- [ ] Monitor and alert on `Throttling.*`, `InternalError`, `Forbidden.RAM`, and timeout breakdowns.
- [ ] Include `RequestId` in structured logs/traces and diagnostic links, never as a metric label.
- [ ] Alert on aged `UNKNOWN` rows in the operation ledger with clear ownership and reconciliation SLAs.
- [ ] Redact logs so AKs, STS tokens, `Authorization` headers, and sensitive raw request snapshots never appear.
- [ ] Run load/chaos tests against mocks for 429, 503, timeouts, bad credentials, server hints, and interrupted sleeps.
- [ ] Simulate herd effects and physical request volumes after retries.
- [ ] Maintain runbooks for throttling, ambiguous mutations, quota increases, and region/TLS failures.
- [ ] Model costs across attempts, compute, DB/OSS, logs, and potential duplicate cloud resources.
- [ ] Roll out client library policy changes via canary with rollback plans.
- [ ] Clean up lab resources and keep costs within budget and audit policies.

## 26. Official Alibaba Cloud Documentation and References

Links checked against **2025–2026** documentation. Before applying to production systems, verify the **product API version, Region, SDK artifact/version, and current quotas**; advanced throttling features may apply only to select operations.

### 26.1. Alibaba Cloud SDK V2.0 Java Synchronous

- [Java SDK V2.0: Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — `RuntimeOptions.autoretry/maxAttempts`, disabled by default (10/2025).
- [Java SDK V2.0: Common dependencies and Config/RuntimeOptions](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — endpoints, region, timeout defaults, connection pool (06/2026).
- [Java SDK V2.0: Timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — request-level timeout vs. `Config` (2025).
- [Java SDK V2.0: Exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, diagnostic `RequestId` (06/2026).
- [Java SDK V2.0: ECS DescribeInstances example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — `ecs20140526` client, generated request/response, `WithOptions` (04/2026).
- [Java SDK V2.0: Credential management](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default chain, STS/RAM roles, credential reuse/caching (06/2026).

### 26.2. Java Async SDK and Classic Java SDK V1

- [Java asynchronous SDK: Configure Retry Policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — `AsyncClient`, `RetryPolicy`, FullJitter, HTTP status 408/429/5xx (06/2026).
- [Java async SDK: Timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration) — `RequestConfiguration`, client and HTTP transport timeouts (06/2026).
- [Java async SDK: Manage credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials) — providers/roles and secure auth (06/2026).
- [Java SDK V1.0: Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1) — classic `RetryPolicy`, EqualJitter, retry conditions.
- [Java SDK V1.0: Advanced throttling backoff](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy) — server quota cycle, `enableAliyunThrottlingControl`, limitations (09/2026).
- [Java SDK V1.0: Credential management](https://www.alibabacloud.com/help/en/sdk/developer-reference/credentials) — support from `aliyun-java-sdk-core` 4.7.3+ for specific credential methods (09/2026).

### 26.3. OpenAPI Quotas, Errors, Idempotency, and Diagnostics

- [OpenAPI: Throttling and quota management](https://www.alibabacloud.com/help/en/openapi/throttling-and-quota-management) — API rate limits and Quota Center (06/2026).
- [OpenAPI: Troubleshooting](https://www.alibabacloud.com/help/en/openapi/troubleshooting) — error `Code`, `Recommend`, and diagnostics (06/2026).
- [OpenAPI: Get RequestId and diagnose errors](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — `RequestId` and ActionTrail (08/2026).
- [ECS: Ensure idempotence with ClientToken](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — max 64 ASCII token, same spec, mismatch, and signing nonce (04/2026).
- [CloudMonitor: Handle query API throttling](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/support/how-do-i-handle-the-query-api-throttling-problem) — `Throttling.User`, API-specific QPS, and quota usage (06/2026).
- [SMQ: Throttling policy](https://www.alibabacloud.com/help/en/mns/developer-reference/flow-limiting-policy) — 429 and backoff policy for messaging APIs (2026).

### 26.4. Foundational Algorithm References

- [AWS Architecture Blog — Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/) — comparing full/equal/decorrelated jitter and herd effects; general algorithmic background, **not Alibaba Cloud SDK default config**.
- [HTTP Semantics — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after) — `Retry-After` semantics under the HTTP specification, applicable **when returned by the server**.

**Conclusion:** Exponential backoff and jitter prevent clients from retrying in lockstep after transient faults, but they only work safely alongside **error classification, idempotency, quota awareness, bounded attempts, total deadlines, rate limiters, tracing, and cost controls**. For Alibaba Cloud Java, **identify the SDK line first**: V2 sync uses `RuntimeOptions` with retries disabled by default; Java async uses `RetryPolicy` with full jitter; classic V1 uses EqualJitter and its own throttling backoff. For APIs that create or modify resources, prioritize **stable `ClientToken` values and reconciliation** over hammering retries. A strong retry strategy does more than raise success rates—it protects **resource correctness, user latency, and operational budgets**.
