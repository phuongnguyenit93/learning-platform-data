# Monitoring Token Renewal, Leases, and Background Errors in Spring Vault

## 1. Why Succeeding HTTP Requests Are Not Enough to Prove System Health

A Java application using **Spring Vault** may continuously read KV secrets, call Transit encryption, obtain PKI certificates, or request database credentials through `VaultTemplate`/`VaultOperations`. Initially every request succeeds. Underneath, however, **background tasks** can start failing: tokens fail to renew, dynamic database credential leases approach expiration, secret rotation fails, or the scheduler stalls. By the time business endpoints return `403` or fail to connect to the database, users are already impacted.

In the **Observability and Performance** chapter, our job is to make the security lifecycle **observable**: detect tokens/leases nearing expiration, track renewal events, know when fetching a new credential fails, distinguish network errors from configuration errors, and react before resources actually become unusable.

For example, a Java service obtains dynamic database username/password credentials from Vault with a 30-minute lease. After 15 minutes, Vault cannot reach the database to renew the lease due to a network error. The application's HTTP handlers may still return `200` thanks to existing connections in the pool. If you only monitor application HTTP 5xx responses, you will miss the failure signals until the credentials are revoked, the pool loses connections, or the application's login token expires.

```mermaid
flowchart TD
    A["Java Workload"] --> B["Spring Vault SessionManager"]
    A --> C["SecretLeaseContainer"]
    B -->|"Login / renew / re-login"| V["HashiCorp Vault"]
    C -->|"Fetch / renew / rotate lease"| V
    B --> E["Auth events + error events"]
    C --> F["Lease events + error events"]
    E --> G["Metrics / sanitized logs / alerts"]
    F --> G
    V --> H["Vault server telemetry / audit / health"]
    H --> G
    G --> I["Runbook and recovery checks"]
```

### What You Will Learn

- Distinguish the lifetimes of a **Vault login token**, a **dynamic secret lease**, and **backend-issued credentials**.
- Recognize events emitted by `LifecycleAwareSessionManager`, `SecretLeaseContainer`, and `SessionLeaseContainer`.
- Attach listeners to observe successful renewals, failures, expirations, and rotations.
- Design secret-safe metrics, logs, traces, alerts, and background error handling workflows.
- Test scenarios such as Vault unavailability, token revocation, non-renewable leases, and database pools not receiving new credentials.

## 2. Three Lifecycles That Must Be Tracked Separately

In a Spring Vault application, there is no single TTL that explains all access rights.

| Object | Who Issues and Manages It? | Key Milestones | Consequence of Expiration |
| --- | --- | --- | --- |
| **Vault token** | Vault auth method such as Kubernetes, AppRole, or JWT; maintained by Spring Vault session manager | TTL, max TTL, renewable, re-login | Vault requests using that token fail; associated leases may also be revoked |
| **Dynamic secret lease** | Vault secrets engine such as database, AWS, or Azure; maintained by lease manager | `lease_duration`, `lease_id`, `renewable` | Vault revokes the credential per backend contract; a new secret may need to be requested |
| **Target system credential/token** | Target database/cloud/API | Actual expiration, grace period, RBAC propagation delay | Target API rejects the credential even if the app thinks the lease is still valid |

For instance, AWS STS credentials have the lifetime of the **STS session**. A valid Vault token does not imply the AWS session token has not expired. Similarly, Google Cloud OAuth access tokens issued via the GCP secrets engine may have **no Vault lease**; the application must track `expires_at_seconds` or that token's TTL per the API contract rather than assuming `SecretLeaseContainer` will automatically renew a nonexistent lease.

### Timing Management Rules

When receiving a TTL in seconds at `tReceived`, the application can compute an estimated deadline:

```text
estimatedExpiry = tReceived + leaseDuration
secondsRemaining = estimatedExpiry - now
renewalSafetyWindow = networkLatency + schedulerDelay + clockSkew + backendDelay
```

This is a **client-side estimate**, not Vault's authoritative clock. A response takes time to travel from Vault to the client; server-side processing has also already consumed part of the TTL. Therefore, configure a safety margin, measure time to expiration, and update the estimated deadline whenever Vault returns a new renew/rotate result. Do not hardcode a role's TTL as the credential's actual runtime lifetime.

A `renewable=true` flag only means you can **request a renewal**, not that renewals will succeed forever: `max_ttl`, credential type, parent token state, and the backend can all bound the lifetime.

## 3. Renewing Vault Tokens with LifecycleAwareSessionManager

Spring Vault provides `LifecycleAwareSessionManager` to manage the application's login token. For auth methods that issue a `LoginToken`, the manager knows the TTL and can **automatically renew on a background thread**. If a token reaches a point where it cannot be renewed, the application may need to **re-login** to obtain a new login token. `TokenAuthentication` using a pre-supplied token has different semantics: the manager may call `lookup-self` to discover TTL/renewability metadata, if permitted.

Per Spring Vault documentation, the session manager's default refresh schedule is placed very close to token expiration (some versions use around **5 seconds before expiry**); verify the configuration for your exact version rather than assuming this threshold suits every system's latency and load profile.

### 3.1. Login and Renewal Events

Events in the `org.springframework.vault.authentication.event` package include:

| Event | When Observed | Operational Implication |
| --- | --- | --- |
| `AfterLoginEvent` | Login succeeded | New session/token available for Vault calls |
| `BeforeLoginTokenRenewedEvent` | Before attempting renewal | Activity signal; **not** yet a success |
| `AfterLoginTokenRenewedEvent` | After renewal succeeded | Renewal confirmed by Vault |
| `LoginTokenExpiredEvent` | Manager detected token expiration | Risk of losing Vault access and impacting leases |
| `LoginFailedEvent` | Login failed | Check auth method, workload identity, Vault availability |
| `LoginTokenRenewalFailedEvent` | Token renewal failed | Investigate `403`, network, max TTL, role/token lifecycle |
| `LoginTokenRevocationFailedEvent` | Token revocation failed | Check cleanup; do not claim the token was revoked |

Two separate interfaces receive normal and error events:

- `AuthenticationListener.onAuthenticationEvent(AuthenticationEvent)`.
- `AuthenticationErrorListener.onAuthenticationError(AuthenticationErrorEvent)`.

Use **both**. A listener that only catches `AfterLoginTokenRenewedEvent` shows renewal successes, but won't reveal whether a renewal attempt failed while the system fell back to re-login.

### 3.2. Token Renewal Failure Does Not Mean the App Stops Immediately

By design in `LifecycleAwareSessionManager`, if a renewal encounters an error on the client, the manager may **discard the current token state**, so the next request triggers a fresh login. This helps recover from expired or revoked tokens, though it does not guarantee re-login will always succeed.

For example:

```text
10:00 Kubernetes login succeeds → Vault token T1
10:20 Background renew token T1 → timeout
10:20 LoginTokenRenewalFailedEvent is published
10:21 Business request needs Vault → attempts login for token T2
10:21 If Kubernetes auth/Vault is available: service recovers
10:21 If still failing: business call may receive an auth/Vault dependency error
```

Crucial note: if **T1 is revoked or expires on Vault**, dynamic secret leases attached to T1 may also be revoked. **T2 does not automatically inherit those old leases.** You must therefore monitor both token events and secret lease events, not just whether re-login succeeded.

### 3.3. Do Not Treat Static Tokens as Auto-Refreshable

An application configured with a static token via `TokenAuthentication` might lack sufficient metadata to renew (or lack permission for `auth/token/lookup-self`). You cannot assume `LifecycleAwareSessionManager` will **mint a different token** if that static token expires: logging in with a static token cannot create a new identity. For long-running workloads, configure **workload authentication** such as Kubernetes/AppRole/JWT with proper permissions and a mechanism to re-acquire identity on expiration.

## 4. Renewing Leases and Rotating Secrets with SecretLeaseContainer

`SecretLeaseContainer` manages registered `RequestedSecret` instances: it fetches secrets, renews renewable leases, and depending on mode can fetch **new credentials** when an old lease expires. This runs via a `TaskScheduler` on background threads; simply calling `vaultOperations.read(...)` does not register a secret for automatic renewal.

Two modes to distinguish:

| Mode | Meaning | Typical Use Case |
| --- | --- | --- |
| `requestRenewableSecret(path)` | Tracks and renews eligible leases | Credentials that can be sustained via renewal |
| `requestRotatingSecret(path)` | Tracks leases and fetches a new secret when lifecycle rotation is needed | Dynamic database credentials requiring rotation |

**Renew** keeps the existing lease/secret relationship within backend limits. **Rotate** requests new secret data/credentials and requires updating the client using them (for example HikariCP/`DataSource`). Observing `SecretLeaseRotatedEvent` alone does not prove the database pool has swapped credentials or retired old connections.

### 4.1. Lease Events

| Event | Safe Interpretation | What to Record |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret/lease acquisition succeeded | Issuance counter, normalized source/mount |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | Renewal success counter, timestamp of last renewal |
| `SecretLeaseRotatedEvent` | New secret acquired due to rotation | Rotation counter, confirm target client adopted new secret |
| `SecretLeaseExpiredEvent` | Container detected lease reached/passed expiration | Alert on credential state; do not assume Vault pushed an event |
| `SecretNotFoundEvent` | Secret not found at requested path | Check path, role, mount, and ACL |
| `BeforeSecretLeaseRevocationEvent` | About to revoke lease | Do not count as revocation success |
| `AfterSecretLeaseRevocationEvent` | Revocation handled successfully at container level | Track backend cleanup |
| `SecretLeaseErrorEvent` / `LeaseErrorListener` | Vault or I/O error during fetch, renew, revoke, or rotate | Failure counter and safe error classification |

`SecretLeaseContainer` **does not receive push events directly from Vault**. It actively schedules checks, renewals, and emits its own events. Consequently, `SecretLeaseExpiredEvent` can arrive **later than the actual lease expiration time** if the scheduler is backed up or the process pauses.

According to Spring Vault 4.1 documentation, the default `expiryThreshold` is around **one minute** and the default `minRenewal` is around **10 seconds**. These are parameters of **`SecretLeaseContainer`**, distinct from the **`token session manager`** refresh threshold. Tune them based on actual TTLs, Vault latency, workload count, scheduler load, and API limits; do not set renewal frequency too aggressively and overload Vault.

### 4.2. SessionLeaseContainer Connects Both Lifecycles

`SessionLeaseContainer` is a variant that can listen to `SessionManager` login events to restart secret acquisition after a successful **re-login**. Spring Vault provides `getAuthenticationListener()` and `getAuthenticationErrorListener()` to wire it properly to the configured session manager.

When an application uses Spring Cloud Vault or Spring Boot auto-configuration, **verify the beans and listeners that are already wired**. Do not accidentally instantiate a second container managing the same path: that can create **two independent leases**, increasing load and complicating revocation. In plain Java, register the container, listeners, and startup/shutdown ordering carefully.

### 4.3. Consequences of Errors in Background Threads

A renewal error occurring on a worker thread **is not necessarily thrown** to a thread serving a REST request or job at that moment. Business APIs may keep succeeding with cached credentials while the lease is already in jeopardy. You therefore need **two observation paths**: direct errors from `VaultOperations` calls and background errors from authentication/lease listeners.

Register listeners **before the container starts** or before the first secret request. Attaching listeners late can miss initial login, secret issuance, or early renewal events. Do not perform heavy work, extra Vault calls, or long blocking I/O inside callbacks; they may run directly on the **startup thread** or **renewal thread**, stalling the scheduler and causing cascading failures.

## 5. Java Example: Collecting Events with Micrometer

This example targets Spring Vault 3.x/4.x with the events listed above, Java 17, and Micrometer. Vault and Micrometer dependencies should match your project's BOM. **This layer only attaches listeners**, without creating a second `SessionManager` or `SecretLeaseContainer`; those beans are already configured by the application/auto-configuration.

### 5.1. Attaching Observers Before Lifecycle Starts

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.vault.authentication.LifecycleAwareSessionManager;
import org.springframework.vault.authentication.event.AfterLoginEvent;
import org.springframework.vault.authentication.event.AfterLoginTokenRenewedEvent;
import org.springframework.vault.authentication.event.AuthenticationEvent;
import org.springframework.vault.authentication.event.AuthenticationErrorEvent;
import org.springframework.vault.authentication.event.LoginFailedEvent;
import org.springframework.vault.authentication.event.LoginTokenExpiredEvent;
import org.springframework.vault.authentication.event.LoginTokenRenewalFailedEvent;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.event.AfterSecretLeaseRenewedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

public final class VaultLifecycleTelemetry {

    private VaultLifecycleTelemetry() {}

    // Call once from configuration, before the container/session emits events.
    public static void attach(
            LifecycleAwareSessionManager sessions,
            SecretLeaseContainer leases,
            MeterRegistry metrics) {

        sessions.addAuthenticationListener(event ->
                metrics.counter("app.vault.auth.events",
                        "event", authEventName(event)).increment());

        sessions.addErrorListener(error ->
                metrics.counter("app.vault.auth.errors",
                        "event", authErrorName(error)).increment());

        leases.addLeaseListener(event ->
                metrics.counter("app.vault.lease.events",
                        "event", leaseEventName(event)).increment());

        // This callback receives background errors from fetch, renew, rotate, revoke.
        // Do not record exception.getMessage(), event.toString(), or lease IDs.
        leases.addErrorListener((event, exception) ->
                metrics.counter("app.vault.lease.errors",
                        "kind", classifyException(exception)).increment());
    }

    private static String authEventName(AuthenticationEvent event) {
        if (event instanceof AfterLoginTokenRenewedEvent) return "renewed";
        if (event instanceof AfterLoginEvent) return "logged_in";
        if (event instanceof LoginTokenExpiredEvent) return "expired";
        return "other";
    }

    private static String authErrorName(AuthenticationErrorEvent event) {
        if (event instanceof LoginTokenRenewalFailedEvent) return "renew_failed";
        if (event instanceof LoginFailedEvent) return "login_failed";
        return "other";
    }

    private static String leaseEventName(SecretLeaseEvent event) {
        // RotatedEvent is a subtype of CreatedEvent,
        // so check rotated first.
        if (event instanceof SecretLeaseRotatedEvent) return "rotated";
        if (event instanceof SecretLeaseCreatedEvent) return "created";
        if (event instanceof AfterSecretLeaseRenewedEvent) return "renewed";
        if (event instanceof SecretLeaseExpiredEvent) return "expired";
        return "other";
    }

    private static String classifyException(Exception exception) {
        // Use a label allowlist; never put exception messages
        // or request path names into metric tags.
        if (exception instanceof java.net.SocketTimeoutException) {
            return "timeout";
        }
        if (exception instanceof org.springframework.vault.VaultException) {
            return "vault";
        }
        return "other";
    }
}
```

When using Spring Cloud Vault, how you obtain references to `LifecycleAwareSessionManager` and `SecretLeaseContainer` depends on the active bean/session manager configuration. **Not every project necessarily uses those exact bean types**; other `SessionManager` implementations or custom authentication may not emit the same events as this example. Confirm your bean topology and version before attaching observers.

The exception classification above is minimal for illustration. Some network errors are wrapped in `VaultException` or Spring HTTP exceptions; in production, inspect the **verified cause chain** and HTTP status separately while still using a finite set of tags such as `timeout`, `permission`, `backend`, `transport`, `unknown`.

### 5.2. Why Callbacks Must Stay Lightweight

Listeners are invoked inside Spring Vault's lifecycle, including **background renewal threads**. If a callback synchronously calls a database, sends webhooks, starts transactions, or re-synchronizes all leases, longer listener durations will cause **scheduler lag**. Good design typically looks like:

1. In-memory counters/gauges via Micrometer.
2. A concise, sanitized log entry when a failure needs investigation.
3. Recording status signals into a small thread-safe structure.
4. Offloading complex recovery work to a separate, bounded worker/queue.
5. Never throwing new exceptions out of a listener just because the telemetry backend is temporarily unavailable.

If the system genuinely needs to refresh credentials upon `SecretLeaseRotatedEvent`, use a dedicated secret-management mechanism like `ManagedSecret` or a controlled subscriber that verifies the target client received the credential, rather than mutating a string variable inside an observer.

## 6. Designing Actionable Metrics

**Application-side metrics** and **Vault server telemetry** provide two different perspectives. A healthy system compares both, because the Vault server can be completely healthy while a workload lacks permissions, targets the wrong mount, or has lost its renewal schedule.

### 6.1. Spring Vault Application Metrics

| Proposed Metric (Logical Name) | Type | Meaning and Labels |
| --- | --- | --- |
| `app.vault.auth.events` | Counter | `event=logged_in/renewed/expired/other`; applies only to observed auth events |
| `app.vault.auth.errors` | Counter | `event=renew_failed/login_failed/other` |
| `app.vault.lease.events` | Counter | `event=created/renewed/rotated/expired/other` |
| `app.vault.lease.errors` | Counter | `kind=timeout/vault/other` or bounded taxonomy |
| `app.vault.lease.seconds.remaining` | Gauge | **Estimated** remaining time for each tracked lease group |
| `app.vault.auth.seconds.remaining` | Gauge | Estimated login token TTL, if metadata is available |
| `app.vault.lease.last.success.age.seconds` | Gauge | Seconds since the last successful renewal/rotation |
| `app.vault.lifecycle.scheduler.lag.seconds` | Timer/Gauge | Observed delay between scheduled time and execution time, if instrumented |
| `app.vault.secret.consumer.ready` | Gauge 0/1 | Whether the current credential **has been applied to and verified by the target client** |

These `app.vault.*` metrics are **custom example metrics**, not names automatically exported by Spring Vault. You must instrument the state-holding components to expose gauges; merely registering `Counter`s as in Section 5 does not automatically create TTL or readiness gauges.

**Metrics must never contain** Vault tokens, accessors, lease IDs, secret paths containing tenant/customer IDs, ciphertext, credentials, arbitrary private IPs, or exception messages as labels. Restrict labels to `service`, `environment`, `engine`, and `roleAlias` from a small allowlist. Letting label counts grow per lease causes cardinality explosion and inflates storage costs.

### 6.2. Vault Server Metrics

HashiCorp Vault emits telemetry for tokens, leases, and the expiration manager. Key metrics to watch (metric/tag names may be normalized by exporters into Prometheus style):

| Vault Telemetry | What It Observes | When Worth Investigating |
| --- | --- | --- |
| `vault.expire.num_leases` | Number of leases awaiting expiration, cluster-wide | Sudden spikes may mean apps are creating too many dynamic secrets/tokens |
| `vault.expire.num_irrevocable_leases` | Leases that could not be revoked after prolonged errors | Continuous growth indicates cleanup/backend problems |
| `vault.expire.renew-token` | Token renewal processing time | Rising latency shrinks the safety margin before TTL |
| `vault.expire.lease_expiration.error` | Error count while expiring leases | Increases show expiration manager or backend revocation failures |
| `vault.expire.leases.by_expiration` | Lease distribution across expiration time buckets | Warns of large batches of leases expiring simultaneously |
| `vault.token.creation` | Number of tokens issued | Unusual surges may indicate login/retry storms |

A **sharp drop** in lease count is not automatically good news: TTLs may have expired en masse or applications may be failing to obtain dynamic credentials. A **sharp rise** is not automatically bad news: a new deployment or load test could explain the change. Compare against baselines, deployment changes, request rates, and audit logs before jumping to conclusions.

Distinguish **cluster-wide** metrics (such as lease count) from **per-node** metrics (such as renewal processing latency): querying only a standby node may miss signals on the active node. Verify node/cluster/namespace labels and scrape intervals.

### 6.3. Collecting Metrics and Health

Vault supports `telemetry` configuration and the `sys/metrics` endpoint depending on collection method/ACL. A common setup pushes or scrapes Vault telemetry into a collector/Prometheus via supported integrations, with Grafana dashboards for tokens/leases and alerting rules.

Do not expose `sys/metrics` or audit logs to the public internet, and do not grant administrative privileges to application workloads just to read metrics. Access controls, TLS, network policies, and retention must be appropriate. Spring Boot Actuator can expose custom-instrumented metrics at `/actuator/prometheus` **if** Actuator/Micrometer registry dependencies are present and the endpoint is enabled in the operating environment.

`/sys/health` reflects Vault's status (active/standby, sealed/uninitialized, HA, etc.) via specific HTTP status codes; it **does not replace** verifying that a workload's secret role still has permissions and usable leases. Conversely, do not call a dynamic secret issuance endpoint at high frequency as a health check: every call can mint **new credentials/leases**.

## 7. Meaningful Alerts: Early Warning with Low Noise

Instead of alerting on every single failed event, use semantics of "sustained errors + approaching expiration + business impact".

| Signal | Suggested Alert Condition | Severity |
| --- | --- | --- |
| Repeated token login/renewal failures | Error rate rises over 5–10 minutes and new logins also fail | High |
| Vault token approaching TTL expiration | Remaining time below safety window with no successful renew/re-login | High |
| Lease approaching expiration without refresh | Successful renew/rotate rate is 0 over a long enough window while remaining TTL drops | High |
| Secret rotated but client did not adopt it | `consumer.ready=0` or database connection errors increase | High |
| Rising lease background errors | Sustained errors combined with leases nearing expiration | Medium/High |
| Rising `num_irrevocable_leases` | Count of irrevocable leases grows across multiple scrapes | High for Vault team |
| `num_leases` growing too rapidly | Compare against baseline and real request growth | Medium, investigate runaway issuance |
| High scheduler lag | Renewal executes late relative to the TTL safety window | High if credentials risk expiring |
| Abnormal Vault standby/active routing | Topology health mismatch, rising 5xx/timeouts | High |

Hypothetical example assuming Prometheus exports the Section 5 application metrics in snake_case with `_total` suffixes:

```promql
# Token renewal errors over the last 5 minutes.
sum(increase(app_vault_auth_errors_total{event="renew_failed"}[5m]))

# Lease errors per second, grouped by kind.
sum by (kind) (rate(app_vault_lease_errors_total[5m]))
```

Actual exported metric names depend on the registry, naming conventions, and relabeling rules. Check `/actuator/prometheus` in your deployed environment before copying queries into alerts. Never use `rate()` alone to conclude credentials are unusable; combine it with **remaining TTL gauges**, last success timestamps, and downstream health.

### 7.1. Example Internal SLO Policy

A platform might set targets such as:

- **Readiness:** an application serving Vault-dependent features must hold valid credentials accepted by downstream systems; a health endpoint checking only the JVM process is insufficient.
- **Renewal safety:** each token/lease type requires an appropriate safety window (`P99 Vault latency + scheduler lag + clock skew + downstream apply time`).
- **Error budget:** background renewal error rates may tolerate brief blips if self-recovery succeeds; the critical metrics are **duration without valid credentials** and **downstream request failure rate**.
- **Recovery time:** once Vault becomes healthy again, the application must re-login/rotate and confirm the consumer has applied new credentials within a target time.

Numeric thresholds must be measured from real workloads and agreed upon with SRE; values like "<60 seconds" are illustrative targets, not built-in Spring Vault guarantees.

## 8. Logs, Traces, and Audit: Correlating Incidents Without Leaking Secrets

Use **structured logging** with stable fields and bounded content. Example of a failed lease renewal event:

```json
{
  "event": "vault_lease_renew_failed",
  "service": "payment-api",
  "environment": "staging",
  "engine": "database",
  "roleAlias": "payments-readonly",
  "eventSource": "SecretLeaseContainer",
  "failureCategory": "transport",
  "httpStatus": null,
  "attempt": 2,
  "ttlRemainingSecondsEstimate": 92,
  "correlationId": "f37c7ab3-8b2d-4dc1-88d6-4b4f1bb4e750"
}
```

This payload is **illustrative**. `correlationId` belongs to the application trace/job, not a `lease_id` or Vault token. `ttlRemainingSecondsEstimate` should only be logged when a valid TTL source and clock exist; if unknown, log `null` rather than fabricating seconds.

**Never log** `X-Vault-Token`, AppRole `secret_id`, Kubernetes JWT, raw `lease_id`, raw secret paths containing tenant/personal IDs, passwords, Transit ciphertext/plaintext, PKI private keys, unfiltered exception bodies, or raw `event.toString()`. Some events contain a `source` holding tokens or requested secrets; **do not print `source`** to logs.

Vault audit devices log access flows with sensitive fields HMAC-hashed. To investigate, correlate within the timeframe by role/auth mount, operation type, status, and the request ID *actually assigned by Vault, if present*. Do not assume attaching an arbitrary HTTP header will populate a request ID in the audit log. Audit logs have their own access controls and retention; do not treat them as storage for full secret responses.

### What Is a Trace in Background Tasks?

HTTP requests may carry an OpenTelemetry/MDC trace ID. Background renewals, however, **can run with no active HTTP trace**. Do not force every renewal event to inherit the span/request ID of the last business request. Instead, you can:

1. Start an internal trace/span for each renew/rotate cycle if instrumented.
2. Attach **engine**, sanitized **role alias**, **outcome**, **attempt**, and **duration** attributes.
3. Link to a job/deployment/context when a real relationship exists.
4. Never store secrets as span attributes or event payloads.

## 9. Classifying Common Background Failures

| Symptom | Possible Cause | Action Required |
| --- | --- | --- |
| `LoginTokenRenewalFailedEvent` followed by `AfterLoginEvent` | Old token failed to renew, but re-login succeeded | Record self-recovery; **re-check leases under the old token** |
| Repeated `LoginFailedEvent` | Wrong Kubernetes/AppRole/JWT role, expired login credential, Vault unavailable | Verify auth method and workload identity; do not retry infinitely |
| Token renewal receives `403` | Token revoked/expired or ACL/session changed | Check session/token lifecycle and audit logs; never replace with a root token |
| Lease renewal receives `400` | Lease not renewable, invalid/expired lease ID, invalid TTL increment | Inspect sanitized response and backend contract; rotation may be needed |
| Lease renewal receives `403` | Session token lost permissions, wrong namespace/policy | Investigate auth and scope; do not assume it is a network error |
| Lease renewal times out / `5xx` | Transient Vault/backend/network fault | Bounded retry per `LeaseStrategy`; watch remaining TTL |
| `SecretLeaseExpiredEvent` with no successful rotation | Slow scheduler, backend failed to issue new secret, misconfigured renew/rotate | Protect credential consumers; inspect container/scheduler |
| `SecretLeaseRotatedEvent` yet database login fails | Pool still holds old credentials, slow downstream propagation, wrong role | Verify new credentials are actually applied to the datasource |
| Errors spike after rolling restart | Session/leases tied to old instance revoked, improper startup ordering | Inspect container lifecycle, shutdown, and readiness |
| Sudden spike in lease count | Calling `read` on dynamic secrets per request, retries minting new leases | Cache/rotate per valid lifecycle; bound issuance |
| Rising `num_irrevocable_leases` | Vault failed to clean up credentials on the backend | Investigate plugin/target auth, permissions, and network |
| Token renewal events suddenly vanish | Listener unregistered, scheduler stalled/dead, token non-renewable, or no secrets left | Inspect wiring and confirm token configuration instead of concluding "no errors" |

**Background failures can be partially self-healing**, but not every error should be ignored. For instance, successful re-login does not restore database credentials that Vault already revoked; successful credential rotation does not mean all old pooled connections have been replaced.

### 9.1. Retries Can Make Failures Worse

If application code periodically calls `vaultOperations.read("database/creds/my-role")` to "check if Vault is alive", every request **can generate a brand-new dynamic credential**. On timeout, naive retries create even more unused leases. High secret issuance rates cause quota pressure and load on Vault's expiration manager and database user management.

Instead:

- Health checks should use an appropriate read-only health/metadata endpoint at a bounded frequency.
- For dynamic credentials, use `SecretLeaseContainer` or a single lifecycle manager that tracks lease ownership.
- Bound retry budgets, apply backoff/jitter, and limit concurrency in both the Vault client and consumers.
- Never blindly widen permissions or extend token TTLs indefinitely just to silence renewal errors.

## 10. Readiness, Liveness, and Performance Under Vault Dependency

### 10.1. Distinguishing Probes

| Probe | Question It Should Answer | What It Must Not Do |
| --- | --- | --- |
| **Liveness** | Is the JVM process alive and the event loop/scheduler healthy? | Call Vault or mint dynamic secrets every few seconds, causing pod restart loops on Vault outages |
| **Readiness** | Can the service handle business traffic **right now** with valid credentials? | Only check JVM `/actuator/health` while ignoring downstream credentials |
| **Vault dependency health** | Can the Vault/network/auth path serve the required request group? | Read sensitive secrets or root paths to prove health |
| **Lifecycle telemetry health** | Are listeners and renewal loops running within the TTL safety window? | Treat a successful renewal from yesterday as current proof |

Depending on business requirements, readiness may need to fail closed when no valid credentials exist; however, a brief Vault network blip **should not necessarily fail liveness** and trigger a Kubernetes restart storm. If the application serves traffic using valid policy-cached credentials, it can remain ready within that boundary; once the token/lease truly expires, operations depending on the secret must be blocked.

### 10.2. Avoiding Scheduler Starvation

Token and lease renewals share **background scheduling**. In applications with many leases or heavy load:

- Measure `TaskScheduler` queue/lag if instrumented.
- Do not run long I/O tasks or heavy secret-processing callbacks on scheduler threads.
- Size the scheduler thread pool for actual demand; do not share it with CPU-heavy batch jobs if doing so delays renewals.
- Set proper timeouts on the Vault HTTP client so one hung request does not occupy the scheduler indefinitely.
- Check host clock synchronization and network latency; long deployments or GC pauses can delay renewal execution.
- Monitor HA active/standby nodes, rate limits, storage latency, and backend plugins to pinpoint bottlenecks.

A practical case: `expiryThreshold=60s` is insufficient if Vault P99 latency spikes by 20s, JVM GC pauses for 25s, and downstream takes 30s to apply credentials. Measure total time and choose a larger safety window. Do not arbitrarily raise the threshold if the lease TTL itself is smaller than the threshold; adjust TTL/renewal logic together with system load.

## 11. Meaningful Integration Test Scenarios

For this topic, the best tests **observe real events and actual credential validity transitions**. Run them in a sandbox with a test Vault, Spring Boot service, and an appropriate database/cloud mock; use short TTLs so tests complete quickly, and never use production credentials.

| Scenario | Evidence to Verify |
| --- | --- |
| Successful Kubernetes/AppRole login | `AfterLoginEvent` recorded once per actual login, metric increments; token not logged |
| Renewable token approaching TTL | Renewal event emitted and TTL updates per response; Vault requests keep working |
| Token revoked mid-cycle | Corresponding renew/auth error or 403 observed; app re-logins per contract if auth identity remains |
| Successful re-login after renewal failure | New token works; **old leased secrets** are tracked/re-initialized properly |
| Vault becomes unreachable during renewal | `AuthenticationErrorListener` or `LeaseErrorListener` receives background error; metric rises even before HTTP handlers fail |
| Renewable lease | `AfterSecretLeaseRenewedEvent` received; no unexpected new credentials issued |
| Non-renewable lease / max TTL exceeded | Container rotates or emits expired per mode; does not renew infinitely |
| Secret rotation | `SecretLeaseRotatedEvent` fires and downstream client/pool actually uses the new credential |
| Scheduler intentionally slowed in test | Lag/TTL risk detected; expired event may arrive late |
| Dynamic secret path does not exist | `SecretNotFoundEvent` received; distinguished from `403` or network errors |
| Backend revocation fails | Cleanup error observed; Vault irrevocable/expiration error metrics checked if available |
| Two listeners attached to one container | Adding listeners creates no extra leases; verify container is managed only once |
| Application shutdown | Container stops and cleans up per config; revoke events may occur and are not counted as "unexpected" errors |
| Exception response contains secrets | Metrics/logs/traces do not expose bodies, passwords, tokens, or paths with sensitive IDs |

### An End-to-End Test Walkthrough

1. Provision a sandbox Vault with a workload auth method, a short-TTL database credentials role, and a minimal application policy.
2. Register auth/lease listeners **before starting** the Spring Vault lifecycle; expose the app metrics endpoint only on the test network.
3. Start the application, verify `AfterLoginEvent` and `SecretLeaseCreatedEvent` are recorded, and verify database login works with the issued credentials.
4. Wait through a normal renewal cycle; verify `renewed` metrics increment, database requests continue succeeding, and no secrets appear in logs.
5. Simulate Vault becoming unreachable while the scheduler runs; verify background errors are reported via **error listeners**, while alerts reflect remaining TTL.
6. Restore Vault or allow contract-defined re-login; verify leases are renewed/rotated according to mode and the pool/database uses the new credentials.
7. Shut down the application, verify cleanup and backend revocation results, and confirm no unexpected leases or access remain in the test environment.

In tests, do not rely on rigid `Thread.sleep` chains to hit exact event timings. Use `awaitility`/`eventually` conditions with bounded timeouts, while recording actual timings and sanitized payloads. Because events can arrive late, assertions should check the **eventual outcome** within bounds matching the TTL and scheduler.

## 12. Real-World Incident Runbook

When a dashboard reports rising `vault_auth_renew_failed` or `vault_lease_renew_failed`:

1. **Determine scope:** one instance, one role, or the entire cluster? Start with normalized service/environment/engine/role alias tags.
2. **Check the clock:** how many seconds remain on the token/lease TTL and downstream credentials? Has the safety window been breached?
3. **Classify the error:** `403` (auth/ACL), `400` (request/non-renewable), `429/5xx` (rate/HA/backend), timeout/TLS (transport), or scheduler stall.
4. **Inspect Vault health/telemetry:** active/standby, sealed status, `num_leases`, `num_irrevocable_leases`, renewal latency, expiration errors, and recent rollouts.
5. **Inspect consecutive auth/lease events:** did re-login succeed? Did the secret rotate? Has the target client adopted the credential and connected successfully?
6. **Mitigate impact:** reduce unnecessary lease-creating requests; pause jobs repeatedly requesting secrets; protect readiness or fail closed for flows losing credentials.
7. **Controlled recovery:** fix ACL/auth/backend issues, renew/rotate/re-login per contract. Never grant a root token, extend TTLs indefinitely, or pass secrets through logs.
8. **Verify resolution:** one successful Vault call is not enough; observe the next renewal cycle, confirm sufficient TTL margin, confirm backend logins succeed, and verify error rates return to baseline.
9. **Write a postmortem:** first event source, token/lease expiration timestamps, gap between alert and impact, recovery duration, and required monitoring improvements.

### Signals of Reliable Recovery

```text
Vault health stable
      +
Workload login / renew succeeding
      +
Lease renewal or rotation confirmed by Vault
      +
Consumer (DB/cloud service) accepts current credential
      +
Remaining TTL exceeds safety window and background errors drop
      =
Application can serve Vault-dependent functionality per policy
```

## 13. Key Takeaways

- **Token renewal and lease renewal are two separate lifecycles.** Login token expiration can cascade into secret leases even if the client cached a password.
- **Background errors do not necessarily surface through HTTP handlers.** Capture `AuthenticationErrorListener` and `LeaseErrorListener` from the right components.
- **Successful renewal does not prove the consumer swapped credentials.** On rotation, verify the database/client SDK actually uses the new secret.
- **Vault does not push expiration events to Spring Vault.** Events are emitted when the scheduled container detects them, so they can arrive late.
- **Server metrics and application metrics complement each other.** Monitor lease counts, renewal durations, Vault expiration errors, and per-workload failures together.
- **Telemetry must never become a secret leak.** Never log tokens, lease IDs, raw event sources, payloads, or unfiltered exception bodies.
- **Alert on remaining TTL and recovery outcomes.** A single self-recovered blip has a very different impact from sustained failures leading to credential expiration.

## References

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, `SessionLeaseContainer`, events, TTL tuning, and listener registration order.
- [Spring Vault — SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): scheduling, `requestRenewableSecret`, `requestRotatingSecret`, listeners, expiry threshold.
- [Spring Vault — Lease Event Package](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html): list of events and listener interfaces.
- [Spring Vault — LifecycleAwareSessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): token login/renewal and background events.
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `LoginToken`, `TokenAuthentication`, token lifecycle.
- [HashiCorp Vault — Key Metrics for Common Health Checks](https://developer.hashicorp.com/vault/docs/internals/telemetry/key-metrics): `num_leases`, `num_irrevocable_leases`, token renewal latency.
- [HashiCorp Vault — Telemetry Reference](https://developer.hashicorp.com/vault/docs/internals/telemetry/metrics/all): metric catalog, types, and frequencies.
- [HashiCorp Vault — Enable Telemetry](https://developer.hashicorp.com/vault/docs/internals/telemetry/enable-telemetry): collection configuration and backend selection.
- [HashiCorp Vault — Lease and Revocation](https://developer.hashicorp.com/vault/docs/concepts/lease): lease management and expiration/revocation behavior.

**Technical conclusion:** Monitoring token renewals, leases, and background errors in Spring Vault requires combining **auth events + lease events + remaining validity time + Vault-side telemetry + consumer verification**. Only when these signals agree does the application know it truly holds valid credentials and has enough time to recover before the next expiration.
