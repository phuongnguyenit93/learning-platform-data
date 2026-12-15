# Credential Rotation

Credential rotation is the process of replacing an active credential with a new credential, migrating dependent components to the new credential, verifying stable operation, and disabling the old credential per policy. A credential can be a user password, API key, database password, service account secret, signing private key, encryption key, or digital certificate.

Rotation is a change that directly impacts authentication and access. Replacing a secret at the issuer without updating all consumers can break connectivity. Keeping the old credential valid for too long allows an exposed credential to remain usable. Therefore, a rotation workflow must simultaneously manage identities, permissions, secret versions, overlap windows, cutover, revocation, and verification evidence.

This lesson presents how to design rotation for both users and workloads, distinguishes rotation from renewal, rekeying, rewrapping, and password hashing upgrades, and provides controllable implementation workflows in Java systems and KMS/secret manager environments.

## 1. Objectives and scope

After this lesson, readers should be able to:

- Distinguish credentials, secrets, key material, identities, tokens, and certificates.
- Explain the purpose of rotation and scenarios requiring early execution.
- Establish rotation policies by credential type, sensitivity, and protection lifetime.
- Design workflows for preparation, issuance, distribution, cutover, verification, and revocation.
- Use overlap windows to transition without unintended service disruption.
- Handle rotation for user passwords, API keys, service accounts, database credentials, certificates, and cryptographic keys.
- Manage credential versions, consumer inventories, access permissions, and auditing.
- Automate rotation safely with retries, idempotency, and failure detection.
- Design safe rollbacks and distinguish rollback from continuing to use a compromised credential.
- Test rotation, verify no consumers remain on the old credential, and revoke on schedule.

This lesson focuses on credential lifecycle governance in application systems. Specific lifetimes and algorithms must comply with applicable standards, threat models, regulatory mandates, and deployed providers.

## 2. What is a credential?

A credential is information or an artifact used to authenticate a principal or authorize performing an operation. In a key management system, a credential can be bound to a user, service, device, application, or key operation.

| Type | Examples | Role |
|---|---|---|
| User authenticator | Password, passkey, security key | Authenticate users |
| Machine secret | API key, client secret | Authenticate applications or workloads |
| Database credential | Username/password, client certificate | Authorize database connections |
| Service identity credential | Private key, workload token | Service-to-service authentication |
| Cryptographic key | DEK, KEK, signing key, MAC key | Encrypt, decrypt, sign, or authenticate data |
| Certificate | X.509 server/client certificate | Bind a public key to an identity and purpose |
| Session credential | Session cookie, access token, refresh token | Maintain or renew an authenticated session |

Not every credential is a key. A password is a user-supplied secret; a certificate typically contains a public key and identity attributes; an access token is a bearer capability; a private key is key material used for cryptographic operations.

A sound rotation policy must specify exactly what is being replaced. For instance, renewing a certificate does not necessarily generate a new key pair; changing a password does not mean changing the password hashing algorithm; replacing a KEK does not necessarily require re-encrypting all data ciphertexts.

## 3. Rotation, renewal, rekey, rewrap, and revoke

The following operations are related yet not interchangeable:

| Operation | What changes | Example |
|---|---|---|
| Rotation | Active credential is replaced with a new one and consumers migrate to it | API key v1 to v2 |
| Renewal | Extends validity period of a credential or certificate | Renewing a server certificate |
| Rekey | Generates new key material | Creating a new signing key pair |
| Rewrap | Re-wraps the same DEK using a different KEK | KEK v1 to KEK v2, preserving data ciphertext |
| Re-encrypt | Decrypts data and re-encrypts with a new key/algorithm | Migrating legacy ciphertext to AES-GCM |
| Password hash upgrade | Recomputes password verifier with new KDF/parameters after password verification | Legacy PBKDF2 cost to new profile |
| Revoke | Causes a credential to no longer be accepted | Revoking an API key or certificate |
| Disable | Temporarily or permanently blocks operations per provider/policy state | Disabling a key in KMS |
| Destroy | Destroys key material per governance workflow | Destroying a DEK after dependencies expire |

A rotation typically ends by revoking or disabling the old credential. However, in certain cases, the old credential must still be retained to verify historical data or decrypt legacy ciphertexts during retention. In such cases, separate permissions for creating new data from permissions for reading/verifying legacy data.

### Distinguishing examples

- Replacing API key v1 with v2 is rotation.
- Extending a certificate for another year with the same public key is renewal.
- Issuing a certificate with a new key pair is rekeying plus renewal.
- Re-wrapping a DEK with a new KEK is rewrapping.
- Replacing the DEK and re-encrypting payloads is re-encryption.
- Disabling an exposed API key is emergency revocation/disablement.

## 4. Why rotate?

Credentials can be leaked, copied, stored in too many places, or persist after a principal no longer requires access. Rotation limits the lifetime and blast radius of a credential.

Common reasons:

- Evidence or suspicion of credential exposure.
- Personnel departing the organization or changing roles.
- Service accounts, workloads, or vendors no longer needing access.
- Secrets having been used in an insecure environment.
- Keys reaching their cryptoperiod or policy usage limits.
- Certificates nearing expiration or requiring key pair replacement.
- Changes in algorithms, key sizes, or security standards.
- Changes in tenant, environment, ownership, or trust boundary.
- Credentials shared too broadly requiring identity/permission separation.
- Vendors or systems mandating periodic changes per policy.

Rotation does not undo all consequences of a compromise. If an attacker already exfiltrated plaintext data or abused credential permissions to alter systems, changing the secret only stops further use of the old credential. Incident response is required to assess affected data, permissions, persistence, and prior actions.

## 5. Rotation policies differ across credential types

Never apply a single rotation schedule uniformly across user passwords, API keys, database secrets, signing keys, and DEKs. Each category carries different risks, dependencies, and revocation mechanics.

| Credential | How rotation is determined |
|---|---|
| User password | Driven by compromise events, suspected exposure, resets, or authentication triggers; avoid forced periodic changes if current standards do not require them |
| API key / client secret | Based on exposure risk, privilege level, expiration, overlap capability, and policy |
| Database password | Based on secret policy, access scope, ability to create parallel principals, and connection pool lifecycles |
| Service private key | Based on cryptoperiod, signing/authentication purpose, HSM policy, and ability to distribute new public keys |
| KEK | Based on cryptoperiod, usage limits, provider capabilities, and wrapped DEK dependencies |
| DEK | Based on data scope, volume of data/operations, compromise, and re-encryption requirements |
| TLS certificate | Based on validity period, CA policy, key reuse policy, and ability to deploy new certificates |
| Access / refresh token | Based on expiry, session policy, signing key rotation, and revocation events |

Policies must explicitly state the owner, purpose, algorithm, key ID, consumers, expiration, triggers, overlap window, rollback conditions, and revocation criteria. Never pick an arbitrary number of days without explaining the threat model and operational requirements.

## 6. User passwords: change by risk, not mechanically

User passwords differ from machine secrets. Forcing people to change passwords on short fixed schedules leads them to pick predictable passwords, append digits, or reuse older patterns.

Modern NIST authentication guidance advises verifiers not to require periodic password changes unless there are indicators of compromise. Verifiers should mandate changes when evidence shows a password was exposed or is no longer secure. Organizations must verify the exact standard versions and compliance mandates applicable to their systems.

Events that should trigger a password change or reset:

- Evidence that the password appears in breached credential datasets.
- Indicators of account takeover.
- The password was shared or entered into a phishing site.
- User requests a change or loses control of a recovery method.
- Administrators determine the credential is no longer trustworthy.

### Secure password change workflow

1. Authenticate the user via their active session or appropriate step-up authentication.
2. Validate the new password against length policies, blocklists, and common/breached password checks.
3. Compute the password verifier using an approved KDF, unique salt, and current parameters.
4. Persist the new verifier atomically.
5. Revoke or invalidate sessions/refresh tokens per policy.
6. Notify of the change via registered channels without sending the new password.
7. Record an audit event containing no password or hash.
8. If changed due to compromise, investigate prior activity and related credentials.

Never store plaintext passwords to support rotation. Never "encrypt passwords to decrypt when needed"; authentication passwords should be stored as appropriate password hashes.

### Password hash upgrades vs. password rotation

If the KDF or cost parameters are outdated, the system can upgrade the password hash upon a successful login: verify the password against the old verifier, then compute a new verifier using the entered password. This upgrades verifier storage, rather than forcing the user to change their password.

## 7. Machine credentials and API keys

API keys or client secrets are typically stored in a secret manager and used by multiple service consumers. Replacing a secret requires coordinating the issuer, distribution store, and every consumer.

A common overlap workflow:

1. Create API key v2 with an identity and permissions equivalent to or narrower than v1.
2. Store v2 in the secret manager under a new version.
3. Grant secret v2 read access to the exact consumers.
4. Deploy consumers supporting v2 and verify connectivity.
5. Shift traffic or configuration to v2.
6. Monitor requests, authentication errors, and any consumers still using v1.
7. Wait for the policy overlap window to elapse.
8. Revoke v1 and verify all requests using v1 are rejected.
9. Remove secret v1 from distribution stores per retention/audit policy.

If an API provider allows only one active key at a time, an alternative mechanism is needed: create a second principal, use parallel key slots, or coordinate a maintenance window. Never revoke the old key before new consumers are ready, unless the old key is compromised and emergency containment is required.

### Constraining API keys

- Each service or integration gets its own dedicated key.
- Bind keys to scopes, audiences, tenants, and environments.
- Never share one global key across multiple applications.
- Never embed keys in source code, container images, or frontends.
- Never log `Authorization` headers or secrets.
- Prefer workload identities and short-lived tokens when supported by the platform.
- Track last-used timestamps and reject keys lacking an owner.
- Ensure immediate disablement capability upon compromise.

## 8. Database credential rotation

Database credentials are commonly held inside connection pools. Changing a password in the database while leaving applications on an old pool can create a split state: existing connections keep working while new connections fail.

A safe implementation uses two database principals with equivalent permissions during the overlap period:

1. Create a new principal, e.g., `app_runtime_v2`.
2. Grant strictly required permissions; never grant elevated permissions merely to ease migration.
3. Update the secret manager with the new credential.
4. Deploy new application instances or refresh pools to use the new principal.
5. Verify queries, transactions, background jobs, and health checks.
6. Wait for old connections to drain and verify no new logins occur under the old principal.
7. Revoke permissions or lock the old principal.
8. Drop the old principal per database governance procedures.

Some databases support dual passwords for the same user or dedicated password-overlap features; exact behavior depends on engine and version. Check database documentation rather than assuming all platforms behave identically.

### Connection pools

When rotating credentials:

- Never edit the password in an active pool and assume all connections updated.
- Create a new pool, run health checks, shift traffic, and drain the old pool.
- Configure an appropriate maximum connection lifetime so older connections phase out gradually.
- Ensure in-flight transactions complete per policy.
- Enforce timeouts and retry limits to prevent connection storms if a secret is misconfigured.
- Verify background workers, batch jobs, migration tools, and auxiliary services.

Never keep two high-privilege database principals active indefinitely. Overlap windows must have a deadline and completion evidence.

## 9. Rotation for service accounts and workload identities

Service accounts often outlive individuals and may be shared across multiple deployments. Long-lived static credentials increase exposure risk and obscure ownership.

Improvements:

- Separate identities by workload, namespace, environment, and service.
- Use workload identities or federation to avoid distributing long-lived secrets.
- Use short-lived tokens with explicit audiences and scopes.
- Provision private keys inside an HSM or signing service when signatures are required.
- Use credential versions and key IDs to track consumers.
- Automate provisioning, refreshing, and revocation aligned with the workload lifecycle.
- Assign an owner and expiration to every service identity.

If a workload uses client certificates, coordinate issuing the new certificate, distributing the trust chain, deploying consumers, and revoking the old certificate. If a private key is exposed, rekey and evaluate certificate revocation; renewing a certificate with the same key does not resolve a compromise.

## 10. Cryptographic key rotation

Rotation for cryptographic keys must depend on key type and operation.

| Key type | Impact during rotation |
|---|---|
| Data-encrypting DEK | Typically requires re-encrypting data or creating a new DEK for new data |
| DEK-wrapping KEK | Can rewrap DEKs without modifying data ciphertexts |
| Signing private key | New data is signed with the new key; old public keys may need retention to verify historical signatures |
| MAC key | Creators and verifiers must coordinate key/version transitions |
| TLS private key | Requires a new certificate bound to the new public key and rollout across TLS terminators |
| Password pepper | Requires a verifier migration strategy; cannot simply swap peppers without the password or multi-version design |

### Originator usage period and recipient usage period

A key can cease being used to create new data while still remaining necessary to process previously created data:

- Originator usage period: duration a key is allowed to generate new signatures, MACs, or ciphertexts.
- Recipient usage period: duration a key remains allowed to verify, decrypt, or process historical data.

Do not equate "no longer active for encrypt/sign" with "safe to destroy immediately." For a KEK, the old key may still need unwrap permission to recover wrapped DEKs; for a signing key, the old public key may be needed to verify archives. Policies must separate permissions by operation.

### Rotation does not necessarily re-encrypt everything

- KEK rotation can usually rewrap DEKs.
- DEK rotation typically requires re-encrypting dependent data.
- Signing key rotation only changes the key used for new signatures; past signatures cannot be silently replaced.
- Certificate renewal with the same key is not rekeying.
- When a key is compromised, separately assess all data and signatures created during the exposure window.

## 11. Certificate renewal and certificate rekeying

Certificates have validity periods and can be renewed prior to expiration. However, renewal and rekeying mean different things:

- Renewal: issuing a new certificate, potentially reusing the existing key pair.
- Rekey: generating a new key pair and issuing a new certificate containing the new public key.
- Revocation: CA marks a certificate as no longer trusted via revocation mechanisms.

When a certificate approaches expiration, the workflow should:

1. Check Subject/SAN, EKU, Key Usage, issuer, and certificate policy.
2. Decide whether a new key pair is required or renewal suffices.
3. Generate a new key if required by policy or threat model.
4. Generate a CSR and issue the new certificate.
5. Deploy the certificate chain across all TLS terminators.
6. Test SNI, hostname verification, and trust chains.
7. Monitor handshakes and consumers.
8. Revoke the old certificate if warranted and required by policy.

If the old private key was compromised, renewing with the same public key is insufficient. Rekey, assess usage scope, and revoke the old certificate per CA procedures.

## 12. Tokens, sessions, and signing keys

Access tokens are typically short-lived; refresh tokens live longer and can be rotated upon use. Token rotation must align with session policy.

Key principles:

- Short-lived access tokens limit the usage window if leaked.
- Refresh token rotation can issue a new token on every refresh and detect reuse of old tokens.
- Upon detecting reuse, revoke the token family or session per policy.
- Never store bearer tokens in logs or analytics.
- Bind tokens to issuer, audience, scope, subject, and expiry.
- Implement logout/revocation mechanisms matching the token architecture.

For asymmetrically signed JWTs, signing key rotation requires key IDs (`kid`) and overlap:

1. Publish the new public key in JWKS or the trust registry.
2. Wait for consumers to refresh and be able to verify the new key.
3. Switch the issuer to sign tokens with the new private key.
4. Continue publishing the old public key while older tokens remain valid.
5. Once old tokens expire and no dependencies remain, remove the old public key per policy.

Never remove the old public key immediately when starting to sign with the new key; already-issued tokens still need verification. If a private key is compromised, an emergency workflow must revoke tokens/keys and assess issued tokens.

## 13. Defining the overlap window

The overlap window is the period during which both the new credential and old credential are accepted per policy so consumers can transition.

Overlap duration depends on:

- Rollout time across all instances/regions.
- Secret caches and refresh intervals.
- Connection pool or session lifetimes.
- Token/certificate validity windows.
- Offline or scheduled batch consumers.
- Rollback feasibility.
- Severity of risk if the old credential is exposed.

Do not set an overlap too short such that old credentials are revoked mid-deployment. Nor should overlap be infinite. Enforce a deadline, telemetry proving legacy consumers have stopped, and a procedure to handle unidentified consumers.

For a compromised credential, do not use a normal overlap if continuing to accept the old credential creates risk. Execute emergency containment and manage availability per the incident plan.

## 14. State machine for rotation

A rotation workflow can be modeled using states:

~~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> PREPARED: Create new credential
    PREPARED --> DISTRIBUTED: Store and distribute
    DISTRIBUTED --> CUTOVER: Consumers start using new
    CUTOVER --> VERIFYING: Check traffic and errors
    VERIFYING --> OVERLAP: New stable, keep old temporarily
    OVERLAP --> REVOKED: Overlap ended, evidence verified
    VERIFYING --> ROLLBACK: Error detected
    ROLLBACK --> ACTIVE: Restore old config if safe
    ACTIVE --> EMERGENCY_REVOKE: Old credential compromised
    PREPARED --> ABORTED: Cancel before cutover
    DISTRIBUTED --> ABORTED: Cancel before cutover
    REVOKED --> [*]
    EMERGENCY_REVOKE --> [*]
~~~~

State semantics:

| State | Rule |
|---|---|
| ACTIVE | Current credential is active under operation policy |
| PREPARED | New credential has been created, not yet distributed to traffic |
| DISTRIBUTED | Consumers have been granted read access to the new credential |
| CUTOVER | Consumers are transitioning to the new credential |
| VERIFYING | Measuring errors, traffic, and version usage |
| OVERLAP | Old credential remains accepted for a bounded period |
| REVOKED | Old credential is no longer accepted |
| ROLLBACK | Revert to previous credential if it remains safe |
| EMERGENCY_REVOKE | Revoke immediately due to compromise or severe risk |
| ABORTED | Cancel rotation before cutover completes |

The state machine must be persisted durably. Never rely solely on an in-process variable, since restarts, multi-region runs, or worker retries can lose state.

## 15. Standard rotation workflow

A practical workflow can be divided into eight phases:

### Phase 1: Inventory and preparation

- Identify credential ID, version, owner, and purpose.
- List all consumers, regions, jobs, backups, and dependencies.
- Check policy, provider capabilities, and operation permissions.
- Evaluate overlap window and rollback conditions.
- Define success criteria and deadlines.

### Phase 2: Create the new credential

- Generate new secret/key via an appropriate random source or KMS/HSM.
- Assign a unique ID/version.
- Apply least-privilege scope.
- Record metadata and audit events.
- Never write raw secrets to logs or tickets.

### Phase 3: Controlled distribution

- Store the new credential in the secret manager.
- Grant read access strictly to authorized consumers.
- Verify secret version and access policy.
- Never distribute over chat, email, or unprotected config files.

### Phase 4: Migrate consumers

- Deploy consumers supporting the new version.
- Refresh secret caches or connection pools in a controlled manner.
- Use canary/rolling deployments where appropriate.
- Verify health, authentication success, and business operations.

### Phase 5: Observe

- Count requests by credential version.
- Monitor authentication errors and latency.
- Identify consumers still using the old version.
- Check batch jobs and infrequently active workloads.
- Do not declare completion from a single health check.

### Phase 6: Revoke the old credential

- Revoke only after criteria are met and the overlap window expires.
- Verify all consumers have migrated.
- Revoke at the issuer/provider.
- Test that the old credential is rejected.
- Clear caches and copies per retention policy.

### Phase 7: Post-rotation verification

- Verify core operations and recovery flows.
- Check audits, key usage, and provider state.
- Check backups/DR if the credential is involved.
- Confirm zero new requests use the old credential.

### Phase 8: Close and preserve evidence

- Record old/new versions, timestamps, owner, and outcome.
- Document exceptions and unmigrated consumers.
- Store audit evidence containing no secrets.
- Update inventory and next rotation schedule.

## 16. Safe rollout with expand, migrate, contract

The expand-migrate-contract pattern reduces risk when multiple services share a credential dependency:

~~~~mermaid
flowchart LR
    A[Expand: issue new credential] --> B[Consumers support both old and new versions]
    B --> C[Migrate: shift traffic/consumers to new]
    C --> D[Measure: verify zero usage of old]
    D --> E[Contract: revoke old credential]
~~~~

**Expand:** issue the new credential and teach consumers how to use it. The system temporarily accepts both versions.

**Migrate:** shift consumers in batches, monitor errors, and track usage. For databases, create a new principal and switch connection pools; for JWTs, publish the new public key before the signer starts using the new private key.

**Contract:** once sufficient evidence is gathered, revoke the old credential and clean up copies. Never skip this step, because the old credential remains a valid access path until revoked.

Do not run the contract phase immediately after deploying one application instance. Account for low-frequency consumers, cron jobs, standby regions, and DR procedures.

## 17. Java example: policy by credential version

The following example illustrates a policy separating usage permissions for new and legacy credentials. It holds no secrets; actual secrets must be fetched from a secret manager or provider via workload identity.

~~~~java
import java.time.Instant;
import java.util.Objects;

public final class CredentialVersionPolicy {
    public enum State {
        PREPARED,
        ACTIVE,
        VERIFY_ONLY,
        REVOKED
    }

    public record Version(
            String id,
            int version,
            State state,
            Instant verifyUntil
    ) {
        public Version {
            Objects.requireNonNull(id);
            Objects.requireNonNull(state);
            if (id.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid credential version");
            }
        }
    }

    private CredentialVersionPolicy() {
    }

    public static void requireForNewAuthentication(Version credential) {
        if (credential.state() != State.ACTIVE) {
            throw new SecurityException(
                    "Credential version is not active for new use"
            );
        }
    }

    public static void requireForVerification(
            Version credential,
            Instant now
    ) {
        Objects.requireNonNull(now);

        if (credential.state() == State.REVOKED
                || credential.state() == State.PREPARED) {
            throw new SecurityException("Credential is not accepted");
        }

        if (credential.state() == State.VERIFY_ONLY
                && (credential.verifyUntil() == null
                    || now.isAfter(credential.verifyUntil()))) {
            throw new SecurityException(
                    "Credential verification window has ended"
            );
        }
    }
}
~~~~

In this example, `ACTIVE` is allowed for new operations; `VERIFY_ONLY` is allowed solely for verification within its deadline. `PREPARED` is not yet accepted and `REVOKED` is rejected.

Production policies must additionally check purpose, tenant, audience, provider state, key usage, caller identity, and authorization. Do not treat this enum as the sole source of truth if the provider/KMS tracks independent states. On conflict, reconcile against the authoritative state and fail closed per policy.

## 18. Java example: atomic credential configuration cutover

An application can hold a reference to the active credential version. Only after the new secret is created, distributed, and verified does the application swap the reference. The following example models metadata references only, without storing raw secrets inside `AtomicReference`.

~~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class ActiveCredentialReference {
    public record Reference(String secretId, String version) {
        public Reference {
            Objects.requireNonNull(secretId);
            Objects.requireNonNull(version);
            if (secretId.isBlank() || version.isBlank()) {
                throw new IllegalArgumentException("Invalid secret reference");
            }
        }
    }

    private final AtomicReference<Reference> active;

    public ActiveCredentialReference(Reference initial) {
        this.active = new AtomicReference<>(
                Objects.requireNonNull(initial)
        );
    }

    public Reference current() {
        return active.get();
    }

    public boolean cutover(
            Reference expectedOld,
            Reference preparedNew
    ) {
        Objects.requireNonNull(expectedOld);
        Objects.requireNonNull(preparedNew);

        if (expectedOld.equals(preparedNew)) {
            throw new IllegalArgumentException(
                    "New reference must differ from old reference"
            );
        }

        return active.compareAndSet(expectedOld, preparedNew);
    }
}
~~~~

Compare-and-set prevents overwriting another cutover that occurred within the same process. In multi-instance systems, use versioning/leases/transactions or a control plane with appropriate consistency; a local `AtomicReference` does not coordinate across a cluster.

Never delete the old credential immediately after swapping the pointer. Maintain overlap, consumer telemetry, connection/session draining, and governance-driven revocation.

## 19. Automating rotation

Automation reduces manual toil and errors from forgotten rotations, yet automation requires scoped permissions and durable state.

A rotation controller can perform:

- Read inventory and policies.
- Detect credentials nearing expiration or cryptoperiod.
- Create new versions via the secret manager/KMS.
- Grant permissions to consumers.
- Send signals or update configurations.
- Run health checks and verify operations.
- Monitor old/new usage.
- Revoke the old credential once criteria are met.
- Emit audit events and notify owners.

### Required properties

- **Idempotency:** re-running the same rotation does not spawn infinite credentials.
- **Concurrency control:** two controllers cannot simultaneously cut over the same identity.
- **Durable state:** restarts do not lose the current phase.
- **Least privilege:** the controller only has permissions to create, read metadata, and revoke assigned credentials.
- **Approval gate:** critical keys or identities may require dual control.
- **Rate limiting:** avoid rotating thousands of credentials simultaneously and causing widespread outages.
- **Observability:** metrics per version, consumer, region, and outcome.
- **Safe retries:** retries never revoke the old credential before new consumers are ready.

Never automatically rotate every credential in a single batch without assessing load and blast radius. Use batches, canaries, and circuit breakers.

## 20. Rollback and conditions where rollback is prohibited

Rollback may be necessary if a new credential fails to work, yet it is safe only if the old credential remains trustworthy.

Rollback is permitted when:

- The old credential has not been compromised.
- The old credential remains active/accepted by the provider.
- No policy or incident mandates revocation.
- Reverting does not cause a security downgrade.
- Evidence and responsible approvals exist.

Never roll back to an old credential when:

- The old credential was leaked or stolen.
- The old private key was compromised.
- The old certificate was revoked.
- The old policy no longer satisfies requirements.
- Attackers could continue using the old credential.

When the old credential is compromised, prioritize containment: revoke, block sessions/tokens, rotate related credentials, and handle availability impact per the incident plan. A deployment rollback must never reinstate a revoked secret.

## 21. Emergency rotation upon credential exposure

Emergency rotation aims to rapidly isolate an exposed credential. Waiting for a normal overlap window is not necessarily required.

Reference workflow:

1. Identify credential ID/version, type, owner, provider, and granted permissions.
2. Block or revoke the exposed credential based on urgency.
3. Revoke sessions/tokens and temporary permissions where possible.
4. Generate a new credential from a trusted source.
5. Update consumers and verify operational flows.
6. Search everywhere the old credential appeared: logs, CI/CD, images, repositories, backups, chats, or endpoints.
7. Audit actions taken using the old credential.
8. Rotate other credentials that may have been exposed simultaneously.
9. Update audit trails, incident records, and preventive controls.

Never merely delete a secret from a file or history and consider the incident closed. If a secret was committed, logged, or packaged in an artifact, assume it may have been copied and revoke it per policy.

## 22. Rotation in KMS/HSM and secret managers

A KMS/HSM may support versioning, automatic rotation, key aliases, scheduled rotation, or operation-specific permissions. Exact behavior depends on the provider.

Verify:

- Does rotation generate new key material or only a new key version?
- Do aliases automatically point to the new version?
- Is the old key still permitted for decrypt/unwrap/verify?
- Do ciphertexts embed the version ID or rely on an alias?
- Is rewrapping or data re-encryption required?
- Do backups/replicas/DR retain all needed versions?
- Does the provider cap version counts, key usage, or retention periods?
- Does rotation emit audit events and enforce approval gates?

Do not assume enabling automatic rotation means all ciphertexts have moved to the new key. Some services only switch the version used for new encryptions, while older key versions remain required to decrypt legacy data.

Secret managers typically store multiple versions. Consumers must specify which version they use rather than reading a shifting alias without accounting for caches and rollouts. Test secret refresh, restarts, failover, and rollback.

## 23. Rotation and access permissions

Rotation is not merely swapping a secret value. It is also an opportunity to reduce privileges and fix identity design.

Every credential requires:

- An accountable owner.
- A specific identity or workload.
- Purpose and allowed operations.
- Scope/resource/tenant.
- Environment.
- Expiration or cryptoperiod.
- Consumer inventory.
- Secret/key version.
- Approval and audit history.

If an API key holds system-wide admin privileges, issuing a new key with identical privileges fails to shrink the blast radius. During rotation, consider splitting keys per service, narrowing scopes, and dropping unneeded permissions.

For signing keys and encryption keys, separate purposes. Never reuse the same key material for both signing and encryption merely for administrative convenience.

## 24. Audits, metrics, and completion evidence

A rotation is considered complete when evidence confirms consumers migrated to the new credential and the old credential is no longer accepted per policy.

Metrics to track:

- Credentials created per day and type.
- Credentials approaching or past expiration.
- Count of consumers using each version.
- Authentication success/failure requests by version.
- Last-used timestamp of the old credential.
- Count of active sessions/connections still tied to the old credential.
- Lead time from `PREPARED` to `REVOKED`.
- Rotation failures, retries, and rollbacks.
- Count of credentials missing owners or consumers.
- Count of secrets detected in unauthorized storage locations.

Audit events should include:

- Credential ID/version (without raw secrets).
- Executing actor/workload.
- Operation and reason.
- Start, cutover, and revocation timestamps.
- Approval reference.
- Provider/KMS identity.
- Outcome and error category.
- Consumer coverage and verification evidence.

Never log passwords, API keys, private keys, access tokens, or secret values into audit logs. Secret hashes should also not be logged automatically if they risk aiding guessing or unintended correlation.

## 25. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Application fails immediately after rotation | Consumers have not received the new secret | Verify version, read permissions, and rollout |
| Some instances succeed while others fail | Inconsistent caches or instance configs | Refresh by version, canary, and inspect each instance |
| Random database connection failures | Old and new pools coexist improperly | Build new pool, health-check, shift traffic, drain old pool |
| New tokens fail verification | Verifiers lack the new public key | Publish public key before signer cutover |
| Old tokens suddenly fail | Old public key removed too early | Retain public key per token lifetime and policy |
| Legacy ciphertext fails decryption | Old key version deleted or alias semantics changed | Restore key dependency and check version IDs |
| Repeated rotation runs spawn many secrets | Missing idempotency/concurrency control | Use operation IDs, durable state, and CAS |
| Old credential still in use | Infrequent consumers or missing telemetry | Inventory cron jobs, DR, regions, and offline consumers |
| Rollback fails | Old credential already revoked or compromised | Use incident recovery and a new credential |
| Rotation leaks a secret | Secret printed to logs or pipeline output | Redact logs, use secret manager, and audit access |

## 26. Real-world scenarios

### Scenario A: Partner API key

A payment service uses API key v1 to call a partner. The partner supports two simultaneously active keys.

Operations creates v2, stores it in the secret manager, grants workload access, and runs a canary deployment. Once all instances send requests successfully using v2, dashboards show zero v1 requests, and batch jobs finish, operations revokes v1. If v1 had been leaked, they must revoke immediately and coordinate with the partner to handle any disruption per the incident plan.

### Scenario B: Database password

An application runs 40 instances with connection pools. Changing the password on the same database user prevents old instances from opening new connections once the old password is invalidated.

The solution is creating database principal v2 with least-privilege grants, deploying new pools, shifting traffic, draining old pools, and then revoking principal v1. Verify background workers, cron jobs, and disaster recovery environments as well.

### Scenario C: JWT signing key

An authorization service signs JWTs using key K1. Verifiers pull public keys from JWKS. If the issuer switches to K2 before public key K2 is distributed, verifiers reject new tokens.

The right workflow publishes public key K2, waits for caches/consumers to refresh, switches the issuer to sign with K2, keeps K1 for remaining valid tokens, and only then removes K1. When K1 is compromised, an emergency workflow must revoke tokens and keys per policy rather than keeping overlap for convenience.

### Scenario D: KEK rotation

A system uses KEK-v1 to wrap DEKs. When KEK-v2 is created, the service can rewrap DEKs to KEK-v2 while leaving data ciphertexts untouched. However, KEK-v1 must retain unwrap capability until all required wrapped DEKs, backups, and archives have migrated. If a DEK is compromised, rewrapping alone is insufficient; a new DEK must be generated and the data re-encrypted.

## 27. Implementation checklist

### Before rotation

- [ ] Owner, purpose, identity, and consumer inventory exist.
- [ ] Credential type and dependent operations are identified.
- [ ] Trigger, overlap window, and deadline are defined.
- [ ] Provider/KMS/secret manager capabilities are verified.
- [ ] New credential and properly scoped access permissions exist.
- [ ] Rollback and emergency revocation plans exist.
- [ ] Canary, health checks, and telemetry are ready.

### During rotation

- [ ] New credential is generated and stored securely.
- [ ] Consumers receive the exact version.
- [ ] Secret values are never logged.
- [ ] Every instance/region can be verified.
- [ ] Connections/sessions/caches refresh properly.
- [ ] Retries enforce idempotency and concurrency control.
- [ ] Old credential is retained strictly within the approved overlap.

### After rotation

- [ ] New traffic uses the new credential.
- [ ] Cron jobs, batch jobs, backups, and DR consumers are verified.
- [ ] Old credential is revoked/disabled on schedule.
- [ ] Negative tests confirm the old credential is rejected.
- [ ] Secret caches and lingering copies are cleaned up.
- [ ] Inventory, owner, and expiration are updated.
- [ ] Audit evidence contains no secrets.
- [ ] Completion evidence and any remaining exception deadlines are documented.

## 28. Self-check questions

**1. What is credential rotation?**

Replacing an active credential with a new credential, migrating consumers to the new credential, verifying, and revoking the old credential per policy.

**2. How does rotation differ from renewal?**

Rotation replaces the active credential; renewal extends the validity period and may retain the same key pair.

**3. How does rotation differ from rekeying?**

Rotation is the overall transition workflow; rekeying creates new key material, often as one part of rotation.

**4. Does rewrapping require re-encrypting data ciphertexts?**

Not necessarily. Rewrapping only changes the wrapping layer around the DEK using a new KEK; data ciphertexts can stay unchanged.

**5. Should everyone be forced to change passwords every 30 or 90 days?**

Do not enforce mechanically. Per modern authentication guidance, change passwords upon indicators of compromise or risk events; specific policies must follow applicable standards.

**6. Is a password hash upgrade a password rotation?**

No. It changes how the verifier is stored after a successful password authentication.

**7. Why is an overlap window needed?**

So consumers can migrate to the new credential while the old credential remains accepted for a bounded duration, reducing disruption.

**8. Should an overlap window last indefinitely?**

No. Clear deadlines, telemetry, and revocation criteria are required.

**9. When the old credential is compromised, should a normal overlap be kept?**

No, if continuing to accept it introduces risk. Execute containment and emergency revocation per the incident plan.

**10. Why must database rotation account for connection pools?**

Existing connections may keep working while new connections fail due to the changed password; pools must be refreshed and drained in a controlled way.

**11. When rotating a JWT signing key, which component must be distributed first?**

The new public key must be published to verifiers before the issuer starts signing with the new private key.

**12. Should the old public key be deleted immediately upon switching to a new signing key?**

No. Older tokens or signatures may still need verification within their validity and retention policies.

**13. Does automatic KMS rotation automatically re-encrypt all ciphertexts?**

Never assume so. Check provider semantics and key versions recorded in ciphertexts.

**14. Does rotation replace incident response?**

No. If a credential was used unauthorizedly, investigate actions, data, and persistence in addition to swapping the secret.

**15. Why inventory consumers before rotating?**

To avoid missing services, cron jobs, standby regions, backups, or low-activity workloads still relying on the old credential.

**16. When is rolling back to an old credential prohibited?**

When the old credential is compromised, revoked, disallowed by policy, or reusing it creates a security downgrade.

**17. How does idempotency help rotation automation?**

It prevents retries from spawning multiple credentials or executing repeated cutover/revocation steps unintentionally.

**18. Can credential IDs/versions be recorded in audits?**

Necessary metadata may be recorded per policy, but raw secrets or token values must never be logged.

**19. Should multiple services share one API key?**

No. Separating credentials by workload and scope shrinks blast radius and clarifies ownership.

**20. When is rotation considered complete?**

When consumers have migrated, new operations use the new version, the old credential is revoked per policy, and verification evidence exists.

## 29. References

- NIST SP 800-57 Part 1 — Recommendation for Key Management: cryptoperiod, key lifecycle, and key governance.
- NIST SP 800-63B-4 — Digital Identity Guidelines: Authentication and Authenticator Management; reference current requirements for password policy.
- NIST SP 800-132 — Recommendation for Password-Based Key Derivation.
- NIST SP 800-131A — Transitioning the Use of Cryptographic Algorithms and Key Lengths.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile.
- RFC 7517 — JSON Web Key (JWK).
- RFC 7519 — JSON Web Token (JWT).
- RFC 7515 — JSON Web Signature (JWS).
- Official documentation of the deployed secret manager, KMS, HSM, database engine, and identity provider; specifically regarding versioning, overlap, revocation, caching, and automatic rotation.
