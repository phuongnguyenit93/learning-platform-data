# Account suspension

> **Chapter:** Account lifecycle  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners learn to model trust boundaries, defend against phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Designing account suspension as a lifecycle control with explicit scope, reason, duration, and review workflow; ensuring consistent enforcement across login, sessions, tokens, APIs, and federated systems while supporting controlled recovery.

## Learning outcomes

After this lesson, learners will be able to:

1. Explain account suspension and distinguish it from account lockout, disablement, deactivation, deletion, and credential revocation.
2. Model account states, state transitions, and conditions permitting login or resource access.
3. Determine suspension scope: account-wide, single tenant, single application, single authentication method, or single session.
4. Design consistent enforcement across login, session stores, access tokens, refresh tokens, APIs, and federation systems.
5. Handle active sessions, already-issued tokens, concurrent requests, and distributed caches when an account is suspended.
6. Design suspend, review, reinstate, and recovery workflows with requester authentication, authorization, and audits.
7. Defend against administrative abuse, spoofed provisioning events, account enumeration, and erroneous automatic locking.
8. Test suspension, propagation, expiry, reactivation, tenant isolation, and error or race-condition scenarios.

## 1. What is account suspension?

**Account suspension** is a state in which the system temporarily restricts or blocks an account from using part or all of its capabilities for a period of time or until a review condition is met.

An account may be suspended because:

- There are signs of account takeover or credential compromise.
- The account owner requests a temporary pause on access.
- A security investigation or review is required.
- The organization changes employment, contract, or membership status.
- There is evidence of abuse, policy violation, or operational risk.
- The system needs to hold the account pending additional verification.

Suspension is a decision about **account usage rights within its current lifecycle**. It does not necessarily delete the user's identity, history, credentials, or data. Once the cause is resolved, the account can be reinstated through a controlled workflow.

### Example

A student reports that the phone holding their passkey was lost. Support verifies the request and temporarily suspends sign-ins on the account while revoking the lost authenticator. The account still exists and learning records are preserved, while active sessions are revoked and new logins are rejected until the student completes the recovery process.

This differs from account deletion. The goal is to reduce unauthorized access risk while preserving the ability to restore legitimate identity and rights.

## 2. Distinguishing suspension from other account states

Systems often use several similar-sounding statuses. Without clear definitions, one component may treat a locked account as deleted while another component continues letting tokens access APIs.

| Status | Meaning | Typical scope / duration |
| --- | --- | --- |
| **Active** | Account permitted to operate per policy. | Normal operating state. |
| **Suspended** | Temporarily pauses part or all usage capability. | May have an expiration or await review. |
| **Locked** | Temporarily blocks login, usually from failed attempts or automated protection. | Usually short-lived or until unlocked. |
| **Disabled** | Account disabled by administrative decision or lifecycle source. | May persist until explicitly re-enabled. |
| **Deactivated** | Account is no longer active in business or organizational context. | May await reactivation or transition to archive. |
| **Pending verification** | Identity verification or activation preconditions incomplete. | Waiting for user or organization to complete verification. |
| **Deleted** | Account has completed a policy-governed deletion process. | May be unrecoverable; data handled per retention/legal rules. |
| **Credential revoked** | A specific credential is no longer accepted. | Account may stay active if other methods remain. |

### Suspension vs. lockout

Lockout is typically an automated measure triggered after repeated failed authentication attempts. Suspension is a broader lifecycle status that may be initiated by the user, an administrator, an organization, or a risk engine.

Avoid turning every lockout into permanent suspension. An attacker could intentionally enter wrong passwords to lock a victim's account, causing denial of service. Lockouts require bounded duration, rate limits, challenges, or safe unlock flows.

### Suspension vs. credential revocation

If one passkey is lost, revoking that credential and requiring re-enrollment may suffice. If there is evidence of account takeover, consider suspending the entire account, revoking sessions/tokens, and auditing other credentials.

The response scope should match the actual incident. Revoking one credential does not prove other credentials are safe; conversely, suspending the entire account can cause unnecessary disruption when risk is isolated to a single authenticator.

## 3. Scope of suspension

A good design defines precisely what is blocked. Calling an account "suspended" without a scope easily causes inconsistent interpretation across applications.

| Scope | Example | Impact |
| --- | --- | --- |
| **Account-wide** | Account shows signs of takeover. | Blocks login and resource access across the entire system. |
| **Tenant-scoped** | User no longer holds status in one organization. | Blocks access to that tenant; may continue using other tenants if policy permits. |
| **Application-scoped** | Suspend access to Staff Console. | Blocks that specific application; general account may remain active. |
| **Credential-scoped** | A passkey or certificate is lost. | Only that credential is revoked; other methods may still work. |
| **Session-scoped** | A single session appears hijacked. | Only that session is revoked. |
| **Action-scoped** | Pause payout changes or privilege grants. | User can still access other features. |

### Modeling status and scope separately

Never cram every state into a single boolean such as `suspended`. A model can include:

- Account status: `active`, `suspended`, `disabled`, `deleted`.
- Scope: `global`, `tenant`, `application`, `credential`, `session`, or `action`.
- Reason: security incident, administrative review, user request, policy violation, organization status.
- Timestamps: `createdAt`, `effectiveAt`, `expiresAt`, `reviewedAt`.
- Source: user, administrator, identity provider, HR/provisioning, risk engine.
- Review status: `pending`, `approved`, `rejected`, `expired`.
- Reference: related case ID or event ID.

An application should enforce only the approved scope. Never extrapolate an account-wide ban from a tenant- or application-scoped suspension.

## 4. Account state model

An explicit state machine ensures all components apply identical rules and prevents arbitrary transitions.

~~~mermaid
stateDiagram-v2
    [*] --> PendingVerification
    PendingVerification --> Active: Verify and activate
    Active --> Suspended: User/Admin/Policy decision
    Suspended --> Active: Review and reinstatement
    Suspended --> Disabled: Long-term disablement decision
    Active --> Disabled: Admin/Organization action
    Disabled --> Active: Approved reactivation
    Active --> Deleted: Deletion workflow
    Suspended --> Deleted: Approved deletion workflow
    Disabled --> Deleted: Approved deletion workflow
    Deleted --> [*]
~~~

This diagram illustrates core states only. Real systems may need sub-states like `suspension pending`, `under review`, `expired`, `appeal pending`, or `recovery required`.

### State transition principles

- Only authorized actors may suspend, lift a suspension, or delete.
- Every state transition requires an event ID, actor, timestamp, reason code, and scope.
- Never automatically transition `suspended` back to `active` merely upon timer expiration if policy requires review.
- If a suspension has automatic expiration, define the exact expiry action: auto-lift, transition to pending review, or stay suspended.
- Never allow clients to send arbitrary account statuses in requests.
- Check current version/state so two administrators cannot overwrite each other's decisions.
- Sensitive state transitions require idempotency and audits.

### Suspension pending vs. suspension effective

Some organizations require an approval workflow before changes take effect. Distinguish:

- **Pending:** request created, not yet enforced.
- **Effective:** enforcement is active.
- **Lift pending:** reinstatement request awaiting approval.
- **Lifted:** suspension has been removed.
- **Expired:** policy period elapsed and handled.

Do not expose "suspended" to downstream systems before the decision becomes effective, unless policy intentionally uses pending status to place a temporary hold.

## 5. Components requiring enforcement

Suspension works only when every relevant access path checks account status.

Common enforcement points:

1. Authentication endpoint: refuse to complete login for a suspended subject.
2. Session service: revoke or mark existing sessions invalid.
3. Authorization server: stop issuing or refreshing tokens per policy.
4. Resource server/API: check account/subject status when handling requests.
5. Federation/RP: process disable/logout events from the IdP or authoritative source.
6. Provisioning: sync status to downstream applications.
7. Recovery flow: prevent recovery from bypassing an active suspension.
8. Administrative console: display status and permit actions by authority.

### Central check rule

A simplified policy rule:

~~~text
if account.status != ACTIVE:
    deny_new_authentication()

if session.revoked:
    deny_request()

if account.scope_covers(request.tenant, request.application, request.action):
    deny_or_restrict_request()

otherwise:
    continue_authentication_and_authorization()
~~~

This is conceptual pseudocode. Account status and scope must come from a trusted server-side source. An account can be globally active yet suspended within a specific tenant or application.

## 6. What happens to active sessions?

A common mistake is blocking only new logins. Users holding prior sessions or cookies can continue accessing the system.

When a suspension takes effect, policy must determine:

- Revoke all current sessions or only affected sessions?
- Terminate sessions at the IdP and other RPs?
- Retain a read-only session so the user can view notices or export personal data?
- Are administrator/support sessions affected?
- Do sessions in other tenants continue working?

### Server-side session revocation

- Mark session references as revoked.
- Delete or invalidate session records.
- Propagate revocation status to relevant nodes and caches.
- Clear browser cookies where possible, but never rely on cookie deletion alone.
- Reject old cookies on subsequent requests.

In distributed session stores, all nodes must observe the revocation within the target window. Sticky sessions or clearing cookies on one browser cannot revoke copied session tokens.

### Should a restricted session be kept?

Some applications allow suspended users to view an explanation page, download personal data, or file an appeal. If so, build a separate restricted flow:

- Authorize only allowlisted endpoints.
- Do not maintain a full authenticated session.
- Disallow credential changes or sensitive data modification.
- Tag the session explicitly as `read-only`/`appeal-only`.
- Enforce short timeouts and audits.

Never reuse a full-privilege session just to render a notice page.

## 7. Access tokens, refresh tokens, and APIs

Suspension must extend to already-issued tokens. Blocking only the login page leaves access tokens able to call APIs.

### Refresh tokens

Authorization servers should check account and grant status before minting new access tokens. Upon suspension, revoke the refresh token or token family per policy.

### Opaque access tokens

Resource servers can use introspection to ask the authorization server whether the token remains active. If the account or token is revoked, the authorization server returns `active=false`.

### Self-contained JWT access tokens

Resource servers commonly validate signatures and claims locally. Already-issued JWTs remain valid until `exp` unless supplementary status checks exist.

Options:

- Short access token TTLs.
- Token introspection or status checks with bounded caching.
- Denylists keyed by `jti` or token/session reference.
- Subject/account version compared against current version.
- Event-driven cache invalidation upon suspension.
- Sender-constrained tokens where supported and appropriate.

Each option trades off latency, availability, and revocation speed. Never claim tokens are revoked immediately if resource servers only validate signatures offline.

### API keys and workload identities

For service accounts or workload identities, suspension must address machine credentials:

- API keys.
- Client certificates.
- OAuth client credentials.
- Private keys signing client assertions.
- Workload identity bindings.
- Refresh tokens or long-lived secrets.

Blocking interactive login does not revoke a service account's API key. Define scope policies and revocation mechanisms for each credential type.

## 8. Suspension in SSO and federation

With OIDC/SAML, the IdP may be the source of account status. However, each RP usually maintains its own local session, so suspension must propagate and be enforced across parties.

### From IdP to RP

A workflow may include:

1. IdP records the account suspension.
2. IdP stops new authentications and refresh grants per policy.
3. IdP emits appropriate logout notifications or events to RPs.
4. RP validates issuer, audience, signature, and session binding.
5. RP revokes affected local sessions.
6. RP checks account status on subsequent requests.
7. Provisioning service syncs disabled/suspended status to other apps as needed.

OIDC Back-Channel Logout can terminate associated sessions. SAML Single Logout can coordinate logout. However, logout protocols do not replace provisioning or account status synchronization.

### Do not confuse logout with suspension

Logout ends one or more sessions. Suspension is an account status blocking ongoing use or re-login within scope. Sending logout without persisting suspended status allows the user to sign right back in if their IdP session or credentials remain valid.

Conversely, marking an account suspended at the IdP without RPs checking local sessions/tokens leaves existing sessions active.

## 9. Causes and suspend workflows

Suspensions require explicit reason codes and origins. Common causes:

| Cause category | Examples | Appropriate controls |
| --- | --- | --- |
| Security incident | Leaked credential, hijacked session, lost passkey. | Suspend, revoke sessions/tokens, address credentials and recovery. |
| Risk signal | Multiple anomalies requiring review. | Step-up, action restrictions, or time-limited suspension per policy. |
| User request | User asks to pause account. | Verify requester and scope. |
| Organization lifecycle | Employee leaves, student loses eligibility. | Sync from verified HR/directory/provisioning sources. |
| Policy enforcement | Verified terms violation or abuse. | Review workflow, notification, and appropriate appeal path. |
| Legal/administrative hold | Approved legal or administrative order. | Scope, retention, and access rights per legal/admin procedure. |

### Recommended suspend workflow

1. Receive request from an authorized actor or system.
2. Verify actor identity and suspend authority in the right tenant/scope.
3. Identify subject using a stable identifier, not display email alone.
4. Check current status and existing suspensions.
5. Select scope, reason code, effective time, and expiry/review date.
6. Persist decision to the authoritative status source.
7. Emit versioned, idempotent events to session, token, RP, and provisioning services.
8. Revoke sessions/tokens per policy.
9. Verify enforcement across access paths.
10. Notify the user or org contact per policy without leaking investigative details.

### Automated suspension by risk engine

A risk engine can detect account takeover signals, but high scores should not automatically lock accounts long-term by default. Graduated responses include:

- Step-up authentication for moderate anomalies.
- Rate limits for automation signals.
- Temporary holds on sensitive actions.
- Short-term suspension when evidence is strong or risk is immediate.
- Human review before prolonged or high-impact decisions.

Require clear thresholds, explanations, audits, rollback capability, and support paths for legitimately blocked users.

## 10. Reinstatement: lifting suspension and restoring access

**Reinstatement** is the process of returning an account from `suspended` to `active` once conditions are met and approval is granted.

Never merely flip a status column back to `active` while ignoring the root cause. If the suspension followed credential compromise, an attacker may still hold old refresh tokens, passkeys, or sessions.

### Reinstatement steps

1. Identify which suspension is being lifted and its scope.
2. Verify the request comes from the account owner or an authorized administrator.
3. Review the original reason and evidence of remediation.
4. Revoke lost/compromised credentials and inspect remaining authenticators.
5. Require re-enrollment or authentication via an appropriate method.
6. Revoke old sessions/tokens per policy; never reactivate them.
7. Record reinstatement status, actor, timestamp, and approval reference.
8. Sync the updated status to RPs, APIs, and provisioning consumers.
9. Send a security notification via a pre-registered channel if appropriate.
10. Monitor initial sign-ins and sensitive actions post-reinstatement.

### Reinstatement does not restore all permissions

If an account was suspended in one tenant due to expired eligibility, restoring global login must not automatically restore old memberships or roles. Permissions must be recomputed from current authorization/provisioning sources.

If a suspension relates to an investigation, login restrictions may lift while certain actions remain under review. Suspension scope and authorization scope must be managed independently.

## 11. Admin privileges and preventing suspension abuse

Authority to suspend accounts can cause massive disruption. An attacker compromising an admin account could lock out large numbers of users or employees.

### Administrative controls

- Least privilege: grant suspend authority only within necessary scope.
- Tenant boundaries: a Tenant A admin must never suspend subjects in Tenant B.
- Separation of duties: prolonged or account-wide decisions may require dual approval.
- Step-up authentication: bulk suspensions or sensitive reinstatements require fresh authentication.
- Mandatory reason codes and case references for high-impact decisions.
- Rate limits and anomaly detection on administrative actions.
- Append-only audits or integrity-protected log storage.
- Controlled break-glass accounts with phishing-resistant MFA and post-use review.
- Notifications to account owners or security teams per policy.
- Emergency rollback procedures for mistaken actions.

### Disallow dangerous self-approval

An administrator should not both initiate and self-approve a broad-impact decision where policy requires separation of duties. Likewise, a suspended account must never be able to self-reinstate by submitting a request from the suspected session itself.

### Protecting against mass suspension

- Cap the number of accounts suspendable within a timeframe.
- Require approval for bulk actions.
- Display a preview of affected count and scope before applying.
- Provide dry-run mode and audits for provisioning jobs.
- Detect anomalous status changes from integration accounts.
- Maintain the ability to halt rollouts and revert prior states using events/versions.

## 12. Status synchronization in distributed systems

Multi-service systems may receive suspension events at different times. During propagation lag, an API may retain a cached active status.

### Event model

An event can carry fields such as:

~~~json
{
  "eventId": "evt-unique-001",
  "eventType": "account.suspended",
  "subject": "user-42",
  "issuer": "https://identity.example.edu",
  "tenant": "university-a",
  "scope": "account",
  "reasonCode": "SECURITY_REVIEW",
  "effectiveAt": "2026-11-22T08:30:00Z",
  "expiresAt": null,
  "version": 17
}
~~~

This is an illustrative schema, not a universal standard. Events must never carry passwords, tokens, session cookies, recovery codes, or investigative details unnecessary for consumers.

### Synchronization requirements

- Events carry unique IDs and monotonically increasing versions per subject/scope.
- Consumers process events idempotently.
- Late-arriving older events must never overwrite newer state.
- Implement retries, dead-letter queues, and reconciliation.
- Align cache TTLs with required revocation windows.
- Provide fast invalidation paths for account-wide suspensions.
- Authenticate producers and protect message integrity.
- Track when consumers receive/apply events to measure propagation lag.

### Race conditions

Suppose an API request starts right before a suspension takes effect. The request might pass the initial account status check before finishing the operation. For sensitive actions, define a commit point and run a final status check or use versions/fencing tokens so stale requests cannot commit post-suspension.

Not every read operation needs the same strictness. Policy must define consistency levels according to risk and impact.

## 13. Data protection and user experience

Suspensions affect access to data, learning services, work, and support contacts.

### User notifications

Notifications should clearly state:

- Which account or capability is suspended.
- Whether the status is time-bound or awaiting review.
- What the user should do next.
- Official support/appeal channels.
- How to verify securely if recovery is required.

Never expose specific indicators, reporting accounts, investigative methods, or data that helps attackers evade detection. At the same time, avoid overly vague notices that leave legitimate users unable to recover access.

### Data and retention

Suspension does not authorize deleting or retaining all data indefinitely. Apply separate retention policies for:

- Account records.
- Business data.
- Audit/security events.
- Investigation cases and evidence.
- Credential metadata.
- Personal data subject to legitimate export or deletion rights.

Never store raw tokens, session cookies, passwords, OTPs, or recovery secrets inside suspension cases. Store protected identifiers or event IDs when references are needed.

### Read-only or export access

Some products let suspended users export personal data or view reasons/appeals. Separate endpoints and authorization with rate limits, audits, and data bounds. Never re-issue a full session just to support a read-only action.

## 14. Common threats and implementation mistakes

| Risk | How it occurs | Mitigation |
| --- | --- | --- |
| **Login-only enforcement** | New logins blocked while old sessions still call APIs. | Revoke sessions/tokens and enforce account status at resource servers. |
| **Stale cache** | Nodes retain cached active status post-suspension. | Versioned events, cache invalidation, TTLs, and risk-based status checks. |
| **Token survival** | Issued JWTs remain valid until `exp`. | Short TTLs, introspection, denylists, or account versions. |
| **Scope confusion** | Single-tenant suspension treated as account-wide or vice versa. | Store explicit scope and check tenant/application/action. |
| **Admin abuse** | Attacker compromises admin and mass-suspends users. | MFA, least privilege, approvals, rate limits, and audits. |
| **Self-unlock** | Suspended user lifts status via an unguarded endpoint. | Reinstatement workflow and server-side authorization. |
| **Provisioning spoofing** | Fake events or compromised producers alter account status. | Producer auth, signatures/message integrity, versions, and allowlists. |
| **Lockout DoS** | Attacker triggers failed attempts to lock out victims. | Separate lockout from suspension, rate limits, and safe recovery. |
| **Recovery bypass** | Recovery flow issues full sessions while suspended. | Check account status at every recovery step; require separate review/lift. |
| **Reactivation with old tokens** | Lifting suspension revives old tokens/sessions. | Revoke old sessions; reinstatement never restores revoked credentials/sessions. |
| **Account enumeration** | Login responses leak exact suspended status. | Controlled messaging avoiding sensitive status leaks to unauthenticated callers. |
| **Audit tampering** | Admin alters or deletes suspension reasons or history. | Append-only logs, integrity protection, and segregated access controls. |

## 15. Practical examples: learning platform

Learning Platform serves multiple universities. A student account can use the same identity to access the Learning Portal and Support Desk; academic permissions are tenant-scoped.

### Scenario A: lost passkey

1. Student reports a lost phone via support channels.
2. Support verifies the request per recovery policy.
3. Security service applies temporary account-wide suspension or locks the affected credential based on risk.
4. The lost passkey is revoked.
5. Active sessions and related refresh tokens are handled per policy.
6. Student completes recovery and registers a new passkey.
7. Authorized administrator or workflow lifts the suspension.
8. Student signs in again; the system establishes a new session and sends a security notification.

### Scenario B: staff departure at one university

1. HR system sends an authenticated contract-termination event.
2. Provisioning service resolves tenant and subject.
3. Permissions in that university's tenant are suspended/deprovisioned per policy.
4. That tenant's Learning Portal and Staff Console receive the updated status.
5. The account may continue operating in another tenant where independent membership remains valid.
6. Audit records source event, version, and per-consumer results.

This is tenant-scoped. Never escalate it to an account-wide suspension simply because one membership ended.

### Scenario C: account takeover detection

1. Risk engine detects anomalous sessions and evidence of credential compromise.
2. Security workflow applies temporary account-wide suspension.
3. Authentication service blocks new sign-ins; session store revokes existing sessions.
4. Authorization server revokes refresh token families.
5. APIs check account version or revocation status to block remaining tokens within SLA.
6. User verifies identity, revokes compromised credentials, and registers new methods.
7. Security reviewer approves reinstatement.
8. System creates a fresh session and monitors sensitive actions post-reinstatement.

## 16. Testing account suspension

| Scenario | Test approach | Expected outcome |
| --- | --- | --- |
| Login while suspended | Sign in with valid credentials of suspended subject. | No authenticated session created. |
| Existing session | Use cookie created prior to suspension. | Server rejects once suspension takes effect within SLA. |
| Refresh token | Use refresh token of suspended subject. | Authorization server rejects or token family is revoked. |
| Old JWT access token | Call API with token issued before suspension. | Resource server rejects per defined revocation design/SLA. |
| Tenant-scoped suspension | Suspend subject in Tenant A, access Tenant B. | Only Tenant A blocked if policy allows Tenant B. |
| Application-scoped suspension | Suspend Staff Console. | Other apps unaffected outside policy. |
| Credential-scoped suspension | Revoke one passkey. | That passkey stops working; account policy governs remaining methods. |
| Session-scoped suspension | Revoke one suspected session. | Other sessions are not mistakenly revoked. |
| Lockout vs. suspension | Trigger repeated failed logins. | Lockout policy activates; does not auto-escalate to long-term suspension outside policy. |
| Recovery while suspended | Attempt password reset/recovery while still suspended. | Recovery cannot bypass; status must be lifted properly. |
| Expiry | Advance suspension to expiration timestamp. | Policy-defined behavior: review, auto-lift, or remain suspended. |
| Reinstatement | Lift suspension after review. | Account active per scope; old sessions/tokens stay dead. |
| Duplicate event | Deliver the same event ID multiple times. | Consumer processes idempotently. |
| Out-of-order event | Deliver an older version event after a newer event. | Newer state is not overwritten. |
| Stale cache | One node caches active when account is suspended. | Invalidation/TTL brings node to correct state within SLA. |
| Concurrent request | Request starts pre-suspension and commits afterward. | Enforced per consistency policy; sensitive actions fail fencing/version checks. |
| Forged provisioning event | Send event from untrusted producer. | Event rejected and audited. |
| Admin privilege boundary | Tenant A admin attempts to suspend Tenant B user. | Authorization rejects. |
| Bulk suspension | Attempt mass suspension without approval. | Rate limits/approvals block unauthorized action. |
| Audit integrity | Attempt to edit or delete audit records. | Prevented or detected by integrity mechanisms. |
| Account enumeration | Probe account status via login responses. | No sensitive details leaked to unauthenticated callers. |

## 17. Implementation checklist

- [ ] Clearly define `suspended`, `locked`, `disabled`, `deactivated`, `pending`, and `deleted`.
- [ ] Suspensions record scope, reason code, source, actor, effective time, and review/expiry policy.
- [ ] State transitions check authority and version; never trust client-submitted status.
- [ ] Enforcement covers login, sessions, authorization server, resource APIs, and provisioning.
- [ ] Existing sessions are revoked or restricted per policy.
- [ ] Refresh tokens and access tokens are handled acknowledging practical revocation limits.
- [ ] Dedicated handling exists for service accounts, API keys, certificates, and workload credentials.
- [ ] SSO/RPs receive logout or account-status events and authenticate sources.
- [ ] Recovery cannot bypass active suspensions.
- [ ] Reinstatement includes review, identity proof, and handling of old credentials/sessions.
- [ ] Tenant/application/credential/session scopes are never conflated.
- [ ] Admins have least privilege, step-up, approvals, and audits.
- [ ] Rate limits and protections prevent mass suspension and lockout DoS.
- [ ] Events include IDs/versions, idempotent consumers, and out-of-order handling.
- [ ] Cache invalidation and propagation lag meet SLA.
- [ ] Policies cover partial failures, retries, and reconciliation.
- [ ] User notifications are clear without leaking investigative details.
- [ ] Data, audits, and retention are protected; never store raw credentials/tokens.
- [ ] Tests cover existing sessions, refresh/JWTs, recovery, expiry, reinstatement, and tenant isolation.

## 18. Self-check

**Question 1.** How does account suspension differ from account lockout?

**Answer:** Lockout is typically a temporary login lock after failed attempts; suspension is a broader lifecycle state with explicit scope and reason, initiated by users, admins, organizations, or security workflows.

**Question 2.** Is blocking new logins enough to enforce suspension?

**Answer:** No. Existing sessions, refresh tokens, access tokens, and API keys may remain active. Enforcement across access paths and handling of related credentials/tokens are required.

**Question 3.** Must a suspension in one tenant block the entire account?

**Answer:** Not necessarily. Scope must be persisted explicitly; tenant-scoped suspension affects only that tenant when policy allows.

**Question 4.** Why must sessions be revoked server-side?

**Answer:** Cookies can be copied. Deleting a cookie on one browser does not stop the server from accepting a cookie copy held by an attacker.

**Question 5.** Do already-issued JWT access tokens automatically become invalid when an account is suspended?

**Answer:** Not automatically. If resource servers verify signatures locally, tokens remain valid until `exp`. Short TTLs, introspection, denylists, account versions, or equivalent controls are needed.

**Question 6.** Does a logout event replace account suspension?

**Answer:** No. Logout ends sessions; suspension prevents continued use or re-login within scope. Suspension status must be persisted and enforced across access paths.

**Question 7.** Upon reinstatement, should old sessions be restored?

**Answer:** No. Old sessions/tokens must be handled per policy, generally requiring new sessions after verification. Lifting suspension does not revive revoked credentials.

**Question 8.** Why separate lockout from suspension?

**Answer:** Attackers can deliberately trigger failed logins to lock victims out. Separating the two states mitigates denial of service and allows tailored rate limits/challenges.

**Question 9.** How do you prevent old events from overwriting newer suspension state?

**Answer:** Use event IDs, monotonically increasing versions, idempotent consumers, and reject events carrying versions older than applied state.

**Question 10.** Why must reinstatement review the original cause?

**Answer:** If a compromised credential or session was never revoked, re-enabling the account reopens attacker access. Root causes must be remediated and verified before reinstatement.

## Takeaways

**Account suspension** temporarily pauses account use according to a defined scope, reason, and duration or review condition. It differs from lockout, disablement, deactivation, deletion, and credential revocation. Systems must enforce the status across login, sessions, refresh/access tokens, APIs, and linked RPs; blocking only new logins is insufficient.

Designing suspension requires authorized state transitions, audits, versioning, and idempotency; handling existing sessions/tokens; consistent distributed propagation; and defense against admin abuse and lockout DoS. Reinstatement must address the root cause, verify the requester, revoke old credentials/sessions, and establish fresh sessions per policy. **Account suspension is an auditable, recoverable lifecycle decision; every access component must share the exact same authoritative scope and status.**
