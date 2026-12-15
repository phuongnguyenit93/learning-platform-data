# Secret Revocation

**Secret revocation** is the process of rendering a credential or key no longer accepted or usable under policy. Revocation is typically triggered when a secret expires, is no longer needed, the owner loses authorization, systems change, or exposure is suspected.

Revocation is a critical stage of the cryptographic key management lifecycle. A secure system must know which secrets are active, which services depend on them, who is authorized to revoke them, and how to verify that revocation has taken effect across the entire system. Merely marking a record as revoked in one database is insufficient if other services still accept copies of the credential, cache stale status, or keep using a compromised key.

Revocation can prevent future use. It cannot make a stolen copy of a secret vanish, undo data already decrypted, or guarantee old ciphertext cannot be decrypted if an attacker obtained the key. Upon signs of exposure, revocation must be paired with rotation, impact investigation, and handling of dependent data.

## 1. Why Must Secrets Be Revoked?

Credentials and keys may require revocation in many situations:

- Employees, vendors, or workloads no longer have access rights.
- API tokens, refresh tokens, or client secrets leaked in source code, logs, tickets, images, or devices.
- Passwords exposed, reused, or showing signs of compromise.
- Private keys compromised or certificates mis-issued.
- Keys or secrets expired, superseded, or no longer serving business needs.
- Systems detect anomalous activity, out-of-scope access, or policy violations.
- Algorithms, providers, or storage platforms are no longer approved.

Revocation shortens the time a secret can be abused. Revocation speed is especially critical for bearer tokens and service credentials because anyone holding a copy can keep using it until systems verify the updated state.

## 2. Distinguishing Revoke, Disable, Expire, Rotate, and Destroy

These terms often appear together yet describe distinct actions.

| Action | Meaning | Examples |
|---|---|---|
| **Revoke** | Mark a credential or certificate no longer accepted under policy | Revoking an API token, refresh token, or X.509 certificate |
| **Disable** | Temporarily suspend permission to use a secret/key version or operation | Disabling a key version in KMS to block encrypt/decrypt |
| **Expire** | Credential automatically loses validity at a configured deadline | An access token expiring after 15 minutes |
| **Rotate** | Create a new credential or key and migrate workloads to the new value | Issuing a new API token and then revoking the old token |
| **Destroy** | Destroy key material or secrets per procedure so they can never be used again | Deleting a key past its retention period in an HSM/KMS |

Revoke and disable typically represent state or usage-policy changes. Rotate replaces an old secret with a new one. Destroy is the final lifecycle stage and can be irreversible. Never call a secret "destroyed" merely because an application stopped using it or one database record was deleted.

For data encryption keys, disabling or revoking does not automatically render ciphertexts useless. If the key still exists in backups or another copy, anyone with access to that copy can still use the key. If the objective is ending decryption capability, identify and address all copies of key material, wrapped keys, backups, and related access rights.

## 3. Identify the Secret Type Before Revoking

The appropriate workflow depends on the secret type and how the system validates it.

| Type | Where Acceptance Is Decided | Common Revocation Actions |
|---|---|---|
| User password | Password verifier in the authentication system | Replace verifier, require password reset, invalidate sessions and refresh tokens |
| Opaque API token | Token store or introspection service | Mark token revoked, reject all new requests using that token |
| JWT access token | Resource server, issuer, or status-checking service | Rely on short expiration, `jti` denylist, introspection, or session-based revocation |
| Refresh token | Authorization server | Revoke the token and potentially revoke the entire associated token family |
| Service secret | Secret manager and target service authenticating the secret | Create new secret, update workloads, verify, then disable old secret |
| Digital certificate | CA and relying parties checking CRL/OCSP or trust policies | CA records revocation, publishes updated status, and verifiers update |
| Encryption key | KMS/HSM, keystore, or applications using the key | Disable, switch to decrypt-only, rewrap/re-encrypt, or destroy depending on situation |

Before acting, identify the owner, key ID/credential ID, version, scope, dependent services, storage locations, expiration, and how parties verify status. Without knowing where credential acceptance is decided, an organization cannot easily prove revocation took effect.

## 4. General Revocation Workflow

A revocation process can be structured into the following steps:

1. **Detect and confirm:** identify which secret is impacted, timestamp, detection source, and evidence confidence.
2. **Assess scope:** locate owners, workloads, APIs, data, derived keys, sessions, and backups depending on the secret.
3. **Approve per severity:** active incidents may warrant emergency playbook action; routine revocation requires proper permissions and change control.
4. **Block new usage:** mark revoked/disabled at the authoritative system, update policies, and reject new requests.
5. **Invalidate related privileges:** revoke sessions, refresh tokens, IAM rights, certificates, or KMS call permissions accordingly.
6. **Replace:** generate a new secret/key and update workloads if business operations must continue.
7. **Verify propagation:** confirm all resource servers, replicas, caches, gateways, and dependent apps received the updated status.
8. **Investigate and remediate:** review logs, anomalous access, potentially read data, and exposed copies of the secret.
9. **Destroy per policy:** destroy key material and copies only when decryption, retention, or recovery requirements no longer apply.
10. **Document and close:** record operator, reason, timestamps, outcomes, verified systems, and residual risks.

```mermaid
flowchart TD
    A[Detect compromised or expired secret] --> B[Identify ID, owner, and dependency scope]
    B --> C[Revoke or disable at authoritative source]
    C --> D[Revoke related sessions, rights, and caches]
    D --> E{Do workloads still need a credential?}
    E -->|Yes| F[Generate new secret/key and update workloads]
    E -->|No| G[Discontinue usage]
    F --> H[Verify new credential works]
    G --> I[Verify old credential rejected everywhere]
    H --> I
    I --> J[Investigate, audit, and clean up copies]
    J --> K[Destroy when eligible]
```

During an active incident, step ordering may shift to block abuse immediately. For example, a token may be revoked before inventorying every workload is finished. Even so, continue identifying dependencies and restoring service with new credentials once the threat is contained.

## 5. Revoking Passwords and Login Sessions

Passwords are usually not stored in plaintext. When a user changes or resets a password, the system generates a new verifier via password hashing/KDF and replaces the old verifier. From the moment the update takes effect, the old password is no longer accepted for new authentications.

Replacing the password verifier alone may be insufficient. An attacker may already hold session cookies, access tokens, or refresh tokens issued before the reset. Revocation workflows should consider:

- Invalidating active sessions or incrementing `sessionVersion`/credential version so old sessions become invalid.
- Revoking refresh tokens and related token families.
- Requiring re-authentication on risky devices or sessions.
- Revoking or replacing recovery codes, app passwords, and secondary credentials if they may be exposed.
- Inspecting changes to email, phone numbers, MFA factors, and account recovery methods.
- Sending security notifications over verified channels and auditing the reset event.

Do not automatically wipe all MFA methods on every password reset; act only on factors showing signs of compromise or per account recovery policy. Resetting a password also does not revoke credentials copied off another device if corresponding sessions and tokens remain valid.

## 6. Revoking API Tokens, Access Tokens, and Refresh Tokens

### Opaque Tokens

Opaque tokens are typically random strings containing no self-verifiable claims. Resource servers look up tokens via a data store or introspection service. Revocation can be executed by marking the record revoked, setting `revoked_at`, or removing active status per the data model.

Every authentication must check current status or use a cache with strictly bounded TTL. If a gateway caches valid token results for too long, a revoked token can remain accepted until the cache expires.

### JWT Access Tokens

JWTs are commonly verified locally via signatures and claims like `exp`, `iss`, and `aud`. When resource servers do not query the issuer on every request, immediate revocation is harder because issued tokens retain valid signatures until expiration.

Common options include:

- Using short-lived access tokens to limit the risk window.
- Checking a denylist by `jti` or token identifier when per-token revocation is required.
- Using introspection or centralized session state for systems requiring near-instant revocation.
- Using credential/session versions to reject all tokens issued prior to a marker, if supported by architecture.
- Revoking refresh tokens to prevent minting new access tokens.

Rotating a signing key invalidates all tokens signed with the old key simultaneously, causing broad impact and potentially disrupting many users. Use that approach only for signing-key incidents or scheduled key rollovers; do not treat it as the default revocation method for a single token.

### Refresh Token Families

With refresh token rotation, each successful refresh issues a new token and invalidates the old one. If the system detects an old token being reused, it can treat that as evidence of token theft and revoke the entire token family/session. Family revocation prevents attackers from continuing to use a stolen token branch.

## 7. Revoking Service Secrets and System Credentials

Service secrets such as database passwords, OAuth client secrets, or third-party service credentials typically must be retrieved so workloads can authenticate. One-way hashing therefore does not fit; secrets must be managed in a secret manager or controlled encrypted store.

A rotation-with-revocation workflow typically includes:

1. Create a new credential at the target service or secret issuer.
2. Store the new version in the secret manager with appropriate access permissions.
3. Grant workloads read access to the new version; update applications, connection pools, and clients.
4. Verify new connections work and requests authenticate with the new credential.
5. Monitor usage of the old credential; confirm no legitimate workloads still depend on it.
6. Revoke the old credential at the target service, not just by deleting the version from the secret manager.
7. Invalidate caches, restart or refresh clients per design; verify requests using the old credential are rejected.

With databases supporting multiple credentials or multiple users, you can create a new user/credential, switch the application to it, and then disable the old user. If the service allows only one password at a time, coordinate change ordering and prepare a rollback plan to avoid downtime.

Deleting a secret from the secret manager does not automatically revoke the credential at the target system. If the database still accepts the old password, an attacker can still log in using a stolen copy. Revocation must occur where the credential is validated or at a policy layer checked by all consumers.

## 8. Revoking Certificates and Signing Keys

When an X.509 certificate is no longer trustworthy, the issuing CA can mark it revoked and publish its status via CRL or OCSP. Relying parties must check status according to their PKI policies.

Common steps:

- Identify the serial number, issuer, owner, detection timestamp, and revocation reason.
- Submit a revocation request to the CA per established permissions and workflow.
- The CA records the status and issues updated CRL/OCSP responses.
- Update systems using the certificate, trust stores, gateways, and affected devices as required.
- Verify relying parties actually check the updated status and do not rely on stale caches past allowed limits.
- Issue a new key pair/certificate if the identity or service must continue operating.

Revoking a certificate does not erase a copied private key. If a private key is exposed, generate a new key pair, issue a new certificate, revoke the old certificate, and evaluate all data/signatures that may be impacted. If a CA key or trust anchor is compromised, the scope is much broader because certificates signed by that CA may need re-evaluation.

CRLs and OCSP have publication, distribution, and caching latency. When clients cannot reach status sources, soft-fail vs. hard-fail behavior depends on policy and system type. Never assume all clients reject a certificate the instant the CA records revocation.

## 9. Revoking Encryption Keys: Disable, Decrypt-Only, and Destroy

Data encryption keys have a different lifecycle from passwords or API tokens. Existing ciphertexts remain on disk after a key is disabled. If the system still needs to read that data, it still needs the old key or a valid copy.

Common KMS/HSM states:

| State/Mode | Operational Meaning |
|---|---|
| Enabled/active | Permits policy-authorized operations, potentially including encrypt and decrypt |
| Disabled | Blocks some or all key operations per KMS/provider semantics |
| Decrypt-only/retired | Stops encrypting new data while still allowing decryption of legacy data during transition |
| Scheduled for deletion | Queued for destruction; may include a waiting period for recovery depending on KMS |
| Destroyed | Key material destroyed via service mechanics; the key can never be used again |

Exact state names and meanings vary across KMS/HSM platforms. Check provider documentation and verify exact operations rather than assuming every system shares the same state machine.

When an old key is not compromised yet due for routine replacement, create a new key, direct new encryptions to the new key, and retain the old key in decrypt-only mode for legacy data. With envelope encryption, unwrap DEKs and re-wrap them with the new KEK without re-encrypting payloads.

If a DEK is exposed, generate a new DEK and re-encrypt the protected data. If a KEK is exposed, evaluate all DEKs wrapped by that KEK and any copies of ciphertexts/wrapped DEKs an attacker could have captured. Rewrapping with a new KEK helps future operations, yet cannot revoke old copies already in an attacker's possession; assess exposure and re-encrypt data when risk warrants it.

Never destroy an old key before confirming data, backups, archives, and retention obligations no longer depend on it. Conversely, never leave a compromised key active longer than necessary merely for decryption convenience; isolate recovery workflows inside tightly controlled environments and execute urgent re-encryption.

## 10. Propagation, Caching, and the Revocation Window

A distributed system can hold credential state in many places: secret manager, database replicas, API gateways, service caches, token validators, process memory, connection pools, and user devices. Updating at the source does not mean every component has received the change.

Factors affecting revocation timing:

- Replica and event bus synchronization lag.
- Cache TTLs and retention of introspection results.
- Access token and certificate status response lifetimes.
- Secret refresh cycles in applications and connection pools.
- Already-issued sessions and open connections.
- Offline components or components not performing online status checks.

Define a target **revocation latency** for each credential type: the maximum duration from the revocation decision until every relevant enforcement point rejects the credential. This target must be measured through testing, not assumed from TTL settings alone.

For systems demanding fast revocation, use push invalidation, event-driven cache purges, centralized introspection, or denylists. Implement retries, monitor failed consumers, and run periodic checks so a single node cannot miss a revocation event.

## 11. Data Models and Auditing for Revocation

A credential record should have a stable identifier and sufficient status fields for application checks. Conceptual schema example:

```sql
CREATE TABLE credential_status (
    credential_id   VARCHAR(128) PRIMARY KEY,
    credential_type VARCHAR(32) NOT NULL,
    owner_id        VARCHAR(128) NOT NULL,
    version         INTEGER NOT NULL,
    status          VARCHAR(24) NOT NULL,
    issued_at       TIMESTAMP,
    expires_at      TIMESTAMP,
    revoked_at      TIMESTAMP,
    revoke_reason   VARCHAR(64),
    revoked_by      VARCHAR(128),
    updated_at      TIMESTAMP NOT NULL
);
```

Production schemas need valid-state constraints, write access controls, concurrency handling, and change history tracking. Never simply overwrite a single status column if you need to investigate who revoked, when, why, and what the prior state was.

Audit events should contain:

- Credential ID, type, version, and owner; avoid secret values.
- Action: revoke, disable, rotate, re-enable, or destroy.
- Initiating user or workload and approver if applicable.
- Request timestamp, completion timestamp, and confirming system.
- Reason, ticket/incident reference, and impact scope.
- Propagation outcome, errors, and unconfirmed components.

Audit logs must be tamper-resistant, read-restricted, and time-synchronized. Never log passwords, tokens, key material, private keys, recoverable wrapped secrets outside policy, or sensitive payloads.

## 12. Java Example: Revoking an Opaque API Token

The following example illustrates how a service updates token state in a data store. Applications must verify token state on every authentication or use a cache whose TTL is bounded by the revocation latency target.

```java
import java.time.Clock;
import java.time.Instant;

public interface ApiTokenRepository {
    RevokeResult revokeIfActive(String tokenId, Instant revokedAt, String reason);
}

public enum RevokeResult { REVOKED, ALREADY_REVOKED, NOT_FOUND }

public interface TokenRevocationAuthorizer {
    void requireCanRevoke(String actorId, String tokenId);
}

public final class ApiTokenRevocationService {
    private final ApiTokenRepository repository;
    private final TokenRevocationAuthorizer authorizer;
    private final Clock clock;

    public ApiTokenRevocationService(
            ApiTokenRepository repository,
            TokenRevocationAuthorizer authorizer,
            Clock clock) {
        this.repository = repository;
        this.authorizer = authorizer;
        this.clock = clock;
    }

    public RevokeResult revoke(String tokenId, String actorId, String reason) {
        authorizer.requireCanRevoke(actorId, tokenId);
        RevokeResult result = repository.revokeIfActive(
                tokenId, clock.instant(), reason);
        if (result == RevokeResult.NOT_FOUND) {
            throw new IllegalArgumentException("Unknown token");
        }
        return result; // A repeated request returns ALREADY_REVOKED.
    }
}
```

This is a conceptual example. `revokeIfActive()` must update atomically, such as with `UPDATE ... WHERE revoked_at IS NULL`, so two concurrent requests cannot overwrite the revocation timestamp or reason. `TokenRevocationAuthorizer` checks the requester's permissions before altering state. In multi-node deployments, emit an invalidation event after commit and verify validators receive the updated state.

When authenticating requests, the service must look up the token by identifier, verify the hash of the presented token, check revoked/expired status, and validate scopes/audience. Never verify only the signature or token hash while skipping revocation status.

## 13. Responding When a Secret Is Exposed

When potential secret exposure is detected, prioritize blocking continued attacker usage before completing cleanup of all copies and root causes.

Typical playbook:

1. Record detection timestamp, source, credential ID, and affected systems; preserve investigative logs.
2. Identify what privileges the credential grants: data read, data write, deployment, signing, decryption, or administration.
3. Revoke/disable at the issuer or authoritative authentication system; revoke related sessions and privileges.
4. If the service must keep operating, create a new credential over a trusted channel and update workloads.
5. Verify the old credential is rejected across access points, including replicas, gateways, and caches.
6. Locate where the secret leaked: repository history, CI logs, images, backups, endpoints, or devices.
7. Assess data read/decrypted and actions potentially executed using the credential.
8. Rotate dependent secrets/keys, revoke certificates, or re-encrypt data when necessary.
9. Clean up copies, fix the root cause, update alerts, and re-test procedures.
10. Close the incident after owners confirm state, evidence, and residual risk.

Never merely delete a secret from source code or change a password in one place and declare the incident over. Credentials may linger in Git history, artifacts, caches, backups, process memory, and third-party systems.

## 14. Common Mistakes

1. **Deleting a secret only from a database:** credential copies may still be accepted at target systems.
2. **Failing to revoke sessions/refresh tokens:** attackers retain access via previously issued sessions.
3. **Relying on JWT signatures without a revocation strategy:** exposed tokens stay valid until expiry or status checks.
4. **Rotating a signing key for a single token:** invalidates many tokens at once and causes unnecessary disruption.
5. **Deleting only the secret version from the manager:** target services may still accept the old credential.
6. **Assuming CRL/OCSP updates instantaneously:** clients may cache status or skip status checks depending on policy.
7. **Disabling an encryption key and deleting it immediately:** historical data and backups may become undecryptable.
8. **Rewrapping and assuming key compromise is resolved:** attackers may have copied wrapped DEKs and ciphertexts before revocation.
9. **Destroying too early:** stored data, archives, or backups still require the old key.
10. **Not measuring revocation latency:** a node or cache can keep accepting an old credential undetected.
11. **Logging secret values in audits:** the auditing system becomes a centralized secret store.

## 15. Secret Revocation Implementation Checklist

- Classify credentials and identify where acceptance or rejection is authoritative.
- Maintain owner, ID, version, scope, expiration, and dependency inventories for every credential/key.
- Define who can request, approve, and execute revoke/disable/destroy actions.
- Clearly distinguish revoke, disable, expire, rotate, and destroy.
- Maintain mechanisms to invalidate active sessions, refresh tokens, caches, and connections.
- For opaque tokens, verify revoked status on every authentication or within a controlled cache TTL.
- For JWTs, define policies for short TTLs, denylists, introspection, or credential versions.
- For service secrets, revoke at target systems after workloads switch to the new credential.
- For certificates, update CA status and verify relying-party CRL/OCSP behavior.
- For encryption keys, determine dependent data, decrypt-only modes, rewrap/re-encryption, and destruction timing.
- Measure propagation time and revocation latency across all nodes, replicas, gateways, and caches.
- Record comprehensive audits without recording secret values.
- Preserve logs and execute incident response upon signs of compromise.
- Test backup/recovery before destroying keys with dependent data.

Effective secret revocation requires coordination among the secret store, authentication point, consuming workloads, and distributed copies. For passwords and tokens, the focus is blocking new authentications and invalidating related sessions. For service secrets, revoke directly at the target service. For certificates, publish revocation statuses that relying parties actually check. For encryption keys, protect legacy data while replacing keys and destroy only after resolving all dependencies. Workflows must include audits and verification evidence so the organization knows old credentials are genuinely no longer accepted.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [RFC 7009: OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662: OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519: JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
