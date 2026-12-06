# Configuring SessionManager and TaskScheduler

In the **Java Configuration** chapter of **SPRING_VAULT**, creating a `VaultTemplate` and successfully reading a secret only tests the initial path: the application knows the Vault endpoint, has an authentication method, and has permissions for the called API. When a service runs for hours or days, tokens can expire, Vault may require re-login, and certain dynamic secrets need to be renewed or revoked according to their **lease**. That is why understanding `SessionManager` and `TaskScheduler` is necessary.

This lesson explains how Spring Vault manages tokens in Java applications, which beans `AbstractVaultConfiguration` provides out of the box, how to customize the scheduler in Java, and how to choose between `SimpleSessionManager` and `LifecycleAwareSessionManager`. It also distinguishes **token** lifecycle and **dynamic secret leases** from KV read operations, and presents error-handling, observability, and integration-testing scenarios.

> **Version scope:** Configuration examples use Spring Vault 3.2.x APIs, including `AbstractVaultConfiguration.TaskSchedulerWrapper`. Some HTTP client creation APIs and `LifecycleAwareSessionManager` change in Spring Vault 4.x. When applying this to a real project, check the Javadoc for your exact library version before adjusting extension methods.

## 1. The Problem: Tokens Expire While Applications Run Long-Term

Suppose an order-processing service goes through these steps:

1. Starts up and logs into Vault using a workload identity.
2. Receives a **Vault token** with a `read` policy for the application's secrets.
3. Calls `VaultTemplate` repeatedly throughout its lifetime.
4. The token approaches its TTL expiration; if renewable, it should be renewed properly.
5. When expired or revoked, authentication must be re-established if the login method supports it.
6. When the application shuts down, background tasks must be cleaned up and tokens handled responsibly.

You should not send a new login request for every secret read: doing so increases load on the auth backend, complicates token tracking, and causes failures under concurrency. Yet caching a token forever also fails because a token can expire or lose permissions.

Two components solve different parts of this problem:

| Component | Core function | What it does not solve on its own |
| --- | --- | --- |
| `ClientAuthentication` | Supplies or obtains a token per the auth method | Does not inherently manage the full token lifecycle |
| `SessionManager` | Provides a session token for requests; manages reuse/replacement depending on implementation | Does not grant Vault policies or decide which secrets can be read |
| `TaskScheduler` | Runs scheduled tasks, such as renewing tokens/leases on time | Does not authenticate to Vault or renew any credentials unless logic is registered |
| `SecretLeaseContainer` | Tracks leased secrets, supporting renew/rotate depending on secret type and config | Does not turn static KV secrets into leased secrets |
| `VaultTemplate` | Calls KV, Transit, PKI, token, etc. APIs through the auth/session infrastructure | Does not create Vault policies or roles |

Overall flow:

~~~mermaid
flowchart TD
    A["ClientAuthentication<br/>Token / AppRole / Kubernetes..."] --> B["SessionManager"]
    C["TaskScheduler"] --> B
    B --> D["VaultTemplate"]
    D --> E["Vault HTTP API"]
    C --> F["SecretLeaseContainer"]
    D --> F
    E --> G["KV / Transit / PKI"]
    F --> H["Dynamic secret lease<br/>if tracked by app"]
~~~

`SessionManager` manages the **token used for requests**; `SecretLeaseContainer` manages **secret leases** when the application uses the corresponding API/container. Both may rely on a scheduler, but their state and renewal permissions are separate concepts.

## 2. SessionManager: Obtaining and Reusing Tokens

The `org.springframework.vault.authentication.SessionManager` interface exposes the key method:

~~~java
VaultToken getSessionToken();
~~~

`VaultTemplate` can use `SessionManager` to obtain a session token instead of calling `ClientAuthentication.login()` directly on every business operation.

Spring Vault provides two typical implementations:

| Implementation | Basic behavior | Best suited for |
| --- | --- | --- |
| `SimpleSessionManager` | Logs in/obtains a token once on demand, synchronizes and reuses it; does not schedule renew/revoke | Simple cases, tests, long-lived tokens managed externally |
| `LifecycleAwareSessionManager` | Reuses tokens, coordinates with scheduler to renew when eligible; manages login token lifecycle by design | Long-running services needing TTL-based token management |
| Custom `SessionManager` | Controls `getSessionToken()` with specialized logic | Only when explicit requirements are not met by standard implementations |

**Key distinction:** `SimpleSessionManager` has no background task to renew tokens. It can return an expired token, causing subsequent requests using that token to fail. `LifecycleAwareSessionManager` inspects TTL/renewability metadata when the token and Vault permissions allow, and schedules renewal accordingly.

### 2.1. A Static Token Does Not Mean It Can Re-Login

With:

~~~java
ClientAuthentication authentication =
        new TokenAuthentication("token-provided-by-environment");
~~~

`TokenAuthentication` supplies an existing token. It **does not know** how to acquire a new token unless the external source changes. Even when paired with `LifecycleAwareSessionManager`, a non-renewable, revoked, or unrefreshable token can still leave the service unable to obtain a valid token.

By contrast, auth methods such as AppRole or Kubernetes can perform a **login** using workload credentials to request a new token, provided the source credentials remain valid and the Vault auth role allows it. Renewal, re-login, or retries still depend on token type, session manager, permissions, and configuration.

### 2.2. Difference Between Tokens and Login Tokens

Not all tokens share the same origin: a token may be handed directly to the application, or issued by Vault after a login. For a token created by a login provider, the session manager may handle revocation upon session teardown according to Spring Vault's mechanism. **Do not assume every static token, root token, or externally managed token will be revoked by Spring Vault on shutdown.**

When examining permissions and renewal errors, know whether the token is **renewable**, its actual TTL, and limits enforced by Vault such as `explicit_max_ttl`. A successful refresh does not mean a token can be extended indefinitely.

## 3. What Does TaskScheduler Do When a Token Nears Expiration?

`org.springframework.scheduling.TaskScheduler` is Spring's abstraction for running a task at a point in time or according to a trigger. `ThreadPoolTaskScheduler` is an implementation backed by a thread pool that can run background tasks without blocking business request threads.

When `LifecycleAwareSessionManager` receives a token with lease duration metadata and that token is renewable, it can **schedule asynchronous renewal** before the TTL expires. In common Spring Vault implementations, the default lead time is about **5 seconds** before expiration per `REFRESH_PERIOD_BEFORE_EXPIRY`; this is an implementation detail and should not be treated as a guarantee across all versions, auth methods, or network conditions.

~~~mermaid
sequenceDiagram
    participant App as Service
    participant Manager as SessionManager
    participant Scheduler as TaskScheduler
    participant Vault as Vault

    App->>Manager: getSessionToken()
    Manager->>Vault: login if needed
    Vault-->>Manager: Token with TTL
    Manager-->>App: Current token
    Manager->>Scheduler: Schedule renewal when eligible
    Note over Scheduler: Lead time before expiry
    Scheduler->>Vault: renew-self or refresh per manager
    Vault-->>Scheduler: New TTL or error
    App->>Manager: getSessionToken() on next request
    Manager-->>App: Valid token if still available
~~~

This model has practical limits:

- Vault disallows renewing certain token types, or the token has reached its maximum TTL.
- With clock skew, slow networks, or an overloaded scheduler, the task may execute late.
- When Vault is temporarily unavailable, renewal can fail; proper monitoring and retry/recovery policies are required.
- The scheduler may be shut down before tasks finish; the application must manage shutdown cleanly.
- Simply creating a `TaskScheduler` **does not automatically register** renewal tasks unless the application uses the appropriate session/lease components.

Therefore, you cannot claim "because a scheduler is configured, the token will never expire."

## 4. What Does AbstractVaultConfiguration Provide Out of the Box?

With Java configuration via `AbstractVaultConfiguration`, the application must implement `vaultEndpoint()` and `clientAuthentication()`. Meanwhile, the following infrastructure beans **are already supported by the base class**:

| Base class API | Role |
| --- | --- |
| `vaultTemplate()` | Creates the `VaultTemplate` bean using the session manager |
| `sessionManager()` | Defaults to configuring `LifecycleAwareSessionManager` based on `clientAuthentication()` |
| `threadPoolTaskScheduler()` | Creates the `vaultThreadPoolTaskScheduler` bean as a `TaskSchedulerWrapper` |
| `secretLeaseContainer()` | Provides a container managing leases for registered tracked secrets |

In Spring Vault 3.2.x, the scheduler is **wrapped** in `AbstractVaultConfiguration.TaskSchedulerWrapper`, isolating the Spring Vault thread pool from other application schedulers. This scheduler is used by session lifecycle management and `SecretLeaseContainer`. For configurations needing only standard token management, **overriding `sessionManager()` or `threadPoolTaskScheduler()` is not mandatory**.

Decision matrix:

| Need | Approach |
| --- | --- |
| Just learning Vault connectivity, no tuning needed | Keep `AbstractVaultConfiguration` defaults |
| Renewal tasks delayed by background workload | Consider increasing the Vault scheduler pool size |
| Want to share an application-managed scheduler | Use `fromInstance(...)` wrapper per compatible API |
| Want to skip lifecycle management for a simpler manager | Override `sessionManager()` with `SimpleSessionManager`; accept no auto-renew/revoke |
| Want complex custom refresh rules | Check `LifecycleAwareSessionManager` and refresh trigger APIs for your exact version |

Advanced options should only be added once you clearly understand shutdown responsibilities, concurrency, and credential lifecycles.

## 5. Runnable Example: Java Configuration and Customizing the Scheduler

This example uses Spring Boot, Java 17 or later, and `spring-vault-core`. In `pom.xml`:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

The project must manage a Spring Vault version compatible with Spring Framework via dependency management/BOM or declare a specific version. The wrapper methods below reference Spring Vault 3.2.x APIs.

### 5.1. Preparing the Vault Dev Server

In the first terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

In the second terminal (Bash):

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token
vault kv put secret/orders/api apiKey=local-demo-key
~~~

PowerShell uses:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
vault kv put secret/orders/api apiKey=local-demo-key
~~~

Assumes `secret` is mounted as KV v2 on the dev server. Check with `vault secrets list -detailed` if your local Vault is customized. **Dev server root tokens and HTTP must never be used in production.**

### 5.2. Java Configuration Class

Create `VaultJavaConfiguration.java`:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;
import org.springframework.vault.config.AbstractVaultConfiguration.TaskSchedulerWrapper;

@Configuration
public class VaultJavaConfiguration extends AbstractVaultConfiguration {

    private final Environment environment;

    public VaultJavaConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        URI uri = URI.create(
                environment.getRequiredProperty("VAULT_ADDR"));

        String scheme = uri.getScheme();
        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException(
                    "VAULT_ADDR must be an http(s)://host[:port] base URL");
        }

        int port = uri.getPort() >= 0
                ? uri.getPort()
                : ("https".equalsIgnoreCase(scheme) ? 443 : 80);

        VaultEndpoint endpoint = VaultEndpoint.create(uri.getHost(), port);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));
        return endpoint;
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = environment.getRequiredProperty("VAULT_TOKEN");
        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "VAULT_TOKEN must not be blank");
        }
        return new TokenAuthentication(token);
    }

    // Optional: tune Spring Vault's dedicated scheduler.
    @Override
    @Bean("vaultThreadPoolTaskScheduler")
    public TaskSchedulerWrapper threadPoolTaskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lifecycle-");
        scheduler.setRemoveOnCancelPolicy(true);

        // Wrapper is responsible for invoking lifecycle init/destroy.
        return new TaskSchedulerWrapper(scheduler);
    }

    // No need to override sessionManager():
    // AbstractVaultConfiguration provides LifecycleAwareSessionManager
    // by default using the scheduler above.
}
~~~

**Explanation:**

1. `vaultEndpoint()` specifies the server; the local example uses `VAULT_ADDR=http://127.0.0.1:8200`.
2. `clientAuthentication()` provides an existing token. This is for practice only; production should consider AppRole, Kubernetes auth, or another workload identity.
3. `threadPoolTaskScheduler()` **overrides the exact base-class extension point** and preserves the bean name `vaultThreadPoolTaskScheduler`. This replaces the Vault-dedicated scheduler instead of creating an unused scheduler bean.
4. `TaskSchedulerWrapper` handles initializing and shutting down the thread pool according to Spring's lifecycle. Do not manually call `scheduler.initialize()` in this example.
5. Pool size `2` only illustrates customization. Actual sizing must consider the number of renew/lease tasks, execution duration, Vault latency, and concurrency.
6. The default `SessionManager` remains `LifecycleAwareSessionManager`. `VaultTemplate` continues using this infrastructure without defining an extra bean.

This example omits URI path/userinfo/query checks to stay focused on sessions and the scheduler. In a real application, accept only valid base URLs, use HTTPS/TLS in staging and production, and verify CA/trust store, timeouts, and network settings.

### 5.3. No Need to Replace the Scheduler If Defaults Suffice

If you want the default configuration, **remove the entire `threadPoolTaskScheduler()` override method** and its unused imports. `AbstractVaultConfiguration` still registers the scheduler and session manager. Only add customization when operational requirements and metrics justify it.

## 6. How to Share an Existing Scheduler?

In some systems, the application already has a centrally managed `ThreadPoolTaskScheduler`, such as a platform scheduler. Spring Vault provides `TaskSchedulerWrapper.fromInstance(...)` to use a scheduler **already initialized and lifecycle-managed by Spring**.

Alternative configuration replacing the scheduler portion in section 5:

~~~java
// Placed in an application @Configuration class:
@Bean("sharedBackgroundScheduler")
public ThreadPoolTaskScheduler sharedBackgroundScheduler() {
    ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
    scheduler.setPoolSize(4);
    scheduler.setThreadNamePrefix("shared-background-");
    return scheduler;
}
~~~

In the `AbstractVaultConfiguration` subclass, once an existing scheduler has been injected from Spring:

~~~java
@Override
@Bean("vaultThreadPoolTaskScheduler")
public TaskSchedulerWrapper threadPoolTaskScheduler() {
    return TaskSchedulerWrapper.fromInstance(existingScheduler);
}
~~~

Here `existingScheduler` is a **`ThreadPoolTaskScheduler` field injected from the `sharedBackgroundScheduler` bean** into the configuration class; the second snippet is an alternative example and must not be copied alongside the method in section 5. When implementing this, use constructor injection and `@Qualifier("sharedBackgroundScheduler")` to select the right scheduler and avoid ambiguity when multiple `TaskScheduler` beans exist. With `fromInstance(...)`, the wrapper **does not own** the external scheduler's lifecycle; Spring or its original owner must initialize and shut down that scheduler.

Only share a scheduler when you understand the mutual impact: application background work can delay token/lease renewals and vice versa. For production, a dedicated Vault scheduler is usually easier to isolate and monitor.

## 7. Overriding SessionManager Only When Truly Necessary

### 7.1. Keeping the Default LifecycleAwareSessionManager

This is the right choice for most workloads whose tokens must be managed by TTL. Spring Vault wires `ClientAuthentication`, the session manager, and the scheduler together when creating `VaultTemplate`. When using `AbstractVaultConfiguration`, **do not** write:

~~~java
@Bean
public SessionManager anotherSessionManager() {
    // Do not create a second bean just to duplicate the default.
    throw new UnsupportedOperationException("Illustration only");
}
~~~

The snippet above illustrates an **anti-pattern**, not code to add. Creating two `SessionManager` beans can cause infrastructure duplication or make services inject the wrong instance.

### 7.2. If Forced to Use SimpleSessionManager

For demo environments where token lifecycles are managed completely outside the application, you can **replace** the `sessionManager()` method in the subclass:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;

// Inside the class extending AbstractVaultConfiguration:
@Override
@Bean
public SessionManager sessionManager() {
    return new SimpleSessionManager(clientAuthentication());
}
~~~

This is an **alternative** to the default manager. `SimpleSessionManager` can still reuse tokens, but **does not schedule renewals or revocations**. If a static token expires mid-run, subsequent Vault requests can fail until the service receives new credentials and the lifecycle is re-established.

Do not pick `SimpleSessionManager` merely to silence renewal errors: identify the actual permission/TTL cause and design proper credential issuance instead.

### 7.3. When to Instantiate LifecycleAwareSessionManager Manually?

Only override if you need a custom refresh trigger, replacement authentication management, or custom HTTP client integration. In Spring Vault 3.2.x, a typical constructor accepts:

~~~java
new LifecycleAwareSessionManager(
    clientAuthentication,
    taskScheduler,
    restOperations);
~~~

In Spring Vault 4.x, APIs around `RestClient` and `VaultClient` were expanded, and several constructors taking `RestOperations` were marked deprecated. Therefore, the snippet above **illustrates the 3.2-generation signature**, not a drop-in snippet for every version. When custom extension is not genuinely needed, keeping the default `sessionManager()` avoids version coupling and wrong initialization dependencies.

One way to verify session manager behavior is to inspect lifecycle event logs and test TTL behavior with a real renewable token, rather than forcing `getSessionToken()` to run on a custom schedule from business code.

## 8. How Is Token Lifecycle Different from a Secret Lease?

This distinction is especially important when learning Spring Vault.

| Criterion | Token | Dynamic secret lease | Static KV secret |
| --- | --- | --- | --- |
| What is it used for? | Authenticating Vault requests | Authorizing use of time-bounded credentials/resources | Storing application data like username/password |
| Which component manages it? | `SessionManager` / auth backend | `SecretLeaseContainer` or corresponding lease logic | `VaultKeyValueOperations` on read/write |
| Does it have a TTL? | May have a TTL, renewable or non-renewable | Usually has lease duration and lease ID | A KV read normally does not issue a new lease |
| How is it renewed? | Token renewal per permissions and token type | Lease renewal per secrets engine capabilities | Does not renew a "KV lease" on every read |
| What does revocation affect? | Token becomes invalid; access through it is lost | Credentials/resources may expire early | KV data does not disappear when a token is revoked |

Examples:

- A service uses the `orders-reader` token to **read `secret/orders/api` in KV v2**: this is a static KV operation and does not generate a separate secret lease per read. However, the token calling Vault can still expire by TTL.
- A service requests **dynamic database credentials**: Vault returns a credential pair with a TTL/lease ID. A lease-management component must handle renew/rotate/revoke timing alongside token management.
- A service calls **Transit encryption**: requires permissions on the Transit path, and does not automatically create a database lease.
- A service requests a **PKI certificate**: has validity periods and specialized handling/revocation mechanisms; do not assume every certificate behaves like an auto-renewable lease.

### Does SecretLeaseContainer Automatically Track Every Path?

No. The fact that `AbstractVaultConfiguration` creates a `SecretLeaseContainer` bean does not mean Spring Vault automatically discovers, reads, and tracks every secret across all mounts. The application or integration must register specific leases/secrets to manage via the appropriate API and configuration.

For dynamic credentials, you must also plan how the application consumes new values (updating connection pools, rotating certificates, refreshing clients, etc.) when a lease expires or is re-issued. The scheduler only drives **when handling runs**; it does not automatically swap a JDBC connection currently using old credentials.

## 9. Observing Token Lifetime in Practice Exercises

### 9.1. A Dev Root Token Is Insufficient to Test Renewal

The dev server's `dev-only-token` is handy for testing KV reads, yet unsuitable for proving that `LifecycleAwareSessionManager` renews tokens properly: a dev root token does not simulate the full TTL, policy, and login lifecycle of production workloads.

To test token lifecycle, use a token with a **real configured** TTL/renewability or log in via an auth method like AppRole/Kubernetes with a time-bounded role. Inspect the `auth/token/lookup-self` policy, renewability permissions when needed, TTL, max TTL, and re-login behavior per Vault policies.

### 9.2. Checking KV v2 with VaultTemplate

Create `OrdersSecretReader.java` in the Spring Boot application:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretReader {

    private final VaultTemplate vaultTemplate;

    public OrdersSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public boolean canReadApiKey() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/api");

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get("apiKey") instanceof String apiKey
                && !apiKey.isBlank();
    }
}
~~~

Spring uses `SessionManager` to supply a token for requests through `VaultTemplate`. The corresponding HTTP path when reading is `GET /v1/secret/data/orders/api`; the KV v2 read policy requires:

~~~hcl
path "secret/data/orders/api" {
  capabilities = ["read"]
}
~~~

A startup check can inject `OrdersSecretReader` and invoke `canReadApiKey()`, logging only whether the read succeeded or failed. **Never log tokens, apiKey, full responses, or secret data.**

One successful read only proves connectivity, auth, and policy at that moment. To test renewal over time, use a renewable token with a controlled short TTL, observe at least one renewal cycle, and verify reads continue after the original TTL would have expired. Do not treat a non-expiring root token as proof of correct session lifecycle behavior.

## 10. Common Errors When Configuring SessionManager/TaskScheduler

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Missing `VAULT_TOKEN` error at startup | Credential not provided to Java process | Supply env var at runtime; use workload auth in production |
| Works initially, 403 after TTL | Token expired/revoked or policy changed | Check token lifecycle, renew/login permissions, and policy |
| Scheduler exists, but no token renewal observed | Token not renewable, no TTL, or no task scheduled | Verify token type, lookup/renew permissions, and active session manager |
| Renewal task runs late | Small thread pool, congested scheduler, JVM pause, or slow Vault | Monitor latency, queue, threads, and scheduled execution timing |
| Still fails after increasing pool size | Not a thread shortage: Vault sealed, network/TLS, policy | Isolate root cause before tuning |
| HTTP 401 or 403 during renewal | Token revoked, lacks permission, or hit max TTL | Verify auth role, permissions, and Vault TTL limits |
| Two `SessionManager` beans exist | Override did not replace default bean or overlapping auto-config | Check bean names, `@Bean` definitions, and loaded configurations |
| `RejectedExecutionException` | Scheduler already shut down or rejected task | Check bean lifecycle and application shutdown sequence |
| App exits but threads stay alive | Manually created scheduler outside Spring without cleanup | Let Spring manage the bean or lifecycle-owning wrapper |
| KV v2 reads fine, but dynamic secret lease expires | Only managing tokens, not secret leases | Configure `SecretLeaseContainer` and engine-specific rotation |
| TaskScheduler runs fine, but KV requests get 404 | Wrong mount or secret path | Verify `secret`, `orders/api`, and `KV_2` |
| TLS handshake / timeout | Connectivity issue, not scheduler | Check endpoint, CA, DNS, timeouts, and Vault state |

**Do not try to renew tokens yourself by calling the renew API across multiple business threads** when the session manager already manages it. That easily introduces race conditions and overwrites token state. If custom behavior is needed, centralize it at the session layer.

### Token Revoked While the Application Is Still Running

Not every failure can be recovered immediately via refresh. If the workload identity allows re-login, the session manager/login logic may obtain a new token depending on the error and version. If `TokenAuthentication` merely holds a revoked static token, the application has no fresh credential to re-login with. You need a deployment-level rotation/re-issuance process or a switch to a workload auth method capable of obtaining new tokens.

## 11. Meaningful Integration Testing

For this lesson, test **both infrastructure wiring and time-based behavior**, rather than mocking every method in isolation.

| Scenario | What to verify |
| --- | --- |
| Spring context with `AbstractVaultConfiguration` | Has expected `VaultTemplate`, `SessionManager`, and scheduler |
| Overridden scheduler pool size `2` | `vaultThreadPoolTaskScheduler` bean is created properly; pool starts/stops with Spring |
| Valid token, populated KV v2 | Service reads secret accurately and does not log credentials |
| Non-renewable token | Does not assume auto-renew; handles TTL and limits cleanly |
| Renewable token, short TTL | Renewal is observed in time and KV reads keep succeeding |
| Token hits max TTL or is revoked | Manager does not spin indefinitely; fails or re-logins per design |
| AppRole or Kubernetes auth | New token issued for workload role when eligible, with right policy |
| Vault temporarily unavailable | Appropriate timeouts, backoff/recovery; does not permanently stall scheduler |
| Many concurrent lease tasks | Pool size is sufficient and does not starve token renewal |
| Spring context shutdown | Scheduler/session resources are released per lifecycle |
| Dynamic secret with lease | Lease is registered properly and receives events/new values on renew/rotate |
| Static KV | KV is not confused with a secret that generates a lease on every read |

You can use a real Vault in a test environment, a Vault dev container, or Testcontainers for KV/token tests. Tests for AppRole, Kubernetes, or dynamic leases must configure matching auth backends/secrets engines to reflect reality. Mocking `VaultTemplate` only tests Java logic—**it does not prove** the scheduler actually renewed tokens or that Vault policies are correct.

Integration test suites should not rely on arbitrary sleeps or non-expiring root tokens; control TTLs, test revoke/renew paths explicitly, and minimize flakiness from clock drift and network jitter.

## 12. Observability and Safe Operations

For long-running services, key signals include:

- **Authentication:** login success/failure rates, auth method type, token acquisition errors, re-login counts.
- **Token lifecycle:** renewal failures, expired tokens, TTL limits, and authentication/session events supported by the framework.
- **TaskScheduler:** active thread count, delayed/rejected task counts, renewal latency, and signs of thread pool starvation.
- **Secret leases:** tracked lease count, failed renew/rotate counts, expiring leases, and impact of credential rotation on business connections.
- **Vault connectivity:** latency, timeouts, HTTP 4xx/5xx statuses, TLS errors, Vault sealed/unavailable states, and HA node switches.

Never write **Vault tokens, AppRole SecretIDs, Kubernetes JWTs, database passwords, PKI private keys, or KV contents** into logs, metric labels, traces, or test reports. To correlate rejected requests, use Vault audit logs with proper access controls and retention policies.

Define clear rules for approaching TTL and failed renewals: bounded retries, backoff with jitter, alerts before service degradation, and clarity on when re-login is needed. **Missing `read` policies will never be fixed by a scheduler or a larger thread pool.**

## 13. Self-Assessment After the Lesson

1. How do `ClientAuthentication` and `SessionManager` differ in responsibility?
2. Why is `SimpleSessionManager` unsuitable if tokens have short TTLs and no external refresh mechanism?
3. Can `LifecycleAwareSessionManager` renew a non-renewable or already-revoked token?
4. Which session- and scheduler-related beans does `AbstractVaultConfiguration` provide? When should you override them?
5. In Spring Vault 3.2.x, why does the `threadPoolTaskScheduler()` override example return `TaskSchedulerWrapper` instead of returning `ThreadPoolTaskScheduler` directly?
6. Why does the token used to read KV v2 have a TTL while each static KV read does not get its own secret lease?
7. If token renewals run slowly during peak hours, what signals should you collect before increasing pool size?
8. When using Kubernetes auth, what is the source credential for re-logging in? Why does replacing a static token with workload auth improve session lifecycle?
9. When the client gets a 403 from `secret/data/orders/api`, why is changing `TaskScheduler` not the solution?
10. Why is a startup test with a dev root token not enough to prove renew/rotate mechanisms work?

**Expected outcome:** you can explain the `ClientAuthentication -> SessionManager -> VaultTemplate` flow, understand that `AbstractVaultConfiguration` provides `LifecycleAwareSessionManager` and a scheduler for renewals by default, customize `TaskSchedulerWrapper` when needed, and distinguish token lifecycles from secret leases. This foundation helps Java applications integrate Vault more safely across KV, Transit encryption, PKI, workload authentication, monitoring, and integration testing.

### Official References

- [Spring Vault: Session Management and VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html)
- [Javadoc: AbstractVaultConfiguration](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [Javadoc: LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [Javadoc: AbstractVaultConfiguration.TaskSchedulerWrapper](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/config/AbstractVaultConfiguration.TaskSchedulerWrapper.html)
