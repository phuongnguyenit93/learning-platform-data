# Cache Scope and Usability Lifetime of Retrieved Data in Spring Vault

## 1. Why Successfully Read Data Can Still Become a Problem

Java applications using **Spring Vault** frequently fetch data from HashiCorp Vault via `VaultTemplate`: configuration values in KV secrets, dynamic usernames/passwords from the Database Secrets Engine, Transit keys and operations, or PKI certificates. To cut down requests to Vault, developers often retain retrieved data inside singleton beans, object caches, config variables, or connection pools. However, **holding data in memory does not mean that data remains valid or fresh enough to use**.

For example, `orders-service` reads a database password from Vault at 09:00. By 09:30, Vault has rotated the credential, yet the application's `HikariDataSource` is still trying to open new connections with the old password. Another variant: the application's token is still valid, yet key `secret/data/orders` in KV v2 was updated by an operator. If the app keeps reading the cached copy from startup, it never gets the new value even though every Vault request has valid permissions.

In the **Application Rotation** chapter of the **SPRING_VAULT** module, this lesson focuses on two decisions every application must make explicit:

1. **Cache scope:** is the copy retained for a single call, a bean, one JVM/pod, a connection pool, or shared across the cluster?
2. **Usability lifetime (use-by/freshness window):** how long does the application permit that copy to keep being used, and what happens when it must be replaced or invalidated?

The goal is to design the path **Vault → retrieved data → cache → consumer**, properly combining TTLs, leases, rotation events, policies, error handling, monitoring, and integration testing.

> **Foundational principle:** the TTL returned by Vault, the freshness limit permitted by business rules, and the lifetime of active connections/certificates are different quantities. Design for each secret type individually; never apply one timer mechanically across everything.

## 2. Four Copies and Four Clocks

A request can pass through multiple copies of data:

```mermaid
flowchart TD
    V[(HashiCorp Vault)] -->|Read KV or issue dynamic secret| C[Spring Vault client / VaultTemplate]
    C -->|Response| M[Application cache / property source]
    M -->|Bind / construct| B[Bean or runtime consumer]
    B -->|Open connection / TLS handshake| R[(Database or target system)]
    V -.->|Renew, revoke, rotate| L[Lease / certificate lifecycle]
    L -.->|Event / refresh policy| M
    M -.->|Reload / reconfigure| B
```

| Layer | What Is Stored | Clock or Termination Condition |
| --- | --- | --- |
| Vault secrets engine | KV version, dynamic credential lease, certificate, or key metadata | Backend-dependent: KV versioning, lease TTL, certificate `notAfter`, revocation |
| `VaultTemplate` response | Value returned from a single Vault request | The response itself is a snapshot; it does not auto-update when Vault data changes |
| Application cache / property source | Snapshot reused across subsequent requests | App-defined TTL, invalidation signals, secret lifecycle events, refresh |
| Consumer (DB pool, HTTP/TLS client, bean) | Password/key/certificate copied into config or connections | Bean/connection lifetime, reloadability, operational policy, downstream rejection |

A secret can be **updated in the cache** while **the consumer still uses the old copy**. For example, updating a property in `Environment` does not guarantee that a bean initialized with `@Value` or an open connection pool picks up the new value.

### 2.1. Three Non-Interchangeable Concepts

- **Validity:** do the source and target system still accept the credential/certificate? Dynamic credentials can expire or be revoked; certificates can expire; tokens can be invalidated.
- **Freshness:** does the data used by the app reflect the current version in Vault? An older KV value might still have valid syntax yet differ from recently updated data.
- **Availability:** if Vault/network goes down temporarily, can the app keep processing requests? Policy allowing valid cached copies must be clearly separated from using revoked credentials.

For sensitive systems, a **cache hit** never proves all three conditions hold.

## 3. Choosing Cache Scope by Identity and Need

| Scope | Example | Pros | Risks to Manage |
| --- | --- | --- | --- |
| Single call | Read secret then use for one operation | Minimal lingering state | Every call may add a Vault request, increasing latency |
| One HTTP request / one job | Snapshot retained across a single transaction | Credentials never change mid-work | Long requests can exceed TTL; need deadlines |
| Application bean | Singleton holding a KV snapshot | Fast reuse within the same JVM | Early-initialized beans can retain stale values long-term |
| `SessionManager` | Caches **Vault token** per workload identity | Cuts redundant logins, manages token lifecycle | Token cache is not a KV or dynamic-credential cache |
| `SecretLeaseContainer` | Tracks dynamic secret leases per instance | Renews/rotates per Vault lifecycle | Consumers must apply new credentials; requires scheduler and event handling |
| Connection pool / TLS context | DB account or certificate inside client | Efficient connection reuse | Old connections/key material may linger after rotation |
| Single JVM/pod | Snapshot shared across a service's threads | Bounds exposure, isolates failures | Each pod refreshes at different times |
| Distributed / cluster-wide cache | Shares raw credentials across multiple pods | Cuts some read requests | Widens secret access surface, hard to sync revokes, breaks workload isolation |

**Default recommendation:** confine secret caches to the **application/workload instance scope**, with least-privilege access. Each pod uses its own workload identity to fetch its Vault token and secrets. Only use a shared cache for sensitive data after explicit trust-boundary analysis, encryption/ACL/auditing, invalidation rules, and clear architectural justification.

Within a single JVM, multiple threads can read an **immutable snapshot** via a thread-safe reference. This differs from sharing a mutable `Map` holding username/password updated field by field; the latter can hand thread A the new username with the old password.

## 4. Do Not Apply Identical TTL Reasoning to KV, Dynamic Credentials, and Tokens

| Data Type | Validity Boundary Source | What App Cache Should Rely On | What to Do After Rotation? |
| --- | --- | --- | --- |
| **KV v1/v2** | KV stores data/versions; does not issue **dynamic leases** | Business freshness SLA, version metadata, proactive refresh | Re-read new version and apply to consumer |
| **Database/AWS dynamic credentials** | Vault lease ID, `lease_duration`, `renewable`, max TTL, and revocation | Renew/rotate via `SecretLeaseContainer`; local cap earlier than expiry | Update credentials and affected connections/SDKs; handle old lease |
| **Vault login token** | Token TTL, `renewable`, max TTL, revocation | `SessionManager`/`LifecycleAwareSessionManager` | Renew or re-login; never use this TTL as a KV cache TTL |
| **PKI certificate** | X.509 `notBefore/notAfter`, issuer, cert revocation | Certificate lifecycle, rotate before `notAfter`, TLS context reloadability | Re-issue certificate/bundle and reload consumers |
| **Transit response** | Policy/key version; ciphertext and encryption context | Domain-specific needs; no dynamic secret lease on ciphertexts | Key rotation/re-wrap per policy; do not attach a lease timer |
| **ConfigData/property source** | Load/refresh timestamp and backend contract | Bean refresh/rebind support, acceptable staleness | Refresh property source and verify consumer uses new value |

HashiCorp Vault explicitly notes that the **KV secrets engine does not issue dynamic-secret leases**. Some KV APIs may return a duration meant as a **hint for when to re-check**, not proof that data will be deleted or invalidated by Vault afterward. With KV v2, **versions** identify changes; never infer freshness solely from application startup time.

Conversely, dynamic secrets have real leases and can be revoked by Vault **before your local deadline**. TTL is only the maximum lifetime granted at a point in time, never a promise that the credential stays valid until the final millisecond.

## 5. Modeling Usability Lifetime in the Application

Suppose dynamic credentials arrive at `receivedAt` with Vault returning `lease_duration = 1,800s` (30 minutes). The app sets `safetyMargin = 120s` and wants a snapshot used for at most `businessMaxAge = 10m`.

The local usability deadline can be set as:

\[
\text{usableUntil}=\min(\text{receivedAt}+\text{TTL}_{\text{Vault}}-\text{safetyMargin},\ \text{receivedAt}+\text{businessMaxAge})
\]

In this example, `usableUntil` is **10 minutes after receipt** because the business freshness limit is tighter than the remaining lease limit (28 minutes).

**Assumptions and limits of this formula:**

1. `receivedAt` must be recorded when **data arrives**, not when the request was sent. Vault's TTL ticks during network transit; the safety margin must account for latency, clock skew, and scheduler jitter.
2. This is a **local usability cap**, not proof Vault has not revoked the credential; when a revoke/expired signal arrives or downstream rejects it, invalidate the cache early.
3. When `SecretLeaseContainer` successfully renews the **same lease**, the lease deadline extends while username/password stay unchanged; consumer logic should update metadata without needlessly rebuilding credentials.
4. When rotating to a **new** lease, atomically apply username, password, and new metadata together; never update fields piecemeal.
5. `businessMaxAge` is an application-specific rule, **not** automatically equal to `token_ttl`, `certificate.notAfter`, or connection lifetime.

### 5.1. Example Timeline Table

| Hypothetical Time | Vault State | App Cache | Decision |
| --- | --- | --- | --- |
| 10:00 | Issues lease L1, 30-min TTL | Receives snapshot S1 | Allow using S1 |
| 10:08 | Lease L1 still valid | S1 still within 10-min freshness window | Safe to keep using |
| 10:10 | Lease L1 likely still valid | S1 hits `businessMaxAge` | Proactively refresh/re-verify |
| 10:18 | L1 renewal succeeds | Credentials unchanged, TTL metadata updated | No need to change username/password if renewal worked |
| 10:20 | Operator unexpectedly revokes L1 | S1 has not reached local computed deadline if extended | **Invalidate S1 immediately upon detection**, do not wait for timer |
| 10:21 | Vault issues L2 | Old cache and pool unchanged | Switch to L2 only once consumer applies it cleanly |

Times are illustrative. Backends have differing delay/revocation semantics, and apps might not receive immediate revoke signals; enforce error handling when live requests get rejected.

## 6. Java Example: Storing Immutable Snapshots by Generation

The code below illustrates **cache scope inside one JVM**, deadline checking, and atomic updates. It is a **guard layer over retrieved data**, not a replacement for `SecretLeaseContainer`; it does not login/renew/revoke in Vault or manage connection pools.

### 6.1. Snapshot and Concurrent Access Container

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record CredentialSnapshot(
        long generation,
        String username,
        String password,
        Instant usableUntil
) {
    CredentialSnapshot {
        if (generation <= 0) {
            throw new IllegalArgumentException("generation must be positive");
        }
        Objects.requireNonNull(username);
        Objects.requireNonNull(password);
        Objects.requireNonNull(usableUntil);
    }

    boolean usableAt(Instant now) {
        return now.isBefore(usableUntil);
    }
}

final class CredentialView {

    // Preserve generation even after invalidation so late events
    // from older generations cannot resurrect stale data.
    private record Slot(long generation, CredentialSnapshot value) {}

    private final AtomicReference<Slot> current =
        new AtomicReference<>(new Slot(0L, null));

    private final Clock clock;

    CredentialView(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    void publish(CredentialSnapshot replacement) {
        Objects.requireNonNull(replacement);
        current.updateAndGet(old ->
            replacement.generation() > old.generation()
                ? new Slot(replacement.generation(), replacement)
                : old);
    }

    void invalidateIfCurrent(long generation) {
        current.updateAndGet(old ->
            old.generation() == generation
                ? new Slot(generation, null)
                : old);
    }

    CredentialSnapshot requireUsable() {
        CredentialSnapshot snapshot = current.get().value();
        if (snapshot == null || !snapshot.usableAt(clock.instant())) {
            throw new IllegalStateException(
                "No currently usable credential snapshot");
        }
        return snapshot;
    }
}
```

**Proper usage:** external secret-lifecycle management code receives a valid credential set and calls `publish(newSnapshot)`. Every thread reads **one complete object** via `requireUsable()`, preventing mixed usernames and passwords from different rotations. When the current generation loses validity, call `invalidateIfCurrent(generation)`. Late events for older generations cannot wipe a newer snapshot.

**What this example does not solve automatically:** obtaining `generation` from an authoritative source, Vault lease renew/revoke, opening/closing connections, Java heap secret exposure, real DB-side credential validity, and multi-pod coordination. `String` passwords cannot be reliably wiped from the heap; minimizing lifetime and access requires holistic data ownership design.

In real deployments, `generation` should be incremented by **one version coordinator inside the JVM**; do not derive it from lease ID string ordering or equate it with KV versions across engines. Across process restarts, persist state only if explicitly required; raw secret snapshots themselves should never be written to disk.

### 6.2. Unit Testing with a Fake Clock, No Sleep

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CredentialViewTest {

    @Test
    void expiredSnapshotIsRejectedAndOldEventCannotDeleteNewOne() {
        Clock clock = Clock.fixed(
            Instant.parse("2030-01-01T10:00:00Z"),
            ZoneOffset.UTC);

        CredentialView view = new CredentialView(clock);

        view.publish(new CredentialSnapshot(
            1L, "orders-v1", "test-only-v1",
            Instant.parse("2030-01-01T10:05:00Z")));

        assertEquals("orders-v1", view.requireUsable().username());

        view.publish(new CredentialSnapshot(
            2L, "orders-v2", "test-only-v2",
            Instant.parse("2030-01-01T10:15:00Z")));

        view.invalidateIfCurrent(1L); // Late event from old generation.
        assertEquals("orders-v2", view.requireUsable().username());

        view.invalidateIfCurrent(2L);
        assertThrows(IllegalStateException.class, view::requireUsable);
    }

    @Test
    void localExpiryIsEnforcedWithoutWaitingForRealTime() {
        Clock afterExpiry = Clock.fixed(
            Instant.parse("2030-01-01T10:06:00Z"),
            ZoneOffset.UTC);

        CredentialView view = new CredentialView(afterExpiry);
        view.publish(new CredentialSnapshot(
            1L, "orders-v1", "test-only-v1",
            Instant.parse("2030-01-01T10:05:00Z")));

        assertThrows(IllegalStateException.class, view::requireUsable);
    }
}
```

This test proves two valuable invariants: **old snapshots are rejected past the deadline** and **late invalidations cannot delete newer generations**. It **does not** prove the DB revoked the credential; you need integration tests with Vault and a real database to prove that.

### 6.3. Should `requireUsable()` Trigger Refresh Immediately?

Not necessarily. If every request hitting cache expiry calls Vault directly, you risk a **refresh storm** when 100 threads simultaneously observe a stale snapshot. A better design usually uses **one managed refresh/rotation task**, where requests either:

- Use a still-valid snapshot.
- Wait on the in-flight refresh with an explicit timeout/budget.
- Fail cleanly when credentials cannot be proven usable.

If re-fetching on cache miss is desired, use single-flight synchronization and bounded retries. Never place unbounded retry loops or build new `VaultTemplate`/`SessionManager` instances per request.

## 7. Dynamic Credentials: Lease Lifecycle and Cache Scope

### 7.1. Role of `SecretLeaseContainer`

For dynamic database credentials at `database/creds/readonly`, Spring Vault provides `SecretLeaseContainer`. It manages `RequestedSecret`, fetches secrets, renews leases, and **rotates** when needed if registered in rotating mode. It runs with a `TaskScheduler` and emits events such as:

| Event | What the App Knows | What Remains to Be Done |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret/lease received | Install initial snapshot and deliver credentials to consumer |
| `AfterSecretLeaseRenewedEvent` | Lease renewal accepted by Vault | Update usability deadline; credentials usually unchanged |
| `SecretLeaseRotatedEvent` | New secret fetched replacing previous generation | Atomically apply new credentials, switch pool/consumer |
| `SecretLeaseExpiredEvent` | Container observed lease expiration | Stop trusting old snapshot; check rotation/fallback |
| `BeforeSecretLeaseRevocationEvent` | About to revoke a lease in the container | Prepare to stop using corresponding credentials |
| `AfterSecretLeaseRevocationEvent` | Revocation completed at Vault API level | Verify backend and clean up consumers as needed |
| `SecretLeaseErrorEvent` | Read/renew/rotate/revoke error | Classify, alert, limit stale data |

`SecretLeaseRotatedEvent` is a specialized subtype of `SecretLeaseCreatedEvent`. If a listener handles both, check rotated before created to avoid **applying the same secret twice**.

Vault does not push events directly to Java when a lease reaches expiration. `SecretLeaseContainer` detects and processes this via client-side scheduling, so events can arrive **after** Vault actually revoked the lease.

### 7.2. Registering Rotating Secrets and Listeners in the Right Order

Sample using the Spring Vault Core API:

```java
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

class RotationWiringExample {

    static SecretLeaseContainer createContainer(
            VaultOperations vaultOperations,
            TaskScheduler taskScheduler) throws Exception {

        SecretLeaseContainer container =
            new SecretLeaseContainer(vaultOperations, taskScheduler);

        RequestedSecret requested =
            container.requestRotatingSecret("database/creds/readonly");

        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }

                if (event instanceof SecretLeaseRotatedEvent) {
                    // Forward new-generation data to consumer management layer.
                    // Never log event body as it may contain username/password.
                } else if (event instanceof SecretLeaseCreatedEvent) {
                    // Load initial credentials.
                }
            }
        });

        // Only when managing container lifecycle manually.
        container.afterPropertiesSet();
        container.start();
        return container;
    }
}
```

This is an **event-wiring illustration**, not a complete rotation handler: the callback must extract version-appropriate data, validate metadata, attach generations, switch consumers, and handle errors. In Spring apps, let bean lifecycle manage the container (`start`/`stop`/`destroy`) instead of creating duplicate containers for the same secret.

Spring Vault also offers `ManagedSecret` / `SecretRegistrar` to reduce manual listener boilerplate; this API binds lease events to consumer secret-mapping logic. Check your Spring Vault version to pick the right integration point. **Register listeners before the container starts fetching secrets**, since late listeners can miss the first event.

### 7.3. Renewal Keeps the Lease; Rotation Replaces Credentials

- **Renew:** Vault extends the existing lease while `renewable` and under limits. Username/password normally **stay the same**. Do not rebuild a database pool on every `AfterSecretLeaseRenewedEvent` unnecessarily.
- **Rotate:** when a lease is no longer usable or the backend needs new credentials, the container requests a new secret. This can produce a **new lease ID and username/password**, which must reach the consumer.
- **Revoke/expire:** old credentials may be disabled by the backend. Keeping the old password in a cache **does not keep it valid**.

Separate two update streams: **extending deadline metadata** and **replacing credential material**. This avoids needless pool churn while keeping validity tracking accurate.

## 8. Connection Pools: The Hidden Cache Causing the Biggest Outages

In Java, `HikariDataSource` or driver pools cache **authenticated connections**, not merely the initial username/password. Even when the app fetches a new secret from Vault and updates a variable, the pool may still create connections with the old password or hold connections opened pre-rotation.

```mermaid
sequenceDiagram
    participant Vault as Vault Database Engine
    participant Lease as SecretLeaseContainer
    participant Cache as Credential snapshot
    participant Pool as JDBC pool
    participant DB as PostgreSQL

    Vault-->>Lease: L1: user1/pass1
    Lease->>Cache: Publish S1
    Cache->>Pool: Configure credential S1
    Pool->>DB: Open connection with user1/pass1
    Vault-->>Lease: L2: user2/pass2 (rotation)
    Lease->>Cache: Publish S2
    Note over Pool: Pool may still hold old credentials/connections
    Cache->>Pool: Reconfigure/recreate pool per plan
    Pool->>DB: New connection with user2/pass2
    DB-->>Pool: Success
    Note over Pool,DB: Retire old-generation connections per policy
```

### 8.1. Updating Fields Is Not Always Enough

With HikariCP, `HikariConfigMXBean#setUsername` and `setPassword` can update credentials used for **new connections** in compatible setups and versions; this **does not** re-authenticate already-open connections. This capability also depends on using a `DataSource` rather than a raw driver/JDBC URL. Verify on your actual deployed driver and pool rather than just checking that setters did not throw.

A rotation strategy could be:

1. Receive L2 and confirm credentials meet requirements.
2. Prepare a **new pool** using L2, or update runtime config via supported pool APIs.
3. Open a real test connection and verify read-only queries work.
4. Atomically route traffic to the new pool.
5. Allow in-flight transactions to finish within a timeout, then close/evict old connections.
6. Revoke L1 or let Vault enforce lease policy after safe cutover.

For pools lacking safe runtime credential mutation, **building a new pool and swapping references** is usually easier to verify than mutating the running pool. Conversely, if the backend revokes account L1 **right before** the new pool is ready, the application will face a gap with no valid connections.

### 8.2. Two Rotation Approaches and Trade-Offs

| Approach | Pros | Trade-Offs |
| --- | --- | --- |
| Swap credentials on running pool | Fewer temporary resources | Requires understanding pool/driver internals; existing connections keep old generation |
| Create new pool then swap reference | Can verify L2 before shifting traffic; controlled rollback | Temporarily runs two pools, uses extra connections, must clean up old pool |
| Rolling pod restart | Simplifies bean and state reload | Requires sufficient replicas, readiness coordination, and grace periods |
| Sidecar/agent writing secrets to files | Reduces Vault-calling logic in app | App still must watch/reload/restart properly; new file does not auto-update existing objects |

**Never hold a global lock inside a lease event callback while waiting on network/database I/O and blocking all business requests.** Use clean state transitions and bounded concurrency; ensure a delayed rotation never overwrites a newer credential.

## 9. Caching KV: Copies May Be Syntactically Valid Yet Stale

KV differs from dynamic database credentials. Suppose key `secret/orders` in mount `secret` (KV v2) holds `data.api-key`. An operator updates it from version 7 to 8 at 14:00. Vault does not instantaneously notify every `@Value`/`ConfigurationProperties` bean created at 13:50.

### 9.1. Choosing a Freshness Policy for KV

Three common strategies:

- **Load at startup:** read once at bootstrap and retain until a defined restart/refresh. Fits only when changes ship via rolling restarts or staleness until restart is acceptable.
- **TTL-based refresh:** re-read every `maxAge` or in the background; allows updates without restarts, though copies can stay stale across the TTL window or while Vault is down.
- **Version/invalidation-based refresh:** track KV v2 versions (via metadata or controlled internal change signals) and proactively reload when versions change. Requires a reliable signal source; Vault KV does not push events to every JVM by default.

**Important note:** calling `VaultTemplate.read(...)` itself simply fetches a **point-in-time snapshot**; it does not mean the client maintains a shared KV cache with automatic TTLs. If developers or a property source retain a snapshot, that layer must define an explicit refresh policy.

### 9.2. KV v2 API and Versions

Example reading via Spring Vault Core:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

@Service
public class OrdersConfigurationReader {

    // Assumes Vault KV v2 stores exactly two fields: endpoint and apiKey.
    public record OrdersSettings(String endpoint, String apiKey) {}

    private final VaultKeyValueOperations kv;

    public OrdersConfigurationReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue(
            "secret", VaultKeyValueOperationsSupport.KeyValueBackend.KV_2);
    }

    public OrdersSettings loadCurrentData() {
        VaultResponseSupport<OrdersSettings> response =
            kv.get("orders", OrdersSettings.class);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("KV orders is missing");
        }
        return response.getData();
    }
}
```

Example using the KV v2 read API and an immutable record DTO (Java 17+), assuming JSON fields `endpoint` and `apiKey`. Verify actual JSON mappings and your Spring Vault version API before deploying. A `record` is immutable only in **references and fields**, not guaranteed to wipe sensitive data from the heap; never expose `apiKey` in HTTP responses or logs.

Never put sensitive data keys into logs to compare versions. If you need to check KV v2 versions, use the metadata API with least-privilege policies and retain only version/timestamp without printing secret contents.

### 9.3. Limits of ConfigData and `@Value`

Spring Cloud Vault can load secrets into `Environment`/ConfigData at startup. This usually creates an **initial configuration snapshot**; property-source refresh events or file updates **do not automatically guarantee** already-created beans and clients (JDBC pools, SSL contexts, third-party SDKs) reload.

Questions to verify:

1. Did the property source genuinely refresh/rotate?
2. Does the consuming bean read properties **each time** or bind them once into fields?
3. If beans use `@Value`, `@ConfigurationProperties`, or `@PostConstruct`, which rebind/recreate mechanism is enabled and tested?
4. Does the connection pool/TLS context need rebuilding?
5. Before initial data loads, does readiness accidentally report **ready** too early?

Depending on Spring Cloud Vault version, lease-aware property sources may be supported, yet **never assume** all KV entries and beans automatically adopt new values right after a Vault update.

## 10. Versioned Caches: Concurrent Changes and Late Events

In multi-threaded environments, the following can happen:

```text
14:00:00  Refresh A starts reading KV version 7.
14:00:01  Operator writes version 8.
14:00:02  Refresh B reads version 8, finishes first, and publishes S8.
14:00:03  Refresh A finishes late and accidentally publishes S7.
```

If you only use `AtomicReference.set(snapshot)`, late request A can **overwrite backward** from newer to older data. Therefore, for KV v2, store the **canonical version** in the snapshot and compare versions before publishing. Never rely on HTTP response completion time to decide which version is newer.

For dynamic secrets, lease IDs generally **lack a global ordering**, so do not compare lease ID strings to infer generation. Use an app-controlled state machine/sequence and assign **one single producer** to apply rotations for a given logical secret within an instance.

### 10.1. Relationship Between "Newer" and "Usable"

Even snapshot S8 being newer than S7 may still be **unusable** if:

- Credential S8 was unexpectedly revoked.
- Applying it to the pool failed, requiring **not ready** status.
- The new key/certificate was rejected by consumers due to trust chain or config mismatch.
- The workload token lacks permission to read the new version.
- The snapshot lacks metadata or mismatches its source.

Thus, the **publish step** should follow minimal validation and tie into application state (ready/degraded/unavailable). Never mark "rotation success" solely because a reference changed.

## 11. Certificate Lifecycles and Transit Are Not Ordinary Lease Caches

### 11.1. PKI Certificates

X.509 certificates carry `notAfter` validity, identity, issuer, and a private key. Some PKI workflows do not create dynamic leases; Spring Vault now provides `CertificateContainer` and `ManagedCertificate` to manage fetching/rotating certificates.

For HTTPS clients/servers or mTLS:

- A valid certificate/key bundle is required **before** the TLS client/server reports ready.
- Rotate **ahead of** `notAfter` with buffer for propagation and instances receiving updates at different times.
- Updating PEM/keystore files **does not guarantee** an already-created `SSLContext` or `KeyManager` reloads new contents.
- TLS connections opened before rotation may continue per connection semantics; new connections must use the matching certificate/trust chain.
- When changing CAs/trust anchors, allow an overlap window accepting both old and new CAs if trust design requires, then retire the old CA cleanly.

Never treat a dynamic database secret's `lease_duration` as a certificate lifetime. Read `notBefore/notAfter` and revocation/X.509 status at the proper TLS layer.

### 11.2. Transit Encryption

The Transit engine performs encryption/decryption via APIs like `transit/encrypt/orders`, managing key versions inside Vault. A ciphertext carries key-version metadata; key rotation does not automatically "expire" all old ciphertexts on a cache TTL like a database account.

When caching Transit results, distinguish:

- Whether ciphertexts may be persisted under business data rules.
- Whether context/nonces bind tightly to specific requests.
- Whether in-memory plaintext is held longer than necessary.
- Whether key rotation requires **rewrapping** stored data per policy.

Never try using `SecretLeaseContainer` to renew a ciphertext. It is not a dynamic credential lease.

## 12. Policy When Vault Is Unreachable

Every caching strategy must define failure behavior for refresh/renew/rotate before an outage occurs.

| State | Usually Reasonable Behavior | What to Avoid |
| --- | --- | --- |
| KV snapshot still within `maxAge`, brief Vault timeout | Can continue using within business-approved window | Extending cache indefinitely just because Vault errored |
| KV snapshot past freshness deadline | Fail or degrade per policy; retry with backoff | Quietly using forever without alerting |
| Dynamic credential still within TTL and no revocation detected | Can use per lease/lifecycle policy with safety margin | Treating local TTL as proof it was not revoked |
| Dynamic credential lease expired/revoked | Stop handing it to new connections; rotate or fail | Arbitrary "grace period" past Vault validity |
| Certificate past `notAfter` | Stop opening new connections with expired cert; re-issue/rotate properly | Disabling hostname/chain/expiry checks to stay up |
| Invalid Vault token | `SessionManager` re-logins if underlying auth credential is valid | Infinitely repeating KV requests with a stale token |
| New rotation arrives, consumer apply fails | Keep state reflecting failure; roll back only if old credential is genuinely still valid | Reporting rotation success before verifying consumer |

**Fail-open vs. fail-closed** is a business and safety decision. For KV data insensitive to minute-level staleness, serving a cached copy within its approved freshness bound may make sense. For revoked credentials or expired certificates, you cannot "extend validity" by letting a cache linger a few extra minutes.

### 12.1. What Does Retaining Cache on Error Mean?

Keeping an old snapshot **within an approved bound** differs from resetting the deadline every time Vault times out. Never set `usableUntil = now + 10m` after each error, or a cache could survive indefinitely during a Vault outage. Deadlines must anchor to the **last valid data receipt** or valid renewal confirmation, never to failed retries.

### 12.2. Retries and Thundering Herds

When a snapshot expires and many requests need a refresh simultaneously, prevent every thread from calling `vault.read(...)`. Use a single coordinated refresher with bounded retries, jittered backoff, timeouts, and circuit breaking. **Never serialize all business requests** behind one mutex just to block concurrent refreshes.

A PKI issue/rotation request is not inherently idempotent: blind retries after a timeout can issue duplicate certificates. Record safe markers distinguishing already-created outputs from genuine failures.

## 13. Multiple Pods: Data Can Differ Across Instances at the Same Time

In an 8-pod deployment, 8 KV snapshots at different versions or 8 independent dynamic credential sets can coexist. That is not automatically a bug; define acceptable skew limits and rollout/refresh mechanisms.

```mermaid
flowchart LR
    V[(Vault)]
    V --> A[Pod A / cache S7]
    V --> B[Pod B / cache S8]
    V --> C[Pod C / cache S8]
    A --> AP[Consumer A]
    B --> BP[Consumer B]
    C --> CP[Consumer C]
```

For config keys requiring **system-wide synchronized cutover**, a simple TTL may fail consistency requirements. Consider a two-phase version transition or backward-compatibility contract:

1. Publish new config/credentials while keeping the old version permitted across the rollout window when safe.
2. Distribute new-version notifications or orchestrate a rolling restart.
3. Each pod loads and applies S8; verify readiness/metrics.
4. Only afterward retire the old version as planned, if lifecycle control permits.
5. On rollout failure, perform bounded rollback backed by proof old credentials remain valid.

For **dynamic secrets bound to each pod's token**, never force all pods to share a single `lease_id` or raw secret; that breaks identity isolation and creates a shared blast radius.

## 14. Security: Retrieved Data Remains a Secret Requiring Protection

Caching increases how many credential copies exist in the system. Even though Vault enforces encryption at rest in the backend, **copies inside the Java process remain sensitive data**.

- Restrict who can read snapshots; never expose caches in HTTP responses, debug endpoints, exception messages, or serialization.
- Avoid writing raw credentials, Vault tokens, JWTs, private keys, secret JSON, or unclassified lease IDs to logs, traces, or metric labels.
- Restrict heap dumps and crash dumps in production; they can contain secret `String`/byte arrays.
- Do not place secrets into `@Cacheable` or default distributed caches without vetting serializers, TTLs, encryption, access controls, and leak paths.
- When clearing secrets from memory, respect JVM limits: `String` copies cannot be guaranteed wiped immediately; design to minimize lifetimes and avoid unnecessary copies.
- Enforce TLS, least-privilege policies on KV/Database/Transit/PKI paths, and workload-scoped tokens.
- Never use long-lived caches to mask misconfigured token/role policies or unreachable Vault setups.

A **cache TTL** is strictly a Java-side usage rule; it **does not revoke** credentials at Vault or target systems. To invalidate an exposed secret, revoke/rotate at the source and check downstream.

## 15. Monitoring, SLOs, and Stale-Data Indicators

Operating rotation requires knowing **what data is held**, **what data is actively used**, and **how far they diverge**.

| Custom Metric or Signal | Meaning |
| --- | --- |
| `secret_snapshot_age_seconds` | Snapshot age since last valid fetch/refresh |
| `secret_snapshot_remaining_use_seconds` | Time remaining until local usability deadline |
| `secret_refresh_success_total` / `failure_total` | Successful/failed refreshes by path class |
| `lease_renew_success_total` / `failure_total` | Dynamic lease renewal count |
| `secret_rotation_success_total` | Increments only once applied to consumer per contract |
| `secret_consumer_apply_failures_total` | Detects events received yet not applied by client/pool |
| `db_new_connection_failures_total` | Indicator of expired credentials or unswitched pool |
| `kv_version_lag` | Version lag between cache and known source (if authorized/measurable) |
| `certificate_days_until_expiry` | Pre-expiry warning for mTLS certificates |
| Vault audit records | Verifies read/renew/revoke/issue requests by path without logging raw secrets |

These metrics are **design suggestions**, not automatic Spring Vault metric names. Avoid putting `lease_id`, usernames, tokens, or sensitive resource paths into labels. Use low-cardinality labels like engine kind, workload, outcome, and error category.

A sensible KV SLO could be **"99.9% of requests use a snapshot verified no older than 5 minutes"**; dynamic credentials should add **"zero new connections opened with credentials known to be revoked"** and rotation detection/apply latency. Measure SLOs at the **consumer**, not only when Vault returns a response.

## 16. Testing Across Three Boundaries

### 16.1. Unit Tests: Deadlines and Update Ordering

Use `Clock.fixed` / `Clock.offset` to verify:

1. Snapshots are readable by threads before the deadline.
2. Right at `usableUntil`, the snapshot is rejected (`isBefore` semantics).
3. Late older generations never overwrite newer generations.
4. Invalidating an older generation never deletes a newer generation.
5. Failed refreshes never extend the deadline.
6. A snapshot is an atomic data unit: username and password move together.

These tests need no real Vault, run quickly, and produce deterministic results.

### 16.2. Component Tests: Events and Consumers

Use mocked Vault/HTTP transport alongside event test fixtures:

- `SecretLeaseCreatedEvent` → loads initial credentials into the consumer layer.
- `AfterSecretLeaseRenewedEvent` → updates TTL metadata without needlessly creating a new pool.
- `SecretLeaseRotatedEvent` → applies the new generation exactly once.
- `SecretLeaseExpiredEvent` → stops supplying the old snapshot to new connections.
- `SecretLeaseErrorEvent` → reports error, preserves old deadline, bounds retries.
- Simulate half-failed apply: consumer must hold consistent state and never record rotation success.
- Send out-of-order events to verify generation guards.
- Verify thread-safe listeners and clean scheduler/task teardown on shutdown.

### 16.3. Integration Tests: Vault + PostgreSQL or Real Backend

```mermaid
sequenceDiagram
    participant Test as JUnit integration test
    participant App as Spring Vault app
    participant Vault as Vault test
    participant DB as PostgreSQL test

    Test->>App: Start workload, make DB request
    App->>Vault: database/creds/readonly
    Vault-->>App: L1 (short TTL)
    App->>DB: Open new connection from L1
    DB-->>App: OK
    Test->>Vault: Trigger L1 renew/rotate/revoke (test only)
    Vault-->>App: Events via SecretLeaseContainer
    App->>Vault: Request/receive L2 when needed
    Vault-->>App: L2
    App->>DB: Open new connection using L2
    DB-->>App: OK
    Test->>App: Verify pool switched and L1 is no longer issued
```

Key assertions:

1. Container acquires secret and records a lease tied to the test workload.
2. When renewal succeeds, the lease stays valid per Vault; do not assume new credentials were issued.
3. When rotation occurs, the consumer genuinely passes new credentials into new connections.
4. Revoking L1 invalidates L1 credentials on the backend once processed; **already-open connections** follow DB-specific semantics.
5. If the parent Vault token is revoked, child leases can be affected; never equate token TTL with secret lease TTL.
6. Always run cleanup in `finally`: stop/destroy the container, revoke leftover test leases, clean up test databases/containers, and avoid broad prefix revocations on shared Vaults.

Use **short TTLs with bounded deadlines** for selected integration tests; unit tests for timing logic should use fake clocks so CI stays fast. For real Kubernetes, AWS, or Azure identities, test in matching environments: Testcontainers Vault cannot validate all workload-identity protocols on its own.

## 17. Common Symptoms and Root Cause Mapping

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| Vault has new KV version, app still uses old | Startup snapshot/cache or bound bean | TTL refresh, version, ConfigData, bean lifecycle |
| `SecretLeaseRotatedEvent` fired, yet DB returns 403/invalid password | Consumer/pool not using new credentials yet | Pool config, open connections, apply failures |
| Data just renewed, yet cache reports expired | Expiry metadata not updated after renewal | State model, scheduling, clock |
| Cache still within deadline, yet Vault says lease invalid | Lease revoked early / parent token revoked | Lease lookup, auth logs, error events |
| After startup, 10 pods see inconsistent data | Pods refresh on staggered schedules | Deployment/refresh propagation, KV version lag |
| Cache reverted from version 8 back to 7 | Late old refresh response overwrote newer one | Version guard, concurrent producers |
| 100 concurrent requests spike Vault load | Cache miss triggers per-request refresh | Single-flight, bounded concurrency |
| Certificate file updated, yet TLS still uses old cert | `SSLContext`/pool not reloaded | Key manager, trust manager, connection lifetime |
| Updated only password, yet DB still fails | Username/password updated across mismatched generations | Atomic snapshot and pool cutover |
| Temporary Vault outage keeps cache alive forever | Each retry resets local TTL | Anchor deadline to valid receipt/renewal |

## 18. Self-Assessment Questions

1. Why does a successful `VaultTemplate.read(...)` not prove running beans will auto-update when Vault updates KV?
2. How does `SessionManager` scope differ from dynamic-credential cache scope and JDBC connection pool scope?
3. How does a dynamic database secret's `lease_duration` differ from a KV hint TTL or version?
4. Why can a local cache deadline not guarantee credentials stay usable if Vault revokes early?
5. How do lease renewal and credential rotation differ? Should you rebuild pools after every renewal?
6. If two KV refreshes return versions 7 and 8 in reverse completion order, how do you prevent overwriting the newer snapshot?
7. Why can a bean's `@Value` field and an updated secret-volume file become out of sync?
8. When should you build a new pool and shift traffic instead of mutating username/password on the existing pool?
9. Why is `SecretLeaseRotatedEvent` insufficient to verify the system can open new DB connections?
10. If Vault goes unreachable while a KV cache has 3 minutes left before deadline, what bounds must a stale-while-error policy enforce?
11. Why can a distributed cache holding raw credentials widen the security blast radius?
12. When should an application care about `CertificateContainer`, and why not use `SecretLeaseContainer` for every certificate?
13. Does key rotation in Transit expire old ciphertexts on a lease timer?
14. Which metrics demonstrate rotation succeeded **at the consumer**, beyond Vault reporting success?

## 19. Cache and Rotation Design Checklist

- [ ] Every secret is classified: KV, dynamic lease, Vault token, PKI certificate, or Transit operation.
- [ ] Cache scope is explicit per workload/identity and consumer; no global raw-secret cache by default.
- [ ] Freshness SLA, `usableUntil`, safety margin, and refresh/renew/revoke/rotate behaviors are documented.
- [ ] Token TTL is never used as KV cache TTL or certificate expiry.
- [ ] Credential snapshots are published atomically with generation/version guards against late events.
- [ ] Refresh uses single-flight, timeouts, bounded retries, jittered backoff, and proper cleanup.
- [ ] `SecretLeaseContainer` / `ManagedSecret` or equivalent components follow proper lifecycle management.
- [ ] On rotation, downstream pools/clients/SSL contexts genuinely load new data and probe healthy connections.
- [ ] When consumer apply fails, readiness reflects reality rather than reporting false success.
- [ ] KV v2 has an explicit version/refresh strategy; bootstrap beans do not retain stale values forever.
- [ ] Vault outage handling follows policy without extending revoked credentials.
- [ ] Fake-clock, event/concurrency, and integration tests cover Vault + revocable backends.
- [ ] All logs/metrics/traces, heap dumps, and debug endpoints are locked down against secret leaks.

## 20. Summary and References

**Cache scope** answers **who holds and shares a copy of the secret**. **Usability lifetime** answers **how long that copy may be used and who replaces it**. In Spring Vault, acquiring tokens belongs to `SessionManager`; leased secret lifecycles belong to `SecretLeaseContainer`/`ManagedSecret`; property sources/KV and consumers have dedicated refresh mechanisms; TLS certificates also follow issuance/swap cycles. These layers must connect through an explicit state contract.

Official documentation:

- [Spring Vault — Credentials Rotation: SecretLeaseContainer, ManagedSecret, CertificateContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — Property Sources and refresh/rotation](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault API — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault API — Lease Events](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [Spring Cloud Vault — ConfigData](https://docs.spring.io/spring-cloud-vault/docs/current/reference/html/config-data.html)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [HashiCorp Vault — Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [HikariCP — Runtime ConfigMXBean and PoolMXBean](https://github.com/brettwooldridge/HikariCP/wiki/FAQ)
