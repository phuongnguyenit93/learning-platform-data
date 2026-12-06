# What Is Spring Vault and the Secret Management Problem

> **Chapter:** Spring Vault Map  
> **Scope:** Understand why Java applications need centralized secret management, the roles of HashiCorp Vault and Spring Vault, and the overall picture of workload authentication, authorization, KV, tokens/leases, Transit, and PKI.

## Learning Objectives

After this lesson, you can:

1. Distinguish between a **secret**, regular configuration, and the identity of a workload.
2. Explain the risks of leaving passwords, API keys, or certificates in source code, configuration files, and unmanaged environment variables.
3. Describe the responsibility boundaries between **HashiCorp Vault**, **Spring Vault**, and **Spring Cloud Vault**.
4. Explain the flow of a Java application authenticating with Vault, receiving a token, being authorized by a policy to read a secret, and handling expiration.
5. Choose the right initial approach for KV secrets, dynamic secrets, Transit encryption, and PKI.
6. Read an example using `VaultOperations`/`VaultTemplate` and identify what needs to be added before production deployment.

## 1. The Problem: How Are Secrets Managed in a Java Application?

Suppose the `order-service` needs to connect to PostgreSQL, call a payment gateway, and authenticate with an internal service. A naive configuration might look like this:

~~~yaml
# application.yml — example that should NOT be used in a production system
payment:
  api-key: "example-secret-in-repository"
spring:
  datasource:
    username: "order_app"
    password: "example-db-password"
~~~

The example code contains no real keys, but organizing things this way raises a series of difficult questions:

- **Who can read it?** Anyone with access to the repository, build artifacts, pipeline logs, or deployment environment can see this value.
- **Where is the key rotated?** If a key is used across multiple services, replacing it requires finding every place it was copied and redeploying in a controlled manner.
- **How is it revoked?** When a key is leaked, it is not easy to determine which copies remain active or which applications are still using the old key.
- **Who accessed it?** A configuration file typically provides no centralized audit log tied to workload identity.
- **How is authorization handled?** Two applications that accidentally share credentials may receive more permissions than they actually need.
- **How are expiration and renewal handled?** Some credentials have a TTL or require periodic rotation, but application code does not track that lifecycle.

A **secret** is data that must be protected during access, storage, and use: database passwords, API keys, access tokens, private keys, certificates with accompanying private keys, signing keys, or encryption keys. By contrast, service names, timeouts, or environment names are usually **regular configuration**. Internal URLs or account usernames may also need restricted disclosure under organizational policy, though they are not treated the same as a private key by default.

An environment variable like `PAYMENT_API_KEY` may be better than committing a key to Git, yet **environment variables by themselves do not solve** provisioning, sharing, auditing, permission scoping, rotation, revocation, or preventing processes/users with sufficient privileges from reading the value. Kubernetes Secrets also require RBAC controls, encryption at rest, node-level access control, and a dedicated rotation workflow. These mechanisms can coexist with Vault.

## 2. What Are HashiCorp Vault and Spring Vault?

**HashiCorp Vault** is a service for identity-based secret management and cryptographic operations. Vault authenticates callers, enforces **policies** on the corresponding paths/APIs, manages secrets engines, and supports auditing. Depending on the engine, Vault can store static secrets, issue dynamic credentials, perform encryption operations, or issue certificates.

**Spring Vault** is a Java library in the Spring ecosystem that helps **applications communicate with Vault** using Spring APIs—specifically `VaultTemplate`/`VaultOperations`, `ClientAuthentication` mechanisms, and `SessionManager` session management. This library **does not replace the Vault server**, does not decide policies, and does not make a secret safe simply because it was read through a Java API.

**Spring Cloud Vault** integrates Vault with the configuration system of Spring Boot/Spring Cloud applications, allowing values from Vault to be loaded into the `Environment` and configuring the application according to the mechanisms of the Spring version in use. Spring Vault fits when direct Java interaction is needed; Spring Cloud Vault is convenient when the primary goal is a configuration source. A project can use both, provided the data lifecycle and where secrets enter application memory are clearly defined.

| Component | Primary Responsibility | Example |
|---|---|---|
| Vault server | Authentication, authorization, secrets engines, audit, TTL/revocation | Allowing only `order-service` to read secrets intended for itself |
| Spring Vault | Java API, client, token/session management, Vault operations | `vaultOperations.opsForKeyValue(...)` |
| Spring Cloud Vault | Integrating secrets into Spring configuration sources | Loading application startup configuration from Vault |
| Java application | Deciding when to fetch, use, clear references, or refresh secrets | Using credentials to create DB connections, handling expiration errors |
| Deployment platform | Providing the **initial identity** to the workload and secure connectivity | Kubernetes ServiceAccount, IAM, TLS, private network |

Vault's value comes from a **complete policy and operational system**, not merely from moving password strings out of `application.yml`.

## 3. Architectural Picture: How an Application Fetches Secrets at Runtime

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Java order-service
    participant I as Workload Identity Source
    participant V as HashiCorp Vault
    participant P as Policy / secrets engine
    participant D as Target Service
    A->>I: Obtain identity proof<br/>(e.g., ServiceAccount JWT/IAM)
    A->>V: Login using appropriate auth method
    V->>I: Verify proof (method-dependent)
    V-->>A: Vault token with TTL and policies
    A->>V: Read KV or request credential/crypto
    V->>P: Check path + capability
    P-->>V: Allow / deny
    V-->>A: Result or error
    A->>D: Use secret for its intended purpose
    Note over A,V: Monitor expiration, key rotation,<br/>revocation, and audit as needed
~~~

Step-by-step explanation:

1. **Identity bootstrap:** the workload needs trustworthy proof to get started. For example, a Kubernetes pod has a ServiceAccount token, or a cloud workload has IAM identity information. You should not replace the "how to get the password" problem with a static Vault root token stored in Git.
2. **Login:** Vault's authentication method (auth method) verifies that proof and issues a token with policies, TTL, and related attributes.
3. **Authorization:** every request to a Vault **path** is checked against capabilities such as `read`, `create`, `update`, `list`, or `delete`. A successful login **does not imply** permission to read every secret.
4. **Usage:** the application receives only the data it needs; once read, the data must still be protected in RAM, logs, exceptions, and target systems.
5. **Lifecycle:** tokens or dynamic credentials can expire, be renewed, or be revoked. Both the application and infrastructure must handle the impact on existing connections.

### The "Secret to Fetch Secrets" Problem

If you have to pass a broadly privileged Vault token into the environment just to read other secrets, the original problem has only been shifted. A sound design uses **workload identity**: the application proves it is the right workload using mechanisms already provided by the infrastructure; Vault maps that identity to a minimal role and policy.

There is no single bootstrap approach that fits every environment:

| Environment | Common Auth Approach | What Needs to Be Controlled |
|---|---|---|
| Kubernetes | Kubernetes auth with ServiceAccount token | Bind role to ServiceAccount, namespace, audience, and appropriate token lifetime |
| AWS/cloud | Machine-identity or IAM/JWT auth depending on platform | Trust relationship, role scope, and workload permissions |
| Off-cloud servers/batch jobs | AppRole or an appropriate machine-identity method | Protecting and delivering `SecretId`; TTL, use count, response wrapping if applicable |
| Local development machine | Scoped, short-lived token for testing | Never commit tokens, never use a root token for the application |

These options are **not equivalent** in their trust model; the corresponding auth method must be configured and verified on the Vault server.

## 4. Seven Core Concepts You Must Understand

### 4.1. Auth Method vs. Secrets Engine

- **Auth method** answers: *"Who are you, and should you receive a Vault token?"* For example, Kubernetes, AppRole, AWS IAM, or JWT.
- **Secrets engine** answers: *"What data or capability are you requesting?"* For example, KV, Database, Transit, or PKI.
- **Policy** answers: *"With this token, are you allowed to perform that action on that path?"*

For instance, a pod logs in via `auth/kubernetes/login`, receives the `orders-read` policy, and then reads the secret at `secret/data/apps/orders`. The auth path and the KV path serve two distinct purposes.

### 4.2. Mount Path, Secret Path, and API Path

A secrets engine is **mounted** at a configured path, such as `secret/`. Inside the mount is a logical key such as `apps/orders`. With **KV v2**, the HTTP API uses a `data/` segment when reading/writing data and `metadata/` when listing/managing metadata:

| Perspective | Example | Meaning |
|---|---|---|
| Mount | `secret/` | KV v2 engine enabled by the administrator |
| Logical key | `apps/orders` | Location of the secret within the engine |
| Reading data via HTTP API | `secret/data/apps/orders` | Path that the `read` policy must cover |
| Listing via HTTP API | `secret/metadata/apps/` | Path requiring `list` capability if listing is desired |
| Spring Vault high-level API | `opsForKeyValue("secret", KV_2).get("apps/orders")` | The library handles the KV v2 path differences |

Do not blindly prepend `data/` to the argument passed to the high-level KV API's `get`, as that easily produces the wrong path. With KV v1, API calls and version semantics differ from KV v2.

### 4.3. Policy and the Principle of Least Privilege

An HCL example for an application that **only reads** a single KV v2 secret:

~~~hcl
# Mount: secret/ (KV v2)
# Key:   apps/orders
path "secret/data/apps/orders" {
  capabilities = ["read"]
}
~~~

This policy grants no write, delete, or list permissions. If an application needs to read multiple keys, open only the specific branches required by its environment and business logic. For KV v2, the `list` capability applies to `metadata/` and can expose secret **names**, so do not add it out of habit. Some client mount/version auto-discovery operations also touch endpoints like `sys/internal/ui/mounts/...`: verify behavior and required permissions against your actual Vault/Spring Vault versions.

Note that policies control **API paths**; they cannot control how the application uses data *after* receiving the plaintext.

### 4.4. Token and Session

A **Vault token** is the credential the client sends in subsequent requests. It is associated with policies and time/permission limits. Spring Vault's **SessionManager** manages obtaining and reusing tokens; `LifecycleAwareSessionManager` can schedule token renewal when eligible and revoke the login token when the session closes. `SimpleSessionManager` does not automatically renew or revoke along that lifecycle.

Do not assume that "using Spring Vault" means every token renews indefinitely: renewability also depends on token type, auth method, maximum TTL, and server configuration. A token can be revoked unexpectedly, in which case re-authentication or appropriate error handling is required.

### 4.5. Lease, TTL, and Dynamic Credentials

A **lease** represents the lifecycle of a dynamically issued secret—for example, a database username/password generated for an application by the Database engine. A lease has an ID, a TTL, and renewal/revocation behavior determined by the engine's capabilities. When a lease expires or is revoked, the credentials may no longer be valid.

Distinguish three cases:

| Case | Where Is the Expiration? | Consequence |
|---|---|---|
| Static KV secret | Usually no automatic lease on the KV value | Rotate keys via a dedicated workflow; a KV v2 version is **not** a credential TTL |
| Vault login token | Token has its own TTL and renewal policy | Client may need to renew or log in again |
| Dynamic database credentials | Lease and TTL of the credentials issued by the engine | New connections need new credentials; the connection pool must account for rotation |

**Token TTL** and **secret lease TTL** are two separate clocks. Renewing a token does not automatically extend the lifetime of issued Database credentials; renewing credentials does not automatically switch active connections to the new account either.

### 4.6. Audit

Vault provides audit devices to record requests and responses for traceability. Auditing depends on Vault-side configuration, log storage infrastructure, and log access permissions. Having audit enabled does not permit an application to print tokens, secret payloads, or private keys to logs. Monitor failed reads, authentication counts, error rates, and renewal status using **appropriate metadata**, minimizing sensitive information.

### 4.7. TLS and Trust Boundaries

Applications should connect to Vault over **HTTPS with certificate verification**; configure CA trust properly and never disable hostname/chain verification just to "make it work." Vault can store data encrypted at rest, but once an application is authorized to read a KV secret, plaintext still exists on the application side. Vault does not replace process isolation, memory protection, log redaction, or minimizing the lifetime of sensitive data.

## 5. Working with Spring Vault from Java

`VaultTemplate` is the central implementation of the `VaultOperations` interface. It supports read/write/delete and secrets-engine-specific APIs; `ClientAuthentication` handles login, and `SessionManager` maintains the session. In a Spring application, the bean is typically registered once and injected via the `VaultOperations` interface.

The minimal example below **only illustrates how to connect in a learning environment**, assuming Vault is running at `https://vault.internal.example:8200` and the test token already has appropriate read permissions. In production, prefer workload-based authentication and HTTPS with a proper truststore:

~~~java
import java.util.Objects;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration
class VaultConfig {

    @Bean
    VaultOperations vaultOperations() {
        // Short-lived token for demo purposes; do not commit tokens to Git.
        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "VAULT_TOKEN is required");

        return new VaultTemplate(
            VaultEndpoint.create("vault.internal.example", 8200),
            new TokenAuthentication(token));
    }
}
~~~

With KV v2 mounted at `secret/` and logical key `apps/orders`, the application can read it as follows:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSecretReader {

    private final VaultKeyValueOperations secrets;

    public PaymentSecretReader(VaultOperations vault) {
        this.secrets = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String getPaymentApiKey() {
        VaultResponse response = secrets.get("apps/orders");
        if (response == null) {
            throw new IllegalStateException("Required Vault secret is missing");
        }

        Object value = response.getRequiredData().get("payment-api-key");
        if (!(value instanceof String) || ((String) value).isBlank()) {
            throw new IllegalStateException("Required secret field is missing");
        }
        return (String) value;
    }
}
~~~

For the example to work, the Vault side must **already have** the KV v2 engine, the corresponding key, a role/token with sufficient permissions, and a trusted TLS connection. Spring Vault does not automatically create secrets or policies from a `get` call. The code above handles a missing secret, but does not address refresh lifecycles, retries, caching, or how the key is used in the payment system; those are separate design decisions.

> **Why use `opsForKeyValue`?** This API takes the mount and KV version, keeping the code focused on the logical key. If you call `vaultOperations.read("secret/data/apps/orders")` directly, the author must understand and unpack KV v2's nested `data` response structure—a very common source of confusion when migrating from KV v1 to v2.

### When to Use `VaultTemplate` vs. Auto-Configuration?

- **Business-driven reads/writes at runtime:** use `VaultOperations` and specialized APIs such as `opsForKeyValue`, Transit, or PKI; keep tight control over where data is read, errors, and lifecycle.
- **Loading configuration at application startup:** consider Spring Cloud Vault together with the import/configuration mechanisms compatible with your Spring Boot version. Define a refresh strategy when secrets change.
- **Specialized operations with limited abstraction support:** use the client API appropriate for your Spring Vault version, while still maintaining authentication, TLS, timeouts, and permission scoping.

Do not use Vault as a business database for storing records with high read/write throughput. A secret store is designed for policy-governed secret management and cryptographic operations; transactional data still belongs in an appropriate database system.

## 6. Key Feature Groups in the Vault Ecosystem

### 6.1. KV: Organized Static Secrets

KV is suitable for third-party API keys, client secrets, or pre-provisioned sensitive configuration. KV v1 keeps only the current value; KV v2 supports version history, metadata, and versioned delete/undelete operations. **Having versions does not mean keys rotate automatically**: you still need a workflow to issue new keys, update dependent applications, and revoke old keys at the origin system.

Example layout:

~~~text
secret/                       (KV v2 mount)
  apps/orders                 (logical key for order-service)
  apps/inventory              (logical key for inventory-service)
  shared/payment-gateway      (only if sharing is genuinely needed)
~~~

Separate namespaces by environment, application, and permission level. A service should not be allowed to read all of `secret/*` simply because "all secrets live in the same Vault."

### 6.2. Dynamic Secrets: Shortening Credential Lifetimes

With the Database secrets engine, Vault can issue a username/password per role with a TTL. This reduces reliance on a single shared, long-lived database password. However, the database still requires properly configured roles/permissions, and the application connection pool needs a mechanism to recreate connections when credentials change. Spring Vault provides the interaction primitives and lifecycle helpers, but cannot by itself guarantee zero transaction disruption when a secret expires.

### 6.3. Transit: Cryptography as a Service

**Transit** accepts encryption/decryption, signing/verification, or related cryptographic requests while keeping keys managed inside Vault. Key point: Transit **is not a storage layer for business plaintext/ciphertext**. For instance, the application sends plaintext over TLS to be encrypted, receives ciphertext, and stores that ciphertext in its own database.

~~~mermaid
flowchart LR
    A["Java Application<br/>with data to protect"] -->|Encryption request over TLS| T["Vault Transit<br/>manages keys"]
    T -->|Returns ciphertext| A
    A -->|Stores ciphertext| D[("Application Database")]
    D -->|Reads ciphertext| A
    A -->|Decryption request when authorized| T
    T -->|Returns plaintext| A
~~~

Policies should separate `transit/encrypt/<key>` and `transit/decrypt/<key>` permissions when a workflow only needs one direction. Transit reduces the need to put encryption keys inside the app, though Vault still sees the input data per the service protocol; TLS, policies, and log redaction remain mandatory.

### 6.4. PKI: Issuing Short-Lived Certificates

The **PKI secrets engine** can issue X.509 certificates by role with constraints on domains, TTL, and certificate type. For example, a service is issued a client certificate for mTLS; as expiration approaches, it must obtain a new certificate, update its TLS context/keystore, and manage existing connections. PKI is not just "reading a certificate file": issuance, renewal, revocation, and certificate distribution must coordinate with the system using TLS.

### Quick Selection Map

| Application Requirement | Appropriate Vault Feature | What the Application Must Manage |
|---|---|---|
Read a static API key | KV v2 | Versions, rotation, caching, missing keys |
| Issue DB accounts per workload | Database dynamic secrets | Lease, connection pool, TTL |
| Encrypt data before saving to DB | Transit | Encrypt/decrypt policies, ciphertext, timeouts |
| Issue certificates for mTLS | PKI | CSR/key handling, TTL, certificate replacement |
| Let a workload log in securely | Auth method + policy | Identity bootstrap, token/session, revocation |

## 7. Common Deployment Errors and Handling Principles

| Situation | Common Cause | How to Handle |
|---|---|---|
| HTTP 403 / permission denied | Policy missing capability; wrong KV v2 path; role assigned wrong policies | Check token role, actual path, and `read` permission on `secret/data/...`; do not blindly widen with `*` |
| HTTP 404 or empty secret | Key does not exist, different mount, KV v1/v2 mix-up, deleted version | Verify mount, logical key, and version; distinguish from 403 |
| Token expired / revoked | TTL, non-renewable, session config, role modified | Design valid re-login/renewal; monitor expiration; avoid hard-coded tokens |
| DB credentials no longer work | Lease expired or revoked; pool still holds old connections | Refresh credentials and cycle the pool in a controlled way; test rollover |
| Timeout, 429, or transient 5xx errors | Network issues, busy Vault, rate-limiting/HA conditions | Use sensible timeouts, bounded retry with backoff + jitter; classify safe operations before retrying |
| TLS handshake error | CA/hostname/certificate mismatch | Fix truststore/certificate chain; never disable TLS verification |
| App runs, but secret leaks into logs | Logging full config, requests, exceptions, or HTTP debug output | Redact, reduce sensitive log levels, restrict log read access |

**Do not turn every Vault error into "secret does not exist."** `403` signals denial; `404` typically relates to the resource/path; timeouts and `5xx` are communication/service failures; each case requires a different response. For systems that depend on a secret to authenticate, explicitly **fail closed** when mandatory information cannot be retrieved, rather than silently falling back to insecure defaults.

Do not place a Vault call on every user request just because `VaultTemplate` is available. Consider in-memory caching with an appropriate TTL, the impact of rotation, startup behavior when Vault is unavailable, and access limits. Caching a secret too long can delay revocation; not caching at all leaves the system vulnerable to latency and outages.

## 8. An End-to-End Design Scenario

Requirement: `order-service` runs on Kubernetes, uses a static payment-gateway API key, and needs to encrypt a sensitive field in the database.

1. **Configure permissions on Vault:** enable KV v2 at an appropriate mount; store the API key under a logical key dedicated to orders; create a Transit key for order data; write a policy granting only `read` on KV and `update` on the appropriate Transit endpoint. Distinguish paths and capabilities accurately per engine API.
2. **Identify the workload:** configure Kubernetes auth and bind a role to `order-service`'s ServiceAccount and namespace; the application derives its identity from the pod without embedding a root token.
3. **Connect from Java:** configure trusted HTTPS, `ClientAuthentication`, and `SessionManager`, then inject `VaultOperations` into the services that need it; check Spring Vault version compatibility.
4. **Execute business logic:** fetch the API key only when needed according to the defined caching strategy; call Transit to encrypt before saving data; restrict who has permission to decrypt.
5. **Operate:** define the API key rotation workflow, token TTL/renewal policy, Vault error monitoring, and auditing; test pod restarts, token revocation, Vault timeouts, and reading old data after key rotation.

In this design, secrets still appear in application memory when needed. The main benefit is a **centralized control point for identity, permissions, lifecycle, and observability**, reducing long-lived copies and limiting the blast radius when a single workload is compromised.

## 9. Testing and Production Readiness Criteria

A meaningful integration test needs a real Vault instance in an isolated test environment (such as a Vault dev server or a test container used solely for testing), creating test mounts/roles/policies/secrets and verifying **both the success path and the denied path**. Unit tests mocking `VaultOperations` are useful for service logic, but do not prove that the auth method, policy paths, or KV v2 compatibility work.

Minimum scenarios to test:

1. A workload with the right role can read the right secret; a different workload receives `403`.
2. A missing key or field is handled as a configuration/business error as designed, never silently returning an empty value.
3. Token expiration/revocation is handled cleanly without triggering an infinite login loop.
4. Credentials/leases are replaced upon expiration; old and new connections behave predictably.
5. A slow Vault, lost connection, TLS error, or rate limiting does not cause the application to leak data in logs.
6. No real secrets exist in Git, container images, documentation, logs, traces, metric labels, or external error messages.

Deployment checklist: **least privilege**, **workload identity**, **proper TLS**, **rotation/expiry strategy**, **audit/monitoring**, and a **recovery plan for Vault outages**. These conditions must be verified against the specific business domain; getting the Java example to compile proves only a small piece of the puzzle.

## 10. Summary and Self-Check Questions

Spring Vault is the Java integration layer that lets applications talk to HashiCorp Vault, primarily through `VaultTemplate` and `VaultOperations`. Vault solves secret management by combining identity verification, policies, secrets engines, auditing, and lifecycle management. Choosing KV, Database, Transit, or PKI depends on the type of data and behavior the application needs; no single "fetch secret" API solves every problem.

Answer these for yourself before moving on to the next lesson:

1. Why is moving passwords from `application.yml` to environment variables **not enough** to solve rotation and auditing?
2. What is the difference between an auth method, a secrets engine, a policy, and a token?
3. Given a KV v2 mount `secret/` and key `apps/orders`, what path must the read policy target? What key should the `opsForKeyValue` API receive?
4. Why can't Vault token expiration and a database credential lease be treated as the same thing?
5. When should you choose KV, Transit, or PKI, and why does using Transit not mean Vault stores your application's encrypted records?
6. How should an application react differently when Vault returns `403` versus a timeout?

## Official References

- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Vault Secrets Engines, KV v1/v2](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [HashiCorp Vault — How Vault Works](https://developer.hashicorp.com/vault/docs/about-vault/how-vault-works)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki)

> **Version Note:** Class names and API signatures may vary across Spring Vault, Spring Boot, and Vault releases. Examples in this lesson use common Spring Vault APIs to illustrate concepts; in practice, cross-check against your project's actual reference documentation and dependency versions.
