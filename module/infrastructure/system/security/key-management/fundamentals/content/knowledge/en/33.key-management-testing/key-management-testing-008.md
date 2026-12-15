# Test key revocation

Revoking keys and credentials is a critical operation in the cryptographic key management lifecycle. However, flipping a record's status to `REVOKED` does not prove that the old secret has lost validity across the entire system. Tokens may still be cached, sessions may remain active, old service secrets may still be accepted by target services, and ciphertexts may still depend on the old key.

**Test key revocation** is the testing category that verifies when a credential, certificate, or key is revoked, all relevant enforcement points reject new usage per policy; revocation state propagates properly; active sessions and caches are handled; data needing preservation remains recoverable as designed; and audits record the full operation without leaking secrets.

In the Security Key Management Fundamentals module, testing must connect to the full key lifecycle: generation, provisioning, storage, usage, rotation, revocation, backup, recovery, and destruction. Distinguish revoking passwords, API tokens, service secrets, certificates, signing keys, KEKs, and DEKs, because each has different enforcement points and consequences.

## 1. Objectives of key revocation testing

A revocation test suite must answer these questions:

- Is the revoked credential or key version rejected on its next attempted use?
- Do all API gateways, resource servers, workers, replicas, and regions receive the updated state within the target window?
- Are existing access tokens, refresh tokens, session cookies, or connections handled per policy?
- Can a new credential replace the old credential without disrupting valid workloads?
- Is data encrypted under the old key still readable during the transition window?
- Is a compromised key blocked from both new operations and normal workflows?
- Are repeated revocations safe, idempotent, and immune to state reversal?
- Do audit events accurately record actor, resource, reason, timestamp, and outcome?
- Do logs, responses, and telemetry avoid containing key material, passwords, tokens, or plaintext?

The expected result is not just the revocation API returning HTTP 200. Tests must prove the old credential is actually rejected at the authentication or cryptographic execution point, state propagates, and no bypass path continues accepting copies of the old credential.

## 2. Distinguishing revoke, disable, expire, rotate, and destroy

Before writing tests, determine the exact operation being tested:

| Action | Meaning | Evidence to verify |
|---|---|---|
| Revoke | Mark credential/certificate no longer accepted | Validator or relying party rejects the credential |
| Disable | Temporarily pause operations on a key or secret version | KMS/HSM/provider denies disabled actions |
| Expire | Credential becomes invalid by time | Requests after expiration timestamp are rejected |
| Rotate | Create new value and transition workloads to use it | New credential works; old credential is revoked at the right time |
| Destroy | Destroy key material or copies per workflow | No longer usable/recoverable from managed copies, per platform semantics |

A test checking only a `status=REVOKED` column is insufficient. For example, removing a token from an internal table while resource servers validate JWTs locally without querying status allows the token to remain valid until expiry. Likewise, deleting a secret from a secret manager does not stop a database or external service from accepting the old password.

## 3. Identifying revocation enforcement points

Each credential type has one or more components deciding whether to accept it. Tests must invoke those exact points.

| Credential/key type | Primary enforcement point | Revocation test |
|---|---|---|
| Password | Authentication service | Old password cannot log in; new verifier works |
| Opaque API token | Token store or introspection service | Token marked revoked and validator rejects |
| JWT access token | Resource server, issuer, introspection, or denylist | Token rejected per designed revocation mechanism |
| Refresh token | Authorization server | No new access tokens issued; token family handled per policy |
| Service secret | Target system authenticating the secret | Old credential rejected at target database/API/service |
| X.509 certificate | CA, CRL/OCSP, and relying party | Client checks status and rejects revoked certificate |
| Signing key | KMS/HSM, signing service, and verifier | No new signing with revoked key; verifier enforces trust policy |
| Encryption key | KMS/HSM/provider and decrypting application | Operations blocked or restricted per decrypt-only/recovery policy |

When multiple layers exist, tests must verify both the application layer and infrastructure layer. For instance, an application rejecting before calling KMS is good, but KMS/HSM still needs independent policy to block a workload that bypasses the application and calls directly.

## 4. Designing a revocation test matrix

The test matrix should cover principal, credential/key, pre- and post-revoke states, action, enforcement point, and propagation time.

| Pre-revoke | Action | Post-revoke | Expected outcome |
|---|---|---|---|
| Active token | Revoke token | Token revoked | Requests using old token are rejected |
| Active refresh token | Revoke token family | Family revoked | Cannot refresh using any child token in the family |
| Service secret v1 active | Issue v2 then revoke v1 | v2 active, v1 revoked | Workload succeeds with v2; v1 rejected by target service |
| Valid certificate | CA revokes certificate | Revoked | Relying party checks CRL/OCSP and rejects per policy |
| Key v1 active | Disable or retire v1 | Disabled/decrypt-only | Disallowed actions denied; retained actions still work |
| KEK v1 wrapping DEK | Rotate to KEK v2 | DEK rewrapped | Old/new wrapped DEKs handled by version; no loss of decryption |
| Principal has permission | Revoke permission | Permission revoked | New requests denied after target propagation |

Include variants with concurrent requests, unexpired cache TTLs, lagging replicas, timeouts, retries, and audit sink errors. Tests must specify when measurement starts and when all enforcement points are expected to reject the old credential.

## 5. Testing idempotency and state transitions

Revocation is frequently retried due to client retries, timeouts, or multiple operators acting. Revocation APIs should be idempotent: calling again must not reactivate the credential or overwrite initial revocation details.

Cases to test:

- Revoking an active credential the first time returns success and records `revokedAt`.
- Revoking the same credential a second time returns `ALREADY_REVOKED` or equivalent per API.
- Revoking a non-existent credential returns not-found per contract without creating a dummy record.
- Two concurrent revocation requests do not leave conflicting states.
- Retrying after a client timeout reads current state before re-executing the operation.
- Revocation cannot be overwritten back to active by a routine metadata update.
- Only an authorized reissue/replacement workflow creates a new credential; never implicitly "unrevoke" an old secret.

For key states, validate the allowed state machine. For example, a `DESTROYED` key cannot transition back to `ACTIVE` via a metadata update; if recovery is needed, it must follow backup/restore procedures with an explicitly managed version identifier.

## 6. Testing password and session revocation

Password reset or password revocation must be tested alongside issued sessions and tokens. Changing a verifier only prevents the old password from being used for new logins; previously issued session cookies or refresh tokens may remain active.

Test scenario:

1. Create a test user and log in with password v1.
2. Confirm a session and refresh token are issued.
3. Reset password to v2 or mark credential v1 invalid.
4. Attempt login with password v1 and verify rejection.
5. Attempt login with password v2 and verify success.
6. Call a protected endpoint with the old session and check outcome per session revocation policy.
7. Request a new access token with the old refresh token and verify rejection if the token family was revoked.
8. Verify compromised recovery codes, app passwords, or factors are handled within proper scope.
9. Check that audits and security notifications contain no passwords or tokens.

If the product intentionally preserves active sessions after a password change, tests must reflect that policy and verify high-risk sessions require re-authentication. Never assume changing a password automatically revokes every session.

## 7. Testing opaque tokens, JWTs, and refresh tokens

### Opaque tokens

Opaque tokens are typically checked via a token store or introspection endpoint. After revocation, validators must receive `active=false` or equivalent.

Tests should verify:

- Active tokens are accepted prior to revocation.
- Revoked tokens are rejected on the next request after target propagation.
- Other tokens belonging to the same user/client keep working if only one token is revoked.
- Revoking an entire client/session affects only the requested scope.
- Introspection caches do not hold an active result beyond the allowed TTL.
- Revoked tokens are not reactivated when a database replica lags.

### JWT access tokens

JWTs can be validated locally via signature and `exp`, `iss`, `aud` claims. If resource servers perform no online status check, revoking an issued JWT does not automatically invalidate its signature.

Therefore, tests must accurately match the architecture:

- With short-TTL access tokens, verify old tokens are rejected upon expiration.
- With a `jti` denylist, verify every resource server checks the denylist and caches are invalidated.
- With introspection, verify the issuer returns `active=false` after revocation.
- With session/credential versioning, verify tokens issued prior to the revocation boundary are rejected.
- If rotating signing keys to contain a compromise, verify the impact on all tokens signed by the old key and transition to the new key.

Do not claim JWTs can be revoked instantaneously if the architecture relies purely on offline signature verification without a denylist, introspection, or equivalent versioning mechanism.

### Refresh tokens

With refresh token rotation, each refresh may issue a new token and invalidate the prior one. Tests must try reusing old tokens, revoking families, revoking clients, and handling races between two concurrent refresh requests. Upon detecting reuse, the system may revoke the entire family/session per policy to prevent copied tokens from remaining usable.

## 8. Testing service secret revocation

Service secrets are typically read by applications to connect to databases or APIs. Hence, revocation must happen at the target system accepting the secret.

Rotation and revocation scenario:

1. Create secret v1 and configure the test workload to use v1.
2. Verify the workload connects successfully.
3. Create secret v2 on the target service and store it in the secret manager.
4. Grant the workload read access to v2; update client or connection pool.
5. Verify new connections succeed using v2.
6. Revoke or disable v1 on the target service.
7. Attempt connecting directly with v1 and verify rejection.
8. Verify the workload no longer reads v1 from caches or local configs.
9. Verify old connection pools are drained/refreshed per policy.
10. Verify audits contain create, read, rotate, and revoke events without secret values.

Merely deleting secret v1 from the secret manager does not prove the credential is revoked. If the database or API still accepts v1, an exposed copy remains usable. Tests must verify at the target system itself.

## 9. Testing certificate revocation

Certificate revocation is typically distributed via CRL or OCSP. Recording a revocation at the CA does not mean every client immediately knows; clients may cache CRL/OCSP responses or apply different soft-fail/hard-fail policies.

Test cases:

- Valid certificate is accepted before revocation.
- CA publishes revoked status with the exact serial number and issuer.
- Relying parties fetch updated CRL/OCSP responses and reject the certificate.
- Other unaffected certificates from the same CA continue being accepted.
- Stale status caches expire within the target window.
- When OCSP/CRL is unreachable, clients behave strictly per defined policy.
- Replacement certificates are issued and verified for chain, identity, and key usage.

For systems requiring hard-fail, tests must prove clients reject when status cannot be verified per policy. For soft-fail, tests must document the risk window and verify monitoring alerts when status is unreachable. Never assume all TLS clients share identical revocation checking behavior.

## 10. Testing encryption keys, DEKs, and KEKs

Revoking encryption keys requires balancing blocking key usage against preserving valid data readability.

### Revoked DEK

A DEK encrypts payloads. If a DEK is compromised, tests must verify the system stops using that DEK for new data, creates a new DEK, and migrates data as planned. If old data must still be read, determine explicitly whether recovery/decryption is allowed in a controlled environment or must be blocked completely depending on compromise severity.

### Revoked KEK

A KEK protects DEKs. When an old KEK is rotated, tests must verify DEKs are rewrapped with the new KEK, `wrappingKeyId/version` metadata updates after the operation succeeds, and data remains decryptable. If the KEK was compromised, rewrapping alone does not invalidate copies of wrapped DEKs and ciphertexts an attacker previously obtained; evaluate re-encryption based on the threat model.

### Critical checks

- New encryption with a disabled/revoked key version is rejected.
- Decryption of old data is allowed or blocked strictly per policy.
- Key ID/version in metadata always points to the right key.
- Old wrapped DEK is not deleted before verifying the new copy.
- Key material is never destroyed while data, backups, or archives still depend on it.
- Once a key is destroyed, the system does not pretend recovery by creating an alias with the same name.
- Audits log disable, revoke, rotate, rewrap, decrypt, and destroy operations.

## 11. Testing propagation, caches, and replicas

In distributed systems, revocation state may reside in token stores, database replicas, API gateways, authorization services, local caches, process memory, and user devices. Tests must measure the time from when revocation commits at the source until every enforcement point rejects the old credential.

Define **revocation latency**:

\[
T_{revoke} = t_{last\_accept} - t_{revoke\_commit}
\]

Where `t_revoke_commit` is when the revocation status commits at the authoritative source, and `t_last_accept` is the last timestamp any enforcement point still accepts the old credential. SLA targets must specify the maximum `T_revoke` for each credential class.

Tests should:

- Send valid requests before revocation to establish a baseline.
- Commit revocation and record the timestamp at the source.
- Send repeated requests across all nodes, regions, gateways, and access paths.
- Verify cache invalidation events are received and processed.
- Test replica lag, failed consumers, and dropped events.
- Verify workload restarts do not reload old active states from local cache.
- Measure the last timestamp a request using the old credential is accepted.
- Alert if propagation exceeds SLA.

Do not test only one instance or wait a fixed TTL and assume the entire system is synchronized. Observe every enforcement point authorized to accept the credential.

## 12. Testing concurrency, race conditions, and retries

Revocation can occur concurrently with requests using the credential. The system must define the effective point: may a request authorized before revocation complete, or must it abort if the operation has not begun?

Scenarios to test:

- Decryption starting concurrently with key disable.
- Two refresh requests using the same refresh token right before token family revocation.
- Service secret v1 revoked while a connection pool establishes a new connection.
- Token revocation concurrent with a request authenticating via cache.
- Two operators issuing the same revocation command.
- Client timing out after revocation commits and then retrying.
- Invalidation events arriving out of order or duplicated.

Tests must verify there are no inconsistent final states, no unintended reactivation of permissions, and audits capture both original requests and retries. For operations with side effects, use transactions, compare-and-set, idempotency keys, or state machines to handle concurrency.

## 13. Testing errors and fail-closed behavior

If the system cannot determine whether a credential remains valid, behavior must follow approved policy. For sensitive operations, systems generally must fail-closed rather than allowing by default.

Fault injection tests should include:

- Token store or introspection service timeouts.
- KMS/HSM unavailability.
- Policy engine errors or indeterminate decisions.
- Lagging or out-of-sync database replicas.
- Full cache invalidation queues or stopped consumers.
- Unreachable CRL/OCSP endpoints.
- Audit sink errors or failure to record revocation events.
- Credential metadata missing version, owner, or status.

Tests must verify the application does not fall back to old credentials, bypass policies, log secrets, or return false successes. If a degraded operation mode exists, clearly define which operations are permitted, for how long, and how risk is recorded.

## 14. Testing audits and revocation evidence

A revocation must produce audit events sufficient for investigation:

- Credential/key ID and version.
- Credential type and owner.
- Actor or workload requesting revocation.
- Approver if dual control is required.
- Reason and ticket/incident reference.
- Request, commit, and propagation completion timestamps.
- Outcomes, errors, and unconfirmed enforcement points.
- Related replacement, rotation, disable, or destroy operations.

Tests must verify audits contain no passwords, tokens, private keys, DEKs, KEKs, or plaintext. Test success, denial, retry, and error events. If the revoke API returns success while a replica still accepts the old credential, audits/monitoring must reflect incomplete propagation instead of marking the entire workflow complete.

## 15. Java example: testing idempotent revocation for API tokens

The example below uses JUnit 5 and Mockito to verify a token revocation service calls the repository with a deterministic clock and handles repeated calls. Domain types are illustrative; production repositories must perform atomic updates inside a transaction.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TokenRevocationServiceTest {
    @Mock TokenRepository repository;

    @Test
    void revokeRecordsStatusAtControlledTime() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T04:00:00Z"), ZoneOffset.UTC);
        TokenRevocationService service = new TokenRevocationService(repository, clock);

        when(repository.revokeIfActive("token-123", clock.instant(), "COMPROMISED"))
                .thenReturn(RevokeResult.REVOKED);

        RevokeResult result = service.revoke("token-123", "COMPROMISED");

        assertEquals(RevokeResult.REVOKED, result);
        verify(repository).revokeIfActive(
                "token-123", Instant.parse("2026-11-28T04:00:00Z"), "COMPROMISED");
    }

    @Test
    void repeatedRevokeDoesNotReactivateToken() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T04:00:00Z"), ZoneOffset.UTC);
        TokenRevocationService service = new TokenRevocationService(repository, clock);

        when(repository.revokeIfActive("token-123", clock.instant(), "COMPROMISED"))
                .thenReturn(RevokeResult.ALREADY_REVOKED);

        assertEquals(
                RevokeResult.ALREADY_REVOKED,
                service.revoke("token-123", "COMPROMISED"));
    }
}
```

The example focuses on deterministic timing and an idempotent contract. Add tests for actor permissions, missing tokens, concurrent requests, and validators rejecting tokens post-commit. Do not use `Clock.systemUTC()` directly in time-sensitive logic; injecting `Clock` makes expiry and propagation tests repeatable.

A minimal interface could look like:

```java
import java.time.Instant;

public interface TokenRepository {
    RevokeResult revokeIfActive(String tokenId, Instant revokedAt, String reason);
}

public enum RevokeResult {
    REVOKED, ALREADY_REVOKED, NOT_FOUND
}

public final class TokenRevocationService {
    private final TokenRepository repository;
    private final java.time.Clock clock;

    public TokenRevocationService(TokenRepository repository, java.time.Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public RevokeResult revoke(String tokenId, String reason) {
        return repository.revokeIfActive(tokenId, clock.instant(), reason);
    }
}
```

In actual implementations, the repository should perform a conditional update, such as `UPDATE ... WHERE status = 'ACTIVE'`, so a second revocation does not overwrite the original timestamp/reason. The service must also check actor authorization and emit an audit event after state commits.

## 16. End-to-end integration tests

An end-to-end scenario should traverse real components in an isolated environment:

1. Provision a test key or credential and grant access to a test workload.
2. Send a valid request and record request ID, key ID/token ID, and outcome.
3. Call the revoke API using an authorized actor.
4. Verify the state has committed at the authoritative source.
5. Send new requests using the old credential to every endpoint/node/region.
6. Verify all are rejected within the propagation SLA.
7. If a replacement credential exists, verify valid workloads succeed with the new credential.
8. Check existing sessions, refresh tokens, connection pools, caches, and batch jobs.
9. Query audit logs and correlate events with the request ID.
10. Verify backup/recovery or ciphertext readability if testing an encryption key.
11. Revoke test credentials, clean up test keys per lifecycle, and confirm no stray resources remain.

Integration tests must run with a least-privilege principal and an authorized principal to distinguish policy errors from key configuration errors. Never use production keys, production credentials, or real customer data.

## 17. Mutation testing and regression testing

Mutation testing verifies whether the test suite detects bugs in revocation logic. In a test environment, try these mutations:

- Remove the `revokedAt` check during token validation.
- Remove cache invalidation after committing revocation.
- Change default deny to default allow when introspection errors.
- Allow old refresh tokens to be reused.
- Delete secret from secret manager only, without revoking at the target service.
- Skip CRL/OCSP checks in relying parties.
- Allow encrypting with a retired key version.
- Allow transitioning key state from `DESTROYED` back to `ACTIVE` via metadata update.
- Skip audit events or log events before the transaction commits.

The test suite must fail whenever mutations allow old credentials to be accepted or lose audit evidence. The regression suite should retain past incident cases and re-run whenever IAM, token validators, KMS/HSM policies, caches, certificate clients, or rotation workflows change.

## 18. Implementation checklist for Test key revocation

- Identify credential/key type and authoritative enforcement points.
- Distinguish revoke, disable, expire, rotate, and destroy in test cases.
- Verify old credentials are rejected on subsequent use within SLA.
- Test existing sessions, access tokens, refresh tokens, and active connections.
- Test service secret rejection at the target service itself.
- Test CRL/OCSP, caches, and relying party soft-fail/hard-fail behavior.
- Test DEKs/KEKs, wrapped keys, key versions, and readability of old data.
- Test idempotency, concurrency, retries, and state transitions.
- Measure revocation latency across all nodes, regions, gateways, and replicas.
- Fault-inject errors in token store, KMS/HSM, policy engine, caches, and audit sink.
- Verify no fallback to old credentials or broader privileges.
- Verify audits capture actor, resource, reason, timestamp, and outcome without secrets.
- Test rotation/replacement and recovery in an isolated environment.
- Run mutation and regression tests on revocation logic.
- Store test evidence, policy versions, resource IDs, request IDs, and propagation results.

Test key revocation is complete only when the system proves the old credential is no longer accepted at any enforcement point within target timing, while valid workloads continue using replacement credentials or approved recovery workflows. For tokens and sessions, focus on validators and caches; for service secrets, test at the target service; for certificates, test relying party behavior; for encryption keys, preserve dependent metadata and data while blocking use of the revoked key. Auditing and propagation evidence are integral parts of test outcomes, not optional records.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [RFC 7009: OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662: OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Java SE API: `java.time.Clock`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html)
