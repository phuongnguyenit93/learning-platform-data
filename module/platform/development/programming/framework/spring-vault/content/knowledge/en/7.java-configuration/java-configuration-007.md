# Customizing VaultClient on Supported Versions

In the **Java Configuration** chapter of **SPRING_VAULT**, `VaultTemplate` lets Java applications work with HashiCorp Vault via high-level APIs such as KV secrets, Transit encryption, and PKI. When you need fine-grained control over HTTP connections, timeouts, TLS, namespaces, or a Vault API not yet covered by operations interfaces, **`VaultClient`** is the right intermediate layer in Spring Vault versions that support it.

This lesson explains how to configure and customize `VaultClient` in Java, how to wire it into `VaultTemplate` and `ClientAuthentication`/`SessionManager`, and how to extend existing configurations with `VaultClientCustomizer`. Examples use **Spring Vault 4.1 or later**, because `org.springframework.vault.client.VaultClient` and `VaultClientCustomizer` were introduced in **4.1**. If your project is still on 4.0 or 3.x, follow the compatible path in section 3 instead of copying non-existent classes into your code.

The goal is to build a working client, understand its customization points, keep authentication and policies accurate, and verify connectivity with a KV v2 secret without exposing sensitive data.

## 1. Where Does VaultClient Fit in the Architecture?

`VaultClient` is a synchronous HTTP client with a fluent API built on Spring Framework's `RestClient` and tailored with Vault-specific conventions. `ReactiveVaultClient` serves reactive use cases built on `WebClient`; this lesson uses the synchronous client.

~~~mermaid
flowchart LR
    A["VaultEndpoint / VaultEndpointProvider"] --> B["VaultClient<br/>HTTP, TLS, timeout, namespace"]
    C["ClientAuthentication"] --> D["SessionManager"]
    B --> E["VaultTemplate"]
    D --> E
    E --> F["VaultOperations"]
    F --> G["KV / Transit / PKI"]
    B --> H["Fluent HTTP request<br/>APIs without operations"]
~~~

Responsibility comparison:

| Component | Responsible for | Example |
| --- | --- | --- |
| `VaultEndpoint` | Server address | `https://vault.internal:8200` |
| `VaultClient` | Building and sending Vault HTTP requests, converting responses, handling HTTP errors | `client.get().path("sys/health")...` |
| `ClientAuthentication` | Logging in or supplying a Vault token from the workload | `TokenAuthentication`, AppRole, Kubernetes |
| `SessionManager` | Supplying tokens for requests, optionally managing token lifecycle per implementation | `SimpleSessionManager`, `LifecycleAwareSessionManager` |
| `VaultTemplate` | High-level API integrating sessions and Vault operations | `opsForKeyValue("secret", KV_2)` |
| Vault policy | Granting or denying access by token and path | `read` at `secret/data/orders/app` |

**Key point:** `VaultClient` by itself knows nothing about the `VAULT_TOKEN` environment variable and does not perform login lifecycles on its own. When calling it directly via the fluent API, the application must supply credentials when needed (such as `.token(vaultToken)`). When wrapped in `VaultTemplate(client, authentication)` or `VaultTemplate(client, sessionManager)`, the template coordinates with the authentication/session layer to send tokens.

### Why Use VaultClient Instead of Raw RestClient?

With raw `RestClient`, the application must manage the base URL, `/v1`, HTTP headers, bodies, and Vault-structured responses itself. `VaultClient` provides:

- `get()`, `post()`, `put()`, `delete()`, and fluent `path(...)` to express requests.
- `token(VaultToken)` and `namespace(...)` instead of manually assembling the corresponding headers.
- `retrieve().body()`/`requiredBody()`, `toEntity()`, and `onStatus(...)` for responses.
- A pre-configured endpoint for relative paths, helping prevent requests from being sent to the wrong server.
- HTTP error reporting via `VaultClientResponseException`, carrying status codes and metadata for controlled handling.

Even so, **`VaultTemplate` usually remains the most convenient option for KV v1/v2, Transit, and PKI** because high-level operations avoid manually constructing API paths or unwrapping each engine's payload structure.

## 2. Version Support Matrix

| Feature/API | Spring Vault 3.2.x | Spring Vault 4.0.x | Spring Vault 4.1.x and later |
| --- | --- | --- | --- |
| `VaultTemplate` and `VaultOperations` | Yes | Yes | Yes |
| `RestTemplate` and `RestTemplateBuilder` HTTP base | Yes | Yes | Yes, though many old APIs are deprecated |
| Spring Vault's `RestClientBuilder` | Not available | Yes | Yes |
| Synchronous `VaultClient` | **Not available** | **Not available** | **Yes** |
| `VaultClient.Builder` | Not available | Not available | Yes |
| `VaultClientCustomizer` | Not available | Not available | Yes |
| `ReactiveVaultClient`/matching customizer | Not available | Not available | Yes |
| `VaultTemplate(VaultClient, SessionManager)` constructor | Not available | Not available | Yes |

Similarly named classes **cannot be swapped arbitrarily**. For instance, `org.springframework.vault.client.RestClientBuilder` arrived in 4.0; `org.springframework.vault.client.VaultClient` starts only in 4.1.

In a Maven project, the dependency must match the BOM/Spring Framework:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This XML snippet assumes the version is already managed. If your BOM does not declare `spring-vault-core`, pick a version compatible with your application's Spring Framework/Boot version. To inspect the resolved version:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.vault:spring-vault-core
~~~

With Gradle:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath
~~~

If your IDE reports `Cannot resolve symbol VaultClient`, verify the resolved dependency **before** altering imports or business code.

## 3. What If Your Project Does Not Have VaultClient Yet?

### Spring Vault 3.2.x

Keep `VaultTemplate` and customize HTTP via `ClientHttpRequestFactory`/`RestTemplateBuilder` using the corresponding APIs. For example, `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory, SessionManager)` can be used when custom timeouts, TLS, and a session manager are needed.

### Spring Vault 4.0.x

You can use `RestClientBuilder` and `VaultTemplate(RestClientBuilder, SessionManager)`. However, `RestClientBuilder` **is not `VaultClient.Builder`**; there is no `.defaultNamespace(...)` or fluent `VaultClient.get().path(...)` API prior to 4.1.

### Spring Vault 4.1.x+

Use `VaultClient.create(endpoint)` for quick setups; use `VaultClient.builder()` when configuring HTTP settings and namespaces. For new code, `VaultTemplate(VaultClient, ClientAuthentication)` or `VaultTemplate(VaultClient, SessionManager)` connects the new HTTP configuration to business APIs. Overloads like `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory, SessionManager)` and `RestTemplateBuilder` are deprecated as of 4.1, though not immediately removed.

**Upgrade rule:** upgrade compatible dependencies, compile, verify connection/auth/policy/TLS, and only then refactor HTTP configuration. Never assume swapping a constructor will fix a 403 or an expired token.

## 4. Creating VaultClient: Factories and Builder Options

A simple client:

~~~java
VaultEndpoint endpoint =
        VaultEndpoint.create("vault.internal", 8200);
endpoint.setScheme("https");

VaultClient client = VaultClient.create(endpoint);
~~~

When customization is needed, use the builder:

~~~java
VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .build();
~~~

`VaultClient.Builder` in Spring Vault 4.1+ offers the following customization points:

| Method | When to use | Notes |
| --- | --- | --- |
| `endpoint(VaultEndpoint)` | Fixed endpoint | Must be the Vault base URL, without a secret path |
| `endpoint(VaultEndpointProvider)` | Supplying endpoint from a provider | Suitable for controlled dynamic endpoint designs |
| `requestFactory(ClientHttpRequestFactory)` | Timeouts, proxies, TLS, custom HTTP transport | HTTP factory must be properly configured and resource-managed |
| `defaultNamespace(String)` | Vault Enterprise namespaces | Omit if the server does not use namespaces |
| `defaultHeader(String, String...)` | Shared extra headers | Never hardcode `X-Vault-Token` or sensitive headers |
| `configureRestClient(Consumer<RestClient.Builder>)` | Customizing underlying Spring `RestClient` features | Do not break Vault routing or token headers |
| `uriBuilderFactory(UriBuilderFactory)` | Special URI construction rules | Overrides endpoint shortcut behavior; requires strict control |
| `apply(Consumer<VaultClient.Builder>)` | Applying a reusable group of settings | Avoid applying conflicting customizations |
| `build()` | Builds the final client | Once built, safe to share across threads |

`VaultClient.builder(restClient)` or `builder(restTemplate)` can start from an existing HTTP configuration. Ensure message converters and the base URL fit Vault's JSON/string/byte payloads. Avoid accidentally reusing a `RestClient` meant for another service that carries incompatible interceptors or authentication headers.

### Safety Boundaries for Relative Paths

`VaultClient` is designed to work with **relative paths** when a `VaultEndpoint` is configured. Still, the API provides ways to supply pre-built URIs that could point to absolute URLs. Therefore:

- Always configure `endpoint(...)` when the application targets a known Vault server.
- With `path("secret/data/orders/app")`, pass application-controlled Vault path strings, never raw URLs from user HTTP requests.
- Do not call `VaultClient.create()` without an endpoint just to skip base URL configuration: without an endpoint, callers must supply absolute URLs on every request.
- If you must build custom URIs or accept external path segments, enforce a host/scheme/path allowlist and access checks.

Using a dedicated client lowers the risk of URL mistakes, yet **does not replace input validation, Vault policies, or network controls**.

## 5. Complete Java Example: Customizing HTTP Timeouts and Namespace

Suppose the `orders-api` application needs to read a KV v2 secret at mount `secret`, path `orders/app`. We use **Spring Vault 4.1+** and manually configure three beans: `VaultEndpoint`, `VaultClient`, and `VaultTemplate`.

This is a Spring Boot setup targeting Java 17+. Do not add another `AbstractVaultConfiguration` class in the same context, to avoid duplicate `VaultTemplate` beans.

### 5.1. Lab Environment Variables

Start the Vault dev server in the first terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

Another terminal (Bash):

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token
vault kv put secret/orders/app apiKey=demo-key
vault kv get secret/orders/app
~~~

PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
vault kv put secret/orders/app apiKey=demo-key
~~~

The dev server typically mounts `secret` as KV v2. Verify with `vault secrets list -detailed` if your environment differs. The dev root token and HTTP on `127.0.0.1` are **for practice only**, never for production.

### 5.2. Creating Beans with VaultClient.Builder

Create `OrdersVaultConfig.java`:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Locale;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class OrdersVaultConfig {

    @Bean
    VaultEndpoint vaultEndpoint(
            @Value("${VAULT_ADDR}") String address) {

        URI uri = URI.create(address.trim());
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

        VaultEndpoint endpoint = VaultEndpoint.from(uri);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));
        return endpoint;
    }

    @Bean
    VaultClient vaultClient(
            VaultEndpoint endpoint,
            @Value("${VAULT_NAMESPACE:}") String namespace) {

        // HTTP factory illustrates timeouts; for HTTPS use trusted
        // TLS/CA from the JVM or HTTP stack.
        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(3_000);
        factory.setReadTimeout(5_000);

        VaultClient.Builder builder = VaultClient.builder()
                .endpoint(endpoint)
                .requestFactory(factory)
                .defaultHeader("X-App-Name", "orders-api")
                .configureRestClient(rest ->
                        rest.defaultHeader(
                                "X-Client-Component", "orders-api"));

        // Namespace applies only when Vault Enterprise is configured.
        if (!namespace.isBlank()) {
            builder.defaultNamespace(namespace);
        }

        return builder.build();
    }

    @Bean
    VaultTemplate vaultTemplate(
            VaultClient client,
            @Value("${VAULT_TOKEN}") String token) {

        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "VAULT_TOKEN must not be blank");
        }

        ClientAuthentication auth = new TokenAuthentication(token);
        return new VaultTemplate(client, auth);
    }
}
~~~

**Explanation:**

1. `vaultEndpoint(...)` accepts only a **base URL**, not `/v1/secret/...`. Validating URI structure catches typos early but does not prove TLS or permissions are right.
2. `vaultClient(...)` configures a factory with explicit timeouts rather than relying on system defaults. `3_000` and `5_000` are illustrative millisecond values; choose real values based on latency, SLAs, and retry strategy.
3. `defaultHeader(...)` illustrates non-sensitive application headers. If your infrastructure does not use these optional headers, remove both. **Never set `defaultHeader("X-Vault-Token", token)`** because tokens must be managed properly by session/request lifecycle.
4. `configureRestClient(...)` lets you tweak the `RestClient.Builder` underneath `VaultClient`. If you add multiple HTTP customizations, keep them in one place and verify interceptor effects.
5. `defaultNamespace(...)` is added only when `VAULT_NAMESPACE` has a value. A namespace is a Vault-supported header in the target environment; never bake the namespace into secret paths yourself.
6. `VaultTemplate(client, auth)` connects the configured HTTP client with the token source. To manage tokens in long-running workloads, use the overload taking `SessionManager` instead of `ClientAuthentication`.

**Transport security:** `SimpleClientHttpRequestFactory` here only demonstrates timeouts. In production, use `https://...`, a trusted CA/trust store, hostname verification, and an HTTP factory suited for TLS/mTLS/proxies if needed. Changing the scheme to HTTPS without configuring trust does not guarantee a working connection.

### 5.3. If You Want to Use a Managed SessionManager

When the Spring Context already holds a properly configured `SessionManager` bean, you can replace the `vaultTemplate(...)` method above with:

~~~java
@Bean
VaultTemplate vaultTemplate(
        VaultClient client,
        SessionManager sessionManager) {
    return new VaultTemplate(client, sessionManager);
}
~~~

Requires importing `org.springframework.vault.authentication.SessionManager`. This is an **alternative**; do not define two `VaultTemplate` beans side by side. A `LifecycleAwareSessionManager` with a `TaskScheduler` can manage token renewal when Vault and the auth method permit it. Wire the session manager and scheduler into Spring's lifecycle properly; do not instantiate a manager with background tasks in a local variable and abandon it on shutdown.

## 6. Verifying with VaultTemplate: Reading a KV v2 Secret

Create `OrdersSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;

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

    public boolean hasApiKey() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/app");

        Map<String, Object> fields =
                response == null ? null : response.getData();

        return fields != null
                && fields.get("apiKey") instanceof String key
                && !key.isBlank();
    }
}
~~~

The business service only knows `VaultOperations`, so it is insulated from how `VaultClient.Builder` was customized. Spring injects `VaultTemplate` through the interface. When reading KV v2:

- `secret` is the **mount**.
- `orders/app` is the **relative secret path**.
- Spring Vault translates this into `GET /v1/secret/data/orders/app`.
- `response.getData()` in `VaultKeyValueOperations` gives access to the unwrapped logical fields.

A read-only HCL policy:

~~~hcl
path "secret/data/orders/app" {
  capabilities = ["read"]
}
~~~

The actual policy must be attached to the application's identity/token. A valid token missing `read` on the KV v2 path will still return 403.

In the Spring Boot application class, you can add a startup check method:

~~~java
@Bean
CommandLineRunner verifyVault(OrdersSecretReader reader) {
    return args -> {
        if (!reader.hasApiKey()) {
            throw new IllegalStateException(
                    "No valid apiKey found at secret/orders/app");
        }
        System.out.println("VaultTemplate read KV v2 secret successfully");
    };
}
~~~

This snippet sits inside the `@SpringBootApplication` class and requires importing `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`. Never log tokens, `apiKey`, or `VaultResponse`. One successful read at startup does not prove the token will remain valid forever or that Vault HA failover is handled.

## 7. Calling VaultClient Directly: When and How?

`VaultClient` is useful when sending requests to a Vault API that lacks a corresponding high-level abstraction. When calling directly, the application must know the **exact API path**, how to decode the response, and how to pass the token.

Example reading the same KV v2 secret with the fluent API:

~~~java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.support.VaultResponse;

VaultResponse rawResponse = client.get()
        .path("secret/data/orders/app")
        .token(VaultToken.of(token))
        .retrieve()
        .requiredBody();
~~~

Here `client` is a 4.1+ `VaultClient` configured with `endpoint`; `token` is a validly issued credential string for the request. `.token(...)` attaches the token to this request, yet **is not an automatic token renewal mechanism**. Never construct tokens from hardcoded constant strings in production code.

### KV v2 Returns an Extra Data Wrapper

When using `VaultTemplate.opsForKeyValue(..., KV_2)`, the library unwraps the KV v2 structure so services can read fields easily. When calling HTTP directly via `VaultClient`, the logical JSON typically looks like:

~~~json
{
  "data": {
    "data": {
      "apiKey": "demo-key"
    },
    "metadata": {
      "version": 1
    }
  }
}
~~~

This is a simplified structure for illustration: real Vault responses include extra metadata, timestamps, and other fields. `rawResponse.getData()` holds KV v2's `data`/`metadata` layer; you cannot read `rawResponse.getData().get("apiKey")` directly as a secret field. For routine KV reads, `VaultKeyValueOperations` is much easier to maintain.

### Does Calling retrieve() Alone Send the HTTP Request?

No. `retrieve()` returns a `ResponseSpec`; the request executes when you invoke a terminal method such as `requiredBody()`, `body(...)`, or `toBodilessEntity()`. Omitting the terminal method means the request will not run as expected.

You can retrieve status/headers with `retrieve().toEntity()`, or map errors with `retrieve().onStatus(...)`. Avoid printing full response bodies/headers, as certain headers or values may contain sensitive data.

## 8. Using VaultClientCustomizer in AbstractVaultConfiguration

If the application already configures Vault via `AbstractVaultConfiguration`, **there is no need to manually create `@Bean VaultClient` and `@Bean VaultTemplate`**. Starting in Spring Vault **4.1**, the base configuration provides `vaultClient()` and `vaultTemplate()`; `VaultClientCustomizer` is a callback applied by the framework to `VaultClient.Builder` when building the client. This is a convenient extension point to tweak HTTP settings/headers without overriding the entire bean creation flow.

Suppose you already have `AppVaultConfiguration extends AbstractVaultConfiguration` with the two required methods `vaultEndpoint()` and `clientAuthentication()`. You can add a separate configuration class:

~~~java
package com.example.vault;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.VaultClientCustomizer;

@Configuration(proxyBeanMethods = false)
public class VaultClientCustomization {

    @Bean
    VaultClientCustomizer vaultClientCustomizer() {
        return builder -> builder
                .defaultHeader("X-App-Name", "orders-api")
                .configureRestClient(rest ->
                        rest.defaultHeader(
                                "X-Client-Component", "orders-api"));
    }
}
~~~

When Spring Vault **builds the client through infrastructure that supports customizers**, this bean is applied. Ensure `VaultClientCustomization` is covered by component scanning or explicitly `@Import`ed.

**Distinguishing two ways:**

| How the client is built | Is the customizer automatically applied? |
| --- | --- |
| `AbstractVaultConfiguration.vaultClient()` in Spring Vault 4.1 | Yes, when `VaultClientCustomizer` beans are discovered |
| A Spring Cloud Vault integration supporting the customizer | Check integration support and exact version |
| `VaultClient.builder().build()` called manually by the application | **Does not auto-scan customizer beans**; caller must invoke the customizer or apply the logic directly |

You can apply a customizer manually to a builder if you genuinely want to share it:

~~~java
VaultClient.Builder builder = VaultClient.builder().endpoint(endpoint);
customizer.customize(builder);
VaultClient client = builder.build();
~~~

Here `customizer` is an injected `VaultClientCustomizer` instance in the configuration; this is an illustrative snippet, not a standalone complete bean.

Do not use both an overridden `vaultClient()` and a customizer bean to set conflicting values. If your system already uses `AbstractVaultConfiguration`, prefer a customizer to keep the default `SessionManager` and `VaultTemplate` consistent.

### Why Is RestClientCustomizer Not the Same as VaultClientCustomizer?

`RestClientCustomizer` hooks into the HTTP-layer `RestClient.Builder`; `VaultClientCustomizer` hooks directly into Vault's client builder, allowing it to configure endpoints, namespaces, default headers, or request factories. Starting in 4.1, Spring recommends migrating Vault-specific customizations from `RestTemplateCustomizer` to `VaultClientCustomizer`; general HTTP adjustments can go through `RestClientCustomizer` or `configureRestClient(...)`.

Do not assume a `RestClientCustomizer` defined for another application HTTP client will automatically apply to `VaultClient` unless the infrastructure registers it.

## 9. Namespaces and Headers: Intentional Configuration

In Vault Enterprise, namespaces define administrative boundaries for Vault resources. Two common ways to set them:

~~~java
// Default for every request from this client:
VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .defaultNamespace("team-a")
        .build();
~~~

Or per request:

~~~java
VaultResponse response = client.get()
        .path("sys/health")
        .namespace("team-a")
        .retrieve()
        .requiredBody();
~~~

Both snippets are illustrative for setups using Vault namespaces; verify the `sys/health` path and permissions per environment. In systems without namespaces, do not set this header.

**Do not conflate namespaces with KV paths:** a namespace is request context (usually sent via header); the `secret` mount and `orders/app` path live inside the selected namespace. If 404 appears after adding a namespace, inspect the namespace, auth role, mount, and policy together.

Do not put tokens in the default headers of a shared client. Tokens have TTLs, can rotate, and each workload has its own identity. With `VaultTemplate`, delegate this to `ClientAuthentication`/`SessionManager`; when calling directly, use `token(VaultToken)` per request.

Non-sensitive application identification headers can aid operational tracing, though default headers should stay minimal and consistent; never allow untrusted user input to override auth/namespace headers.

## 10. HTTP Client, TLS, and Endpoints in Production Environments

Common customizations involve `ClientHttpRequestFactory` or `RestClient.Builder`:

| Need | Customization point | Practical verification |
| --- | --- | --- |
| Connection takes too long | `requestFactory(...)` and connect timeout | Timeout triggers when DNS/network/Vault stalls |
| Response read takes too long | HTTP stack read/response timeout | Prevents business threads from hanging indefinitely |
| Internal CA or mTLS | Factory/SSL context/trust store | Certificate trusted and hostname matches SAN |
| Proxy or load balancer | HTTP factory and `endpoint(...)` | Requests actually reach the intended environment's Vault |
| Vault HA and failover | `VaultEndpointProvider`, stable DNS/service/LB | Never hardcode the active node's IP |
| Business headers | `defaultHeader(...)`/`configureRestClient(...)` | Never write credentials or unnecessary headers |
| Namespace | `defaultNamespace(...)` or `namespace(...)` | Role/policy/mount align with the namespace |
| URI encoding | `uriBuilderFactory(...)` | Must not produce URLs escaping the Vault endpoint |

In staging/production, use HTTPS and a trusted CA; **never disable TLS validation to fix certificate errors**. `VaultEndpoint` only describes the connection target; it does not load a CA or provide a client private key.

Bind Vault URLs from the deployment environment (such as `VAULT_ADDR`) and use stable DNS/Service/LB names. Inside Docker/Kubernetes, `127.0.0.1` usually refers to the current container/pod; it will not reach Vault on another host or service.

If you need to swap clients at runtime, `client.mutate()` returns a builder initialized from the current configuration, yet **it does not automatically switch existing beans or in-flight callers to the new instance**. Refresh/redeploy behavior must be designed explicitly, especially regarding token lifecycles and connection resources.

## 11. Handling Errors After Customizing VaultClient

`VaultClient` maps HTTP and I/O failures into Spring Vault's exception hierarchy; 4xx/5xx responses are typically represented by subclasses of `VaultClientResponseException`. Do not assume every error is an HTTP timeout.

| Symptom | Common error layer | How to check |
| --- | --- | --- |
| Cannot import `VaultClient` | Dependency too old | Confirm `spring-vault-core` >= 4.1 and compatible Spring Framework version |
| Missing `VaultClientCustomizer` | Project uses 4.0/3.x or wrong import | Only use the customizer when supported by the version |
| `NoUniqueBeanDefinitionException` | Two configurations creating `VaultClient`/`VaultTemplate` | Choose one configuration source or explicit qualifiers |
| DNS / connection refused / timeout | Endpoint, NetworkPolicy, firewall, Vault listener | Verify connectivity from inside the actual workload |
| `SSLHandshakeException` / PKIX | Trust store, CA, hostname, mTLS | Fix certificates and the HTTP factory |
| HTTP 401/403 | Token/role/policy or auth mount | Verify actual identity and policy at the API path |
| HTTP 404 / empty response | Wrong mount, namespace, path, or KV version | Verify `secret`, `orders/app`, KV v2, and namespace |
| Direct KV read lacks `apiKey` | KV v2 returns nested `data.data` | Use `VaultKeyValueOperations` or unwrap the structure properly |
| Static token expired | No refresh mechanism from credential source | Use workload auth and proper session management |
| Adding `defaultHeader` breaks requests | Bad header or conflicting interceptor | Remove optional headers and inspect client configuration |
| Customizer bean has no effect | Using manual builder without applying callback | Use Spring Vault infrastructure or apply the customizer manually |

Example catching HTTP status errors when using the fluent API:

~~~java
import org.springframework.vault.client.VaultClientResponseException;

try {
    client.get()
            .path("secret/data/orders/app")
            .token(VaultToken.of(token))
            .retrieve()
            .requiredBody();
} catch (VaultClientResponseException ex) {
    int status = ex.getStatusCode().value();

    // Record only error category/status; never log token,
    // error body, or secret data.
    throw new IllegalStateException(
            "Vault request failed with HTTP " + status, ex);
}
~~~

This snippet assumes `client`, `token`, and `VaultToken` are already in scope; it demonstrates exception handling rather than a standalone class. In production, also control logging of causes/stack traces since libraries can embed request or response details in error messages. Never retry 403s or invalid static URIs indefinitely.

## 12. Integration Testing and Observability

To verify a customized `VaultClient` actually works, use a Vault test instance or appropriate Testcontainers setup. Mocking `VaultTemplate` only exercises service logic and does not prove custom headers, TLS, endpoints, or read permissions.

| Test scenario | What to observe |
| --- | --- |
| `VaultClient.builder().endpoint(endpoint)` | Relative paths route to the expected Vault |
| Connect/read timeouts | Requests exceeding limits terminate per HTTP factory config |
| Adding default namespace in Vault Enterprise | Requests are processed in the expected namespace |
| Customizer configured via `AbstractVaultConfiguration` | `VaultClient` bean reflects settings; `VaultTemplate` uses it |
| Manual builder without applying customizer | No changes take effect until the caller applies the callback |
| `VaultTemplate(client, auth)` reading KV v2 | Valid `apiKey` retrieved for right mount/secret path |
| Direct `client.get()` call | Proper request token attached and KV v2 nested response handled |
| Policy missing `read` | Denied cleanly, not turned into a fake empty secret |
| Token hits TTL / revoked | Error captured; lifecycle/session reacts per design |
| Untrusted TLS CA | Handshake fails; TLS validation is not bypassed |
| Vault server unreachable | Bounded timeout/connection failure, does not hang forever |
| Spring Context shutdown | HTTP resources/sessions managed cleanly through lifecycle |

Observability should capture latency, DNS/TLS/timeout errors, HTTP 4xx/5xx counts, authentication, and token renewals. Prefer controlled Vault audit logs during investigations. **Never write tokens, Kubernetes JWTs, AppRole SecretIDs, Transit keys, PKI private keys, or KV secrets into logs, traces, or metric labels**.

Know the limits of each test level: unit tests can verify builder callbacks; integration tests prove credentials, policies, and the Vault HTTP server work together.

## 13. Self-Assessment Questions

1. From which Spring Vault version did `VaultClient` appear? From which version did `RestClientBuilder` appear?
2. How does `VaultClient` differ from `VaultTemplate` in abstraction level and token management?
3. When configuring `VaultClient.builder()`, why must `endpoint(...)` be provided explicitly?
4. What are the differences between `requestFactory(...)`, `defaultNamespace(...)`, and `configureRestClient(...)`?
5. Why should `X-Vault-Token` not be placed in `defaultHeader(...)`?
6. In Spring Vault 4.1, when already using `AbstractVaultConfiguration`, what benefit does a `VaultClientCustomizer` bean provide?
7. If you call `VaultClient.builder().build()` manually, will a customizer callback bean in the ApplicationContext run automatically?
8. Why do `VaultClient.get().path("secret/data/orders/app")` and `VaultTemplate.opsForKeyValue("secret", KV_2).get("orders/app")` read the same secret yet return differently structured data?
9. Does calling `retrieve()` alone execute the HTTP request? What extra step is required?
10. If a request returns HTTP 403, why will increasing timeouts or swapping the TLS factory not fix the policy error?

**Expected outcome:** you can customize `VaultClient` on Spring Vault 4.1+, apply `VaultClientCustomizer` in the right context, build `VaultTemplate` with a clear authentication/session source, and verify KV v2 reads. You also understand the boundaries of 3.x/4.0, static tokens, and the direct HTTP API as you move into Transit encryption, PKI, token/lease lifecycles, error handling, observability, and integration testing in SPRING_VAULT.

### Official Documentation for API Reference

- [Spring Vault 4.1: Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Javadoc: VaultClient](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html)
- [Javadoc: VaultClient.Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.Builder.html)
- [Javadoc: VaultClientCustomizer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientCustomizer.html)
- [Javadoc: AbstractVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [Javadoc: VaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Blog: Evolving Spring Vault — Introducing VaultClient](https://spring.io/blog/2025/12/26/evolving-spring-vault/)
