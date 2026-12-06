# Managing Client Shutdown and Stopping Background Tasks

In the **Java Configuration** chapter of **SPRING_VAULT**, properly configuring `VaultEndpoint`, `ClientAuthentication`, and `VaultTemplate` only solves the **first half** of integrating HashiCorp Vault. For a long-running Java application, you also need to close clients in order, stop token/lease renewal tasks, and release HTTP resources when the application stops serving traffic.

A single successful KV secret read does not guarantee the application will shut down cleanly. If the scheduler keeps running after the HTTP client or token has been destroyed, renewal requests may fail or keep JVM threads alive. Conversely, if the token is revoked before dynamic secret leases are revoked, lease revocation may lack valid credentials to complete.

This lesson covers **resource ownership**, Spring `ApplicationContext` callbacks, using `AbstractVaultConfiguration`, distinguishing `SecretLeaseContainer.stop()` from `destroy()`, closing standalone Java programs, and designing graceful shutdown for services. The concepts apply directly to KV, dynamic database secrets, token/session lifecycles, Transit encryption, PKI, and integration testing.

> **API scope:** Concepts such as `VaultTemplate`, `SessionManager`, `SecretLeaseContainer`, and `AbstractVaultConfiguration.TaskSchedulerWrapper` are supported across common Spring Vault branches such as 3.2 and 4.1. Constructors involving `VaultClient` exist only from Spring Vault 4.1. When editing production code, verify against the Javadoc of the exact Spring Vault and Spring Framework versions your project uses.

## 1. Why Closing a Vault Client Requires More Than "Destroying an Object"

A simple application might call:

~~~java
VaultTemplate template =
        new VaultTemplate(endpoint, authentication);
~~~

However, a production application may also own:

- **`SessionManager`:** holds the session token, schedules renewal tasks, and may manage revocation.
- **`TaskScheduler`:** executes scheduled background tasks to renew tokens or secret leases.
- **`SecretLeaseContainer`:** tracks dynamic secrets, renews or rotates credentials, and attempts to revoke leases upon destruction.
- **HTTP client or connection pool:** manages connections, TLS, keep-alive, and associated executors.
- **Business consumers:** JDBC pools, signing services, Transit/PKI clients, or background jobs still using credentials.
- **Spring `ApplicationContext`:** creates, owns, and invokes lifecycle callbacks for registered beans.

Simply dropping Java references to `VaultTemplate` lets the garbage collector reclaim memory, **not** shut down schedulers, revoke leases, or close connection pools.

~~~mermaid
flowchart TD
    A["Application preparing to stop"] --> B["Stop accepting new work"]
    B --> C["Wait for in-flight requests/jobs within a bound"]
    C --> D["Stop scheduling new renewals/rotations"]
    D --> E["Clean up owned leases where appropriate"]
    E --> F["Close session/token and scheduler"]
    F --> G["Close owned HTTP resources"]
    G --> H["Process exits"]
~~~

This is the **target order**: actual ordering depends on the dependency graph and bean lifecycles. Do not manually destroy beans that Spring already manages; nor assume shutdown always completes if Vault is unavailable.

## 2. Distinguishing stop, destroy, revoke, and close

These terms frequently appear together yet do not mean the same thing.

| Action | Target | Main consequence | What must not be inferred |
| --- | --- | --- | --- |
| `stop()` | `SmartLifecycle`, `SecretLeaseContainer` | Stops scheduled tasks and event emission of the component | **Does not automatically revoke** active leases |
| `destroy()` | `DisposableBean` | Callback releasing resources owned by the bean | Does not mean every secret/token in Vault is deleted |
| `shutdown()` | Scheduler/executor | Rejects new tasks, shuts down threads per policy | Not equivalent to revoking a Vault token |
| Token revoke | Vault token API or appropriate session manager | Invalidates the token for API calls | Not how you delete a KV secret |
| Lease revoke | Vault lease API | Cancels/revokes dynamic credentials per engine | Does not apply to each static KV read |
| HTTP client close | Connection manager/HTTP stack | Frees connections, executors, sockets owned by the client | Does not invalidate the token itself |
| Context `close()` | Spring `ConfigurableApplicationContext` | Triggers stop/destroy on managed beans | Does not guarantee remote cleanup succeeds if network fails |

**The most important rule:** whichever component creates and owns a resource is responsible for cleaning it up, **unless** ownership has been explicitly transferred to Spring or another infrastructure layer.

### A Classic Design Mistake

Suppose an application manually creates a `ThreadPoolTaskScheduler` and hands it to three other beans. If one bean calls `scheduler.shutdown()` when it stops, the other two beans may hit `RejectedExecutionException` when trying to schedule work. The right rule is that only the **scheduler owner** may shut it down, and consuming clients must stop scheduling beforehand.

## 3. Who Owns Resources in Spring Vault?

| Component | Managed by Spring as a bean? | What can happen on shutdown? | Notes |
| --- | --- | --- | --- |
| `VaultTemplate` | Yes, if declared as `@Bean`/auto-config | Spring calls `DisposableBean.destroy()` | Do not call manually again on the same bean |
| `LifecycleAwareSessionManager` | Yes, if registered as a bean | Tears down session, stops refresh; may revoke its managed **LoginToken** | Does not revoke static `VaultToken` by default |
| `SimpleSessionManager` | Possibly | Has no background renewal mechanism of the lifecycle manager | Do not confuse with a login manager |
| `SecretLeaseContainer` | Yes, if registered as a bean | Spring handles `SmartLifecycle` and `DisposableBean`; `destroy()` attempts to revoke managed leases | `stop()` **does not** revoke |
| `ThreadPoolTaskScheduler` | Possibly | Shuts down worker threads per lifecycle/config | Scheduler may be shared |
| `TaskSchedulerWrapper` | Yes, in `AbstractVaultConfiguration` | Wraps Spring Vault's scheduler and executes callbacks per ownership | `fromInstance(...)` does not own the external scheduler's lifecycle |
| HTTP client/connection manager | Depends on creation | Only closes automatically if an owner/callback exists | Check specific APIs and bean destruction |
| `VaultEndpoint` | May or may not be | Mostly holds connection metadata | Not an open network connection |

According to Spring Vault's Javadoc, `VaultTemplate` implements both `InitializingBean` and `DisposableBean`. `LifecycleAwareSessionManager` also provides `destroy()`, and `SecretLeaseContainer` implements `SmartLifecycle` and `DisposableBean`. Therefore, let `ApplicationContext` invoke callbacks for objects **declared as beans**.

### Static Tokens vs. LoginTokens

- `TokenAuthentication` provides a pre-existing `VaultToken`. This token is **not automatically revoked** simply because the application exits; often it is owned by Vault Agent, a deployment platform, or another provisioning process.
- Auth methods that mint a new token on login typically return a `LoginToken` with TTL metadata. `LifecycleAwareSessionManager` can renew and attempt to revoke a session-managed `LoginToken` at shutdown, per Vault's contract and capabilities.
- An already-expired or externally revoked token cannot be renewed by triggering shutdown. Failed network cleanup must be monitored and handled on the Vault side.

**Never turn a cleanup failure into an excuse to write tokens/SecretIDs into logs.** Log only the operation type, error category, and non-sensitive metadata.

## 4. Using AbstractVaultConfiguration to Let Spring Manage Lifecycles

When a project uses `AbstractVaultConfiguration`, you implement the two mandatory methods:

- `vaultEndpoint()` returns the Vault address.
- `clientAuthentication()` returns the authentication mechanism.

The base class can supply beans such as `VaultTemplate`, `SessionManager`, `SecretLeaseContainer`, and Vault's dedicated scheduler. In current versions, `sessionManager()` defaults to `LifecycleAwareSessionManager`, and `threadPoolTaskScheduler()` returns `TaskSchedulerWrapper`.

### 4.1. Java Configuration with a Dedicated Scheduler

Example for Spring Boot, Java 17 or later. Create `VaultLifecycleConfiguration.java`:

~~~java
package com.example.vault;

import java.net.URI;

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
public class VaultLifecycleConfiguration extends AbstractVaultConfiguration {

    private final Environment environment;

    public VaultLifecycleConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        URI uri = URI.create(
                environment.getRequiredProperty("app.vault.uri"));
        String scheme = uri.getScheme();

        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || (uri.getRawPath() != null
                    && !uri.getRawPath().isEmpty()
                    && !"/".equals(uri.getRawPath()))) {
            throw new IllegalArgumentException(
                    "app.vault.uri must be a valid Vault base URL");
        }

        return VaultEndpoint.from(uri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = environment.getRequiredProperty("app.vault.token");
        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "app.vault.token must not be blank");
        }

        // Demo token for learning. Production should prefer workload auth.
        return new TokenAuthentication(token);
    }

    @Override
    @Bean("vaultThreadPoolTaskScheduler")
    public TaskSchedulerWrapper threadPoolTaskScheduler() {
        ThreadPoolTaskScheduler scheduler =
                new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lifecycle-");
        scheduler.setRemoveOnCancelPolicy(true);

        // Avoid running queued renewal tasks while shutting down.
        scheduler.setWaitForTasksToCompleteOnShutdown(false);
        scheduler.setAwaitTerminationSeconds(5);

        // Wrapper owns the lifecycle of this new scheduler.
        return new TaskSchedulerWrapper(scheduler);
    }
}
~~~

**Meaning:**

1. `VaultEndpoint` and `ClientAuthentication` are invoked by Spring while building Vault infrastructure; they are not re-read on every KV request.
2. `AbstractVaultConfiguration` registers `VaultTemplate` and the session manager, avoiding an extra `@Bean VaultTemplate` that could cause duplicate bean conflicts.
3. The Vault-dedicated scheduler has the bean name **`vaultThreadPoolTaskScheduler`**. Override the exact base-class method so the session/lease manager uses it.
4. `TaskSchedulerWrapper` handles init/destroy callbacks of the inner `ThreadPoolTaskScheduler`. **Do not manually call `scheduler.initialize()` and `scheduler.shutdown()`** inside this bean factory.
5. `setWaitForTasksToCompleteOnShutdown(false)` prevents continuing to process stale periodic tasks after the application intentionally stops. `setAwaitTerminationSeconds(5)` is an illustrative bound; test actual behavior with your Spring Framework version and execution times.
6. The lab token from `app.vault.token` is not a production identity; do not infer from this config that the token will always renew or re-login automatically.

There is no need to override the scheduler if defaults already meet your needs. Thread pool tuning must be based on lease counts, renewal frequency, and Vault response times—never inflate threads just to mask a policy error.

### 4.2. Environment Properties

`src/main/resources/application.yml`:

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR}
    token: ${VAULT_TOKEN}
~~~

`src/main/resources/application-local.yml`:

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR:http://127.0.0.1:8200}
~~~

The `app.vault.*` keys are **conventions of this example**, not standard `EnvironmentVaultConfiguration` properties. In other environments, supply `VAULT_ADDR` explicitly and use HTTPS with valid certificates/trust stores; never leave an HTTP fallback in production.

## 5. When Does Spring Close Beans?

In a containerized Spring Boot web application, when the process receives a controlled termination signal, the app normally starts graceful shutdown and Spring closes `ApplicationContext`. For non-web applications, you can also close the context explicitly or register a shutdown hook.

Related mechanisms:

| Spring API | Timing | Function |
| --- | --- | --- |
| `InitializingBean.afterPropertiesSet()` | After bean properties are set | Prepares resources and state |
| `SmartLifecycle.start()` | Context refresh/start phase | Starts auto-start components such as lease tracking |
| `SmartLifecycle.stop(...)` | Context stop phase | Halts ongoing work by phase |
| `DisposableBean.destroy()` | When bean is destroyed | Releases/revokes resources owned by the bean |
| `@PreDestroy` | Before bean destruction | Application-defined cleanup hook |
| `@Bean(destroyMethod="...")` | On context close | Specifies the close method for a bean |
| `@DependsOn` | Singleton init and destroy | Dependent bean is destroyed **before** the bean it depends on |

With `@DependsOn("vaultSessionManager")`, for instance, a consumer bean is initialized after the dependency and destroyed before it. This helps manage ordering when dependencies cannot be expressed through constructor injection; use the **exact actual bean name**. Do not assume arbitrary shutdown ordering among unrelated beans is guaranteed by Spring.

### Two Phases to Distinguish

- **Stop phase:** halts `SmartLifecycle` components, normally executed before singleton destruction.
- **Destroy phase:** invokes `@PreDestroy`/`DisposableBean.destroy()` and releases resources.

A bean may need HTTP connectivity during the destroy phase to revoke leases; therefore avoid closing required sessions or HTTP clients **too early**. Especially with multiple `VaultTemplate` beans, define the exact dependencies and owners per Vault cluster.

## 6. SecretLeaseContainer: How Exactly Does stop() Differ from destroy()?

`SecretLeaseContainer` is the clearest example of this distinction:

- `start()`: begins fetching registered secrets and processing leases/events.
- `stop()`: stops renewal, rotation, and event emission; **active leases are not marked expired or revoked solely by stop**.
- `destroy()`: shuts down the container and **attempts to revoke the leases it manages** per Spring Vault's API/contract.

Comparison table:

| Before shutdown | After `stop()` | After successful `destroy()` |
| --- | --- | --- |
| Dynamic secret still has TTL | Lease may still remain valid in Vault | Lease revocation requested and credentials may be invalidated |
| Scheduled renewal task | Container stops renewing/rotating | Container destroyed, cannot restart |
| Lease listeners | Stops publishing lifecycle events | Container cleaned up |
| Token used to call Vault | Unchanged solely by stop | Depends on session manager and destruction order; **does not mean all tokens are revoked** |

**Never treat `stop()` and `destroy()` as one action.** With `ApplicationContext`, Spring typically calls stop during the lifecycle phase and destroy during bean teardown. In standalone mode, calling only `stop()` and exiting means the application **skips `destroy()`'s lease revocation request**.

### Lease Cleanup Can Fail

Calling `destroy()` is a **best-effort attempt to send a revoke request**, not an absolute guarantee that every credential in Vault has been invalidated. For example: Vault sealed, network timeout, already-revoked token, or sudden workload kill. Hence, designs still need bounded TTLs, least-privilege policies, cleanup failure observability, and incident response procedures.

## 7. Registering Dynamic Secrets Before the Container Auto-Starts

`AbstractVaultConfiguration` can already provide a `SecretLeaseContainer` bean. **Having the container does not mean it automatically scans every secrets engine.** The application or integration must register the paths to track.

Example for a test environment **where the database secrets engine is already enabled** at `database/creds/orders-reader`. You can register a dynamic secret before the `SmartLifecycle` auto-start phase:

~~~java
package com.example.vault;

import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.vault.core.lease.SecretLeaseContainer;

@Configuration(proxyBeanMethods = false)
@Profile("dynamic-lease-demo")
public class LeaseRegistrationConfiguration {

    @Bean
    SmartInitializingSingleton registerOrdersLease(
            SecretLeaseContainer leaseContainer) {

        return () -> leaseContainer.requestRotatingSecret(
                "database/creds/orders-reader");
    }
}
~~~

`SmartInitializingSingleton` runs after regular singletons are instantiated, before the context's `SmartLifecycle` auto-start phase. This registers the secret before the container starts issuing credentials. **Only enable this profile in an environment where the real engine and policy are configured**; otherwise the container may fail when requesting the secret.

On shutdown:
1. The application stops accepting new work and stops credential consumers.
2. Spring stops lifecycle components.
3. `SecretLeaseContainer.destroy()` attempts to revoke managed leases.
4. Sessions/tokens and scheduler/HTTP resources must remain available while cleanup executes.

This example does not implement JDBC connection pool rotation itself. In a real system, receiving new credentials from lease events must also update business connections, and old credentials must be retired in a controlled way.

### KV and Transit Do Not Create Leases the Same Way

- Reading `secret/demo/app` from **static KV v2** normally does not create a separate secret lease.
- Calling Transit encryption with a token on `transit/encrypt/...` is a policy-governed API call; it does not automatically create a database credential lease.
- PKI certificates have their own validity periods and revocation/rotation mechanisms; newer Spring Vault versions provide dedicated certificate management abstractions. Do not blindly put every certificate into a `SecretLeaseContainer` like dynamic database credentials.

## 8. Avoid Closing the Scheduler Before Handling Leases and Tokens

An intentional shutdown sequence:

~~~mermaid
sequenceDiagram
    participant App as App/Ingress
    participant Lease as SecretLeaseContainer
    participant Session as SessionManager
    participant HTTP as Vault HTTP client
    participant Scheduler as TaskScheduler
    participant Vault as Vault Server

    App->>App: Stop accepting new requests/jobs, drain
    App->>Lease: stop()
    Note over Lease: Stop renewals and rotations
    App->>Lease: destroy()
    Lease->>Session: Get token for revocation if needed
    Lease->>Vault: Revoke managed leases
    App->>Session: destroy()/close per ownership
    App->>Scheduler: shutdown()
    App->>HTTP: close if owner
~~~

The diagram depicts the target **resource ordering**, not an instruction to invoke `destroy()` directly on Spring-owned beans. In a Spring context, the dependency graph, `SmartLifecycle` phases, and configured callbacks should produce the equivalent result.

**Why leases before sessions?** Revoking leases requires authenticated requests to Vault. If the session already dropped its token or the HTTP client closed, revocation may be rejected. However, for externally managed tokens/leases, revocation responsibility may sit outside the Java process; never revoke a token shared across multiple consumers just because one app stops.

### @DependsOn to Control Bean Destruction in Custom Configs

When defining independent beans manually, you can express the ordering relationship:

~~~java
@Bean("ordersLeaseContainer")
@DependsOn({"ordersSessionManager", "ordersScheduler"})
SecretLeaseContainer ordersLeaseContainer(
        @Qualifier("ordersVaultTemplate") VaultTemplate template,
        @Qualifier("ordersScheduler") TaskScheduler scheduler) {

    SecretLeaseContainer container =
            new SecretLeaseContainer(template, scheduler);
    container.requestRotatingSecret("database/creds/orders-reader");
    return container;
}
~~~

This example is **only a method snippet inside a custom `@Configuration`**, assuming beans named `ordersSessionManager`, `ordersScheduler`, and `ordersVaultTemplate` already exist along with imports for `Bean`, `DependsOn`, `Qualifier`, `TaskScheduler`, `VaultTemplate`, and `SecretLeaseContainer`. It **must not be combined simultaneously** with the default `secretLeaseContainer()` bean without managing names and responsibilities.

When `ordersLeaseContainer` depends on session/scheduler singletons, Spring destroys the container **before** those dependencies. If you manually create an HTTP connection manager, also clarify destruction ordering so it does not close early. `@DependsOn` does not replace defining connection ownership, timeouts, and cancellation.

## 9. Configuring the Scheduler with Clear Ownership and Timeouts

In Spring Vault, a `TaskScheduler` can run token renewals and secret lease renewals on background threads. `ThreadPoolTaskScheduler` has several important settings:

| Setting | Meaning | Notes |
| --- | --- | --- |
| `setPoolSize(n)` | Number of worker threads | Does not fix 403/TTL errors |
| `setThreadNamePrefix(...)` | Identifies Vault threads in thread dumps | Use a non-sensitive name |
| `setRemoveOnCancelPolicy(true)` | Avoids retaining cancelled tasks in the queue | Useful when many renewal tasks get cancelled |
| `setWaitForTasksToCompleteOnShutdown(false)` | Does not try to drain queued renewal tasks on shutdown | Fits when consumers have already stopped |
| `setAwaitTerminationSeconds(n)` | Caps wait time for executor termination | Align with platform termination grace period |
| `TaskSchedulerWrapper.fromInstance(...)` | Reuses an existing Spring scheduler bean | Wrapper does not initialize/destroy the external scheduler |

Do not enable `setWaitForTasksToCompleteOnShutdown(true)` just hoping to be "more graceful." For periodic tasks or renewals that are no longer needed, doing so can delay shutdown or let tasks issue HTTP calls after the client has begun closing.

If the application shares a scheduler across business tasks and Vault, a long-running batch job can monopolize threads and delay token/lease renewals. For high-reliability services, a dedicated Vault scheduler is usually easier to monitor and isolate.

### Reusing an Existing Scheduler

When `ThreadPoolTaskScheduler` is defined as an independent bean, you can return:

~~~java
return TaskSchedulerWrapper.fromInstance(existingScheduler);
~~~

from the `threadPoolTaskScheduler()` override in `AbstractVaultConfiguration`. `existingScheduler` must be a **Spring-managed** scheduler with an owner responsible for init/shutdown. `TaskSchedulerWrapper.fromInstance(...)` will not invoke lifecycle callbacks on the borrowed scheduler. Never call `shutdown()` in both the owner and manually across every consumer.

## 10. Basic Practice: Reading KV v2 and Closing the Context Cleanly

### 10.1. Starting Local Dev Vault

First terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

Second terminal (Bash):

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token
export SPRING_PROFILES_ACTIVE=local

vault kv put secret/demo/app apiKey=demo-value
~~~

With PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
$env:SPRING_PROFILES_ACTIVE = "local"

vault kv put secret/demo/app apiKey=demo-value
~~~

A dev server typically mounts KV v2 at `secret`. Check with `vault secrets list -detailed` if your setup was modified. Root tokens and localhost HTTP here are **strictly for labs**, never for production.

### 10.2. Secret-Reading Service

Create `DemoSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class DemoSecretReader {

    private final VaultOperations vault;

    public DemoSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public boolean canReadApiKey() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get("apiKey") instanceof String key
                && !key.isBlank();
    }
}
~~~

`VaultTemplate` registered by `AbstractVaultConfiguration` implements `VaultOperations`. With KV v2, `secret` is the mount and `demo/app` is the relative path inside the mount. The corresponding read API is `GET /v1/secret/data/demo/app`.

In the `@SpringBootApplication` class, you can verify:

~~~java
@Bean
CommandLineRunner checkVault(DemoSecretReader reader) {
    return args -> {
        if (!reader.canReadApiKey()) {
            throw new IllegalStateException("Sample apiKey not found");
        }
        System.out.println("Read KV v2 secret successfully");
    };
}
~~~

This method requires importing `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`. **Never print the `apiKey` value or token**. This example does not register dynamic secrets, so there is no separate secret lease to revoke from the KV read.

### 10.3. Closing the Spring Context of a Non-Web Java Job

In a Spring Boot application running as a command-line job, if you launch the context yourself and want to exit immediately after the task, you can use:

~~~java
package com.example.vault;

import org.springframework.boot.SpringApplication;
import org.springframework.context.ConfigurableApplicationContext;

public final class VaultJobMain {

    public static void main(String[] args) {
        try (ConfigurableApplicationContext context =
                SpringApplication.run(VaultJobApplication.class, args)) {

            DemoSecretReader reader =
                    context.getBean(DemoSecretReader.class);

            if (!reader.canReadApiKey()) {
                throw new IllegalStateException("Invalid secret");
            }

            System.out.println("Completed Vault job");
        } // context.close() runs here.
    }
}
~~~

This example assumes a properly annotated `@SpringBootApplication`/`@Import` `VaultJobApplication` configuration class and Spring Boot dependencies on the project. Do not combine this with an automatic `CommandLineRunner` check unless you intend to run twice.

`try-with-resources` triggers `ConfigurableApplicationContext.close()` even when the job throws a normal exception. Spring executes stop/destroy steps for managed beans. **Do not call `destroy()` a second time on a `VaultTemplate` or `SecretLeaseContainer` already owned by the context.**

For long-running web services, do not close the context after a single request. Spring Boot and the process/container termination mechanism handle that lifecycle.

## 11. Standalone Java: Closing VaultTemplate in finally

Spring Vault works **outside an `ApplicationContext`**. In that case, the program must initialize and destroy the objects it owns.

Small CLI example reading only KV v2 using a pre-existing token:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class StandaloneVaultJob {

    public static void main(String[] args) throws Exception {
        String address = requireEnv("VAULT_ADDR");
        String token = requireEnv("VAULT_TOKEN");

        URI uri = URI.create(address);
        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(uri.getScheme())
                    && !"https".equalsIgnoreCase(uri.getScheme()))) {
            throw new IllegalArgumentException("Invalid VAULT_ADDR");
        }

        VaultTemplate template = new VaultTemplate(
                VaultEndpoint.from(uri),
                new TokenAuthentication(token));

        try {
            template.afterPropertiesSet(); // No Spring container to call it for you.

            VaultResponse response = template
                    .opsForKeyValue("secret", KeyValueBackend.KV_2)
                    .get("demo/app");

            Map<String, Object> data =
                    response == null ? null : response.getData();

            if (data == null || data.get("apiKey") == null) {
                throw new IllegalStateException("Secret is missing apiKey");
            }
            System.out.println("Standalone Vault job completed");
        } finally {
            template.destroy();
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable " + name);
        }
        return value;
    }
}
~~~

Notes:
- `afterPropertiesSet()`/`destroy()` are `VaultTemplate` callbacks; in standalone mode, the caller decides how to invoke them properly.
- `VaultTemplate(VaultEndpoint, ClientAuthentication)` suits simple examples; it does not turn a static token into one capable of re-logging in.
- `destroy()` can throw an exception during cleanup; the program should surface errors appropriately to the job runner without writing tokens or secret responses to logs.
- If you later add your own HTTP connection pool, `SessionManager`, or scheduler, **destroying the template alone may not close external resources**.
- Demo validation checks only scheme/host. Production needs strict base URI checks, HTTPS/CA/hostname verification, and timeouts.

### If a Standalone Program Has Its Own SecretLeaseContainer

This is an **ordering template**, applicable only when you have a real dynamic secrets engine and program-created resources. Do not run this verbatim against static KV v2:

~~~java
ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
scheduler.setPoolSize(2);
try {
    scheduler.initialize();

    VaultTemplate template = new VaultTemplate(endpoint, authentication);
    try {
        template.afterPropertiesSet();

        SecretLeaseContainer leases =
                new SecretLeaseContainer(template, scheduler);
        try {
            leases.afterPropertiesSet();
            leases.requestRotatingSecret("database/creds/orders-reader");
            leases.start();

            // Perform business work with dynamic credentials.
        } finally {
            leases.destroy(); // Attempt to revoke leases first.
        }
    } finally {
        template.destroy(); // Tear down client/session while still valid.
    }
} finally {
    scheduler.shutdown(); // Only the owner shuts down the scheduler.
}
~~~

This snippet belongs inside a method declaring `throws Exception`, with `endpoint`/`authentication` variables and imports prepared. Nested `try/finally` blocks wrap each created resource: if `afterPropertiesSet()` or `start()` fails, template and scheduler still clean up according to ownership. If lease `destroy()` fails, outer `finally` blocks still run. This is not a complete drop-in utility for every environment: it requires a real dynamic secrets engine, valid auth/policies, and bounded timeouts.

In standalone mode, only the caller knows whether a scheduler/HTTP pool is shared with other tasks. Never close a resource "borrowed" from an external system.

## 12. Graceful Shutdown in Spring Boot and Kubernetes

In a web service, shutdown involves two distinct concerns:
1. **Stop accepting new requests and finish in-flight work within a deadline**.
2. **Close Vault beans and background resources**.

Spring Boot can configure graceful shutdown for the web server and timeouts per lifecycle phase:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

These are illustrative timeout values, not defaults suitable for every environment. Ensure the deployment platform's shutdown window is **greater than or aligned with** the total allowed drain and cleanup time.

When running on Kubernetes:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

This YAML snippet illustrates only part of a Pod specification, not a complete manifest. When a Pod is deleted, Kubernetes sends a termination signal and enforces a termination deadline. Readiness and routing must be coordinated so new requests stop arriving at the terminating Pod; never assume setting `terminationGracePeriodSeconds` alone guarantees draining completes.

### What Happens When the Grace Period Is Too Short?

- Spring starts stopping, yet `SecretLeaseContainer.destroy()` is still communicating with Vault.
- The container runtime force-kills the process before the revoke request finishes.
- The lease may remain valid until its TTL expires or until revoked via Vault-side procedures.
- If scheduler/HTTP resources close in the wrong order, cleanup errors appear even while grace period remains.

Never let shutdown hang indefinitely if Vault is unreachable; use network timeouts, task cancellation, and cleanup-failure monitoring. Never treat `SIGKILL` or power loss as scenarios where `@PreDestroy` callbacks are guaranteed to run.

## 13. Handling Exceptions During Shutdown: Avoid Masking Errors or Leaking Secrets

| Shutdown symptom | Possible cause | Resolution |
| --- | --- | --- |
| JVM does not exit after context closes | App-created scheduler/HTTP pool threads not shut down | Check owner, thread dumps, executor lifecycle |
| `RejectedExecutionException` | Renewal task scheduled after scheduler shut down | Stop consumers/leases/sessions cleanly before scheduler |
| Lease revocation gets 403 | Token expired/revoked or lacks permission | Keep session usable during cleanup; verify policy |
| Lease revocation times out | Vault unavailable, network/DNS/TLS error | Enforce bounded timeout, alert, handle leases on Vault side if needed |
| Token still works after app exits | Static `VaultToken` managed by external system | Do not expect auto-revocation; rely on TTL and admin processes |
| Database pool fails after rotation | App still holds old credentials on existing connections | Design rotation handlers and connection pool draining |
| Background threads keep running after context close | `TaskScheduler` not owned by Spring or bad shutdown policy | Register bean properly and inspect custom schedulers |
| `stop()` ran yet leases remain active | `stop()` is not equivalent to `destroy()` | Check destroy callbacks and revoke permissions |
| Multiple Vault clients affected together | Shared session/token/scheduler without clear ownership | Separate identities/sessions and clarify shared pool ownership |
| Error in one callback skips other cleanup | Sequential cleanup without `finally` | Use `try/finally` per resource ownership; do not swallow critical errors |

**Safe logging:** you may log the logical client name (e.g., `orders`), event type `lease-revoke-failed`, HTTP status, and latency. Never log Vault tokens, AppRole SecretIDs, Kubernetes JWTs, PKI private keys, KV secrets, or raw unsanitized error bodies.

### Never Auto-Retry Infinitely During Shutdown

If Vault is unavailable, retrying indefinitely can cause the process to be killed before other callbacks run. Enforce a **global shutdown deadline**, finite HTTP timeouts, bounded backoff/circuit breaking, and alerts when a lease fails to revoke. For dynamic secrets, design TTL/lease policies to limit blast radius even if the application crashes abruptly.

## 14. Testing Lifecycle and Cleanup

**STEP 4** only drafts content. When implementing for real, include tests in the project's testing/integration STEP to verify cleanup behavior rather than only checking Spring startup.

Suggested test matrix:

| Scenario | What to verify |
| --- | --- |
| `AbstractVaultConfiguration` imported | `VaultTemplate`, session manager, lease container, and scheduler beans exist |
| Spring context closes normally | Destroy callbacks run; scheduler terminates per config |
| Dynamic secret registered | `SecretLeaseContainer.start()` fetches secret; events fire as designed |
| Calling container `stop()` | No further renewals/rotations; **lease is not revoked solely by stop** |
| Calling `destroy()` while Vault is reachable | Revoke request issued for leases owned by the container |
| Vault unavailable during destroy | Error recorded; process does not hang indefinitely |
| Revocable login token | Session manager revokes per contract |
| Static token not owned by the app | Do not expect session manager to revoke it automatically |
| Scheduler closed too early | Test catches rejected tasks/cleanup errors; fix ordering |
| Two separate Vault clients | Shutting down client A does not close resource B while B is still active |
| Standalone run and exit | No leftover background threads or connection pools owned by the job |
| Process force-killed | Do not assume `finally` or bean destroy ran |
| Static KV read | No dynamic secret lease created solely from the read |
| PKI/Transit workflow | Resources/certificates/operations follow their own policies and lifecycles |

### 14.1. Testing Spring Configuration with ApplicationContextRunner

With `spring-boot-test`, you can create a context strictly to check beans and cleanup:

~~~java
package com.example.vault;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.vault.core.VaultTemplate;

import static org.assertj.core.api.Assertions.assertThat;

class VaultLifecycleConfigurationTest {

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withUserConfiguration(
                            VaultLifecycleConfiguration.class);

    @Test
    void createsVaultInfrastructure() {
        runner.withPropertyValues(
                "app.vault.uri=http://127.0.0.1:8200",
                "app.vault.token=unit-test-token")
                .run(context -> {
                    assertThat(context)
                            .hasSingleBean(VaultTemplate.class);
                    assertThat(context)
                            .hasBean("vaultThreadPoolTaskScheduler");
                });
        // ApplicationContextRunner closes the context after the callback.
    }
}
~~~

Uses JUnit Jupiter, AssertJ, and `spring-boot-test`. It verifies context wiring/teardown via `ApplicationContextRunner`, **not** token/lease revocation against a live Vault—especially since auth and lookups can trigger HTTP calls right during bean initialization. Depending on version/session manager, tests need a Vault test instance or appropriate mocks if beans log in eagerly.

### 14.2. Integration Tests Should Use a Real Vault

A valuable integration test should create a **leased dynamic secret** on a Vault test server:

1. Enable a dynamic secrets engine in an isolated test environment with a short yet stable TTL.
2. Configure a role/token with permissions to obtain and revoke the secret.
3. Start `SecretLeaseContainer` and register the requested secret.
4. Verify the container receives a lease and performs renewal/rotation per design.
5. Stop the container via `stop()` and verify the lease is not revoked solely by stopping.
6. Call `destroy()` while Vault is reachable and check revocation/credential invalidation.
7. Close the context and verify no scheduler threads remain alive.
8. Repeat with Vault unavailable and verify shutdown time bounds and alerting.

Never use a non-expiring dev root token to conclude the session manager renewed/revoked tokens properly. Test tokens must have TTLs/policies matching realistic workloads.

## 15. Monitoring Shutdown in Production

Metrics worth observing:

- `vault_shutdown_duration`: time from stopping request intake until context closure.
- `vault_token_renew_failures` and `vault_lease_renew_failures`: background task failures.
- `vault_lease_revoke_attempts`, `vault_lease_revoke_failures`: cleanup completeness.
- `vault_background_tasks_active`: active tasks/threads before shutting down the scheduler.
- `vault_http_timeout_count` and HTTP status groups: separate network failures from policy errors.
- Shutdown hook wait time and counts of processes receiving SIGKILL for exceeding the grace period.

Metric names are **application-defined suggestions**, not a claim that Spring Vault exports all of these automatically. Never put sensitive secret paths, tokens, lease IDs, database passwords, or Transit/PKI keys into metric labels or traces.

When lease counts are high, monitor total leases and rotation frequency so the scheduler does not starve. If sharing a scheduler with other background jobs, evaluate whether those jobs delay renewals and cause credential disruptions.

## 16. Pre-Deployment Checklist

| Question | Action |
| --- | --- |
| Who owns `VaultTemplate`, session, scheduler, and HTTP pool? | Map the dependency graph and document owners |
| Is the token a static `VaultToken` or an auth-method `LoginToken`? | Design renew/revoke per token type |
| Are there dynamic secrets to track? | Register `SecretLeaseContainer` only for needed paths |
| Could `stop()` be mistaken for revocation? | Distinguish lifecycle pause from `destroy()` |
| Do lease revocations still have an HTTP path and valid token? | Keep session/client alive until cleanup finishes |
| Can the scheduler accept new tasks during shutdown? | Stop scheduling before shutdown and bound queued renewals |
| Is the scheduler borrowed from another bean? | `fromInstance(...)` does not close external schedulers |
| Are grace periods and HTTP timeouts finite? | Align with SLOs; avoid unbounded waits |
| Are restart/retry strategies ready when Vault is unavailable? | Use TTLs, alerts, and bounded recovery |
| Have stop/destroy/revoke really been tested? | Run integration tests with dynamic secrets |
| Can cleanup be skipped on SIGKILL? | Rely on Vault-side TTLs and server operations |
| Is there risk of leaking secrets in cleanup logs? | Log safe metadata; never print credentials |

### Practice Questions

1. How do `VaultTemplate.destroy()` and `ThreadPoolTaskScheduler.shutdown()` address two different responsibilities?
2. Why cannot `SecretLeaseContainer.stop()` be used in place of `destroy()` when you want to revoke leases?
3. Why must sessions/tokens and the HTTP client stay available while attempting to revoke a lease?
4. With `TokenAuthentication`, why does shutting down the application not guarantee the static token is revoked?
5. Does `TaskSchedulerWrapper.fromInstance(...)` take ownership of the passed-in scheduler?
6. How does adding `@DependsOn("ordersSessionManager")` to a consumer bean affect singleton destruction order?
7. Why is `setWaitForTasksToCompleteOnShutdown(true)` not always appropriate for token-renewal tasks?
8. Does a static KV v2 read create a separate secret lease that must be revoked on shutdown?
9. If a Pod receives SIGKILL, which callbacks may not run? How does the system mitigate the risk?
10. What does an `ApplicationContextRunner` test prove, and what else must live dynamic Vault tests verify?

**Expected outcome:** you can manage closing `VaultTemplate`, `SessionManager`, `SecretLeaseContainer`, and `TaskScheduler` according to **resource ownership and dependency order**; accurately distinguish `stop`, `destroy`, and revoke; design time-bounded graceful shutdown; and test token/lease cleanup without equating KV reads with secret leases. This foundation keeps Java applications using SPRING_VAULT resilient across workload authentication, Transit encryption, PKI, observability, and integration testing.

### Official Documentation

- [Javadoc: VaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Javadoc: LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [Javadoc: SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Javadoc: AbstractVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [Javadoc: AbstractVaultConfiguration.TaskSchedulerWrapper](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.TaskSchedulerWrapper.html)
- [Spring Vault: Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Framework: Bean Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Framework: Using depends-on](https://docs.spring.io/spring/reference/7.0/core/beans/dependencies/factory-dependson.html)
