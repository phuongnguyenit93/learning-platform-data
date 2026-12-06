# AbstractReactiveVaultConfiguration and Required Components

## 1. Role of AbstractReactiveVaultConfiguration in Spring Vault

When a Java application handles HTTP with Spring WebFlux or builds Reactor pipelines, reading KV secrets, invoking Transit encryption, or interacting with HashiCorp Vault needs to integrate properly with the **reactive** flow. Instead of calling synchronous `VaultTemplate`, the application can use `ReactiveVaultTemplate` via the `ReactiveVaultOperations` interface.

`AbstractReactiveVaultConfiguration` in package `org.springframework.vault.config` is the base **Spring Vault** configuration class that creates the required infrastructure components inside the Spring container:

- Vault address and connection/TLS options.
- Workload authentication mechanism.
- Reactive HTTP client for Vault.
- Source and management of Vault client tokens.
- `ReactiveVaultTemplate` for business services to call Vault APIs.

Key point: when **extending `AbstractReactiveVaultConfiguration`**, the application does not have to assemble all those components from scratch. Typically, **the two environment methods to implement**, inherited from `AbstractVaultConfiguration`, are `vaultEndpoint()` and `clientAuthentication()`. The remaining reactive beans are provided by the base class unless the project has special customization requirements. <https://docs.spring.io/spring-vault/reference/vault/reactive-template.html>

This lesson focuses on **what components must be provided**, how the framework wires them together, the requirements for non-blocking authentication, and how to verify a secure configuration. KV, Transit, and PKI operations all require a Vault token with appropriate policies; using the reactive API **does not automatically grant additional permissions**.

### Lesson Objectives

Learners will be able to explain:

1. Why `AbstractReactiveVaultConfiguration` extends the synchronous Vault configuration yet produces `ReactiveVaultOperations`.
2. Which values must be supplied and which beans are already created for you.
3. Why `ClientAuthentication` is not synonymous with "non-blocking login" and the role of `AuthenticationStepsFactory`.
4. When to customize the client, session manager, TLS, and token lifecycle.
5. How to write a reactive service using KV v2 without re-authenticating on every request.

## 2. Component Assembly Diagram

```mermaid
flowchart TD
    APP["Spring @Configuration<br/>extends AbstractReactiveVaultConfiguration"]
    EP["vaultEndpoint()<br/>VaultEndpoint / provider"]
    AUTH["clientAuthentication()<br/>TokenAuthentication or AuthenticationStepsFactory"]
    NET["ClientOptions + SSL + ClientHttpConnector"]
    CLIENT["Reactive WebClient / ReactiveVaultClient<br/>depends on version"]
    SUP["VaultTokenSupplier<br/>AuthenticationStepsOperator when login is needed"]
    SM["ReactiveSessionManager<br/>token / renewal management"]
    VT["ReactiveVaultTemplate<br/>ReactiveVaultOperations"]
    BIZ["WebFlux / Reactor Service"]
    VAULT["HashiCorp Vault<br/>auth, KV, Transit, PKI"]

    APP --> EP
    APP --> AUTH
    APP --> NET
    EP --> CLIENT
    NET --> CLIENT
    AUTH --> SUP
    CLIENT --> SUP
    SUP --> SM
    CLIENT --> VT
    SM --> VT
    BIZ --> VT
    VT --> VAULT
```

The **application-supplied** part lies in `vaultEndpoint()` and `clientAuthentication()`, plus network or security options if needed. The **framework-supplied** part includes the session manager, reactive client, and template. This boundary keeps business services from holding tokens, calling login endpoints, or knowing Kubernetes/AppRole/AWS/GCP/Azure authentication details.

In the Spring Vault API, `AbstractReactiveVaultConfiguration` still extends `AbstractVaultConfiguration` and can provide both imperative and reactive configuration. For instance, a synchronous `SessionManager` may be created as an adapter wrapping `ReactiveSessionManager`. Such an adapter may have to block waiting for a token; **do not use the synchronous client on the event-loop** just because the initial configuration is reactive.

## 3. Methods You Must Provide

### 3.1. vaultEndpoint(): Server Address and Connection Context

`vaultEndpoint()` returns a `VaultEndpoint` describing the Vault server the client connects to. The base class uses this information when creating the endpoint provider and HTTP client.

Example for a test environment with the Vault URI from deployment configuration:

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractReactiveVaultConfiguration;

@Configuration
public class ReactiveVaultClientConfiguration
        extends AbstractReactiveVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        URI uri = URI.create(requireEnvironment("VAULT_URI"));

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                    "Vault URI must use HTTPS");
        }
        return VaultEndpoint.from(uri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        // Illustrates a dedicated token issued for a test environment only;
        // do not use a root token or long-lived static token in production.
        return new TokenAuthentication(
                requireEnvironment("VAULT_TOKEN"));
    }

    private static String requireEnvironment(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(key + " is missing");
        }
        return value;
    }
}
```

This example uses Java's `String.isBlank()`, suitable for Java 11+. For a specific Spring Vault release, verify dependencies and API signatures for that version. `VAULT_URI` must be supplied by the deployment, such as `https://vault.internal.example:8200`. Never disable TLS certificate verification; test only over HTTPS with a configured CA truststore or appropriate trusted certificates.

**This is an infrastructure illustration, not a production authentication pattern.** `TokenAuthentication` can accept an existing token, but it does not establish a workload identity or ensure the token is replaced when its TTL expires. If tokens are issued by Vault Agent or an external system, clearly define who manages rotation/revocation and whether the client picks up the new token.

### 3.2. clientAuthentication(): Identity Provisioning Method

`clientAuthentication()` returns a `ClientAuthentication` object. In a synchronous flow, this object can perform a login call. However, for **`AbstractReactiveVaultConfiguration` to build a reactive-compatible authentication chain**, not every arbitrary `ClientAuthentication` implementation can be used.

Supported models in the Spring Vault API:

- `TokenAuthentication`: special case for a **pre-existing Vault token**; the framework can create a token supplier from the provided value.
- `ClientAuthentication` that also implements `AuthenticationStepsFactory`: describes the login sequence as `AuthenticationSteps`, which the reactive runtime executes via `AuthenticationStepsOperator`.
- A custom `ClientAuthentication` that only provides a **blocking** login method without supporting `AuthenticationStepsFactory` may **not be accepted by the base class** when building `VaultTokenSupplier`.

This does not mean every step inside a custom `AuthenticationSteps` is always completely non-blocking. If the factory performs slow file reads, calls a blocking SDK, or executes network I/O on the event-loop, it can still cause stalls. Review the full flow across workload evidence retrieval, request signing, login, and renewal.

### Comparison by Login Capability

| Authentication method | What to provide | What to check |
| --- | --- | --- |
| Existing token | `TokenAuthentication` with token from a protected source | TTL, rotation, token owner; never use root token |
| Kubernetes | Role + service account JWT and compatible auth implementation | Token file rotation, auth mount, `AuthenticationStepsFactory` in your version |
| AppRole | RoleID/SecretID, auth mount path, and compatible implementation | SecretID TTL, use limits, re-auth after token expiration |
| AWS/GCP/Azure | Cloud identity, SDK/credentials, and configured auth role | SDK may be blocking, cloud credential refresh, native reactive support |
| Custom authentication | Suitable `AuthenticationSteps` definition or custom token supplier | Never assume `ClientAuthentication.login()` can run on the event-loop |

Do not choose an authentication method solely because it has a factory. Choose based on real workload identity, Vault role constraints, least-privilege policies, and renewal/re-authentication capabilities.

## 4. Beans Provided by the Base Class

Beyond the two environment methods above, `AbstractReactiveVaultConfiguration` provides hooks and configuration beans for the reactive stack. Exact names and signatures may vary across library generations; cross-check with the API version your project uses.

| Component | Origin | Role |
| --- | --- | --- |
| `VaultEndpoint` / `VaultEndpointProvider` | Application-provided config and inherited provider | Vault address and endpoint resolution per request |
| `reactiveVaultEndpointProvider()` | Reactive configuration class | Exposes the endpoint provider to the reactive stack |
| `clientAuthentication()` | **Application override** | Specifies credentials and login mechanism |
| `vaultTokenSupplier()` | Reactive configuration class | Creates `VaultTokenSupplier` from compatible authentication |
| `reactiveSessionManager()` | Base class bean | Manages the Vault token in reactive flows |
| `clientHttpConnector()` | Protected hook in reactive base class | Creates transport and applies client/TLS options |
| `webClientFactory()` | Reactive configuration bean | Creates `WebClient` instances for Vault requests |
| `reactiveVaultTemplate()` | Reactive configuration bean | Provides `ReactiveVaultTemplate` for API operations |
| `sessionManager()` | Inherited/overridden adapter bean | Provides imperative `SessionManager` backed by reactive session |

In Spring Vault **4.1**, the configuration class also includes a `reactiveVaultClient()` bean/hook using the `ReactiveVaultClient` API. In earlier versions, template construction may rely directly on the endpoint provider and `ClientHttpConnector`. **Do not copy 4.1 overrides into a 3.x project** without checking the Javadoc. <https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html>

### 4.1. VaultTokenSupplier and AuthenticationStepsOperator

The token-provisioning flow traverses these components:

```mermaid
sequenceDiagram
    autonumber
    participant S as Reactive service
    participant T as ReactiveVaultTemplate
    participant M as ReactiveSessionManager
    participant U as VaultTokenSupplier
    participant A as AuthenticationStepsOperator
    participant V as HashiCorp Vault

    S->>T: read KV v2
    T->>M: Request session token
    M->>U: Acquire token per lifecycle
    alt Token available and still valid
        U-->>M: VaultToken
    else Login required via AuthenticationSteps
        U->>A: Execute step chain
        A->>V: POST auth/.../login
        V-->>A: Client token + TTL/renewable
        A-->>U: Login token
        U-->>M: New token
    end
    M-->>T: Session token
    T->>V: KV request with Vault token
    V-->>T: Response per policy
    T-->>S: Result Mono
```

This diagram models responsibilities and **does not imply the framework logs in again on every request**. The session manager's purpose is to reuse tokens across their lifecycle; token renewal and re-auth depend on token metadata, auth type, TTL bounds, and whether the auth method can generate fresh proof.

### 4.2. ReactiveSessionManager and Token Lifecycle

`ReactiveSessionManager` exposes an asynchronous method to obtain a token (returning `Mono`). `ReactiveLifecycleAwareSessionManager` is the implementation supporting lifecycle-driven token management in Spring Vault. It uses the token supplier along with an appropriate task scheduler to renew or re-authenticate when conditions allow.

Notes:

- **Vault token TTL** is a server-side expiration; the app cannot keep a token alive forever by caching a `Mono`.
- **Renew** extends the current token if Vault allows; **re-auth** performs a fresh login using workload credentials.
- If AppRole uses `secret_id_num_uses=1`, an already-used SecretID cannot simply be reused for re-auth. A flow to issue a new SecretID is required.
- Kubernetes service account JWTs or cloud credentials may rotate; the authentication implementation must fetch valid credentials when re-logging in.
- A token revoked before its TTL can cause API calls to fail. Do not retry login infinitely on every `403`, as `403` may also indicate a missing policy.
- If using `TokenAuthentication` pointing to a static token, the framework cannot turn a revoked token into a new one on its own; coordinate with an external token provider.

**A session token is not a dynamic secret lease.** Dynamic credentials from the Database secrets engine or PKI certificates have separate lifecycles and require a distinct refresh/rotation strategy. Renewing the Vault access token does not renew every credential the application holds.

## 5. Writing a Service Depending Only on ReactiveVaultOperations

Once Spring beans are configured, services should inject only `ReactiveVaultOperations`. Example reading a secret at **KV v2** mount `kv`, logical path `apps/order-service`. Spring Vault versions supporting `opsForKeyValue(...)` in the reactive API can use `ReactiveVaultKeyValueOperations`:

```java
import java.time.Duration;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

@Service
public final class OrderSecretRepository {

    private final ReactiveVaultKeyValueOperations kv;

    public OrderSecretRepository(ReactiveVaultOperations vault) {
        this.kv = vault.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public Mono<String> requireSigningKey() {
        return kv.get("apps/order-service")
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Required Vault secret is missing")))
                .map(this::extractSigningKey)
                .timeout(Duration.ofSeconds(5));
    }

    private String extractSigningKey(VaultResponse response) {
        if (response.getData() == null) {
            throw new IllegalStateException(
                    "Vault secret data is unavailable");
        }

        Object raw = response.getData().get("signingKey");
        if (!(raw instanceof String key) || key.isBlank()) {
            throw new IllegalStateException(
                    "Required signing key is invalid");
        }
        return key;
    }
}
```

This snippet illustrates Java 17 pattern matching rather than a fixed Spring Vault version. In Spring Vault 3.1+ (and corresponding releases), reactive KV operations support the backend selection API. If your project uses an older version or different API, check the Javadoc and use `read` with the raw KV v2 path if needed.

Key points to understand:

- `"kv"` is the **mount name**. `"apps/order-service"` is the **logical secret path**.
- The KV v2 HTTP API uses `kv/data/apps/order-service`, but `opsForKeyValue("kv", KV_2)` handles that routing automatically.
- `Mono` does not execute until subscribed by the runtime/consumer. Never call `.block()` inside the Netty event-loop.
- `switchIfEmpty` handles a response with no secret; `map` checks for missing or malformed fields.
- `timeout(5 seconds)` is only an example. Actual timeouts must align with Vault client timeouts, retries, network p99 latency, and product requirements.
- Never write the token or `signingKey` value to logs, exceptions, traces, or metric labels.

`ReactiveVaultTemplate` is designed to be reused across requests; do not create a new template/session manager inside each WebFlux handler. If the same application calls Transit or PKI, the corresponding service uses the appropriate backend operations/API and token policies without unnecessarily reusing a signing key secret.

### 5.1. Using Raw HTTP Paths When Needed

Not every version has every convenience abstraction. When calling `ReactiveVaultOperations.read(String)` for KV v2, the HTTP path must include `data/`:

```java
Mono<VaultResponse> rawResponse =
        vault.read("kv/data/apps/order-service");
```

`vault` in the example is a `ReactiveVaultOperations` bean. With the raw API, the KV v2 response wraps data under `data.data`; the caller must handle the HTTP API structure. Do not arbitrarily mix raw `data/` paths with `opsForKeyValue(..., KV_2)`.

## 6. Gradle Dependencies and Boundary with Spring Cloud Vault

### 6.1. Plain Spring Vault

To create beans with `AbstractReactiveVaultConfiguration`, the project needs dependencies supporting Spring Vault core and a compatible reactive HTTP client. Basic declaration example:

```groovy
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("org.springframework:spring-webflux")

    // Reactor is a transitive dependency tied to WebFlux;
    // versions must be managed consistently with Spring Framework.
}
```

For Spring Boot projects, use a compatible BOM/dependency management to align versions of Spring Vault, Reactor, and Spring WebFlux. When customizing transport (Reactor Netty, Jetty connector, or a supported HTTP client), ensure the dependency is **actually present on the runtime classpath**, not just at compile time. Never assume every custom transport is compatible across all versions.

### 6.2. Spring Cloud Vault: Auto-Configuration Instead of Manual Inheritance

If the project already uses `spring-cloud-starter-vault-config`, Spring Cloud Vault can create Vault infrastructure automatically for supported modes and integrate with Spring `Environment` property sources. In that case, **do not add** an `AbstractReactiveVaultConfiguration` class by default simply because the project uses WebFlux: you risk duplicate bean names, two session managers, or clients using different tokens.

Common choices:

| Architecture | Preferred configuration approach |
| --- | --- |
| Plain Spring Vault app wanting explicit bean control | Extend `AbstractReactiveVaultConfiguration` |
| Spring Boot app using Vault primarily as a config source | Spring Cloud Vault Config Data / auto-configuration |
| App needing both PropertySource and reactive Vault API calls | Inspect existing auto-configured beans; add only missing beans, avoid overlapping sessions |
| System receiving tokens from Vault Agent/sidecar | Define token rotation and owner; build client under a managed contract |
| Multiple Vault clusters/identities | Create separate configs/qualifiers; avoid a single global mutable token |

Never enable both auto-configuration and custom beans without tests verifying the bean graph. Two clients with different roles/policies can cause a service to read KV successfully locally yet fail with `403` in production by picking up the wrong bean.

## 7. Customizing HTTP Transport, TLS, and Namespaces

Most applications do not need to override `clientHttpConnector()` or `webClientBuilder(...)`. However, production environments may require:

- Internal CA/TLS truststore and strict hostname verification.
- Appropriate connection timeout, response timeout, connection pool, and proxy settings.
- Vault Enterprise namespaces when used.
- Custom WebClient filters to measure HTTP latency **without logging sensitive headers**.
- Endpoint provider configuration for Vault HA or library-compatible endpoint selection.
- Approved infrastructure-mandated custom client SSL/transport settings.

Put these options at the infrastructure layer used by the singleton bean. Never alter the Vault URI or namespace from end-user input, and never allow services to pass arbitrary full URIs to the client. Because the API can attach tokens to requests, allowing uncontrolled full URIs risks leaking tokens to untrusted destinations.

### 7.1. Considerations When Overriding Hooks

| Hook | When needed | Risk if misconfigured |
| --- | --- | --- |
| `clientOptions()` | Appropriate timeouts and HTTP client policies | Inconsistent timeouts, retry storms |
| `sslConfiguration()` | Custom CA/truststore or mTLS if deployed | Disabled cert checks, handshake failures |
| `clientHttpConnector()` | Swapping transport per infrastructure needs | Blocking connector or incompatible HTTP client |
| `webClientBuilder(...)` | Registering filters/customizers per version | Accidental header/token logging, broken endpoint path |
| `reactiveVaultEndpointProvider()` | Dynamic endpoints, HA, or custom endpoint routing | Routing to wrong server or namespace |
| `reactiveSessionManager()` | Specialized token lifecycle needing dedicated tests | Missing renew/re-auth or multiple parallel tokens |

Override only after proving the defaults cannot meet requirements. Check the **method signatures** for your library version and preserve essential base-class configuration (SSL, client options, token supplier, and scheduler).

### 7.2. Insecure Configurations to Avoid

```text
Do not:
- disable TLS certificate verification to "fix" connection errors;
- log full WebClient request/response bodies and X-Vault-Token;
- let end users supply arbitrary Vault URLs;
- instantiate a new ReactiveVaultTemplate for every request;
- cache Vault tokens indefinitely inside Mono.cache();
- call .block() on the Netty event-loop to fetch a token.
```

Non-blocking only solves the **execution model**; security still rests on Vault roles, policies, TLS, and credential lifecycles.

## 8. When Authentication Does Not Implement AuthenticationStepsFactory

This is one of the easiest pitfalls when setting up reactive infrastructure. A custom `ClientAuthentication` may work well with synchronous `VaultTemplate`, yet `AbstractReactiveVaultConfiguration` cannot build a reactive `VaultTokenSupplier` from it if it only implements a synchronous `login()`.

### Symptoms and Remediation Decisions

| Symptom | Possible meaning | How to handle |
| --- | --- | --- |
| Bean creation fails around `vaultTokenSupplier` | Authentication is not `TokenAuthentication` and does not provide `AuthenticationStepsFactory` | Choose an implementation supporting steps or design a custom supplier |
| Cloud SDK only has blocking APIs | Fetching/signing proof may block the event-loop | Use an SDK/reactive flow or isolate the blocking boundary |
| Login succeeds then KV returns `403` | Token policy lacks permissions or KV v2 path is wrong | Check policy `kv/data/...`; do not fix by changing schedulers |
| Vault auth login returns `404` | Wrong auth mount/path | Fix the login mount path; never hardcode an admin token |
| Token expires and re-auth fails | Bootstrap identity/JWT/SecretID is no longer valid | Design workload credential refresh prior to re-auth |

There are three practical solutions:

1. **Prefer an auth implementation that already supports `AuthenticationStepsFactory`** for your auth method and library version.
2. **Offload token issuance and rotation to Vault Agent or an external issuer**, and have the app consume the token through a safe refresh mechanism. Clarify token ownership and revocation.
3. **Keep the synchronous Vault client at the infrastructure layer and isolate blocking work** on a bounded executor/scheduler, rather than forcing a custom `ClientAuthentication.login()` onto the event-loop. This is a transitional strategy and does not make legacy code truly non-blocking.

Never fix the issue by calling `.block()` on the event-loop or creating an eternal root token. Those approaches destroy scalability and introduce security risks.

## 9. Error Handling and Observability in Reactive Applications

In Reactor, I/O, token, and authorization errors usually propagate as **error signals** rather than exceptions thrown synchronously to a caller. Therefore, services should design error handling around root-cause categories.

| Error | Manifestation | Suggested policy |
| --- | --- | --- |
| Temporary Vault disconnect | Timeout, DNS/TLS error, 5xx | Finite timeout, retry with backoff under safe conditions |
| Wrong auth method/role | Login returns 400/403 | Fix configuration or identity; do not retry unboundedly |
| Expired or revoked token | API rejected by Vault | Check session manager and re-auth; distinguish from policy denial |
| Missing KV path | `Mono.empty()` or API/version-specific error | Handle missing secret explicitly; do not silently return empty secret |
| Wrong KV v1/v2 path | `404` or malformed structure | Check mount, `data/`, and abstraction |
| Data/schema parsing error | Missing key, wrong type | Report controlled business error; never print response with secrets |
| Blocking auth provider | Event-loop lag, BlockHound alerts, or rising latency | Measure thread usage and inspect `AuthenticationSteps` |
| Session renewal failure after TTL | Fails only after running for some time | Test token expiry/re-auth, not just startup |

### 9.1. Distinguishing Safe Retries from Dangerous Retries

Reading KV with GET is typically read-only, whereas retrying login, secret writes, PKI issuance, or dynamic credential creation can mutate state. Set timeouts and retries per operation rather than applying a single unbounded `retryWhen` to every Publisher. With Transit encryption, retrying can produce different ciphertexts for the same plaintext depending on the mode and IV, so understand business requirements.

When a token's TTL expires, the auth backend itself may also be degraded. Avoid sending thousands of concurrent login requests when many subscribers fail at once. Use a session manager/supplier that deduplicates concurrent logins and tracks login health.

### 9.2. Keeping Secrets Out of Telemetry

Only record latency, success/failure rates, login/renew/re-auth counts, connection counts, and event-loop delay with low-cardinality labels. Never include `VaultToken`, `X-Vault-Token`, `SecretID`, JWTs, or KV values in logs, traces, or metric labels. Also restrict exposing auth role names and paths if they reveal internal topology.

## 10. Testing Configuration and Lifecycle

A unit test that only mocks `ReactiveVaultOperations` verifies KV reading logic, **not that `AbstractReactiveVaultConfiguration` builds beans, TLS, and authentication properly**. Test layer by layer.

### 10.1. Context Tests

Boot a Spring test application context with `ReactiveVaultClientConfiguration` and verify that you can resolve:

- `ReactiveVaultOperations` / `ReactiveVaultTemplate`.
- `ReactiveSessionManager`.
- Expected endpoint and authentication bean/configuration.
- No duplicate session/template beans caused by combining auto-configuration.

Note that `clientAuthentication()` is not always automatically registered as an independent `ClientAuthentication` bean; what matters is that **the configuration class wires the right implementation**, not necessarily a separate bean of that name.

### 10.2. Using StepVerifier for KV Logic

For `OrderSecretRepository`:

```java
import static org.mockito.Mockito.when;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OrderSecretRepositoryLogicTest {

    @Test
    void readsRequiredKeyFromVaultResponse() {
        ReactiveVaultKeyValueOperations kv =
                Mockito.mock(ReactiveVaultKeyValueOperations.class);

        VaultResponse response = new VaultResponse();
        response.setData(Map.of("signingKey", "test-only-value"));

        when(kv.get("apps/order-service"))
                .thenReturn(Mono.just(response));

        // When testing a pure handler class whose constructor takes KV operations,
        // apply the same map/switchIfEmpty flow as the sample service.
        Mono<String> result = kv.get("apps/order-service")
                .map(r -> (String) r.getData().get("signingKey"));

        StepVerifier.create(result)
                .expectNext("test-only-value")
                .verifyComplete();
    }
}
```

This test demonstrates **Publisher and response data contracts** without invoking the `OrderSecretRepository` constructor above. When writing full service tests, inject/mock `ReactiveVaultOperations` and verify `requireSigningKey()`, including missing path, missing key, and timeout cases. Never call `.block()` in WebFlux handlers to make tests "faster".

`reactor-test` and JUnit/Mockito are **test dependencies** and should not be pulled into production runtime unless needed.

### 10.3. Integration Tests with Vault

In an isolated test environment (such as Testcontainers), provision:

1. A Vault instance with TLS or test-appropriate trust.
2. A KV v2 mount `kv` holding dummy secret `apps/order-service`.
3. An auth role for the test workload with a `read`-only policy on `kv/data/apps/order-service`.
4. A client configured via `AbstractReactiveVaultConfiguration` or production-equivalent config, sourcing test identities/secrets from safe test fixtures.
5. Scenarios for successful read, missing secret, wrong path, missing permission, expired token, renew/re-auth, and Vault unavailable.

**Key assertions:** login does not repeat on every read; the reactive bean is reused; the token holds least-privilege policies; error/log responses do not leak secrets; the session manager handles TTL per auth method capabilities; when the token is revoked, the app reports a controlled error.

If testing cloud auth that requires a real AWS/GCP/Azure principal, mocking metadata or stubbing the signer only proves the client side; it does not prove production Vault will accept that cloud identity.

### 10.4. Testing Concurrency and Backpressure

Run multiple concurrent subscribers to catch login storms, thread blocking, network saturation, and pool exhaustion. For auth methods that interact with cloud SDKs, measure login behavior before and after token TTL expiration. If the framework builds an imperative adapter around the reactive session manager, never call that adapter from the Netty event-loop as if it were purely reactive.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Failing to override `vaultEndpoint()` | Missing environment endpoint; client fails to initialize properly | Supply URI/endpoint and TLS trust |
| Failing to override `clientAuthentication()` | Missing Vault identity source | Choose an appropriate auth method and role |
| Custom `ClientAuthentication` lacking `AuthenticationStepsFactory` | Cannot construct reactive token supplier | Use a compatible provider or build a controlled bridge |
| Confusing `VaultOperations` with `ReactiveVaultOperations` | WebFlux service calls blocking API on the event-loop | Inject reactive interface and use `Mono`/`Flux` |
| Enabling both Cloud Vault auto-config and manual config | Duplicate beans, inconsistent token/session managers | Inspect bean graph and choose one primary config source |
| Disabling TLS verification | Vulnerable to MITM and Vault token leakage | Configure CA/truststore properly |
| Using `TokenAuthentication` with old/revoked token | Vault reads fail after TTL or rotation | Use an auth workflow or token source with clear rotation |
| Reading KV v2 with raw path missing `data/` | `404` or wrong payload | Use `opsForKeyValue(mount, KV_2)` |
| Permission denied after login | Token policy disallows the target path | Fix policy with exact capabilities; never grant root |
| Placing `block()` in a WebFlux controller | Event-loop blocked, rising latency | Compose Publishers up to the response |
| Caching tokens indefinitely | Uses expired or revoked tokens | Let the session manager manage lifecycle |

## 12. Production Configuration Checklist

- Identify versions of **Spring Vault, Spring Framework, Reactor, and Spring Cloud Vault**; verify method signatures in the exact version's Javadoc.
- Provide `vaultEndpoint()` with a valid Vault URI; use HTTPS and configure TLS trust/namespace per environment.
- Provide `clientAuthentication()` using workload identity, never hardcoding tokens/SecretIDs in source code.
- For logins not using a pre-issued token, verify the implementation supports **`AuthenticationStepsFactory`** and does not call a blocking SDK on the event-loop.
- Reuse `ReactiveVaultOperations`/`ReactiveVaultTemplate` as an application singleton bean rather than creating one per request.
- Let `ReactiveSessionManager`/`VaultTokenSupplier` manage tokens according to TTL, renewal, and re-auth; design identity refresh for the workload.
- Distinguish **Vault client token lifecycle** from **dynamic secret leases**, PKI certificate validity, and Transit key rotation.
- Override `clientHttpConnector()`, `webClientBuilder(...)`, or session manager only when genuinely necessary; preserve timeouts, TLS, and lifecycle hooks.
- Never allow auto-configured beans and `AbstractReactiveVaultConfiguration` beans to manage two independent tokens unintentionally.
- Test KV v2 policies, separate Transit/PKI permissions, role/auth mounts, credential expiration, Vault downtime, error signals, concurrency, and shutdown.
- Never expose tokens, request headers, SecretIDs, or secret values in logs, traces, metrics, or HTTP errors.

**Takeaway:** With `AbstractReactiveVaultConfiguration`, an application typically only needs to implement **`vaultEndpoint()`** and **`clientAuthentication()`**; Spring Vault supplies `ReactiveVaultTemplate`, the HTTP client, and token management. The critical requirement is that **the login flow must be compatible with the reactive token supplier**, not just that KV read APIs return `Mono`. Combining this setup with TLS, least privilege, and lifecycle testing keeps `ReactiveVaultOperations` safe and reliable.

## References

- Spring Vault — Reactive Infrastructure: https://docs.spring.io/spring-vault/reference/vault/reactive-template.html
- Spring Vault — Authentication Methods/Authentication Steps: https://docs.spring.io/spring-vault/reference/vault/authentication.html
- Spring Vault — `AbstractReactiveVaultConfiguration` API: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html
- Spring Vault — `ReactiveVaultOperations` API: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html
