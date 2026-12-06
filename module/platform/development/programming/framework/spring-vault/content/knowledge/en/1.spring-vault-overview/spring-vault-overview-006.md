# Distinguishing Spring Vault from Spring Cloud Vault and Spring Security

> **Chapter:** Spring Vault Map  
> **Context:** All three projects appear in Spring Boot applications with security requirements, yet they answer **three different questions**: how the Java application calls HashiCorp Vault, how secrets are loaded into Spring configuration, and who is allowed to call the application's business APIs.

## Learning Objectives

After this lesson, you can:

1. Explain accurately the purpose and boundaries of **Spring Vault**, **Spring Cloud Vault**, and **Spring Security**.
2. Distinguish a **workload's Vault token** from a **user's JWT/access token calling a REST API**, as well as Vault policies from Spring Security authorization.
3. Decide when to call `VaultOperations`/`VaultTemplate` directly, when to use `spring.config.import: vault://`, and when to combine both.
4. Trace the path of a secret during application startup and during a business request.
5. Design an application example with Spring Security at the ingress, Spring Vault at the egress, and Vault server enforcing least-privilege policies.
6. Evaluate errors, token/lease lifecycles, rotation, monitoring, and integration testing according to each layer's responsibilities.

## 1. Three Similar Names, Three Different Roles

An `orders-service` application needs to accept JWTs from a frontend, call a payment API using a secret key, and use a PostgreSQL account. Beginners in Spring often assume adding one "security" or "vault" library handles everything automatically. In reality:

- **Spring Security** protects **the application's entry points**, such as verifying customer JWTs, checking `orders:write` authority, securing methods/services, and handling application login flows.
- **Spring Vault** provides a **Java client for talking to HashiCorp Vault**, such as `VaultOperations`/`VaultTemplate` reading KV v2, obtaining dynamic credentials, or calling Transit and PKI. The Vault server—not Spring Vault—authenticates the workload and enforces policies.
- **Spring Cloud Vault** integrates Vault into **Spring's configuration system**, exposing authorized secrets as properties in `Environment`/`PropertySource`; it builds on Vault client mechanisms and typically operates during bootstrap or configuration preparation.

### Quick Comparison Table

| Criterion | Spring Vault | Spring Cloud Vault | Spring Security |
|---|---|---|---|
| Primary question | How does Java call Vault APIs? | How are sensitive configs loaded from Vault into Spring? | Who is allowed to call the application's APIs/methods? |
| Integration point | `VaultOperations`, `VaultTemplate`, auth/session, engine operations | Config Data / `PropertySource`, KV/credential source config depending on version | `SecurityFilterChain`, authentication, authorization, method security |
| Typical timing | Whenever code decides at runtime; also usable at startup | Mainly during bootstrap/config loading; refresh must be designed explicitly | Every HTTP request, method invocation, and security flow |
| Token typically handled | Workload's Vault token | Workload's Vault token to read config sources | Application caller's access token/JWT or session |
| Where are permissions checked? | Vault server checks policies against requests sent by the client | Vault server checks the config source paths being read | Spring Security checks application rules |
| Signature engines/features | KV, Database, Transit, PKI, and other Vault APIs | KV and supported config/credential sources | OAuth2 Resource Server, OAuth2 Client, HTTP/method authorization |
| Usable standalone? | Yes | Usable via an appropriate starter/integration; builds on the Vault client library underneath | Yes |
| Can it replace the Vault server? | No | No | No |

**The three libraries are not mutually exclusive choices.** A single application can use Spring Security to protect REST APIs, Spring Cloud Vault to load an API key into configuration at startup, and Spring Vault to call Transit per business operation.

## 2. Architecture Diagram and Data Flow

~~~mermaid
flowchart LR
    USER["End user / frontend<br/>access token"] -->|HTTPS| SEC["Spring Security<br/>filter chain + method auth"]

    subgraph APP["JVM: orders-service"]
        SEC --> API["Controller / business service"]
        ENV["Spring Environment<br/>app configuration"]
        SV["Spring Vault<br/>VaultOperations / VaultTemplate"]
        SCV["Spring Cloud Vault<br/>Config Data integration"]
        API -->|"Reads property when needed"| ENV
        API -->|"Calls Vault API at runtime"| SV
        SCV -->|"Loads properties"| ENV
    end

    ID["Workload identity<br/>Kubernetes / IAM / AppRole"] --> VA["Vault auth method<br/>+ token"]
    SV -->|"HTTPS + Vault token"| VA
    SCV -->|"HTTPS + Vault token"| VA
    VA --> POL["Vault policies<br/>by path + capability"]
    POL --> EN["Secrets engines<br/>KV / Database / Transit / PKI"]
    API -->|"Calls with API key or DB credential"| TARGET["Target service<br/>payment / database"]
~~~

The diagram has **two independent security paths**:

1. **Inbound:** users or client apps call `orders-service`. Spring Security authenticates the caller and evaluates business permissions.
2. **Outbound:** `orders-service` proves its own **workload** identity to Vault; Vault issues a token per role and enforces policies when the service reads secrets or invokes engines.

In a typical configuration, many end users **pass through the same service Vault identity**. That is valid when the architecture intentionally uses workload identity, yet it means **Vault cannot replace Spring Security in deciding whether user A may process order B**.

### Visualizing a Single Request

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Frontend
    participant S as Spring Security
    participant B as Orders business service
    participant C as Spring Vault client
    participant V as Vault server
    participant P as Payment provider

    U->>S: POST /orders/42/payment<br/>Authorization: Bearer user-JWT
    S->>S: Verify JWT + check permissions/ownership
    alt User is not authorized
        S-->>U: 401 or 403
    else User is authorized
        S->>B: Process payment
        B->>C: KV v2 get("prod/orders/payment")
        C->>V: Vault HTTPS request with workload token
        V->>V: Verify token + read policy on path
        V-->>C: API key or Vault error
        C-->>B: Secret data permitted for reading
        B->>P: Call payment gateway using API key
        P-->>B: Transaction result
        B-->>U: Business result, without API key
    end
~~~

If Spring Security denies the request before reaching the service, **no call to Vault is needed**. If the user is authorized yet a Vault policy denies access, that error pertains to **the workload's permissions in Vault**, not the user's JWT. The application must handle and log errors according to the true source.

## 3. Spring Vault: Java Client Accessing Vault When Needed

**Spring Vault** is the direct choice whenever Java code must interact with Vault APIs: reading KV secrets, requesting dynamic Database credentials, tracking tokens/leases, calling Transit encrypt/decrypt, or PKI issue/sign. Core components include:

| Component | Role |
|---|---|
| `VaultOperations` | Vault operations interface; business code should depend on the interface when appropriate |
| `VaultTemplate` | Commonly used synchronous implementation of `VaultOperations` |
| `VaultKeyValueOperations` | Dedicated KV API; distinguishes KV v1 and KV v2 |
| `VaultEndpoint` | Vault server address details, not a secret path |
| `ClientAuthentication` | Strategy to log into Vault or supply a Vault token |
| `SessionManager` | Supplies tokens to the client and manages sessions per implementation |
| `LifecycleAwareSessionManager` | Capable of handling renewal and lifecycle for eligible tokens |
| `SecretLeaseContainer` | Can manage leases/rotation for registered secrets per configuration |

`VaultTemplate` **does not run a Vault server inside the JVM**. It uses HTTP/TLS to call an external server; the server authenticates, enforces policies, and executes secrets engines. The client gives Java a consistent API, yet it does not create mounts, policies, roles, or audit devices for a project.

### 3.1. Example: Reading KV v2 with `VaultOperations`

Assume the Vault server already has a **KV v2** mount at `secret/`, logical key `prod/orders/payment` with field `api-key`, and a workload role with `read` permission on that exact path.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSecretReader {

    private final VaultKeyValueOperations kv;

    public PaymentSecretReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String readPaymentApiKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Required Vault secret is missing");
        }

        Object value = response.getRequiredData().get("api-key");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException("Required API key field is missing");
        }
        return key;
    }
}
~~~

The Java call `kv.get("prod/orders/payment")` maps to the KV v2 HTTP API at `GET /v1/secret/data/prod/orders/payment`. The HCL policy could be:

~~~hcl
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

The policy path **does not** contain the `/v1/` prefix. The `data/` segment belongs to the KV v2 API path, whereas the argument to the high-level KV `get` API is the **logical key**—do not add `data/` a second time. `list` is unnecessary if the application already knows which key to read.

This example assumes a `VaultOperations` bean is configured elsewhere with an appropriate endpoint, authentication, session manager, and TLS trust. It also does not illustrate caching or rotation of the API key; reading a key successfully does not mean the key is still valid at the payment provider.

### 3.2. When Calling Runtime APIs Fits Better Than Reading Configuration

Choose Spring Vault directly if the application needs to:

- Call Transit to **encrypt/sign/decrypt at runtime**; this operation produces responses per request input, not a fixed configuration property.
- Request Database credentials by role and manage leases, TTLs, and pool rollover along business lifecycles.
- Call PKI to issue certificates, handle CSRs/private keys, and update TLS contexts by expiration window.
- Fetch a KV key conditionally or handle specific versions, deciding when to refresh or cache.
- Explicitly classify `403`, `404`, timeouts, expired tokens, or engine errors and enforce appropriate fail-closed behavior.

For interactions with side effects such as issuing credentials, retrying after a timeout must account for the possibility that the server processed the request before the response was lost. Never treat every Vault call as a pure getter safe to retry indefinitely.

## 4. Spring Cloud Vault: Bringing Vault into Spring Configuration Sources

**Spring Cloud Vault** adds a different path: instead of having services call Vault wherever needed, the framework loads values from configured Vault paths and exposes them as properties for Spring components to consume via `Environment`, `@Value`, or `@ConfigurationProperties`.

For instance, `payment.api-key` is stored under a KV context that Spring Cloud Vault is permitted to read. A configuration bean can use this property without calling `VaultOperations` directly:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(String apiKey, String endpoint) {
}
~~~

After registering the properties class with the right mechanism (e.g., `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`), the application can inject `PaymentProperties`. This **does not make the API key public**: the configuration object and Spring `Environment` still hold sensitive values that must be protected.

### 4.1. Config Data Import Example

With compatible Spring Boot/Spring Cloud Vault versions, a **Config Data API** style configuration may look like:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-role
      kv:
        enabled: true
        backend: secret
~~~

This is a **configuration pattern**, not a complete production deployment. To actually run, you still need a Spring Cloud Vault dependency compatible with Spring Boot, a ServiceAccount JWT provisioned and readable inside the pod, a Kubernetes auth role configured on Vault, CA trust, read policies for the right context paths, and bootstrap error handling.

Context names, profiles, mounts, and property source precedence depend on your configuration choices. For instance, if an administrator uses KV v2 mount `secret`, the application must be granted permissions on the **actual HTTP API paths** of the contexts Cloud Vault accesses; never derive policies solely from `spring.application.name` without checking path configuration.

### 4.2. What Happens When the Application Starts?

~~~mermaid
sequenceDiagram
    autonumber
    participant Boot as Spring Boot Config Data
    participant Cloud as Spring Cloud Vault
    participant V as Vault server
    participant Env as Spring Environment
    participant Beans as Application beans

    Boot->>Cloud: Process import vault://
    Cloud->>V: Login with workload identity
    V-->>Cloud: Vault token + policies
    Cloud->>V: Read declared config contexts
    V-->>Cloud: Permitted config values
    Cloud-->>Env: Register property sources
    Env-->>Beans: Bind @ConfigurationProperties / @Value
    Note over Beans: Beans may keep value copies<br/>after initialization
~~~

Spring Cloud Vault can read and manage secret sources along supported lifecycles, yet **it does not guarantee that every bean, datasource, or HTTP client automatically switches credentials when a secret changes in Vault**. A datasource built with an old password can keep using it until a refresh or pool-recreation mechanism runs. Understand how your specific version handles refresh and lease events before designing dynamic credentials.

### 4.3. Strengths and Trade-Offs

**Strengths:** familiar externalized configuration for Spring objects, less Vault/HTTP plumbing in business layers, clean environment separation, and easy switching of config sources by profile/role.

**Trade-offs:** secrets can enter `Environment`, binding objects, actuator/config endpoints, or diagnostic dumps if the system is not properly locked down. Startup gains a new dependency: an unreachable Vault or failed workload login can prevent the application from loading mandatory configuration. Rotation and refresh require testing, especially for connection pools and OAuth clients.

Do not use Spring Cloud Vault to mimic a per-request **Transit encrypt** call via properties. That is a runtime operation, not startup configuration data.

## 5. Spring Security: Controlling Application Callers

**Spring Security** focuses on authentication and authorization at the application or method boundary: HTTP Basic, form login, sessions, OAuth2/OIDC login, OAuth2 Resource Server JWT, OAuth2 Client, and method security depending on the use case.

In a JWT-based REST API:

- **Authentication:** the caller's bearer token is valid and resolved to a principal.
- **Authorization:** the principal has the scope/role and permissions for the resource the request targets.
- **Application enforcement:** `SecurityFilterChain` and rules such as `requestMatchers` and `@PreAuthorize` run before business logic.

This is **business access authorization**, not a Vault policy. Spring Security does not enable Vault's Kubernetes auth method, and Vault does not know that a REST caller was authenticated by Spring Security.

### 5.1. Example Filter Chain for a REST API

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated())
            // Only use this configuration for stateless APIs that do not authenticate with cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

This example uses Spring Security 6+ APIs corresponding to modern Spring Boot branches. It assumes a **stateless** REST API that only accepts bearer tokens in headers and does not rely on cookies for authentication, hence disabling CSRF and session creation. If the application uses cookies/sessions or serves browser endpoints, re-evaluate and enable proper CSRF protection; never disable CSRF mechanically. In real deployments, you must configure the issuer/JWK or a trusted JWT validator, restrict audience and claims, and protect management endpoints. This filter chain alone **is not enough** to verify issuers or per-order ownership.

### 5.2. Business Permissions Are Not Vault Permissions

The application can enforce method-level security:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderPaymentService {

    private final PaymentSecretReader secrets;
    private final PaymentProviderClient provider;

    public OrderPaymentService(
            PaymentSecretReader secrets,
            PaymentProviderClient provider) {
        this.secrets = secrets;
        this.provider = provider;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public PaymentResult pay(String orderId) {
        // Beyond scopes, business logic must verify ownership of orderId
        // so user A cannot pay for an order they do not own.
        String key = secrets.readPaymentApiKey();
        return provider.pay(orderId, key);
    }
}

// Illustrative business adapter; implementation sends HTTPS
// to the payment gateway and never returns or logs the API key.
interface PaymentProviderClient {
    PaymentResult pay(String orderId, String apiKey);
}

record PaymentResult(String status) { }
~~~

`@PreAuthorize` checks the permissions of the **caller authenticated by Spring Security** before executing the method via a Spring proxy. This rule does not inspect Vault policies; afterward, `PaymentSecretReader` reads KV using the workload's Vault identity. In multi-tenant/multi-user systems, resource ownership/ABAC checks must also happen in the application, not solely coarse-grained scope checks.

Never return the API key inside `PaymentResult`, and never log the `apiKey` argument. If Vault returns `403`, do not turn that into an HTTP 403 implying the **end user** lacks permission when the cause is workload configuration; map internal errors appropriately.

## 6. Distinguishing Three Identities and Three Permission Tiers

~~~mermaid
flowchart TB
    E["End user / API client"] -->|"OIDC/JWT / session"| Q["Spring Security principal"]
    Q -->|"Role, scope, resource rights"| APP["Application permits business action"]
    W["Kubernetes pod / VM / CI job"] -->|"ServiceAccount JWT / IAM / AppRole"| V["Vault auth role"]
    V -->|"Vault token and policies"| P["Vault ACL on API path"]
    P -->|"Issued secret / operation"| APP
    APP -->|"API key / DB credential"| SYS["Target system verifies credential and grants"]
~~~

| Identity / Permission | Example | Who Issues / Checks? | What to Avoid |
|---|---|---|---|
| **REST end user** | User JWT with `orders.write` scope | Identity provider issues token; Spring Security verifies and enforces authorization | Letting every authenticated user access every order |
| **Workload calling Vault** | `orders-service` pod logging in via Kubernetes auth | Vault auth method verifies proof and attaches role/policies to token | Hard-coding root tokens or sharing one Vault token across all services |
| **Target-system credential** | Payment API key or Vault-issued DB account | Payment provider / DB verifies when the service connects | Assuming Vault policies replace SQL or partner permissions |

**A Spring Security token is not a Vault token.** Both may look like bearer token strings, yet they have different issuers, audiences, semantics, and verification endpoints. Never take a user's JWT from the `Authorization` header and drop it into `X-Vault-Token`. Conversely, never put a Vault token into a JWT or response returned to users.

Cases requiring Vault access under **per-user identity** can exist, yet they demand an explicit design: identity mapping, policies, delegation bounds, and dedicated auditing. It does not appear automatically simply by having both Spring Security and Spring Vault in the project.

### 6.1. The "Confused Deputy" Risk

If a REST endpoint lets any caller ask to "read the secret at a caller-supplied path," an attacker can abuse the service's broader Vault permissions to read secrets the attacker is not directly authorized to see. Vault only sees a valid **workload token**; if the path falls within policy, Vault may return the secret.

Therefore:

1. Business APIs must control **who may request an action**, and never let callers supply arbitrary Vault paths.
2. Workload Vault policies must grant only the exact paths/operations needed.
3. Retrieved secrets must be consumed inside internal adapters, never serialized into API responses.
4. In multi-tenant systems, enforce ownership and data boundaries in the business layer rather than relying solely on a shared scope.

This illustrates why Spring Security and Vault policies **complement** each other rather than replacing one another.

## 7. Choosing Libraries by Use Case

| Scenario | Suitable Choice | Why? |
|---|---|---|
| 3 API keys to configure an HTTP client at startup | Spring Cloud Vault or Spring Vault at bootstrap | Convenient property loading; must plan refresh/rotation |
| Call Transit encrypt for each sensitive record | Spring Vault directly | Each request has its own input and ciphertext response; it is a runtime operation |
| Issue short-lived PKI certificates and reload mTLS | Spring Vault directly + TLS context management | Involves CSR/private key, certificate TTL, and reload workflow |
| Need leased dynamic DB credentials | Spring Vault / `SecretLeaseContainer` or compatible Spring Cloud Vault integration | Must manage leases and cycle pools when new credentials arrive |
| REST API must only allow users with order scope | Spring Security | Authenticates callers and checks business permissions |
| REST API must authenticate callers, then use an API key from Vault | Spring Security + Spring Vault (or Spring Cloud Vault) | One layer guards inbound calls; the other supplies secrets for outbound calls |
| Only need to protect a REST API, no Vault usage | Spring Security | No need for Vault dependencies if unused |
| Batch job handles no user requests yet needs secrets | Spring Vault or Spring Cloud Vault | Workload still authenticates to Vault; HTTP security filters are not necessarily needed |

Quick selection guide:

~~~mermaid
flowchart TD
    START{"Which problem are<br/>you solving?"}
    START -->|"Authenticate/authorize callers"| SEC["Spring Security"]
    START -->|"Load config properties from Vault"| CLOUD["Spring Cloud Vault"]
    START -->|"Call Vault APIs at runtime"| VAULT["Spring Vault"]
    CLOUD --> MORE{"Need Transit/PKI or<br/>input-driven runtime calls?"}
    MORE -->|"Yes"| VAULT
    MORE -->|"No"| DONE["Configuration, lifecycle, rotation"]
    SEC --> MIX{"Does business logic also need secrets?"}
    MIX -->|"Yes"| CLOUD
    MIX -->|"Needs runtime operations"| VAULT
~~~

A system using multiple libraries still needs **one clear model**: where secrets are first fetched, which module holds references, who refreshes them, and who handles credential expiration.

## 8. Combining All Three in One Spring Boot Service

A practical design can divide responsibilities as follows:

| Stage | Component | Behavior |
|---|---|---|
| Pod startup | Kubernetes and Vault auth | Supplies workload identity; Vault issues a token under a scoped role |
| Config preparation | Spring Cloud Vault | Reads permitted KV properties per config context |
| Spring bean creation | Spring container | Binds `@ConfigurationProperties`; initializes required clients/datasources |
| Incoming HTTP request | Spring Security | Verifies JWT, roles/scopes, and resource permissions |
| Business logic | Business service | Uses loaded properties, or calls `VaultOperations` when needed |
| Runtime Vault API | Spring Vault | Calls KV/Transit/PKI/Database; handles HTTP/session/leases per integration |
| Vault access decision | Vault server | Evaluates policies; engine returns secret or error |
| Target service | Payment provider / Database | Verifies credentials presented by the application |

### 8.1. Least-Privilege Policy Design

Suppose `orders-service` may only read one KV key and encrypt with Transit:

~~~hcl
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}

path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

This policy does not grant `transit/decrypt/orders-pii` or read access to other services' secrets. The application still needs Spring Security to restrict which callers may trigger business flows using those capabilities. A Vault policy also does not create Vault auth roles or Kubernetes ServiceAccounts on its own.

### 8.2. Vault Auth Config vs. Spring Security Config

Two examples of property blocks like these may appear in the same project:

~~~yaml
spring:
  cloud:
    vault:
      authentication: KUBERNETES
      kubernetes:
        role: orders-role
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.test/realms/shop
~~~

`spring.cloud.vault.authentication` specifies the strategy for **the service logging into Vault**. `spring.security.oauth2.resourceserver.jwt.issuer-uri` specifies the issuer **the service uses to validate JWTs from callers**. Both authentication systems might share identity infrastructure in specialized architectures, yet this configuration does not automatically bridge their permissions.

For an application using Spring Vault directly without the Spring Cloud Vault starter, client beans and auth methods must be configured through the appropriate mechanism; do not expect `spring.cloud.vault.*` properties to take effect if the Spring Cloud Vault module is absent.

## 9. Tokens, Leases, Rotation, and Refresh: What Does Each Layer Control?

| Resource / Lifecycle | Related Mechanism | Application Responsibility |
|---|---|---|
| Caller's JWT/access token | Spring Security verifies and rejects expired/wrong-issuer or audience tokens per config | Never use caller JWTs as Vault tokens; return 401/403 at the right layer |
| Workload's Vault token | Vault auth method issues token; Spring Vault `SessionManager` uses/manages lifecycle per implementation | Handle expired/revoked tokens, re-login or fail appropriately |
| Static KV v2 secret | KV stores versioned data; versions do not expire external keys automatically | Refresh properties/caches/clients upon rotation; revoke old key at issuer |
| Dynamic Database credential | Secrets engine issues lease TTL and supports renew/revoke per config | Request fresh credentials on time, cycle datasource/pool, handle transactions |
| Transit key | Vault holds key versions and processes encrypt/decrypt | Restrict permissions, manage ciphertext, plan rewrap/re-encryption |
| PKI certificate | PKI issues certificates per TTL/role | Re-issue, reload TLS context, and monitor expiration |

**Spring Vault's `LifecycleAwareSessionManager` does not mean every secret has been renewed.** The token used to call Vault has its own lifecycle, whereas credentials issued by the Database engine carry their own leases. `SecretLeaseContainer` can track configured secrets, yet it does not automatically guarantee HikariCP, HTTP clients, or TLS contexts have adopted the new credentials.

If Spring Cloud Vault loads a password into `Environment` at startup, updating the password in Vault **does not automatically replace open connections**. You need a refresh strategy, bean restart/rebuild, or pool rotation aligned with uptime needs. Testing the cutover is far more valuable than only testing that the new value can be read.

## 10. Commonly Confused Errors Between Spring Security and Vault

| Symptom | Where to Check First | Interpretation |
|---|---|---|
| HTTP 401 returned right at the REST API | Spring Security / JWT | Caller is unauthenticated or bearer token is invalid |
| HTTP 403 from REST API before entering service | Spring Security authorization | Caller lacks required scope/role/resource permission |
| Vault returns 403 on `kv.get` | Vault policy/role/token | Workload may have logged in successfully, yet lacks `read` on the exact KV v2 path |
| Vault returns 404 or null response | Vault mount/key/version | Wrong logical key, wrong KV backend, missing or deleted secret |
| App fails to start due to missing property | Spring Cloud Vault / config bootstrap | Cannot read Vault config, wrong context, missing mount/policy, or fail-fast |
| App starts, yet uses old API key | Cloud Vault property lifecycle or app cache | No client refresh/rebuild occurred after rotation |
| Java call to Vault times out | Network / TLS / client / Vault server | Broken DNS, network policy, CA, endpoint, or Vault outage |
| PostgreSQL rejects credentials | DB engine / lease / connection pool | Lease expired or pool still holds old credentials—not just Vault token |
| OAuth2 client credential expired | OAuth2 client/provider and storage | Needs a proper token fetch/update flow; storing it in KV does not renew it |

Do not blindly turn a Vault `403` into a REST `403` for end users: a Vault `403` describes **the workload's permission with Vault**. For a caller authorized to pay when infrastructure lacks a policy, the REST API can return an appropriate service error while internal logs record a safe error category for operations to resolve. Never let responses leak tokens, sensitive Vault paths, headers, or secrets.

### 10.1. Layer-Appropriate Observability

- **Spring Security:** API 401/403 rates, authentication types, method authorization failures; never log raw bearer tokens.
- **Spring Vault client:** Vault call counts, latency, token/renewal errors, 403/404/5xx counts, fallback/refresh counts; never log `X-Vault-Token` or secret payloads.
- **Spring Cloud Vault:** Config Data import errors at startup, loaded config contexts via safe metadata, refresh/rotation event counts, and binding errors.
- **Vault server:** auth/policy denials, audit devices, cluster/engine health, lease/TTL statistics as appropriate.
- **Target systems:** payment 401s and DB auth failures, nearing TLS certificate expirations; Vault returning a secret successfully does not prove the credential is still valid there.

A useful trace should show which path a business request took and where it failed, yet it must **never** carry tokens, secrets, private keys, Transit plaintext, or sensitive config values in span attributes, metric labels, or log messages.

## 11. Securing Bootstrap and Protecting Configuration

A fundamental question is **where the application gets its first secret to log into Vault**. If Spring Cloud Vault needs a hard-coded root token to read configuration from KV, the system has only relocated secret storage. The standard solution is **workload identity** via Kubernetes auth, properly provisioned/protected AppRole, or cloud IAM depending on infrastructure, with each workload bound to its own role and policy.

Deployment principles:

1. **Never commit credentials** to Git, container images, documentation, test fixtures, Dockerfiles, or pipeline logs. Use synthetic placeholders in examples.
2. **Proper HTTPS:** verify CA chains and hostnames for Vault, identity providers, and target services. Never disable TLS verification to work around configuration errors.
3. **Environment isolation:** `dev`, `test`, and `prod` must have independent roles, policies, and secrets. Never allow test apps to read production secrets.
4. **Limit configuration scope:** Spring Cloud Vault loads only needed contexts; Spring Vault calls only designed mounts/paths; never accept arbitrary paths from callers.
5. **Protect Spring Actuator:** restrict exposure and access for `/actuator/env`, `/actuator/configprops`, heap dumps, and diagnostic tools, as they can reflect sensitive configuration.
6. **Protect memory:** after reading KV, secrets still sit on the Java heap; minimize duplication and long caching, and never serialize secret objects or log `VaultResponse`.
7. **Failure planning:** if Vault or config import fails, decide explicitly whether the service may start or must fail closed; if Transit is mandatory, never store plaintext when Vault disconnects.

A short-lived Vault token is still dangerous if it gets logged or granted an overly broad `path "*"` policy. Identity control, permission scoping, and lifecycle must work together.

## 12. Testing the Right Layer Instead of Mocking Only One

A meaningful test suite should separate layers:

| Test Layer | Tooling | What It Proves |
|---|---|---|
| Spring Security unit/web slice | Spring Security Test + MockMvc, test JWTs | Requests missing tokens/scopes receive 401/403; method security enforces rules |
| Business logic | Mock `PaymentSecretReader` or `VaultOperations` | Service calls Vault only after authorization passes; never puts keys into responses |
| Spring Cloud Vault configuration | Spring context with test config source, test Vault instance when needed | Config Data import and binding from the right context; missing-secret handling |
| Spring Vault integration | Isolated Vault server/container with test KV v2, auth roles, and policies | HTTP API paths, tokens, KV versions, 403/404 errors, and TLS work |
| Secret lifecycle | Vault + appropriate Database/Transit/PKI test engine | TTL/leases, renew/reissue, encrypt/decrypt policies, certificate rotation |
| End-to-end | REST request + Vault + test mock provider/DB | Caller 401/403 behaves independently of Vault permissions; credentials work without leaking to output |

### Example Required Test Cases

1. **Unauthenticated caller:** `POST /orders/42/payment` without a JWT → Spring Security rejects before reading Vault.
2. **Caller missing scope:** valid JWT lacking `orders.write` → secret reader is never called.
3. **Caller has scope but does not own order:** business authorization denies; API key is not used to pay.
4. **Correct Vault role:** workload reads only `secret/data/prod/orders/payment`; other services' paths receive 403.
5. **KV v2 path:** `opsForKeyValue("secret", KV_2)` reads the exact key; deleted versions or missing fields are handled explicitly.
6. **Cloud Vault properties:** secrets load from the right context, are not exposed via actuator/logs, and the app reacts cleanly when Vault is unavailable at bootstrap.
7. **Rotation:** rotate an API key or DB credential; verify the client and connection pool actually use the new value, not just that `Environment` updated.
8. **Tokens/leases:** test token revocation and lease expiration independently; no infinite retries or fallback to insecure defaults.
9. **Transit/PKI if used:** encrypt succeeds with least privilege, decrypt is denied when unauthorized, and expiring certificates swap cleanly in the TLS context.
10. **Observability:** traces/logs/metrics and responses contain no raw JWTs, Vault tokens, API keys, database passwords, or private keys.

Mocks do not verify Vault server policies. A test confirming `@PreAuthorize` works does not prove the Spring Vault client logs in successfully either. Real boundaries must be tested in an isolated test environment before claiming the integration is secure.

## 13. Scenario Exercises

### Scenario A — Spring Security Added, Yet Secrets Still Leak

An API has `@PreAuthorize("isAuthenticated()")` and returns every field of a KV key at a caller-supplied path. Why is this dangerous? Any logged-in caller can abuse the workload's broader Vault policy to read secrets outside business scope. Design narrow-purpose endpoints, verify ownership, never accept arbitrary Vault paths, and never return secrets to clients.

### Scenario B — Spring Cloud Vault Loaded the New Secret, Yet DB Still Errors

Vault holds the new DB password and `Environment` refreshed, yet HikariCP keeps using old connections/credentials. This is a **datasource lifecycle** issue requiring pool replacement/eviction or a proper connection-handover mechanism. Updating a property does not guarantee SQL connections switch on their own.

### Scenario C — User JWT Is Valid, Yet Vault Returns 403

The user has the `orders.write` scope; `PaymentSecretReader` receives a Vault `403`. Check **the workload's role/policy** and KV v2 path `secret/data/prod/orders/payment`—do not alter the user's JWT permissions to fix it. Never use a root token to bypass the error.

### Scenario D — Only Need Encryption, Yet Adding Cloud Vault Doesn't Help

A service needs to encrypt sensitive data per request via Transit. Spring Cloud Vault helps load properties; it does not replace input-driven `transit/encrypt/<key>` calls. Use Spring Vault directly with `update` permission on the encrypt endpoint and protect plaintext in requests and responses.

### Self-Check Questions

1. What three distinct problems do `VaultTemplate`, `spring.config.import: vault://`, and `SecurityFilterChain` solve?
2. Why shouldn't a workload's Vault token be returned to a caller holding a valid JWT?
3. How does Spring Security returning 403 differ from the Vault server returning 403 on `kv.get`?
4. Can Spring Cloud Vault supply an API key to an HTTP client? When the key changes, which components must refresh?
5. Why is per-request Transit encryption usually a better fit for direct Spring Vault than `@Value`?
6. Can a Vault policy automatically protect user A's authorization over user B's order? Why or why not?
7. How can you test REST API authorization independently from Vault path authorization?

## Official References

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Secret Lease Container](https://docs.spring.io/spring-vault/reference/vault/secret-lease-container.html)
- [Spring Cloud Vault — Reference Documentation](https://docs.spring.io/spring-cloud-vault/reference/)
- [Spring Cloud Vault — Config Data Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)

> **Version Note:** Spring Security, Spring Vault, Spring Cloud Vault, and Spring Boot each have their own compatibility matrix; APIs and bootstrap mechanisms can vary across releases. Examples target the modern Spring Boot ecosystem to illustrate architectural principles; in practice, choose compatible dependencies, verify every property/path, and test against a real Vault server in a test environment.
