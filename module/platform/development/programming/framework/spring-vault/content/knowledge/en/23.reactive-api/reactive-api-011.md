# Controlling Concurrent Requests to Vault

## 1. Problem Statement: Reactive Does Not Mean Unlimited Requests

In **SPRING_VAULT**, a Java application uses HashiCorp Vault to fetch KV secrets, authenticate via workload identity, call Transit encryption, issue PKI certificates, or obtain leased database credentials. With Spring WebFlux, `ReactiveVaultTemplate` returns `Mono` or `Flux` without forcing threads to block waiting on HTTP responses. That saves threads, **yet it also makes firing thousands of simultaneous requests effortlessly easy** if left unconstrained.

For example, a batch processing 2,000 orders calls `transit/encrypt/orders` for each order. Using an unbounded `Flux.flatMap(...)` across multiple replicas can launch hundreds or thousands of concurrent HTTP requests toward Vault. Latency, connection queues, timeout rates, and retries can spike sharply; Vault itself must validate tokens, enforce policies, and perform cryptographic work for every request.

This lesson aims to design a **concurrency budget** suited to a reactive service: protecting Vault while keeping the application responsive and preventing secret leaks in logs. After this lesson, you will be able to:

- Distinguish limits on **in-flight requests**, **requests per second**, **HTTP connections**, and **queue depth**.
- Use `flatMap(..., concurrency)` or `concatMap` in Project Reactor to bound fan-out.
- Build an **instance-wide shared bulkhead**, avoiding the mistake of confusing a single-`Flux` cap with a service-wide cap.
- Configure timeouts, backoff retries, connection pools, and overload responses.
- Measure and load-test with `ReactiveVaultOperations`, multiple replicas, token renewals, and different secrets engines.

> **Scope:** Snippets illustrate Reactor and Spring Vault's reactive API; mount names `secret`, `transit`, `pki`, and `database` are examples. Numbers like 8, 16, or 32 are **hypothetical test thresholds**, not default limits or fixed Vault recommendations.

## 2. Which Layers Does Every Vault Request Traverse?

```mermaid
flowchart LR
    A[WebFlux request or batch job] --> B[Reactor publisher]
    B --> C[Concurrency limiter / bulkhead]
    C --> D[ReactiveVaultOperations]
    D --> E[ReactiveSessionManager]
    E --> F[ReactiveVaultClient / WebClient]
    F --> G[HTTP connection pool]
    G --> H[Vault auth, ACL, and secrets engine]
    H --> I[KV / Transit / PKI / Database]
```

`ReactiveVaultOperations` is the interface implemented by `ReactiveVaultTemplate`. APIs such as `read(path)`, `write(path, body)`, `opsForTransit(...)`, and `opsForKeyValue(...)` return publishers composable with Reactor. A `Mono` typically **sends no request until subscribed**. If every business HTTP request creates a new subscription, each subscription can fire its own Vault request unless an appropriate caching/coordination layer is used.

| Component | Control scope | Common misconception |
| --- | --- | --- |
| `Flux.flatMap(mapper, concurrency)` | Number of **concurrently subscribed inner publishers** within **one subscription** of that Flux. | Does not automatically cap total requests across all HTTP requests and replicas. |
| Application bulkhead/semaphore | Number of active Vault operations **within one JVM** if all call paths route through it. | Does not limit callers that bypass the shared bulkhead. |
| HTTP connection pool | Available TCP/HTTP connections and pending acquisition queue. | Connection count does not always equal active requests, especially with multiplexing or queuing. |
| Rate limiter | Requests allowed to start per time window. | `8` concurrent requests does not mean at most `8` requests/second. |
| Vault quotas / rate limiting | Limits enforced by Vault administrators across configured scopes. | Applications should not rely solely on server rejections to self-throttle. |

**Reactive backpressure** regulates item consumption between publisher and subscriber; it does not understand Vault server capacity. A `flatMap` subscribed with too high a cap can still cause an HTTP storm. Conversely, a slow non-blocking operation still occupies a slot in the concurrency budget until it completes, times out, or cancels.

## 3. Building a Concurrency Budget from Traffic and Latency

When a Vault request averages `L` seconds of latency and the app sends an average of `R` requests/second, average in-flight requests approximate `R × L` in steady state. This is a practical application of **Little's Law**, not a formula guaranteeing Vault capacity.

Suppose each instance emits 100 Vault requests/second with 0.08s average latency; average in-flight requests sit near `8`. However, p95/p99 latency can be much higher; with retries, queues, and multiple tenants, peak concurrency rises even further. Therefore, **load-test** rather than treating steady-state averages as final limits.

An initial budgeting approach:

1. Measure Vault requests/second by API type: KV read, Transit encrypt/decrypt, PKI issue, database creds, token login/renew.
2. Measure average and p95/p99 latency, error rates, connection acquire times, Vault processing times, and active replica counts.
3. Pick a conservative **per-instance test limit**, e.g., 8 in-flight requests for Transit tasks; adjust up or down after load testing against staging Vault.
4. Calculate scaling impact: if 6 replicas each cap at 8, that group alone can reach **48 in-flight requests** to Vault, excluding other jobs and shared systems.
5. Reserve budget for critical tasks such as login/renewal, dynamic credential rotation, and health checks; if batch encryption consumes every slot, token refreshes may stall.

| Workload group | Operational priority | Control strategy |
| --- | --- | --- |
| Token login/renewal | Critical so other calls stay authenticated. | Use a session manager that reuses tokens; avoid creating a new client/session per request. |
| Standard KV reads | Often eligible for caching if data and policies allow. | Bound fan-out; consider caching with proper TTL/rotation. |
| Transit encryption/decryption | Can consume Vault CPU and burst from batches. | Dedicated bulkhead and batching aligned with actual API; no blind retries. |
| PKI issue/sign | Side-effecting: issues certificates, audit entries, and resources. | Strict limits; verify idempotency before retrying. |
| Dynamic database credentials | Each read can mint a new user/lease. | Never fan out unboundedly; coordinate lease lifecycle and cleanup. |

One option is maintaining **two separate budgets**: one for high-volume business traffic and one for session/secret lifecycle maintenance. Tasks do not necessarily have to share one connection pool or semaphore; verify your `ReactiveVaultClient` and Spring Cloud Vault configuration to ensure calls actually pass through the intended limits.

## 4. Limiting Fan-Out with `flatMap` in Reactor

### 4.1. Example Reading Multiple Vault Paths

`ReactiveVaultOperations.read(String)` returns `Mono<VaultResponse>`; the result can be empty if the path does not exist. The snippet below caps each batch subscription at **8 concurrent inner publishers**:

```java
import java.time.Duration;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class BoundedVaultReader {

    private static final int MAX_CONCURRENCY = 8;
    private final ReactiveVaultOperations vault;

    public BoundedVaultReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Flux<SecretResult> readAll(List<String> paths) {
        return Flux.fromIterable(paths)
            .flatMap(path -> vault.read(path)
                .switchIfEmpty(Mono.error(
                    new IllegalStateException("Vault path not found: " + path)))
                .timeout(Duration.ofSeconds(4))
                .map(response -> new SecretResult(path, response)),
                MAX_CONCURRENCY);
    }

    public record SecretResult(String path, VaultResponse response) { }
}
```

**Important:** loaded paths must be server-controlled. Never concatenate arbitrary user-supplied URIs into `vault.read(...)`: Spring Vault docs warn `ReactiveVaultTemplate` can accept absolute URIs and still attach authentication headers; validate/sanitize paths so Vault tokens are never sent to unintended endpoints. The sample above illustrates load bounding, not a public API for returning raw secrets to clients.

When running a batch, `MAX_CONCURRENCY=8` means within **one subscription**, Reactor will subscribe to at most eight `Mono`s produced by the mapper at any instant. Whether the list has 10 or 10,000 paths, it will not launch 10,000 active requests at once. If two callers invoke `readAll(paths)` and subscribe independently, each stream can hold 8 active requests, **16 total**. With 10 concurrent HTTP business requests, the total rises further—which is why an instance-wide limiter in the next section is necessary.

### 4.2. Choosing Operators by Business Requirement

| Operator | Behavior to know | When to use |
| --- | --- | --- |
| `concatMap(mapper)` | Subscribes to one inner task at a time and preserves order. | Order-dependent operations, such as updating metadata before re-reading. |
| `flatMap(mapper, concurrency)` | Runs up to `concurrency` inner publishers; results may arrive out of input order. | Reading independent KV paths or parallelizable Transit calls. |
| `flatMapSequential(mapper, concurrency)` | Concurrent execution while **emitting results in input order**; may buffer early completions. | Need ordered outputs while keeping concurrent I/O. |
| `parallel()` / `runOn(...)` | Uses parallel rails/schedulers for CPU-bound parallel work. | Not the default way to bound HTTP calls to Vault; adds scheduling overhead. |

**Never call `.block()` inside a WebFlux handler** to "wait for all eight results". Blocking the Netty event-loop degrades throughput even when Reactor limits Vault concurrency to eight. Return `Flux`/`Mono` or compose further inside the pipeline.

## 5. Instance-Wide Limiting via a Shared Bulkhead

In a WebFlux API, every user request creates its own subscription. To ensure a single instance never sends more than N concurrent Vault requests through a unified gateway, build **one singleton service** tracking permits and route all relevant calls through it.

The example below uses non-blocking `Semaphore.tryAcquire()` with `Mono.using(...)` to **release permits on completion, error, or cancellation**:

```java
import java.time.Duration;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

@Component
public class VaultReadBulkhead {

    private final ReactiveVaultOperations vault;
    private final Semaphore permits = new Semaphore(12);

    public VaultReadBulkhead(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<VaultResponse> read(String trustedPath) {
        return Mono.using(
            () -> {
                if (!permits.tryAcquire()) {
                    throw new RejectedExecutionException("Vault bulkhead saturated");
                }
                return Boolean.TRUE;
            },
            acquired -> vault.read(trustedPath)
                .timeout(Duration.ofSeconds(4)),
            acquired -> permits.release()
        );
    }
}
```

`Mono.using` defers permit acquisition until subscription and guarantees cleanup when the publisher terminates; a rejected request when permits are exhausted is never sent to Vault. **This is a fail-fast bulkhead, not a queue.** The HTTP layer can map internal overload exceptions to `503 Service Unavailable` or `429 Too Many Requests` per contract with appropriate retry hints, without leaking internal messages or Vault secrets to clients.

Limitations of this example:

- Protects only callers of `VaultReadBulkhead.read(...)`; code calling `vault.read(...)`, Transit, or PKI directly will **bypass** this semaphore. For a shared budget across operation types, design an abstraction accepting `Supplier<Mono<T>>` and route all Vault calls through it.
- The semaphore lives inside a single JVM. With six replicas each holding 12 permits, the system can still issue **72 concurrent calls**. Combine with Vault quotas, per-replica budgets, or distributed coordination if a global cap is needed.
- `tryAcquire()` is non-blocking; **never** replace it with `acquire()` on a WebFlux event-loop because it will block threads. Do not perform blocking signing or file reads inside callbacks either.
- A timeout releases the permit on the Java side, yet the dispatched request may still run inside Vault or its secrets engine; cancellation does not guarantee rollback. Be especially careful with PKI issuance, dynamic database credentials, and writes.
- Releasing a permit after the publisher finishes does not close the TCP socket; the HTTP client maintains its own connection pool for reuse.

In production you can adopt a Reactor-compatible resilience library's bulkhead/rate limiter instead of managing raw semaphores. Whichever library you pick, test cleanup across success/error/cancel and fairness across tenants so one heavy batch tenant cannot starve critical requests.

## 6. Backpressure, Bounded Queues, and Overload Policies

In-flight limits are a first line of defense, not sufficient alone. If upstream keeps generating unbounded requests, queued tasks accumulate in memory and drive latency up until responses expire before even leaving the app.

A practical view:

```text
Request source (HTTP / batch / message queue)
    → admission control and rate limit
    → BOUNDED queue (if needed)
    → in-flight bulkhead
    → HTTP client pool
    → Vault
```

| When capacity is exceeded | Strategy | Trade-off |
| --- | --- | --- |
| Low-latency API | **Fail fast** when permits run out; tell clients to retry later. | Protects latency and memory; clients must handle overload properly. |
| Non-realtime batch | Bounded queue with deadlines and load caps. | Adds controlled latency; full-queue behavior must be explicit. |
| Message broker | Limit consumer/prefetch and pause/resume consumption. | Suits background work; requires ack, retry, and idempotency design. |
| Cacheable KV reads | Time-bounded cache, version/invalidation, or controlled refresh. | Cuts Vault traffic, but requires managing staleness, tokens, and rotation. |
| Multi-tenant system | Per-tenant or per-operation quotas/bulkheads. | Prevents noisy neighbors from starving other workloads. |

Avoid unbounded `onBackpressureBuffer()` because it shifts load problems from Vault into JVM heap. Even bounded buffers require an **overflow policy**, timeouts, and queue-depth metrics. In an error pipeline, using `onErrorResume(e -> Mono.empty())` to hide overload can trick business logic into treating an outage as "missing secret" or proceeding without credentials—which is unsafe.

**Rate limiters** and **bulkheads** differ: a rate limiter caps request initiation rate (e.g., 50 requests/second), whereas a bulkhead caps concurrent unfinished requests (e.g., 12 in-flight). If latency jumps 10x, the same request rate produces 10x more in-flight work, so the two mechanisms are often paired. Conversely, a cap of 12 in-flight requests can still generate hundreds of requests/second if each completes quickly.

## 7. Connection Pools and HTTP Timeouts in Reactor Netty

`ReactiveVaultTemplate` sits atop reactive HTTP infrastructure; with Reactor Netty, `ConnectionProvider` exposes `maxConnections`, `pendingAcquireMaxCount`, and `pendingAcquireTimeout`. These bound network connections and acquisition wait times, **not** replacing business-layer in-flight limits.

Example configuring a `WebClient` with Reactor Netty:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("vault-http")
    .maxConnections(16)
    .pendingAcquireMaxCount(32)
    .pendingAcquireTimeout(Duration.ofSeconds(2))
    .build();

HttpClient httpClient = HttpClient.create(provider)
    .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .build();
```

**This is only an illustrative `WebClient` setup.** It **does not automatically replace the HTTP client** auto-configured by Spring Vault/Spring Cloud Vault. If instantiating `ReactiveVaultClient` yourself, wire the configured `WebClient` into the exact API/bean for your library version; verify SSL truststore, Vault URI, and authentication. Never use a "trust all certificates" TLS setting to bypass test errors or boost performance.

| Parameter | What it limits | When misconfigured |
| --- | --- | --- |
| `maxConnections` | Maximum pooled connections to the endpoint. | Too small causes queuing; too large causes connection storms and Vault load. |
| `pendingAcquireMaxCount` | Tasks allowed to wait for a connection. | Unbounded builds memory backlogs; too low rejects valid short bursts. |
| `pendingAcquireTimeout` | Max wait for an available connection. | Too high prolongs tail latency; too low fails brief bursts. |
| `responseTimeout` | HTTP client wait limit for responses. | Must account for real secrets engine and network latency. |
| Reactor `timeout(...)` | Deadline for a publisher or pipeline segment. | Blind to root cause of slowness; cancellation may occur after server receipt. |

Tune based on metrics: **active connections**, **pending acquisitions**, **acquire time**, **response latency**, timeout counts, and memory. Do not set `maxConnections=1000` just to eliminate acquire timeouts; that pushes overload onto Vault and worsens network timeouts.

## 8. Retries, 429, and Error Handling by API Semantics

Vault may reject requests due to policies, quotas/rate limits, or resource constraints; networks can also time out. **Do not apply one retry policy to every API.** Uncontrolled retries multiply request volume when Vault is stressed, triggering a *retry storm*.

| Operation / error type | Handling approach |
| --- | --- |
| KV read failing from connection timeout or transient HTTP error | Finite retries with exponential backoff, jitter, and overall deadline; verify client error mapping. |
| Vault rate-limit response, e.g., HTTP `429` under quotas | Honor `Retry-After` if present and appropriate; slow down rather than having all replicas retry in lockstep. |
| HTTP `403` due to missing ACL | Fix the policy/role; retrying with the same credential rarely helps. |
| Workload login rejected due to invalid credentials | Investigate token/JWT/SecretID rather than retrying blindly. |
| `database/creds/<role>` creating new credentials | Each retry can mint an **extra lease/user** if the prior request succeeded before its response was lost; handle uncertainty and cleanup. |
| PKI issue or secret writes | Side-effecting; risks issuing duplicate certificates/versions or conflicts; retry only with explicit idempotency design. |
| Transit encryption | Classify transport/ACL errors and understand ciphertext security requirements before retrying; never assume repeated calls yield identical results. |

For **reads safe to retry**, Reactor provides `Retry.backoff(...)` and `jitter(...)`. Structural example:

```java
// isTransientVaultFailure is a project-defined Predicate<Throwable>,
// based on HTTP status, exception type, and operation policy.
Mono<VaultResponse> readWithBoundedRetry(String trustedPath) {
    return bulkhead.read(trustedPath)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(isTransientVaultFailure));
}
```

In this snippet, `bulkhead`, `isTransientVaultFailure`, and `Retry` imports/beans must be supplied by a real service; this is a **composition pattern**, not a standalone class. Each retry re-subscribes to `bulkhead.read(...)` and must **re-acquire a permit**; never hold a permit across backoff sleep intervals. Never immediately retry internal overload `RejectedExecutionException`s, as that creates internal request loops.

Design layered timeouts: connection acquisition timeout, HTTP response timeout, single-Vault-call deadline, and outer business-request deadline. If two retries each allow a four-second timeout, actual elapsed time exceeds four seconds; place an **overall deadline** on the outer pipeline aligned with your SLO. When a client cancels after a timeout, the server may have already executed PKI issuance or dynamic secret creation; evaluate side effects before retrying.

## 9. Tokens/Sessions and Concurrent Login Impact

Every KV/Transit/PKI request requires a Vault client token. In the reactive model, `ReactiveSessionManager` manages token issuance from compatible auth mechanisms; **reusing a single `ReactiveVaultTemplate` and session manager** avoids creating a new session per HTTP request. Spring Vault documentation notes `ReactiveVaultTemplate` is thread-safe and reusable.

Scenarios requiring dedicated testing:

- **Cold start:** many requests arrive before the first token is obtained. Verify the app does not fire excessive logins to `auth/approle/login`, Kubernetes auth, or cloud auth.
- **Token near TTL:** a burst of concurrent requests may fail together if re-login/renewal lags; observe actual session manager behavior in your running version.
- **Limited-use AppRole SecretID:** creating a `ClientAuthentication`/session manager per request can exhaust SecretID uses and break subsequent logins.
- **Cloud identity:** AWS/Azure/GCP may call metadata services or SDKs. Outside `WebClient`, blocking calls may still lurk; measure identity acquisition latency separately.
- **Dynamic secret leases:** issuing many concurrent `database/creds/...` calls creates many database users and leases, which higher concurrency cannot fix.

If sessions need login/renewal priority, separate maintenance traffic from the business bulkhead or reserve a small budget for critical housekeeping. Never build an unbounded `.cache()` around tokens because tokens have TTLs, revocation, and policy constraints; prefer a lifecycle-aware session manager matching your Spring Vault/Spring Cloud Vault version.

**Separate three phases when diagnosing errors:** (1) fetching workload identity and logging in for a token; (2) renewing/re-logging in as the token nears expiry; (3) using the token on a secrets engine. A `403` on `transit/encrypt/...` can be a missing ACL even though login succeeded. Use separate metrics and handlers for each group rather than collapsing everything into `vault_down`.

## 10. Observing Concurrency and Serving Capacity

The system should collect at least four metric groups:

| Metric group | Example measurements | Questions answered |
| --- | --- | --- |
| Admission & bulkhead | `vault_inflight`, `vault_bulkhead_rejected_total`, queue depth. | How many requests are running and how many were rejected? |
| HTTP client | Active/idle connections, pending acquire, acquire timeout, HTTP latency. | Is the bottleneck the HTTP pool or slow Vault processing? |
| Vault API | Success/error rates by **group** (KV/Transit/PKI/Auth), status, p95/p99 latency. | Which secrets engine drives load; are there quota or ACL errors? |
| Session & leases | Token renew/re-login counts, secret lease renew/rotation, credential errors. | During bursts, are session-maintenance tasks starved? |

The metric names above are **design suggestions**, not metrics guaranteed out of the box by Spring Vault. When enabling Micrometer for Reactor Netty or Spring Boot Actuator, verify metric/tag names for your version and keep sensitive endpoints private.

Never log `VaultToken`, SecretIDs, JWTs, database passwords, signed AWS requests, KV contents, or ciphertexts. To group traffic, label by engine/operation type (`kv-read`, `transit-encrypt`) rather than **full secret paths** that could leak customer names or internal structure. Log `request_id`, timestamps, and HTTP statuses per logging policy; avoid using `lease_id` or token accessors as high-cardinality metric labels.

### Interpreting Overload Symptoms

| Observation | Likely area to investigate |
| --- | --- |
| Active connections maxed, pending acquires rising | Pool too small for traffic or Vault responding slowly; review request budgets too. |
| Bulkhead rejections rising while HTTP latency stays healthy | Admission control is shedding bursts; tune capacity, queuing, and SLAs. |
| HTTP `429`/throttling from Vault | Quota/rate limiter active; reduce request rate and retry with backoff. |
| p99 rising without higher RPS | Heavy operations (Transit/PKI), GC, network, auth/session, or slow backend engines. |
| Login errors spiking with traffic bursts | Concurrent token refreshes, slow identity provider, or exhausted credentials/uses. |
| Database users/leases growing over time | `database/creds` called too often or missing cleanup/rotation. |

To pick safe thresholds, step concurrency up from low to high while recording throughput, error rates, and p95/p99 latency. A good threshold is not where Vault starts rejecting requests, but where the application retains **headroom** for token/lease maintenance and shared Vault workloads.

## 11. Unit Testing: Proving `flatMap` Concurrency Bounds

In pure Reactor unit tests, simulate a slow inner publisher and measure concurrent subscriptions without needing a live Vault:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class FluxConcurrencyTest {

    @Test
    void doesNotSubscribeMoreThanEightInnerPublishers() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Mono<Void> workload = Flux.range(1, 50)
            .flatMap(index -> Mono.defer(() -> {
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                return Mono.delay(Duration.ofMillis(50))
                    .doFinally(signal -> active.decrementAndGet());
            }), 8)
            .then();

        StepVerifier.create(workload).verifyComplete();
        assertTrue(peak.get() <= 8);
        assertTrue(peak.get() > 1);
    }
}
```

This test verifies **single-subscription fan-out**, not JVM-wide concurrency. Add tests sending multiple concurrent subscriptions into the same `VaultReadBulkhead`, verifying actual permits stay within limits and **never leak after cancellation, timeout, or error**. In a cancellation test, send a `Mono.never()` through the bulkhead, cancel the subscription, and verify a subsequent request can still acquire a permit.

`StepVerifier.withVirtualTime(...)` helps test timeouts/retries/backoffs driven by Reactor schedulers, yet **cannot control a real Vault server's clock** or response latency. To catch races under multi-user concurrency, combine unit tests with real parallel load integration tests.

## 12. Integration Testing: Vault, WebFlux, and Multiple Replicas

A test environment should include an isolated Vault, least-privilege auth roles/policies, a Spring WebFlux service, in-flight metrics, and matching KV/Transit/PKI or database scenarios. Testcontainers can boot Vault for integration tests, though you must still configure auth mounts, secret engines, and policies—dev-mode containers do not create lesson roles automatically.

| Scenario | How to test | Expectation |
| --- | --- | --- |
| 200 KV reads via one Flux | Set `flatMap(..., 8)` and track active requests. | Peak for **one subscription** never exceeds 8; all results arrive when healthy. |
| Multiple concurrent HTTP requests | 20 clients hit the Vault-reading endpoint with a 12-permit bulkhead. | Instance in-flight never exceeds 12; excess receives controlled overload response. |
| Client cancellation | Cancel request while Vault is slow; inspect permit metrics. | Permits are released without leaking or blocking the event-loop. |
| Full connection pool | Lower `maxConnections` with bounded pending acquire. | No unbounded queue; timeouts/throttling are observed in metrics. |
| Vault briefly slow or rate-limited | Fault injection or quotas in test environment. | Retries apply only to eligible transient failures without retry storms. |
| Token expires during burst | Short test token TTL; fire burst around renew/re-login window. | Session recovers token per config without login storms or swallowed auth errors. |
| Transit/PKI under load | Send workload near test limits. | Each group honors its budget and error/retry rules; no duplicate issuance from retries. |
| Dynamic credentials | Concurrent calls to `database/creds/<role>` with rotation. | Reasonable lease/user counts, cleanup when needed, no expired credentials used. |
| Scale from 1 to 6 replicas | Keep per-replica budget while raising total load. | Track aggregate in-flight, Vault p99, and quotas; adjust budgets as replicas grow. |
| Sustained load (soak) | Run multiple token/lease cycles under steady traffic. | Memory, queues, connections, lease counts, and error rates remain stable. |

**Pass criteria must rely on measured metrics**, not merely seeing HTTP `200`. For example, a scenario capped at concurrency 12 must verify peak in-flight inside the app; looking only at HTTP connections at Vault does not prove the semaphore worked. For side-effecting calls, record business IDs and confirm no duplicate certificates or leases were created when requests timed out and retried.

Request limits do not replace Vault ACLs: if a token lacks `read secret/data/...` or `update transit/encrypt/...`, the service still fails even at concurrency 1. Integration tests should distinguish **authorization**, **authentication**, **HTTP transport**, **throttling**, and **business data** errors.

## 13. Case Study: Capped at 8 Yet Vault Still Overloaded

Operations deploys WebFlux `orders-api` across **5 replicas**, each exposing an endpoint processing batches of 100 orders. The code uses:

```java
return Flux.fromIterable(orders)
    .flatMap(order -> transitEncrypt(order), 8);
```

Each replica receives 10 concurrent batch HTTP requests. Developers concluded "only 8 requests hit Vault at a time", yet during rollout Vault latency spiked sharply.

**Analysis:**

1. The `8` cap limits **each batch subscription individually**. One replica running 10 concurrent batches can launch up to **80 active inner operations** without a shared bulkhead.
2. Across five replicas simultaneously, this batch group alone can reach **400 active operations**, excluding logins, KV, and PKI. That is the **theoretical fan-out ceiling**, not necessarily observed steady-state traffic.
3. If each replica's connection pool allows only 16 connections, remaining tasks queue waiting for connections. That caps TCP connections while still creating backlogs and inflating response latency.
4. Adding a **singleton bulkhead** per replica—say 12 permits—lowers the active ceiling for that group to **60 across all five replicas** if every path honors it. That still is not a cluster-wide Vault limit if other services also call Vault.
5. Apply rate limiting/admission control matched to demand and protect token/lease maintenance; reduce call volume via caching or batch APIs where appropriate before raising concurrency.

**Self-check question:** If Vault times out after issuing database credentials, can you retry immediately and be sure no extra user is created? **No.** The first request may have completed on the server while its reply was lost. Verify semantics/idempotency and cleanup mechanisms before retrying.

**Question:** Does using `Schedulers.boundedElastic()` automatically cap HTTP requests to Vault? **No.** A scheduler assigns tasks to threads; subscription concurrency, rate limits, and HTTP connection pools are separate mechanisms.

**Question:** Does measuring a peak of `8` in a unit test guarantee a peak of `8` in production with 20 parallel HTTP requests? **No.** Each subscription has its own cap; an instance-wide or group-wide bulkhead and real measurements are required.

## 14. Implementation Principles and References

- **Start with a measured budget:** observe RPS, latency, and p99 on Vault, then pick concurrency per operation type and replica count.
- **Limit early in the pipeline:** use `flatMap(..., concurrency)` to curb fan-out, and a shared bulkhead to protect the entire service.
- **Use bounded queues and explicit overload policies:** never turn an unbounded buffer into an endless holding tank for requests.
- **Right-size the HTTP pool, do not inflate it:** configure connection counts, pending acquires, and timeouts sensibly; measure connection wait times too.
- **Retry selectively:** apply finite retries only to eligible operations/errors with backoff, jitter, and an overall deadline; never retry missing ACLs or bad tokens/SecretIDs endlessly.
- **Protect sessions and leases:** do not re-login per request; avoid minting redundant dynamic secrets or PKI certificates during bursts.
- **Verify under real load:** test per-subscription caps, JVM-wide caps, multiple replicas, cancellation, timeouts, and token re-login; keep secrets out of logs and metrics.

Official documentation to check for your version:

- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html): `ReactiveVaultTemplate`, `ReactiveVaultOperations`, sessions, and request paths.
- [`ReactiveVaultOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html): `Mono<VaultResponse> read(String)` and reactive APIs.
- [Project Reactor — Flux Javadoc](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `flatMap`, `flatMapSequential`, `concatMap`, and concurrency parameters.
- [Reactor Netty — Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html): configuring pools, pending acquires, timeouts, and metrics.
- [HashiCorp Vault — Rate Limit Quotas](https://developer.hashicorp.com/vault/docs/enterprise/quotas): server-side Vault limits and overload rejection behavior.

In **SPRING_VAULT**, the goal is not creating as many `Mono`s as possible, but **ensuring total in-flight requests match Vault capacity and workload SLAs**. Combining Reactor concurrency, bulkheads, HTTP pools, rate limiting, timeouts/retries, and token/lease lifecycle management lets Java applications use KV, Transit, PKI, and dynamic secrets safely without pushing overload from WebFlux onto HashiCorp Vault.
