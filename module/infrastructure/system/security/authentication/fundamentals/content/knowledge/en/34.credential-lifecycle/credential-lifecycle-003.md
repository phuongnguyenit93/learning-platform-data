# Credential Rotation

## Learning Objectives

A service might use a password to log into a database, an API key to call a partner API, a certificate to authenticate a workload, and a private key to sign tokens. These credentials have different lifecycles, yet all of them can leak, expire, be used beyond their intended scope, or become obsolete. Replacing a credential too early before consumers update can cause service outages; keeping an old credential too long gives attackers extra time to abuse it.

**Credential rotation** is the process of replacing a currently trusted credential with a new one, migrating dependent components to the new credential, verifying operation, and invalidating the old credential according to a controlled plan. A credential may be a password, API key, client secret, encryption key, token signing key, SSH key, digital certificate, or workload credential.

Rotation is part of the credential lifecycle alongside issuance, enrollment, storage, use, renewal, revocation, and destruction. Its goal is to reduce credential exposure time, limit the blast radius of compromise, and maintain service continuity.

This lesson belongs to the **Credential lifecycle** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Credential rotation helps manage these authentication artifacts throughout their lifecycle, from issuance to replacement or revocation.

After this lesson, you will be able to:

- Distinguish rotation, renewal, revocation, replacement, and rekeying.
- Identify when scheduled, event-driven, or emergency rotation is required.
- Design staged rollouts, overlaps, cutovers, and retirement to avoid downtime.
- Choose appropriate strategies for passwords, API/client secrets, SSH keys, certificates, signing keys, and encryption keys.
- Manage versions, key identifiers, KMS/HSM, secret managers, and credential access permissions.
- Distinguish rotation of signing keys, encryption keys, and refresh tokens.
- Handle compromises, rollbacks, un-migrated consumers, and distributed systems.
- Build audit trails, automation, Java policy models, and rotation test suites.

## 1. What Is Credential Rotation?

A credential is data or an artifact carrying a secret/key used by a system to authenticate or protect an operation. Examples include:

- User passwords or service account passwords.
- API keys and OAuth client secrets.
- Private keys used to sign JWTs, sign artifacts, or authenticate SSH.
- TLS certificates and their corresponding private keys.
- Data encryption keys or Key Encryption Keys (KEKs).
- Workload, service account, or device credentials.
- Recovery codes and authenticator seeds, following appropriate replacement procedures.

Over time, credentials can be copied, accidentally logged, committed to repositories, leaked via malware-infected machines, retained by former employees, or fall out of compliance with policy. Rotation replaces credentials to narrow the window during which an old credential can be used.

### Rotation Is More Than Generating a New String

A complete rotation must address both producer and consumer:

1. Generate the new credential at an authoritative source.
2. Distribute the new credential to authorized consumers.
3. Switch consumers to use the new credential.
4. Verify consumers operate properly using the new credential.
5. Stop accepting the old credential.
6. Revoke, delete, or destroy the old credential as appropriate for its type.
7. Review logs, metrics, and audits to confirm no remaining dependency on the old credential.

If a new secret is simply generated while consumers keep using the old one, rotation is incomplete. If the old credential is deleted before all consumers migrate, the system may suffer an outage.

### Example

A backend calls a payment service using API key version A. The provider allows two keys simultaneously.

- The backend creates key B and stores it in the secret manager.
- A subset of instances is updated to read key B.
- Health checks and logs confirm requests using key B succeed.
- All remaining instances migrate to B.
- After observing no legitimate requests using A, administrators revoke A.
- Secret A is removed from storage per retention policy; audit logs retain metadata about the rotation.

Transitioning with an overlap avoids downtime. If key A has been compromised, emergency revocation is required per incident policy; do not extend overlap merely for operational convenience.

## 2. Distinguishing Rotation, Renewal, Revocation, Replacement, and Rekeying

These terms are related but describe distinct actions.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Rotation** | Transitioning from an active credential to a new one via a defined workflow | Replacing API key A with key B |
| **Renewal** | Extending or re-issuing a credential/certificate per lifecycle | Renewing a TLS certificate before expiration |
| **Revocation** | Rendering a credential unacceptable prior to expiration | Revoking a compromised certificate |
| **Replacement** | Swapping an old credential for a new one; may follow loss or damage | Enrolling a new passkey after losing a device |
| **Rekeying** | Generating a new cryptographic key and shifting operations to it | Replacing a JWT signing key or encryption key |
| **Re-enrollment** | Re-registering an authenticator or credential with the system | Re-enrolling TOTP after losing a phone |
| **Retirement** | Ending use of an old credential after migration | Removing an old SSH public key from servers |

Renewal does not necessarily generate a new private key if the renewal process reuses the old key pair; rekeying creates a new key. A certificate may be renewed with the same key or re-issued for a new key. Policies must state this explicitly to avoid calling every re-issuance operation a rotation.

Credential rotation also differs from OAuth refresh-token rotation. Refresh-token rotation replaces a refresh token after each use or per policy to detect reuse; credential lifecycle rotation typically replaces secrets/keys/certificates on a schedule or upon events. Both mechanisms can coexist, each with its own semantics and incident handling.

## 3. Why and When Is Rotation Needed?

No single fixed schedule fits all credentials. Frequency must depend on credential type, automation capability, sensitivity, exposure window, standards, and threat model.

### Reasons for Rotation

- The credential reaches its expiration date or policy interval.
- Signs of exposure of a secret, private key, or token.
- An employee, vendor, or workload owner leaves the organization.
- Changes in permissions, access scope, or trust relationships.
- Discovery of a shared credential, generic account usage, or insecure storage.
- Changes in cryptographic algorithms, key lengths, or standards.
- Changes in providers, environments, or secret management systems.
- Post-incident, forensic, or compliance requirements.
- A credential was issued for a temporary purpose and is no longer needed.

### Scheduled vs. Event-Driven Rotation

| Type | Trigger | Handling |
| --- | --- | --- |
| **Scheduled rotation** | Policy-defined schedule or lifetime | Automatically generate and migrate as planned |
| **Event-driven rotation** | Change in owner, vendor, permissions, or environment | Rotation tied to change workflow |
| **Emergency rotation** | Compromise or suspected compromise | Rapidly revoke, replace, investigate, and determine scope |
| **Cryptographic migration** | Algorithm or key length no longer acceptable | Generate new key, migrate data/signatures, and retire old key |
| **Workload short-lived renewal** | Workload credential nearing TTL expiry | Automatically issue a new short-lived credential |

### Do Not Force Periodic Password Changes Without Justification

Forcing users to change passwords regularly without signs of compromise can push them toward predictable variations, writing passwords down, or reusing old patterns. For user passwords, prioritize long passwords, blocking common/breached passwords, MFA, and credential-stuffing detection; require changes when there is evidence or suspicion of compromise, or when applicable policy specifically mandates it.

This does not mean all secrets should be kept indefinitely. Service secrets, signing keys, certificates, and encryption keys have their own technical lifecycles. They require rotation based on risk, cryptoperiod, automation capability, and system requirements.

### Defining Cryptoperiod and Maximum Lifetime

A cryptoperiod is the time span during which a key is authorized for use for a specific cryptographic purpose. It depends on the algorithm, key length, volume of data processed, environment, exposure level, and key management policy.

Do not pick a single number for every key. Token signing keys, data encryption keys, TLS keys, and root CA keys have different roles and blast radii. Lifetimes must be defined in crypto and key management policies, alongside an out-of-band compromise procedure.

## 4. Credential Lifecycle Model

A lifecycle model clarifies what state a credential is in and who is authorized to change its state.

### Suggested States

| State | Meaning | Permitted Actions |
| --- | --- | --- |
| REQUESTED | A credential issuance request exists | Verify requester and scope |
| STAGED | New credential created, not yet widely used | Validate metadata and distribute securely |
| ACTIVE | Credential permitted for its intended purpose | Authenticate/sign/encrypt per policy |
| OVERLAP | Both new and old credentials accepted with constraints | Migrate consumers, monitor usage |
| DEPRECATED | Old credential should not be used for new operations | Compatibility handling only if policy permits |
| REVOKED | Credential no longer accepted | Reject all new uses |
| RETIRED | Decommissioned and removed from active configuration | Retain only required audit metadata |
| DESTROYED | Secret/key destroyed per procedure | Key unrecoverable from managed store |

Not every credential needs every state. For instance, a user password can transition directly from old to new in one transaction; certificates or signing keys typically require an overlap phase for verifying systems to update.

### State Transition Rules

- Only an authoritative source may create or activate a credential.
- A new credential must be validated before entering `ACTIVE`.
- `OVERLAP` must have a time limit, scope, and exit criteria.
- `DEPRECATED` does not mean continued indefinite use is permitted.
- `REVOKED` must take effect across verifiers within SLA.
- `DESTROYED` occurs only once no data or backup still requires decryption with that key, unless an approved escrow/archival mechanism exists.
- Never transition a `REVOKED` credential back to `ACTIVE`; if re-use is needed, issue a new credential.

### Overlap Rotation Diagram

```mermaid
stateDiagram-v2
    [*] --> ACTIVE_OLD
    ACTIVE_OLD --> STAGED_NEW: Generate new credential
    STAGED_NEW --> OVERLAP: Distribute and validate
    OVERLAP --> ACTIVE_NEW: Consumers migrated
    OVERLAP --> REVOKED_OLD: Incident or overlap ended
    ACTIVE_NEW --> RETIRED_OLD: No consumers left using old credential
    STAGED_NEW --> REJECTED: Validation failed
    REVOKED_OLD --> [*]
    RETIRED_OLD --> DESTROYED_OLD
    DESTROYED_OLD --> [*]
```

This diagram is a general model. In an emergency rotation, the old credential may transition directly to `REVOKED` with no overlap. For encryption keys, the old key may need to remain in a decrypt-only state to read previously encrypted data; it must not be deleted until re-encryption or rewrapping completes.

## 5. Secure Rotation Workflow

A controlled workflow must define the owner, consumers, scope, deadlines, and completion criteria upfront.

### Step 1: Inventory and Ownership

- Identify the credential ID/version, type, purpose, and owner.
- List producers, consumers, services, environments, and deployment regions.
- Determine if the credential is used in CI/CD, batch jobs, mobile apps, databases, partners, or disaster recovery.
- Locate storage locations: secret manager, KMS/HSM, environment variables, configs, mounted files, keystores, or devices.
- Identify permissions to create, read, use, rotate, and revoke.
- Check whether the credential is shared across multiple services.

If you do not know which consumers use a credential, you cannot conclude that rotation is complete. Inventories must be maintained continuously, not assembled on the day of an incident.

### Step 2: Planning

Specify:

- Trigger and urgency level.
- Where and by whom the new credential will be generated.
- Distribution method to consumers.
- Overlap start and end timestamps.
- Which health checks, metrics, and logs prove successful migration.
- Rollback conditions.
- Who is authorized to revoke the old credential.
- How offline consumers or backup restores are handled.
- Maximum duration the old credential may remain valid.

Never send new secrets via chat, tickets, email, or unprotected documents. Consumers should fetch secrets from a secret manager or via workload identity.

### Step 3: Generate the New Credential

- Generate secrets/keys using a CSPRNG or an appropriate KMS/HSM service.
- Create a new version/identifier; do not overwrite the old version when overlap is needed.
- Select algorithm, key length, and key usage per policy.
- Assign owner, purpose, scope, not-before, expiry, and state.
- Store private keys/secrets in protected managed storage.
- Distribute public keys/certificates or secrets only to authorized consumers.
- Never write raw secrets to logs, telemetry, or shell history.

### Step 4: Staged Rollout

- Update a small subset of consumers or a canary environment.
- Verify connectivity, authentication, signatures, or decryption with the new credential.
- Monitor authentication errors, latency, error rates, retries, and fallbacks.
- Expand rollout in batches if the canary is stable.
- Check workers, batch jobs, failover nodes, and disaster recovery paths.
- Ensure consumers reload secrets safely without requiring simultaneous restarts if architecture supports it.

### Step 5: Cutover and Verification

- Make the new credential the default for new operations.
- Verify new requests sign/authenticate with the new version.
- Count remaining usage of the old credential at verifiers/providers.
- Confirm no legitimate consumer still depends on the old credential.
- Check backups, scheduled jobs, integrations, and DR regions.
- Wait out the planned overlap window, accounting for TTLs, clock skew, and caches.

### Step 6: Revoke and Retire the Old Credential

- Stop accepting the old credential at verifiers or providers.
- Revoke refresh-token families, certificates, or key references as applicable.
- Remove the old credential from consumers, configs, caches, and secret managers per policy.
- Destroy the key in KMS/HSM once certain no valid decryption/verification need remains.
- Retain audit metadata: key ID, version, owner, timestamp, reason, and approver.
- Verify that use of the old credential is rejected.

### Step 7: Close Change and Monitor

- Record outcomes, metrics, and errors encountered during transition.
- Update the inventory and next rotation date.
- Verify the old credential does not appear in repositories, logs, or configs.
- Close the ticket/change only when completion criteria are met.
- Create follow-ups if exception consumers remain or a credential could not yet be retired.

## 6. Overlap, Cutover, and Rollback

Overlap lets verifiers accept both old and new credentials during a transition window. This is useful when producers and consumers cannot update simultaneously.

### When Overlap Is Appropriate

- Multiple instances require phased rollout.
- JWTs are signed with a new key while resource servers need time to refresh JWKS.
- A new TLS certificate is deployed across multiple endpoints.
- A new SSH public key needs installation across multiple hosts.
- An API provider allows two API keys active simultaneously.
- A new encryption key encrypts new data while the old key is still needed to decrypt old data.

### Overlap Constraints

- Overlap duration is bounded and has an owner.
- Accept only two known versions; do not open wildcards.
- The new credential is used for all new operations as soon as canary passes.
- The old credential is accepted only for compatibility, not new issuance.
- Monitor usage per version.
- Enforce a hard cutoff timestamp with advance alerts.
- Do not extend overlap merely because unmanaged consumers haven't been located; make an explicit risk decision.

### Rollback

Rollback must be planned before cutover. Reverting to the old credential is possible if the new credential has a technical defect and the old credential is uncompromised, unrevoked, and still within overlap. Never roll back to a suspected-leaked or revoked credential.

For emergency rotations, rollback is generally inappropriate; fix consumers to use the new credential or issue a third credential. For signing keys, rolling back may cause verifiers to accept the old key again; do so only if the old key remains trusted and policy permits.

### Rollout Stop Criteria

Halt rollout or revert to a safe state when:

- Authentication/signature verification errors exceed thresholds.
- Consumers fail to retrieve the new version.
- KMS/HSM or the secret manager is unavailable.
- There is a mismatch in algorithm, key ID, certificate chain, or permissions.
- Health checks fail to prove the new credential works.
- Signs of compromise appear on the new credential.
- Rotation breaks the ability to read data or verify valid tokens.

## 7. Rotation by Credential Type

Each credential type has distinct semantics. Never apply a single runbook to all of them.

### 7.1. User Passwords

Passwords are user-known secrets, typically stored as salted password hashes with appropriate cost factors.

- When a password is exposed or suspected compromised, require a password change and evaluate associated sessions/tokens.
- Block common passwords, breach-corpus passwords, and overly weak passwords.
- Never send new passwords to users via email or chat.
- Never store passwords in plaintext; use appropriate password hashing.
- After a reset, revoke sessions or require re-login per policy.
- Notify via a verified channel when a password changes.
- Do not force periodic rotation without risk justification or applicable mandate.

Changing a password does not automatically revoke passkeys, TOTP, or API keys. If an incident indicates full account compromise, evaluate and revoke other credentials separately.

### 7.2. API Keys and OAuth Client Secrets

Many providers support two active secrets concurrently. Standard workflow:

1. Generate a new key/secret version.
2. Store it in the secret manager and grant access to consumers.
3. Update consumers via canary rollout.
4. Verify new requests using the new version.
5. Monitor usage of the old version.
6. Revoke the old version at the provider.
7. Delete old copies from storage and confirm the old key is rejected.

If the provider permits only one active secret, schedule a maintenance window or use a parallel credential mechanism such as a second user/service account. Never rotate a secret by overwriting provider and consumer simultaneously without a recovery path.

An OAuth client secret authenticates a confidential client; it is not an end-user password. Rotation must update the exact client registration and every instance using that secret. Public clients cannot protect a client secret; never embed secrets in mobile or browser apps.

### 7.3. SSH Keys

For SSH public-key authentication:

- Generate a new key pair on a trusted device/agent.
- Protect the private key with file permissions, a passphrase, or hardware-backed storage per policy.
- Add the new public key to authorized accounts/hosts.
- Test connectivity with the new key in a separate session.
- Update automation, bastions, CI runners, and recovery hosts.
- Remove the old public key from `authorized_keys` or centralized access management.
- Revoke compromised keys everywhere they may have been installed.
- Inspect audit logs for suspicious activity during the key's exposure window.

Never send private keys to servers or colleagues. Only public keys are distributed to verifiers.

### 7.4. TLS Certificates and Private Keys

Certificates have validity periods and are verified along a chain to a trust anchor. Rotation typically involves:

- Generating a new key pair in an appropriate protected boundary.
- Creating a CSR with the intended SANs, subject, and extended key usage.
- Having the CA issue the new certificate.
- Checking chain, validity, SAN, EKU, key usage, and algorithm.
- Installing the new certificate on endpoints/keystores.
- Testing handshakes from real clients.
- Deploying across all nodes, load balancers, and regions.
- Revoking the old certificate if compromised or no longer needed.
- Monitoring expiry and automating renewal.

Do not check only the expiration date. A certificate can be within its validity window yet have the wrong hostname, missing intermediates, wrong EKU, or a mismatched private key.

### 7.5. JWT Signing Keys

When an issuer signs JWTs with an asymmetric private key, resource servers typically verify them using public keys published via JWKS.

A typical rollover workflow:

1. Generate a new key pair and a unique key ID (`kid`).
2. Publish the new public key in JWKS before signing tokens with it.
3. Wait for verifiers to refresh JWKS or confirm caches have received the new key.
4. Switch the issuer to sign new tokens with the new private key.
5. Keep publishing the old public key for as long as old tokens remain valid, plus clock skew and cache margin.
6. Monitor verification errors and token usage by `kid`.
7. Once the validity window of old tokens expires, remove the old public key from JWKS.
8. Destroy or archive the old private key per key management policy.

Do not remove the old public key immediately when starting to sign with the new key; still-valid old tokens will fail verification. If the old private key is compromised, handle it as an emergency: stop signing, remove trust per the incident plan, revoke tokens/sessions, or enforce server-side checks. Never keep a normal overlap when attackers can forge tokens using the old key.

### 7.6. Encryption Keys and Envelope Encryption

In envelope encryption, data is encrypted with a Data Encryption Key (DEK), and the DEK is wrapped by a Key Encryption Key (KEK) in KMS/HSM.

Two distinct operations exist:

- **KEK rotation / rewrap:** generate a new KEK and re-wrap DEKs with it. Data ciphertext may not need re-encryption.
- **DEK rotation / re-encryption:** generate a new DEK and re-encrypt the data. This may involve large datasets, backups, replicas, and historical copies.

Never delete an old KEK while DEKs or backups wrapped solely by that KEK still exist. Inventory ciphertexts, version metadata, and decryption capability before retirement. If a key is compromised, assess data encrypted during its cryptoperiod and the risk that attackers exfiltrated ciphertexts/DEKs.

### 7.7. Passkeys, TOTP, and Recovery Codes

A passkey is bound to an authenticator with its public key stored by the RP. When replacing a device:

- Enroll the new passkey via an appropriate session/step-up flow.
- Verify the new credential works.
- Notify of the change via a verified channel.
- Remove the old credential if the device was lost or compromised.
- Do not delete the last remaining credential before a valid recovery method exists, unless an incident requires emergency lockout.

TOTP replacement requires generating a new seed and re-enrolling; the old seed must be invalidated once the new seed is verified. Recovery codes must be regenerated and all old codes consumed/revoked upon regeneration. Do not treat displaying a new QR code as complete until the server verifies the first TOTP code.

### 7.8. Workload Identity and Short-Lived Credentials

Workload identity can automatically issue short-lived certificates or tokens based on runtime environment, attestation, or trust relationships. Instead of distributing a long-lived secret to every container:

- Use workload identity to authenticate to the secret manager/KMS.
- Issue short-lived credentials scoped by workload, audience, and permissions.
- Automatically renew before expiry with jitter.
- Validate the new credential before the old one expires.
- Revoke identity bindings when a workload/host is decommissioned or compromised.
- Never bake static secrets into images or container templates.

Short-lived credentials reduce the exposure window upon compromise, but they do not replace authorization, revocation, and workload identity controls.

## 8. Secret Managers, KMS, and HSMs

Rotation requires a trusted credential management source. Individual applications should not invent their own secret generation, storage, and distribution mechanisms.

### Secret Manager

A secret manager can provide:

- Versioning and owner/purpose metadata.
- Access control by workload identity.
- Auditing for read/create/rotate/revoke operations.
- Secret injection or API retrieval.
- Rotation automation and notifications.
- Secret leases or dynamic credentials.
- Retention and destruction policies.

Applications should read only secrets their workload identity is permitted to use. Never grant broad access to all services simply because they run in the same cluster.

### KMS and HSM

KMS manages key lifecycles, policies, versions, cryptographic operations, and audits. An HSM protects private keys in hardware and performs signing/decryption without exporting the private key.

- Use key aliases/versions so consumers have stable references.
- Separate key administration permissions from key usage permissions.
- Require approval for destructive operations or sensitive policy changes.
- Enforce key usage purposes: signing, encryption, key wrapping.
- Track key state, rotation date, expiry, and access events.
- Test KMS/HSM backups, disaster recovery, and recovery procedures.

### Never Store Secrets in Static Configurations

Avoid committing secrets to source code, Docker images, Helm values, build artifacts, logs, shell history, or shared config files. Environment variables can also leak via process inspection, crash dumps, or diagnostics; use platform-appropriate secret injection and restrict access.

## 9. Rotation in Distributed Systems

A system spanning multiple services, regions, workers, queue consumers, and partners cannot update simultaneously. Version and per-consumer state management are essential.

### Consumer Inventory

A rotation record may track:

- Credential ID and version.
- Owner and purpose.
- List of consumers/services/environments.
- Current version used by each consumer.
- Timestamp when the new version was fetched.
- Health/verification results.
- Last usage of the old credential.
- Planned cutoff and actual revocation.
- Exceptions or offline consumers.

Never conclude all consumers have migrated merely because the secret manager holds a new version. Require telemetry or consumer confirmation.

### Event-Driven Rollout

Events announcing a new credential version can be emitted to consumers. Consumers:

1. Receive a notification containing no raw secret.
2. Fetch the new version from the secret manager using their own identity.
3. Validate format/metadata.
4. Create a new client/connection with the new credential.
5. Run a health check using the new client.
6. Shift traffic to the new client.
7. Close old connections.
8. Report active version back to the control plane.

If reload fails, the consumer remains in a safe state and raises an alert. Never delete an active credential before the new client is verified.

### Caches and Propagation Delays

Secret managers, JWKS, DNS, TLS terminators, and application caches can lag behind updates. Overlap plans must account for:

- Cache TTLs and refresh intervals.
- Token lifetimes and clock skew.
- Queues/jobs running on long schedules.
- Offline or scaled-to-zero instances.
- Disaster recovery regions that deploy infrequently.
- Third-party consumers with their own update SLAs.

Hard cutoff should occur only after mandatory consumers have migrated or exceptions have been approved by the risk owner.

## 10. Emergency Rotation After Credential Exposure

When compromise is indicated, preventing attackers from continuing to use the credential takes priority. Keeping an overlap to avoid downtime can worsen damage.

### Incident Procedure

1. **Contain:** identify the credential and scope; block or revoke immediately if risk demands.
2. **Identify consumers:** locate services, accounts, environments, logs, artifacts, and backups that may hold the credential.
3. **Issue replacement:** generate a new credential in KMS/secret manager or a trusted provider.
4. **Update consumers:** migrate consumers to the new credential over a protected channel.
5. **Revoke old credential:** stop accepting the old credential; do not wait for the scheduled cycle.
6. **Invalidate dependent state:** revoke derived tokens, sessions, certificates, or credentials that may be affected.
7. **Investigate:** determine how exposure occurred, the exposure window, unauthorized activity, and accessed data.
8. **Recover:** restore service, verify least privilege, and confirm all consumers.
9. **Notify:** report the incident per obligations and policy.
10. **Learn:** fix secret sprawl, access permissions, automation, and monitoring to prevent recurrence.

### Blast Radius

A secret may have been copied to many places. Simply changing it in the secret manager does not remove copies in images, logs, artifacts, developer workstations, or backups. Identify exposure locations and handle them per retention/incident policy.

If a private signing key is exposed, attackers can forge tokens anywhere verifiers trust that key. Evaluate issued tokens, audiences, timestamps, sessions, and authorization. If an encryption key is exposed, previously exfiltrated data can still be decrypted; rotation cannot make already-leaked data secret again.

### Do Not Confuse Rotation with Erasing Evidence

Do not delete audit logs or incident evidence during rotation. Revoke credentials to stop further abuse; retain required logs for investigation per permissions and retention policy.

## 11. Java: Modeling Rotation Policy

The example below models decisions on whether rotation can start and when the old credential may be retired. It does not itself generate keys, call KMS, update providers, or verify consumers.

```java
import java.time.Instant;
import java.util.Set;

enum CredentialKind {
    USER_PASSWORD,
    API_SECRET,
    CLIENT_SECRET,
    SSH_KEY,
    TLS_CERTIFICATE,
    TOKEN_SIGNING_KEY,
    DATA_ENCRYPTION_KEY,
    WORKLOAD_CREDENTIAL
}

enum RotationTrigger {
    SCHEDULED,
    EXPIRING,
    OWNER_CHANGE,
    POLICY_CHANGE,
    SUSPECTED_COMPROMISE,
    CONFIRMED_COMPROMISE
}

enum RotationState {
    REQUESTED,
    STAGED,
    OVERLAP,
    CUTOVER,
    REVOKED_OLD,
    COMPLETED,
    BLOCKED
}

record CredentialMetadata(
        String credentialId,
        String version,
        CredentialKind kind,
        String owner,
        Set<String> consumers,
        Instant expiresAt,
        boolean compromised
) {}

record RotationPolicy(
        boolean allowOverlap,
        boolean requireConsumerConfirmation,
        int minimumHealthyConsumers
) {}

record RotationContext(
        RotationTrigger trigger,
        RotationState state,
        Set<String> migratedConsumers,
        Set<String> healthyConsumers,
        Instant overlapDeadline
) {}

class CredentialRotationPolicy {

    boolean canStart(
            CredentialMetadata credential,
            RotationPolicy policy,
            RotationTrigger trigger) {

        if (credential == null || policy == null || trigger == null
                || credential.credentialId() == null
                || credential.version() == null
                || credential.owner() == null
                || credential.consumers() == null
                || credential.consumers().isEmpty()) {
            return false;
        }

        if (credential.compromised()) {
            return true;
        }

        return trigger == RotationTrigger.SCHEDULED
                || trigger == RotationTrigger.EXPIRING
                || trigger == RotationTrigger.OWNER_CHANGE
                || trigger == RotationTrigger.POLICY_CHANGE
                || trigger == RotationTrigger.SUSPECTED_COMPROMISE
                || trigger == RotationTrigger.CONFIRMED_COMPROMISE;
    }

    boolean canRetireOld(
            CredentialMetadata credential,
            RotationPolicy policy,
            RotationContext context,
            Instant now) {

        if (credential == null || policy == null || context == null
                || now == null
                || credential.consumers() == null
                || policy.minimumHealthyConsumers() < 1
                || context.state() != RotationState.CUTOVER
                || context.migratedConsumers() == null
                || context.healthyConsumers() == null
                || credential.compromised()) {
            return false;
        }

        boolean allConsumersMigrated =
                context.migratedConsumers().containsAll(
                        credential.consumers());

        boolean enoughHealthy =
                context.healthyConsumers().size()
                        >= policy.minimumHealthyConsumers();

        boolean confirmationSatisfied =
                !policy.requireConsumerConfirmation() || allConsumersMigrated;

        boolean overlapFinished = !policy.allowOverlap()
                || (context.overlapDeadline() != null
                    && !now.isBefore(context.overlapDeadline()));

        return confirmationSatisfied
                && enoughHealthy
                && overlapFinished;
    }
}
```

This is a policy sketch. Production must distinguish emergency revocation from planned overlap: compromised credentials must follow the emergency revocation path and must not be retired via the normal overlap workflow. When policy requires consumer confirmation, migration confirmation must come from the inventory; `minimumHealthyConsumers` is an additional health threshold, not a replacement for verifying every mandatory consumer. For encryption keys, retirement criteria must account for backups, historical data, and decryption needs; for signing keys, account for token lifetimes, JWKS caches, and clock skew.

### Versioned Secret Rollout Pseudocode

```text
newVersion = secretManager.createVersion(credentialId)
publishRotationEvent(credentialId, newVersion)

for each consumer in inventory:
    consumer.fetch(newVersion)
    consumer.validate(newVersion)
    consumer.switchAfterHealthCheck(newVersion)
    reportActiveVersion(consumer, newVersion)

if allRequiredConsumersReport(newVersion):
    provider.disable(oldVersion)
    secretManager.markRevoked(oldVersion)
```

This is an illustrative flow. Events announce only that a new version exists; never send raw secrets over a message bus. Provider updates, consumer updates, and revocation steps require idempotency, bounded retries, and auditing.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Generating a new secret while consumers keep using the old one | Rotation remains incomplete | Inventory, rollout, and active-version verification |
| Revoking old credential before consumers update | Widespread outage | Staged rollout and bounded overlap when safe |
| Indefinite overlap | Old credential remains abusable | Hard cutoff, owner, and usage metrics |
| Sharing one secret across multiple services | One leak compromises entire system | Separate credentials per workload/purpose |
| Storing secrets in source or images | Secrets persist in history/artifacts | Secret manager and secret scanning |
| Logging secrets | Credentials exposed via telemetry | Redaction and log controls |
| Ignoring offline consumers | Rotation appears done while DR still uses old key | Inventory batches, DR, and infrequent consumers |
| Removing public signing key too early | Valid existing tokens fail verification | Retain public key for token lifetime plus cache window |
| Keeping a compromised signing key in overlap | Attacker keeps forging tokens | Emergency revocation and incident response |
| Deleting KEK while DEKs/backups still depend on it | Loss of data decryption capability | Inventory ciphertexts and rewrap before destruction |
| Treating certificate renewal as rekeying | Old private key remains in use unexpectedly | Explicitly specify key reuse vs. new key pair |
| Not checking SAN/EKU/chain | Broken TLS handshake or identity validation | Verify certificate profile against real clients |
| Not revoking SSH keys on all hosts | Attacker retains access via un-updated host | Central inventory and per-host auditing |
| Forcing periodic password changes arbitrarily | Users pick predictable passwords | Trigger on compromise and sound policy |
| Not revoking sessions/tokens after password compromise | Attacker retains established sessions | Revoke session/token families per incident scope |
| Non-idempotent rotation automation | Multiple versions issued or wrong key revoked | Versioning, CAS, and idempotency keys |
| Rolling back to a leaked credential | Reopens attack path | Never roll back a compromised credential |
| Missing owner | Rotation forgotten or unconfirmed | Owner, expiry, alerts, and escalation |
| Relying only on schedules | Fails to respond to mid-cycle compromise | Event-driven/emergency rotation |
| Missing audit metadata | Cannot trace who created, used, or revoked keys | Audit actor, version, purpose, and reason |

## 13. Credential Rotation Test Matrix

| Case | Action / Data | Expected Result |
| --- | --- | --- |
| Planned rotation | Create new version and migrate consumers in batches | Service stays up, new version used |
| Un-migrated consumer | One instance still uses old credential | Do not revoke early if overlap policy applies; alert owner |
| Offline consumer | DR node has not received new version | Do not report complete; handle exception/DR |
| Invalid new credential | Provider rejects new secret/key | Halt rollout, stay in safe state |
| Overlap expires | Mandatory consumers migrated | Revoke old credential |
| Overlap overdue | Old credential still seeing usage | Do not extend automatically; alert and require decision |
| Emergency compromise | Old credential confirmed leaked | Revoke per incident policy, skip normal overlap |
| JWT signing rollover | Verifier receives new JWKS before issuer signs | New tokens verify cleanly |
| JWT old token | Old token still within lifetime | Verified using old public key during valid window |
| JWT old key removed early | Unexpired old token checked | Test must catch verification failure |
| TLS certificate mismatch | Wrong SAN/EKU/chain | Prevent deployment or health check fails |
| SSH key replacement | New public key installed and tested | New key works; old key removed after verification |
| API key revocation | Call provider with old key | Provider rejects |
| KEK rewrap | DEK wrapped with new KEK | Old data still decrypts via new key version |
| KEK dependency remains | Backups still need old KEK | Do not destroy old KEK |
| Secret manager outage | Consumer cannot fetch new version | Do not switch to unverified secret; alert |
| KMS permission regression | Workload loses sign/decrypt rights | Canary fails, halt rollout |
| Duplicate rotation request | Retry same request ID | Idempotent, no unintended extra rotations |
| Concurrent rotation | Two operators trigger on same credential | CAS/lock permits only one valid workflow |
| Revocation propagation | Other nodes receive event late | Meets SLA or fails closed per action risk |
| Secret leakage scan | Scan repo/logs/artifacts post-rotation | No unauthorized copies remain or remediation triggered |
| Audit review | Inspect rotation record | Includes actor, owner, version, trigger, decision, and time |
| Password compromise | User password confirmed leaked | Reset and revoke sessions per policy |
| MFA replacement | Old seed lost, new seed verified | Old seed invalidated; old recovery codes revoked |
| Workload renewal | Short-lived credential issued pre-expiry | Workload transitions without interruption |
| Rollback | New version faulty while old version still safe | Roll back per plan and record audit |
| Compromised rollback | Old credential revoked due to compromise | Cannot be re-activated |

Beyond unit tests, run integration tests with the secret manager/KMS, real staging providers, multiple instances/regions, caches/JWKS, clock skew, backup/restore, offline consumers, incident revocation, and retries. Never use production secrets or real private keys in fixtures.

## 14. Rotation Design Checklist

Before starting, answer:

1. **Credential:** Which credential type, version, and purpose are being rotated?
2. **Owner:** Who is accountable, who can create, who can use, and who can revoke?
3. **Inventory:** Which consumers, regions, jobs, backups, and vendors depend on it?
4. **Trigger:** Is rotation scheduled, expiry-driven, owner-change, policy-change, or compromise-driven?
5. **Risk:** Is the old credential suspected leaked? Is overlap safe?
6. **Generation:** Which CSPRNG, KMS/HSM, or CA generates the secret/key?
7. **Storage:** How is the new credential stored/distributed? Are versioning and least privilege enforced?
8. **Rollout:** What are the canary, health checks, and active-version telemetry?
9. **Overlap:** Are there a time limit, scope, owner, and hard cutoff?
10. **Cutover:** What criteria prove every consumer has migrated?
11. **Revocation:** At which providers, verifiers, caches, and nodes is the old credential invalidated?
12. **Data/key dependencies:** Do backups, ciphertexts, tokens, or certificate chains still depend on the old key?
13. **Rollback:** Can we revert? Is the old credential still trusted and unrevoked?
14. **Audit:** Are actor, reason, policy, version, timestamp, and outcome logged?
15. **Incident:** On compromise, who can trigger emergency revocation and what is the notification process?
16. **Automation:** Is the workflow idempotent, with safe retries, alerts, and owner escalation?

## 15. Practical Exercise

A microservice platform shares a single API secret to call a payment service. The secret is stored in environment variables across 18 services, several batch jobs, and one DR region. A developer accidentally commits the secret to a private repository. The provider supports two simultaneous API keys. One service reloads environment variables only on restart; one batch job runs weekly. The system also uses RSA-signed JWTs; resource servers cache JWKS for 6 hours and access tokens have a 30-minute lifetime.

**Requirements:**

1. Identify which credential is compromised and which locations beyond the secret manager/repository must be investigated.
2. Design an emergency rotation for the API key, covering inventorying the 18 services, batch jobs, and DR region.
3. Choose the order for creating the new key, distribution, canary, rollout, checking old-key usage, and revocation.
4. Propose how to handle the service that reloads only on restart and the weekly batch job.
5. Design the rollover for the RSA signing key, accounting for the 6-hour JWKS cache, 30-minute token lifetime, and clock skew.
6. State conditions for retaining or dropping the old public key; explain why emergency signing-key compromise must be handled differently from a planned rollover.
7. Propose how to split credentials per workload so one secret is no longer shared across all microservices.
8. Write tests for offline consumers, lingering old-key usage, stale JWKS caches, rollback, provider outages, and auditing.
9. Define metrics/alerts to detect stalled rotations or continued use of the old credential.

**Self-Evaluation Hints:** A committed secret must be assumed potentially copied even in a private repository. A provider supporting two keys allows controlled overlap, yet compromise requires revoking the old key after containment and migrating consumers per the incident plan. For JWTs, verifiers must obtain the new public key before the issuer signs with the new private key; how long the old public key is retained must account for token lifetime, JWKS caching, and clock skew. Per-workload credentials help contain the blast radius.

---

**Key Takeaway:** Credential rotation is a controlled replacement process: **create a new version, distribute, migrate consumers, verify, revoke the old credential, and update inventory/audit**. Overlap preserves service availability when the old credential remains trustworthy; compromise requires containment and revocation per incident policy. Rotation is complete only when all consumers and fallback paths are handled, the old credential is no longer accepted, and the system operates normally on the new credential.
