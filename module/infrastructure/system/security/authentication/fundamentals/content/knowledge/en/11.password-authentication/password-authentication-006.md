# Password change — Securely changing a password

> **Chapter:** Password authentication  
> **Topic:** Password change

**Password change** is the process of replacing the current password with a new password for the same account. This is a credential modification operation with direct impact on login capability, active sessions, trusted devices, and recovery flows. A sound process must prove the requester is authorized to modify the credential, validate the new password against policy, safely update the verifier, and handle sessions/tokens that may have been compromised by someone else.

Do not lump every "change password" scenario into a single endpoint. Users who are logged in and know their current password follow a **change password** flow; users who forgot their password require **password reset/recovery** with different proof; enterprise administrators or IdPs may have separate policies. Each flow has distinct trust boundaries and assurance levels.

This lesson situates password change within **SECURITY_AUTHENTICATION_FUNDAMENTALS**: credentials, MFA, sessions/tokens, identity linking, account recovery, phishing resistance, and login abuse. The focus is designing secure password changes end-to-end from client to verifier and downstream systems consuming authentication state.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish **change password**, **password reset**, **recovery**, and admin/IdP credential changes.
2. Design a reauthentication step before changing a password, even when the user already has an active session.
3. Define new-password policies grounded in length, unpredictability, and breached-password checks while supporting password managers.
4. Update password verifiers using a dedicated algorithm, unique salt, and appropriate cost parameters.
5. Handle CSRF, session fixation, concurrent requests, security notifications, and session/token revocation.
6. Build reset/recovery flows that do not turn email, SMS, or helpdesk into weaker bypasses.
7. Write test cases for successful changes, failures, replay, stale sessions, stale tokens, and race conditions.

## 2. How does change password differ from reset password?

Both processes can produce a new password, yet the required evidence differs.

| Process | Context | Primary evidence | Risks to address |
| --- | --- | --- | --- |
| **Change password** | User is already logged in and wants to replace their password | Valid session and typically reauthentication via current password or sufficiently strong method | Stolen session, CSRF, attacker changing password to lock out owner |
| **Password reset** | User forgot password or password needs resetting | Recovery token, backup passkey/MFA, or approved verification process | Email/phone compromise, guessable tokens, leaked reset links |
| **Account recovery** | Loss of multiple or all authentication methods | Risk-based recovery proof, potentially requiring manual review | Social engineering, helpdesk bypass, wrong identity linking |
| **Administrative reset** | Organization mandates credential reset | Delegated admin authority and audited process | Insider privilege abuse, resetting wrong account, missing notice |
| **Federated password change** | Account uses external SSO/IdP | IdP's own password change flow | RP collecting IdP passwords itself or desynchronizing source of authority |

A previously successful login session only proves authentication occurred once earlier. For high-impact credential changes, the system should require **recent authentication** and appropriate assurance. If an account uses SSO exclusively and has no local password, the application should not mint a local password outside identity policy.

### 2.1. When is reauthentication required?

Cases that normally require reauthentication or step-up include:

- Changing password, recovery email, or recovery phone number;
- Adding/removing passkeys, TOTP authenticators, or login methods;
- Disabling MFA or modifying account security settings;
- Linking/unlinking an IdP;
- Administrative actions, sensitive data exports, or privilege elevation;
- Risk signals indicating the current session may be compromised.

Reauthentication must rely on server-trusted methods and risk-based policy. Never accept client-sent flags like `recently_authenticated = true` to skip verification.

## 3. Standard password change flow

A typical flow consists of: starting from a valid session → reauthenticating → validating the new password → updating the verifier → handling sessions and notifications.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / App
    participant A as Authentication Service
    participant V as Credential Store
    participant S as Session / Token Store
    U->>B: Open change password
    B->>A: Request change password + session
    A->>A: Check session, CSRF, account state
    A-->>B: Request reauthentication if needed
    B->>A: Current password / step-up proof + new password
    A->>V: Verify current password
    V-->>A: Verification result
    A->>A: Validate new password policy
    A->>V: Compute new hash and update atomically
    A->>S: Revoke/keep sessions per policy, rotate current session
    A-->>B: Success result
    A-->>U: Security change notification
~~~

The diagram illustrates logic rather than prescribing one single protocol order. For instance, the server may reauthenticate before rendering the form or accept the current password together with the new password in one request; what matters is that **every condition is verified server-side**, and the verifier changes only after the request is accepted.

### 3.1. Mandatory server-side steps

1. Verify session, account status, tenant, and permission to modify the credential.
2. Validate CSRF/origin per cookie and browser model; verify the change transaction is still active.
3. Reauthenticate with the current password or a policy-permitted method; high-risk accounts may require MFA/passkeys.
4. Validate the new password and confirmation input (if required by the UI) using consistent server-side rules.
5. Generate a new password verifier with a suitable algorithm and fresh salt.
6. Update the verifier and related metadata in one consistent operation; handle concurrent requests.
7. Revoke or maintain sessions/tokens per policy, rotating the current session if needed.
8. Record a secret-free audit event and send a security notification.

Do not update a password before reauthentication or place a new password onto a queue/log for deferred processing. A credential change request must be handled as a clearly stateful security operation.

## 4. Reauthentication and protecting password change requests

### 4.1. Why not rely on the session alone?

Session cookies can be stolen via XSS, malware, shared devices, or storage flaws. If an active session alone suffices to change a password, a session hijacker can set a new password, locking out the owner and establishing persistence.

Reauthentication mitigates this risk by requiring fresh evidence tied to the current credential. However, the current password itself can be phished; for administrative or high-risk accounts, prefer step-up via phishing-resistant passkeys/security keys or organization-approved methods.

### 4.2. Binding reauthentication to the action

The reauthentication result should be bound to:

- The exact **subject/account** and tenant;
- A specific purpose, such as **CHANGE_PASSWORD**;
- Authentication timestamp and a short validity window;
- The method used and assurance level achieved;
- The session or transaction initiating the operation;
- Unused/consumed state where single-use guarantees are needed.

Do not reuse a reauthentication result for another action such as adding a recovery email or granting admin roles when policy requires fresh proof.

### 4.3. Preventing CSRF and session fixation

In cookie-based web applications:

- Set session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags and narrow domain/path scope.
- Use CSRF tokens and/or `Origin` checks per architecture; do not treat CORS alone as complete CSRF protection.
- Never allow an external site to submit a password change request with automatically attached cookies lacking controls.
- After changing credentials or assurance levels, consider issuing a new session ID to prevent session fixation and limit the exposure of older sessions.
- Never place passwords, reauthentication tokens, or recovery codes in URLs.

If the endpoint is a native app API, design platform-appropriate request protection without assuming browser CSRF tokens are the sole mechanism. Regardless of client, the server must still enforce authorization and transaction state.

## 5. Policy for choosing a new password

The objective is helping users select passwords that are hard to guess and easy to manage, rather than forcing complex strings that follow predictable patterns.

### 5.1. Length and unpredictability

- Prioritize supporting long passwords and passphrases; set a maximum limit generous enough to avoid silent truncation.
- Do not impose rigid composition rules if they steer users toward predictable patterns like name + year + symbol.
- Allow paste, autofill, and password managers; never block long strings simply because they look machine-generated.
- Block common, breached, or disallowed passwords per policy.
- Do not use names, emails, birthdates, employee IDs, or profile data as fallback security questions.

### 5.2. Comparing the new password against the old password

If the system stores the current password verifier, it can ensure the new password does not duplicate the old password by verifying the candidate against the old verifier. Plaintext password history does not need to be stored for comparison. If policy prohibits reusing recent previous passwords, implementations must weigh privacy, verifier storage cost, and actual necessity; never keep unbounded raw password history.

### 5.3. Normalization and Unicode

String handling rules must be consistent between creation and verification. Never silently truncate passwords by byte length; avoid inconsistent Unicode normalization where users enter the same characters yet the server processes them differently. Define limits in characters/code points or bytes, support Unicode per policy, and test long inputs.

Do not arbitrarily strip spaces or alter casing. If the system performs specific normalization, apply the exact same rule across registration, password change, and login while avoiding unintended collisions between distinct passwords.

## 6. Creating and storing the new password verifier

The server should not store the new password for future inspection. It must derive a **password verifier** from the submitted password and store that verifier.

### 6.1. Password hashing

Prefer dedicated password hashing algorithms such as **Argon2id** when supported by the environment. Alternatives like scrypt, bcrypt, or PBKDF2 may suit specific platforms and policies; cost parameters must be chosen from benchmarks and operational capacity.

A verifier needs:

- Algorithm and version;
- Cost parameters;
- A unique random salt per password;
- The resulting hash;
- Version/metadata required for future upgrades.

Never use plain SHA-256/SHA-1 for password hashing; these are fast hashes not built to slow password guessing. Never use a single static salt shared across all users.

### 6.2. Pepper and secret management

Some architectures add a **pepper** as a server-side secret stored outside the database, such as in a secret manager or HSM. Pepper can reduce risk if only the hash store is leaked, yet requires rotation, backup, and recovery design. If the pepper is lost, existing verifiers may fail to verify; if the pepper is exposed, a remediation plan for all dependent credentials is needed.

Never place pepper in source code, container images, alongside hashes in the database, or in logs. Only the authentication process should hold permission to use this secret.

### 6.3. Processing flow example

~~~text
change_password(session, current_proof, new_password):
    principal = validate_session_and_account(session)
    require_csrf_and_recent_authentication(session, purpose="CHANGE_PASSWORD")

    verify_current_credential(principal, current_proof)
    validate_new_password_policy(new_password)
    reject_if_compromised_or_reused(new_password, principal)

    new_verifier = password_kdf(
        password = new_password,
        unique_random_salt = generate_salt(),
        approved_parameters = current_password_hash_policy
    )

    transaction:
        confirm_credential_version_is_unchanged(principal)
        replace_password_verifier(principal, new_verifier)
        increment_credential_version(principal)
        record_password_changed_at(principal)

    apply_session_revocation_policy(principal, current_session=session)
    record_redacted_audit_event("password_changed", principal)
    notify_account_owner()
~~~

This is **pseudocode** explaining responsibilities, not an implementation library. Reauthentication must validate real proof; the transaction must protect concurrent requests; session policies must be enforced by the session/token manager.

## 7. Atomic updates and concurrent request handling

Two browser tabs or two devices may submit password change requests nearly simultaneously. If the server simply reads the old verifier, validates, and writes without detecting intervening changes, one request can overwrite the other or leave session state inconsistent.

Controls include:

- Database transactions or compare-and-swap keyed on **credential version**;
- Verifying the current verifier/version has not changed before writing;
- Assigning each password change request an appropriate transaction ID/idempotency semantics;
- Never processing a consumed or expired request as a fresh one;
- When two requests race, at most one succeeds per policy; the other must reauthenticate.

Never write passwords onto an event bus for asynchronous processing. If a "password changed" event is needed, emit only secret-free metadata after the transaction commits.

## 8. Sessions, tokens, and devices after a password change

Changing a password may indicate the user is responding to suspected compromise. Therefore, explicitly define **which sessions remain allowed to continue**.

### 8.1. Common policies

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| Keep current session, revoke others | User continues on the active device; other devices must re-login | Convenient UX when reauthentication is strong and no compromise is indicated |
| Revoke all sessions, including current | Requires fresh login after password change | Suspected account takeover or strict policy requirement |
| Revoke refresh tokens and sessions, let access tokens expire | Prevents minting new tokens; unexpired self-contained tokens may remain usable | Token architectures with short TTLs and status-checking mechanisms |
| Immediate revocation via credential version/introspection | APIs verify current version/status or token status | When rapid revocation is required and online checks are supported |

**Do not assume changing a password automatically revokes every bearer access token.** Already issued self-contained JWTs can remain valid until `exp` if resource servers do not check revocation/versions or maintain a denylist. Document the effective revocation boundary explicitly in the architecture.

### 8.2. Rotating session IDs and cookies

After reauthentication and password change, issue a new session ID if the current session is kept. The new cookie needs appropriate `Secure`/`HttpOnly`/`SameSite` attributes. Clearing old cookies on the client is insufficient if the server still accepts the old session; server-side state must be updated.

For native apps, handle refresh tokens and secure storage according to platform guidelines. Do not prompt users to re-enter passwords in background tasks lacking user interaction and clear policy.

### 8.3. Trusted devices and other credentials

Changing a password does not automatically delete passkeys, TOTP, device certificates, or IdP links. If account compromise is suspected, check:

- Which authenticators were added recently?
- Were any recovery channels, emails, or phone numbers recently altered?
- Are unfamiliar sessions, refresh tokens, or devices active?
- Do any API keys, app passwords, or integration credentials need rotation?
- Are any IdP links no longer trustworthy?

Compromise response workflows may need to revoke related credentials, without blindly deleting every method if the user needs them to recover the account.

## 9. Post-change notifications and auditing

After a password changes successfully, send a notification to previously registered contact channels or channels per policy. The notice should state the event, timestamp, and how to report if the user did not initiate it; **never include the new or old password**.

Audit events can include:

- Internal subject and tenant;
- Timestamp, outcome, operation type (change/reset/admin reset);
- Reauthentication method and assurance level;
- Actor (the user themselves or an authorized administrator);
- Before/after credential version or correlation ID;
- Session/token revocation outcomes at the metadata level.

Never log passwords, password hashes, OTPs, recovery codes, reset tokens, session cookies, or raw access/refresh tokens. Never log entire request bodies merely for debugging convenience.

When notifying by email, the email is purely an **alert**, not a new credential to change passwords. Do not attach auto-login links or passwords. For admin-initiated changes, notifications and audits must clearly identify the actor so users can detect insider abuse.

## 10. Secure password reset and recovery

Password reset is the path for changing credentials when a user cannot prove their current password. It is a separate entry point and often weaker than login unless designed carefully.

### 10.1. Illustrative email reset flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Recovery Service
    participant M as Mail Provider
    participant A as Auth Service
    U->>B: Request reset
    B->>R: Submit identifier
    R->>R: Generic response, apply rate limit
    R->>M: Send link with single-use token if eligible
    M-->>U: Receive notice
    U->>B: Open reset page
    B->>R: Confirm token and new password
    R->>R: Verify subject, purpose, TTL, unused state
    R->>A: Update verifier atomically
    A->>A: Revoke sessions/tokens per policy
    A-->>U: Completion notice
~~~

Reset tokens must be sufficiently random, bound to the subject and purpose, time-limited, single-use, and protected from leaking via logs/referrers. Never use short guessable codes or non-expiring tokens. Reset endpoints must prevent enumeration, apply rate limits, and never alter passwords merely because an email scanner/preview bot issues a GET request.

### 10.2. Email/SMS channels are not permanent identity

Email addresses and phone numbers can change ownership, be compromised, or be recycled. Controlling a mailbox/phone at one point in time does not prove permanent account ownership. High-risk accounts require stronger recovery methods or multiple independent proofs.

If an email was just changed, do not immediately let it become the sole recovery channel without verification and appropriate delay/safeguards. Consider notifying the old channel, requiring step-up, enforcing delays on sensitive actions, and providing a reporting path.

### 10.3. Manual recovery and helpdesk

Helpdesk staff must never ask users to read passwords, OTPs, or recovery codes. Staff need clear verification and authorization procedures, complete auditing, controls on high-risk actions, and secondary approvals where needed. Publicly searchable info such as birthdate, school name, job title, or email is insufficient as sole proof.

## 11. SSO accounts and IdP-managed passwords

For OIDC/SAML-linked accounts, relying party applications typically do not store IdP passwords. Users must change passwords at the **authoritative IdP**. The RP may display a link or instructions to the IdP's account portal, yet must not collect IdP passwords in an internal form or maintain a confusing local password.

If an application supports both local passwords and SSO, model clearly:

- Does the account hold a local credential, a federated identity, or both?
- Which methods does policy permit for login?
- Does changing the local password affect SSO? Usually no.
- When the IdP changes a password, what signals does the RP receive and do active sessions need handling?
- When unlinking an IdP, which valid login/recovery methods remain on the account?

Identity linking should rely on issuer + subject and appropriate tenant scope, not email alone. Changing a password at the IdP does not alter the internal identity key.

## 12. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Session alone suffices to change password | Stolen session enables long-term account takeover | Recent authentication/step-up for sensitive actions |
| Validating only on the frontend | Direct requests bypass policy | Validate and enforce authorization entirely server-side |
| Storing new passwords as plaintext or fast hash | Data breach risk and offline guessing | Argon2id or dedicated KDF with unique salt |
| Changing passwords via GET or URL | Data leaks via logs/history/referrer, CSRF | Proper POST/API, TLS, CSRF protection |
| Leaving old sessions untouched | Attackers keep access after password change | Clear session/token revocation per policy |
| Non-expiring or reusable reset tokens | Enables replay or future account takeover | High-entropy tokens, TTL, purpose binding, atomic consume |
| Changing email and immediately using it for recovery | Compromised channel immediately takes over account | Step-up, old-channel notice, change controls |
| Unconditional periodic password rotation | Users pick weak variations and write secrets down | Change on signs of compromise, leaked passwords, or specific requirements |
| Not auditing credential changes | Hard to investigate account takeovers | Minimal events, never log secrets |
| Handling IdP passwords directly | Expands credential capture surface and breaks trust boundary | Direct users to the IdP to manage passwords |
| Two concurrent requests overwriting each other | Inconsistent verifier/session state | Transactions, credential versions, concurrency control |

## 13. End-to-end example: learning platform

A student logs in with password + TOTP. They have an active session on their laptop and want to change their password because they suspect their old password was leaked at another service.

### 13.1. Normal change flow

1. The student opens the security page over HTTPS.
2. The server verifies the session and requires reauthentication with the current password; per account policy, the system also requires TOTP.
3. The server creates a **CHANGE_PASSWORD** transaction bound to subject, tenant, session, expiration, and required factors.
4. The user completes reauthentication; the server marks the transaction as having reached required assurance.
5. The user submits the new password; the server checks policy, checks breached passwords, and derives a new verifier.
6. A database transaction replaces the verifier and increments credential version; other sessions are revoked per policy, and the current session receives a new ID.
7. The system records an audit event, notifies the registered email, and displays the timestamp of change.

### 13.2. If the session was hijacked

If an attacker holds only the session cookie without the current password or step-up factor, they cannot change the password themselves. If they compromised both the recovery email/phone and the authenticator, the threat model must treat it as an account recovery compromise: require stronger verification, revoke sessions, audit newly added credentials, and potentially require elevated support procedures.

### 13.3. If the user forgot their password

They switch to the recovery flow. The server does not ask for the current password; instead it verifies a recovery token/method bound to the account and purpose, limits attempts, consumes the token once, updates the verifier, and handles active sessions/tokens. This is **password reset**, not standard password change.

## 14. Testing password change

The test plan must cover both valid states and attack behaviors in a test environment.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Authentication | Expired session or locked account | Reject password change, leave verifier unchanged |
| Reauthentication | Incorrect current password | Reject; do not reveal verifier or account details |
| Step-up | Client sends flag claiming MFA passed when server has not verified | Reject |
| CSRF | Password change request from disallowed origin | Blocked per policy |
| Policy | Common/breached or out-of-bounds new password | Reject with helpful message, never log password |
| Hashing | Inspect verifier after change | New salt, policy-compliant KDF and parameters; no plaintext |
| Concurrency | Two simultaneous password change requests | Handled consistently; no unintended overwrites |
| Session | Password changed successfully | Other sessions/tokens handled per policy |
| Replay | Reusing a consumed reauthentication transaction | Reject |
| Reset | Expired/wrong-account/wrong-purpose/used reset token | Reject |
| Recovery | Changing email then immediately using it as recovery bypassing policy | Restricted/step-up enforced per policy |
| Notification | Password changed | Notification sent; contains no password or token |
| Audit | Enable logs, traces, and crash reporting | No raw passwords/hashes/tokens/cookies appear |
| Federated | SSO-only user requests local password change | Redirect to IdP or handle per policy; never mint unauthorized local credential |

### 14.1. Verifying security invariants

After every failed test, confirm:

- The old password verifier remains valid;
- No new session is issued;
- Legitimate sessions are not unintentionally revoked;
- Challenges or recovery tokens are not accidentally consumed;
- No false "password changed" audit event is generated;
- No secrets leak into logs or responses.

After successful tests, verify the new password can log in, the old password is no longer accepted, session/token states match policy, and notifications/audits exist.

## 15. Checklist for shipping password change to production

1. **Correct flow type:** Are change, reset, recovery, admin reset, and federated password changes clearly separated?
2. **Reauthentication:** Does the operation enforce recent authentication or step-up commensurate with risk?
3. **Request:** Are TLS/hostnames valid, appropriate POST/API used, CSRF protected, and URLs free of secrets?
4. **Password policy:** Sufficient length, password manager support, common/breached checks, consistent limits and Unicode handling?
5. **Verifier:** Dedicated KDF, unique salt, appropriate parameters, managed pepper if used?
6. **Atomicity:** Do transactions/versions prevent concurrent requests and retries from overwriting?
7. **Sessions/tokens:** Are other sessions, refresh tokens, access tokens, and the current session handled with clear revocation bounds?
8. **Other credentials:** Are passkeys, MFA, certificates, API keys, and linked IdPs reviewed when compromise is suspected?
9. **Recovery:** Do reset tokens have entropy, TTL, purpose binding, single-use; are helpdesk agents blocked from arbitrarily bypassing MFA?
10. **Notification/audit:** Are users notified; are events free of passwords, hashes, OTPs, cookies, or tokens?
11. **Federation:** Are IdP-managed passwords changed properly at the IdP?
12. **Testing/operations:** Are failure, replay, CSRF, concurrency, session revocation, and incident response procedures tested?

## 16. Practical exercise

An application lets users change their password while logged in. The API only checks the cookie, accepts `currentPassword` and `newPassword`, and stores `SHA-256(newPassword)` in the database. The system has no CSRF tokens, does not revoke other sessions, and sends no notifications. If a user forgets their password, a support agent can update the password directly after asking for birthdate and school name.

**Tasks:**

1. Identify at least **eight risks** across the change and recovery flows.
2. Redraw the sequence diagram for password change with reauthentication and step-up.
3. Propose verifier storage and atomic update mechanisms.
4. Design session/token revocation and post-change notification policies.
5. Redesign recovery/helpdesk so it does not rely on guessable data or act as an MFA bypass.
6. Write tests proving a stolen session cannot change the password on its own, CSRF is blocked, and recovery tokens cannot be reused.

**Reference hint:** require recent authentication; dedicated KDF password hashing with unique salt; CSRF protection; session/token revocation; audit and notifications; single-use time-limited recovery tokens bound to account/purpose; helpdesk verification and approval workflows; never ask users to disclose passwords/OTPs to staff.

## 17. Key takeaways

- **Password change** replaces credentials inside an accessible account; **password reset/recovery** is a separate flow for when the current password cannot be proven.
- A valid session alone is not always sufficient for sensitive operations. Require **recent authentication** and bind the result to the right subject, purpose, timestamp, and transaction.
- New passwords must be validated against policy and stored as a **password verifier** using a dedicated KDF with unique salt; never store plaintext or fast hashes.
- Changing a password requires clear decisions about **sessions, refresh tokens, access tokens, and other credentials**; changing a password does not automatically revoke everything.
- Recovery, email/SMS, helpdesk, and IdP linking can all become bypasses. Protect them proportionally to account value.
- Audits and notifications help detect unauthorized changes, yet must never contain raw passwords, OTPs, recovery codes, or tokens.

A secure password change flow proves the right actor is authorized to make the change, stores the new verifier properly, handles sessions consistently, and alerts the account owner to abnormal changes. These safeguards prevent an apparently simple operation from becoming a takeover point in the authentication lifecycle.
