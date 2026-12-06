# ReactiveSessionManager and Renewal Management in Spring Vault

In a Java application using **Spring Vault** reactively, every KV secret read, Transit encryption operation, or PKI call requires a valid **Vault client token**. Logging in on every HTTP request increases load on Vault and complicates concurrency coordination; keeping one token forever risks TTL expiration or revocation. **`ReactiveSessionManager`** solves token provisioning in reactive pipelines, while **`ReactiveLifecycleAwareSessionManager`** adds **renewal**, re-login when needed, and session teardown.

This lesson belongs to the **Reactive API** chapter of the **SPRING_VAULT** module. Learners will distinguish `VaultTokenSupplier` and `ReactiveSessionManager`, examine the `LoginToken` lifecycle, combine `AuthenticationStepsOperator` with `ReactiveVaultTemplate`, handle token renewal errors, understand Vault TTL constraints, and design testing and monitoring without leaking credentials.

> **Scope:** This lesson focuses on the **lifecycle of tokens used to authenticate to Vault**. Leases for database credentials, PKI certificates, or dynamic secrets have **separate** renewal/rotation mechanisms; renewing a session token does not automatically renew every secret.

## 1. Why Is Session Management Needed in a Reactive Application?

A Reactor pipeline may handle hundreds of concurrent requests needing Vault secrets. Compare three approaches:

| Token approach | Issue or characteristic | Suitability |
| --- | --- | --- |
| Calling Vault login before **every** read. | Causes high auth traffic, mints redundant tokens, hard to coordinate under concurrency. | Only for special demos; **not** a production default. |
| Holding a fixed `VaultToken` in a field. | Few login requests, but no automatic TTL, revocation, or re-login handling. | Static tokens with an external rotation policy; use cautiously. |
| Using **`ReactiveSessionManager`**. | Reuses session tokens, acquires tokens via `Mono` when needed; lifecycle-aware implementations renew and re-authenticate. | Standard choice for `ReactiveVaultTemplate`. |

A `ReactiveVaultOperations.read(...)` returns `Mono<VaultResponse>`. Each subscription can trigger an HTTP request needing a token. The session manager ensures the app does not send redundant logins for concurrent requests and supplies a valid token within its capabilities.

~~~mermaid
sequenceDiagram
    participant Http as WebFlux handler
    participant Template as ReactiveVaultTemplate
    participant Session as ReactiveSessionManager
    participant Auth as AuthenticationStepsOperator
    participant Vault as HashiCorp Vault
    Http->>Template: read("secret/data/payments/config")
    Template->>Session: getSessionToken()
    alt No token yet
        Session->>Auth: getVaultToken()
        Auth->>Vault: Login via workload auth
        Vault-->>Auth: LoginToken and TTL
        Auth-->>Session: VaultToken
    else Active token already cached
        Session-->>Template: Reuse token
    end
    Session-->>Template: VaultToken
    Template->>Vault: GET secret (X-Vault-Token)
    Vault-->>Template: VaultResponse
    Template-->>Http: Result Mono
    Note over Session,Vault: Scheduler renews token when needed, not login per request
~~~

**Separation of roles:** `ReactiveVaultTemplate` is the API client; `ReactiveSessionManager` supplies tokens; the auth mechanism creates new tokens; **the Vault server decides** whether a token can be renewed and the actual TTL granted.

## 2. Foundational APIs: VaultTokenSupplier, ReactiveSessionManager, and ReactiveLifecycleAwareSessionManager

### 2.1. VaultTokenSupplier: A Reactive Token Source

`org.springframework.vault.authentication.VaultTokenSupplier` is a functional interface:

~~~java
@FunctionalInterface
public interface VaultTokenSupplier {
    Mono<VaultToken> getVaultToken();
}
~~~

`Mono<VaultToken>` represents obtaining a token, either a pre-existing token or one issued after an asynchronous login sequence. Upon subscription, the source may perform I/O.

`VaultTokenSupplier` **does not promise** session storage, renewal, or re-login. That belongs to a concrete implementation or wrapper layer.

### 2.2. ReactiveSessionManager: Session Contract

`org.springframework.vault.authentication.ReactiveSessionManager` extends `VaultTokenSupplier` and provides a default method:

~~~java
public interface ReactiveSessionManager extends VaultTokenSupplier {
    default Mono<VaultToken> getSessionToken() {
        // Illustrates how the default method delegates to the token supplier.
        return getVaultToken();
    }
}
~~~

This is **code illustrating the contract and default delegation**, not a verbatim copy from Spring Vault. In business code, call `getSessionToken()` when accessing session state directly. However, with `ReactiveVaultTemplate`, you normally **do not attach tokens to HTTP headers yourself**: the template pairs the session manager with the client to do so.

### 2.3. ReactiveLifecycleAwareSessionManager: Full Lifecycle Management

`ReactiveLifecycleAwareSessionManager` is the lifecycle-aware implementation, implementing:

- `ReactiveSessionManager` to supply tokens to reactive clients.
- `VaultTokenSupplier` via `getVaultToken()` returning `Mono<VaultToken>`.
- `DisposableBean` to release session resources according to implementation policy.
- `AuthenticationEventMulticaster` to publish authentication and error events.

Per Spring Vault 4.1.2 Javadoc, this class **synchronizes state in a thread-safe/lock-free manner**: if multiple threads request a token concurrently before a session exists, it acquires a token via the authentication method **once** for that batch instead of firing unnecessary parallel logins.

Once a token exists, the manager can **reuse** it and **renew it asynchronously** when TTL metadata is present. If the token cannot be renewed or has expired, the manager drops the token state so the next session request **triggers a fresh login**.

| Component | Primary role | Auto-renews token? |
| --- | --- | --- |
| `VaultTokenSupplier` | Creates or supplies `Mono<VaultToken>`. | **No, per contract**. |
| `AuthenticationStepsOperator` | Executes `AuthenticationSteps` non-blockingly on subscribe to log in. | Does not manage long-lived sessions/TTLs. |
| `CachingVaultTokenSupplier` | Caches tokens produced by a source. | **Not a lifecycle renewal manager**; caching alone is insufficient for short-TTL tokens. |
| `ReactiveSessionManager` | Session management interface for reactive components. | Depends on implementation. |
| **`ReactiveLifecycleAwareSessionManager`** | Caches/coordinates login, renewal, and re-login per TTL. | **Yes**, when token and Vault conditions allow. |

## 3. How Tokens Are Issued and Renewed

### 3.1. Login Returns a LoginToken Different from a Static Token

A Vault login via AppRole, Kubernetes, AWS IAM, or another workload mechanism may return:

~~~json
{
  "auth": {
    "client_token": "<VAULT_TOKEN_REDACTED>",
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service",
    "policies": ["default", "payments-read"]
  }
}
~~~

Spring Vault distinguishes:

| Type | Attached metadata | Management mechanism |
| --- | --- | --- |
| `VaultToken` | Wraps a token string; the base type does not necessarily carry TTL/renewability. | If needed, the session manager can query `auth/token/lookup-self` to populate metadata. |
| `LoginToken` | Token carrying TTL/renewable metadata from the login response. | The session manager can schedule renewal without an extra self-lookup just for initial TTL. |

Per Spring Vault Javadoc, **self-lookup for `VaultToken` is enabled by default** in the lifecycle-aware manager. `LoginToken` already has metadata from login, so it skips self-lookup for this purpose.

Self-lookup may call `auth/token/lookup-self` and **consume one token use** when the token has a `num_uses` limit. If permission for self-lookup is missing, Spring Vault degrades gracefully and skips renewal that lacks metadata. Therefore, check your token type and intended policies carefully instead of assuming a static token automatically has TTL tracking.

### 3.2. How Renewal Is Scheduled

When a token has a lease duration, `ReactiveLifecycleAwareSessionManager` schedules asynchronous renewal. **Spring Vault's current default triggers refresh about 5 seconds before token expiration**, per `LifecycleAwareSessionManagerSupport.REFRESH_PERIOD_BEFORE_EXPIRY` and the default refresh trigger.

This is library behavior per version Javadoc, **not** a guarantee that Vault tokens always live 5 seconds longer or that the server completes renewal within 5 seconds. On slow networks or very short token TTLs, consider a custom refresh trigger with adequate headroom.

~~~text
09:00  Vault issues LoginToken: TTL 30m, renewable=true
       Session manager holds token and serves Vault requests
       |
       v
09:29:55  Default refresh trigger scheduled (~5 seconds before expiry)
       |
       +-- Renew succeeds: Vault returns actual new TTL, reschedules
       |
       +-- Renew denied/expired: manager drops old state;
       |   next session request requires fresh login
       |
       +-- Transient network error: handled according to LeaseStrategy
           and active session policy
~~~

**Do not hardcode a 5-second schedule in business code based on the timeline above.** Scheduling is managed by the scheduler according to token TTL and trigger settings. Actual refresh timings depend on scheduler jitter, thread scheduling, network latency, Vault status, and renewal limits.

### 3.3. Vault, Not Reactor, Decides the Actual TTL

A self-renewal request to Vault looks like:

~~~http
POST /v1/auth/token/renew-self
X-Vault-Token: <CURRENT_TOKEN>
Content-Type: application/json

{"increment": "30m"}
~~~

`increment` is the **requested duration**, not a guarantee that Vault will grant 30 minutes. Vault enforces server/auth-mount/role max TTLs, explicit max TTLs, token types, and other constraints. For example:

- A normal token is issued with a 30-minute TTL at 09:00, with an effective max TTL of 2 hours.
- A renewal at 10:40 requests 60 more minutes, but the token only has about 20 minutes remaining before its 2-hour max lifetime.
- Vault may return a shorter TTL than requested; applications must use the **new TTL from Vault** rather than adding 60 minutes on a local clock.

`renewable: true` means **renewal can be attempted**, not that renewal succeeds forever. Periodic service tokens follow separate rules; batch tokens do not support renewal like service tokens. Revoked or expired tokens cannot be recovered by retrying `renew-self` indefinitely.

## 4. Setting Up ReactiveVaultTemplate via AbstractReactiveVaultConfiguration

Spring Vault provides `AbstractReactiveVaultConfiguration` to configure a shared client, session manager, and template. This is usually simpler than wiring constructors manually or managing token lifecycles yourself.

### 4.1. Java AppRole Example for Spring Vault 4.1+

The example below targets **Java 17+ and Spring Vault 4.1+**. AppRole must be enabled in Vault with `roleId` and `secretId` distributed securely to the workload. Never commit them to a repository.

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractReactiveVaultConfiguration;

@Configuration(proxyBeanMethods = false)
public class ReactiveVaultConfig extends AbstractReactiveVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String roleId = getEnvironment().getRequiredProperty("VAULT_ROLE_ID");
        String secretId = getEnvironment().getRequiredProperty("VAULT_SECRET_ID");

        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .roleId(RoleId.provided(roleId))
                        .secretId(SecretId.provided(secretId))
                        .build();

        return new AppRoleAuthentication(options, vaultClient());
    }
}
~~~

**Keep these points in mind:**

1. `AbstractReactiveVaultConfiguration` creates the `reactiveSessionManager()` and `reactiveVaultTemplate()` beans from this configuration.
2. Here `clientAuthentication()` returns an object implementing both `ClientAuthentication` and **`AuthenticationStepsFactory`**. `AppRoleAuthentication` satisfies both contracts.
3. Reactive configuration uses the auth method's `AuthenticationSteps` to perform **reactive** login, rather than calling blocking `ClientAuthentication.login()` on the event loop.
4. `vaultClient()` serves synchronous auth mechanisms when needed; the reactive infrastructure builds its own reactive client and token supplier from its configuration.
5. `getEnvironment()` reads bootstrap configuration. In production, `roleId`/`secretId` must come from a secure secret source; environment variables are illustrative, not a complete security solution.
6. `VaultEndpoint` must use HTTPS with proper CA/truststore verification. This snippet omits full proxy, TLS, timeout, and Vault namespace setup; real deployments must add them.
7. With Spring Cloud Vault/WebFlux, prefer compatible auto-configuration if already present; **do not define a second session manager** for the same client unintentionally.

An auth method implementing `ClientAuthentication` **without** `AuthenticationStepsFactory` may not work out of the box with default reactive configuration. For instance, some cloud integrations rely on blocking SDKs; check actual reactive support for your auth method rather than assuming the presence of `WebClient` makes the entire login non-blocking.

### 4.2. Framework-Managed Bean Lifecycle

When the template bean is built from Spring configuration:

~~~text
AbstractReactiveVaultConfiguration
   -> VaultEndpoint / TLS / HTTP client
   -> AuthenticationStepsFactory / VaultTokenSupplier
   -> ReactiveLifecycleAwareSessionManager (ReactiveSessionManager)
   -> ReactiveVaultTemplate (ReactiveVaultOperations)
   -> Service using Mono/Flux
~~~

Token management belongs to the session manager; business code should not manually call `auth/token/renew-self` alongside the manager's scheduler. Doing so can desynchronize tracked TTLs across threads.

## 5. Wiring the Manager Manually for Fine-Grained Control

If an application does not use `AbstractReactiveVaultConfiguration` or needs custom triggers/metrics, Spring Vault 4.1+ offers the constructor:

~~~java
new ReactiveLifecycleAwareSessionManager(
        VaultTokenSupplier authentication,
        TaskScheduler taskScheduler,
        ReactiveVaultClient reactiveVaultClient);
~~~

Example assembly helper (assuming `AuthenticationSteps` and dependencies are provided):

~~~java
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.authentication.ReactiveLifecycleAwareSessionManager;
import org.springframework.vault.authentication.ReactiveSessionManager;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.web.reactive.function.client.WebClient;

public final class ReactiveSessionSetup {

    public static ReactiveSessionManager create(
            AuthenticationSteps authenticationSteps,
            TaskScheduler scheduler,
            ReactiveVaultClient vaultClient,
            WebClient externalWebClient) {

        VaultTokenSupplier loginSupplier =
                new AuthenticationStepsOperator(
                        authenticationSteps, vaultClient, externalWebClient);

        ReactiveLifecycleAwareSessionManager manager =
                new ReactiveLifecycleAwareSessionManager(
                        loginSupplier, scheduler, vaultClient);

        manager.addErrorListener(event -> {
            // Separate login / renew / revoke errors by event type.
            // Never log full events, tokens, or HTTP response bodies.
            String type = event.getClass().getSimpleName();
            String causeType = event.getException()
                    .getClass().getSimpleName();
            System.err.printf("Vault auth error: %s, %s%n",
                    type, causeType);
        });

        return manager;
    }
}
~~~

Key takeaways:

- `AuthenticationStepsOperator` is a `VaultTokenSupplier` using **reactive HTTP**; login requests fire when the pipeline is subscribed.
- `TaskScheduler` drives scheduled refreshes; this is a **lifecycle scheduler**, not a recommendation to call `Thread.sleep` inside reactive pipelines.
- `ReactiveVaultClient` is the **Vault-specific client**; the second `WebClient` handles external non-Vault HTTP steps when an auth flow needs them.
- `ReactiveLifecycleAwareSessionManager` emits events for login/renew/revoke; callbacks must be lightweight and log only non-sensitive metadata.
- When wiring manually, connect the **same manager** to a version-compatible reactive template, and let Spring manage `DisposableBean.destroy()`. The snippet above illustrates **wiring the manager**, not full application bootstrapping.

Never create a new manager **per HTTP request**, as token caching/renewal cannot be shared and it will mint excessive tokens that may not be revoked in time. An application-scoped or appropriately scoped bean reuses the manager across requests.

### 5.1. WebClient Constructors and Version Differences

Spring Vault versions prior to 4.1 can use:

~~~java
new ReactiveLifecycleAwareSessionManager(
        authenticationSupplier, scheduler, webClient);
~~~

In **4.1+**, the constructor accepting `ReactiveVaultClient` for Vault HTTP is the new option; the `WebClient` constructor remains in the Javadoc. `AuthenticationStepsOperator` also gained `(AuthenticationSteps, ReactiveVaultClient, WebClient)` in 4.1.

Do not copy a 4.1 constructor into a 3.x project and conclude the API is broken. Always check the BOM-locked dependencies and Javadoc for your running version.

### 5.2. Customizing Token Self-Lookup and Refresh Triggers

`ReactiveLifecycleAwareSessionManager` extends `LifecycleAwareSessionManagerSupport`, providing:

- `setTokenSelfLookupEnabled(boolean)`: enables/disables self-lookup for `VaultToken` (enabled by default; `LoginToken` skips this lookup).
- `setLeaseStrategy(LeaseStrategy)`: controls renewal error handling via library strategies rather than retrying every business request manually.
- Constructor taking `LifecycleAwareSessionManagerSupport.RefreshTrigger`: adjusts when refreshes trigger, especially when more than 5 seconds of lead time is needed.
- `addAuthenticationListener(...)`, `addErrorListener(...)`: observe authentication events.

Configure these options **before the session manager begins serving requests**. When customizing triggers or error strategies, test against a real Vault; a trigger firing too late can let tokens expire before renewal completes.

## 6. Using ReactiveVaultOperations Without Blocking the Event Loop

Once beans are configured, business code should depend on `ReactiveVaultOperations` rather than fetching tokens and calling `WebClient` directly.

### 6.1. Reading KV v2 with Reactor Mono

~~~java
import java.util.Map;

import reactor.core.publisher.Mono;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSecretService {

    private final ReactiveVaultOperations vault;

    public PaymentSecretService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> loadGatewayUrl() {
        return vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("payments/config")
                .switchIfEmpty(Mono.error(new IllegalStateException(
                        "KV secret payments/config not found")))
                .map(this::requireGatewayUrl);
    }

    private String requireGatewayUrl(VaultResponse response) {
        Map<String, Object> data = response.getData();
        Object raw = data == null ? null : data.get("gateway-url");

        if (!(raw instanceof String value) || value.isBlank()) {
            throw new IllegalStateException(
                    "Secret is missing a valid gateway-url");
        }

        return value;
    }
}
~~~

Explanation:

1. `opsForKeyValue("secret", KeyValueBackend.KV_2)` maps logical path `payments/config` to the KV v2 API.
2. `get(...)` returns `Mono<VaultResponse>`; when the path is missing it may return `Mono.empty()`, so use `switchIfEmpty(...)` if the secret is mandatory.
3. `map(...)` validates data types without calling `block()`.
4. `ReactiveVaultTemplate` sends the Vault token supplied by the session manager; the application does not attach `X-Vault-Token` manually.
5. The token needs the `read` capability on **`secret/data/payments/config`** in KV v2. Successful login does not imply permission to read every secret.

In a WebFlux handler, return `Mono<String>` directly or map it into a response DTO. **Never return real secret values in public APIs**; here the URL is just a non-sensitive configuration field. For passwords or API keys, pass them securely to internal consumers and never write them to responses or logs.

### 6.2. Avoiding Blocking and Manual Subscribes

~~~java
// Do not do this inside a WebFlux handler:
String url = paymentSecretService.loadGatewayUrl().block();

// Also avoid firing a detached subscribe and returning immediately:
paymentSecretService.loadGatewayUrl().subscribe();
~~~

`block()` stalls the thread and can throw exceptions on non-blocking event loops. Manual `subscribe()` in a handler removes error handling, cancellation, and request lifecycle management from WebFlux's pipeline.

The right pattern is to **return `Mono`/`Flux`** to the framework, or chain further work with `flatMap` / `map`. For an API that has no reactive support and must block, isolate it on a scheduler dedicated to blocking I/O after evaluating impact; never equate "wrapping in a Mono" with non-blocking.

### 6.3. Considerations When Retrying Business Operations

`Mono.retry(...)` or `retryWhen(...)` **re-subscribes** to the pipeline, generating extra HTTP requests. For KV reads, bounded retries on transient failures may be appropriate; for `write`, Transit, or PKI, verify endpoint idempotency before adding automatic retries.

Never use `retryWhen(Retry.indefinitely())` to "guarantee token renewal". If a token loses ACL permissions, is revoked, or its role can no longer log in, infinite retries generate needless load and mask configuration errors.

## 7. Renewal Failures: Handling Model and Re-Authentication

The reactive session manager can encounter failures at three stages:

1. **Login failure**: invalid/expired workload credentials, deleted role, or Vault unavailable.
2. **Renew failure**: token revoked, expired TTL, missing permission, max TTL reached, or network/server error.
3. **Revoke failure**: during session teardown when revocation is denied or unreachable.

Per Spring Vault Javadoc, if renewal encounters a **client-side error such as permission denied**, the manager treats the old token as invalid/revoked and **clears the token state**, so the next session request attempts a fresh login. There is no guarantee every error self-heals: if the workload identity or Vault policy is broken, the new login will also fail.

~~~mermaid
flowchart TD
    A[ReactiveVaultOperations needs session] --> B{Valid token cached?}
    B -->|No| C[Reactive auth flow fetches new token]
    C --> D{Login succeeded?}
    D -->|No| E[Mono error, observe and fail safely]
    D -->|Yes| F[Cache token + compute TTL]
    B -->|Yes| F
    F --> G[Vault API returns result per ACL]
    F --> H[Scheduler reaches renewal time]
    H --> I{Renew succeeded?}
    I -->|Yes| J[Receive actual TTL, reschedule]
    J --> F
    I -->|No, token rejected| K[Discard old token state]
    K --> C
    I -->|Transient error| L[Handle per LeaseStrategy and deadline]
    L --> H
~~~

This is an **explanatory model**, not a public state-machine API. Exact event timing and token re-issuance depend on error type, token type, refresh trigger, and implementation.

### 7.1. Difference Between Auth Errors and Secret Permission Errors

| Error | Failing layer | Diagnosis and response |
| --- | --- | --- |
| `auth/token/renew-self` returns 403 | Session renewal. | Check token validity, renew capability, and max TTL; manager may need to re-login. |
| `auth/approle/login` returns 403 | Workload login. | RoleId/SecretId invalid or expired, or role/policy misconfigured; fix credentials/role. |
| `secret/data/payments/config` returns 403 | KV ACL. | Token may still be valid but lacks read permission on the path; renewing the token will **not** grant extra permissions. |
| `auth/token/lookup-self` returns 403 | Token metadata lookup. | Missing lookup permission or bad token; do not assume all other Vault APIs are blocked. |
| Timeout/502/503 during renew | Network/Vault availability. | Potentially transient; distinguish from token revocation, avoid retry storms. |
| Login succeeds, dynamic DB credential expires | Secret lease lifecycle. | Needs dedicated lease/rotation handling; do not just renew the session token. |

### 7.2. Avoid Triggering Concurrent Renewals from Business Code

`ReactiveLifecycleAwareSessionManager` exposes public `renewToken(): Mono<VaultToken>` and `revoke(): Mono<Void>`. These support lifecycle management and deliberate administrative scenarios, and should **not** be called on every HTTP request.

Example for observing renewal **in a lab** with an initialized manager:

~~~java
Mono<String> result = manager.renewToken()
        .map(token -> "Token renewed or acquired successfully")
        .switchIfEmpty(Mono.just("No new token to report"))
        .onErrorResume(error ->
                Mono.just("Renewal was denied or failed"));
~~~

This snippet illustrates handling status **without printing the token**, not a recommendation to manage renewals outside the scheduler. In production, let the manager own the lifecycle and use authentication events for monitoring.

If multiple components concurrently force renewals and re-logins, they can update state out of sync and race with background refreshes.

## 8. Authentication Events and Error Observability

`ReactiveLifecycleAwareSessionManager` publishes authentication events. You can register:

- `addAuthenticationListener(...)`: login/renew/revoke events per the API.
- `addErrorListener(...)`: `AuthenticationErrorEvent` and subtypes like `LoginFailedEvent`, `LoginTokenRenewalFailedEvent`, and `LoginTokenRevocationFailedEvent`.
- `AuthenticationErrorEvent.getException()`: the root cause, though **never log full messages/stack traces** if they might contain sensitive values.

Minimal listener example during configuration, before the manager starts serving requests:

~~~java
manager.addErrorListener(event -> {
    String eventType = event.getClass().getSimpleName();
    String failureType = event.getException()
            .getClass().getSimpleName();

    // Log only error-type labels, never tokens or response bodies.
    metrics.recordAuthFailure(eventType, failureType);
});

manager.addAuthenticationListener(event -> {
    metrics.recordAuthenticationEvent(
            event.getClass().getSimpleName());
});
~~~

This assumes `metrics` is a configured application abstraction; class/event names are kept as low-cardinality labels. Callbacks may fire on request threads or background schedulers: never run long blocking I/O inside listeners.

### 8.1. Useful Metrics

| Suggested metric | Meaning | Never put in labels |
| --- | --- | --- |
| `vault_auth_login_success_total` | Successful logins by auth method. | JWT, SecretID, Vault token. |
| `vault_auth_login_failed_total` | Failed logins by cause category. | Raw exception message or body. |
| `vault_token_renew_success_total` | Successful renewals. | Client token, token accessor. |
| `vault_token_renew_failed_total` | Failed or impossible renewals. | Raw lease ID, token. |
| `vault_token_ttl_seconds` | Current or latest reported TTL from a trusted source. | Credential values. |
| `vault_relogin_total` | Re-login frequency; spikes may indicate session loss. | Unnecessarily granular workload identities. |

Not every metric is emitted out of the box by Spring Vault; this table lists **application observability recommendations**. Avoid double-counting the same event in both listeners and HTTP filters if both telemetry sources are enabled.

### 8.2. Preventing Token Leakage via Reactor Hooks

Common credential leak vectors:

- `.log()` on `Mono<VaultToken>` or full login responses.
- `doOnNext(token -> logger.info("{}", token))`.
- Logging the `X-Vault-Token` request header in `WebClient` filters or reverse proxies.
- Reactor Context or tracing baggage inadvertently carrying JWTs, Tokens, or AppRole SecretIDs.
- `onErrorResume` wrapping raw HTTP request/response bodies inside exceptions.

Record metrics/traces using only operation names, normalized endpoints, status codes, numeric TTLs, and sanitized exception types. Never expose tokens via logs, Java exceptions, HTTP responses, or metric tags.

## 9. Shutdown and Revoke: When Does Spring Vault Revoke Tokens?

`ReactiveLifecycleAwareSessionManager` implements `DisposableBean`. During session teardown, the manager can revoke a **`LoginToken`** issued by login-based authentication (when it is a **service token**), and stop scheduled renewals. Static `VaultToken`s are not automatically revoked by Spring Vault like `LoginToken`s.

| Token type | When session manager stops | What to watch |
| --- | --- | --- |
| `LoginToken` service token from auth method | Can be revoked by lifecycle when the manager is destroyed. | Shutdown needs sufficient grace period and connectivity to send revoke. |
| Pre-supplied `VaultToken` | Not auto-revoked by the lifecycle manager per library rules. | Token owner needs an independent rotation/revocation workflow. |
| Batch token | Does not support renewal or lifecycle revocation like service tokens. | Use appropriate TTLs and auth methods. |
| Dynamic secret lease | Managed by the secret lease mechanism. | Revoking the parent token may trigger revocation of associated leases. |

Spring Vault exposes `revoke(): Mono<Void>` for programmatic reactive revocation; `revokeNow()` is a synchronous/blocking call used during resource teardown—**never invoke it on a WebFlux event loop**.

During rolling updates, evaluate the interplay between old tokens, secret leases, shutdown grace periods, and in-flight requests. Do not assume every Vault revoke call succeeds if a pod is killed immediately after sending the signal.

## 10. Distinguishing Token Sessions from Dynamic Secret Leases

A core principle of the Spring Vault module is managing **two independent lifecycles**:

| Subject | Where TTL is read | Renewal or replacement | Impact on application |
| --- | --- | --- | --- |
| Vault session token | `auth.lease_duration` at login; `auth/token/lookup-self` returns `data.ttl`. | `ReactiveLifecycleAwareSessionManager`, `auth/token/renew-self`, re-login. | Keeps Vault API requests authorized. |
| Dynamic database credential | `lease_id`, `lease_duration`, `renewable` from `database/creds/...`. | Secret lease renewal/rotation, `SecretLeaseContainer` or compatible mechanism. | JDBC pool/client must update username/password when credentials rotate. |
| Static KV v2 secret | No dynamic lease renewal like database creds. | Write a new KV version or refresh per app policy. | Config/credentials require application-level reload. |
| PKI certificate | Separate TTL/lease and X.509 validity. | Re-issue cert / rotate keys per PKI policy. | TLS handshakes use valid certificates. |

**No `ReactiveSessionManager` automatically pushes a rotated database password into a Hikari pool.** In Spring Vault, `SecretLeaseContainer` manages dynamic secret leases and rotation events; when integrating with a reactive app, identify which parts are blocking and bridge them via suitable adapters/schedulers.

If a token is revoked, child leases linked to it may also be revoked. Once the manager re-logs in successfully, ensure old credentials no longer depend on the previous token and reload secrets if necessary.

## 11. Testing Reactive Sessions and Renewal

To verify behavior, split tests into **reactive flow unit tests** and **real Vault server integration tests**. Never run production auth with a root token just for testing.

### 11.1. Unit Test: Lazy Token Supplier

A `VaultTokenSupplier` using `Mono.defer` demonstrates computing the source only upon subscription:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.support.VaultToken;

AtomicInteger created = new AtomicInteger();

VaultTokenSupplier supplier = () -> Mono.defer(() -> {
    created.incrementAndGet();
    return Mono.just(VaultToken.of("unit-test-only-not-a-real-token"));
});

// Not yet subscribed: Supplier has not executed.
if (created.get() != 0) {
    throw new AssertionError("Supplier executed too early");
}

StepVerifier.create(supplier.getVaultToken())
        .expectNextCount(1)
        .verifyComplete();

if (created.get() != 1) {
    throw new AssertionError("Supplier did not execute at the expected time");
}
~~~

This tests the **supplier contract**, not whether a session manager caches or renews tokens. `reactor-test` is a test dependency and is not needed at runtime.

### 11.2. Integration Tests with a Real Vault

Use an isolated test Vault (e.g., Testcontainers if appropriate), a workload role with a short TTL that still leaves room for scheduler and network delays, a minimal policy, and a KV v2 secret.

| Scenario | Setup | What to verify |
| --- | --- | --- |
| Initial login | No token yet; multiple `Mono`s access Vault concurrently. | Login is coordinated without minting unbounded tokens under concurrency. |
| Session reuse | Two KV reads within a valid TTL window. | Does not log in on **every** request; reads succeed via session manager. |
| Renewable token | Service token with TTL and renew permission. | Renewal event fires, new TTL received, post-renew reads succeed. |
| Reached max TTL | Service token nearing max lifetime. | Renewal stops extending; manager clears session and can re-login. |
| Non-renewable token | `renewable=false` or batch token. | Does not keep attempting renewal; acquires fresh token via auth when needed. |
| Revoked token | Revoke token on Vault mid-test. | Subsequent API calls hit auth error; if auth method remains valid, next attempt can re-login. |
| Missing KV permission | Valid login token lacking `read` on path. | KV 403; **not** mistakenly treated as a reason to renew the token. |
| Self-lookup unauthorized | `VaultToken` where ACL blocks lookup-self. | Graceful fallback per library behavior; does not assume a default TTL. |
| Vault temporarily unavailable | Temporarily block connectivity in test env. | Mono error and authentication error event; recovers with sensible retry/backoff. |
| Shutdown | Session manager destroyed by Spring context. | Verify `LoginToken` revocation flow without blocking the event loop. |

**Time-testing note:** Reactor's `VirtualTimeScheduler` does not automatically control Spring's `TaskScheduler`. To write deterministic unit tests for renewal schedules, inject a fake/test scheduler; do not assume `StepVerifier.withVirtualTime` alone drives all session manager timers.

### 11.3. Scenario Exercises

**Scenario A.** An application constructs a new `ReactiveLifecycleAwareSessionManager` on every WebFlux request. Concurrent requests arrive and create hundreds of tokens. What is wrong?

**Answer:** The session manager must be shared across the appropriate application/session scope. Creating one per request breaks caching/coalescing and leaks tokens, renewal schedules, and revocations.

**Scenario B.** `renewable=true` and the token lives for 30 minutes. 5 seconds before expiry, Spring Vault sends a renew request, and Vault only extends it by 10 seconds. Can we assume the session lives another 30 minutes?

**Answer:** No. Vault determines the actual TTL; renewal may be capped by max TTL or explicit max TTL. The manager must use the returned TTL and prepare to re-login once renewal stops extending.

**Scenario C.** A WebFlux handler calls `reactiveVaultOperations.read(...).block()` to "be sure we got the secret". Is this the proper way to use ReactiveSessionManager?

**Answer:** No. `block()` stalls the event loop and defeats reactive execution. Return `Mono`/`Flux` or chain with `flatMap`, and let the template/session manager supply the token upon subscription.

**Scenario D.** After re-logging in, `ReactiveVaultOperations` can read KV again, yet the database connection pool keeps failing with old credentials. Why?

**Answer:** Re-logging in only replaces the **Vault session token**. Database credentials are secrets with their **own lease**, which must be re-acquired/rotated and applied to the running connection pool.

**Scenario E.** `CachingVaultTokenSupplier` already stores the token. Can it replace `ReactiveLifecycleAwareSessionManager` and provide automatic renewal?

**Answer:** No. Caching only stores the token; TTL-aware renewal and re-login require the lifecycle manager or an equivalent mechanism. Long-cached expired tokens will cause 403 errors.

**Scenario F.** All KV requests return 403 because the policy lacks `read`, so the team adds retries and forces token renewals. Will that fix it?

**Answer:** No. This is an ACL issue on the API path, not an expired token. Fix the policy/role/path with least privilege instead of rotating tokens endlessly to mask permission failures.

## 12. Summary and Official Documentation

- **`ReactiveSessionManager`** is the session-management contract for `ReactiveVaultTemplate`; `VaultTokenSupplier` supplies `Mono<VaultToken>`.
- **`ReactiveLifecycleAwareSessionManager`** provides caching/coordination for concurrent logins, **asynchronous renewal**, and conditional re-login when a token is no longer usable.
- `LoginToken` carries TTL/renewability; a basic `VaultToken` may require `lookup-self` (enabled by default), which consumes token uses and depends on ACLs.
- Spring Vault's default refresh trigger fires roughly **5 seconds before token expiration**; slower environments may need an adjusted trigger. **Vault always decides the final TTL and max TTL**.
- `AbstractReactiveVaultConfiguration` wires authentication steps, the reactive session manager, and the template; you rarely need to hand-roll token caching or renewal.
- In Spring Vault **4.1+**, `AuthenticationStepsOperator` and `ReactiveLifecycleAwareSessionManager` accept `ReactiveVaultClient` in constructors; older versions require checking the matching Javadoc.
- **Never `block()` or manually `subscribe()` in handlers.** Return `Mono`/`Flux` and use bounded retries only for transient errors.
- **Token renewal is distinct from secret lease renewal.** When database credentials or certificates change, consumers need their own rotation mechanism.
- Never log bearer tokens, JWTs, AppRole SecretIDs, or sensitive HTTP responses; test with workload tokens and least-privilege policies.

Official reference sources:

1. [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html): reactive client, template, session management.
2. [Spring Vault – Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): LoginToken, renewal, and authentication steps.
3. [Spring Vault – ReactiveSessionManager Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveSessionManager.html): reactive session contract.
4. [Spring Vault – ReactiveLifecycleAwareSessionManager Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html): caching, concurrency, renewal, revocation, error handling.
5. [Spring Vault – LifecycleAwareSessionManagerSupport Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManagerSupport.html): refresh trigger, self-lookup, lease strategy.
6. [Spring Vault – AbstractReactiveVaultConfiguration Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html): configuring session manager and reactive template.
7. [Spring Vault – AuthenticationStepsOperator Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html): reactive login flow and VaultTokenSupplier.
8. [HashiCorp Vault – Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): TTL, max TTL, renewability, and token types.

Understanding the exact boundaries between **reactive token suppliers**, **session managers**, **Vault server TTLs**, and **secret leases** helps Spring Vault applications avoid duplicate logins, mistimed renewals, blocked event loops, and stale credentials.
