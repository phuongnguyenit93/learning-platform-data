# Bean Lifecycle During Startup, Runtime, and Shutdown

In a Java application using **Spring Vault**, bean lifecycles determine when clients are created, authentication executes, resources are consumed, and token/lease management components stop. Understanding these phases enables safe use of `VaultTemplate` when accessing HashiCorp Vault, especially with workload authentication, KV secrets, Transit, PKI, and time-limited secrets.

This lesson belongs to the **Client Architecture** chapter of the **SPRING_VAULT** module. The focus is on coordination among the Spring IoC container, `VaultTemplate`/`VaultOperations`, `ClientAuthentication`, `SessionManager`, and lease-management components; examples use Spring Framework/Spring Boot and Spring Vault.

## 1. Three distinct lifecycles to separate

A common design mistake is assuming that while the `VaultTemplate` bean is alive, the Vault token and secrets remain valid. In reality, they have independent lifecycles:

| Subject | Managed by | Starts / ends when | Important notes |
| --- | --- | --- | --- |
| **Spring bean** such as `VaultTemplate` | `ApplicationContext` | Typically from singleton creation until context shutdown | Bean existence does not prove connectivity, token validity, or policy access. |
| **Auth session / token** | Vault and `ClientAuthentication`/`SessionManager` | At login/token issuance; expires by TTL, revocation, or renewal per mechanism | TTL, renewability, auth method type, and policies govern real permissions. |
| **Secret / lease** | Vault; optionally tracked by `SecretLeaseContainer` | Upon reading/issuing the secret until TTL expiry or revoke/rotate | Dynamic secrets and PKI certificates have their own lifetimes; static KV does not generate a lease simply by being read. |

`VaultTemplate` is a Java object invoking the Vault REST API. `SessionManager` supplies tokens for HTTP requests; it is not a persistent login socket. Creating `VaultTemplate` normally only instantiates and wires client objects; network requests and logins may happen on the first operation or during startup of a lifecycle-managed component, depending on configuration.

## 2. Bean graph and general ordering

```mermaid
flowchart TD
    A[Spring ApplicationContext] --> B[Read endpoint, TLS, auth config]
    B --> C[ClientAuthentication]
    B --> D[VaultEndpoint / HTTP client]
    C --> E[SessionManager]
    D --> F[VaultTemplate / VaultOperations]
    E --> F
    F --> G[Business services]
    F -. optional .-> H[SecretLeaseContainer / lease manager]
    G --> I[KV / Transit / PKI operations]
    H --> J[Renewals, lease tracking, and events]
    I --> K[Vault server]
    J --> K
```

This diagram illustrates **responsibility relationships**, not a fixed bean list for every project. With core Spring Vault, you can configure via `AbstractVaultConfiguration` or explicit `@Bean` definitions. With Spring Cloud Vault, certain objects and property sources are auto-configured depending on starters, versions, and feature properties. Avoid registering duplicate `VaultTemplate` or `SessionManager` beans when auto-configuration already owns them.

A typical sequence of events:

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant IoC as ApplicationContext
    participant Service as BusinessService
    participant Template as VaultTemplate
    participant Session as SessionManager
    participant Vault as Vault Server
    App->>IoC: Initialize config and singleton beans
    IoC->>Template: Create bean, inject dependencies
    IoC->>Service: Inject VaultOperations
    App->>Service: Receive request or run post-startup task
    Service->>Template: Read KV / call Transit / PKI
    Template->>Session: Obtain valid token
    opt No token yet or re-login needed
        Session->>Vault: Workload authentication
        Vault-->>Session: Token + TTL/policy metadata
    end
    Template->>Vault: Send HTTPS request with token
    Vault-->>Template: Data or error
    Template-->>Service: Mapped result
    App->>IoC: Close context
    IoC->>IoC: Stop lifecycle beans, destroy singletons
```

Core insight: **completing dependency injection does not mean Vault calls succeed**. True readiness also depends on DNS, TLS, auth, policies, Vault state, secret engines, and paths.

## 3. Startup phase: from bean definitions to application readiness

### 3.1. How Spring creates and initializes beans

For non-lazy singletons, the general sequence is:

1. Spring reads `@Configuration`, `@Component`, and bean definitions, resolving dependencies.
2. The container instantiates objects via constructors or `@Bean` factory methods, then performs injection.
3. `BeanPostProcessor` pre-initialization runs; callbacks such as `@PostConstruct`, `InitializingBean.afterPropertiesSet()`, and `initMethod` execute per Spring rules.
4. `BeanPostProcessor` post-initialization runs; beans may be proxied (e.g., for AOP). `ApplicationContext` finishes refreshing and eligible `Lifecycle`/`SmartLifecycle` components start.
5. In Spring Boot, `ApplicationRunner`/`CommandLineRunner` execute before `ApplicationReadyEvent`. Only then does the application enter the standard Boot ready state.

This is a general overview: `@Lazy` beans, non-singleton scopes, `FactoryBean`, and custom setup can alter creation timing. **Spring does not automatically manage destruction callbacks for prototype beans** the way it does for singletons.

### 3.2. Configuring a core Spring Vault client

The minimal configuration example below uses a token from an environment variable to illustrate how Spring wires the beans. This is for local practice; in production, replace it with a workload-appropriate `ClientAuthentication` (Kubernetes, AppRole, or platform-provided identity) and avoid running with long-lived static tokens.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultClientConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        String address = requiredEnv("VAULT_ADDR");
        return VaultEndpoint.from(URI.create(address));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        return new TokenAuthentication(requiredEnv("VAULT_TOKEN"));
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

`AbstractVaultConfiguration` provides base wiring for required Spring Vault components, including `VaultTemplate` and session management. In Spring Boot projects with Spring Cloud Vault, pick **one** configuration approach and inspect auto-configured beans before adding manual configuration. `VAULT_ADDR` must use `https://` with verified TLS in real environments; never disable certificate verification to bypass truststore errors.

In production, never equate `ClientAuthentication` with a static token: AppRole logs in with `role_id`/`secret_id`, Kubernetes uses a service account JWT to log into a role, and other platforms use matching identities. Initial bootstrap credentials must be provisioned securely by the deployment environment. Each workload's Vault policy should allow only the paths and operations genuinely required.

### 3.3. What belongs during initialization?

- **Constructor**: accept dependencies and validate immutable configuration; avoid reading secrets or calling Transit here.
- **`@PostConstruct`/`afterPropertiesSet()`**: reserve for fast, predictable local checks and setup. Calling Vault here makes context creation network-dependent and harder to control on failure.
- **`ApplicationRunner`**: fits when product requirements mandate verifying Vault before reporting startup complete; pair with explicit timeouts, clear error messages, and a deliberate fail-fast policy.
- **Readiness probes or background tasks**: fits when the app can start first and wait for Vault availability. Never make liveness probes call Vault continuously, as brief network blips can trigger restart loops.

When using Spring Cloud Vault to load secrets as **configuration properties**, fetching from Vault can occur during `Environment` preparation **before business beans are created**. That differs from a service calling `VaultTemplate` at runtime and must be analyzed separately when investigating startup failures.

## 4. Runtime phase: singleton beans and Vault operations

### 4.1. Inject VaultOperations rather than creating a client per request

`VaultTemplate` implements the `VaultOperations` interface. Business services typically need only depend on this interface, keeping client and session configuration centralized:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretReader {
    private final VaultOperations vault;

    public OrdersSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public String databaseUsername() {
        // Mount "secret" has KV v2 enabled; logical path is "apps/orders".
        VaultResponse response = vault
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("apps/orders");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required KV secret is missing");
        }

        Object username = response.getData().get("username");
        if (!(username instanceof String value) || value.isBlank()) {
            throw new IllegalStateException("KV field username is missing");
        }
        return value;
    }
}
```

This example uses modern Java pattern-matching `instanceof`. With KV v2, `opsForKeyValue(..., KV_2)` resolves the underlying API path automatically; **do not** pass `secret/data/apps/orders` as the logical path here. A KV v2 mount `secret`, secret `apps/orders`, and matching `read` policy are required to succeed.

A configured `VaultTemplate` can be shared across services and requests; token lifecycle and HTTP transport should be managed centrally. Never instantiate a new `VaultTemplate` on every HTTP request just to read a secret. Nor should you cache tokens or secrets indefinitely in `static` service fields, which ignores TTLs, revocation, and rotation.

### 4.2. What happens on each method call?

1. The service invokes a KV, Transit, or PKI operation via `VaultOperations` or specialized operation APIs.
2. The client obtains a token from `SessionManager`. Depending on implementation, the manager returns an active token, logs in, renews, or re-acquires a token.
3. An HTTPS request is sent to Vault carrying the token and its permissions.
4. Vault evaluates policies and engine/path state, returning data, lease metadata, or an error.
5. Spring Vault maps the response into Java objects; the service handles the result per its business contract.

Do not assume every call triggers a fresh login, every token can be renewed, or `403` errors can be fixed by retrying. Vault authenticating a token and the token being **authorized** for an operation are two separate checks.

### 4.3. Distinguishing API groups within the same bean lifecycle

| Operation group | Usage pattern | Lifecycle implication |
| --- | --- | --- |
| **KV v1/v2** | `opsForKeyValue(mount, backend)` | Typically reads versioned static data (KV v2); rotation is managed by secret writers, independent of how long the bean lives. |
| **Transit** | Encrypt, decrypt, or sign/verify via Transit operations | Master keys remain in Vault; client uses a policy-scoped token. Do not treat ciphertext as a leased secret. |
| **PKI** | Request certificate issuance via PKI operations/REST | Certificates have validity windows and may need re-issuance before expiry; destroying the bean does not automatically revoke issued certs. |
| **Dynamic secrets** | E.g., Vault-issued database credentials with `lease_id`/TTL | Must define who tracks, renews, or revokes leases, and how the app handles expired credentials. |

## 5. Tokens and leases live independently of beans

### 5.1. Authentication and `SessionManager`

`ClientAuthentication` executes login (or provides an existing token). `SessionManager` determines how tokens are supplied to requests and, in lifecycle-aware implementations, manages part of the token lifecycle. For example, `SimpleSessionManager` suits simple setups; `LifecycleAwareSessionManager` adds lifecycle tracking, yet renewal/re-login still depends on auth method, token properties, and configuration.

For workload authentication, verify these questions:

- How does the workload obtain its initial credential—e.g., a service account JWT mounted into the Pod or AppRole credentials provisioned securely?
- What TTL and policies does the login token receive? Is it renewable, capped by `max_ttl`, or bound to an external identity's lifetime?
- If login or renewal fails, will new requests use the existing token, retry login, or fail? Verify this behavior against your active `SessionManager`.
- When Kubernetes rotates JWTs, Pods restart, Vault seals, or policies change, can the application recover or does it need a controlled restart?

**Never write a parallel token-renewal scheduler** alongside the provided session manager: multiple actors rotating or revoking tokens concurrently create race conditions. If custom behavior is required, establish a single clear session owner and test failure paths.

### 5.2. Dynamic secret and lease lifecycles

Suppose Vault issues database credentials with a 15-minute TTL. A singleton `VaultTemplate` can stay alive for days, yet those credentials still expire unless renewed or rotated. For leased secrets, a component like `SecretLeaseContainer` tracks registered leases, renewal schedules, and change events. It must be configured, started, and stopped appropriately; **never assume a single `VaultTemplate.read(...)` automatically registers or renews leases**.

```mermaid
flowchart LR
    A[Application reads dynamic secret] --> B[Receives value + lease_id + TTL]
    B --> C{Lease managed?}
    C -->|Yes| D[Track TTL, renew, or rotate]
    C -->|No| E[Secret expires at deadline]
    D --> F[Notify change / update consumer]
    D -->|Renew fails| G[Transition to error or fresh credentials]
```

Renewing a lease successfully is still insufficient if a connection pool holds old credentials. For database credentials or TLS certificates, implement pool updates, certificate swaps, or connection recreation with proper transition timing. For KV v2, re-reading on changes is a separate refresh strategy; KV does not issue dynamic leases simply because it supports versions.

## 6. Shutdown phase: stopping work and releasing resources

When Spring Boot receives a normal shutdown signal, Spring closes `ApplicationContext` and runs lifecycle hooks. Exact sequencing depends on bean definitions and dependencies, with several key points:

1. The application stops accepting new work per server/worker graceful shutdown rules. In-flight tasks get a grace period to finish or cancel cleanly.
2. Spring stops running `Lifecycle`/`SmartLifecycle` components by phase and dependency order, which may include lease or scheduler tasks if managed as lifecycle beans.
3. Spring destroys singletons with callbacks such as `@PreDestroy`, `DisposableBean.destroy()`, or `@Bean(destroyMethod = ...)`. Dependent beans generally destroy before their dependencies; avoid relying on arbitrary order between unrelated beans.
4. HTTP clients, thread pools, and bean-owned resources close via their destruction hooks. Prevent async tasks from continuing to use a stopped session.

`@PreDestroy` is appropriate for **stopping schedulers created by the bean, closing bean-owned connection pools, or releasing local resources**; do not place blanket token revocation commands inside every service. Vault tokens—especially externally supplied ones—may still be used elsewhere. Revoking tokens or leases on shutdown must follow explicit ownership and contracts; Vault does not guarantee revoking every secret automatically when a JVM exits.

Distinguish two shutdown scenarios:

- **Graceful shutdown:** destroy callbacks have a chance to execute. Bound execution time, catch and record cleanup errors, and never log tokens/secrets.
- **Abrupt termination (`SIGKILL`, power loss, node disappearance):** Java callbacks may **not** run. TTLs, max TTLs, Vault revocation, and server-side rotation are mandatory safeguards.

With `SmartLifecycle`, Spring coordinates `start()` and `stop()` via lifecycle phases; with `DisposableBean`/`@PreDestroy`, destruction callbacks run only during orderly bean destruction. Both mechanisms serve different purposes and can coexist on resource-managing components.

## 7. Timeline example: a service loading config before serving

Suppose `orders-service` runs in Kubernetes, needs KV v2 `secret/apps/orders`, uses Vault Transit to encrypt a field, and may request short-lived PKI certificates.

| Timeline stage | What Spring/Vault does | Deployment decision |
| --- | --- | --- |
| **T0 – Load config** | Spring reads Vault address, TLS settings, auth method, and workload role. | Provide truststore/CA, role, and least-privilege Vault policies. |
| **T1 – Create beans** | Instantiates auth/session/template beans, injects `VaultOperations` into services. | Avoid forcing network calls inside constructors. |
| **T2 – Startup check** | If product rules require, `ApplicationRunner` or readiness checks required data access. | Decide fail-fast vs. deferred waiting, with timeouts. |
| **T3 – First request** | Service calls KV/Transit/PKI; session supplies token and Vault checks policy. | Map errors, apply bounded retries for transient errors, never log secrets. |
| **T4 – Steady runtime** | Tokens hit login/renewal intervals; leases/certificates/credentials may rotate. | Register appropriate lifecycle handlers for each secret category. |
| **T5 – Rolling shutdown** | Stop inbound traffic, halt jobs and lifecycle beans, release resources. | Clean up by ownership; do not rely solely on callbacks when Pods are killed. |

A startup check can reuse the injected service:

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
class VaultStartupProbe implements ApplicationRunner {
    private final OrdersSecretReader secrets;

    VaultStartupProbe(OrdersSecretReader secrets) {
        this.secrets = secrets;
    }

    @Override
    public void run(ApplicationArguments args) {
        // Enable fail-fast only if the product requires Vault available immediately.
        secrets.databaseUsername(); // Verify access; never log the value.
    }
}
```

`ApplicationRunner` makes Vault read failures impact startup. This is an **operational policy choice**, not a mandatory Spring Vault callback. If the application is allowed to start while Vault is temporarily unavailable, move checks to readiness probes or bounded background retries and report dependency status clearly.

## 8. Common errors by phase and how to handle them

| Phase | Symptom | Causes to check | Resolution |
| --- | --- | --- | --- |
| Initialization | `BeanCreationException`, `UnsatisfiedDependencyException` | Missing `VaultOperations` bean, config overriding auto-config, or missing env vars | Inspect bean graph and ensure a single Vault config source; fail early without logging secrets. |
| Login / first call | `401`, login failure | Expired JWT/AppRole/token, wrong auth mount or role | Check auth method, audience, role binding, TTL, and workload credential source. |
| Calling KV/Transit/PKI | `403 permission denied` | Missing policy path/capability or wrong operation | Compare policy against actual API path and operation; never retry infinitely. |
| Reading KV | `null` / `404` result | Wrong mount, missing path, KV v1/v2 mismatch, deleted/destroyed version | Check mount type and logical path; treat missing secret as an explicit business branch. |
| Extended runtime | Worked earlier, later fails with `403`/invalid token | Token TTL, failed renew/re-login, policy changed | Observe session/token metadata safely; follow formal auth recovery strategy. |
| Dynamic secrets | DB connections start failing after TTL | Lease expired, pool retains stale credentials | Use lease management/rotation and recreate connections on credential change. |
| Network | TLS handshake, timeout, Vault `5xx`/`429` | CA/truststore, DNS, Vault sealed/HA, system load | Configure connect/read timeouts, bounded retries with backoff; evaluate idempotency before retrying writes. |
| Shutdown | Jobs keep calling Vault after context closes | Task/scheduler not Spring-managed or stop fails to await completion | Tie executors/jobs to lifecycle, reject new work, and close resources in order. |

For KV writes, PKI issuance, or side-effecting Transit calls, verify whether the operation is safe to retry. A timeout does not prove Vault did not execute the request; blind retries can create extra KV versions, certificates, or unintended outcomes. When checking Vault health, never use secret-creating operations as health checks.

## 9. Lifecycle observability and testing

### 9.1. Signals to monitor

- **Startup:** context creation time, initial auth/secret read duration, and startup or readiness failure causes.
- **Runtime:** Vault request counts, latency by KV/Transit/PKI group, errors by HTTP status/cause, retries, and timeouts.
- **Auth and leases:** login/renewal failures, remaining token/lease lifetime as aggregate metrics, secret rotation, and lease revocation events.
- **Shutdown:** in-flight work, executor/client shutdown duration, cleanup errors, and cancelled operations.

Never log `X-Vault-Token`, JWTs, AppRole secret IDs, KV values, private keys, sensitive ciphertexts, or full response bodies. Metric tags should use operation/engine names at appropriate granularity; avoid putting secret paths containing sensitive identifiers into high-cardinality labels. Detailed audit records must follow Vault and security logging policies.

### 9.2. Testing by level

| Test type | Minimum scenarios | Expected result |
| --- | --- | --- |
| Service unit tests | Mock `VaultOperations` returning KV responses, `null`, or errors | Service handles data and errors cleanly; no live Vault needed. |
| Spring context tests | Initialize bean graph and close context | Wiring succeeds; app-owned resource callbacks run on context close. |
| Isolated Vault integration | Dev Vault/Testcontainers, KV v2 mount, read-only policy, test auth | Reads expected paths; missing policy fails cleanly; no dependency on production tokens. |
| TTL / rotation | Short-TTL token or credentials, failed renew/login, revoked secrets | App detects failures, recovers, or enters controlled unavailable state. |
| Graceful shutdown | Active requests and lease tasks when stop signal arrives | Stops accepting new work; app-owned resources and tasks terminate cleanly. |

When using dev Vault in tests, use only dummy credentials/secrets, isolate namespaces, and clean up afterward. TTL tests should use short test-specific durations rather than waiting for production TTLs. Specifically include a case proving **the Spring context starts while the first Vault call fails**: this clearly demonstrates the difference between bean lifecycle and Vault readiness.

## 10. Design principles and self-check questions

A Spring Vault architecture with clear lifecycles must answer: which bean owns HTTP/TLS config; which bean owns the session; which component renews/refreshes secrets; how services behave when Vault is unavailable; and how graceful or abrupt shutdown behaves. Every responsibility needs a clear owner and concrete operational contract.

Answer these four questions after reading application code:

1. Once `VaultTemplate` is injected while Vault is sealed, has the application truly connected successfully? **Not necessarily**; verify when network calls occur and how readiness is evaluated.
2. If a singleton service holds database credentials with a 15-minute TTL, will they still be valid an hour later? **Not by default**; verify lease renewal/rotation and connection pool handling.
3. Is `@PreDestroy` guaranteed to run when Kubernetes forcibly kills a Pod? **No**; rely also on TTLs and server-side safeguards.
4. Can a `403` error when calling Transit be fixed by recreating `VaultTemplate`? **Usually not**; inspect Vault policy, path, capabilities, and identity/token first.

By separating **Spring bean lifecycle**, **token/session lifecycle**, and **secret/lease lifecycle**, you can design Vault clients that start predictably, run reliably under token rotation, and shut down safely without false assumptions about Java bean lifetimes.
