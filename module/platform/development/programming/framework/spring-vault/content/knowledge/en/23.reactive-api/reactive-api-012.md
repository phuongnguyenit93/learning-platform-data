# Avoiding Blocking Operations in Non-Blocking Pipelines

## 1. Context and Objectives

In the **Reactive API** chapter of the **Spring Vault** module, a Java application can use `ReactiveVaultTemplate` to talk to HashiCorp Vault without holding a thread waiting on the network for each request. The app can authenticate via workload identity, read KV secrets, call Transit encryption, or access other APIs under its Vault token and ACLs.

Typical scenario: `orders-api` runs Spring WebFlux, handles many HTTP requests, and needs to read a feature flag from **KV v2** before processing. The team wrote a controller returning `Mono<String>`, yet inside it called synchronous `VaultTemplate.read(...)`. When Vault responds slowly, event-loop threads get stalled; even unrelated requests experience rising latency.

**Core point:** a method returning `Mono` or `Flux` **does not automatically become non-blocking**. What matters is *where and when the work executes and whether it holds a thread waiting on I/O*.

After this lesson, you will be able to:

1. Distinguish synchronous `VaultTemplate` from `ReactiveVaultOperations` / `ReactiveVaultTemplate`.
2. Spot blocking operations commonly hidden inside `map`, `flatMap`, `Mono.just`, `Mono.defer`, and controllers.
3. Design a genuinely reactive KV v2 access path without calling `block()` on the event loop.
4. Use `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` **only when forced** to integrate a synchronous library.
5. Control concurrency, timeouts, and retries, protect Vault tokens, and test performance/errors with Reactor.
6. Explain the connection to reactive authentication, token lifecycles, and the KV, Transit, and PKI secrets engines.

## 2. Why Is Blocking the Event Loop Dangerous?

In typical WebFlux architectures on Reactor Netty, a small pool of **event-loop** threads handles connection events and runs non-blocking steps when data arrives. If a callback holds an event-loop thread waiting on I/O for a long period, all other connections assigned to that thread must wait too.

| Operation | Can block thread? | Recommended approach |
|---|---|---|
| `ReactiveVaultOperations.read(...)` | Reactive API returning `Mono`, using a non-blocking HTTP client | Keep the reactive chain; do lightweight transforms with `map` |
| `VaultTemplate.read(...)` | **Yes**, synchronous HTTP | Switch to reactive API; if impossible, offload to an appropriate scheduler |
| Traditional JDBC / `JdbcTemplate` | **Yes** | Prefer reactive clients when available; if JDBC is required, isolate blocking calls |
| `Thread.sleep(...)` / `Future.get()` / `Mono.block()` | **Yes** | Never call on a reactive request path |
| Synchronous file / large keystore reads | Can block | Prepare outside requests or offload only when truly necessary |
| Small `Map` transforms, checking one field | Usually non-blocking | Use `map` in the reactive pipeline |
| Heavy CPU encryption or synchronous signing | Can hog CPU for long durations | Evaluate scheduling carefully; `boundedElastic` targets blocking I/O, not general CPU-heavy work |

**Impact example:** if Vault takes two seconds to reply, a synchronous call on the event loop stalls that thread for two seconds. Reactor operators do not make that call non-blocking just by wrapping it in a `Mono`.

### 2.1. Comparison Diagram

```mermaid
flowchart TD
    A["WebFlux receives HTTP request"] --> B{"Vault call path"}
    B --> C["Synchronous VaultTemplate.read"]
    B --> D["ReactiveVaultOperations.read -> Mono"]
    C --> E["Current thread waits on I/O"]
    E --> F["If on event loop: other requests are delayed"]
    D --> G["Non-blocking HTTP request"]
    G --> H["Event loop continues handling other events"]
    H --> I["Receive data, lightweight map, return HTTP response"]
```

When synchronous code is an unchangeable constraint, you can offload it onto a dedicated blocking scheduler. That is an **isolation measure**, not a transformation turning synchronous work into non-blocking I/O.

## 3. Which Spring Vault APIs Fit Reactive Flows?

Spring Vault provides two access styles:

| Component | Style | Characteristics |
|---|---|---|
| `VaultOperations` / `VaultTemplate` | Synchronous | Returns `VaultResponse` or direct results; caller waits for completion |
| `ReactiveVaultOperations` / `ReactiveVaultTemplate` | Reactive | `read` returns `Mono<VaultResponse>`, `list` returns `Flux<String>`, `write` returns `Mono<VaultResponse>` |
| `ReactiveSessionManager` / `VaultTokenSupplier` | Reactive token/session | Supplies tokens to requests with non-blocking lifecycle management |
| Reactor `Mono` and `Flux` | Processing chain containers | Non-blocking only if inner sources and callbacks are non-blocking |

`ReactiveVaultTemplate` integrates a `WebClient`-based HTTP client and lets `ReactiveVaultOperations` access KV, Transit, and Vault APIs. Per Spring Vault docs, it can be safely reused across threads once properly configured.

Example:

```java
Mono<VaultResponse> result =
        reactiveVaultOperations.read("kv-lab/data/orders/config");
```

`read(...)` builds a publisher describing the operation. Normally HTTP work happens upon **subscription**; therefore, return the publisher to WebFlux and let the framework drive subscription instead of calling `subscribe()` in a service and detaching the outcome from the HTTP request lifecycle.

**Distinguish the two KV v2 path styles:** the CLI uses `vault kv get -mount=kv-lab orders/config`, whereas the general `read("kv-lab/data/orders/config")` API uses the KV v2 REST path. Spring Vault also offers `opsForVersionedKeyValue("kv-lab")` for high-level KV v2 access; the example below uses `read` to show the raw payload structure clearly.

## 4. Right Example: Reading KV v2 and Returning to WebFlux

Suppose a test Vault has KV v2 mount `kv-lab`, secret `orders/config` holding `feature=enabled`, and the workload has `read` permission on `kv-lab/data/orders/config`.

The following service performs only lightweight transformations inside `map`:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

@Service
public class ReactiveFeatureService {

    private static final String PATH =
            "kv-lab/data/orders/config";

    private final ReactiveVaultOperations vault;

    public ReactiveFeatureService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> readFeature() {
        return vault.read(PATH)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Vault secret missing")))
                .map(ReactiveFeatureService::extractFeature);
    }

    private static String extractFeature(VaultResponse response) {
        if (response.getData() == null) {
            throw new IllegalStateException("Vault response has no data");
        }

        // KV v2: response.data.data holds the secret payload.
        Object raw = response.getData().get("data");
        if (!(raw instanceof Map<?, ?> payload)) {
            throw new IllegalStateException("Invalid KV v2 payload");
        }

        Object flag = payload.get("feature");
        if (!(flag instanceof String value)) {
            throw new IllegalStateException("Feature is missing");
        }
        return value;
    }
}
```

The WebFlux controller forwards the publisher without blocking:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/config")
public class ReactiveFeatureController {

    private final ReactiveFeatureService service;

    public ReactiveFeatureController(ReactiveFeatureService service) {
        this.service = service;
    }

    @GetMapping("/feature")
    public Mono<FeatureView> getFeature() {
        return service.readFeature().map(FeatureView::new);
    }

    public record FeatureView(String feature) {}
}
```

When WebFlux's HTTP subscriber triggers, Spring Vault retrieves the Vault token from the session and sends the request. Data extraction only inspects a small `Map`, without touching files, databases, or waiting on networks.

**Never return raw secret payloads over HTTP just for a demo.** The API above exposes only a **non-sensitive** feature flag. In real applications, classify secrets before use and never return database passwords, Transit keys, tokens, or certificate private keys to clients.

## 5. Anti-Patterns That Make "Reactive" Code Still Block

### 5.1. Wrapping a Synchronous Call in `Mono.just`

```java
// WRONG: VaultTemplate.read(...) runs immediately while creating the Mono.
public Mono<VaultResponse> bad(VaultTemplate blockingVault) {
    return Mono.just(
            blockingVault.read("kv-lab/data/orders/config"));
}
```

`Mono.just` requires an already-computed value. The `read` call runs **before** the publisher is created; if called on the event loop, the event loop blocks immediately.

### 5.2. Using `Mono.defer` Without Changing the Scheduler

```java
// STILL WRONG if the subscriber runs on the event loop.
public Mono<VaultResponse> alsoBad(VaultTemplate blockingVault) {
    return Mono.defer(() -> Mono.justOrEmpty(
            blockingVault.read("kv-lab/data/orders/config")));
}
```

`defer` postpones publisher creation until subscription, yet the callback still runs on the subscriber's thread by default. **Deferring execution time is not switching threads.**

### 5.3. Calling `block()` to Unwrap Results in WebFlux

```java
// WRONG: blocks the reactive processing thread itself.
public String wrong(ReactiveVaultOperations reactiveVault) {
    VaultResponse response =
            reactiveVault.read("kv-lab/data/orders/config").block();
    return response == null ? "missing" : "present";
}
```

`block()` turns an asynchronous operation into a synchronous wait. On threads Reactor marks as non-blocking, it can even throw an exception like "blocking is not supported". On other threads, it still ties up the thread while waiting.

Similarly, avoid `toFuture().get()`, `CountDownLatch.await()`, `Thread.sleep()`, or calling a synchronous SDK inside `map`/`flatMap`:

```java
// WRONG: synchronous JDBC inside a callback thread.
return reactiveVault.read(PATH)
        .map(response -> jdbcTemplate.queryForObject(
                "select count(*) from demo_table", Long.class));
```

`flatMap` also cannot eliminate blocking if the lambda inside calls a blocking API. A publisher returned by `flatMap` only helps when **the operations that publisher performs** are scheduled properly.

### 5.4. Calling `subscribe()` Manually and Returning a Detached Result

```java
// WRONG: HTTP request completes before Vault finishes;
// errors and cancellation leave the controller's pipeline.
public Mono<String> wrongFireAndForget(ReactiveVaultOperations vault) {
    vault.read("kv-lab/data/orders/config")
            .subscribe(response -> {
                // Do not store results into mutable shared state here.
            });
    return Mono.just("done");
}
```

In WebFlux, **return the publisher** rather than subscribing yourself to fetch data and returning a dummy result. Manual `subscribe()` fits only dedicated boundary components (such as event consumers with explicit lifecycle and error handling), not standard request/response handlers.

## 6. Last Resort: Offloading Synchronous APIs with `boundedElastic`

If a legacy library exposes only synchronous `VaultTemplate` or an SDK without reactive support, the proper bridge wraps each blocking call in a **cold** publisher subscribed on `Schedulers.boundedElastic()`:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public class LegacyVaultAdapter {

    private final VaultOperations blockingVault;

    public LegacyVaultAdapter(VaultOperations blockingVault) {
        this.blockingVault = blockingVault;
    }

    public Mono<VaultResponse> readViaBlockingApi() {
        return Mono.fromCallable(() ->
                        blockingVault.read("kv-lab/data/orders/config"))
                .subscribeOn(Schedulers.boundedElastic())
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Vault secret missing")));
    }
}
```

Why does this exact structure matter?

- `fromCallable` **defers** synchronous work until the publisher is subscribed.
- `subscribeOn(Schedulers.boundedElastic())` assigns the scheduler for subscribing to and executing that source.
- `boundedElastic` has bounded threads and queues suited for unavoidable **blocking I/O**.
- Downstream remains a `Mono`, so timeouts, error handling, and request cancellation compose cleanly in the reactive layer.

**Limitation:** the API inside `fromCallable` still **blocks a worker thread**. It does not save threads like a reactive HTTP client. Under heavy traffic or slow Vault responses, the `boundedElastic` queue can fill up and raise latency. Prefer **migrating to `ReactiveVaultOperations`** whenever code paths permit.

### 6.1. Pitfall Around `subscribeOn` Placement

```java
// WRONG: blocking call already ran before the publisher was built.
VaultResponse response = blockingVault.read(PATH);
Mono<VaultResponse> result =
        Mono.justOrEmpty(response)
                .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn` cannot retroactively move a call that already executed. Place blocking operations **inside** `fromCallable`, and place `subscribeOn` right next to that source for clarity.

`publishOn(Schedulers.boundedElastic())` shifts **downstream** operators to another scheduler, but cannot fix blocking calls executed **before `publishOn`**. For a blocking source, `fromCallable + subscribeOn` is clearer.

### 6.2. Do Not Overuse `boundedElastic`

Some workloads require different policies:

- **Heavy CPU mapping/crypto:** do not assume `boundedElastic` is the optimal pool; consider algorithmic improvements, concurrency caps, and a CPU-oriented scheduler when genuinely needed.
- **Thread-bound transactions / MDC / security contexts:** switching schedulers can break `ThreadLocal` assumptions. Use Reactor `Context` and compatible context propagation.
- **Timeouts when the SDK ignores interruption:** publisher `timeout()` stops waiting for the result, **not guaranteeing immediate termination** of underlying blocking I/O. Configure timeouts on the legacy HTTP client/SDK itself.

## 7. Concurrency Limits and Backpressure for Multiple Vault Calls

`Flux` and backpressure help regulate data flow, yet **do not mean unlimited parallel requests**. A loop firing many Vault HTTP requests simultaneously can overload auth/session handling, Vault, or the network.

Example fetching settings for an **internally controlled** list of regions without taking paths directly from user input:

```java
import java.util.List;

import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Flux;

public class RegionConfigReader {

    private final ReactiveVaultOperations vault;

    public RegionConfigReader(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Flux<VaultResponse> readEnabledRegions() {
        List<String> allowedRegions = List.of("asia", "eu", "us");

        return Flux.fromIterable(allowedRegions)
                .flatMap(region ->
                    vault.read("kv-lab/data/regions/"
                            + region + "/config"), 3);
    }
}
```

The `3` limits **`flatMap` concurrency** within this snippet, not system-wide traffic. When order matters, consider `concatMap` or `flatMapSequential`. For high request volumes, measure upstream rates, connection pools, timeouts, retries, and Vault quotas; never raise concurrency blindly just to speed up small tests.

**Never use `parallel()` to hide an uncontrolled synchronous call.** Adding CPU rails does not fix tasks blocked on I/O and does not replace request throttling.

## 8. Authentication and Token Lifecycles Must Also Be Reactive-Compatible

Spring Vault needs a Vault token for authenticated requests. With the reactive client:

- `VaultTokenSupplier` provides tokens under a reactive contract.
- `ReactiveSessionManager` holds the session and coordinates token acquisition.
- `ReactiveLifecycleAwareSessionManager` manages token lifecycle and renewal reactively.
- Workload authentication such as AppRole/Kubernetes/certificates must use the **reactive path**, never fetching tokens via synchronous `VaultTemplate` inside reactive requests.

`ReactiveVaultTemplate` does not make credential initialization from a **custom blocking source** non-blocking. For instance, a supplier reading SecretIDs from a slow synchronous file or legacy API can still block if run on the event loop; distribute credentials safely, cache/refresh sensibly, or isolate blocking sources cleanly when building auth flows.

**Do not re-login on every request** simply because the app is reactive. Sessions/tokens have their own TTLs, renewals, and ACLs; a token is reused until the session needs a new one. If a token is revoked or expires, distinguish authentication failures from secrets engine errors and ensure re-login does not trigger auth storms.

Distinguish:

| Lifecycle | Where handled | What to avoid |
|---|---|---|
| Vault token | Reactive session/token supplier | Blocking event loop to login/renew manually, logging `client_token` |
| Dynamic secret lease | Lease/engine mechanism and app lifecycle | Assuming `Mono` auto-renews or revokes leases |
| KV v2 static secret | KV read/write API | Confusing token TTL with secret leases, or logging secret contents |
| Transit | Reactive operations or session-bound WebClient | Putting synchronous SDK encryption/decryption into non-blocking callbacks |
| PKI | Endpoint API and token policy permissions | Dumping private keys or cert credentials into traces/logs |

`ReactiveVaultOperations.read(...)` returns a publisher, yet **secrets engine policies** (KV, Transit, PKI) remain independent: each endpoint may require its own token policies. Non-blocking does not reduce the need for TLS, authentication, and least privilege.

## 9. Timeouts, Retries, and Error Handling in Reactive Pipelines

A Vault request can fail due to TLS, Vault unavailability, invalid tokens, ACL 403, or missing secrets. A sound pipeline surfaces errors clearly rather than masking them with fake values.

```java
import java.time.Duration;

import reactor.core.publisher.Mono;

public Mono<String> readWithTimeout(ReactiveFeatureService service) {
    return service.readFeature()
            .timeout(Duration.ofSeconds(3))
            .onErrorMap(throwable ->
                new IllegalStateException(
                    "Vault configuration unavailable", throwable));
}
```

This snippet illustrates timeouts and error normalization, yet in real systems **never log root causes holding credentials or secret payloads** if the library embeds sensitive details in exceptions; pick safe error mapping.

### 9.1. Do Not Retry Every Error

Apply bounded retries only to **transient** failures such as network drops, timeouts, or certain 5xx responses. `403` errors from wrong policies, bad AppRole SecretIDs, forbidden paths, or broken TLS configs cannot be solved by repeated retries.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

// retryableVaultFailure is an application-defined Predicate<Throwable>
// checking classified root causes; NEVER retry configuration 403/4xx.
public <T> Mono<T> retryTransient(
        Mono<T> operation,
        java.util.function.Predicate<Throwable> retryableVaultFailure) {
    return operation.retryWhen(
            Retry.backoff(2, Duration.ofMillis(250))
                    .maxBackoff(Duration.ofSeconds(2))
                    .filter(retryableVaultFailure));
}
```

Verify **idempotency** before retrying writes or side-effecting calls. KV reads are usually safe; minting dynamic credentials, issuing PKI certificates, or rotating Transit keys may be unsafe to repeat depending on the endpoint. `timeout` and `retry` must never hide root causes or create request storms during Vault outages.

### 9.2. Cancellation and Guarantee Limits

When an HTTP client closes the connection, the subscription may be cancelled. With a reactive HTTP client, cancellation frees the processing chain; however, a blocking call offloaded to `boundedElastic` **can keep running** if the blocking library ignores thread interrupts. Therefore, enforce network timeouts, connection pool bounds, and cleanup in legacy services too.

## 10. Non-Blocking Testing with Reactor and WebFlux

### 10.1. Testing Service Behavior with StepVerifier

With a test Vault configured and `ReactiveFeatureService` registered as a bean:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveFeatureServiceIT {

    @Autowired
    ReactiveFeatureService service;

    @Test
    void readsEnabledFlag() {
        StepVerifier.create(service.readFeature())
                .expectNext("enabled")
                .verifyComplete();
    }
}
```

`StepVerifier.verifyComplete()` **waits for completion inside tests**—not a pattern to copy into request handlers. The test verifies emitted data and terminal signals, though on its own it **does not prove the absence of blocking** in the pipeline.

`reactor-test` provides `StepVerifier`. To prevent hanging tests when Vault is unreachable, set HTTP client timeouts and use appropriate time-bounded verification overloads.

### 10.2. Testing an Offloaded Adapter

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingBridgeTest {

    @Test
    void blockingBridgeRunsOutsideNonBlockingThread() {
        Mono<String> bridged = Mono.fromCallable(() -> {
                    // A synchronous API if needed is called here.
                    assertFalse(Schedulers.isInNonBlockingThread());
                    return "ok";
                })
                .subscribeOn(Schedulers.boundedElastic());

        StepVerifier.create(bridged)
                .expectNext("ok")
                .verifyComplete();
    }
}
```

This test verifies **scheduler selection** for a synchronous source rather than replacing load testing. You can add **BlockHound** in supported test environments to detect certain blocking calls on non-blocking threads. BlockHound must be installed matching JVM/Reactor compatibility requirements before runtime startup; do not treat it as detecting every possible form of blocking.

### 10.3. Recommended Test Matrix

| Code | Scenario | What to verify |
|---|---|---|
| R1 | Reactive KV read with valid token | Publisher completes and returns accurate non-sensitive data |
| R2 | Attempt `Mono.just(blockingVault.read(...))` on event-loop test | Demonstrates blocking occurs before publisher creation |
| R3 | `fromCallable + boundedElastic` bridge | Blocking call does not run on a non-blocking thread |
| R4 | `ReactiveVaultOperations.read(...)` returns 404 or empty | Never returns fake values; handles missing/errors explicitly |
| R5 | Workload lacks `read` ACL | Classifies 403 instead of retrying endlessly |
| R6 | Vault timeout or 5xx | Bounded timeout/retry; no request storms |
| R7 | High concurrent reads | Measure latency and request/pool counts; cap concurrency |
| R8 | Token expires and requires re-login | No blocking login on event loop; session recovers per policy |
| R9 | HTTP request cancelled | Observe cancellation and any remaining legacy tasks |
| R10 | Logs, traces, Java errors | Contain no Vault tokens, SecretIDs, raw secrets, or private keys |

## 11. Performance Pitfalls and Diagnostics

| Symptom | Likely cause | Fix |
|---|---|---|
| WebFlux slows down across the board when Vault lags | `VaultTemplate` or synchronous SDK running on event loop | Switch to reactive client or isolate with `boundedElastic` |
| Reactor throws error forbidding `block()` | `block` invoked on a non-blocking thread | Return `Mono` to framework; do not force synchronous unwrap |
| `Mono.defer` still shows high latency on event loop | Callback still executes synchronous I/O | Use reactive API or schedule blocking source properly |
| `boundedElastic` saturated | Too many synchronous calls hitting bounded queues/workers | Cap concurrency, reduce blocking, migrate to reactive client |
| Retries multiply logins/Vault API traffic | Retrying all errors, missing backoff, or auth per request | Bound retries, classify errors, use reactive session |
| Secret read works, yet downstream remains slow | Blocking JDBC/file/SDK inside `map` | Audit the entire pipeline, not just the Vault call |
| Returning `Mono` yet HTTP completes before Vault finishes | Service calls `subscribe()` and returns a separate value | Return the publisher and let WebFlux subscribe |
| Error logs leak passwords | Logging full `VaultResponse` or exception with request body | Redact/sanitize logs; keep secrets out of metrics/traces |

When profiling, watch **event-loop latency**, p95/p99 latency, busy `boundedElastic` threads, queued tasks, Vault wait times, HTTP connection pools, and error rates. Measure the entire path from controller to database/secrets engine, because a blocking operator after Vault can still stall the entire endpoint.

## 12. ACLs, TLS, and Data Protection in Reactive Code

Sample read-only policy for one KV v2 key:

```hcl
path "kv-lab/data/orders/config" {
  capabilities = ["read"]
}
```

In an **isolated test** Vault, the secret can be created via CLI:

```bash
# Enable mount only if it does not already exist.
vault secrets enable -path=kv-lab -version=2 kv
vault kv put -mount=kv-lab orders/config feature=enabled
```

Mount/write commands require test admin privileges, not runtime app permissions. The workload authenticates with its assigned identity, and its token reads only the test key. In KV v2, the `data/` API path differs from the CLI logical path.

Security precautions specific to reactive pipelines:

- `doOnNext(response -> log.info("{}", response))` can print the entire secret. **Never log `VaultResponse`.**
- Passing raw tokens/SecretIDs through `Reactor Context`, HTTP headers, or arbitrary metric tags can still cause leaks; keep credentials out of unneeded places.
- Secret data passing through `cache()`, `share()`, or `replay()` can linger longer than intended. Cache only with explicitly designed TTLs and ownership.
- Never build Vault paths from unvalidated user input, especially in `doWithSession(WebClient)` callbacks that attach auth headers.
- `timeout` or `onErrorResume` must never silently fall back to **stale secrets** on token/ACL failures unless governed by an explicit, safe caching policy.

**Non-blocking does not replace least privilege.** Reactive requests still require TLS, workload authentication, token renewal/re-login, KV/Transit/PKI policies, and lease management when dynamic secrets are involved.

## 13. Implementation Checklist and Self-Check Questions

Before shipping a reactive endpoint calling Vault to production, verify:

- [ ] Service uses `ReactiveVaultOperations` / `ReactiveVaultTemplate` instead of `VaultTemplate` on the main WebFlux path.
- [ ] No `block()`, `Future.get()`, `Thread.sleep()`, or synchronous JDBC on event-loop paths.
- [ ] No blocking calls wrapped in `Mono.just`; legacy exceptions use `fromCallable + boundedElastic` with capped concurrency.
- [ ] Controllers **return publishers**, never calling `subscribe()` manually to extract data.
- [ ] HTTP client timeouts, selective retries, backoff, metrics, and clear degradation behavior when Vault/auth is down.
- [ ] Tokens/credentials managed via reactive session with least-privilege ACLs.
- [ ] Zero logging of secrets, tokens, sensitive response bodies, or private keys.
- [ ] Tests cover valid data, permission errors, timeouts, cancellation, and concurrent load.

**Question 1.** Why does `Mono.just(blockingVault.read(path))` still block the event loop?

**Answer:** `read(path)` executes eagerly to construct the argument for `Mono.just`. The publisher only receives the result after synchronous I/O finishes.

**Question 2.** Does `Mono.defer(() -> Mono.just(blockingVault.read(path)))` fix blocking by itself?

**Answer:** No. `defer` delays execution time, not thread scheduling. If subscription occurs on the event loop, `read` still blocks the event loop.

**Question 3.** When legacy `VaultTemplate` is unavoidable, which pattern isolates blocking?

**Answer:** `Mono.fromCallable(() -> blockingVault.read(path)).subscribeOn(Schedulers.boundedElastic())`. It runs blocking work on a worker thread; prefer migrating to `ReactiveVaultOperations` for true non-blocking I/O.

**Question 4.** If `ReactiveVaultOperations.read(path)` is non-blocking, do you still need to check JDBC or file I/O in later steps?

**Answer:** Yes. Non-blocking behavior must hold across the **entire pipeline**, not just the Vault call.

**Question 5.** Should every 403 response be retried using `Retry.backoff`?

**Answer:** No. ACL denials or bad credentials usually require fixing configuration/identity, not retrying; bounded retries apply only to classified transient failures.

## 14. References

- [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault API – ReactiveVaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
- [Spring Vault API – ReactiveVaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
- [Project Reactor – FAQ: Wrap a synchronous, blocking call](https://projectreactor.io/docs/core/release/reference/faq.html)
- [Project Reactor – Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Spring WebFlux – Execution model and concurrency](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html)

**Conclusion:** a safe reactive processing path must be **non-blocking from the I/O source all the way to the controller**, not merely return `Mono`/`Flux` types. With Spring Vault, prefer `ReactiveVaultOperations` and a non-blocking HTTP client; when legacy `VaultTemplate` or synchronous SDKs remain, isolate each call with `fromCallable + boundedElastic`, bound concurrency, and test thoroughly while upholding Vault's token, ACL, TLS, and credential lifecycle requirements.
