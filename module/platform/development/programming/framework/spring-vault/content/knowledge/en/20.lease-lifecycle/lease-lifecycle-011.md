# Impact of Clock Skew and Delayed Background Tasks

## 1. Context: A Lease Can Expire Even While the Application Is Running

In **Spring Vault**, Java applications use `VaultTemplate` or `VaultOperations` to access HashiCorp Vault. For certain secrets engines such as **Database**, Vault can issue a **dynamic** secret accompanied by a `lease_id`, `lease_duration`, and `renewable` flag. For example, an ordering application receives a temporary database username/password to initialize a connection pool.

A lease does not last forever: Vault decides when the credential becomes invalid according to backend policies. Meanwhile, the application typically relies on a **background task** schedule to renew the lease or request new credentials. If the application host's clock skews, the system freezes for a long pause, HTTP requests slow down, or the scheduler fails to run on time, the credential can expire before the application acts.

The greatest danger is not merely that the renewal API returns an error. The application may **continue feeding the old credential into new connections** after Vault revoked access, causing business requests to fail en masse. Three elements must be distinguished:

- **Server-controlled expiration:** Vault and the secrets engine determine the final validity of the lease.
- **Local estimation:** the application uses TTL and elapsed time to predict when to renew/rotate.
- **Background execution reliability:** whether threads, the scheduler, the network, and the OS ensure the task runs early enough.

This lesson belongs to the **Lease Lifecycle** chapter and focuses on the impact of **clock skew/clock adjustment** and **scheduled/background task delay**, while showing how to structure renewal, rotation, monitoring, and testing in Spring Vault.

> The TTL returned by Vault is information for **safe scheduling**, not a promise that the application can use the secret right up to the final second. Vault can revoke a lease early upon administrative action, token revocation, or backend changes.

## 2. Distinguishing Leases, Tokens, and Secret Values

| Object | Example | Who Manages the Lifecycle? | Upon Expiration |
| --- | --- | --- | --- |
| **Vault client token** | Token from Kubernetes/AppRole/AWS auth | Auth/session manager, Vault token subsystem | Vault requests bearing that token are rejected |
| **Dynamic secret lease** | `database/creds/order-app` issuing DB username/password | Vault secrets engine and application lease manager | Credential may be revoked; new connections may fail authentication |
| **KV v2 secret** | `kv/apps/order-service` | KV value rotation policy, not dynamic secret lease mechanics | KV values do not automatically become renewable leases |
| **PKI certificate** | Certificate issued by PKI engine | Certificate lifetime, backend re-issuance/revocation management | Certificate has `NotAfter` and may be rejected by verifiers |
| **Transit ciphertext** | Ciphertext returned by `transit/encrypt/...` | Transit key/version policies | Ciphertext is not a lease requiring renewal |

`VaultSessionManager` manages the session **token used to call Vault**. Dynamic secrets fetched by the application have a **different lease lifecycle**. A valid token does not prove database credentials remain valid; conversely, an expired token can cause lease renewal to fail even if the database credential has not reached its TTL yet.

For a **dynamic secret**, an illustrative response looks like:

```json
{
  "lease_id": "database/creds/order-app/opaque-lease-id",
  "lease_duration": 90,
  "renewable": true,
  "data": {
    "username": "generated-user",
    "password": "<redacted>"
  }
}
```

`lease_duration` in this example is in **seconds**. These values are illustrative only; never log passwords or the entire payload. In practice, TTL is bounded by backend roles, mounts, tokens, and Vault configuration; renewal eligibility can be denied at any time.

## 3. How Does Clock Skew Affect Leases?

Imagine Vault issues a credential with a 90-second TTL when server time is 12:00:00 UTC. The Java host clock is skewed +2 minutes and reads 12:02:00. If the application calculates "lease expires at 12:03:30 on host clock" and relies on wall-clock comparisons susceptible to adjustment, renewal schedules and safety checks can go wrong when time synchronizes.

Crucial point: **clock skew never makes Vault extend a TTL to match the client's clock**. Vault enforces lease validity server-side. Clock skew affects **how the application estimates and schedules**, as well as TLS/JWT/timestamped metadata when authentication depends on time.

### 3.1. Three Time Sources to Keep Separate

| Source | Used For | Risk |
| --- | --- | --- |
| **Vault/server clock** | Actual TTL, lease expiration timestamp, token/credential checks | Server/cluster clock accuracy and synchronization affect the system |
| **Application wall-clock** (`Instant.now()`, `System.currentTimeMillis()`) | Log timestamps, audits, absolute time display | Can jump forward or backward due to NTP, manual edits, or misconfiguration |
| **Monotonic elapsed time** (`System.nanoTime()`) | Measuring elapsed intervals within a single process | Not UTC; does not survive restarts; sleep/suspend behavior varies by platform |

**Rule:** when you need to know "how much time has elapsed since starting the lease request?", prefer an **elapsed-time** clock. Never take a server UTC timestamp and subtract client `Instant.now()` directly while ignoring clock skew and network transit time.

NTP/chrony synchronization for both Vault and applications remains important for TLS, JWTs, event timestamps, audit correlation, and components comparing absolute timestamps. Still, good clock sync **does not replace** early renewal strategies and recovery when schedulers lag.

### 3.2. Forward and Backward Clock Jumps

Consider this flawed code:

```java
// Design flaw illustration only: wall-clock deadline compared later.
Instant expiresAt = Instant.now().plusSeconds(leaseDurationSeconds);

// On a later check:
boolean expired = Instant.now().isAfter(expiresAt);
```

- If the system **steps the clock forward** after receiving the lease, the code may think the lease expired early, causing unnecessary renewals/rotations.
- If the system **steps the clock backward**, the code may assume plenty of time remains, delaying renewal until Vault has already expired the lease.
- If the application **restarts**, an in-memory deadline from the previous process cannot be recovered via `System.nanoTime()` in the new process.

These cases explain why an entire dynamic secret lifecycle must never rest on a naive wall-clock comparison.

### 3.3. Response Latency Also Skews Estimates

A server may begin the lease clock before the response reaches Java. If the request takes 5 seconds, a 60-second TTL **does not have a full 60 seconds remaining** when the client receives the response. Starting the TTL countdown at response processing and waiting until nearly 100% eats away the safety margin due to network time.

A conservative practice is measuring elapsed time **from before sending the request** and adding buffers for network, backend, scheduler, and failover. Do not assume a 5-second delay means Vault literally consumed 5 seconds of TTL; this is a cautious estimate when the exact server issuance instant is unknown.

## 4. Delayed Background Tasks: Why Can Renewal Schedules Slip?

Spring Vault provides components to help manage dynamic secret leases such as `SecretLeaseContainer`. It tracks requested secrets and dispatches lifecycle events. Yet even with a library scheduler, **tasks still need CPU, threads, and network** to run. There is no guarantee a renewal task always runs at the exact intended instant.

Common causes:

| Delay Source | Symptom | Possible Consequence |
| --- | --- | --- |
| **Stop-the-world GC** | JVM pauses all threads for an interval | Renewal task misses its scheduled time |
| **CPU throttling / overload** | Container hits CPU quota; noisy neighbor host | Scheduler wakes up late |
| **Thread starvation** | Executor pool saturated by blocking jobs | Renewal work queues up waiting |
| **Slow network I/O** | DNS, TLS, proxy, Vault HA failover, timeouts | Renewal request starts but fails to finish in time |
| **Transient Vault errors** | Standby redirect, leader election, 429/5xx | Task must retry within remaining TTL budget |
| **Pod suspend / host sleep** | VM paused, dev machine asleep, or process frozen | No tasks execute while frozen |
| **Thundering-herd renewals** | Many replicas received leases at roughly the same time | Vault/backend hit by synchronized load spikes |
| **Shutdown / redeploy** | Stopping scheduler or closing Vault client | Renewals cancelled; lease cleanup may fail to execute |

**Note:** a `ScheduledExecutorService` or Spring `TaskScheduler` can execute its programmed logic flawlessly yet still **miss deadlines** if threads get no CPU or network calls stall. Monitor **actual execution lag**, not merely whether jobs are registered.

## 5. Timeline: Scheduled Yet Still Expired

Consider a database credential with a 60-second TTL. The application plans to renew after **45 seconds** (75% of TTL). However, a 20-second GC pause begins at second 40.

```mermaid
sequenceDiagram
    autonumber
    participant V as Vault
    participant A as Java application
    participant S as Renewal scheduler
    participant DB as Database

    A->>V: Request database/creds/order-app
    V-->>A: lease_id, TTL = 60s, credential
    A->>S: Schedule renewal at t = 45s
    Note over S: JVM paused from t = 40s to t = 60s
    V-->>DB: Lease expires: backend may revoke credential
    S->>V: Renewal task runs late at t > 60s
    V-->>S: Renewal rejected / lease no longer valid
    A->>DB: Open new connection with old credential
    DB-->>A: Login may be rejected
```

Even if the task starts at second 45 sharp, the request might take 20 seconds due to network issues or Vault failover and fail to complete before lease expiration. Therefore, allocate a **margin covering expected maximum delay**, not just a fixed percentage of TTL.

When renewal fails because the lease is already invalid, endlessly retrying the same `lease_id` usually achieves nothing. The application must **request a new credential and update all consumers**, such as replacing the datasource/connection pool through a safe workflow. Never assume the renew API resurrects a username/password already revoked by Vault.

## 6. Designing a Renewal Schedule with a Safety Margin

An operational design should plan around three milestones:

1. **Lease acquisition time:** receive metadata containing `lease_id`, TTL, and `renewable`; capture a monotonic timestamp before starting the request.
2. **Renewal or rotation start time:** execute **earlier** than the deadline, leaving room for pauses, networking, retries, and verification.
3. **Safe usage cutoff:** once the budget passes without a valid new lease, stop dispatching new work relying on the at-risk credential.

Conceptual formula:

\[
\text{safe remaining time}
\approx \text{lease TTL}
- \text{elapsed time}
- \text{risk margin}.
\]

The margin should account for network latency, Vault HA failover, CPU limits, GC pauses, retry budget, time to issue new credentials, and time to swap the connection pool.

### 6.1. Numerical Illustration

| Parameter | Example Value |
| --- | ---: |
| Initial TTL | 120 seconds |
| Elapsed time from request start to response receipt | 2 seconds |
| Threshold to **begin** renewal | ~60 seconds from request start |
| Reserve for renew/reissue/retry | 30 seconds |
| Cutoff for issuing new connections with unverified old credential | Before server deadline, per measured budget |

Choosing to start renewal at **50% TTL** leaves over 50% for anomalies. This is a **conceptual example**, not a default value of `SecretLeaseContainer` or a universal rule for every system. A backend with a 15-second TTL, a network with 5-second p99 latency, or a rotation taking 2 minutes requires a different design.

If a credential is **non-renewable**, do not call renew just because the threshold arrived. Instead, **issue a new credential before the old one expires**, test a fresh connection with the new credential, shift traffic, and drain old connections per procedure.

### 6.2. Pseudocode for a Safe Lifecycle

```text
after receiving dynamic secret:
    store lease_id, lease_duration, renewable, and credential in protected region
    measure elapsed time from before request; set conservative deadline
    schedule task ahead of deadline with safety margin

when task runs:
    recompute remaining time (do not assume schedule fired on time)
    if renewable and sufficient time remains:
        attempt renew with timeout, bounded retry
        if succeeded: update TTL/lease metadata returned by Vault
    if renew failed or lease non-renewable:
        request new credential
        verify new credential on test connection
        transition consumer to new credential atomically/controlled
        close/drain old connections; handle old lease per ownership

if credential validity can no longer be assured:
    stop opening new connections with old credential
    report degraded/readiness state matching service capability
    alert, attempt recovery per policy, never emit secrets to logs
```

This pseudocode separates **renewing a lease** from **putting a new secret into service**. Spring Vault handles part of the lifecycle, while updating datasources and managing business traffic remains the application/integration layer's responsibility.

## 7. Using Monotonic Time to Measure Remaining Duration

When measuring elapsed intervals **within the same process**, use `System.nanoTime()`. The example below is a **safe time tracker for monitoring and local decisions**, not a lease manager replacing Spring Vault:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class LeaseTimeBudget {

    private final long requestStartedNanos;
    private final long leaseTtlNanos;

    // requestStartedNanos must be captured BEFORE sending the lease issuance request.
    public LeaseTimeBudget(long requestStartedNanos, long leaseDurationSeconds) {
        if (leaseDurationSeconds <= 0) {
            throw new IllegalArgumentException("Lease TTL must be positive");
        }
        this.requestStartedNanos = requestStartedNanos;
        this.leaseTtlNanos = TimeUnit.SECONDS.toNanos(leaseDurationSeconds);
    }

    public Duration estimatedRemaining(Duration safetyMargin) {
        long elapsed = Math.max(0L, System.nanoTime() - requestStartedNanos);
        long margin = Math.max(0L, safetyMargin.toNanos());

        // Avoid integer overflow when adding; subtract step by step.
        long remaining = Math.max(0L, leaseTtlNanos - elapsed);
        remaining = Math.max(0L, remaining - margin);
        return Duration.ofNanos(remaining);
    }
}
```

Usage upon receiving a lease:

```java
long requestStartedNanos = System.nanoTime();

// Execute credential request via configured client.
// Illustrative only: response supplied by Spring Vault integration layer.
LeaseResponse response = leaseClient.issueDatabaseCredentials();

LeaseTimeBudget budget = new LeaseTimeBudget(
        requestStartedNanos,
        response.leaseDurationSeconds()
);

Duration remaining = budget.estimatedRemaining(Duration.ofSeconds(20));
if (remaining.isZero()) {
    // Do not serve new requests with this credential;
    // refresh/reissue before treating it as safely usable.
}
```

`LeaseResponse` and `leaseClient` in the usage snippet are **application-illustrative types/adapters**, not prebuilt Spring Vault APIs. The calculations use standard Java. In a real system, wire this to actual responses/secret lease events and handle issuer failures.

Important limitations:

- `System.nanoTime()` measures elapsed time; **never use it as a UTC timestamp** or persist it across restarts.
- Monotonic time prevents bugs from wall-clock forward/backward jumps, yet **does not stop JVM pauses, network delays, or server-side expiration**.
- After a restart, state loss, or long sleep/suspend, **re-verify or re-issue credentials** instead of restoring a lease from a saved deadline.
- If Vault lowers TTL after a renewal, update metadata with the new value; never keep using the old TTL.
- Calculated remaining time is only a **conservative estimate**. For early-revoked credentials, the estimate may still look positive even though the credential is dead.

## 8. Spring Vault and `SecretLeaseContainer`

In Spring Vault, `SecretLeaseContainer` manages leased secret lifecycles, coordinating renewals and lease/secret events. It is the right place to centralize dynamic secret management instead of rolling a custom `ScheduledExecutorService` in every business service.

A conceptual configuration for dynamic database credentials:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;

@Configuration
public class DynamicCredentialLeases {

    @Bean(initMethod = "start", destroyMethod = "stop")
    SecretLeaseContainer databaseLeaseContainer(VaultOperations vault) {
        SecretLeaseContainer leases = new SecretLeaseContainer(vault);

        // database/creds/order-app must exist in the Vault backend.
        leases.addRequestedSecret(
                RequestedSecret.renewable("database/creds/order-app"));

        // In a real system: register secret/lease event listeners/handlers
        // and update the datasource or connection pool appropriately.
        return leases;
    }
}
```

This example shows the **bean organization approach**; verify exact API names and lifecycle hooks against the Spring Vault version used in your project. If Spring Cloud Vault or another configuration already creates a `SecretLeaseContainer`, do not register a duplicate container just to attach a listener. Reuse the existing integration so multiple schedulers do not renew the same lease concurrently.

`RequestedSecret.renewable(...)` expresses intent to manage a renewable secret; actual renewability still depends on `renewable` metadata, engine policies, and Vault state. Never treat this factory method as a guarantee any lease will renew successfully.

### 8.1. Credential Update Events Must Be Handled Explicitly

Secret/lease events in the library indicate secret creation, replacement, expiration, or errors. Upon receiving a new credential, the application must decide **how to apply it**:

- Construct a new datasource/connection pool with the new username/password.
- Verify a new connection succeeds, then route traffic to the new pool in a controlled way.
- Drain/abort transactions still using the old pool per business policy.
- Close the old pool, clear references to the old secret, and handle the old lease according to ownership.

Never reassign a password field in Java and assume an active connection pool picks up the new password. Many pools bind credentials at connection creation time, requiring explicit replacement mechanics.

### 8.2. Decouple the Renewal Scheduler from Heavy Blocking Tasks

If a listener performs heavy work on event delivery (such as closing thousands of connections or calling slow external APIs), it can delay other event pipelines. Enforce execution boundaries, deadlines, bounded retries, and queue/lag monitoring. Avoid holding shared locks while performing network I/O.

Never spin up a lease container **per HTTP request**. A data access request should not create an extra dynamic secret and separate renewal schedule when the architecture needs one credential per service/pool.

## 9. Separating Retryable Errors from Invalidated Leases

| Incident | Recommended Behavior |
| --- | --- |
| HTTP timeout during renewal while lease still has safe margin | Retry with short backoff and bounded attempts; look up lease state if permitted and supported |
| Vault returns transient `5xx` / rate limit | Bounded retry within time budget; alert if budget nears exhaustion |
| `permission denied` (`403`) on renew | Inspect token policy, lease owner, endpoint, and token TTL; blind re-login won't fix missing policy |
| `lease not found` or lease expired | Stop using old credential for new connections; request new credential |
| Non-renewable lease | Design reissue/rotation; do not spam renew |
| Session token expired | Recover token via auth/session manager, then re-evaluate lease state |
| Issuer/DB backend fails to issue new credential | Apply readiness/degradation per app needs, bounded retry, never expose secrets |
| Scheduler ran past deadline | Treat credential as untrusted; prioritize rotation and live verification |

**Never share a single retry policy** across every Vault operation. Renewing a lease, issuing new credentials, generating PKI certs, and calling Transit behave differently; weigh idempotency, duplicate resource creation, and effects when a request times out after the server already processed it.

In particular, a timed-out renewal request may already have been accepted by Vault. Do not automatically issue a new credential on every timeout without checking policy/state inspection capabilities, unless the design explicitly permits it.

## 10. When Too Late: Transition to a Safe State

Do not try to "keep limping along" once database credential validity can no longer be assured. Depending on application type, choose explicit behavior:

- **Synchronous APIs:** stop issuing new connections with the old credential; return controlled service-unavailable responses on database-dependent endpoints while keeping DB-independent endpoints alive.
- **Background workers:** pause accepting new jobs, retry within budget, and resume only once a verified credential is ready.
- **In-flight transactions:** avoid abruptly killing all active work if it corrupts state; enforce deadline policies, completion/rollback, and observability.
- **Readiness/liveness:** readiness can turn unready if an essential dependency has not recovered; liveness should not trigger endless restart loops over a transient Vault disruption.
- **Recovery:** fetch a new secret, initialize new resources, verify, then shift traffic. Afterward clean up old resources and handle old credentials/leases per ownership and Vault state.

An expired lease might still leave older database connections functioning on certain backends or pools, yet **never cite that behavior as evidence the credential remains safe**. Revocation behavior depends on the database integration and Vault execution; verify using fresh connections and real rotation runs.

## 11. Observing Scheduler Lag and Safety Margin

Counting successful renewals alone is not enough. You must see **whether tasks ran late before failing**.

| Recommended Metric / Log | Purpose | Notes |
| --- | --- | --- |
| `vault_lease_remaining_seconds` | Estimated remaining time per lease class/role | Never use `lease_id` as a high-cardinality label |
| `vault_lease_renewal_duration_seconds` | Latency from renew request to response | Separates network latency from listener execution |
| `vault_lease_scheduler_lag_seconds` | Difference between planned and actual run times | Helps spot CPU/GC/thread starvation |
| `vault_lease_renewal_failures_total` | Failure count grouped by cause | Never place tokens/secrets in labels |
| `vault_lease_rotation_duration_seconds` | Time to fetch, test, and swap pool | Spots rotations too slow relative to TTL |
| `vault_lease_unsafe_window_events_total` | Count of safety margin exhaustions | Alert before connections fail |
| JVM GC pause / CPU throttling / thread pool queue | Root-cause scheduler delays | Correlate timestamps across JVM, Vault, and infra |

Safe log example:

```text
WARN lease-renewal-slow backend=database role=order-app
     planned_interval_ms=45000 actual_delay_ms=62000
     remaining_budget_ms=0 action=rotate-credential
```

Do not print `lease_id` unless needed for investigation over access-controlled log channels; never print dynamic usernames/passwords, Vault client tokens, response bodies, ciphertexts, or application secrets. When correlating with Vault audits, use an appropriate correlation ID and keep sensitive records inside restricted systems.

### Simple Watchdog Observing Lag

A watchdog can record actual scheduler execution intervals, though **it does not replace a lease manager**:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class SchedulerLagWatchdog {

    private final long expectedPeriodNanos;
    private final AtomicLong lastTick = new AtomicLong(System.nanoTime());

    public SchedulerLagWatchdog(long expectedPeriodSeconds) {
        this.expectedPeriodNanos =
                TimeUnit.SECONDS.toNanos(expectedPeriodSeconds);
    }

    // Invoked periodically from the monitored scheduler.
    public long tickAndMeasureLagMillis() {
        long now = System.nanoTime();
        long previous = lastTick.getAndSet(now);
        long actualInterval = now - previous;
        long excess = Math.max(0L, actualInterval - expectedPeriodNanos);
        return TimeUnit.NANOSECONDS.toMillis(excess);
    }
}
```

If the JVM hits a 30-second stop-the-world pause, the watchdog pauses during that window too; **it only detects lag once execution resumes**. Therefore, pair it with external monitoring (container health/metrics, Vault audits, DB connection errors) rather than relying solely on an in-process watchdog.

## 12. Testing Clock Skew and Delayed Task Scenarios

Exercises should use an isolated test Vault, a test database capable of dynamic credentials, and a Spring application. Never run rotation/revocation chaos tests on a production database just to test timeouts.

### Setup Steps

1. Configure a database secrets engine and role `order-app` with a short test TTL (e.g., 60–120 seconds, if supported by backend).
2. Grant a least-privilege workload policy: permissions to request credentials and manage leases within scope. Never use a root token in the Java service.
3. Wire `VaultOperations` and `SecretLeaseContainer` or the lease mechanism of your chosen Spring Vault version.
4. Feed dynamic credentials into a test datasource with credential swap and old-pool shutdown flows.
5. Instrument metrics for estimated remaining time, renewal latency, scheduler lag, rotation, new connection errors, and token session state.

### Test Matrix

| Scenario | How to Simulate in Test Environment | What to Verify |
| --- | --- | --- |
| **Normal operation** | Renew with normal TTL | Credential never used past deadline; sensible renew/rotation counts |
| **Wall-clock jumps +2 min** | Mock `Clock` in estimation logic or isolated time environment | Elapsed-time schedule does not jump with `Instant.now()` |
| **Wall-clock jumps -2 min** | Same, shift mocked `Clock` backward | Does not postpone renewal indefinitely due to backward jump |
| **GC/CPU pause** | Delayed fake scheduler or controlled pause in test JVM | Re-checks deadline on wakeup; does not treat late task as valid |
| **Slow Vault responses** | Latency proxy / toxiproxy or stub HTTP server | Safety margin covers RTT and retry budget |
| **Vault temporarily unavailable** | Drop test connectivity for a bounded window | Bounded retries, alerts, and degradation if budget exhausts |
| **Non-renewable lease** | Role/backend returns `renewable=false` | App reissues and swaps credential without spamming renew |
| **Early lease revocation** | Test admin revokes exact lease | App handles failure and issues a new credential |
| **Session token expires** | Short-TTL auth token with re-auth plan | Separates token errors from lease errors; recovers at right layer |
| **Multiple replicas renewing together** | Boot multiple test instances simultaneously | Observe load/lag spikes and enforce concurrency limits |
| **Mid-lifecycle restart** | Restart process before renewal | Does not restore deadline with stale `nanoTime`; bootstraps safely |

### Key Assertions

**Unit tests:** use controllable clocks/schedulers to verify renewal start policy, safety margins, and state transitions when tasks run past deadlines. Abstract time sources in elapsed-time code so you can test cleanly without mutating real host clocks arbitrarily.

**Integration tests:** use real Vault and database in a test environment to confirm server-side renew/revoke behavior. Mocking `VaultOperations` only proves your code called a method, not that DB credentials still authenticate past TTL.

**Load tests:** apply permitted request and CPU pressure; measure p95/p99 GC pauses, scheduler lag, Vault latency, and pool replacement duration. Derive budgets and alerts from those numbers instead of picking an arbitrary universal TTL percentage.

**Failure tests:** stop Vault/auth backends or trigger renewal timeouts near the deadline. Verify the app leaks no secrets in errors and stops opening new connections with unverified credentials.

## 13. Pre-Production Checklist

- Identify **leased dynamic secrets** accurately; do not apply lease renewal to KV v2, Transit ciphertexts, or treat PKI validity solely as `lease_duration`.
- Store `lease_id`, `lease_duration`, and `renewable` inside an authorized management component; never leak secret payloads.
- Treat Vault TTL as authoritative, use **monotonic elapsed-time** for in-process estimates, and keep NTP/chrony synced operationally.
- Schedule renewals/reissues **ahead of expiration** budgeting for request RTT, CPU pauses, GC, scheduler lag, retries, and datasource updates.
- Never assume the scheduler ran on time just because a job was registered; measure **planned vs. actual execution time**.
- When a lease is non-renewable, revoked, or past the safe deadline, execute **credential rotation** and verify before shifting load.
- Separate **Vault client token/session TTL** from **dynamic secret lease TTL**; ensure tokens remain usable during renewal and support re-auth.
- Manage the `SecretLeaseContainer` bean within the application lifecycle, avoiding duplicate listeners/schedulers and long-blocking listeners.
- Once no trustworthy credential remains, stop opening new connections with old values; apply degraded/readiness states and bounded retries.
- Collect remaining lease time, scheduler lag, renewal latency, error rates, and rotation durations; never log tokens, lease secrets, or database passwords.
- Test clock adjustments, GC/CPU pauses, network failures, lease revocations, restarts, and concurrent replicas against test Vault + database.

**Key takeaway:** clock skew and delayed background tasks do not alter Vault's expiration authority, but they can make **Spring Vault's renewal schedule run too late**. Schedule using elapsed time with conservative margins, measure scheduler lag, re-verify lease state upon recovery, and prepare credential re-issuance paths before old secrets lose validity.
