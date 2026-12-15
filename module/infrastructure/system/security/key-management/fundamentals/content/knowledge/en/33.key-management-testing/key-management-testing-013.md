# Test failure when KMS is unavailable

**Test failure when KMS is unavailable** is the activity of testing application behavior and operational procedures when a Key Management Service cannot serve one or more cryptographic requests. This situation can arise from KMS outages, network disconnections, DNS/TLS errors, throttling, quota exhaustion, misconfigured permissions, regional deployment failures, or failures in the HSM/backend behind KMS.

KMS typically sits on the critical path of data key generation, key unwrapping, data decryption, signing, or verification. When KMS is unavailable, applications may be unable to read historical data, create new protected data, or complete transactions. A secure design must specify which operations may proceed using existing resources, which operations must halt, how bounded retries work, how regional failover operates when supported, and how to recover post-outage.

This lesson belongs to **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Key management testing**. It connects KMS outage testing with the key lifecycle—creation, provisioning, storage, usage, backup, restore, rotation, revocation, and destruction—across symmetric cryptography, asymmetric cryptography, digital signatures, envelope encryption, KMS/HSM, access control, and auditing.

## 1. Why test KMS unavailability?

KMS is both a security dependency and an availability dependency. If an application handles outages poorly, the system can:

- Lose the ability to decrypt data even while ciphertext remains intact.
- Fail to generate new DEKs for encrypting new data.
- Fail to unwrap DEKs stored in backups or object storage.
- Fail to sign transactions or artifacts using private keys inside HSMs.
- Retry infinitely, amplifying load and prolonging the outage.
- Silently switch to software keys or weak algorithms to stay running.
- Return ambiguous errors, leaving operators unable to distinguish outages from permission errors.
- Lose data by committing business state before mandatory cryptographic operations finish.
- Become unrecoverable because key versions or recovery paths were deleted.

Testing defines the boundary between availability and security. Applications should preserve KMS-independent functions where possible while safely halting operations that cannot execute within policy.

## 2. KMS unavailability takes many forms

Do not treat all KMS failures as the same type of outage. Common categories:

| Failure group | Example | Behavior to test |
|---|---|---|
| Service outage | KMS endpoint returns 5xx or is unreachable | Timeouts, bounded retries, alerting, and recovery |
| Network failure | Lost route, firewall block, packet loss | Deadlines, connection timeouts, circuit breakers |
| DNS/TLS failure | Endpoint fails to resolve, certificate or handshake error | Distinguish connectivity errors from authentication errors |
| Throttling/quota | Requests exceed rate limits or quotas | Backoff, jitter, admission control |
| Authentication failure | Expired token, broken workload identity | Refresh identity per policy; do not retry blindly |
| Authorization denied | Principal lacks permission or key policy denies | Fail closed, alert on configuration/permission issues |
| Resource/key error | Wrong key ID, missing version, key disabled | Report exact error; do not treat as outage |
| Backend/HSM issue | Expired HSM session, unavailable partition | Re-establish session or fail per policy |
| Regional failure | KMS region or endpoint unreachable | Failover strictly per tested architecture |
| Partial degradation | One operation or one key fails while others work | Scope blast radius and avoid expanding outage |

An AccessDenied error is not proof that KMS is unavailable. InvalidCiphertext is also not a retryable error. Classifying exceptions accurately prevents masking policy or data bugs behind futile retries.

## 3. Distinguishing control plane and data plane

Some KMS platforms separate administrative APIs from cryptographic operation APIs. The control plane manages keys, policies, aliases, or rotations; the data plane handles encrypt, decrypt, sign, wrap, and unwrap. Depending on the product, the two planes may have separate availability guarantees and endpoints.

For example, creating a new key may fail while operations on existing keys continue working; conversely, the data plane may suffer disruption while administrative APIs still read metadata. Never assume this behavior is identical across vendors.

When designing tests, specify which operation and endpoint is being faulted. Test create/rotate/policy changes separately from encrypt/decrypt/sign/unwrap to know which flows an outage affects.

## 4. Identifying KMS-dependent operations

Build a dependency map for each business flow:

| Operation | Common KMS dependency | Impact if unavailable |
|---|---|---|
| GenerateDataKey | Generate DEK and wrapped DEK | Cannot encrypt new objects without a valid DEK |
| Encrypt | Direct encryption using KMS key | Cannot complete encryption requests |
| Decrypt | Decrypt ciphertext or wrapped DEK | Cannot read KMS-protected data |
| Wrap/unwrap | Protect or unwrap key material | Cannot transfer/recover DEKs |
| Sign | HSM/KMS executes signature | Cannot issue new signatures |
| Verify | May use local public key or verification service | May continue if public key and policy allow |
| Rotate | Create version or update key material | Rotation delayed; track status |
| Backup/restore | Backup packages, KEKs, and recovery APIs | May be unable to create or restore backups |

Not every verify requires KMS. If public keys/certificates are distributed and trusted, applications can verify signatures locally. Likewise, encryption/decryption using an in-memory DEK may continue within policy scope; that does not mean KMS can be bypassed indefinitely.

## 5. Defining security invariants during KMS failures

Before writing tests, define what must hold unconditionally:

- Never export or write private/secret keys to plaintext files to bypass outages.
- Never switch from HSM to software providers outside policy.
- Never downgrade algorithms, key sizes, padding, or data authentication.
- Never skip authorization, tenant scoping, or encryption context checks.
- Never return plaintext before ciphertext/tag authentication succeeds.
- Never log passwords, tokens, DEKs, or plaintext.
- Never mark transactions successful before mandatory cryptographic operations complete.
- Never delete key versions still needed for valid data or backups.
- Any fallback, cache, or failover must be pre-defined and pre-tested.

These invariants ensure tests evaluate not only "does the service still return a response," but whether the system preserves key protection boundaries.

## 6. Fail closed and graceful degradation

**Fail closed** means rejecting sensitive operations when they cannot be verified or executed per policy. For example, if unwrapping a DEK is required to read data while KMS is unavailable and no valid DEK cache exists, the application must return an error rather than unauthenticated data.

**Graceful degradation** means pausing only KMS-dependent paths while independent features continue operating. For instance:

- Public data lookup pages continue serving.
- Users can view unencrypted metadata.
- Ingestion queues buffer jobs for deferred processing if business rules permit.
- Signature verification using trusted public keys continues.
- Data already decrypted legitimately within a session remains usable within time and policy bounds.

Never interpret graceful degradation as dropping cryptographic controls. If an operation strictly requires an HSM private key, the application must report signing unavailability when the HSM is unavailable.

## 7. Fail open can create vulnerabilities

An anti-pattern occurs when an application automatically switches to a local key upon KMS failure:

~~~text
try:
    decrypt_with_kms(ciphertext)
catch KmsUnavailable:
    decrypt_with_local_key(ciphertext)
~~~

If the local key is outside the approved architecture, this fallback can leak key material, introduce out-of-sync key sources, or break audits. Likewise, never skip GCM tag validation, fall back to ECB, disable hostname verification, or accept unverified signatures just to maintain availability.

Fallbacks are valid only with a pre-designed standby backend offering equivalent key identity, policy, protection level, auditing, and recovery. Backend switching must be tested in both failover and failback directions.

## 8. Bounded retries and exponential backoff

Retries help with transient failures such as timeouts, throttling, or recoverable 5xx responses. Never retry infinitely. A standard policy includes:

- Maximum attempt limit.
- Exponential backoff increasing wait intervals after each failure.
- Jitter preventing multiple instances from retrying simultaneously.
- Overall operation deadline encompassing queueing and network time.
- Classification of retryable vs. non-retryable errors.
- Honoring retry-after headers when returned by the service and supported by the SDK.
- Recording attempt counts and outcomes without logging secret data.

Never retry errors like AccessDenied, InvalidCiphertext, invalid parameters, or missing keys, unless service docs explicitly document a recoverable eventual-consistency window.

## 9. Idempotency and safe retries

Retrying an operation with side effects can create duplicate results. For example, key creation or GenerateDataKey requests may spawn extra keys/data keys if the prior request succeeded yet its response was lost.

When APIs support idempotency tokens/request tokens, supply a stable token per logical request. If unsupported, design workflows to query prior outcomes before recreating, or safely manage/discard duplicate artifacts.

Decrypt is normally a read operation, yet still incurs cost and duplicate audit events. Sign can generate multiple signatures or audit records. Never assume every cryptographic operation is unconditionally retryable.

## 10. Timeouts, deadlines, and circuit breakers

Timeouts prevent requests from waiting indefinitely on KMS. Configure separately:

- Connection timeout.
- TLS/handshake timeout.
- Read/response timeout.
- Overall business deadline.
- Token/identity retrieval timeout when identity dependencies can also fail.

Circuit breakers stop sending new requests to KMS once failure rates cross a threshold, allowing backends to recover and avoiding outage amplification. After a cooldown period, half-open probes test whether service has recovered.

Circuit breakers do not replace timeouts or retries. When the breaker is open, applications should return classified errors or enqueue work with bounded capacity. Never hold threads/requests indefinitely while a breaker is open.

## 11. Bulkheads and load shedding

A KMS outage can exhaust thread pools if every request blocks waiting for timeouts. Bulkheads isolate resources per operation group:

- Dedicated pools for KMS-dependent operations.
- Limits on concurrent requests and queue depths.
- Admission control under overload.
- Caps on concurrent retries across all instances.
- Priority for recovery or critical business operations per policy.

Never allow queues to grow unbounded. Queues need capacity limits, TTLs, and overload rejection policies. Rejected work must receive clear status codes so callers can retry later.

## 12. Envelope encryption when KMS is unavailable

In envelope encryption, KMS typically generates a DEK and returns a temporary plaintext DEK alongside a wrapped DEK. The application encrypts data with the plaintext DEK and stores ciphertext plus wrapped DEK.

When KMS is unavailable:

- New DEKs cannot be generated unless another approved valid DEK source exists.
- Stored DEKs cannot be unwrapped to read data unless a valid cached plaintext DEK exists.
- Processing may continue with cached DEKs strictly within policy-permitted TTL, scope, and limits.
- Plaintext DEKs must never be written to disk or logs to extend availability.
- Once cache expires or processes restart, operations depend on KMS again.

~~~mermaid
flowchart TD
    A["Workload needs encryption"] --> B["Request KMS GenerateDataKey"]
    B --> C{"KMS available?"}
    C -- "Yes" --> D["Plaintext DEK + wrapped DEK"]
    D --> E["Encrypt data"]
    E --> F["Store ciphertext + wrapped DEK"]
    C -- "No" --> G["Check permitted DEK cache"]
    G --> H{"Cache valid?"}
    H -- "Yes" --> E
    H -- "No" --> I["Reject / queue per policy"]
~~~

DEK caches must be bounded by time, usage count, tenant, and data scope. Protect caches in memory, prevent cross-tenant sharing, and zeroize on expiration or application shutdown on a best-effort basis. Caching does not supersede key lifecycle or revocation policies.

## 13. DEK caching considerations

Caching plaintext DEKs reduces latency and lets some operations continue during brief KMS outages. The tradeoff is keeping plaintext keys in memory longer, potentially continuing use after KMS permissions were revoked.

Before enabling caching, define:

- Maximum TTL and idle timeout.
- Maximum objects or operations per DEK.
- Scoping by tenant, application, and purpose.
- Behavior when a key is revoked or compromised.
- Whether cache use is permitted during outages or only while KMS is healthy.
- Protection for memory, heap dumps, crash dumps, and swap.
- Cache eviction and auditing of cache usage.

If policy requires every operation to be authorized directly by KMS, never use caches to bypass that policy. Where caching is permitted, outage tests must verify exact TTLs and post-expiration behavior.

## 14. Decrypting historical data when KMS is unavailable

For already-encrypted data, applications typically must unwrap the DEK with the KEK in KMS. If KMS is unavailable and no valid cached plaintext DEK exists, the application cannot decrypt.

Tests must verify:

- Ciphertext stays intact and is not overwritten with empty data.
- Wrapped DEKs and key IDs/versions are preserved for later retries.
- No partial plaintext is returned before AEAD authentication completes.
- APIs return appropriate transient errors or pending statuses.
- Once KMS recovers, the same object decrypts successfully.
- No fallback to another key with a wrong version or tenant.

With AES-GCM, never release plaintext to callers prior to successful tag verification. For streaming decryption, design buffering/commits so unauthenticated data is never consumed as valid output.

## 15. Signing and verification when HSM/KMS is unavailable

If the private signing key resides in an HSM/KMS, signing typically requires the backend to execute the operation. When the backend is unavailable, transactions or artifacts needing signatures must halt or enqueue per business rules. Never use a standby local private key unless explicitly approved by architecture.

Verification can continue locally if public keys/certificates are already available and valid. However, checking certificate status or revocation may depend on separate OCSP/CRL services; tests must distinguish KMS errors from PKI/status service errors.

Never accept a signature merely because KMS is unavailable. Never downgrade algorithms or skip certificate path validation to push transactions through.

## 16. Multi-region and failover

Some platforms support multi-region keys, replicas, or regional endpoints. Failover is safe only after verifying:

- Keys in the standby region are truly compatible with the needed ciphertexts and key versions.
- Replication has completed and policies are synchronized.
- Principals/roles in the standby region hold matching permissions.
- Encryption contexts, tenants, and key purposes remain unchanged.
- Audit events are recorded in both regions and can be correlated.
- Quotas, latency, and network paths have been tested.
- Failback workflows do not overwrite or lose data.

Never assume two keys with identical aliases in two regions share identical key material. Never assume every KMS allows decrypting ciphertexts across regions. Use multi-region/key replication models explicitly supported by vendor documentation.

## 17. Backups and recovery during KMS outages

KMS outages can fail backup jobs or restore jobs:

- Backups needing KMS to generate/wrap DEKs.
- Restores needing KMS to unwrap DEKs or recover key packages.
- HSM backups potentially requiring quorum/operators and compatible hardware.
- Old key versions needing retention throughout retention periods.

Never delete ciphertexts or wrapped DEKs while KMS is temporarily unreachable. Never schedule key destruction merely to free resources during an incident. Recovery plans must record key ID/version, backend, region, owner, approver, and KMS recovery procedures.

Restore drills must test healthy KMS, primary KMS unavailable, and activating the recovery backend per procedure.

## 18. Java: application-layer KMS error handling

In Java, KMS SDKs or providers typically wrap service errors in specific exceptions; JCA engines may throw GeneralSecurityException, InvalidKeyException, or ProviderException depending on backend. Never classify outages solely by exception message strings.

Map errors in the KMS adapter into clear categories:

| Application group | Example | Handling strategy |
|---|---|---|
| Transient unavailable | Timeouts, connection resets, 5xx responses | Bounded retry, circuit breaker, and alert |
| Throttled | Rate limit or temporary quota | Backoff, load shedding, and bounded queueing |
| Access denied | IAM/key policy denial | Fail closed, fix permissions via change process |
| Invalid request | Wrong key ID, context, or parameters | Do not retry blindly; fix request |
| Key state | Disabled, pending deletion, or not found | Halt operation and inspect lifecycle |
| Integrity/authentication | Invalid tag or invalid ciphertext | Do not retry other keys; handle as invalid data |

Adapters should not throw a single generic exception for all failures. Callers need to know whether an operation is retryable without receiving secret values or credential details.

## 19. Java example: bounded retries

The snippet below illustrates an adapter with classified exceptions. Interfaces/exceptions are hypothetical application types; map them from your actual KMS SDK in implementation:

~~~java
import java.util.concurrent.ThreadLocalRandom;

interface KmsClient {
    byte[] decrypt(byte[] wrappedDek) throws KmsException;
}

class KmsException extends Exception {
    KmsException(String message) { super(message); }
}

class KmsUnavailableException extends KmsException {
    KmsUnavailableException(String message) { super(message); }
}

class KmsThrottledException extends KmsException {
    KmsThrottledException(String message) { super(message); }
}

class KmsAccessDeniedException extends KmsException {
    KmsAccessDeniedException(String message) { super(message); }
}

byte[] decryptWithRetry(KmsClient kms, byte[] wrappedDek)
        throws KmsException, InterruptedException {
    final int maxAttempts = 3;
    KmsException lastFailure = null;

    for (int attempt = 0; attempt < maxAttempts; attempt++) {
        try {
            return kms.decrypt(wrappedDek);
        } catch (KmsUnavailableException | KmsThrottledException ex) {
            lastFailure = ex;
            if (attempt == maxAttempts - 1) {
                break;
            }

            long ceilingMillis = 100L * (1L << attempt);
            long delayMillis = ThreadLocalRandom.current()
                    .nextLong(ceilingMillis / 2, ceilingMillis + 1);
            Thread.sleep(delayMillis);
        }
    }

    throw lastFailure;
}
~~~

This example retries only transient errors up to a finite attempt count. In real applications, add overall deadlines, per-request timeouts, metrics, and cancellation. AccessDenied, invalid ciphertext, invalid parameters, and key state errors must never be placed in the retryable group. Callers must handle final failures per policy rather than switching to local keys.

## 20. Never use JCA provider fallback to bypass outages

If an application requires an HSM provider for signing, an HSM error must never make code silently select a software provider:

~~~java
Provider hsmProvider = Security.getProvider("ApprovedHsmProvider");
if (hsmProvider == null) {
    throw new GeneralSecurityException("Required HSM provider unavailable");
}

Signature signer =
        Signature.getInstance("SHA256withRSA", hsmProvider);
signer.initSign(hsmPrivateKey);
signer.update(payload);
byte[] signature = signer.sign();
~~~

Provider and algorithm names are examples. If the provider is unavailable or the operation fails, the application must return a classified error. Standby providers may be used only when approved with explicit key, policy, audit, protection level, and transition procedures.

## 21. Health checks and readiness

Do not call KMS continuously from every instance's liveness probe. That can generate heavy traffic, trigger throttling, and worsen outages.

Distinguish:

- **Liveness:** the process is alive and event loops/thread pools are responsive.
- **Readiness:** the instance can serve current traffic per dependencies and policies.
- **Dependency health:** KMS endpoint status, latency, and error rates from rate-limited probes.

An instance may be alive yet not ready for decrypt-dependent endpoints. If an application serves both KMS-independent and KMS-dependent endpoints, expose capability-based readiness or return separate unavailability statuses for that operation group.

Probes need timeouts, low frequency, jitter, and short status caching. Never treat a passing health probe as a guarantee that the next operation will succeed.

## 22. Observability during outages

During KMS unavailability, log and measure:

- Request counts by operation and outcome.
- Timeouts, 5xx, throttling, AccessDenied, and invalid requests separately.
- Retry attempts, retry exhaustion, and circuit breaker states.
- KMS latency p50/p95/p99.
- Queue depth, rejected requests, and bulkhead saturation.
- DEK cache hits/misses, TTLs, and cache-served operations.
- Key IDs/versions as metadata, with no key material.
- Active region/backend.
- Outage start, recovery, and post-recovery stabilization timestamps.

Logs must never contain plaintext DEKs, KEKs, passwords, tokens, data plaintext, or unnecessary sensitive ciphertexts. Use request IDs to correlate application events with KMS audits.

## 23. Fault injection and test environments

KMS outages can be simulated in several ways:

- Mock/fake KMS returning timeouts, 5xx, throttling, or AccessDenied.
- Test doubles for the KMS client to control failure/recovery sequences.
- Test proxies that reset connections, add delay, or drop packets.
- Test DNS environments returning resolution failures or invalid endpoints.
- HSM simulators or test partitions to test session/backend behavior.
- Controlled blast-radius chaos tests in staging.
- Regional endpoint tests following approved failover procedures.

Never disable production KMS or block production networks to test without an approved change/chaos plan. HSM simulators do not fully reproduce real hardware behavior; compatibility tests on appropriate hardware remain necessary.

## 24. Failure test matrix

A baseline matrix:

| Scenario | Expected outcome | Evidence to collect |
|---|---|---|
| KMS returns 5xx | Bounded retries then reports unavailable | Attempt counts, latency, outcome |
| Network timeout | Deadline honored | Timeout metrics, request IDs |
| DNS/TLS failure | No TLS or endpoint validation bypass | Error class, endpoint metadata |
| Throttling | Backoff/jitter and admission control | Retry-after, queue depth |
| AccessDenied | Fail closed, no blind retries | Principal, key ID, policy decision |
| Key disabled/not found | Reports key state error | Key ID/version, lifecycle event |
| InvalidCiphertext/tag | No plaintext returned, no fallback key switch | Integrity failure, request ID |
| KMS outage on GenerateDataKey | No new data created with unapproved keys | Job state, idempotency token |
| KMS outage on DEK unwrap | Cache used only if permitted by policy; otherwise fail | Cache state, key version |
| HSM session expired | Re-authenticate per policy or fail | Session event, backend outcome |
| Primary region unavailable | Failover per tested configuration | Region, key identity, audit |
| Recovery | Operations resume and old data readable | End-to-end test, audit trail |

Each test must verify API responses, persisted data, audit events, and business state. Never assert only that HTTP 503 or an exception was thrown.

## 25. Testing post-outage recovery and restoration

When KMS recovers, applications must resume normal operations without compounding failures:

1. Confirm endpoints and identities are working.
2. Verify circuit breakers transition to half-open and then closed per policy.
3. Run probes or test operations on approved test keys.
4. Drain queues at controlled rates to avoid traffic spikes.
5. Verify older requests respect idempotency and create no duplicates.
6. Decrypt data created prior to the outage.
7. Complete pending operations or report clear failure states.
8. Verify audit events were not lost or severely reordered.
9. Verify DEK caches expire and flush per policy.
10. Monitor error rates after breakers close.

Never reopen full traffic simultaneously if KMS has just recovered while quotas or HSM capacity remain constrained. Use gradual ramp-up and monitor latency.

## 26. Testing rotation during outages

If a rotation job starts right as KMS becomes unavailable, verify:

- Whether the new key version was created.
- Which version is active.
- Whether consumers have received the new version.
- Whether the job can safely resume or must roll back.
- Whether duplicate keys are created on retries.
- Whether old key versions can still decrypt historical data.
- Whether the rotation schedule was erroneously marked successful.

Never mark rotation successful merely because the job started. Update status to complete only after verifying the new version works and consumers migrated as planned.

## 27. Operational runbook when KMS is unavailable

A runbook should specify:

1. Identify affected KMS services, regions, endpoints, and operations.
2. Distinguish outages from throttling, authentication, authorization, and key state errors.
3. Check vendor status sources and internal telemetry.
4. Engage the incident owner and notify per internal procedures.
5. Trip circuit breakers or shed traffic if needed.
6. Maintain fail-closed posture for sensitive operations.
7. Use only policy-approved caches/failover paths.
8. Never export keys or switch arbitrarily to software providers.
9. Monitor queues, retries, quotas, and HSM sessions.
10. Post-recovery, run recovery verification and drain pending jobs.
11. Inspect audits, key versions, backups, and rotation states.
12. Record timeline, impact, and post-incident improvements.

Runbooks must specify who is authorized to trigger failover, which keys are used, valid target regions, and how to fail back to primary.

## 28. Common testing mistakes

- Testing only KMS 5xx while omitting DNS, TLS, throttling, and AccessDenied.
- Retrying infinitely or retrying every exception.
- Omitting overall request deadlines.
- Not checking duplicates when responses are lost after operation completion.
- Allowing fallbacks to software keys or default providers.
- Caching plaintext DEKs without TTLs or scopes.
- Failing to test post-outage data decryptability.
- Skipping KMS/HSM regional failover tests.
- Running health checks that call KMS excessively.
- Skipping queue saturation and recovery traffic spike tests.
- Failing to verify audit events and key versions after interrupted rotations.
- Checking only exceptions without inspecting side effects and stored data.

## 29. Test design checklist

Before releasing a KMS-dependent system, confirm:

- [ ] Dependency map covers GenerateDataKey, encrypt, decrypt, sign, unwrap, backup, and restore.
- [ ] Outage, network, DNS/TLS, throttling, auth, authorization, and key state failures are classified.
- [ ] Security invariants and fail-closed behaviors are defined.
- [ ] No out-of-policy fallback to software keys or weak algorithms.
- [ ] Retries use bounded attempts, exponential backoff, jitter, and deadlines.
- [ ] Non-retryable errors such as AccessDenied/InvalidCiphertext are classified separately.
- [ ] Side-effecting operations use idempotency or duplicate prevention.
- [ ] Circuit breakers, bulkheads, and queues are bounded.
- [ ] DEK caches enforce TTL, scope, memory protection, and revocation policies.
- [ ] Multi-region/failover uses tested key identities and policies.
- [ ] Backup/restore preserves exact key versions and recovery paths.
- [ ] Java adapters map exceptions by category rather than message strings.
- [ ] Health checks do not impose excessive KMS load.
- [ ] Metrics and audits contain no key material or plaintext.
- [ ] Fault injection covers timeouts, 5xx, throttling, DNS/TLS, and HSM sessions.
- [ ] Post-outage recovery tests cover queue draining and historical data.
- [ ] Runbooks and owners exist for failover/incidents.

## 30. KMS outage evaluation checklist

When an outage occurs, confirm:

- [ ] Which operations and key IDs/versions are impacted?
- [ ] Is the error unavailable, throttled, denied, invalid request, or key state?
- [ ] Did applications stay within retry limits and did breakers trip properly?
- [ ] Did any operations complete while callers lost responses?
- [ ] Were any duplicate keys/data keys or transactions created?
- [ ] Did DEK caches honor TTL, tenant scoping, and policy?
- [ ] Were there any unauthorized fallbacks or key material written to disk/logs?
- [ ] Are ciphertexts, wrapped DEKs, and key versions still intact?
- [ ] Did failover preserve exact key identities, policies, and audits?
- [ ] Post-recovery, is old data decryptable and are queues draining cleanly?
- [ ] Are rotation/backup/restore jobs in consistent states?
- [ ] Have audit evidence, timeline, and remediation actions been preserved?

Testing KMS unavailability must prove applications maintain key protection boundaries when dependencies fail. Systems may degrade functionality, perform bounded retries, or use approved caches/failovers, yet must never lower security posture to remain available. Tests must cover every operation, failure mode, outage behavior, and recovery sequence while verifying data, key versions, audits, and business states after every scenario.
