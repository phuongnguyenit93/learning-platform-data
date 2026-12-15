# Credential Suspension — Controlled Temporary Halting of Credentials

## 1. What Is Credential Suspension?

**Credential suspension** is the action of temporarily preventing a credential from being used to authenticate or prove access, while retaining the record and administrative metadata needed for investigation, recovery, or reactivation if eligible. A credential may be a password, passkey, security key, TOTP secret, client certificate, API key, or device key.

For example, an employee reports losing a phone containing a passkey and a TOTP app. The system marks the credentials bound to that device as suspended so they are rejected for new logins. The records remain intact for investigation and audit correlation. If the device is recovered and the organization verifies there are no signs of compromise, policy may allow restoration; if there is suspicion that the private key or secret was copied, the credential must be revoked and replaced.

Within the **Credential lifecycle** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, suspension connects to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners need to understand how to pause a single credential without confusing it with locking an entire account, permanently revoking a credential, or merely hiding a device in the UI—while modeling trust boundaries, replay prevention, phishing resistance, and login abuse.

**A suspended credential must not be accepted for new authentication.** Retaining the record does not mean the credential remains valid. Verifiers must check authoritative server-side state and reject suspended credentials, even when the signature or password is cryptographically or literally valid.

## 2. Distinguishing Suspend, Revoke, Expire, Disable, and Delete

Credential lifecycle operations have different effects:

| State / Action | Meaning | Recoverable? |
| --- | --- | --- |
| **Active** | Credential is permitted for use per policy. | Not applicable. |
| **Suspended** | Temporarily disallowed; record retained for review or restoration. | Possibly, after verification and if policy allows. |
| **Revoked** | Credential is invalidated and no longer trusted. | Typically no; requires enrolling a new credential. |
| **Expired** | Credential has passed its valid lifetime. | Typically requires renewal or re-issuance per policy. |
| **Disabled** | Generic operational state; semantics depend on the system. | Possibly, but must be explicitly defined. |
| **Deleted** | Record or material purged per retention policy. | Typically unrecoverable; may destroy forensic evidence. |
| **Replaced** | Old credential has been superseded by a new one. | Old credential should never reactivate automatically. |

**Suspension is temporary; revocation represents a loss of trust.** If a private key leaks, a TOTP secret is copied, or an API key appears in a public repository, briefly suspending and then resuming that same credential would restore a compromised secret to valid status. Once there is evidence of compromise, revoke and replace it.

The term "disable" is often used inconsistently. APIs, databases, and audit designs must explicitly define whether disable equates to suspended or revoked, who may perform it, and what restoration requires.

## 3. When Is Credential Suspension Needed?

Common scenarios requiring suspension:

| Scenario | Credentials Possibly Suspended | Purpose |
| --- | --- | --- |
| User reports a lost device | Passkey, security key, TOTP, or device key bound to the device | Block usage while verifying whether the device was compromised. |
| Anomalous login detected | The credential just used or related credentials | Place on hold for investigation and require another factor. |
| Employee on extended leave | Internal access credentials per policy | Pause access during prolonged absence. |
| Corporate device fails posture checks | Device certificate or device-bound key | Prevent non-compliant devices from authenticating. |
| System change or maintenance | Specific client certificate or API key | Pause an integration during cutover. |
| Suspected secret sharing | API key, password credential, or TOTP secret | Stop continued use while assessing exposure scope. |
| Internal control workflow | Privileged credentials | Hold until approval or review completes. |

Not every situation calls for suspension. If credential compromise is confirmed, revocation is more appropriate. If there is merely a service outage, do not mark user credentials as compromised. Distinguish authentication outages, credential risk, and infrastructure failures.

## 4. Credential Suspension vs. Account Suspension

Suspending a credential affects only one authentication method or specific binding. Suspending an account affects access to the account as a whole.

For instance, a user has two passkeys, a TOTP authenticator, and a password:

- Suspending the passkey on a lost phone: that key can no longer be used; backup passkeys and other methods may still work per policy.
- Suspending all MFA: the user may still have a password, yet fails policies requiring MFA.
- Suspending the account: all credentials for that account are rejected or restricted per account policy.

| Scope | Affected Target | Example |
| --- | --- | --- |
| Credential-level | One credential ID, secret, or key binding | A specific passkey. |
| Authenticator/device-level | One device or group of device-bound credentials | Lost phone holding TOTP and push key. |
| Account-level | Entire account | Suspended employee access. |
| Client/integration-level | One application or workload | Paused API client certificate. |
| Tenant-level | An organization or administrative domain | Halting all tenant integrations during investigation. |

Do not assume suspending a passkey locks the account. Conversely, do not allow another credential to continue granting access if policy requires account-level suspension. Every request must evaluate credential state, account state, tenant state, and authorization policy.

## 5. Trust Boundary Model

Suspension must be enforced at the authoritative verifier or credential management service:

~~~mermaid
flowchart LR
    U["User / Admin / Risk engine"]
    C["Client / authenticator"]
    M["Credential management service"]
    R[("Credential registry<br/>status + version")]
    V["Authentication verifier"]
    S[("Session / token service")]
    A[("Audit / notification")]
    U -->|"Suspend request"| M
    C -->|"Login proof"| V
    M <--> R
    V -->|"Query authoritative status"| R
    V -->|"Authenticate only if active"| S
    M --> A
    V --> A
~~~

Clients may report a lost device or submit a suspend request, but the server decides the final state. Risk engines or administrators may initiate suspension within their granted permissions. Verifiers must read credential status from the authoritative source or a cache with proper invalidation.

Never trust client-supplied flags like `credential_active=true`. Never simply hide a credential from the UI while letting verifiers accept it. When multiple services verify the same credential, synchronize state and define behavior when the registry is unreachable.

## 6. Credential State Lifecycle

A reference state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Provision / enrollment
    Pending --> Active: Verify and activate
    Pending --> Expired: Expired
    Active --> Suspended: Suspend
    Suspended --> Active: Approved resume
    Suspended --> Revoked: Confirmed compromise / replacement
    Active --> Revoked: Direct revocation
    Active --> Expired: Expired
    Expired --> Revoked: Close lifecycle
    Active --> Replaced: New credential superseded
    Suspended --> Replaced: New credential superseded
    Revoked --> [*]
    Replaced --> [*]
~~~

States must have unambiguous semantics:

- **Pending:** enrolling or provisioning; cannot be used for login.
- **Active:** verifiers may accept if other conditions pass.
- **Suspended:** verifiers reject; state may be reviewed for resumption.
- **Revoked:** verifiers reject permanently; cannot be resumed.
- **Expired:** past validity period; requires issuance/renewal per policy.
- **Replaced:** old credential has been superseded; does not return to active.

Some systems omit a separate `Replaced` state and instead record `revoked` with a replacement reference. What matters is preventing any implicit transition from revoked/expired back to active.

### State Invariants

- Every credential has a unique ID and belongs to a defined principal/tenant.
- Only policy-permitted transitions may commit.
- Verifiers reject any credential not in the `active` state.
- Resumption applies only to `suspended` credentials and requires appropriate evidence/approval.
- `Revoked`/`replaced` credentials cannot be resumed.
- Every transition records actor, reason, timestamp, and correlation ID.
- Status caches must be invalidated or have bounded staleness based on risk.

## 7. Who Is Authorized to Suspend and Resume?

Credential modification permissions must be segregated:

| Actor | Permitted Actions | Controls |
| --- | --- | --- |
| Account owner | Report loss and request suspension of own credential | Authenticated trusted session or valid recovery channel; request processed promptly per policy. |
| Risk engine | Auto-suspend when risk thresholds trigger | Versioned rules, auditing, false-positive limits, and review process. |
| Helpdesk | Initiate or execute delegated actions | Independent verification, least privilege, dual control for sensitive changes. |
| Security administrator | Suspend/revoke during incidents | Approval, mandatory reason, and immutable audit trail. |
| System operator | Operate service/registry | No implicit permission to impersonate users or read secrets. |
| Service owner | Manage credentials for scoped integrations | Restricted to assigned tenant/client with controls. |

Resumption is typically riskier than suspension because it reopens an authentication path. Do not allow the same weak support request to both suspend and resume a credential without extra verification. For privileged accounts or credentials suspected of compromise, require independent approval or fresh credential enrollment.

## 8. Suspending and Resuming Cryptographic Proof Credentials

For passkeys/WebAuthn, the private key lives on the authenticator while the server holds the public key and credential ID. The server suspends the credential by updating its status in the credential registry; the authenticator still retains the private key, yet the verifier rejects assertions from that credential.

For client certificates, suspension must be reflected in PKI/credential registry state and the verification mechanism used by relying services. CRL/OCSP or a status service can communicate revocation status; custom "suspended" semantics may require an additional registry/policy check. Do not assume all verifiers interpret a "suspended" status identically.

For TOTP, the server stops verifying codes against the suspended secret binding. The secret may remain in protected storage, yet codes are rejected. If secret copying is suspected, revoke and provision a new secret instead of resuming.

For API keys, the server rejects the specific key ID at the gateway/resource server. If the key leaked, rotate and revoke the old key while keeping metadata records for investigation.

## 9. Suspending Passkeys and Security Keys

A passkey typically stores a credential ID, public key, and metadata such as user handle, RP ID, registration timestamp, authenticator properties, and state. To suspend:

1. Identify the exact credential ID belonging to the principal and tenant.
2. Verify requester authorization or risk/admin justification.
3. Transition the credential state to suspended in an atomic transaction.
4. Refresh caches/revocation views across all relevant verifiers.
5. Cancel pending login challenges or transactions using that credential if policy requires.
6. Evaluate sessions/tokens created using that credential.
7. Send a secure notification to the account owner.

### Resuming Passkeys

Resume only when evidence shows the device/credential remains under the account owner's control with no sign of private key exposure. Require verification via another passkey, identity proofing, or approved helpdesk recovery.

If the device was lost outside controlled environments or private key copying is suspected, do not resume merely because the user found the device. Revoke the old credential and enroll a new passkey with a fresh challenge.

### Synced Credentials

Passkeys can sync across devices through provider ecosystems. Therefore, "losing one device" does not necessarily mean the private key exists only on that device. Policies must understand passkey types, sync states, and acceptable assurance levels; never assume revoking one device record invalidates all synced copies of a credential.

## 10. Suspending Passwords and TOTP

### Password Credentials

A password is usually an account-level credential rather than device-bound. Suspending a password can mean:

- Temporarily disallowing password authentication while still allowing passkeys or federation.
- Forcing a password reset before reusing password login.
- Pausing password login during a credential-stuffing or compromise investigation.

Do not delete the password hash just to suspend it. The server can store a separate password credential state and reject the password verifier when not active. If the password leaked, reset/revoke per policy, check for reuse, and revoke associated sessions.

### TOTP Authenticators

A TOTP binding ties a secret to an account and optionally a device label. When suspended, verifiers reject codes for that binding, even valid ones. If the secret leaked, resuming will not eliminate the risk; revoke the binding and enroll a new secret.

TOTP requires replay protection per policy. A valid code already consumed must not be accepted again within the same time step if replay protection is enabled. Suspend/resume must not reset replay tracking in a way that lets old codes be reused.

## 11. Suspending Certificates and API Keys

### Client Certificates

Certificates have validity windows and PKI status. Distinguish:

- **Suspended in internal registry:** the organization temporarily rejects the certificate even before CA revocation.
- **Revoked at CA:** the certificate is no longer trusted under PKI mechanisms and relying parties must check status.
- **Expired:** past `NotAfter`; rejected.
- **Renewed/replaced:** a new certificate is issued; handle the old certificate per policy.

When using CRL/OCSP, account for caching, freshness, responder availability, and verifier fail-open/fail-closed behavior. For high-risk systems, do not accept certificates simply because status responses are unavailable when policy mandates revocation checking. Design availability and caching so checks are not weakened.

### API Keys and Workload Credentials

API keys are typically bearer secrets. When suspending:

- Mark the key ID suspended in the authoritative registry/gateway.
- Reject new requests using that key.
- Check whether other integrations share the same key.
- Identify sessions, jobs, or tokens derived from that key.
- If the key leaked, generate a new key, update consumers, and revoke the old key.
- Never display the full secret in consoles or logs.

Do not share one API key across multiple applications or environments if independent suspension/revocation is required. Scope credentials per workload to limit the blast radius.

## 12. How Does Suspension Affect Sessions and Tokens?

This is easily overlooked. Suspending a credential blocks future authentication with that credential, yet does not automatically invalidate previously issued sessions or tokens.

| Asset | Impact When Credential Is Suspended |
| --- | --- |
| Credential | Verifiers reject new usage based on suspended state. |
| Pending authentication challenge | May need cancellation if created for the suspended credential. |
| RP/IdP session | Policy must decide whether to keep, restrict, or revoke. |
| Access token | May remain valid until `exp` if resource servers validate only self-contained tokens. |
| Refresh token | May keep minting new access tokens unless the grant/token family is revoked. |
| API key-derived session | Sessions, jobs, or tokens created from that key must be identified. |
| Federation session | May remain active at an IdP or RP independently of the specific credential. |

### Linking Credentials to Authentication Events

For precise revocation, systems should record the credential ID or authentication event reference that created a session/token. When a credential is suspended for suspected compromise, policy may:

- Revoke sessions created after the suspected compromise timestamp.
- Revoke all sessions whose authentication event used that credential.
- Revoke associated refresh-token families.
- Require step-up using another credential for remaining sessions.
- Retain only sessions backed by independent proof and low risk.

It is not always necessary to revoke every session when a credential becomes unusable—for instance, a security key battery dies with no sign of compromise. However, if theft is suspected, prioritize stopping attackers from reusing existing sessions/tokens.

## 13. Caching and Propagating Suspension State

A credential may be checked by multiple verifiers, API gateways, IdP nodes, or resource servers. If one node serves a stale cached `active` state after suspension, attackers can still authenticate through that node.

Options:

- Query credential status directly from the credential registry for high-risk transactions.
- Use short-TTL caches paired with invalidation events.
- Use credential versions or account security epochs to detect stale states.
- Push revocation/suspension events to verifiers and gateways.
- Fail closed for sensitive operations when status cannot be verified.
- Cap the maximum time a verifier may rely on stale state.

No single caching strategy fits every system. Measure propagation latency and explicitly define how long a credential might still be accepted after suspension. This is part of the security SLA.

## 14. Atomicity and Concurrency Handling

Suspension can race against an in-flight login or token exchange. If a verifier checks `active` and the credential is suspended before the session commits, the system must define which request may finish.

Mitigations:

- Recheck credential status close to session/token commit time.
- Use versions or security epochs; store the verified version in the session.
- Update transaction state and credential state consistently.
- Cancel pending challenges on transition to suspended/revoked.
- Use idempotency keys for suspend/resume commands so retries do not create divergent states.
- Define ordering between suspension, authentication success, and token issuance.

For confirmed compromised credentials, enforce the rule: any authentication transaction not yet committed at suspension time must be rejected. Previously completed requests are handled per session/token revocation policy.

## 15. Conditional Credential Resumption

Resuming transitions a credential from `suspended` back to `active`. Because this reopens an authentication path, verify:

1. The credential still belongs to the right principal/tenant and is not revoked, expired, or replaced.
2. The suspension reason has been resolved.
3. No incident evidence indicates secret/private key exposure.
4. The requester is authorized to resume; high-risk cases require independent verification or dual control.
5. Credential material and metadata remain policy-compliant.
6. Caches/verifiers receive the updated status before the credential is used.
7. Old sessions/tokens are evaluated separately; resumption does not restore revoked sessions.
8. Audit the action and notify the account owner.

If there is any doubt about secrecy or control, revoke and enroll a new credential. Never let users self-resume a credential suspended by a security administrator for compromise without a review process.

## 16. Impact on MFA and Assurance

When a factor is suspended, overall assurance may drop:

- If policy requires a passkey, the account cannot fall back to weaker TOTP unless explicitly allowed by policy mapping.
- If one of two required MFA factors is suspended, login fails MFA requirements.
- If the account has multiple independent authenticators, suspending one does not necessarily invalidate all MFA.
- If the credential was used to step up for a pending action, the application must re-evaluate context and may require another method.

Never silently downgrade to SMS/email or password-only authentication because an authenticator was suspended. Policy must define fallback methods meeting the assurance floor. If none exist, require recovery or defer sensitive actions.

## 17. Attacks and Operational Failures Related to Suspension

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Credential state spoofing** | Client submits an active flag or bypasses registry. | Verifiers query authoritative state; distrust client metadata. |
| **Delayed propagation** | A node caches active state after suspension. | Invalidation, TTLs, versioning, and propagation latency measurement. |
| **Unauthorized suspension** | Attacker suspends victim's credentials to disrupt access. | Actor verification, rate limits, auditing, notifications, and risk-based approval. |
| **Unauthorized resume** | Attacker resumes a credential suspected compromised. | Step-up/dual control, reason resolution, and blocking resume on revoked credentials. |
| **Account lockout DoS** | Suspending many credentials via an abused endpoint. | Throttling, authorization, and abuse detection. |
| **Session persistence** | Credential suspended while old sessions/tokens remain active. | Credential-to-session mapping and revocation policies. |
| **Token persistence** | Refresh tokens keep minting access tokens. | Revoke token family/grant or check security epoch. |
| **Race condition** | Login commits concurrently with suspension. | Atomic state transitions and pre-commit rechecks. |
| **False positives** | Risk engine erroneously suspends a valid credential. | Review workflow, controlled recovery/resumption, and false-positive tracking. |
| **Secret compromise treated as temporary** | Key leaked but only suspended and resumed. | Revoke and rotate whenever compromise evidence exists. |
| **PKI status gap** | Relying party skips CRL/OCSP checks or uses stale data. | Revocation checking, freshness policies, and governed caches. |
| **Audit tampering** | Actor deletes or alters suspend/resume history. | Append-only audits, RBAC, and integrity monitoring. |

## 18. Pseudocode: Safe Credential Suspension

The pseudocode below illustrates conceptual logic; it does not replace tested database, PKI, or credential verifier implementations:

~~~text
suspendCredential(actor, credentialId, reason, requestContext):
    credential = loadCredential(credentialId)
    require credential exists
    require actorCanSuspend(actor, credential, reason)
    require reason is allowlistedAndRecorded

    result = atomically:
        current = reloadCredentialForUpdate(credentialId)
        require current.status == "active"
        current.status = "suspended"
        current.statusVersion += 1
        current.suspendedAt = now
        current.suspendedBy = actor.id
        current.suspensionReason = reason
        save(current)
        cancelPendingChallengesForCredential(credentialId)
        appendAuditEvent(current, actor, requestContext)

    publishCredentialStatusChanged(credentialId, result.statusVersion)
    applyRelatedSessionAndTokenPolicy(credentialId, reason)
    notifyCredentialOwnerSafely(credentialId, reason)
    return suspended()

resumeCredential(actor, credentialId, evidence, approval):
    credential = loadCredential(credentialId)
    require credential.status == "suspended"
    require credential.notExpired
    require credential.notRevoked
    require credential.notReplaced
    require suspensionReasonResolved(credential)
    require evidenceMeetsResumePolicy(evidence, credential)
    require approvalPolicySatisfied(actor, approval, credential)

    atomically:
        reloadCredentialForUpdate(credentialId)
        require statusVersionUnchanged(credential)
        setStatus("active")
        incrementStatusVersion()
        appendAuditEvent()

    publishCredentialStatusChanged(credentialId, newStatusVersion)
    notifyCredentialOwnerSafely(credentialId, "credential_resumed")
    return resumed()
~~~

In production implementations:

- Enforce actor permissions and tenant boundaries server-side.
- Make `suspend` idempotent; repeated requests must not create conflicting states.
- Disallow resuming if the credential is revoked, expired, or replaced.
- Publish events with retries/outbox so verifiers receive updates; never report propagation complete before SLA confirmation.
- Enforce and audit session/token policies separately.
- Never write secrets, private keys, OTPs, or tokens into audit events.

## 19. Practical Scenario: Employee Reports Lost Security Key/Phone

An employee has two passkeys: one passkey on a phone and one USB security key. The user reports losing the phone during a business trip. The account still has the backup USB key.

### Decisions

| Component | Status | Action |
| --- | --- | --- |
| Phone passkey | Reported lost | Suspend immediately via verified self-service flow; assess compromise. |
| USB security key | Active, still in possession | Can be used to verify identity and continue signing in per policy. |
| TOTP on phone | Likely lost together | Suspend the device-bound binding. |
| Current session | Active on laptop | Evaluate whether to revoke or require step-up only. |
| Refresh tokens | Issued before phone loss | Revoke if device/token compromise is indicated. |
| Credential inventory | Needs updating | Reflect suspended status and guide replacement. |

### Workflow

1. The user reports the lost device via the security portal; the server validates appropriate session/recovery evidence.
2. The system suspends the phone's passkey and TOTP binding, increments the status version, and cancels pending challenges.
3. Verifiers receive the event; any new logins with those credentials are rejected.
4. The user authenticates with the backup USB key to review account activity.
5. The system evaluates sessions/tokens issued during the risk window.
6. If the device is confirmed lost with potential key exposure, revoke old credentials; the user enrolls a new passkey.
7. Send notifications and record audit events for suspension and revocation/replacement.

If the user finds the phone, do not resume automatically. Verify the device and risk; if unauthorized access is suspected, keep old credentials revoked and enroll new ones.

## 20. Testing Credential Suspension

| Scenario | Expected Result |
| --- | --- |
| Active credential suspended | Registry transitions to suspended and verifiers reject new authentications. |
| Login attempted with suspended credential | Rejected even if password/signature/OTP looks valid. |
| Client sends forged active state | Verifier ignores it; enforces authoritative state. |
| Unauthorized actor attempts suspension | Rejected and appropriate security event logged. |
| Duplicate suspend requests | Idempotent; no conflicting state or audit entries. |
| Resume requested on revoked credential | Rejected; new credential required. |
| Resume requested on expired/replaced credential | Rejected. |
| Resume lacking policy-required evidence/approval | Rejected. |
| Credential suspended while challenge is pending | Challenge cancelled or blocked from committing per policy. |
| Login commits concurrently with suspend | Outcome follows transaction/ordering policy; no unauthorized session after suspension. |
| Verifier node holds stale cache | Invalidation/versioning/TTL bounds the stale acceptance window. |
| Refresh token persists after suspension | Handled per credential-to-token policy; never assumed auto-invalidated. |
| Certificate suspended/revoked | Relying party checks status per PKI/internal registry policy. |
| Leaked API key | Key ID suspended/revoked and linked integrations/sessions checked. |
| False positive by risk engine | Controlled review/resume workflow and auditing exist. |
| Account suspended | All credentials handled per account-level policy, not just one factor. |
| Suspended credential still shown active in UI | Consistency bug caught; UI reads state from authoritative source. |

### Operational Tests

- Measure time from suspension commit until all verifiers reject the credential.
- Test cache invalidation when a node loses connectivity.
- Test event delivery retries and outbox consistency.
- Verify audit entries record actor, reason, timestamp, old/new status, and status version.
- Verify notifications contain no credential material.
- Confirm users can still use another authenticator when policy permits.
- Confirm recovery/resumption cannot reactivate a compromised credential.

## 21. Credential Suspension Design Checklist

- [ ] Distinguish suspended, revoked, expired, replaced, and deleted.
- [ ] Define scopes: credential-level, device-level, account-level, client-level, or tenant-level.
- [ ] Verifiers accept credentials only in the `active` state.
- [ ] State resides in an authoritative store; clients cannot self-declare active.
- [ ] Suspensions include actor, reason, timestamp, status version, and audit.
- [ ] Resumption requires resolved suspension reason and valid evidence/approval.
- [ ] Never resume revoked, expired, replaced, or secret/private-key-compromised credentials.
- [ ] Cancel pending challenges and handle concurrent logins/token exchanges.
- [ ] Define cache invalidation, propagation SLA, and behavior when the registry is unreachable.
- [ ] Evaluate related sessions, access tokens, refresh tokens, and workload credentials.
- [ ] Never silently downgrade MFA when one factor is suspended.
- [ ] Certificates have proper revocation checking/freshness policies.
- [ ] API keys are isolated by workload and scope to bound blast radius.
- [ ] Notify the account owner over an appropriate channel without exposing secrets.
- [ ] Maintain procedures for recovery, replacement, and compromise investigation.
- [ ] Test race conditions, replay, unauthorized suspend/resume, and stale caches.

## 22. Self-Check Questions

**Question 1.** How does credential suspension differ from revocation?

**Hint:** Suspension temporarily halts use and can be resumed once resolved; revocation signals the credential is no longer trusted and must be replaced.

**Question 2.** Why can't we suspend a passkey simply by hiding it from the UI?

**Hint:** Verifiers may still accept assertions. Status must be enforced server-side and propagated to all verifiers.

**Question 3.** If an API key leaks, should we suspend it and then resume that same key?

**Hint:** No. Exposed secrets must be revoked/rotated; resuming would make a leaked key valid again.

**Question 4.** Does suspending a passkey automatically revoke all sessions/tokens created from it?

**Hint:** No. Credentials, sessions, and tokens have independent lifecycles; mapping and revocation policies are needed.

**Question 5.** Why must resumption be controlled more tightly than a read-only display action?

**Hint:** Resuming reopens an authentication path and can grant access to whoever holds the credential.

**Question 6.** Why can credential status caches create vulnerabilities after suspension?

**Hint:** Verifiers reading stale `active` caches continue accepting the credential; invalidation, versioning, TTLs, and propagation SLAs are needed.

**Question 7.** When one MFA factor is suspended, can the application automatically switch to SMS?

**Hint:** Only if the assurance policy allows it. Never silently lower the phishing resistance of an action.

## 23. Key Takeaways

**Credential suspension is a temporary measure to halt a credential when limiting risk or awaiting verification, while preserving state and administrative history for follow-up.** Verifiers must reject suspended credentials server-side; resumption requires resolving the reason and providing valid evidence; compromised credentials should be revoked and replaced. Suspension does not automatically lock accounts or revoke all sessions/tokens, so systems must scope impact, link credentials to authentication events, propagate state to all verifiers, and enforce separate session/token policies. Strong designs distinguish suspend/revoke/expire, control actors, prevent race/replay issues, and uphold the assurance floor when a factor becomes unavailable.
