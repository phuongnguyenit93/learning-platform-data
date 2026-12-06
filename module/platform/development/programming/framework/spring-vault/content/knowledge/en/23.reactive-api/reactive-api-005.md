# VaultTokenSupplier and Non-Blocking Token Provisioning

## 1. The Role of Tokens in the Reactive API

A Java application using **Spring Vault** must hold a valid **Vault token** before calling HashiCorp Vault to read KV secrets, perform Transit encryption/decryption, request PKI certificates, or access dynamic credentials. In synchronous programming, `VaultTemplate` uses `SessionManager` together with `ClientAuthentication`; an HTTP login call can block the executing thread until Vault responds.

For WebFlux/Reactor applications, we need a way to **supply tokens that fits an asynchronous flow**. Spring Vault provides the `VaultTokenSupplier` interface in package `org.springframework.vault.authentication`. The contract has a single method:

~~~java
@FunctionalInterface
public interface VaultTokenSupplier {
    Mono<VaultToken> getVaultToken();
}
~~~

`Mono<VaultToken>` represents providing **at most one token** or emitting an error signal. The token may be a known value or obtained from a workload authentication flow such as AppRole, Kubernetes, JWT, or cloud identity. A crucial distinction: **an API returning `Mono` does not automatically guarantee everything inside is non-blocking**; non-blocking token provisioning also depends on the supplier implementation, HTTP client, credential reading, and scheduler.

This lesson belongs to the **Reactive API** chapter, focusing on `VaultTokenSupplier` and supplying tokens to `ReactiveVaultTemplate`, while connecting to the **SPRING_VAULT** module topics: workload authentication, Vault ACLs, token/lease lifecycles, KV v2, Transit, PKI, monitoring, and integration testing.

Our goal is to distinguish the token-provisioning contract from session management, build an AppRole flow, read KV v2 through WebFlux, and test laziness, concurrency, TTL, and ACL errors.

## 2. The `VaultTokenSupplier` Contract: Small Yet Architecturally Decisive

| Component | Input | Output | Responsibility |
| --- | --- | --- | --- |
| `ClientAuthentication` | Synchronous auth method config | `VaultToken login()` | Synchronous login, used by imperative infrastructure. |
| `AuthenticationSteps` | Credential source, transform steps, login endpoint | Flow description | **Declarative**; does not execute HTTP yet. |
| `AuthenticationStepsOperator` | Steps and reactive client | `Mono<VaultToken>` | Executes the authentication flow via a reactive pipeline. |
| `VaultTokenSupplier` | No method parameters | `Mono<VaultToken>` | Token-supplying contract; does not prescribe caching. |
| `CachingVaultTokenSupplier` | Delegate supplier | `Mono<VaultToken>` | Caches the token result for externally managed use cases. |
| `ReactiveSessionManager` | Supplier and session logic | `getSessionToken(): Mono<VaultToken>` | Token abstraction for reactive Vault requests. |
| `ReactiveLifecycleAwareSessionManager` | Supplier, scheduler, Vault client | Lifecycle-managed token | Reuses, renews, re-logs in, and revokes under defined conditions. |
| `ReactiveVaultTemplate` | Endpoint/HTTP client and token supplier | `Mono`/`Flux` for Vault APIs | Executes authenticated requests against secrets engines. |

Per the API, `ReactiveSessionManager` extends `VaultTokenSupplier`, adding `getSessionToken()`; `AuthenticationStepsOperator` is not a session manager on its own.

Example of a simple supplier for unit tests:

~~~java
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;

VaultTokenSupplier stub = () ->
    Mono.just(VaultToken.of("fixture-token-only"));
~~~

This is a dummy token. `VaultToken.of(...)` merely wraps a string; it **does not verify** TTL or policies on Vault.

### Difference Between "Token Supplying" and "Session Management"

`VaultTokenSupplier.getVaultToken()` may emit a fresh token on each subscription. By contrast, `ReactiveLifecycleAwareSessionManager` uses the supplier as a **login source**, while retaining session state and coordinating concurrent requests to avoid redundant logins. Without a session-management layer, 200 concurrent requests could send 200 login requests instead of reusing an existing token.

A supplier does not grant permissions: Vault ACLs still evaluate every KV v2, Transit, or PKI path individually.

## 3. Reactive, Lazy, and Non-Blocking Are Distinct Concepts

Three properties must be separated clearly:

1. **Reactive return type:** a method returns `Mono<VaultToken>`; the caller can compose `map`, `flatMap`, `timeout`, `onErrorResume`, and `retryWhen`.
2. **Lazy execution:** a Publisher starts executing only upon subscription. Constructing `AuthenticationSteps` or storing a `Mono` does not mean an HTTP login has been sent.
3. **Non-blocking I/O:** HTTP requests use an asynchronous client without holding event-loop threads waiting on socket replies. An arbitrary `Supplier` or `Thread.sleep()` can still block if run on the wrong scheduler.

~~~mermaid
sequenceDiagram
    participant H as WebFlux handler
    participant M as ReactiveSessionManager
    participant S as VaultTokenSupplier
    participant V as Vault auth endpoint
    participant KV as KV v2 endpoint
    H->>M: Build publisher to read secret
    Note over H,M: No subscription yet: no HTTP calls run
    H->>M: Subscribe
    M->>S: Acquire token if no valid token exists
    S->>V: Non-blocking login HTTP
    V-->>S: Vault token T1
    S-->>M: Mono<VaultToken> emits T1
    M-->>H: Token ready
    H->>KV: Call endpoint with T1
    KV-->>H: Secret or ACL error
    Note over H,KV: Subsequent requests can reuse T1
~~~

With `AuthenticationStepsOperator`, login runs upon subscription, and the result/error is emitted via `Mono`; non-blocking does not mean spawning a separate thread per login.

### Example: Laziness and Side Effects

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;

AtomicInteger executions = new AtomicInteger();
VaultTokenSupplier supplier = () ->
    Mono.fromSupplier(() -> {
        executions.incrementAndGet();
        return VaultToken.of("only-a-test-value");
    });

Mono<VaultToken> tokenFlow = supplier.getVaultToken();
// Here executions is still 0.
// Each direct subscription to tokenFlow will run the Supplier again.
~~~

`Mono.fromSupplier` can still block a thread if the lambda performs synchronous I/O. Use non-blocking APIs or bounded offloading.

### Never `.block()` Inside a WebFlux Request

~~~java
// Do not do this inside a reactive handler:
VaultToken token = supplier.getVaultToken().block();
~~~

Calling `.block()` turns a reactive flow into a synchronous operation; on a WebFlux event-loop thread it can throw an error or stall the thread, degrading throughput. **Return `Mono`** or chain with `flatMap` instead. Never call `.subscribe()` manually in a controller just to trigger login, as that detaches the subscription from the HTTP request lifecycle and can lose cancellation/error signals.

## 4. How Spring Vault Builds a Supplier from Authentication Steps

`AuthenticationSteps` is a declarative DSL describing credential sources, transformation steps, and the final login request sent to Vault. For example, AppRole uses `role_id` and `secret_id`; credentials are supplied via a secure source (never hardcoded).

~~~java
import java.util.Map;
import java.util.function.Supplier;
import org.springframework.vault.authentication.AuthenticationSteps;

public final class AppRoleLoginSteps {

    public static AuthenticationSteps create(
            Supplier<String> roleId,
            Supplier<String> secretId) {

        return AuthenticationSteps.fromSupplier(() ->
                Map.of(
                    "role_id", roleId.get(),
                    "secret_id", secretId.get()))
            .login("auth/{mount}/login", "approle");
    }
}
~~~

`.login("auth/{mount}/login", "approle")` performs a POST to Vault API `auth/approle/login` when the executor/operator runs. Replace `approle` with the actual mount if administrators configured a different path. `Map.of` rejects `null`; the credential source must return two valid issued strings.

Creating `AuthenticationStepsOperator`:

~~~java
import java.util.function.Supplier;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.web.reactive.function.client.WebClient;

public final class AppRoleTokenSuppliers {
    public static VaultTokenSupplier create(
            WebClient vaultAuthClient,
            Supplier<String> roleId,
            Supplier<String> secretId) {

        AuthenticationSteps steps = AppRoleLoginSteps.create(roleId, secretId);
        return new AuthenticationStepsOperator(steps, vaultAuthClient);
    }
}
~~~

`vaultAuthClient` requires HTTPS, `/v1/` base path, proper TLS trust, and timeouts; prefer using Spring Vault's existing HTTP client configuration.

In Spring Vault 4.1, `AuthenticationStepsOperator` also provides constructors taking `ReactiveVaultClient` and `WebClient`, separating Vault API requests from HTTP calls to external systems. `AuthenticationStepsOperator` handles `ResourceCredentialSupplier` via asynchronous I/O where appropriate and offloads general suppliers; even so, the application must avoid heavy blocking queries or reading secrets from untrusted sources.

**Do not hand-roll a login flow if the auth method is already built in.** `ClientAuthentication` types that implement `AuthenticationStepsFactory` or static factories build steps from options—such as AppRole, Kubernetes, and several cloud/workload auth methods. Using supported factories handles cases like JWT audiences, custom role mounts, response wrapping, or multi-step identity retrieval.

## 5. From `VaultTokenSupplier` to Session Manager and Template

Logging in to mint a new token on every call is not sustainable for a service. Once you have a supplier, wire it into `ReactiveLifecycleAwareSessionManager` to reuse tokens and manage TTLs. The session manager fetches tokens on demand, coordinates concurrent requests, and schedules renewal or re-login according to the token type.

The illustrative configuration below uses Spring Vault, Reactor Netty, and an `AppRoleCredentialSource` bean supplied by the deployment environment. Never copy real RoleIDs/SecretIDs into code or logs.

~~~java
import java.net.URI;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.authentication.*;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTemplate;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
public class ReactiveVaultLoginConfig {

    public interface AppRoleCredentialSource {
        String roleId();
        String secretId();
    }

    @Bean("vaultAuthWebClient")
    WebClient vaultAuthWebClient() {
        return WebClient.builder()
            .baseUrl("https://vault.example.org:8200/v1/")
            .build();
    }

    @Bean("vaultTokenSupplier")
    VaultTokenSupplier vaultTokenSupplier(
            AppRoleCredentialSource credentials,
            @Qualifier("vaultAuthWebClient") WebClient webClient) {

        return AppRoleTokenSuppliers.create(
            webClient, credentials::roleId, credentials::secretId);
    }

    @Bean
    ThreadPoolTaskScheduler vaultTokenScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-token-");
        return scheduler; // Spring manages initialization and shutdown.
    }

    @Bean
    ReactiveSessionManager reactiveSessionManager(
            @Qualifier("vaultTokenSupplier") VaultTokenSupplier supplier,
            ThreadPoolTaskScheduler vaultTokenScheduler,
            @Qualifier("vaultAuthWebClient") WebClient webClient) {

        return new ReactiveLifecycleAwareSessionManager(
            supplier, vaultTokenScheduler, webClient);
    }

    @Bean
    ReactiveVaultOperations reactiveVaultOperations(
            ReactiveSessionManager sessionManager) {

        VaultEndpoint endpoint = VaultEndpoint.from(
            URI.create("https://vault.example.org:8200"));
        return new ReactiveVaultTemplate(
            endpoint, new ReactorClientHttpConnector(), sessionManager);
    }
}
~~~

This configuration is for a **lab**: it omits the `AppRoleCredentialSource` implementation bean, custom CA/truststore, retry/circuit breakers, Vault Enterprise namespaces, and readiness coordination. Configure consistent TLS/endpoints for both the **login client** and **secret client**, shut down the session manager properly with the lifecycle, and verify APIs against your project's Spring Vault version.

### Why Not Use `CachingVaultTokenSupplier` Everywhere?

`CachingVaultTokenSupplier.of(delegate)` stores a token, but it does not handle renewal, re-login, or revocation on its own. Caching an expired token causes failures; avoid stacking manual caching on top of a lifecycle-aware session manager.

For tokens rotated externally by Vault Agent, clearly establish who issues replacements and who revokes tokens; `VaultTokenSupplier` does not guarantee rotation by itself.

## 6. Reading KV v2 Through `ReactiveVaultTemplate` Without Blocking

Assume Vault has KV v2 mounted at `secret/`, key `apps/orders/config` with field `endpoint`, and an AppRole with policy:

~~~hcl
path "secret/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

With KV v2, `secret/data/apps/orders/config` is the **API path** required in the ACL. When calling `opsForVersionedKeyValue("secret").get("apps/orders/config")`, Spring Vault inserts `data/` automatically; **do not** include `secret/data/` in the relative key string.

A WebFlux service can return `Mono<String>`:

~~~java
import java.util.Map;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.Versioned;
import reactor.core.publisher.Mono;

public final class OrdersSecrets {
    private final ReactiveVaultOperations vault;

    public OrdersSecrets(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> loadEndpoint() {
        return vault.opsForVersionedKeyValue("secret")
            .get("apps/orders/config")
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Orders secret is absent")))
            .map(Versioned::getData)
            .map(data -> {
                Object endpoint = data.get("endpoint");
                if (!(endpoint instanceof String)) {
                    throw new IllegalStateException("Invalid secret format");
                }
                return (String) endpoint;
            });
    }
}
~~~

A WebFlux handler can compose `loadEndpoint()` into its business pipeline. **Never return secrets via public endpoints** or log their values.

When `loadEndpoint()` is subscribed to, Spring Vault retrieves the active token from the session manager, sends the KV v2 request, and emits either data or an error downstream. It **does not** log in again on every read while the session remains valid. A `403` on KV is normally a token ACL error, not a reason to retry with a higher-privileged token.

When calling Transit encryption/decryption or PKI issuance from the reactive API, tokens still come from the same supplier/session manager; those endpoints require their own capabilities. Dynamic credentials and PKI certificates have separate leases/validity windows from the **login token**. Renewing the token does not automatically renew every lease or refresh every connection pool.

## 7. Concurrent Logins, Caching, Timeouts, and Cancellation

### Concurrent Logins

Suppose the first 100 HTTP requests arrive simultaneously when the app does not yet hold a Vault token:

~~~text
Without a session manager:
  R1 -> VaultTokenSupplier -> login T1
  R2 -> VaultTokenSupplier -> login T2
  ...
  R100 -> VaultTokenSupplier -> login T100

With ReactiveLifecycleAwareSessionManager:
  R1, R2, ... R100 -> session manager
                         |
                         +--> coordinates a single login
                         |
                         +--> shares and reuses the valid token
~~~

`ReactiveLifecycleAwareSessionManager` is designed to ensure only one token acquisition occurs when multiple concurrent requests arrive before a session exists. In multi-replica deployments, **each instance has its own session manager**, so the cluster still performs multiple logins; size SLOs/TTLs, rollouts, and rate limits accordingly.

### Things Not Guaranteed Automatically

- **Backpressure:** `Mono` emits a single token; concurrency limits and a session manager are still needed to prevent login storms.
- **Cancellation:** cancelling a subscriber does not guarantee Vault revokes a token it just issued.
- **Timeout:** `.timeout(...)` must align with HTTP timeouts; a client timeout does not prove Vault did not issue a token.
- **Retry:** `retryWhen` can re-trigger login, consuming SecretID use counts. Retry only transient errors with bounds.
- **Caching:** `Mono.cache()` does not automatically detect token revocation, policy updates, or max TTLs.

If you must implement a custom supplier backed by a synchronous credential source:

~~~java
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

VaultTokenSupplier legacyAdapter = () ->
    Mono.fromCallable(() -> {
        // DEMO: retrieve token from an externally managed synchronous API.
        return VaultToken.of(legacyTokenSource.getCurrentToken());
    }).subscribeOn(Schedulers.boundedElastic());
~~~

`legacyTokenSource` is an illustrative dependency, **not part of Spring Vault**. `boundedElastic` avoids occupying event-loop threads when a blocking API is unavoidable; it **does not turn synchronous HTTP/file I/O into non-blocking I/O** and still has thread/queue bounds. The preferred approach is an asynchronous client or `AuthenticationStepsOperator` supported by Spring Vault.

## 8. Errors and Security in Token Provisioning

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| No login request observed | Publisher was never subscribed to. | Verify the WebFlux handler returns `Mono` and the pipeline is invoked. |
| Logs in on every KV call | Using `AuthenticationStepsOperator` directly per request without a session manager. | Place `ReactiveLifecycleAwareSessionManager` between supplier and template. |
| `403` on `auth/approle/login` | Wrong RoleID/SecretID, expired TTL/uses, modified role. | Check auth mount, role, TTL, and credential source. |
| Login succeeds but `secret/data/...` returns `403` | ACL lacks `read` or request uses unexpected policy. | Check `token_policies`, `vault token capabilities`, and API path. |
| Fails after running for some uptime | Vault token hit TTL/max TTL; source JWT/SecretID did not rotate. | Check renew/re-login, expiration, and identity source. |
| TLS/CA errors or timeouts | Truststore, proxy, endpoint, DNS, or Vault unavailable. | Verify WebClient, HTTP connector, CA/hostname, timeouts; distinguish from bad credentials. |
| WebFlux event-loop sluggish | `.block()`, `Thread.sleep`, blocking credential reads. | Switch to reactive APIs or offload properly; measure event-loop latency. |
| Two calls use different tokens | Cache/session not shared or duplicate beans created. | Check bean scopes and session synchronization. |
| Token leaked in logs | Printing `VaultToken`, JWT/SecretID, or `X-Vault-Token` header. | Scrub/sanitize logs, rotate exposed credentials, protect Vault audit logs. |

**Error classification:** login failures belong to auth endpoints, permission failures to secret endpoints, and connectivity failures to transport. Never turn all errors into `Mono.empty()` or catch `Throwable` and fall back to a default token: that hides risks and serves wrong data.

### Security Rules

1. Never hardcode root tokens, RoleIDs/SecretIDs, Kubernetes JWTs, or Vault tokens in Git, images, CI artifacts, or logs.
2. Use HTTPS with CA and hostname verification, appropriate HTTP timeouts, and **least-privilege** Vault policies.
3. Never pass user-supplied absolute URLs into token-bearing Vault APIs; restrict hosts/paths to prevent sending auth headers to external hosts.
4. For Kubernetes/JWT, ensure source tokens carry the audience/claims validated by the auth role and rotate before expiration.
5. Scope session managers to the workload; do not share a single Vault token across users if business logic requires per-user authorization.
6. Revoke tokens and clean up according to token type: a static `VaultToken` and a `LoginToken` from login carry different lifecycle metadata.

### Commonly Confused Concepts

Remember to distinguish synchronous `VaultTemplate` from `ReactiveVaultTemplate`, token TTL from lease TTL, and a bare supplier from a lifecycle-aware session manager.

## 9. Unit Testing `VaultTokenSupplier` with StepVerifier

Unit tests verify the **reactive contract** without needing a live Vault server. The example below demonstrates lazy publishers and repeated subscription effects:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class VaultTokenSupplierTest {

    @Test
    void tokenIsCreatedOnlyWhenSubscribed() {
        AtomicInteger calls = new AtomicInteger();
        VaultTokenSupplier supplier = () ->
            Mono.fromSupplier(() -> {
                calls.incrementAndGet();
                return VaultToken.of("test-only");
            });

        Mono<VaultToken> token = supplier.getVaultToken();
        assertEquals(0, calls.get());

        StepVerifier.create(token)
            .assertNext(value -> assertNotNull(value))
            .verifyComplete();
        assertEquals(1, calls.get());

        StepVerifier.create(token)
            .expectNextCount(1)
            .verifyComplete();
        assertEquals(2, calls.get());
    }

    @Test
    void supplierErrorIsPropagated() {
        VaultTokenSupplier broken = () ->
            Mono.error(new IllegalStateException("Auth unavailable"));

        StepVerifier.create(broken.getVaultToken())
            .expectError(IllegalStateException.class)
            .verify();
    }
}
~~~

This test does not prove non-blocking I/O because `fromSupplier` only constructs an object here. To verify the event loop is never blocked, use an intentionally slow HTTP stub, inspect active threads/latency, or use a tool like BlockHound; never rely on `Thread.sleep` on the event loop.

### Testing Concurrency and Caching

With `AuthenticationStepsOperator`, a test can subscribe 20 times in parallel to the publisher created by the operator; in some cases this triggers multiple login requests. Repeating the test through `ReactiveLifecycleAwareSessionManager` verifies that login requests **are coordinated** and finish cleanly.

Never compare tokens by printing real strings. Use `StepVerifier`, assert non-null tokens and request counts on a mock server, and keep tokens out of snapshots, exception messages, and CI logs.

## 10. Integration Testing from AppRole to KV v2

Integration tests should run against a Vault lab with real **AppRole** and KV v2, supplying source credentials safely. Create two dummy secrets:

~~~bash
# Execute using a Vault administrative identity in the test environment.
vault secrets enable -path=secret -version=2 kv
vault auth enable -path=approle approle

vault kv put -mount=secret apps/orders/config endpoint=https://orders.example.org
vault kv put -mount=secret apps/payments/config endpoint=https://payments.example.org
~~~

The two `enable` commands are only needed if the mounts do not already exist. Create `orders-only.hcl` and load the policy:

~~~hcl
path "secret/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

~~~bash
vault policy write orders-only orders-only.hcl
vault write auth/approle/role/orders-service \
  token_policies=orders-only \
  token_ttl=15m \
  token_max_ttl=1h \
  secret_id_num_uses=10 \
  secret_id_ttl=30m
~~~

Read `role_id` and generate `secret_id` using an authorized test identity, then pass both values via `AppRoleCredentialSource`. **Do not** copy them into the repo, terminal logs, or screenshots. With `secret_id_num_uses=10`, re-logins consume quota, so tests must always track actual login counts.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| AUTH-01 | Valid AppRole, `VaultTokenSupplier` subscribed | Vault issues token; token is not logged. |
| AUTH-02 | Invalid RoleID/SecretID | `Mono` terminates with auth error; no fallback to root token. |
| AUTH-03 | No active session, multiple concurrent KV requests | Session manager coordinates login rather than minting one token per request. |
| KV-01 | Token `orders-only` reads `apps/orders/config` | PASS, matches dummy test data. |
| KV-02 | Same token reads `apps/payments/config` | **DENY** by ACL; must assert `403` error. |
| TTL-01 | Login token nears TTL and is renewable | Manager renews valid token per backend capability. |
| TTL-02 | Token is no longer renewable, source credentials valid | Manager re-logs in to acquire the next token. |
| TTL-03 | SecretID exhausts use count when re-login is needed | Login fails clearly; app reports unhealthy without falling back to a default secret token. |
| ERR-01 | Vault timeout or TLS mismatch | Pipeline returns transport error and performs bounded retries if appropriate. |
| CANCEL-01 | Caller cancels a request waiting on login | No fake response emitted; inspect audit logs to see if backend issued a token. |

**Do not treat every failed request as proof of a working ACL.** A `404` from a wrong path, DNS error, or TLS error does not mean Vault denied permissions on the token. When verifying `403`, inspect the failing endpoint or run `vault token capabilities secret/data/apps/payments/config` using the workload's own token (never the root token).

### Lifecycle Testing and Observability

Track counts of logins, renewals, re-logins, token acquisition latency, auth errors vs. KV errors, open HTTP connections, and latency when Vault is unavailable. Test TTLs using short-lived lab configurations rather than infinite `sleep` loops or revoking production tokens. For dynamic tokens, also verify effects on separate secret leases; **a successful re-login does not mean database credentials were rotated**.

## 11. Design Checklist, Exercises, and References

### Pre-Production Checklist

- [ ] Selected an auth method matching workload identity; Vault auth role validates audience/namespace/claims or AppRole secret.
- [ ] `VaultTokenSupplier` uses reactive-compatible I/O; zero `.block()` calls on event-loop threads.
- [ ] `AuthenticationStepsOperator` uses a Vault client with CA/hostname verification, HTTP timeouts, and standard endpoints.
- [ ] A shared `ReactiveSessionManager` coordinates logins, token reuse, and TTL handling.
- [ ] Verified token renewability/max TTL and source credential refresh; proper shutdown/revoke logic exists.
- [ ] `ReactiveVaultTemplate` accesses only validated paths; no token leakage via external URLs, logs, or wrong-host headers.
- [ ] Tested concurrency, timeouts, cancellation, login denial, and ACL denial at secret endpoints.
- [ ] Token TTLs, dynamic secret leases, and PKI certificate TTLs are managed as distinct lifecycles.
- [ ] Metrics/audits contain no JWTs, RoleIDs/SecretIDs, tokens, or plaintext secrets.

### Self-Assessment Questions

1. Why is `VaultTokenSupplier` a functional interface whose `getVaultToken()` returns `Mono<VaultToken>` instead of `VaultToken` directly?
2. Why is `Mono.fromSupplier` insufficient to guarantee that reading credentials will not block the event loop?
3. What is the difference between `AuthenticationSteps` and `AuthenticationStepsOperator`?
4. If the same login `Mono` is subscribed to three times, when might three separate logins occur?
5. How do `CachingVaultTokenSupplier` and `ReactiveLifecycleAwareSessionManager` differ in ensuring a token remains valid?
6. Why does `ReactiveVaultTemplate` read KV v2 via `opsForVersionedKeyValue("secret").get("apps/orders/config")` while the policy requires `secret/data/apps/orders/config`?
7. When login succeeds yet KV returns `403`, which layers should you inspect? Why shouldn't you retry with a root token?
8. Why does renewing a Vault login token not automatically renew dynamic database credentials or PKI certificates?

## Official Reference Sources

- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — VaultTokenSupplier](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/VaultTokenSupplier.html)
- [Spring Vault API — AuthenticationStepsOperator](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html)
- [Spring Vault API — ReactiveSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveSessionManager.html)
- [Spring Vault API — ReactiveLifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html)
- [Spring Vault API — ReactiveVaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)

**Conclusion:** `VaultTokenSupplier` is the reactive contract for obtaining Vault tokens; `AuthenticationStepsOperator` executes non-blocking login across authentication steps, and `ReactiveLifecycleAwareSessionManager` handles token reuse and lifetime management. Combine them with `ReactiveVaultTemplate`, least-privilege ACLs, and lifecycle testing so Java applications access Vault reliably without blocking the event loop.
