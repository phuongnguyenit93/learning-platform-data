# Synchronizing Changes Across Application Threads

Long-running Java applications typically have multiple threads concurrently reading configuration, querying databases, sending HTTP requests, or running background tasks. Meanwhile, **Spring Vault** can receive new credentials from HashiCorp Vault at any time via **secret rotation**. If one thread updates the username/password while other threads keep reading old data, the application easily suffers sporadic authentication errors, inconsistent updates, or interrupted active transactions.

This lesson in the **Application Rotation** chapter explains how to **synchronize publishing changes across threads** when Spring Vault notifies that a new secret version was fetched. This is a two-sided problem: **Vault/`SecretLeaseContainer` issues secrets and emits events; the Java application must publish and consume the new version safely**.

The running example is a Java service using dynamic database credentials at `database/creds/reporting`. Similar principles apply when replacing an API token, updating a TLS certificate/private key, or changing sensitive config read via `VaultTemplate`. These tie into the **SPRING_VAULT** module scope: workload authentication, policies, token and lease lifecycles, error handling, monitoring, and integration testing.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **rotation occurring in Vault**, **receiving events in Spring Vault**, and **applying the new secret to running components**.
2. Explain why updating `username`/`password` fields independently can produce an invalid pair even when each field is declared `volatile`.
3. Use an **immutable snapshot + `AtomicReference`** to publish multiple secret values as a single consistent state.
4. Understand the roles of `SecretLeaseContainer`, `SecretLeaseCreatedEvent`, `SecretLeaseRotatedEvent`, and `SecretLeaseExpiredEvent` in multi-threaded flows.
5. Design **connection pool** swaps with pre-cutover verification, protecting in-flight transactions without blocking lease-handling threads.
6. Handle common race conditions: late events, consecutive rotations, expired credentials, shutdown, and rollback.
7. Write concurrency and integration tests based on real behavior rather than merely asserting that a field was assigned.

## 2. Three State Layers That Must Stay Synchronized

Imagine a service currently using credential `A`. Vault issues credential `B` after `A`'s lease hits its limit. There are at least three state layers:

| Layer | Who Manages It? | What Changes? | Risk If Neglected |
| --- | --- | --- | --- |
| **Secret source** | Vault | Credential and lease move from `A` to `B` | `A` expires/is revoked |
| **State inside the JVM** | Spring Vault and application code | Event-handling thread receives `B` and publishes new data | Other threads keep reading `A` or read a mixed value pair |
| **Active resources** | Connection pool, HTTP client, TLS context, etc. | New connections/requests use `B` | `B` is published yet the pool still builds connections with `A` |

**A successful `SecretLeaseRotatedEvent` only proves Spring Vault fetched the new secret.** It does not prove every DataSource, JDBC connection, HTTP client, or transaction in the application has switched to that secret.

```mermaid
flowchart LR
    V["Vault issues credential B"] --> L["SecretLeaseContainer<br/>emits event"]
    L --> P["Rotation handler<br/>validates data"]
    P --> N["Build snapshot or resource B"]
    N --> T{"Probe B succeeded?"}
    T -- Yes --> A["Atomic publish / swap"]
    T -- No --> E["Keep safe state<br/>and alert"]
    A --> R1["Request thread 1"]
    A --> R2["Request thread 2"]
    A --> R3["Background worker"]
```

The publication point must be unambiguous. When a reader enters an operation, it must grab **one version** and use that version consistently throughout the operation, or hold a handle to a correspondingly prepared resource.

## 3. Which Thread Do Rotation Events Arrive On?

`SecretLeaseContainer` fetches secrets, renews leases, and rotates per `RequestedSecret`. According to Spring Vault documentation, **events may be emitted on the container startup thread or on a background worker thread** used for renewals/rotations; there is no guarantee callbacks run on the application's HTTP request threads.

Typical sequence:

1. The application registers `RequestedSecret.rotating("database/creds/reporting")` and listeners.
2. The container starts: fetches the initial credential and emits `SecretLeaseCreatedEvent`.
3. Request threads read the current credential to use.
4. The container renews the lease. `AfterSecretLeaseRenewedEvent` reports the TTL was extended, **not that credentials changed**.
5. The old lease expires; the container fetches a new credential and emits `SecretLeaseRotatedEvent`.
6. The listener delivers the new credential to its consumer; request threads continue operating.

### Event Types and Consumer Impact

| Spring Vault Event | Meaning | Suggested Handling |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret received | Publish initial snapshot/resource |
| `SecretLeaseRotatedEvent` | New secret received due to rotation | Verify and replace snapshot/resource |
| `AfterSecretLeaseRenewedEvent` | Current lease renewed | Update TTL/metrics, **keep credential** |
| `SecretLeaseExpiredEvent` | Lease determined to have expired | Stop letting new requests use that lease's credential |
| `SecretNotFoundEvent` | Secret not found | Readiness/alert depending on dependency |
| `SecretLeaseErrorEvent` | Error calling Vault or renewing/fetching | Classify, backoff, alert, never log secrets |

**`SecretLeaseRotatedEvent` extends `SecretLeaseCreatedEvent`.** When checking types with `instanceof`, place the `RotatedEvent` branch before `CreatedEvent` if you need to distinguish initial load from rotation. Or use a `CreatedEvent` branch to intentionally handle both while tracking separate rotation metrics.

## 4. Classic Concurrency Bug: Updating Two Fields Separately

Suppose an application stores credentials in two fields:

```java
// Wrong example: each field has visibility, yet the pair is not atomic.
final class UnsafeCredentials {
    volatile String username = "user-A";
    volatile String password = "pass-A";

    void update(String nextUsername, String nextPassword) {
        username = nextUsername;
        password = nextPassword;
    }
}
```

When `Thread Rotation` writes `user-B` first and `pass-B` second, `Thread Request` can interleave:

```mermaid
sequenceDiagram
    participant W as Rotation worker
    participant S as Shared state
    participant R as Request worker
    W->>S: username = "user-B"
    R->>S: read username → "user-B"
    R->>S: read password → "pass-A"
    Note over R: Mismatched pair B/A
    W->>S: password = "pass-B"
```

Each individual reference write/read is atomic, yet **the username/password pair has no combined atomicity**. `volatile` guarantees certain visibility/happens-before rules under the Java Memory Model, **not turning two fields into a transaction**.

Other variants are also commonly wrong:

- Holding data in a `HashMap`/`Properties` and mutating multiple keys from another thread without synchronization.
- Using `ConcurrentHashMap` and updating `username` and `password` with two `put` calls. The map is thread-safe per operation, **not across multiple keys**.
- Updating two separate properties on `@ConfigurationProperties` and assuming all beans automatically updated.
- Building a snapshot from a mutable map while retaining a reference to that map so other code mutates it after "publishing."
- Reading username/password at **two different times** within the same request instead of holding a single snapshot.

## 5. Approach 1: Immutable Snapshot and `AtomicReference`

When business logic only needs to **read a coherent set of values together** (e.g., username, password, endpoint, token, version), a simple and verifiable pattern is:

1. Create an **immutable** object holding all required values.
2. Validate the new object **before publishing**.
3. Swap a single reference via `AtomicReference.set(...)` or `compareAndSet(...)`.
4. Each reader calls `get()` **once**, using the retrieved object for the entire operation.

### Java 17+ Example

```java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

// Object with no setters. One snapshot holds a complete synchronized set.
record CredentialSnapshot(
        String username,
        String password,
        String leaseId,
        long generation) {

    CredentialSnapshot {
        Objects.requireNonNull(username);
        Objects.requireNonNull(password);
        Objects.requireNonNull(leaseId);
        if (username.isBlank() || password.isBlank()) {
            throw new IllegalArgumentException("Credential missing fields");
        }
    }
}

final class CredentialStore {
    private final AtomicReference<CredentialSnapshot> active =
            new AtomicReference<>();

    // Assumes ONE sequential writer; readers may run concurrently.
    private long lastGeneration;

    public synchronized void publish(
            Map<String, Object> secrets, String leaseId) {
        String username = Objects.toString(secrets.get("username"), "");
        String password = Objects.toString(secrets.get("password"), "");
        CredentialSnapshot next = new CredentialSnapshot(
                username, password,
                Objects.requireNonNull(leaseId),
                ++lastGeneration);

        // Atomic publication point, establishing happens-before for readers.
        active.set(next);
    }

    public CredentialSnapshot current() {
        CredentialSnapshot snapshot = active.get(); // Read ONCE only
        if (snapshot == null) {
            throw new IllegalStateException(
                    "No valid credentials yet; rejecting request");
        }
        return snapshot;
    }

    // Invalidate credentials only if the expiry event matches the active lease.
    public void expireIfCurrent(String expiredLeaseId) {
        if (expiredLeaseId == null || expiredLeaseId.isBlank()) {
            return;
        }
        active.updateAndGet(previous ->
                previous != null
                        && expiredLeaseId.equals(previous.leaseId())
                        ? null : previous);
    }
}
```

**Note:** `lastGeneration` increments only when an authorized writer calls `publish`; `synchronized` serializes `publish` calls. If multiple events arrive **out of Vault's true order**, this generation only represents **arrival/application order**, not which credential is genuinely newer in Vault. The late-event section below explains how to limit that impact.

### Readers Using the Snapshot Properly

```java
CredentialSnapshot credential = store.current();

String username = credential.username();
String password = credential.password();

// Pass both values from the SAME credential into the business operation.
// Example: credentialsForRequest(username, password);
```

Do not write:

```java
// Wrong: may read username from version A and password from version B.
String username = store.current().username();
String password = store.current().password();
```

`AtomicReference` solves **coherent publication across threads**, not guaranteeing that credentials remain valid on the target system for the entire request duration. If Vault revokes the lease right after a reader grabs a snapshot, the database server may still reject login; the application must handle errors and readiness appropriately.

### Why Does `record` Help?

A Java 17 `record` creates `final` fields without setters and fits grouping related data into a single object. You can use a `final` class with `final` fields in older Java versions. Do not include mutable `byte[]`, `char[]`, or `Map` fields without defensive copying; reference immutability does not stop array element mutation.

The example uses `String` for the password because many JDBC APIs take `String`, though it lives on the heap as an immutable string and cannot be proactively zeroed. Limit snapshot lifetimes, never log or print `record.toString()`, and avoid retaining stale references longer than necessary.

## 6. `volatile`, Locks, and CAS: Which Tool Should You Use?

| Java Tool | Guarantee | When Appropriate | Limitations |
| --- | --- | --- | --- |
| `volatile CredentialSnapshot` | Publishes one reference and ensures visibility | Single writer, immutable snapshot | No CAS for contending updates |
| `AtomicReference<CredentialSnapshot>` | Atomic `get/set/CAS` on one reference | Multiple readers, one or controlled multiple writers | Does not synchronize external side effects |
| `synchronized` | Mutual exclusion and visibility | Multi-step updates needing a critical section | Avoid holding locks across slow Vault/DB calls |
| `ReentrantReadWriteLock` | Parallel reads, exclusive writes | Multiple mutable fields forced to update under one lock | Prone to contention/higher complexity than immutable state |
| `ConcurrentHashMap` | Thread-safe per-key operations | Independent per-key cache | Does not guarantee two keys belong to the same generation |
| Single-threaded `ExecutorService` | Serializes tasks submitted to the executor | Applying events/preparing pools in app-controlled order | Cannot tell which event is newer if inputs arrived out of order |

For multi-field credential sets, an **`AtomicReference` holding an immutable snapshot** is usually the most readable choice. When swapping an entire connection pool and external resources, the atomic reference is only the **pointer-handoff step**; you still need a prepare/health-check/drain workflow.

## 7. Wiring `SecretLeaseContainer` to `CredentialStore`

Spring Vault uses `RequestedSecret.rotating(path)` and `SecretLeaseContainer` to receive dynamic secrets. The example below shows a listener that only publishes a **valid snapshot** and never touches pools/databases directly inside the callback.

```java
import java.util.Map;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.*;

public final class LeaseWiring {
    public static SecretLeaseContainer start(
            VaultOperations vault,
            TaskScheduler scheduler,
            CredentialStore store) throws Exception {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, scheduler);
        RequestedSecret requested =
                RequestedSecret.rotating("database/creds/reporting");

        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }

                if (event instanceof SecretLeaseRotatedEvent rotated) {
                    // Rotation extends CreatedEvent; handle this branch first.
                    install(rotated);
                } else if (event instanceof SecretLeaseCreatedEvent created) {
                    // Initial issuance.
                    install(created);
                } else if (event instanceof SecretLeaseExpiredEvent expired) {
                    if (expired.getLease() != null) {
                        store.expireIfCurrent(
                                expired.getLease().getLeaseId());
                    }
                } else if (event instanceof AfterSecretLeaseRenewedEvent) {
                    // Record TTL metrics only; do not change username/password.
                }
            }

            private void install(SecretLeaseCreatedEvent event) {
                if (event.getLease() == null ||
                        !event.getLease().hasLeaseId()) {
                    throw new IllegalStateException("Missing lease ID");
                }
                // publish() normalizes and validates data; never retains mutable Map.
                store.publish(event.getSecrets(),
                        event.getLease().getLeaseId());
            }

            @Override
            public void onLeaseError(
                    SecretLeaseEvent event, Exception error) {
                // Sanitized metrics + alerts.
                // Never log responses containing username/password or tokens.
            }
        });

        container.addRequestedSecret(requested);
        container.afterPropertiesSet();
        container.start();
        return container;
    }
}
```

The snippet uses Java 17+ `instanceof` pattern variables. Spring Vault should be configured as a lifecycle-managed bean or manually driven via `afterPropertiesSet()`/`start()`/`stop()` as fits the application. **Register listeners before starting** because the initial secret-issuance event can fire during startup itself.

**Example limitation:** `install(...)` is lightweight inside the callback and does not create pools. If an implementation must query a database, build a TLS context, probe networks, or wait on resources, offload heavy work to a dedicated worker per the next section. When using Spring Cloud Vault auto-configuration, check if a container already exists before creating another.

## 8. Lease Callbacks Are No Place for Heavy Work

Because callbacks may execute on the startup thread or the container's worker thread, if a listener directly:

- Builds a connection pool taking seconds;
- Waits for all in-flight requests to finish;
- Makes HTTP calls to another service;
- Waits on a lock also held by request threads;
- Writes thousands of logs or runs unbounded retries;

it can delay subsequent lease operations, cause deadlocks, overrun TTLs, or stall startup.

### Design Pattern: Lightweight Listener, Single-Threaded Reconciler

```mermaid
flowchart LR
    L["Vault lease event<br/>callback"] --> Q["Bounded queue"]
    Q --> W["Single reconciler worker"]
    W --> B["Prepare credential/resource B"]
    B --> V{"Health check"}
    V -- PASS --> P["Atomic swap"]
    V -- FAIL --> F["Alert / readiness false"]
    P --> D["Drain resource A"]
```

Recommended structure:

1. The listener **verifies the event matches the right `RequestedSecret`**, extracts required fields, and never logs secrets.
2. Enqueue the update request onto a **single-threaded executor** or bounded queue; handle queue-full failures rather than silently dropping events.
3. The worker **pre-builds** the new resource—for example, opening the new pool and running a short-timeout probe query.
4. If it passes, **atomically publish a new handle**; new requests use the new handle.
5. Let requests already holding the old handle finish within a controlled window; drain/close the old resource when safe.

A single-threaded queue ensures sequential execution, but is no magic shield against out-of-order events. An expiration notification for an old lease can still arrive **after** a new credential was published. Always verify `lease ID`/generation so stale lease notices never invalidate newer credentials.

### Do Not Depend on "Exactly Once" Delivery

In real systems, events can be re-delivered, processed slowly, or fire during shutdown. Design handlers to be **idempotent**:

- Receiving two requests to apply the same lease ID does not build two new pools if state already matches that lease.
- An expiry event for lease `L1` never clears state for lease `L2`.
- A task applying credential B that has already been superseded by C must never publish B after C.
- Use bounded retries with backoff; synchronization failures must be reflected in metrics and readiness.

For truly multi-source pipelines, have **one coordinator** determine which generation is newer based on trusted Vault/lease state or sequence numbers, rather than relying on whichever thread finished first.

## 9. Late-Arrival Race Condition: Old Expiry Deletes New Credential

Example:

```text
t0: app uses credential A with lease L1
t1: Vault issues credential B, lease L2
t2: app publishes B
t3: callback SecretLeaseExpiredEvent(L1) is processed late
t4: app clears "current" regardless of lease ID => B disappears (BUG)
```

The fix is to **bind lease identity into the snapshot** and clear only if the active version matches:

```java
// store holds AtomicReference<CredentialSnapshot> active
store.expireIfCurrent("database/creds/reporting/<old-lease-id>");
// If active holds the newer lease L2, the lambda preserves the snapshot.
```

Another bug occurs when **two threads prepare resources concurrently**:

```text
Thread 1: receives B, starts building pool B (very slow)
Thread 2: receives C, builds pool C quickly and publishes C
Thread 1: finishes B last and publishes B (BUG: reverts to older version)
```

Prevent this with a sequential coordinator, or a **monotonic** version with CAS that permits publishing only when the candidate is **newer than active state according to a trusted source order**. Never assign generation numbers based on when a task finishes; completion order is nondeterministic.

### Quick Comparison: `set` vs. `compareAndSet`

```java
// set: suitable when only a single ordered publisher exists.
active.set(newSnapshot);

// compareAndSet: use when replacing only from an expected prior state.
CredentialSnapshot expected = active.get();
boolean installed = active.compareAndSet(expected, newSnapshot);
// If false, re-read and decide whether to apply or discard the candidate.
```

**CAS alone does not guarantee a newer version.** It only guarantees no other writer changed `expected` between checking and publishing; business logic must still compare generations/leases.

## 10. Swapping a Connection Pool Safely

With HikariCP, a pool contains multiple JDBC connections created from credentials at various points in time. Updating two fields on `HikariDataSource` is not equivalent to replacing every connection immediately.

HikariCP documentation states that changing `username`/`password` at runtime affects **only new connections**, and runtime configuration updates apply to certain `DataSource`-based connection modes. Therefore:

- Connections already checked out to transactions **do not automatically re-authenticate** with new credentials.
- An active transaction may still need the old connection until commit/rollback.
- Setting username and then password in two steps creates a window that can open connections with a **mismatched pair** if the pool supports runtime updates.
- If Vault revokes old credentials, new connections using A can fail even while old connections linger.

### Prepare-Then-Switch Model (prepare → validate → publish → drain)

| Phase | Action | Transition Condition |
| --- | --- | --- |
| **Prepare** | Receive credential B, build an independent pool B | Leaves active pool A untouched |
| **Validate** | Open a test connection with B, verify timeout/config | Probe succeeds and resource is ready |
| **Publish** | Swap atomic reference from handle A to handle B | New requests always see a complete handle |
| **Drain** | Let requests already holding A finish within bounds | Never close A mid-transaction |
| **Retire** | Close pool A, release resources, and record metrics | No valid borrowers remain or forced deadline passed |

```mermaid
sequenceDiagram
    participant V as Vault
    participant W as Rotation worker
    participant R1 as Old request
    participant R2 as New request
    participant P as Pool router
    V-->>W: Credential B
    R1->>P: Acquire pool A
    W->>W: Build + validate pool B
    W->>P: Atomic swap A → B
    R2->>P: Acquire pool B
    R1-->>P: Commit / release A
    P->>P: Drain and close pool A
```

**Critical design note:** `AtomicReference<HikariDataSource>.getAndSet(B)` only swaps the pointer; **it does not protect requests that just read pointer A from A being closed immediately afterward**. To avoid that race, the router needs:

- An `acquire()/release()` mechanism with **reference counting** or tracking active transaction sessions borrowing the pool.
- Marking the old pool `retired` before accepting new borrowers, while keeping it open for borrowers already inside.
- A drain deadline and enforcement procedure aligned with transaction timeouts, avoiding holding the old pool indefinitely.
- Resolving races between `acquire` and `retire` under a single synchronization mechanism (lock/CAS/handle).

A simpler approach with brief downtime pauses new requests, waits for all old transactions to finish, and then rebuilds/swaps the pool; this can fit internal apps, batch jobs, or low-traffic services. When zero downtime is required, you need **backend credential overlap** or an appropriate cutover strategy; `RequestedSecret.rotating(...)` itself **does not guarantee overlap**.

## 11. Not Every Dependency Uses a Pool

### For HTTP API Tokens

When a client builds an `Authorization` header per request, it can read **an immutable token snapshot** right when constructing the request. Do not bake the token into an HTTP client initialized once if you expect automatic token replacement. Note that a token can still expire after the snapshot is read; handle 401 and retry per policy without logging bearer tokens.

### For Static Vault KV v2

An application reading a property from `VaultTemplate` and caching it in an immutable field at startup **does not automatically refresh** simply because a KV v2 entry changed. You need an explicitly designed update mechanism (polling, deployment orchestrator signals, Spring Cloud Vault refresh, etc.) to publish a new snapshot. Do not assume KV v2 static secrets have dynamic renewable leases like the Database secrets engine.

### For Certificates and Private Keys

A certificate and private key are **one bundle that must stay synchronized**, just like username/password. Never replace the private key first and the certificate afterward across two independent variables. Prepare key/cert/trust material together, build a new TLS context, and swap contexts/connections cleanly. Previously handshaken TLS connections do not necessarily pick up the new certificate automatically; evaluate re-establishing connections.

### For Transit Encryption

Vault Transit performs encryption/decryption via the Vault API; the result is not a database password needing cross-thread lease rotation. However, if the application caches key metadata, key-version rotation policies, or other sensitive data locally, still publish a consistent snapshot.

## 12. TTL and Expiration: Atomic Publishing Is Not Enough

An application can publish credential B atomically, yet B can still expire soon afterward. Design must combine:

- **Lease ID** to know whether an event belongs to the current credential or an older one.
- **Lease TTL** and observation timestamp to warn before expiry, without treating local time as a hard Vault guarantee.
- **Readiness gate**: without valid credentials, reject new traffic rather than keeping a revoked password.
- **Retry/backoff**: handle transient network errors within bounds; separate non-renewable leases, permission errors, and bad credentials.
- **Session/token lifecycle**: the Vault login token also has TTL, policies, and revocation risk. Dynamic secret leases can be revoked when their parent token expires.
- **Cleanup**: shutdown must release connection pools, schedulers, and executors and prevent a late callback from re-publishing stopped resources.

`SecretLeaseContainer` can emit `SecretLeaseExpiredEvent` **after actual lease expiration** because Vault does not push automatic events to clients; the container detects expiration via interactions and internal scheduling. Never treat the event as an exact real-time guarantee of validity.

One operational decision must be explicit: if credential A expires and preparing B fails, are new requests allowed to run? For revoked database credentials, normally **fail closed** for new credential-dependent requests, return temporary dependency errors/readiness false, and recover cleanly. Keeping credential A alive "for availability" often just generates more login failures and hides the outage.

## 13. Startup and Shutdown: Avoiding Losing the Initial Event

At startup, the container may fetch the secret and emit `SecretLeaseCreatedEvent` before some beans/request handlers are ready. Enforce a clear order:

1. Initialize `CredentialStore`/pool coordinator.
2. Register listeners **before** `container.start()`.
3. Start `SecretLeaseContainer` and enable readiness only after the initial credential is verified and target resources are ready.
4. On rotation, update resources inside a stateful workflow rather than mutating dependent bean fields piecemeal.
5. On shutdown, stop accepting new requests, stop the reconciler/lease container in proper order, and drain active resources.

Spring Vault includes `ManagedSecret.rotating(...)` in recent versions to wire secret retrieval to application update callbacks. This is a helpful abstraction, yet callbacks must still be **thread-safe, idempotent**, and mindful of active resources; `ManagedSecret` does not automatically make closing a connection pool safe.

## 14. Observability and Incident Control

Never log passwords, Vault tokens, certificate private keys, JWTs, or full `event.getSecrets()`. Record controlled metrics/traces:

| Metric or State | Meaning | When to Alert? |
| --- | --- | --- |
| `secret_rotation_received_total` | Events received by path/type | Unusual or repetitive bursts |
| `secret_rotation_applied_total` | Successful new resource publications | Events arriving without successful application |
| `secret_rotation_prepare_failures_total` | Failures validating new pool/HTTP/TLS | Any sustained or repeated failures |
| `active_lease_remaining_seconds` | Estimated lease time from metadata | Approaching expiry without renew/rotate |
| `retired_pool_active_borrowers` | Requests still using the old pool | Fails to drain past deadline |
| `vault_authentication_errors_total` | Vault token login/renew failures | Lost session impacting secret credentials |
| `readiness_state` | Can requests be served with valid credentials? | Transitions to unready |

`lease ID` and event sources carry operational details; avoid using them as high-cardinality metric labels. For correlating old/new generations, use internal IDs free of passwords; keep full lease IDs only in protected logs if policy permits.

### Incident Playbook for a Failed Rotation

1. Distinguish **Vault failed to issue B**, **B issued but fails to connect**, or **connected but publish/drain failed**.
2. Inspect active generation/lease state and lease TTL rather than making decisions from a single callback timestamp.
3. If B is not published yet, keep A **only while A remains valid**; if A expired, transition readiness to a safe state.
4. If B is already published, never unconditionally roll back to A since A may already be revoked.
5. Check active transactions, remaining old-pool borrowers, authentication errors, and retry counts before resuming normal traffic.

## 15. Concurrency and Integration Testing

Tests should simulate real concurrent readers, one or more writers matching the design, and verify Vault plus external dependency behavior.

| Case | Action | Expected Behavior |
| --- | --- | --- |
| 1. Startup | No initial secret event yet | `current()` reports unready; never uses blank credentials |
| 2. Initial load | `SecretLeaseCreatedEvent` with A | All readers see both `username A/password A` |
| 3. Atomic publish | Hundreds of readers while writer swaps A ↔ B | Zero readers observe `username B/password A` |
| 4. Renew lease | `AfterSecretLeaseRenewedEvent` | Does not swap credentials or rebuild pools unnecessarily |
| 5. Rotation | Event carries B, validation passes | New requests use B after the publish point |
| 6. Pool prepare fails | Bad B or DB unavailable | Does not publish B; readiness tracks A's remaining TTL |
| 7. Late expiry | Active is L2, receives L1 expiry | Does not clear or close L2 |
| 8. Competing rotations | Apply B slowly, C fast | Never lets B overwrite C afterward |
| 9. Old transaction | Transaction holds handle A during swap to B | Does not close A before borrower finishes |
| 10. Pool drain timeout | Hung transaction | Enforces deadline, metrics, and forced cleanup policy |
| 11. Token revoked | Issuing Vault token invalidated | Dependent leases handled; never accepts fake stale secret as new |
| 12. Post-shutdown callback | Container/executor stopping | Does not open new pools or publish to closed resources |
| 13. Failed retry | Transient Vault timeout | Bounded retry/backoff, no secret logging, no infinite loops |
| 14. Multiple replicas | Two instances with two dynamic leases | Each JVM synchronizes independently; no shared RAM state |

### Pseudocode for Testing Snapshot Consistency

```text
store.publish({username: "user-0", password: "pass-0"}, "lease-0")
start 1 writer + 8 reader threads with CountDownLatch

writer:
  for n = 1..500:
    store.publish({username: "user-" + n,
                   password: "pass-" + n}, "lease-" + n)

each reader:
  repeat 10000 times:
    snapshot = store.current() // single get
    u = suffix(snapshot.username)
    p = suffix(snapshot.password)
    assert u == p             // never mixes versions

join all threads
assert no assertion failed
```

This is **pseudocode**, not a complete Java test. Real tests should use `ExecutorService`, `CountDownLatch`, and `Future.get()` to surface worker thread failures across varied interleavings. Add **integration tests** with a test Vault server and test database to check TTLs, revocations, ACLs, retries, and real pool cutover—testing atomic fields alone cannot prove external systems accepted the credential change.

## 16. Common Pitfalls

**Pitfall 1 — Two `volatile` fields are enough.** Each field has visibility, yet the combined pair lacks consistency. Use an immutable snapshot or a lock guarding both.

**Pitfall 2 — Calling `AtomicReference.get()` multiple times in one request.** Two calls can return two different generations; read once and reuse that snapshot.

**Pitfall 3 — Handling `SecretLeaseRotatedEvent` by changing only the password.** Vault can change username/password, lease ID, and metadata together. Treat the secret as a **bundle of values**.

**Pitfall 4 — Closing the old pool immediately after `getAndSet`.** Transactions that already selected the old pool may still be running; track borrowers/retirement.

**Pitfall 5 — Running slow I/O inside lease callbacks.** Callbacks can run on the scheduler or startup thread; offload resource preparation to a reconciler.

**Pitfall 6 — Assuming every event is newer than the last.** Old-lease expiry events or slow apply tasks can surface after a newer rotation. Check lease IDs and source ordering.

**Pitfall 7 — Using an `AtomicReference` to synchronize multiple JVMs.** It synchronizes **within a single Java process only**. Each replica gets its own secret/lease and must update itself; cross-process coordination needs a different mechanism.

**Pitfall 8 — Equating readiness with "ever saw a secret."** Credentials can expire or be revoked; readiness must reflect current usability and real connectivity to dependencies.

## 17. Design Rules for Production Projects

| Question | Rule to Apply |
| --- | --- |
| Who owns the change? | Vault issues values; one coordinator inside the JVM decides when to publish |
| Which values must travel together? | Bundle username/password, token/metadata, and certificate/private key into one snapshot |
| What do readers see? | An atomically published snapshot/handle |
| When is the new resource used? | Only after it is prepared and passes checks |
| When is the old resource destroyed? | Once zero borrowers remain, or at the deadline per safety policy |
| What if events arrive late/out of order? | Compare lease IDs and trusted generations; discard stale events |
| What if rotation fails? | Alert, bounded retry, accurate readiness; never use revoked secrets |
| What should tests inspect? | Zero mixed versions; real pool/connection cutover, valid leases, and ACLs |

**Practical conclusion:** `SecretLeaseContainer` only supplies the mechanism to fetch/renew/rotate and notify on secrets. **The Java Memory Model and application resources** determine whether that change is observed consistently and safely by running threads. For plain data, use immutable snapshots and `AtomicReference`; for heavy resources like connection pools or TLS contexts, add **prepare → validate → atomic publish → drain**. Tie them to Vault token/lease lifecycles, monitor errors, and run concurrency tests to ensure rotation genuinely works.

## References

- [Spring Vault – Credentials Rotation: SecretLeaseContainer, Events, ManagedSecret](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault – SecretLeaseContainer API and callback behavior](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault – SecretLeaseEvent API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseEvent.html)
- [Spring Vault – SecretLeaseCreatedEvent API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html)
- [Spring Vault – SecretLeaseRotatedEvent API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseRotatedEvent.html)
- [Spring Vault – Lease API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/Lease.html)
- [HikariCP – Runtime username/password changes (HikariConfigMXBean)](https://javadoc.io/static/com.zaxxer/HikariCP/7.1.0/com/zaxxer/hikari/HikariConfigMXBean.html)
- [Java Platform – AtomicReference](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [HashiCorp Vault – Lease, renew, and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
