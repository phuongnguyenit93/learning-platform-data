# Using the Library Inside or Outside an ApplicationContext

In the **Java Configuration** chapter of the **SPRING_VAULT** module, a Java application can connect to HashiCorp Vault through `VaultTemplate` to read KV secrets, invoke Transit encryption, perform PKI operations, or call token APIs. An important design question is: **do you have to start a Spring `ApplicationContext` to use Spring Vault?**

**No.** `spring-vault-core` provides Java classes that can be instantiated and used directly in programs without a Spring container. However, when those objects live inside an `ApplicationContext`, Spring manages dependency injection and initialization/destruction callbacks, which is convenient for long-running applications with tokens, sessions, and secret leases to track.

This lesson compares both models, demonstrates the **exact same KV v2 reading logic** in a Spring Boot application and in a standalone Java program, and analyzes resource management, workload authentication, TLS, testing, and error handling. The same principles apply to Transit encryption, PKI, and other operations.

**Expected outcomes:**

- Explain what `ApplicationContext` provides and what does not strictly require it.
- Instantiate `VaultEndpoint`, `ClientAuthentication`, and `VaultTemplate` in both environments.
- Decouple business logic using `VaultOperations` from client creation and lifecycle management.
- Understand responsibilities around `InitializingBean`, `DisposableBean`, `SessionManager`, and schedulers when no container is present.
- Know when a script/batch job can use a simple client and when to use a Spring context or a dedicated lifecycle manager.

## 1. Distinguishing the Spring Vault Library from Spring ApplicationContext

`VaultTemplate` is the core class in `org.springframework.vault.core` and implements the `VaultOperations` interface. It provides operations such as `read`, `write`, `opsForKeyValue`, `opsForTransit`, and `opsForPki`.

`ApplicationContext`, by contrast, is **Spring's IoC container**. It creates beans, resolves dependencies, invokes lifecycle callbacks, and closes beans when the context shuts down. `VaultTemplate` can be managed by the container, yet making a Vault API call **does not require** an `ApplicationContext` to exist.

~~~mermaid
flowchart TD
    A["Java business logic<br/>VaultOperations"] --> B{"Spring ApplicationContext?"}
    B -- "Yes" --> C["Spring creates beans<br/>VaultEndpoint/Auth/Session/Template"]
    B -- "No" --> D["Java code creates and owns<br/>VaultEndpoint/Auth/Template"]
    C --> E["VaultTemplate"]
    D --> E
    E --> F["Vault HTTP API"]
    F --> G["KV / Transit / PKI"]
~~~

| Aspect | Inside `ApplicationContext` | Outside `ApplicationContext` |
| --- | --- | --- |
| Object creation | `@Configuration`, `@Bean`, `AbstractVaultConfiguration`, or auto-configuration | `new VaultTemplate(...)` directly in code |
| Supplying config | Spring `Environment`, `@Value`, `@ConfigurationProperties` | Env vars, CLI args, config files read by the program |
| Dependency injection | Spring injects `VaultOperations` into services | Plain Java constructor calls |
| Bean lifecycle | Spring invokes appropriate callbacks on create/destroy | **Application is responsible** for callbacks and related resources |
| Session token | Can use `LifecycleAwareSessionManager` from Spring config | Must choose and manage a manager if advanced lifecycle is needed |
| Scheduler/leases | Easy to register and shut down with context | Must be created, coordinated, and cleaned up manually |
| Testing | Spring context tests and integration tests | POJO unit tests and integration tests |
| Usage fit | Long-running services, Spring Boot | CLIs, batch jobs, migration tools, non-Spring Java apps |

**A common misconception:** adding the `spring-vault-core` dependency **does not automatically create** an `ApplicationContext`; conversely, having Spring Boot on the classpath **does not automatically set up Vault endpoints and tokens** unless you use a supported configuration mechanism.

## 2. Three Independent Concepts: Endpoint, Authentication, and Operations

Whether using a container or not, the application must understand three responsibilities:

1. `VaultEndpoint` specifies the **connection target**: Vault's scheme, host, and port.
2. `ClientAuthentication` supplies or fetches the **Vault token** representing the workload.
3. `VaultTemplate` uses the endpoint and token source to execute **Vault operations**.

Example:

~~~java
VaultEndpoint endpoint =
        VaultEndpoint.from(URI.create("http://127.0.0.1:8200"));

ClientAuthentication authentication =
        new TokenAuthentication("dev-only-token");

VaultTemplate template =
        new VaultTemplate(endpoint, authentication);
~~~

This Java example requires importing `java.net.URI` and the corresponding Spring Vault classes. It only illustrates the core objects; **never hardcode real tokens** in source code.

Several other concepts are also critical:

| Concept | Meaning |
| --- | --- |
| `SessionManager` | Determines how tokens are obtained, reused, renewed, or revoked per implementation |
| `TaskScheduler` | Runs scheduled tasks such as renewing tokens or leases when registered |
| `SecretLeaseContainer` | Tracks dynamic secrets with leases that the application asks to manage |
| Vault policy | Defines `read`, `create`, `update`, `delete`, etc. permissions for a token on API paths |
| TLS/trust store | Protects the connection from client to Vault |
| KV mount/path | Selects target data; independent of the base URL |

**Do not confuse Spring bean lifecycle with Vault token TTL.** An object's `destroy()` callback only handles the resources that object owns. It does not guarantee every token or dynamic secret has been revoked, especially when tokens/leases are issued and managed outside the application.

## 3. When Should You Use vs. Skip ApplicationContext?

### Use ApplicationContext When

- A Spring Boot application serves HTTP/gRPC traffic or continuously processes messages.
- Multiple services share a uniformly configured `VaultOperations`.
- You need `Environment`, profiles, bean scopes, test configuration, and dependency injection.
- Tokens have TTLs and you want renewal/lifecycle managed via Spring Vault infrastructure.
- Dynamic secrets or leases must be tracked and cleaned up with the context lifecycle.
- Multiple Vault clients are needed, cleanly selected with `@Qualifier`.

### You Can Work Outside ApplicationContext When

- Writing a command-line tool that reads secrets for a single run.
- Running a migration, batch job, or integration utility without Spring Boot.
- Working in an existing Java application where introducing an IoC container just to call a few Vault APIs is undesirable.
- Needing exact control over when the client is created, executed, and closed.

**Using Spring Vault outside a container is not inherently insecure.** Security comes from workload-based authentication, policies, HTTPS/TLS, credential lifetimes, and proper resource cleanup. However, **more of the responsibility** for configuring all of those properly rests on you.

Quick selection table:

| Scenario | Suggestion | Reason |
| --- | --- | --- |
| CLI tool running for a few seconds | Standalone `VaultTemplate` | Minimal infrastructure |
| Spring Boot service running daily | `ApplicationContext` + managed beans | Clear DI and lifecycle |
| Non-Spring Java service | Standalone + custom lifecycle manager | No need to add a container just to read secrets |
| Many dynamic secrets requiring continuous renewal | Spring context or equivalent lifecycle manager | Scheduler and cleanup coordination are complex |
| Using Vault Agent/proxy for auth on app's behalf | Consider authless constructor per agent architecture | App should not send tokens itself when the agent handles auth |
| Multiple Vault servers/identities | Works in either model | Must isolate endpoint, identity, and session per client |

## 4. Preparing the Shared Practice Environment

This lesson uses Spring Vault and Java 17 or later, assuming the HashiCorp Vault CLI is installed on the developer machine. Java examples use the dependency:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

In a Maven project with compatible dependency management/BOM, the version can be omitted above. If your project does not manage versions, declare a Spring Vault version compatible with Spring Framework and your HTTP libraries. Spring Vault 4.1 adds `VaultClient`; 3.2/4.0 branches still include the `VaultTemplate(VaultEndpoint, ClientAuthentication)` constructor used here.

### 4.1. Starting Local Dev Vault

First terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

Second terminal (Bash):

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token

vault kv put secret/demo/app username=demo-user
vault kv get secret/demo/app
~~~

Or PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"

vault kv put secret/demo/app username=demo-user
vault kv get secret/demo/app
~~~

Assumes the dev server has KV v2 at mount `secret`, as is standard in dev setups. Verify with `vault secrets list -detailed`. **Dev root tokens and localhost HTTP connections are strictly for labs**, never for staging or production.

### 4.2. Mount and Secret Path Concepts

| Component | Example value | Role |
| --- | --- | --- |
| Vault base URL | `http://127.0.0.1:8200` | Constructs `VaultEndpoint` |
| KV mount | `secret` | KV engine |
| Secret path | `demo/app` | Relative path inside the mount |
| KV v2 API | `/v1/secret/data/demo/app` | HTTP path built by the client from KV v2 operations |
| Secret field | `username` | Field read from the KV response |

Do not include `/v1/secret/data/demo/app` in `VAULT_ADDR`; that is not the Vault base URL.

## 5. Decoupling Java Business Logic from Client Management

This step lets the **exact same logic** run both inside and outside `ApplicationContext`. Create a plain Java class `DemoSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class DemoSecretReader {

    private final VaultOperations vault;

    public DemoSecretReader(VaultOperations vault) {
        this.vault = Objects.requireNonNull(vault, "vault");
    }

    public boolean sampleUsernameExists() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get("username") instanceof String username
                && !username.isBlank();
    }
}
~~~

**This class has no `@Service` or `@Component`.** It simply takes a `VaultOperations` via a Java constructor. As a result:

- When **inside a context**, declare a `@Bean DemoSecretReader` and let Spring inject `VaultOperations`.
- When **outside a context**, call `new DemoSecretReader(template)`.
- The `KV_2` reading logic stays identical; no duplicated business code for the two environments.

`VaultTemplate` implements `VaultOperations` and can be **reused across multiple threads once properly configured**. Never instantiate a new template for every request or every secret read.

## 6. Model A: Using Spring Vault Inside an ApplicationContext

In a Spring Boot application, the Spring container can manage Vault beans just like other infrastructure components.

### 6.1. Defining Beans via @Configuration

Create `VaultAppConfig.java`:

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class VaultAppConfig {

    @Bean
    public VaultTemplate vaultTemplate(Environment environment) {
        String address =
                environment.getRequiredProperty("app.vault.uri");
        String token =
                environment.getRequiredProperty("app.vault.token");

        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "app.vault.token must not be blank");
        }

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create(address));
        ClientAuthentication auth =
                new TokenAuthentication(token);

        return new VaultTemplate(endpoint, auth);
    }

    @Bean
    public DemoSecretReader demoSecretReader(
            VaultOperations vaultOperations) {
        return new DemoSecretReader(vaultOperations);
    }
}
~~~

The Spring Boot application can declare properties:

~~~yaml
# src/main/resources/application.yml
app:
  vault:
    uri: ${VAULT_ADDR}
    token: ${VAULT_TOKEN}
~~~

For local runs, add `application-local.yml` with a URL fallback (but no token fallback):

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR:http://127.0.0.1:8200}
~~~

When started with `SPRING_PROFILES_ACTIVE=local` and `VAULT_TOKEN=dev-only-token`, Spring Boot loads `Environment`, creates `VaultTemplate`, and injects it as `VaultOperations` into `DemoSecretReader`.

**Note:** `app.vault.*` are property names defined by this example. If using Spring Vault's `EnvironmentVaultConfiguration`, the expected keys are `vault.uri`/`vault.token`/`vault.authentication`. If using Spring Cloud Vault, the starter typically uses `spring.cloud.vault.*`. Do not mix property groups and expect the framework to guess how to wire the client.

### 6.2. Main Class and Verification Check

Create `VaultSpringApplication.java`:

~~~java
package com.example.vault;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class VaultSpringApplication {

    public static void main(String[] args) {
        SpringApplication.run(VaultSpringApplication.class, args);
    }

    @Bean
    CommandLineRunner checkVault(DemoSecretReader reader) {
        return args -> {
            if (!reader.sampleUsernameExists()) {
                throw new IllegalStateException(
                        "KV v2 does not contain a valid username field");
            }
            System.out.println("Spring context: KV v2 read succeeded");
        };
    }
}
~~~

This is a complete Spring Boot application at the main-class level, assuming classes are placed in component-scanned packages and the project has the required Spring Boot dependencies.

**Why is `CommandLineRunner` suitable?** It runs after the context has created regular singleton beans. Consequently, the read tests the exact `VaultTemplate` that was injected. In a production service, failing startup because a secret is temporarily unreachable is an **operational decision**, not a mandatory default.

**What Spring does for you:** creates beans, resolves dependencies, calls `InitializingBean` callbacks after properties are set, and calls destruction callbacks when the context shuts down cleanly. Yet Spring **does not automatically grant policies, production tokens, or CA trust stores** simply because an object is a bean.

### 6.3. Leveraging AbstractVaultConfiguration

Instead of creating the `VaultTemplate` bean manually as in section 6.1, you can extend `AbstractVaultConfiguration`:

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultInfrastructureConfig
        extends AbstractVaultConfiguration {

    private final Environment environment;

    public VaultInfrastructureConfig(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        String address =
                environment.getRequiredProperty("app.vault.uri");
        return VaultEndpoint.from(URI.create(address));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token =
                environment.getRequiredProperty("app.vault.token");
        if (token.isBlank()) {
            throw new IllegalArgumentException("Vault token is blank");
        }
        return new TokenAuthentication(token);
    }
}
~~~

**This is a replacement configuration** for `VaultAppConfig`, not an extra class creating a second template. If you use it, let `AbstractVaultConfiguration` provide `VaultTemplate`, `SessionManager`, and the scheduler; `DemoSecretReader` can be registered as a bean in another configuration class or annotated with `@Service` if you choose to modify the POJO class.

Notably, `AbstractVaultConfiguration` defaults to creating `LifecycleAwareSessionManager` and scheduler infrastructure to manage token/secret leases when eligible. This suits long-running services needing credential lifecycle management better than a simple constructor with `TokenAuthentication`.

## 7. Model B: Using Spring Vault Outside an ApplicationContext

A standalone program can instantiate the objects directly—**without calling `SpringApplication.run(...)`** and without needing `@Bean` or `@Configuration`.

Create `VaultStandaloneMain.java`:

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

public final class VaultStandaloneMain {

    public static void main(String[] args) throws Exception {
        String address = requireEnv("VAULT_ADDR");
        String token = requireEnv("VAULT_TOKEN");

        URI uri = URI.create(address);
        validateBaseUrl(uri);

        VaultEndpoint endpoint = VaultEndpoint.from(uri);
        ClientAuthentication authentication =
                new TokenAuthentication(token);

        VaultTemplate template =
                new VaultTemplate(endpoint, authentication);

        // No container: explicitly invoke the initialization callback.
        template.afterPropertiesSet();

        try {
            DemoSecretReader reader =
                    new DemoSecretReader(template);

            if (!reader.sampleUsernameExists()) {
                throw new IllegalStateException(
                        "KV v2 does not contain a valid username field");
            }
            System.out.println(
                    "Standalone Java: KV v2 read succeeded");
        } finally {
            // No container to call the destroy callback for you.
            template.destroy();
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required environment variable: " + name);
        }
        return value.trim();
    }

    private static void validateBaseUrl(URI uri) {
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
                    "VAULT_ADDR must be an http(s)://host[:port] base URL");
        }
    }
}
~~~

This runs whenever the classpath includes Spring Vault, Spring HTTP, and compatible data-binding dependencies via dependency management, along with the `DemoSecretReader` class from section 5. It **does not start a Spring ApplicationContext**; importing classes from `org.springframework.*` does not automatically create a container.

### Read the Lifecycle Details Carefully

- `new VaultTemplate(endpoint, authentication)` creates a template using a simple session mechanism. It suits demos or short batch jobs and does not manage long-term renewal/rotation.
- `afterPropertiesSet()` and `destroy()` are lifecycle callbacks that Spring normally invokes on managed beans. In standalone mode, you can invoke them intentionally to keep initialization/cleanup consistent.
- `template.destroy()` **is not a "revoke all tokens" command**. With `TokenAuthentication`, pre-supplied tokens are usually managed externally; do not promise this callback will revoke a root token or invalidate secrets in Vault.
- If you add a separately created `SessionManager`, scheduler, or lease container, you must also define **who owns and closes** each of those objects. Destroying the template does not necessarily destroy a caller-supplied manager.
- `System.getenv(...)` in the example only reads environment variables; it has no profile overrides like Spring Boot. If you need config files or CLI options, the standalone program must define its own precedence and validation.

One technical note: calling `afterPropertiesSet()` on `VaultTemplate` **should not be interpreted as checking that the Vault server is running**. In recent versions, that callback primarily validates internal initialization state; the `KV_2.get(...)` request is what actually checks the network, token, policy, and secret path.

### Adding Production Requirements

The code above validates URL structure yet **does not restrict HTTP to local environments**. In staging/production, enforce HTTPS with a proper certificate chain/trust store, timeouts, and controlled networking. Never use root tokens or hardcoded long-lived tokens. If the script runs on Kubernetes or cloud platforms, replace static token authentication with workload identity where supported.

## 8. Can You Use a Very Lightweight ApplicationContext Without Spring Boot?

Yes. `ApplicationContext` is a Spring Framework concept, **not synonymous with Spring Boot**. A Java utility can use `AnnotationConfigApplicationContext` to benefit from bean management and DI without running an HTTP server or Spring Boot.

Example:

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

public final class VaultPlainSpringMain {

    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("VAULT_TOKEN");

        if (address == null || token == null
                || address.isBlank() || token.isBlank()) {
            throw new IllegalStateException(
                    "Missing VAULT_ADDR or VAULT_TOKEN");
        }

        // Spring Framework context is opened and closed explicitly.
        try (AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext()) {

            context.registerBean(VaultTemplate.class, () ->
                    new VaultTemplate(
                            VaultEndpoint.from(URI.create(address)),
                            new TokenAuthentication(token)));

            context.refresh();

            DemoSecretReader reader = new DemoSecretReader(
                    context.getBean(VaultTemplate.class));

            System.out.println(reader.sampleUsernameExists());
        }
    }
}
~~~

This option gives you a **Spring `ApplicationContext` without Spring Boot**. `try-with-resources` closes the context so Spring calls the `VaultTemplate` bean's destruction callback. The example explicitly registers the bean with a supplier; you still need to build connection parameters and validate URI/authentication yourself.

However, **do not instantiate `AnnotationConfigApplicationContext` with the default constructor and forget `refresh()` or `close()`**. Those methods control when beans are created and when resources are released.

This demonstrates clearly that "having a Spring IoC container" and "using Spring Boot" are independent choices.

## 9. SessionManager, Token TTL, and Shutdown Responsibilities

This is what creates the largest operational difference between the two models.

### 9.1. Two Ways to Manage Tokens

`SessionManager` supplies tokens for requests. Spring Vault provides two common implementations:

| Implementation | Primary capability | Notes |
| --- | --- | --- |
| `SimpleSessionManager` | Obtains a token from `ClientAuthentication` and reuses it | Does not schedule renewals or revocations |
| `LifecycleAwareSessionManager` | Manages login token lifecycle, renewing if renewable and eligible | Requires a scheduler and compatible HTTP client |

`AbstractVaultConfiguration` defaults to `LifecycleAwareSessionManager`. By contrast, `VaultTemplate(VaultEndpoint, ClientAuthentication)` or `VaultTemplate(VaultClient, ClientAuthentication)` typically creates a simple manager, so **you must not assume auto-renewal**.

### 9.2. Long-Running Contexts and Non-Renewable Tokens

If `TokenAuthentication` receives a static token with a short TTL, it has no source credential to re-login after revocation or expiration. Even with a scheduler, a non-renewable token cannot be "extended forever." Appropriate choices per platform include:

- Kubernetes auth: workload uses its ServiceAccount JWT to log in and receive a policy-bound token.
- AppRole: workload uses securely delivered RoleID/SecretID to log in.
- AWS/GCP/Azure identity: workload uses cloud identity with a configured Vault auth backend.
- A Vault Agent or credential broker managed separately, if required by the architecture.

Not every auth method supports token renewal identically. TTL rules, max TTL, revocation, and re-login depend on the Vault role, token type, policies, and session management mechanism.

### 9.3. Without a Container, Ownership Must Be Explicit

Suppose a standalone program uses its own manager and scheduler:

~~~text
StandaloneMain (owner)
   |
   +-- HTTP client / connection pool
   +-- ClientAuthentication / login client
   +-- SessionManager
   |      |
   |      +-- TaskScheduler (if any)
   +-- VaultTemplate
   +-- SecretLeaseContainer (if using dynamic secrets)
~~~

The application must define a proper shutdown sequence: stop accepting new work, allow in-flight operations a bounded time to finish, stop any lease container, dispose application-owned session managers, and then shut down scheduler/HTTP resources. Do not assume `VaultTemplate.destroy()` closes every **externally passed** dependency.

If an object implements `DisposableBean`, `destroy()` can be called per contract in your lifecycle management code. However, **never call destroy multiple times** on a shared resource referenced by multiple layers, and do not revoke a token managed by another service simply because this process exits.

Inside a Spring context, registering these objects properly as beans lets Spring coordinate cleanup; still, custom bean configurations may need explicit destroy methods or clear ownership for external HTTP libraries/resources unknown to Spring.

## 10. Secret Leases Are Not the Lifecycle of VaultTemplate

A Vault token used to read KV has a TTL, yet reading a static KV secret **normally does not issue a new lease on each request**. Conversely, a database secrets engine can issue dynamic username/password credentials with a `lease_id` and `lease_duration` that need renewal or rotation/revocation.

| Aspect | Session token | Dynamic secret lease | Static KV secret |
| --- | --- | --- | --- |
| Created by | Vault auth method or token API | Dynamic secrets engine | Prior KV put/write |
| Used to | Authenticate Vault requests | Bound validity of credentials/resources | Store application config/secrets |
| Managed by | `SessionManager` or agent/broker | `SecretLeaseContainer` / app logic | `VaultKeyValueOperations` for read/write |
| Needs renewal? | Depends on renewability/TTL | Depends on engine and lease | Does not renew a lease per KV read |
| Handle on shutdown? | Per ownership and revocation policy | Per lease/rotation policy | Never delete KV just because app shuts down |

Inside a Spring context, `AbstractVaultConfiguration` may provide a `SecretLeaseContainer`. Yet **having the bean does not mean every secret is automatically registered for tracking**. Applications/integrations must specify which dynamic secrets require lease tracking. Outside a context, you must build and manage the tracking component yourself if your use case needs it.

For Transit encryption or PKI, `VaultTemplate` provides corresponding high-level APIs, though policies and resource lifecycles differ from KV reads. For instance, PKI certificates have their own validity periods; do not treat every certificate as a lease that renews with the exact same algorithm as tokens.

## 11. How Do VaultTemplate and Other APIs Reuse Business Logic?

The recommended pattern is **dependency inversion**: business classes accept the `VaultOperations` interface rather than calling `new VaultTemplate(...)` internally.

~~~java
public final class SecretStatusService {

    private final VaultOperations vault;

    public SecretStatusService(VaultOperations vault) {
        this.vault = vault;
    }

    public boolean hasSecret() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");
        return response != null && response.getData() != null;
    }
}
~~~

This snippet shows the class body; it requires imports similar to `DemoSecretReader` in section 5.

Advantages:
- Runs in Spring Boot services, CLIs, and batch jobs using the same core logic.
- Unit tests can mock/fake `VaultOperations` without starting Vault.
- Inside Spring, the `VaultOperations` bean is injected via constructor; outside Spring, the caller passes `VaultTemplate`.
- You can swap authentication methods or client constructors without editing KV logic.

**Do not call `VaultTemplate.read("secret/data/demo/app")` directly instead of `opsForKeyValue(..., KV_2)`** if you want Spring Vault to unwrap the KV v2 response structure. Direct HTTP/low-level reads and KV-specific operations have different envelopes and decoding behavior.

## 12. Using Vault Agent When You Do Not Want Java Managing Login

Spring Vault also provides the constructor:

~~~java
VaultTemplate template = new VaultTemplate(endpoint);
~~~

A constructor with **only `VaultEndpoint`** does not add a `ClientAuthentication` mechanism. It is intended for scenarios where a Vault Agent/proxy is configured to handle authentication outside the application.

Conditions required for this to work:

1. The application sends requests to the exact listener/target served by the Vault Agent/proxy.
2. The agent is actually configured to authenticate and inject/enforce credentials per your architecture.
3. The connection between app and agent is protected, especially across different containers/hosts.
4. The Vault policy for the agent's identity grants sufficient access to the target path.
5. The application handles agent unavailability or expired agent-side credentials gracefully.

**Do not point `new VaultTemplate(endpoint)` straight at a token-requiring Vault server** and assume the library will read `VAULT_TOKEN` from environment variables automatically. An authless constructor is not an "auto-auth" feature.

Both `ApplicationContext` and standalone models can use Vault Agent as long as the infrastructure satisfies these assumptions.

## 13. TLS, Externalized Config, and Information Security

Whether Spring manages beans or not, the client still needs secure configuration:

| Concern | With Spring context | Standalone |
| --- | --- | --- |
| Vault URL | `Environment`/profiles/`@Value` | `System.getenv`, CLI args, program config |
| Token/AppRole/K8s JWT | Runtime credential provider/bean | Program-created credential provider |
| TLS CA/trust store | HTTP client/SSL configuration beans | JVM trust store or manually configured HTTP client |
| Timeouts and retries | Factory/client beans and policy framework | Programmatic HTTP client and retry logic |
| Vault HA | Configured endpoint provider/DNS/LB | Also requires stable endpoint and failover |
| Logs/metrics | Spring observability integration if present | Direct logging/metrics library integration |
| Resource cleanup | Spring bean destroy/lifecycle | `try/finally`, `close()`/`destroy()` matching ownership |

`VaultEndpoint` is a base URL and does not itself hold CAs, mTLS certificates, client private keys, or timeouts. With Spring Vault 4.1+, build a `VaultClient` to customize the HTTP client and pass it to `VaultTemplate`; on older branches, use a constructor taking `ClientHttpRequestFactory` and `SessionManager`. **Do not copy 4.1 APIs into a Spring Vault 3.2/4.0 project.**

Staging/production should use HTTPS with proper hostname verification and CA trust. **Never disable TLS validation** to bypass PKIX errors. If the application runs in a container, `127.0.0.1` usually refers to that container/pod, not another Vault server.

### Never Leak Credentials via Config or Logs

- Never commit Vault tokens, AppRole SecretIDs, Kubernetes JWTs, private keys, or database passwords.
- Never log full `VaultResponse` objects, or print real `apiKey` or `username` values during tests.
- Never pass URLs containing credential-bearing userinfo/query parameters into `VaultEndpoint`.
- Never return error messages containing tokens or secrets in API responses.
- Use least-privilege policies on specific paths; never use root tokens outside labs.

For KV v2 at mount `secret` and path `demo/app`, a read-only policy can be:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

KV v2 access goes through `secret/data/...`, not KV v1's `secret/demo/app`. Java code succeeding with a dev root token does not prove the production identity can read the secret.

## 14. Error Handling Across Both Models

| Symptom | With ApplicationContext | Standalone | Resolution |
| --- | --- | --- | --- |
| Fails to create `VaultTemplate` bean | Property/bean scan/duplicate config error | N/A | Check `@Configuration`, `Environment`, bean count |
| `NoSuchBeanDefinitionException` | `VaultOperations` not registered | N/A | Register bean or import proper config |
| `NoUniqueBeanDefinitionException` | Multiple Vault beans of the same type | N/A | Use `@Qualifier` and select the right target |
| Missing `VAULT_ADDR` | Unresolved placeholder/property | `requireEnv` throws | Supply env var to the exact process |
| Malformed URI | Endpoint bean initialization fails | `validateBaseUrl` throws | Use base URL `http(s)://host[:port]` |
| `SSLHandshakeException`/PKIX | Wrong HTTP client or trust store | Wrong JVM/HTTP client | Check CA, hostname, mTLS |
| Timeout, connection refused | Wrong address/DNS/network/Vault listener | Same | Check from inside the exact process/container |
| HTTP 401/403 | Invalid token/role/policy | Same | Distinguish authentication vs. authorization |
| HTTP 404 or null response | Wrong KV mount/path/engine version | Same | Verify `secret`, `demo/app`, KV v2 |
| Succeeds initially, fails after TTL | Unsuitable session/lifecycle | Static token or non-renewing manager | Check TTL, renewability, re-login |
| Background threads never stop | Misconfigured scheduler bean/lifecycle | Caller forgot to shut down scheduler | Clarify ownership and clean up |
| Token not revoked on exit | Externally managed token | Same | Do not promise auto-revoke; design per auth method |
| One context shutdown breaks another job's client | Wrong shared resource ownership | N/A | Do not share managers/HTTP resources without clear ownership |

**Diagnose layer by layer**: initialization config → connectivity/TLS → authentication/token → policy → mount/path/data. Do not tweak `SessionManager` to solve a DNS issue, or raise timeouts to fix a `403 permission denied`.

### When the Application Terminates Unexpectedly

Cleanup callbacks only run if the process exits gracefully. `SIGKILL`, crashes, power loss, or OS failures can prevent shutdown hooks from executing. Therefore, security cannot rely solely on `destroy()`; enforce bounded TTLs, least-privilege policies, Vault-side revocation/rotation capabilities, and incident response procedures.

## 15. Testing the Application Inside ApplicationContext

With Spring Boot, you can verify bean wiring without starting a real Vault using `ApplicationContextRunner`. Example loading `VaultAppConfig` and `DemoSecretReader`:

~~~java
package com.example.vault;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

import static org.assertj.core.api.Assertions.assertThat;

class VaultAppConfigTest {

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withUserConfiguration(VaultAppConfig.class);

    @Test
    void createsManagedVaultTemplateAndReader() {
        runner.withPropertyValues(
                "app.vault.uri=http://127.0.0.1:8200",
                "app.vault.token=test-token")
                .run(context -> {
                    assertThat(context)
                            .hasSingleBean(VaultTemplate.class);
                    assertThat(context)
                            .hasSingleBean(DemoSecretReader.class);

                    VaultOperations ops =
                            context.getBean(VaultOperations.class);

                    assertThat(ops)
                            .isSameAs(context.getBean(
                                    VaultTemplate.class));
                });
    }

    @Test
    void missingTokenFailsAtStartup() {
        runner.withPropertyValues(
                "app.vault.uri=http://127.0.0.1:8200")
                .run(context ->
                        assertThat(context).hasFailed());
    }
}
~~~

Uses JUnit Jupiter, AssertJ, and `spring-boot-test`. This test proves Spring creates/injects beans and fails fast on missing properties; **it does not prove Vault connectivity, TLS, or policies succeed**, since no HTTP requests are sent.

With `AbstractVaultConfiguration`, context tests can also inspect the `SessionManager` and scheduler provided by the base class. Do not register both `VaultAppConfig` and `VaultInfrastructureConfig` in the same test if you want only one `VaultTemplate`.

## 16. Standalone Testing and Integration Testing with a Real Vault

### 16.1. Unit Testing Without a Spring Container

Because `DemoSecretReader` is a POJO taking `VaultOperations` in its constructor, you can pass a mock/fake in JUnit to verify how the service interprets responses. Neither `SpringApplication` nor `ApplicationContext` is needed for this unit test.

Unit tests should verify:
- A `null` response returns `false` without throwing `NullPointerException`.
- A missing or blank `username` field returns `false`.
- A valid `username` field returns `true`.
- The code targets `KV_2` and path `demo/app`.

Unit tests do not verify endpoints, credentials, or the Vault HTTP API. Those belong to **integration tests**.

### 16.2. Integration Tests Applicable to Both Models

A meaningful integration test should run against a Vault test instance, Vault dev server, or appropriate Testcontainers setup:

| Scenario | With Spring context | Standalone |
| --- | --- | --- |
| Valid endpoint/token, right `read` policy | `DemoSecretReader` reads KV v2 | Same class reads KV v2 |
| Revoked token | Request rejected | Request rejected |
| Token missing `read` on `secret/data/demo/app` | Does not return a fake secret | Does not return a fake secret |
| Wrong KV mount/path | 404/null or matching error | Same |
| Vault not running | Startup/read errors per design | `main` reports error and exits non-zero |
| HTTPS Vault with custom CA | HTTP client bean trusts CA properly | JVM/client configured to trust CA properly |
| Short TTL / renewable | Verify chosen manager behavior | Only verify renewal if standalone uses a suitable manager |
| Resource shutdown | Close context and verify cleanup | `finally` executes and releases resources |

For permission tests, **never use a root token** as a stand-in for the workload's token. Create tokens with scoped `read` policies and run negative tests with under-privileged tokens. For Kubernetes auth or AppRole, configure real backends and roles instead of just mocking `ClientAuthentication`.

### 16.3. Production Observability

Metrics worth tracking across both models include:
- Vault call latency for KV/Transit/PKI.
- Connection/TLS/DNS failures and HTTP 4xx/5xx rates per target.
- Login success rates, token renewal errors, TTL expirations, and revocations.
- Lease/rotation failure events for dynamic secrets.
- Startup duration and recovery behavior when Vault is unavailable.

A Spring context helps hook into the application's existing observability stack, while standalone apps can attach logging/metrics libraries directly. Either way, **never expose tokens, SecretIDs, JWTs, KV secrets, PKI private keys, or Transit key material** in logs, traces, or metric labels.

## 17. Design Checklist and Practice Questions

Before picking a model, answer these questions:

| Question | If "yes" |
| --- | --- |
| Does the app already use Spring Boot for dependency management? | Registering Vault beans in the context is usually simplest |
| Is the process long-running with TTL-bound tokens? | Design session renewal/re-login and clean shutdown |
| Is it a one-shot batch job that exits right away? | Standalone `VaultTemplate` may fit well |
| Are there many dynamic secrets with leases? | Needs per-engine lease tracking/rotation |
| Are there multiple Vault servers or identities? | Requires isolated clients/sessions/credentials |
| Do you need custom TLS CAs, mTLS, proxies, or timeouts? | Needs properly configured HTTP clients in both models |
| Is Vault Agent handling auto-auth? | Consider the authless constructor, but verify the agent setup |
| Do you need to verify least-privilege policies? | Use real identities and negative tests, not just root tokens |

Practice questions:

1. Why can `VaultTemplate` operate without an `ApplicationContext`?
2. What is the lifecycle difference between `new VaultTemplate(...)` and a `@Bean VaultTemplate`?
3. Why can `DemoSecretReader` work in both models even without `@Service`?
4. Without a Spring context, who is responsible for calling `afterPropertiesSet()`, `destroy()`, and shutting down any scheduler?
5. Why does `template.destroy()` not guarantee an externally supplied static token is revoked?
6. When running Spring Boot with `AbstractVaultConfiguration`, which two methods must you provide?
7. If `VaultTemplate(endpoint, authentication)` works initially, does that prove it will auto-renew every token?
8. How does `VaultTemplate(endpoint)` differ from `VaultTemplate(endpoint, authentication)` when using Vault Agent?
9. Why can `ApplicationContextRunner` not replace a KV read test with real policies?
10. When reading a KV v2 secret at `secret/demo/app`, what must the `read` policy path be?
11. If a standalone program receives `SIGKILL`, can you rely solely on `finally` to revoke tokens?
12. For a non-Spring Java application running continuously with many dynamic leases, what extra components must you design?

**Summary:** Spring Vault is a **library that can be used standalone**, while `ApplicationContext` is a very helpful way to manage dependencies and lifecycles. Short-lived tools can instantiate `VaultTemplate` directly and clean up explicitly; Spring Boot apps or long-running workloads should consider bean management, `SessionManager`, and lease lifecycles. Both models must uphold the same principles: valid endpoints/TLS, workload authentication, least-privilege policies, zero secret leaks, and integration testing against a real Vault.

### Official Documentation

- [Spring Vault Reference: Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault Javadoc: VaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault Javadoc: SessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SessionManager.html)
- [Spring Vault Javadoc: AbstractVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [Spring Framework Reference: Bean Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [HashiCorp Vault: KV Secrets Engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
