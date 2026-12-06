# Mono, Flux, and When Requests Execute

## 1. Problem Statement: Writing a Vault Call Does Not Mean Calling Vault

A Java application using **Spring Vault** can communicate with HashiCorp Vault imperatively via `VaultTemplate`, or reactively via `ReactiveVaultTemplate` and `ReactiveVaultOperations`. In systems built on Spring WebFlux/Reactor, the reactive API expresses asynchronous I/O operations as a composable sequence with controlled error and cancellation signals.

The foundational point of the **Reactive API** chapter is **when the request executes**:

~~~java
Mono<VaultResponse> result = vault.read("sys/health");

// The line above creates a Publisher representing the operation.
// It does not mean Vault has been called or a response awaited.
~~~

Typically, the `Publisher` returned by a reactive Vault call is **cold**: building the pipeline does not automatically send an HTTP request; **subscription** is what triggers execution. Without a subscriber, you can chain many `map`, `flatMap`, and `timeout` operators and receive no data at all. If you subscribe multiple times to a cold publisher, the underlying source operation may execute multiple times.

This lesson belongs to the **SPRING_VAULT** module: Java applications use Vault with workload identity, authorization policies, KV secret reads, token/lease lifecycle management, Transit encryption, and PKI. The reactive API **does not bypass** authentication, ACLs, token expiry, lease lifecycles, or errors returned by Vault.

After this lesson, you will be able to:

1. Distinguish `Mono<T>`, `Flux<T>`, and the `onNext`/`onComplete`/`onError` signals.
2. Identify when **assembly**, **subscription**, and **execution** happen when calling Vault.
3. Write WebFlux endpoints returning `Mono` without calling `block()` or manually calling `subscribe()`.
4. Explain why multiple subscribers, `retry`, or `cache` can change the number of Vault accesses or data freshness.
5. Test behavior using Reactor `StepVerifier` and a Vault sandbox.

## 2. How Do Mono and Flux Differ?

| Characteristic | `Mono<T>` | `Flux<T>` |
| --- | --- | --- |
| Number of `onNext` values | **0 or 1** | **0 to many** |
| Successful completion | `onComplete` | `onComplete` |
| Failure | One `onError` terminates the stream | One `onError` terminates the stream |
| Common uses in Spring Vault | `read`, `write`, `delete`, KV `get` | `list` keys |
| When there is no data | `Mono.empty()` | `Flux.empty()` |
| When completion only signals done | `Mono<Void>` | Possible to use `Flux`, but unnecessary for a single operation |

Spring Vault API examples:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

// vault is injected as a configured bean.
Mono<VaultResponse> response = vault.read("database/creds/readonly");
Flux<String> keys = vault.list("secret/metadata/apps");
Mono<Void> deleted = vault.delete("some/path");
~~~

These examples only illustrate **return types**. If subscribed to, the `database/creds/readonly` path can issue dynamic credentials with a new lease; `secret/metadata/apps` fits a KV v2 list operation via the low-level Vault API; `some/path` is only a placeholder—never run delete commands on a real path without verifying scope.

**Keep in mind:** `Flux` does not mean Vault provides a continuous streaming HTTP response. A typical `list` operation performs **a single request to Vault**, receives the list, and emits the keys from the response as multiple `onNext` signals. Backpressure regulates the subscriber on the JVM side; it does not cause Vault to issue a separate request per key.

## 3. Three Phases: Assembly, Subscription, Signal

~~~mermaid
sequenceDiagram
    participant Code as Service method
    participant Pub as Mono / Flux
    participant Sub as WebFlux subscriber
    participant Vault as Vault HTTP API

    Code->>Pub: Assembly: vault.read(...).map(...)
    Note over Pub,Vault: No HTTP request for the read operation yet
    Code-->>Sub: Return Publisher
    Sub->>Pub: subscribe() + request(n)
    Pub->>Vault: Send reactive HTTP request
    Vault-->>Pub: Response / error / empty
    Pub-->>Sub: onNext(data) if present
    Pub-->>Sub: onComplete or onError
~~~

**Assembly** is when Java constructs the operator graph. **Subscription** is when a subscriber registers to receive data and signals demand (`request(n)`); upstream operators begin executing. **Signals** are `onNext`, `onError`, and `onComplete` events; a stream terminates either with success or an error, never both.

There is an important architectural exception: initializing the **Vault client/session/token supplier** has its own lifecycle. Depending on Spring Vault configuration, the Spring context may authenticate or perform startup I/O **before any business operation subscription**. Therefore, the accurate statement is: *a cold publisher representing a read/write operation usually executes that operation only when subscribed to*, **not** *the entire Spring Vault application is guaranteed to make zero connections to Vault before any subscription*.

### Why Can a Cold Publisher Cause Multiple HTTP Requests?

~~~java
Mono<VaultResponse> operation = vault.read("sys/health");

// Assume this is an uncached cold Mono.
operation.subscribe(a -> onFirstResult(a));
operation.subscribe(b -> onSecondResult(b));
~~~

Two subscriptions **can trigger two independent read requests**. If the source is `database/creds/readonly`, this can also create **two dynamic credentials/leases**. Never call `subscribe()` in multiple places assuming a single shared result.

`onFirstResult` and `onSecondResult` in the example are illustrative callbacks, not built-in APIs. In a WebFlux application, normally **return the Publisher to the framework** instead of calling `subscribe()` in a service or controller.

### How Do Hot Publishers and Caching Differ from Cold?

- **Cold**: the source runs independently for each subscription.
- **Hot**: the source may emit data independently of individual subscribers; a new subscriber might only observe later events.
- **`cache()` / `share()`**: operators that change how multiple subscribers share or replay data; **not suitable by default for secrets**.

For example, `vault.read(...).cache()` can keep `VaultResponse` and secrets in memory, returning **stale** data after Vault has rotated/revoked a secret. When using `cache(Duration)`, you must define a reasonable TTL, invalidation mechanism, user/tenant isolation, and security impact; do not cache indiscriminately just to cut request counts.

## 4. Configuring ReactiveVaultTemplate in Spring

Spring Vault provides `ReactiveVaultOperations` as the primary usage interface and `ReactiveVaultTemplate` as the implementation. The reactive client uses `WebClient` and supports non-blocking I/O at the HTTP layer; do not take an imperative `VaultTemplate`, wrap it in `Mono.just(vaultTemplate.read(...))`, and treat that as reactive.

To configure it in Spring, you can extend `AbstractReactiveVaultConfiguration`. Example **for dev/lab use only** with a pre-issued short-lived Vault token:

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractReactiveVaultConfiguration;

@Configuration
public class VaultReactiveConfiguration
        extends AbstractReactiveVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        String url = System.getenv().getOrDefault(
                "VAULT_ADDR", "http://127.0.0.1:8200");
        return VaultEndpoint.from(URI.create(url));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("VAULT_APP_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("VAULT_APP_TOKEN missing");
        }
        return new TokenAuthentication(token);
    }
}
~~~

This configuration class provides the reactive components and corresponding session management; details of automatic authentication/token renewal depend on the version and auth method. In production, use **workload authentication** (Kubernetes, AppRole, IAM, etc.) and **HTTPS with a trusted CA**. The environment token in this example only serves to demonstrate subscription timing for *Vault operations*, not a long-term token management strategy.

Starting from Spring Vault 4.x, `ReactiveVaultTemplate` builders/constructors also include variants accepting `ReactiveVaultClient`; constructors based on `VaultEndpoint`, a connector, and `VaultTokenSupplier` also exist across multiple versions. When working in a real codebase, pick a configuration compatible with your Spring Boot/Spring Vault BOM and avoid mixing constructors from different major versions.

## 5. Hands-on with Mono: Reading KV v2 in WebFlux

Suppose a KV v2 mount `secret/` holds key `apps/payment-api` with field `gateway_key`. The Java service returns a publicly safe **status** without exposing the key:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

@Service
public class GatewayConfigService {

    private final ReactiveVaultOperations vault;

    public GatewayConfigService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<Boolean> isGatewayConfigured() {
        Mono<VaultResponse> read = vault.opsForKeyValue(
                "secret", KeyValueBackend.KV_2)
                .get("apps/payment-api");

        return read
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Secret is missing")))
                .map(response -> {
                    Map<String, Object> data = response.getData();
                    Object value = data == null
                            ? null : data.get("gateway_key");
                    return value instanceof String key
                            && !key.isBlank();
                });
    }
}
~~~

Key points:

1. `opsForKeyValue("secret", KV_2)` targets the **mount**; `get("apps/payment-api")` uses the **logical key**, without prepending `secret/data/` in Java.
2. `get(...)` returns `Mono<VaultResponse>`. When the key does not exist, the result can be `Mono.empty()`; `switchIfEmpty(...)` converts a missing secret into an error the service can handle explicitly.
3. `map(...)` only inspects the data and produces a `Boolean`; the result never includes `gateway_key` in the API response.
4. `isGatewayConfigured()` returns a `Mono` to the caller; the method **does not subscribe**.
5. If Vault returns **403** due to the token or ACL, the publisher emits `onError`; `switchIfEmpty` does **not** handle 403 because error and empty are two distinct signals.

A WebFlux controller returning the publisher to the framework:

~~~java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/gateway")
public class GatewayStatusController {

    private final GatewayConfigService service;

    public GatewayStatusController(GatewayConfigService service) {
        this.service = service;
    }

    @GetMapping("/configured")
    public Mono<Map<String, Boolean>> configured() {
        return service.isGatewayConfigured()
                .map(value -> Map.of("configured", value));
    }
}
~~~

For a `Mono` returned by a controller, **Spring WebFlux registers the subscriber and orchestrates the HTTP response**. You do not need to and should not call `subscribe()` inside `configured()`; subscribing manually while also returning the publisher can cause two Vault reads and unpredictable error handling. Endpoints exposed to users require Spring Security: the user's JWT/role governs API access, while the workload's Vault token governs secret read permissions.

### Mono Does Not Mean "Always Has One Value"

A `Mono<VaultResponse>` can signal:

~~~text
onNext(VaultResponse) -> onComplete   # Secret present
onComplete                          # No value
onError(error)                       # Vault/transport/auth error
~~~

Do not use `map` assuming `Mono.empty()` invokes the lambda with `null`. Reactor **never emits `null`** through `onNext`; use `switchIfEmpty`, `defaultIfEmpty` (with an appropriate fallback value), or handle empty at the controller.

## 6. Flux: A List of Keys, Not a Continuous Secret Stream

To list keys under directory `apps/` in KV v2:

~~~java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import reactor.core.publisher.Flux;

public final class VaultKeyListing {

    private final ReactiveVaultOperations vault;

    public VaultKeyListing(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Flux<String> listAppKeys() {
        return vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
                .list("apps")
                .filter(key -> key.startsWith("payment-"))
                .take(20);
    }
}
~~~

**KV v2 ACL** requires the `list` capability on the corresponding metadata path, for example:

~~~hcl
path "secret/metadata/apps" {
  capabilities = ["list"]
}
~~~

Do not use `read` on `secret/data/apps/*` in place of metadata `list`. In particular, key listing results can reveal system structure; grant this capability only to workloads that genuinely need it.

`Flux<String>` emits **multiple key names** from the list operation's response. `filter` and `take(20)` process items **after** the server has returned the full list response; they do not translate into a `LIMIT 20` query on Vault. Do not turn a list API into an endpoint returning every secret path to users if they are not authorized to view that metadata.

### Comparing Several API Signatures

~~~java
Mono<VaultResponse> one = vault.read("database/creds/readonly");
Flux<String> many = vault.list("secret/metadata/apps");
Mono<Void> done = vault.delete("path/for/authorized-test-only");
~~~

`Mono<Void>` is used when you only care whether the operation **completed or errored**, with no return value. A `Flux` can emit 0, 1, or many keys, yet the HTTP list call to Vault remains a single network operation, not a continuous event source like a message broker.

## 7. Who Subscribes? WebFlux, Tests, or Application Code

In a Reactor program, there must be a **subscriber** for the chain to execute. Common places where subscription occurs:

| Context | Who subscribes? | Appropriate pattern |
| --- | --- | --- |
| Spring WebFlux controller returning `Mono`/`Flux` | WebFlux runtime | Return publisher and let the framework orchestrate |
| Spring WebClient calling another API | Code receiving `Mono` and final subscriber | Compose via `flatMap`, `zip`, `then` |
| JUnit with `StepVerifier` | `StepVerifier.verify()` | Assert signals and side effects |
| Reactive CLI batch job | Program's top-level orchestrator | May actively subscribe and manage completion |
| Typical WebFlux service | Does not self-subscribe | Return publisher to the calling layer |

### Wrong: Subscribing Inside a Service

~~~java
public Mono<Boolean> check() {
    vault.read("secret/data/apps/payment-api")
            .subscribe(response -> {
                // Side effect runs detached from the controller's result.
            });

    return Mono.just(true);
}
~~~

The flaw here goes beyond an extra call: `Mono.just(true)` can complete **before** the Vault operation; exceptions from Vault do not enter the HTTP response flow; cancellation when the client disconnects does not cancel the detached subscription.

### Right: Composing Into One Pipeline

~~~java
public Mono<Boolean> check() {
    return vault.read("secret/data/apps/payment-api")
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Missing secret")))
            .map(response -> response.getData() != null);
}
~~~

No `subscribe()`, no `block()` in the service; the controller receives `Mono<Boolean>` and returns it to the framework. When the HTTP request is handled, WebFlux subscribes. Errors propagate via `onError`, where the API can map them to a safe response.

## 8. `map`, `flatMap`, `then`, and Request Ordering

- `map(f)`: **synchronously** transforms an emitted value; unsuitable when `f` returns a `Mono` that must be executed.
- `flatMap(f)`: takes a value, returns another `Publisher`, and **subscribes** to that inner publisher within the chain.
- `then(other)`: waits for the preceding publisher to **complete successfully**, discards its value, and continues with the next publisher.
- `zip`: combines results from multiple publishers; upon subscription, it may trigger **multiple I/O sources**.

Example writing then reading back a KV v2 key in a **sandbox**, assuming the token has `create/update/read` permissions:

~~~java
import java.util.Map;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

ReactiveVaultKeyValueOperations kv =
        vault.opsForKeyValue("secret", KeyValueBackend.KV_2);

Mono<Void> write = kv.put(
        "apps/reactive-lab",
        Map.of("demo", "ONLY_SANDBOX"));

Mono<VaultResponse> writeThenRead =
        write.then(kv.get("apps/reactive-lab"));

// No subscriber yet: the two operations described by
// writeThenRead have not executed yet.
~~~

Once subscribed, ordering is preserved: **the write completes successfully before the read runs**. If the write fails, the read does not run. Note that `vault.write(...)` returns `Mono<VaultResponse>` in the low-level API, whereas `ReactiveVaultKeyValueOperations.put` returns `Mono<Void>`.

**Do not use `map(v -> vault.read(...))` when your goal is to wait for the next request.** That produces `Mono<Mono<VaultResponse>>`; use `flatMap` (or `then` when the previous result is unneeded).

## 9. `defer` and Assembly-Time Side Effects

Although typical reactive Vault operations are lazy, not **every Java statement around them** is lazy.

~~~java
AtomicInteger attempts = new AtomicInteger();

// Increment executes immediately when the pipeline-building method is called:
int assembledAt = attempts.incrementAndGet();
Mono<VaultResponse> existing = vault.read("secret/data/apps/payment-api");
~~~

If you need to defer **both source creation and synchronous side effects**, use `Mono.defer`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import org.springframework.vault.support.VaultResponse;

AtomicInteger subscriptions = new AtomicInteger();

Mono<VaultResponse> readLazily = Mono.defer(() -> {
    subscriptions.incrementAndGet();
    return vault.read("secret/data/apps/payment-api");
});
~~~

Before subscription, `subscriptions.get()` remains 0. Each cold subscriber invokes the supplier once, increments the counter, and creates a new read operation. `Mono.defer` **does not cache** and does not guarantee idempotency; rather, it clarifies that side effects happen at subscription time.

## 10. `retry`, `timeout`, `cache`: Changing Semantics and Request Counts

### Retry Means Re-subscribing

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.util.retry.Retry;

Mono<VaultResponse> readWithLimitedRetry =
        vault.read("secret/data/apps/payment-api")
                .retryWhen(
                        Retry.backoff(2, Duration.ofMillis(250))
                                .filter(error ->
                                        error instanceof WebClientRequestException)
                );
~~~

This example illustrates a retry policy for **connection errors**; the exact exception type may vary depending on the Spring Vault version and error-handling layer, so verify it in your codebase. `Retry.backoff(2,...)` allows at most **2 retries after the initial attempt**, provided the error matches the filter. One chain can produce **3 read requests**.

Never blindly retry `403` caused by a missing policy or expired token; retrying with the same token will not fix ACLs. Worse, when `read("database/creds/readonly")` creates dynamic credentials or KV `put` increments a version, retrying can create extra credentials/versions if the server already processed the first request before the client missed the response. For operations with side effects, design idempotency, retry policies, and cleanup around endpoint semantics.

### Timeout Does Not Roll Back a Request in Vault

~~~java
Mono<VaultResponse> bounded =
        vault.read("secret/data/apps/payment-api")
                .timeout(Duration.ofSeconds(2));
~~~

`timeout` emits an error if no signal arrives within the deadline per Reactor semantics and cancels the client-side subscription. However, **cancelling the subscription or timing out on the client does not guarantee Vault aborted the server-side operation**. For writes, dynamic secret issuance, Transit, or PKI, the server may have already completed even though the client timed out. Do not reflexively resend requests whose consequences are irreversible.

### Cache Saves Requests but Holds Stale Data

~~~java
Mono<VaultResponse> cached =
        vault.read("secret/data/apps/payment-api")
                .cache(Duration.ofMinutes(1));
~~~

Once the source is triggered, `cache(Duration)` can replay the result to subscribers for the cache TTL instead of sending a new request. This can fit **non-sensitive data with an explicit freshness contract**; however, secrets in memory, credential TTLs, policy changes, or revocations are not automatically synchronized with the cache TTL.

Do not cache Vault tokens or dynamic credentials across multiple tenants/users without building strict authorization boundaries. If rotation is required, use real lifecycle management rather than treating `Mono.cache()` as a secret manager.

## 11. Backpressure, Cancellation, and Threads

`Flux` provides `request(n)` so subscribers can control how many downstream items they want to receive. However, because `vault.list(...)` may receive a single HTTP response containing many keys, backpressure **does not make Vault limit how many keys are read from the backend**. `take(10)` can cancel the stream after 10 items in the JVM, which is not equivalent to server-side pagination in Vault.

The reactive API uses non-blocking I/O in the WebClient/connector layer. However, if you write:

~~~java
Mono<VaultResponse> wrong =
        Mono.just(vaultTemplate.read("secret/data/apps/payment-api"));
~~~

where `vaultTemplate` is the **imperative** client, the blocking `read()` call already runs eagerly while evaluating the argument to `Mono.just`. You cannot turn a blocking client into non-blocking by wrapping its result in `Mono.just`.

If you must bridge a blocking API into a reactive pipeline, the Reactor-supported bridge is:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<VaultResponse> bridged =
        Mono.fromCallable(() ->
                vaultTemplate.read("secret/data/apps/payment-api"))
            .subscribeOn(Schedulers.boundedElastic());
~~~

This **offloads the blocking operation onto a worker thread** rather than making the underlying I/O non-blocking. Whenever possible, prefer `ReactiveVaultOperations` directly, especially on the WebFlux Netty event loop. Never call `block()` on an event-loop thread to avoid stalls and runtime exceptions.

When a user's HTTP client disconnects, Spring WebFlux can cancel the subscription. That does not guarantee Vault revokes an already-issued token, dynamic credential, Transit key, or PKI certificate. Operations with side effects require appropriate idempotency, correlation, and cleanup.

## 12. Testing Execution Timing with StepVerifier

`reactor-test` provides `StepVerifier`, which subscribes, checks signal ordering, and asserts stream completion or errors. You do not need a Vault server to prove the rule **assembly is distinct from subscription**.

### 12.1. No Subscription Means No Execution

The following JUnit 5 example verifies that a cold source executes once per subscription:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveSubscriptionTest {

    @Test
    void eachSubscriptionRunsColdSource() {
        AtomicInteger executed = new AtomicInteger();

        Mono<String> source = Mono.defer(() -> {
            executed.incrementAndGet();
            return Mono.just("received");
        });

        // Assembly: supplier has not executed yet.
        assertEquals(0, executed.get());

        StepVerifier.create(source)
                .expectNext("received")
                .verifyComplete();

        assertEquals(1, executed.get());

        // Subscribe to the same cold Mono a second time.
        StepVerifier.create(source)
                .expectNext("received")
                .verifyComplete();

        assertEquals(2, executed.get());
    }

    @Test
    void emptyIsDifferentFromError() {
        StepVerifier.create(Mono.<String>empty())
                .verifyComplete();

        StepVerifier.create(Mono.<String>error(
                        new IllegalStateException("denied")))
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

The counter here increments inside `Mono.defer`, not a Vault HTTP counter. In integration tests, you can swap the source with a stub Vault client that counts invocations or use safe audit/metrics to check actual request counts. Never claim `StepVerifier` tests Vault authentication/ACLs when it only exercises mock publishers.

### 12.2. Flux and Demand

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveFluxTest {

    @Test
    void requestsTwoItemsThenCancels() {
        Flux<String> keys = Flux.just(
                "payment-a", "payment-b", "other");

        StepVerifier.create(keys, 0)
                .thenRequest(2)
                .expectNext("payment-a", "payment-b")
                .thenCancel()
                .verify();
    }
}
~~~

`create(keys, 0)` starts with zero demand; `thenRequest(2)` signals demand for two items, and `thenCancel()` cancels. This tests backpressure **inside Reactor**, and does not prove Vault only returned two keys at the HTTP layer.

### 12.3. Testing Timeout with Virtual Time

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveTimeoutTest {

    @Test
    void timeoutIsTriggeredAfterTwoSeconds() {
        StepVerifier.withVirtualTime(
                        () -> Mono.delay(Duration.ofMinutes(5))
                                  .timeout(Duration.ofSeconds(2)))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(2))
                .expectError(TimeoutException.class)
                .verify();
    }
}
~~~

`withVirtualTime` requires constructing the Publisher **inside the supplier** so time operators attach to the virtual scheduler. This test proves Reactor's timeout behavior; it does **not** require or execute a Vault HTTP request.

## 13. Vault Dev Lab: Mono Read, Flux List

Use only an isolated dev environment, dummy data, and short-TTL application tokens. You need the Vault CLI, JDK, Spring Boot WebFlux, Spring Vault, and BOM-compatible Reactor Core/Test; to run the controller, the project must have Spring WebFlux and a configured `ReactiveVaultOperations`.

### Step 1 — Start Vault Dev

First terminal:

~~~bash
vault server -dev -dev-root-token-id=root
~~~

Second terminal:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="root"

vault status
vault secrets list -detailed
~~~

Vault dev usually mounts KV v2 under `secret/`. If that mount does not exist yet, an operator can enable it via `vault secrets enable -path=secret -version=2 kv`; do not create a duplicate mount if one already exists.

### Step 2 — Create Key and Policy

~~~bash
vault kv put -mount=secret apps/payment-api \
  gateway_key="DEMO_VALUE_NOT_A_REAL_SECRET"

vault policy write reactive-demo-read - <<'HCL'
path "secret/data/apps/payment-api" {
  capabilities = ["read"]
}

path "secret/metadata/apps" {
  capabilities = ["list"]
}
HCL

APP_TOKEN="$(vault token create \
  -policy=reactive-demo-read \
  -ttl=15m \
  -field=token)"
~~~

The two policy blocks serve different roles: `read` for the KV v2 content at the specific key, and `list` on the metadata of the `apps` directory. **Do not** grant `create` or `update` if the workload only needs to read. Even listing can expose key names; perform this only in a sandbox.

Verify permissions using the **application token itself**:

~~~bash
VAULT_TOKEN="$APP_TOKEN" vault kv get \
  -mount=secret apps/payment-api

VAULT_TOKEN="$APP_TOKEN" vault kv list \
  -mount=secret apps/
~~~

If the first command returns `403`, check the ACL on `secret/data/apps/payment-api`; if the list command returns `403`, check the ACL on `secret/metadata/apps`. Never use the root token to prove a workload policy works.

### Step 3 — Run the Reactive Application

Pass the token to the **sandbox** Java process, never into source code:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_APP_TOKEN="$APP_TOKEN"

# Start Spring Boot configured with ReactiveVaultConfiguration.
# For example: run from the IDE with the environment variables above.
~~~

Once the application with the controller from section 5 is running, send an HTTP request:

~~~bash
curl -i http://localhost:8080/api/gateway/configured
~~~

In this example **without API security configured**, the expected successful response is HTTP 200 with JSON:

~~~json
{"configured":true}
~~~

The controller only returns `true/false`, not `gateway_key`. In a real application, add end-user authentication/authorization or restrict diagnostic endpoints per policy. The Vault token stays on the **server-side workload**, never sent to the browser.

### Step 4 — Observe Mono Without a Subscriber

In a controlled Java test or debugger:

~~~java
Mono<Boolean> result = service.isGatewayConfigured();

// Not yet subscribed, so KV read has not completed from this chain.
// Calling StepVerifier.create(result).expectNext(true).verifyComplete()
// will trigger the subscription.
~~~

`StepVerifier` can be used in integration tests; if your authentication configuration performs I/O during bean initialization, do not confuse those bootstrap requests with the KV read request of `result`.

### Step 5 — Test Permission Errors and Missing Data Errors

Create a `default` token with no permission to read the path:

~~~bash
DENIED_TOKEN="$(vault token create \
  -policy=default \
  -ttl=5m \
  -field=token)"

curl -sS -o /dev/null -w "status=%{http_code}\n" \
  -H "X-Vault-Token: $DENIED_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/apps/payment-api"
~~~

The expected Vault response is `403`. If the application is started with `VAULT_APP_TOKEN` set to this unauthorized token, the publisher emits a Vault error when subscribed; an error may also occur earlier during session initialization depending on configuration. Return a safe backend error to the user without forwarding raw credentials or stack traces in the response.

Testing a **non-existent key** using a path *without read permission* will not prove `Mono.empty()`: Vault may return 403 before evaluating whether data exists. To test empty/404, use a test token that has `read` on **another test key** that has not been created yet. Always distinguish `404/empty` from `403`.

### Step 6 — Clean Up the Dev Environment

~~~bash
vault token revoke "$APP_TOKEN"
vault token revoke "$DENIED_TOKEN"

vault kv metadata delete -mount=secret apps/payment-api
vault policy delete reactive-demo-read
~~~

`vault kv metadata delete` deletes the KV v2 versions of the test key. Run this only against a dedicated dev Vault and double-check the mount/key before deleting.

## 14. Observation Matrix Across Scenarios

| Scenario | Subscription | Expected outcome |
| --- | --- | --- |
| Creating `Mono` with `vault.read` | No | Has not executed the **read operation** via the cold publisher |
| Subscribing once | Yes | One HTTP read flow to Vault: success/empty/error |
| Subscribing twice to the same cold publisher | Yes, twice | Typically two independent reads |
| Using `Mono.defer` + counter | No/Yes | 0 at assembly; 1 per subscription |
| `Mono.empty()` | Yes | Completes with no value; `map` does not run |
| `Mono.error(...)` | Yes | `onError`; does not turn into empty |
| `Flux.list(...)` | Yes | One list operation emitting multiple `onNext` keys |
| Token lacks KV read permission | Yes | Vault denies, typically HTTP 403 |
| Token lacks metadata list permission | Yes | `list` is denied, even if `get` may be allowed |
| `retryWhen` on a request with side effects | Yes | May re-run the entire operation and issue extra data |
| `timeout` when request already reached server | Yes | Client receives timeout error; server does not necessarily roll back |
| `Mono.cache` after a successful call | Multiple subscribers | Can replay stale data; does not auto-refresh Vault secrets |
| `block()` on the event loop | Yes | Blocking/error risk; unsuitable for WebFlux |
| `StepVerifier` on a mocked publisher | Yes | Proves Reactor semantics, **not** Vault ACLs |

A good test does not merely assert "received a `Mono`", it verifies **when the request actually happens**, how many times it runs on re-subscription, empty/error signals, and the impact of retries on Vault APIs.

## 15. Error Handling and Pipeline Observability in Production

**Reactive does not automatically fix Vault errors**. Expired workload tokens, missing policies, wrong KV mounts, revoked leases, Transit/PKI denials, or invalid TLS connections can all surface as `onError` signals. Classify errors into **business**, **authentication/authorization**, **missing data**, and **network/timeout**.

A safe logging pattern observes only subscription lifecycle and error type without printing `VaultResponse`:

~~~java
Mono<Boolean> status = service.isGatewayConfigured()
        .doOnSubscribe(subscription ->
                log.debug("vault-config subscription started"))
        .doOnSuccess(value ->
                log.debug("vault-config completed"))
        .doOnError(error ->
                log.warn("vault-config request failed: {}",
                        error.getClass().getSimpleName()))
        .doFinally(signal ->
                metrics.recordReactiveVaultTerminalSignal(signal));
~~~

`log` and `metrics` here are **illustrative application-defined components**; they are not included in the snippet. Do not log `error.getMessage()` unconditionally if client messages might contain sensitive paths or data. Define policies to scrub tokens, passwords, secrets, JWTs, lease IDs, and request payloads across logs, traces, and metrics.

In a reactive pipeline, each subscription can create an **operation span/metric**. When measuring duration, distinguish assembly time from subscription time; a counter in `doOnSubscribe` counts subscriptions, **not necessarily Vault HTTP requests** when auth is reused, caching operators apply, a subscription cancels before sending, or a subscription retries.

**Protect every layer**:

- **WebFlux request:** authenticate user JWT/roles, check tenant isolation and allowed response fields.
- **Workload → Vault:** Vault token created via workload authentication, ACL granting only required API paths/capabilities.
- **Pipeline:** do not log secrets, do not cache indefinitely, do not blindly retry side-effecting operations, avoid `block()`.
- **Lifecycle:** manage Vault token TTLs and secret leases separately; `Mono`/`Flux` do not automatically renew tokens or leases.
- **Network:** configure TLS/CA, reasonable HTTP timeouts, concurrency limits, and monitor authentication/authorization errors.

If you need to read many secrets in a `Flux`, `flatMap` can issue many concurrent requests. Specify a concurrency cap when needed, such as `flatMap(this::readOne, 4)` in an application-defined service, to avoid flooding Vault. Backpressure alone does not automatically limit all outbound network requests.

## 16. Self-Check Questions

1. `Mono<VaultResponse> m = vault.read("secret/data/apps/demo")` has just been declared. Can we be sure Vault has received a GET request? Why?
2. A cold `Mono` is subscribed to twice. How many HTTP calls might hit Vault, and why is this dangerous for `database/creds/readonly`?
3. How do `Mono.empty()` and `Mono.error(...)` differ in signals? Why doesn't `map` run when the Mono is empty?
4. Why doesn't `Flux<String> list(...)` mean Vault streams keys one by one over a long-lived HTTP connection?
5. Should a WebFlux controller call `subscribe()` inside and then return `Mono.just(true)`?
6. When `retryWhen` retries a KV v2 write request, what can happen if the first write was actually processed by Vault?
7. Why is `Mono.just(vaultTemplate.read(path))` still blocking when `vaultTemplate` belongs to the imperative API?
8. Can `timeout` be treated as proof that Vault aborted a credential-issuance operation?
9. When can `cache(Duration)` cause an application's data to diverge from the secret version in Vault?
10. If you use `Flux.list("apps")` on a KV v2 mount, what ACL capability is required and on which path group?

**Hints:** (1) No; the cold publisher has no subscription yet. (2) Typically two calls, potentially creating two leases/credentials. (3) Empty only completes; error emits `onError`. (4) A single request can return the list and then be emitted as multiple signals. (5) No; let WebFlux subscribe. (6) Creating an extra version or repeating side effects. (7) The blocking expression is evaluated before constructing the Mono. (8) No. (9) When the cache outlives data/credential changes. (10) The `list` capability on `secret/metadata/apps`.

## 17. Completion Criteria and References

**You have achieved the lesson goals** when you can demonstrate these three outcomes yourself:

1. At the Reactor level, a constructed pipeline does not execute a cold operation before subscription; two subscriptions can trigger two executions.
2. At the Spring Vault level, `Mono` reads a single secret and `Flux` lists multiple keys; missing data, insufficient permissions, and timeouts are handled via distinct signals.
3. At the application level, WebFlux acts as the final subscriber, responses never leak secrets, and operators like `retry`, `cache`, and `timeout` are chosen based on their actual effects on Vault.

**Official reference sources to consult for your version:**

- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault — ReactiveVaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
- [Spring Vault — ReactiveVaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
- [Spring Vault — ReactiveVaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html)
- [Spring Vault — ReactiveVaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultVersionedKeyValueOperations.html)
- [Project Reactor — Introduction to Reactive Programming](https://projectreactor.io/docs/core/release/reference/reactiveProgramming.html)
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [HashiCorp Vault — KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)

**Conclusion:** `Mono` and `Flux` describe **asynchronous signal streams**. When working with `ReactiveVaultTemplate`, the core question is not only *what data to fetch*, but also *who subscribes, how many times, when the request fires, and how errors/timeouts/retries affect Vault*. Understanding execution timing helps Java applications protect secrets, prevent duplicate operations, and control request lifecycles.
