# Roadmap from Reading Secrets to Lifecycle Management in Applications

> **Chapter:** Spring Vault Map  
> **Scope:** Build a practical Spring Vault adoption roadmap for Java applications—starting with reading KV v2 via `VaultTemplate`/`VaultOperations`, then incrementally adding workload authentication, authorization, error handling, rotation, token and lease management, Transit, PKI, observability, and integration testing.

## Learning Objectives

After this lesson, you can:

1. Break HashiCorp Vault integration in a Spring application into **stages with clear completion criteria**, rather than stopping once `vault.read(...)` works.
2. Design the contract between the application and Vault covering auth methods, mounts, policy paths, secret schemas, TTLs, and rotation ownership.
3. Write a Java adapter that reads KV v2 via `VaultOperations`, handles missing secrets/fields, and avoids accidentally returning sensitive data to callers.
4. Distinguish the lifecycles of **Vault login tokens**, **static secrets in KV**, and **leased dynamic credentials**.
5. Plan cutovers for API keys, database credentials, and certificates without relying on the assumption that "changing a secret in Vault updates beans automatically."
6. Extend purposefully into Transit encryption, PKI, observability, and integration testing against a real Vault in an isolated environment.

## 1. From "Can Read a Secret" to "Can Manage a Secret"

Suppose an e-commerce `orders-service` needs an API key to call a payment gateway, a PostgreSQL username/password, and encryption for a customer data field. The dev team already has code reading KV:

~~~java
VaultResponse response = vault
    .opsForKeyValue("secret", KeyValueBackend.KV_2)
    .get("prod/orders/payment");
~~~

This is only the **initial technical milestone**. An application running reliably in production must also answer:

- Under **which identity** does the pod/VM log into Vault, and what permissions does its token receive?
- **Who** issues the `api-key` value, when is it replaced, and can old and new keys overlap?
- If Vault returns `403`, `404`, or a timeout, how does the payment operation fail?
- If the token expires while the API key is cached, what remains valid?
- If the Database secrets engine issues a username/password with a 15-minute lease, how does the **connection pool** transition to new credentials?
- When encrypting via Transit, if Vault is temporarily unavailable, is the application allowed to store plaintext?
- Who receives alerts, and how is access audited without writing secrets to logs?

The goal of this roadmap is to turn an **API call into controlled secret usage**, spanning issuance, distribution, usage, renewal, revocation, and verification.

### 1.1. Progression Map

| Stage | Question to Resolve | Required Outcome |
|---|---|---|
| **0. Classification** | Which secret types are needed and who owns them? | Secret inventory, sensitivity tiers, issuing sources, owners |
| **1. Establish trust** | How do workloads authenticate and receive permissions? | Auth role, least-privilege policy, TLS, verified mount and keyspace |
| **2. Proper KV reads** | How does Java call Vault and process responses? | `VaultOperations` adapter reading exact logical key/field without leaking secrets |
| **3. Failure handling** | How does the app behave when Vault does not respond? | Timeouts, error classification, bounded retries, fail-closed behavior, cache policy |
| **4. Static rotation** | How are new keys issued and old keys revoked? | Cutover workflow, client refresh, downstream verification, rollback |
| **5. Tokens and leases** | How are TTL-bound secrets renewed or re-issued? | Session lifecycle, lease handling, datasource/connection pool rollover |
| **6. Extended capabilities** | Is encryption or dynamic certificates needed? | Transit/PKI with least privilege and matching lifecycles |
| **7. Observability, testing** | How do you prove safety across changes and outages? | Metrics, auditing, integration tests, runbooks, and release criteria |

Stages can be adopted incrementally. Not every application uses Database dynamic secrets, Transit, or PKI. Yet once an app depends on them, it cannot skip their corresponding lifecycles, error handling, and tests.

~~~mermaid
flowchart LR
    A["0. Classify<br/>secrets"] --> B["1. Workload identity<br/>policy + TLS"]
    B --> C["2. Read KV v2<br/>from Java"]
    C --> D["3. Errors, cache,<br/>timeouts"]
    D --> E["4. Static secret<br/>rotation"]
    E --> F["5. Tokens and<br/>dynamic leases"]
    F --> G["6. Transit / PKI<br/>if needed"]
    G --> H["7. Audit, monitoring,<br/>integration tests"]
    H -.->|"Iterate in operations"| A
~~~

## 2. Stage 0 — Classify Data and Identify Owners

Before adding dependencies, create a list of **what the application genuinely needs**. For example:

| Data / Capability | Issuing Source | Vault Integration Approach | Who Handles Changes / Expiration? |
|---|---|---|---|
| Payment API key | Payment provider | KV v2 holding static secret | Integration owner issues/revokes key; App Dev refreshes HTTP client |
| PostgreSQL username/password | Database engine per role | Leased dynamic secret | Vault Ops/DBA manages role; App Dev updates datasource/pool |
| Vault login token | Vault auth method by workload identity | `ClientAuthentication`/`SessionManager` | Platform/Vault Ops manages role/TTL; client handles renew/re-login |
| Encrypt customer info | Vault Transit key | Call `transit/encrypt/...` | Security/Vault Ops manages key; App Dev stores ciphertext, handles errors |
| mTLS client certificate | PKI / CA | PKI issue/sign per role | Vault Ops manages CA/role; App Dev swaps TLS context and connections |
| Timeouts, public endpoints | Application configuration | Standard Spring config | App Dev/Platform; not necessarily secrets |

Details to lock down for each secret:

1. **Confidentiality:** who can read plaintext, and who may only request an operation such as encrypt?
2. **Scope:** single service/environment or shared? Never let multiple workloads share permissions just because they sit in the same cluster.
3. **Origin system:** does Vault itself issue/revoke the credential, or only hold a copy of a partner's key?
4. **Lifetime:** does the credential have a TTL, renewability, and max TTL? For static keys, who decides rotation timing?
5. **Expiration impact:** do payments fail, DB pools fail to open connections, or TLS handshakes fail?
6. **Failure policy:** when a mandatory secret is unavailable, does the app halt startup, reject requests, or enter an approved degraded mode?

Do not mix **non-sensitive configuration** with secrets just to make Vault hold every property. Ordinary URLs, retry counts, or feature flags can live in standard config. A URL embedding a password, private key, or bearer token must be treated as a secret.

## 3. Stage 1 — Establish Trust Boundaries Before Calling APIs

Three parties coordinate:

- **Workload/platform:** provides initial identity proof, such as a Kubernetes ServiceAccount JWT or appropriate IAM mechanism.
- **Vault server:** enables auth methods, configures roles/policies, secrets engines, auditing, and issues scoped tokens.
- **Spring Vault client:** logs in via the chosen strategy and sends HTTPS requests with the Vault token to required paths.

~~~mermaid
sequenceDiagram
    autonumber
    participant K as Kubernetes / Workload
    participant J as Spring Vault Client
    participant V as Vault Auth + ACL
    participant E as KV / Database Engine

    K-->>J: Workload identity proof
    J->>V: Login via auth method
    V-->>J: Vault token + policies + TTL
    J->>V: Request /v1/... with Vault token
    V->>V: Check path + capability
    alt Permitted
        V->>E: Execute operation
        E-->>J: Secret/result or lease metadata
    else Insufficient permissions
        V-->>J: 403 permission denied
    end
~~~

### 3.1. Designing Mount, Logical Key, and Policy Path

Assume Vault Ops enabled KV v2 at mount `secret/`:

~~~text
Vault endpoint: https://vault.internal.example:8200
Auth method:    auth/kubernetes
Vault role:     orders-role
KV v2 mount:    secret/
Logical key:    prod/orders/payment
Field:          api-key
Java API:       get("prod/orders/payment")
HTTP API:       GET /v1/secret/data/prod/orders/payment
ACL policy:     secret/data/prod/orders/payment
~~~

Minimal HCL policy for this operation:

~~~hcl
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

For **KV v2**, the data-reading path includes `data/`. Policy paths exclude the `/v1/` HTTP prefix. The `list` capability targets the separate `metadata/` endpoint and should only be granted when the application must list keys; knowing the key in advance and calling `get` does not require `list` permission.

Naming the mount `secret` is only an example; on another Vault instance, KV v2 might be mounted at `kv` or another path. Always verify the actual engine type and path rather than guessing from examples or source folder names.

### 3.2. Bootstrapping Should Not Create Another "Root Secret" in Git

Putting a Vault root token in `application.yml` lets the app read secrets, yet creates an overly broad, hard-to-revoke, easy-to-leak secret. Choose platform-appropriate **workload identity** and bind roles to exact identities and environments:

~~~yaml
# Deployment contract description, not Vault auto-configuration
workload: orders-service
environment: prod
serviceAccount: orders-runtime
authMethod: kubernetes
vaultRole: orders-role
kvMount: secret
allowedKey: prod/orders/payment
~~~

When using `AppRole` for servers/batch jobs, `SecretId` still requires protected delivery and TTL/use-count limits under your trust model. With cloud IAM/JWT, verify appropriate issuer/audience/role bindings. No single auth method universally fits every workload.

### 3.3. HTTPS Connections Must Be Verified

Spring Vault talks to the Vault server over an HTTP client, yet real environments must use **HTTPS with CA chain and hostname verification**. If Vault uses a private CA, configure a truststore/CA trust for Java instead of disabling TLS verification. Establish connect/read timeouts and pod-to-Vault network paths before permitting production traffic.

**Stage 1 completion criteria:** the authorized workload role logs in and reads the exact key; other workloads are denied; TLS is verified; no root tokens or real secrets exist in repositories, container images, or logs.

## 4. Stage 2 — Write a Secret-Reading Adapter with Spring Vault

In Spring, business services should depend on a single-responsibility adapter rather than scattering Vault paths across controllers. With `VaultOperations` injected and configured properly:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentKeyProvider {

    private final VaultKeyValueOperations kv;

    public PaymentKeyProvider(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public String requiredPaymentKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException(
                "Required payment secret is absent");
        }

        Object field = response.getRequiredData().get("api-key");
        if (!(field instanceof String key) || key.isBlank()) {
            throw new IllegalStateException(
                "Required payment key field is absent");
        }
        return key;
    }
}
~~~

This code **reads a secret** via the KV v2 API; it does not create the `VaultOperations` bean or auth roles itself. Operators must provision mounts, keys, and policies; client configuration must establish endpoint, TLS, and authentication. When calling `opsForKeyValue("secret", KV_2)`, `get(...)` takes the **logical key**—never add `data/` manually.

### 4.1. Never Return Secrets from Controllers

The application needs the API key to call the target system; callers only need the payment result and must never receive the key:

~~~java
import org.springframework.stereotype.Service;

@Service
public class PaymentService {
    private final PaymentKeyProvider keys;
    private final PaymentGatewayClient paymentGateway;

    public PaymentService(
            PaymentKeyProvider keys,
            PaymentGatewayClient paymentGateway) {
        this.keys = keys;
        this.paymentGateway = paymentGateway;
    }

    public PaymentResult charge(String orderId) {
        String apiKey = keys.requiredPaymentKey();
        return paymentGateway.charge(orderId, apiKey);
    }
}

// Interfaces illustrating the boundary with the payment provider.
interface PaymentGatewayClient {
    PaymentResult charge(String orderId, String apiKey);
}

record PaymentResult(String providerReference, boolean success) { }
~~~

`PaymentService` only passes the secret to the partner adapter. REST callers, audit logs, and business results never contain `apiKey`. In applications using Spring Security, controllers/services must also verify user permissions and ownership of `orderId`; the workload's Vault policy does not enforce end-user authorization.

### 4.2. When to Use `PropertySource` Instead of Direct API Calls?

If a secret is only needed when creating beans (such as a client configuration secret), Spring Cloud Vault can load values into `Environment` via Config Data import:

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
~~~

This example requires a **Spring Cloud Vault dependency compatible with Spring Boot**, properly configured contexts/mounts/roles, and standard TLS trust. Property sources are convenient at bootstrap, yet values already bound into beans or datasources do not automatically change when Vault gets a new KV version. For runtime input-driven Transit or PKI operations, the direct API is usually much clearer than `@Value`.

**Stage 2 completion criteria:** reads synthetic data cleanly via KV v2, handles missing keys/fields, consumes secrets internally via adapters, never logs or serializes plaintext, and business code avoids scattering hard-coded endpoints/tokens/paths.

## 5. Stage 3 — Prepare the Application for Network Errors and Data Changes

When calling Vault over the network, any request can fail. Code that runs under sunny-day conditions is not yet fault-tolerant.

| Signal | What to Check | Recommended Response |
|---|---|---|
| **Vault 403** | Token/role/policy lacks permission, or wrong KV v2 path | Check least-privilege grants and API path; never retry with a root token |
| **404 / empty response** | Key/mount/version missing or deleted | Distinguish optional vs. required secrets; never substitute default credentials |
| **Token expired/revoked** | Session/auth strategy or token TTL | Renew/re-login when permitted; bound retries |
| **TLS handshake error** | CA trust, hostname, certificate, or clock | Fix trust/certificate; never disable TLS verification |
| **Timeout / DNS / connect** | Vault or network unreachable | Bounded timeouts, bounded retry/backoff per operation |
| **429 / 5xx** | Rate limit, overloaded Vault/engine, or outage | Shed load, backoff + jitter, telemetry and policy-compliant fallback |
| **Third party returns 401** | API key revoked, wrong header sent, or stale cache | Check target system; do not assume Vault auth failed |

### 5.1. Fail Closed for Mandatory Secrets

If a mandatory key to authenticate with the payment gateway cannot be read, payment requests must fail cleanly. If Transit encryption is unavailable when data must be encrypted, **never** store plaintext in the database as an ad-hoc fallback.

Distinguish errors of the **REST caller** from errors of the **workload calling Vault**. Vault returning `403` does not imply the end user violated permissions; the application must map it to an appropriate service error and record the cause in internal telemetry without exposing sensitive tokens or paths.

### 5.2. Retry Only When You Understand the Operation

Reading a KV key via HTTP GET can usually be retried within bounds on transient network errors. However, operations that issue dynamic credentials, issue certificates, or write secrets can cause **side effects** even if the client never received the response. Retrying after a timeout can issue duplicate credentials or create unintended KV versions.

Configure connect/read timeouts, bounded retry counts, backoff with jitter, and observability. Never wrap `VaultTemplate` in a `while(true)` loop for every error.

### 5.3. Where to Cache, and for How Long?

| Strategy | Benefit | Risk to Weigh |
|---|---|---|
| Fetch KV key on every request | Picks up changes faster; minimal cache management | Adds network hop, Vault load, and runtime dependency |
| Cache static secret with short TTL | Reduces latency and Vault request volume | Rotation/revocation can lag until TTL expires |
| Active refresh via deploy/events | Clear key-switchover point | Must coordinate multiple instances and partial failures |
| Cache forever | Minimal Vault requests | High risk of using revoked credentials; rotation has no effect |
| Cache dynamic DB creds past lease | Looks convenient yet **invalid** | Account expires at TTL; new connections fail |

Caching static keys is a **security and operational decision**, not merely a performance optimization. Even during temporary Vault outages, using stale cached values is permissible only if approved by policy and the secret has not been revoked. Never cache into broadly readable shared stores or log cached key values.

**Stage 3 completion criteria:** simulated `403`, `404`, timeouts, and TLS errors; application differentiates each, applies bounded retries, leaks zero secrets, and never falls back against policy.

## 6. Stage 4 — Rotating Static Secrets Without Disrupting Business Flows

KV v2 supports version history, yet **writing a new version does not automatically revoke the old key at the provider**. For example, suppose a payment gateway allows two active API keys:

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Secret Owner / Payment Provider
    participant V as Vault KV v2
    participant A as orders-service instances
    participant P as Payment API

    O->>P: Issue key B (key A remains valid)
    P-->>O: Key B
    O->>V: Write new KV version with B
    V-->>O: Version N+1
    O->>A: Trigger controlled refresh/redeploy
    A->>V: Read key B
    A->>P: Send requests using key B
    P-->>A: Accepted
    O->>P: Revoke key A once all instances switched
    P-->>O: Key A invalidated
~~~

Workflow:

1. **Issue the new value at the origin system** with least privilege; verify whether the provider supports two concurrently active keys.
2. **Update KV v2** at the exact mount/key with write access controls and metadata; never paste keys into Git or tickets.
3. **Roll the new key into runtime:** invalidate caches, refresh adapters, or rebuild HTTP clients per design; never look at Vault alone and assume every pod has switched.
4. **Verify downstream:** monitor API authentication results, check for instances still sending key A, and watch 401/403 counts from the provider.
5. **Revoke key A at the origin system** after cutover succeeds; govern KV history, backups, and other copies per retention policy.
6. **Record evidence:** timestamp, owner, and outcome—never the secret value.

If the provider supports only one active key at a time, you may need a maintenance window or dedicated cutover strategy. Never promise a generic "zero-downtime" roadmap when the provider's constraints do not allow it.

### 6.1. Rollback Checkpoint

Here, rollback means **restoring valid access** according to plan—not merely reading an older KV version. If key A was already revoked at the partner, reading the old KV version only yields a dead string. You may have to **issue key C**, update KV, and switch clients to C.

**Stage 4 completion criteria:** a dry-run rotation swaps keys in both Vault and runtime, all instances adopt the new key, and the old key is invalidated at the issuer per policy.

## 7. Stage 5A — Managing Vault Login Tokens Through Their Lifecycle

Never collapse the Vault login token and business secrets into a single concept:

| Subject | What Is It Used For? | Who Manages Its Lifetime? |
|---|---|---|
| **Vault login token** | Allows `VaultTemplate` to send API requests to Vault | Vault auth/token subsystem; client session handles renewal/re-login |
| **Static API key in KV** | Authenticates with the payment gateway | API provider and the application's rotation workflow |
| **Dynamic Database credential** | Logs into PostgreSQL with role-based SQL grants | Database secrets engine and lease; application pool must update |
| **Transit key** | Encrypts/decrypts/signs inside Vault | Transit key lifecycle/permissions; no DB lease per ciphertext |
| **PKI certificate** | Authenticates TLS within X.509 validity | CA/PKI issuance/expiry/revocation; app reloads TLS |

In Spring Vault:

- `ClientAuthentication` determines how to obtain a token (Kubernetes, AppRole, cloud/JWT, or pre-existing token depending on setup).
- `SessionManager` supplies valid tokens to Vault calls per implementation.
- `SimpleSessionManager` does not schedule lifecycle renewal/revocation.
- `LifecycleAwareSessionManager` can help renew eligible tokens and manage login token lifecycles. Success still depends on auth method, max TTL, renewability, and server configuration.

Even when a token is renewable, it is **not guaranteed to renew indefinitely**. A token can be revoked before its TTL due to permission changes or incidents; clients must respond per policy and never assume every `403` can be fixed by logging in again.

### 7.1. Testing Tokens Independently

To test properly, use a test role/token with a sensibly short TTL. Verify:

1. The token carries the right policies and reads the needed key.
2. Tokens nearing TTL renew when eligible, or the client re-authenticates when non-renewable while holding valid workload identity proof.
3. A revoked token causes requests to fail or the client to re-authenticate as designed, with no infinite loop.
4. Tokens are never written to logs, traces, exceptions, metrics, broadly accessible heap dumps, or REST responses.

**Stage 5A completion criteria:** clear provenance of tokens, known TTL and renewability rules, tested handling for revoked/expired tokens, and zero broad-privilege tokens embedded in source code.

## 8. Stage 5B — Managing Dynamic Secrets, Leases, and Connection Pools

With the Database secrets engine, Vault can issue credentials by role, for example:

~~~text
Vault mount:     database/
Role:            orders-reader
HTTP request:    GET /v1/database/creds/orders-reader
Policy path:     database/creds/orders-reader
Response:        username, password, lease_id, lease_duration, renewable
~~~

Vault policy:

~~~hcl
path "database/creds/orders-reader" {
  capabilities = ["read"]
}
~~~

The Database engine role must also have a valid backend connection and SQL statements/privilege scope. Vault policies decide **who may request credentials**, whereas database roles and SQL grants decide **what those credentials can do inside the DB**.

### 8.1. A Credential Issuance Response Includes Lifecycle Data

Simplified response example with completely synthetic data:

~~~json
{
  "lease_id": "database/creds/orders-reader/demo-lease",
  "lease_duration": 900,
  "renewable": true,
  "data": {
    "username": "v_orders_reader_demo",
    "password": "demo-only-not-valid"
  }
}
~~~

Here `lease_duration` is 900 seconds for illustration. `renewable: true` does not mean it can renew forever: `max_ttl`, lease state, role, and backend still govern it. A Vault token can remain valid while DB credentials have expired; **renewing the token does not automatically renew the DB lease**.

### 8.2. What the Client Can Help With

Spring Vault offers `SecretLeaseContainer` to manage **explicitly registered** leased/rotating secrets and emit lifecycle events as configured. Never assume every `vault.read("database/creds/...")` call is tracked automatically. The application must wire credential-change events into consumers such as `DataSource`/HikariCP.

One possible application strategy:

~~~mermaid
flowchart TB
    A["Issue credential A<br/>lease active"] --> POOLA["DataSource / Pool A"]
    POOLA --> Q["In-flight transactions"]
    A --> WATCH["Watch lease TTL<br/>renew / rotate early"]
    WATCH -->|"Renewable"| KEEP["Bounded renew of A"]
    KEEP --> POOLA
    WATCH -->|"Non-renewable / proactive rotate"| B["Issue credential B"]
    B --> POOLB["Create Pool B with credential B"]
    POOLB --> SWITCH["Route new traffic/connections to B"]
    Q --> DRAIN["Drain Pool A and finish transactions"]
    SWITCH --> DRAIN
    DRAIN --> REVOKE["Revoke / expire A<br/>per plan"]
~~~

Things you must design yourself:

- Some databases keep existing connections open after an account is revoked; never assume every socket closes instantaneously.
- Updating a password property in `Environment` **does not automatically swap HikariCP pools** or usernames/passwords already handed to clients.
- Plan an overlap window between A and B when backend and policy allow, avoiding switching at the last second before TTL.
- During Vault disconnects, expired credentials do not become valid simply because they sit in a cache.
- Issuing fresh credentials can have side effects; retries must respect engine semantics.

**Stage 5B completion criteria:** an integration test with a test database proves the application keeps opening new connections with fresh credentials when old leases expire/revoke, and handles in-flight transactions according to defined rules.

## 9. Stage 6 — Extending to Transit and PKI as Needed

Once KV/tokens/leases are clear, applications may need cryptographic capabilities or certificates. Neither **should be forced into static API-key properties**.

### 9.1. Transit Encryption

Transit holds key material inside Vault and handles encrypt/decrypt/rewrap/sign/verify requests depending on key type. For encryption, plaintext must be sent in proper payload format (usually base64 of raw bytes); Vault returns ciphertext, and the application stores ciphertext in its business datastore.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class CustomerDataEncryptor {

    private final VaultOperations vault;

    public CustomerDataEncryptor(VaultOperations vault) {
        this.vault = vault;
    }

    public String encrypt(String plaintext) {
        String input = Base64.getEncoder().encodeToString(
            plaintext.getBytes(StandardCharsets.UTF_8));

        VaultResponse response = vault.write(
            "transit/encrypt/orders-pii", Map.of("plaintext", input));

        if (response == null) {
            throw new IllegalStateException("Transit did not return a result");
        }
        Object raw = response.getRequiredData().get("ciphertext");
        if (!(raw instanceof String ciphertext) || ciphertext.isBlank()) {
            throw new IllegalStateException("Transit ciphertext is missing");
        }
        return ciphertext;
    }
}
~~~

Encrypt-only policy for an existing key:

~~~hcl
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

`orders-service` gets no `decrypt` permission if it does not need to decrypt. Base64 in the request **is not security encryption**; plaintext still exists in the JVM and travels over TLS. If Transit fails, never store plaintext. When rotating a Transit key, old ciphertext does not automatically become the new version in the database; you need decryption-version policies and a rewrap/re-encryption workflow if updates are desired.

### 9.2. PKI for mTLS

The PKI secrets engine can issue X.509 certificates by role with constraints on names, TTL, and trust chain. Depending on flow:

- `pki/issue/<role>` lets Vault generate both private key and certificate, placing the private key in the response for Java to protect.
- `pki/sign/<role>` signs a CSR generated from a private key kept on the workload/HSM/keystore, avoiding sending that private key to Vault.

Certificates have validity windows; applications must request new ones **before expiry**, update TLS contexts/keystores, establish new connections, and drain existing ones. This is the **certificate lifecycle**, not Vault token renewal or database lease renewal.

| Feature Group | What Expires / Rotates | Consumer That Must Update |
|---|---|---|
| KV API key | Third-party issued credential | HTTP client/cache and partner auth headers |
| Database | Credential with lease TTL | DataSource, connection pool, transaction routing |
| Transit | Key version, decrypt policy | Rewrap/ciphertext migration workflow and crypto permissions |
| PKI | Certificate and private key per workflow | TLS context, certificate chain, connections |

**Stage 6 completion criteria:** Transit is called with a least-privilege policy and zero plaintext fallback; fresh certificates actually load into the TLS client before old certificates expire.

## 10. Stage 7 — Observing and Auditing the Entire Lifecycle

A system with only a "Vault request OK" metric will not know when a partner API key is about to be revoked or when a database pool still uses stale credentials. Observability is needed at **multiple layers**.

| Layer | Useful Signals | What Must Never Enter Logs / Metrics |
|---|---|---|
| Spring Vault client | Latency, timeouts, `403`/`404`/`5xx` status, login/renewal errors | Vault tokens, request payloads, plaintext, private keys |
| KV / app cache | Cache refresh time, instances on new version, downstream auth failures | Real API keys or raw KV responses |
| Database / pool | Leases nearing TTL, new credential issuance, pool rollover, connection auth failures | Real usernames/passwords if sensitive; especially passwords |
| Transit / PKI | Encrypt/decrypt errors, certificate expiry, TLS reload success | Transit plaintext, private keys, CSRs with unnecessary sensitive data |
| Vault server | Auth denials, ACL failures, audit events, cluster health, seal state, engine latency | Audit sinks/logs with overly broad read access or ad-hoc copies |
| Target systems | Payment 401s, DB auth failures, mTLS handshake errors | Full headers carrying bearer tokens/API keys |

Vault audit devices operate server-side. The Spring Vault client can record operation types and safe correlation metadata, yet **cannot enable audit devices itself**. Auditing tracks requests reaching Vault, while Java-side logs and traces still require scrubbing to prevent leaks after authorized reads.

### 10.1. Actionable Alerts

Define alerts for timely action, such as:

- **Rising login/403 rate:** investigate workload role/policy changes; never elevate permissions blindly.
- **Lease/credential nearing expiry without reissue:** trigger rotation and pool readiness checks.
- **Spike in payment 401s after rotation:** check whether clients still send the old key or the new key isn't active yet.
- **Certificate nearing expiry:** re-issue and verify TLS context switched over.
- **Rising Vault sealed/5xx/timeouts:** SRE/Vault Ops investigates cluster state; App Dev throttles retry storms.

Never use API key values or Vault tokens as labels to "distinguish instances"; labels must be safe to display in dashboards and alerts.

## 11. Integration Testing: Milestones to Prove Against Real Systems

Mocking `VaultOperations` is useful for unit tests checking path selection, null-field handling, and zero response leaks. Yet mocks cannot prove policies, auth roles, KV versions, leases, or Vault servers actually work. Use an isolated test Vault instance/container with synthetic secrets; Database/PKI tests require corresponding test backends.

| Stage | Integration Test Case | Expected Outcome |
|---|---|---|
| **1. Auth/TLS** | Valid vs. invalid workload identity; CA trust/hostname | Authorized role logs in; wrong identity denied; proper TLS |
| **2. KV v2** | Read valid key/field, wrong mount, missing key | Reads synthetic data cleanly without `data/` mistakes; errors classified |
| **1–2. Policy** | Token with `read` on one key accessing another key | Reads orders key; other key receives `403` |
| **3. Runtime errors** | Vault timeout, 429/5xx, TLS failure | Bounded retries, fail closed when required, zero secret leaks |
| **4. KV rotation** | Write key B, refresh instances, revoke fake key A | All instances use B; old key no longer accepted |
| **5A. Token TTL** | Token expired/revoked independently of secret | Session/auth handles renew/re-login or fails per policy |
| **5B. Database lease** | Short TTL, renew or reissue, revoke old credentials | Pool opens new connections with new credentials; transactions handled per plan |
| **6. Transit** | Encrypt-only token attempting decrypt | Encrypt succeeds; decrypt denied when unauthorized |
| **6. PKI** | Short-lived certificate, swap TLS context | New connections prove new certificate is loaded |
| **7. Observability** | Inspect logs/traces/audits for each scenario | Required metadata present; zero secrets/tokens/plaintext exposed |

### 11.1. An Integration Scenario Following Adoption Order

~~~text
GIVEN:
  Test Vault instance enables KV v2 mount secret/
  Logical key prod/orders/payment holds a fake api-key
  Workload role orders-role has read permission only on that path
  Java VaultOperations is configured with proper auth and TLS

WHEN:
  PaymentKeyProvider.requiredPaymentKey() is called
THEN:
  Application receives the exact fake api-key
  No api-key appears in logs or REST responses
  Tokens from other roles cannot read this key

WHEN:
  Test writes a new key version and triggers refresh as designed
THEN:
  Application uses the new key against the downstream test provider
  Old key becomes invalid only when the test provider revokes it

WHEN:
  Vault disconnects or the token is revoked
THEN:
  Bounded retries; application reports errors at the proper layer
  No fallback to default credentials or plaintext
~~~

Testing *negative cases* is crucial: rejected auth, missing policies, nonexistent keys, and incomplete rotations uncover architectural flaws faster than a single happy-path test.

### 11.2. Release Gates for a New Integration

Before production, verify evidence of:

1. **Finalized contract:** workload identity, mount/path, schema, ACLs, and rotation owner.
2. **Permissions tested:** service performs only required operations and cannot read other keys/engines.
3. **Lifecycle tested:** at least one secret rotation and one simulated revocation/expiration.
4. **Failures tested:** Vault timeouts, TLS issues, and missing secrets trigger bounded, observable responses.
5. **Data protected:** zero real secrets in Git, images, logs, traces, metrics, or REST payloads.
6. **Runbooks with owners:** clear ownership for fixing policies, issuing keys, cycling datasources, and recovering the Vault cluster.

## 12. Mini-Project Practice Roadmap: `orders-service`

To learn incrementally, structure a mini-project with clear adapters:

~~~text
orders-service
  domain/
    PaymentService                # business logic unaware of Vault API paths
  infrastructure/
    vault/
      PaymentKeyProvider          # KV v2, returns api-key field
      DatabaseCredentialSource    # reads role credentials, manages leases
      CustomerDataEncryptor       # input-driven Transit encrypt
    payment/
      PaymentGatewayClient        # HTTP client using API key
    persistence/
      OrdersDataSourceManager     # swaps credentials and connection pools
  config/
    VaultClientConfiguration      # endpoint, TLS, workload auth
  tests/
    VaultIntegrationTests         # tests against a test Vault instance
~~~

Package/class names only illustrate separation of concerns, not a pre-built codebase. Each step has a small, verifiable gate:

| Step | Hands-On Task | Advance Only When |
|---|---|---|
| **A** | Set up test Vault, KV v2, auth role, and read policy | Service reads its own key and is blocked from reading others' keys |
| **B** | Write `PaymentKeyProvider`, inject into `PaymentService` | Payment result contains no API key; missing fields throw errors |
| **C** | Add timeouts/error handling and telemetry | Vault timeout/403/404 tests pass criteria |
| **D** | Issue test key B and roll the app over | All test instances use B and stop using A |
| **E** | Move test DB credentials to the dynamic engine if applicable | Pool switches to new account when lease A expires |
| **F** | Add Transit if encrypting before persistence is needed | Encryption succeeds; zero plaintext saved on Vault errors |
| **G** | Add PKI if dynamic mTLS is needed | New certificate loads into runtime before expiry |
| **H** | Run full test suite and incident drills | Zero secret leaks; owners/runbooks and alerts work |

### Design Decisions to Document

- **Fetch at startup or runtime?** Startup simplifies bean creation yet can block boot during Vault outages; runtime supports input-driven operations yet adds network dependencies. Bounded caching can bridge the two.
- **Direct `VaultTemplate` or Spring Cloud Vault?** Direct API suits runtime operations/leases/PKI/Transit; Spring Cloud Vault suits externalized configuration. Never assume property sources refresh every bean automatically.
- **Reject or allow degraded mode?** Operations requiring valid secrets should fail closed; degraded mode is permissible only when business rules and policies explicitly approve it.
- **Who swaps credentials?** When a secret changes, every client consuming it must update: HTTP clients, HikariCP, TLS contexts, or other adapters.
- **Which backend to test against?** KV/policies need a real Vault; DB leases need a test database; PKI needs cert chain/TLS handshake checks; client mocks alone are not enough.

## 13. Common Misconceptions Along the Roadmap

| Misconception | What to Remember |
|---|---|
| "Adding `spring-vault-core` gives me a Vault server" | The library is only a client; Vault server/auth/engines/policies must be deployed and configured |
| "Successful Vault login lets me read every secret" | Every request is checked against token, policy, path, and capability |
| "A KV v2 version is the API key's TTL" | Versions store history in Vault; they do not revoke keys at the provider |
| "Renewing the token renews DB credentials" | Vault tokens and secret leases have two separate lifecycles |
| "`SecretLeaseContainer` swaps the datasource automatically" | It tracks registered leases/rotations; the app must still update pools/clients |
| "Changing the password in `Environment` updates the connection pool" | Initialized beans/pools can retain old values and need refresh/rebuild mechanisms |
| "Transit encrypts and stores all my data" | Transit handles cryptography/keys; business ciphertext is stored by the application |
| "PKI issuing a new cert updates all TLS connections" | Contexts must be reloaded and connection lifecycles managed |
| "On timeout, retry every operation infinitely" | Issuance/writes have side effects; bound retries and check idempotency |
| "Vault auditing proves Java never leaks secrets" | Server auditing does not replace testing heap/log/trace/REST response protection |

## 14. Self-Check Questions and Summary

Answer these for yourself:

1. Once `PaymentKeyProvider.requiredPaymentKey()` returns the right value, what other conditions must be verified before production?
2. Given KV v2 mount `secret` and logical key `prod/orders/payment`, what are the matching Java API call, HTTP path, and ACL policy path?
3. Why must API key rotation coordinate the **issuer**, **Vault**, and **every running instance**?
4. If the Vault token has 20 minutes left while the DB lease has expired, will renewing the token let the pool open new connections with the old credentials?
5. What can `SecretLeaseContainer` help with, and what must the application still integrate with HikariCP?
6. Why shouldn't you cache static secrets forever, and why can't caching "extend" credentials whose lease expired?
7. When Transit is unavailable, what is the right behavior for data that must be encrypted?
8. In an integration test, what must be proven about negative policies, rotation, network errors, and secret leakage?

The Spring Vault adoption roadmap follows one core thread: **classify secrets → establish identity and permissions → read via Java API → handle errors and protect data → rotate/revoke under control → test continuously**. The HashiCorp Vault server provides auth, policies, secrets engines, TTLs, and auditing; Spring Vault provides the client abstractions; the application owns protecting retrieved secrets and updating consuming resources. Only when all three work together does centralized secret management genuinely reduce risk and improve operations.

## Official References

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Secret Lease Container](https://docs.spring.io/spring-vault/reference/vault/secret-lease-container.html)
- [Spring Vault — Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Cloud Vault — Reference Documentation](https://docs.spring.io/spring-cloud-vault/reference/)
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — Token Concepts](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease Concepts](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [HashiCorp Vault — ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)

> **Version Note:** Spring Vault, Spring Cloud Vault, Vault server, token/lease behaviors, and auth options vary across versions and deployment models. Code, policy paths, TTLs, and role names in this lesson are learning examples. Before applying to production, verify dependency versions, actual configurations, and run integration tests in an isolated environment.
