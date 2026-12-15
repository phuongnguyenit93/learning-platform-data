# Credential cleanup — Revoking and cleaning up credentials across the account lifecycle

An employee leaves the company. IT disables their primary login account, yet the former employee can still access systems using an old API key, an unrevoked refresh token, a still-valid client certificate, or a passkey registered on a personal device. Removing an account from a UI does not mean every access path has disappeared. **Credential cleanup** is the process of locating, disabling, revoking, and disposing of credential data and related sessions/tokens once they are no longer authorized for use.

Credential cleanup is an essential part of the account lifecycle: creating accounts, enrolling credentials, using, modifying, revoking, expiring, retaining evidence, and deleting data per policy. The goal is to ensure every credential has an explicit owner, purpose, scope, lifetime, and termination workflow. Cleanup is more than deleting a database row; the system must block acceptance of the credential at every authentication point and handle every associated copy.

This lesson belongs to the **Account lifecycle** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects credential cleanup with passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will learn to model trust boundaries and defend against lingering credentials, replay, and privilege abuse after account state changes.

## 1. Learning outcomes

After this lesson, learners will be able to:

- Explain credential cleanup and distinguish revoke, disable, expire, unlink, delete, and destroy.
- Inventory passwords, passkeys, security keys, OTP seeds, recovery codes, certificates, API keys, access tokens, refresh tokens, and sessions.
- Identify the owner, purpose, scope, storage locations, and verification points of each credential.
- Design cleanup workflows for offboarding, account deletion, credential compromise, rotation, and tenant removal.
- Revoke sessions/tokens and address propagation lag across services, caches, replicas, and resource servers.
- Detect orphaned credentials, ownerless credentials, unmanaged keys, and credentials outside inventory.
- Preserve audit evidence and comply with retention/privacy rules when deleting data.
- Handle race conditions, retries, idempotency, and partial failures in distributed cleanup workflows.
- Design notifications, recovery, and controls preventing users/attackers from unauthorized privilege recreation.
- Write test criteria proving revoked credentials are rejected across all access points.

## 2. What is credential cleanup?

A credential is data or an artifact carrying a secret/key used to prove control over an identity or client. Depending on the system, a credential may be:

- A password or server-side password verifier.
- A passkey, public-key credential, and its private key on an authenticator.
- A security key, smart card, or client certificate.
- A TOTP seed, recovery code, or backup code.
- An API key, client secret, workload identity, or signing key.
- A refresh token, access token, and session cookie/identifier.

Credential cleanup is the set of operations that removes a credential from usable status when it expires, is revoked, is no longer needed, or no longer belongs to an authorized principal/tenant. The workflow must determine which credentials are affected, which authentication points must reject them, which data is deleted, and which evidence must be retained.

### 2.1. Cleanup is more than deleting data

A credential may have been copied out of the origin system. Deleting a database row does not erase copies inside devices, secret managers, CI/CD variables, backups, or other servers. Therefore, cleanup must combine:

1. Blocking the credential at authentication/authorization points.
2. Revoking or disabling managed copies.
3. Deleting data no longer needed per retention policy.
4. Checking sessions, tokens, and permissions created from that credential.
5. Recording audits showing who requested, what systems processed, and what remains pending.

### 2.2. Cleanup is a lifecycle process

Credentials can move through states such as:

~~~text
REQUESTED -> ACTIVE -> ROTATION_PENDING -> ACTIVE
                 \-> REVOKED
                 \-> EXPIRED
                 \-> DISABLED
                 \-> DESTROYED
~~~

This is a conceptual model. Actual states must be defined per credential type. For example, a passkey may be unlinked from an account while the private key stays inside the authenticator; a certificate may be revoked in PKI while a certificate file copy persists; a JWT access token may retain a valid signature until expiration unless resource servers check revocation state.

## 3. Distinguishing cleanup operations

The terms below are not synonymous and must be represented clearly in APIs, data state, and audits:

| Operation | Meaning | Example |
| --- | --- | --- |
| Disable | Temporarily block use per policy; may be re-enabled if authorized | Temporarily lock a credential under investigation |
| Revoke | Withdraw validity/authorization; system must reject from effective time per SLA | Revoke a refresh token family or certificate |
| Expire | Credential expires per defined time or condition | Access token hits `exp`, certificate passes validity |
| Unlink | Remove binding of credential/external identity from a principal | Unlink a passkey or SSO identity from an account |
| Delete | Remove record or data per policy | Delete revoked API key record after retention |
| Destroy | Irrecoverably destroy key/secret material within scope of control | Destroy an end-of-life key encryption key or secret |
| Rotate | Replace an old credential with a new one, with a transition window | Replace an API key or signing certificate |

Disable can be temporary; revoke is a termination of usage rights; delete addresses stored records. A safe workflow may revoke first, confirm every validation point rejects, and then delete data per retention. Never erase records needed to block re-creation of old credentials or investigate incidents.

## 4. Inventory: knowing which credentials exist

You cannot clean up what the system does not know exists. Every application needs an inventory able to answer:

- Which principal, service account, or workload owns the credential?
- For what purpose and resources is the credential used?
- Who created, approved, manages, and is authorized to revoke it?
- At which endpoints/services is it verified?
- Where is the secret/key stored: authenticator, KMS, HSM, secret manager, database, or CI/CD?
- Creation date, last-used time, expiration, and current status?
- What copies, backups, replicas, or dependencies exist?
- Upon revocation, which services must receive events and confirm completion?

### 4.1. Sample credential inventory

| Field | Purpose |
| --- | --- |
| Credential ID | Internal non-secret identifier |
| Principal/owner | Owning user, service account, workload, or tenant |
| Credential type | Password, passkey, certificate, API key, token, etc. |
| Purpose/audience | Permitted API, app, tenant, or action |
| Created/last-used | Detect stale or unused credentials |
| Expires/review date | Expiration or review schedule |
| Status | Active, disabled, revoked, expired, pending cleanup |
| Storage reference | Reference to secret manager/KMS/HSM; never raw secrets |
| Verifier/validation points | Services responsible for verifying the credential |
| Revocation reference | CRL/OCSP, token family, denylist, or server state |
| Owner/reviewer | Responsible person or team |

The inventory must never store raw passwords, private keys, OTP seeds, or raw tokens for convenience. Use IDs/references, minimal metadata, and dedicated secret stores.

### 4.2. Orphaned credentials

An orphaned credential has no clear owner or accountable party—for instance, an API key created by a former employee, a certificate without a service owner, a passkey on a disabled account, or a refresh token tied to a retired client.

Handling workflow:

1. Locate creation origin and usage history.
2. Identify dependencies and the blast radius of revocation.
3. Assign a temporary owner for investigation; never assume the credential should stay active.
4. Choose revoke/disable based on risk; if compromise is suspected, prioritize immediate containment per incident policy.
5. Check all validation points and monitor service errors post-revocation.
6. Retain necessary audit/references, then delete secrets per retention.

## 5. Cleanup by credential type

### 5.1. Passwords

Passwords are normally stored not in plaintext, but as salted password hashes/verifiers using an appropriate algorithm. When a user changes or resets a password:

- Update to the new verifier via an appropriate verification/recovery flow.
- Invalidate the old password immediately upon commit.
- Revoke or re-evaluate sessions/refresh tokens created with the old credential per policy.
- Check pending password reset tokens and recovery transactions; invalidate old tokens.
- Send a security alert to verified contacts per policy.
- Never write old or new passwords into logs, events, or audits.

If the account is deleted, remove the password verifier per retention policy after locking the principal and handling sessions/tokens. Do not keep password hashes indefinitely just in case they might aid analysis; if reuse prevention is needed, use a bounded, properly protected history mechanism.

### 5.2. Passkeys and security keys

Passkeys/WebAuthn use public-key credentials: the server stores credential ID, public key, and metadata; the private key resides in the authenticator/credential provider. When a user removes a passkey:

- Mark the credential ID revoked/unlinked in the server-side credential store.
- Reject assertions from that credential in all future authentications.
- Revoke sessions/tokens per policy if removal follows compromise or recovery.
- Delete unnecessary metadata per retention; retain minimal audit events.
- Update authenticator count and check that the user is not unintentionally locked out of recovery.

Deleting the server-side public key record does not erase the private key from the device. However, once the server stops trusting that credential ID, corresponding assertions must fail. When a device is lost, the user may need to unlink the lost credential and re-register on a new device after proving control.

### 5.3. TOTP seeds and recovery codes

A TOTP seed is a shared secret used to generate time-based codes. When resetting MFA or losing a device:

- Revoke the old seed server-side and stop accepting codes derived from it.
- Delete or destroy encrypted seed copies per key management policy after revocation.
- Revoke used recovery codes or the old code set when generating a new set.
- Display new recovery codes once through a secure flow; never store them in plaintext after issuance.
- Audit who performed the reset and what recovery evidence was used.

Never allow a user to enroll a new TOTP seed solely from a weak, potentially hijacked session. Modifying MFA is sensitive and may require step-up with an existing authenticator or assured recovery.

### 5.4. Certificates and smart cards

Certificates authenticate clients, users, or workloads. Cleanup requires:

- Revoking the certificate at the CA/PKI with the appropriate procedure and reason code.
- Updating CRL/OCSP or equivalent status mechanisms.
- Ensuring verifiers check chain, validity, key usage, EKU, name binding, and revocation status.
- Revoking private keys inside HSM/KMS/keystores where system-managed.
- Rotating certificates on dependent clients/services; monitor overlap windows during rotation.
- Removing unneeded certificate/key files from storage, backups, and pipelines per retention.

Revoking a certificate does not destroy private keys already exported outside an HSM. If a private key could have been copied, treat it as compromised and replace keys everywhere used.

### 5.5. API keys and client secrets

API keys and client secrets are usually bearer credentials. Upon revocation:

- Set status to revoked in the API auth system / key registry.
- Reject the key at every verifying gateway/service.
- Identify apps, jobs, pipelines, and secret stores holding copies.
- Rotate to a new key if the service must keep running; allow bounded, scoped overlap.
- Update secret managers, CI/CD variables, deployments, and client configs.
- Revoke the old key once the new key is verified working; if compromised, do not extend overlap outside incident policy.
- Delete old secrets and scan logs/repositories/artifacts for copies.

Deleting a key in a dashboard is insufficient if an API gateway caches status or microservices retain unrefreshed copies.

### 5.6. Access tokens and refresh tokens

- Refresh tokens must be revoked by token/family/grant and client; rotation reuse may require revoking the entire family.
- Opaque access tokens can be rejected immediately via introspection or server-side state if infrastructure supports it.
- Self-contained JWT access tokens remain valid until `exp` unless resource servers check revocation state. Use short TTLs, denylists/reference tokens, introspection, or sender-constrained tokens per threat model.
- Revoking a token does not necessarily revoke the underlying session; handle both per policy.
- Logout or principal disablement must address active refresh grants, token families, device sessions, and access tokens.

### 5.7. Session cookies and session records

Upon logout, account disablement, or incident:

- Revoke server-side session records and update session state.
- Send expired cookies with the exact name, `Domain`, and `Path`; clear browser cookies.
- Revoke associated sessions across nodes, regions, and caches.
- Rotate session IDs on re-login or authentication level changes.
- Consider SSO logout when sessions exist at IdPs/other RPs; define logout scope clearly.
- Clear related client-side data per policy, without treating browser storage clearing as server-side revocation.

## 6. Events triggering credential cleanup

| Triggering event | Typical cleanup scope |
| --- | --- |
| Employee departure | Disable principal/memberships; revoke sessions, refresh tokens, API keys/certificates owned or managed by the employee |
| User deletes account | Block login, revoke credentials and sessions, handle identity links/data per retention |
| Lost device | Unlink lost passkey/device credential, revoke sessions/tokens on that device, check recovery |
| Password/MFA compromise | Revoke old credentials, reset/re-enroll, revoke related sessions/tokens, investigate |
| Exposed API key | Revoke key, rotate, update secret stores/deployments, inspect logs |
| Certificate expiry/revocation | Update PKI status, replace certificate, verify verifiers/caches |
| Tenant closed | Revoke memberships, tenant-scoped credentials, integrations, and related tokens |
| Service decommissioned | Revoke unneeded workload identities, certificates, API keys, and secrets |
| IdP/federation connection removed | Stop trusting issuer/connection, handle external identity mappings and spawned sessions |
| Ownerless credential discovered | Investigate dependencies, assign owner, revoke based on risk |

### 6.1. Employee offboarding

Offboarding typically requires coordination across HR, IAM, applications, cloud, endpoint management, and data owners:

1. Receive termination event from authoritative source and verify effective time.
2. Disable principal/SSO access per schedule and policy.
3. Revoke sessions, refresh tokens, API keys, personal access tokens, certificates, and employee-managed credentials.
4. Remove invalid tenant/group/role permissions, service ownership, and delegated access.
5. Transfer ownership of assets requiring handover; never transfer personal secret credentials to another user.
6. Reclaim devices/endpoint access per device management workflows.
7. Check jobs, webhooks, CI/CD, automations, and secrets created by the employee.
8. Record audits and confirm completion across downstream systems.

Disabling an account in a directory does not automatically find an API key sitting in a repository or a certificate installed on a server. Inventory and per-system confirmation workflows are required.

### 6.2. Account deletion

Account deletion involves distinct decisions: halting sign-ins, removing external identity links, deleting profiles, deleting business data, retaining data for legal obligations, and purging copies/backups on schedule. Separate:

- Immediately block sign-in and revoke credentials/sessions.
- Delete or anonymize product data per request and retention.
- Retain minimal audit evidence to prove the action, prevent fraud, or meet valid legal duties.
- Handle data at processors/vendors and backups on published schedules.
- Prevent old credentials or external subjects from being wrongfully relinked.

Never keep all personal data indefinitely under the excuse of "audit." Nor erase every trace immediately if the system needs minimal tombstones to prevent reuse of revoked credentials.

## 7. Safe cleanup workflow

A workflow can be implemented with these steps:

1. **Trigger:** receive request from account lifecycle, security incident, HR/SCIM, admin, or the user themselves.
2. **Authorize request:** verify actor, authority, scope, reason, and effective time.
3. **Resolve scope:** locate related principal, tenant, credentials, sessions, tokens, clients, and dependencies.
4. **Freeze/disable:** block creating new credentials or related changes during cleanup if needed.
5. **Revoke at source:** revoke at the authority issuing/managing the credential.
6. **Propagate:** dispatch events to gateways, APIs, resource servers, caches, replicas, and dependent providers.
7. **Verify denial:** test authentication with old credentials across critical validation points.
8. **Clean stored copies:** delete unneeded secrets/configs/artifacts per retention and key policy.
9. **Preserve audit:** record outcome, errors, timestamps, actor, and pending items.
10. **Close/monitor:** close the case only after mandatory points confirm; continue monitoring parts that cannot revoke instantaneously.

~~~mermaid
flowchart TD
    A[Cleanup trigger] --> B[Authorize and scope]
    B --> C[Inventory credentials and dependencies]
    C --> D[Freeze new use / disable]
    D --> E[Revoke at issuing authority]
    E --> F[Propagate to validators, caches and replicas]
    F --> G{All critical validators deny old credential?}
    G -->|No| H[Retry / isolate / incident escalation]
    H --> F
    G -->|Yes| I[Delete copies per retention policy]
    I --> J[Preserve audit evidence]
    J --> K[Close and monitor]
~~~

### 7.1. Priorities during active compromise

When a credential is being actively exploited, prioritize blocking usage before cleaning stored copies:

- Revoke the credential at the authoritative source.
- Block related sessions/tokens and permissions within scope.
- Isolate compromised clients/services if needed.
- Once access is contained, trace copies and scrub exposed secrets from storage.

Do not delay revocation just to finish a perfect inventory. Execute containment first, then expand dependency tracing and impact verification.

### 7.2. Priorities during scheduled offboarding

For scheduled offboarding, coordinate effective times and handovers. Inventory, dependency mapping, and staged rotations can be prepared before the departure time. At the effective time, disable/revoke as planned and confirm downstream systems. Do not revoke so early as to break authorized handover work; equally, never allow credentials to keep working after access ends.

## 8. Revocation in distributed systems

Credentials may be validated across many locations: API gateways, microservices, CDNs, regions, caches, offline verifiers, and third parties. A revocation write in a central database does not guarantee every node immediately learns the new state.

### 8.1. Revocation propagation

- Emit revocation events with event ID, credential reference, principal, scope, effective time, and reason code.
- Authenticate producers/consumers and secure the channel.
- Consumers update local registries/caches and acknowledge the applied version.
- Use retries, dead-letter queues, and reconciliation to catch consumers that missed events.
- Align cache TTLs with revocation SLAs; for high-risk credentials, check online status or denylists.
- Measure elapsed time from revocation commit until all critical validators reject.

### 8.2. Caches and replicas

Caches can keep serving active state after primary revocation. Lagging replicas can return stale status. Require:

- Event-driven cache invalidation paired with bounded TTLs.
- Versions/revocation epochs to detect stale data.
- Fail-closed behavior on privileged operations when credential state cannot be verified.
- Avoiding positive validation caches longer than acceptable risk windows.
- Testing partitions, consumer outages, and event recovery/replay.

### 8.3. JWTs and revocation limits

JWT access tokens verified locally via signature may not call the authorization server on every request. Thus, revoking at the issuer does not invalidate JWT signatures by itself. Ways to narrow the window:

- Short access token TTLs.
- Opaque/reference tokens with introspection.
- Denylists by `jti`/session or principal revocation epoch.
- Sender-constrained tokens such as DPoP/mTLS where suitable.
- Live session/principal status checks for sensitive operations.

Never claim "revoked immediately" if resource servers accept old JWTs until `exp`. Define explicit SLAs and verify against actual resource servers.

## 9. Safe rotation and overlap

Rotation replaces an old credential with a new one to reduce exposure from secret leaks, expiration, or owner changes. A rotation workflow can include:

1. Create the new credential at the authoritative issuer.
2. Store it in secret manager/KMS/HSM per policy.
3. Distribute it to authorized clients/services.
4. Verify the new client works with the new credential.
5. Shift traffic/consumers onto the new credential.
6. Revoke the old credential once dependencies have migrated.
7. Confirm validators reject the old credential.
8. Scrub old copies from secret stores, CI/CD, configs, and artifacts per retention.

Overlap can prevent downtime, provided it is time-limited, narrowly scoped, and audited. If the old credential is compromised, do not keep an overlap merely for convenience; containment may require immediate revocation and controlled disruption.

### Zero-downtime rotation

For service-to-service credentials, two active keys can be supported over a short window. Clients deploy the new key, confirm successful requests, and then the server revokes the old key. Limit concurrent key count, assign owners, and alert automatically if an old key remains in use past the deadline.

## 10. Race conditions, idempotency, and partial failures

Cleanup is often multi-step and may be triggered repeatedly—for instance, duplicate HR events, repeated admin clicks, or worker retries after timeouts.

### 10.1. Idempotency

A cleanup command needs an operation ID and idempotency key. On replay:

- Do not create conflicting states.
- Never inadvertently re-activate a revoked credential.
- Do not erase required audit evidence.
- Return the already-processed outcome or current status.

### 10.2. Race between revocation and refresh

A refresh request can arrive concurrently with a revocation command:

- If refresh commits prior to revocation, the newly minted token must be covered by cleanup or revoked via the token family.
- If revocation commits prior to refresh, the token endpoint must reject.
- Never allow refresh requests reading stale replicas to mint new tokens after principal disablement.
- Use transactions, versions/epochs, or serialization per principal/token family where needed.

### 10.3. Partial failure

If an API key is revoked at the gateway while the secret manager still holds its copy, access may be blocked while cleanup remains incomplete. Status should reflect each stage:

~~~text
REQUESTED
REVOKED_AT_ISSUER
PROPAGATION_PENDING
VALIDATORS_CONFIRMED
COPIES_CLEANUP_PENDING
COMPLETED
FAILED_REQUIRES_REVIEW
~~~

Never set a single `completed=true` flag while critical validators remain unconfirmed. You may close the containment phase while keeping the cleanup case open for remaining tasks.

## 11. Audits, retention, and evidence

Audit records should capture:

- Which actor or system requested cleanup.
- Principal, credential reference, and affected scope.
- Reason: offboarding, user request, compromise, expiry, rotation, etc.
- Request time, effective time, and completion timestamps per step.
- Services/validators that received events and confirmation status.
- Errors, retries, overrides, and exception approvers.
- Verification results confirming old credentials are denied.

Never log raw secrets, private keys, password hashes unless necessary, OTPs, recovery codes, or usable tokens. Audit evidence must itself be protected: restricted access, integrity protection, retention, and policy-governed deletion. Minimal revoked credential IDs/references or tombstones may be kept to prevent reuse without keeping old secrets.

### 11.1. Tombstones and anti-resurrection

If a credential record is completely deleted, a stale event or lagging replica might re-create the credential as if never revoked. A tombstone can retain minimal ID, revoked status, timestamp, and issuer to:

- Reject the old credential.
- Block event replays or stale data imports.
- Ensure syncing replicas cannot resurrect active status.
- Support audits and investigations within retention.

Tombstones must not contain secrets or excessive personal data. Set expirations and purge workflows once retention purposes end.

## 12. Privacy and data after account closure

Account deletion and credential cleanup must adhere to processing purposes and retention obligations:

- Delete unneeded password verifiers, recovery secrets, and tokens after revocation.
- Unlink public-key credential mappings, retaining minimal tombstones/references if needed to block reuse.
- Delete profile personal data per policy; handle copies/backups on published schedules.
- Retain minimal audit evidence where justified; segregate it from product data and restrict access.
- Instruct processors/vendors to delete or confirm data handling per contract and applicable law.
- Never retain user private keys or revoked secrets solely for recovery convenience.

If data must be kept due to disputes or legal obligations, apply legal hold, restrict processing purpose and access, and never allow credentials to keep working for login.

## 13. Practical scenario: employee leaving the company

An employee has an SSO account, a passkey on a personal laptop, a VPN client certificate, an API key for automation, a refresh token for a reporting app, and several mobile sessions. When the employee leaves, IAM only disables the directory account.

### Remaining access paths

- The passkey stays in the authenticator; if apps do not disable the principal or unlink mappings, the credential may still be accepted.
- The certificate may still authenticate VPN if PKI does not revoke it or the gateway skips status checks.
- The automation API key may stay active even after the owner departs.
- Refresh tokens can keep requesting new access tokens.
- Session cookies remain valid in apps that missed the disable event.
- Secrets were copied into CI/CD variables or configuration files.

### Remediation workflow

1. Receive offboarding event with effective time from HR/IAM.
2. Disable the principal and tenant memberships at the source.
3. Revoke SSO/local sessions, refresh token families, and token grants.
4. Revoke the certificate at PKI and confirm VPN gateway rejection.
5. Revoke the API key; migrate needed automations to a new owner/workload identity.
6. Unlink passkey credential mappings from the principal and block assertions from removed credentials.
7. Search secret copies in secret managers, CI/CD, repositories, and deployment configs; rotate secrets still in use.
8. Confirm each validator and write audits; monitor failed event consumers.
9. Handle personal data/handover assets per policy without transferring personal credentials.

The goal is not "directory account disabled," but rather that every in-scope access point rejects old credentials and asset ownership is handed over.

## 14. Pseudocode: cleaning up a credential

Conceptual example for a credential registry. Functions and states should be adapted to actual systems:

~~~ts
async function revokeCredential(request) {
  const actor = await authorizeCleanupActor(request.actor, request.scope);
  if (!actor.allowed) return rejectRequest();

  const operation = await cleanupStore.getOrCreateIdempotently({
    idempotencyKey: request.idempotencyKey,
    credentialRef: request.credentialRef,
    reason: request.reason
  });

  if (operation.status === "COMPLETED") return operation.result;

  const credential = await credentialRegistry.find(request.credentialRef);
  if (!credential) return recordNotFoundOrAlreadyPurged(operation);

  await credentialRegistry.markRevocationPending(credential.id, operation.id);
  await issuingAuthority.revoke(credential);
  await revocationEvents.publish({
    eventId: operation.eventId,
    credentialRef: credential.safeReference,
    principalRef: credential.principalRef,
    effectiveAt: now(),
    reason: request.reason
  });

  const confirmations = await validatorRegistry.collectRevocationAcks(operation.id);
  if (!confirmations.allCriticalValidatorsDenied) {
    await cleanupStore.markPending(operation.id, confirmations);
    return { status: "PROPAGATION_PENDING" };
  }

  await credentialRegistry.markRevoked(credential.id, now());
  await auditStore.appendCleanupResult(operation.id, confirmations);
  return { status: "REVOKED_AND_VERIFIED" };
}
~~~

This is illustrative pseudocode. In practice, never hold a database transaction open across remote service calls. Use an appropriate state machine/outbox/saga or workflow engine; each step requires explicit timeouts, retries, idempotency, and compensation. If issuer revocation succeeds but event publishing fails, the operation must remain pending with workers/reconciliation continuing execution. Never mark complete merely because one API returned HTTP 200.

## 15. Acceptance criteria and testing

| Scenario | Expected outcome |
| --- | --- |
| Active credential revoked | Issuer/registry records revoked status and all critical validators reject |
| Revoked credential replayed | Not reactivated; repeated operation is idempotent |
| User disabled | New logins denied; existing sessions/tokens handled per SLA |
| Passkey unlinked | Assertions from unlinked credential ID rejected |
| TOTP seed reset | Codes from old seed no longer accepted |
| Old recovery code used or replaced | Old code rejected and cannot be replayed |
| Certificate revoked | Gateway/validator checks status and rejects within SLA |
| API key rotated | New client works; old key rejected after cutover |
| Refresh and revoke occur concurrently | No valid new token minted after revoke commits |
| Old JWT with valid signature | Resource server enforces published TTL/denylist/introspection/revocation epoch SLA |
| Consumer misses revoke event | Reconciliation detects and resyncs; cleanup not marked complete |
| Cache holds stale active status | Cache invalidation/TTL/version forces validator rejection within SLA |
| Secret remains in CI/CD or artifact | Inventory/scan detects; rotated and copies removed per policy |
| Backup still holds credential data | Data cannot authenticate; handled via backup expiration/crypto-erasure per policy |
| Ownerless orphaned credential | Investigation case opened, temporary owner assigned, revoked per risk |
| Duplicate offboarding event | Idempotency prevents conflicting side effects; audit records handling |
| Account deletion under legal hold | Credentials revoked; retained data restricted in purpose and access |
| Validator unresponsive | Operation stays pending/failed-review; cleanup not reported complete |
| Old credential imported from replica | Tombstone/revocation epoch prevents active resurrection |
| Cleanup succeeds | Audit logs actor, reason, scope, timestamps, and validator confirmations; zero secrets |

### Operational metrics

Track active/orphaned/expired credential counts, percentage of credentials with owners, time from trigger to revocation, propagation time to last validator, pending operation count, retry rates, old credentials rejected in tests, secrets found in CI/CD/artifacts, and percentage of offboardings meeting SLA. Never store raw secrets to compute these metrics.

## 16. Self-check exercise

An enterprise has employees using SSO and passkeys for SaaS, certificates for VPN, API keys for automation, and refresh tokens for a reporting app. An employee resigns at the end of the day; two weeks later, the security team discovers an API key created by that employee exposed in a public repository.

Tasks:

1. Inventory credentials, owners, purposes, validators, and copy locations.
2. Design offboarding cleanup at effective time, specifying the order of disable/revoke/propagate/delete.
3. Describe how to revoke the passkey, certificate, API key, refresh token, and sessions.
4. Explain why disabling the directory user is insufficient and why JWTs can still be accepted post-revocation.
5. Design incident response for the leaked API key, including containment, rotation, secret scanning, and audits.
6. Handle races between refresh token requests and revocation commands.
7. Specify what data to keep as tombstones/audits vs. delete per retention.
8. Write test cases proving old credentials cannot access any validator post-cleanup.

**Evaluation guidance:** strong answers distinguish disable/revoke/delete/destroy, cover credentials and copies across all systems, include propagation/reconciliation, address JWTs/sessions, retain minimal audits, and verify via testing that old credentials are rejected.

---

**Takeaway:** credential cleanup guarantees that end-of-life credentials are no longer accepted. Inventory all credentials and dependencies; distinguish **disable, revoke, expire, unlink, delete, and destroy**; revoke at the issuer then propagate to all validators/caches; inspect sessions/tokens and copies in secret stores, CI/CD, and backups; handle races/retries with idempotency; retain minimal audits/tombstones per retention. Close cleanup only when critical authentication points have confirmed rejection of the old credentials.
