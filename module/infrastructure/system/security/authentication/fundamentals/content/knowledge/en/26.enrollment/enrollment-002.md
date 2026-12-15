# User enrollment — Secure user identity registration and setup

> **Chapter:** Enrollment  
> **Topic:** User enrollment

**User enrollment** is the process of onboarding a new user into an identity system: receiving the registration request, verifying required information, creating or linking an account, setting up initial authentication methods, and activating access according to policy. Enrollment is the starting point of the identity lifecycle; if this process is weak, an attacker can create fake accounts, hijack another person's account, register credentials they control, or self-assign privileges within an organization.

Account registration is not merely collecting an email and password. A system must determine **who is registering and at what level of assurance, which tenant/organization they are permitted to join, how credentials are bound to the account, and who can modify or revoke those bindings**. Verification strength must match risk and intended use; email verification proves mailbox access at the time of the check, not legal identity or organizational membership.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting enrollment with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, SSO, account linking, and recovery. The focus is on modeling trust boundaries in registration, preventing identity appropriation, protecting enrollment tokens, establishing credentials securely, and managing the account lifecycle.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish account registration, identity proofing, credential enrollment, authentication, and authorization.
2. Select a verification level suited to the account's purpose and the impact if the identity is spoofed.
3. Design registration flows incorporating invitations, email/phone verification, approvals, or identity proofing when required.
4. Protect enrollment tokens, activation links, OTPs, and transactions against replay, brute force, and account enumeration.
5. Set up passwords, passkeys, MFA, or client certificates with re-authentication and binding to the right account.
6. Prevent account pre-hijacking, duplicate identities, tenant confusion, and improper account linking.
7. Design account states, auditing, notifications, deprovisioning, and recovery.
8. Build a test plan for enrollment abuse, credential binding, and race conditions.

## 2. How does enrollment differ from submitting a form?

A form can collect a name, email, phone number, and password, yet that data is insufficient to conclude that a person holds the identity or access rights they claim.

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Registration** | Is there a request to create a new account? | A user submits a sign-up form |
| **Identity proofing** | What evidence shows this person is the individual/subject they claim? | Checking ID documents or matching against an authoritative source when required |
| **Contact verification** | Does the registrant control the contact channel? | Verifying an email address or phone number |
| **Credential enrollment** | Which method is bound to the account? | Creating a password, registering a passkey, MFA, or certificate |
| **Account activation** | Which conditions must be met before the account becomes active? | Verifying email and receiving administrator approval |
| **Authorization/provisioning** | Which tenants, groups, and resources may the user access? | Assigning the student role for an approved class |
| **Authentication** | How does the user prove control over a credential at login? | Using a passkey or password + MFA |

Steps may occur in a seamless user experience, but the purpose and evidence of each step must remain distinct. **Email verified does not mean identity verified; account created does not mean access granted.**

## 3. Determining the required assurance level

Not every account requires the same level of verification. An account reading public documentation may only need contact channel verification; an account accessing student records, billing data, or administrative privileges requires stronger evidence.

### 3.1. Enrollment risk assessment

Before designing a flow, determine:

- Does the account represent an individual, employee, student, device, or workload?
- What data and actions can the account access?
- If the wrong person is enrolled, what is the damage?
- Which organization has authority to invite, verify, or approve?
- Is there an authoritative data source to verify eligibility?
- Can accounts be created freely or must they have an invitation/approval?
- Could initial credentials be pre-registered by someone else?
- Can users self-recover when losing credentials, and how strong is recovery?

### 3.2. Context-based verification levels

| Verification level | Example evidence | Appropriate when |
| --- | --- | --- |
| **Contact control** | Email link or phone OTP | Low-risk features needing contact channel confirmation |
| **Organization membership** | Single-use invitation or administrator confirmation | Accounts belonging to a school, enterprise, or tenant |
| **Account-to-person binding** | Matching an internal record ID with a verified channel | Needing to bind an account to an existing user record |
| **Identity proofing** | Checking identity evidence and matching via an appropriate workflow | Services requiring high identity assurance |
| **Credential assurance** | Passkey, MFA, certificate, or managed device | Needing proof of authenticator control after identity verification |

These are general control groupings, not legal assurance tiers. If a product must comply with a specific identity assurance standard, apply the exact standard and workflow approved by the organization. Never self-assign an assurance level merely because a user uploaded an ID photo or completed a video call.

### 3.3. Data minimization

Request only attributes serving a defined purpose. If only an email-authenticated account is needed, do not collect date of birth, home address, or ID photos by default. If matching a student against school-managed records is needed, prefer an internal identifier or invitation flow rather than copying extensive sensitive data.

## 4. Common enrollment models

### 4.1. Self-service registration

Users create accounts themselves via a registration page. The system may verify email, require a password/passkey, and restrict initial privileges. Suited for products allowing open user sign-up.

Primary risks are bots, spam, fake emails, account enumeration, pre-registering another person's identity, and trial/quota abuse. Requires rate limiting, abuse detection, contact verification, and duplicate handling procedures.

### 4.2. Invitation-based enrollment

An administrator or organization invites a user. The invitation binds to a tenant, initial role, inviter, expiration, and recipient address/channel. The recipient must prove control of the invitation and complete credential steps per policy.

An invitation must not automatically grant high privileges just because the link is valid. Check whether the recipient matches the invited identity and approved privileges.

### 4.3. Admin-assisted enrollment

Support staff create accounts or assist users with registration. Requires clear authorization: who may create, who may approve, what evidence must be recorded, and whether staff are permitted to know a user's password/OTP. Staff should not set shared passwords or ask users to read OTPs over the phone.

### 4.4. Federated/SSO enrollment

Users sign in via their organization's IdP. The RP verifies the OIDC/SAML result and then creates or links the account by `issuer + subject/NameID` and tenant policy. Success at the IdP does not automatically prove the user has membership in every RP tenant.

### 4.5. Just-in-time provisioning

JIT provisioning creates an account when a user first signs in via SSO. Must define trusted attribute sources, default privileges, tenant mapping, duplicate policy, and status when the IdP deactivates a user. Never grant privileged roles simply because the IdP sent an unmapped/unapproved group claim.

## 5. General secure enrollment flow

A flow may consist of the following stages:

~~~mermaid
flowchart TD
    A["Start registration / receive invitation"] --> B["Check eligibility and rate limits"]
    B --> C["Collect minimal data"]
    C --> D["Verify contact / invitation"]
    D --> E["Identity proofing or organization approval if needed"]
    E --> F["Create or link account"]
    F --> G["Initial credential enrollment"]
    G --> H["Apply MFA / passkey / certificate policy"]
    H --> I["Activate account per policy"]
    I --> J["Create restricted session and notify"]
    J --> K["Monitor, audit, and manage lifecycle"]
~~~

Not every product needs all steps. Omit steps that serve no purpose, but never omit evidence required by risk. If an invitation or approval is not yet satisfied, the account can remain pending with no data access.

### 5.1. Enrollment transactions

Each registration should have a random transaction ID, clear purpose, intended subject/tenant, creation/expiration timestamps, and status. Verification links, OTPs, invitations, and credential enrollment must bind to the exact transaction; do not let an email verification token be used to change a password or add a passkey outside its original purpose.

### 5.2. Separating verification from activation

A verified email may only mark the contact as verified. The account may still be pending approval, lack tenant membership, or not yet be permitted to access data. Statuses must be explicit and server-side policy must enforce them before issuing sessions/privileges.

## 6. Email and phone number verification

Contact verification proves the registrant can receive messages at an address/channel at the time of checking. It does not definitively prove the legal owner, current employee, or person authorized by a school.

### 6.1. Email verification links

A verification link should:

- Contain a sufficiently strong, unpredictable random token;
- Be stored server-side as a hash or non-disclosing reference;
- Be bound to the specific account/enrollment transaction and purpose;
- Have a short lifetime, attempt limits, and single-use semantics;
- Be consumed atomically so two concurrent requests cannot both verify;
- Not contain email, sensitive user ID, or privileges in the URL;
- Not automatically create a privileged session merely because the link was opened.

Some email security scanners automatically open links. Therefore, a plain HTTP GET should not immediately consume the token and activate the account in a way that lets a scanner complete the operation. Display a confirmation page and require an explicit POST action, along with CSRF protection and transaction validation.

### 6.2. OTP via SMS/email

OTPs require:

- Random generation with entropy appropriate for their length;
- Short TTL and attempt limits;
- Binding to the right account, purpose, and transaction;
- Single-use semantics;
- Never logging plaintext;
- Rate limiting per account, destination, IP/device signal, and service-wide;
- Not sending new codes continuously without a cooldown.

Short OTPs can be guessed if attempts are not limited. Never reuse the same OTP across email verification, password reset, and adding MFA. If using SMS, evaluate SIM swap, message forwarding, and phone number takeover risks; SMS should not be the strongest option for privileged accounts.

### 6.3. Error messages and account enumeration

Messages like "this email already has an account" help attackers enumerate user lists. Consider generic responses on public endpoints, such as stating that if the address is eligible, further instructions will be sent. Authenticated or support experiences can reveal more details after the user proves control of the channel.

## 7. Invitations and organization join codes

Invitations typically grant permission to start enrollment in a tenant or group. They are temporary credentials and must be protected as such.

### 7.1. Invitation attributes

An invitation record should bind:

- Invitation ID and token hash;
- Tenant/organization;
- Inviter and invitation authority;
- Intended email or subject if policy requires binding;
- Intended role/privileges, ideally minimal;
- Purpose and expiration timestamp;
- Status: pending, accepted, expired, revoked;
- Accepting account/subject and timestamp.

### 7.2. Acceptance rules

1. Verify the token exists, is unexpired, and has not been revoked/consumed.
2. Verify the acceptor is the right recipient or meets organizational policy.
3. Verify the tenant is still active and the inviter still holds authority to issue invitations.
4. Display the intended organization and role so the user understands what they are joining.
5. Create/link the account per policy; never merge merely because email addresses match.
6. Consume the invitation and assign membership within one atomic transaction.
7. Log an audit event and notify the inviter/recipient per policy.

### 7.3. Shared join codes

Shared class or organization codes are convenient but easily leaked. If used, limit lifetime, quota, default privileges, and revocability; never allow such a code to self-grant administrative roles. Consider requiring administrator approval of membership after a user enters the code.

## 8. Identity proofing and eligibility verification

When the system needs to know the registrant is a specific individual or is eligible to join an organization, contact verification is insufficient. Appropriate evidence sources are required.

### 8.1. Types of evidence

- An existing user record in the organization's system;
- An invitation sent by an authorized administrator;
- An employee/student ID matched against an authoritative source;
- Verification via a trusted corporate/school IdP;
- Identity documents or verification workflows when purpose and regulations require them;
- Direct confirmation from an accountable person.

No single type of evidence fits all cases. Document data can be forged, suffer OCR errors, or become stale; organizational emails can be recycled; invitations can be forwarded. Combine signals according to risk and exception-handling processes.

### 8.2. Human review

If human approval is needed, clearly define:

- Whether reviewers are authorized and trained;
- What minimal evidence reviewers see;
- Whether separation between requester and approver is required;
- How conflicts or suspicious records are handled;
- How approval/rejection reasons and audits are stored;
- How users appeal or supplement evidence.

Never allow support staff to escalate privileges merely because a caller knows an email, name, or a few pieces of public information.

### 8.3. Privacy

Identity proofing may collect sensitive data. Collect only what is necessary, explain the purpose, retention limit, who can access it, and how it is deleted. Do not retain document copies longer than required; if only the verification result is needed, consider storing minimal status/evidence rather than full images.

## 9. Creating accounts and handling duplicate identities

Before creating an account, check whether a corresponding principal already exists and which source authoritatively determines uniqueness.

### 9.1. Do not rely solely on email

Emails can change, be recycled, have aliases, or be shared. Matching emails do not prove two registration requests belong to the same person. For OIDC, the identity key is typically `issuer + sub`; for SAML, use `issuer/entity ID` combined with `NameID` per format/namespace; for internal accounts, use a system-assigned immutable ID.

### 9.2. Unique constraints and races

Two registration requests with the same email or external subject may arrive concurrently. Checking and then inserting without a transaction can create duplicates. Enforce database unique constraints on the chosen identity key, transactions, and explicit conflict handling.

Never automatically transfer an existing account to a new registrant merely because an email was just verified. If an email is recycled, require an ownership transfer or re-authenticated linking workflow.

### 9.3. Account linking

When a user adds another IdP or credential to an existing account:

1. Require re-authentication to the current account using an appropriate method;
2. Create a linking transaction with purpose, state/nonce, and TTL;
3. Verify the new IdP/credential according to protocol;
4. Verify the new identity does not already belong to another account;
5. Require explicit confirmation of the linking action;
6. Record the link atomically and audit;
7. Notify via a registered channel;
8. Provide an unlinking mechanism with re-authentication that avoids accidentally removing the last login method.

Never link accounts simply because a user signed in with a matching email. Upon conflict, require a verified support workflow with an audit trail.

## 10. Secure password enrollment

If the system allows passwords, enrollment must protect the password upon receipt:

- Transmit over HTTPS and never write passwords to logs/analytics;
- Check length and blocklists of common/breached passwords per policy;
- Avoid useless composition rules that push users toward predictable passwords;
- Do not require periodic password rotation absent signs of compromise or policy requirements;
- Hash using a dedicated password KDF with a unique salt and appropriate parameters;
- Never use bare SHA-256 or reversible encryption to store passwords;
- Never return initial passwords via email or expose them to support staff.

If a user is issued a temporary password, force a change upon first login and protect the delivery flow. Better yet, use a short-lived activation link for the user to set their own password or passkey.

## 11. Passkey/WebAuthn enrollment

A passkey is a public-key credential. During registration, the authenticator generates a key pair; the private key stays in the authenticator, and the server stores the public key and credential metadata. The server must verify the registration response per WebAuthn rather than blindly storing a client-submitted public key.

### 11.1. Before registration

- The user must be on the right account with a session of sufficient assurance;
- For new accounts, the enrollment transaction must bind to the newly verified account;
- Adding a passkey to an existing account requires re-authentication or step-up;
- The UI must explain which account the passkey will bind to and what the device name is.

### 11.2. High-level registration flow

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant R as RP server
    participant A as Authenticator
    U->>R: Start adding passkey
    R->>R: Verify session, permission, and purpose
    R->>R: Generate random challenge, store transaction
    R-->>U: PublicKeyCredentialCreationOptions
    U->>A: Create credential
    A->>A: Generate key pair and keep private key
    A-->>U: Attestation/registration response
    U->>R: Submit registration response
    R->>R: Verify challenge, origin, RP ID hash, flags, credential ID
    R->>R: Verify attestation per policy if required
    R->>R: Store public key and credential metadata
    R-->>U: Passkey enrolled
~~~

### 11.3. Verifying the registration response

The server must verify per WebAuthn:

- Challenge matches the pending transaction and is unused;
- Origin is in the RP's allowlist;
- RP ID hash matches the expected RP ID;
- Type and client/authenticator data are valid;
- User presence/user verification flags satisfy policy;
- Credential ID is not already bound to another principal per uniqueness policy;
- Public key and credential data are parsed with a standard library;
- Attestation is handled per policy without trusting arbitrary attestations by default.

Attestation is not always required or capable of definitively identifying a user. Many consumer passkeys use `none`/anonymized attestation; identity assurance still comes from separate enrollment/proofing.

### 11.4. Protecting passkey addition

An attacker who hijacks a session can add their own passkey and retain access after the password changes. Therefore, adding a passkey requires sufficiently strong re-authentication, notification via registered channels, and auditing. Removing the last passkey or changing recovery methods requires equivalent controls.

## 12. MFA and other authenticator enrollment

MFA enrollment binds an authenticator to an account for future logins. This is a credential modification operation and must bind to the right user.

### 12.1. TOTP authenticator

The server generates a unique TOTP secret for the account, displays a QR/provisioning URI over a secure session, and requires the user to enter a current code to confirm they configured the app. Only after verification does the server activate the credential. The TOTP secret must be stored with protection because the server needs it to verify future codes.

Never write the provisioning URI or secret to logs, analytics, or support screenshots. If the user does not complete confirmation, keep enrollment pending and delete the pending secret after its TTL.

### 12.2. Push authenticator

The device must be bound via an authenticated app and enrollment transaction. Display context, use number matching where available, defend against push fatigue, and limit attempts. Never allow enrolling a new device solely via a push sent to an untrusted device.

### 12.3. Security keys and client certificates

Security keys/WebAuthn require protocol verification of challenge/origin/RP ID. Client certificates require a PKI issuance workflow, subject/SAN checks, private key protection, and principal mapping. An enrolled device does not by itself prove which individual is currently using it.

### 12.4. Recovery codes

Recovery codes should be randomly generated, displayed once, stored as hashes if only verification is needed, and consumed once. Users must be instructed to store them safely. Generating a new set of recovery codes must invalidate the old set and trigger a notification.

## 13. Enrollment tokens, activation links, and OTPs

Temporary tokens in enrollment are time-bound credentials. Every token must bind to the right purpose, account, transaction, and state.

### 13.1. Token design

An enrollment token should:

- Have high entropy from a CSPRNG;
- Not contain readable personal data or privileges;
- Be stored as a hash or secure reference server-side;
- Have a short TTL, single-use semantics, and be revocable;
- Be bound to a specific account/tenant/purpose;
- Be consumed atomically;
- Not be reused for password resets, account linking, or MFA changes if the purpose differs.

### 13.2. Preventing token leakage

- Use HTTPS;
- Avoid placing tokens in URL query strings where avoidable; if links require tokens, mitigate leakage via `Referer`, analytics, and access logs;
- Activation pages should use an appropriate `Referrer-Policy` and avoid loading unnecessary third-party resources;
- Never expose tokens in logs or error messages;
- After verification, redirect to a clean URL and clear the token from browser history where possible;
- Prevent tokens from appearing in support screenshots/tickets.

### 13.3. One-time consumption

If two requests use the same activation token simultaneously, only one may succeed. State checking and marking consumed must be atomic. The second request must receive an already-used/expired result and must not create a session or repeat the side effect.

## 14. Preventing account pre-hijacking and enrollment abuse

**Account pre-hijacking** occurs when an attacker pre-creates or pre-claims an account based on a victim's information and waits for the victim to complete registration or link the service. Variants involve unverified emails, attacker-preset passwords, or improper federation account linking.

### 14.1. Common scenarios

- An attacker registers the victim's email and sets a password; the victim later verifies the email and assumes the account is theirs;
- An attacker invites the wrong email address or forwards an invitation;
- An RP automatically links accounts by email, attaching the attacker's IdP to the victim's account;
- An attacker creates tenant membership before an authorized party verifies it;
- Bots create bulk accounts to exhaust quotas or hoard usernames.

### 14.2. Controls

- Never grant access or treat an account as owned by a person before completing required verification;
- For pre-created accounts from organizational data, use invitations/activations bound to subject and tenant, rather than letting anyone knowing the email claim the account;
- Do not allow a preset password by one party to remain active after the real user claims the account without a secure reset/claim process;
- Never auto-link accounts solely by email;
- Rate-limit registrations, OTP dispatches, and invitation creation;
- Alert when a new credential or IdP is added;
- Handle duplicates and conflicts through verified workflows.

### 14.3. Rate limiting and bot defense

Apply quotas by IP/source, normalized account identifier, destination, tenant, device signal, and globally. CAPTCHAs or additional challenges can help mitigate bots, but do not replace rate limits and are not identity proof. Avoid permanently locking out an email solely due to high request volume; attackers can abuse that for DoS against victims.

## 15. Account states and activation

The account lifecycle needs explicit states so privileges are never granted before enrollment conditions are met.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Registration or invitation
    Requested --> PendingVerification: Awaiting contact/proof verification
    PendingVerification --> PendingApproval: Contact/proofing passed, needs approval
    PendingVerification --> Rejected: Proof failed
    PendingApproval --> Active: Approved
    PendingApproval --> Rejected: Rejected
    Requested --> Active: Low-risk self-registration meets policy
    Active --> Suspended: Violation/risk/suspension
    Active --> Deprovisioned: Left org or account closed
    Suspended --> Active: Restored per workflow
    Suspended --> Deprovisioned: Terminated
    Rejected --> [*]
    Deprovisioned --> [*]
~~~

State names may vary by system. Define which actions are permitted in each state:

| State | Login? | Data access? | Next action |
| --- | --- | --- | --- |
| **Requested** | No | No | Verify or cancel |
| **Pending verification** | Only into restricted enrollment flow | No | Complete contact/proofing |
| **Pending approval** | Restricted session if needed | None or highly restricted | Wait for reviewer/admin |
| **Active** | Yes per policy | Per authorization | Normal usage |
| **Suspended** | Denied or recovery/support only | No | Investigate/restore |
| **Rejected** | No | No | Appeal or re-register per policy |
| **Deprovisioned** | No | No | Retain/delete per policy |

Do not merely hide UI buttons. The backend must check account state across login, session refresh, API, and credential change endpoints.

## 16. Initial authorization and tenant membership

Account creation and privilege granting should be two separate decisions. A user can have a global account without belonging to any tenant, or belong to multiple tenants with different roles.

### 16.1. Least privilege

- New accounts are not admins by default;
- Invitations grant only roles approved by an authorized inviter;
- Group/role claims from an IdP must go through an allowlist mapping;
- Tenants are determined from a trust registry or server-side invitation;
- Users cannot submit a tenant ID/role in a form to self-grant privileges;
- Sensitive privileges require separate approval/step-up.

### 16.2. Learning platform example

A student can self-register an account but only view public content. To join school A's class, the student needs an invitation or record ID verified by the school. An instructor needs their role approved by a school administrator; the instructor role must never be granted just because the registrant selected "Teacher" in a form.

### 16.3. Service accounts and workloads

Service account/workload enrollment differs from human users. Never create service credentials via human self-service forms. Require workload identity, controlled principal creation permissions, short-lived certificates/tokens, minimal scopes, and deprovisioning when the workload is deleted.

## 17. Notifications, auditing, and privacy protection

Enrollment alters an account's authentication surface. Users and organizations need to know when new credentials or links are added.

### 17.1. Events to log

- Enrollment requests created, approved, rejected, or expired;
- Email/phone verified (do not store OTPs);
- Invitations issued/revoked/accepted;
- Identity proofing results and reviewer references;
- Passwords/passkeys/MFA/certificates added or removed;
- Account linking/unlinking and tenant membership changes;
- Account activation, suspension, deprovisioning;
- Sessions/tokens created or revoked during sensitive operations.

### 17.2. Never log secrets

Never log passwords, OTPs, activation tokens, invitation tokens, private keys, TOTP secrets, recovery codes, session cookies, or raw access/refresh tokens. Logs should use event IDs, subject references, protected key IDs/credential IDs, and reason codes.

### 17.3. User notifications

Notify via registered channels when:

- An account is activated;
- A new passkey/MFA/certificate is added;
- An email/phone/recovery channel changes;
- A new IdP is linked;
- An invitation into a tenant is accepted;
- An account is suspended or undergoes sensitive changes.

Notifications must not contain credentials or overly broad action links. If an incident-response link is needed, it must have a narrow purpose, TTL, and additional authentication.

## 18. Recovery and post-enrollment changes

Good enrollment anticipates scenarios where users lose devices or lose access to their initial email/phone.

- Enroll multiple backup authentication methods where appropriate;
- Generate recovery codes after the account is activated;
- Provide an email/phone change process requiring verification of the new channel and checks on the old channel;
- Changing recovery channels or removing the last authenticator requires re-authentication/step-up;
- Helpdesk must not bypass MFA based solely on public information;
- Recovery must be audited, notified, and include waiting periods/extra controls when risk is high;
- After recovery from compromise, revoke suspicious sessions/tokens/credentials.

Recovery must not be substantially weaker than enrollment and authentication. If a user can bypass a strong passkey by answering a few public questions, attackers will target recovery.

## 19. Organizational provisioning and deprovisioning

In organizations, enrollment often ties to HR/student lifecycles:

- **Pre-provisioning:** create account records from an authoritative source before the start date;
- **Claim/activation:** the user proves authority to claim the account and sets up credentials;
- **Provisioning:** create memberships/groups/roles per policy;
- **Update:** update name, tenant, department, or status;
- **Deprovisioning:** revoke memberships, credentials, sessions, and tokens when the user leaves the organization.

SCIM can synchronize user/group lifecycles between an IdP and applications, but SCIM provisioning does not prove a logging-in user is the legitimate subject. The RP still needs authentication via OIDC/SAML or an appropriate method.

When deprovisioning, do not merely flip an `inactive` flag. Handle local sessions, refresh tokens, unexpired access tokens, API keys, certificates, linked identities, and tenant privileges within SLA.

## 20. End-to-end example: enrollment for a learning platform

A school deploys a portal for learners, instructors, and administrators. Learner accounts are created from school-provided rosters; instructors require department head approval; administrators use passkeys or security keys.

### 20.1. Learners

1. The school creates an invitation bound to a record ID and tenant A.
2. The learner opens the link; the system verifies the token is unexpired and unused.
3. The learner verifies their email or school-registered channel.
4. The RP matches the record ID against the authoritative source; it does not rely solely on email.
5. The learner creates a passkey or password per policy.
6. The invitation is consumed atomically, and the account becomes active with the learner role.
7. The system sends a notification and logs an audit event.

### 20.2. Instructors

1. The instructor is invited via organizational email or the school's IdP.
2. The RP verifies `issuer + subject` and organizational membership.
3. An authorized reviewer approves the instructor role.
4. The instructor registers a passkey/MFA and re-authenticates to complete.
5. The role is assigned from the server-side approval source, not from a user form.

### 20.3. Administrators

1. The account is created via an admin workflow with separation of duties.
2. Identity and administrative rights are verified via an authoritative source.
3. The admin enrolls a passkey/security key; this operation requires a sufficiently high-assurance session.
4. Controlled backup methods, recovery codes, and notifications are in place.
5. Every credential/role change is audited and revocable.

## 21. Reference enrollment pseudocode

~~~text
complete_enrollment(transaction_id, proof, credential_response):
    tx = load_enrollment_transaction_for_update(transaction_id)
    require tx exists
    require tx.status == PENDING
    require now < tx.expires_at
    require tx.purpose == USER_ENROLLMENT

    verify_required_contact_or_identity_proof(tx, proof)
    verify_tenant_and_invitation_authority(tx)

    identity_key = derive_authoritative_identity_key(tx)
    account = find_account_by_identity_key(identity_key)
    if account exists:
        return handle_duplicate_or_claim_flow(account, tx)

    verify_credential_enrollment_response(
        credential_response,
        account_context = tx,
        expected_origin = configured_origin
    )

    begin transaction
    create_account_with_minimum_privileges(identity_key, tx.tenant)
    bind_credential_to_account(credential_response)
    consume_invitation_or_enrollment_token(tx)
    set_account_state_according_to_policy()
    write_audit_event_without_secrets()
    commit

    notify_user_through_verified_channel()
~~~

This pseudocode describes responsibilities, not production code. Must handle unique constraints, concurrent enrollment, transaction rollbacks, notification retries, protocol-compliant credential verification, and existing-account cases.

## 22. Testing user enrollment

Test in a staging environment using test tenants, invitations, emails, and credentials.

| Category | Scenario | Expected result |
| --- | --- | --- |
| Contact verification | Valid, unexpired email link | Mark contact verified for the right transaction |
| Expired token | Expired activation link | Rejected, account not activated |
| Replay | Reusing consumed link/OTP | Subsequent request rejected |
| Concurrent consume | Two requests using the same invitation simultaneously | Only one request accepted |
| Wrong purpose | Using email token to reset password or link IdP | Rejected |
| Wrong recipient | Someone else accepts a recipient-bound invitation | Rejected or requires approved transfer workflow |
| Tenant confusion | Tenant A invitation used for tenant B | Rejected |
| Account enumeration | Testing existing vs. non-existent emails | Public response does not leak account list |
| Duplicate identity | Two concurrent requests create the same identity key | Unique constraint/transaction prevents duplicates |
| Pre-hijacking | Attacker creates account before email owner | Claim/activation flow does not retain attacker-set credentials |
| Password storage | Inspect database/logs | No plaintext passwords; dedicated password KDF used |
| Passkey origin | Registration response from different origin | Rejected |
| Passkey challenge | Wrong or already-used challenge | Rejected |
| MFA enrollment | Unverified TOTP/push | Credential stays pending, not active |
| Credential binding | Credential already bound to another account | Rejected or handled via verified conflict workflow |
| Role assignment | User submits admin role in form | Ignored; role comes only from authoritative source |
| Approval | Reviewer lacks approval authority | Rejected |
| Rate limit | Bot sends many OTP/invitation requests | Quota/cooldown enforced |
| Notification | Adding passkey or changing recovery channel | Notification sent without secrets |
| Deprovision | User deactivated | Sessions/tokens/credentials/membership handled per SLA |
| Logging | Enable debug and tracing | No passwords, OTPs, tokens, or private keys logged |

### 22.1. Security invariants

- No active account or access privileges before enrollment conditions are met;
- Each token is valid only for the right purpose, subject, tenant, and a single use;
- New credentials bind to an account only after verifying the response and transaction;
- One external identity cannot be bound to two accounts outside policy;
- Registrants cannot self-assign roles or tenants via client-supplied data;
- Adding/removing authenticators and recovery channels are re-authenticated, audited, and notified;
- Repeated or concurrent requests do not create duplicate accounts/memberships;
- No secrets written to logs or notifications.

## 23. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating verified email as proofed identity | Anyone controlling the mailbox gets excessive identity/privileges | Separate contact verification from proofing and approval |
| Activating account immediately upon form creation | Fake accounts gain access before verification | Pending state and activation policy |
| Invitations not bound to tenant/recipient | Links forwarded to gain wrong privileges | Bind token to tenant, recipient, and purpose |
| Non-expiring or reusable tokens | Replay and account takeover | TTL, single-use atomic consumption |
| GET link auto-activates immediately | Email scanners can consume the token | Confirmation page and explicit action |
| Merging accounts by email | Misbound identities | `Issuer + subject`/identity key and re-authentication |
| Adding passkey without re-authentication | Hijacked session can install attacker credential | Step-up, notification, and audit |
| Unthrottled OTPs | Brute force and SMS/email bombing | Attempt limits, quotas, and cooldowns |
| Passwords stored in plaintext or SHA-256 | Credentials exposed on DB compromise | Dedicated password KDF |
| Taking roles from form input | Users self-escalate privileges | Server-side approval and allowlist mapping |
| Creating account then assigning tenant from body | Cross-tenant enrollment | Server-side trust registry/invitation |
| Not mitigating account pre-hijacking | Attacker sets credentials before victim | Claim flow, credential reset, and identity binding |
| Support setting passwords directly | Staff know user credentials | Activation link and self-service setup |
| Deprovisioning only blocks new logins | Old sessions/tokens remain active | Revoke sessions/tokens/credentials and memberships |

## 24. Production checklist

1. **Purpose:** Who is the account for and what purpose does it serve?
2. **Assurance:** Are contact verification, organization proofing, and identity proofing levels suited to risk?
3. **Data minimization:** Are only necessary attributes collected; is there a retention/deletion policy?
4. **Enrollment model:** Self-service, invitation, admin-assisted, SSO/JIT, or workload enrollment?
5. **Eligibility:** Who is authorized to invite, approve, and grant tenant membership?
6. **Transaction:** Are enrollment ID, purpose, subject, tenant, and expiry bound server-side?
7. **Tokens:** Do activation/invitation/OTP tokens have entropy, TTL, single-use, rate limits, and replay protection?
8. **Account uniqueness:** Are there stable identity keys, unique constraints, and concurrent duplicate handling?
9. **Credential binding:** Are passwords/passkeys/MFA/certificates verified before activation?
10. **Step-up:** Does adding/removing credentials or recovery channels require appropriate re-authentication?
11. **Authorization:** Are initial privileges minimal, and do role/group mappings come from authoritative sources?
12. **Account state:** Do pending, active, suspended, rejected, and deprovisioned states have clear semantics?
13. **Anti-abuse:** Are there defenses against bots, enumeration, pre-hijacking, invitation abuse, and OTP bombing?
14. **Notifications/audit:** Are identity/credential changes notified and audited without secrets?
15. **Recovery:** Do users who lose devices/contact channels have a safe workflow not weaker than login?
16. **Lifecycle:** Do provisioning, updates, deprovisioning, and session/token revocation have owners and SLAs?
17. **Testing:** Are replay, races, wrong tenant, credential binding, account linking, and privilege escalation tested?

## 25. Case study exercise

A learning platform imports a student roster from a school. The system pre-creates accounts using email and student ID, sets the same temporary password for the whole class, and sends it via email. Anyone entering an email and student ID can activate an account. After activation, users choose their own tenant and role in a form. The system automatically merges accounts by email. Users can add a passkey during a normal session without re-authentication.

**Requirements:**

1. Identify at least **eight risks** across identity proofing, invitations, pre-hijacking, credential exposure, tenant isolation, and privilege assignment.
2. Redesign the account claim flow from the school's pre-provisioned data.
3. Propose how to deliver invitations and verify the right recipient without sharing temporary passwords.
4. Identify authoritative sources for tenant, student identity, and role.
5. Design the passkey/MFA registration step with re-authentication, challenge binding, auditing, and notifications.
6. Write tests for invitation replay, duplicate accounts, wrong tenant, role injection, and concurrent enrollment.

**Reference hints:** use invitation/claim tokens with purpose, TTL, and single-use semantics; verify student ID against the school source; never send shared passwords; obtain tenant/role from server-side approval; use stable account keys; require step-up for passkey enrollment; handle concurrent requests atomically.

## 26. Takeaways

- **User enrollment** establishes the account, identity evidence, credentials, and initial access privileges; it is part of the identity lifecycle.
- Email/phone verification proves control over a contact channel, not legal identity or organizational membership.
- Invitations, activation links, and OTPs are temporary credentials: they must have entropy, purpose, subject/tenant binding, TTL, and single-use consumption.
- Never merge accounts merely due to matching emails; use stable identity keys and re-authenticated account-linking flows.
- Passwords, passkeys, MFA, and certificates bind only after verifying the right transaction and account; credential changes require step-up, auditing, and notifications.
- Account creation, activation, tenant membership, and authorization are separate decisions; initial privileges must be minimal.
- Enrollment must defend against account pre-hijacking, enumeration, bot abuse, replay, duplicates, and race conditions.
- Recovery, provisioning, and deprovisioning must follow enrollment to maintain accurate identities and access across the entire lifecycle.

Enrollment is secure when the system can explain **who created the account, what evidence binds that person to the identity, which credentials are registered, which tenant/privileges were granted, and how to revoke every binding when trust changes**.
