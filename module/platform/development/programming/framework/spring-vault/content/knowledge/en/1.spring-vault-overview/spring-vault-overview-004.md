# Static Secrets, Dynamic Secrets, and Usage Lifecycles

> **Chapter:** Spring Vault Map  
> **Context:** A Java application using Spring Vault might read an API key stored in KV, receive database accounts generated on demand, use a Vault login token, call Transit, and request PKI certificates. These values do not share the same issuance mechanism, lifetime, or revocation workflow.

## Learning Objectives

After this lesson, you can:

1. Distinguish between a **static secret** and a **dynamic secret** by issuance source, permission scope, TTL, and revocation mechanism.
2. Explain why **KV v2 versions**, **Vault token TTL**, and **lease TTL** are three separate concepts.
3. Describe the complete lifecycle: creation/issuance, authenticating to fetch the secret, usage, renewal/re-issuance, rotation, revocation, and auditing.
4. Choose how to use KV v2 and the Database secrets engine from `VaultOperations`/`VaultTemplate`; understand the limits of refreshing credentials inside a Spring application.
5. Analyze the impact of secret expiration on connection pools, API clients, Transit encryption, and PKI certificates.
6. Propose least-privilege policies, error-handling scenarios, monitoring, and integration tests for each lifecycle.

## 1. Both Are Secrets, Yet Their Lifecycles Differ

Suppose an e-commerce `orders-service` needs two credentials:

- **Payment gateway API key:** the partner issues a key string that remains valid until the partner replaces or revokes it. The operations team stores the key in Vault KV v2 so `orders-service` can read it when needed.
- **Username/password to read PostgreSQL:** the Vault Database secrets engine can create a dedicated account from a pre-configured role and issue credentials with a TTL on each request.

Both help the application prove authorization to a target system, yet they reduce risk differently:

| Criterion | Static Secret | Dynamic Secret |
|---|---|---|
| Creation source | Created/provisioned beforehand, then entered into the store | Created on demand or per session by an engine/issuing system |
| Examples | Third-party API key, OAuth client secret, shared password | Dynamic DB account, role-issued cloud credentials, on-demand certificates |
| Validity window | Governed by the issuing system and rotation workflow | Usually has a TTL, validity window, or lease issued by the engine |
| Usage span | May be reused across multiple application instances | Usually scoped per workload, session, or time window |
| Renewal | Typically requires issuing/replacing the value at the origin system | Renewable **if** the engine, role, and lease permit; otherwise must be re-issued |
| Revocation | Performed at the issuing system and updated in the store | Revocable via engine/lease mechanisms, depending on the backend |
| Typical Vault engine | KV v1/v2 | Database, cloud secrets engines, PKI, and issuance-capable engines |
| Common misconception | KV v2 has versions ≠ automatic key rotation | Having a lease ID ≠ guaranteed indefinite renewal |

**Practical definition:** a static secret holds a stored value that generally does not expire simply because it was read from Vault; a dynamic secret is created/issued by a backend per issuance request with time bounds or revocation capability.

This distinction is not two rigid labels. An X.509 certificate issued by PKI has a validity period and can be generated on demand, yet it does not always share the exact same lease-renewal semantics as Database credentials. A Vault token has a TTL, yet it is an **authentication token for Vault**, not KV data or a PostgreSQL credential. A KV secret can also contain an access token that expires per the external issuer's rules: **Vault KV does not automatically renew that token**.

## 2. Map of Four Commonly Confused Concepts

| Concept | Nature | Example | What Determines Expiration |
|---|---|---|---|
| **KV secret value** | Data stored at a logical key | `secret/prod/orders/payment` holding `api-key` | The key issuer, external rotation/revocation; KV delete/destroy only affects Vault's copy |
| **KV v2 version** | Historical version of the document at a key | Version 7 of `prod/orders/payment` | KV v2 storage, soft-delete, destroy, and retention rules |
| **Vault login token** | Credential allowing the client to call Vault APIs | Token issued after Kubernetes/AppRole login | TTL, max TTL, renew/revoke policy, and token state |
| **Secret lease** | Time-bound grant to use an engine-issued secret | Database credentials with `lease_id` and TTL | Lease TTL, renew/revoke capability, and backend enforcement |

Example: an administrator writes version 8 of an API key into KV v2. That **does not** mean version 7 of the API key has been disabled at the payment gateway; it only changed the data inside Vault. Similarly, renewing a Vault token does not necessarily extend the lease of a dynamic username/password fetched earlier by the client.

Some dynamic secrets can be revoked as a consequence of revoking the token that issued them, depending on the lease/token relationship and backend. Still, you must **manage credential lifetime and lifecycle separately**; never assume tracking the Vault token alone is sufficient.

## 3. Usage Flow in a Spring Application

~~~mermaid
sequenceDiagram
    autonumber
    participant A as orders-service (Spring Boot)
    participant S as Spring Vault Client/Session
    participant V as Vault Auth + Policy
    participant K as KV v2
    participant G as Database secrets engine
    participant D as PostgreSQL

    A->>S: Request secret
    S->>V: Login with workload identity if needed
    V-->>S: Vault token + TTL + policies
    S->>V: GET /v1/secret/data/prod/orders/payment
    V->>K: Check read, load data
    K-->>S: Static API key + KV metadata
    S-->>A: API key

    A->>S: Request fresh DB credentials
    S->>V: GET /v1/database/creds/orders-reader
    V->>G: Check policy, issue credentials
    G->>D: Create user/grants per DB role
    G-->>S: username/password + lease_id + TTL
    S-->>A: DB credentials and lifecycle metadata
    A->>D: Open connection using credentials
    Note over A,V: Token has its own TTL; DB lease has its own TTL
    Note over A,D: Before expiry, renew if permitted or rotate credentials/connections
~~~

Spring Vault runs inside the JVM, turning Java calls into HTTPS calls to Vault. The Vault server authenticates and checks policies; the Database engine can interact directly with the DB to provision accounts. After receiving secrets, `orders-service` must protect them in memory and in requests sent to target systems.

To avoid the "secret to fetch secrets" problem, the application should **authenticate by workload identity**: Kubernetes ServiceAccount/JWT, appropriate IAM, or properly managed AppRole, rather than embedding a root token in source code or container images. Issued tokens should have a reasonable TTL and least-privilege policies.

## 4. General Lifecycle: From Issuance to Revocation

A secret typically passes through these stages, though the exact mechanics differ per engine:

~~~mermaid
flowchart LR
    P["1. Issue / create"] --> S["2. Store<br/>or issue dynamically"]
    S --> A["3. Workload auth<br/>+ policy check"]
    A --> U["4. Application uses"]
    U --> D{"5. Still valid?"}
    D -->|"Yes"| U
    D -->|"Renewable"| R["Renew per TTL/limits"]
    R --> U
    D -->|"Non-renewable / rotate"| N["Re-issue, swap client<br/>or credentials"]
    N --> U
    D -->|"No longer needed"| X["6. Revoke / expire<br/>purge copies"]
    X --> O["7. Audit and verify"]
~~~

In practice, events overlap. An API key may still be in flight when a new key is issued; a DB connection may stay open after a lease transitions state; an old certificate may remain loaded in the TLS context even after a new certificate is issued. Therefore, **updating the secret in Vault** and **updating the secret the service uses** are two steps that must be coordinated.

### 4.1. Preparation Before Issuing Secrets

Before writing Java code, establish:

1. **Owner:** who is permitted to create/rotate/revoke the secret and handle incidents?
2. **Authorized workload:** which service account/role, in `dev`, `test`, or `prod`?
3. **Usage scope:** is the secret for one service, one instance, one target system, or a group of workloads?
4. **Bounds:** what is the TTL, is it renewable, what is the max renewal limit, and is there an overlap window between old and new values?
5. **Expiration impact:** which requests get rejected, which connection pools must cycle, can calls be retried or must they fail closed?
6. **Audit evidence:** how do you prove who read/issued/renewed/revoked without writing plaintext or tokens to logs?

### 4.2. Illustrative Timeline

Suppose at `t0` the application receives a Vault token with a 30-minute TTL and a DB credential with a 10-minute lease (numbers are illustrative only):

~~~text
t0          t0+8m       t0+10m              t0+30m
|-------------|------------|--------------------|
Vault token:  valid --------------------------> token expiry
DB lease:     valid --------> initial lease expiry
                            ^
             App must renew (if allowed) or
             request fresh credentials before risk window

KV API key:   no automatic TTL from this KV read
              (can still be revoked at any time by payment provider)
~~~

If the service validly renews the DB lease, the lease's actual timeline shifts; if non-renewable, new credentials must be issued. Never schedule renewal for the very last second: network latency, Vault delays, CPU scheduling, and target system delays can all push operations past the deadline.

## 5. Static Secrets with KV v2: Versions Do Not Replace Rotation

KV fits when another system is the source of truth for issuing the secret, such as a partner API key. On Vault, an administrator mounts KV v2 at `secret/` and stores logical key `prod/orders/payment`:

~~~text
Vault mount:   secret/                      (KV v2)
Logical key:   prod/orders/payment
Fields:        api-key, key-id
HTTP read:     GET /v1/secret/data/prod/orders/payment
Policy path:   secret/data/prod/orders/payment
~~~

Example ACL for a read-only workload:

~~~hcl
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

This permission operates at the **API path** level, not per individual JSON field. If a KV key contains both `api-key` and `refresh-token`, a token authorized to read that key receives both fields. Split keys by read permissions and usage purpose.

### 5.1. How Do KV v1 and KV v2 Differ?

- **KV v1:** stores only the current value; lacks KV v2's version history mechanism.
- **KV v2:** supports data versioning, metadata, soft-delete/undelete of versions under allowed conditions, and permanent version destruction when authorized.
- **Both:** the KV value itself has no dynamic lease that Vault automatically revokes at the credential issuer. The TTL of the Vault token used to read KV also does not govern the API key's lifetime at the target system.

In KV v2, `delete` and `destroy` mean different things: soft-delete can allow version recovery; destroy wipes a version's content under the corresponding API/permissions. This is **the lifecycle of the data copy inside Vault**, not revocation of the key's authority at the payment gateway.

### 5.2. Workflow for Rotating a Static API Key

A controlled rotation when the partner supports two overlapping keys:

1. **Issue the new key** at the payment gateway with least-privilege scope; keep the old key temporarily active.
2. **Write a new KV v2 version**, e.g., updating `api-key` under `prod/orders/payment`.
3. **Refresh the application:** have instances fetch the new key per a tested refresh strategy, updating HTTP clients/caches or redeploying key consumers depending on design.
4. **Verify:** watch for partner authentication errors and confirm instances have stopped sending requests with the old key.
5. **Revoke the old key at the partner** and clean up unnecessary copies in caches, pipelines, logs, backups, or KV versions per retention policy.
6. **Record audit evidence** of rotation timestamp, actor, and outcome—never logging the secret value.

If the partner supports only one active key at a time, the workflow must account for potential transition downtime; never assume KV v2 solves compatibility between old and new keys on its own.

### 5.3. Caching Static Secrets: Lower Load vs. Higher Revocation Latency

A service calling Vault on every HTTP request adds latency and increases operational coupling to Vault. Conversely, caching an API key forever prevents rotation/revocation from taking effect until restart. Pick a suitable strategy: TTL-bounded cache, active invalidation, event-driven refresh, or deploy-time updates. If Vault is temporarily unreachable, using a cached value is acceptable only when business policy permits and the secret has not been revoked.

Never put secrets into shared caches or broadly readable metric labels out of convenience. The retrieved value remains plaintext in application memory.

## 6. Dynamic Secrets: Database Engine and Leases

The Database secrets engine can be configured with an administrative connection and roles defining how accounts and SQL grants are created on the database. When the application reads:

~~~text
GET /v1/database/creds/orders-reader
~~~

Vault can create credentials for role `orders-reader` and return data containing `username`, `password`, and metadata such as `lease_id`, `lease_duration`, and `renewable`. A lease is the **lifecycle handle** of the issued credential—not a KV version.

Simplified HTTP response example with completely synthetic values:

~~~json
{
  "lease_id": "database/creds/orders-reader/illustrative-lease",
  "lease_duration": 600,
  "renewable": true,
  "data": {
    "username": "v_orders_reader_example",
    "password": "example-only-never-use"
  }
}
~~~

`600` illustrates the initial TTL in seconds. `renewable: true` only indicates the lease supports renewal under policy at response time; it **does not** guarantee indefinite renewal—role settings, max TTL, engine behavior, and infrastructure state still govern the outcome.

### 6.1. Distinguishing Issue, Renew, Reissue, and Revoke

| Operation | Meaning | What to Watch Out For |
|---|---|---|
| **Issue** | Vault creates/obtains new credentials per role | Each call may create a new account in the target system |
| **Renew lease** | Request to extend the TTL on an existing lease when allowed | Can fail if max TTL is reached, lease is revoked, or backend does not support it |
| **Reissue** | Request fresh credentials when unable/unwilling to renew | New username/password requires updating client/pool configuration |
| **Revoke** | Ask Vault/backend to invalidate a secret/credential by lease | Effectiveness depends on engine and target system; does not necessarily close open sockets immediately |
| **Expire** | Lease reaches its limit and is handled by the corresponding mechanism | Do not wait until exact expiration before requesting fresh credentials |

The Vault HTTP API provides lease-management endpoints like `sys/leases/renew` and `sys/leases/revoke`, protected by corresponding permissions. Spring Vault offers supporting APIs and lease-management components; the application does not necessarily have to issue raw REST calls itself. Renew/revoke calls carry permission requirements and token/lease constraints; verify authentication and engine behavior in your deployed version.

### 6.2. The Connection Pool Is Part of the Lifecycle

Suppose Spring Data JDBC/JPA uses HikariCP with credentials from Vault. Once Vault issues a new account:

- **New connections** must use the new username/password.
- **Already open connections** may stay alive or be terminated depending on the database, plugin, revocation procedure, and connection state.
- **The connection pool** does not automatically swap credentials just because Vault has a new lease; you may need to reconfigure the datasource, build a replacement pool, drain/evict old connections, and handle in-flight transactions.
- **The DB role** must genuinely hold only required read/write SQL privileges. Vault policy restricts who may *request* credentials; SQL privileges of the account are enforced by the role and database.

~~~mermaid
flowchart TB
    I["Generation A credentials<br/>lease nearing expiry"] --> P1["Connection pool A"]
    N["Request Generation B credentials<br/>before expiration"] --> P2["Connection pool B"]
    P1 --> O["In-flight transactions"]
    P2 --> R["New connections / requests"]
    O --> X["Drain / close pool A<br/>on schedule"]
    X --> V["Revoke/expire lease A<br/>when safe"]
~~~

This diagram shows a rollover strategy, not an automatic built-in feature of every Spring Boot configuration. To minimize downtime, the system must choose credential overlap windows, how the application updates pools, and behavior when Vault is unavailable.

### 6.3. A "Shorter" TTL Is Not Automatically "Safer"

A short TTL shrinks the exposure window of a leaked credential, yet increases renewal/re-issuance frequency and tightens runtime dependency on Vault and the target system. A TTL shorter than startup time, batch job duration, transaction length, or network recovery windows can cause operational outages. Balance least privilege, time bounds, renewability, issuance volume, and failover procedures based on real workload metrics.

## 7. Vault Tokens and Secret Leases: Two Separate Clocks

To connect to Vault, Spring Vault needs a valid Vault token. `ClientAuthentication` provides the strategy for obtaining a token (e.g., Kubernetes or AppRole authentication). `SessionManager` supplies tokens to `VaultTemplate` requests:

- `SimpleSessionManager` suits simple token retrieval and does not implement lifecycle renewal/revocation scheduling.
- `LifecycleAwareSessionManager` can schedule token renewal when eligible and manage login token lifecycle per configuration.
- If a token type is non-renewable or gets revoked, the client must handle re-login or errors; no token lives forever.

**Renewing a Vault token only lets the client keep calling Vault APIs** when permitted; it does not extend an earlier Database lease. Conversely, a dynamic DB credential can be about to expire even while the Vault token still has plenty of time left. When a token is revoked, associated leases may also be affected depending on the token-lease relationship and backend.

### 7.1. Spring Vault's Lease-Support Component

Spring Vault provides `SecretLeaseContainer` to manage parts of the lifecycle of leased/rotating secrets when configured with the secrets to watch. It can assist with renewal/rotation and emit secret/lease events. However:

1. You must **explicitly register the secrets/paths to manage** with the right lifecycle; not every `vault.read(...)` call is tracked automatically.
2. **Events delivering new credentials do not automatically update every application client.** Event listeners must update datasources, HTTP clients, pools, or TLS contexts.
3. Verify whether the engine is genuinely renewable or only supports re-issuance.
4. Token session and secret leases are two distinct parts; both must be configured and tested.

If you use Spring Cloud Vault to load secrets into `Environment`, bean/datasource refresh strategies must also be defined explicitly; a value in the Spring environment does not mean the connection pool automatically swaps the account it is using.

## 8. Spring Vault Example: Reading Static KV and Requesting Dynamic DB Credentials

Assume the infrastructure already has:

- A Vault server over HTTPS with Java client trust for the CA/hostname.
- A `VaultOperations` bean configured with workload authentication and an appropriate session manager.
- KV v2 mount named `secret` with key `prod/orders/payment`.
- Database secrets engine mount `database` with role `orders-reader`, plus policies allowing the workload to read those two exact paths.

This code shows how to *fetch* both secret types, not a complete lease/rotation management strategy:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecrets {

    private final VaultOperations vault;
    private final VaultKeyValueOperations kv;

    public OrdersSecrets(VaultOperations vault) {
        this.vault = vault;
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    // KV v2: secret issued externally and stored in Vault.
    public String paymentApiKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Required payment secret not found");
        }
        return requiredString(response.getRequiredData(), "api-key");
    }

    // Database engine: each read of the role can issue new credentials/lease.
    // In production systems, bind lease metadata to the datasource lifecycle.
    public DatabaseLogin issueDatabaseLogin() {
        VaultResponse response = vault.read("database/creds/orders-reader");
        if (response == null) {
            throw new IllegalStateException("No database credential returned");
        }

        Map<String, Object> data = response.getRequiredData();
        return new DatabaseLogin(
            requiredString(data, "username"),
            requiredString(data, "password")
        );
    }

    private static String requiredString(Map<String, Object> data, String name) {
        Object value = data.get(name);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Missing required Vault field: " + name);
        }
        return text;
    }

    public record DatabaseLogin(String username, String password) { }
}
~~~

`VaultResponse` for dynamic secrets also carries lease metadata outside the `data` map; lifecycle management needs to use lease metadata and Spring Vault's corresponding lease event/management APIs. **Never** fetch credentials in `issueDatabaseLogin()` and cache them forever or wire them into a fixed pool while ignoring TTL.

The call `opsForKeyValue("secret", KV_2).get("prod/orders/payment")` uses the **logical key**; the actual KV v2 API reads `secret/data/prod/orders/payment`. When calling `vault.read("database/creds/orders-reader")`, the path targets the Database engine, so no KV v2 `data/` segment is added.

### 8.1. Illustrative Policy for Both Secret Types

~~~hcl
# Read-only access to orders-service's KV v2 key.
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}

# Allow requesting credentials only under DB role orders-reader.
path "database/creds/orders-reader" {
  capabilities = ["read"]
}
~~~

These permissions do not let the application read other services' KV keys or alter Database engine policies/roles. On the Vault side, role `orders-reader` must still be bound to least-privilege SQL grants and an appropriate TTL; Vault policies do not replace database permissions.

### 8.2. What Must Be Added Before Production

The code above is intentionally brief to clarify the API. Production applications require token/session management, lease renewal or re-issuance, synchronized connection pool updates, timeouts, bounded retries, metrics, and policy-compliant error handling. Never log `DatabaseLogin`, `VaultResponse`, or `X-Vault-Token`, and never return credentials from a REST controller to end users.

If the application uses Spring Cloud Vault for configuration property sources instead of calling `VaultOperations` directly, it must still ensure the same discipline for consuming new secrets, swapping clients, and retiring expired credentials.

## 9. Where Do Transit and PKI Fit in the Lifecycle Picture?

The static/dynamic distinction is helpful, though it does not capture every Vault capability:

| Capability | What Does Vault Do? | Lifecycle Concerns to Plan |
|---|---|---|
| **KV** | Stores static secrets, optionally versioned | Rotation at issuer, KV versions, deletion/retention, caching |
| **Database** | Issues leased credentials per role | Issuance, TTL, renew/revoke or re-issue, connection pool replacement |
| **Transit** | Holds key material to encrypt/decrypt/sign via API | Key versions, encrypt/decrypt permissions, rewrap/re-encrypt ciphertext; no per-ciphertext credential lease |
| **PKI** | Issues X.509 certificates per role and validity period | Certificate expiry, re-issuance/revocation, private key protection, TLS context reload |
| **Vault auth/token** | Authenticates workloads and issues API tokens | Token TTL, renewability, re-login, revocation |

### 9.1. Transit Encryption

With Transit, the application sends data over HTTPS to `transit/encrypt/<key>` in API format, receives ciphertext, and stores ciphertext in its business database. Vault manages the key. When a Transit key is rotated, new key versions apply to new operations, but stored ciphertext **is not automatically rewritten**; a `rewrap` or re-encryption workflow may be needed as policy permits.

Encrypt-only permission can be separated from decrypt permission:

~~~hcl
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

This policy does not grant `transit/decrypt/orders-pii`. Vault token TTL still affects whether the client can call the Transit API, yet ciphertext is not a leased dynamic credential like a Database account.

### 9.2. PKI Certificates

PKI can issue short-lived certificates. Public certificates usually do not need secrecy; the **private key** is what requires protection. If you call `pki/issue/<role>` so Vault generates the private key, the response may contain that private key. With `pki/sign/<role>`, the workload can generate the key locally and send a CSR for Vault to sign, avoiding sending the private key to Vault.

When a certificate expires, fetching a new certificate is not enough: the TLS client and keystore/trust context must be updated, and old connections need a replacement strategy. Do not equate certificate validity with a Database lease, and do not assume every certificate can be "renewed" like a token.

## 10. Error Handling and Lifecycle Monitoring

| Symptom | Root-Cause Category | Appropriate Response |
|---|---|---|
| `403 permission denied` reading KV | Policy missing `read` on `secret/data/...` or token has wrong role | Verify role, path, and capability; never retry with a root token |
| `404` or missing KV field | Key does not exist, wrong mount/path, or version deleted | Distinguish missing from denied; fail closed if secret is mandatory |
| Token expired/revoked | TTL elapsed, non-renewable, auth method/role changed | Handle re-login when eligible; observe token lifecycle |
| Lease renewal failed | Lease non-renewable, max TTL, revoked, backend error | Issue new credentials if valid; cycle pool safely |
| DB returns authentication failed | Old credential expired or revoked; client hasn't updated | Check both lease and connections; avoid infinite retries with old password |
| Payment gateway returns 401 | API key rotated/revoked at partner; stale cache | Verify active key and execute refresh workflow |
| TLS handshake failed | CA/hostname/certificate/truststore | Fix certificate and trust configuration; never skip TLS verification |
| Vault timeout, 429, or 5xx | Network, rate limit, engine, or cluster | Timeout, backoff + jitter, action-aware retry limits; never blindly retry operations that issue new credentials |

### 10.1. Metrics Worth Monitoring

- **Vault client:** read/issuance latency, errors by HTTP status, failed login rate, renew/revoke errors, and unusual request spikes.
- **Dynamic credentials:** remaining TTL / rollover threshold, re-issuance success rate, lease expiration events, connection counts in old vs. new pools.
- **Static secrets:** timestamp of last rotation, instances running the new version, authentication errors with the key issuer.
- **PKI/Transit:** time until certificate expiry, issuance/cutover errors, encrypt/decrypt operation errors and business-flow impact.
- **Vault server:** health/HA status, audit devices, auth/policy errors, and resource limits for your deployment topology.

Metrics and logs should use safe metadata only; never use API keys, passwords, Vault tokens, private keys, plaintext, or sensitive-context ciphertext as labels. Vault-side auditing records API activity per audit configuration—it does not authorize applications to print secret values into logs.

### 10.2. Failure Modes to Decide Up Front

When Vault is unreachable, an application might already hold an API key in cache, yet be unable to request new Database credentials or call Transit to encrypt. Continuing to use cached values is appropriate only if they remain valid and policy permits; there is no way to "self-extend" an expired lease. If data must be encrypted before storage, the operation must fail cleanly when Transit is unavailable—**never** silently store plaintext.

For commands that issue new credentials or write data, if a response is lost after the server already processed it, blind retries can cause duplicate issuance or hard-to-control state. Retry design must account for idempotency and side effects of each Vault API.

## 11. Integration Testing: Verify Both Permissions and Expiration

A real yet isolated test Vault environment (such as a test-only container or dev Vault) tests what Java mocks cannot prove: policy paths, database credential issuance, TTLs, renew/revoke, and network failures. Never put production credentials in test fixtures or pipelines.

| Test Case | Setup | Expected Result |
|---|---|---|
| Successful KV v2 read | Mount `secret`, key `prod/orders/payment`, token with `read` | `paymentApiKey()` returns the exact field |
| Missing permission | Token lacks policy to read the KV key | Server returns 403; app never returns an empty string pretending success |
| KV versions/rotation | Write two versions with fake keys, vary refresh strategy | Client picks up new key on schedule; old KV version does not imply "revoked at origin" |
| DB credential issuance | Test Database engine + role `orders-reader` | Each issuance follows the role and has a valid lease; DB permissions are properly scoped |
| Renew/reissue | Use a reasonably short TTL and renewal limit | Credentials renew when allowed or re-issue before expiry; pool rotates per strategy |
| Lease revoke/expiry | Actively revoke test lease | New connections with expired credentials are handled properly; do not assert every existing session drops instantly |
| Token expiration | Revoke token or use short test lifetime | Session/auth handles error or re-logins cleanly; no infinite retry loop |
| Transit/PKI | Test keys/certs with least-privilege roles | Encrypt works while decrypt is denied if unauthorized; cert rotates on expiry |
| Vault outage | Timeout, TLS error, 5xx, or unreachable network | Zero secret leaks, bounded retries, fail closed when required |

In unit tests, mock `VaultOperations` to test path selection, error classification, and missing-field handling. In integration tests, test against a **real server and real lifetimes**, not just mocked response payloads.

## 12. Scenario Exercises

### Scenario A: New KV Version Written, Yet Requests Still Fail

`orders-service` successfully reads the new KV v2 version, yet the payment API returns 401. Causes may lie at the provider (new key not yet activated), the application caching the old key, or wrong headers sent to the partner. A new KV version does not activate or deactivate keys at the target system. Inspect the full pipeline of issuance, distribution, client update, and revocation.

### Scenario B: Vault Token Is Valid, Yet PostgreSQL Rejects Login

The Vault token still has 20 minutes remaining; the DB credential had an initial 10-minute TTL and just expired. Renewing the Vault token will not fix the old DB credential. If the lease cannot be renewed, the application must request new credentials and swap pools/connections through its tested mechanism.

### Scenario C: Certificate Re-Issued, Yet mTLS Still Fails

PKI issues a new certificate under the right role. However, the TLS client still loads the old keystore or the peer does not trust the CA chain, causing handshake failure. The certificate lifecycle includes **issuance, distribution, loading into the TLS context, and rotating connections**; Vault issuing the cert is only one step.

### Scenario D: Encrypted Data Must Be Saved, Yet Vault Transit Is Temporarily Unavailable

The system has no ciphertext to store and is not allowed to store plaintext. The right handling is to defer or reject the operation with an appropriate business error, applying timeouts and bounded retries; only use local encryption fallback if it is a **separately approved cryptographic design** with equivalent key management, never an ad-hoc fallback inside an exception handler.

### Self-Check Questions

1. Why does KV v2 having version 5 not mean the API key in version 4 has been revoked by the provider?
2. How do a Vault login token, a KV v2 version, and a DB credential lease differ?
3. What do `renew`, `reissue`, and `revoke` mean, and when must fresh credentials be issued?
4. Why doesn't `SecretLeaseContainer` by itself guarantee HikariCP has switched to the new account?
5. When the Vault token is still valid but the DB lease has expired, what sequence of steps should the system take?
6. Why shouldn't Transit ciphertext and PKI certificates be managed like an ordinary static API key?
7. If Vault is temporarily unavailable, where is the boundary between valid caching and using an expired credential?

## Official References

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication and Sessions](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Secret Lease Container](https://docs.spring.io/spring-vault/reference/vault/secret-lease-container.html)
- [HashiCorp Vault — KV v2 Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — Lease Concepts](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Token Concepts](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki)

> **Deployment Note:** Paths and TTLs are illustrative examples for learning. Spring Vault APIs, lease/token features, and engine behaviors depend on your actual versions and Vault configuration. Before deploying, check the documentation matching your running versions and test issuance, refresh, and revocation paths in a test environment.
