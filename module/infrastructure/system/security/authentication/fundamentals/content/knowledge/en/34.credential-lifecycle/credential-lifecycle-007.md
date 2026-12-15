# Credential Expiration

**Credential expiration** is the process by which a credential loses validity after a point in time, duration, or condition defined by system protocols and policies. Expiration bounds how long a password, certificate, API key, recovery code, refresh token, or authentication method is permitted for use. Its goal is to limit the window during which an exposed credential can be abused, eliminate obsolete credentials that are no longer appropriate, and force systems to re-evaluate control throughout the lifecycle.

Not every credential has a built-in expiration date. X.509 certificates carry validity timestamps; access tokens typically carry an expiration claim; recovery codes may be single-use. Passwords, passkeys, TOTP seeds, or API keys may persist until changed or revoked unless the system enforces a separate lifetime. Therefore, expiration design must account for credential type, revocability, risk level, distribution method, and renewability.

This lesson belongs to the **Credential lifecycle** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners need to distinguish expiration from rotation, renewal, revocation, and session timeout; design lifetimes by credential type; implement secure renewal; handle expired credentials in distributed systems; and avoid disrupting legitimate users or workloads.

Core takeaway: **expiration is a validity condition, not proof that a credential has never been compromised**. An unexpired certificate can already be compromised; a password well before its expiry date can already be stolen. Systems must support emergency revocation and risk-based response rather than relying solely on expiration schedules.

## 1. What Is Credential Expiration?

A credential is data or an artifact used to prove control during authentication or to request access. Credential expiration defines the timestamp or condition after which the system stops accepting that credential.

Examples:

- A client certificate is valid only within the window recorded in its `notBefore` and `notAfter` fields.
- An access token carries an `exp` claim; after that timestamp, resource servers must reject the token.
- A recovery code is single-use and may also carry an expiration time.
- An API key is issued to an integration for 90 days per internal policy.
- A password has no `expiresAt` field inside the password verifier itself, though the system may require a change per policy or upon detecting compromise.

Expiration must be enforced wherever the credential is used. Showing an expiration date in the UI or sending a reminder email does not by itself invalidate the credential.

### 1.1. Related Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Expiration** | Credential loses validity based on time or condition. | Certificate passes `notAfter`. |
| **Rotation** | Replacing an active credential with a new one via an overlap or cutover workflow. | Replacing an active API key with a new key. |
| **Renewal** | Extending or re-issuing a credential to continue use. | Issuing a new certificate before the old one expires. |
| **Revocation** | Invalidating a credential before or after expiry because it is no longer trusted. | Revoking a certificate after private key exposure. |
| **Suspension** | Temporarily halting credential acceptance during investigation or pending verification. | Temporarily locking an API key showing anomalous behavior. |
| **Session timeout** | Ending login state based on idle or absolute lifetime. | Web session expires after 30 minutes of inactivity. |
| **Re-authentication** | Requiring fresh authentication with a still-valid credential. | User re-authenticates with a passkey before a sensitive operation. |

These concepts can appear together without replacing one another. Rotation can issue a new credential before the old one expires; revocation can occur immediately when compromise is detected; session timeout does not necessarily revoke registered passwords or passkeys.

### 1.2. Expiration Does Not Mean Compromise

A credential expires because a policy or protocol caps its lifetime. Credential compromise is a separate security event. A credential can be:
- Expired without ever having been leaked.
- Unexpired yet already leaked and requiring immediate revocation.
- Rotated routinely even with no signs of anomaly.
- Disabled because the account owner left the organization or a workload ended.

Thus, systems need both automatic expiration and emergency revocation procedures.

## 2. Why Do Credentials Need Lifetimes?

Long-lived credentials expand the window during which an exposed secret or key can be abused. Old credentials can also remain tied to departed employees, retired integrations, lost devices, or outdated permissions.

Lifetimes and rotation help:
- Limit how long a copied credential remains usable.
- Weed out credentials lacking clear owners or purposes.
- Force re-evaluation of accounts, devices, algorithms, and permission scopes.
- Align with operational cycles, contracts, certificates, and workloads.
- Reduce the risk of old secrets persisting in backups, logs, or unmanaged hosts.

However, overly short lifetimes or frequent manual rotations can cause outages, drive users toward weak passwords, encourage storing secrets in insecure files, or incentivize bypassing controls. Lifetimes must reflect actual risk and safe replaceability.

### 2.1. Lifetimes Are Part of Risk Policy

No single number fits every credential. Policies should evaluate:
- What the credential can do and how broad its permissions are.
- Whether the credential is phishing-resistant or sender-constrained.
- Whether it is stored in a browser, device, HSM, vault, or config file.
- How quickly unauthorized usage can be detected.
- Whether immediate or near-immediate revocation exists.
- Whether re-issuance is automated, secure, and zero-downtime.
- Whether the credential belongs to a user, admin, service account, or workload.
- Protocol, contractual, regulatory, or trust-framework requirements.

A short-lived token with a narrow audience suits an API request; a workload certificate might warrant a longer cycle if renewal is automated and secure. Decisions must be documented in policy with an assigned owner.

## 3. Expiration by Credential Type

### 3.1. Passwords

Passwords do not intrinsically carry an expiration field. Expiration, if enforced, is applied by the verifier or account management system.

Modern policies should avoid forcing users to change passwords on a rigid schedule without evidence of compromise, as frequent mandatory changes often lead to predictable passwords, sequential variations, or insecure written notes. Require changes when:
- There is evidence the password leaked or appeared in compromised-credential lists.
- A phishing, malware, or data-breach incident affected the account.
- The user or admin requests a reset via a verified workflow.
- A bootstrap/temporary password has been used or expired.
- Organizational policy or applicable regulations mandate a specific cycle; in that case, manage impact and support secure changes.

Never treat "the password has not expired yet" as a reason to ignore risk signals. A password can be leaked immediately after a user changes it.

### 3.2. Passkeys and Security Keys

Passkeys/WebAuthn credentials generally do not embed a fixed cryptographic expiration date. A credential continues working until the RP deletes or disables the credential record, the account closes, the authenticator is revoked, or policy requires re-enrollment.

Policies may cover:
- Reviewing credentials unused for extended periods.
- Removing passkeys bound to lost devices or devices no longer held by the user.
- Requiring re-enrollment when changing RPs, shifting trust, or following an incident.
- Revoking credentials when accounts are disabled or personnel leave.
- Checking `last-used` metadata without treating inactivity as proof of compromise.

Never delete a passkey solely due to an arbitrary age threshold if doing so removes the user's only login method. Verified backups or recovery paths must exist before removing credentials.

### 3.3. TOTP and Authenticator Seeds

TOTP codes have very short lifetimes per time step; that is **OTP code expiration**, distinct from the lifetime of the secret seed provisioned into the authenticator. The seed typically persists until rotated, reset, or revoked.

If a seed is exposed, revoke the old seed and enroll a new seed via a verified workflow. Do not merely wait for the current code to expire, because an attacker can keep generating new codes from the copied seed.

### 3.4. Recovery Codes

Recovery codes are typically designed for single use. Once successfully used, a code must be marked consumed and cannot be reused. Issuing a new batch of recovery codes can invalidate the entire prior batch.

Systems may assign an expiration date to a code batch, and should:
- Display codes only once at generation time.
- Store appropriate verifiers/hashes rather than plaintext.
- Never write codes to logs, emails, or tickets.
- Mark codes used atomically so concurrent requests cannot reuse the same code.
- Re-issue through a verified workflow while revoking the old batch.

### 3.5. X.509 Certificates

Certificates carry explicit validity via `notBefore` and `notAfter`. Clients and servers must check that the certificate falls within its valid interval while verifying the chain, trust anchor, matching subject/names, key usage, extended key usage, and profile requirements.

An unexpired certificate does not guarantee the private key remains safe. If the private key leaks, the certificate must be revoked or trust removed per CA procedure; do not wait for `notAfter`.

Certificate renewal generally produces a new certificate, either with the same public key or a new key pair per policy. For workloads and service identities, automate issuance/renewal, monitor expiration dates, and alert well in advance.

### 3.6. SSH Keys, API Keys, and Client Secrets

SSH keys and API keys do not self-expire if the system stores only a public key or secret hash. Expiration must be enforced by inventory/policy and the verifying system.

Every key needs:
- An owner and purpose.
- Authorized client/service or account.
- Scope, resource, and environment.
- Creation date, expiration date, and last-used timestamp.
- Status (`active`, `pending rotation`, `revoked`, or `expired`).
- Renewal, overlap, and revocation workflows.

API keys should have high entropy, display the secret once, and store a server-side verifier/hash. Never send new secrets via tickets or email. Client secrets belong in a secret manager and must never be embedded in source code.

### 3.7. Access Tokens and Refresh Tokens

Access tokens are typically short-lived; resource servers check `exp` along with signature, issuer, audience, scope, and other constraints. Access token expiration does not mean the refresh token has also expired.

Refresh tokens may have:
- Absolute lifetime: maximum point in time the token family may be used.
- Idle lifetime: expires if unused for a specified duration.
- Rotation: each refresh issues a new token and invalidates the old one.
- Reuse detection: detects attempts to reuse an already-consumed token.
- Revocation: invalidates the token or family upon logout, compromise, or grant revocation.

Do not confuse token expiration with password/passkey expiration. Tokens represent delegated access issued within a flow; they require distinct policies for audience, scope, lifetime, sender constraint, and revocation.

## 4. Determining Appropriate Lifetimes

Lifetimes should follow the threat model and credential properties. Use the matrix below as a starting point, then tune to your environment:

| Credential | Common Expiration Mechanism | Key Considerations |
| --- | --- | --- |
| Password | No mandatory periodic expiry; reset on compromise or justified policy. | Prioritize password screening, MFA/passkeys, and safe resets. |
| Passkey | Typically no fixed cryptographic expiry; revoke/re-enroll per lifecycle. | Track device, account status, and last-used; avoid arbitrary bulk deletions. |
| TOTP seed | Persists until revoked/rotated; OTP codes expire per time step. | Seed compromise requires reset, not waiting for code expiry. |
| Recovery code | Single-use; optional TTL on the batch. | Atomic consumption; issuing a new batch revokes the old batch. |
| X.509 certificate | `notBefore`/`notAfter` per CA/profile. | Auto-renew, chain validation, and revocation on compromise. |
| SSH/API key | Lifetime enforced by inventory/policy. | Explicit owner, scope, rotation, and revocation. |
| Access token | `exp` claim or introspection policy. | Short lifetime aligned with audience and risk. |
| Refresh token | Idle/absolute lifetime, rotation, and revocation. | Reuse detection and binding to client/grant. |

Do not apply identical lifetimes to every account. Administrators, production workloads, and high-privilege credentials generally need narrower scopes, stronger monitoring, automated rotation, and fast revocation.

### 4.1. Time-Based vs. Event-Based Invalidation

Two categories of conditions apply:
- **Time-based expiration:** the credential loses validity at a timestamp or after a duration.
- **Event-based invalidation:** the credential loses validity upon events such as account disablement, employee departure, private key compromise, lost device, role revocation, or grant revocation.

A credential can still be within its time window yet require immediate invalidation due to an event. Policies must support both.

### 4.2. Idle Expiration vs. Absolute Expiration

Idle expiration depends on periods of non-use; absolute expiration depends on time elapsed since issuance. Relying solely on idle expiration allows a credential to stay alive forever if an attacker uses it occasionally. Relying solely on absolute expiration can disrupt long-running workloads unless automated renewal is in place.

For refresh tokens, combining idle and absolute lifetimes caps both abandoned credentials and long-running sessions. For long-lived API keys, inactivity can trigger review or disablement after notice, while accounting for infrequent batch schedules and owner confirmation before revocation.

## 5. Safe Renewal and Rotation

Renewal should begin far enough before expiration to handle failures, distribute the new credential, and migrate all consumers. Never wait until the last minute to make manual production changes.

### 5.1. Reference Renewal Workflow

1. Identify credentials nearing expiration from a trusted inventory.
2. Verify the owner, account/service, scope, status, and purpose remain valid.
3. Confirm the actor or workload is authorized to request renewal.
4. Generate the new credential through the standard flow; generate a new key pair when policy requires.
5. Verify proof of possession, certificate chain, or credential registration response.
6. Deliver the new credential over a secure channel to the right consumers.
7. Run operational checks using the new credential.
8. Activate the new credential and start a bounded overlap window if needed.
9. Confirm all consumers have migrated to the new credential.
10. Revoke the old credential, update the inventory, and audit the outcome.

Renewal must never silently extend a credential marked compromised. Upon signs of compromise, execute incident response and key replacement rather than extending lifetimes.

### 5.2. Bounded Overlap

In some systems, old and new credentials must both work during migration. For example, a new API key is deployed across multiple instances before the old key is revoked.

Overlap requires:
- Explicit start and end timestamps.
- Scoping to the exact client, permissions, and environment.
- Monitoring usage of the old credential to spot un-migrated consumers.
- No automatic extension when migration fails.
- Immediate revocation if the old credential is compromised.

When overlap is unnecessary, activate the new credential only after all checks pass and revoke the old credential in a controlled transaction/sequence.

### 5.3. Never Rotate by Sending Secrets Over Insecure Channels

Never put passwords, private keys, API secrets, TOTP seeds, or recovery codes in emails, chats, issue trackers, or logs. Use secret managers, HSMs, secure enrollment ceremonies, or protected provisioning channels. Restrict read permissions and log who accessed secret metadata.

## 6. Certificate Renewal and Key Management

Expired certificates are a leading cause of outages because TLS handshakes, mutual TLS, or client authentication can fail immediately once a certificate passes `notAfter`.

### 6.1. Tracking Certificate Inventory

An inventory should record:
- Certificate fingerprint/serial number.
- Subject, SANs, and issuer.
- Key usage and extended key usage.
- `notBefore`/`notAfter`.
- Owner, service, environment, and dependencies.
- CA/trust anchor and chain.
- Revocation status.
- Renewal method, automation owner, and last check timestamp.

Do not track only load-balancer certificates. Certificates may reside in ingress controllers, service meshes, database clients, devices, mobile apps, signing services, or uninventoried workloads.

### 6.2. Automating Renewal

For certificates eligible for automated re-issuance, use ACME, SPIFFE/SPIRE, or PKI automation aligned with your architecture and trust model. Automation must verify identity and issuance authorization; never issue a certificate merely because a process can reach an endpoint.

Monitor:
- Renewal attempts and outcomes.
- Remaining time before expiration.
- Whether the new certificate is installed on all instances.
- Whether services reloaded/restarted to pick up the new certificate.
- Post-deployment chain and hostname validation.
- Timely revocation/removal of the old certificate.

### 6.3. Revocation and Certificate Status

CRL and OCSP are common mechanisms for publishing certificate revocation status; how clients behave when status queries fail depends on profile and policy. Some environments use short-lived certificates and trust update workflows to reduce reliance on online revocation checks.

Systems must explicitly specify:
- Whether clients check CRL/OCSP.
- How long status is cached.
- Behavior when responders are unavailable.
- Whether compromised certificates require an emergency internal denylist.
- Blast radius if a trust anchor or intermediate CA is revoked.

Both expired and revoked certificates must be rejected, though their causes and handling workflows differ.

## 7. Expiration in Token and Session Systems

Credential expiration is frequently confused with session timeout. A single login may produce a session cookie, an access token, and a refresh token; each has its own lifetime and revocation mechanism.

### 7.1. Access Token Expiration

Resource servers must enforce access token lifetimes per profile. For JWTs, verify signature, issuer, audience, `exp`, and required claims. When a token expires, the client must obtain a new one through an authorized flow; never extend `exp` unilaterally or accept expired tokens to avoid UX friction.

Short-lived access tokens bound how long a stolen token can be used. However, if the refresh token stays active, attackers can mint new tokens. Protect refresh tokens with rotation/reuse detection and grant/session revocation.

### 7.2. Refresh Token Expiration

Refresh tokens should have explicit lifetimes and states. Options include:
- Absolute expiration from issuance or initial authentication.
- Idle expiration from last valid use.
- Rotation on every refresh.
- Reuse detection and family revocation when an old token is replayed.
- Revocation upon logout, account disablement, password/MFA reset per policy, or grant revocation.

Not every password change must revoke all tokens in every system; semantics must match the threat model and policy. For account compromise, revoking related sessions/tokens is normally part of containment.

### 7.3. Session Expiration

Sessions can have idle and absolute timeouts. Upon expiration, the server must stop accepting the session ID; deleting the browser cookie is supplemental cleanup. Session timeout does not revoke passwords, passkeys, or certificates.

Sensitive operations may require authentication freshness even if the session has not expired. An active session does not prove the initial authentication is recent enough for every action.

## 8. Time Checks and Clock Skew

Expiration depends on time. If servers, clients, CAs, resource servers, and containers have drifted clocks, credentials may be rejected prematurely or accepted too long.

Practices:
- Store and audit timestamps in UTC.
- Synchronize clocks using a managed time source.
- Use trusted server clocks for credential validation; never trust client-asserted time.
- Apply a small, justified, profile-consistent clock-skew allowance.
- Never add arbitrary long grace periods that keep expired credentials accepted.
- Monitor clock drift and alert when thresholds are exceeded.
- Test time boundaries, timezones, leap seconds, and timestamp formats using standard libraries.

For X.509, check the full validity window including `notBefore` and `notAfter`. For JWTs, enforce `exp` and `nbf` per specification with configured clock tolerance. Never skip expiry checks when a clock service malfunctions.

### 8.1. Controlled Grace Periods

A grace period can assist during migrations or clock incidents, but must be strictly defined:
- Which credential types qualify.
- Maximum duration and justification.
- Which resources/actions remain blocked.
- Whether step-up or fallback credentials are required.
- Who approves it and when it ends.
- Which audits and alerts are emitted.

Never use a grace period to keep a compromised certificate or API key alive. Upon key compromise, revoke/deny immediately per incident policy.

## 9. Behavior When a Credential Expires

When a credential expires, the system must reject it at the verification point and return a safely actionable result.

### 9.1. Interactive Users

For user passwords, passkeys, MFA, or user certificates:
- Explain which credential/method needs updating without exposing internal details.
- Provide an official renewal or recovery flow.
- Verify using another still-trusted method.
- Never ask users to send old secrets via helpdesk.
- Never silently downgrade to a weaker method to reduce friction.
- Notify a verified channel when credentials are revoked or replaced.

Because passkeys do not naturally expire, UIs should not claim "passkey expired" merely for a policy review. Distinguish disabled/revoked credentials, required re-enrollment, and unsupported authenticators.

### 9.2. Workloads and Machine Identities

Workloads cannot open a browser for an operator to type a password. They need:
- Automated renewal before expiration.
- Authoritative identity bootstrapping.
- A secret manager, HSM, or workload identity provider.
- Short-lived credentials with automated re-issuance where suitable.
- Early monitoring and alerting.
- Overlap for safe rollout.
- Runbooks for issuer/CA/metadata service outages.

Never hardcode new secrets into pre-built images/containers. Prefer fetching credentials at runtime from a trusted identity provider.

### 9.3. Do Not Allow Unbounded Fallbacks

When a credential expires, the system must never silently accept the expired credential, disable expiry checks, or fall back to weak passwords without proofing. Fallbacks must be registered methods meeting required assurance, or an authoritative recovery workflow.

## 10. Notifications and Inventory

Expiring-soon reminders give users and owners time to renew. Notifications are operational aids, not the security mechanism enforcing expiration.

A helpful notification states:
- Which credential or service is expiring, using a non-sensitive reference.
- Affected owner and application/resource.
- Expiration timestamp with an explicit timezone.
- Required action and a link to the official portal.
- Renewal status and support contact.

Never send secrets or links permitting unverified credential replacement. Do not notify only a newly changed email if unverified; use trusted contact channels per policy.

### 10.1. Inventory as the Source of Truth

Every credential should be managed in an inventory or registry with an owner. Reference fields:
- Credential ID/reference and type.
- Subject/account/client/workload.
- Owner and verified contact.
- Scope, audience, environment, and resource.
- `created-at`, `not-before`, `expires-at`, `last-used-at`.
- Rotation/revocation status and version.
- Issuer/CA/key ID where applicable.
- Renewal automation and dependencies.
- Policy version, exceptions, and approvals.

Never store raw secrets in the inventory. For API keys or passwords, store verifiers/hashes only in dedicated verification stores; the inventory keeps metadata and secret-manager references.

### 10.2. Multi-Threshold Alerts

Alert at staggered milestones—such as 30 days, 7 days, and 24 hours before expiry—depending on credential cadence. For short-lived certificates or automated workloads, monitor percentage of remaining lifetime and alert on renewal failures.

Avoid alert fatigue that causes owners to ignore warnings. Group by service/owner and prioritize by impact.

## 11. Credential Expiration in Distributed Systems

A credential may be verified across multiple nodes, regions, or resource servers. If clocks and caches differ across nodes, expiration or revocation enforcement can diverge.

### 11.1. Consistent Enforcement

- Use consistent time sources and validation libraries.
- Clearly define the authority for issuance and credential status.
- Cache public keys/certificate status with bounded TTLs.
- Propagate denylist/revocation state via versioned events.
- Handle duplicate, delayed, and out-of-order events.
- Check status online for sensitive actions when rapid revocation is needed.
- Set a maximum propagation delay and monitor actual latency.

With self-contained JWTs, resource servers can verify signatures without querying the issuer on every request. This boosts availability yet makes instant revocation harder. Short-lived tokens, introspection, or state checks balance these requirements.

### 11.2. Expiration While Offline

Devices or workloads may operate offline. When unable to reach the issuer or revocation service:
- Do not extend expired credentials indefinitely.
- Use offline validity windows only when threat model and policy allow.
- Restrict resources/actions permitted while offline.
- Log events and revalidate once connectivity returns.
- Fail safely for privileged operations.

Offline grace must never override a known revocation event. If a device receives a credential compromise notice, prioritize containment per policy.

## 12. Threat Model for Credential Expiration

| Threat | How It Occurs | Impact | Controls |
| --- | --- | --- | --- |
| **Overly long-lived credentials** | Secret/key lacks owner or expiry policy. | Leaked credential can be abused long-term. | Inventory, owner, scope, review, and proper expiration/rotation. |
| **Expired credential accepted** | Node ignores `exp`/`notAfter` or clock is wrong. | Expired credential retains access. | Consistent validation, clock sync, boundary tests. |
| **Compromised credential unrevoked** | System waits for expiry despite exposure signs. | Attacker retains access. | Emergency revocation and incident response. |
| **Renewal outage** | Certificate/key expires before rollout finishes. | TLS/API/authentication stops working. | Auto-renewal, alerts, staging, and bounded overlap. |
| **Unsafe overlap** | Old credential kept active too long post-rotation. | Old secret stays an attack path. | Deadlines, usage monitoring, and automated revocation. |
| **Rotation race** | Consumer uses old key while issuer drops it. | Valid requests fail or validation diverges. | Versioning, staged rollout, and controlled overlap. |
| **Clock manipulation/drift** | Node clock wrong or client supplies fake time. | Tokens/certificates accepted at wrong times. | Trusted time source and server-side validation. |
| **Notification phishing** | Attacker sends fake "credential expiring" email. | User enters secret on spoofed site. | Official portal, signed notification policy, never request secrets. |
| **Inactivity misclassification** | Infrequently used batch key auto-revoked. | Production workload outage. | Owner review, workload history, and approved grace. |
| **Fallback downgrade** | Expiry triggers silent fallback to weak password/OTP. | Loss of assurance and opens attack paths. | Minimum assurance policy and recovery proofing. |
| **Inventory gap** | Unrecorded certificate/key. | Unexpected expiration or missing owner. | Discovery scans, registry reconciliation, and ownership. |

## 13. Practical Scenario: Production Certificate About to Expire

**Context:** An internal service uses mutual TLS with a client certificate that has 5 days of validity left. The certificate is installed across 40 instances in three regions. Operations generates a new certificate but updates only 35 instances. Several instances continue using the old certificate; once it expires, connections from them are rejected.

**Analysis:**

1. Issuing a new certificate does not mean rollout is complete.
2. Inventory must track individual instances/consumers, not just a single aggregate certificate record.
3. Letting the old certificate expire causes an outage; keeping it active indefinitely increases risk.
4. If the old certificate was compromised, long overlap is unacceptable.
5. Verify chain, SAN, EKU, trust stores, and confirm services reloaded the new certificate.

**Redesign:**

- Start renewal early enough and create a per-instance rollout tracking job.
- Validate the new certificate via test handshakes and policy checks.
- Distribute via secret/certificate manager; never email private keys.
- Track instances that installed, reloaded, and connected successfully.
- Maintain overlap only up to the approved deadline.
- Once all consumers confirm migration, revoke or remove the old certificate per policy.
- Alert if any instance still uses the old certificate close to expiry.
- If the old private key is compromised, switch to emergency incident rotation without waiting for normal overlap.

**Question:** If 5 instances cannot be updated before expiry, should we automatically extend the old certificate? No. Evaluate the cause, risk level, and rollback/containment options. Extension or grace may only happen if CA/policy permits, no compromise is indicated, and explicit approval is granted; otherwise, update the consumers or switch to a tested fallback.

## 14. Credential Expiration Design Checklist

- [ ] Inventory all credentials, owners, subjects, clients/workloads, scopes, and resources.
- [ ] Distinguish expiration, rotation, renewal, revocation, suspension, and session timeout.
- [ ] Identify which credentials carry protocol-level expiry and which need explicit policies.
- [ ] Set lifetimes by threat model, privilege, revocability, and renewal cost.
- [ ] Do not force mechanical periodic password changes without cause; reset on compromise per policy.
- [ ] Distinguish OTP code lifetime from TOTP seed lifecycle.
- [ ] Manage passkeys/security keys by account status, device, and revocation; never assume every passkey expires.
- [ ] Use atomic single-use consumption for recovery codes and revoke old batches on re-issuance.
- [ ] Validate certificate validity, chain, SAN, key usage, EKU, and revocation status.
- [ ] Manage API/SSH keys with owners, scopes, expiry metadata, rotation, and secret managers.
- [ ] Set distinct access/refresh token lifetimes; support rotation, reuse detection, and revocation.
- [ ] Automate renewal before expiry; test new credentials before shifting traffic.
- [ ] Permit only bounded overlap, track consumers, and revoke old keys on deadline.
- [ ] Use UTC, trusted time sources, and small justified clock-skew allowances.
- [ ] Never accept expired or compromised credentials via arbitrary grace periods.
- [ ] Define fail-open/fail-closed and offline behavior based on resource sensitivity.
- [ ] Monitor inventory, last-used, renewal outcomes, propagation, and owner acknowledgements.
- [ ] Send notifications over trusted channels; never ask users to submit secrets.
- [ ] Maintain emergency revocation/rotation runbooks and downstream session/token checks.
- [ ] Test expiry boundaries, clock drift, node caches, partial rollouts, races, and renewal outages.

## 15. Self-Check Questions

**1. What is credential expiration?**  
It is the timestamp or condition after which a system stops accepting a credential per protocol or policy.

**2. How does expiration differ from revocation?**  
Expiration occurs automatically by lifetime/condition; revocation proactively invalidates a credential before or after expiry because it is no longer trusted.

**3. Must passwords always expire periodically?**  
Not in every system. Avoid mechanical periodic changes when there is no sign of compromise; require resets on evidence of exposure or justified policy.

**4. Do passkeys have a fixed expiration date?**  
Typically there is no fixed cryptographic expiry. RPs manage credential state and can revoke, disable, or require re-enrollment per lifecycle.

**5. Does TOTP code expiration expire the TOTP seed?**  
No. OTP codes expire per time step; the seed can still generate new codes until rotated or revoked.

**6. Is an unexpired certificate guaranteed safe?**  
No. The private key may already be compromised; the certificate must be revoked or trust removed immediately when justified.

**7. Why is overlap needed during rotation?**  
So consumers can migrate to the new credential without downtime. Overlap must have explicit time bounds, scope, and revocation criteria.

**8. Does access token expiration expire the refresh token?**  
No. The two tokens have independent lifetimes and policies. A refresh token can continue obtaining new access tokens until its idle/absolute expiry or revocation.

**9. Why does clock synchronization matter?**  
Because `notBefore`, `notAfter`, and `exp` checks depend on time. Clock drift can cause false rejections or accepting out-of-window credentials.

**10. When a credential is discovered leaked, should we wait until its expiration date?**  
No. Execute emergency revocation/rotation, evaluate related sessions/tokens/grants, and run incident response according to blast radius.

**Key Takeaway:** Credential expiration limits how long a credential stays accepted, yet does not replace rotation, revocation, or compromise monitoring. Set lifetimes by credential type and risk, automate renewal, enforce consistent time checks, govern bounded overlap, and revoke immediately once a credential is no longer trustworthy. A sound lifecycle protects both accounts and service continuity.
