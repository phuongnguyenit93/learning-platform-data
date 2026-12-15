# User activation — Secure account activation

## 1. What is user activation?

**User activation** is the process of transitioning a new account from a pending state to a state where it is permitted to participate in authentication flows and use services according to policy. Before activation, the account may already have been created via registration, an organizational invitation, or a provisioning system, but it has not yet completed mandatory conditions such as email verification, invitation acceptance, or initial setup steps.

For example, a new employee is invited by an administrator to an internal portal. The system creates an account record in a pending state, sends an invitation to the corporate address recorded in HR records, and asks the recipient to confirm. When the recipient completes verification, the system checks that the invitation is still valid, matches the right account, and belongs to the right organization, then activates the account per policy. The user proceeds to set up a passkey or MFA before accessing sensitive functions.

In the **Account lifecycle** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, user activation connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners should understand activation as a controlled state transition, modeling trust boundaries and defending against phishing, replay, registration abuse, and account takeover.

**Activating an account does not by itself prove legal identity, nor does it automatically mean the user is signed in.** Email verification only shows that the actor had access to the mailbox at the time of verification. Authentication verifies the subject at sign-in; authorization decides what the subject is allowed to do.

## 2. Distinguishing activation, registration, verification, and authentication

These steps often appear close together in the account lifecycle but serve different purposes:

| Concept | Goal | Example |
| --- | --- | --- |
| **Registration** | Create a new account request or record. | User fills in name, email, and registration details. |
| **Verification** | Verify a specific attribute or piece of evidence. | Verify mailbox access using a one-time link. |
| **Activation** | Transition the account to a state permitted to proceed per policy. | Activate the account after the invitation is accepted. |
| **Authentication** | Verify the subject signing in. | User proves identity with a passkey or password + MFA. |
| **Authorization** | Decide permissions on resources and actions. | Employee may only access data in their own tenant. |
| **Identity proofing** | Verify identity to a defined assurance level. | Cross-check HR records or an in-person verification process. |

An account may be created but not yet active; it may be active without a password or passkey yet; or it may be active and then suspended due to risk. Do not collapse everything into a single boolean flag if the system needs to distinguish state and reason.

### Email verification does not equal identity verification

A user clicking a link sent to an email proves access to the mailbox or delivery channel at that moment. It does not prove:

- The mailbox legally belongs to a specific individual.
- The user is an employee currently authorized by the organization.
- The user is authorized for a specific tenant or group.
- The mailbox has not been compromised or forwarded.
- The person clicking the link is the person who initiated registration.

Therefore, applications must combine email verification with invitations, provisioning, identity proofing, or appropriate policy for high-risk accounts.

## 3. Account creation and activation models

Accounts can originate from multiple sources:

| Model | Who initiates? | Common activation conditions |
| --- | --- | --- |
| **Self-service registration** | User | Verify contact channel, accept terms, and complete mandatory protection steps. |
| **Invitation-based** | Admin, manager, or user authorized to invite | Accept invitation bound to the right recipient, tenant, and role. |
| **Workforce provisioning** | HR/IdP/SCIM or HR management system | Authoritative source confirms user eligibility; user completes bootstrap. |
| **Partner/customer provisioning** | Partner or business system | Verify organization, contract, domain, and representative per policy. |
| **Administrator-created** | Administrator | Approval, audit logging, and secure credential bootstrap. |

Do not use the same flow for every account type. Self-registered customer accounts may require email verification; employee accounts need linking to HR records and tenant; administrative accounts require approval and strong phishing-resistant methods.

### Email domain is not sufficient evidence to grant permissions

Having an email ending with a company domain does not by itself prove the user is an employee or allowed into every application. A domain may include contractors, former employees, aliases, or shared mailboxes. Check membership from an authoritative source and enforce least privilege.

## 4. Account statuses and state machine

A state model may include:

| Status | Meaning | Sign-in allowed? |
| --- | --- | --- |
| **Invited** | An invitation is waiting for recipient acceptance. | No, except a restricted invitation page. |
| **Pending verification** | Account created, mandatory verification condition not yet met. | No access to protected resources. |
| **Pending setup** | Initial step verified, bootstrap such as credential/MFA still required. | Limited setup flow only. |
| **Active** | Account-level conditions met to sign in per policy. | Yes, if authentication succeeds. |
| **Suspended** | Temporarily paused due to policy, risk, or admin decision. | No, or restricted per policy. |
| **Disabled** | Account is disabled. | No. |
| **Expired** | Invitation or time-limited access has expired. | No via the corresponding flow. |
| **Deprovisioned** | Authoritative source revoked the relationship/account. | No; associated sessions and credentials must be handled. |

~~~mermaid
stateDiagram-v2
    [*] --> Invited: Create invitation
    [*] --> PendingVerification: Register
    Invited --> PendingVerification: Accept invitation
    PendingVerification --> PendingSetup: Verify initial conditions
    PendingVerification --> Expired: Expire
    PendingSetup --> Active: Complete bootstrap
    PendingSetup --> Suspended: Policy violation / risk
    Active --> Suspended: Suspend
    Active --> Disabled: Admin disable
    Active --> Deprovisioned: Authoritative source revoke
    Suspended --> Active: Controlled lift
    Disabled --> Active: Approved reactivation
    Expired --> [*]
    Deprovisioned --> [*]
~~~

This is a reference model; systems may define their own states. What matters is that every state transition has clear conditions, authorized actors, audit events, and impacts on sessions/tokens. Never let the client send a new status directly in a request.

### Account status differs from authentication status

An account may be active while the user has not authenticated. Conversely, a user may have authenticated successfully at the IdP, yet the RP must reject them because the account is suspended or tenant membership was revoked. Every request must check current account status and policy, rather than trusting an old session alone.

## 5. General activation flow

A secure activation flow typically includes:

1. **Create:** create a record in invited/pending state with minimal data.
2. **Bind:** bind the account to a verified tenant, invitation, or provisioning source.
3. **Issue:** create an activation transaction/token with high entropy, purpose, and expiry.
4. **Deliver:** send instructions through the designated appropriate channel.
5. **Verify:** recipient actively confirms; server checks token, transaction, and conditions.
6. **Activate/setup:** transition state atomically or move to `pending setup`.
7. **Protect:** configure credential/MFA per policy before granting sensitive permissions.
8. **Notify/audit:** notify and record the change.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Account service
    participant D as Account store
    participant N as Notification service
    U->>B: Register or open invitation
    B->>A: Request account creation/acceptance
    A->>A: Check policy, tenant, and inviter permission
    A->>D: Create pending account + activation transaction
    A->>N: Send link/code via appropriate channel
    N-->>U: Activation instructions
    U->>B: Open link and confirm
    B->>A: POST transaction + token + CSRF binding
    A->>A: Check purpose, expiry, replay, and recipient
    A->>D: Consume token and transition state atomically
    A-->>B: Active or pending setup
    A->>N: Send result notification
~~~

Not every account needs an email link. With workforce provisioning, the authoritative source can create a `pending setup` account; the user registers a passkey via the organization's bootstrap flow. Regardless of the model, the server must verify the source and conditions before transitioning state.

## 6. Activation tokens and invitation tokens

An activation token is a bearer secret: anyone holding the token can attempt the action it permits. Therefore, the token must be protected like a credential:

- Generated via CSPRNG with sufficient entropy.
- Bound to a specific account, tenant, purpose, and transaction.
- Short-lived, attempt-limited, and single-use.
- Store a verifier/hash of the token on the server if architecture permits.
- Never place tokens in logs, analytics, crash reports, or support tickets.
- Never allow an activation token to reset passwords, add passkeys, or change email.
- Revoke old tokens when issuing a new token or when an invitation is canceled.

Invitation tokens must also be bound to the recipient, organization, invited role, and authorized inviter. Never reuse a shared token for multiple people or multiple acceptances.

### A token is not a session

An activation token authorizes only a limited operation, such as confirming an invitation or verifying a contact channel. It should not automatically become a full authenticated session. After activation, the user must authenticate with an established credential or continue bootstrap per policy.

## 7. Activation links and email security scanners

Some email systems automatically open URLs to check for phishing or malware. If the server activates the account immediately upon receiving a `GET` request, a scanner could consume the token before the user does.

Secure design:

1. `GET` only displays a confirmation page and performs preliminary checks; it makes no state change.
2. The page explains the account/organization or invitation purpose at an appropriate level.
3. The user actively clicks a confirmation button.
4. The browser sends a `POST` with CSRF binding and a transaction reference.
5. The server verifies the token, recipient, purpose, expiry, and state.
6. The server consumes the token and updates state atomically.

Pages handling tokens require:

- HTTPS and HSTS per system configuration.
- `Referrer-Policy` restricting URL leakage.
- No unnecessary analytics, ads, or third-party scripts loaded.
- Token redaction at reverse proxies, access logs, APM, and error reporting.
- Not keeping the token in the DOM longer than needed.

Do not perform activation via `GET`. Do not forward the token to an arbitrary URL after verification; if redirecting, use a safe session/transaction reference and strip sensitive data from the URL.

## 8. Email and phone number verification

### Email verification

Email verification proves mailbox access at the time of verification. A flow typically has a one-time token, expiration, account binding, and result notification. The system must normalize emails consistently while avoiding arbitrary transformations of the local-part based on provider-specific rules.

Key considerations:

- Handle internationalized domain names (IDN) and domain comparisons using standard libraries.
- Do not strip dots or `+tag` suffixes from the local-part; that behavior is not universal.
- Avoid exposing full email addresses in public UIs or responses.
- When changing email after activation, use a dedicated email-change flow with step-up and verification of the new address.
- Do not allow a newly added email to retroactively verify ownership of the old account.

### SMS/phone verification

SMS OTP can verify the ability to receive messages on a phone number at that moment. It carries risks of SIM swapping, forwarding, phishing, and carrier dependency. Do not treat SMS as strong identity proof or a phishing-resistant method.

OTPs must be short-lived, rate-limited for attempts/resends, and bound to the right account/purpose. Do not send codes to a phone number modified by the client in the same transaction without verifying authorization to make that change.

## 9. Invitation-based activation

For organizational accounts, an invitation should clearly state:

- Inviting organization/tenant.
- Application or access scope.
- Proposed role/permissions.
- Person or system that created the invitation.
- Intended recipient and expiration.
- Contact instructions if the invitation is unexpected.

### Server-side checks

- Is the inviter authorized to invite users into the right tenant?
- Are the role/scope within what the inviter is permitted to grant?
- Does the recipient's email/subject match the invitation?
- Is the invitation still pending, unexpired, and unrevoked?
- Does the account exist in another tenant or is there an identity conflict to resolve?
- Must the recipient complete identity proofing or MFA bootstrap?

Do not let an inviter grant permissions higher than their own. Do not treat anyone who knows the invitation URL as authorized to join the tenant unless the token binds recipient and scope.

### Accepting an invitation

The recipient must verify their channel/identity per policy before accepting. If an account already exists, the system must authenticate the existing account and link membership to the right tenant. Do not create a duplicate account merely because display emails look similar; nor auto-merge accounts based solely on email.

## 10. Workforce provisioning and activation

In enterprise environments, accounts may be created by HR, directory, IdP, or SCIM provisioning. The authoritative source can supply employment status, department, manager, tenant, and groups.

Principles:

- Identify the authoritative source for each attribute; do not let users edit HR-managed attributes.
- Provisioning create/update/disable must authenticate the source and verify permissions.
- Newcomer activation may require completing bootstrap such as passkey/MFA, setting a recovery method, and accepting policy.
- Do not grant production permissions merely because a record was provisioned.
- When the authoritative source sends disable/deprovision, handle associated sessions, refresh tokens, and credentials per policy.
- Idempotency and event ordering must be handled so retried messages do not create duplicate accounts or revert newer state.

### SCIM and user status

SCIM can carry user status such as active/inactive along with provisioning attributes. Applications must understand the source semantics and map them to their internal state machine. Never use a single `active` field to infer that a user has verified email, enrolled MFA, or completed authentication.

## 11. Credential bootstrap after activation

Once activation conditions are met, the user may need to establish credentials:

| Credential | Secure bootstrap |
| --- | --- |
| **Password** | Set over HTTPS, dedicated password hashing, check weak/breached passwords, never email passwords. |
| **Passkey** | WebAuthn registration with a fresh challenge, correct origin/RP ID, and user presence/verification per policy. |
| **TOTP** | Generate a dedicated secret, display provisioning QR inside the right session, activate only after code verification. |
| **Security key** | Register credential via WebAuthn, verify challenge, and store public key. |
| **Client certificate** | Provision private key in an appropriate environment, verify certificate chain, subject/SAN, and PKI policy. |
| **Recovery codes** | Generate single-use random codes, display once, and store verifiers securely. |

### Never let an activation link become a long-lived credential

An activation token has its own expiration and purpose. After the user confirms, the token must be consumed; the user proceeds to register new credentials in a separate transaction. Do not reuse an activation token as a password reset token or bearer session.

### MFA bootstrap for sensitive accounts

Administrative accounts, financial accounts, or accounts accessing sensitive data may be required to register passkeys/MFA before being granted application access. If MFA enrollment fails, keep the account in `pending setup` or a restricted state; never bypass policy just to complete activation.

## 12. Activation does not automatically sign the user in

After clicking an activation link, the user may be sent to a login page or setup page. Holding an activation token does not prove they completed authentication:

- The token could have been forwarded or extracted from a mailbox.
- Email might be open on a shared device.
- The person clicking the link might not be the one who initiated registration.
- Activation only verifies one condition; it does not prove a current password or passkey.

Some products implement passwordless magic-link sign-in, which is a separate authentication flow. If used, it must apply full sign-in semantics, transaction binding, expiry, one-time use, session issuance, and risk controls—not simply be called activation.

After activation, if a limited bootstrap session is created automatically, that session must have very narrow scope, short lifetime, and no access to protected resources until authentication/MFA policy is satisfied.

## 13. Preventing account enumeration and activation abuse

Attackers can use registration/invitation/resend endpoints to probe accounts, spam email/SMS, or squat usernames:

- Return generic public responses for existing/non-existing accounts where appropriate.
- Rate limit by normalized identifier, IP/ASN, device, client, and globally.
- Enforce cooldowns and maximum resend counts.
- Do not allow unlimited resends or sending OTPs to arbitrary addresses.
- Use CAPTCHA/risk challenges as an anti-automation layer with accessible alternatives; never treat them as proof of identity.
- Do not expose another person's activation or credential status.
- Detect bulk invitations, spoofed domains, and anomalous account creation.
- Block self-inviting or granting roles beyond one's privileges.

Do not permanently lock an account solely because of repeated activation requests. An attacker could intentionally spam or expire a victim's invitations. Use throttling and a controlled invitation re-issuance flow.

## 14. Race conditions, replay, and idempotency

Activation may receive concurrent requests from the user, link scanners, network retries, or multiple server instances. If the token is not consumed atomically, the same token could activate multiple times or leave inconsistent state.

Invariants:

- A token belongs to only one account, tenant, purpose, and transaction.
- A token can be consumed only once.
- Only one valid state transition is committed.
- Account activation grants no roles/scopes beyond the verified invitation/provisioning.
- Retries after commit return an idempotent result without creating extra sessions or credentials.
- Expired/canceled transactions cannot return to active state via an old token.

Use database transactions, unique constraints, compare-and-swap, or appropriate atomic state transition mechanisms. Never rely on separate "is it used?" check and update operations vulnerable to races.

## 15. Notifications and protecting the account owner

After activation completes, the system should send a notification via a verified channel or organization-provisioned channel:

- The account has been activated.
- Associated tenant/organization and application.
- Timestamp and metadata-level type of bootstrap completed.
- Instructions to report if the user did not perform it.
- Link to the official session/credential management page.

Do not send passwords, OTPs, recovery codes, private keys, activation tokens, or provisioning QR codes in post-use notifications. If notification delivery fails, log the error and retry in a controlled manner; do not blindly roll back committed account state.

For unexpected invitations, recipients need a way to decline or report them. Do not force recipients to sign in to view invitation details if doing so exposes tenant or organizational information to unrelated parties.

## 16. Sessions, tokens, and account state after activation

Activation changes account-level state, while sessions and tokens have their own lifecycles:

| Asset | Principle |
| --- | --- |
| **Activation token** | Consume/revoke upon completion; do not reuse for authentication. |
| **Invitation** | Mark accepted/revoked/expired; disallow reuse. |
| **Pending setup transaction** | Allow only necessary bootstrap; short TTL and restricted permissions. |
| **Authenticated session** | Create only after policy-compliant authentication; rotate session ID after login. |
| **Access/refresh token** | Issue only per grant and policy; bind correct audience/scope/client. |
| **New credential** | Active only after registration/verification completes. |
| **Account state** | Checked at critical access points; do not trust stale cookies alone. |

If an account is suspended or deprovisioned after activation, applications must block new requests and handle existing sessions/tokens per policy. Do not let sessions live indefinitely simply because the account was once active.

## 17. Attacks targeting user activation

| Risk | Scenario | Countermeasure |
| --- | --- | --- |
| **Activation token theft** | Token leaked in URL, logs, Referer, or analytics. | HTTPS, Referrer-Policy, redaction, short TTL, and one-time use. |
| **Link scanner consumption** | Email scanner opens `GET` and activates before the user. | `GET` only renders; active `POST` consumes the token. |
| **Invitation hijacking** | Someone grabs the invitation URL and accepts for the recipient. | Recipient binding, purpose-bound token, channel and tenant verification. |
| **Account enumeration** | Endpoint reveals whether an email/account exists. | Generic responses, rate limits, and timing/status checks. |
| **Registration spam** | Attacker creates bulk accounts/invitations or sends OTPs. | Multi-dimensional throttling, abuse detection, and quotas. |
| **Role escalation** | Inviter grants excessive roles or client tampers with role. | Server-side authorization, role allowlist, and least privilege. |
| **Domain confusion** | Same-domain email treated as sufficient to join a tenant. | Check membership from authoritative source. |
| **Replay** | Used activation token is resubmitted. | Atomic consume, expiry, and transaction status. |
| **Race condition** | Two concurrent requests activate or accept an invitation. | Atomic state transition and idempotency. |
| **Session confusion** | Activation token used as a bearer session. | Separate token purposes; do not issue full session. |
| **Bootstrap downgrade** | Sensitive account skips MFA because activation errored. | Keep pending setup and assurance floor. |
| **Provisioning replay/order** | Older message overwrites newer account state. | Event versioning, source authority, and idempotent processing. |
| **Notification tampering** | Attacker changes channel to receive activation alerts. | Pre-verified channels, audit, and step-up on channel change. |

## 18. Pseudocode: one-time token activation

The pseudocode below illustrates conceptual logic and does not replace vetted cryptographic libraries or transaction systems:

~~~text
requestActivation(identifier, requestContext):
    applyRegistrationAndResendLimits(identifier, requestContext)
    account = lookupEligiblePendingAccount(identifier)

    if account exists:
        tx = createTransaction(
            accountId = account.id,
            tenantId = account.tenantId,
            purpose = "activate_account",
            recipientBinding = verifiedExpectedRecipient(account),
            expiresAt = shortExpiry(),
            status = "pending"
        )
        token = generateHighEntropyToken()
        storeTokenVerifierBoundToTransaction(token, tx)
        sendActivationInstructionToExpectedChannel(account, token)

    return genericPublicResponse()

confirmActivation(txId, token, csrfProof):
    tx = loadTransaction(txId)
    require tx.status == "pending"
    require tx.notExpired
    require csrfProofMatchesCurrentBrowserTransaction(csrfProof, tx)
    require tokenVerifierMatches(token, tx)
    require tx.purpose == "activate_account"
    require recipientBindingStillValid(tx)
    require tenantAndInvitationPolicyStillAllows(tx)

    atomically:
        consumeActivationToken(tx)
        markTransaction(tx, "consumed")
        transitionAccountAccordingToPolicy(tx.accountId)
        markInvitationAcceptedIfApplicable(tx)

    notifyPreviouslyVerifiedChannel(tx.accountId)
    return activationSuccessOrPendingSetup()
~~~

In production implementations:

- Tokens must have high entropy, be stored as verifiers/hashes, and never appear in logs.
- `GET` must not call `confirmActivation`; confirmation requires an intentional `POST`.
- State transitions and token consumption must be atomic.
- Transactions must re-check account/tenant/invitation state before commit.
- Retries after commit must return an idempotent result.
- Activation must not directly create a full authenticated session or grant roles outside policy.

## 19. Practical scenario: new employee invitation

An administrator invites a new employee into the company tenant with permission to view internal documents. The HR system is the authoritative source confirming the employee and corporate email address.

### Checks before sending the invitation

| Check | Condition |
| --- | --- |
| Inviter | Authorized to invite into the specific tenant. |
| Recipient | Matches verified HR record. |
| Tenant | Organization is active and allows onboarding. |
| Role | Within the scope the inviter is allowed to grant. |
| Invitation | Pending, with expiry and a unique token. |
| Audit | Record inviter, timestamp, tenant, and proposed role. |

### When the recipient accepts

1. Open the HTTPS page from the invitation link.
2. View the organization name and invited permissions.
3. Actively confirm; the server checks token, recipient binding, expiry, and transaction.
4. The system links membership to the right principal; it never auto-merges accounts solely on matching email.
5. Transition the account to `pending setup` if passkey/MFA registration is required.
6. After bootstrap, the user signs in with their own credentials.
7. The system records an audit event and sends a notification.

If the invitation is forwarded to someone else, recipient binding or identity verification must block the wrong recipient from accepting. If the employee leaves the company before accepting, HR/IdP provisioning must be able to revoke the invitation and prevent activation.

## 20. Testing user activation

| Scenario | Expected outcome |
| --- | --- |
| Pending account and valid, unexpired token | Transition state per policy; token is consumed. |
| Wrong, expired, or already-used token | Reject; account does not become active from that request. |
| Activation token used for password reset | Reject due to purpose mismatch. |
| Email scanner issues `GET` | Token not consumed, account not activated. |
| User actively submits `POST` confirmation | Verify CSRF, recipient, purpose, and state before commit. |
| Invitation revoked prior to acceptance | Reject even if token has not expired. |
| Recipient differs from recipient binding | Reject or require verification flow for the right person. |
| Inviter lacks authority for role | Do not create invitation or grant that role. |
| Client tampers with tenant/role/account ID | Server ignores or rejects; no unauthorized data change. |
| Two concurrent accept requests | Only one state transition succeeds; retry is idempotent. |
| Account already active | No extra credentials/sessions created outside policy; safe response returned. |
| Account disabled/deprovisioned | Cannot be activated from an old invitation. |
| Non-existent email/phone | Public response does not leak account enumeration. |
| Repeated resends | Rate limit/cooldown; old tokens handled per policy. |
| Notification service error | Log and retry; do not blindly roll back or falsely report sent. |
| MFA bootstrap incomplete | Account stays pending setup/limited; no access to MFA-required features. |
| Late-arriving old provisioning event | Does not overwrite newer state; use version/source authority. |
| Activation token appears in logs | Test must fail; token is redacted. |

### Operational and privacy testing

- Test that email normalization, IDNs, and aliases are not wrongly merged.
- Check status codes, response bodies, redirects, and timing for enumeration.
- Test that invitations can be revoked and expire.
- Verify logs/traces contain no tokens, OTPs, passwords, or QR codes.
- Verify notifications go to the right verified channel.
- Test support for users declining unexpected invitations.
- Verify account status is enforced consistently across APIs, UI, and background jobs.

## 21. User activation design checklist

- [ ] Distinguish registration, verification, activation, authentication, and authorization.
- [ ] Select self-service, invitation, or provisioning model by account type.
- [ ] Identify authoritative sources for principal, tenant, membership, and employment status.
- [ ] State machine has explicit states and transitions; client cannot alter state directly.
- [ ] Activation/invitation tokens have high entropy, purpose/account/tenant binding, TTL, and one-time use.
- [ ] Store token verifiers/hashes; redact across logs, analytics, proxies, and APM.
- [ ] `GET` only renders; active `POST` consumes token and updates state.
- [ ] Prevent account enumeration across registration, activation, resend, and recovery endpoints.
- [ ] Rate limits and quotas per identifier, source, client, and globally.
- [ ] Invitations bind recipient, inviter, tenant, role, and expiry.
- [ ] Never grant roles exceeding inviter authority; apply least privilege.
- [ ] Email/phone verification is never treated as identity proofing or phishing-resistant MFA.
- [ ] New credentials activate only after verified bootstrap/registration.
- [ ] Never turn an activation token into a full authenticated session or multi-purpose token.
- [ ] Send notifications via verified channels and audit changes.
- [ ] Handle retries, replays, race conditions, and provisioning event ordering.
- [ ] Disabled/deprovisioned accounts cannot be activated with old invitations.
- [ ] Enforce session/token checks and authorization against current account state.

## 22. Self-check questions

**Question 1.** How does activation differ from authentication?

**Hint:** Activation transitions account state after initial conditions are met; authentication verifies the subject during a sign-in attempt. An activation link alone does not establish full login evidence.

**Question 2.** What does clicking an email verification link prove?

**Hint:** It proves access to the mailbox/channel at the time of verification, not legal identity or authorization to join a tenant.

**Question 3.** Why should `GET` not activate an account?

**Hint:** Email scanners or link previews can automatically open links. An explicit `POST` confirmation and atomic token consumption are needed.

**Question 4.** Why must an invitation token be bound to recipient and tenant?

**Hint:** To prevent URL forwarding or using the token to join the wrong organization or account.

**Question 5.** Does an active account mean the user is signed in and authorized for everything?

**Hint:** No. Authentication and authorization are separate steps; an account can be active without a session or without a role on a resource.

**Question 6.** Why not automatically merge two accounts just because their emails match?

**Hint:** Emails can change, be reassigned, or be unverified; identity linking requires issuer/subject and an authenticated workflow.

**Question 7.** When HR deprovisions an employee, why must sessions and tokens be handled?

**Hint:** Changing account status does not automatically invalidate already-issued sessions/tokens; verifiers must enforce revocation per policy.

## 23. Takeaways

**User activation is a controlled account state transition sitting between account creation and policy-governed service usage.** Systems must distinguish registration, verification, activation, authentication, and authorization; identify authoritative sources; use short-lived, purpose-bound, single-use activation/invitation tokens; avoid activation via `GET`; defend against enumeration, replay, spam, and role escalation; and require appropriate credential/MFA bootstrap before granting sensitive permissions. Account state, credentials, sessions, and tokens have independent lifecycles, so they must be checked and revoked consistently when invitations expire, accounts are suspended, or provisioning sources deprovision a user.
