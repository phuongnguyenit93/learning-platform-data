# Client-Side Events and Detection Lag for Expired Secrets

## 1. Context: Why Doesn't Java Know Immediately When a Secret Expires?

A Java service uses **Spring Vault** to fetch dynamic usernames/passwords from the **HashiCorp Vault Database secrets engine** to connect to PostgreSQL. Vault issues a **lease** with a 60-second time to live (TTL). The application registers `SecretLeaseContainer` to renew the lease or reissue credentials when needed.

Suppose the lease expires at 10:01:00, yet the application thread handling renewal stalls due to a GC pause and a network timeout. Only at 10:01:12 does the application observe the lease has expired and receive `SecretLeaseExpiredEvent`. During that gap, Java may still use the old password, fail new connection attempts, or keep using old connections that are no longer guaranteed valid.

**Core principle:** HashiCorp Vault **does not push lease-expiration events directly** to the Java client. Spring Vault actively tracks leases, schedules renewals/rotations, and emits events **based on state observed by the client**. Therefore, when an event is received can **differ from when the lease actually becomes invalid**.

In the **Lease Lifecycle** chapter of the **SPRING_VAULT** module, this lesson connects knowledge of `VaultTemplate`, authorization, tokens/leases, Database secrets, PKI, and error handling. You will learn how to:

- Distinguish when a secret is issued, expires, is detected as expired, and actually stops being used.
- Identify `SecretLeaseCreatedEvent`, `SecretLeaseExpiredEvent`, `SecretLeaseRotatedEvent`, `AfterSecretLeaseRenewedEvent`, and `SecretLeaseErrorEvent`.
- Use `SecretLeaseContainer`, `LeaseListener`, `LeaseErrorListener`, and choose between renewable and rotating modes.
- Shrink the window where the application uses stale credentials, and measure scheduler lag and detection lag.
- Test Java, Vault, and real dependencies under slow networks, revoked tokens, and unrefreshed pools.

## 2. Four Timestamps to Distinguish

| Milestone | Symbol | Information Source | Meaning |
| --- | --- | --- | --- |
| Vault issues secret | `t_issue` | Secret response containing `lease_duration` | Timestamp when the client receives initial lease metadata. |
| Lease reaches deadline | `t_expire` | TTL and lease state in Vault | Past this mark, the credential can no longer be trusted as valid. |
| Java detects expiration | `t_detect` | `SecretLeaseContainer`, scheduler, events | Moment the listener observes expired status. |
| App stops using old secret | `t_stop` | Pool manager / business logic | New requests can no longer acquire the old credential. |
| New secret becomes usable | `t_ready` | Rotation + downstream verification | New pool/SSL context is swapped in and verified working. |

Lags measured:

```text
detection_lag = max(0, t_detect - t_expire)
stale_usage_window = max(0, t_stop - t_expire)
recovery_lag = max(0, t_ready - t_expire)
```

Do not measure event lag alone. A **small detection lag** is not good enough if the JDBC pool continues handing out the old password for another 30 seconds. Conversely, the application can proactively block the old secret **before** the event is even emitted.

### Illustrative Timeline

```text
10:00:00  Receive credential, lease_duration = 60 s
10:00:30  Renewal planned with 30 s remaining
10:00:30  Scheduler stalls due to GC pause / HTTP timeout
10:01:00  TTL expires per lease duration
10:01:12  Client detects / SecretLeaseExpiredEvent
10:01:14  App stops handing out old credential to new connections
10:01:17  New credential + JDBC pool verified
```

In this hypothetical example: **detection lag is 12 seconds**, **stale usage window is 14 seconds**, and **recovery lag is 17 seconds**. These are learning figures, not SLOs or default Spring Vault configurations.

## 3. TTL, Lease, Token, and Backend State

Dynamic secrets from Vault typically contain fields like the following; the payload is masked to avoid credential exposure:

```json
{
  "lease_id": "database/creds/report-read/<LEASE_ID>",
  "lease_duration": 60,
  "renewable": true,
  "data": {
    "username": "<REDACTED>",
    "password": "<REDACTED>"
  }
}
```

- `lease_id`: lease identifier used to look up, renew, or revoke if authorized.
- `lease_duration`: TTL duration in seconds, **not an absolute UTC timestamp**.
- `renewable`: whether the lease **can** be renewed per policy; does not guarantee every renewal succeeds.
- `data`: secret contents; never log or publish to message brokers/metrics.

**Lease expiration does not mean the backend executes revocation at the exact same millisecond.** Vault and the database may execute revocation asynchronously. An already open DB connection might continue working briefly while new connections fail. On the client side, the right practice is to **stop trusting an expired credential**, rather than treating an old connection's success as proof the lease is still valid.

### Items That Must Not Be Equated

| Item | Lifecycle | Needs Monitoring Via |
| --- | --- | --- |
| Database dynamic secret | Lease issued for dynamic username/password, renewed/revoked per role | `SecretLeaseContainer` and database verification. |
| PKI certificate | Lease and certificate `notBefore` / `notAfter` depending on secrets engine and role | Lease + certificate expiry + TLS context reload mechanism. |
| KV v2 versioned secret | Typically lacks a renewable lease like Database | KV metadata/version, dedicated reload or polling mechanism. |
| Transit encrypt/decrypt | Cryptographic API calls, no per-request secret lease | Token policies, health, and dedicated key rotation workflows. |
| Vault client token | Token TTL and limits, renew/re-login | `LifecycleAwareSessionManager` or corresponding auth mechanism. |

**Renewing a Vault login token does not automatically renew every secret lease**; these are two independent lifecycles.

## 4. How Does Spring Vault Observe Leases?

`org.springframework.vault.core.lease.SecretLeaseContainer` manages a set of `RequestedSecret` entries. On startup, it fetches secrets and leases via `VaultOperations`, then uses `TaskScheduler` to schedule renewals or rotations per TTL. The container publishes events via `LeaseListener` and errors via `LeaseErrorListener`.

There are two ways to request secrets:

- `requestRenewableSecret(path)`: prioritizes **keeping the existing credential alive via renewal** while the lease remains eligible; upon expiry, the credential is no longer guaranteed without a separate re-issuance mechanism.
- `requestRotatingSecret(path)`: attempts renewal while allowed; when the lease expires, the container **requests a new secret**, enabling credential rotation.

Even when the container can fetch a new secret, **the application must still update components holding the secret**, such as a HikariCP datasource, database connections, TLS context, or service clients.

```mermaid
flowchart LR
    A["Fetch dynamic secret"] --> B["Receive lease + TTL"]
    B --> C["TaskScheduler schedules renewal"]
    C --> D{"Can renew?"}
    D -->|"Succeeded"| E["AfterSecretLeaseRenewedEvent"]
    E --> C
    D -->|"Transient error"| F["SecretLeaseErrorEvent"]
    F --> G["Evaluate deadline / retry"]
    G --> C
    D -->|"Expired / non-renewable"| H["SecretLeaseExpiredEvent"]
    H --> I{"Rotating mode?"}
    I -->|"Yes"| J["Acquire new credential"]
    J --> K["SecretLeaseRotatedEvent"]
    K --> C
    I -->|"No"| L["Stop using old credential"]
```

This diagram is an overview. **Not every renewal failure turns immediately into an expired event**: exact behavior depends on timing, `LeaseStrategy`, the expiry predicate, and Vault interaction outcomes.

### Event Emission Is Not a Real-Time Server Confirmation

Spring Vault documentation explicitly states: Vault requires **proactive client interaction** to learn that a lease has ended; the server **does not push events**. `SecretLeaseExpiredEvent` can fire **after the actual TTL**, or **before the TTL deadline** if the client considers the lease past its expiry threshold via `Predicate<Lease>`.

Consequently:

- **Expired event present**: the application should conservatively stop using the credential and transition to rotation.
- **No expired event yet**: **insufficient** to assert the credential is still valid.
- **Renew event present**: Vault confirmed lease extension, yet associated data has not necessarily been propagated to the pool/client properly.
- **Rotated event present**: a new secret arrived, **not** that all old connections have been terminated.

## 5. Event Table and Client-Side Actions

| Event / Callback | Meaning | Safe Reaction |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Secret fetched, typically for the first time | Build new resource, verify against backend, then mark ready. |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | Update deadline and metrics; do not assume password changed. |
| `SecretLeaseRotatedEvent` | Container acquired a different secret during rotation | Build new generation/pool, verify, atomic swap, drain old pool. |
| `SecretLeaseExpiredEvent` | Client observes lease expired or near expiry per container logic | Block handing out old credential, mark unavailable if needed. |
| `SecretNotFoundEvent` | Secret not found at Vault path when requested | Check path, policy, provisioning; do not rely indefinitely on old credential. |
| `SecretLeaseErrorEvent` / `onLeaseError` | Error reading/renewing/revoking or communicating with Vault | Track error code and deadline, bounded retry; error alone does not prove secret expired. |
| `BeforeSecretLeaseRevocationEvent` | Container is about to revoke the lease | Prepare to stop issuing old credentials and close resources. |
| `AfterSecretLeaseRevocationEvent` | Container completed revocation | Update state and clean up related resources. |

**Event check ordering in Java:** `SecretLeaseRotatedEvent` is a **subclass of `SecretLeaseCreatedEvent`**. When using `instanceof`, check **rotated before created** so you do not skip rotation logic.

Events are emitted from the **startup thread or background scheduler**. Listeners must be fast and thread-safe; if a listener blocks on I/O, event handling itself will further delay subsequent renewals.

## 6. Java Example: Capturing Events with `LeaseListener`

The snippet below illustrates Spring Vault 4.x, Java 17+. It observes a dynamic Database secret and updates **client-side** state. Mark AVAILABLE only once the application has **swapped the credential and verified a real connection**; events do not do that automatically.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.AfterSecretLeaseRenewedEvent;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;
import org.springframework.vault.core.lease.event.SecretNotFoundEvent;

public final class ReportDbLeaseObserver {

    public enum Health {
        STARTING, AVAILABLE, DEGRADED, UNAVAILABLE
    }

    private final AtomicReference<Health> health =
            new AtomicReference<>(Health.STARTING);

    public Health health() {
        return health.get();
    }

    public SecretLeaseContainer start(
            VaultOperations vault, TaskScheduler scheduler) throws Exception {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, scheduler);

        container.setExpiryThreshold(Duration.ofSeconds(30));
        container.setMinRenewal(Duration.ofSeconds(10));

        RequestedSecret requested = container.requestRotatingSecret(
                "database/creds/report-read");

        LeaseListenerAdapter listener = new LeaseListenerAdapter() {

            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }

                if (event instanceof SecretLeaseRotatedEvent) {
                    health.set(Health.DEGRADED);
                    // Pass new credential to a dedicated resource manager.
                    return;
                }
                if (event instanceof SecretLeaseCreatedEvent) {
                    health.set(Health.DEGRADED);
                    // Build and verify initial pool.
                    return;
                }
                if (event instanceof AfterSecretLeaseRenewedEvent) {
                    // Lease renewed; update safe deadline in dedicated component.
                    return;
                }
                if (event instanceof SecretLeaseExpiredEvent
                        || event instanceof SecretNotFoundEvent) {
                    health.set(Health.UNAVAILABLE);
                }
            }

            @Override
            public void onLeaseError(
                    SecretLeaseEvent event, Exception error) {
                if (!requested.equals(event.getSource())) {
                    return;
                }
                // Do not log error objects containing sensitive data.
                health.set(Health.DEGRADED);
            }
        };

        // Register listeners before starting the container.
        container.addLeaseListener(listener);
        container.addErrorListener(listener);

        container.afterPropertiesSet();
        container.start();
        return container;
    }

    public void markCredentialVerified() {
        health.set(Health.AVAILABLE);
    }
}
```

Notes:

1. If the app already uses `AbstractVaultConfiguration` or Spring Cloud Vault and has a `SecretLeaseContainer` bean, **reuse the managed bean** rather than spinning up two containers watching the same path.
2. Provide a properly configured `TaskScheduler` (pool size, thread naming, timeouts). A container constructed outside a Spring context must have `destroy()` called on exit; if the scheduler was also created manually, shut it down too.
3. `onLeaseError` only marks DEGRADED. Compare against the **application-computed deadline**: once past the unsafe threshold, switch to UNAVAILABLE even if no expired event has arrived yet.
4. The code only handles **state and observation**. For production deployment, connect callbacks to a resource manager that receives the new secret, builds a pool, verifies it, and performs an atomic swap. Do not build pools or run long retries directly on the listener thread.
5. `markCredentialVerified()` is an illustrative hook. Actually marking AVAILABLE must bind to **generation and safe deadline** so stale callbacks cannot corrupt state after a newer rotation.

### Renew or Rotate?

```java
// Only request renewing credential until lease cannot be kept alive:
RequestedSecret keepLease =
    container.requestRenewableSecret("database/creds/report-read");

// Or request rotation when lease reaches expiration:
RequestedSecret rotateLease =
    container.requestRotatingSecret("database/creds/report-read");
```

These are **two alternatives** for comparison. In a real application, pick one mode per secret path; avoid registering the same path in both modes and mispredicting event order.

## 7. Sources of Event Detection Delay

| Cause Group | Symptom | Mitigation |
| --- | --- | --- |
| Scheduler starvation | Tasks wait long, queue grows | Dedicated scheduler, sufficient threads, fast listeners. |
| GC pause / CPU throttling | JVM pauses, timers stall | Monitor GC pauses and CPU; keep a safety margin. |
| Vault timeout, flaky network | Slow renew requests, `5xx`/`429` | Timeouts, bounded retries with exponential backoff. |
| Wall clock adjusted | `currentTimeMillis`-based deadlines shift | Use `nanoTime` or a monotonic clock for local TTL tracking. |
| Lease revoked early | Credential rejected despite remaining estimated TTL | Check audit logs, parent token, policy, downstream errors. |
| Listener registered after start | Misses initialization event | Attach listeners before `start()`. |
| Blocking event handler | One callback delays another secret's renewal | Offload slow work to worker queues and keep callbacks short. |
| Pool/JDBC holds old credential | Events fire correctly yet requests fail | Atomic pool swap, drain old connections, health checks. |

### Budgeting Time for Pre-Expiry Renewal

Spring Vault exposes these APIs:

- `setExpiryThreshold(Duration)`: shifts renewal **ahead of lease expiration**.
- `setMinRenewal(Duration)`: sets a minimum cadence to avoid overly frequent renewals.
- `setExpiryPredicate(Predicate<Lease>)` (3.2+): customizes when a lease is considered at the expiry threshold.
- `setLeaseStrategy(LeaseStrategy)`: chooses whether to retain or drop lease state on renewal error (per chosen strategy).

Configuration cannot eliminate scheduler lag entirely. Set margins based on observed latency rather than arbitrary numbers:

```text
safety_margin >= P99(network_renew_latency)
              + P99(scheduler_delay_and_GC_pause)
              + bounded_retry_budget
              + P99(credential_rotation_and_pool_warmup)
              + additional_clock_or_network_reserve
```

This is a **defensive application estimation formula**, not an internal formula of `SecretLeaseContainer`. If pool creation takes longer than the minimum TTL, change the TTL or architecture.

### Illustrating Local Deadline Selection

Suppose Vault grants a 120-second TTL, measured p99 renew latency is 3 seconds, scheduler lag is 2 seconds, retry budget is 10 seconds, and pool warm-up is 5 seconds. Pick a margin of **at least 20 seconds plus reserve**. The application only dispatches new work using the current credential when remaining time **exceeds the margin** and the backend is verified.

However, Vault can revoke a lease early, so alongside the deadline you must track downstream authentication failures. **A 120-second TTL does not guarantee connections succeed for 120 seconds.**

## 8. Java Design to Avoid Using Stale Credentials Without Waiting for Events

### 8.1. Event-Independent Safe Deadline

For each credential generation:

1. Record local timestamps when the request starts and when the response arrives. Compute a **conservative** deadline from `lease_duration`, subtracting network latency and safety margin.
2. Use a **monotonic clock** for elapsed intervals within the same process so NTP clock adjustments do not shift it. `System.nanoTime()` fits duration measurement; never send it over the network as an absolute timestamp.
3. Attach a **monotonically increasing local generation ID** to each credential. Old callbacks must never overwrite a newer generation.
4. Check the deadline when handing out connections or starting new tasks. Once margin is exhausted, reject / transition readiness per design instead of continuing to use the secret.
5. When a new secret arrives, **build the new resource**, verify connectivity, **atomically swap**, then drain/close the old resource within a deadline.
6. If renewal or rotation fails, keep `DEGRADED` only until the safe deadline; thereafter transition to `UNAVAILABLE`.

A clean pipeline looks like:

```mermaid
flowchart TD
    A["Rotated event: credential generation N+1"] --> B["Worker builds new datasource"]
    B --> C{"DB health check succeeds?"}
    C -->|"Yes"| D["Atomically swap current datasource"]
    D --> E["Stop handing out connections from old pool"]
    E --> F["Drain / close old pool"]
    C -->|"No"| G["Remain DEGRADED, bounded retry"]
    G --> H{"Past safe deadline?"}
    H -->|"Yes"| I["UNAVAILABLE: fail closed"]
    H -->|"No"| B
```

Never mutate `username`/`password` on a shared mutable object. HikariCP and clients may hold existing connections or stale config; concurrent requests could read the new generation's username paired with the old generation's password.

### 8.2. "Rotated" Does Not Guarantee "Serving Healthy"

For Database secrets, renewal typically **extends the old credential**, whereas rotation can issue a new credential. If a pool already exists, design a controlled retirement path for old connections. For PKI, replacing secret material does not automatically update existing `SSLContext` instances or open TLS connections; reload the context and verify certificate chains, SNI, and trust.

Never log secret payloads or raw `SecretLeaseRotatedEvent` objects. Events may hold secret data. Avoid forwarding raw events into unprotected queues or telemetry.

## 9. Spring Cloud Vault: Secret Lifecycle Configuration

Spring Cloud Vault supports lifecycle properties for secret property sources:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      config:
        lifecycle:
          enabled: true
          min-renewal: 10s
          expiry-threshold: 30s
```

Properties under `spring.cloud.vault.config.lifecycle` govern **secret leases**. They are distinct from `spring.cloud.vault.session.lifecycle`, which governs the **Vault login authentication token** lifecycle.

- `enabled: true`: enables lease management for secrets recognized by Spring Cloud Vault.
- `min-renewal`: minimum interval before the next renewal.
- `expiry-threshold`: renewal lead time before expiry.

Check your Spring Cloud Vault version before adding `lease-strategy` or `lease-endpoints`; Vault APIs evolve across versions. Engines may be non-renewable; the container still needs to handle rotation if the managed secret type requires it.

**Common pitfall:** `LeaseAwareVaultPropertySource` can update properties after rotation, yet Java fields injected into beans at startup via `@Value("${db.password}")` or already initialized datasources **do not refresh automatically**. Establish an explicit refresh/rebind/pool replacement mechanism.

Disabling lifecycle can leave the app holding dynamic credentials past expiration; never set `enabled: false` to hide renewal errors without a replacement management system.

## 10. Measuring and Monitoring Client Events

| Recommended Metric | Calculation / Recording | Purpose |
| --- | --- | --- |
| `vault_lease_remaining_seconds` | Seconds to local safe deadline | Alert before the secret loses validity. |
| `vault_lease_renew_total{result}` | Count renew successes/failures | Detect Vault/network issues. |
| `vault_lease_rotation_total{result}` | Count rotations and generation adoption | Observe secret re-issuance cadence. |
| `vault_lease_detection_lag_seconds` | `max(0, t_detect - t_expire)` | Evaluate event lag relative to deadline. |
| `vault_lease_scheduler_lag_seconds` | Task execution time minus scheduled time | Separate JVM starvation from Vault API slowness. |
| `vault_credential_generation_age_seconds` | Time current generation has been in use | Spot stale credentials that haven't rotated. |
| `vault_dependency_auth_failure_total` | DB/TLS auth errors after renew/rotate | Cross-check true validity against backend. |
| `vault_lease_health` | AVAILABLE / DEGRADED / UNAVAILABLE | Drive readiness/alerting. |

Tag metrics and events by **role, engine, and event type**, avoiding tokens, passwords, full lease IDs, or dynamic usernames in labels. Those fields risk exposing secrets and causing high cardinality.

**Important:** when the scheduler dies or the network drops for an extended period, **no events may be emitted at all**. Relying on the **remaining time** metric and deadline checks on the request path transitions health even when events go silent.

### Measuring with an Example SLO

A team might define an experimental SLO: "P99 detection lag at most 5 seconds" on secrets with at least a 2-minute TTL, alongside "zero new requests issued credentials past the safe deadline." The SLO is system-defined, not part of Vault/Spring Vault's default contract. Measure `t_detect`, `t_stop`, and `t_ready`, not merely emitted event counts.

## 11. Practicing with Vault CLI in a Test Environment

The example assumes Vault has a **Database secrets engine** and a `report-read` role issuing test credentials. Never use production data, leases, or accounts.

```bash
# Each call issues a new dynamic credential.
# jq displays metadata only, never printing username/password.
vault read -format=json database/creds/report-read \
  | jq '{lease_duration, renewable, has_lease_id: (.lease_id != "")}'

# Use the real lease ID of the test credential, kept secure:
vault lease lookup "<DEMO_LEASE_ID>"
vault lease renew "<DEMO_LEASE_ID>"

# Only use on test leases and after finishing the exercise:
vault lease revoke "<DEMO_LEASE_ID>"
```

`vault read database/creds/...` can generate a new secret **on every call**, so never poll it continuously just to inspect state. To observe event behavior, let `SecretLeaseContainer` fetch the secret, record timestamps in listeners, and introduce faults/revocations under controlled tests.

Try a simple timeline:

```text
t0   Container receives secret (45-second TTL)
t1   Scheduler schedules renewal 15 seconds before deadline
t2   Block Vault traffic for 20 seconds (test environment only)
t3   Lease expires
t4   Restore network; listener observes expiration
t5   Container acquires new secret; app finishes swapping pool
```

Measure `t4-t3` and `t5-t3`, while confirming the application **stops issuing credentials ahead of the safe deadline** even when events are delayed.

## 12. Essential Test Scenarios

| Case | Trigger | What to Verify |
| --- | --- | --- |
| A — Normal renewal | Renewable lease, Vault healthy | `AfterSecretLeaseRenewedEvent`, credential not rotated unnecessarily. |
| B — Secret rotation | Rotating mode, lease non-renewable | `SecretLeaseRotatedEvent` fires and new generation/pool works. |
| C — Slow scheduler | Stall thread prior to renewal time | Event may lag; safe deadline blocks old credential. |
| D — Vault outage | Cut network before renewal | Error event emitted, degraded then unavailable past deadline. |
| E — Early expiry predicate | Mark early via `setExpiryPredicate` | Event does not prove Vault revoked at callback time. |
| F — External revocation | Admin revokes test lease | Credential may fail before TTL; detected via DB auth errors too. |
| G — Late listener registration | Add listener after `start()` | May miss created event; test registration order. |
| H — Blocking handler | Inject delay in listener (test only) | Scheduler lag increases; worker queue decoupling improves it. |
| I — Rotation race | Generation N finishes after N+1 | Older callback does not overwrite newer resource. |
| J — JDBC pool keeps old password | Receive rotated event without swapping pool | Never treat event alone as proof the pool changed. |
| K — Clock adjustment | Simulate wall-clock jump | Monotonic deadline stays stable within the same JVM. |
| L — Token renews while secret lease does not | Keep token alive, short DB TTL | DB credential expires independently of login token. |
| M — KV v2 has no lease | Read versioned KV entry | Do not expect expired events like Database credentials. |
| N — PKI | Issue short-lived test cert | Verify `notAfter` and reload SSL context outside lease events. |

**Unit tests:** simulate clock/scheduler and events; test AVAILABLE/DEGRADED/UNAVAILABLE transitions, deadlines, generation ordering, and retry budgets. Never use a mocked `SecretLeaseExpiredEvent` as proof the backend actually revoked anything.

**Integration tests:** use dev/Testcontainers Vault and a test Database with short TTLs; measure timelines, inject network faults, test revocation, and open real connections. Ensure test roles have narrow policies, log no credentials, and clean up test leases. Actual secret invalidation must be verified against the test backend, not merely asserted from Java events.

## 13. Common Pitfalls in Mental Models

1. **"Vault pushes lease-expired events to Java."** False: the container **observes** and can emit events late.
2. **"The expired callback fires at the exact millisecond the secret expires."** False: it may fire early per predicate or late due to scheduler/network delays.
3. **"No expired event yet means the secret is still usable."** False: you must also check deadlines and backend errors.
4. **"Successful renewal means a new username/password."** False: renewal typically preserves credentials and only extends the lease.
5. **"Rotated event automatically updates all connections."** False: you must build/update resources, verify, and atomically swap.
6. **"Renewing the Vault login token also renews database leases."** False: they are two separate lifecycles.
7. **"KV v2 entries carry renewable leases like databases."** False: KV v2 focuses on versions, metadata, and retention.
8. **"Old JDBC connections still work, so TTL doesn't matter."** False: there is no guarantee the secret will still be accepted for new connections.
9. **"Log the whole `SecretLeaseEvent` for debugging."** Unsafe because events may contain secret payloads or sensitive lease details.

## 14. Self-Check Questions

1. Why can `SecretLeaseExpiredEvent` fire **after** Vault's TTL expiration?
2. Explain the differences between `t_expire`, `t_detect`, `t_stop`, and `t_ready`. Which metric reflects how long the app actually kept using an expired credential?
3. When checking `instanceof`, why should `SecretLeaseRotatedEvent` be handled before `SecretLeaseCreatedEvent`?
4. Does `SecretLeaseErrorEvent` mean the secret has expired? What else must be cross-checked?
5. What are three common causes of scheduler lag on the JVM?
6. Why must a JDBC pool be swapped safely rather than just mutating a password field?
7. What is the difference between `setMinRenewal` and `setExpiryThreshold`? Why shouldn't you pick thresholds without checking real TTLs?
8. When the Vault login token remains renewable but the Database credential has expired, what must Spring Vault track?
9. Why shouldn't you rely on `SecretLeaseExpiredEvent` to detect that a KV v2 version was just deleted?
10. How should alerts fire when **no event arrives** yet the deadline is approaching?

**Key takeaway:** `SecretLeaseContainer` helps applications manage leases via renew/rotate and **client-emitted** events. Because Vault does not push expiration events, listeners can lag behind reality. Applications must combine TTLs, conservative deadlines, healthy schedulers, verified rotations, lag monitoring, and safeguards against using stale secrets.

## 15. References

- Spring Vault, [Credential Rotation / SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): container config, renew/rotate, events, and listeners.
- Spring Vault Javadoc, [SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): `setMinRenewal`, `setExpiryThreshold`, `setLeaseStrategy`, notes that events may arrive late.
- Spring Vault Javadoc, [Event package](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html): event classes and listener interfaces.
- Spring Vault Javadoc, [SecretLeaseExpiredEvent](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseExpiredEvent.html): client observation of expired or near-expiry leases.
- Spring Vault Javadoc, [LeaseAwareVaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html): property source updated with leases.
- Spring Cloud Vault, [Configuration properties — lifecycle](https://docs.spring.io/spring-cloud-vault/reference/appendix.html): `spring.cloud.vault.config.lifecycle`.
- HashiCorp Vault, [Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease TTL and lifecycle in Vault.
- HashiCorp Vault, [Lease API](https://developer.hashicorp.com/vault/api-docs/system/leases): renew/lookup/revoke leases.
