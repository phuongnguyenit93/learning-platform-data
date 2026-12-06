# Credentials, Cryptographic Keys, and Sensitive Configuration

> **Chapter:** Spring Vault Map  
> **Context:** In a Java application using Spring Vault, what you must decide before calling `VaultTemplate` is **what kind of data is being protected**, who is allowed to use it, how long it lives, and how it will be replaced or revoked.

## Learning Objectives

After this lesson, you can:

1. Distinguish between **credentials**, **cryptographic/signing keys**, and **sensitive configuration**; understand cases where these groups overlap.
2. Explain why a secret can still be leaked even after it is removed from Git, and trace a secret's path throughout the application lifecycle.
3. Choose the right roles for KV, Database, Transit, and PKI in HashiCorp Vault.
4. Design access permissions based on **workload identity**, API path, and intended operation; distinguish permission to read a secret from permission to ask Vault to perform a cryptographic operation.
5. Apply `VaultOperations`/`VaultTemplate` to read a KV v2 secret and invoke Transit in Java.
6. Plan rotation, TTL, revocation, error handling, monitoring, and integration testing for each secret category.

## 1. Why Classify Secrets Before Putting Them in Vault?

Consider an `orders-service` that receives orders, calls a payment partner, and stores customer information. The service might need:

- A PostgreSQL account password, or a dynamically issued database account.
- A payment gateway API key and an OAuth client secret.
- A bearer token to call another service.
- An encryption key to protect fields in the database, or the ability to **ask Vault to encrypt** without retrieving the key.
- A private key and X.509 certificate for mTLS.
- Connection strings containing a username/password, a keystore password, or client authentication configuration.

All of these relate to security, yet they **do not share the same storage model or lifecycle**. If you store everything as static strings under a single KV path, the application may work initially, but you will easily miss out on dynamic credentials, separated cryptographic permissions, and short-lived certificate issuance.

### 1.1. The Three Main Groups

| Group | Examples | If leaked, what can an attacker do? | Typically Appropriate Vault Mechanism |
|---|---|---|---|
| **Credentials** | DB password, API key, OAuth client secret, access token | Impersonate the application/user, call APIs, or access resources | KV for static values; Database for dynamic accounts; auth method for Vault tokens |
| **Cryptographic / signing keys** | AES key, HMAC key, private signing key, key-wrapping key | Decrypt, forge data/signatures, or break security boundaries depending on key type | Transit to use keys via API; PKI for certificate and related key lifecycles |
| **Sensitive configuration** | Database URL with password, connection string, keystore password, client certificate + private key config | Expose credentials or internal paths/infrastructure, increasing attack surface | KV v2 or Vault-integrated config source; split fields by access need |

These groups **can overlap**. A private key used in mTLS is both a cryptographic key and proof of client identity; a JDBC URL containing a username/password is both configuration and a credential. Classify by **usage and impact of disclosure**, not solely by variable name.

### 1.2. What Is Not Necessarily a Secret?

A database name, timeout, TCP port, Kafka topic name, and ordinary feature flags are not secrets by default. Public keys, public certificates, and CA certificates usually do not need secrecy; **their integrity and source of trust** still matter greatly. Sensitive personal data is not always a "credential"; it may require encryption, access control, and retention limits, yet you should not automatically dump entire customer records into Vault KV.

A starting rule of thumb:

> If knowing this value is enough to **impersonate**, **decrypt/sign on someone's behalf**, or **bypass a security boundary**, manage it as a secret. If it merely describes the system, evaluate **confidentiality, integrity, and availability** requirements separately.

To avoid confusion, keep three questions in mind:

1. **Authentication:** Who is the caller proving itself to be? For example, `orders-service` logs into Vault using a Kubernetes ServiceAccount JWT.
2. **Authorization:** What is that caller allowed to do? For example, a policy allows reading one KV key and calling `transit/encrypt`, but not `transit/decrypt`.
3. **Secret:** What data/capability needs protection? For example, a partner API key, or an encryption key held by Transit inside Vault.

## 2. Lifecycle and Places Where Secrets Can Leak

Threats do not end at "stored in a secure vault." A secret passes through many places before, during, and after the application uses it:

~~~mermaid
flowchart LR
    I["Origin / issuer<br/>secret / credential"] --> V["Vault<br/>stores or issues"]
    W["Workload<br/>identity"] --> A["Vault auth<br/>role + policy"]
    A --> T["Vault token<br/>bounded TTL"]
    T --> C["Spring Vault<br/>client"]
    V --> C
    C --> M["Application memory<br/>or TLS context"]
    M --> S["Database / API / target service"]
    R["Rotation / revoke<br/>ends lifecycle"] -.-> V
    R -.-> M
~~~

| Stage | Common Vulnerability | Mitigation |
|---|---|---|
| Creation or import | Weak keys generated, sent in chat/tickets, imported from personal machines | Generate securely, use controlled provisioning channels, limit who knows the value |
| Storage | Committed to Git, plaintext in backups, secrets shared across environments | Use Vault appropriately, isolate dev/test/prod, control backups and admin access |
| Application bootstrap | Hard-coded Vault root token, copying the same token across multiple pods | Use workload identity and an appropriate auth method |
| Transport | Unencrypted HTTP, disabling TLS certificate verification | Connect over HTTPS with proper CA trust and hostname verification |
| Runtime usage | Logging payloads, dumping env vars, caching secrets too long | Minimize copies, redact logs, limit in-memory retention time |
| Replacement / revocation | Old key remains in KV versions, old credential stays valid | Coordinate rotation with the issuing system; revoke/disable old values |
| Audit and incidents | Unknown which workload accessed a secret, logs accidentally contain secrets | Enable appropriate audit devices, protect logs, track errors via metadata |

**Moving secrets from `application.yml` to environment variables does not automatically solve the whole lifecycle.** Environment variables can appear in container specs, child process environments, diagnostic dumps, or operations dashboards depending on permissions. Kubernetes Secrets also require RBAC, encryption at rest, node/pod access restrictions, and a rotation policy. Vault can work alongside those mechanisms; it does not replace defense-in-depth at every layer.

Two trust boundaries must be drawn clearly:

- **Before receiving the secret:** Vault authenticates the workload, enforces policies, and checks the API path. Permission to read/sign/decrypt depends on the token, role, and engine.
- **After receiving the secret or plaintext:** the application itself is responsible for data in the heap, logs, HTTP requests, traces, caches, and downstream systems. Vault cannot prevent an authorized application from writing plaintext to its own logs.

## 3. Credentials: Who Is Logging In Where?

### 3.1. Do Not Confuse a Vault Token with Target-System Credentials

An application may use **two layers of credentials**:

1. **To call Vault:** the workload presents identity proof via an auth method (Kubernetes, AppRole, JWT/OIDC, cloud IAM depending on the environment). Vault issues a token bound to policies and a TTL.
2. **To call a target system:** the application reads an API key from KV, or obtains a temporary username/password from the Database secrets engine; the application uses that credential to connect to the payment gateway or database.

A Vault token does not become a PostgreSQL password, and renewing a Vault token does not automatically extend the lease of a Database credential.

~~~mermaid
sequenceDiagram
    autonumber
    participant App as orders-service
    participant Vault as Vault
    participant DB as PostgreSQL
    App->>Vault: Authenticate with workload identity
    Vault-->>App: Vault token + policies + TTL
    App->>Vault: GET database/creds/orders-readwrite
    Vault-->>App: Dynamic username/password + lease ID/TTL
    App->>DB: Connect using issued credentials
    Note over App,Vault: Monitor lease; refresh / renew when permitted
    Note over App,DB: Connection pool must handle credential expiration
~~~

### 3.2. Static Credentials: Typically Managed in KV

An API key issued by a third party usually has a lifecycle governed by that **third party**. Vault KV can store and deliver this value to the right workload, but it does not automatically call the third party to create a new key or revoke an old one.

Example logical layout for **KV v2**:

~~~text
Mount: secret/                    # KV v2 engine configuration
  prod/orders/payment             # logical key holding api-key
  prod/orders/partner-oauth       # logical key holding client-id, client-secret
  prod/inventory/supplier         # different key, different policy
  test/orders/payment             # test environment, separate credentials
~~~

This is better than stuffing multiple applications into one shared key `secret/data/shared/all`: if a service is allowed to read that key, it receives every field in the response. Vault policies operate at the **path/capability** level; they do not filter individual JSON fields by role within a single KV key.

KV v2 has versions and metadata, yet **a new version does not mean the old credential has been invalidated**. Older versions can remain accessible depending on retention and permissions; control version history and actively revoke old credentials at the issuing system.

### 3.3. Dynamic Credentials: Database Secrets Engine

With the Database secrets engine, Vault is configured to issue database credentials tied to a specific role, lifetime, and SQL privileges. The application reads an API path such as `database/creds/orders-readwrite`, receiving a username/password along with lease metadata.

These are **lease-governed credentials that can be issued and revoked**, very different from a long-lived password in KV. When a lease expires or is revoked:

- The credentials may no longer be accepted for new connections.
- The connection pool may still hold existing connections; the exact impact depends on the database, plugin, and how the pool manages connections.
- The application must have a way to obtain new credentials, establish new connections, and coordinate the rollover.

In Spring Vault, the `VaultOperations` API lets you read these dynamic paths; lease management is a separate lifecycle concern from the session used to maintain the Vault token. Never assume every returned credential renews indefinitely.

### 3.4. Tokens and OAuth Client Secrets Are Also Secrets

A **bearer token** generally lets whoever holds it act within the scope of its permissions, so it must be protected like a password until expiration/revocation. An OAuth `client_id` may be a non-secret identifier depending on client type; `client_secret` is a credential that must be protected. Access tokens, refresh tokens, and client secrets have different purposes, TTLs, and revocation mechanisms; do not store them all in a generic `token` field with a single rotation strategy.

For Vault itself, prefer **short-lived, least-privilege login tokens** issued to workloads by an auth method. Never put root tokens, unseal/recovery keys, or operator tokens into business applications.

## 4. Cryptographic Keys: Does Secrecy Lie in the Key or in the Ability to Use It?

A cryptographic key is not just a random string to be kept in storage; **who is allowed to use the key and for which operation** is just as important as knowing where the key resides.

### 4.1. Distinguishing Key Types

| Type | Role | What Needs Protection? |
|---|---|---|
| Symmetric key, e.g., AES | Same key used for corresponding encryption/decryption | **Key secrecy** and permission to use the key |
| HMAC key | Create/verify message authentication codes | HMAC key and MAC generation permission; separate verification use cases |
| Asymmetric private key | Digital signing or decryption depending on algorithm | **Private key**; permission to sign/decrypt |
| Public key / public certificate | Verify signatures or encrypt to a recipient | Primarily authenticity/integrity and distribution source; does not usually require secrecy |
| Data Encryption Key (DEK) | Encrypt business data | Plaintext DEK, lifetime, and wrapping mechanism |
| Key Encryption Key (KEK) | Wrap/unwrap DEKs | Unwrap permission; restrict root key usage |

**Encoding is not encryption.** Base64 merely represents bytes as characters; it does not make plaintext secret. Password hashing is also a different problem from reversible encryption: user passwords should be verified with a proper password hashing function (such as Argon2id or bcrypt with appropriate parameters), rather than stored in reversible form to be "decrypted at login."

### 4.2. Transit Encryption: Applications Use Keys via API

With the **Transit secrets engine**, Vault manages key material and accepts encryption, decryption, signing, or verification requests according to algorithm/key capabilities. Instead of handing Java an AES key to hold long-term in memory or configuration, the application sends data over TLS to be encrypted and receives ciphertext. Vault is not where business ciphertext records are stored; the application stores ciphertext in its own database or object store.

~~~mermaid
flowchart LR
    A["Java orders-service<br/>plaintext to protect"] -->|"Send base64-encoded<br/>plaintext over TLS"| E["Vault Transit<br/>encrypt/orders-pii"]
    E -->|"Return vault:vN:..."| A
    A -->|"Store ciphertext"| D[("Application Database")]
    D -->|"Fetch ciphertext"| B["Application authorized to decrypt"]
    B -->|"Call decrypt over TLS"| X["Vault Transit<br/>decrypt/orders-pii"]
    X -->|"Return base64 plaintext"| B
~~~

In the Transit API, the `plaintext` field of an encryption request is normally the **base64-encoded string of the original data**. The returned ciphertext uses Vault's format, such as a version prefix `vault:v1:...`. Do not strip the prefix yourself or treat the ciphertext as base64-encoded plaintext.

A policy can allow a service to **encrypt** without allowing it to **decrypt**. This is capability-based authorization—useful when a service only ingests data. Feasibility depends on designing the endpoints and business flow accurately.

### 4.3. Key Rotation and Encrypted Data at Rest

Rotating a Transit key creates a new key version for eligible operations, but it **does not automatically rewrite all existing ciphertext in the application's database**. Vault can decrypt older data using key versions that are still permitted; to update stored ciphertext, you need a `rewrap` or re-encryption workflow governed by design and policy. Configuring a minimum decryption version can render overly old ciphertext unreadable.

Never treat "encrypted" as an absolute guarantee of safety: protect requests carrying plaintext, restrict who can call decrypt, limit logging, and plan for timeouts, key recovery, and Vault availability. If the system must encrypt large volumes of data locally, evaluate **envelope encryption** with temporary DEKs wrapped by an appropriate KEK rather than sending all payload traffic through Transit.

## 5. PKI: Certificates, Private Keys, and mTLS Identity

For mTLS, a workload typically has:

- An **X.509 certificate** binding a public key to an identity and validity window.
- The matching **private key** to prove key possession.
- **Trust anchors / CA certificates** to verify the peer's certificate.

The private key is a secret; the public certificate is generally not a secret, though it must be verified. Vault's **PKI secrets engine** can issue and manage certificates by role: domains, validity period, certificate type, and other constraints.

Two deployment flows have different boundaries:

| PKI Flow | What Happens | What to Watch Out For |
|---|---|---|
| Vault generates the key and issues the certificate via `pki/issue/<role>` | Response may contain both the certificate and its private key | The private key traverses the API channel and enters client memory; storage and logging must be controlled |
| Application/infra generates the private key and sends a CSR via `pki/sign/<role>` | Vault signs the CSR and issues the certificate per the role | The private key can stay in a keystore/HSM or the key-generation environment without being sent to Vault |

A CSR is not automatically safe in every situation: verifying the requester's identity and enforcing constraints in the PKI role remain essential. Short-lived certificates must be **re-issued and reloaded into the TLS context**; simply "updating the secret in Vault" does not guarantee existing sockets or connection pools start using the new certificate.

## 6. Sensitive Configuration: The Boundary Between Configuration and Credentials

A Spring Boot configuration file may mix public values and secrets:

~~~yaml
# Structural illustration only; contains no real secrets
payment:
  endpoint: https://api.payment.example
  timeout: 3s
  api-key: "${PAYMENT_API_KEY}"  # placeholder, NOT a lifecycle management mechanism

spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: orders_app
    password: "${DB_PASSWORD}"
~~~

Rather than treating the whole file as a secret, identify which fields need to be governed in Vault. `endpoint` and `timeout` are usually normal configuration. `api-key` and `password` are credentials. `username` may be public by design or restricted depending on policy; what matters is how it pairs with a password or role to grant access. A JDBC URL with a password embedded in its query string must be treated as a secret and kept out of logs.

### 6.1. Designing Paths for Easy Authorization

Suppose Vault uses KV v2 mount `secret/`:

~~~text
secret/                         # mount name
  prod/orders/payment           # logical KV key
      api-key
  prod/orders/partner-oauth     # logical KV key
      client-id
      client-secret
  prod/notifications/smtp       # logical KV key for another service
      username
      password
~~~

For the logical key `prod/orders/payment`, the KV v2 HTTP API path to read data is **`secret/data/prod/orders/payment`**. Meanwhile, `VaultOperations.opsForKeyValue("secret", KV_2).get("prod/orders/payment")` takes the **logical key** without manually adding `data/`. Policies target the actual API path.

There is no per-field read permission inside a single KV document: if the same key holds both `api-key` and `client-secret`, any workload with `read` permission on that key receives both. Split them into separate KV keys if two groups of users or workloads require different permissions.

### 6.2. Spring Vault vs. Spring Cloud Vault

Two common usage patterns:

- **Spring Vault (`VaultOperations`/`VaultTemplate`):** the application calls Vault at the business logic point that needs a credential, or calls Transit/PKI APIs directly; convenient when you want explicit control over responses, errors, and timing.
- **Spring Cloud Vault:** integrates Vault data into the **Spring Environment/configuration** at the appropriate point during application startup. Check your Spring Boot/Spring Cloud Vault versions and supported configuration/refresh mechanisms; do not assume that changing a secret in Vault automatically updates beans or JDBC pools.

Both approaches require **workload authentication**, TLS, policies, and lifecycle design. Exposing secrets in the `Environment` can be convenient for configuration, but it also widens the surface of code/frameworks able to read those values—so protect management endpoints and config-inspection views accordingly.

## 7. Java Example: Reading Credentials and Calling Transit with `VaultOperations`

Assume an administrator has configured:

- A Vault endpoint running HTTPS with a certificate trusted by the client.
- Workload `orders-service` logs in via an appropriate auth method; the application is injected with a configured `VaultOperations` bean.
- KV v2 mount `secret/`, containing logical key `prod/orders/payment` with field `api-key`.
- Transit mount `transit/` with key `orders-pii`; the policy allows encryption but not necessarily decryption.

The code below demonstrates **two purposes with different lifecycles**: reading a static credential and asking Vault to encrypt data. Never embed a Vault token or encryption key in source code:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretService {

    private final VaultOperations vault;
    private final VaultKeyValueOperations kv;

    public OrdersSecretService(VaultOperations vault) {
        this.vault = vault;
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    // Only return the key to the component that needs it; do not log or serialize in responses.
    public String paymentApiKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Required payment secret is absent");
        }

        Object value = response.getRequiredData().get("api-key");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException("Required payment field is absent");
        }
        return key;
    }

    // Transit accepts base64-encoded plaintext, not raw plaintext.
    public String encryptCustomerReference(String plaintext) {
        String encoded = Base64.getEncoder().encodeToString(
            plaintext.getBytes(StandardCharsets.UTF_8));

        VaultResponse response = vault.write(
            "transit/encrypt/orders-pii",
            Map.of("plaintext", encoded));

        if (response == null) {
            throw new IllegalStateException("No Transit response");
        }
        Object value = response.getRequiredData().get("ciphertext");
        if (!(value instanceof String ciphertext) || ciphertext.isBlank()) {
            throw new IllegalStateException("No Transit ciphertext returned");
        }
        return ciphertext; // Store ciphertext in the application database.
    }
}
~~~

**Preconditions and limitations of this example:**

1. `VaultOperations` is configured elsewhere in the application; merely injecting it does not set up authentication or TLS trust.
2. `kv.get(...)` reads data using **KV v2**; Spring will not silently fix a wrong secret/mount or missing policy.
3. `vault.write("transit/encrypt/orders-pii", ...)` sends a request to Transit; the policy needs the right capability for the endpoint, typically `update`.
4. `encoded` is only a representation encoding (base64) of the plaintext and **must not be treated as ciphertext**; never log the request or input.
5. A Java `String` can remain in the heap until garbage collected; the application must minimize retention/duplication of secrets. The example does not address retries, caching, rotation, or payment gateway integration.
6. When decryption is needed, call `transit/decrypt/orders-pii` with the ciphertext and decode the base64 plaintext response; grant `decrypt` permission separately only to the workloads that genuinely need it.

This example uses a sufficiently low-level API so the relationship between path, payload, and permissions is clear. Depending on your Spring Vault version, engine-specific abstractions may also be appropriate; always check API signatures and official documentation for the version you run.

## 8. Designing Policies by Secret Type and Capability

A policy for `orders-service` that **only reads an API key and encrypts data** could look like this:

~~~hcl
# KV v2 mount secret/, logical key prod/orders/payment
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}

# Allow encryption only with Transit key orders-pii
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

This policy **does not** allow reading another service's secrets, listing KV metadata, or calling Transit decrypt. If a separate service needs to decrypt, create a dedicated role/policy for that service:

~~~hcl
path "transit/decrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

If `orders-service` uses Database dynamic secrets, a dedicated role can be granted `read` on `database/creds/orders-readwrite`. If it needs a certificate via PKI, the appropriate role may need `update` on `pki/issue/orders-client` or `pki/sign/orders-client` depending on the workflow. **Do not bundle all these capabilities together for every service** merely for deployment convenience.

A practical permission mapping table:

| Need | Reference API Path | Typically Required Capability |
|---|---|---|
| Read a KV v2 key | `secret/data/prod/orders/payment` | `read` |
| List KV v2 keys | `secret/metadata/prod/orders` | `list` (only when genuinely needed) |
| Obtain dynamic Database credentials | `database/creds/orders-readwrite` | `read` |
| Transit encrypt | `transit/encrypt/orders-pii` | `update` |
| Transit decrypt | `transit/decrypt/orders-pii` | `update` |
| PKI issue/sign certificate | `pki/issue/orders-client` or `pki/sign/orders-client` | `update` |

Each path column entry is only an **example based on the mount/role names used in this lesson**. Actual mount names may differ; policies and engine capabilities must be verified on the Vault server. Roles and policies should be bound to specific workload identities (Kubernetes ServiceAccount/namespace, cloud identity, AppRole, etc.), avoiding shared long-lived tokens.

## 9. How Rotation, Expiration, and Revocation Differ

**Rotation** replaces an active credential/key/certificate with a new value or version. **Expiration** is the state of becoming invalid once a lifetime elapses. **Revocation** is the proactive removal of access before or at the end of a lifecycle. Not every secret type supports all three behaviors in the same way.

| Type | Who Can Replace / Revoke? | What the Application Must Do |
|---|---|---|
| Partner API key in KV | API provider issues/revokes; admin updates KV | Refresh cache/config, support overlap window if provider allows; retire old key |
| Vault login token | Vault auth/token subsystem per role, TTL, renewability | Renew when eligible or re-login; react cleanly to revoked tokens |
| Dynamic DB credential | Vault Database engine and DB plugin per lease | Request new credentials, manage connection pool and open connections |
| Transit key | Vault/Transit manages key versions and key usage policies | Plan rewrap/re-encryption and decrypt old ciphertext within allowed versions |
| PKI certificate | Vault PKI and associated revocation/expiration mechanisms | Re-issue, swap keystore/TLS context, verify chain and expiration |
| Sensitive config without TTL | Config owner / source system | Watch for changes, roll out new version, support safe rollback |

### 9.1. Example: Zero-Downtime API Key Rotation

Suppose the payment gateway supports **two active keys simultaneously** for a transition window:

1. Issue a new key at the payment gateway with the proper scope.
2. Write a new KV version for `prod/orders/payment` so `orders-service` picks up the new key via a tested refresh strategy.
3. Verify instances are using the new key; monitor authentication errors from the partner.
4. Revoke the old key at the payment gateway once all application instances have switched over.
5. Confirm no stale copies remain in caches, pipelines, container images, overly permissive backups, or unnecessary KV version history.

If the partner does **not** support two keys concurrently, you need a different cutover plan accounting for potential downtime. Writing a new KV version does not automatically revoke the old key.

### 9.2. Token TTL Differs from Secret Lease TTL

The Vault token is used by the client to call Vault APIs. Dynamic database credentials can carry **their own lease**. Renewing the login token does not automatically increase the database lease TTL; when the lease expires, a still-valid Vault token will not keep the old DB password working. With Spring Vault, session management and secret lifecycle must be designed and tested separately according to your integration pattern.

### 9.3. Handling Temporary Vault Unavailability

There is no single caching/recovery policy that works for every secret:

- Pre-fetched static API keys can be held short-term if rotation/revocation risk is acceptable and memory-protection practices are clear.
- Tokens or credentials with a TTL can expire during an outage; keeping a stale copy indefinitely will not make them valid again.
- Transit encrypt/decrypt requires Vault availability if the application relies exclusively on Vault-side cryptography. Designing timeouts, bounded retries, and outage behavior is part of the SLA.
- PKI requires re-issuance before certificate expiration; runtime certificate replacement must be tested in practice.

When a mandatory secret cannot be retrieved or is no longer valid, the application should **fail closed** appropriately rather than accidentally falling back to a default password or skipping encryption.

## 10. Observability, Error Handling, and Integration Testing by Secret Group

### 10.1. Distinguishing Errors to Handle Them Correctly

| Symptom | What to Check | What NOT to Do |
|---|---|---|
| HTTP 403 from Vault | Wrong token/policy, missing permission on `data/` or Transit path | Do not switch to a root token automatically |
| HTTP 404 or missing field | KV key/version missing, wrong mount, missing role | Do not return an empty string by default and keep running |
| Token invalid/expired | TTL, revoked, auth method/session | Do not retry forever with the same dead token |
| DB lease expired | Dynamic credential/pool not rotated properly | Do not assume renewing the Vault token fixes it |
| Transit error | Wrong key path, invalid base64 request, missing capability, incompatible key/operation | Do not fall back to storing plaintext in the DB |
| TLS handshake failure | CA trust, certificate, or hostname | Do not disable TLS verification to "make it work" |
| Timeout, overloaded Vault, 5xx errors | Network connectivity, Vault/engine disruption | Do not retry infinitely or log requests containing plaintext |

Return errors externally using appropriate business codes/messages; never include Vault payloads, tokens, private keys, plaintext, or sensitive ciphertext metadata in user-facing exceptions. Internal logs must also follow data-protection policies.

### 10.2. Observing the System Without Leaking Secrets

Useful metrics: login success/failure rates, KV read error counts by category, Vault call latency, `403` frequency, Transit/PKI errors, proximity to token/lease/certificate TTL expiration, and rotation completion time. Only attach labels at the level of **service, operation type, status, and environment** after assessing sensitivity; never put tokens, plaintext, or paths containing personal data into metric labels.

Vault provides **audit devices** to support access auditing. They must be enabled and operated properly, protecting both the audit destination and log read permissions. Auditing does not replace application health metrics or client-side log scrubbing.

### 10.3. Integration Tests Worth Writing

An isolated test environment running a real Vault instance (such as a test-only Vault dev server or container) lets you verify actual policies and engines. Mocking `VaultOperations` only tests method-call logic; it does not verify auth methods, KV v2 paths, or Transit permissions:

1. Create a test workload identity/role with access solely to `secret/data/prod/orders/payment`; verify it can read the secret and another service receives `403`.
2. Create a KV v2 key with multiple versions; verify the application uses the logical key properly, handles missing keys/fields, and does not assume KV versions are TTLs.
3. Call Transit encrypt using a token that only has `update` on encrypt; verify **decrypt is denied** for that token; never print plaintext in test logs.
4. If using the Database engine, issue dynamic credentials and verify lease/TTL behavior and how the connection pool replaces credentials after expiration.
5. If using PKI, issue a short-lived certificate and verify the chain, TTL, and TLS context reload mechanism.
6. Test token revocation, Vault timeouts, TLS errors, and missing policies; confirm the application fails closed, applies bounded retries, and never leaks secrets in errors.

## 11. Design Exercise: Choosing the Right Storage and Permissions

A company has three workloads:

- `orders-api` receives customer information and **only needs to encrypt** data before saving it.
- `fraud-review` is permitted to **decrypt** a field for fraud investigations.
- `billing-job` connects to PostgreSQL to aggregate payments and uses an mTLS certificate when calling internal services.

Choose the appropriate mechanisms:

| Requirement | Suggested Implementation | Authorization Boundary |
|---|---|---|
| `orders-api` encrypts customer field | Transit `encrypt/customer-data` | Only `update` on the encrypt endpoint; no decrypt granted |
| `fraud-review` decrypts in a controlled way | Transit `decrypt/customer-data` | Separate role, full auditing, and least privilege |
| `billing-job` obtains DB username/password | Database dynamic credentials | `read` on role `database/creds/billing-report`; lease management |
| `billing-job` needs an mTLS certificate | PKI issue/sign by role | PKI role restricts identity, DNS/SAN, and TTL; private key management |
| Each service calls partner APIs with static API keys | KV v2 per service/environment | `read` on each exact KV key; rotation coordinated with partner |

Stress-test the design with two questions: "If `orders-api` is compromised, can it read `billing-job`'s API key or decrypt data?" and "When `billing-job`'s credentials expire, can the system re-issue them and cycle connections?" If the answers are unclear, the permission model and lifecycle are still incomplete.

## 12. Takeaways and Self-Check

**Credentials** prove identity or grant access to target systems; **cryptographic keys** enable encryption/signing/decryption operations; **sensitive configuration** holds values or context whose exposure must be restricted. Vault governs all three groups across distinct engines and policies, while Spring Vault provides Java APIs such as `VaultTemplate`/`VaultOperations` so applications can access and use them within granted permissions.

The takeaway is not merely "put secrets in Vault": you must define **who uses them**, **for which operation**, **where they come from**, **how long they live**, and **how they are revoked**.

Answer these before moving on to the next section:

1. Is a public certificate a secret? How does its accompanying private key differ?
2. Why shouldn't `client_id`, `client_secret`, access tokens, and refresh tokens all be treated as the same kind of value?
3. Can a Vault policy grant read access to individual fields inside a single KV v2 key containing three fields?
4. Why does Base64 not protect plaintext, and why must Transit ciphertext versions still be managed?
5. When a dynamic database credential expires, why is renewing the Vault login token alone not enough?
6. For an application that only needs to encrypt data, what Transit policy makes more sense than granting both encrypt and decrypt?
7. If you update an API key in KV without revoking it at the provider, what risk remains?

## Official Documentation for Further Reading

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultTemplate / VaultOperations](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [HashiCorp Vault — KV Secrets Engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)

> **Version Note:** Spring Vault API details, secrets engine endpoints/roles, and renewal behaviors can vary by version and actual configuration. Code and paths in this lesson are illustrative examples; verify against the documentation for the exact version you operate before applying to production.
