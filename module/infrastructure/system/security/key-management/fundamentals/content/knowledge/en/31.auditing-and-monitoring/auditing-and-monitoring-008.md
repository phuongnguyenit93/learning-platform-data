# Failed key access

**Failed key access** is an event where a user, application, or workload fails to access or use a key as requested. Causes may include unauthenticated identities, policy denials, disabled keys, expired credentials, provider errors, or unavailable KMS/HSM services.

A single failed key access does not automatically prove an attack. Errors may stem from misconfiguration, unsynchronized rotation, applications using stale aliases, or infrastructure outages. However, a series of failed accesses—especially targeting multiple keys or sensitive operations—can indicate permission probing, compromised credentials, or a breached workload.

In cryptographic key management, failed key access must be recorded, categorized, compared against normal behavior, and investigated in context. The goal is early detection of anomalies, reducing false positives, safe service recovery, and preserving audit evidence without exposing key material.

## 1. What is Failed key access?

A key access attempt may involve multiple steps: authenticating the principal, checking policy, locating the key by identifier, checking key state, and performing the cryptographic operation. Failure at any step can produce an observable event.

Examples:

- A service calls the KMS to decrypt, but the workload identity lacks `Decrypt` permission.
- An engineer uses an expired credential to access an HSM.
- An application requests a non-existent alias after a key was renamed or switched versions.
- The key is disabled, pending deletion, or revoked by policy.
- A provider cannot reach the HSM due to network issues or device maintenance.
- The KMS rejects requests due to quota exhaustion or throttling.

Distinguish **key access failure** from **cryptographic operation failure**. Access failures typically happen before or during key access authorization checks. Operation failures can occur after access is granted—for example, corrupted ciphertext, invalid AEAD tag, bad parameters, or unsuitable input data. Both error types carry different security implications and investigative paths.

## 2. Common cause categories

| Cause category | Examples | Indicators to check |
|---|---|---|
| Authentication | Expired token, invalid workload identity, rejected client certificate | Principal, issuer, audience, expiration time, auth status |
| Authorization | IAM/key policy denies Decrypt, Sign, or GenerateDataKey | Principal, operation, resource, policy decision, and context conditions |
| Key state | Key disabled, pending deletion, revoked, or not yet active | Key state, time of change, and actor |
| Key identifier | Wrong alias, missing key ID, wrong region/tenant | Key ID, alias, version, account/tenant, and environment config |
| Credential lifecycle | Expired secret lease, revoked grant, unsynchronized credential rotation | Masked lease ID, TTL, credential version, and rotation schedule |
| Provider/HSM | Unregistered provider, locked HSM token, unavailable partition | Provider, device, partition, session, and error code |
| Infrastructure | Network interruption, timeout, quota, throttling, or KMS outage | Request ID, latency, retries, service health, and resource limits |
| Cryptographic input | Wrong algorithm, incompatible key usage, invalid parameter or ciphertext | Algorithm, key usage, parameter profile, and operation type |

A single error message may be insufficient to pinpoint root cause. For instance, `UnrecoverableKeyException` when reading a KeyStore entry may relate to entry password or entry recovery; it does not necessarily mean an IAM policy denied access. Conversely, an `AccessDenied` error from a KMS usually reflects an authorization decision at the target service.

## 3. Distinguishing security failures and operational failures

Proper classification guides the right response:

- **Authentication denied:** principal failed to prove a valid identity. Check tokens, certificates, workload identities, and credential issuers.
- **Authorization denied:** principal was identified but lacks permission for the operation on that key or under the current context.
- **Key unavailable:** key does not exist, is not active, is disabled, or is unavailable in the requested region/partition.
- **Provider/device failure:** application cannot communicate with the provider, HSM, or key-protection device.
- **Transient service failure:** timeout, throttling, quota, or temporary service error.
- **Cryptographic input failure:** key was accessed, yet the operation failed due to invalid data or parameters.

Do not collapse every failure into a generic label like `KEY_ACCESS_FAILED`. Sufficiently granular classification helps security teams spot denied behavior and operations teams isolate configuration or infrastructure bugs. At the same time, information returned to callers can be normalized to avoid leaking key existence or internal policies.

## 4. Telemetry sources and audit events

Do not rely solely on application logs. A key management system typically has multiple event sources:

- **Application log:** which key and operation the application requested, and at which layer the request failed.
- **KMS audit log:** key management service records principal, API operation, resource, decision, and request ID.
- **HSM audit log:** device or partition logs sessions, users, cryptographic commands, failed logins, and configuration changes.
- **Identity provider:** failed logins, token issuance, MFA, federation, and identity changes.
- **Secret manager:** secret accesses, lease issue/renew/revoke, credential rotation, and backend errors.
- **Infrastructure telemetry:** network timeouts, service health, throttling, quotas, process restarts, and provider errors.

Audit logs emitted by KMS/HSM are usually primary evidence of how the target service received and processed the request. Application logs add business context, but can miss events if a process crashes abruptly or fails before logging runs.

Correlate multiple sources via request ID, correlation ID, principal, and timestamp. Do not assume all systems share one request ID; applications may need to generate a correlation ID and log it alongside IDs returned by KMS/HSM.

## 5. Designing an audit event for failed key access

A structured event should answer: who requested, what operation was requested, on which key, where, when, and why it was rejected.

| Field | Meaning |
|---|---|
| `event_time` | Occurrence timestamp in UTC |
| `actor_id` | Authenticated user or workload identity, if identifiable |
| `actor_type` | Human, service account, workload, or system |
| `key_id` | Key identifier or alias per logging policy |
| `operation` | Encrypt, Decrypt, Sign, Verify, GenerateDataKey, Rotate, or Export |
| `result` | Success, Denied, Failed, or Throttled |
| `failure_category` | Authentication, Authorization, KeyState, Provider, Network, Throttling, or Input |
| `reason_code` | Standardized error code from provider or adapter |
| `source` | Application, KMS, HSM, identity provider, or secret manager |
| `environment` | Development, staging, production, or tenant |
| `request_id` | ID from target service if available |
| `correlation_id` | ID linking events across components |
| `policy_context` | Relevant policy version, role, or condition, stripped of sensitive data |
| `source_context` | Workload, host, network zone, or device per policy |

Never log secret values, private keys, passwords, access tokens, plaintext, decrypted data, or sensitive ciphertext in events. Never log entire request bodies if they could contain key material or customer data.

Key IDs and aliases are usually not secret material, yet can still reveal system architecture. Restrict log read permissions and consider encrypting or pseudonymizing identifiers in broadly accessible dashboards. Events should retain enough detail in the protected audit store for investigation when needed.

## 6. Anomalous patterns to detect

A single denial may be user error. Repeated or widespread behavioral patterns carry higher detection value.

| Pattern | May indicate | Investigation direction |
|---|---|---|
| Multiple `AccessDenied` errors from one principal in a short window | Permission probing or misconfigured policy | Check identity, key scope, recent deployments, and request origin |
| One principal sequentially probing multiple key IDs | Resource or alias enumeration | Check list of requested keys and principal permissions |
| A key receiving requests from a workload never seen before | Credential misused elsewhere or architectural change | Verify deployment, workload identity, and network origin |
| Failures clustered right after a rotation | Consumers still using stale credentials, aliases, or key versions | Compare against rotation timing and rollout |
| Multiple principals denied on the same key | Policy changed or key state changed | Inspect change logs, key policies, and key state |
| Failed sign/decrypt off-hours or outside maintenance windows | Unusual privileged activity | Check tickets, JIT grants, approvals, and identities |
| Authentication failures rising simultaneously across services | Credential or identity provider outage | Inspect issuer, tokens, federation, and credential issuance |
| Provider/HSM failures rising across applications | Device or infrastructure issue | Inspect partitions, sessions, network, and service health |
| Principal denied then quickly succeeds with higher privileges | Potential privilege escalation or policy tampering | Correlate grant, policy change, and successful operation events |

Do not trigger alerts solely on raw counts. A legitimate batch job may generate many accesses, while one anomalous `Decrypt` failure on a critical key may demand immediate investigation. Account for key sensitivity, operation, principal, and change context.

## 7. Baselines and alert thresholds

Baselines describe normal key access behavior per workload or user group. They can be built from:

- Keys and operations a principal normally uses.
- Frequency and access times per job schedules.
- Environment, tenant, region, and network zone.
- Success/failure ratios over time windows.
- Number of distinct keys a principal accesses.
- Correlation between requests and deployments, incidents, or maintenance windows.

For instance, a payment service normally calls `Decrypt` on one production key at a steady rate. If the same identity suddenly probes keys across other environments, that is a notable shift. An engineer only accesses keys with a ticket and JIT grant; requests outside approved windows require evaluation.

Thresholds must adjust to scale and risk. Combine time windows, error ratios, principal counts, or distinct key counts while avoiding overly sensitive thresholds that cause alert fatigue. For critical keys, even one denied dangerous operation may warrant an alert before hitting a repetition threshold.

## 8. Designing risk-based alerts

| Level | Example | Recommended response |
|---|---|---|
| Informational | Single alias error in a test environment | Log only, no paging |
| Low | Workload denied due to expired token during matching rollout | Create operational event, monitor trend |
| Medium | Principal repeatedly hits authorization errors on production key | Alert owning service team and review policy |
| High | Unfamiliar principal probes multiple keys or attempts off-hours sensitive operations | Security investigation, consider revoking credentials or grants |
| Critical | Strong signs of probing critical keys, unauthorized policy changes, or failed access paired with suspicious privileged activity | Trigger incident response, isolate principal, and protect key per playbook |

A good alert includes principal, policy-protected key ID, operation, failure category, count, time window, request origin, correlation ID, and link to audit evidence. Never include secrets in alert content.

Group similar events to reduce noise, without collapsing distinctions between different keys or principals. Suppressions must be time-bounded and audited; never permanently mute alerts simply because a workload regularly produces errors.

## 9. Investigation workflow for failed key access

Upon receiving an alert, investigators can follow this sequence:

1. **Confirm the event:** verify timestamp, log source, request ID, and KMS/HSM outcome.
2. **Identify the principal:** which user or workload sent the request; is the identity valid and active?
3. **Identify the target:** do the key ID, operation, environment, and tenant match expected work?
4. **Inspect policy:** was permission denied by key policy, IAM, grant, condition, boundary, or JIT expiration?
5. **Inspect key state:** is the key active, enabled, and permitted for that operation?
6. **Check recent changes:** rotation, policy update, deployment, certificate renewal, secret lease expiry, or provider change.
7. **Compare behavior:** has this principal accessed this key before; did it probe other keys or operations?
8. **Assess severity:** misconfiguration, operational failure, or signs of credential compromise.
9. **Act:** fix configuration if legitimate; if compromise is suspected, revoke credentials/grants, isolate workload, and protect keys per playbook.
10. **Document outcome:** record root cause, evidence, impact scope, and remediation actions.

Do not grant broad permissions just to make errors go away. If the error stems from missing permissions, determine the minimum needed operations, exact principal, and specific resource before updating policies.

## 10. Error handling in Java applications

Java applications should record access outcomes at the boundary of adapters or services calling a KeyStore/KMS. Events must carry safe metadata, and exceptions should be categorized with stable error codes rather than logging raw exception messages that might expose sensitive data.

The example below shows a service wrapping KMS operations. `KeyAccessException` is an application adapter exception; real integrations must map specific SDK/provider exceptions to normalized failure categories.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;

public final class AuditedKeyService {
    public enum Operation {
        SIGN,
        DECRYPT
    }

    public enum FailureCategory {
        AUTHENTICATION,
        AUTHORIZATION,
        KEY_STATE,
        PROVIDER,
        THROTTLED,
        NETWORK,
        UNKNOWN
    }

    public record KeyAccessEvent(
            Instant eventTime,
            String actorId,
            String keyId,
            Operation operation,
            String result,
            FailureCategory failureCategory,
            String reasonCode,
            String correlationId) {
    }

    public interface AuditSink {
        void publish(KeyAccessEvent event);
    }

    public interface KeyBackend {
        byte[] decrypt(String keyId, byte[] ciphertext)
                throws KeyAccessException;
    }

    public static final class KeyAccessException extends Exception {
        private final FailureCategory category;
        private final String reasonCode;

        public KeyAccessException(
                FailureCategory category,
                String reasonCode) {
            super(reasonCode);
            this.category = category;
            this.reasonCode = reasonCode;
        }

        public FailureCategory category() {
            return category;
        }

        public String reasonCode() {
            return reasonCode;
        }
    }

    private final KeyBackend backend;
    private final AuditSink audit;
    private final Clock clock;

    public AuditedKeyService(
            KeyBackend backend,
            AuditSink audit,
            Clock clock) {
        this.backend = backend;
        this.audit = audit;
        this.clock = clock;
    }

    public byte[] decrypt(
            String actorId,
            String keyId,
            String correlationId,
            byte[] ciphertext) throws KeyAccessException {

        try {
            byte[] plaintext = backend.decrypt(keyId, ciphertext);

            try {
                audit.publish(new KeyAccessEvent(
                    clock.instant(),
                    actorId,
                    keyId,
                    Operation.DECRYPT,
                    "SUCCESS",
                    null,
                    null,
                    correlationId
                ));
            } catch (RuntimeException auditFailure) {
                Arrays.fill(plaintext, (byte) 0);
                throw new IllegalStateException(
                    "Unable to record audit for successful decryption operation",
                    auditFailure
                );
            }

            return plaintext;
        } catch (KeyAccessException ex) {
            try {
                audit.publish(new KeyAccessEvent(
                    clock.instant(),
                    actorId,
                    keyId,
                    Operation.DECRYPT,
                    "FAILED",
                    ex.category(),
                    ex.reasonCode(),
                    correlationId
                ));
            } catch (RuntimeException auditFailure) {
                ex.addSuppressed(auditFailure);
            }

            throw ex;
        }
    }
}
~~~

This example records only operation metadata. It logs neither ciphertext, plaintext, keys, nor credentials. `actorId` and `correlationId` must come from a trusted authentication/context layer, never taken directly from unverified client-supplied fields.

In real systems, `AuditSink` must forward events to access-controlled, tamper-resistant storage with fault tolerance. Clearly define behavior when auditing fails: for sensitive operations, you may need to fail closed if evidence cannot be guaranteed; for other systems, a durable queue/outbox with immediate alerts may be appropriate. Never silently swallow audit errors.

KMS/HSM adapters must map SDK/provider-specific exceptions into stable `FailureCategory` and `reasonCode` values. Avoid classifying solely by matching exception message strings, as messages can change across versions or contain data that should not be logged.

## 11. Retries and controlled error handling

Not every failed key access should be retried:

- **Authorization denied:** do not retry continuously. Inspect policies, principal, and scope; retrying will not make permissions appear.
- **Authentication failed:** refresh credentials via valid authentication flows; never loop endlessly with the same token or password.
- **Key disabled or revoked:** halt the operation and verify changes/incidents. Never auto-switch to another key if doing so alters security semantics.
- **Throttling or transient network error:** may retry with exponential backoff, jitter, and bounded attempts.
- **Provider/HSM unavailable:** use health checks, circuit breakers, and approved failover procedures.
- **Invalid cryptographic input:** inspect algorithms, parameters, and data; retrying the same input rarely helps.

Specifically, never fall back to another key or a broad static credential just to make a request succeed. Any fallback behavior must be architecturally defined, permission-scoped, and audited as an explicit decision.

## 12. Storing and protecting audit logs

Key access audit logs carry high investigative value and must be protected as security assets:

- Send logs to a centralized store whose access is separated from log-producing workloads.
- Use append-only or tamper-resistant storage where required by audits.
- Synchronize clocks across applications, identity providers, KMS, and HSMs.
- Restrict log read, export, and delete permissions; audit log access itself.
- Encrypt logs in transit and at rest.
- Set retention per legal, contractual, and internal policy requirements.
- Monitor log gaps, ingestion lag, forwarder failures, and logging configuration changes.
- Prevent key administrators from silently deleting evidence of their own operations.

If logs reside only on application servers, an attacker compromising a host can alter or delete evidence. Forward logs promptly to an independent system and verify pipeline integrity.

## 13. Relationship with key lifecycle and rotation

Failed key access commonly increases during key lifecycle transitions:

- After rotation, consumers may still use stale aliases or key versions.
- When a key is disabled, new requests are denied.
- When certificates or workload credentials expire, KMS/HSM may reject principals.
- When JIT grants reach TTL expiration, subsequent operations are disallowed.
- When keys enter pending deletion, policies may block certain operations.

Correlate audit events with change records and key lifecycle events. For example, a spike in `Decrypt` failures right after rotation may mean an application has not updated its key ID or envelope metadata. The same pattern from an unfamiliar workload targeting many keys may indicate permission probing.

During rotation, track success/failure rates by key version and consumer. When revoking or disabling keys, identify impacted workloads beforehand and create dedicated alerts to distinguish planned administrative actions from unplanned changes.

## 14. Common mistakes and prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating every failure as an attack | False positives, alert fatigue, and missed real incidents | Classify root causes and correlate context |
| Collapsing all errors into one generic code | Difficult investigation and wrong retry behavior | Standardize failure categories and reason codes |
| Logging only in the application | Events lost on process crash or before reaching app logger | Collect audits from KMS/HSM and identity providers |
| Logging secrets or plaintext for debugging | Audit logs become a leakage source | Log only normalized metadata and error codes |
| Retrying authorization denied infinitely | Increases load, masks probing signals | Do not retry policy denials; alert on patterns |
| Auto-falling back to another key | Risk of decrypting or signing with wrong key | Fail safely and require policy-driven decisions |
| Unsynchronized clocks | Skewed investigation timelines | Synchronize UTC and monitor clock drift |
| Not correlating events across systems | Cannot reconstruct causal chains | Use correlation IDs and request IDs |
| Not monitoring log pipelines | Security events lost silently | Alert when ingest delays or log gaps grow |
| Not updating baselines after rotation | False alerts or missed stale-key consumers | Tie monitoring to changes and lifecycle events |

## 15. Safe implementation principles

- Collect failed accesses from applications, identity providers, KMS, HSMs, and secret managers.
- Distinguish authentication, authorization, key state, provider, infrastructure, and cryptographic input failures.
- Emit structured events containing principal, key ID, operation, timestamp, reason code, and correlation ID.
- Never log key material, secrets, tokens, plaintext, or sensitive data.
- Build baselines by principal, key, operation, environment, and job schedules.
- Alert based on risk and behavioral patterns rather than raw error counts alone.
- Never retry authorization denials or revoked keys; retry only transient errors with backoff and limits.
- Never fall back to unapproved keys or credentials outside policy.
- Protect audit logs via centralized stores, restricted read access, time synchronization, and tamper resistance.
- Correlate failed accesses with rotations, JIT grants, policy changes, and key states to reduce false positives.
- Maintain runbooks for investigation, credential revocation, workload isolation, and service recovery.
- Test legitimate denials, permission probing, provider outages, and log pipeline disruptions.

Failed key access is a signal that must be understood in the context of identity, key, operation, and system state. When failures are accurately categorized, audits collected from authoritative sources, anomalous patterns detected, and responses proportional to risk, organizations can separate operational errors from suspicious behavior, protect keys better, and retain required audit evidence.
