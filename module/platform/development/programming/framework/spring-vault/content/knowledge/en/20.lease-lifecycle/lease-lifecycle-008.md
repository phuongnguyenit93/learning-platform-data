# LeaseListener and Creation, Renewal, and Expiration Events

In **SPRING_VAULT**, a Java application uses `VaultTemplate`/`VaultOperations` to retrieve secrets from HashiCorp Vault. Certain secrets, especially **dynamic database credentials**, are issued by Vault with a **lease** and lifetime. As time passes, a lease can be **renewed**, **expired**, **revoked**, or the application must **rotate** (obtain a new credential set). If the client reads the secret once and caches it forever in a connection pool, subsequent requests may keep using invalidated credentials.

Spring Vault provides `SecretLeaseContainer` to track registered secrets, schedule renewals, and publish events to `LeaseListener`. This lesson belongs to the **Lease Lifecycle** chapter and focuses on the semantics and observed order of **creation, renewal, and expiration** events, while also explaining rotation, revocation, and related error events. Examples show how to handle credentials safely and run integration tests in Java applications; static KV secrets, Transit encryption, and PKI are mentioned to delineate lease scope accurately.

## 1. Distinguishing Tokens, Secrets, and Leases Before Registering Listeners

These objects have distinct lifecycles:

| Object | Typical Data | Managed By | Notes |
| --- | --- | --- | --- |
| **Vault token** | Token issued by Kubernetes/AppRole/cloud auth, with policies and TTL | `ClientAuthentication`, `SessionManager`, and Vault auth/token backend | Token may be alive yet lack permission on a path; expired or revoked tokens can affect dependent leases |
| **Leased secret** | Temporary DB username/password, temporary backend token | Vault secrets engine; tracked on Spring side via `SecretLeaseContainer` | Credential has its own `lease_id`, TTL, `renewable` flag, and revocation scope |
| **Static secret** | KV v2 holding config or API keys updated by ops | KV engine and application rotation processes | KV v2 has versions, but a single read **does not automatically create a dynamic lease** |
| **Transit encryption** | Encrypt/decrypt data through a Vault Transit key | Transit engine and Vault policies | Ciphertext is not a dynamic secret lease merely because the API succeeded |
| **PKI certificate** | X.509 certificate with `notBefore`/`notAfter` | PKI engine, certificate re-issuance/rotation processes | Certificate TTL and leases are not strictly equivalent; use dedicated certificate tooling when certs lack leases |

For example, when reading a dynamic secret at `database/creds/orders-readonly`, the Vault response may contain metadata like:

```json
{
  "request_id": "demo-request-id",
  "lease_id": "database/creds/orders-readonly/unique-lease",
  "renewable": true,
  "lease_duration": 900,
  "data": {
    "username": "v-orders-readonly-xxxx",
    "password": "<redacted>"
  }
}
```

This is an **illustrative** response, not real credentials. `lease_duration: 900` means Vault granted an initial TTL of roughly **900 seconds**; the TTL then counts down. `renewable: true` indicates the lease may be eligible for renewal, not that it can be renewed forever: max TTL, policies, token/session, and secrets engine state still apply.

Remember: **`LeaseListener` receives events for leases tracked by the client**, not a global notification system for every lease in Vault. Vault **does not push** expiration events to the application via listeners; `SecretLeaseContainer` computes timing and interacts with Vault to detect state. Thus, `SecretLeaseExpiredEvent` may arrive **after** the lease has actually expired.

## 2. SecretLeaseContainer and the Event Path

`SecretLeaseContainer` manages `RequestedSecret` registrations and leases attached to each secret. It uses `VaultOperations` to read secrets or invoke renew/revoke, and `TaskScheduler` to run timed tasks. The container participates in Spring lifecycle (`SmartLifecycle` in current versions), starting and stopping alongside `ApplicationContext`.

```mermaid
flowchart TD
    A[ApplicationContext] --> B[SecretLeaseContainer]
    C[VaultOperations / VaultTemplate] --> B
    D[TaskScheduler] --> B
    B --> E[RequestedSecret: path + mode]
    E --> F[Vault secret engine]
    F -->|Value + lease_id + TTL| B
    B --> G[LeaseListener]
    B --> H[LeaseErrorListener]
    G --> I[Credential consumer / connection pool / readiness]
    H --> J[Metrics / alerts / recovery mechanism]
```

General sequence:

1. **Registration**: create a `RequestedSecret` with a path and `renewable` or `rotating` mode, then attach listeners before the container starts.
2. **Startup**: the container requests secrets from Vault, records lease metadata, and emits creation events when data arrives.
3. **While valid**: the container schedules background checks and attempts lease renewal when appropriate; successful renewal emits a renewal event.
4. **When renewal fails or hits limits**: the container detects lease expiration; in rotating mode, it requests a new secret and emits a rotation event.
5. **On operation errors**: error callbacks receive failure details; the application decides readiness, retries, or disables dependent features.
6. **On stop**: the container halts scheduling and may revoke owned leases per its lifecycle contract and version.

Event callbacks may be dispatched on the **container startup thread** or a scheduler **background worker thread**. Therefore, listeners must avoid slow I/O, infinite sleeps, or heavy blocking work directly inside callbacks.

### Two `RequestedSecret` Modes

| Configuration | Meaning | After Lease Expires |
| --- | --- | --- |
| `requestRenewableSecret("database/creds/orders-readonly")` | Tracks leased secret and renews while eligible | Old secret is no longer considered valid; do not assume a new credential arrives automatically |
| `requestRotatingSecret("database/creds/orders-readonly")` | Renews lease while permitted, then fetches a **new** secret when rotation is due | Emits `SecretLeaseRotatedEvent` with new secret; consumer must swap in-use credentials |

In both modes, actual renewal or rotation depends on Vault, timing, and permissions of the active token. Registering the same `RequestedSecret` multiple times in the same container is treated as a single logical request; multiple listeners do not spawn duplicate independent schedules.

**Note on registration timing:** attach listeners **before** container `start()`; listeners added after startup may miss the initial creation event. With Spring IoC, register `RequestedSecret` and listeners directly in the container bean factory method before returning the bean to the context.

## 3. What Is `LeaseListener`?

Spring Vault's primary interface has the signature:

```java
package org.springframework.vault.core.lease.event;

@FunctionalInterface
public interface LeaseListener {
    void onLeaseEvent(SecretLeaseEvent leaseEvent);
}
```

`SecretLeaseEvent` is the base class carrying the **source** `RequestedSecret` and a `Lease` reference (some event types may not carry a lease). Listeners can filter by `event.getSource()` before classifying event types.

```java
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListener;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;

RequestedSecret requested = RequestedSecret.rotating("database/creds/orders-readonly");

LeaseListener listener = (SecretLeaseEvent event) -> {
    if (!requested.equals(event.getSource())) {
        return;
    }
    // Handle only events belonging to this requested secret.
};
```

`LeaseListenerAdapter` provides empty implementations for both `LeaseListener` and `LeaseErrorListener`, useful when overriding individual callbacks in a subclass. A lambda works for `LeaseListener` when handling normal events only.

Never casually log `event.toString()`: some events, notably `SecretLeaseCreatedEvent`, contain a `Map` holding usernames/passwords or sensitive data. For observability, log the **event type**, sanitized path, handling status, and correlation ID; avoid logging raw secrets or lease IDs unless strictly required.

## 4. Event Types and Exact Behaviors

| Spring Vault Event | When Emitted | Important Information | Recommended Handling |
| --- | --- | --- | --- |
| `SecretLeaseCreatedEvent` | Secret and lease metadata acquired | `getSource()`, `getLease()`, `getSecrets()` | Initialize consumer or apply first credential set |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | Updated lease | Update health/expiry metrics; **do not assume credential changed** |
| `SecretLeaseExpiredEvent` | Container **observes** lease expired | Old lease may be about to expire or already invalid | Mark old credential untrustworthy, manage dependencies and readiness |
| `SecretLeaseRotatedEvent` | Rotated to a new secret | **Subclass of `SecretLeaseCreatedEvent`**, holds new secret | Swap credential in consumer, establish new connections, retire old pool |
| `BeforeSecretLeaseRevocationEvent` | Before container triggers revoke | Lease about to be revoked | Prepare to stop using associated credential |
| `AfterSecretLeaseRevocationEvent` | After revoke succeeded | Lease revoked | Finalize cleanup/record status |
| `SecretNotFoundEvent` | Attempted read but secret not found | Corresponding `RequestedSecret` | Report missing secret, check mount/path/role; do not fake READY |
| `SecretLeaseErrorEvent` | Error reading, renewing, rotating, or revoking | Error details and requested secret | Handle via `LeaseErrorListener`, metrics/alerts/retries per policy |

### 4.1. Creation Event — `SecretLeaseCreatedEvent`

On initial fetch, the container receives Vault data and emits `SecretLeaseCreatedEvent`. The event provides `getSecrets()`, returning `Map<String, Object>`. For the database engine, common keys are `username` and `password`.

Safe consumer response:

- Validate that received data has **required fields and proper types**, avoiding NPEs or empty secrets.
- Feed credentials into the consumer in line with security policy; **never** log secrets.
- If credentials configure a JDBC connection pool, configure a new pool or controlled cutover process; a pool holding old connections may need replacement/recreation.
- Report the secret-dependent feature `READY` only after verifying the consumer actually works, not solely upon receiving the event.

`SecretLeaseRotatedEvent` **extends** `SecretLeaseCreatedEvent`, so in Java branching logic check `rotated` **before** `created` to avoid processing a rotation event twice or misclassifying it.

### 4.2. Renewal Event — `AfterSecretLeaseRenewedEvent`

`AfterSecretLeaseRenewedEvent` is emitted **after** Vault accepts a renewal. The lease remains valid under its updated TTL; consumers can generally keep the existing credential without resetting pools solely because a renew event fired.

```mermaid
sequenceDiagram
    participant S as TaskScheduler
    participant C as SecretLeaseContainer
    participant V as Vault
    participant L as LeaseListener
    S->>C: Renewal due
    C->>V: Renew lease_id
    alt Vault permits renewal
        V-->>C: New TTL/metadata
        C->>L: AfterSecretLeaseRenewedEvent
        L-->>L: Update state and metrics
    else Vault rejects / network error
        V-->>C: Error or lease ineligible
        C-->>L: Error/expired event per outcome
    end
```

A renewal event is a **lease event**, not a "new password issued" event. If the secrets engine has an independent rotation policy or the backend revoked the credential, do not rely solely on a recent renewal to conclude existing connections remain valid.

### 4.3. Expiration Event — `SecretLeaseExpiredEvent`

`SecretLeaseExpiredEvent` is a signal that the **client observed the lease has expired**, not a server message pushed precisely when TTL hits 0. The scheduler may be delayed by JVM pauses, network latency, queues, Pod throttling, or container threshold settings.

Appropriate reaction:

1. Mark the associated credential/secret as **no longer reliable** for new work.
2. Halt or isolate operations relying on the old credential if the feature strictly requires a valid lease.
3. In rotating mode, handle receiving the new credential; transition to `READY` only once the consumer applies it.
4. Perform controlled rollback/cleanup if needed, without assuming the server dropped every connection at the exact instant the event fired.
5. Emit bounded metrics/alerts and investigate if rotations fail repeatedly.

**Do not rely on expiry events alone to prevent using expired credentials.** Vault's TTL deadline can pass before the event fires. Design readiness and credential consumers around TTLs, failure detection, server rejections, and dedicated safety limits.

## 5. Java Code: Full Tracking of Creation, Renewal, Expiration, and Rotation

This example uses Spring Framework and Spring Vault core in a Java application. It creates a `SecretLeaseContainer`, registers a dynamic secret in **rotating** mode, and attaches callbacks for lifecycle events and errors. Spring manages the resulting bean's lifecycle.

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.AfterSecretLeaseRenewedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

@Configuration
public class LeaseEventsConfig {

    @Bean(name = "vaultLeaseScheduler")
    ThreadPoolTaskScheduler vaultLeaseScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lease-");
        return scheduler;
    }

    @Bean
    SecretLeaseContainer secretLeaseContainer(
            VaultOperations vaultOperations,
            @Qualifier("vaultLeaseScheduler") TaskScheduler scheduler,
            CredentialConsumer consumer) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vaultOperations, scheduler);

        RequestedSecret secret =
                container.requestRotatingSecret("database/creds/orders-readonly");

        // Register listeners BEFORE container starts.
        container.addLeaseListener(event -> {
            if (!secret.equals(event.getSource())) {
                return;
            }

            // Rotated is a subclass of Created: check it first.
            if (event instanceof SecretLeaseRotatedEvent rotated) {
                consumer.replace(rotated.getSecrets());
            } else if (event instanceof SecretLeaseCreatedEvent created) {
                consumer.replace(created.getSecrets());
            } else if (event instanceof AfterSecretLeaseRenewedEvent) {
                consumer.renewed();
            } else if (event instanceof SecretLeaseExpiredEvent) {
                consumer.expired();
            }
        });

        container.addErrorListener((event, exception) -> {
            if (secret.equals(event.getSource())) {
                // Do not log exception message/body if it may contain credentials.
                consumer.error(exception.getClass().getSimpleName());
            }
        });

        // Spring invokes init and start via bean lifecycle.
        return container;
    }

    public interface CredentialConsumer {
        void replace(Map<String, Object> secrets);
        void renewed();
        void expired();
        void error(String errorType);
    }
}
```

In this example, `CredentialConsumer` is an **application-defined contract** without an implementation yet; you must supply a concrete bean managing the connection pool or secret-backed resource. It must validate username/password, configure a new pool, verify connections before switching traffic, drain/close the old pool safely, and handle errors without exposing credentials. **Never** update a JDBC pool by mutating the password field and assuming existing connections will use the new password.

The code uses `SecretLeaseContainer(VaultOperations, TaskScheduler)`, `requestRotatingSecret(...)`, `addLeaseListener(...)`, and `addErrorListener(...)`. In an application using **Spring Cloud Vault**, an auto-configured `SecretLeaseContainer` may already exist. In that case, **reuse and attach listeners to the existing container** per framework mechanisms rather than creating a duplicate container managing the same lease.

### Callback Ordering and Thread Safety

- `SecretLeaseContainer` emits events on the thread invoking `start()` or background workers; callbacks may run **asynchronously with business HTTP requests**.
- Never maintain unsynchronized mutable state when sharing credential updates between listeners and services. Use atomic swap mechanisms so requests observe consistent credential versions.
- If pool replacement takes time, decouple it from the lease thread via a bounded queue/executor; preserve event ordering and drop stale updates if rotations arrive rapidly.
- If the consumer processes `SecretLeaseExpiredEvent` and shortly afterward receives `SecretLeaseRotatedEvent`, transition back to `READY` only after the new secret is applied and verified.
- Distinguish `SecretNotFoundEvent` from runtime exceptions; in both cases, prevent consumers from assuming the credential source is ready.

## 6. Timeline of a Dynamic Secret Lifecycle

Suppose Vault issues a database credential with a **15-minute** TTL, renewable, subject to a maximum lifetime limit. The container registers rotating mode, and the app uses JDBC pool `ordersReadOnlyPool`.

| Illustrative Milestone | Vault and Spring Vault | Event | What the Consumer Should Do |
| --- | --- | --- | --- |
| **10:00** | Read `database/creds/orders-readonly`, receive credential A/lease A | `SecretLeaseCreatedEvent` | Build pool A, verify connectivity, mark READY |
| **10:10** | Early renewal scheduled (hypothetical), Vault renews lease A | `AfterSecretLeaseRenewedEvent` | Record new TTL, keep pool A while credential remains valid |
| **10:25** | Vault rejects further renewal because lease reached limit | Potential error followed by expiration event | Stop relying unconditionally on credential A |
| **10:26** | Container detects lease A expired | `SecretLeaseExpiredEvent` | Mark component unready/prepare pool replacement |
| **10:27** | Container fetches credential B/lease B | `SecretLeaseRotatedEvent` | Build pool B, switch safely, retire pool A |
| **10:35** | Rolling Pod shutdown | Revocation callbacks may fire | Stop new work and release connections/resources |

All timestamps are illustrative only; real timing depends on TTL, expiry threshold, min renewal, scheduler latency, Vault responses, and policies. Never assume `ExpiredEvent` always arrives **before** `RotatedEvent` under all error conditions or versions; consumers must tolerate delayed callbacks, failures, or states arriving out of the "clean" table order.

## 7. Background Schedule and TTL Thresholds

Spring Vault computes renewal schedules from lease TTL and the `TaskScheduler` clock. Key parameters:

| Parameter | Meaning |
| --- | --- |
| `minRenewal` / `minRenewalSeconds` | Prevents excessive back-to-back renewal requests when leases have very short TTLs |
| `expiryThreshold` / `expiryThresholdSeconds` | Threshold checked to determine when a lease is nearing/at expiration for handling |
| `setExpiryPredicate(...)` | Allows customizing criteria for observing lease expiration where supported by API |
| `setLeaseStrategy(...)` | Customizes how lease renewal errors are handled |
| `TaskScheduler` | Time-based task executor; thread pool may lag or saturate |

Per Spring Vault **4.1.x** documentation, the documented defaults are **1 minute** for `expiryThreshold` and **10 seconds** for `minRenewal`. Defaults and API signatures can change across versions; verify against your resolved dependencies before tuning. Thresholds are not a promise that "Vault will fire an event at minute 14 sharp" on a 15-minute lease.

On very short leases (e.g., 30-second TTL), an `expiryThreshold` large relative to TTL can trigger rotation or expiry sooner than intended. Conversely, a tiny threshold risks renewing too close to expiry and missing the deadline due to network delays or GC pauses. Base configuration on secrets engine TTLs, Vault load, HA setup, and application SLA.

Avoid sharing `TaskScheduler` arbitrarily with unrelated slow/blocking tasks. A dedicated scheduler for Vault leases makes latency monitoring and shutdown cleaner. Retries should also use bounded backoff/jitter so dozens of replicas do not hammer Vault simultaneously during transient outages.

## 8. How Do Tokens and Secret Leases Interact?

`SecretLeaseContainer` uses `VaultOperations`, meaning requests to fetch, renew, or revoke secrets **require a valid Vault token**. Thus, two independent yet coupled lifecycles run together:

```mermaid
sequenceDiagram
    participant App as Workload
    participant Sess as SessionManager
    participant SLC as SecretLeaseContainer
    participant V as Vault
    App->>Sess: Login via Kubernetes/AppRole/cloud
    Sess->>V: Auth request
    V-->>Sess: Vault token (TTL + policy)
    SLC->>V: Read dynamic secret using token
    V-->>SLC: Credential + lease_id + TTL
    Note over SLC,V: Lease renewal runs on its own schedule
    Sess->>V: Renew token / re-login as needed
    alt Token still valid
        SLC->>V: Renew lease
        V-->>SLC: New lease TTL
    else Token expired/revoked
        V-->>SLC: Unable to renew or read secret
        SLC-->>App: Error / expired event depending on sequence
    end
```

When a Vault token reaches its TTL or is revoked, Vault may revoke leases tied to that session token. Successful token renewal **does not replace** individual lease renewals, and successful lease renewal **does not automatically renew** the Vault token.

Some Spring Vault versions provide authentication listeners to restart secret management after successful re-login, such as `getAuthenticationListener()`/`getAuthenticationErrorListener()` on the container. When using this mechanism, you must **register the listeners with the session manager** per your version's documentation; calling the getter alone does not wire the two lifecycles together. Do not spin up a second scheduler competing with `LifecycleAwareSessionManager`.

### Do KV, Transit, and PKI Need `LeaseListener`?

- **KV v2**: typically static versioned secrets; refreshing on updates requires an explicit change/reload mechanism. `SecretLeaseContainer` is not a universal notification bus for KV versions.
- **Transit**: encrypts/decrypts via Vault-hosted keys without issuing a dynamic secret lease per ciphertext; focus on Vault ACLs and token lifecycle.
- **PKI**: certificates have independent validity periods. Recent Spring Vault versions offer `CertificateContainer`/`CertificateListener` for certificate management; do not treat all PKI certificates as database-style `LeaseListener` targets.

These features belong to the Spring Vault ecosystem yet require **separate lifecycle owners**; routing everything through one listener risks conflating token renewal, lease renewal, and certificate rotation.

## 9. `SecretLeaseErrorEvent` and `LeaseErrorListener`

`LeaseListener` handles normal lease events. Errors from Vault interactions are handled specifically via `LeaseErrorListener`:

```java
import org.springframework.vault.core.lease.event.LeaseErrorListener;

LeaseErrorListener errors = (event, exception) -> {
    // Example exception classification only; never print credentials or raw bodies.
    String errorType = exception.getClass().getSimpleName();
    // metrics.increment(errorType);
    // readiness.markDegraded(event.getSource());
};

container.addErrorListener(errors);
```

`container` in the example is a configured `SecretLeaseContainer`. Register error listeners **before container start**. Inside the callback, check `event.getSource()` when sharing one container across multiple requested secrets; do not mark the entire application `DOWN` due to an error on an optional path.

| Observed Error | Possible Cause | Behavior |
| --- | --- | --- |
| `403 permission denied` on initial read | Vault token lacks `read` on path or wrong role | Fix Vault policy/auth role; do not retry infinitely |
| `403` on renew/revoke lease | Token missing required capability, token revoked, or ineligible lease | Check endpoint + TTL + Vault ACLs; may require a new credential |
| `404`/`SecretNotFoundEvent` | Secrets engine/path missing or dynamic role missing | Verify mount, path, and engine role state; do not assume a lease exists |
| Timeout/TLS/DNS/Vault `5xx` | Vault, network, or truststore issue | Budgeted retry/backoff; alert if prolonged; reflect dependency in readiness |
| Lease expired | Exceeded TTL/max TTL, renewal failed or disallowed | Stop using old credential; rotate secret if mode and backend permit |
| New secret received but pool still fails | Consumer didn't update or old connections not replaced | Inspect pool handover strategy and connection health without leaking secrets |

Note that `SecretLeaseErrorEvent` carries details about the error event; the `LeaseErrorListener` callback receives **both the event and the Exception**. Avoid logging raw `exception.getMessage()` if the HTTP client might embed sensitive payloads. Log error class, phase, sanitized mount/path, and correlation ID instead.

## 10. Handling Credential Replacement Without Losing Safety

Upon receiving `SecretLeaseCreatedEvent` or `SecretLeaseRotatedEvent` for a dynamic database credential, handle at least four responsibilities:

1. **Parse and validate**: verify `username` and `password` have expected types and non-empty values, and match the expected requested path.
2. **Prepare new consumer**: initialize the new datasource/pool or credential provider; bound connection count and verification timeouts.
3. **Hand off atomically**: route traffic to the new pool after verifying connectivity; give requests already holding the old pool a controlled drain/close path.
4. **Discard old state**: stop issuing credential A, close pool A, limit retention in memory, and report successful transition.

```mermaid
flowchart TD
    A[SecretLeaseCreated/RotatedEvent] --> B[Validate secrets]
    B -->|Invalid| E[Mark failure + alert]
    B -->|Valid| C[Build new pool/consumer]
    C --> D{Connection check succeeds?}
    D -->|No| E
    D -->|Yes| F[Atomically switch to new pool]
    F --> G[Drain/close old pool]
    G --> H[Mark feature READY]
```

**Do not** mutate the password on a config object and assume all open connections now use it: many JDBC connections remain authenticated with the old credential. With dynamic database credentials, new users or new connections can be rejected after lease expiry. If zero-downtime rotation is needed, design an overlap window and cutover conditions aligned with actual TTLs rather than waiting until an expiry event fires to begin preparing.

For sensitive credentials, avoid placing password-bearing `Map`s onto unbounded queues or distributed event buses. If offloading work to an executor, use bounded in-memory structures with restricted access, drop stale versions, and never serialize them to logs or traces.

## 11. Monitoring Events and Readiness

An application can report its JVM as **UP** while credentials have expired and database queries fail. Monitor these signals:

| Metric Group | Examples | Meaning |
| --- | --- | --- |
| **Lifecycle events** | `lease_created_total`, `lease_renewed_total`, `lease_expired_total`, `lease_rotated_total` | State transition rates; detects abnormal rotation churn |
| **Error events** | `lease_operation_failures_total{phase="renew"}` | Identifies Vault or config errors per operation |
| **Latency/schedule** | Elapsed time from scheduled renewal to completion | Detects scheduler congestion or slow networking |
| **Remaining TTL** | Aggregated remaining lifetime gauge | Early warning of impending credential invalidation |
| **Consumer readiness** | `db_pool_credential_ready` as 0/1 | Tracks whether the consumer actually applied the credential |
| **Session correlation** | Auth/re-login errors during secret renewal | Separates token issues from lease issues |

Metric names in the table are **application suggestions**, not default metrics emitted by Spring Vault.

Use **readiness** to stop accepting database-dependent traffic if no valid credential exists or the new pool fails. Do not tie liveness directly to Vault: a temporary Vault outage should not trigger cascading Pod restart loops. When only one feature relies on a dynamic credential, apply degraded state specifically to that feature.

Never place `lease_id`, username/password, full secret paths containing tenant IDs, or tokens into high-cardinality metric labels; stick to controlled labels like logical service, engine type, event type, and outcome.

## 12. Testing `LeaseListener` and the Lease Lifecycle

Two levels of testing are valuable: **unit tests** for event-handling logic and **integration tests** for the real path from Vault to listeners. No need to wait for production TTLs; use test auth roles/lease settings with short TTLs in an isolated Vault.

| Scenario | Test Environment Setup | What to Verify |
| --- | --- | --- |
| Secret created | Set up test DB secrets engine and register path | `SecretLeaseCreatedEvent` arrives; consumer gets data without logging secrets |
| Renewal succeeds | Short-TTL renewable test lease | `AfterSecretLeaseRenewedEvent` fires after renew; credentials not unnecessarily rotated |
| Lease expires | Configure short TTL/max TTL or controlled expiry | `SecretLeaseExpiredEvent` fires when observed; consumer stops using old credentials |
| Rotation | `requestRotatingSecret` with backend issuing new creds | `SecretLeaseRotatedEvent` fires; consumer swaps pool and closes old pool |
| 403 on read | Test policy missing `read` capability | `LeaseErrorListener` receives error; status not READY, no token leaked |
| Vault disconnected | Test proxy drops network during renewal | Error/backoff observed, no infinite retries; recovers per policy |
| Missing path | Register non-existent path | `SecretNotFoundEvent` or matching error per real response |
| JWT/token invalidated | Revoke test token prior to renewal | Session error identified; auth/re-login not confused with JDBC failure |
| Late callback | Keep scheduler busy or simulate clock/latency | App does not rely solely on event to block expired credentials |
| Shutdown/revocation | Close Spring context with active test lease | Background tasks stop; cleanup/revoke matches ownership, no secrets leaked |

### Unit Testing Event Classification

For a pure listener, you can construct `RequestedSecret` and events to verify branching. Example for an application-implemented handler class:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.domain.Lease;

// Assumes LeaseEventClassifier is implemented by the application.
class LeaseEventClassifierTest {

    @Test
    void expiredEventMustBeClassifiedAsExpired() {
        RequestedSecret request =
            RequestedSecret.rotating("database/creds/orders-readonly");

        // Build Lease fixture per the Spring Vault version's factory/constructor.
        Lease lease = testLeaseFixture();

        SecretLeaseEvent event = new SecretLeaseExpiredEvent(request, lease);
        assertEquals("EXPIRED", LeaseEventClassifier.classify(event));
    }
}
```

This is a **test sketch**: `testLeaseFixture()` and `LeaseEventClassifier` are supplied by your test fixture/application and must be adapted to your Spring Vault version before running. It verifies classification logic in your own code, **not** an integration test proving the scheduler, Vault renewal, and event dispatch actually work.

For integration tests, reserve the dev Vault admin token strictly for fixture setup; run the application under a least-privilege token/auth role with only the required capabilities. Never connect to production databases or use real secrets. Expiry tests need generous deadlines and scheduler tolerance; never assert an event fires at the exact millisecond a TTL expires.

## 13. Design Mistakes to Avoid

1. **Reading a secret with `VaultTemplate.read(...)` and assuming it auto-registers a lease.** You must use `RequestedSecret`/container registration or the corresponding abstraction.
2. **Registering listeners too late.** May miss the initial `SecretLeaseCreatedEvent` because the container already started.
3. **Confusing `AfterSecretLeaseRenewedEvent` with rotation.** Extending lease TTL does not mean username/password changed.
4. **Waiting for `SecretLeaseExpiredEvent` before stopping use of a secret.** The event can arrive after actual TTL expiry.
5. **Handling `SecretLeaseRotatedEvent` as another created event and running logic twice.** Since rotated subclasses created, check rotated first.
6. **Omitting `LeaseErrorListener`.** Listening only for success silently drops critical read/renew/revoke/rotate errors.
7. **Keeping credentials in pools forever.** Existing connections may hold stale credentials and fail after rotation.
8. **Logging `event.getSecrets()` or full exceptions.** Exposes usernames/passwords, tokens, or sensitive payloads.
9. **Running duplicate containers on the same lease without clear ownership.** Two components competing to renew/revoke complicate incident response.
10. **Using `LeaseListener` to manage every secret type.** Static KV, Transit keys, and PKI certificates have distinct lifecycles and abstractions.

## 14. Self-Check Questions

**Q1.** If Vault returns dynamic database credentials with a 15-minute TTL and the app reads them once via `VaultTemplate` and caches them permanently, what can go wrong?  
**Answer:** Credentials can expire or be revoked while the app keeps running. You must implement lease renewal/rotation and consumer updates.

**Q2.** What does `AfterSecretLeaseRenewedEvent` prove?  
**Answer:** That the associated lease was successfully renewed by Vault; it does **not** prove a new username/password was issued.

**Q3.** Why can `SecretLeaseExpiredEvent` arrive late?  
**Answer:** The client must observe TTL or query Vault; Vault does not push events, and the scheduler can lag.

**Q4.** When classifying events, why must `SecretLeaseRotatedEvent` be checked before `SecretLeaseCreatedEvent`?  
**Answer:** Rotated is a subclass of Created, so checking Created first would match Rotated events too.

**Q5.** Why is a separate `LeaseErrorListener` needed?  
**Answer:** Read, renew, revoke, or rotate failures invoke `onLeaseError(event, exception)`, providing error context distinct from success events.

**Q6.** Is a successfully renewed Vault token enough to guarantee database credentials still work?  
**Answer:** No. Tokens and leases have separate TTLs/limits; credentials need renewal or rotation, and consumers must apply updates.

**Q7.** If a Pod terminates abruptly while a lease is active, are Java callbacks guaranteed to run?  
**Answer:** No. TTLs, Vault revocation, least-privilege scopes, and clear ownership must maintain safety even if the process dies.

`LeaseListener` bridges the gap between **lifecycle events observed by `SecretLeaseContainer`** and **actual application behavior**. By accurately distinguishing creation, renewal, expiration, rotation, and error events, a Spring Vault application can update database credentials safely, maintain availability, and respond cleanly to TTL or token changes without relying on callbacks firing at an idealized instant.

### References

- [Spring Vault Reference – Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault API – SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault API – LeaseListener](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/LeaseListener.html)
- [Spring Vault API – Lease Events](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [Spring Vault API – RequestedSecret](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html)
