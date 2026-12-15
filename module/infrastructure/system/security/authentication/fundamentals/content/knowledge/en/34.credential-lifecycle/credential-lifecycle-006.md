# Credential Revocation

## 1. What Is Credential Revocation?

**Credential revocation** is the act of making a credential no longer accepted by a system for authentication or proving access. A credential may be a password, passkey/WebAuthn credential, security key, digital certificate, API key, recovery code, refresh token, or a shared secret between services. When a credential is lost, leaked, expired, replaced, or no longer permitted, the system must transition it to an invalid state and ensure relevant components enforce that state.

For example, an employee leaves the company and returns their laptop to IT. The organization must disable the employee's login credentials, revoke managed passkeys or security keys, invalidate machine certificates, API keys, and related refresh tokens, terminate active sessions, and update verifying systems. Simply deleting the account from a directory or changing a password in one application can leave other credentials open as access paths.

**Revoking a credential differs from deleting a cookie or logging out a browser.** A credential is the proof used to authenticate; a session/token is the state or access grant created after authentication. Revoking a credential prevents future use of that credential within the scope of updated systems. To terminate previously created sessions, an additional step is needed to revoke sessions/tokens.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, credential revocation connects passwords, MFA, passkeys, certificates, tokens, sessions, federation, and account recovery. It is an essential capability for handling lost devices, secret exposure, employee offboarding, key rotation, suspected account takeover, and incident response.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish credentials, authenticators, sessions, access tokens, and granted permissions.
- Determine when and to what scope credentials must be revoked.
- Design a credential lifecycle with active, suspended, revoked, expired, and replaced states.
- Revoke passwords, passkeys, MFA factors, certificates, API keys, and tokens using appropriate mechanisms.
- Distinguish disable, revoke, delete, rotate, and expire.
- Design propagation, cache invalidation, auditing, and revocation status verification.
- Handle race conditions between verification, refresh, rotation, and revocation.
- Build secure recovery, offboarding, and incident response workflows.

## 2. Credentials, Sessions, and Tokens: What Gets Revoked?

An account may have multiple credentials and multiple active sessions simultaneously. Revoking one credential does not automatically revoke all other credentials or previously established sessions.

| Object | Role | Example Revocation Action |
|---|---|---|
| Credential | Authentication proof | Invalidate password verifier, passkey public key, certificate, or API key |
| Authenticator/device | Device or component holding a credential | Remove device from trusted list, block authenticator per policy |
| Session | Established login state | Revoke session ID or increment account session version |
| Access token | Scoped, time-limited API access | Introspection, denylist, audience/version check, or wait out short TTL |
| Refresh token | Credential to obtain new access tokens | Revoke token or entire token family |
| OAuth grant | Permission granted to a client by a user | Revoke authorization grant and associated tokens |
| Certificate | Public-key credential bound to a subject | Place serial on CRL/OCSP or CA revoked status |
| Recovery method | Account recovery path | Revoke recovery codes, email/phone factor, or recovery key |

### A Scope Example

A user discovers their phone was lost, which holds a passkey and an app storing a refresh token:

1. Revoke the device's passkey/credential if suspected compromised or no longer permitted.
2. Revoke the refresh-token family and sessions tied to that device.
3. Check still-valid access tokens; revoke or block per architecture.
4. Keep the passkey on another laptop if there is no reason to revoke it.
5. Require the user to re-verify and configure a backup method.

If only the passkey is deleted, an old session or stolen refresh token may still operate. If only the session is logged out, an exposed passkey can mint new sessions. Incident response must examine all access paths.

## 3. When Is Credential Revocation Needed?

Common scenarios:

### 3.1. Credential Lost or Exposed

- Password appears in a confirmed breach.
- Phone or security key containing a passkey is lost or stolen.
- API key is accidentally committed to a public repository.
- Signs of unauthorized access to a private key or client secret.
- Recovery codes are photographed, shared, or suspected used.

When there is evidence of compromise, prioritize fast revocation, scope determination, and issuing a new credential through a verified workflow. Do not wait for the credential to expire while the abuse window stays open.

### 3.2. Credential No Longer Needed

- Employee leaves the organization or changes roles.
- Vendor contract ends.
- Device is decommissioned or changes owners.
- Integrated application is removed.
- A service account or key is no longer used.

Revocation must integrate with offboarding and inventory processes so old credentials are not forgotten.

### 3.3. Credential Expired or Replaced

Certificates expire, API keys are rotated, passkeys are replaced by another credential, or recovery codes are consumed. The system must move the old credential to an invalid state once the replacement credential is verified and policy permits.

### 3.4. Account Security Changes

Following recovery, ownership changes, suspected account takeover, or changes to authentication factors, organizations may need to revoke old credentials/sessions to stop attackers from retaining access. Scope must follow evidence and the threat model to avoid unnecessarily locking out the legitimate account owner.

## 4. Credential Lifecycle and States

A credential registry may use these states:

| State | Meaning | Usable for New Authentication? |
|---|---|---|
| Pending | Enrolling, verification incomplete | No |
| Active | Verified and permitted for use | Yes, per policy |
| Suspended | Paused for investigation or pending verification | No |
| Revoked | Revoked; must not be restored by re-enabling the same record | No |
| Expired | Past validity period | No |
| Replaced | Superseded by a new credential | No |
| Compromised | Marked potentially exposed; usually must be disabled immediately | No |

Exact state names may vary across systems. What matters is defining transitions and ensuring every verifier enforces them consistently.

### Typical Transitions

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Verify enrollment
    Pending --> Revoked: Cancelled or failed
    Active --> Suspended: Investigation / temporary lock
    Suspended --> Active: Verified safe
    Suspended --> Revoked: Confirm revocation
    Active --> Revoked: Lost / leaked / offboarding
    Active --> Expired: Expired
    Active --> Replaced: Rotate / replace credential
    Active --> Compromised: Compromise detected
    Compromised --> Revoked: Invalidate
    Expired --> [*]
    Revoked --> [*]
    Replaced --> [*]
```

A revoked credential should not be reactivated by flipping its status back to active. If the user wants to use that method again, perform a fresh enrollment, generate a new credential ID/key, and record a link to the old credential if needed for auditing.

### Revoke, Suspend, Delete, Rotate, and Expire

| Action | Meaning | Example |
|---|---|---|
| Suspend | Temporarily pause during investigation or verification | Temporarily block a certificate showing anomalous activity |
| Revoke | Terminate validity per policy | Revoke an exposed API key |
| Delete | Remove record/data per retention policy | Purge metadata after mandatory retention period |
| Rotate | Replace an old credential with a new one | Create a new API key, then revoke the old key |
| Expire | Automatically lose validity at deadline | Certificate passes `notAfter` |

Revoke is typically a security decision; delete is a data-retention decision. Do not delete records immediately upon revocation when needed for auditing, forensics, preventing ID reuse, or proving the credential was revoked.

## 5. Standard Revocation Workflow

A workflow may include:

1. **Identify:** pinpoint the exact credential, owner, type, issuer, scope, and dependencies.
2. **Authorize:** verify the actor is authorized to revoke and the request targets the right account/tenant.
3. **Assess:** determine reason, urgency, related credentials/sessions/tokens, and risk of erroneous lockout.
4. **Revoke:** update authoritative status; block verifiers from accepting the credential.
5. **Propagate:** emit events to caches, IdPs, resource servers, gateways, applications, and device management systems.
6. **Contain:** revoke related sessions/tokens/grants if the credential may have been used.
7. **Notify:** alert via verified channels without disclosing secrets or sensitive investigative data.
8. **Recover/replace:** issue replacement credentials after verifying subject and device.
9. **Verify:** attempt authentication with the old credential and confirm it fails; verify the new credential works per policy.
10. **Audit:** record actor, reason, timestamp, scope, propagation outcome, and correlation ID.

```mermaid
flowchart TD
    A["Request / compromise signal"] --> B["Identify credential and owner"]
    B --> C["Verify authorization and scope"]
    C --> D{"Urgent?"}
    D -->|Yes| E["Revoke immediately / contain"]
    D -->|No| F["Verify and plan"]
    F --> E
    E --> G["Update authoritative status"]
    G --> H["Emit event, invalidate cache"]
    H --> I["Revoke related sessions/tokens"]
    I --> J["Test old credential rejection"]
    J --> K["Recovery / replacement credential"]
    K --> L["Audit and close incident"]
```

During an active credential compromise, containment may need to run immediately while detailed investigation continues. Systems should support emergency operations with clear authorization and complete auditing.

## 6. Revoking Passwords

Passwords are typically stored as password verifiers (salted hashes with KDF parameters), not plaintext. Password revocation can involve:

- Placing the account in a state forcing a password change before the next login.
- Replacing the password verifier after the user authenticates and sets a new password.
- Disabling password authentication if the account transitions to passkey/certificate-only.
- Marking the credential compromised and rejecting the old password.

### Safeguards to Ensure

- Never store or log plaintext passwords.
- Never merely delete the hash from the database and assume all sessions are revoked.
- Check new passwords against blocklists of common/breached passwords per policy.
- After a compromise-driven reset, revoke old sessions and refresh tokens to the appropriate scope.
- Notify of changes via a verified channel.
- Never send new passwords via email/chat; use a reset flow with short-lived, single-use tokens.

Updating the password verifier prevents the old password from authenticating against that verifier. However, if the application has multiple password stores, LDAP replicas, or service caches, synchronize the change to every location checking passwords.

## 7. Revoking Passkeys and WebAuthn Credentials

A passkey at an RP is represented by its stored credential ID and public key. The RP does not possess the private key to delete from the authenticator. Revoking a passkey means the RP marks the credential record revoked or removes it from the permitted credential set so assertions using that credential ID are rejected.

### Workflow

1. Identify the credential ID and account owner from the server-side registry.
2. Require reauthentication/step-up before credential management actions.
3. Mark the credential revoked in the authoritative store.
4. Ensure verifiers check the revoked status before accepting assertions.
5. If a device was lost or suspected compromised, revoke related sessions/refresh tokens.
6. Send a notification and guide registering a backup passkey.

### Synced Passkeys

For synced passkeys, deleting the credential at the RP blocks that credential at that RP. It does not necessarily delete synced copies in the passkey provider's ecosystem, nor does it revoke that passkey at other RPs. Users may need to manage credentials on the sync platform if the device or platform account is compromised.

### Credential IDs and Public Keys

A credential ID is not a secret and cannot substitute for signature proof. Nevertheless, the record's integrity must be protected so attackers cannot swap the public key bound to an account or re-enable a revoked credential. Do not purge audit metadata before the retention period ends.

### Sign Counter and Backup State

Counters or backup eligibility/state are signals to help detect anomalies, not revocation mechanisms. If a synced passkey has a counter of 0, do not conclude it is unrevocable or definitely cloned. The RP's revocation state remains the authoritative decision for whether the RP accepts the credential.

## 8. Revoking MFA Factors and Recovery Credentials

MFA may include TOTP seeds, push authenticators, SMS/voice destinations, security keys, passkeys, or recovery codes. Each has distinct revocation mechanics.

| Factor | How to Revoke | Considerations |
|---|---|---|
| TOTP | Mark seed inactive and delete/lock secret per retention policy | Revoke all old seeds; reject codes from superseded seeds |
| Push authenticator | Remove device registration/key binding and revoke push token | Cancel pending approvals, check related devices/sessions |
| SMS/voice | Remove or replace phone number after verification | Phone numbers can be recycled; do not treat phone numbers as strong proof |
| Security key | Remove credential public key/ID at RP or IdP | Private key remains on the key; RP must reject assertions |
| Recovery code | Mark code used/revoke entire batch and issue a new batch | Prevent reuse of old codes |
| Email recovery | Remove or replace address after verification | Check for mailbox compromise and apply change delays when needed |

### Revoking Recovery Codes

Recovery codes are typically generated in batches with single-use codes. If one code leaks, revoke that specific code if supported; otherwise, revoke the entire batch and issue a new batch after verification. Store verifiers/hashes rather than plaintext when design permits, and never display old codes again after creation.

### Revoking a Factor Does Not Mean Removing All MFA

If a user loses one phone, removing only that device's TOTP/push registration while keeping a laptop passkey and backup security key may suffice. When account takeover is suspected, scope may be broader and require resetting multiple factors together. Always check account-lockout risk before deleting the final factor.

## 9. Revoking Certificates and Public-Key Credentials

X.509 certificates carry `notBefore`/`notAfter` validity, issuer, subject, serial number, and public key. When a certificate is compromised or no longer permitted, relying parties must learn its revoked status.

### 9.1. Certificate Revocation List (CRL)

The CA publishes a CRL listing serial numbers of revoked certificates along with validity metadata and update timestamps. Relying parties download the CRL and check whether a certificate's serial is listed.

Limitations:

- CRLs can grow large.
- There is latency between revocation and publishing/downloading the updated CRL.
- Stale CRL caches can cause revoked certificates to still be accepted.
- `nextUpdate`, CRL signatures, and issuer matching must be validated properly.

### 9.2. Online Certificate Status Protocol (OCSP)

OCSP lets relying parties query a responder for certificate status, typically by serial and issuer. Results can be `good`, `revoked`, or `unknown`. `good` does not prove the certificate was validly issued in every respect; it only reflects status per responder data and profile.

OCSP responses must verify the signature, responder authorization, `thisUpdate`/`nextUpdate` timestamps, and matching issuer/certificate. OCSP stapling lets a TLS server attach a signed response during the handshake so clients do not always query the responder directly.

### 9.3. Fail-Open and Fail-Closed

If CRL/OCSP is unreachable, systems need explicit policy:

- **Fail-closed:** reject when status cannot be verified; appropriate for certain privileged/sensitive systems, though it can impact availability.
- **Bounded fail-open:** accept temporarily per policy and cache/TTL; increases risk of accepting a revoked certificate.
- **Controlled soft-fail:** mark status `unknown`, grant reduced privileges, or require another verification channel.

No single option fits every system. The decision depends on certificate type, protected assets, threat model, and operational requirements. `unknown` should never be misinterpreted as `good`.

### 9.4. Revoking a Compromised Private Key

If a private key leaks, revoking the certificate is only part of the response. You must:

1. Stop using the compromised key/certificate.
2. Revoke the certificate at the CA and update CRL/OCSP.
3. Generate a new key pair in a trusted environment.
4. Issue a new certificate after verifying subject and issuance procedures.
5. Update trust stores, service configurations, and dependencies.
6. Investigate data signed or connections established with the old key during the compromise window.

Never reuse a suspected-compromised private key merely because a new certificate was issued.

## 10. Revoking API Keys, Service Credentials, and Client Secrets

API keys, service account passwords, and OAuth client secrets are typically not tied to interactive user sessions, making them easy to leave forgotten in scripts, CI/CD, containers, secret managers, or application configs.

### Safe Rotation Workflow

1. Identify every consumer using the old key.
2. Create a new key with minimal permissions and appropriate expiry.
3. Place the new key in the secret manager and update consumers.
4. Verify consumers operate properly using the new key.
5. Revoke the old key at the issuer/gateway.
6. Inspect logs to confirm no legitimate requests still use the old key.
7. Delete old secret copies from storage per retention/incident policy.

If the key leaked, do not maintain a long overlap merely for migration convenience. Immediate revocation—accepting controlled downtime—and re-issuance after containment may be necessary.

### Permissions and Scope

Every API key should bind an owner/service, scope, resource/audience, environment, created/expiry timestamps, and status. Never share one key across multiple applications if revoking one key would disrupt too many services.

An OAuth client secret is a credential for a confidential client. When leaked, rotate the secret at the Authorization Server, update the client, and revoke tokens/sessions/grants if the threat model indicates tokens were captured. Changing the secret does not automatically revoke already-issued access tokens.

## 11. Revoking Access Tokens, Refresh Tokens, and OAuth Grants

### Access Tokens

An access token represents access granted to a client. Revocation depends on format and architecture:

- Opaque tokens: status can be updated at the Authorization Server and checked via introspection.
- JWTs: valid signatures can still verify offline; require a denylist, session/account version, introspection, or short TTL to bound validity.
- Sender-constrained tokens: binding tokens to a client key reduces misuse of stolen tokens, though it does not replace revocation.

### Refresh Tokens

Refresh tokens can mint new access tokens and therefore generally need faster revocation. When using rotation, manage token families and detect reuse. When revoking a family, all descendants must be invalidated per policy.

### OAuth Grants

A grant is the authorization a resource owner gave to a client. Revoking a grant can invalidate refresh tokens or related tokens depending on implementation. Distinguish:

- Revoking a specific token.
- Revoking a token family.
- Revoking all grants of a client for a user.
- Disabling a client registration.
- Revoking all grants of a user or tenant.

Never assume a "logout" action at an RP revokes OAuth grants. The UI needs a dedicated flow for managing connected applications.

## 12. Revocation in Federation and Multi-System Environments

A credential verified at an IdP may establish sessions across many RPs. Revoking the credential at the IdP prevents subsequent authentications, yet previously created RP sessions may remain active.

An offboarding/federation plan should consider:

- Disabling the user or credential at the IdP.
- Revoking refresh tokens and sessions at the IdP.
- Emitting OIDC Back-Channel Logout or SAML Single Logout where supported.
- Revoking local sessions at each RP or shortening session lifetimes per policy.
- Syncing provisioning/deprovisioning via SCIM or lifecycle workflows.
- Revoking separately issued certificates, API keys, and service credentials.
- Checking local accounts linked to federated subjects.

Do not rely solely on browser-based front-channel logout to revoke all sessions. An offline RP or one that misses the logout message can retain its local session. Use local TTLs, back-channel events, revocation lookups, or other mechanisms to bound the window.

## 13. Propagation, Caching, and Consistency

In distributed systems, credential status may be cached across multiple layers:

- Authentication gateways.
- IdPs or credential services.
- Session stores.
- API gateways/resource servers.
- Mobile/backend services.
- Certificate validation caches.
- Device management or federation connectors.

Updating only the primary database without invalidating caches allows services to continue accepting the old credential.

### Designing Propagation

1. Write the `revoked` status to the authoritative store.
2. Record an outbox event in the same transaction.
3. Publisher emits an event containing credential ID, owner, version, reason code, and timestamp—never secrets.
4. Consumers verify the source, apply status idempotently, and invalidate caches.
5. Consumers retry failures, with dead-letter handling and alerting.
6. Verifiers check version/status in line with the SLA.
7. A reconciliation job detects services that missed events or drifted in state.

### Versioning and Tombstones

Credential records can carry a `version` or `revocationVersion`. On revocation, increment the version and write a tombstone so replicas know the credential was deleted/revoked. If a record is simply deleted from the database, stale replicas may not realize it was revoked and continue honoring stale cache entries.

### Defining a Revocation SLA

Systems must explicitly specify:

- How soon after revocation does the central verifier reject the credential?
- How soon do API/resource servers receive the updated state?
- How long may caches retain an `active` state at most?
- When the event bus or status service fails, which actions fail closed?
- How do we verify every consumer applied the update?

"Revocation succeeded" must have a precise definition. In eventually consistent distributed systems, report "revoked at primary authority; propagating to services" rather than claiming instant global updates.

## 14. Race Conditions Between Verification and Revocation

Suppose an authentication request begins while a credential is active. While the verifier checks the signature, an administrator revokes the credential. If the verifier checked status only at the start of the request, it could complete login after revocation.

Controls:

- Check status/version before verification and immediately before creating the session/token.
- Use transactions or compare-and-set to bind the authentication decision to the credential version.
- On revocation, increment the version in the authoritative store.
- Do not issue tokens if the version changed during processing.
- Attach the credential ID/version to the authentication event so the session service can recheck it.

### Race Between Rotation and Revocation

An API key or refresh token rotation request can run concurrently with revocation. If rotation issues a new key/token after the family was revoked, access is unintentionally restored. Lock or compare-and-set on the credential family, check status before and after rotation, and ensure revocation wins over any uncommitted request.

## 15. Java Example Modeling Credential Revocation

The following Java snippet illustrates a service managing credential state. The repository and outbox must participate in a real transaction in production. Never store secrets in events or logs.

```java
import java.time.Instant;
import java.util.UUID;

enum CredentialStatus {
    PENDING, ACTIVE, SUSPENDED, REVOKED, EXPIRED, REPLACED, COMPROMISED
}

record CredentialRecord(
    String credentialId,
    String accountId,
    String credentialType,
    CredentialStatus status,
    long version,
    Instant createdAt,
    Instant revokedAt
) {}

record CredentialRevokedEvent(
    String eventId,
    String credentialId,
    String accountId,
    long newVersion,
    String reasonCode,
    Instant occurredAt
) {}

interface CredentialRepository {
    CredentialRecord lockById(String credentialId);
    void markRevoked(String credentialId, long newVersion, Instant now);
}

interface RevocationEventOutbox {
    void append(CredentialRevokedEvent event);
}

interface CredentialTransaction {
    <T> T execute(java.util.function.Supplier<T> work);
}

final class CredentialRevocationService {
    private final CredentialRepository credentials;
    private final RevocationEventOutbox outbox;
    private final CredentialTransaction transaction;

    CredentialRevocationService(
            CredentialRepository credentials,
            RevocationEventOutbox outbox,
            CredentialTransaction transaction) {
        this.credentials = credentials;
        this.outbox = outbox;
        this.transaction = transaction;
    }

    boolean revoke(String credentialId,
                   String authenticatedAccountId,
                   String reasonCode,
                   Instant now) {
        if (credentialId == null || credentialId.isBlank()
                || authenticatedAccountId == null
                || authenticatedAccountId.isBlank()
                || reasonCode == null || reasonCode.isBlank()
                || now == null) {
            throw new IllegalArgumentException("required revocation data is missing");
        }

        return transaction.execute(() -> {
            CredentialRecord current = credentials.lockById(credentialId);
            if (current == null || current.accountId() == null
                    || !current.accountId().equals(authenticatedAccountId)
                    || current.status() == null) {
                return false;
            }

            if (current.status() == CredentialStatus.REVOKED
                    || current.status() == CredentialStatus.EXPIRED
                    || current.status() == CredentialStatus.REPLACED) {
                return true; // Idempotent: already no longer active
            }

            long nextVersion = Math.addExact(current.version(), 1);
            credentials.markRevoked(credentialId, nextVersion, now);
            outbox.append(new CredentialRevokedEvent(
                    UUID.randomUUID().toString(),
                    credentialId,
                    authenticatedAccountId,
                    nextVersion,
                    reasonCode,
                    now
            ));
            return true;
        });
    }
}
```

This illustrates service boundaries, not a complete implementation. When implementing in production:

- Derive actor and account ID from the authenticated principal; admin flows must verify administrative permissions and tenant boundaries.
- Distinguish self-revocation by the owner from admin revocation of someone else's credential.
- Define explicit policies for `SUSPENDED`, `COMPROMISED`, `EXPIRED`, and `REPLACED`; the example above illustrates simple terminal states.
- Enforce locking/version checks so concurrent revoke/rotate requests do not overwrite newer state.
- Persist credential status and the outbox event within the same database transaction.
- Consumers must update verifiers, caches, sessions, and tokens idempotently upon receiving events.
- Never put passwords, private keys, TOTP seeds, API secrets, or tokens in events.
- After revocation, verifiers must reject the credential per authoritative status/version.

## 16. Auditing, Notifications, and Evidence

A revocation event should record enough information to answer:

- Who requested revocation, and what authority did they hold?
- Which credential was revoked, and which account/tenant does it belong to?
- What was the reason: lost, compromised, offboarding, replaced, expired, or user-requested?
- When was revocation requested, and when was authoritative status updated?
- Which related sessions, tokens, or grants were handled?
- Which consumers acknowledged the event, and which are failing?
- Were any replacement credentials or recovery actions performed afterward?

Never log raw secrets. You may log internal credential IDs or protected identifiers, credential types, versions, reason codes, and correlation IDs. For incidents, preserve logs and evidence per retention/legal policies.

User notifications should state the credential type, timestamp, and next steps. Never include private keys, recovery codes, access tokens, or investigative details that could help attackers understand defensive controls.

## 17. Testing Credential Revocation

| Test Case | Expected Result |
|---|---|
| Active credential revoked | Verifier rejects subsequent usage |
| Already-revoked credential revoked again | Idempotent outcome; does not restore active state |
| User attempts to revoke another account's credential | Rejected |
| Admin revokes in a different tenant | Rejected unless cross-tenant permission exists |
| Credential revoked mid-authentication | No new session/token issued after version changes |
| Cache holds stale active state | Invalidated within SLA; sensitive requests check authoritative source |
| Temporary event bus failure | Outbox retains event and retries |
| Duplicate revocation event delivered | Consumer applies idempotently |
| Old password verifier after reset | Old password rejected across all verifiers/replicas |
| Passkey revoked | Assertion with old credential ID rejected |
| TOTP seed revoked | OTPs generated from old seed rejected |
| Used/revoked recovery code | Cannot be reused |
| Certificate serial marked revoked | Relying party rejects per CRL/OCSP policy |
| OCSP returns `unknown` or stale | Correct fail-open/fail-closed/soft-fail policy applied |
| Old API key after rotation | Requests with old key rejected |
| Refresh token family revoked | No descendant tokens issued |
| Unexpired access JWT after revocation | Resource server enforces version/denylist/introspection/TTL policy |
| Credential revoked while old session active | Related sessions/tokens handled per incident policy |
| Credential record deleted from primary store | Tombstone/replicas still prevent accepting old credential |
| New credential issued after recovery | New credential works; old credential remains revoked |

### Incident Drills

Practice these scenarios:

- Production API key leaked in a public repository.
- Phone holding a passkey and refresh token lost.
- Server certificate private key suspected compromised.
- Departed employee whose service credential still resides in CI/CD.
- Unauthorized account recovery where an attacker added an MFA factor.

Measure time from detection to revocation, propagation time, count of still-usable sessions/tokens, service impact, and recovery time. After drills, update inventories and runbooks.

## 18. Design and Operations Checklist

- [ ] Maintain a credential inventory by account, owner, type, issuer, scope, expiry, and status.
- [ ] Explicitly define `active`, `suspended`, `revoked`, `expired`, `replaced`, and `compromised`.
- [ ] Revoke does not mean delete; retain audit/tombstone records per retention policy.
- [ ] Maintain emergency procedures for leaked credentials or lost devices.
- [ ] Revoke appropriately by credential type: passwords, passkeys, MFA, certificates, API keys, recovery codes, and tokens.
- [ ] Evaluate previously issued sessions, refresh tokens, access tokens, and OAuth grants.
- [ ] Implement transactions/versioning and race prevention across verify, rotate, and revoke.
- [ ] Implement events/outbox, retries, idempotency, cache invalidation, and reconciliation.
- [ ] Define propagation SLAs and fallbacks when status services/CRL/OCSP fail.
- [ ] Never log secrets, private keys, tokens, or recovery codes in logs/events.
- [ ] Enforce actor authorization and tenant boundaries on all revocation operations.
- [ ] Notify via verified channels and provide secure recovery paths.
- [ ] Verify old credentials are rejected and new credentials work.
- [ ] Test offboarding, compromise, stale caches, event failures, and unexpired tokens.
- [ ] Periodically review unowned, unused, or overdue credentials.

## 19. Summary

Credential revocation renders an authentication proof unacceptable. It must be enforced at verification points and propagated to caches, services, IdPs, resource servers, and relying parties. Distinguish credential revocation from session logout, token revocation, OAuth grant revocation, and record deletion; each object has its own lifecycle and mechanism.

A robust workflow starts with inventory and authorization, updates authoritative state, handles related sessions/tokens, emits retryable events, verifies enforcement, and supports recovery. While technical details differ across passwords, passkeys, MFA, certificates, and API keys, the core principle remains constant: **revoked credentials must be rejected by verifiers, access derived from them must be evaluated separately, and every change must be auditable.**
