# SecretLeaseContainer and Lifecycle Bound to ApplicationContext

## 1. Context and Lesson Objectives

In **SPRING_VAULT**, a Java application typically accesses HashiCorp Vault via `VaultTemplate` to read KV secrets, obtain database access credentials, perform Transit encryption, or work with PKI. Some data issued by Vault has a **limited lifetime** and can be revoked. For dynamic credentials, the application must keep credentials valid throughout its runtime, and then end sessions in a controlled manner when shutting down.

`SecretLeaseContainer` in Spring Vault is the component that **tracks registered secrets, fetches secrets from Vault, renews leases, and requests new secrets when rotation is needed**. This component implements Spring lifecycle contracts, allowing it to bind to `ApplicationContext`: starting with the context, performing work while the application runs, and cleaning up when the context closes.

After this lesson in the **Lease Lifecycle** chapter, you will be able to:

1. Distinguish **Vault token TTL** from **dynamic secret TTL and `lease_id`**.
2. Understand how `SecretLeaseContainer`, `RequestedSecret`, `TaskScheduler`, and listeners work together.
3. Distinguish `requestRenewableSecret` from `requestRotatingSecret`.
4. Integrate the container as a Spring bean so it is managed within the `ApplicationContext` lifecycle.
5. Explain the exact differences between `start()`, `stop()`, and `destroy()`, especially **when leases are revoked**.
6. Handle `SecretLeaseCreatedEvent`, `SecretLeaseRotatedEvent`, `SecretLeaseExpiredEvent`, and Vault communication errors.
7. Design graceful shutdown handling, readiness, token errors, and integration tests.

> Examples use test mounts/roles and hypothetical credentials. Never write dynamic usernames/passwords, Vault tokens, private keys, or `lease_id`s into HTTP responses or application logs. Secret read permissions and lease management permissions must follow each environment's Vault policies.

## 2. What Is a Lease and Why Manage It Along the Application Lifecycle?

A **lease** holds duration and state metadata for a secret managed by Vault. When reading a dynamic credential from the database secrets engine, Vault may return:

```json
{
  "request_id": "example-request-id",
  "lease_id": "database/creds/orders-reader/example-lease",
  "lease_duration": 120,
  "renewable": true,
  "data": {
    "username": "v-example-generated-user",
    "password": "<REDACTED>"
  }
}
```

The data above is illustrative only, not usable credentials. Key fields:

| Field | Meaning | What Should the Application Do? |
| --- | --- | --- |
| `lease_id` | Lease identifier issued by Vault | Keep in the lease management layer; never expose to users |
| `lease_duration` | TTL in seconds at issuance or renewal | Schedule checks/renewals before expiration |
| `renewable` | Indicates whether lease renewal can be requested under Vault rules | Renew when eligible; handle cases where renewal is not possible |
| `data.username/password` | Dynamic database access credentials | Supply to internal consumer component, protect, and swap on rotation |
| `request_id` | Request identifier for correlation | May be used selectively in observability; does not replace lease ID |

With the 120-second TTL example, the credential can expire after two minutes if not renewed. If the application connects to the database with this credential and fails to swap it after the lease is revoked, new connections may fail even though the Java process is still running.

### Not Every Secret Has a Dynamic Lease

| Data Source or Operation | Lifecycle Characteristics | Suitable for `SecretLeaseContainer`? |
| --- | --- | --- |
| Database dynamic credentials | Vault issues username/password with `lease_id`, TTL, and renew/revoke rules | **Yes**, canonical example for renew or rotate |
| Other engines issuing dynamic credentials | May have `lease_id` and TTL depending on engine/role | Yes, if the engine mechanism genuinely supports manageable leases |
| Static KV v2 secret | Versioned data, typically without a renewable/revocable dynamic lease like DB creds | Do not assume reading KV v2 produces a renewable lease |
| Transit encrypt/decrypt | Encryption operations using keys held by Vault | Not a per-encryption dynamic credential lease |
| Vault login token | Has TTL, renewability, can be revoked | Managed by **`SessionManager`/token lifecycle**, distinct from secret leases |
| PKI certificate | Valid over `notBefore/notAfter`; re-issuance has its own semantics | See `CertificateContainer`/appropriate PKI flows; do not treat like a DB lease by default |

Two different clocks may be running concurrently:

- **Vault token TTL:** lifetime of the token Spring Vault uses to authenticate requests to Vault.
- **Dynamic secret lease TTL:** lifetime of the credential issued by a secrets engine; may be tied to the token that requested the secret.

An expired or revoked Vault token can cause leases owned by that token to be revoked. Therefore, keeping a secret lease valid does not guarantee the Vault session token stays valid forever, and renewing a token does not automatically renew all secret leases.

## 3. How Does `SecretLeaseContainer` Work?

`SecretLeaseContainer` resides in package `org.springframework.vault.core.lease`. It is constructed from `VaultOperations` together with a `TaskScheduler`, or via a constructor with a default scheduler depending on API version. For each registered `RequestedSecret`, the container fetches the initial secret, tracks its lease, and schedules renewal/rotation.

```mermaid
flowchart TD
    A["ApplicationContext creates bean"] --> B["Register RequestedSecret and LeaseListener"]
    B --> C["SecretLeaseContainer.start()"]
    C --> D["Read secret from Vault"]
    D --> E["Publish event: SecretLeaseCreatedEvent"]
    E --> F["Track TTL with TaskScheduler"]
    F --> G{"Lease renewable and within limits?"}
    G -->|Yes| H["Request Vault to renew lease"]
    H --> I["AfterSecretLeaseRenewedEvent"]
    I --> F
    G -->|No / lease expired| J{"RequestedSecret mode?"}
    J -->|ROTATE| K["Request new secret"]
    K --> L["SecretLeaseRotatedEvent"]
    L --> F
    J -->|RENEW| M["Notify expired / stop using secret"]
    F --> N["ApplicationContext begins closing"]
    N --> O["stop(): halt renew/rotation schedule"]
    O --> P["destroy(): attempt to revoke managed leases"]
```

The diagram depicts the basic flow; it does not guarantee a secret will always renew successfully or rotate at the exact TTL mark. That still depends on Vault, token permissions, network connectivity, scheduler tasks, lifetime caps, and application state.

### Key Components

| Component | Role |
| --- | --- |
| `VaultOperations` / `VaultTemplate` | Sends requests to fetch secrets, renew, and revoke leases to Vault |
| `RequestedSecret` | Defines the path and `RENEW` or `ROTATE` mode |
| `SecretLeaseContainer` | Manages secret list, scheduling, and lease state |
| `TaskScheduler` | Executes timed renew/rotate tasks |
| `LeaseListener` | Receives secret created, renewed, rotated, expired, or revocation events |
| `LeaseErrorListener` | Receives error events during Vault communication or lease processing |
| `ApplicationContext` | Manages bean lifecycle across startup, runtime, and shutdown |

A `RequestedSecret` registered repeatedly with the same characteristics is treated by the container as **a single registration** per `SecretsRegistry` semantics. When multiple components require the same secret, plan clearly who receives events and owns updating credentials; do not create multiple independent containers just to obtain the same secret.

## 4. Two Strategies: `RENEW` and `ROTATE`

Spring Vault provides two convenience methods:

```java
RequestedSecret renewable =
        container.requestRenewableSecret("database/creds/orders-reader");

RequestedSecret rotating =
        container.requestRotatingSecret("database/creds/orders-reader");
```

These are **mutually exclusive alternatives for a single registration based on requirements**, not a recommendation to register both on the same role in one application.

| Criterion | `requestRenewableSecret(path)` | `requestRotatingSecret(path)` |
| --- | --- | --- |
| Mode | `RequestedSecret.Mode.RENEW` | `RequestedSecret.Mode.ROTATE` |
| When lease is renewable and Vault allows | Attempts to renew before expiration | Also renews while valid |
| When lease expires or cannot continue | Does not automatically fetch a new credential to replace the old one | Requests a new secret once the lease becomes invalid |
| Suitable scenario | Component explicitly handles expiration and does not want automatic credential replacement | Dynamic credential that must continue to be re-issued while the app runs |
| Condition app must handle | Stop using expired secret and handle notifications | Switch consumer to the new secret upon event |

**Spring Vault rotation does not mean merely mutating a Java variable.** Vault typically issues **a brand-new credential** for a dynamic role; the application must update how the real client (such as a database connection pool) uses credentials. If the pool retains the old username/password, `SecretLeaseContainer` may rotate successfully while database requests still fail.

Do not assign `ROTATE` mode to every secret reflexively. Static KV v2, Transit, and PKI have distinct lifecycles; choose the right leased target and business goal.

## 5. Binding to `ApplicationContext`: Three Critical Lifecycle Moments

`SecretLeaseContainer` implements `InitializingBean`, `SmartLifecycle`, and `DisposableBean`. When managed as a Spring bean, these interfaces establish a direct link to the context lifecycle.

| Spring Lifecycle Moment | Related Hook | Behavior to Understand |
| --- | --- | --- |
| Bean instantiated and dependencies injected | `afterPropertiesSet()` from `InitializingBean` | Completes structural initialization; called automatically by Spring when bean-managed |
| Context refresh / lifecycle start | `start()` from `SmartLifecycle` | Starts fetching registered secrets, scheduling renewals, and emitting events |
| Context stop (including stop step on close) | `stop()` from `Lifecycle` | Stops renew/rotation scheduling and event dispatch; **does not automatically revoke/expire active leases** |
| Bean destruction during context close | `destroy()` from `DisposableBean` | Shuts down container, halts activity, and **attempts to revoke still-managed leases** |

Here is the crucial distinction: **`stop()` and `destroy()` are not equivalent**. Calling `stop()` alone does not guarantee dynamic credentials are revoked. For a normal Spring-managed bean, when `ApplicationContext.close()` runs to completion, Spring stops lifecycle beans and then destroys beans, so `destroy()` is called. Successful revocation still depends on Vault being reachable and the request having valid permissions.

### What Happens Outside an `ApplicationContext`?

For a container instantiated manually in a program not managed by Spring:

```java
SecretLeaseContainer container =
        new SecretLeaseContainer(vaultOperations, taskScheduler);

container.requestRotatingSecret("database/creds/orders-reader");

try {
    container.afterPropertiesSet();  // Manual initialization.
    container.start();               // Start lease management.
    // ... application work ...
} finally {
    container.destroy();             // Tear down and request revocation.
}
```

The snippet assumes valid `vaultOperations` and `taskScheduler` instances exist. The key point is that **the application is responsible for invoking these hooks**. When the container is a Spring-managed bean, **do not** manually call `afterPropertiesSet()` or `start()` from `@PostConstruct` because Spring already manages initialization/lifecycle; doing so causes undesirable timing and makes startup hard to control.

### Lifecycle Ordering Affects Readiness

A database client bean might need a username/password right inside `@PostConstruct`, whereas `SecretLeaseContainer` may only deliver secrets after lifecycle startup. Thus, simply declaring a container bean does not guarantee credentials arrive before connection pool initialization. Plan dependencies, credential delivery, and readiness carefully. In `AbstractVaultConfiguration`, Spring Vault provides mechanisms to register and start the container early to support components needing credentials at startup; still, review dependency order in your specific application.

## 6. Example Spring Bean Managing `SecretLeaseContainer`

This example targets a Spring Boot application using **Spring Vault core directly**, with `VaultOperations` and Vault authentication already configured. The database secrets engine at `database/` has a role `orders-reader` issuing dynamic credentials.

> **Configuration scope:** Only declare the bean below manually if the application does not already have a `SecretLeaseContainer` created by `AbstractVaultConfiguration` or Spring Cloud Vault. Creating duplicate containers arbitrarily can increase issued leases and cause inconsistent lifecycles.

### 6.1. Registering the Scheduler and Container

```java
package example.vault;

import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.AfterSecretLeaseRenewedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

@Configuration(proxyBeanMethods = false)
public class VaultLeaseConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(VaultLeaseConfiguration.class);

    @Bean
    ThreadPoolTaskScheduler vaultLeaseScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lease-");
        return scheduler;
    }

    @Bean
    SecretLeaseContainer secretLeaseContainer(
            VaultOperations vaultOperations,
            @Qualifier("vaultLeaseScheduler") TaskScheduler scheduler) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vaultOperations, scheduler);

        container.setMinRenewal(Duration.ofSeconds(10));
        container.setExpiryThreshold(Duration.ofSeconds(30));

        RequestedSecret requested = container.requestRotatingSecret(
                "database/creds/orders-reader");

        // Register listeners while configuring the bean, before start().
        container.addLeaseListener(event -> {
            if (!requested.equals(event.getSource())) {
                return;
            }

            if (event instanceof SecretLeaseRotatedEvent) {
                log.info("Vault credential rotated for orders-reader");
            } else if (event instanceof SecretLeaseCreatedEvent) {
                log.info("Vault credential initially obtained for orders-reader");
            } else if (event instanceof AfterSecretLeaseRenewedEvent) {
                log.debug("Vault lease renewed for orders-reader");
            } else if (event instanceof SecretLeaseExpiredEvent) {
                log.warn("Vault lease expired for orders-reader");
            }
        });

        container.addErrorListener(event -> {
            // Never log raw events, lease_id, credentials, or Vault tokens.
            log.warn("Vault lease processing failed; check internal metrics/audit");
        });

        // Spring manages afterPropertiesSet(), start(), stop(), destroy().
        return container;
    }
}
```

The example above only logs **event types** for illustration and does not configure a real database connection. In a real system, supply new credentials to the pool properly, maintain a "credential currently valid" state, and update readiness. Simply receiving events without updating the credential consumer leaves rotation incomplete.

Technical notes:

- `RequestedSecret` here uses the **secret read** path `database/creds/orders-reader`, not the lease renew path or an auth method endpoint.
- `TaskScheduler` executes background tasks. Avoid long-blocking operations inside listeners; they can interfere with renew/rotation cycles.
- Attach listeners **before** the bean starts so you do not miss the initial event.
- `SecretLeaseRotatedEvent` is a subtype of `SecretLeaseCreatedEvent` in the event hierarchy; if branching, check rotated **before** created so you do not misclassify events.
- `@Bean` does not need `initMethod`/`destroyMethod` when the object already implements `InitializingBean`/`DisposableBean`.
- Never instantiate a new `SecretLeaseContainer` per HTTP request or per database read.

### 6.2. Why Receiving an Event Does Not Mean Client Credentials Changed

Suppose an application uses a connection pool:

```text
Vault database/creds/orders-reader
       |
       v
SecretLeaseCreatedEvent / SecretLeaseRotatedEvent
       |
       v
Application credential manager
       |
       v
Reconfigure/initialize new pool and shift traffic
       |
       v
Stop old pool once in-flight connections complete
```

For a connection pool, changing username/password fields after physical connections have already been opened may not affect existing connections. Rotation design must decide how to **swap pools or open new connections**, verify connections with the new credentials, shift workload, and retire old credentials at the right time. Avoid updating credentials concurrently from multiple threads without synchronizing state.

A `LeaseListener` can receive sensitive secret data. Any DTOs, logs, and events forwarded to other systems must mask this data. If the application only needs to pass credentials to an in-process adapter, avoid publishing the full secret as a public event or REST controller response.

### 6.3. Why Not Call `start()` Inside `@PostConstruct`?

Anti-pattern to avoid:

```java
@PostConstruct
void manuallyStart() {
    secretLeaseContainer.start(); // Avoid forcing manual start on a Spring bean.
}
```

Spring's `SmartLifecycle` processor is responsible for starting and stopping lifecycle beans. Manual intervention can deliver events before dependent beans are ready. If configuration needs credentials **before** Spring finishes initializing another bean, use the early-startup support of `AbstractVaultConfiguration`/`ManagedSecret` or explicit dependencies rather than calling `start()` in an arbitrary callback.

## 7. Configuring with `AbstractVaultConfiguration` and Spring Cloud Vault

Spring Vault offers several integration paths; choose the one matching your application.

| Integration Approach | Who Creates and Manages the Container? | What You Need to Do |
| --- | --- | --- |
| Plain Spring Vault with `AbstractVaultConfiguration` | Base configuration provides `SecretLeaseContainer` and scheduler | Register managed secrets/registrars or obtain the existing bean to configure; avoid duplicate beans |
| Spring Boot + Spring Cloud Vault | Auto-configuration manages secret/lease lifecycle per enabled features | Use lifecycle configuration properties; do not build another container unless needed |
| Application manually declares `SecretLeaseContainer` bean | The application's own `@Bean` configuration | Ensure the bean is managed by `ApplicationContext` and listeners are registered before start |
| Java program outside Spring | Custom code creates container and scheduler | Manually call `afterPropertiesSet()`, `start()`, and `destroy()` on exit |

Example **Spring Cloud Vault** configuration for versions supporting the properties below:

```yaml
spring:
  cloud:
    vault:
      config:
        lifecycle:
          enabled: true
          min-renewal: 10s
          expiry-threshold: 30s
      session:
        lifecycle:
          enabled: true
```

The two property groups serve **different** purposes:

- `spring.cloud.vault.config.lifecycle.*`: secret/lease lifecycle managed by Spring Cloud Vault.
- `spring.cloud.vault.session.lifecycle.*`: **Vault login token** lifecycle for the application session.

Per Spring Cloud Vault documentation, lease lifecycle and session lifecycle are usually enabled by default, depending on dependencies/configuration and version. If lease lifecycle is disabled, credentials may expire without automatic renewal/rotation and leases may linger after shutdown unless another revocation mechanism exists. Before tuning these values, verify your Spring Cloud Vault version and ensure Vault roles have appropriate TTLs.

In newer Spring Vault/Spring Cloud Vault versions, `ManagedSecret` and `SecretRegistrar` provide higher-level abstractions for registering secrets and delivering credentials to consumers. They may fit better than writing custom rotation listeners.

## 8. Three Lifecycle Methods That Must Not Be Conflated

This is the core of the lesson.

### 8.1. `start()`: Begin Management

Once the container is initialized, `start()` requests registered secrets, records leases, and activates periodic tasks. Listeners may receive `SecretLeaseCreatedEvent` immediately on startup. If fetching secrets fails, observe error events and handle readiness or startup failure according to policy.

In a Spring context, `SmartLifecycle` lets Spring invoke start according to lifecycle order. For beans from `AbstractVaultConfiguration`, the infrastructure may proactively start early to satisfy credentials needed by other beans.

### 8.2. `stop()`: Halt Scheduling, Do Not Revoke Yet

Per the API contract, `stop()` stops the container's renewal scheduling, rotation, and event dispatch. **Active leases are not automatically expired/revoked by calling `stop()` alone**. Pausing and destroying a bean are two distinct behaviors.

Example:

```text
10:00  Credential has renewable lease with 20m TTL
10:05  Call container.stop()
10:05  Renew/rotation schedule stops; lease is not immediately revoked
10:20  Lease may expire in Vault if no other actor intervenes
```

Timestamps are illustrative and assume no renewals/revocations from another client. You cannot use `stop()` as a substitute for revocation in environments requiring credential cleanup.

### 8.3. `destroy()`: Tear Down Container and Attempt Revocation

`destroy()` is the `DisposableBean` hook for full container shutdown. It stops scheduling and **sends requests to revoke still-managed leases** when conditions allow. Once a container has been destroyed, it must not be treated as restartable like a fresh container.

Typical sequence when closing `ApplicationContext`:

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Ctx as ApplicationContext
    participant S as SecretLeaseContainer
    participant V as HashiCorp Vault

    App->>Ctx: context.close() / graceful shutdown
    Ctx->>S: stop() (SmartLifecycle)
    S-->>Ctx: Stop renew/rotation schedule
    Ctx->>S: destroy() (DisposableBean)
    S->>V: Request revocation of managed leases
    alt Revoke succeeds
        V-->>S: Confirmed
    else Vault unavailable / insufficient permission
        V-->>S: Error or no response
        Note over S,V: Rely on TTL / external cleanup as fallback
    end
    S-->>Ctx: Cleanup complete
```

**Revocation is not guaranteed to complete under every process termination.** `SIGKILL`, node failure, network partition, Vault downtime, or abrupt shutdown can prevent cleanup code from running or prevent Vault from receiving the request. Dynamic credential TTLs and Vault-side revocation remain crucial safeguards when an application cannot clean up properly.

Another caveat: if the application's Vault token was revoked or expired right before cleanup, the container's lease revocation request may fail. Design connection shutdown order, graceful termination windows, and orphaned lease handling appropriately.

## 9. Relationship Between `SecretLeaseContainer` and `SessionManager`

In an application using Spring Vault, **secret leases** and **login tokens** are two lifecycles that must coordinate.

```mermaid
flowchart LR
    A["ClientAuthentication"] --> B["SessionManager / login token lifecycle"]
    B --> C["VaultOperations"]
    C --> D["SecretLeaseContainer / secret lease lifecycle"]
    D --> E["Dynamic credentials"]
    E --> F["Database client / connection pool"]
    B -. "Token expiry/revocation can invalidate dependent leases" .-> E
```

| Concern | Primary Responsible Component |
| --- | --- |
| Logging into Vault via Kubernetes/JWT, AppRole, or userpass | `ClientAuthentication` |
| Renewing/re-logging in the Vault token | `SessionManager`, e.g., `LifecycleAwareSessionManager` |
| Fetching, renewing, and rotating dynamic secrets by lease | `SecretLeaseContainer` |
| Delivering new credentials to database connections | Business code, client adapter, `ManagedSecret`, or corresponding integration |
| Revoking credentials on application shutdown | `SecretLeaseContainer.destroy()` and Vault revocation rules |
| Issuing/swapping PKI certificates | `CertificateContainer` or appropriate PKI mechanism |

A common misconception: the application renewed its **Vault token**, yet database credentials expired because the secret renewal schedule failed. In that case, Vault requests may still succeed while new database connections get rejected. Conversely, a secret lease may still have remaining TTL, but revoking the Vault token can cause the lease to be revoked too. Never use a token lookup result to conclude that all dynamic credentials remain valid.

Spring Vault provides authentication listeners to coordinate when a token session is replaced. In versions that include `SessionLeaseContainer`, container listeners can be wired to `SessionManager` so the secret lifecycle reacts after re-login. Actual integration behavior depends on framework configuration and version; do not assume a manually created container automatically recovers all leases after a token change unless the corresponding mechanism is wired.

## 10. Designing Shutdown in Kubernetes and Server Applications

In Kubernetes, when a Pod is asked to terminate, the platform sends a termination signal to the process and allows a grace period before forceful termination. With Spring Boot, ensure the Java process receives the signal so the context gets a chance to close.

Illustrative Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: example.invalid/orders-api:demo
          ports:
            - containerPort: 8080
```

The `example.invalid` image is a placeholder only. Do not deploy this manifest without real image configuration, Vault auth, liveness/readiness probes, and environment security settings.

The shutdown sequence should coordinate:

1. Stop accepting new requests and report `readiness=false` as the process prepares to stop.
2. Wait for essential in-flight requests/transactions to finish within a time budget.
3. Stop or swap out credential-using components when appropriate.
4. Let `ApplicationContext` run `SmartLifecycle.stop()` and `DisposableBean.destroy()`, giving the container an opportunity to revoke leases.
5. Record failed revocations through internal operational channels; dynamic secret TTL acts as fallback when client-side cleanup fails.

Do not use a `preStop` hook that calls a bean's `destroy()` concurrently with Spring context closure; concurrent manual calls can introduce races and obscure state tracking. Let the context manage bean lifecycles unless the application has very specific, separately tested requirements.

Avoid an excessively short `terminationGracePeriodSeconds` if components need time to finish transactions and clean up. Even a long grace period does not guarantee Vault will be reachable; maintain bounded TTLs and independent failure handling.

## 11. Listening to Events and Handling Errors Safely

### 11.1. Important Events

| Event | When It Occurs | Handling Guidance |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret/lease acquired | Supply credential to client and mark ready |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | Update TTL/renewal metrics, keep credential active |
| `SecretLeaseRotatedEvent` | New credential issued during rotation | Safely transition client/pool to new credential |
| `SecretLeaseExpiredEvent` | Container detected lease expiration | Stop using old credential, limit requests, and alert |
| `SecretNotFoundEvent` | Secret not found at requested path | Report configuration/secret readiness error |
| `BeforeSecretLeaseRevocationEvent` | Before revocation | Prepare to close credential consumers if still possible |
| `AfterSecretLeaseRevocationEvent` | Revocation succeeded | Confirm cleanup in metrics/audit |
| `SecretLeaseErrorEvent` | Vault/I/O/lease operation error | Classify, alert, avoid logging raw secrets |

Events are **client-side callbacks**, not proactive expiration pushes from Vault to Java. Spring Vault relies on scheduling and Vault interactions to detect state. Events can arrive later than actual credential expiration; never treat events as exact wall-clock guarantees.

An important operational point: listeners may execute on the thread starting the container or a scheduler thread. If a listener blocks for long periods, runs slow DB calls, or makes uncontrolled network calls, it can obstruct renewal/rotation. Keep listeners lightweight, offload heavy work asynchronously in a controlled manner, and synchronize credential state to prevent races.

### 11.2. Errors to Distinguish

| Symptom | Common Cause | Remediation Direction |
| --- | --- | --- |
| Never receive initial `SecretLeaseCreatedEvent` | Container not started, secret not registered, wrong path/role, or Vault error | Check lifecycle, registration, audit logs, and error listener |
| HTTP 403 reading `database/creds/...` | Token lacks `read` or wrong role/path | Check Vault ACLs and auth identity; do not grant wildcard permissions indiscriminately |
| Lease renewal returns error | Lease expired/non-renewable, max TTL exceeded, invalid token, network error | Check Vault status, error events, and rotation mechanism |
| Credential rotated but DB keeps failing | Pool still holds old credential or transactions not drained/re-routed | Update/rebuild connection pool as designed |
| Leases remain on shutdown | Only `stop()` called, `destroy()` didn't run, or revocation failed | Verify context closure and Vault audit; rely on TTL as safety net |
| New container created but app has two lease sources | Auto-configuration created another container | Check bean ownership; keep only the intended integration |
| Credential unavailable in `@PostConstruct` | Container hasn't reached start phase or fetched secret yet | Design startup dependencies/readiness properly |
| Many rotate events close together | Short TTL, scheduler timing, or Vault errors | Tune TTL, renewal thresholds, and make updates idempotent |
| Expiry event arrives late | Busy scheduler, network loss, or delays | Rely on credential status and real connectivity checks, not event timing alone |

### 11.3. Monitoring Without Leaking Secrets

Useful metrics: secret creations, renewal successes/failures, rotations, expired leases, remaining time until expiry, Vault response latency, and whether the current credential has been applied by consumers.

Avoid logging `lease_id`, `data.username`, `data.password`, `X-Vault-Token`, or full event objects. Certain lease IDs can reveal internal paths/roles, and logging full events can expose secret payloads. When audit correlation is needed, use access-controlled internal correlation/request IDs.

Distinguish **token login errors** from **secret lease renewal errors** via event sources, endpoints, and metrics. Avoid firing "Vault down" alerts for every HTTP 403 when the true cause is an overly restrictive policy.

## 12. Tuning TTL, Thresholds, and Scheduler

Suppose a Vault database role issues credentials with an initial TTL of **120 seconds**, renewable, and a max lifetime of **10 minutes**. The application configures `expiryThreshold=30s` and `minRenewal=10s`.

| Illustrative Milestone | Explanation |
| --- | --- |
| `t=0` | Vault issues secret with 120-second TTL and lease ID |
| ~30 seconds before expiry | Container may schedule renewal based on configured threshold |
| After a successful renewal | Vault returns remaining valid duration per policy; container updates schedule |
| When hitting max TTL or non-renewable | Lease cannot be extended further; with `ROTATE`, a new credential will be needed |
| When application closes | Spring-managed container attempts to revoke the lease during `destroy` |

This is **not a fixed schedule**, because timing depends on Vault responses, `TaskScheduler`, local clocks, network latency, minimum renewal, and actual errors. A lease with a TTL shorter than the configured threshold can cause rapid event/renewal cycles or be deemed unsuitable for renewal; calibrate against the engine's smallest real TTL.

**`setExpiryThreshold(Duration)`** governs how early to proactively renew before expiry. **`setMinRenewal(Duration)`** enforces a minimum interval to prevent excessively frequent renewals. These two parameters only adjust client-side timing; they **do not extend the max TTL** enforced by Vault.

Optimization trade-offs:

- Shorter TTLs limit blast radius if a credential leaks, at the cost of more Vault requests, events, and rotations.
- Longer TTLs reduce rotation overhead, but a leaked credential has a longer exposure window.
- The scheduler should not have too few threads when managing many leases or heavy listener tasks.
- System clocks and network health affect TTL scheduling; monitor latency and clock skew.
- When Vault is unreachable, track credential validity based on actual capability rather than assuming a secret renewed just because the scheduler job fired.

## 13. Integration Testing Along the `ApplicationContext` Lifecycle

Use a dedicated dev/Testcontainers Vault and an isolated test database. Configure the database secrets engine to issue dynamic credentials for role `orders-reader` with an appropriate short TTL. The test token should hold only permissions required for the role; never use a production database.

### Test Matrix

| Case | Setup / Action | Expectation |
| --- | --- | --- |
| Successful startup | Context initializes beans and registers secret before start | Secret created event emitted; dynamic credential issued |
| Renewal | Renewable lease, short TTL, Vault reachable | Renewal event observed and TTL extended within limits |
| Rotation | Use `ROTATE`, let lease exhaust renewability/expire | Container requests new secret; client transitions to new credential |
| `RENEW` mode | Request renewable secret and let lease expire | Does not treat as having a new credential; app handles expiry |
| `stop()` | Call stop while active lease exists in lab | Renew/rotation schedule halts; lease is not revoked solely by stop |
| `destroy()` | Close `ApplicationContext` normally | Attempts to revoke active lease; audit/lookup confirms when authorized |
| Vault unreachable on shutdown | Disconnect network in test environment | Cleanup failure recorded; app does not claim revocation succeeded |
| Vault token expires before lease | Intentionally constrain session token in test | Observe auth/lease error; verify re-login and recovery mechanism |
| Late listener registration | Register listener after start | May miss initial event; reconfigure to register beforehand |
| Busy scheduler | Induce controlled slow callback | Events delayed; system alerts and avoids using expired credentials |
| Duplicate registrations | Register identical `RequestedSecret` repeatedly | Single logical registration per registry contract |
| Rotation and connection pool | Wire test pool to credential callback | New pool uses valid credential; old connections drain cleanly |

### Spring Application Scenario with Real Context

In an integration test, use `AnnotationConfigApplicationContext` or `@SpringBootTest` against an isolated Vault, then verify bean lifecycle behavior. When constructing a context manually for testing:

```java
try (var context =
        new org.springframework.context.annotation.AnnotationConfigApplicationContext(
                VaultTestConfiguration.class,
                VaultLeaseConfiguration.class)) {

    SecretLeaseContainer container =
            context.getBean(SecretLeaseContainer.class);

    // Context refresh can automatically start SmartLifecycle beans.
    org.assertj.core.api.Assertions.assertThat(container.isRunning()).isTrue();

    // Wait for events or readiness from test fixture (with an explicit timeout).
    // Verify dynamic credential using a test DB connection.
}
// Exiting try-with-resources closes ApplicationContext,
// causing Spring to stop lifecycle beans and destroy beans.
```

`VaultTestConfiguration` in the example is a **test fixture provided by the test suite**, not a built-in Spring Vault class. It must configure `VaultOperations` authenticated against the lab Vault; this example emphasizes testing the **real context lifecycle** rather than merely mocking `start()` calls. In automated tests, use timeout-bounded event waiting rather than long sleeps or asserting exact renewal timestamps.

After closing the context, verify revocation via Vault audit logs or lease lookup with an authorized test identity, and confirm Vault actually rejects the credential when tested. Do not rely solely on `isRunning() == false` to conclude the lease was revoked: those are two separate states.

### Notes on Shutdown and Teardown Tests

- If a test explicitly calls `destroy()`, do not reuse the same container instance for subsequent tests.
- Never embed a root token in application test code; reserve admin tokens strictly for fixture setup and isolated verification.
- When the container revokes a lease, the test database may terminate or reject credentials, breaking older connections; tests should close connection pools in the proper order.
- Never write raw credentials or lease IDs to test reports, CI logs, or screenshots.
- Do not skip testing "Vault temporarily unreachable during context close"; graceful shutdown is **best effort**, and TTL remains the final safety net.

## 14. Design Mistakes to Avoid

1. **Creating a container and forgetting `start()`** when running outside Spring: no events or renewal schedules will run.
2. **Calling `start()` inside `@PostConstruct`** on a Spring-managed bean: disrupts lifecycle and dependency order.
3. **Assuming `stop()` revokes leases**: the API only stops scheduling and does not auto-expire active leases.
4. **Assuming `destroy()` always succeeds**: depends on network, Vault token, permissions, and shutdown behavior.
5. **Listening to events without updating the connection pool**: new credentials do not automatically replace credentials already bound to pools.
6. **Confusing token TTL with secret lease TTL**: these two clocks interact but are not identical.
7. **Forcing KV v2 into dynamic lease flows mechanically**: KV versioning differs from renewable credential leases.
8. **Creating a second container when Spring Cloud Vault already manages one**: obscures ownership and can issue duplicate leases.
9. **Logging whole events/responses**: risks exposing dynamic usernames/passwords and operational metadata.
10. **Skipping `ApplicationContext` shutdown tests**: misses verifying revocation during real application termination.

## 15. Review Questions

1. Why do dynamic database credentials require lease tracking throughout the Java application's runtime?
2. Do `SecretLeaseContainer` and `LifecycleAwareSessionManager` manage the same TTL or two different TTLs?
3. When `ApplicationContext` invokes `stop()`, are still-valid leases automatically revoked?
4. Which `DisposableBean` step requests lease revocation?
5. How does `requestRenewableSecret` differ from `requestRotatingSecret` once a lease is no longer usable?
6. Does a `SecretLeaseRotatedEvent` guarantee HikariCP is already using the new username/password? Why or why not?
7. Why must `LeaseListener` be registered before the container starts?
8. Why does a dynamic secret's TTL remain essential in the face of SIGKILL or network loss during shutdown?
9. Why doesn't a Vault token with remaining TTL prove that database credentials are still valid?
10. In Spring Cloud Vault, which properties manage the **secret lease lifecycle**, and which manage the **session token lifecycle**?

**Hints:** (2) two lifecycles; (3) no; (4) `destroy()`; (5) ROTATE mode can acquire a new credential; (6) the pool must be updated as designed; (7) avoid missing the initial event; (8) best-effort cleanup; (9) leases have independent TTL/revocation; (10) `spring.cloud.vault.config.lifecycle.*` and `spring.cloud.vault.session.lifecycle.*`.

## 16. Summary

- `SecretLeaseContainer` manages **secret leases**: requesting, renewing, rotating, and publishing events.
- As a Spring bean, it participates in the `ApplicationContext` lifecycle via `InitializingBean`, `SmartLifecycle`, and `DisposableBean`.
- **`start()`** begins fetching secrets and scheduling; **`stop()`** halts scheduling without revoking active leases; **`destroy()`** shuts down the container and attempts revocation.
- `requestRenewableSecret` and `requestRotatingSecret` reflect different usage goals; rotation requires updating credential consumers.
- `SessionManager` maintains the **Vault token** lifecycle, while `SecretLeaseContainer` manages **dynamic secret leases**; token revocation can impact dependent leases.
- Graceful shutdown, event handling, readiness, monitoring, and appropriately short TTLs reduce the risk of credentials outliving the application lifecycle.
- All tests and logs must redact Vault tokens, lease IDs, dynamic usernames/passwords, and secret data.

## References

- [Spring Vault — Credential Rotation and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault — RequestedSecret Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html)
- [Spring Vault — Lease events package](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [Spring Vault — AbstractVaultConfiguration Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [Spring Cloud Vault — Lifecycle management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
- [Spring Cloud Vault — Common application properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [Kubernetes — Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
