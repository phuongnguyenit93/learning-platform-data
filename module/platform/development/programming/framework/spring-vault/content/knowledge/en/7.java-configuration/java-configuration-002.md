# AbstractVaultConfiguration and Required Methods

In the **Java Configuration** chapter of **SPRING_VAULT**, after understanding `VaultEndpoint`, `ClientAuthentication`, and `VaultTemplate`, you can use `AbstractVaultConfiguration` to centralize Vault infrastructure initialization into a unified Spring configuration class. This is a good approach when you want explicit control over connection details, login behavior, and workload policies while letting Spring manage the objects that services need to use.

**Goal:** write a class that extends `AbstractVaultConfiguration`, implement the **two required methods** — `vaultEndpoint()` and `clientAuthentication()` — and then inject `VaultTemplate` to read a KV v2 secret. This lesson also distinguishes a minimal token-based setup on a developer machine from workload-based authentication, token/lease lifecycles, and extensibility toward Transit encryption and PKI.

## 1. What Problem Does `AbstractVaultConfiguration` Solve?

`AbstractVaultConfiguration` belongs to the `org.springframework.vault.config` package in the `spring-vault-core` library. It is the base class for Spring Vault Java configuration: the application **extends this class** to supply connection information and the authentication mechanism; the base class registers the Spring Vault infrastructure—most importantly `VaultTemplate`—so services can use it via dependency injection.

When configuring completely manually, you typically define multiple beans for the endpoint, authentication, and template. With `AbstractVaultConfiguration`, the application focuses on two mandatory decisions:

1. **Where is Vault?** The `vaultEndpoint()` method returns the Vault server address.
2. **How does the application authenticate?** The `clientAuthentication()` method returns the login strategy or token provider.

Conceptual dependency flow:

~~~mermaid
flowchart TD
    A["AppVaultConfiguration<br/>extends AbstractVaultConfiguration"] --> B["vaultEndpoint(): VaultEndpoint"]
    A --> C["clientAuthentication(): ClientAuthentication"]
    A --> D["Infrastructure configured by base class"]
    B --> D
    C --> D
    D --> E["VaultTemplate"]
    E --> F["SecretReader / other services"]
    F --> G["Vault KV / Transit / PKI API"]
~~~

**`VaultTemplate` is the primary touchpoint for the application.** You typically inject this bean into services; do not instantiate `new VaultTemplate(...)` inside each service. KV, Transit, or PKI operations have different APIs and permissions, but all use the configured Vault connection and authentication.

### Comparing the Two Configuration Approaches

| Criterion | Manual bean declarations | Extending `AbstractVaultConfiguration` |
| --- | --- | --- |
| Choosing endpoint | Create a `VaultEndpoint` bean | Override `vaultEndpoint()` |
| Choosing authentication | Create a `ClientAuthentication` bean | Override `clientAuthentication()` |
| Providing `VaultTemplate` | Write `@Bean VaultTemplate` manually | Use the infrastructure provided by the base class |
| When suitable | Need custom bean creation design | Want to configure Spring Vault using the library's standard model |
| Remaining responsibilities | Token, TLS, policy, operations | Still must ensure proper token, TLS, policy, and operations |

Both approaches work. This lesson picks **one approach**—`AbstractVaultConfiguration`—to avoid duplicate `VaultTemplate` registrations.

## 2. The Two Required Methods

The subclass must implement the following methods:

| Method | Return type | Meaning | Example |
| --- | --- | --- | --- |
| `public VaultEndpoint vaultEndpoint()` | `VaultEndpoint` | Vault address (scheme, host, port) | `https://vault.internal:8200` |
| `public ClientAuthentication clientAuthentication()` | `ClientAuthentication` | Strategy to provide authentication credentials | `new TokenAuthentication(token)` |

When implementing them, keep `@Override` on both methods. If you mistype a signature or target the wrong API version, the compiler reports it immediately instead of silently creating a separate method.

### `vaultEndpoint()`

A `VaultEndpoint` answers which host, port, and protocol requests should target. Example endpoint for a development environment:

~~~java
@Override
public VaultEndpoint vaultEndpoint() {
    return VaultEndpoint.create("127.0.0.1", 8200);
}
~~~

This configuration suits a Vault dev server running locally over HTTP. For real deployments, the endpoint should come from environment configuration and use HTTPS. **The endpoint address is not a secret path**: the `secret` mount and `demo/app` path are passed separately when reading KV secrets.

### `clientAuthentication()`

`ClientAuthentication` describes how the application obtains the token used to call Vault. The simplest case is an already-available token:

~~~java
@Override
public ClientAuthentication clientAuthentication() {
    return new TokenAuthentication("dev-only-token");
}
~~~

The snippet above only illustrates the method signature. **Never copy real tokens into code or commit them to Git.** In the complete example below, the token is read from an environment variable.

`TokenAuthentication` uses the supplied token and **does not log in again to generate a new token**. When the token expires or is revoked, subsequent secret reads may fail. For workload-based authentication, you must use an appropriate `ClientAuthentication` such as Kubernetes or AppRole and design corresponding token/session management.

## 3. Sample Project: Extending `AbstractVaultConfiguration`

Suppose a Spring Boot service needs to read an API key from a KV v2 mount named `secret`. We will configure the endpoint and token via environment variables, avoiding hardcoded credentials.

### 3.1. Adding the Dependency

In a Spring Boot project, add the core Spring Vault dependency in `pom.xml`:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This example assumes the project already manages a Spring Vault version compatible with Spring Framework via a BOM or dependency management. If not, you must declare a compatible version. `AbstractVaultConfiguration` does not require adding Spring Cloud Vault just to create a `VaultTemplate`.

The example uses Java 17 or later and application components from Spring Boot.

### 3.2. Complete Java Configuration

Create `AppVaultConfiguration.java`:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Locale;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class AppVaultConfiguration extends AbstractVaultConfiguration {

    private final Environment environment;

    public AppVaultConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Example: VAULT_ADDR=https://vault.internal:8200
        URI uri = URI.create(
                environment.getRequiredProperty("VAULT_ADDR"));

        String scheme = uri.getScheme();
        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException(
                    "VAULT_ADDR must be a valid HTTP(S) URL");
        }

        // This example accepts only a base URL, without a specific path/API.
        String path = uri.getPath();
        if (path != null && !path.isEmpty() && !"/".equals(path)) {
            throw new IllegalArgumentException(
                    "VAULT_ADDR must point to the Vault root without a path");
        }

        int port = uri.getPort() >= 0
                ? uri.getPort()
                : ("https".equalsIgnoreCase(scheme) ? 443 : 80);

        VaultEndpoint endpoint =
                VaultEndpoint.create(uri.getHost(), port);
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
}
~~~

Points to read carefully:

- `@Configuration` marks the Spring configuration class; the application must component-scan this package or import the class explicitly.
- `extends AbstractVaultConfiguration` enables using the beans/infrastructure configured by Spring Vault. **Do not add another `@Bean VaultTemplate` method to this class.**
- `Environment.getRequiredProperty(...)` requires both `VAULT_ADDR` and `VAULT_TOKEN`. If either is missing, the application fails during configuration initialization rather than silently using a default token.
- `vaultEndpoint()` only configures the address. Mapping `secret/demo/app` and KV v1 vs. KV v2 happens during the read operation.
- `clientAuthentication()` returns an authentication object. This example uses a static token for learning purposes and has no workload login or token renewal mechanism.
- `@Configuration` here keeps the default bean proxy mode. When working with inherited configuration methods, only optimize `proxyBeanMethods` if you clearly understand how the Spring Vault version in use references its beans.

For a simple secret read, **the two overridden methods are the mandatory parts the application must provide**. Customizations related to HTTP client, TLS, timeouts, or sessions may require additional configuration depending on the Spring Vault version and deployment environment; they do not change these two fundamental responsibilities.

## 4. Verifying with a KV v2 Secret

### 4.1. Creating a Practice Secret

Start a Vault dev server on your development machine:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

In another terminal (Bash), set the environment variables and store data:

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token

vault kv put secret/demo/app apiKey=local-demo-key
vault kv get secret/demo/app
~~~

Equivalent environment variable setup in PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
~~~

A Vault dev server typically has KV v2 mounted at `secret/`. If your Vault setup differs, check the mount and engine version; the `KeyValueBackend.KV_2` argument below must match reality.

**Never use a root token, plaintext HTTP, or demo secrets in production.** The dev server is strictly for local exercises.

### 4.2. Injecting `VaultTemplate` into a Service

Create `DemoSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DemoSecretReader {

    private final VaultTemplate vaultTemplate;

    public DemoSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String readApiKey() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> data =
                response == null ? null : response.getData();

        Object apiKey = data == null ? null : data.get("apiKey");
        if (!(apiKey instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Valid apiKey not found at secret/demo/app");
        }

        return text;
    }
}
~~~

Spring injects the `VaultTemplate` registered by the `AbstractVaultConfiguration` configuration. The service only declares the dependency and focuses on the secret-reading logic.

There are **three distinct path components** that are easy to confuse:

| Component | Value | Where is it used? |
| --- | --- | --- |
| Server endpoint | `http://127.0.0.1:8200` | `vaultEndpoint()` |
| KV mount | `secret` | `opsForKeyValue("secret", KV_2)` |
| Relative secret path | `demo/app` | `get("demo/app")` |

With KV v2, the underlying HTTP read operation corresponds to `GET /v1/secret/data/demo/app`. `VaultKeyValueOperations` handles the `data` segment of the API path automatically, so **do not write** `get("data/demo/app")`.

### 4.3. Verifying from the Application

One way to verify without leaking secrets is to call the method at startup and print only a status message:

~~~java
package com.example.vault;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class VaultExampleApplication {

    public static void main(String[] args) {
        SpringApplication.run(VaultExampleApplication.class, args);
    }

    @Bean
    CommandLineRunner verifyVault(DemoSecretReader reader) {
        return args -> {
            reader.readApiKey();
            System.out.println("Successfully read secret from Vault");
        };
    }
}
~~~

Assuming the application class and configuration/service classes are in component-scanned packages and the terminal has valid `VAULT_ADDR` and `VAULT_TOKEN`, expected output:

~~~text
Successfully read secret from Vault
~~~

In a real system, never print the return value of `readApiKey()`, tokens, the entire `VaultResponse`, or secret contents to logs or HTTP responses. If the read fails, this `CommandLineRunner` causes startup to fail with an error; that is an intentional choice for this verification example, not a mandatory startup strategy for every application.

## 5. Who Creates Which Bean? Common Misconceptions

**Misconception 1: Extending `AbstractVaultConfiguration` is enough—no overrides needed.**

Incorrect. Spring Vault still needs to know the connection target and authentication mechanism. Overriding `vaultEndpoint()` and `clientAuthentication()` are the mandatory extension points in this configuration.

**Misconception 2: You need to add `@Bean VaultTemplate` in the subclass.**

Unnecessary for the minimal example. `AbstractVaultConfiguration` provides the infrastructure registration and the `VaultTemplate` bean. Defining another bean of the same type/name can cause duplicate bean conflicts, change autowiring behavior, or produce unpredictable results.

**Misconception 3: `AbstractVaultConfiguration` automatically puts every secret into `application.properties` or the Spring `Environment`.**

That is not the default feature of this example. `VaultTemplate` provides an imperative Java API to access Vault from code. Injecting secrets into property sources at startup is a different configuration mechanism, for example via the corresponding Spring Cloud Vault integration.

**Misconception 4: `vaultEndpoint()` should return the path `secret/data/demo/app`.**

Incorrect. The endpoint is the Vault server URL. The mount and secret path are chosen when invoking operations; mixing up these three path layers easily causes 404 errors or incorrect policy paths.

**Misconception 5: Any valid token can read all secrets.**

Vault also enforces policies based on identity, mount, and API path. A valid token lacking the `read` capability will still be rejected with 403.

## 6. Authorization, Tokens, and Sessions: Minimal Config Is Not Production

If a service only reads the KV v2 secret `secret/demo/app`, a minimal HCL policy might be:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

The policy must be attached to the **actual identity/token of the application**. In a dev server, the root token can usually read everything, so a successful test with a root token **does not prove** production policies are right.

### Distinguishing Authentication, Tokens, and Sessions

| Concept | Function | Key considerations |
| --- | --- | --- |
| `ClientAuthentication` | How to obtain or supply Vault login credentials | Can use an existing token or a workload-based login mechanism |
| Vault Token | Credential accepted by Vault for requests | Has policies, TTL, revocability, and renewal characteristics depending on type |
| Session/token management | Holds and uses the appropriate token when calling APIs | Strategy depends on the actual implementation and configuration |
| Dynamic secret lease | Access lifecycle issued by a secrets engine | Differs from reading static KV values; may require renew/revoke |

`TokenAuthentication` in the example merely uses an existing token. It does not turn a static token into a self-renewing one. Nor does `AbstractVaultConfiguration` automatically give every authentication mechanism the same refresh behavior: you must choose the authentication method and token management mechanism suited to the specific workload.

When deploying on Kubernetes, for example, the application can use Kubernetes auth based on a ServiceAccount token and a pre-configured Vault auth role. For applications running in other environments, AppRole or the platform's native identity mechanism may be more suitable. When replacing `clientAuthentication()`, you must consider login credentials, the Vault auth mount path, the HTTP client used for login, and the policy assigned to the role; **it is not just swapping a class name**.

### Do You Need to Override Additional Base-Class Methods?

For the goal of **connecting and reading a secret**, the two methods in the table in section 2 are the minimum. When you need to customize TLS, proxies, timeouts, Vault namespaces, session management, or complex auth mechanisms, you may need to extend the configuration according to the API of the **exact Spring Vault version** you are using. Do not assume every version shares identical signatures or defaults for additional extension points.

Especially in production, use HTTPS, verify Vault's certificate, never disable hostname verification, and never allow sensitive tokens to appear in logs.

## 7. When Using Spring Boot or Spring Cloud Vault

In Spring Boot, `@Configuration` must be discovered via component scanning or `@Import`. Once the configuration class is loaded, the infrastructure beans become available for injection into services.

If the application already includes the **Spring Cloud Vault Config** starter or another configuration that creates a `VaultTemplate`, inspect existing beans before adding `AbstractVaultConfiguration`. Having two mechanisms initialize Vault infrastructure can cause duplicate bean names, multiple beans of the same type, or injecting the wrong bean. Choose one clear source of infrastructure configuration; if intentionally using multiple Vault connections, assign explicit bean names and qualifiers.

Do not view `AbstractVaultConfiguration` as a complete replacement for Spring Cloud Vault: the base class is the foundation for configuring and accessing Vault via the Java API; Spring Cloud Vault also addresses application configuration integration and property sources at a different layer.

## 8. Layer-by-Layer Error Diagnostics

| Symptom | Layer with issue | How to check |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `VaultTemplate` | Spring configuration | Check that `@Configuration` is scanned/imported, `spring-vault-core` dependency is present, and class inheritance is correct |
| Missing `VAULT_ADDR` / `VAULT_TOKEN` error | Configuration input | Set environment variables in the **Java process**, not just in another terminal |
| `UnknownHostException`, connection refused, timeout | Endpoint/network | Check host, port, routing, DNS, and that Vault is running |
| TLS handshake / PKIX error | TLS/trust | Use proper HTTPS and a matching CA/trust store; do not disable TLS checks |
| 401 / token permission error | Authentication/session | Check whether the token exists, has passed its TTL or been revoked, and check the login method |
| 403 permission denied | Policy | Confirm the policy attached to the service's token has `read` on `secret/data/demo/app` |
| 404 / null when calling KV | Mount/path/engine | Confirm `secret` is KV v2, data is at `demo/app`, and `data/` was not manually added to `get(...)` |
| Error due to multiple `VaultTemplate` beans | Duplicate configuration | Find all Spring Vault/Cloud Vault configuration sources and designate one bean to use |
| Works initially, fails later | Token lifecycle | Check TTL/revocation; implement proper auth/session management |

Also distinguish **401/403** caused by identity or permissions from **404** caused by mount/secret paths and network communication errors. Never log tokens or secret values to debug. Use error codes, request types, controlled logical paths, and non-sensitive operational details.

## 9. Testing and Monitoring Recommendations

Useful integration test scenarios after finishing configuration:

1. **Happy path:** A test Vault instance has a KV v2 mount and secret `demo/app`; the service injects `VaultTemplate` and reads `apiKey`.
2. **Missing configuration:** `VAULT_ADDR` or `VAULT_TOKEN` is absent; the application reports a clear error during bean creation.
3. **Insufficient permissions:** The token only has a policy on another path; reading returns 403, and the application does not fall back to a fake default secret.
4. **Missing secret:** `demo/app` does not exist; the service receives a missing result or translates the error into a safe business message.
5. **Vault unavailable / expired token:** Simulate a failed connection or expired credential to verify your designed retry, timeout, and recovery policies.

You can use a real Vault in an integration environment or Testcontainers to spin up an ephemeral Vault for tests; mocking `VaultTemplate` only tests the service's internal logic and **does not prove** that the endpoint, auth, and policy integrate properly. You do not have to implement all these tests in this introductory lesson, but you should know which layer each test verifies.

Monitoring should focus on connection health, Vault call latency, error counts by 4xx/5xx group, authentication failures, and necessary token lifecycle events. Never export tokens, Transit keys, PKI private keys, or KV values into metric labels, traces, or logs. When expanding to Transit encryption and PKI, you still reuse this connection/authentication infrastructure, though each secrets engine's requests and policies must be tested separately.

## 10. Self-Assessment After the Lesson

Try answering the following questions:

1. Which two `@Override` methods must be provided when extending `AbstractVaultConfiguration`? What does each return?
2. Why does `DemoSecretReader` only inject `VaultTemplate` instead of creating `VaultEndpoint` or `TokenAuthentication` itself?
3. If the secret resides in KV v2 mount `secret` at path `demo/app`, what is the exact `read` policy path? What value is passed to `get(...)`?
4. If the application uses a static token and that token's TTL expires, does `AbstractVaultConfiguration` automatically renew it?
5. The application already has Spring Cloud Vault auto-configuration. What must you check before adding a class that extends `AbstractVaultConfiguration`?

**Expected outcome:** you have a `@Configuration extends AbstractVaultConfiguration` class implementing `vaultEndpoint()` and `clientAuthentication()`; the application creates a `VaultTemplate` so a service can read a KV v2 secret and verify success without exposing sensitive data. From this foundation, you can move on to designing workload authentication, least-privilege policies, token/lease management, error handling, monitoring, and integration testing for Spring Vault.
