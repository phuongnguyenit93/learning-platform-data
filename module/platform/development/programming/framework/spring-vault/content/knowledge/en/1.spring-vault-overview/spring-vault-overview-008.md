# Library Responsibilities vs. Vault Operational Responsibilities

> **Chapter:** Spring Vault Map  
> **Focus:** Spring Vault helps Java applications **communicate** with HashiCorp Vault. Deploying Vault securely and keeping it highly available—with auth methods, roles, policies, secrets engines, auditing, and recovery plans—is an operational responsibility. Meanwhile, the application must still protect secrets after receiving them, manage the lifecycle of objects using them, and handle errors properly.

## Learning Objectives

After this lesson, you can:

1. Delineate responsibilities among the **Spring Vault library**, **application development teams**, **Vault operations teams**, and **security/platform teams**.
2. Explain why `VaultTemplate` working properly does not mean the Vault server is configured securely or ready to recover from outages.
3. List what must be handled on the Vault server: TLS, auth methods, roles, policies, secrets engines, auditing, HA, seal/unseal, backups, DR, and monitoring.
4. Describe the two-sided integration contract covering mount paths, workload identity, policies, token TTLs, secret leases, rotation, error handling, and availability levels.
5. Read Java code examples, HCL policies, and authentication flows to assign responsibility when KV v2 returns 403, a token expires, or Database credentials are revoked.
6. Design an integration test plan and incident drills aligned with exact responsibility boundaries.

## 1. Opening Scenario: Dependency Added, Yet Still Getting 403

A development team deploys `orders-service` using Spring Boot. They add Spring Vault, inject `VaultOperations`, and call KV v2:

~~~java
VaultResponse response = vault
    .opsForKeyValue("secret", KeyValueBackend.KV_2)
    .get("prod/orders/payment");
~~~

The application compiles and establishes an HTTPS connection to Vault, yet Vault returns **403 permission denied**. Someone says: "Spring Vault doesn't work." In reality, the request pipeline may be working properly:

- Java invoked `VaultOperations` properly and the HTTP client connected to Vault.
- Vault received a valid workload token.
- That token simply **lacks the `read` capability on `secret/data/prod/orders/payment`**.

The proper fix is to reconcile **role → policy → API path** in Vault with the workload's access contract. Do not switch to a root token, disable TLS, or hack the client to "bypass" authorization. If the Java mount/path config is wrong, the application team must fix its code/config; if the policy is missing an approved permission, the Vault admin team must update the policy.

This scenario shows that **being able to call the API** and **being authorized by Vault** are two separate pieces of work.

## 2. Overall Responsibility Model

~~~mermaid
flowchart LR
    subgraph APP["Spring Boot Application (JVM)"]
        B["Business code<br/>Controller / Service"]
        C["Spring Vault client<br/>VaultOperations / VaultTemplate"]
        M["Authentication / SessionManager<br/>HTTP client + TLS"]
        B -->|"Calls Java API"| C
        C --> M
    end

    W["Workload platform<br/>ServiceAccount / IAM / AppRole bootstrap"] -->|"Identity proof"| M

    subgraph VAULT["Vault server / cluster"]
        A["Auth methods<br/>role, token, entity"]
        P["ACL policies<br/>path + capability"]
        E["Secrets engines<br/>KV / Database / Transit / PKI"]
        O["Operational infrastructure<br/>HA, seal, storage, backup, audit"]
        A --> P
        P --> E
        O --> A
        O --> E
    end

    M <-->|"HTTPS /v1/..."| A
    M <-->|"HTTPS /v1/..."| P
    E -.->|"If Database engine"| D[("Target Database")]
    B -->|"Uses issued credentials"| D
~~~

Key arrows:

1. From `Controller/Service` to `VaultOperations` is an **in-JVM method call**.
2. From the Spring Vault client to Vault is **HTTPS over the network**, subject to DNS, TLS, latency, and cluster health.
3. Allowing a request is a **Vault server decision**, based on the token and ACL policy for the actual path.
4. Once an API key, DB password, or plaintext is returned, it lives in **application memory**. Vault cannot stop Java code from printing that value into logs or REST API responses.
5. Different engines affect target systems differently: KV stores secrets, Database can issue DB accounts, Transit performs cryptographic operations, and PKI issues certificates.

### Four Actors in a Real-World Model

| Actor | Primary Duties | What Must Not Be Assumed |
|---|---|---|
| **Spring Vault library** | Provides Java APIs, translates requests/responses, authentication mechanisms, and configured session/lease management | Does not create a Vault cluster, ensure HA, or decide roles/policies |
| **Application dev team** | Specifies secret needs, calls proper APIs, protects read data, handles timeouts/rotation, and updates secret-consuming clients | Cannot treat successfully reading a secret as securing the entire business flow |
| **Vault Ops / Platform / SRE** | Deploys Vault, TLS, storage, HA, seal/unseal, backup/DR, auth/mounts, auditing, monitoring, capacity | Cannot prevent applications from logging plaintext or ensure pools update properly |
| **Security / Access Governance** | Defines and approves permissions, identity trust, rotation, audit standards, and change control | Policies only restrict Vault API access; they do not replace SQL grants or Spring Security authorization |

A smaller organization may have one team wear multiple hats. **Responsibility boundaries still need clarity**, even when the same engineer writes Java and operates Vault.

## 3. Responsibility Matrix: Who Must Establish the Conditions for Code to Run?

| Task | Primary Responsible Party | How Far Does Spring Vault Help? | Evidence to Verify |
|---|---|---|---|
| Provision Vault server, storage, and HA | Vault Ops / Platform | Only connects to the endpoint | Stable endpoint, health checks, and failover tested |
| Initialize cluster, seal/unseal or auto-unseal | Vault Ops, Security | Does not perform operational procedures | Lock/unlock and recovery procedures tested |
| Configure TLS/CA, DNS, network policies | Platform / Vault Ops | Java HTTP client uses configured TLS/trust | TLS handshake and hostname verification succeed |
| Enable Kubernetes/AppRole/IAM auth method | Vault Ops / Security | `ClientAuthentication` performs client login | Authorized role logs in; wrong role is blocked |
| Write policies, bind roles, cap TTLs | Security / Vault Ops | Sends token with requests to paths | Audit/policy tests prove exact, minimal capabilities |
| Enable KV v2/Database/Transit/PKI at mounts | Vault Ops | Engine-specific APIs | Correct mount type/version and backend config |
| Load static secrets, create DB roles/Transit keys/PKI roles | Secret owner + Vault Ops | Reads/writes/invokes API when authorized | Issuance workflow, change control, downstream verification |
| Code `VaultOperations`, exception handling, caching | App Dev | Provides interfaces/implementations | Integration tests for valid paths and timeout/403/404 handling |
| Manage Vault login tokens in JVM | App Dev + library, under Vault Ops policy | `SessionManager`/`ClientAuthentication` | Tests for expired/revoked/renewal per token type |
| Manage Database leases and pool rollover | App Dev + Vault Ops/DBA | `SecretLeaseContainer` can assist registered renew/rotate | Tests for new credentials, pool rollover, and revocation |
| Enable audit devices, protect sinks, inspect audits | Vault Ops / Security | Client may add safe correlation metadata; cannot enable server auditing | Audit pipeline works; logs leak no secrets |
| Monitor health/backup/restore/DR | Vault Ops / SRE | Client reports errors and app metrics | Alerts, recovery drills, and restoration capability |
| Protect secrets in heap, logs, traces, REST responses | App Dev | Cannot stop arbitrary code from leaking secrets | Tests confirming zero token/password/plaintext leaks |
| Control end-user access to business APIs | App Dev/Security, e.g., Spring Security | Does not handle REST caller authorization | Web/method security and object-ownership tests |

**Practical lesson:** "Adding Spring Vault" solves **connecting to and calling Vault APIs from Java**. Vault infrastructure and the permission contract must be in place for requests to run legitimately and reliably.

## 4. What Belongs to HashiCorp Vault Operations

### 4.1. Deploying Servers, Storage, HA, and Sealing

Vault runs as an independent process/cluster using an appropriate storage backend and HA model. For self-managed Vault, operations teams must:

- Configure nodes, listeners, storage, API/cluster addresses, TLS keys, DNS/networking, and load balancers/service discovery if used.
- Initialize Vault securely, manage unseal/recovery material under dual-control/storage procedures, or configure auto-unseal (if used) and protect access to the corresponding KMS/HSM.
- Handle the **sealed** state: when Vault is sealed, clients cannot simply add more retries to fetch secrets; the server must be restored per operational runbooks.
- Design HA topology, quorum, failure domains, and node replacement; evaluate failover behavior for in-flight application requests.
- Maintain a snapshot/backup strategy, restore verification, and DR drills; backups are sensitive assets requiring encryption, access control, and retention policies.

Spring Vault connects via the published Vault API address; it **never holds unseal keys, unseals clusters, manages quorum, or creates backups**.

With managed Vault services, part of the infrastructure (such as node/storage/HA operations) may be handled by the provider under contract. Customers must still establish who manages **auth roles, policies, secrets engines, identity trust, auditing, rotation, applications, and DR testing**; never assume every responsibility is offloaded.

### 4.2. Auth Methods, Workload Identity, and Token Policies

When an application runs on Kubernetes, it can use a ServiceAccount token to log in via Vault's **Kubernetes auth method**. Operations teams configure the auth endpoint, Kubernetes connectivity/trust, roles bound to ServiceAccounts and namespaces, and appropriate policies; application/platform teams deploy pods with the right identity.

Example identity contract—not a server auto-configuration command:

~~~yaml
workload: orders-service
namespace: prod
serviceAccount: orders-runtime
vaultAuthMount: auth/kubernetes
vaultAuthRole: orders-role
vaultPolicies:
  - orders-read-payment
vaultTokenTtl: defined-by-role-and-server-policy
~~~

Names are architectural illustrations. Whether Vault issues a token still depends on valid identity proof, auth role constraints, token settings, and server state. Java code **must not hold root tokens or unseal keys** to bypass authentication.

Distinguish:

- **Auth method:** verifies the workload and issues a Vault token.
- **Token:** credential sent to call Vault APIs, carrying policies/TTL and renewal/revocation conditions.
- **Policy:** Vault rule evaluated against API paths with capabilities such as `read`, `create`, `update`, `list`, and `delete`.
- **Spring `ClientAuthentication`:** how Java supplies identity proof or uses a token to establish a session; **not** a policy engine.

### 4.3. Mounts and Secrets Engine Configuration

Choose engines by business need:

| Engine | What Vault Ops/Security Must Configure | What the Application Must Do |
|---|---|---|
| **KV v2** | Enable mount/version, data/metadata ACL paths, retention/delete/destroy policies, read/write rights | Use exact mount + logical key, handle missing fields/versions, refresh on key change |
| **Database** | Backend connection, database roles/SQL grants, TTL/max TTL, revocation capability, backend admin credentials | Request credentials, track leases, update datasource/pool on renew/reissue |
| **Transit** | Create keys, key types, encrypt/decrypt/rewrap/rotate rights, protect key lifecycle | Send properly formatted payloads, store ciphertext, never log plaintext, handle key versions |
| **PKI** | CA/issuers/roles, allowed names, TTL, chain, CRL/OCSP per config and policy | Request/sign certificates, protect private keys, reload TLS context before expiry |
| **Auth/token** | Auth mounts, roles, policies, TTL/max TTL/renewability, identity mappings | Log in as workload, maintain valid session, handle expiry/revocation |

A mount such as `secret/` **does not automatically exist** on every Vault server; mount names and engine types are configured by administrators. When changing a mount, align both client paths and policy paths—do not just edit one string in Java.

### 4.4. Auditing, Monitoring, and Change Management

Vault provides server-side audit devices and observability signals. Operations teams must enable, protect, and monitor audit sinks, ensuring request logging complies with sensitive-data protection policies. Systems should distinguish **API access logs**, **cluster health**, **auth/policy errors**, **latency/throughput**, and **token/lease lifetimes**.

Every change to auth roles, policies, mounts, Transit keys, PKI issuers, or Database roles should be reviewed, version-controlled, and tested. Infrastructure as Code (IaC) and organizational deployment pipelines work well here; Spring Vault does not replace infrastructure change control.

## 5. What Does the Spring Vault Library Actually Do?

Spring Vault is a client library inside the Java application. Primary abstractions:

| API or Component | Client-Side Role | Vault-Side Prerequisites |
|---|---|---|
| `VaultOperations` | Interface for read/write/delete/engine operations | Token authorized for target path |
| `VaultTemplate` | Synchronous implementation executing requests, response mapping, and session/transport coordination | Reachable Vault API and matching secrets engine |
| `VaultEndpoint` | Specifies server host/port/scheme URL | Working DNS, listener, and TLS |
| `ClientAuthentication` | Strategy to obtain a login token or supply an existing token | Configured auth method, trust/role, and valid bootstrap credentials |
| `SessionManager` | Provides tokens to Vault requests | TTL, renewability, and policy constraints |
| `LifecycleAwareSessionManager` | Supports lifecycle/renewal for eligible login tokens | Server allows renewal; token not revoked |
| `VaultKeyValueOperations` | KV v1/v2 API at mount + logical key level | Matching KV mount version; `read`/`write` on path |
| `SecretLeaseContainer` | Tracks and manages leases for registered secrets/paths | Engine issues/renews/revokes leases per configuration |
| `VaultPropertySource` | Exposes Vault data into Spring's `Environment` | Secret/config context authorized for reading |

Spring Cloud Vault can use these client mechanisms to load config from Vault via Config Data, such as `spring.config.import: vault://`. Even so, that **does not** give Spring ownership of the Vault server or responsibility for backups, auditing, or policies.

### 5.1. A Java Example Doing Only the Client's Job

Assume Vault Ops has enabled KV v2 at mount `secret`, logical key `prod/orders/payment`, and granted read policy to `orders-service`. The application team simply injects the configured client and uses the exact key:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSecretGateway {

    private final VaultKeyValueOperations kv;

    public PaymentSecretGateway(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public String getPaymentApiKey() {
        VaultResponse result = kv.get("prod/orders/payment");
        if (result == null) {
            throw new IllegalStateException(
                "Required payment secret was not found");
        }
        Object value = result.getRequiredData().get("api-key");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException(
                "Required payment secret field is missing");
        }
        return key;
    }
}
~~~

The code above demonstrates calling `VaultOperations`; it **assumes the bean already exists** with proper endpoint, TLS, and workload authentication. The code does not configure Vault auth methods, create `secret/`, or set access policies.

### 5.2. The Missing Server Piece: HCL Policy

Vault operators/security can grant a minimal policy:

~~~hcl
# KV v2 mount secret/, logical key prod/orders/payment.
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

Compare the three paths:

~~~text
Spring KV API:   get("prod/orders/payment")
Vault HTTP API:  GET /v1/secret/data/prod/orders/payment
Vault policy:    secret/data/prod/orders/payment
~~~

The `data/` segment belongs to the KV v2 API; `/v1/` is an HTTP prefix that **must not appear in Vault policies**. The library saves Java from manually assembling HTTP paths in the high-level KV API, yet policy evaluation still happens server-side.

If the application needs KV v2 `list`, that capability normally applies to `secret/metadata/...` and does not follow automatically from `read`. Some backend auto-detection mechanisms may also call internal endpoints such as `sys/internal/ui/mounts/...`; verify exact version behavior before granting extra permissions.

### 5.3. Spring Vault Does Not Manage Every Application Object's Lifecycle

`VaultTemplate` fetching a database password does not mean it **swapped the password inside HikariCP**, closed old connections, or drained transactions. Likewise, `SecretLeaseContainer` can emit events when credentials/leases change, yet the application must **register the exact paths** and wire those events into secret consumers.

A value loaded into `Environment` by Spring Cloud Vault does not automatically update beans already holding old values either. In most systems, the application must explicitly design refresh/rebuild timing and outage handling.

## 6. Integration Contract Between App Dev and Vault Ops

Before writing services, both teams should define an **integration contract**. The goal is that every team shares one definition, can test it, and knows where to route errors.

| Attribute | Example for `orders-service` | Who Decides / Verifies? |
|---|---|---|
| Vault endpoint | `https://vault.internal.example:8200` | Published by Vault Ops; App Dev verifies TLS/connectivity |
| Auth method/mount | Kubernetes at `auth/kubernetes` | Configured by Platform/Security; App Dev matches it |
| Workload identity | ServiceAccount `orders-runtime`, namespace `prod` | Provisioned by Platform; Security binds role |
| Vault auth role | `orders-role` | Vault Ops/Security |
| Login token TTL | Per approved role/policy | Vault Ops; App Dev tests expiration/renewal |
| KV engine | KV v2, mount `secret` | Created by Vault Ops; App Dev uses `KV_2` |
| KV logical key | `prod/orders/payment` | Agreed by secret owner and App Dev |
| Vault ACL path | `secret/data/prod/orders/payment` | Security grants `read` |
| Returned data | Field `api-key`, excluding unnecessary fields | Secret owner defines schema |
| Rotation | Partner issues new key; app refreshes per plan | Secret owner and App Dev coordinate |
| Timeouts/retries | Bounded per SLO and endpoint semantics | App Dev + SRE |
| Observability/audit | Categorized errors, zero secret logging | App Dev emits metrics; Vault Ops manages audit |
| Recovery drills | Vault unavailable / sealed / token revoked | SRE/Vault Ops together with App Dev |

This contract should live in the organization's documentation and change-management process. Whenever mount names, roles, KV versions, or auth methods change, update **client configuration, policies, integration tests, and deployment plans together**.

### 6.1. Coordinated Deployment Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant SEC as Security / Owner
    participant OPS as Vault Ops
    participant APP as App Dev
    participant CI as Pipeline / Test Vault

    APP->>SEC: Propose workload + needed data + operations
    SEC-->>OPS: Approve least-privilege role/policy
    OPS->>OPS: Provision auth, mount, policy, secret/engine
    OPS-->>APP: Contract: endpoint, mount, path, TTL, role
    APP->>CI: Build app with Vault client config
    CI->>OPS: Test login/path/policy in test environment
    OPS-->>CI: Allow/deny and audit per configuration
    CI-->>APP: Integration and negative test results
    APP->>OPS: Align monitoring and runbooks before rollout
~~~

An effective workflow must include **negative tests**: the service reads its own secret yet **cannot read** another service's secret. A standalone login test is not enough to prove least privilege.

## 7. Token and Lease Lifecycles: Responsibilities on Both Ends

### 7.1. Vault Login Tokens

Vault Ops decides auth methods, trust rules, TTL/max TTL, renewability, and token policies. `ClientAuthentication` supplies Java's login mechanism; `SessionManager` handles obtained tokens. `LifecycleAwareSessionManager` can help renew eligible tokens, though not every token type is renewable or renewable indefinitely.

**Vault token expiration** means the client may be unable to call Vault further until a valid renewal or re-login occurs. A revoked token can also impact associated leases; verify engine- and case-specific behavior.

### 7.2. Dynamic Database Credentials and Leases

Operations configures the Database engine connection, account-issuing roles, SQL grants, default/max TTLs, and revocation behavior. When the app reads:

~~~text
GET /v1/database/creds/orders-reader
~~~

Vault can return a dynamic username/password, `lease_id`, `lease_duration`, and `renewable`. This lease has a separate lifecycle from the Vault login token.

~~~mermaid
flowchart TB
    ISSUE["Vault Database engine<br/>issues credential A + lease"] --> POOLA["Spring datasource/pool A"]
    POOLA --> TX["In-flight transactions"]
    EXP{"A nearing lease expiry?"} -->|"Renewable"| RENEW["Bounded renewal<br/>per policy"]
    EXP -->|"Non-renewable"| NEW["Issue credential B"]
    RENEW --> POOLA
    NEW --> POOLB["App creates pool B<br/>for new connections"]
    POOLB --> CUT["Drain pool A / shift traffic"]
    TX --> CUT
    CUT --> REVOKE["Revoke/expire A<br/>per strategy"]
~~~

How already open connections behave when a credential is revoked depends on the database, driver, pool, and backend; do not assume every open socket closes immediately. Spring Vault helps track leases on the client side, **yet cannot replace datasource design**.

### 7.3. KV Rotation, Transit Keys, and PKI Certificates

| Change Type | Vault Ops / Secret Owner | App Dev |
|---|---|---|
| **KV v2 API key** | Issues/stores new version, coordinates revocation at partner, manages old version retention | Invalidates cache/reloads client, monitors 401s from provider |
| **Transit key rotation** | Controls key versions, encrypt/decrypt/rewrap rights, and minimum decryption versions | Stores ciphertext, rewraps or re-encrypts old data as needed, never logs plaintext |
| **PKI certificate** | Manages CA/roles/TTLs/chains/revocation and valid issuance | Protects private keys, re-issues, swaps keystore/TLS context and active connections |
| **Dynamic Database creds** | Manages leases/TTL/revocation, SQL grants, and backend account management | Requests fresh credentials, updates connection pools, handles rollover errors |

**KV version differs from lease TTL, and lease TTL differs from Vault token TTL.** Transit ciphertext carries no DB lease; certificates have X.509 validity windows and their own TLS context swap cycle. Applying one mechanical rotation procedure to every engine will fail.

## 8. Incident Handling: Pinpointing the Right Team and Action

### Quick Diagnostic Table

| Observed Symptom | Check First | Primary Responsibility | What NOT to Do |
|---|---|---|---|
| App lacks `VaultOperations` bean | Dependencies, config, bean wiring, profiles | App Dev | Change Vault roles before the app even calls the API |
| DNS / connect timeout to Vault | Endpoint, DNS, network policies, routing | Platform/SRE with App Dev | Hard-code secrets to bypass errors without a safe plan |
| TLS handshake fails | CA trust, hostname, certificate, clock | Platform/Vault Ops + App Dev | Disable TLS verification |
| Auth login denied | Workload identity, auth role, audience/trust, token source | Security/Vault Ops/Platform | Switch to a root token |
| Vault returns 403 on KV read | Token/policy on API path, KV v1/v2, role | Security/Vault Ops; App Dev confirms path | Grant `path "*"` or retry forever with old token |
| Vault returns 404 or empty field | Key/mount/version, response schema, deleted data | Secret Owner + App Dev + Vault Ops | Treat 404 as 403, or fall back to insecure defaults |
| Vault is sealed | Health/seal state, unseal/auto-unseal process | Vault Ops/SRE | Expect `VaultTemplate` to unseal Vault |
| Vault 5xx/429 or overloaded | Cluster/engine health, rate limits, latency | Vault Ops/SRE; App Dev sheds load | Retry infinitely or retry non-idempotent issuance |
| Login token expired/revoked | TTL, renewability, auth strategy, session | App Dev + Vault Ops | Assume tokens never expire |
| Database credentials invalid | Lease/revocation/role and connection pool | App Dev + Vault Ops/DBA | Renew only the Vault token while ignoring the DB lease |
| Transit encrypt error | Key/role/policy, payload encoding, crypto engine | App Dev + Vault Ops | Store plaintext when Vault is unavailable |
| PKI cert expired | PKI TTL/role/issuer and TLS reload mechanism | Vault Ops + App Dev | Issue a new cert without loading it into the process |
| Missing audit events | Audit device/sink/permissions and request path | Vault Ops/Security | Believe client logs can replace server auditing |

Do not collapse every error into a single "secret not found" exception. For instance:

- **403:** Vault denied authorization; inspect policy/role/path—retrying with the same permissions rarely changes the outcome.
- **404:** mount, key, version, or resource is missing; inspect backend data and version.
- **TLS/network:** the client could not complete a secure call; fix infrastructure or trust configuration.
- **5xx/429/timeout:** possibly transient; use bounded retries with backoff + jitter mindful of endpoint idempotency.

For data required for authentication or encryption, when Vault is unavailable or policies deny access, the application should **fail closed** according to business rules. That means rejecting the secret-dependent operation instead of skipping authentication/encryption or using default credentials.

### 8.1. A Short Runbook for a KV v2 403 Error

1. **App Dev:** confirm the operation calls `opsForKeyValue("secret", KV_2).get("prod/orders/payment")` against the right endpoint. Never log the token value.
2. **Vault Ops/Security:** determine the token's identity and policies via safe audit/inspection tools; verify `read` on `secret/data/prod/orders/payment`.
3. **Security:** if that permission was approved yet missing, update the policy/role via change control; if unapproved, require the application to adjust its design.
4. **App Dev + CI:** re-run the positive read test and negative out-of-scope secret tests.
5. **SRE:** monitor 403/error rates and confirm the error stops recurring in the deployed environment.

Never paste raw tokens, secrets, or plaintext responses into tickets or runbooks. Diagnostic details should include service, environment, operation, status, and path only to the extent permitted by organizational policy.

## 9. High Availability, Recovery, and Application Behavior During Vault Outages

Vault is a critical infrastructure dependency. **Server HA** and **client resilience** complement each other, yet neither replaces the other.

### What Vault Ops Needs

- Monitor cluster status, quorum/storage, leader/standby or active nodes per edition/deployment capabilities.
- Protect TLS, network access, and dependencies like KMS/auto-unseal.
- Maintain backups/snapshots and recovery procedures **tested in isolated environments** with clear RPO/RTO targets.
- Drill failovers, sealed-state recovery, storage errors, zone outages, and policy/engine misconfigurations.
- Ensure audit sinks stay available without introducing unintended single points of failure.

### What the Application Needs

- Configure connect/read timeouts and appropriate retry limits, avoiding retry storms that hammer a struggling Vault.
- Limit secret fetches per request; evaluate caching for static KV, while avoiding caching revocable credentials indefinitely.
- Define startup behavior when mandatory config cannot be read: controlled failure, or degraded mode **only when business policy allows**.
- For runtime Transit or PKI dependencies, fail explicitly because the app cannot invent local cryptography with unissued keys.
- Design refresh/rotation and reload clients/datasources/TLS contexts; never rely on random restarts to fix expired credentials.

A static KV cache cannot replace a Database lease; a previously received ciphertext does not allow calling Transit decrypt when Vault is down. Distinguish **data already held** from **permissions or operations that must be requested again from Vault**.

## 10. Monitoring and Auditing: Both Sides Watching the Same Incident

### 10.1. Application-Side Signals

Track Vault request counts by operation group, latency, timeout rates, 403/404/5xx counts, login/renewal frequency, proximity to credential/certificate expiry, cache refresh counts, and downstream business error rates. Metric labels should carry vetted metadata such as service, operation type, environment, and status code.

Never put API keys, Vault tokens, private keys, Transit plaintext, database passwords, or response payloads into **logs, traces, or metric labels**. Protect `/actuator/env`, `/actuator/configprops`, heap dumps, and debugging tools that could expose sensitive data.

### 10.2. Vault-Side Signals and Auditing

Operations monitors node health, storage, seal state, auth failures, policy denials, audit delivery, active TTLs/leases, engine latency, and resource utilization. Vault auditing traces requests and responses per audit device configuration and data-protection rules; it **does not replace** verifying that applications never print secrets into logs.

### 10.3. Joint Root-Cause Analysis

A failed request can traverse four layers:

~~~text
REST user request
  -> Spring Security / business authorization
  -> Spring Vault client: auth, session, TLS, timeout
  -> Vault server: auth method, token, policy, secrets engine
  -> Target system: PostgreSQL / payment / TLS peer
~~~

A `403` from Vault differs from a `403` from Spring Security at the REST API. DB credentials issued successfully by Vault can still be rejected by the DB due to SQL grants or an expired lease. Organizations must assign an **incident owner per layer** and define safe correlation IDs/metrics to join events without leaking secrets.

## 11. Integration Testing: Prove the Contract, Not Just Function Calls

Unit tests mocking `VaultOperations` only prove code reads fields and handles synthetic responses. To verify real integration, you need an **isolated test-only Vault server** with auth, policies, and mounts mirroring the target environment; when testing the Database secrets engine, pair it with an appropriate test database.

| Test Case | App Dev Verifies | Vault Ops/Security Provisions / Verifies |
|---|---|---|
| **TLS connection** | Client CA trust, hostname verification, timeouts | Listener/certificates and network policies |
| **Workload auth** | Login with right identity; handle auth 401/403 | Auth mount/role bound to exact namespace/service account |
| **KV v2 read** | `VaultOperations` uses logical key and parses response | Mount version, `read` on `secret/data/...` |
| **Negative policy** | App cannot read out-of-scope secrets | Role/policy denies paths outside approval |
| **Token revoke/expire** | Session reconnects/renews or fails per design | Token TTL/renewability and revocation behavior |
| **DB dynamic creds** | Requests fresh credentials, cycles pool, handles expired lease | Database engine role, actual TTL/revocation |
| **Transit encrypt** | Base64 payload, ciphertext, zero plaintext fallback | Key/role, encrypt-only permission without decrypt if unneeded |
| **PKI issuance/rotation** | Receives certificate, reloads TLS context, new connections succeed | PKI CA/role, TTL, and revocation |
| **Vault failover/outage** | Timeouts/bounded retries and degraded/fail-closed behavior | HA/failover, seal/health, backup recovery |
| **Audit and sensitive data** | Logs/traces/metrics contain zero secrets | Audit pipeline captures expected events |

Tests must use synthetic data and never production tokens or credentials. Failover, sealed-state, and DR drills must run in authorized, scheduled test environments—never disrupt a production Vault merely to test an application.

### Example Release Acceptance Criterion

~~~text
GIVEN:
  orders-service authenticates with ServiceAccount orders-runtime
  Vault KV v2 at secret/
  Key prod/orders/payment has fake api-key field
  Policy grants read only on that key

WHEN:
  application calls PaymentSecretGateway.getPaymentApiKey()

THEN:
  returns api-key field with test value
  zero secrets appear in logs or REST responses
  accessing another service's secret is denied by Vault
  token expiration and Vault timeouts obey policy
~~~

This scenario requires **both sides working together**. You cannot prove a policy denial solely with Java mocks, nor prove memory/log protection solely via server audits.

## 12. Responsibility-Boundary Exercises

### Scenario A — Service Connects, Yet Cannot Read Secret

Vault returns 403 even though the token is valid. Verify the KV v2 mount, logical key, `secret/data/...` policy, and role bound to the workload. **Vault Ops/Security** owns granting approved permissions; **App Dev** owns sending the exact path and handling errors without leaking secrets.

### Scenario B — Vault Server Seals After an Infrastructure Incident

Multiple services simultaneously fail to read secrets. `VaultTemplate` code and policies have not changed. **Vault Ops/SRE** inspects the cluster, KMS/auto-unseal, and unseal/recovery procedures. **App Dev** ensures startup/runtime timeouts, bounded retries, and appropriate degraded/fail-closed behavior.

### Scenario C — DB Credentials Rotated, Yet Application Still Uses Old Account

Vault issued fresh credentials under the role, yet the connection pool retains the old username/password. **App Dev** must recreate/update the datasource and manage connections; **Vault Ops/DBA** verifies leases/revocation and SQL grants. You cannot blame `SecretLeaseContainer` alone.

### Scenario D — Cannot Decrypt Data After Transit Key Version Changes

Check the Transit key version, decrypt/rewrap permissions, minimum decryption version policy, and old-data rewrap workflow. **Vault Ops/Security** governs key policies and version bounds; **App Dev** manages ciphertext, migrations, and error handling. Never store plaintext just because decryption was denied.

### Scenario E — Vault Auditing Is Complete, Yet Secret Still Leaks

The service returns the raw API key inside a REST endpoint's JSON response. Vault checked the token and policy properly; **App Dev/Security** must fix authorization and response serialization. Vault auditing cannot stop a service authorized to read a secret from handing it out to others.

### Self-Check Questions

1. Can Spring Vault replace Vault Ops in enabling auth methods and building an HA cluster? Why or why not?
2. What does `VaultTemplate` do versus what does the Vault server decide when a request returns 403?
3. In KV v2, which policy path corresponds to `get("prod/orders/payment")` if the mount is `secret/`?
4. Why don't `LifecycleAwareSessionManager` and `SecretLeaseContainer` replace a datasource refresh plan?
5. When a cluster seals, who performs recovery actions and how should applications respond?
6. Which team owns preventing a retrieved API key from being logged? Can Vault auditing stop it?
7. Why must HA/DR drills and negative policy tests run outside mocked Java unit tests?
8. With Transit and PKI, what belongs to Vault key/certificate policy versus application code consuming the results?

## 13. Summary

Spring Vault is a **client library** inside the JVM: it helps Java applications use `VaultTemplate`/`VaultOperations`, authenticate by workload identity, and talk to Vault over HTTP/TLS. The HashiCorp Vault server is the **policy-enforcement and secret-management system**: the server requires auth methods, roles, policies, mounts, storage, HA, seal management, auditing, backups, and secure operations.

The meeting point is the **integration contract** covering identity, auth roles, token TTLs, mounts/paths, capabilities, response schemas, leases/rotation, and error behavior. Operations establishes trusted infrastructure; Spring Vault executes calls; the application team protects data and properly operates clients, pools, and TLS contexts after receiving secrets. Only when all three work together does moving secrets out of source code genuinely improve access control and lifecycle management.

## Official References

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Secret Lease Container](https://docs.spring.io/spring-vault/reference/vault/secret-lease-container.html)
- [HashiCorp Vault — How Vault Works](https://developer.hashicorp.com/vault/docs/about-vault/how-vault-works)
- [HashiCorp Vault — Authentication Methods](https://developer.hashicorp.com/vault/docs/auth)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — High Availability](https://developer.hashicorp.com/vault/docs/concepts/ha)
- [HashiCorp Vault — Seal and Unseal](https://developer.hashicorp.com/vault/docs/concepts/seal)
- [HashiCorp Vault — Audit Devices](https://developer.hashicorp.com/vault/docs/audit)
- [HashiCorp Vault — Integrated Storage](https://developer.hashicorp.com/vault/docs/configuration/storage/raft)
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki)

> **Deployment Note:** Exactly which duties are handled by internal teams versus a provider depends on self-managed vs. managed Vault, version, and service agreements. Role names, mounts, paths, and addresses in this lesson are synthetic placeholders for learning. Always consult version-matched documentation and test in an isolated environment before applying to production.
