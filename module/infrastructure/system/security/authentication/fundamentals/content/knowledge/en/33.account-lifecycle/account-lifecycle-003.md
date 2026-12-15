# Account modification

**Account modification** is the controlled process of changing attributes, links, authentication methods, or status of an account throughout its operational lifecycle. Changes can be minor, such as updating a display name, or have major impacts on trust boundaries, such as changing a login identifier, replacing a recovery email, adding a passkey, linking a new Identity Provider, transferring tenants, granting an administrative role, or locking and reopening an account.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study how identity authentication works from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Accordingly, account modification must be treated as part of authentication security: modifying account data can alter how the system locates a subject, verifies them, recovers access, and decides what they are permitted to do.

Core principle: **a valid login session does not automatically grant permission to modify every account attribute**. Each modification requires the right actor, the right target account, appropriate authority, verification evidence commensurate with risk, and an inspectable audit record. Sensitive changes must be bound to the exact request and applied consistently to prevent race conditions, account takeover, or mistaken privilege grants.

## 1. What is account modification?

An account is a managed object within a system. It may be bound to a user, organization, workload, or another principal. An account typically contains or references:

- A stable internal identifier.
- Login name and display attributes.
- Email, phone number, or contact addresses.
- Tenant, organization, groups, and management relationships.
- Active, suspended, or closed status.
- Registered credentials and authenticators.
- Recovery methods and identity provider links.
- Roles, permissions, entitlements, and applicable policies.
- Sessions, token grants, or related metadata.

Account modification is an operation that changes one or more attributes on that object. The system must distinguish which attributes are strictly for display, which identify the account, which support authentication/recovery, and which affect authorization.

### 1.1. Common types of changes

| Change category | Examples | Security impact |
| --- | --- | --- |
| **Profile** | Display name, language, timezone. | Usually low unless used for proofing or granting permissions. |
| **Login identifier** | Username, login email, login phone number. | Can change how the account is resolved and introduce account takeover risk. |
| **Contact/recovery** | Recovery email, recovery phone number. | Can create a password reset path or bypass MFA. |
| **Authenticator** | Add/remove passkey, TOTP, security key, smart card. | Changes how control over the account is proven. |
| **Federation/linking** | Link or unlink an IdP, change issuer/subject mapping. | Alters trusted identity sources. |
| **Access/role** | Add group, role, tenant permissions, or application permissions. | Alters actions the account is allowed to perform. |
| **Ownership/tenant** | Move account to another organization, change sponsor. | Can alter data scope and authority. |
| **Lifecycle status** | Suspend, reactivate, disable, close. | Determines whether the account can authenticate and use resources. |

Do not handle every change through a single generic endpoint with identical controls. Updating a display name and adding a recovery method carry vastly different consequences.

### 1.2. Account, identity, and credential are not the same thing

- **Identity** represents the subject recognized within a trust domain.
- **Account** is the record or object a system uses to manage a subject and access permissions.
- **Credential/authenticator** is the means of proving control during authentication.
- **Login identifier** is data used to look up an account, such as username or email; it is not necessarily an immutable identifier.
- **Session** is the authenticated state established after authentication.
- **Role/permission** defines permitted actions once the principal is recognized.

Changing an email does not necessarily create a new identity. Adding a passkey does not create a new account. Linking an IdP must not automatically merge two accounts simply because their emails match. The system must enforce explicit rules for stable identifiers and account linking.

## 2. Who has permission to modify an account?

An account may be modified by the user themselves, an administrator, helpdesk staff, a source system, or automated workflows. Modification rights must be constrained by actor, target, attribute, and tenant.

### 2.1. Self-service modification

Users can update certain details themselves, such as display name, language, or UI preferences. For details affecting sign-in, recovery, credentials, or permissions, the system needs additional verification.

For example:
- Changing display name: usually requires only a valid session and input validation.
- Changing login email: requires verifying the new address and may require re-authentication.
- Replacing recovery email: requires stronger verification and notification to the old channel.
- Adding a passkey: requires proving control over the current account and verifying the WebAuthn ceremony.
- Removing the last authenticator: requires checking recovery options and preventing unintended account lockout.
- Self-assigning an administrator role: never allowed merely because the user is signed in.

### 2.2. Administrator modification

Administrators can modify accounts within their assigned tenant or application scope. Admin privilege does not mean permission to modify every account across all tenants.

The server must verify:
- The actor authenticated using an appropriate method.
- The actor's current role and scope.
- The actor has authority over the target account and tenant.
- The modification falls within delegated permissions.
- Whether independent approval or dual control is required.
- Whether the actor is modifying their own account or granting themselves permissions against policy.

Never trust an account ID, tenant ID, role, or approver email self-reported by the client. The server must resolve target and authority from trustworthy data.

### 2.3. Helpdesk and delegated administration

Helpdesk staff may assist with updating details or recovery, but support privileges must be separated from unrestricted authority to alter identity. Support staff should not be asked to bypass proofing simply because a caller knows a few profile details.

For high-risk operations, require:
- An auditable ticket or business justification.
- Verifying the requester through a pre-registered channel.
- Independent approval if policy requires it.
- Restricting which changes helpdesk is permitted to perform.
- Notification to the account owner via an independent channel.
- Logging actor, approver, request ID, and outcome.

### 2.4. System-to-system modification

An HR system, directory, or tenant management system may be the authoritative source for specific attributes. Clearly define which fields are managed by source systems and which are user-managed.

For instance, employee status and personnel ID may sync from HR, while display name may be customized by the user per policy. Do not allow an arbitrary client to overwrite fields protected by an authoritative source.

## 3. Risk classification before modification

The risk of a modification depends on the impact if performed by an attacker, detectability, recoverability, and blast radius.

| Reference level | Examples | Appropriate controls |
| --- | --- | --- |
| **Low** | Language, timezone, display name not used for proofing. | Valid session, validation, and basic audit. |
| **Medium** | Username change, non-recovery contact email, org metadata updates. | Appropriate re-authentication, verification of new value, notification. |
| **High** | Login identifier, recovery method, add/remove authenticator, IdP linking. | Step-up with a previously registered method, new-channel verification, delay/notification or approval per policy. |
| **Critical** | Granting admin privileges, changing tenant owner, changing trust anchor, resetting admin MFA, disabling security controls. | Phishing-resistant authentication, dual control, independent review, audit, and re-verification before activation. |

This is an example matrix, not a universal standard. Organizations must determine levels based on assets, threat models, and assurance requirements.

### 3.1. Evaluate actor, session, and target together

A profile change performed by the user themselves over a session freshly authenticated with a passkey may be low risk. That same change performed by helpdesk on an administrative account from an anomalous ticket may require stricter controls.

Factors to consider:
- Whether the actor is owner, admin, helpdesk, or a service identity.
- What privileges the target account holds and which tenant it belongs to.
- When the session was created, by which method, and whether user verification occurred.
- Whether the device/network context is trustworthy and recent.
- Whether the change introduces an additional login or recovery path.
- How easily unauthorized changes can be reversed and detected.
- Whether the change affects one account or many users.

## 4. Verification prior to modification

An active session only proves the system currently accepts the session credential. For sensitive operations, the system must verify that the actor still controls the account and meets sufficient assurance.

### 4.1. Re-authentication and step-up

Re-authentication requires authenticating again. Step-up requires a stronger method or higher assurance level. Policy should define:
- Which authenticators are accepted.
- Whether phishing resistance is required.
- Whether user verification is required.
- How recent authentication must be.
- Whether a previously registered authenticator must be used instead of a newly added credential.
- Which specific action the step-up proof binds to and when it expires.

For example, when changing a recovery email, sending an OTP only to the new email does not prove the actor is the account owner. An attacker may have hijacked the session and entered their own address. Policy can require an existing passkey before changing, verifying the new email, and notifying the old channel.

### 4.2. Proof of control for the new value

A modification should be activated only after the system proves the actor or account genuinely controls the new value for its intended purpose.

| Changed value | Appropriate proof |
| --- | --- |
| New contact email | Verification link/challenge sent to the new address. |
| New phone number | OTP or number verification per policy; never treat as legal proofing. |
| New passkey | Valid WebAuthn registration ceremony, fresh challenge, right origin/RP ID. |
| New TOTP | Verify a code generated from the newly provisioned seed; never log the seed. |
| Client certificate | Verify CSR/proof of possession, identity, CA policy, and key usage. |
| New IdP | Verify issuer, metadata, signing keys, tenant, and admin authority. |
| Tenant ownership | Proof of organizational authority and an approved transfer process. |

Proof of control over the new value does not replace verifying authority on the existing account. Both are needed when changes affect identity or recovery.

### 4.3. Do not let the new channel self-verify

If a user requests changing recovery email from address A to B, sending a verification code to B only proves access to B. It does not prove authorization to modify account A. Require authentication via a previously trusted method or independent recovery proofing.

## 5. Modifying login identifiers and contact information

Email, username, and phone number are often used as login identifiers or contact details. They can change, be reassigned, or be compromised; they should not serve as immutable identity keys.

### 5.1. Distinguish login email from recovery email

An account may have:
- Login email.
- Notification email.
- Recovery email.
- Corporate email synced from a directory.

These fields serve different purposes. If a single address is shared, recognize that modifying it affects multiple flows. Never allow a new email to automatically become a recovery channel before it is verified and approved by policy.

### 5.2. Secure email change flow

A reference workflow:

1. User requests an email change and specifies the purpose.
2. Server validates session, account status, and permission to modify the field.
3. Require appropriate re-authentication/step-up.
4. Create a pending change with a random challenge, short TTL, bound to the account and request.
5. Send a verification link to the new email.
6. Notify the old email or an independent verified channel.
7. When the challenge succeeds, re-validate request, account status, and policy.
8. Apply the change atomically; handle uniqueness and collisions.
9. Invalidate the challenge, record an audit event, and notify the result.

Do not overwrite the email immediately when the user types a new address. Keeping it pending prevents binding the account to an unproven address.

### 5.3. Username and collisions

Usernames may need to be unique within a tenant or globally. When changing:
- Normalize consistently before uniqueness checks.
- Avoid case/Unicode handling that introduces confusable collisions.
- Do not leak excessive information about other accounts via "username already exists" errors.
- Keep the internal account ID stable; never use username as primary key.
- Define policy for old aliases, hold periods, and reuse eligibility.
- Record audits while avoiding sensitive raw data in logs.

If an old username is reassigned to someone else too quickly, old notifications, links, or recovery flows could mistakenly resolve to the new account.

## 6. Modifying authenticators and recovery methods

Adding or removing an authenticator directly changes how the system authenticates the subject. This is an attractive target during account takeover: an attacker holding a weak session can add their own credential and remove the owner's credentials.

### 6.1. Adding a passkey or security key

A secure workflow requires:
- Authenticating the actor and target account.
- Generating a random, single-use WebAuthn challenge with a TTL.
- Binding the challenge to user, RP ID, origin, session, and transaction.
- Verifying client data, challenge, origin, RP ID hash, credential public key, and user verification per policy.
- Storing credential ID/public key and required metadata.
- Activating only after required approvals.
- Notifying the account owner via an independent channel.

Never store a passkey's private key on the server. Attestation should be required only when the threat model demands it, weighing privacy and interoperability.

### 6.2. Adding or removing TOTP

TOTP enrollment must provision the seed over a secure channel and verify a valid code before activation. The seed is a secret and must never be sent in tickets, emails, or audit logs.

When removing TOTP:
- Verify the actor with a still-trusted method.
- Ensure the account is not unintentionally stripped of all login/recovery methods.
- If it is the last authenticator, require recovery/alternate enrollment first or a proofed support process.
- Revoke sessions or require re-authentication if policy deems it necessary.

### 6.3. Modifying recovery methods

Recovery email, phone, recovery codes, or helpdesk paths restore account access when an authenticator is lost. They are also bypass routes if modified too easily.

Require:
- Step-up with a previously registered authenticator if available.
- Independent verification of the new channel.
- Controlled delay for high-risk accounts.
- Notification to the old channel.
- Revocation of old recovery codes when issuing a new set.
- Prohibiting helpdesk from adding recovery channels based solely on public profile information.
- Auditing and providing a way to report unauthorized changes.

## 7. Modifying identity linking and federation

An account may be linked to one or more IdPs. Adding or removing links changes how external identities map to internal accounts.

### 7.1. Never auto-link by email alone

Emails may be non-unique, mutable, reassigned, or verified by an IdP under a different policy. Auto-linking two identities solely on matching emails allows an attacker to take over an existing account.

Use verified issuer and subject identifiers—for example, `(issuer, subject)`—combined with proof of control over the target account. Account linking must explicitly record:
- Trusted issuer/IdP.
- Stable subject or external identifier.
- Target internal account.
- Tenant and client context.
- Timestamp, actor, proofing method, and approval.
- Unlinking rules and handling of associated sessions/tokens.

### 7.2. Changing issuer or metadata

Changing issuer, JWKS URI, signing keys, SAML entity ID, or endpoints shifts the trust boundary. This is not an ordinary profile update. It requires admin authority, metadata provenance checks, exact issuer matching, signing key verification, endpoint allowlists, tenant binding, and independent review per policy.

### 7.3. Unlinking can strand an account

Before removing an IdP or federated credential:
- Identify remaining sign-in methods.
- Verify the owner can still access the account.
- Revoke related sessions/grants per policy.
- Remove the mapping for the exact account and tenant.
- Do not delete the internal account when only unlinking an external identity is requested.
- Notify the outcome and record an audit event.

## 8. Modifying roles, groups, and tenant memberships

Roles and memberships are not merely profile attributes. They directly govern authorization.

### 8.1. Authentication does not grant authorization

A user authenticating successfully only proves they control a valid credential per policy. That does not mean they can be added to an admin group or read another tenant's data.

Every role change must verify:
- Who has authority to grant that role.
- Whether the role exists in the target tenant/resource.
- Whether the grantee meets business eligibility.
- Whether a ticket, manager approval, or dual control is required.
- Duration and scope of the permission.
- Whether the permission conflicts with separation of duties.

### 8.2. Least privilege and time-bound access

Prefer granting only the minimum required permissions. For temporary elevated access, use time-bound elevation: permissions expire automatically, require re-approval to extend, and audit every use.

Do not embed global roles into tokens if permissions must be checked per tenant or resource. Resource servers must check object-level authorization and current membership status as consistency requires.

### 8.3. Moving tenants

Moving an account across tenants can impact data, policies, IdPs, roles, and ownership. It requires an approved transfer workflow from stakeholders, determining which data stays or moves, removing old memberships, granting new memberships, and reviewing old tokens/sessions. Never simply update a single `tenant_id` column in an account record.

## 9. Changing account status

Account lifecycles typically include states like pending, active, suspended, disabled, locked, or closed. Names and semantics depend on the product; what matters is that every state has clear authentication and authorization rules.

| Status | Reference meaning | Security behavior |
| --- | --- | --- |
| **Pending** | Account awaiting proofing, verification, or approval. | Grant no permissions beyond necessary onboarding. |
| **Active** | Account eligible for use per policy. | Allow authentication; authorization still checked separately. |
| **Suspended** | Temporarily paused due to review, risk, or admin request. | Reject new logins and handle existing sessions per policy. |
| **Disabled** | Account disabled by authoritative source or admin. | Reject new credentials/sessions; revoke sessions/tokens per policy. |
| **Locked** | Temporarily locked by login protection policy. | Safe unlock process; prevent attackers from causing lockout DoS. |
| **Closed/Deleted** | Account relationship ended or closed. | Handle retention, tokens, credentials, data, and recoverability per policy. |

Do not collapse all reasons into one status. For instance, a brute-force lockout may auto-expire; a security investigation suspension requires an authorized human decision; an HR disablement may need immediate effect.

### 9.1. Disabling an account must address existing sessions

Blocking new logins is insufficient if existing sessions or access tokens remain active. Depending on architecture:
- Revoke server-side sessions.
- Revoke refresh tokens/grants.
- Bump account/session version for resource servers to check.
- Limit remaining access token lifetimes.
- Invalidate API keys, certificates, or credentials belonging to the account per policy.
- Stop workloads/jobs bound to the account.
- Log an audit event and notify the right parties.

With offline-verified JWTs, tokens can remain valid until `exp` unless resource servers check online state. Systems requiring rapid revocation must design for short lifetimes or online checks.

### 9.2. Reactivation requires re-verification

Reopening an account should not just flip `disabled` back to `active`. Verify:
- The reason for suspension/disablement has been resolved.
- The actor has authority to re-enable.
- Whether credentials remain trustworthy or must be reset/re-enrolled.
- That old sessions/tokens stay revoked and are not restored.
- That roles, tenant memberships, and recovery methods remain accurate.
- Whether notification or security review is needed after reopening.

Never automatically re-enable revoked credentials simply because the account was reopened.

## 10. Stateful modification workflows and snapshots

A modification request should maintain its own state so new values do not apply before verification completes.

Reference flow:

    Requester
        |
        v
    Create change request
        |
        v
    Resolve actor, target account, and tenant
        |
        v
    Check authority and risk
        |
        v
    Re-authentication / proof of control
        |
        v
    Pending verification or approval
        |
        v
    Re-verify snapshot and policy
        |
        v
    Apply change atomically
        |
        v
    Revoke/refresh sessions if needed
        |
        v
    Notification + audit

### 10.1. Change request states

| Status | Meaning | Valid transitions |
| --- | --- | --- |
| draft | Preparing the modification. | submitted or cancelled. |
| submitted | Request submitted. | verifying, pending_approval, or rejected. |
| verifying | Verifying actor/new value. | pending_approval, approved, or rejected. |
| pending_approval | Waiting for authorized approver. | approved, rejected, or expired. |
| approved | Approved for a specific snapshot. | applied or expired. |
| applied | Change committed. | New request can be created for further changes. |
| rejected | Rejected. | New request if justified. |
| expired | Challenge or approval expired. | Create a new transaction. |
| cancelled | Requester canceled prior to application. | New request if needed. |

Never let the client submit the final status. The server must check conditions and execute an atomic state transition.

### 10.2. Snapshots and fingerprints

Approval must bind to the exact reviewed content, including:
- Stable account ID and tenant.
- Actor/requester and target.
- Changed fields with old/new values or safe references.
- Action type and purpose.
- Credential ID/public key fingerprint or issuer/subject if relevant.
- Scope/role/resource if applicable.
- Policy version, risk outcome, and expiration.
- Approver, timestamp, and decision.

If target, tenant, fields, or credentials change after approval, the old approval no longer applies. A hash/fingerprint can be computed over the canonical snapshot and rechecked before commit. Never put secrets or raw personal data into fingerprint logs.

## 11. Applying changes safely in distributed systems

Account modification may span multiple services: directory, authentication server, session store, authorization service, IdP, email/SMS provider, and audit pipeline. A change cannot be treated as complete merely because one database row updated.

### 11.1. Atomicity and optimistic concurrency

Two admins may edit the same account concurrently. Without concurrency control, the later update can overwrite the earlier one or bypass a security check.

Use:
- Version numbers or ETags on accounts and change requests.
- Conditional updates succeeding only when the version still matches.
- Database transactions for fields that must change together.
- Idempotency keys so retries do not duplicate side effects.
- Outbox/events published after commit.
- Reconciliation jobs to detect out-of-sync downstream services.

Logic example:

    applyAccountChange(request):
        current = loadAccountForUpdate(request.accountId)
        require current.status permits modification
        require request.version == current.version
        require request.snapshotFingerprint == approvedFingerprint
        require authorizationStillValid(request.actor, current, request.change)
        require proofingAndApprovalStillValid(request)

        updated = applyAllowedFields(current, request.change)
        updated.version = current.version + 1

        commitAccountAndAuditAtomically(updated, request)
        publishOutboxEventsAfterCommit(request.id)

This is illustrative pseudocode. Do not perform network calls to an IdP, mail provider, or session service inside long database transactions. Write outbox/events after commit and retry downstream updates with explicit state.

### 11.2. TOCTOU: check before applying

Time-of-check to time-of-use bugs occur when conditions hold during verification but change before application. For example, an approver loses their role after approving a request but before the credential activates.

For sensitive changes, recheck immediately before commit:
- Whether actor/approver still holds authority per policy.
- Whether the account has been suspended/disabled.
- That target and tenant still match.
- That the snapshot has not changed.
- That challenges and approvals remain valid and unconsumed.
- That credential proofs still match the request.
- That no new incident flag requires a hold.

### 11.3. Event ordering and idempotency

Account events can arrive late or repeat. For example, an "email changed" event arrives after an "account disabled" event. Consumers must not re-enable an account simply because an older event arrived.

Use event IDs, aggregate versions, `occurred-at`, and idempotency keys. Consumers ignore stale versions, handle duplicates safely, and use dead-letter/reconciliation queues for persistent errors. Never rely solely on client timestamps for ordering.

## 12. Notifications, delays, and reversibility

Sensitive changes require notifying the account owner via a previously verified channel. A newly added channel is not a sufficiently independent channel to report that it was just added.

Notifications should state:
- Modified account/tenant.
- Change type and timestamp.
- Pending or applied status.
- Device or actor details at an appropriate safety level.
- Request/ticket reference.
- How to report if the user did not request it.

Never include passwords, OTPs, recovery codes, private keys, or tokens in notifications.

### 12.1. Delays for high-risk changes

Some changes can apply after a waiting period, such as changing a recovery channel or removing an old authenticator. Delays give the account owner a window to detect and dispute tampering. However, delays do not replace verification or approval, and they do not fit every scenario.

If an active incident is underway, an immediate hold may be needed instead of waiting. For legitimate urgent changes, policy can provide a dedicated expedited path with explicit approval and audit.

### 12.2. Reversal and rollback

Not every change is fully reversible. Options include:
- Canceling a pending change before it applies.
- Restoring the old value if still valid and not reassigned to someone else.
- Revoking newly added credentials and requiring re-enrollment.
- Revoking sessions/tokens spawned by an erroneous change.
- Restoring roles/memberships from an audit snapshot after verifying authority.
- Opening an incident if data was accessed or shared.

Rollback must be recorded as a new audited change, never by erasing historical trails. For emails/usernames, the old value may have been reused; never rebind it without checking collisions and ownership.

## 13. Auditing and protecting account data

Every modification must produce an audit event sufficient to reconstruct actor, target, reason, decision, and outcome.

Illustrative event:

    {
      "event_id": "evt-4c21",
      "occurred_at": "2026-11-22T06:30:00Z",
      "request_id": "chg-91ab",
      "actor_id": "staff-27",
      "target_account_id": "acct-57",
      "tenant_id": "org-7",
      "action": "account.recovery_email.change",
      "field": "recovery_email",
      "old_value_reference": "masked-or-protected-reference",
      "new_value_reference": "masked-or-protected-reference",
      "approval_id": "apr-93a1",
      "policy_version": "account-change-v4",
      "result": "applied"
    }

Never log secrets, passwords, OTPs, TOTP seeds, private keys, recovery codes, session cookies, access tokens, or refresh tokens. For emails/phones, record only masked values or protected references when needed for investigation.

Audit records should be stored where the actor modifying the account cannot alter or delete them. Access to query and export audits must also be controlled.

### 13.1. Critical audit fields

- Event ID, request ID, and correlation ID.
- Actor identity, role, and tenant.
- Stable target account ID.
- Changed field/action and reason.
- Minimal necessary old/new values.
- Proofing, step-up, and approval references.
- Policy version, risk decision, and timestamp.
- Before/after versions, downstream results, and rollback status.
- Request origin and device/context if there is an explicit security purpose.

## 14. APIs and field-level permissions

Never provide a single API letting clients submit an entire account object and overwrite fields arbitrarily. Use purpose-specific operations, schema allowlists, and per-field-group authorization.

Conceptual endpoint examples:

    PATCH /v1/me/profile
    POST  /v1/me/login-email/change-requests
    POST  /v1/me/recovery-methods
    POST  /v1/me/authenticators/enrollments
    DELETE /v1/me/authenticators/{credentialId}
    POST  /v1/admin/accounts/{accountId}/suspend
    POST  /v1/admin/accounts/{accountId}/roles/change-requests

The server must:
- Allowlist modifiable fields on each endpoint.
- Reject system fields such as account ID, tenant owner, role, or status unless the actor is authorized.
- Validate formats and business constraints.
- Resolve the target from session/route and policy, never trusting a target chosen in the request body.
- Check CSRF when using cookie authentication.
- Rate limit email/phone verification and enrollment.
- Use idempotency keys for side-effecting operations.
- Return errors that do not reveal account existence or other users' data.

## 15. Threat model for account modification

| Threat | How it occurs | Impact | Controls |
| --- | --- | --- | --- |
| **Account takeover via recovery** | Attacker hijacks session and replaces recovery email/phone. | Persistent account recovery path. | Step-up with existing method, verify new channel, notify old channel, delay/review. |
| **Authenticator injection** | Attacker adds their own passkey/TOTP to a hijacked account. | Attacker holds persistent independent credential. | Re-auth, registration ceremony, pending state, risk-based approval, and notification. |
| **Self-privilege escalation** | User adds roles or alters tenant/owner fields. | Administrative privilege escalation. | Field-level authorization, independent approval, server-side authority checks. |
| **Identity linking takeover** | Auto-linking IdP on matching email. | Account takeover or wrongful identity merge. | Issuer/subject mapping, proof of control over target account, review. |
| **Tenant confusion** | Modifying an account in another tenant or mis-scoped events. | Cross-tenant access. | Tenant-scoped authorization, immutable target binding, and audit. |
| **Stale session after disable** | Account disabled while old sessions/tokens remain active. | Continued access after losing rights. | Revoke sessions/grants, account status check, token lifetime/revocation. |
| **Approval replay** | Reusing an old approval for another credential/role. | Executing unapproved modifications. | Snapshot fingerprint, TTL, one-time approval, and atomic consume. |
| **Race/TOCTOU** | Authority or target changes between check and commit. | Applying an invalid modification. | Recheck, versioning, transactions, and conditional updates. |
| **Enumeration** | API leaks account existence via differing errors. | Harvesting user lists. | Consistent responses, rate limits, and access controls. |
| **Audit tampering** | Actor edits or deletes modification logs. | Loss of investigation and accountability. | Separate append-only audit store and access reviews. |

## 16. Practical scenario: attacker replaces recovery email after session hijack

**Context:** Employee Binh signs in on a personal computer and leaves the session open. An attacker steals the session cookie via a client-side vulnerability. The attacker visits account settings, changes the recovery email to their own mailbox, verifies the new mailbox, then requests a password reset and deletes the old passkey.

**Analysis:**

1. A valid session cookie proves the server accepts the session, but does not guarantee Binh sent the request.
2. Verifying the new mailbox only proves the attacker controls the new address.
3. Without requiring re-authentication using an existing authenticator, the attacker can swap the recovery path.
4. Without notifying the old channel, Binh has a hard time noticing.
5. If recovery replacement and passkey deletion take effect immediately, the attacker retains control even after the original session is revoked.

**Redesign:**

- Require step-up using a previously registered passkey before modifying recovery methods.
- Bind the request to the account, new value, and transaction ID; verify the new mailbox within a short window.
- Keep the old recovery email active during the pending window if policy permits.
- Send notification to the old verified channel with a dispute mechanism.
- Disallow removing the last authenticator unless an already-activated replacement method exists.
- Apply a delay/review for high-risk changes.
- Upon signs of compromise, revoke sessions/tokens, cancel pending changes, and initiate incident response.
- Record comprehensive audits without storing cookies, tokens, or verification codes.

**Question:** If Binh no longer has the old passkey due to losing the device, should changing the recovery email be allowed via an OTP sent to the new email? No. Route to authoritative recovery proofing, independent verification commensurate with risk, and apply corresponding approval/delay. If control over the account cannot be proven, hold the change in pending or reject it.

## 17. Account modification design checklist

- [ ] Distinguish identity, account, login identifier, credential, session, and authorization.
- [ ] Define the authoritative source for each field and which actors may modify it.
- [ ] Classify changes by impact: profile, login, recovery, authenticator, federation, role, tenant, and status.
- [ ] Verify actor, target account, tenant, and field-level authorization server-side.
- [ ] Require re-authentication/step-up based on sensitivity and freshness.
- [ ] Verify control of new values via separate challenges; never let a new channel self-verify.
- [ ] Keep login identifiers separate from internal account IDs; never use email as an immutable identity key.
- [ ] Never auto-link identities by email alone; bind issuer/subject and proof of control.
- [ ] Add authenticators via standard ceremonies; never store private keys or seeds in logs.
- [ ] Protect recovery methods as critical authentication paths.
- [ ] Separate requester, verifier, approver, and executor for privileged changes.
- [ ] Bind approvals to snapshot/fingerprint, TTL, and single-use consumption.
- [ ] Use pending states, verification, notifications, and appropriate delays before activation.
- [ ] Apply changes atomically with version/ETag, idempotency, and concurrency control.
- [ ] Recheck authority, account state, target, and policy immediately prior to commit.
- [ ] On disable/suspend, handle sessions, refresh tokens, API keys, and credentials per policy.
- [ ] Never automatically re-enable revoked credentials upon account reactivation.
- [ ] Record immutable or append-only audits; never log passwords, OTPs, tokens, cookies, or private keys.
- [ ] Send notifications to previously verified channels for sensitive changes.
- [ ] Test recovery takeover, authenticator injection, self-escalation, tenant confusion, approval replay, and race conditions.

## 18. Self-check questions

**1. What is account modification?**  
It is the controlled change of attributes, credentials, identity links, permissions, or status of an account during its operational lifecycle.

**2. Why is a valid session insufficient to change a recovery method?**  
A session can be stolen or authenticated long ago. Changing recovery creates an account takeover vector, so it requires step-up via a trusted method and proof of control.

**3. Should email be an immutable identity key?**  
No. Emails can change or be reassigned. Use stable internal account IDs and issuer/subject mappings per policy.

**4. Does verifying a new email prove the requester owns the account?**  
No. It only proves access to the new address; independent verification of control over the current account is required.

**5. Why is a pending state needed for email or authenticator changes?**  
To avoid activating unverified or unapproved values, and to allow cancellation if the challenge expires or risk is detected.

**6. Can someone self-assign an admin role simply because they signed in successfully?**  
No. Authentication verifies the subject; role changes require authorization and approval per authority rules.

**7. Does disabling an account require revoking sessions?**  
Usually yes, depending on policy and urgency. Otherwise, old sessions or tokens can retain access after the account loses authorization.

**8. Can an old approval be reused for a different credential?**  
No. Approvals must bind to the request snapshot/fingerprint, target, tenant, and specific credential; changing details requires re-review.

**9. How do you prevent two admins from overwriting each other's changes?**  
Use versions/ETags, conditional updates, transactions, and snapshot checks before commit; handle duplicate/out-of-order events.

**10. What data must account modification audits protect?**  
Log actor, target, field/action, time, approval, and outcome; never log passwords, OTPs, recovery codes, private keys, cookies, or tokens.

**Takeaway:** Account modification is part of identity security. Determine the right authority and target, classify field risk, require appropriate evidence, bind approvals to specific changes, apply atomically, and notify via independent channels. Whenever an account or its permissions change, review related sessions, tokens, authenticators, and identity links so the new state is enforced consistently across the entire system.
