# Reading Configuration from Environment at the Right Initialization Time

In the **Java Configuration** chapter of the **SPRING_VAULT** module, the application needs to read the HashiCorp Vault address, authentication mechanism, and connection options before creating `VaultTemplate`. A common mistake is **reading configuration too early**, before Spring has finished preparing property sources, or **reading too late**, after the Vault connection bean has already been built with stale values.

This lesson explains how to use `org.springframework.core.env.Environment` **at the right point in Spring's initialization lifecycle**. We will create `VaultEndpoint`, `ClientAuthentication`, and `VaultTemplate` beans based on effective properties, switch environments with Spring profiles and environment variables, catch configuration errors at startup, and then verify connectivity using a KV v2 secret. The same principles apply as the application moves on to workload authentication, token/lease lifecycles, Transit encryption, and PKI.

**Goals after this lesson:**

- Explain when Spring prepares `Environment` and when `@Bean` methods execute.
- Distinguish `getProperty(...)` vs. `getRequiredProperty(...)`, `@Value`, `@ConfigurationProperties`, and OS environment variables.
- Pass Vault configuration into beans **while Spring initializes the context**, rather than using `static` variables or reading late inside `CommandLineRunner`.
- Understand what impact post-startup configuration changes have on already-running `VaultTemplate` beans.
- Write and test a self-contained Java configuration with token protection and clear error reporting.

## 1. What Is Environment in a Spring Application?

`Environment` is Spring's abstraction for reading active **properties** and **profiles**. It merges multiple `PropertySource`s according to the precedence defined by Spring Framework/Spring Boot, such as:

- Process environment variables (e.g., `VAULT_ADDR`).
- Java system properties (`-Dapp.vault.uri=...`).
- `application.yml`, `application.properties`, and profile-specific files.
- Properties passed via command line or deployment tools.
- Configuration sources registered early through appropriate Spring Boot/Spring Framework hooks.

`Environment` **is not** HashiCorp Vault itself. It is only where Spring looks up values needed to **connect to Vault**.

Example in a self-configured application:

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR}
    token: ${VAULT_TOKEN}
~~~

The two keys `app.vault.uri` and `app.vault.token` are **application-defined conventions**. Spring Boot resolves `${VAULT_ADDR}` and `${VAULT_TOKEN}` placeholders when accessing the properties, while `Environment.getRequiredProperty("app.vault.uri")` returns the URL after placeholder resolution.

If you use Spring Vault's built-in `EnvironmentVaultConfiguration`, the expected key group is instead **`vault.uri`, `vault.authentication`, and `vault.token`**. Do not confuse `app.vault.*` in manual bean examples with `vault.*` from the built-in configuration class or `spring.cloud.vault.*` from Spring Cloud Vault.

## 2. Startup Lifecycle: When Is Configuration Ready?

With Spring Boot, the conceptual sequence is as follows:

~~~mermaid
sequenceDiagram
    participant Runtime as OS / Deployment
    participant Boot as Spring Boot
    participant Env as Spring Environment
    participant Ctx as ApplicationContext
    participant Vault as VaultTemplate Bean
    participant Runner as CommandLineRunner

    Runtime->>Boot: Supply env vars, system properties, args
    Boot->>Env: Prepare property sources and profiles
    Note over Env: Load application.yml and profile configs
    Boot->>Ctx: Create/refresh ApplicationContext
    Ctx->>Env: Resolve properties needed for beans
    Ctx->>Vault: Call @Bean to build endpoint/auth/template
    Vault-->>Ctx: Bean ready for injection
    Ctx->>Runner: Run after context is initialized
    Runner->>Vault: Run secret-read check if needed
~~~

Stages to remember:

| Stage | What has happened | What to do |
| --- | --- | --- |
| **Before creating Spring context** | OS/platform supplies environment variables | Provide proper `VAULT_ADDR`, auth credentials, TLS settings |
| **Spring Boot prepares Environment** | Property sources and active profiles are aggregated | Register any required config sources **before bean creation** |
| **Spring creates beans** | `@Bean` methods/constructor injection execute | Read `Environment` and create `VaultEndpoint`, `ClientAuthentication`, `VaultTemplate` |
| **Context ready** | Beans are created; services can inject them | Call KV/Transit/PKI as designed; verify permissions |
| **Application running** | Beans generally retain configuration from creation time | Do not expect changing a property to automatically recreate beans |
| **Shutdown/restart** | Spring manages bean destruction/lifecycle | Clean up scheduler/session and reinitialize if endpoint changes |

**Key point:** the fact that Spring prepares `Environment` before creating beans does not mean every possible custom source is already loaded. If an application adds a `PropertySource` **inside `CommandLineRunner`**, the `VaultTemplate` bean was already created earlier and will not automatically update its endpoint or token to the new value.

### "Reading at Bean Creation" Is Not "Reading on Every Request"

Example:

~~~java
@Bean
VaultEndpoint vaultEndpoint(Environment environment) {
    String address =
            environment.getRequiredProperty("app.vault.uri");
    return VaultEndpoint.from(URI.create(address));
}
~~~

Spring calls the bean method when instantiating `VaultEndpoint` (usually during context refresh for non-lazy singletons). The value is read at **bean creation time**, not every time `VaultTemplate` sends an HTTP request.

Even if `Environment` can be queried again at runtime, an already-created `VaultEndpoint` from an old URL **does not automatically pick up a new URL**.

## 3. Reading Properties with Environment: Choosing the Right API

`Environment` provides the following commonly used methods:

| Read method | When appropriate | If missing |
| --- | --- | --- |
| `getProperty("app.vault.uri")` | Truly optional property | Returns `null` |
| `getProperty("app.vault.timeout", Integer.class, 3000)` | Optional with a sensible default | Returns `3000` if property does not exist |
| `getRequiredProperty("app.vault.uri")` | Endpoint required for startup | Throws an exception when missing |
| `getRequiredProperty("app.vault.token")` | Required lab token example | Throws an exception when missing |
| `getActiveProfiles()` | Know which profiles are active | Empty array if no profile is active |
| `@Value("${app.vault.uri}")` | Inject a single value into a Spring-managed parameter/field | May fail placeholder resolution without a fallback |
| `@ConfigurationProperties` | Group multiple properties with a shared prefix and validation | Requires Spring Boot registration/binding |

For the Vault endpoint, **`getRequiredProperty(...)` is a safer default than `getProperty(...)`**: if the URI is missing in production, the application fails explicitly instead of passing `null` to an HTTP client or silently connecting to an unintended Vault.

Use `getProperty(..., defaultValue)` only when a fallback is genuinely valid, such as a timeout with clear units and bounds. **Never provide a default root token or HTTP endpoint for production.**

Example:

~~~java
String endpoint = environment.getRequiredProperty("app.vault.uri");
int timeoutMillis = environment.getProperty(
        "app.vault.connect-timeout-ms", Integer.class, 3000);

if (timeoutMillis <= 0) {
    throw new IllegalArgumentException(
            "app.vault.connect-timeout-ms must be > 0");
}
~~~

`getRequiredProperty` only checks **that the property has a value**; you still must validate blank strings, URI structure, scheme, and other domain constraints yourself.

## 4. Complete Example: Creating Beans from Environment at the Right Time

This example uses **Spring Boot, Java 17+, and `spring-vault-core`** with manual bean declarations. `VaultTemplate(VaultEndpoint, ClientAuthentication)` works across common Spring Vault branches such as 3.2, 4.0, and 4.1. For simplicity and local execution, authentication uses a demo token. Production should use workload-based auth and proper session management.

### 4.1. Adding the Dependency

In a Maven project with appropriate dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

If the project does not yet manage the Spring Vault version via a BOM or `dependencyManagement`, declare a version compatible with the Spring Framework/Spring Boot version in use.

### 4.2. Declaring Properties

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

The `local` profile permits a default URL strictly for labs. When running under `staging` or `prod` profiles, the application must be supplied `VAULT_ADDR`. Here `app.vault.token` is also required because this is a static-token lab; do not treat this pattern as a production authentication guide.

### 4.3. Java Configuration: Injecting Environment into Bean Methods

Create `VaultBeansConfiguration.java`:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class VaultBeansConfiguration {

    @Bean
    VaultEndpoint vaultEndpoint(Environment environment) {
        String address = environment.getRequiredProperty(
                "app.vault.uri").trim();

        URI uri = URI.create(address);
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
                    "app.vault.uri must be an http(s)://host[:port] base URL");
        }

        int port = uri.getPort();
        if (port < 0) {
            port = "https".equalsIgnoreCase(scheme) ? 443 : 80;
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "Vault port must be in the range 1..65535");
        }

        VaultEndpoint endpoint =
                VaultEndpoint.create(uri.getHost(), port);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));
        return endpoint;
    }

    @Bean
    ClientAuthentication clientAuthentication(
            Environment environment) {

        String token = environment.getRequiredProperty(
                "app.vault.token");

        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "app.vault.token must not be blank");
        }

        // Lab only: does not renew or re-login when token expires.
        return new TokenAuthentication(token);
    }

    @Bean
    VaultTemplate vaultTemplate(
            VaultEndpoint endpoint,
            ClientAuthentication authentication) {

        return new VaultTemplate(endpoint, authentication);
    }
}
~~~

**Why is this reading at the right time?**

1. `Environment` is **injected directly by Spring into the `@Bean` methods**; no need to call `System.getenv(...)` or construct an `Environment` manually.
2. Spring resolves `app.vault.uri` from the prepared sources and constructs `VaultEndpoint` during bean creation.
3. If URI/token is missing, the bean method fails **right at startup** instead of continuing with a bad endpoint or credential.
4. `VaultTemplate` receives the exact Spring-managed `VaultEndpoint` and `ClientAuthentication` instances rather than re-reading config in every service.
5. `@Configuration(proxyBeanMethods = false)` fits because bean methods receive dependencies via parameters and **do not cross-call** other `@Bean` methods directly; avoid calling bean methods directly in non-proxy mode.

**Note on authentication:** `TokenAuthentication` uses a pre-supplied token. It does not turn a static token into a workload auth mechanism capable of re-logging in; if the token's TTL expires or it is revoked, you must reissue a token or switch to an appropriate auth method. When token lifecycle management is needed, use `SessionManager` and a corresponding login/renewal mechanism instead of relying on a simple `VaultTemplate(endpoint, authentication)`.

### 4.4. Running Locally

First terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

Second terminal (Bash):

~~~bash
export SPRING_PROFILES_ACTIVE=local
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token

vault kv put secret/demo/app username=demo-user
~~~

With PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"

vault kv put secret/demo/app username=demo-user
~~~

Assumes the Vault dev server has KV v2 at mount `secret`. Check with `vault secrets list -detailed`. **Dev server HTTP and root tokens are strictly for labs**, never for staging/production.

## 5. Verifying with VaultTemplate After Spring Initializes Beans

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

    public boolean sampleSecretExists() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get("username") instanceof String name
                && !name.isBlank();
    }
}
~~~

`VaultTemplate` implements `VaultOperations`, so Spring injects it into the service. In the `@SpringBootApplication` main class:

~~~java
@Bean
CommandLineRunner verifyVault(DemoSecretReader reader) {
    return args -> {
        if (!reader.sampleSecretExists()) {
            throw new IllegalStateException(
                    "Unable to read sample secret at secret/demo/app");
        }
        System.out.println("Spring Environment -> VaultTemplate -> KV v2: OK");
    };
}
~~~

Remember to import `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`. This method belongs **inside** the application/configuration class, not as a standalone class.

When `CommandLineRunner` runs, the Spring context has already initialized the `VaultTemplate` bean. Hence this is suitable for **verifying connectivity after configuration has been read**, yet **not the place to set `VAULT_ADDR` or `app.vault.uri` for the first time**.

With mount `secret`, path `demo/app`, and KV v2 backend, the corresponding HTTP request is `GET /v1/secret/data/demo/app`. Minimum read policy:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

The policy must be attached to the Java workload's actual identity/token. Succeeding with a dev root token in the CLI does not prove a production role has equivalent permissions. Print only the success status—never print secret values, tokens, or the entire `VaultResponse`.

## 6. Alternative: Reading Environment Inside AbstractVaultConfiguration

If the project chooses to extend `AbstractVaultConfiguration`, **do not simultaneously define the manual `VaultTemplate` beans from section 4**. The base class already supplies Vault infrastructure and lets the application override the two mandatory methods.

A custom configuration example might look like:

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
public class VaultAbstractConfiguration
        extends AbstractVaultConfiguration {

    private final Environment environment;

    public VaultAbstractConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Invoked while Spring builds Vault infrastructure.
        String address = environment.getRequiredProperty("app.vault.uri");
        return VaultEndpoint.from(URI.create(address));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = environment.getRequiredProperty("app.vault.token");
        if (token.isBlank()) {
            throw new IllegalArgumentException("app.vault.token is blank");
        }
        return new TokenAuthentication(token);
    }
}
~~~

This short example assumes `app.vault.uri` is a **valid base URL**. In production, add URI/path/HTTPS/TLS checks similar to section 4. The two overrides are **points Spring Vault calls when building infrastructure**, not callbacks invoked to refresh on every secret read.

**Constructor injection** of `Environment` lets you use the `environment` field after the constructor completes. Never write a field initializer accessing an uninjected environment field, for example:

~~~java
// DO NOT DO THIS: environment is not yet assigned during field initialization.
private final Environment environment;
private final String vaultUri =
        environment.getRequiredProperty("app.vault.uri");
~~~

Beyond Java initialization order errors, scattering property reads into field initializers or static initializers makes it harder to separate configuration preparation from bean creation.

If you only need configuration based on the `vault.*` keys already supported by Spring Vault, consider `@Import(EnvironmentVaultConfiguration.class)` instead of overriding manually. The built-in class reads `vault.uri`, `vault.authentication`, and auth options from `Environment`. **`vault.*` is not `app.vault.*`**: pick the right key group for your chosen configuration approach.

## 7. Comparing Environment, @Value, and @ConfigurationProperties

All three read values from Spring's externalized configuration mechanism, with different levels of control:

| Approach | When is the value read? | Advantages | Caveats |
| --- | --- | --- | --- |
| `Environment` in `@Bean` | When Spring calls the method to create the bean | Clear timing, handles optional/required, deliberate validation | Must handle type conversion and validation yourself |
| `@Value("${app.vault.uri}")` on `@Bean` param | When Spring resolves parameters for bean creation | Very concise for a few keys | Scattering many `@Value` annotations becomes hard to manage |
| `@ConfigurationProperties(prefix = "app.vault")` | When Boot binds and registers the properties bean | Groups many keys, supports validation and metadata | Requires enabling binding properly and handling credentials safely |
| `System.getenv("VAULT_ADDR")` directly | When code calls the OS directly | No Spring dependency | Bypasses profiles/property precedence/placeholders; hard to test and risks wrong timing |

Example using `@Value` to receive the endpoint at bean creation time:

~~~java
@Bean
VaultEndpoint vaultEndpoint(
        @Value("${app.vault.uri}") String uri) {
    return VaultEndpoint.from(URI.create(uri));
}
~~~

This is an **alternative** to the `vaultEndpoint(Environment)` method in section 4, not a second bean. If using many properties (URI, auth method, namespace, timeouts, TLS), `@ConfigurationProperties` provides cleaner grouping and validation. Still, binding occurs per Spring's lifecycle—it does not automatically re-read every value on every request.

### @PropertySource and application.yml

`@PropertySource("classpath:vault.properties")` can add a properties source to `Environment` during Spring configuration processing, before regular beans needing those values are initialized. However:

- Standard `@PropertySource` **does not read YAML** without configuring a factory.
- With Spring Boot, `application.yml`/`application.properties` are loaded early by Boot's config data system; you usually **do not need** `@PropertySource` just to load those two files.
- Certain **very early** Boot settings, such as logging or startup choices, may be resolved before `@PropertySource` inside the context is processed. Do not use `@PropertySource` for values required prior to that phase.
- Spring `Environment` is an abstraction over property sources; it does not guarantee that sources added too late will update existing beans.

## 8. Adding a PropertySource Before or After Context Refresh?

This is the core of "**at the right initialization time**."

### 8.1. Property Sources Must Exist Before Bean Creation

Normally, prefer `application.yml`, profile-specific YAML, environment variables, or system properties provided by deployment tooling **before the Java process starts**. If you must add a property source programmatically, use a hook **invoked before the context creates dependent beans**, such as `ApplicationContextInitializer` or `EnvironmentPostProcessor` within Spring Boot's appropriate lifecycle scope and order.

Conceptual example with `ApplicationContextInitializer`, adding only a **non-sensitive** endpoint before context initialization:

~~~java
import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.core.env.MapPropertySource;

SpringApplication app =
        new SpringApplication(VaultLearningApplication.class);

app.addInitializers(context -> {
    context.getEnvironment().getPropertySources()
            .addFirst(new MapPropertySource(
                    "runtimeVaultEndpoint",
                    Map.of("app.vault.uri",
                           "http://127.0.0.1:8200")));
});

app.run(args);
~~~

This snippet illustrates **ordering**: adding a property source when the initializer runs **before bean refresh**. It is not a complete `main` file unless placed inside a Java class with proper imports/signatures, and it does not replace HTTPS configuration in production. In real applications, prefer external configuration and only use an initializer when there is a clear reason.

**Never add real tokens/SecretIDs/JWTs as literals inside `Map.of(...)`.** They must be delivered securely per workload and never appear in Git.

### 8.2. Adding Properties Inside CommandLineRunner Is Too Late to Change Beans

Counter-productive example:

~~~java
@Bean
CommandLineRunner tooLate(
        ConfigurableEnvironment environment) {
    return args -> environment.getPropertySources()
            .addFirst(new MapPropertySource(
                    "lateSource",
                    Map.of("app.vault.uri",
                           "https://other-vault.example.internal:8200")));
}
~~~

This snippet assumes imports for `ConfigurableEnvironment`, `MapPropertySource`, and `Map` are present. It illustrates **what not to do**: `CommandLineRunner` executes after Spring has already instantiated many singleton beans, including `VaultEndpoint` and `VaultTemplate` in this lesson's configuration. Calling `environment.getProperty("app.vault.uri")` afterward may show the new value, yet **the already-created template does not automatically switch addresses**.

Even worse, mutating a property source at runtime can cause inconsistency: code querying `Environment` directly sees the new value, while code using previously created beans keeps using the old value.

## 9. Active Profiles and PropertySource Precedence

Spring Boot supports profile-based configuration, for example:

~~~yaml
# application.yml
app:
  vault:
    uri: ${VAULT_ADDR}
    token: ${VAULT_TOKEN}
~~~

~~~yaml
# application-local.yml
app:
  vault:
    uri: ${VAULT_ADDR:http://127.0.0.1:8200}
~~~

Illustrative effective results:

| Profile | Is VAULT_ADDR set? | Expected app.vault.uri value |
| --- | --- | --- |
| `local` | No | `http://127.0.0.1:8200` |
| `local` | Yes | Value of `VAULT_ADDR` |
| `staging` | No | Unresolved placeholder; application should fail |
| `staging` | Yes | Value of `VAULT_ADDR` |
| `prod` | Yes | Production `VAULT_ADDR` value |

This assumes no higher-precedence `PropertySource` overrides `app.vault.uri`. Spring Boot's real precedence order has many layers: command-line properties, Java system properties, environment variables, config data, profile-specific files, and programmatically added sources. **Do not invent a single rule like "YAML always beats environment variables"**; verify the effective `Environment` in tests or safely at runtime.

Never log token values. For URIs, if diagnostic logging is needed, log only a sanitized form such as controlled scheme and hostname, ensuring the URL carries no userinfo or credential-bearing query parameters.

### Separating Config and Identity by Environment

Locally, `app.vault.token` keeps the exercise easy to run. When moving to Kubernetes, AppRole, or cloud identity, switch the `ClientAuthentication` implementation to match the workload—not just the URL.

For example, a production setup might look like:

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR}
    auth-method: kubernetes
    auth-role: ${VAULT_K8S_ROLE}
~~~

`app.vault.auth-method` and `app.vault.auth-role` here are **only suggested custom conventions** if you write your own Java configuration for Kubernetes auth; they **do not automatically enable a provider** while the application still uses section 4's `TokenAuthentication`. To use them, instantiate the corresponding `ClientAuthentication` or switch to `EnvironmentVaultConfiguration` with the supported `vault.authentication=KUBERNETES` and `vault.kubernetes.*` keys.

## 10. Do Post-Startup Config Changes Automatically Update VaultTemplate?

**Not by default.** With singleton `VaultEndpoint`/`ClientAuthentication`/`VaultTemplate` beans created by Spring at startup:

- Editing `application.yml` on disk usually **does not cause Spring Boot to reload beans immediately**.
- Changing `VAULT_ADDR` outside a running process **does not mean the Java process picks up the new value**.
- Even if a `PropertySource` is added or modified dynamically, beans that already read the URI/token string **do not recreate themselves**.
- `@Value`, `@ConfigurationProperties`, and standard constructor injection do not turn beans into per-request "live configuration."
- With specialized refresh mechanisms, you must ensure **coordinated refresh across** the endpoint, auth/session, HTTP client, connections, and dependents—never refresh just one field while leaving other beans on old config.

If you simply need to switch endpoints during deployment, a **controlled restart/redeploy** is usually clearer and easier to test. If runtime refresh is genuinely required, design it explicitly for concurrency safety, cleanup of old connections, token/lease management, and recovery when reload fails.

### Token Rotation Differs from Property Changes

`TokenAuthentication` holds a supplied token; it cannot re-log in to fetch a new token when revoked. In real systems, use Kubernetes/AppRole/cloud auth with a session manager supporting renewal/re-login per token type and Vault rules, rather than constantly changing `Environment`.

Reading **static KV secrets** does not create a separate lease per read. For **dynamic secrets** like database credentials, add lease/renew/revoke tracking (such as `SecretLeaseContainer` or a corresponding integration). Initialization timing of Vault infrastructure and token/lease lifecycles are related, yet they are not the same problem.

## 11. Common Errors Caused by Reading Environment at the Wrong Time

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `Could not resolve placeholder VAULT_ADDR` | Env var not supplied or profile has no fallback | Check active profiles and Java process env vars |
| `IllegalStateException: required property ... not found` | `getRequiredProperty(...)` missing key | Supply the property before Spring creates beans |
| `NullPointerException` creating endpoint | Called `getProperty(...)` and used null value | Use `getRequiredProperty(...)` and validate explicitly |
| URI has API path or invalid scheme | `app.vault.uri` is not a Vault base URL | Check format `http(s)://host[:port]` |
| Field initializer fails on Environment | Field not yet injected when initializer runs | Read inside constructor after injection or in `@Bean` method |
| Runtime shows new property but Vault still calls old server | Singleton bean was already created before property changed | Restart/redeploy or design full infrastructure refresh |
| Code uses `System.getenv` and YAML profile has no effect | Bypassed Spring's abstraction | Read from `Environment`/`@Value` |
| `NoSuchBeanDefinitionException` | `@Configuration` not scanned/imported | Check Spring context configuration |
| Multiple `VaultTemplate` beans error | Manual config overlaps `AbstractVaultConfiguration` or Spring Cloud Vault | Pick one bean source or explicit qualifiers |
| Connection from container to localhost refused | `127.0.0.1` refers to the current container/pod | Use the proper Vault Service/DNS |
| HTTP 401/403 | Invalid/expired token or policy lacks permission | Check auth/session and KV v2 path policy |
| HTTP 404/null | Wrong KV mount, path, or engine version | Verify `secret`/`demo/app` and `KeyValueBackend.KV_2` |
| `SSLHandshakeException`/PKIX | Wrong HTTPS/TLS CA or hostname | Configure trust store/HTTP client; never disable TLS verification |
| KV read works at startup then fails later | Token hit TTL, revoked, or Vault unavailable | Design session/token management and retry/timeout policies |

**A configuration error at startup is not a Vault server failure.** Distinguish property resolution, bean initialization, network connectivity, authentication, authorization, and data errors so you fix the right layer.

## 12. Testing Initialization with ApplicationContextRunner

You can test **startup configuration** without running a real Vault server using `ApplicationContextRunner` from `spring-boot-test`. The example below only verifies bean creation with supplied properties and makes no HTTP calls.

~~~java
package com.example.vault;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

import static org.assertj.core.api.Assertions.assertThat;

class VaultBeansConfigurationTest {

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withUserConfiguration(
                            VaultBeansConfiguration.class);

    @Test
    void createsVaultBeansWhenPropertiesExist() {
        runner.withPropertyValues(
                "app.vault.uri=http://127.0.0.1:8200",
                "app.vault.token=test-token-not-for-production")
                .run(context -> {
                    assertThat(context)
                            .hasSingleBean(VaultEndpoint.class);
                    assertThat(context)
                            .hasSingleBean(VaultTemplate.class);
                    assertThat(context.getBean(VaultEndpoint.class)
                            .getHost())
                            .isEqualTo("127.0.0.1");
                });
    }

    @Test
    void failsFastWhenEndpointIsMissing() {
        runner.withPropertyValues(
                "app.vault.token=test-token-not-for-production")
                .run(context ->
                        assertThat(context).hasFailed());
    }
}
~~~

This test uses `JUnit Jupiter`, `AssertJ`, and `spring-boot-test`. In a network-free test, `VaultTemplate` is created with a dummy token without calling Vault; do not conclude policies or TLS are correct.

### Testing Additional Configuration Branches

| Scenario | Expectation |
| --- | --- |
| URI and token present | `VaultEndpoint`, `ClientAuthentication`, and `VaultTemplate` exist |
| Missing `app.vault.uri` | Context initialization fails clearly |
| Missing `app.vault.token` | Context initialization fails clearly |
| Blank token | Authentication bean rejects it |
| URI contains `/v1/secret` | Endpoint bean rejects it |
| URI missing scheme | Endpoint bean rejects it |
| HTTPS URI with port 8200 | Endpoint preserves right scheme/port |
| Modify PropertySource after bean creation | Already-created bean retains the old endpoint |
| Two config sources with different precedence | Verify bean uses the **effective value** at creation time |

Testing with `ApplicationContextRunner` is great for verifying **lifecycle and externalized configuration**. Real integration tests still need a running Vault instance with actual auth, policies, and secrets.

## 13. Integration Testing, Observability, and Safety

Once startup tests pass, include at least one integration test using a Vault dev/test instance or Testcontainers as fits your module:

1. Load the local profile and required environment variables **before** creating the Spring context.
2. Start a Vault test instance, mount KV v2 at `secret`, and write `demo/app` data.
3. Create a **non-root** token with a `read` policy on `secret/data/demo/app` when testing least privilege.
4. Create the Spring context and confirm `VaultTemplate` is injected.
5. Call `DemoSecretReader.sampleSecretExists()` and assert the boolean result instead of printing secrets.
6. Test a token lacking permission: request is rejected; never turn a 403 into fake data.
7. Test wrong URL, TLS, mount/path, and network errors to verify clean isolation.
8. When moving to workload auth, test TTL/token lifecycle and permissions of the actual identity.

KV, Transit, and PKI operations have different endpoints/policies, yet **all rely on infrastructure built after `Environment` has valid configuration**. Correct bean wiring does not replace engine-specific policy verification.

**Observability:** monitor startup failures (missing properties), Vault API latency, 401/403/404 rates, DNS/TLS errors, timeouts, and token renewal health when using a lifecycle manager. Never put `VAULT_TOKEN`, AppRole SecretIDs, Kubernetes JWTs, Transit keys, PKI private keys, or KV values into logs, traces, metric labels, or user-facing exception messages.

For `/actuator/env` or `/actuator/configprops` (if Spring Boot Actuator is present), strictly control access and sensitive-data sanitization; never expose admin endpoints to leak credentials just to inspect property precedence.

## 14. Summary and Practice Questions

**Mental model to remember:** property sources come first → Spring prepares `Environment` → Spring creates beans using resolved values → `VaultTemplate` starts executing operations. Once a bean is created, changing a property source does not mean the bean is recreated.

Practice questions:

1. How does Spring's `Environment` differ in capability from `System.getenv(...)`?
2. Why is `getRequiredProperty("app.vault.uri")` better than `getProperty(...)` for a production endpoint?
3. In the startup sequence, does `CommandLineRunner` run before or after `VaultTemplate` is created?
4. If you change `app.vault.uri` by adding a `MapPropertySource` at runtime, does a singleton `VaultEndpoint` automatically update?
5. When writing `@Configuration(proxyBeanMethods = false)`, why should `@Bean` dependencies be injected via method parameters?
6. Which methods must be overridden if you use `AbstractVaultConfiguration` instead of three manual beans?
7. Does `EnvironmentVaultConfiguration` expect `vault.uri` or `app.vault.uri`? Which key group does Spring Cloud Vault usually use?
8. Under profile-based configuration, where should an HTTP fallback live so it is never accidentally applied to production?
9. What does an `ApplicationContextRunner` test prove, and what can only a real Vault integration test prove?
10. When a static token expires after one hour, will changing `VAULT_ADDR` obtain a new token?
11. Why does reading a static KV secret not create a new secret lease on every read?
12. Why must you never print tokens/SecretIDs or the entire `VaultResponse` just to debug configuration?

**Expected outcome:** you can read Vault properties from `Environment` **right at bean creation time**, fail fast on missing configuration, use profiles and externalized configuration appropriately, and prove `VaultTemplate` reads KV v2 using an authorized identity. This knowledge lets you extend SPRING_VAULT to workload authentication, token and lease lifecycles, Transit encryption, PKI, error handling, observability, and integration testing without hidden drift between startup configuration and runtime state.

### References

- [Spring Framework Reference: Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html)
- [Spring Boot Reference: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Vault Reference: VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault Reference: Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [HashiCorp Vault: KV Secrets Engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
