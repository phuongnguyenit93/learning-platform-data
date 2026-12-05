# Binding expiration, expiresAt, and renewBefore according to actual capabilities

A service binding may grant access permissions for a fixed period of time. For example, a broker creates a database user for an application and wants the credentials to remain valid for only 24 hours, or issues a token to a workload with a 30-minute lifetime. When managing a binding as a lease, the broker needs to know when it expires, when renewal begins, and how to revoke credentials if renewal fails.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the concepts `expiresAt` and `renewBefore` help model the binding lifetime and the lead time for action before the lease ends. However, you must clearly distinguish the broker's internal model from the Open Service Broker API (OSB API) contract: the standard OSB API does not define generic fields named `expiresAt`, `renewBefore`, or a renew service binding endpoint. A broker can only implement automatic renewal via its own mechanism, provider capabilities, or an extension agreed upon between the platform and broker. Do not advertise a renewal capability that the provider or platform does not actually support.

## 1. What is a binding lease?

A binding lease is the duration for which a binding is permitted to use its issued credentials or access permissions. A lease can apply to tokens, database users, access keys, certificates, or provider-managed access permissions.

A time-bounded binding typically has these milestones:

- `createdAt`: timestamp when the broker created the binding.
- `expiresAt`: timestamp when the lease expires per policy.
- `renewBefore`: duration before `expiresAt` when the broker begins renewal processing.
- `renewAt`: scheduled timestamp to begin renewal, typically computed as `expiresAt - renewBefore`.
- `lastRenewedAt`: timestamp of the most recent successful renewal.
- `renewalStatus`: status of the current or most recent renewal attempt.

For example, credentials are issued at 10:00 with a 24-hour TTL. If `renewBefore` is 30 minutes, the broker schedules renewal around 09:30 the next day. This timestamp is the threshold to begin processing, not a guarantee that renewal will always complete right at that moment.

The lease belongs to the binding, not the service instance. A PostgreSQL instance may exist for months while application A's binding expires after one day and application B's binding remains valid. Binding expiration does not imply deleting the database or deprovisioning the instance.

## 2. expiresAt and renewBefore

`expiresAt` should be stored as an absolute timestamp with timezone, preferably UTC/`Instant`. Do not store expiration timestamps as timezone-less date-time strings or rely solely on a single JVM's clock.

`renewBefore` should be clearly defined as a duration (`Duration`) prior to expiration. From that, the broker computes:

\[
renewAt = expiresAt - renewBefore
\]

Example:

```yaml
broker:
  binding-lease:
    default-ttl: 24h
    renew-before: 30m
    renewal-retry-delay: 2m
    renewal-max-attempts: 5
    expiry-grace-period: 5m
```

These are application-defined settings, not standard Spring Boot or OSB API properties. The meaning of these values must be verified against each provider and plan. Some credentials cannot be renewed; some providers allow extending TTL; others only support creating new credentials and then revoking the old ones.

Example Java model:

```java
import java.time.Duration;
import java.time.Instant;

public record BindingLease(
        Instant createdAt,
        Instant expiresAt,
        Duration renewBefore,
        Instant lastRenewedAt
) {
    public Instant renewAt() {
        return expiresAt.minus(renewBefore);
    }

    public boolean renewalDue(Instant now) {
        return !now.isBefore(renewAt()) && now.isBefore(expiresAt);
    }

    public boolean expired(Instant now) {
        return !now.isBefore(expiresAt);
    }
}
```

In production, validate that `renewBefore` is positive, smaller than the TTL, and large enough for the provider to finish renewal. If `renewBefore` equals or exceeds the TTL, the lease may be marked due for renewal immediately upon creation. Also check for overflow and maximum TTL limits per service policy.

## 3. How far does the standard OSB API go?

The OSB API defines binding creation and deletion operations, typically:

- `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` to create a binding.
- `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` to unbind.

The create binding response may contain `credentials` and specialized fields such as `syslog_drain_url`, `route_service_url`, or `volume_mounts` depending on the service type. The `credentials` object can contain broker-defined fields, but platforms do not automatically understand arbitrary custom attributes.

The standard OSB API does not provide a generic endpoint like `POST /service_bindings/{id}/renew`, nor does it define `expiresAt` or `renewBefore` as standard fields in the service binding response. Therefore:

1. `expiresAt`, `renewBefore`, `renewAt`, and lease states can remain internal data inside the broker.
2. If the platform needs to know the expiration time, the broker and platform must agree on an extension or custom convention, such as an attribute inside `credentials` that consumers can read.
3. Without custom integration, the platform cannot be assumed to automatically renew or update credentials merely because the broker stores `expiresAt`.
4. A renewal performed by the broker with the provider does not mean the application has received the new credentials.

Do not place a custom field in the response and treat it as a portable feature across all platforms. Verify how Cloud Foundry, Kubernetes controllers, or specific adapters handle extension fields before depending on them.

## 4. Checking the provider's actual capabilities

Before enabling leases, the broker must know which operations the provider supports. They can be categorized as:

| Provider capability | How the broker manages the lease |
|---|---|
| Credentials have TTL and provider auto-expires them | Store `expiresAt`, track expiration time, and provision new credentials if needed. |
| API exists to extend the same credentials | Call the extend API before `renewAt`, confirm the new TTL, then update state. |
| Only supports creating new credentials | Create replacement credentials, update the delivery path to the consumer, then revoke old credentials. |
| Only supports revoke, no TTL/renew | The broker can proactively revoke on schedule if a reliable scheduler exists; do not claim provider auto-expiration. |
| Cannot identify or revoke credentials | Do not enable automatic leases for that binding type without an alternative control layer. |

Some systems only allow changing a database user's password without supporting two concurrent passwords. Changing the password immediately can cause the running application using the old password to lose connectivity before receiving the new details. In this case, design credential rotation with an overlap phase, create a new user, use a credential proxy, or coordinate a workflow with the platform/application.

If the provider lacks renewal capability, the broker can still manage `expiresAt` internally and proactively revoke when due. However, that is a broker-enforced expiration policy, not a native provider lease. A durable worker, recovery mechanism, and alerts if the scheduler stops running are required.

## 5. Lifecycle of a binding lease

A basic flow starts when the platform calls PUT binding:

1. Broker authenticates the request and checks the service instance, plan, consumer, and bind permissions.
2. Broker determines the TTL policy by service/plan and tenant policy.
3. Provider creates credentials with a TTL, or the broker creates credentials under its own management mechanism.
4. Broker saves the binding record, secret reference, and lease (`createdAt`, `expiresAt`, `renewBefore`, `renewAt`).
5. Broker returns the binding response per OSB API; include expiration details in extensions/credentials only if the platform has agreed on how to consume them.
6. Scheduler/worker finds leases due for renewal.
7. Broker renews or rotates credentials, verifies the outcome, and updates the lease.
8. If renewal fails, broker applies retries, a grace period, or revocation per policy.

General diagram:

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant DB as Binding Store
    participant Worker
    participant Provider

    Platform->>Broker: PUT service binding
    Broker->>Provider: Create scoped credential
    Provider-->>Broker: Credential + provider expiry (if supported)
    Broker->>DB: Save binding + expiresAt + renewAt
    Broker-->>Platform: 201 Created + binding response
    Worker->>DB: Find leases due for renewal
    Worker->>Provider: Extend or rotate credential
    Provider-->>Worker: Renewal result
    Worker->>DB: Persist new expiry and renewal state
    Platform->>Broker: DELETE service binding (when unbound)
    Broker->>Provider: Revoke binding credential
    Broker->>DB: Mark binding revoked
```

## 6. State machine for a binding lease

Separate binding state from renewal attempt state. Example internal state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: binding created
    ACTIVE --> RENEWAL_DUE: now >= renewAt
    RENEWAL_DUE --> RENEWING: worker claims lease
    RENEWING --> ACTIVE: renewal succeeds
    RENEWING --> RENEWAL_RETRY: transient failure
    RENEWAL_RETRY --> RENEWING: retry due
    RENEWING --> RENEWAL_FAILED: attempts exhausted
    RENEWAL_FAILED --> ACTIVE: manual recovery succeeds
    RENEWAL_FAILED --> EXPIRING: grace period ends
    ACTIVE --> EXPIRING: expiresAt reached
    EXPIRING --> EXPIRED: lease expired
    EXPIRED --> REVOKING: revoke credential
    REVOKING --> REVOKED: provider confirms revoke
    ACTIVE --> UNBINDING: platform DELETE
    UNBINDING --> REVOKED: credential revoked
    REVOKED --> [*]
```

This is an illustrative state machine; a system may use fewer states. Clearly define:

- `ACTIVE`: credentials are currently valid.
- `RENEWAL_DUE`: reached the threshold requiring renewal.
- `RENEWING`: a worker is actively performing renewal.
- `RENEWAL_RETRY`: the renewal attempt failed transiently and is scheduled for retry.
- `RENEWAL_FAILED`: cannot renew automatically within configured limits.
- `EXPIRING`/`EXPIRED`: reached expiration per policy.
- `REVOKING`/`REVOKED`: broker is revoking or has revoked credentials.
- `UNBINDING`: platform requested unbind; cancel renewal schedule and revoke credentials.

An `EXPIRED` binding may retain its record for auditing/idempotency. Do not delete the entire record right when the lease expires, because the broker needs to know which credentials to revoke and which retry requests reference that binding.

## 7. Extending the same credentials vs. rotating credentials

Both operations are often loosely called renewal, yet they have different consequences.

### Extending TTL of existing credentials

If the provider supports an API to extend the lifetime of the same credentials, the broker calls that API before `renewAt`, checks that the provider confirms the new TTL, and updates `expiresAt`. Consumers continue using the same credential values without secret redistribution, provided the provider truly preserves the credentials.

### Rotating to new credentials

If the provider only supports creating new credentials, the broker must manage the transition:

1. Create new credentials with equivalent or updated permissions.
2. Store the new secret safely and verify the new credentials work.
3. Distribute the new credentials through a channel the platform/consumer actually supports.
4. Wait for confirmation or an appropriate transition period.
5. Revoke old credentials after the consumer has switched over.
6. Update `expiresAt`, `lastRenewedAt`, and binding state.

If the platform only delivers credentials once via the PUT response and has no secret refresh mechanism, the broker cannot silently swap credentials inside a running application. Options include using a credential proxy/gateway whose backend secrets can rotate, using a custom secret synchronization mechanism agreed upon with the platform, or requiring consumers to re-bind through a supported workflow. Never revoke old credentials before having a way to guarantee the consumer receives and can use the new credentials.

## 8. Durable scheduler and worker in Spring

Spring Scheduling can trigger scanning for due leases, but you should not rely on an `@Scheduled` job backed only by one replica's memory. Brokers typically run multiple instances; multiple workers could see the same lease and renew it concurrently.

A reliable design:

- Store `expires_at`, `renew_at`, `lease_state`, `next_attempt_at`, and `attempt_count` in the database.
- Scheduler periodically queries for due records.
- Workers claim each record using a row lock, lease lock, or versioned compare-and-set.
- Persist the operation/renewal attempt before calling the provider.
- Call the provider with a stable idempotency key if supported by the API.
- Persist the provider result and new expiration inside a transaction after confirmation.
- If a worker stops midway, the lease lock expires so another worker can take over.
- Use a transactional outbox if dispatching jobs to a queue without losing work after database commit.

Configuration example:

```yaml
broker:
  binding-lease:
    scan-interval: 30s
    default-ttl: 24h
    renew-before: 30m
    renewal-retry-delay: 2m
    renewal-max-attempts: 5
    expiry-grace-period: 5m
```

Component example triggering scans:

```java
@Component
public class BindingLeaseScheduler {
    private final BindingLeaseWorker worker;

    public BindingLeaseScheduler(BindingLeaseWorker worker) {
        this.worker = worker;
    }

    @Scheduled(fixedDelayString = "${broker.binding-lease.scan-interval:30s}")
    public void scanDueLeases() {
        worker.claimAndProcessDueLeases();
    }
}
```

`claimAndProcessDueLeases()` must use an atomic claim mechanism in the datastore. Do not let all replicas run `findDueLeases()` and call the provider directly, as the same binding could be renewed concurrently. For reactive applications, select an appropriate scheduler and client; never block the event loop with JDBC or blocking SDKs.

## 9. Time handling and clock skew

Credential lifetimes depend on clocks. If replicas have clock skew, a worker might renew too early or too late. You should:

- Store UTC `Instant` in the database.
- Synchronize server clocks via NTP or the platform's time service.
- Inject a `Clock` into domain services for time-based testing.
- Use the timestamp returned by the provider as the source of truth when the provider returns a reliable expiry timestamp.
- Include a safety buffer for network latency, queue delay, and clock skew.
- Never use timezone-less `LocalDateTime` to decide credential revocation.
- Check the provider's expiry after renewal; do not blindly add TTL to current time if the provider returned a different expiry.

Example:

```java
Instant now = clock.instant();
Instant renewAt = lease.expiresAt().minus(lease.renewBefore());

if (!now.isBefore(renewAt)) {
    renewalService.schedule(lease.bindingId());
}
```

This snippet only checks the time condition. Claiming the lease, preventing duplicate processing, and updating state must happen inside an atomic repository/worker.

## 10. Retries, grace periods, and failed renewals

Renewal can fail due to provider rate limits, timeouts, network errors, expired admin credentials, or an instance being deprovisioned. The broker must classify errors:

| Error type | Handling approach |
|---|---|
| Transient timeout/network error | Retry with exponential backoff and jitter. |
| Rate limit | Respect `Retry-After` if returned by the provider, and throttle call rates. |
| Provider rejects due to admin credentials | Stop blind retries, emit operational alert. |
| Binding already unbound | Cancel renewal; do not recreate credentials. |
| Instance is deprovisioning | Stop renewal and coordinate with the cleanup flow. |
| Credentials cannot be renewed | Switch to rotation or report renewal unsupported. |
| Retries exhausted | Mark `RENEWAL_FAILED`, apply grace policy, and alert. |

A grace period is the window after `expiresAt` during which the broker allows recovery processing before revoking or marking the binding invalid. A grace period is meaningful only if the provider keeps credentials active or has an equivalent control mechanism. If the provider automatically invalidates tokens strictly at expiry, the broker cannot extend validity via an internal grace period.

Policy on renewal failure must be clearly published: retain old credentials until expiry, attempt rotation, notify the platform through an agreed extension, or revoke on expiration. Never extend `expiresAt` in the database solely to hide a provider failure; the expiry stored in the broker must reflect the real lifetime guaranteed by the provider.

## 11. Coordinating with unbind and deprovision

Renewal may run right as the platform sends DELETE binding or deprovision instance. The broker must synchronize these flows:

- When unbind starts, transition the binding to `UNBINDING` and prevent workers from claiming new renewals.
- If a worker already claimed the lease, use version/state checks before writing results; never let renewal transition an unbound binding back to `ACTIVE`.
- Revoke the binding's credentials and verify the result per the unbind contract.
- Cancel pending renewal jobs or mark them invalid.
- When the instance transitions to `DEPROVISIONING`, halt renewals for all bindings belonging to the instance and execute proper cleanup ordering.
- Never let renewal create new credentials after instance deprovision has begun.

Optimistic locking can be used on the binding record. For example, a worker reads `version=5`, while unbind updated the record to `version=6`; the worker can commit only if the version is still 5 and the state still permits renewal. Otherwise, the worker discards the result or performs a compensating revoke of any newly created credentials.

## 12. Idempotency and recovery after restart

A renewal attempt may be resent due to a worker restart or timeout. To avoid issuing multiple credentials:

1. Use binding ID combined with renewal generation/sequence as the operation key.
2. Persist a single renewal attempt per generation.
3. Send a stable idempotency key to the provider if supported by the API.
4. If the provider created credentials but the broker lost the response, look up by external operation ID or idempotency key before recreating.
5. Save the new secret into the secret manager before marking renewal successful.
6. Advance `expiresAt` only after the provider confirms the new TTL or the new credentials are ready.
7. On unbind, invalidate the current generation so stale workers cannot write state back.

Do not store raw secrets inside the renewal attempt record. The record should keep only the operation ID, provider resource ID, secret reference, status, and sanitized error code.

## 13. Example models and lease handling service

A domain model can separate binding data from the lease:

```java
public record BindingLeasePolicy(
        Duration ttl,
        Duration renewBefore,
        Duration retryDelay,
        Duration gracePeriod,
        int maxAttempts
) {
    public BindingLeasePolicy {
        if (ttl == null || ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        if (renewBefore == null || renewBefore.isNegative()
                || renewBefore.isZero() || renewBefore.compareTo(ttl) >= 0) {
            throw new IllegalArgumentException("renewBefore must be positive and less than ttl");
        }
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be at least one");
        }
    }
}
```

Service creating a lease when the provider returns a result:

```java
public BindingLease createLease(Instant providerExpiresAt,
                                BindingLeasePolicy policy,
                                Clock clock) {
    Instant now = clock.instant();
    Instant expiry = providerExpiresAt != null
            ? providerExpiresAt
            : now.plus(policy.ttl());

    if (!expiry.isAfter(now)) {
        throw new IllegalStateException("Provider credential is already expired");
    }

    return new BindingLease(now, expiry, policy.renewBefore(), null);
}
```

If the provider returns an expiry, use that confirmed value rather than assuming the TTL is always strictly exact. If the provider does not return an expiry but API docs guarantee the TTL starts at creation time, the broker can compute it from when the provider confirms credential creation. Clearly document the source of the expiry so operations understands its reliability.

## 14. Observability and alerting

Leases need sufficient metrics and logs to detect soon-to-expire credentials or workers falling behind schedule:

- Number of active bindings by service/plan and lease state.
- Number of leases due within the upcoming window.
- Count of successful/failed renewals and retry rates.
- Lag from `renewAt` until a worker begins processing.
- Number of expired bindings not yet revoked.
- Age of operations stuck in `RENEWING`.
- Number of credential rotations awaiting consumer/platform confirmation.

Logs should include binding ID, instance ID, renewal generation, and standardized error codes. Do not log passwords, tokens, directly accessible secret references, or provider responses containing credentials. Metric labels should not use binding ID due to high cardinality and potential tenant identifier leakage.

Alert when:

- A lease is close to expiration without being claimed.
- Renewal failures exceed thresholds.
- Worker backlog causes `renewAt` to lag significantly.
- Credentials expired without provider confirmation of revocation.
- A replica repeatedly loses lease locks or encounters renewal conflicts.

## 15. Testing expiration and renewal

Do not test time-based logic by waiting hours in real time. Inject a `Clock` and use a fixed/mock clock to control timestamps.

Required test cases:

1. Binding is created with TTL and `expiresAt` matching provider/policy.
2. `renewAt` equals `expiresAt - renewBefore` without timezone miscalculations.
3. Before `renewAt`, the worker does not renew prematurely outside policy.
4. At `renewAt`, only one worker claims the lease.
5. When provider extend succeeds, `expiresAt` is updated per the confirmed result.
6. When provider creates new credentials, the new secret is saved before marking success.
7. Rotation does not revoke old credentials before the consumer has a transition path.
8. Retries use the same idempotency key and do not create multiple credentials.
9. Exhausting retries transitions to `RENEWAL_FAILED` and emits an alert.
10. Grace period does not extend lifetime beyond what the provider supports.
11. Concurrent unbind prevents worker renewal and revokes credentials exactly once.
12. Instance deprovision stops renewal for all associated bindings.
13. Worker restarts can recover an in-flight renewal attempt.
14. Logs, traces, and responses contain no secrets.

Example timing calculation test:

```java
Instant createdAt = Instant.parse("2026-01-10T10:00:00Z");
Clock clock = Clock.fixed(createdAt, ZoneOffset.UTC);
Duration ttl = Duration.ofHours(24);
Duration renewBefore = Duration.ofMinutes(30);

BindingLease lease = new BindingLease(
        createdAt,
        createdAt.plus(ttl),
        renewBefore,
        null
);

assertEquals(
        Instant.parse("2026-01-11T09:30:00Z"),
        lease.renewAt()
);
assertTrue(lease.renewalDue(clock.instant().plus(Duration.ofHours(23).plusMinutes(30))));
```

The illustrative test requires importing assertions and `ZoneOffset` in the test class. For worker integration tests, use a simulated provider to verify retries, timeouts, responses lost after side effects, and worker restarts.

## 16. Checklist before enabling binding leases

- Provider supports TTL, extend, rotate, or revoke compatible with the chosen policy.
- `expiresAt` comes from a trusted source and is stored in UTC/`Instant`.
- `renewBefore` is a valid duration smaller than TTL and long enough for processing time.
- OSB API and platforms are not mistakenly assumed to have standard renewal fields/endpoints.
- If the platform needs to know expiry or receive new credentials, custom extensions/integrations are agreed upon and tested.
- Scheduler/worker runs reliably across multiple replicas with claiming/locking and restart recovery.
- Renewal has an idempotency key, bounded retries, and handles unknown-outcome timeouts.
- Rotation retains old credentials until the consumer can use new credentials.
- Unbind/deprovision cancels renewal and prevents stale workers from resurrecting bindings.
- Grace period reflects the provider's true capabilities.
- Metrics, alerts, auditing, and clock/expiry/renewal tests are in place.
- Secrets are never written into standard state databases, logs, traces, or metrics.

Binding expiration is trustworthy only when the broker knows to what extent the provider truly supports TTL, renewal, and revocation. Store `expiresAt` as a confirmed expiration timestamp, use `renewBefore` to start work early enough, coordinate durable workers, and ensure consumers can receive new credentials before revoking old ones. When the platform lacks a standard OSB API renewal mechanism, use an agreed extension or keep the lease as an internal broker policy; never assume every platform automatically understands custom fields.
