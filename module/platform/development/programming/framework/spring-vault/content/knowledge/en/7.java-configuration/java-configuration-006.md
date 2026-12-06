# Initializing VaultTemplate with Version-Appropriate Constructors

In the **Java Configuration** chapter of **SPRING_VAULT**, `VaultTemplate` is the primary entry point for a Java application to work with HashiCorp Vault: reading/writing KV secrets, calling Transit encryption, using PKI, and invoking token-related APIs. After defining `VaultEndpoint` and `ClientAuthentication`, you need to instantiate `VaultTemplate` using a **constructor that exists in the actual Spring Vault version your project uses**.

A common point of confusion is that the API has evolved across generations: Spring Vault **3.2.x** centers on `VaultEndpoint`, `RestTemplateBuilder`, and `ClientHttpRequestFactory`; **4.0.x** adds `RestClientBuilder`; starting in **4.1.x**, `VaultClient` is introduced and several older constructors built on `RestTemplate`/request factories are marked deprecated. This lesson compares the options, provides version-specific Java examples, and walks through verifying the setup with a KV v2 secret.

**After this lesson**, you will be able to select the right constructor for your needs, know when to use `ClientAuthentication` vs. `SessionManager`, avoid accidentally sending unauthenticated requests without a token, and keep business logic unchanged when switching HTTP client construction.

## 1. Components Involved in Initialization

`VaultTemplate` resides in `org.springframework.vault.core` and implements `VaultOperations`. When executing business operations, the template relies on the following components:

| Component | Function | Example |
| --- | --- | --- |
| `VaultEndpoint` | Specifies the Vault server/port/scheme | `https://vault.internal:8200` |
| `ClientAuthentication` | Obtains/supplies a token for the workload identity | `TokenAuthentication`, AppRole, Kubernetes |
| `SessionManager` | Supplies session tokens and manages reuse, renew/revoke depending on implementation | `SimpleSessionManager`, `LifecycleAwareSessionManager` |
| HTTP client/request factory | Handles connections, TLS, timeouts, proxies | `ClientHttpRequestFactory`, `RestClientBuilder` |
| `VaultClient` (4.1+) | Vault-specific HTTP abstraction supporting relative paths | `VaultClient.create(endpoint)` |
| `VaultTemplate` | Wraps KV, Transit, PKI, and other operations | `opsForKeyValue("secret", KV_2)` |

~~~mermaid
flowchart TD
    A["VaultEndpoint<br/>server address"] --> D["HTTP client / VaultClient"]
    B["ClientAuthentication<br/>workload identity"] --> C["SessionManager"]
    C --> E["VaultTemplate"]
    D --> E
    E --> F["VaultOperations"]
    F --> G["KV v2"]
    F --> H["Transit / PKI"]
    F --> I["Token APIs"]
~~~

**Keep responsibilities at the right layer:** `VaultTemplate`'s constructor determines how it gets connectivity and tokens. It does not create Vault policies, grant permission to read a secret, or turn a static token into an infinitely renewable one.

### Do Not Confuse the Two Configuration Approaches

There are two common patterns when using Spring Framework/Spring Boot:

1. **Manually declaring a `VaultTemplate` bean:** choosing an explicit constructor inside a `@Configuration` class.
2. **Extending `AbstractVaultConfiguration`:** overriding `vaultEndpoint()` and `clientAuthentication()`; the base configuration handles the infrastructure beans, including `VaultTemplate` and session management.

The two approaches suit different needs. If you choose the second approach, **do not add a manual `@Bean VaultTemplate`** just because you saw constructor examples in this lesson. Creating two infrastructure configurations simultaneously can cause duplicate bean conflicts or inject the wrong instance.

## 2. Constructor Matrix Across Spring Vault 3.2, 4.0, and 4.1

The table below highlights key signatures from the official Javadocs; this is **not an exhaustive list of every historical version**.

| Constructor or overload | 3.2.x | 4.0.x | 4.1.x | Choose when |
| --- | --- | --- | --- | --- |
| `VaultTemplate(VaultEndpoint, ClientAuthentication)` | Yes | Yes | Yes | Quick setup with auth, no custom session lifecycle required |
| `VaultTemplate(VaultEndpoint)` | Yes | Yes | Yes | Routing through a Vault Agent/proxy that **already handles authentication**, no client token header needed |
| `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory, SessionManager)` | Yes | Yes | Deprecated since 4.1 | Need explicit HTTP factory + session on older branches |
| `VaultTemplate(VaultEndpointProvider, ClientHttpRequestFactory, SessionManager)` | Yes | Yes | Deprecated since 4.1 | Legacy infrastructure using an endpoint provider |
| `VaultTemplate(RestTemplateBuilder, SessionManager)` | Yes | Yes | Deprecated since 4.1 | RestTemplate-style HTTP builder in existing code |
| `VaultTemplate(RestClientBuilder, SessionManager)` | Not available | Yes | Yes | Migrating to `RestClient`-based builder, especially on 4.0 |
| `VaultTemplate(VaultClient, ClientAuthentication)` | Not available | Not available | Yes, from 4.1 | Simple creation with the new `VaultClient` and auth |
| `VaultTemplate(VaultClient, SessionManager)` | Not available | Not available | Yes, from 4.1 | Controlling HTTP client and token lifecycle on the new API |
| `VaultTemplate(VaultClient)` | Not available | Not available | Yes, from 4.1 | Vault Agent/proxy or cases without a session token |

Two details to remember:

- **`RestClientBuilder` is not `VaultClient`.** The former was added in Spring Vault **4.0**; the latter is the new API in **4.1**. Do not copy `VaultClient` imports into a project still on 4.0.
- **Deprecated does not mean removed.** Many legacy constructors still compile in 4.1, but new code should prefer `VaultClient`, especially when customizing TLS, timeouts, or the HTTP client. When upgrading major versions, check the Javadoc and build against your actual branch.

### Quick Selection by Need

| Need | Recommended initialization |
| --- | --- |
| Minimal Java lab with a demo token | `new VaultTemplate(endpoint, authentication)` |
| Spring Boot already extending `AbstractVaultConfiguration` | Inject the existing `VaultTemplate` |
| Spring Vault 3.2 needing custom factory + session | `new VaultTemplate(endpoint, factory, sessionManager)` |
| Spring Vault 4.0 wanting HTTP RestClient | `new VaultTemplate(restClientBuilder, sessionManager)` |
| Spring Vault 4.1 or later, new code | `new VaultTemplate(vaultClient, authentication)` or `(vaultClient, sessionManager)` |
| Vault Agent injection/proxy, client sends no token | Constructor without authentication, **only when the proxy is properly configured** |

## 3. Before Writing Code: Check the Actual Version

Identical class names do not guarantee identical overloads. If your IDE shows `Cannot resolve constructor` or cannot import `VaultClient`, do not blindly swap constructors from an online snippet; first verify:

1. The `org.springframework.vault:spring-vault-core` artifact and its **actual resolved version**, including BOM/dependency management effects.
2. The Spring Framework/Boot version compatible with that Spring Vault version.
3. The parameter types you are passing: `ClientAuthentication` differs from `SessionManager`; `RestClientBuilder` differs from `RestTemplateBuilder`; `VaultClient` exists only from 4.1.
4. Whether any starters/integrations are already auto-registering `VaultTemplate`.

Example dependency in `pom.xml`:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This snippet is **only complete if the project already manages a compatible version** via a BOM or `dependencyManagement`. If not, specify an explicit version. Do not pull the latest Spring Vault into a project locked to an older Spring Framework and try to patch imports just to get it compiling.

If using Maven, you can inspect the resolved dependency (reference command to run in the learner's project):

~~~bash
mvn dependency:tree -Dincludes=org.springframework.vault:spring-vault-core
~~~

With Gradle, you can inspect the appropriate dependency configuration, for example:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath
~~~

These commands are for inspecting your environment. The hands-on part of this lesson does not require rebuilding the entire documentation repository.

## 4. Cross-Version Baseline: Endpoint + ClientAuthentication

This is the clearest starting example for a Spring Boot application that declares its own bean. The `VaultTemplate(VaultEndpoint, ClientAuthentication)` constructor exists across **3.2, 4.0, and 4.1**.

Create `VaultConfig.java`:

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class VaultConfig {

    @Bean
    VaultTemplate vaultTemplate(
            @Value("${VAULT_ADDR}") String address,
            @Value("${VAULT_TOKEN}") String token) {

        URI uri = URI.create(address);
        if (!"http".equalsIgnoreCase(uri.getScheme())
                && !"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("VAULT_ADDR must use http(s)");
        }
        if (uri.getHost() == null
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || (uri.getRawPath() != null
                    && !uri.getRawPath().isEmpty()
                    && !"/".equals(uri.getRawPath()))) {
            throw new IllegalArgumentException(
                    "VAULT_ADDR must be a Vault base URL");
        }
        if (token.isBlank()) {
            throw new IllegalArgumentException("VAULT_TOKEN must not be blank");
        }

        VaultEndpoint endpoint = VaultEndpoint.from(uri);
        ClientAuthentication authentication =
                new TokenAuthentication(token);

        return new VaultTemplate(endpoint, authentication);
    }
}
~~~

**Why is this constructor good to start with?** It takes the exact two pieces of information needed: the server and how to obtain/supply a token. Standard operations will send requests to the endpoint using the token provided by Spring Vault.

In typical release branches, the `(VaultEndpoint, ClientAuthentication)` overload uses a **simple** session mechanism: a token is obtained and reused, not a setup designed to automatically renew/revoke every token. Do not assume full token lifecycle management exists just because the code runs.

### Using Environment Variables Safely

In the terminal running the local application (Bash):

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token
~~~

Or PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
~~~

The token in the example is strictly for local dev Vault. **Never put real tokens in repositories, logs, traces, or HTTP responses.** In staging/production, use HTTPS with a trusted CA, workload-based authentication (Kubernetes/AppRole/cloud identity), and proper token/session management policies.

**Note:** `VaultEndpoint.from(uri)` builds an endpoint from a URI; it does not verify that the Vault server exists, that the certificate is trusted, or that the token is authorized to read. An actual request is needed to verify the rest.

## 5. Spring Vault 3.2: Passing SessionManager and ClientHttpRequestFactory

When you need control over **HTTP timeouts, TLS, or token lifecycle** in the 3.2.x branch, choose the overload:

~~~java
VaultTemplate(
    VaultEndpoint vaultEndpoint,
    ClientHttpRequestFactory clientHttpRequestFactory,
    SessionManager sessionManager)
~~~

The example below is a **complete replacement** for the `vaultTemplate(...)` bean in section 4; do not declare both in the same Spring Context.

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class Vault32Config {

    @Bean
    VaultTemplate vaultTemplate(
            @Value("${VAULT_ADDR}") String address,
            @Value("${VAULT_TOKEN}") String token) {

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create(address));

        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(3_000);
        factory.setReadTimeout(5_000);

        ClientAuthentication authentication =
                new TokenAuthentication(token);
        SessionManager sessionManager =
                new SimpleSessionManager(authentication);

        return new VaultTemplate(endpoint, factory, sessionManager);
    }
}
~~~

Here:

- `ClientHttpRequestFactory` configures how HTTP requests are executed; the example sets 3 seconds for connect timeout and 5 seconds for read timeout. **Those are illustrative values**, not recommended SLOs for every workload.
- `SessionManager` manages the token used by requests. `SimpleSessionManager` does not schedule renewals or revocations.
- When long-lived session lifecycle management is needed, use `LifecycleAwareSessionManager` with an appropriate scheduler and HTTP client, or rely on `AbstractVaultConfiguration`'s standard setup.
- `SimpleClientHttpRequestFactory` works for simple labs; mTLS, proxies, custom trust stores, or connection pooling require an HTTP client factory compatible with that infrastructure.

**Do not use the `(endpoint, requestFactory)` overload instead of `(endpoint, requestFactory, sessionManager)` if the application must send a token from Java itself.** Overloads without authentication/session are designed for flows where a Vault Agent/proxy handles authentication.

### How Does It Differ from RestTemplateBuilder?

Spring Vault 3.2 also has the constructor:

~~~java
VaultTemplate(
    RestTemplateBuilder restTemplateBuilder,
    SessionManager sessionManager)
~~~

In existing code that uses an HTTP builder, this overload remains valid in 3.2 and 4.0. In Spring Vault 4.1, however, it is **deprecated**; for new code, consider `VaultClient`. Do not confuse `org.springframework.vault.client.RestTemplateBuilder` with a Spring Boot builder just because they share a similar name.

## 6. Spring Vault 4.0: RestClientBuilder Arrives

In the **4.0.x** branch, Spring Vault introduces `org.springframework.vault.client.RestClientBuilder`. It builds an HTTP client using Spring's `RestClient` API, and `VaultTemplate` provides an overload accepting this builder along with `SessionManager`.

Alternative example replacing the bean in section 4 (only use when dependencies are on 4.0+):

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.RestClientBuilder;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class Vault40Config {

    @Bean
    VaultTemplate vaultTemplate(
            @Value("${VAULT_ADDR}") String address,
            @Value("${VAULT_TOKEN}") String token) {

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create(address));

        RestClientBuilder builder = RestClientBuilder.builder()
                .endpoint(endpoint);

        SimpleSessionManager sessionManager =
                new SimpleSessionManager(
                        new TokenAuthentication(token));

        return new VaultTemplate(builder, sessionManager);
    }
}
~~~

`RestClientBuilder` is Spring Vault's HTTP builder; `VaultClient` does not exist yet in 4.0, so **do not import `org.springframework.vault.client.VaultClient` in a 4.0 project**.

Both `new VaultTemplate(builder)` and `new VaultTemplate(builder, sessionManager)` exist starting in 4.0, yet only the second overload includes a session manager to attach the application's Vault token. Without a session manager, Spring Vault does not automatically inject the application's token.

In 4.1, `RestClientBuilder` still exists, though the newer architecture introduces `VaultClient`. Keeping the older builder during migration can make sense; new code should prefer the 4.1 design in the next section.

## 7. Spring Vault 4.1: Prefer Constructors Based on VaultClient

Starting in **Spring Vault 4.1**, `org.springframework.vault.client.VaultClient` provides a Vault-specific HTTP API. It resolves relative paths against `VaultEndpoint` and establishes a cleaner boundary between Vault operations and general HTTP configuration.

Key constructors:

~~~java
new VaultTemplate(vaultClient);
new VaultTemplate(vaultClient, clientAuthentication);
new VaultTemplate(vaultClient, sessionManager);
~~~

Specifically:
- `(VaultClient)` does not automatically attach credentials; use when authentication is handled by a proxy/agent.
- `(VaultClient, ClientAuthentication)` suits quick instantiation with a specific auth provider.
- `(VaultClient, SessionManager)` lets you reuse a configured session manager, especially for long-running workloads.

### 7.1. Minimal 4.1 Example

Create `Vault41Config.java`, replacing one of the configuration examples from earlier sections:

~~~java
package com.example.vault;

import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class Vault41Config {

    @Bean
    VaultTemplate vaultTemplate(
            @Value("${VAULT_ADDR}") String address,
            @Value("${VAULT_TOKEN}") String token) {

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create(address));
        VaultClient client = VaultClient.create(endpoint);

        ClientAuthentication authentication =
                new TokenAuthentication(token);

        return new VaultTemplate(client, authentication);
    }
}
~~~

This configuration cleanly separates the **HTTP client** (`VaultClient`) from the **token source** (`ClientAuthentication`). Service code reading KV/Transit/PKI needs no changes when moving from `VaultTemplate(endpoint, authentication)` to `VaultTemplate(client, authentication)`.

### 7.2. 4.1 Example with SessionManager and Custom HTTP Factory

When you need control over connections/TLS/timeouts, use `VaultClient`'s builder:

~~~java
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

// Inside a @Configuration class, keep exactly one VaultTemplate bean:
@Bean
VaultTemplate vaultTemplate(
        VaultEndpoint endpoint,
        ClientHttpRequestFactory requestFactory,
        SessionManager sessionManager) {

    VaultClient client = VaultClient.builder()
            .endpoint(endpoint)
            .requestFactory(requestFactory)
            .build();

    return new VaultTemplate(client, sessionManager);
}
~~~

This snippet **assumes** the three dependencies—`VaultEndpoint`, `ClientHttpRequestFactory`, and `SessionManager`—are already configured as Spring beans. It is an advanced pattern for integrating with systems that have custom HTTP infrastructure, not a standalone runnable file without those beans.

If you only need a demo token, you could substitute `new SimpleSessionManager(new TokenAuthentication(token))`, though replacing a lifecycle-aware manager with a simple manager loses automatic token renewal.

The advantage of `VaultClient.builder()` is configuring the HTTP factory once and passing it to `VaultTemplate`. With Spring Vault 4.1+, constructors such as `(VaultEndpoint, ClientHttpRequestFactory, SessionManager)` are deprecated. When updating new code, only change how the HTTP client is constructed in the configuration layer, keeping the `VaultOperations` business interface stable where appropriate.

### 7.3. Are Old Constructors Disabled Immediately?

No. The 4.1 Javadoc still lists `VaultTemplate(VaultEndpoint, ClientAuthentication)` and other legacy constructors. Several overloads using `ClientHttpRequestFactory`, `VaultEndpointProvider`, or `RestTemplateBuilder` are marked `@Deprecated(since="4.1")`. That means they still compile in 4.1 while signaling they will be replaced by the newer API.

Distinguish **non-existent** from **deprecated** when troubleshooting:
- Non-existent: the IDE/Java compiler cannot find the class or constructor in the current version.
- Deprecated: the class/constructor still works and the compiler may emit a warning; plan a migration.
- Runtime error: the constructor compiles, yet endpoint, auth, policy, or TLS may still be wrong.

## 8. Passing Only VaultEndpoint: Meant for Vault Agent/Proxy

The following statement looks concise:

~~~java
VaultEndpoint endpoint =
        VaultEndpoint.from(URI.create("http://127.0.0.1:8200"));

VaultTemplate template = new VaultTemplate(endpoint);
~~~

However, `VaultTemplate(VaultEndpoint)` **does not use `ClientAuthentication`** and does not attach an `X-Vault-Token` header by default. The Javadoc describes it for routing through a **Vault Agent** so the client inherits authentication handled by the agent/proxy.

Therefore, do not use the endpoint-only overload to call a Vault server requiring tokens directly and expect it to "auto-discover" `VAULT_TOKEN` from the environment.

### What Must Be True When Using Vault Agent?

| Requirement | Meaning |
| --- | --- |
| Vault Agent configured with proper auto-auth/proxy | Agent can acquire or inject credentials as designed |
| App points endpoint to the right listener/proxy | Do not confuse the agent address with the direct Vault server |
| Request path inherits expected authentication | Java sends no token itself, yet requests must still be authorized by policy |
| Transport channel is protected | Especially when the agent/proxy is on another host or container |
| Error handling for agent unavailability | Do not treat proxy errors as Vault policy errors |

An application can use an agent to simplify credential handling, yet still must manage security boundaries, policies, and operational errors. Simply having a Vault Agent nearby does not make an authless constructor magically work.

## 9. SessionManager and Token Lifecycle When Choosing a Constructor

One of the biggest practical differences between overloads **with `ClientAuthentication`** and **with `SessionManager`** is control over token lifecycle.

| Configuration | Sends token with requests? | Auto-renews token? | Notes |
| --- | --- | --- | --- |
| `new VaultTemplate(endpoint, authentication)` | Yes | Should not assume lifecycle renewal | Suitable for labs / simple initialization |
| `new VaultTemplate(client, authentication)` (4.1+) | Yes | Should not assume lifecycle renewal | Suitable for new code with simple auth |
| `new VaultTemplate(endpoint, factory, manager)` (3.2/4.0) | Per manager | Per manager implementation | Intentional use of manager |
| `new VaultTemplate(client, manager)` (4.1+) | Per manager | Per manager implementation | Decouples transport from lifecycle |
| `AbstractVaultConfiguration` default | Yes | Can manage renewal via `LifecycleAwareSessionManager` when token allows | Suitable for Spring Context needing lifecycle |
| Constructor without auth/session | Does not attach token | No | Only when proxy/agent handles auth |

### SimpleSessionManager and LifecycleAwareSessionManager

`SimpleSessionManager` obtains a token via `ClientAuthentication` and reuses it without scheduling renewals or revocations. `LifecycleAwareSessionManager` can manage renewal according to TTL, permissions, and token renewability; it requires a scheduler and proper configuration.

Even with a lifecycle-aware manager, **non-renewable, revoked, or max-TTL-exhausted tokens** cannot be renewed. For long-running workloads, use an auth method capable of issuing new tokens (Kubernetes, AppRole, or matching cloud identity) and design corresponding session/credential rotation.

**Distinguish tokens from leases:** reading a static KV secret does not create a new lease per request, whereas dynamic database credentials or certain resources carry their own leases. `SessionManager` governs the session token, while `SecretLeaseContainer` or dedicated logic manages dynamic secret leases. Choosing the right constructor does not solve the application's entire lease management problem.

### Who Owns the Manager's Lifecycle?

When instantiating a `SessionManager` directly inside a `@Bean` method body and passing it to the template, there may be no standalone `SessionManager` bean for Spring to manage end-to-end. For managers involving schedulers, renewals, and teardown, expose/configure the bean properly or use `AbstractVaultConfiguration` so the framework manages it.

At the same time, do not manually create extra manager/lifecycle instances when `AbstractVaultConfiguration` already provides that infrastructure. Avoid having multiple schedulers/sessions racing to renew the same token in inconsistent states.

## 10. Practice: Verifying Every Constructor Against KV v2

An easy-to-observe verification technique is to use **the exact same secret-reading service** and swap only **one** configuration class (`VaultConfig`, `Vault32Config`, `Vault40Config`, or `Vault41Config`) matching your dependency version. Business code stays unchanged.

### 10.1. Creating a Vault Dev Secret

First terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

Second terminal, after setting `VAULT_ADDR` and `VAULT_TOKEN`:

~~~bash
vault kv put secret/demo/app username=demo_user password=demo_password
vault kv get secret/demo/app
~~~

This example assumes `secret` is a KV v2 mount (which a Vault dev server typically has). Check with `vault secrets list -detailed` if your lab setup differs. Dev root tokens and local HTTP **must never be used in production**.

### 10.2. Service Depending Only on VaultOperations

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

    public boolean secretHasExpectedFields() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> fields =
                response == null ? null : response.getData();

        return fields != null
                && fields.get("username") instanceof String user
                && !user.isBlank()
                && fields.get("password") instanceof String password
                && !password.isBlank();
    }
}
~~~

Injecting via the `VaultOperations` interface decouples the service from how the constructor was chosen. `VaultTemplate` implements this interface, so Spring injects it cleanly as long as there is a single matching bean.

Inside a `@SpringBootApplication` class, you can add:

~~~java
@Bean
CommandLineRunner verifyVault(DemoSecretReader reader) {
    return args -> {
        if (!reader.secretHasExpectedFields()) {
            throw new IllegalStateException(
                    "KV v2 secret does not contain expected data");
        }
        System.out.println("Successfully read KV v2 secret via VaultTemplate");
    };
}
~~~

This method requires importing `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`. Print only status—**never print password, username, token, or the full response**.

### 10.3. Why Must KV v2 Use the Matching API?

With mount `secret` and secret path `demo/app`, the Java call is:

~~~java
vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
     .get("demo/app");
~~~

Corresponding HTTP request:

~~~text
GET /v1/secret/data/demo/app
~~~

`get("demo/app")` takes the **relative path inside the mount**; do not pass `data/demo/app`. Minimum Vault read policy:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

When a read returns 403, do not immediately blame or swap the constructor. Verify the actual identity, the policy on the KV v2 path, and the token's state. If it returns 404/null, check the mount/path/engine version. If it times out or has TLS errors, check the endpoint and HTTP client.

## 11. Customizing the HTTP Client and TLS by Version

If the application is deployed in staging/production, the simple constructor only works if the default HTTP client meets all requirements. In practice, you often need a TLS trust store, hostname verification, timeouts, proxies, failover behavior, and telemetry.

| Aspect | 3.2.x | 4.0.x | 4.1.x |
| --- | --- | --- | --- |
| Common HTTP customization points | `ClientHttpRequestFactory`, `RestTemplateBuilder` | `RestClientBuilder`, `ClientHttpRequestFactory` | `VaultClient.builder()`, `ClientHttpRequestFactory`, `configureRestClient(...)` |
| Supplying session to template | Overloads accepting `SessionManager` | Overloads accepting `SessionManager` | `VaultTemplate(VaultClient, SessionManager)` |
| Recommended direction | Per supported APIs | Prefer `RestClient` builder | Prefer `VaultClient`; address deprecations on old APIs |
| TLS responsibility | JVM/HTTP client | JVM/HTTP client | JVM/HTTP client |

**Never disable TLS verification** to make an example pass. With HTTPS, the certificate chain and `VAULT_ADDR` hostname must align with your CA/trust store and actual DNS. Use `http://127.0.0.1:8200` strictly for isolated local labs.

Remember that `VaultClient` in 4.1 accepts a custom `ClientHttpRequestFactory`, yet **does not automatically set up an enterprise trust store**. You must configure the factory properly for your HTTP stack. When using workload auth, the component performing login may also need a tailored HTTP client; verify configuration for both the login path and KV calls.

## 12. Common Errors When Upgrading or Choosing a Constructor

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Cannot resolve symbol VaultClient` | `spring-vault-core` is still on 3.2 or 4.0 | Use available overloads; only import `VaultClient` on 4.1+ |
| `Cannot resolve symbol RestClientBuilder` | Project is pre-4.0 or wrong package imported | Use `RestTemplateBuilder`/endpoint per version; check Javadoc |
| `No suitable constructor` | Passing `ClientAuthentication` to an overload expecting `SessionManager`, or wrong builder type | Match exact signature and parameter types |
| `deprecated` warning after upgrading to 4.1 | Using old factory/`RestTemplateBuilder` overloads | Plan migration to `VaultClient`; verify behavior before deleting code |
| `NoSuchMethodError` at runtime | Compile-time and runtime library version mismatch | Inspect dependency tree, BOM, and packaged artifact |
| `NoSuchBeanDefinitionException` for `VaultTemplate` | Configuration class not scanned/imported | Ensure the `@Configuration` bean is loaded |
| `NoUniqueBeanDefinitionException` | Multiple `VaultTemplate` beans from manual config, Spring Cloud Vault, or `AbstractVaultConfiguration` | Pick one configuration style or use explicit bean names/qualifiers |
| `VaultTemplate(endpoint)` gets 403 | Endpoint only, no auth/session, and Agent did not inject a token | Configure Agent/proxy or use an authenticated constructor |
| Startup/read fails with 401/403 | Token invalid, TTL expired, or missing policy | Check identity and policies without printing tokens |
| HTTP timeout / PKIX | Wrong DNS, port, TLS/trust, or HTTP factory | Check from inside the actual container/pod and verify TLS config |
| KV v2 read returns empty/404 | Wrong mount/path or using `KV_1` API | Use `KeyValueBackend.KV_2` and the right relative path |
| Reads succeed initially then fail | Token/session not renewed or token revoked | Use proper workload auth/session manager; check TTL |
| Vault HA switches nodes and app fails | Endpoint targets a static node or HTTP client/failover misconfigured | Use a stable endpoint and tune networking and bounded retries |

**A constructor compile error is an API/version issue; a 403 is an identity/policy issue; a timeout is typically a network or HTTP client issue.** Isolating the right layer prevents unnecessary edits to unrelated components.

## 13. Integration Testing and Observability

For `VaultTemplate`, unit tests that only mock the service are not enough to prove the constructor, authentication, and HTTP client integrate properly. Use a Vault dev/test instance or Testcontainers when your project setup allows.

Valuable checks:

1. **Spring Context:** exactly one `VaultTemplate`/`VaultOperations` bean is injected as expected.
2. **Version compatibility:** 3.2 code has no dependency on `VaultClient`, 4.0 code uses `RestClientBuilder`, and 4.1 code builds `VaultClient`; the compiler reports no signature mismatches.
3. **Connectivity & auth:** right endpoint, authorized token/role, and successful KV v2 secret read.
4. **KV v2 insufficient permissions:** a token lacking `read` on `secret/data/demo/app` produces an observable permission error rather than returning a fake secret.
5. **Wrong KV path:** returns missing/404 as expected; not conflated with an invalid token.
6. **TLS/network errors:** verify timeouts and proper certificate validation without disabling TLS checks.
7. **Token lifecycle:** for long-running services, test short TTL/renewability to evaluate the manager. Never use a non-expiring dev root token as proof of auto-renewal.
8. **4.1 migration:** swap the old constructor for `VaultClient` and confirm operations/policies/TLS behave identically.
9. **Shutdown:** Spring Context cleans up the session manager and HTTP resources per the designed lifecycle.
10. **Observability:** track latency, HTTP 4xx/5xx groups, auth/renewal failures, and TLS errors without recording credentials.

Never log Vault tokens, database passwords, Transit key material, PKI private keys, or KV secrets into metric labels or traces. Record only operation status, sanitized error categories, and latency metrics.

## 14. Practice Questions

1. Why is `VaultTemplate(VaultEndpoint)` not equivalent to `VaultTemplate(VaultEndpoint, ClientAuthentication)`?
2. With Spring Vault 3.2, what extra parameters must be passed if you want control over the HTTP factory and session manager?
3. In which release branch did `RestClientBuilder` appear, and in which did `VaultClient` appear?
4. Which constructors are marked deprecated in 4.1, and what is the replacement path?
5. When using `new VaultTemplate(vaultClient, sessionManager)`, who is responsible for managing the token lifecycle?
6. If a service already extends `AbstractVaultConfiguration`, why do you usually not need to declare another `@Bean VaultTemplate`?
7. For the same KV v2 service, what changes when migrating configuration from 3.2 to 4.1, and do you need to rewrite `opsForKeyValue(...)`?
8. If the IDE reports `VaultClient` does not exist, what check should you perform before rewriting code?
9. Does reading once with a root token prove session renewal or lease management works?
10. Why does a 403 response not automatically prove the wrong constructor was chosen?

**Expected outcome:** you can distinguish constructors compatible with **Spring Vault 3.2, 4.0, and 4.1**, instantiate `VaultTemplate` with an endpoint and authentication, know when to supply a `SessionManager`/HTTP factory or migrate to `VaultClient`, and keep the `VaultOperations` API stable across KV, Transit, and PKI logic. This provides the foundation for workload authentication, authorization, token/lease management, error handling, observability, and integration testing in SPRING_VAULT.

### Official References

- [Spring Vault 3.2: Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/3.2/vault/imperative-template.html)
- [Spring Vault 3.2: Javadoc VaultTemplate](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault 4.0: Javadoc VaultTemplate](https://docs.spring.io/spring-vault/reference/4.0/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault 4.1: Javadoc VaultTemplate](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault 4.1: Javadoc VaultClient](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/client/VaultClient.html)
- [Spring Blog: Evolving Spring Vault — Introducing VaultClient](https://spring.io/blog/2025/12/26/evolving-spring-vault/)
