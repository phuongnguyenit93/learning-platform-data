# Choosing the Right Update Mechanism for Stateful Components

> **Chapter:** Application Integration  
> **Scope:** In the **SPRING_VAULT** module, Java applications use `VaultTemplate`, workload authentication, and Vault ACLs to read KV secrets, receive leased database credentials, use Transit encryption, PKI, and other security resources. This lesson focuses on **delivering fresh secrets from Vault to already-initialized, stateful Java components**: `DataSource`/connection pools, HTTP/TLS clients, caches, mutable config, and long-lived sessions.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish the four stages—**detect change → fetch new data → apply to component → retire old state**—and identify which steps Vault/Spring Vault handle vs. what the app must handle.
2. Choose the right mechanism for static KV, leased dynamic database credentials, static database credentials, PKI certificates, and Vault auth tokens.
3. Explain when to use `VaultTemplate` re-reads, bounded polling, Spring Cloud `@RefreshScope`, `SecretLeaseContainer`, `CertificateContainer`, in-place updates, resource swaps, or rolling restarts.
4. Design updates for `DataSource`/JDBC pools, HTTP clients, TLS `SSLContext`s, caches, and long-lived connections without half-new/half-old state.
5. Test rotation successes/failures, token expiration, transient Vault outages, in-flight requests, and rollback mechanics.
6. Build security, monitoring, and integration-testing policies for secret updates in production.

## 2. The Problem: Reading a New Secret Does Not Mean the App Is Using It

Suppose `order-api` reads a password from Vault at startup and creates a HikariCP `DataSource`. An hour later, Vault issues a new password. Even if the application reads the new value into `Environment`, the connection pool may keep using the credentials captured at creation time, causing new connections to be rejected.

Similarly:

- A `WebClient` or `RestClient` using a TLS keystore/truststore loaded into an SSL context: rotating the secret holding the certificate does not make existing clients switch to the new certificate.
- A service holding an API key in a `final` field on a singleton: updating KV does not mutate that field.
- Dynamic database credentials: Vault mints **a new username/password and lease on every read**. Polling the endpoint like KV accidentally creates many database users.
- Transit encryption via `VaultTemplate` **typically does not hold key material in Java**: Vault rotates Transit keys server-side; the client keeps calling the same endpoint without necessarily recreating objects.
- Spring Vault can renew authentication tokens; that does not automatically refresh already-initialized JDBC or TLS connections.

```mermaid
flowchart LR
    V["Vault: new secret version"] --> A["Fetch or receive new data"]
    A --> B["Validate schema, permissions, expiry"]
    B --> C["Prepare candidate resource"]
    C --> D["Run health check on new resource"]
    D --> E["Route traffic to new resource"]
    E --> F["Drain in-flight work; close old resource"]
    D -- "Fail" --> G["Do not publish new config; alert"]
```

**Core mindset:** Vault is the source of truth for secrets. `VaultTemplate` is the client API. A **stateful resource** is an independent Java object with its own lifecycle, caches, sockets, pools, and threads. A secret refresh succeeds only when the consuming object actually transitions to using the valid secret.

## 3. Classifying Secrets and Update Mechanisms

Before choosing a solution, determine **whether the secret has a lease**, **who initiates changes**, **whether the consumer holds connections**, and **whether safe in-place updates are supported**.

| Vault data type | Source event / lifecycle | Recommended signal or update mechanism | Example consumer | Notes |
| --- | --- | --- | --- | --- |
| **KV v1/v2**: API keys, sensitive feature flags | Operator or pipeline writes a new value | Controlled polling, deployment/refresh trigger, or restart; compare KV v2 version | Key-holding singletons, client configs | Regular KV does not emit dynamic leases or push events to `SecretLeaseContainer` |
| **Dynamic database credentials** (`database/creds/role`) | Lease TTL, renewal, expiration/rotation | `SecretLeaseContainer` or dedicated lease manager | Hikari/JDBC `DataSource` | Every GET can mint a new user/lease; must cut over before old credentials expire |
| **Static database credentials** (`database/static-creds/role`) | Vault rotates the password of a fixed DB user | Track TTL until next rotation, poll/trigger to fetch password, and update pool | JDBC pool with stable username | Rotation TTL is not a per-read lease |
| **PKI certificate/key bundle** | Certificate expires or reissued | `CertificateContainer` (where supported) or scheduled reissue/refresh | TLS client/server, mTLS channels | Must build a new SSL context/client, not just overwrite files |
| **Vault login token** | TTL/renew/revoke/re-authenticate | `SessionManager`, Spring Vault auth and token renewal | `VaultTemplate` calls | Distinct from database credential or TLS lifecycles |
| **Vault Transit keys** | Version rotation, permission revocation, or policy change | Usually keep calling Transit endpoint; update client config if endpoint/policy changes | Encrypt/decrypt/sign clients | Never pull raw private keys out of Vault into JVM to rotate locally |
| **Rarely changing app secrets** | Updated during controlled deploys | Rolling restart across pods/instances | Startup-configured components | Simple and predictable if rollout timing is acceptable |

A secret can be **cached temporarily** by the app while still having no lease (KV). Conversely, leased credentials may depend on the **issuing token**; when that token expires or is revoked, associated leases can be revoked too. Never collapse all TTLs into a single clock.

## 4. Choosing a Strategy by Java Component Characteristics

| Component | Long-lived state held | Suitable strategy | Risk if only updating a property |
| --- | --- | --- | --- |
| Immutable value used for new requests (e.g., API key) | Key string in memory | **Atomic snapshot** or rolling restart | Old threads/fields keep old keys |
| Connection-pooled HTTP client | Sockets, TLS, auth interceptors | Build new client, test, swap reference/route, drain and close old client | Initialized TLS/sessions/headers still use old values |
| HikariCP `DataSource` | JDBC connection pool, username/password | Manage pool lifecycle; verified config update or **blue/green pool swap** | Pool keeps old credentials; open connections may outlive rotation |
| Redis/Kafka/AMQP connectors | Connections, sessions, subscriptions, consumer state | Official reconnect/re-auth APIs or build new connector and drain | Long-lived connections do not auto-reauthenticate |
| `SSLContext`, keystores, trust managers | Loaded trust anchors, key managers | Build new TLS context and swap client/server connector | Updated files/truststores do not update running instances |
| Cache holding sensitive responses | Cached entries, TTL | Invalidate/version cache on secret change; controlled eviction | Cache serves stale results despite updated source |
| `@ConfigurationProperties` / `@RefreshScope` bean | Config bound from `Environment` | Refresh property sources and beans per framework; inspect dependencies | Rebinding does not guarantee child resources recreate |
| Stateless adapter calling `VaultTemplate` | Little or no secret cache | Rely on token/session manager, fetch from Vault on demand | Avoid adding another cache layer needlessly |

### 4.1. Practical Decision Tree

```mermaid
flowchart TD
    A{"Does the secret have a dynamic lease?"} -->|Yes| B["Use lease lifecycle and rotation schedule"]
    A -->|No| C{"Does a certificate have an expiry?"}
    C -->|Yes| D["Schedule reissue / CertificateContainer"]
    C -->|No| E["KV / static credential: version / TTL / trigger"]
    B --> F{"Does consumer hold connections or state?"}
    D --> F
    E --> F
    F -->|No| G["Atomic snapshot / property rebind"]
    F -->|Yes| H{"Does resource support safe live swap?"}
    H -->|Yes| I["Apply + re-verify real connection"]
    H -->|No| J["Build new resource -> verify -> swap -> drain"]
    I --> K["Monitor errors and readiness"]
    J --> K
    G --> K
```

Define the **overlap window** between old and new secrets (when the upstream supports it). Replacing an API key and immediately revoking the old one can break in-flight requests; with max-TTL DB leases, fetch new credentials early enough to validate before the old lease is revoked.

## 5. Four Levels of "Refresh" in Spring

**Level 1 – Re-reading Vault:** `VaultTemplate.read("secret/data/app")` fetches a new value. Java objects holding the old version do not update automatically.

**Level 2 – Updating property sources:** Spring Cloud Vault loads secrets into Spring `Environment`. Updating Vault does not automatically mean `Environment` reloaded; an explicit refresh operation/schedule matching config and version is required.

**Level 3 – Rebinding/recreating beans:** Spring Cloud Context `@RefreshScope`, `RefreshScope.refresh(...)`, or `/actuator/refresh` marks scoped beans to recreate on next access once property sources update. Other beans that copied values earlier can stay stale.

**Level 4 – Refreshing real resources:** connection pools, SSL contexts, HTTP connectors, or sessions must actually adopt new credentials/certificates and close old state cleanly. Level 4 often requires custom application code.

### 5.1. `@RefreshScope` Is Helpful, Not Universal

```java
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class UpstreamClientConfiguration {

    @Bean
    @RefreshScope
    UpstreamApiSettings upstreamApiSettings(
            org.springframework.core.env.Environment env) {
        String key = env.getRequiredProperty("upstream.api-key");
        return new UpstreamApiSettings(key);
    }
}

record UpstreamApiSettings(String apiKey) {}
```

This illustrates a configuration-value bean. When refresh triggers properly, the `@RefreshScope` proxy creates a new target bean against the updated `Environment`. However, if another client **copied** `apiKey()` into a field at startup, that client still requires its own refresh.

**Important limitation:** per Spring Cloud Commons, `HikariDataSource` is in `spring.cloud.refresh.never-refreshable` by default. Never put `@RefreshScope` on Hikari expecting a running pool to swap credentials and preserve connections safely. Spring AOT/native images also restrict context refresh; verify behavior on your exact Spring Cloud version.

If using `/actuator/refresh`, lock down the endpoint with authentication/authorization, auditing, and network controls; never expose config-refresh endpoints publicly. Mass refreshes mutate many beans simultaneously, so test side effects carefully.

## 6. KV v2: Updating Stateful Config via Versions and Atomic Snapshots

An API key stored in KV v2 has no dynamic lease. If the application must adopt a new key without restarting, it can **perform controlled reads** (e.g., every 30–60 seconds when latency and policy allow), inspect the KV version, and swap **an entire snapshot** for new requests.

### 6.1. Preparing Paths and Policies

Assume KV v2 is mounted at `secret/` with data at `app/order-api`:

```bash
# Operator writes secret versions into KV v2:
vault kv put -mount=secret app/order-api api-key=sample-key-v1

# Later rotates secret via governed workflow:
vault kv put -mount=secret app/order-api api-key=sample-key-v2
```

Policy for the Java workload granting read-only access to the exact data:

```hcl
path "secret/data/app/order-api" {
  capabilities = ["read"]
}
```

This is the **KV v2** API path. With the `vault kv` CLI using `-mount=secret`, do not insert `data/` after the mount; whereas raw `VaultTemplate.read` requires `secret/data/...`. Reading metadata independently via `secret/metadata/...` requires separate permissions; the snippet below reads `metadata.version` directly from the data-read response.

### 6.2. Java: Read, Validate, and Swap State Atomically Without Half-Updated Config

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Component
public final class OrderApiKeyProvider {

    public record Snapshot(long version, String apiKey) {}

    private final VaultTemplate vault;
    private final AtomicReference<Snapshot> current =
            new AtomicReference<>();

    public OrderApiKeyProvider(VaultTemplate vault) {
        this.vault = vault;
    }

    // Call at startup before serving requests, and from scheduled/triggered refresh.
    public void reload() {
        VaultResponse response = vault.read("secret/data/app/order-api");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault KV value unavailable");
        }

        Object rawData = response.getData().get("data");
        Object rawMeta = response.getData().get("metadata");
        if (!(rawData instanceof Map<?, ?> data)
                || !(rawMeta instanceof Map<?, ?> metadata)) {
            throw new IllegalStateException("Unexpected KV v2 response");
        }

        Object keyValue = data.get("api-key");
        Object versionValue = metadata.get("version");
        if (!(keyValue instanceof String key) || key.isBlank()
                || !(versionValue instanceof Number number)) {
            throw new IllegalStateException("Invalid KV payload/version");
        }

        Snapshot candidate = new Snapshot(number.longValue(), key);
        // Replace snapshot atomically; callers never observe half-new/half-old state.
        current.updateAndGet(previous ->
                previous == null || candidate.version() > previous.version()
                        ? candidate
                        : previous);
    }

    public Snapshot snapshot() {
        Snapshot value = current.get();
        if (value == null) {
            throw new IllegalStateException("API key not loaded");
        }
        return value;
    }
}
```

Each controller/client should grab **one snapshot per request** and use fields from that single snapshot rather than reading multiple fields at different times. `AtomicReference` publishes the full object consistently; it **does not** auto-reload, verify whether the upstream still accepts the key, or close connection pools. `reload()` must run at startup (before readiness), on a monitored schedule, or from an authenticated pipeline change event.

When using periodic refresh, schedule with `@Scheduled(fixedDelayString=...)` or a scheduler with exponential backoff, per-pod jitter, and rate limits. Never call Vault on every HTTP request just to fetch the same API key. Across hundreds of pods, stagger polling to limit Vault load and avoid thundering herds.

Note on KV versions: versions only increment on writes to the **same path**. If an operator intentionally rolls back to an older secret by writing its contents as a **new version**, the code above updates cleanly. If you ever need to *pin* a specific older version, design a dedicated workflow—never downgrade version checks inside the JVM blindly.

### 6.3. API Key Cutover Window

When the upstream supports **two simultaneous active keys**:

1. Mint the new key and verify permissions.
2. Write the new key to KV (new version).
3. Application detects version change, validates, and sends new key on subsequent requests.
4. Confirm authentication success rates across all instances before revoking the old key.

If the upstream permits **only one valid key**, coordinate a synchronized cutover or rolling restart accepting a brief transition window. An atomic swap inside the JVM cannot make an upstream accept both keys.

## 7. Dynamic Database Credentials: Use Lease Events, Never Poll Like KV

With `database/creds/orders-readonly`, every read can instruct Vault to create a **brand-new** database user, password, and lease. Polling every 30 seconds to "check for changes" is wrong.

Spring Vault's dedicated tool is `SecretLeaseContainer`. It tracks registered secrets, renews leases while allowed, and emits events for creation, rotation, expiration, or errors. Vault **does not push real-time events** to the JVM; Spring Vault polls/interacts with Vault based on TTL schedules. Events can arrive **after** the true TTL deadline.

### 7.1. Event Types to Understand

| Event | Meaning | Stateful component reaction |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial credentials/lease received | Prepare new pool/connector and verify login |
| `AfterSecretLeaseRenewedEvent` | Existing lease renewed successfully | Update remaining lifetime; no need to swap username/password |
| `SecretLeaseRotatedEvent` | New credentials received on rotation (a subclass of created event) | Warm up new resource, swap, drain old resource |
| `SecretLeaseExpiredEvent` | Lease detected as expired | Check active generation; block use of invalidated credentials |
| `SecretLeaseErrorEvent` | Error fetching secret or renewing/rotating | Signal readiness/degraded, bounded retries, never log passwords |
| `AfterSecretLeaseRevocationEvent` | Lease revoked successfully | Ensure old resource is no longer handed to new requests |

### 7.2. Java: Listening for Newly Issued Credentials

The example below wires lease events to an application pool-update layer. Intended for projects managing the container **directly**—avoid registering a second container if Spring Cloud Vault already auto-configures management for the same secret.

```java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;

@Configuration
public class DatabaseLeaseConfiguration {

    public interface PoolCutover {
        // Enqueue creation + testing of new pool, then swap and drain old pool.
        // Never block the lease-event thread.
        void propose(String username, String password);
    }

    @Bean
    SecretLeaseContainer databaseLeaseContainer(
            VaultOperations vault,
            TaskScheduler scheduler,
            PoolCutover cutover) {

        SecretLeaseContainer leases =
                new SecretLeaseContainer(vault, scheduler);

        RequestedSecret requested = leases.requestRotatingSecret(
                "database/creds/orders-readonly");

        leases.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }

                // Also catches SecretLeaseRotatedEvent since it is a subclass.
                if (event instanceof SecretLeaseCreatedEvent created) {
                    Map<String, Object> data = created.getSecrets();
                    String username = (String) data.get("username");
                    String password = (String) data.get("password");
                    if (username == null || password == null) {
                        throw new IllegalStateException(
                                "Incomplete database credentials");
                    }
                    cutover.propose(username, password);
                }
            }
        });

        // Spring manages the lifecycle bean and calls start() after bean
        // configuration; do not attach listeners after start().
        return leases;
    }
}
```

`PoolCutover` is an **application contract** you implement: the event listener merely delivers a candidate and does not guarantee the resource actually switched safely. Run cutover tasks on a bounded, monitored executor and guard generation ordering so a delayed older-credential event can never overwrite a newer resource.

Key implementation conditions:

- Listeners must be registered **before** `SecretLeaseContainer` starts; otherwise the initial event can be missed.
- `requestRotatingSecret` means the container requests new credentials when the old lease expires; it does not guarantee cutover completes before the DB rejects the old user.
- On Spring Vault versions supporting `ManagedSecret`, you can simplify event handling, though you still must verify how the pool adopts credentials and drains old connections.
- Watch the **Vault session token** too: when the token that issued a lease expires or is revoked, dynamic leases under that session can be revoked. `SessionManager` and token lifecycles must stay aligned with secret lifecycles.
- In Spring Cloud Vault, database backend config populates initial properties and manages leases per version capabilities; documentation notes that hitting `max_ttl` may not automatically re-issue credentials and reconfigure `DataSource`. Test end-to-end rather than trusting a single annotation.

## 8. `DataSource` / HikariCP: Updating Credentials via Resource Cutover

Example: `order-api` holds credential `v-orders-a` with a 1-hour TTL; after rotation it receives `v-orders-b`. HikariCP maintains physical connections; updating `username/password` may affect only **connections created afterward**, without altering credentials on already-open sockets.

### 8.1. Blue/Green Pool Flow

```mermaid
sequenceDiagram
    participant Vault as Vault
    participant M as Credential manager
    participant A as Active pool A
    participant B as Candidate pool B
    participant API as API request
    Vault-->>M: Credential B + lease B
    M->>B: Create pool with B
    M->>B: Test SELECT 1 + business privileges
    alt Verification succeeds
        M->>M: Atomically switch active reference A -> B
        API->>B: New requests acquire connections from B
        M->>A: Stop serving new requests; drain in-flight work
        M->>A: Close pool A within timeout
    else Verification fails
        M->>B: Close candidate B
        M->>M: Degraded alert; do not publish credential B
    end
```

A production implementation can place a stable `RoutingDataSource`/proxy in front of multiple pools and swap the target, or use a lifecycle manager holding `AtomicReference<PoolGeneration>`. **Never swap a bare `HikariDataSource` field** while requests still use the old pool: use reference counting, transaction boundaries, or connection-draining mechanics so active transactions aren't severed mid-flight.

**Recommended sequence:**

1. Receive credential B and its remaining lease duration.
2. Build pool B with standard JDBC URL/TLS/timeouts and verify with a fresh connection and minimal query.
3. Promote generation B to active so **new** requests use pool B.
4. Wait for A's in-flight requests/transactions to finish or hit an approved grace timeout.
5. Close A and monitor remaining live physical connections.
6. Revoke lease A post-cutover when the app owns the lease and workflow permits; if Vault already revoked or expired it earlier, handle that error gracefully.
7. If B fails health checks, keep A only while A's lease remains valid and update readiness/alerts—never run indefinitely on expired credentials.

Hikari settings such as `maxLifetime`, `idleTimeout`, and `connectionTimeout` help govern connections, but **do not** replace lease management or DB grants. When rotating a password on a single static username, ensure every instance retrieves the new password, in-flight transactions drain cleanly, and database audits clearly separate credential generations.

### 8.2. When Do In-Place Updates Work?

Some JDBC pools/connectors expose APIs to update credentials and actively close/evict connections; if vendor-supported and genuinely tested for both **new connections** and **in-flight transactions**, that can suffice. For zero-downtime needs and short-lived dynamic database roles, building a candidate pool and cutting over gradually is usually easier to reason about.

Avoid putting `@RefreshScope` directly on HikariCP expecting Spring to swap connections automatically. If the app lacks cutover infrastructure, choose a **rolling restart** with `maxUnavailable`, readiness gates, and sufficient credential overlap—still accounting precisely for when dynamic leases get revoked.

## 9. Static Database Credentials: Refresh by Rotation TTL, Not Lease Renewal

`database/static-creds/orders-app` returns a fixed username, the current password, and time remaining until the next scheduled rotation. Each read **does not** create a separate dynamic user/lease like `database/creds/...`.

Update options:

1. If Vault uses `rotation_period` or `rotation_schedule`, track `ttl`/`last_vault_rotation` and the configured schedule. Trigger refresh slightly ahead/around rotation with backoff/jitter and verify the new password actually connects.
2. Use `VaultTemplate.read("database/static-creds/orders-app")` to fetch the current password using a workload token with `read`. Never run `vault lease renew` on the `ttl` field from `static-creds`.
3. Upon detecting a new password, update or recreate the connection pool through the same verify-then-swap/drain flow.
4. If multiple pods share `orders_app`, establish a **coordination plan** with DBAs and operators; never let each pod rely on startup-cached passwords.
5. Monitor Vault rotation errors and DB auth failures. If Vault failed to rotate, never assume `ttl=0` means a new password exists.

To reduce rotation blast radius in production with many clients, split DB accounts per workload where permission budgets and database limits permit.

## 10. PKI and TLS: Swapping Certificates Means Swapping the Connection Context

PKI-issued certificates carry their own `notBefore`/`notAfter`, key pair, and trust chain. Writing a new bundle in Vault or replacing a keystore file **does not make** live `SSLContext`s, `SSLEngine`s, or active TLS connections reload automatically.

Minimum steps:

1. Track expiration dates and fetch/reissue certificates **before** expiry with a safety margin.
2. Validate that the private key matches the leaf certificate, chain is valid, CA is trusted, SAN/hostname match, key usage matches, and validity window is current.
3. Build a new `KeyManager`/`TrustManager` and `SSLContext`; construct a new HTTP/gRPC/TLS client or reload-capable listener.
4. Test a real TLS connection against a lab/staging endpoint.
5. Atomically publish the new client/context and drain old connections; ensure a transition window where both certificates are trusted.
6. Securely wipe private-key bytes and temp files; never write PEM/key contents to logs.

On supporting Spring Vault versions, `CertificateContainer` and `ManagedCertificate` track certificates, trigger reissue/rotation, and emit certificate events. Unlike dynamic secrets, many PKI certificates are issued **without a renewable lease** and must be managed via **certificate expiry/reissue**. Check API compatibility with your Spring Vault version.

For Java HTTP clients, a singleton `RestTemplate` or `WebClient` can hold long-lived connection pools and TLS contexts. Updating `Environment` does not tear down already-handshaken TLS sockets; you need client recreation or verified library hot-reload support.

**Note:** When migrating CA/trust anchors, allow a phase trusting **both old and new CAs** before rotating leaf certificates. Updating truststores too early rejects nodes still presenting the old certificate.

## 11. Vault Auth Tokens, Secret Leases, and Transit Rotation Boundaries

Three separate "clocks" must be monitored:

| Clock | Subject | Refresh mechanism | If expired |
| --- | --- | --- | --- |
| **Vault login token TTL** | Token used by `VaultTemplate` | Spring Vault auth / `SessionManager` renew or re-login | Cannot call Vault APIs; leases issued under that token may be revoked |
| **Dynamic secret lease TTL** | Vault-issued DB user / cloud credential | `SecretLeaseContainer` renew/rotate; Vault lease API | Credentials may be revoked or stop authenticating |
| **PKI certificate validity** | Actual certificate/keypair | Reissue/rotation ahead of expiration | TLS handshakes fail even while the Vault token stays valid |

Refreshing the login token **does not** refresh DB credentials, certificates, or clients. When re-authentication issues a new token, verify `SecretLeaseContainer`/secret lifecycles stay registered to continue tracking—check `SessionManager`/auth listener wiring for your exact Spring Vault version.

**Transit encryption differs:** when Vault rotates `transit/keys/orders-pii`, `encrypt` defaults to the latest key version; Java keeps sending Base64 plaintext to the same `transit/encrypt/orders-pii` path. The app does not swap a local AES key because key material remains in Vault. Recreate clients only if endpoints, mounts, derived contexts, or policies actually change. Old ciphertexts retain their version prefix; rewrapping or deprecating old versions requires a separate workflow.

## 12. Rollout Operations: Correctness Beats "Fastest Refresh"

### 12.1. Commit / Rollback Conditions

A new secret counts as **applied** only when:

- Payload matches schema with all required client fields, non-empty and untruncated.
- Auth and policies permit accessing the target system (DB, API, TLS).
- The candidate resource passes a real connection/handshake check.
- Switching new traffic and draining old resources have verification checks, timeouts, and observability.
- On failure, the component reports clear degraded status without falling back to hard-coded/plaintext credentials.

**Rollback** is safe only if the old credential/certificate **has not been revoked or expired**. Once the upstream revokes the old key, swapping back inside the JVM will not restore access; issue valid new credentials and fix the root cause instead.

### 12.2. Preventing Out-of-Order Events from Corrupting State

During rapid back-to-back rotations, event/generation B may finish testing after C. Without guards, B overwrites C:

```text
Vault:     Credential A -> B -> C
Worker-1:      test B --------------> publish B (too late)
Worker-2:            test C -> publish C
```

Fix: attach a source **generation/version** or monotonic coordinator sequence, verify the candidate is still valid, and swap only if the candidate's generation remains the newest. For KV v2 use `metadata.version`; for dynamic leases use lease identity and an app-tracked cutover sequence—never assume usernames sort chronologically.

## 13. Monitoring, Error Handling, and Integration Testing

### 13.1. Failure and Action Matrix

| Scenario | Expected behavior | What never to do |
| --- | --- | --- |
| KV polling hits Vault 5xx/timeout | Retain verified snapshot if still within valid window; signal degraded if stale | Overwrite secret with null/empty or plaintext fallback |
| New KV response misses required field | Reject publish, keep valid snapshot within window; alert on schema error | Overwrite half the fields |
| Dynamic lease renewal fails near max TTL | Proactively rotate/build replacement resource; flip readiness if out of time | Keep opening new connections with a revoked user |
| New DB credentials arrive but test login fails | Do not swap candidate; inspect Vault role, DB grants, and pool | Close the old pool before verifying the new one |
| Static password rotates across multiple pods | Pods refresh/swap pools in coordination; monitor login failures | Assume fixed username implies fixed password |
| PKI bundle missing intermediate CA | Reject new bundle, inspect chain, reissue | Disable TLS verification |
| Rotation events arrive out of order | Coordinator discards older generation | Overwrite newer resource with stale credentials |
| Vault token revoked | Workload re-authenticates; restore secret lifecycles if permitted | Embed a root token in code |
| Unauthorized `/actuator/refresh` call | Block access, audit, restrict endpoint to admins | Expose full-bean refresh publicly |

**Suggested metrics:** `secret_refresh_attempt_total{kind,result}`, `secret_refresh_success_timestamp`, `secret_age_seconds` (never containing secret values), `credential_lease_seconds_remaining`, `certificate_days_to_expiry`, `active_resource_generation`, `jdbc_auth_failures`, `tls_handshake_failures`, `pool_cutover_duration_ms`, and `vault_request_errors` by HTTP class. Never place `password`, raw tokens, full lease IDs, or PEMs in metric labels, logs, or traces.

### 13.2. Testcontainers / Dev Vault Integration Test Scenarios

Use an isolated dev/test Vault server, test PostgreSQL database, and Spring Boot app with scoped policies. All lab credentials are fake; never run workloads with root tokens in production.

1. **KV:** write `api-key=v1`, call `reload()`, confirm client uses v1; write KV v2 `api-key=v2`, trigger reload, confirm new requests use v2 while requests holding snapshot v1 never see half-updated state.
2. **KV errors:** write a payload missing `api-key` or make Vault briefly unreachable; confirm failed reload does not publish broken config and emits metrics/alerts.
3. **Dynamic DB:** issue credential A, build pool A, run `SELECT 1`; trigger rotation to B, test pool B before swapping, finish A's in-flight requests, verify pool A closes.
4. **TTL:** test short leases and renew/revoke failures; verify readiness flips to `NOT_READY` when no valid credential remains rather than opening connections with expired users.
5. **Static DB:** rotate `database/rotate-role/orders-app`, confirm username stays unchanged while password updates; app pool updates and new connections log in.
6. **PKI/TLS:** issue short-lived cert on test Vault PKI, swap bundle, verify handshake succeeds with new client; mismatched chain must be rejected.
7. **Token:** revoke workload token or force re-login; verify app logs no credentials and recovers solely via authorized identity.
8. **Concurrency:** feed events B/C out of order; verify B never publishes after C.
9. **Policies:** KV token cannot read `database/creds/...`; database token lacks role-admin or Transit key permissions.
10. **Rolling restart:** for components lacking safe hot-swap, test ready pod count and continuous availability across rollout.

**Completion criteria:** after every rotation, new requests use valid new secrets; in-flight requests complete per policy; zero secrets leak to logs; evidence shows no rollback to expired credentials; and the app detects, monitors, and recovers cleanly via valid paths.

## 14. Pre-Production Checklist

- [ ] Defined **secret type, update trigger, lease/TTL, and apply deadline** for every Vault path.
- [ ] Separated `Environment`, bean, and stateful connection updates; never assume reading a secret means it took effect.
- [ ] KV has controlled triggers/versions/polling jitter and rate caps; dynamic creds endpoints are never polled like KV.
- [ ] Dynamic credentials have lease management and pool cutover plans ahead of revocation/max TTL.
- [ ] Static credentials have rotation schedules and cross-client synchronization for shared accounts.
- [ ] PKI/TLS has reissue/validation, fresh SSL contexts, and connection draining.
- [ ] HikariCP, HTTP clients, and Kafka/Redis connectors are explicitly tested for hot swap—or use rolling restarts.
- [ ] Token lifecycles and secret lease lifecycles are monitored separately; workload identities/ACLs obey least privilege.
- [ ] Candidates publish only after validation; updates are atomic, reject stale generations, and enforce readiness gates.
- [ ] Overlap/grace periods or old-credential revocation timings are analyzed.
- [ ] Refresh failures never log secrets, fall back to plaintext, or use hard-coded credentials.
- [ ] Tested concurrency, 403, 5xx, timeouts, Vault sealed, DB login failures, TLS cert expiry, and rollouts.

## 15. Official References

- [Spring Vault — Credentials Rotation: SecretLeaseContainer, ManagedSecret, token lifecycle, and certificates](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault — SecretLeaseCreatedEvent API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html)
- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Cloud Vault — Secret Backends: KV and Database](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [Spring Cloud Commons — Application Context Services and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [HashiCorp Vault — Key/Value Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [HashiCorp Vault — Token and Lease Concepts](https://developer.hashicorp.com/vault/docs/concepts/lease)
