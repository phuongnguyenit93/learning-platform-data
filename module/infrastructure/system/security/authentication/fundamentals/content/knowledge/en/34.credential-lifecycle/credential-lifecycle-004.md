# Credential Renewal

> **Chapter:** Credential lifecycle  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Renewing and replacing credentials securely throughout their lifecycle, managing lifetimes, rotating keys/secrets, zero-downtime transitions, revoking old credentials, and responding to signs of exposure.

## 1. What Is Credential Renewal?

**Credential renewal** is the process of maintaining authentication capability by re-issuing, replacing, or updating a credential before it expires or when security/business needs require it. A credential can be a password, API key, digital certificate, SSH key, passkey, MFA seed, or workload/service-account credential.

For example, an internal service uses an API key to call a payment system. Before the current key expires or per rotation policy, the operations team creates a new key, updates the secret store, deploys the application with the new key, confirms requests succeed, and then revokes the old key. Revoking the old key before all instances switch can take down the service; keeping the old key too long prolongs exposure if the key was leaked.

Renewal is more than swapping a secret string. It is a controlled change affecting identity, permissions, consuming systems, session state, and recovery paths. The process must track what credentials exist, who owns them, where they are used, when they expire, how they are replaced, and how to verify the old credential is no longer accepted.

### Learning Outcomes

After this lesson, learners will be able to:

- Distinguish renewal, rotation, replacement, rekeying, re-issuance, and revocation.
- Build an inventory and ownership model for credentials.
- Choose renewal approaches suited to passwords, certificates, API keys, SSH keys, passkeys, and workload credentials.
- Design transitions with overlap, validation, and safe rollback.
- Handle expired, lost, leaked, or no-longer-permitted credentials.
- Automate renewal without leaking secrets into logs or pipelines.
- Test old-credential revocation and incident handling.

## 2. How Do Renewal, Rotation, and Revocation Differ?

Related terms are often used interchangeably, yet they describe different changes:

| Term | Meaning | Example |
|---|---|---|
| **Renewal** | Maintaining validity by re-issuing/extending per policy | Renewing a TLS certificate before its expiration date |
| **Rotation** | Replacing an active credential with a new one on a schedule or event | Creating a new API key and migrating the application to it |
| **Replacement** | Swapping an old credential for another, often due to loss or method change | Replacing a lost security key |
| **Rekeying** | Generating a new key pair to replace the current key pair | Generating a new private/public key pair for a client certificate |
| **Re-issuance** | Issuing a credential or certificate again through the issuance flow | CA re-issuing a certificate after a new CSR is generated |
| **Revocation** | Invalidating a credential prior to expiration | Revoking a compromised certificate or API key |
| **Expiration** | Credential automatically loses validity over time | Certificate expiring or token passing its `exp` timestamp |

Renewal may accompany rotation or rekeying, though not always. A certificate might be re-issued with the same public key, whereas a stronger security workflow may require generating a new key pair. Extending a validity period does not mean the private key was replaced.

### Different Credentials Have Different Expiration Mechanisms

- Digital certificates have explicit validity windows and require renewal before expiration.
- Access tokens are typically short-lived and re-issued via an authorization server.
- API keys may have an expiry or persist until revoked depending on design.
- Passwords might not have periodic expiration dates; change them upon signs of exposure, user request, or justified policy mandate.
- Passkeys generally do not need periodic certificate-like renewal; manage enrollment, replacement, lost devices, and revocation instead.

Do not force one uniform rotation schedule onto every credential type.

## 3. The Credential Lifecycle

A credential typically progresses through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Issued
    Issued --> Active
    Active --> RenewalPending
    RenewalPending --> NewCredentialActive
    NewCredentialActive --> OldCredentialRetired
    Active --> Revoked
    RenewalPending --> Revoked
    Active --> Expired
    NewCredentialActive --> Revoked
    OldCredentialRetired --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

A renewal workflow must manage the state of both the new and old credentials. Do not mark the old credential retired simply because the new credential was created; verify that clients have migrated and acceptance policies for the old credential have been updated.

### Phases

1. **Inventory:** identify the credential, owner, purpose, permissions, and usage locations.
2. **Plan:** select timing, method, approvers, and fallback plan.
3. **Issue:** generate the new credential through a trusted issuance system.
4. **Distribute:** deliver the secret/key/certificate to the right components over a protected channel.
5. **Activate:** enable the new credential and verify functionality.
6. **Migrate:** transition each consumer to the new credential.
7. **Verify:** confirm live requests actually use the new credential.
8. **Retire/revoke:** stop accepting the old credential.
9. **Audit:** record outcome, timestamps, human/software actors, and exceptions.

## 4. Inventory and Ownership

You cannot safely renew a credential if the organization does not know it exists or where it is used.

A credential inventory should record:

| Field | Purpose |
|---|---|
| `credential_id` | Record identifier, not the secret |
| `credential_type` | Password, API key, certificate, passkey, SSH key, etc. |
| `subject_or_owner` | Owning user, service account, or workload |
| `issuer` | Issuing system or CA |
| `consumer` | Consuming application, host, API, or RP |
| `scope_or_permissions` | Permissions represented by the credential |
| `created_at` | Issuance timestamp |
| `expires_at` | Expiration timestamp if applicable |
| `last_used_at` | Last usage timestamp if telemetry is available |
| `rotation_policy` | Renewal cadence or trigger |
| `status` | Planned, active, pending, revoked, expired, etc. |
| `owner_team` | Accountable team |

Never store raw secrets in the inventory. Store references to a secret manager, certificate store, or credential registry. Distinguish the business owner from the issuing system and operations team.

### Detecting Orphaned Credentials

Orphaned credentials often appear when employees depart, services are replaced, or old environments are left uncleaned. Procedures must:

- Find credentials without an active owner/team.
- Determine whether any consumers still use them.
- Review permissions and usage history.
- Reassign ownership or perform controlled revocation.
- Never delete a key merely because metadata is missing without checking impact first.

## 5. When Is Renewal or Rotation Needed?

Triggers depend on credential type and risk level:

- Approaching expiration of a certificate or lifetime-bounded credential.
- Credential exposed, lost, or suspected copied.
- Owner leaves the organization or changes roles.
- Changes in permissions, tenant, environment, or intended use.
- An incident at the CA, secret manager, endpoint, or issuing system.
- Algorithm or key size no longer acceptable.
- Credential detected in use from an unexpected location.
- Specific compliance or internal policy requirements.
- Reaching a scheduled rotation interval evaluated for that secret type.

### Periodic Rotation Alone Does Not Solve Everything

Frequent rotation can shrink the window of usability for a leaked secret, but it also introduces operational risk if deployed improperly. If the new key is stored in the same insecure place, or pipelines print secrets to logs, rotation simply creates more copies of the secret.

For user passwords, forcing short-interval changes without signs of compromise can drive users to pick predictable variations or write them down unsafely. Prioritize long passwords, breached-password checks, phishing-resistant MFA, and changing passwords when there is evidence of exposure or a valid request. Follow applicable standards/obligations for your organization if they stipulate otherwise.

## 6. Renewing User Passwords

Passwords are typically changed via a change-password flow or a password reset. The two carry different assurance levels:

- **Change password:** the signed-in user proves account control per policy before setting a new password.
- **Password reset:** the user lacks the current password or has lost access; a recovery flow is needed to re-verify the subject.

### Secure Password Change Flow

1. Reauthenticate when necessary, especially for older sessions or sensitive actions.
2. Validate the new password against length policies, blocklists, and common/breached-password checks.
3. Do not impose mechanical character-substitution rules unnecessarily.
4. Hash the password using an appropriate password hashing scheme with a unique salt and managed cost parameters.
5. Update the verifier atomically.
6. Handle sessions/refresh tokens per policy, especially when changing due to suspected compromise.
7. Send a security notification to a verified channel.
8. Record an audit entry without logging either the old or new password.

### When Should a Change Be Required?

- User-initiated request.
- Evidence that the password leaked or appeared in credential stuffing.
- Discovery that the verifier store or password-handling system was compromised.
- Account recovery where policy requires establishing a new credential.
- Specific regulatory or industry policy mandate.

Do not treat the passage of an arbitrary time interval as evidence of password compromise. When compromise is indicated, besides changing the password, revoke sessions, refresh tokens, and review MFA/recovery methods.

### Never Send Passwords in Notifications

Notifications should only confirm the change and direct the user to visit the official website/app themselves. Never send a new password, a long-lived reset link, or a secret code in email/SMS.

## 7. Renewing Digital Certificates

Digital certificates bind a public key to a subject's identity or attributes under a Certificate Authority (CA) policy. Certificates have finite validity; applications must replace them before expiry to prevent TLS, mTLS, or client-authentication failures.

### Renewal vs. Rekeying

- **Renew with the same key pair:** create a CSR or renewal request reusing the existing public key. This may reduce consumer churn, though it does not replace the private key.
- **Renew with a new key pair:** generate a new private/public key pair, issue a new certificate, and migrate consumers to the new key. This mitigates old-key risk or meets policy mandates.

If the private key is suspected compromised, issuing a new certificate with the same key pair does not fix the root cause. You must generate a new key pair, revoke the old certificate, and investigate how the key leaked.

### Certificate Renewal Workflow

1. Track expiration dates and set alerts far enough ahead to handle incidents.
2. Confirm subject/SAN, EKU, key usage, CA, algorithm, and consumers.
3. Decide whether to keep the key or rekey based on the threat model.
4. Generate the CSR and private key inside an appropriate protected boundary.
5. Verify issuance authorization and domain/identity control per CA policy.
6. Receive the new certificate and verify chain, SAN, EKU, validity, and algorithm.
7. Deploy to the keystore/secret store and update consumers.
8. Test real-environment handshakes or mTLS authentication.
9. Revoke the old certificate if necessary, then remove the old key/certificate from active use.
10. Update inventory and alerts.

### Controlled Overlap

Both old and new certificates can be allowed simultaneously during a transition window so nodes can update sequentially. Overlap must be bounded and end with removing or revoking the old certificate. Never leave two certificates active indefinitely simply because it is unclear which consumers still use the old one.

### Revocation and Certificate Status

When a certificate is compromised, the CA can revoke it and publish status via CRL or OCSP depending on the ecosystem. Consumers must be configured and operated to check status as required. Revocation does not guarantee every client immediately stops trusting the certificate if they skip status checks or rely on stale caches.

## 8. Rotating API Keys and Application Secrets

API keys and client secrets are commonly used by applications, scripts, integrations, or service accounts. They may live in secret managers, environment variables, or deployment configurations.

### Zero-Downtime Rotation Workflow

~~~mermaid
sequenceDiagram
    participant O as Owner / Operator
    participant M as Secret manager
    participant A as Application instances
    participant S as API server
    O->>M: Create new key version
    M->>S: Register new public verifier / key
    M-->>A: Deliver new key over protected channel
    A->>S: Send requests with new key
    S->>S: Verify new key and scope
    S-->>A: Request succeeds
    A->>S: Stop using old key across all instances
    O->>S: Revoke old key
    S-->>O: Old key no longer valid
    O->>M: Mark old version retired
~~~

### Steps

1. Create a new key with minimal scopes and a clear owner.
2. Register the new key server-side without immediately deleting the old key.
3. Update the secret manager and roll out consumers in waves.
4. Confirm all instances, jobs, and workers use the new key.
5. Monitor requests still using the old key.
6. Revoke the old key once migration criteria are met.
7. Verify the old key is rejected and record the audit event.

### Dual-Active Does Not Mean Indefinite Dual-Trust

During overlap, both keys may be accepted to prevent downtime. Bound the overlap window, monitor each key ID, and enforce a revocation deadline. If the old key is compromised, do not wait for normal migration; emergency revocation and a controlled outage may be necessary.

### Never Write Secrets to Logs or Pipelines

- Never print secret values in shell commands, build logs, or exceptions.
- Use a secret manager and short-lived issuance where possible.
- Restrict secret read access by workload/role.
- Keep secrets out of source code, image layers, and artifacts.
- Never send keys via unprotected chat or tickets.
- Inspect telemetry to ensure logs do not capture `Authorization` headers.

## 9. SSH Keys and Administrative Access Keys

SSH keys typically consist of a public/private pair. The public key is installed on servers or identity management systems; the private key stays on the client or hardware authenticator.

### Replacing an SSH Key

1. Generate a new key pair using an organization-approved algorithm.
2. Protect the private key with a passphrase and/or hardware security key where appropriate.
3. Register the new public key on the management system or target hosts.
4. Test access with the new key in a separate session.
5. Remove the old public key from every installed location.
6. Revoke the key via central access management if available.
7. Review login logs and update the inventory.

If an old private key is leaked, treat every system trusting that public key as at risk. Identify affected hosts, accounts, agent forwarding paths, and private key copies.

### Avoiding Lockouts

Never delete the sole active key before verifying the new key and break-glass methods. On critical systems, require two-person approval, console access, or a controlled recovery mechanism.

## 10. Passkeys and MFA Credentials

Passkeys and MFA authenticators have different lifecycles from certificates or API keys.

### Passkeys

Passkeys typically lack short certificate-style expiration dates. Instead of periodic renewal, organizations manage:

- Passkey enrollment following sufficiently strong authentication.
- Allowing users to register multiple backup passkeys or security keys.
- Viewing and revoking credentials by device or credential ID.
- Replacing when a device is lost, a credential is suspected leaked, or an account is compromised.
- Handling synced passkeys according to ecosystem and provider policies.
- Requiring reauthentication before deleting the last credential or adding a new recovery method.

Do not delete an old passkey simply because the user just enrolled a new one. First verify the new credential works and the user retains an appropriate backup method.

### TOTP and Authenticator Seeds

A TOTP seed is a long-lived secret used to generate time-based codes. If a device is lost or a seed leaks:

1. Verify the user requesting the MFA reset through an appropriate recovery process.
2. Invalidate the old seed and any used/unsafe recovery codes.
3. Generate a new seed from a secure random source.
4. Enroll the new authenticator and verify a code.
5. Issue new recovery codes if policy permits.
6. Notify the user and evaluate revoking sessions.

Never email TOTP seeds or recovery codes. Never allow continued use of an old seed once compromise is confirmed.

### Push Authenticators

When changing phones or reinstalling the app, enroll the new device and revoke the old registration per workflow. Push approvals need MFA fatigue protections and number matching/context binding where supported. A new push token does not by itself prove the enroller owns the account.

## 11. Workload Identity and Short-Lived Credentials

Service accounts, containers, VMs, jobs, and workloads can use certificates, signed tokens, or dynamically issued credentials. Short-lived credentials narrow the exposure window if leaked and reduce the need to store long-lived static secrets.

### Prefer Credential Issuance Based on Workload Identity

Rather than baking a shared API key into an image, a workload can prove its identity to an issuing system and receive a short-lived credential scoped to required permissions. Models may use workload identity federation, mTLS, or an internal certificate authority.

### Automatic Renewal

- The workload fetches credentials from a configured, authenticated issuer.
- A new credential is issued before the old one expires.
- The consumer updates the credential in memory or a secret store.
- Health checks confirm requests use the new credential.
- The old credential expires per TTL or is revoked.
- If the issuer is unavailable, the workload handles failure within defined safe limits; never extend credentials indefinitely.

### Do Not Turn Fallbacks into Permanent Credentials

If the issuing system goes down temporarily, using an unexpiring static backup secret defeats the benefit of short-lived credentials. Fallbacks require bounded lifetimes, minimal privileges, auditing, and criteria to return to the standard flow.

## 12. Overlap, Migration, and Rollback

Renewing credentials in distributed systems rarely updates every consumer at the same instant. Overlap allows safe migration, though it creates a period where two credentials are simultaneously valid.

### Deployment Pattern

~~~mermaid
flowchart TD
    A["Inventory + owner + consumers"] --> B["Issue new credential"]
    B --> C["Register new credential"]
    C --> D["Deploy consumers in batches"]
    D --> E{"Health checks and telemetry pass?"}
    E -->|"No"| F["Halt rollout / roll back consumers"]
    F --> G["Investigate, maintain safe state"]
    E -->|"Yes"| H["Confirm no traffic uses old credential"]
    H --> I["Revoke old credential"]
    I --> J["Verify old credential is rejected"]
    J --> K["Close change and audit"]
~~~

### Preconditions Before Revoking the Old Key

- All consumers are identified.
- Instances, workers, and jobs have switched to the new key.
- Live requests succeed using the new key.
- No legitimate traffic uses the old key within the chosen observation window.
- A rollback plan exists that does not require reusing a compromised key.
- Accountable approver for revocation is clearly identified.

### Rollback Does Not Always Mean Restoring the Old Credential

If the new key fails due to misconfiguration, applications can roll back while the old key remains valid during overlap. However, if the old key was leaked, never restore it just to get the service running again. Fix the configuration or issue another credential.

## 13. Emergency Revocation When Credentials Leak

Scheduled renewal and compromise response are distinct workflows. When evidence shows a credential leaked, prioritize containment and investigation; do not wait for the next rotation date.

### Response Workflow

1. Identify credential type, owner, scope, and consumers.
2. Assess the likelihood that attackers are actively using the credential.
3. Revoke or disable the leaked credential in impact-reducing order.
4. Issue a replacement credential over a secure channel if service continuity is required.
5. Revoke related sessions, refresh tokens, or grants as appropriate.
6. Inspect access logs, permission changes, and accessed data.
7. Identify the leak source: logs, source code, CI/CD, endpoints, backups, or people.
8. Remove secrets from insecure locations and handle copies per procedure.
9. Notify users/operations teams per incident policy.
10. Update inventory, incident records, and preventive controls.

### Revocation Does Not Instantly Invalidate Every Copy

A self-contained JWT can remain accepted until expiration if resource servers perform no state checks. A revoked certificate may still be trusted by clients that skip CRL/OCSP checks or use stale caches. An API key might still be accepted by a caching node.

After revocation, check each consumer and caching/introspection/denylist mechanism to confirm enforcement system-wide.

## 14. Automating Renewal

Automation reduces human error and handles large credential fleets on time, yet automation holding issuance/revocation authority is itself a sensitive asset.

### Principles

- Automatically detect credentials nearing expiration.
- Establish clear owners and consumers before acting.
- Use workload identity or least privilege to call issuers/secret managers.
- Never write secrets to logs, artifacts, or notifications.
- Enforce idempotency so retries do not spawn unnecessary credentials.
- Run post-deployment health checks.
- Enforce a revocation deadline for old credentials.
- Alert on failed renewals or approaching expirations.
- Require auditing and approval for privileged or high-risk changes.

### Scheduling by Remaining Lifetime

Systems should alert at multiple thresholds before expiration, leaving ample time for CA, DNS, approval, or deployment failures. Never wait until the last minute to run renewal.

### Handling Automation Failures

If renewal fails:

- Retain the current credential if it remains valid and uncompromised.
- Retry with bounded backoff.
- Notify the owner when thresholds are breached.
- Never delete the old credential merely because a renewal job started.
- If the old credential nears expiry, escalate to a prepared emergency/maintenance procedure.

If the old credential is leaked, do not keep using it just because renewal automation failed. Apply incident response and a controlled interim workaround.

## 15. API Key Rotation Workflow Example

**Context:** A backend calls a reporting service with an API key. The old key still works, yet policy rotation is due. The application runs multiple instances across two deployment regions.

### Plan

1. Inventory identifies the key ID, owning team, `reports:read` scope, and consuming instances.
2. Secret manager creates a new version; the secret is distributed only to authorized workloads.
3. The API server accepts both new and old keys during an overlap window with a deadline.
4. Roll out instances region by region, checking health checks and request metrics per key ID.
5. Wait through old worker/job cycles; confirm no legitimate requests still use the old key.
6. Revoke the old key on the API server.
7. Send a test request using the old key in a test environment to confirm rejection.
8. Close the change, update inventory, and retain audit records.

### If One Region Has Not Migrated

Do not blindly revoke the old key if this is a routine rotation with no signs of compromise. Pause rollout, identify un-updated instances, and remediate. If the old key leaked, prioritize revocation and migrate the remaining region to the new key or emergency fallback; accept a controlled outage if needed.

### Expected Outcome

The new key works across all consumers, the old key is rejected, no secrets appear in logs, and the new key holds no broader permissions than required.

## 16. Testing Credential Renewal

Test in authorized environments with test credentials and consumers:

| Case | Expected Result |
|---|---|
| Credential nearing expiry | Alert reaches the right owner ahead of expiry |
| Re-issued certificate | Chain, SAN, EKU, key usage, and validity verified |
| Certificate re-issued with old key | System records key unchanged; does not claim rekeying occurred |
| Rekeyed certificate | Consumers validate new key and chain |
| New API key registered | Consumers use new key successfully during overlap |
| One instance has not switched keys | Rotation stays open; alert sent and owner assigned |
| Old key revoked | All consumers enforce old-key rejection per policy |
| Secret manager timeout | No secret logged; job retries within bounds and keeps safe state |
| Repeated renewal job execution | Idempotency prevents duplicate unnecessary changes |
| Password reset due to compromise | Related sessions/tokens handled per policy |
| Uncompromised password reaches arbitrary interval | Not forced to change unless current policy requires it |
| New passkey added | New credential verified before deleting backup credential |
| TOTP seed leaked | Old seed invalidated and new seed safely enrolled |
| New SSH key installed | Access succeeds with new key before removing old key |
| Workload credential expires | Workload fetches new credential before old one expires |
| Renewal fails | Alerts, retries, and fallback trigger; valid credential not deleted |
| Old credential leaked | Emergency revocation and consumer/cache investigation |
| Rollback after bad deploy | Compromised credential never re-activated |
| Secret appears in build log | Redaction/secret scanning detects and blocks exposure |
| Orphaned credential | Process assigns owner or executes controlled revocation |

### Operational Metrics

- Rate of successful renewals before expiry.
- Number of unexpected credential expirations.
- Number of active credentials without an owner.
- Time from compromise detection to effective revocation.
- Average overlap duration and count of old keys still in use.
- Percentage of consumers migrating cleanly on first rollout.
- Number of rollbacks and root causes.
- Number of secrets detected in logs, source, or artifacts.
- Percentage of credentials with complete inventory, owner, and rotation policy.

## 17. Credential Renewal Design Checklist

- [ ] Distinguish renewal, rotation, rekey, replacement, re-issuance, and revocation.
- [ ] Maintain inventory, owner, issuer, consumers, scopes, and status for credentials.
- [ ] Raw secrets are never stored in inventory, tickets, or logs.
- [ ] Renewal policies match credential types and threat models.
- [ ] Passwords are not arbitrarily forced to rotate periodically without cause or mandate.
- [ ] Certificate expirations are monitored; key reuse vs. rekeying is explicitly decided.
- [ ] API keys/client secrets have bounded overlap, telemetry, and old-key revocation deadlines.
- [ ] SSH keys are deployed and tested before removing old keys.
- [ ] Passkeys/MFA credentials have backup methods and revocation workflows for loss/exposure.
- [ ] Workload identities prefer short-lived credentials issued per identity.
- [ ] New credentials are delivered via secure secret managers/keystores.
- [ ] Consumer migration is verified via telemetry/health checks.
- [ ] Rollback exists without reusing compromised credentials.
- [ ] Revocation is verified across all relevant consumers, caches, and resource servers.
- [ ] Automation has least privilege, idempotency, retry/backoff, and auditing.
- [ ] Pre-expiry alerts and failed-renewal procedures exist.
- [ ] Emergency procedures exist for exposed secrets/keys.
- [ ] Expiry, overlap, revocation, failover, rollback, and log redaction are tested.

## Key Takeaways

Credential renewal is the controlled process of maintaining and replacing authentication capabilities. Different credential types have distinct lifecycles: certificates need renewal before expiry; API keys and secrets need rotation with overlap; passwords change based on events and policy; passkeys/MFA need enrollment, replacement, and revocation management; workload identities can rely on short-lived credentials.

Know where credentials live, who owns them, and which systems consume them. Issue, deploy, and verify new credentials before retiring old ones during routine rotations; revoke immediately upon evidence of compromise. Renewal is complete only when consumers use the new credential, the old credential is no longer accepted, and the outcome has been audited.
