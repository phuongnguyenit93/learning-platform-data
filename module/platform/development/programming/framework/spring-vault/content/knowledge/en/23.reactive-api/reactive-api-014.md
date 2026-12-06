# Closing Clients, Session Managers, and Background Resources

Java applications using the **Spring Vault Reactive API** usually create more than a `ReactiveVaultTemplate` to read KV secrets. Behind a `Mono`/`Flux` call sit **actively renewed Vault tokens**, HTTP connection pools, event-loop threads, timers or `TaskScheduler`s, application-created subscriptions, and possibly containers managing **dynamic secret leases** or **PKI certificates**. Shutting down an application while overlooking these resources can leave threads alive, continue sending renewal requests after serving stops, expose tokens via extended lifetimes, or disrupt other apps sharing a client.

This lesson in the **Reactive API** chapter focuses on: **"What must be closed, who owns it, and in what order?"** In the **SPRING_VAULT** module, the answer also touches workload authentication, Vault token policies, token/lease lifecycles, Transit encryption, PKI, error handling, observability, and integration testing.

**Core message:** `ReactiveVaultTemplate` does not own all underlying resources. There is no single `reactiveVaultTemplate.close()` call to tear down the entire stack. You must manage **subscriptions**, **sessions/tokens**, **secret/certificate lifecycles**, **schedulers**, and **HTTP transport** individually according to application ownership.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ReactiveVaultTemplate`, `ReactiveVaultClient`, `WebClient`, `ReactiveSessionManager`, and `ReactiveLifecycleAwareSessionManager`.
2. Identify which components have `destroy()`, `stop()`, `dispose()`, or `revoke()` lifecycles, and which lack a dedicated close API.
3. Explain why **cancelling a subscription** differs from **revoking a Vault token** and from **closing a connection pool/event loop**.
4. Design an ordered shutdown so network transport is not severed before revoking tokens or leases.
5. Use `ReactorResourceFactory` to scope Reactor Netty resources to one Spring context without closing shared resources by mistake.
6. Handle interactions with `SecretLeaseContainer`, `CertificateContainer`, scheduled token renewals, and single-use credentials.
7. Test shutdown with in-flight requests, unreachable Vault, context restarts, and multiple contexts sharing HTTP resources.

## 2. Resource and Ownership Map

```mermaid
flowchart TD
    App["Spring ApplicationContext"] --> Controller["Request handler / Service"]
    Controller --> Template["ReactiveVaultTemplate"]
    Template --> Session["ReactiveSessionManager"]
    Template --> Client["ReactiveVaultClient / WebClient"]
    Session --> Auth["VaultTokenSupplier / AuthenticationSteps"]
    Session --> Timer["TaskScheduler (token renew)"]
    Client --> Http["ClientHttpConnector"]
    Http --> Pool["HTTP pool + event loops"]
    App --> Poll["App-created Flux subscription"]
    Poll --> Template
    App --> Lease["SecretLeaseContainer (if present)"]
    App --> Cert["CertificateContainer (if present)"]
    Lease --> Timer
    Cert --> Timer
```

Each arrow denotes a **usage/dependency** relationship, not necessarily ownership. For example, a `WebClient` may use global `Reactor Netty HttpResources`, so destroying one Spring bean does not entitle it to close a pool serving other clients.

| Component | Role | Appropriate teardown |
| --- | --- | --- |
| `ReactiveVaultTemplate` / `ReactiveVaultOperations` | Builds `Mono`/`Flux` for KV, Transit, sys... | **No dedicated `close()`**; stop using it and close dependencies you own |
| `ReactiveVaultClient` (Spring Vault 4.1+) | Reactive HTTP client for Vault | **No dedicated `close()`**; lifecycle lives in HTTP connector/resources |
| `WebClient` | HTTP client sending requests | No `close()`; manage underlying HTTP resources |
| `ReactiveSessionManager` | Contract supplying/reusing Vault tokens | Depends on implementation; not every manager has `destroy()` |
| `ReactiveLifecycleAwareSessionManager` | Logs in, caches, schedules renew/re-login | `DisposableBean.destroy()`; supports `revoke()` and `revokeNow()` |
| `TaskScheduler` / `ThreadPoolTaskScheduler` | Runs token, lease, and certificate renewal jobs | Shut down **app-owned** schedulers after stopping producers |
| `SecretLeaseContainer` | Renews/rotates dynamic secret leases | `stop()` stops jobs; `destroy()` stops and **revokes leases** per contract |
| `CertificateContainer` | Tracks and rotates PKI certificates | `stop()`/`destroy()` stops rotation |
| `Disposable` from `Flux.subscribe(...)` | App-initiated subscription | Call `dispose()`, or bind subscription to a bean lifecycle |
| `ReactorResourceFactory` | Manages Reactor Netty event loops/pools | Let Spring manage `Lifecycle`/`DisposableBean`; closes on context close |

**Ownership rule:** resources **created by Spring Boot or `AbstractReactiveVaultConfiguration` as beans** should be managed by `ApplicationContext`. Resources **manually `new`-ed outside the container** must have an explicit owner and close workflow. Never close the same resource both manually and again through Spring.

## 3. Reactive Does Not Mean Cleanup-Free

In Reactor, many computations are **lazy**: creating a `Mono<VaultResponse>` has not sent HTTP yet, and `Flux.interval(...)` keeps emitting events as long as its subscription stays active.

```java
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

final class ReactiveReadExample {
    Mono<VaultResponse> declareRead(ReactiveVaultOperations vault) {
        // Creates publisher only; no HTTP request sent yet.
        return vault.read("secret/data/payment/runtime");
    }
}

// Publisher activates only when subscribed.
```

In WebFlux applications, user HTTP requests carry framework-managed subscriptions. However, **background jobs** subscribed manually by the app—such as polling Vault every 60 seconds—need an explicit handle to cancel.

### Example Subscription Requiring Shutdown Cleanup

```java
import java.time.Duration;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class VaultConfigurationPoller implements DisposableBean {
    private final Disposable polling;

    public VaultConfigurationPoller(ReactiveVaultOperations vault) {
        this.polling = Flux.interval(Duration.ZERO, Duration.ofMinutes(1))
                .concatMap(tick ->
                        vault.read("secret/data/payment/runtime")
                                .doOnError(this::recordErrorSafely)
                                .onErrorResume(error -> Mono.empty()))
                .subscribe(this::applyWithoutLoggingSecrets);
    }

    private void applyWithoutLoggingSecrets(VaultResponse response) {
        // Apply validated data; never log secret payloads.
    }

    private void recordErrorSafely(Throwable error) {
        // Record error category, status code, request ID (if safe).
    }

    @Override
    public void destroy() {
        polling.dispose(); // Stop ticks and cancel active subscription.
    }
}
```

This is a **bean lifecycle example**, not a recommendation to poll KV v2 secrets in every application. If declared as a `@Bean` or `@Component` managed by Spring, `DisposableBean.destroy()` runs when the context closes.

`dispose()` is **cancellation** at the reactive stream level:

- It prevents future ticks and downstream invocations.
- It **is not a `POST sys/leases/revoke` or `auth/token/revoke-self` command**.
- For HTTP requests already sent, cancellation **does not guarantee** Vault skipped processing.
- The shared Reactor scheduler backing `Flux.interval` **is not owned by the subscription**, so never shut down a global scheduler just to stop one poller.

With multiple jobs, group `Disposable`s in `Disposables.composite()` and dispose the composite once on shutdown. Never call `subscribe()` inside WebFlux handlers when the framework can manage subscription/completion.

## 4. What Does the Session Manager Own?

`ReactiveVaultTemplate` needs a Vault token for authenticated requests. `ReactiveSessionManager` provides tokens (`getSessionToken()`; `VaultTokenSupplier` defines `getVaultToken()`). Two notable implementations:

- `CachingVaultTokenSupplier`: caches tokens from a delegate supplier; not a lifecycle-aware renewer and **has no dedicated `destroy()`** in its API.
- `ReactiveLifecycleAwareSessionManager`: acquires tokens on demand, prevents duplicate concurrent logins, asynchronously renews TTL-bearing tokens, publishes auth events, and cleans up via `DisposableBean`.

Spring Vault 4.1 documentation notes `ReactiveLifecycleAwareSessionManager` renews tokens asynchronously **typically about 5 seconds before expiration** under the default refresh trigger. Actual behavior still depends on TTL, refresh configuration, HTTP errors, and token type.

```mermaid
sequenceDiagram
    participant App as ReactiveVaultTemplate
    participant SM as ReactiveLifecycleAwareSessionManager
    participant S as TaskScheduler
    participant V as Vault
    App->>SM: getSessionToken()
    SM->>V: Login (if no token exists)
    V-->>SM: LoginToken T1 (TTL/renewability)
    SM-->>App: T1
    SM->>S: Schedule renew for T1
    S->>SM: Refresh trigger fires
    SM->>V: Renew T1
    V-->>SM: New TTL
    Note over App,V: Context begins shutdown
    App->>App: Stop accepting new requests
    App->>SM: destroy() via Spring lifecycle
    SM->>S: Cancel next scheduled renew
    SM->>V: Revoke token if token type/permissions match
```

**Do not confuse "stopping new requests" with "revoking the token".** A token may still be in use across processes if configured as shared; revoking the wrong token breaks callers outside the current process.

## 5. Differences Between `destroy()`, `revoke()`, and `revokeNow()`

Spring Vault 4.1 exposes:

```java
final class SessionShutdownExample {
    Mono<Void> declareRevocation(ReactiveLifecycleAwareSessionManager manager) {
        // Mono<Void>: lazy; executes only when subscribed/awaited deliberately.
        return manager.revoke();
    }
}

// manager.revokeNow(): actively revokes via blocking API.
// manager.destroy(): invoked by Spring when destroying DisposableBean.
```

| API | Meaning | When to use |
| --- | --- | --- |
| `destroy()` | Cleans up the session manager on bean destruction; stops renewal and revokes per contract | **Prefer letting Spring invoke automatically** for container-managed beans |
| `revoke()` | Returns `Mono<Void>` to revoke and discard the current token | When attaching revocation **to a subscribed reactive chain** |
| `revokeNow()` | Requests revocation and waits via synchronous/blocking API | Only from a **non-event-loop shutdown coordinator** if genuinely required |
| `getVaultToken()` | Supplies a token, possibly logging in if none exists | **Never call to check state before closing**, as it may trigger an unwanted login |

Per Javadoc, the session manager **revokes tokens obtained from `VaultTokenSupplier` only if they are service tokens**. Batch tokens follow different revocation rules; do not assume `destroy()` revokes every token type.

### Importance of Token Ownership

Distinguish two cases:

1. **Application receives its own service token via AppRole/Kubernetes/AWS**, held and managed exclusively by its manager. Cleanup can revoke it when the process exits.
2. **Application uses an externally provisioned or shared service token**, e.g., one token shared across replicas. Automatically revoking it when one replica shuts down breaks running replicas and dependent leases.

Auth design should **avoid sharing login tokens across workloads**, but if shared, define explicit lifecycle ownership and avoid letting each instance create a manager that revokes on context close. Prefer per-workload short-TTL tokens with scoped policies.

### Why Avoid Calling `.block()` on the Event Loop?

`revokeNow()` may block waiting on an HTTP reply; invoking it on a Reactor Netty event-loop thread can stall I/O or throw an exception if Reactor detects blocking. If shutdown truly must wait, **run it only on a non-event-loop shutdown thread** with a timeout, log failures safely, and **keep the HTTP client alive during revocation**.

Never call `manager.revoke().subscribe()` and immediately close `ReactorResourceFactory`: the async subscription may not complete before the connection pool tears down. To wait on revocation explicitly, **await the terminal signal with a bounded timeout** inside a shutdown coordinator, or let Spring order bean destruction by dependencies.

## 6. Bean Lifecycle: Let Spring Close the Right Objects

When using `AbstractReactiveVaultConfiguration` or Spring Boot/Spring Cloud Vault auto-configuration, the framework declares most related beans: `ReactiveVaultTemplate`, `ReactiveSessionManager`, scheduler, and HTTP client. Prefer **closing `ApplicationContext`** rather than hunting down beans and calling `destroy()` manually.

`ReactiveLifecycleAwareSessionManager` implements `DisposableBean`, meaning Spring invokes `destroy()` during context shutdown when it is Spring-managed. `ThreadPoolTaskScheduler` and `ReactorResourceFactory` also participate in Spring lifecycle management.

### Example of a Spring-Owned Session Manager

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.authentication.ReactiveLifecycleAwareSessionManager;
import org.springframework.vault.authentication.VaultTokenSupplier;
import org.springframework.vault.client.ReactiveVaultClient;

@Configuration(proxyBeanMethods = false)
class ReactiveVaultSessionConfig {

    @Bean
    ReactiveLifecycleAwareSessionManager vaultReactiveSessionManager(
            VaultTokenSupplier authenticationFlow,
            TaskScheduler vaultTaskScheduler,
            ReactiveVaultClient vaultClient) {

        // Spring owns the bean and invokes DisposableBean.destroy().
        return new ReactiveLifecycleAwareSessionManager(
                authenticationFlow, vaultTaskScheduler, vaultClient);
    }
}
```

This is a **partial configuration**, assuming `VaultTokenSupplier`, `TaskScheduler`, and `ReactiveVaultClient` beans already exist. The constructor taking `ReactiveVaultClient` arrived in **Spring Vault 4.1**; earlier versions use the `WebClient` overload. **Do not declare this extra bean if auto-configuration already creates a `ReactiveSessionManager`**; avoid two owners managing the same Vault token.

To manage a dedicated scheduler via Spring:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Bean
ThreadPoolTaskScheduler vaultTaskScheduler() {
    ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
    scheduler.setPoolSize(1);
    scheduler.setThreadNamePrefix("vault-session-");
    scheduler.setRemoveOnCancelPolicy(true);
    return scheduler; // Spring manages bean init/shutdown.
}
```

In a real project, place this method **inside a `@Configuration` class**. Create a separate scheduler only with good reason; a Spring-managed scheduler can be **intentionally shared** by multiple components and must not shut down before every renewal job using it has stopped.

**Spring `ApplicationContext.stop()` differs from `close()`:**

- `stop()` halts `Lifecycle`/`SmartLifecycle` beans, but does not invoke every `DisposableBean.destroy()`.
- `close()` executes full context shutdown, including stopping lifecycle beans and running bean destruction/cleanup.
- Therefore, to guarantee token renewal stops and HTTP resources close, design for **closing the context** or actively coordinate resources created outside Spring.

## 7. The Reactive HTTP Client Actually Owns Threads and Pools

`ReactiveVaultClient` (in Spring Vault 4.1+) wraps reactive requests over `WebClient`. `ReactiveVaultTemplate` likewise uses a reactive HTTP client. Yet neither `WebClient` nor the template has a **`close()` method** that tears down event loops and connection pools.

In Reactor Netty configuration, resources live in:

- **`ConnectionProvider` / HTTP connection pool:** keeps idle TCP/TLS connections for reuse across requests.
- **`LoopResources` / event loops:** handles network I/O.
- **Global `HttpResources`:** Reactor Netty resources potentially shared across `WebClient` instances and even the WebFlux server.
- **`ReactorResourceFactory`:** Spring bean managing global or dedicated resources aligned with context lifecycle.

### Two HTTP Resource Ownership Models

| Model | Characteristics | How to close |
| --- | --- | --- |
| **Global Reactor Netty resources** (default in many configs) | Shares event loops and pools; efficient for multi-client processes | Typically lives until process exit; if using `ReactorResourceFactory` with `useGlobalResources=true`, Spring may manage global shutdown on context close |
| **Dedicated resources** (`useGlobalResources=false`) | Dedicated pool/event loops created by the factory for an app/client group | Close the **context-owned** `ReactorResourceFactory` after draining requests and token/lease cleanup |

**Never call `HttpResources.disposeLoopsAndConnections()` on global resources while other apps/clients still use them.** Likewise, never dispose a `ConnectionProvider` shared by other services.

### Configuring Dedicated Resources via Spring Beans

Example using **Spring Framework with Reactor Netty**:

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.ReactorResourceFactory;
import org.springframework.http.client.reactive.ClientHttpConnector;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;

@Configuration(proxyBeanMethods = false)
class VaultHttpResourcesConfig {

    @Bean
    ReactorResourceFactory vaultNettyResources() {
        ReactorResourceFactory factory = new ReactorResourceFactory();
        factory.setUseGlobalResources(false);
        return factory; // Spring manages lifecycle of pool/event loops.
    }

    @Bean
    ClientHttpConnector vaultConnector(
            ReactorResourceFactory vaultNettyResources) {
        return new ReactorClientHttpConnector(
                vaultNettyResources,
                http -> http.responseTimeout(Duration.ofSeconds(5)));
    }
}
```

**Important:** `vaultConnector` affects only Vault clients **explicitly wired to use this connector**. Defining the bean without wiring it into `ReactiveVaultClient`/`ReactiveVaultTemplate` will not replace existing connectors. When Spring Boot already configures a shared `ReactorResourceFactory` and `WebClient.Builder`, avoid unintentionally overriding server-wide resources; use `@Qualifier` and clear ownership.

If using Jetty instead of Reactor Netty, the HTTP layer uses `JettyResourceFactory` or Jetty `HttpClient`'s lifecycle. Stop resources only when you genuinely own them; never assume every `WebClient` connector uses Netty.

### Global Resources in Multi-Context Environments

In a Spring Boot WebFlux app running both server and Vault client on Reactor Netty, disposing global resources can **disrupt the server**. Especially in integration tests creating/closing multiple Spring contexts in one JVM, disposing global HTTP resources prematurely can cause other contexts to fail with "event loop disposed" or timeouts.

Verify each case:

1. Single context owns the whole app and HTTP resources → close with the context.
2. Two contexts share global resources → never let one context arbitrarily dispose resources for the other.
3. A library creates its own `HttpClient`/`ConnectionProvider` → that library must expose a lifecycle API or the caller must manage it; do not push responsibility onto `ReactiveVaultTemplate`.

## 8. Background Resources: Schedulers, Leases, and Certificates

From a reactive app's perspective, not every Vault-related task executes reactively end-to-end.

### Vault Token Renewal Scheduler

`ReactiveLifecycleAwareSessionManager` needs a `TaskScheduler` to schedule renewals. If the scheduler fires after the manager is destroyed, callbacks risk racing or failing against a closed HTTP client. Always **cancel renewal schedules** through the manager's lifecycle before shutting down the scheduler it uses.

### Dynamic Secret Leases

If the application also uses `SecretLeaseContainer` (e.g., managing `database/creds/reporting`):

- `stop()`: stops renewal/rotation and emits events; **does not revoke leases merely on stop**.
- `destroy()`: shuts down the container, **disables lease renewal, and revokes managed leases** per contract.
- The container uses imperative `VaultOperations` for lease APIs in typical Spring Vault versions; **never run the container's blocking `destroy()` on a Reactor event loop**.
- To revoke leases during shutdown, keep HTTP transport and the corresponding Vault token alive through the revocation phase.

### PKI Certificates

`CertificateContainer` (Spring Vault 4.1+) manages enrolling and rotating certificates from Vault PKI. `stop()`/`destroy()` stops rotation; **it does not immediately revoke previously issued X.509 certificates in the PKI backend**. When certificate revocation is required, use an explicit revocation workflow with the PKI issuer/serial.

### Transit Encryption

`ReactiveVaultTemplate.opsForTransit(...)` calls execute on subscription and finish per request; encryption results do not carry database-style dynamic leases needing a rotation scheduler. However, **app-created subscriptions** still need cancellation, and tokens/transports follow the same lifecycle rules as other APIs.

| Background resource | When stopping | Notes |
| --- | --- | --- |
| Vault token refresh task | Cancelled via session manager | Revoke token only when token ownership permits |
| Secret lease renewal task | `SecretLeaseContainer.stop()/destroy()` | `destroy()` can call Vault to revoke leases |
| PKI certificate rotation task | `CertificateContainer.stop()/destroy()` | Stopping local rotation differs from revoking certs at the CA |
| `Flux.interval`/custom retry stream | `Disposable.dispose()` | Cancellation does not undo requests already processed in Vault |
| Custom scheduler | `shutdown()` after producers stop | Never shut down a scheduler shared with other services |
| Reactor Netty pool/event loops | Context/`ReactorResourceFactory` closes | Never dispose globals while other contexts use them |

## 9. Recommended Shutdown Order

No single sequence fits every application. For a service with its **own token**, **own dynamic leases**, and **own HTTP client/pool**, a sound target order is:

```mermaid
flowchart TD
    A["SIGTERM / ApplicationContext close"] --> B["Mark readiness=false<br/>stop accepting new traffic"]
    B --> C["Await in-flight requests<br/>within a bounded window"]
    C --> D["Dispose app-created<br/>subscriptions/pollers"]
    D --> E["Stop + destroy lease/certificate<br/>containers per policy"]
    E --> F["Destroy reactive session manager<br/>stop renew + revoke token if owned"]
    F --> G["Shutdown app-owned schedulers"]
    G --> H["Dispose context-owned<br/>HTTP pool/event loops"]
    H --> I["Context shutdown complete"]
```

**Why must HTTP resources stay alive relatively late?** Revoking tokens and leases sends HTTP requests to Vault. Disposing the connection pool earlier prevents cleanup calls from finishing cleanly.

**Why leases before tokens?** If the Vault token is revoked first, lease-revocation calls can fail. Also, revoking a token can cascade to child leases, though you should not rely on that as a universal substitute for explicit cleanup and auditing. When using a **static/shared token**, follow separate ownership rules: never automatically revoke a shared token.

**Why stop traffic first?** In-flight requests may still need an active Vault token or live credentials. Revoking while still accepting new requests triggers self-inflicted 403/permission-denied errors.

### Does Spring Guarantee This Exact Order Automatically?

Not completely. Spring manages `SmartLifecycle`, `DisposableBean`, and destruction dependencies, yet the order across **independent** beans does not automatically match the timeline above. You should:

- Establish clear bean dependencies (`@DependsOn` or structured ownership/dependency injection), avoiding circular dependencies.
- Use `SmartLifecycle` with appropriate phases for components that must quiesce and drain before destruction.
- Build a shutdown coordinator when **lease revoke → token revoke → HTTP shutdown** ordering is strictly required, especially when asynchronous steps must be awaited.
- Never call `destroy()` twice; avoid letting Spring destroy a manager while also invoking it manually from another bean's `@PreDestroy` without idempotency.

### Spring Boot Graceful Shutdown Configuration

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

This configuration gives the **web server** a window to finish active requests during shutdown. It **does not automatically dispose** custom background subscriptions, does not guarantee revocation succeeds if Vault is unreachable, and does not enforce arbitrary bean destruction ordering. Align timeout values with deployment settings such as Kubernetes `terminationGracePeriodSeconds` and maximum request durations.

## 10. Shutdown Coordinator and Timeout Behavior

In applications needing strict cleanup ordering, structure responsibilities as follows:

```text
shutdown() {
    markNotReady()
    stopAcceptingNewWork()
    awaitInFlightRequestsUpTo(deadline)
    disposeOwnedReactorSubscriptions()

    stopAndDestroyOwnedLeaseContainers()  // May call Vault
    stopAndDestroyOwnedCertificateContainers()
    destroyOwnedReactiveSessionManager()   // May revoke service token

    shutdownOwnedSchedulers()
    shutdownOwnedHttpResourcesLast()
}
```

This is **illustrative pseudocode for ordering**, not a built-in Spring Vault `shutdown()` Java API.

Key considerations:

- **Bound time** for every network step. If Vault is down, the application must still progress toward a predictable shutdown; log/audit cleanup failures for investigation.
- **Never infinitely retry revocation.** When revocation fails, TTLs and operational procedures must bound how long credentials remain valid.
- **Never run blocking cleanup on the Netty event loop.** If invoking `revokeNow()` or synchronous `destroy()`, execute from a shutdown thread.
- **Never trigger a new login just to revoke on shutdown.** Never call `getSessionToken()` to "check the token" at the end of the lifecycle.
- **Idempotency:** if shutdown runs twice (context close plus another signal handler), avoid duplicate revoke requests or double-disposing resources uncontrolledly.

### Ensuring Subscriptions Finish When Needed

`Disposable.dispose()` requests cancellation, not guaranteeing all side effects finished before the method returns. If a job performs a critical state transition, consider exposing a `Mono<Void>` representing completion and awaiting its terminal signal with a timeout. Even when cancelling subscriptions, an HTTP request already sent to Vault may still be processed by the server.

When using `manager.revoke()`:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<Void> cleanup =
        manager.revoke()
               .timeout(Duration.ofSeconds(4));

// Only inside a NON-event-loop shutdown coordinator:
// cleanup.block(Duration.ofSeconds(5));
//
// If Spring calls destroy() automatically, do not run this extra cleanup.
```

The code above **does not execute** until subscribed or blocked. Pick a timeout aligned with Vault endpoints and app policies; if it times out, do not assume the token was revoked. Manager `destroy()` remains the default for Spring-owned beans.

## 11. Token Ownership, ACLs, and Lease Impact

Suppose an app authenticates via AppRole or Kubernetes to obtain token `T1`, then acquires dynamic database credentials with lease `L1`. During shutdown:

1. Stop using `L1` for new requests; finish or abort in-flight transactions per policy.
2. `SecretLeaseContainer.destroy()` may attempt to revoke lease `L1`.
3. `ReactiveLifecycleAwareSessionManager.destroy()` may revoke service token `T1` if the manager owns it.
4. Vault token revocation can affect **child tokens and leases** depending on hierarchy and token type.

If two replicas share token `T1`, replica A stopping and revoking `T1` can break replica B while it is still serving. Therefore, **per-instance tokens** and proper TTL/renewal policies are integral to shutdown design.

| Resource type | Effect of revoke/destroy | What NOT to infer |
| --- | --- | --- |
| Manager-owned Vault login **service token** | Can be revoked when manager is destroyed | Not every token is always revoked |
| Vault **batch token** | Different revocation limits from service tokens | `destroy()` definitely deletes batch tokens |
| Dynamic secret lease | Container may revoke lease on destroy | `stop()` also revokes leases |
| PKI certificate | Container stops local rotation | Certificate is revoked by the CA |
| Static KV v2 secret | No automatic database-style lease | Closing the client deletes the secret in Vault |
| Transit ciphertext/key | No per-encrypt database-style lease | Closing session deletes key material in Vault |

**Least privilege:** the client needs `read` on KV v2 or `database/creds/...` where required; token/lease renewal and revocation permissions should match Vault's supported mechanisms. Never grant `root` or global `sys/leases/*` permissions just to guarantee shutdown succeeds. For externally owned tokens, do not auto-revoke on process exit.

## 12. Common Shutdown Failures

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| JVM fails to exit after server stops | Custom scheduler, event loops, or `Flux.interval` subscription still running | Take a thread dump; let Spring own schedulers/resources and dispose pollers |
| App still calls Vault after SIGTERM | Polling not cancelled or renewal tasks still active | Stop producers/subscriptions before closing managers/clients |
| Token revoke fails with "connection closed" | HTTP resources disposed too early | Keep transport alive until last; configure bean dependencies/order |
| Other replicas fail with 403 when one shuts down | Shared service token revoked by exiting replica | Issue per-replica tokens and clarify ownership |
| Second test context hits "Netty event loop disposed" | First test disposed shared global Reactor Netty resources | Scope factories/ownership per context; never dispose globals carelessly |
| `manager.revoke()` appears not to run | `Mono` created without subscribing | Compose/subscribe once or rely on lifecycle `destroy()` |
| Unexpected re-login failure after restart | Attempted reuse of single-use bootstrap credentials | Provision fresh credentials; never reuse old wrapping tokens |
| Shutdown hangs past deadline | Vault unresponsive, infinite retries, scheduler won't stop | Enforce timeouts, bounded retries, metrics, and fallback policies |
| Lease revoke fails | Vault token already revoked or backend unavailable | Fix cleanup ordering; rely on TTLs and run remediation |
| All new requests fail during shutdown prep | Token revoked while ingress still accepts traffic | Mark not ready, quiesce traffic, then revoke |
| Polling/refresh leaks on hot reload | Library-created resources never cancelled | Give every context an owner, `DisposableBean`, and start/stop tests |

### Metrics Worth Monitoring

- `vault_token_renew_attempts_total`, `vault_token_renew_errors_total`.
- `vault_token_revoke_attempts_total`, `vault_token_revoke_errors_total`, and cleanup outcomes.
- `vault_shutdown_inflight_requests`, drain duration, active background tasks.
- **Reactor Netty active connections**/pending connections if connector metrics are enabled.
- Remaining live scheduler threads after context close in integration tests.
- `vault_secret_lease_revoke_errors_total` when dynamic leases are used.
- Counts of app-created and disposed subscriptions.

Never log `X-Vault-Token`, `VaultResponse` payloads containing secrets, certificate private keys, secret lease payloads, or credentials at any log level. For auditing, log request IDs, token accessors if policy permits, and event types; avoid high-cardinality or secret-leaking metric labels.

## 13. Designing Integration Tests for Cleanup

Test against a **Vault test server** and isolated Spring environment, alongside a mock HTTP server to simulate shutdown when Vault loses connectivity.

| Scenario | Setup | Expectation |
| --- | --- | --- |
| 1. Basic context close | Spring owns `ReactiveLifecycleAwareSessionManager` | `destroy()` runs per bean lifecycle |
| 2. Dedicated service token | Renewable login token, context close | Renewal stops; token revoked if contract/permissions allow |
| 3. Batch token | Batch token type | Do not expect service-token revocation semantics |
| 4. Token shared across replicas | Two clients sharing one bearer token | Surfaces risk; design prevents one replica from revoking another's token |
| 5. Polling stream | Subscribed `Flux.interval` | Zero new ticks/requests after `dispose()` |
| 6. In-flight request | Delayed Vault HTTP response | Graceful stop waits boundedly; does not revoke prematurely |
| 7. Vault down during revoke | Simulate 5xx/timeout | Shutdown times out boundedly, records error, never hangs |
| 8. Dedicated Netty resources | `ReactorResourceFactory(useGlobalResources=false)` | Pool/event loops stop when context closes |
| 9. Shared global Netty resources | Two Spring contexts sharing globals | Closing one context does not break the other |
| 10. Secret lease container | Managed dynamic lease | `stop()` halts renewal; `destroy()` attempts lease revocation |
| 11. CertificateContainer | PKI rotation enabled | After `destroy()`, no new rotation runs |
| 12. Repeated context restarts | Start/close 10 times in one JVM | No permanent growth in threads, subscriptions, or pools |
| 13. Lazy reactive cleanup | Created `manager.revoke()` without subscribing | Revoke never called; test catches the bug |
| 14. Renewal near shutdown | Refresh task scheduled right at close | Does not keep logging in or retrying infinitely post-close |
| 15. Invalid or expired bootstrap token | Reused single-use init token | Classifies failure; no infinite retries or empty tokens |

### Key Assertions to Focus On

```text
start application context (test Vault + dedicated HTTP resources)
obtain a Vault token through ReactiveSessionManager
subscribe to one application-owned periodic task
assert request to KV works and token has expected policy

initiate graceful shutdown:
    mark application as not ready
    wait for in-flight operations (bounded)
    close ApplicationContext

assert no further periodic Vault requests occur
assert no token renewal tasks remain active
assert dedicated client event loops/pools can shut down
assert token revocation result matches actual token type/ownership
assert no credentials appear in logs
```

This is **pseudocode**, not a standalone JUnit file. Do not check for thread leaks by counting every thread in the JVM, because Reactor/Spring keep shared framework threads; inspect thread names, resource ownership, and metrics of test-created pools instead.

Using `StepVerifier`, you can prove a `Mono`/`Flux` completes or cancels. However, testing cancellation in Reactor **does not prove** Vault revoked a token or lease; verify that via Vault APIs/audit logs in the test environment.

## 14. Pre-Production Checklist

| Question | Acceptance criterion |
| --- | --- |
| Who creates `ReactiveVaultTemplate`? | Spring bean or explicit owner |
| Who holds the token? | `ReactiveSessionManager` identified; tokens not shared accidentally |
| Who cancels renewal schedules? | `ReactiveLifecycleAwareSessionManager` wired into lifecycle |
| Are manual `subscribe()` calls present? | Every long-lived subscription has a `Disposable`/owner |
| Who owns the scheduler? | Shared schedulers are never closed prematurely |
| Are dynamic DB leases / PKI used? | `SecretLeaseContainer`/`CertificateContainer` stopped properly |
| Which HTTP connector is used? | Know Netty/Jetty and pool/event-loop ownership |
| Are HTTP resources global or dedicated? | Close policy matches context scope |
| What if Vault is down at shutdown? | Bounded timeouts and alerts; never hangs indefinitely |
| Do replicas share tokens? | Avoid revoking another workload's token |
| Are in-flight requests drained? | Bounded drain and readiness off before revocation |
| Tested repeated context closes? | Zero scheduler, subscription, or pool leaks |

**Summary:** Reactive Spring Vault requires clearly separating **"cancelling subscriptions"**, **"closing sessions and possibly revoking tokens"**, **"stopping lease renewal/rotation"**, and **"closing HTTP resources"**. `ReactiveVaultTemplate` is only the API entry point; proper shutdown relies on **bean lifecycles and per-resource ownership**. With dedicated tokens, leases, and HTTP pools, follow **stop traffic → drain requests → dispose jobs → clean up leases → clean up tokens → shut down schedulers → close HTTP pools last**. When using Spring Boot auto-configuration, let `ApplicationContext` manage beans, add a coordinator only when strict custom ordering is needed, and verify with integration tests.

## References

- [Spring Vault Reference — Reactive Infrastructure and Session Management](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [Spring Vault API — ReactiveVaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
- [Spring Vault API — ReactiveVaultClient (4.1+)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.html)
- [Spring Vault API — ReactiveSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveSessionManager.html)
- [Spring Vault API — ReactiveLifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html)
- [Spring Vault API — AbstractReactiveVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html)
- [Spring Vault API — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault API — CertificateContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/certificate/CertificateContainer.html)
- [Spring Framework — WebClient Configuration: Reactor Netty Resources](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html)
- [Spring Framework API — ReactorResourceFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ReactorResourceFactory.html)
- [Spring Boot — Reactive Web Applications: Server Resources](https://docs.spring.io/spring-boot/reference/web/reactive.html)
- [Reactor Core — Disposable and Disposables](https://projectreactor.io/docs/core/release/api/reactor/core/Disposables.html)
