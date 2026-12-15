# Enrollment revocation

## 1. What is enrollment revocation?

**Enrollment revocation** is terminating the validity of a credential, authenticator, or authentication method registered to an account. Once revoked, the system no longer accepts that credential for authentication, even if the user or device still holds a physical copy of it.

For example: an employee loses a phone carrying a passkey and a TOTP app enrolled for the corporate portal. An administrator or the user verifies through a backup channel and requests revoking both enrollments on the lost device. The system marks the corresponding credentials invalid, blocks new logins using them, and evaluates previously issued sessions/tokens.

Revocation is part of the credential lifecycle: registration, activation, usage, suspension, revocation, and replacement. It is especially critical when devices are lost, credentials leak, employees leave the organization, authentication methods are deprecated, or users lose control of an authenticator.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, enrollment revocation connects credential management to account takeover prevention: the system must know which credentials are trusted, who has authority to revoke, how status propagates, and which sessions/tokens need follow-up handling.

## 2. Distinguishing enrollment revocation from similar actions

The following operations are related but not synonymous:

| Operation | What is invalidated? | Example |
| --- | --- | --- |
| **Revoke enrollment/credential** | A registered authenticator or authentication method. | Revoking a passkey on a lost laptop. |
| **Disable account** | General ability to use the account per policy. | Temporarily locking an account during a fraud investigation. |
| **Revoke session** | An already-created login session. | Signing out a session on a lost browser. |
| **Revoke token/grant** | Issued tokens or authorization grants. | Revoking a third-party app's refresh token. |
| **Delete credential record** | Deleting stored metadata about a credential. | Purging data per retention policy after required period. |
| **Destroy authenticator key** | Erasing keys from the device/authenticator. | User resets a security key or deletes a passkey from their device. |

Enrollment revocation at an RP typically means only that **the RP stops trusting that credential**. It does not necessarily erase the private key from the device, remove a passkey from a sync ecosystem, or revoke a certificate at a CA. With passkeys, for example, the RP marks the credential ID revoked; the authenticator might still hold the private key, yet new assertions will be rejected by the RP.

Similarly, clearing browser cookies does not revoke a registered credential. Revoking a credential does not automatically terminate all previously issued sessions/tokens. Each state layer must be handled explicitly.

## 3. When is enrollment revocation needed?

Common scenarios include:

- **Lost or stolen device:** a phone, laptop, security key, or device with a client certificate is no longer under control.
- **Suspected credential exposure:** TOTP secrets, recovery codes, API keys, or private keys show signs of copying.
- **Phishing or account takeover:** an attacker added their own authenticator to a victim's account.
- **Employment/relationship changes:** employees leaving, contractors ending engagements, or devices unenrolled from management.
- **Method replacement:** users migrating to a new passkey, new security key, or stronger method.
- **Enrollment errors:** credentials bound to the wrong account, wrong tenant, or registered during an insufficiently trusted session.
- **Policy violations:** authenticator types no longer permitted, expired certificates, or deprecated algorithms.
- **User request:** user proactively removes an authentication method no longer in use.

Not every scenario requires wiping all enrollments. If only one security key is lost, revoke that specific credential and retain independent methods. If there is evidence of account compromise, expand scope to sessions, tokens, recovery methods, and recently added enrollments.

## 4. Enrollment lifecycle and states

An enrollment should have explicit states checked on every authentication attempt:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Registration started
    Pending --> Active: Verified and enrollment completed
    Pending --> Expired: Expired or cancelled
    Active --> Suspended: Paused for review
    Suspended --> Active: Re-verified and restored
    Active --> Revoked: User or admin revoked
    Suspended --> Revoked: Risk confirmed
    Active --> Expired: Expired per policy
    Revoked --> [*]
    Expired --> [*]
~~~

Meanings:

- **Pending:** registration in progress; unusable for login until verification steps finish.
- **Active:** credential verified, bound to the right account, and permitted for use.
- **Suspended:** temporarily unaccepted while investigating or awaiting extra verification.
- **Revoked:** revoked; must never be reactivated as the same old credential.
- **Expired:** invalidated due to time limit or policy.

When a user re-registers, the system should create a new enrollment/credential record. Never flip a `Revoked` record back to `Active` merely for operational convenience, as doing so obscures history and risks resurrecting an exposed credential.

## 5. Who is permitted to revoke?

Revocation is a security-sensitive operation. Someone with permission to delete authenticators could lock the account owner out or help an attacker strip the victim's backup methods.

Valid request sources may include:

| Actor | Control conditions |
| --- | --- |
| Account owner | Authenticated with a still-trusted method or an approved recovery workflow. |
| Organization administrator | Holds appropriate admin permissions, right tenant, and auditing. |
| Security/incident response | Has incident response procedure, scope, and impact-based approval. |
| Policy system | Automatically revokes when credentials expire, are banned, or have strong risk evidence. |
| Support team | Only via identity verification workflows, authorization, and exception controls. |

A fresh session authenticated via a weak password should not be allowed to delete all existing passkeys and security keys. When removing the last method, changing recovery, or acting on privileged accounts, require step-up, out-of-band confirmation, dual approval, or controlled waiting periods.

If a credential is suspected compromised, the user may no longer be able to use that credential to re-authenticate. The system must provide a pre-designed alternative path, such as a backup security key, recovery process, or support verification with commensurate assurance.

## 6. Enrollment data to manage

A credential registry should hold enough information to accurately identify the credential, owner, status, and revocation history.

| Field | Purpose |
| --- | --- |
| `enrollmentId` | Identifies the enrollment record in the system. |
| `credentialId` / `factorId` | Identifies the credential or factor by method type. |
| `principalId` / `tenantId` | Binds the credential to the right account and organization. |
| `factorType` | Passkey, TOTP, security key, certificate, API key, or other method. |
| `status` | Pending, active, suspended, revoked, or expired. |
| `createdAt` / `activatedAt` | Tracks registration and activation timestamps. |
| `lastUsedAt` | Supports device management and investigations. |
| `revokedAt` / `revokedBy` | Revocation timestamp and actor. |
| `revocationReason` | Categorized reason, avoiding unnecessary sensitive data. |
| `version` | Supports concurrent updates and race condition control. |

Never store passkey private keys or plaintext TOTP secrets in a shared enrollment table. Each credential type has distinct storage requirements. Registry records store only necessary metadata and references to dedicated secret stores when needed.

Retain tombstones or revoked-status records for a necessary period to prevent old credentials from being re-registered due to backup restores, replication lag, or cache bugs. Physical deletion should follow retention policy only once data is no longer needed for status checks, auditing, or anti-resurrection.

## 7. Revocation by credential type

### 7.1. Passkeys and WebAuthn

For passkeys, the RP typically stores credential ID, public key, user handle, metadata, and status. When revoking:

1. Mark the enrollment/credential `revoked` in the credential registry.
2. Every subsequent assertion must check status and reject that credential.
3. Unlink the credential from account selection flows if needed, while retaining a tombstone long enough to recognize the revoked credential.
4. Revoke suspicious sessions/tokens created from that credential or within the suspected window.
5. Notify the account owner via an appropriate channel.

An RP cannot remotely erase private keys from a user's authenticator by default. Users may need to remove the passkey from their device or sync ecosystem. That is a separate action; the decisive measure is that the RP no longer accepts the revoked public key credential.

### 7.2. TOTP/HOTP and authenticator apps

For TOTP/HOTP, the server typically stores a shared secret or protected data to verify codes. When revoking:

- Mark the factor inactive and stop accepting codes generated from that secret.
- Delete or invalidate the secret per storage policy; ensure backups do not resurrect the secret.
- Revoke associated recovery codes if issued alongside the enrollment or potentially exposed.
- If the user re-enrolls, generate a new secret and require code verification before activation.

Never reuse an old TOTP secret for a new enrollment. TOTP codes still within the time window must not be accepted after the factor is revoked.

### 7.3. Security keys and hardware devices

FIDO2 security keys are managed similarly to passkeys: the RP revokes the corresponding credential ID. If a device holds multiple credentials across multiple accounts/services, revoking at one RP does not automatically revoke credentials at other RPs. The subject must check each account or use centralized governance workflows if available.

For organization-managed hardware devices, MDM/endpoint management can complement revocation by locking or wiping devices per policy. Device management actions do not replace credential revocation at individual services.

### 7.4. Certificates and client certificates

If enrollment involves X.509 certificates or client certificates, revocation may involve:

- Marking the certificate/serial number revoked at the CA.
- Publishing a CRL or providing status via OCSP per PKI architecture.
- Updating trust stores or certificate allowlists on services.
- Revoking mappings between certificate Subject/SAN and internal principals.
- Issuing a new certificate after re-verifying the private key and identity.

Simply deleting a certificate from an application table does not guarantee all verifiers stop accepting it if they only check signatures and CA chains. Verify revocation policies at TLS terminators, gateways, and downstream services.

### 7.5. API keys and recovery codes

For API keys, the issuer should mark the key ID revoked and reject all new requests, even if the MAC or secret still matches. For recovery codes, mark used codes or revoke the entire code set upon suspected exposure; issue a new set after re-verification.

If an API key or recovery code was used to mint sessions/tokens, evaluate and revoke related downstream state. Revoking the source credential does not automatically make all derived token copies vanish.

## 8. Secure revocation workflow

A reference self-service flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Account service
    participant P as Policy / risk engine
    participant R as Credential registry
    participant S as Session / token service
    U->>A: Request enrollment revocation
    A->>P: Verify permissions, step-up, and risk
    P-->>A: Allow or require recovery/review
    A->>R: Mark credential revoked (atomic)
    R-->>A: Status updated
    A->>S: Revoke related sessions/tokens per policy
    A-->>U: Confirm and guide replacement enrollment
~~~

Steps to execute:

1. **Identify target:** specific enrollment ID, account, tenant, and credential type.
2. **Authenticate requester:** verify current session, step-up, or approved support workflow.
3. **Assess impact:** is this the last credential, sole factor, recovery method, or a privileged account credential?
4. **Record request:** generate request ID, actor, timestamp, and categorized reason.
5. **Atomic revocation:** transition `Active` to `Revoked` with concurrency control.
6. **Propagate state:** update caches, gateways, verifiers, and connected systems.
7. **Handle sessions/tokens:** identify sessions created from that credential or within the suspected window.
8. **Notify:** send confirmation via a verified channel; never include secrets in notifications.
9. **Replace:** guide registering a new credential through a secure enrollment flow.
10. **Audit:** store events sufficient for investigation and compliance without unnecessary sensitive data.

## 9. Revoking related sessions and tokens

After revoking an enrollment, the system must decide the fate of existing sessions/tokens:

- If replacing an authenticator with no sign of exposure, other sessions may remain per policy.
- If the device was lost or an attacker may have used the credential, revoke sessions created by that device/credential.
- If the account was compromised, consider revoking all potentially affected sessions, refresh tokens, and grants.
- For privileged accounts, consider requiring re-authentication across all sessions or temporarily locking during investigation.

Self-contained JWT access tokens may remain valid until `exp` if resource servers check only signatures and static claims. Use short TTLs, introspection, denylists, session versioning, or appropriate revocation mechanisms if rapid invalidation is required.

Do not assume you can pinpoint every token derived from a credential unless the system persists that lineage. Session/token designs should record principal, authentication event, credential/factor ID, or session assurance metadata as needed to support targeted revocation.

## 10. Distributing revocation state and handling concurrency

In multi-node systems, a verifier may still accept a credential if its cache has not yet received the revoked status. Define maximum propagation latency and protect endpoints requiring immediate revocation.

Principles:

- **Atomic state transitions:** update status conditionally (`status = active`) or via versioning to prevent concurrent overwrites.
- **Idempotency:** repeating the same revocation request yields a consistent outcome without duplicate side effects.
- **Transactional outbox/events:** record the state change and outbound event in the same transaction to prevent revoking in DB while losing the event.
- **Cache invalidation:** evict caches or bump versions; cache TTLs must align with target revocation latency.
- **Fail closed:** if a verifier cannot determine whether a credential remains active, sensitive endpoints should not accept it based on stale data.
- **Audit ordering:** log timestamps and state versions to investigate requests arriving concurrently with revocation.

Pseudocode example:

~~~ts
async function revokeEnrollment(input) {
  return database.transaction(async (tx) => {
    const record = await tx.enrollments.findForUpdate(
      input.enrollmentId,
      input.tenantId
    );

    if (!record) throw new NotFoundError();
    if (record.status === "revoked") return record;
    if (record.status !== "active") {
      throw new ConflictError("Enrollment is not active");
    }

    const revoked = await tx.enrollments.update({
      id: record.id,
      status: "revoked",
      revokedAt: new Date(),
      revokedBy: input.actorId,
      revocationReason: input.reason,
      version: record.version + 1
    });

    await tx.outbox.insert({
      type: "EnrollmentRevoked",
      aggregateId: record.id,
      version: revoked.version
    });

    return revoked;
  });
}
~~~

This is transactional pseudocode, not a complete implementation. Check actor permissions and tenant before calling; outbox workers must retry, deduplicate, and update verifiers/session stores. Never log secrets or private keys. If authentication and revocation race, define a linearization point: authentication requests completing before the revocation commit may be treated as having passed, whereas checks after the commit must observe `revoked` status.

## 11. Preventing attackers from revoking a victim's enrollments

Revocation is not only an anti-takeover control; it can also be abused to lock out accounts. An attacker with a weak session or a compromised recovery channel can:

- Delete the account owner's passkeys and security keys.
- Revoke backup factors before adding the attacker's credential.
- Wipe recovery codes so the owner struggles to recover.
- Submit bulk revocation requests to cause disruption.
- Social-engineer support staff to remove authentication methods by impersonating the owner.

Safeguards:

1. Step-up via an independent credential or a recovery workflow with commensurate assurance.
2. Require additional approval when removing the final credential or altering all recovery methods.
3. Notify via an independent verified channel whenever an enrollment is revoked.
4. Apply waiting periods or review mechanisms for high-risk actions, while still permitting emergency revocation when a credential is exposed.
5. Rate-limit by account, actor, tenant, and request source.
6. Disallow a newly recovered or freshly password-changed session from automatically deleting all old factors without extra controls.
7. Maintain a controlled recovery path so legitimate owners are not permanently locked out.
8. Audit and alert when an actor deletes multiple credentials or sequentially removes strong factors.

Do not unconditionally delay all revocation operations. If a phone is stolen, delays extend the window for attackers to use the credential. Policy must balance anti-sabotage against rapid incident response.

## 12. Notifications, auditing, and privacy

Revocation events should record:

- Enrollment ID and credential type.
- Affected principal/tenant.
- Requesting actor and role.
- Request timestamp, commit timestamp, and request source per policy.
- Categorized revocation reason.
- Downstream processing status: sessions, tokens, caches, verifiers, and notifications.
- Request/correlation ID to link events.

Never log private keys, TOTP secrets, API keys, recovery codes, session cookies, or plaintext tokens in audit logs. IP addresses, devices, and location data are also sensitive; store only with clear purpose, access controls, and retention limits.

User notifications should state which method was revoked, timestamp, appropriate source details, and how to contact support if they did not initiate the action. Avoid disclosing details that could help attackers infer secrets or bypass support verification.

## 13. Replacing an enrollment after revocation

Revoking a factor may leave the user unable to sign in. Replacement workflows must be strong enough not to become a shortcut for attackers:

1. Verify the user via a still-trusted factor or an approved proofing/recovery process.
2. Assess recent sessions, devices, and security events.
3. Create a new enrollment with a fresh challenge, bound to the right principal and tenant.
4. Require the user to complete verification on the new authenticator.
5. Activate the new credential only after full server-side verification.
6. Issue or refresh recovery codes per policy; revoke old code sets if exposure is possible.
7. Notify of the new enrollment and retain audit links to the prior incident.
8. Confirm the user has an appropriate backup method before deleting another final factor.

Never copy an old secret to a new enrollment. When a credential is exposed, the replacement must have fresh keys/secrets and a new registry binding.

## 14. Example: employee loses phone with passkey and TOTP

An employee reports losing their phone on the commute to work. Their corporate account has a passkey on the phone, TOTP in an authenticator app, and a backup security key kept at the office.

**Handling:**

1. The employee reaches out through a published support channel or signs in with the backup security key.
2. The system verifies identity and authority to request revocation; if there are signs the phone was stolen while unlocked, apply incident policy.
3. Revoke the passkey and TOTP enrollments associated with the lost phone.
4. Revoke sessions/tokens linked to that device or within the suspected window; if indeterminate, apply broader revocation scope per policy.
5. Clear credential status caches and emit events to verifiers/gateways.
6. Send a notification to a verified independent contact channel.
7. The employee signs in with the security key, enrolls a passkey on a new device, and verifies the new enrollment.
8. Inspect recovery codes, update the authenticator list, and close the incident.

**Expected outcome:** the old phone may still contain the private key and secret in storage, yet the service no longer accepts the revoked credentials. Related sessions/tokens are handled per policy; the new device receives independent credentials.

## 15. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Clearing cookies without revoking enrollment | Old credentials can still sign in next time. | Mark credentials revoked in the verifier/registry. |
| Deleting records immediately | Audit trail is lost and stale replication/caches cannot recognize old credentials. | Retain tombstones per retention policy. |
| Allowing reactivation of revoked records | Exposed credentials can be resurrected. | Create a new enrollment with fresh keys/secrets. |
| Not checking status at all verifiers | Stale nodes/caches continue accepting credentials. | Propagate revocations, cap TTLs, and fail closed when needed. |
| Revoking factor but keeping compromised sessions | Attackers continue using issued sessions. | Evaluate sessions/tokens by authentication event and device. |
| Deleting all factors via a single weak session | Attackers can lock out the account owner. | Step-up, approvals, and independent notifications. |
| Assuming RP can remotely delete passkey private keys | Misjudges device control capabilities. | Revoke public key record at the RP; handle device erasure separately. |
| Deleting certificate only from app database | TLS/other gateways may still trust the certificate. | Synchronize CA revocation, CRL/OCSP, and trust stores. |
| Revocation retries cause duplicate side effects | Duplicate audits/events or notifications. | Idempotency, unique event IDs, and transactional outbox. |
| No alternative recovery method | Users get locked out of accounts. | Design backup authenticators and recovery proofing before incidents. |
| Logging secrets or tokens in audits | Creates additional credential exposure paths. | Log only metadata, correlation IDs, and statuses. |

## 16. Enrollment revocation implementation checklist

Before deploying a revocation workflow to production, check:

1. Which enrollment/credential is being revoked and is it bound to the right principal, tenant, and factor type?
2. Is the requester authenticated and authorized to revoke? Are step-up or dual approval needed?
3. Are credential revocation, account disabling, session/token revocation, and physical deletion clearly distinguished?
4. Do verifiers check Active/Revoked status on every authentication?
5. Are state changes atomic, idempotent, and audited?
6. Are tombstones and revoked states retained long enough to prevent old credentials from resurrecting via cache/backup restores?
7. Do caches, gateways, verifiers, and regions receive revoked status within target latency?
8. When the status system is unavailable, do sensitive endpoints fail closed?
9. Have sessions, refresh tokens, access tokens, and grants been evaluated against risk scope?
10. Are revocation mechanisms tailored to passkeys, TOTP, security keys, certificates, API keys, and recovery codes?
11. Do users have safe alternative methods and a new enrollment workflow?
12. Are there defenses against attackers revoking victims' factors, rate limits, notifications, and exception handling?
13. Are audit logs sufficient for investigation without containing secrets, private keys, tokens, or excessive personal data?
14. Have races between authentication and revocation, multi-node setups, retries, stale caches, backup restores, and revoked credentials been tested?

**Conclusion:** Enrollment revocation renders a registered credential unacceptable to the system. It requires updating status at verifiers, propagating to nodes, evaluating related sessions/tokens, and providing a safe replacement path. Revoking at a service does not necessarily remove private keys from a device; each credential type demands tailored handling. A sound process both prevents lost or exposed credentials from continuing to work and stops attackers from abusing revocation to lock out legitimate account owners.
