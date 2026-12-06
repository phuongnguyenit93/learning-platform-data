# Relationship Between the Spring Application, Client Library, and Vault Server

> **Chapter:** Spring Vault Map  
> **Focus:** Understand precisely what runs inside the Java application, what the Spring Vault library performs, and what only the HashiCorp Vault server has authority to decide.

## Learning Objectives

After this lesson, you can:

1. Diagram the architecture from a Spring `@Service`, `VaultOperations`/`VaultTemplate`, and HTTP/TLS connection to the Vault server, auth methods, policies, and secrets engines.
2. Explain how a Java call translates into a Vault API request, where **the client sends the request and the server decides whether to allow it**.
3. Distinguish Vault authentication of a **workload** from Spring Security authenticating an application's **end user**.
4. Understand the roles of `ClientAuthentication`, `SessionManager`, Vault tokens, TTL, and leases without confusing their lifecycles.
5. Write Spring code calling KV v2 via `VaultOperations` and read a minimal client configuration example.
6. Isolate failures at the application, client, connection, server, policy, or secrets engine layer, and design corresponding monitoring and integration tests.

## 1. Looking Through a Real-World Scenario

Suppose `order-service` is a Spring Boot application running on Kubernetes. The service needs to:

- Fetch a payment gateway API key from KV v2.
- Request PostgreSQL credentials with a TTL via the Database secrets engine.
- Ask Transit to encrypt a field that requires protection.
- Later, obtain an mTLS certificate from PKI.

Creating a `VaultTemplate` in Java **does not give the application ownership of the Vault server**. It only has a client that knows how to send HTTP requests. Vault lives in a separate process/system, enforces policies, and executes operations on configured secrets engines. Sharing the Spring ecosystem does not merge these three parts into a single process.

### 1.1. Deployment Boundary Diagram

~~~mermaid
flowchart LR
    subgraph JVM["JVM: Spring Boot Application"]
        B["Business service<br/>@Service / @Component"]
        O["VaultOperations<br/>VaultTemplate"]
        S["ClientAuthentication<br/>SessionManager"]
        H["HTTP client / TLS<br/>VaultEndpoint"]
        B -->|"Calls Java API"| O
        O --> S
        O --> H
    end

    W["Workload identity<br/>Kubernetes SA / IAM / AppRole"] --> S

    subgraph VAULT["HashiCorp Vault Server / Cluster"]
        A["Auth methods<br/>workload authentication"]
        P["Token + ACL policies<br/>path-based permission checks"]
        E["Secrets engines<br/>KV / Database / Transit / PKI"]
        U["Audit devices"]
        A --> P
        P --> E
        P --> U
    end

    H <-->|"HTTPS: /v1/..."| A
    H <-->|"HTTPS: /v1/..."| P
    E -.->|"Database engine may manage credentials"| D[("Target Database")]
    B -->|"Uses received credentials"| D
~~~

The arrow from `order-service` to Vault is **network communication**. The arrow between `@Service` and `VaultOperations` is an **in-JVM method call**. This distinction is decisive when analyzing failures, availability, latency, and security.

Not every engine connects to a target database: KV stores/reads data inside Vault; Transit performs cryptographic operations and returns results; the Database secrets engine may connect to the DB to create/revoke accounts; PKI issues certificates per CA/role configuration.

### 1.2. Responsibilities at Each Layer

| Component | Where Does It Run? | Responsible For | Cannot Do on Its Own |
|---|---|---|---|
| **Spring application** | Service JVM/process | Business logic, choosing when secrets are needed, using and protecting in-memory data, error handling | Cannot decide Vault policies; cannot extend credentials revoked by the target system |
| **Spring Vault client** | Library inside the JVM | Translating Java APIs into HTTP requests, data mapping, auth/session/token support, and engine calls | Does not store Vault secrets on the server; does not create policies or configure mounts |
| **HTTP client/TLS** | JVM and network | Connecting to the Vault endpoint, timeouts, TLS trust, sending headers/payloads | Cannot replace policies or control how the app uses plaintext |
| **Vault server** | Separate Vault cluster | Authentication, issuing tokens, enforcing policies, running engines, auditing, leases/revocation | Cannot manage copies of secrets inside the application's heap, logs, or cache |
| **Deployment platform** | Kubernetes/VM/cloud | Initial identity, networking, CA trust, runtime resources, and infrastructure RBAC | Cannot guarantee Java handles TTL/rotation correctly |
| **Target system** | PostgreSQL, partner APIs... | Actual permissions on final resources, credential validity, data connections | Does not necessarily know which Vault token was issued to the app |

When tracking down the root cause of an incident, ask: **did the error occur before sending HTTP, in transit, when Vault rejected the request, or after the secret arrived in the application?**

## 2. Where Does Spring Vault Sit in the Application?

### 2.1. What Spring Manages

The Spring IoC container typically holds shared beans. Business services simply inject the `VaultOperations` interface. `VaultTemplate` is the primary implementation of this interface and can be reused across requests when properly configured.

~~~mermaid
flowchart TB
    C["Spring @Configuration<br/>registers client beans"]
    V["VaultOperations interface"]
    T["VaultTemplate implementation"]
    M["SessionManager"]
    A["ClientAuthentication"]
    R["HTTP/TLS transport + VaultEndpoint"]
    F["PaymentSecretGateway @Service"]
    N["Other business services"]

    C --> T
    T -.implements.-> V
    F -->|"inject VaultOperations"| V
    N -->|"inject VaultOperations"| V
    T --> M
    M --> A
    T --> R
~~~

Key components:

- `VaultOperations`: interface providing operations like `read`, `write`, `delete`, and backend-specific APIs. Writing business code against the interface isolates dependencies and makes testing easier.
- `VaultTemplate`: synchronous implementation serving as the entry point to Spring Vault; orchestrates requests and responses with Vault. For reactive applications, Spring Vault provides a separate reactive API; synchronous `VaultTemplate` calls must not be treated as non-blocking.
- `VaultEndpoint`: describes the Vault server address, e.g., `https://vault.internal.example:8200`. This is an infrastructure URL, **not** a secret path.
- `ClientAuthentication`: strategy for collecting/exchanging login credentials to obtain a Vault token, depending on the authentication method.
- `SessionManager`: supplies tokens for subsequent calls and governs reuse/renewal/revocation depending on the implementation and token type.
- HTTP client: sets up TLS, connect/read timeouts, connection management, and executes requests. Newer Spring Vault versions offer different transport abstractions, while the client/server model remains unchanged.

**Adding the Spring Vault dependency does not mean you have a Vault server or a working client bean.** You must still configure the endpoint, auth, TLS, and beans via `AbstractVaultConfiguration`, compatible configuration mechanisms, or an appropriate starter.

### 2.2. Example Spring Vault Bean Configuration

This example illustrates bean structure in a test environment. The token is provisioned outside the process with minimal permissions; **never put root tokens, real tokens, or passwords in source code**.

~~~java
import java.net.URI;
import java.util.Objects;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class DemoVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "VAULT_TOKEN is required");
        return new TokenAuthentication(token);
    }
}
~~~

`AbstractVaultConfiguration` registers Spring Vault components, including `VaultTemplate` and an appropriate session manager for the configuration. The configuration above illustrates a **pre-issued token** so layer relationships are easy to see; in production, choose workload-based auth such as Kubernetes/JWT/cloud identity or AppRole according to your infrastructure trust model.

For a Vault using an internal CA, the HTTP/TLS connection also requires an appropriate truststore or CA trust configuration. Do not use `https` in name only while skipping certificate validation, and do not disable hostname verification when encountering TLS errors.

### 2.3. Where Business Code Actually Uses Vault

Assume an operator has mounted **KV v2** at `secret/` and stored logical key `prod/orders/payment` containing field `api-key`:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSecretGateway {

    private final VaultKeyValueOperations kv;

    public PaymentSecretGateway(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String loadApiKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Payment secret is missing");
        }

        Object raw = response.getRequiredData().get("api-key");
        if (!(raw instanceof String apiKey) || apiKey.isBlank()) {
            throw new IllegalStateException("Payment key field is missing");
        }
        return apiKey;
    }
}
~~~

`loadApiKey()` belongs to the application, while `kv.get(...)` is translated by Spring Vault into a request to Vault. The application does not need to attach `X-Vault-Token` itself or parse the entire KV v2 JSON structure inside the business service.

The code above intentionally **does not** cache or log the secret; caching/rotation policies must be chosen for your actual requirements. If the service receives the API key and sends it to the payment gateway, sending that request is the responsibility of the service and its partner HTTP client, not a function of the Vault server.

## 3. Which Layers Does a Java Call Pass Through?

### 3.1. End-to-End KV v2 Read Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant B as PaymentSecretGateway
    participant T as VaultTemplate / KV operations
    participant S as SessionManager
    participant V as Vault API
    participant E as Policy + KV v2 engine

    B->>T: get("prod/orders/payment")
    T->>S: Obtain token for session
    opt No valid token yet / re-login needed
        S->>V: Login via configured auth method
        V-->>S: Token + policy/TTL
    end
    S-->>T: Vault token
    T->>V: GET /v1/secret/data/prod/orders/payment
    Note right of T: X-Vault-Token header over HTTPS
    V->>E: Check read on exact API path
    alt Authorized and key exists
        E-->>V: Secret data + KV metadata
        V-->>T: HTTP 200 + JSON
        T-->>B: VaultResponse containing data
    else Denied or not found
        E-->>V: Denied / resource missing
        V-->>T: HTTP 403 / 404
        T-->>B: Empty result or corresponding exception
    end
~~~

Important details:

1. `"prod/orders/payment"` in `get("prod/orders/payment")` is the **logical key** for Spring Vault's KV v2 API.
2. `"secret"` is the **mount path** chosen by the administrator, not guaranteed to exist by default in every Vault instance.
3. The HTTP path to read KV v2 is `/v1/secret/data/prod/orders/payment`; the `data/` segment is a KV v2 API convention.
4. The policy checks `secret/data/prod/orders/payment` with capability `read`. **Paths in policies do not include the `/v1/` HTTP prefix.**
5. The response flows back through Spring Vault so the application can extract the needed field. Never manually prepend `data/` to the argument of the high-level KV `get` API.

Corresponding HCL policy example:

~~~hcl
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

This policy **does not** grant permission to list, modify, or delete keys, nor does it grant access to `secret/data/prod/other-service`. For KV v2, listing keys typically uses the `secret/metadata/...` path with the `list` capability, which is a separate permission.

### 3.2. HTTP Response Structure Differs from Business Data

A simplified KV v2 HTTP API response looks like:

~~~json
{
  "data": {
    "data": {
      "api-key": "demo-only-placeholder"
    },
    "metadata": {
      "version": 3
    }
  }
}
~~~

At the specialized `opsForKeyValue("secret", KV_2)` level, Spring Vault handles the KV v2 structure and returns data in a more convenient form for callers. If you use `vault.read("secret/data/prod/orders/payment")` from the generic API, you must understand how data is nested in Vault's response. Never confuse `metadata.version` with an API key's TTL: a KV version does not make the provider's key expire automatically.

## 4. Workload Authentication and Authorization Are Two Separate Checks

### 4.1. Who Logs Into Vault?

In the Kubernetes example, `order-service` has its own ServiceAccount. During login, the client can send workload identity proof to Vault's Kubernetes auth method. Vault verifies the conditions configured on the auth/role (such as allowed ServiceAccount and namespace) and then issues an appropriate Vault token.

~~~mermaid
sequenceDiagram
    participant K as Kubernetes workload
    participant S as Spring Vault ClientAuthentication
    participant V as Vault auth/kubernetes
    participant P as Vault policy + KV

    K->>S: Pod's ServiceAccount JWT
    S->>V: POST /v1/auth/kubernetes/login<br/>role + JWT
    V-->>S: Vault token + TTL + policies
    S->>P: GET /v1/secret/data/prod/orders/payment<br/>X-Vault-Token
    P-->>S: Allow / deny based on token
~~~

The `role` in the auth method maps an identity to Vault policies; `policy` restricts actions after login. A successful login **does not mean** the token can read every key or call every engine.

Do not hand a fixed root token to every pod. If one pod is compromised, its token permissions should only allow the minimal operations required by that workload.

### 4.2. Spring Security User Authentication Does Not Replace Vault Auth

Suppose a user sends a JWT to `order-service`'s REST API:

~~~text
User -> Spring Security -> OrderController -> PaymentSecretGateway
                                                    |
                                                    v
                                          Spring Vault client
                                                    |
                                                    v
                                               Vault server
~~~

The end user's JWT is checked by the application to decide **whether the user is allowed to create an order**. The workload's Vault token determines **which secrets the service may read**. These are two independent trust relationships:

- **Spring Security:** protects the business API from incoming users or client applications.
- **Vault auth and policy:** protects the Vault API from workloads or configured identities.

Never automatically forward an end user's bearer token as `X-Vault-Token`. If business requirements truly call for per-user Vault authorization, that is a different delegation design and must be analyzed separately.

### 4.3. Tokens Have Their Own Lifecycle

`ClientAuthentication` is the strategy for obtaining a token; `SessionManager` decides how tokens are supplied to `VaultTemplate`. Common Spring Vault implementations include:

| Component | General Behavior | Design Implication |
|---|---|---|
| `TokenAuthentication` | Uses an externally provisioned Vault token | Must protect initial token delivery and limit permissions/TTL |
| Kubernetes/AppRole/JWT/IAM auth | Logs in using the corresponding identity proof | Must configure roles/trust relationships and ensure proof stays valid |
| `SimpleSessionManager` | Fetches a token from the auth strategy; does not manage lifecycle refresh/revoke | Do not assume automatic token renewal |
| `LifecycleAwareSessionManager` | Capable of tracking and renewing eligible tokens and handling lifecycle on session close | Renewal depends on token type, TTL, and Vault policies |

`AbstractVaultConfiguration` typically configures `LifecycleAwareSessionManager`. However, not every token is renewable, and not every token is revoked by the same rules on client shutdown. Check the `VaultToken`/`LoginToken` type and auth method in the version you use.

In particular, **login token TTL** differs from **dynamic secret lease TTL**. A service can still be validly logged into Vault while DB credentials issued earlier by the engine have already expired. Connection pool and DB credential lifecycles must be handled separately.

## 5. How Does Spring Vault Call Secrets Engines?

Vault does not expose a single endpoint that does everything. Engines are mounted at administrator-chosen paths and follow different operational models:

| Java Use Case | Spring Vault API / Operation Style | Example Vault HTTP API | Typically Needed Permission |
|---|---|---|---|
| Read static KV v2 secret | `opsForKeyValue("secret", KV_2).get("prod/orders/payment")` | `GET /v1/secret/data/prod/orders/payment` | `read` |
| Obtain dynamic Database credentials | Read the engine's credential path | `GET /v1/database/creds/orders-reader` | `read` |
| Encrypt with Transit | Call Transit encrypt API via corresponding client/operation | `POST /v1/transit/encrypt/orders-pii` | `update` when only using an existing key |
| Decrypt via Transit | Call Transit decrypt API, control returned data | `POST /v1/transit/decrypt/orders-pii` | `update` |
| Issue PKI certificate | Call PKI operations or matching endpoint | `POST /v1/pki/issue/orders-client` | `update` |
| Kubernetes login | Kubernetes `ClientAuthentication` | `POST /v1/auth/kubernetes/login` | Auth role permitting that identity |

The paths `secret`, `database`, `transit`, and `pki` are **example mounts**. If an administrator mounts Transit at `encryption/`, actual endpoints start with `/v1/encryption/...`, and policies must match. Mount name, key name, and HTTP path are distinct pieces of information.

With Transit, the plaintext in an encrypt request must match the API format (usually Base64 of the original bytes); Vault keeps the key server-side and returns ciphertext for the application to store in its own datastore. PKI returns a certificate and sometimes the private key depending on whether the endpoint is issue or sign; the application/infrastructure must protect the private key and update the TLS context when the certificate changes.

### 5.1. Visualizing Three Different Return Payloads

~~~mermaid
flowchart TB
    S["Spring business code"] --> O["VaultOperations / VaultTemplate"]
    O --> V["Vault server + policy"]
    V --> K["KV v2"]
    V --> D["Database"]
    V --> T["Transit"]
    V --> P["PKI"]
    K --> RK["Secret data + version"]
    D --> RD["Username / password + lease TTL"]
    T --> RT["Ciphertext / signature / crypto result"]
    P --> RP["Certificate / chain / TTL<br/>possibly with private key"]
~~~

A KV read only retrieves stored data. The Database engine can generate new credentials with a lease; Transit performs cryptography without sending the key out to the application; PKI issues certificates by role. Therefore, `VaultResponse` wrappers or specialized engine APIs must be handled according to **each engine's semantics**, rather than forcing every response into a single immutable configuration model.

## 6. Where Do Spring Vault and Spring Cloud Vault Fit?

The two names sound similar, yet they serve different integration patterns:

| Question | Spring Vault | Spring Cloud Vault |
|---|---|---|
| Primary goal | Call Vault APIs from Java code | Bring configuration from Vault into Spring's configuration system |
| Typical usage | Inject `VaultOperations`, call KV/Transit/PKI at runtime | Configure `spring.config.import: vault://` and compatible `PropertySource` sources |
| Read timing | Decided by the service, often after startup | Usually during configuration preparation / startup; refresh depends on specific mechanism |
| Required permissions | Per path/API called by code | Per config path read by the integration |
| What to control | Runtime errors, timeouts, TTLs, callbacks, caching | Property source ordering and scope, fail-fast, refresh, and exposure via config endpoints |

Illustrative Spring Cloud Vault example using the **Config Data API** of compatible versions:

~~~yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-role
~~~

These values only illustrate configuration direction; you still need the dependencies, mount/context paths, Kubernetes auth configured on Vault, and valid CA trust. You cannot simply add `spring.config.import` and expect roles, policies, mounts, or service accounts to exist automatically.

Spring Cloud Vault may build on Spring Vault under its integration layer. **Loading secrets into `Environment` does not make the Vault server a bean inside the JVM.** When a secret changes, the application does not automatically recreate datasources or HTTP clients still using old credentials; a real refresh/rotation mechanism is required.

## 7. Technical Boundaries That Commonly Cause Confusion

### 7.1. Java Path, API URL, and Policy Path

~~~text
Vault server: https://vault.internal.example:8200
Mount:        secret/                      (KV v2)
Logical key:  prod/orders/payment
Spring call:  kv.get("prod/orders/payment")
HTTP API:     GET /v1/secret/data/prod/orders/payment
Policy path:  secret/data/prod/orders/payment
~~~

Do not use the external URL as the logical key, do not add `data/` twice, and do not put the `/v1/` prefix in ACL policies. With KV v2, the metadata path differs from the data path; granting `list` on metadata can expose secret names, so grant it only when needed.

### 7.2. Vault Is Not a Business Service's Database

A `get` call to Vault can return an API key for a service to call payments, but order records still belong in PostgreSQL or a business datastore. Do not design "on every user request, write the entire order under a KV path" as an application database.

When Database dynamic credentials are needed, Vault connects to the DB to issue credentials per engine configuration; the service then uses those credentials to connect to the DB. **These two network connections serve different purposes** and are managed by different components.

### 7.3. Vault Does Not Prevent Leaks After a Secret Is Returned

Vault governs API paths and capabilities. Once plaintext data reaches the JVM, application logging, exception handling, debug endpoints, thread dumps, memory dumps, caches, and downstream HTTP clients can all expose it. Therefore:

- Do not log raw `VaultResponse` objects or headers containing Vault tokens.
- Do not pass secrets into errors returned to end users.
- Provide only the required field to the component that needs it; avoid passing around an object bundling multiple secrets.
- Use TLS and verify certificate chains/hostnames for both Vault and target services.
- Do not put secrets into metric labels, trace tags, or broadly readable events.

### 7.4. Clustering/HA Does Not Eliminate Client-Side Failures

A Vault cluster may use HA, a load balancer, or a stable service address, yet the client still needs timeouts, bounded retries, and connection health handling. Write or credential-issuance operations are not always safe to retry blindly: understand endpoint idempotency, the possibility that a request succeeded before its response was lost, and the consequences of duplicate issuance.

Spring Vault reduces the effort of building an HTTP client; it does not replace failover architecture, downtime planning, or application recovery strategies.

## 8. Diagnosing Errors by Layer

When `PaymentSecretGateway.loadApiKey()` fails, do not assume every failure means "Vault is down."

| Symptom | Layer to Check First | Example Causes | Action |
|---|---|---|---|
| Missing `VaultOperations` bean | Spring configuration | Missing bean/config or autoconfiguration | Check dependencies, `@Configuration`, profiles, and startup conditions |
| Cannot resolve hostname / connect | Endpoint / network | Wrong DNS, port, network policy, proxy | Check connectivity from the pod to the Vault endpoint |
| TLS handshake fails | HTTP / TLS | Untrusted CA, hostname mismatch, expired cert | Fix truststore/certificate; never disable TLS checks |
| Login fails | `ClientAuthentication` / Vault auth | Wrong Kubernetes role, audience, token file, or trust config | Check workload identity and auth role configuration |
| HTTP 403 on read | Vault policy | Valid token, but missing `read` on exact KV v2 path | Compare path/API/capability; never use a root token to bypass the error |
| HTTP 404 / empty secret | Secrets engine or data | Wrong mount/key, KV v1/v2 mix-up, key missing or deleted | Verify exact mount and logical key |
| Token expired / revoked | Session / auth | TTL, policy change, non-renewable | Handle re-login or fail cleanly; monitor expiry |
| Old DB credential invalid | Secret lease / DB pool | Lease expired; pool hasn't cycled connections | Request new credentials, manage pool rollover |
| Transit payload error | Application / engine API | Invalid Base64, wrong key, missing encrypt permission | Check request and policy without logging plaintext |
| Timeout / 5xx error | Network / Vault / engine | Overloaded Vault, network disruption | Backoff + jitter, circuit breaker / bounded retries by operation type |

**Distinguish `403`, `404`, timeouts, and TLS errors in application handling.** For example, `403` indicates lack of authorization; retrying repeatedly with the same token rarely changes a policy. A `404` in KV can indicate a missing key. Connection errors are infrastructure failures and should not be converted into empty secret strings that let the app continue incorrectly.

For secrets required for authentication or encryption, prefer a **fail-closed** rule: when the required secret or permission cannot be obtained, reject the dependent operation rather than using a default password or saving plaintext.

## 9. Operational Implications: Fetch Timing, Caching, and Monitoring

### 9.1. Two Secret-Fetching Strategies

**Fetch at startup:** the application retrieves credentials once and builds clients/datasources. This can reduce runtime latency, but requires a refresh strategy when secrets rotate and a startup plan if Vault is temporarily unavailable.

**Fetch on demand at runtime:** the application gets fresher data and invokes Transit/PKI as business flows require, at the cost of an extra network hop, load on Vault, and potential errors during request processing. Appropriate cache TTLs, timeouts, and situational backpressure/rate limiting are needed.

Neither "call Vault on every request" nor "cache forever" fits every engine. Static KV, dynamic database credentials, Transit encryption, and PKI certificates each carry different constraints.

### 9.2. Observing Both Sides of the Connection

On the **application** side, monitor Vault request rates and latency, HTTP status breakdowns, login/renewal errors, cache miss counts, and proximity to credential/certificate expiration. Never record payloads containing secrets, tokens, or private keys in logs, traces, or metrics.

On the **Vault server** side, operate audit devices and metrics properly, monitor cluster health, auth errors, policy denials, and secrets engine health, and restrict log access. Enabling Vault-side auditing will not protect against a `logger.info(apiKey)` call in Java.

On the **target system** side, monitor database/partner authentication or TLS errors on the secret-consuming service. Vault may return a secret successfully while the credential at the target system has already been revoked or changed.

### 9.3. Responsibility Matrix During Rotation

| Event | Vault Server / Engine | Spring Vault Client | Application |
|---|---|---|---|
| Token approaching TTL | Enforces renewability/token limits | `SessionManager` may renew/re-login if config and token allow | Defines behavior when refresh fails |
| Partner API key changes | KV stores new version when operator updates it | Returns secret when read | Evicts old cache, switches key, coordinates revocation at partner |
| Dynamic DB credential lease expires | Engine revokes/expires per backend capability | Reads new credentials or manages leases when configured | Cycles connection pool/connections within lifetime |
| Transit key gets a new version | Engine manages key versions | Calls encrypt/decrypt/rewrap per API | Manages old ciphertext, checks allowed decryption versions |
| PKI certificate nearing expiry | PKI issues certificates per role/TTL | Calls PKI endpoint to issue/sign certificate | Loads new cert into TLS context and rotates connections |

## 10. Integration Testing to Confirm the Architecture Actually Works

Unit tests mocking `VaultOperations` verify that code selects the right key and handles error responses, but **do not prove** auth configuration, HTTP paths, or Vault server ACL policies. To test the full client/server relationship, you need a real, isolated Vault test environment (such as a test-only Vault container or dev instance).

A meaningful test plan:

1. **Bean wiring:** start the Spring context, confirm the service injects `VaultOperations` and uses the configured TLS client.
2. **Kubernetes/AppRole login:** use a valid test identity/role to obtain a scoped token; test that a different identity is denied.
3. **KV v2 path:** mount KV v2 and create `prod/orders/payment`, verify `kv.get(...)` reads the right field; then test wrong mount and missing key.
4. **Negative policy:** create a token that can only read orders keys, confirm it reads orders and receives `403` when requesting another service's path.
5. **Token lifecycle:** test an expired or revoked token, verify correct application/login/session behavior, and ensure dead tokens are not reused indefinitely.
6. **Other engines:** call Transit encrypt with an encrypt-only permission and verify decrypt is denied; if using Database/PKI, test credential leases/certificate TTLs.
7. **Network failures:** simulate Vault timeouts, lost connections, bad TLS, or 5xx responses; confirm bounded retries, zero payload leaks, and no plaintext fallback.
8. **Observability:** confirm logs/traces/metrics contain only safe metadata, and Vault auditing records operations per test configuration.

No tests need to be executed in this theory lesson; these are the scenarios to implement in hands-on exercises and pipelines once a Vault server and test accounts are available.

## 11. Diagram-Reading and Diagnostic Exercises

### Exercise 1 — Separating Responsibilities

A developer writes `vault.opsForKeyValue("secret", KV_2).get("prod/orders/payment")`. Identify:

- Who decides whether the request is permitted?
- Who turns the Java call into an HTTP API request?
- Who protects the secret once it sits on `order-service`'s heap?
- If the KV mount `secret/` does not exist, will adding a Maven/Gradle dependency fix it?

**Hint:** Vault server enforces policies; the Spring Vault client constructs the request; the application protects received data; the secrets engine mount must be created/configured on Vault.

### Exercise 2 — Valid Token, Yet Read Fails

A Kubernetes pod logs in successfully and holds a Vault token. The Java KV v2 read call returns 403. The current policy is:

~~~hcl
path "secret/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

Assuming mount `secret/` is KV v2, where might the error be? The HTTP path to read data is `secret/data/prod/orders/payment`, so the policy is missing the `data/` segment. A successful login only proves authentication; it does not automatically grant the right ACL path.

### Exercise 3 — Secret Is Correct, Yet the Service Still Fails

Vault successfully returns the new version of the API key; the payment gateway still returns 401 to the application. Layers to check: whether the new key is active at the third party, whether the payment client still caches the old key, whether the application sends the right header/endpoint, and whether an issuance or revocation step was missed. **Do not blame every 401 from a target system on Vault auth.**

## 12. Summary

A Spring application uses `VaultTemplate` in a clear **client–server** model: business code calls Java APIs, Spring Vault handles communication and sessions, while HashiCorp Vault authenticates workloads, enforces policies, and executes requests against the appropriate secrets engine. Server address, mount path, logical key, HTTP API path, and policy path are related concepts, but they are not interchangeable.

The key to having a Java application access Vault securely is that **all three layers must be right**:

1. **Application:** requests only the data/capabilities it needs, handles runtime errors, TTLs, caching/rotation, and protects secrets after receiving them.
2. **Spring Vault client:** configures endpoint, auth, session, TLS, and engine/version-appropriate APIs.
3. **Vault server:** configures auth methods, roles, policies, mounts, auditing, leases, and service health.

### Self-Check Questions

1. Where does `VaultTemplate` run, and why doesn't installing the dependency create a Vault server?
2. How do the roles of `ClientAuthentication` and `SessionManager` differ?
3. Given KV v2 mount `secret/` and logical key `prod/orders/payment`, state the Java call, HTTP path, and policy path.
4. Why isn't an end user's JWT in Spring Security automatically a Vault token?
5. How do a `403` on KV v2 read and an SSL handshake error point to two different layers?
6. Why doesn't successfully reading a secret guarantee that connecting to the database or partner API will succeed?
7. If a service needs to encrypt data via Transit without decrypting it, why is granting encrypt-only permission important?

## Official Documentation

- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Cloud Vault — Quick Start / Config Data](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)

> **Version Note:** Spring Vault, Spring Cloud Vault, and Vault server have multiple release branches. API names, authentication options, lifecycle management, and auto-configuration can change; always check the dependencies and documentation of the exact version you deploy. Paths in this lesson are illustrative examples for assumed mounts and roles.
