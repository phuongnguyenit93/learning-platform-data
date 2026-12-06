# Handling Secrets Nearing Expiration During Disconnection

## 1. Context: Vault Disconnects Right Before Renewal

A Java/Spring Boot application uses Spring Vault to obtain dynamic usernames/passwords from the HashiCorp Vault Database secrets engine, then wires those credentials into a connection pool. Vault returns a lease with a 10-minute TTL. At minute 7, network connectivity to Vault drops; renewal fails. Existing open DB connections may keep running for a while, while new connections may succeed or fail depending on credential state and how the database handles sessions.

This situation requires an explicit decision: **how long may the application keep starting new work with the current secret, and how will it recover when it cannot confirm the secret is still valid?** Continuous retries alone cannot answer that question.

In the **SPRING_VAULT** module, `VaultTemplate`/`VaultOperations` provides communication with Vault; workload authentication, ACL policies, token lifecycles, and lease lifecycles govern access. KV secrets, Transit encryption, and PKI each have distinct lifecycles, so do not apply one caching policy across every secret type.

Lesson objectives:

1. Distinguish Vault token TTL, dynamic secret lease TTL, KV secrets, and X.509 certificate lifetimes.
2. Compute when to renew, safety thresholds for rejecting new work, and per-operation time budgets.
3. Design fail-closed behavior, graceful degradation, retry/backoff, readiness, and post-outage recovery.
4. Apply `LifecycleAwareSessionManager`, `SecretLeaseContainer`, and Spring Vault renewal/expiry events.
5. Test secrets nearing expiry during a Vault disconnection without leaking credentials.

**Principle:** disconnection does not freeze or extend TTLs. An expired or revoked credential must never be treated as valid merely because a copy remains in the JVM or the backend still accepts old connections.

## 2. "Expiration" Differs by Secret Type

| Data | What Expires | Renew or Replace? | When Vault Is Unreachable |
| --- | --- | --- | --- |
| Dynamic DB credential | Lease TTL; can be revoked early. | Renew if renewable and backend permits; otherwise issue new credentials. | Cannot confirm renewal; gate new work by remaining time, then stop using it. |
| Dynamic cloud credential | Vault lease and possibly separate cloud-side expiration. | Depends on backend, permissions, and issuance mechanism. | Consider cloud-side expiry too; do not treat Vault counters as an absolute guarantee. |
| Vault client token | Token TTL, max TTL/period, and revocation status. | Renew or re-login per auth method and session manager. | Cannot renew/re-login; Vault requests may fail, and leases tied to the token may also be revoked. |
| KV v1/v2 static secret | Secret stored in KV, normally without a per-read dynamic lease. | Write a new version or update values per policy. | Cached value may be used only if policy permits; unaware of out-of-band updates/revocations in Vault. |
| Transit key | Keys managed inside Vault; operations execute on Vault. | Rotate key versions operationally, not via data lease renewal. | Cannot execute new encrypt/decrypt operations while Vault is unreachable. |
| PKI leaf certificate | `NotBefore`/`NotAfter`, revocation status, and CA trust. | Issue a new certificate or sign a new CSR. | Existing cert remains X.509-valid until expiry, yet `NotAfter` cannot be extended via token renewal. |
| AppRole SecretID | `secret_id_ttl`, usage count, CIDR, revocation status. | Provision a new SecretID when needed. | Never bypass auth; bootstrap may have to wait for re-provisioning. |

HashiCorp Vault issues leases for dynamic secrets and service tokens; static KV data **does not issue dynamic leases**, even though some API responses display a `lease_duration` field. Remaining lease TTL is useful information, yet **never rules out early revocation** by an operator, policy, or parent token revocation/expiry.

### 2.1. Multiple Clocks Can Run Simultaneously

For example, at 10:00 the app receives a DB credential with a 10-minute lease TTL while its Vault token has 8 minutes left. Token expiration can cause Vault to revoke leases created under that token; therefore, never assume the credential is safe until 10:10 from the lease TTL alone.

PKI certificates differ: a signed leaf certificate has an explicit `NotAfter`, unaffected by renewing a Vault token or lease. Peers may accept the certificate until `NotAfter`, subject to CA trust, hostname, EKU, and revocation checks. If Vault is unreachable for re-issuance, mTLS clients need a plan prepared ahead of expiration.

## 3. Timeline When Renewal Fails

Example dynamic DB lease with a 600-second TTL:

~~~text
10:00  Receive credential A, lease-A TTL 10 minutes
  │
10:06  Enter renewal / rotation preparation window
  │
10:07  Network to Vault drops; renewal receives no confirmed response
  │      Bounded retries + alert
  │
10:09  ~60 seconds remaining; stop accepting long-running DB tasks
  │
10:10  Lease expiration mark if unrenewed
  │      Block all new tasks depending on credential A
  │
10:11  Vault returns
         Re-auth/rotate or renew if still valid in Vault
         Build new pool, verify backend, restore readiness
~~~

Renewal timestamps are illustrative; Spring Vault schedules based on TTL, expiry thresholds, and scheduler clocks. The operational goal is to **renew or issue replacement credentials early enough** to absorb network blips, connection testing, and pool/SDK cutovers.

Upon lease expiry, Vault attempts to revoke the secret. If Vault is impaired or the backend fails to revoke, the credential might not be disabled immediately; temporary login acceptance **does not authorize the application to keep using it past expiry**.

### 3.1. Remaining Time and Operation Budget

Define:

- `T_exp`: expiration timestamp **estimated from the last confirmed response**.
- `W`: preferred pre-expiry renewal/rotation window.
- `M`: safety margin covering clock skew, scheduling jitter, network latency, and estimation error.
- `B`: operation budget, the maximum duration a new task needs to hold the credential.

Accept a new task only when:

~~~text
now + B + M < T_exp
~~~

When `now + W >= T_exp`, transition to **RENEW_SOON**. When `now + B + M >= T_exp`, transition to **REJECT_NEW_WORK** for operations depending on that secret. These thresholds are application policies, not permission from Vault to keep using an expired secret.

A `vault lease renew -increment=...` request only asks for a desired TTL; Vault/backends may cap or reject it. **Update the deadline only after receiving a successful renewal response confirming the new TTL.** If the client times out, never add the increment locally, even though the server might have processed it.

## 4. Fail-Closed vs. Graceful Degradation Decisions

| Context | Can Continue? | Constraints |
| --- | --- | --- |
| Endpoint serving public data from cache | Possibly, if Vault/DB are unneeded and cache is valid. | Never let public caches mask failures in private data access. |
| KV holding low-sensitivity config | Can use latest snapshot within staleness policy. | KV has no way to confirm newer versions during an outage. |
| Vendor API key in KV | Bounded use if business approves. | Vendor may have revoked the key; watch 401/403s and cache age. |
| DB credential lease > `B + M` remaining | Can serve tasks fitting the budget. | Must still handle early revocation and backend auth errors. |
| DB credential near or past expiry | Do not start new tasks using that credential. | Never extend lifetime via arbitrary local grace periods. |
| Expired Vault token | Do not call Vault with that token. | Wait for workload-identity re-login once connectivity returns. |
| PKI certificate near `NotAfter` | Do not open new TLS connections without safe margin. | Re-issue and reload new certificate before resuming traffic. |
| Transit encrypt/decrypt executed on Vault | Cannot process offline under the same key boundary. | Never write unencrypted sensitive plaintext to unauthorized queues. |

**Fail closed** suits operations requiring live tokens/secrets and strict security policies. **Graceful degradation** means continuing functionality that does not require Vault, shedding load, or temporarily rejecting credential-dependent paths. Never treat "degraded" as an excuse to over-privilege policies, keep expired tokens, or disable TLS verification.

For example, `GET /catalog` serving public cache can stay up, while `POST /orders` must pause if DB credentials lack safe remaining lifetime, and `POST /payments` requiring Transit can return temporary 503 while Vault is disconnected.

## 5. Credential Manager Architecture in a Spring Application

~~~mermaid
flowchart TD
 A["Workload authentication"] --> B["Spring Vault SessionManager"]
 B --> C["Vault server"]
 C --> D["Lease / PKI / KV credential source"]
 D --> E["Credential generation + expiry metadata"]
 E --> F{"Validity gate"}
 F -->|Sufficient time| G["DB pool / SDK / TLS client"]
 F -->|Nearing expiry| H["Shed load + request refresh"]
 F -->|Insufficient| I["Block credential-dependent tasks"]
 J["Scheduler + lease events"] --> D
 K["Readiness and metrics"] --> F
~~~

Components that must coordinate:

1. **Credential source** acquires/refreshes secrets from Vault, collecting lease metadata or certificate expirations.
2. **Validity gate** evaluates confirmed expiration alongside operation budget and safety margin.
3. **Consumer adapter** installs credentials into real connection pools, SDKs, or `SSLContext` instances.
4. **Rotation coordinator** fetches new credentials, validates them, and switches traffic to the new consumer.
5. **Readiness/monitoring** reports which application capabilities can serve requests without exposing secrets.

A newly fetched credential from Vault **is not automatically in use by clients**. HikariCP may still hold old connections, an SDK may retain constructor keys, or a TLS client may hold an old `SSLContext`. Healthy status must be declared only after verifying the **active consumer credential generation**.

### 5.1. Store Metadata, Never Log Secrets

| Metadata | Purpose |
| --- | --- |
| `lastSuccessfulRenewAt` | Distinguishes a confirmed renewal from a mere attempt. |
| `estimatedExpiry` | Local expiration boundary for early rejection. |
| `renewable` | Whether renewal may be attempted or rotation is required. |
| `credentialGeneration` | Non-sensitive internal ID tracking the active generation. |
| `activeConsumerGeneration` | Generation currently serving traffic in DB pool/SDK/TLS. |
| `lastErrorCategory` | Network, 403, invalid lease, timeout, backend auth failure. |
| `refreshInProgress` | Prevents concurrent threads from stampeding on recovery. |

You can use a monotonic clock to measure elapsed time within a process; if using `Clock.instant()`, apply a safety margin and handle clock skew/NTP jumps. Even with an accurate clock, local deadlines cannot detect every early Vault revocation.

## 6. Java Code: Decision Gate Based on Confirmed TTL

This example tracks **expiration** without holding plaintext credentials. It injects `Clock` for deterministic boundary testing.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class CredentialValidityGate {

    public enum Decision {
        AVAILABLE, RENEW_SOON, REJECT_NEW_WORK
    }

    private record Snapshot(Instant estimatedExpiry, String generation) {}

    private final Clock clock;
    private final Duration renewalWindow;
    private final Duration safetyMargin;
    private final AtomicReference<Snapshot> latest = new AtomicReference<>();

    public CredentialValidityGate(
            Clock clock, Duration renewalWindow, Duration safetyMargin) {
        this.clock = Objects.requireNonNull(clock);
        this.renewalWindow = Objects.requireNonNull(renewalWindow);
        this.safetyMargin = Objects.requireNonNull(safetyMargin);
        if (renewalWindow.isNegative() || safetyMargin.isNegative()) {
            throw new IllegalArgumentException("Durations must be >= 0");
        }
    }

    /** Call after a successful create/renew response from Vault. */
    public void confirmFromVault(Duration ttl, String generation) {
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            latest.set(null);
            return;
        }
        latest.set(new Snapshot(clock.instant().plus(ttl), generation));
    }

    public Decision decide(Duration operationBudget) {
        if (operationBudget.isNegative()) {
            throw new IllegalArgumentException("Budget cannot be negative");
        }
        Snapshot snapshot = latest.get();
        if (snapshot == null) {
            return Decision.REJECT_NEW_WORK;
        }

        Instant now = clock.instant();
        Instant usableUntil =
                snapshot.estimatedExpiry().minus(safetyMargin);

        if (!now.plus(operationBudget).isBefore(usableUntil)) {
            return Decision.REJECT_NEW_WORK;
        }

        if (!now.plus(renewalWindow).isBefore(usableUntil)) {
            return Decision.RENEW_SOON;
        }

        return Decision.AVAILABLE;
    }

    public void invalidateAfterConfirmedRevocation() {
        latest.set(null);
    }
}
~~~

Illustrative usage:

~~~java
CredentialValidityGate gate = new CredentialValidityGate(
        Clock.systemUTC(),
        Duration.ofMinutes(2),
        Duration.ofSeconds(30));

// Only after Vault confirms creating/renewing a 600-second lease TTL:
gate.confirmFromVault(Duration.ofSeconds(600), "db-gen-7");

var decision = gate.decide(Duration.ofSeconds(20));

if (decision == CredentialValidityGate.Decision.REJECT_NEW_WORK) {
    throw new IllegalStateException(
            "Insufficient safe time remaining for DB-dependent request");
}

if (decision == CredentialValidityGate.Decision.RENEW_SOON) {
    // Trigger background refresh via coordinator;
    // never perform blocking Vault calls on a WebFlux event loop.
}

// Proceed using the DB pool bound to db-gen-7.
~~~

**Limitations of this example:** the gate enforces a *conservative decision based on observed TTL*, not proof that Vault/DB has not revoked the credential. The backend can reject at any time, so you must still handle permission/expired errors from the target system. On renewal failure or timeout, **never call `confirmFromVault`**. When cutting over from credential A to B, confirm the new generation only after pool/client B is ready and verified.

If caching or persisting deadlines across restarts, never reuse clock calculations from an earlier process; rebuild state from trusted sources and gate startup/readiness.

## 7. How Does Spring Vault Manage Tokens and Leases?

Spring Vault components have distinct responsibilities:

- `LifecycleAwareSessionManager` manages login token lifecycles and can auto-renew and re-login based on auth method, renewability, TTL, max TTL, and configuration.
- `SimpleSessionManager` is a basic session mechanism that does not automatically renew/revoke tokens like the lifecycle-aware manager.
- `SecretLeaseContainer` manages leased secrets, renewing leases or rotating secrets per registrations and emitting events to listeners.
- `SessionLeaseContainer` coordinates token sessions and leases in certain configurations.
- Spring Cloud Vault can auto-configure these components for property sources/secret lifecycles; verify your version and avoid duplicate management.

**Tokens and secret leases are not the same object.** Token expiration or revocation can cause Vault to revoke secret leases issued under that token. During an outage, failing to renew the token can also break secret renewal even when the secret lease still has TTL remaining.

A `LoginToken` can carry TTL/renewability metadata, whereas `TokenAuthentication` using an externally supplied token behaves differently. Never mitigate expiry risks with long-lived root tokens, wildcard roles, or disabled TTL checks.

### 7.1. Lease Events Are Not Push Notifications from Vault

`SecretLeaseContainer` schedules renewals/rotations on timers; Vault does not push a direct event to every Java process the instant a lease expires. Schedulers can lag due to JVM pauses, clock skew, CPU contention, or networking. Thus `SecretLeaseExpiredEvent` can arrive **after** actual expiration in Vault.

Combine lease events with the validity gate and backend auth errors. Never rely solely on "haven't received an expired event yet" to admit new requests.

## 8. `SecretLeaseContainer`: Listening to Renewals, Rotations, and Errors

Trimmed Spring Vault API example illustrating event handling:

~~~java
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

public class LeaseCoordinatorExample {

    public SecretLeaseContainer configure(
            VaultOperations vault, TaskScheduler scheduler) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, scheduler);

        RequestedSecret requested =
                container.requestRotatingSecret(
                        "database/creds/orders-readonly");

        LeaseListenerAdapter listener = new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }
                if (event instanceof SecretLeaseCreatedEvent) {
                    // New secret arrived: build new pool, test, then switch traffic.
                }
                if (event instanceof SecretLeaseExpiredEvent) {
                    // Reject new tasks depending on expired credentials.
                }
            }

            @Override
            public void onLeaseError(
                    SecretLeaseEvent event, Exception error) {
                // Report degraded/metric; do not assume renewal succeeded.
                // Never log passwords or Vault tokens.
            }
        };

        container.addLeaseListener(listener);
        container.addErrorListener(listener);

        container.afterPropertiesSet();
        container.start();
        return container;
    }
}
~~~

This example is **incomplete regarding bean lifecycle**, pool updates, and cleanup. In production, use Spring/Cloud Vault-managed container lifecycles, shut down/destroy cleanly, and avoid creating two containers accidentally requesting/rotating the same secret path. Register listeners **before** starting the container so initial events are not missed.

| Event | Meaning |
| --- | --- |
| `SecretLeaseCreatedEvent` | Secret/lease created; prepare consumer. |
| `AfterSecretLeaseRenewedEvent` | Vault confirmed renewal; update deadline from new TTL. |
| `SecretLeaseRotatedEvent` | New credential arrived; switch consumer generation. |
| `SecretLeaseExpiredEvent` | App detected lease expiration; stop usage and clean up. |
| `SecretLeaseErrorEvent`, `LeaseErrorListener` | Vault returned an error or I/O failed; classify, alert, never extend local TTL. |
| `SecretNotFoundEvent` | Secret path returned no result; check role/mount/policy. |

`SecretLeaseContainer` configures an expiry threshold and minimum renewal time; exact scheduling depends on version. They coordinate **when Vault is called**, not per-operation safety budgets.

### 8.1. Retain-on-Error Does Not Mean "Still Valid"

Spring Cloud Vault provides renewal error-handling strategies such as `DropOnError`, `RetainOnError`, and `RetainOnIoError` in supported versions. Retain modes keep previously loaded secrets in the property source on I/O errors so the application does not immediately lose properties.

**Retaining values in a property source does not renew the lease in Vault.** If dynamic credentials exceeded TTL or the backend rejects them, stop using them for new operations. Choose strategies based on secret semantics and availability policy, paired with separate validity gates and readiness checks.

## 9. Renew and Rotate Are Two Distinct Behaviors

**Renew:** Vault extends the lease of the same credential. Check `renewable` and actual returned TTL; never assume requested increments were granted.

**Rotate:** Requests a brand-new credential from the role, potentially creating a new lease. Update the real consumer instead of swapping only a cached copy.

~~~text
Pool-A using credential-A, lease-A has time left
    │
    ├── renew(A) succeeds
    │       → keep Pool-A, update T_exp from new TTL
    │
    └── renew impossible / new credential needed
            → Vault reconnects and issues credential-B
            → build Pool-B, verify connectivity using B
            → atomically switch new traffic to Pool-B
            → drain Pool-A, revoke/clean up lease-A
~~~

With HikariCP or other pools, merely changing `username`/`password` in config may not update open connections. You may need to build a new pool or use library-supported soft eviction/refresh, tested under load and active transactions.

Backends may let existing sessions run even after new logins with the credential fail. Never exploit that gap as a "workaround" for lease expiry; bound connection max lifetime and close resources properly.

When Vault recovers **after a lease has expired**, request fresh credentials and verify backend connectivity before reopening traffic. Never assign a new TTL to credential A simply because network connectivity returned.

## 10. Bounded Retries and Circuit Breakers

| Failure Type | Recommended Handling |
| --- | --- |
| Timeout, network reset, transient DNS | Retry with exponential backoff + jitter, bounded by deadline and max attempts. |
| Vault 429 / quota | Respect load-shedding signals/`Retry-After` when present; avoid request storms. |
| Vault 5xx / HA endpoint temporarily down | Retry or fail over per verified Vault HA configuration. |
| Vault 403 | Check token/role/policy/namespace; do not spam rejected requests. |
| Vault 400 invalid/nonrenewable lease | Stop futile renewals; trigger rotation/re-auth per workflow. |
| Vault 404 wrong mount/role/path | Fix provisioning/config; do not treat as a random outage. |
| DB reports invalid login/password | Do not trust local TTL; degrade and investigate revocation/rotation. |
| Credential issued but pool swap fails | Stay degraded; do not report cutover to the new generation. |

Requesting dynamic credentials **has side effects**: on timeout, the server may have issued a credential/lease even though the client saw no response. Retrying can mint extra secrets. Cap concurrency, clean up leases when IDs are known, and prevent replicas from creating a credential stampede when Vault recovers.

Circuit breakers protect thread pools, yet cannot replace a validity gate. An open breaker does not automatically expire valid cached secrets; conversely, closing the breaker does not make expired secrets valid again.

### 10.1. In-Flight Tasks

Near expiry, restrict **new tasks** so enough time remains within `B + M`. For in-flight tasks, enforce timeouts per policy and abort promptly when the backend reports invalid credentials. Never retry side-effecting business transactions blindly; for order/payment endpoints, enforce idempotency mechanisms in case the backend finished while the client timed out.

## 11. Readiness, Liveness, and Monitoring

- **Liveness:** is the JVM/process still healthy and capable of self-recovery? Do not crash-loop pods just because Vault is temporarily unreachable.
- **Readiness:** are credential-dependent features ready to accept requests with enough safe margin?
- **Dependency status:** is Vault connectivity/auth/renewal healthy or degraded?

Example readiness rule for a service that requires DB connectivity to function:

~~~text
ready =
  credential_present
  AND enough_confirmed_time_for_expected_operation
  AND active_pool_generation_matches_confirmed_credential
  AND backend_validation_succeeds
~~~

A multi-capability app may keep serving non-DB endpoints during a Vault disconnect, yet must never report healthy readiness just because Actuator returns 200 while every core business request needs the DB and fails.

Useful metrics:

| Metric | Explanation |
| --- | --- |
| `secret_remaining_seconds` | Estimated seconds until expiry by secret type. |
| `vault_renew_success_age_seconds` | Time since last confirmed renewal response. |
| `vault_renew_failures_total` | Failures grouped by I/O, 403, invalid lease, timeout, quota. |
| `credential_generation_mismatch` | Provider updated while pool/SDK has not switched yet. |
| `db_new_connection_auth_failures` | DB rejecting new or old credentials. |
| `vault_reauth_failures` | Workload failing to obtain a new Vault token. |
| `certificate_seconds_until_not_after` | Remaining lifetime of the active TLS certificate. |
| `readiness_degraded_duration_seconds` | Duration the application operated in degraded mode. |

Never place tokens, passwords, full `lease_id`s, keys, CSRs/private keys, plaintext, or sensitive ciphertext in metric labels, logs, traces, or exceptions. Record only error categories, allowlisted endpoint templates, latency, and correlation IDs.

## 12. Outage Runbook When Secrets Are Near Expiry

~~~text
Alert: renewal failed / secret remaining < renewal window
  │
  ├── 1. Verify whether failure is network/TLS/HA or ACL/token.
  ├── 2. Identify secret type, T_exp, token TTL, and early-revocation risk.
  ├── 3. Compare now + operationBudget + safetyMargin against T_exp.
  ├── 4. Shed load or reject new credential-dependent requests once unsafe.
  ├── 5. Preserve liveness, update readiness/degraded state, alert appropriately.
  ├── 6. When Vault recovers: re-auth/renew if eligible, or rotate.
  ├── 7. Swap pool/SDK/SSLContext and verify real backend connectivity.
  └── 8. Restore traffic, clean up old secrets, and conduct post-incident review.
~~~

Never disable TLS validation, put root tokens into containers, skip lease checks, broaden wildcard policies, keep using expired secrets via "grace periods", or log secrets. Extending TTLs to accommodate long jobs is a pre-approved operational/security decision, never an ad-hoc mid-incident hack.

## 13. Integration Testing and Time-Based Tests

Use an isolated test Vault, a test database, and a network proxy like Toxiproxy to sever **app → Vault** connectivity. Never force credentials to expire in production for testing.

| Scenario | Expectation |
| --- | --- |
| Vault healthy, lease renewable | Renews before expiry; receives new TTL and updates deadline. |
| Vault disconnects with plenty of lease time left | Bounded retries; sufficiently short tasks may continue per policy. |
| Vault disconnects with less than `B + M` remaining | Rejects new credential-dependent requests; readiness degrades. |
| Renewal request times out | Never extends local lease expiry. |
| Vault token expires during outage | Does not assume credentials remain valid; re-logins only after connectivity returns. |
| Vault recovers before expiry | Verifies renewal is still permitted; updates TTL only upon successful response. |
| Vault recovers after expiry | Acquires new credentials, swaps pools, never reuses expired secrets. |
| Credential revoked early | Backend rejects despite remaining local TTL; invalidates/degrades. |
| KV static secret during outage | Uses cache only per explicit policy; never renews like a dynamic lease. |
| PKI certificate nearing expiry | Never opens new TLS connections with an expired cert; re-issues and reloads. |
| Multiple replicas refreshing together | Backoff/jitter and rate limits prevent request storms. |
| Consumer not yet switched to new credential | Readiness does not report healthy merely because the provider fetched it. |

### 13.1. Unit Testing the Validity Gate with `Clock`

Never use long `Thread.sleep` calls to test TTL thresholds. Inject a controllable `Clock`; example for initial state:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Clock testClock = Clock.fixed(
        Instant.parse("2026-01-01T10:00:00Z"),
        ZoneOffset.UTC);

CredentialValidityGate gate = new CredentialValidityGate(
        testClock,
        Duration.ofMinutes(2),
        Duration.ofSeconds(30));

gate.confirmFromVault(Duration.ofMinutes(10), "db-gen-1");

assertEquals(
        CredentialValidityGate.Decision.AVAILABLE,
        gate.decide(Duration.ofSeconds(20)));
~~~

To test time advancing after confirmation, use a mutable `Clock` and probe right before and after the `T_exp - B - M` boundary. `Clock.fixed` in the snippet proves only the initial state.

### 13.2. Integration Test Against Test Vault and Test DB

1. Enable the Database engine on a test Vault with short TTLs; create a minimal role and ACL.
2. Log in with workload identity, issue credential A, open pool A, and record lease TTL/ID in safe test state.
3. Cut app-to-Vault networking right before renewal while keeping DB connectivity intact.
4. Verify lease error events, retry/backoff, and readiness; once reaching the threshold, new DB requests are rejected.
5. Observe backend behavior once the lease expires to understand DB/plugin mechanics, **never turning temporary DB tolerance into a policy for post-expiry usage**.
6. Restore Vault connectivity; re-auth and acquire credential B (or renew if still allowed); build pool B and verify new requests actually use B.
7. Test early revocation of credential A, token permission loss, policy changes, and missing roles.
8. Verify logs/traces never reveal passwords, Vault tokens, or sensitive lease metadata.

Mocking `VaultOperations` tests only Java logic; it does not prove leases, ACLs, revocation, or real backend behavior.

## 14. Case Study Exercise

The `orders` application holds a DB lease with a 12-minute TTL issued by Vault at **10:00**. Vault disconnects at **10:09**. Renewal at 10:10 times out. Each order-write request has a max operation budget of **90 seconds** and a safety margin of **30 seconds**.

- The confirmed expiration mark remains **10:12** because no successful renewal response arrived.
- At **10:09**, 3 minutes remain—more than 90 + 30 seconds: requests may be admitted per policy if the backend remains valid and shows no revocation.
- At **10:10:30**, only 90 seconds remain, failing to exceed the required 120 seconds: **reject new requests** depending on the DB credential.
- If Vault recovers at **10:13**, credential A is past its deadline; authenticate, fetch new credential B, validate pool B, then reopen traffic.
- If the DB still allows existing connections to query until 10:14, that **does not prove authorized validity** of credential A.

Propose how to track `T_exp`, build pool B, choose readiness responses for DB requests at each timestamp, and explain the limits of local estimation when Vault can revoke secrets early.

## 15. Self-Assessment Questions

1. Why does a Vault outage not "freeze" TTLs?
2. How does a dynamic DB lease differ from a KV secret holding a static API key?
3. Why must a renewal timeout never be treated as a successful renewal?
4. Why can an expired Vault token affect leases of already-issued credentials?
5. Which two lifecycles do `LifecycleAwareSessionManager` and `SecretLeaseContainer` manage?
6. Why can `SecretLeaseExpiredEvent` arrive later than the actual deadline?
7. Does `RetainOnIoError` keeping a property value mean the credential is still valid?
8. Which business decision does `now + B + M < T_exp` govern?
9. How do you verify HikariCP or an SDK actually switched to the new credential?
10. Are KV, Transit, and PKI certificates renewed the same way as dynamic DB leases?
11. How should readiness and liveness differ during a Vault outage?
12. Which data must be redacted from logs, traces, and metrics when investigating renewal failures?

## References

- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease Renew CLI](https://developer.hashicorp.com/vault/docs/commands/lease/renew)
- [Spring Vault — Credential Rotation, SecretLeaseContainer, and CertificateContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — Authentication and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — VaultTemplate and Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault — Lease Event API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [Spring Cloud Vault — Advanced Topics](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
- [HashiCorp Vault — Key metrics for common health checks](https://developer.hashicorp.com/vault/docs/internals/telemetry/key-metrics)
