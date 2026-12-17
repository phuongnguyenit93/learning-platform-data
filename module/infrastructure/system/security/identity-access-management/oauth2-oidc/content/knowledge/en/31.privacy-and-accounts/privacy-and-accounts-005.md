# Account Linking, Account Recovery, and Ownership Verification

A user may sign into the same service using multiple methods: a local account, an enterprise account, or an identity from an OpenID Connect (OIDC) provider. They may also lose access to one method and need to recover their account. These operations directly affect data ownership and session control, so they must be designed as security transactions with explicit verification.

**Account linking** associates an external identity with an existing account in the application. **Account recovery** restores access when a user loses a sign-in method or authentication factor. **Ownership verification** verifies that the requester genuinely controls the account or identity method being linked or recovered.

OAuth 2.0 delegates resource access; OIDC provides identity authentication information to clients. When linking accounts, the application must verify the OIDC identity from a trusted issuer and bind that identity to the right local account. A matching email address or display name is not sufficient proof that two accounts belong to the same individual.

This lesson applies to web, mobile, and service applications in the OAuth 2.0/OIDC module. It focuses on stable identifiers, link and unlink workflows, account recovery, ownership verification, preventing account takeover, and protecting personal data.

After this lesson, learners will be able to:

- Distinguish an application account from an identity issued by an OpenID Provider.
- Use the issuer and subject pair to identify a stable OIDC identity.
- Design account linking requiring verification of both the existing account and the new identity.
- Prevent login CSRF, account swapping, and linking an identity to the wrong account.
- Distinguish application-level account recovery from Identity Provider recovery.
- Build recovery flows with risk controls, notifications, and session revocation.
- Design unlinking, merging, and sign-in method changes without losing account control.
- Reduce personal data leaks and account enumeration risks in support workflows.

## 1. Application accounts and OIDC identities

An application usually maintains an internal account record to store profiles, business data, settings, and permission relationships. Users may sign into that account using one or more authentication identities.

For example, the same application account may be linked with:

- An identity from an enterprise OpenID Provider.
- An identity from an external login provider.
- A local login method managed by the application.
- An additional authentication factor such as a passkey or MFA factor.

Three concepts must be distinguished:

| Concept | Meaning |
|---|---|
| Application account | Internal account holding data and permissions in the service |
| External identity | Identity managed by an issuer or Identity Provider |
| Authentication method | Method the user uses to prove access, such as password, passkey, or federated login |

An external identity can be used to sign into an application account. It is not necessarily the entire application account. If a user removes an identity, data and permissions in the application account can remain; the application must ensure the user still has a valid sign-in method before allowing unlinking.

### 1.1. Using issuer and subject as the identity key

In OIDC, an ID token contains the `iss` (issuer) and `sub` (subject) claims. This pair identifies the subject within the issuer's scope:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-7f3a91",
  "aud": "web-client-123",
  "exp": 1796400000
}
~~~

Applications should store external identities by the verified issuer and subject pair. Example logical key:

~~~text
external_identity_key = (issuer, subject)
~~~

Do not use `sub` alone as a global key because two different issuers can issue the same subject string to two different people. Likewise, do not use email, display name, or phone number as the primary identifier unless the issuer guarantees stability and uniqueness.

Some issuers support pairwise subject identifiers, meaning the same person may receive different `sub` values across different clients or sectors. Applications should not auto-merge these subjects merely because profile emails or names match. If linking across identities is needed, a separate controlled verification workflow is required.

### 1.2. Verify the ID token before using an identity

Clients must trust claims only after verifying the ID token per OIDC. Basic checks include:

- Valid signature against the issuer's trusted keys.
- `iss` matches the exact issuer configured for the transaction.
- `aud` contains the application's client ID.
- `exp` is still valid and other time conditions pass.
- `nonce` matches the initiated authentication transaction.
- `azp` is verified per OIDC rules when multiple audiences exist.
- Additional claims are used strictly per agreed semantics and profile.

Do not merely decode the payload and read `sub`. An ID token with a valid signature but wrong audience, wrong nonce, or from a different issuer must never be used to link identities.

Access tokens are meant for calling resource servers. Do not use an access token in place of an ID token to identify the signed-in user unless a specific protocol/profile defines appropriate identity verification.

### 1.3. Email is not proof for linking

Two accounts displaying the same email address do not necessarily belong to the same individual:

- Emails can change or be reassigned to someone else.
- Some issuers do not guarantee email uniqueness.
- The `email` claim may be unverified.
- Emails may be aliases, shared addresses, or organization-managed addresses.
- An email verified at issuer A does not prove the user controls an account at issuer B.

The `email_verified` claim is meaningful only under the issuer's contract and policy. It does not replace OIDC identity verification or verifying control of the current application account.

Never automatically merge two application accounts solely because their emails match. Merging account data is a distinct business operation with higher impact than account linking and requires its own confirmation, conflict checks, and auditing.

## 2. Account linking is a security transaction

Account linking lets a user add a sign-in method to an existing application account. For example, a user signed in with a local account wants to link an enterprise identity for future SSO.

A secure flow must verify both sides:

1. The user controls the current application account.
2. The user controls the external identity to be linked.
3. The link request was initiated in the right session and for the right purpose.
4. The external identity is not already attached to another application account per uniqueness policy.
5. The user confirms the outcome before linking data is modified.

Verifying only the external identity is insufficient. If an attacker tricks a user into signing into the attacker's account and binds that identity to the victim's application account, the attacker can retain a future access path.

### 2.1. Verify the current account before linking

Before starting a link flow, the application should confirm the user holds a valid session and has permission to manage sign-in methods. For sensitive actions, require reauthentication or step-up authentication per policy.

For example, the application can require reauthenticating with a passkey or recently registered factor. Do not treat a long-lived session cookie or an open settings page as sufficient proof for linking.

If the OIDC ID token contains `auth_time`, `acr`, or `amr`, the application can evaluate them per issuer semantics and policy to assess authentication recency, level, or method. Do not assume any arbitrary `acr` value equals MFA; configure accepted assurance levels explicitly.

### 2.2. Create a dedicated link transaction

When the user selects "Link account", the application creates a dedicated transaction for linking an identity. The transaction should store:

- Internal transaction ID.
- Currently signed-in application account.
- Initiating browser session or application context.
- Expected issuer and client ID.
- Redirect URI and token endpoint from trusted configuration.
- `state`, `nonce`, and PKCE verifier if using Authorization Code Flow.
- Creation time, expiration, and pending/consumed status.
- Transaction purpose set to account linking, not regular login.

Do not reuse `state` or verifiers from regular login flows for linking operations. Never allow the callback to choose the target application account from a URL parameter not bound to the transaction record.

### 2.3. Authenticate the external identity

The application opens an Authorization Code Flow with PKCE through an appropriate external user-agent. The authorization request should ask for `openid` and minimal claims needed to verify identity.

Upon callback, the application:

1. Verifies `state` matches the link transaction and current session.
2. Verifies the issuer response per configuration and supported mechanisms.
3. Exchanges the code using the exact redirect URI and PKCE verifier.
4. Verifies the ID token: signature, `iss`, `aud`, `exp`, `nonce`, and other OIDC checks.
5. Extracts `(issuer, subject)` from the verified ID token.
6. Checks that the external identity does not belong to another application account.
7. Displays the identity about to be linked with minimal, recognizable details.
8. Requires final confirmation based on risk level and policy.

Illustrative authorization request:

~~~text
response_type=code
client_id=web-client-123
redirect_uri=https://app.example.com/identity/link/callback
scope=openid
state=<unique-link-transaction-state>
nonce=<unique-oidc-nonce>
code_challenge=<base64url-sha256-verifier>
code_challenge_method=S256
~~~

This request is specifically for linking. Its callback must never automatically create a new login session or switch the currently signed-in account.

### 2.4. Check conflicts and persist links atomically

Before saving the link, verify:

- The external identity is not linked to another application account.
- The current application account is active and not locked.
- The link transaction is still pending, unexpired, and unconsumed.
- The user is still in the exact session that initiated the flow.
- Organizational or tenant policy permits this issuer and identity.
- No conflicting unlink, recovery, or merge operation is underway.

Enforce uniqueness constraints at the data layer to prevent two concurrent requests from linking the same external identity to two application accounts. The check-and-write must be atomic or protected by an appropriate transaction/constraint.

Illustrative data model:

~~~text
ApplicationAccount
  account_id
  status
  created_at

ExternalIdentity
  identity_id
  issuer
  subject
  account_id
  linked_at
  verified_at

UNIQUE(issuer, subject)
~~~

Actual schemas may vary, but the issuer/subject pair must be treated as unique within the scope supported by the application. Do not use email as a uniqueness key in place of external identity.

### 2.5. Confirm and notify

After linking succeeds, the application should display the newly added method and send a notification to a previously registered contact channel. The notification should inform the user:

- A new login identity was linked.
- Timestamp and issuer type or linking method.
- How to review or unlink if they did not perform the action.
- How to report suspicious activity.

Never include tokens, authorization codes, or authentication data in notifications. If high-risk signals exist, require extra confirmation or temporarily delay activating the link per policy.

## 3. Defending against account linking attacks

### 3.1. Login CSRF and link injection

An attacker generates an authorization response for their own identity and delivers the callback to a victim. If the application only checks that the ID token is valid without checking `state` and transaction purpose, it may attach the attacker's identity to the victim's account.

Defenses:

- Random `state`, unique per link transaction and bound to the current session.
- Transaction record explicitly specifying target account and `purpose=link`.
- PKCE so the code can only be exchanged by the transaction holding the verifier.
- `nonce` binding the ID token to the initial authentication request.
- Verification of issuer and redirect URI.
- Disallow regular login callbacks from acting as linking callbacks.
- Display final confirmation before writing the link.

### 3.2. Account swapping

Account swapping happens when an external identity is linked to the wrong application account because session context changed, the callback ran in another session, or transaction data was overwritten.

Example: User A starts a link flow; the browser session switches to User B; the callback returns and the application uses the new session to write the link. Without binding the transaction to the original session/account, the identity can be attached to the wrong account.

Defenses:

- Bind the link transaction to the authenticated account ID and session ID.
- Verify the session has not changed per policy before completing.
- Never take the target account ID from callback parameters or client request bodies.
- Use a separate transaction record for each link attempt.
- Consume the transaction once using an atomic operation.
- Require reauthentication if the session shows signs of change or staleness.

### 3.3. Identity already linked to another account

If an external identity is already attached to an application account, do not automatically move it to a new account just because the user proved access to that identity. Reassigning links can be disguised account takeover or account merging.

Applications need a dedicated transfer workflow that verifies control over both the old and new accounts, evaluates associated data, and notifies previously registered channels. If the old account cannot be verified, route to controlled support/recovery workflows instead of automatically reassigning the identity.

### 3.4. Do not auto-link by email

Never use matching emails to auto-link two identities. If the product wants to suggest possibly related accounts, treat email only as a display hint and require the user to complete two-sided verification. Do not reveal that an email already has an account if doing so enables account enumeration.

## 4. Unlinking and managing sign-in methods

Unlinking is also a sensitive operation. An attacker might try to remove the account owner's method and replace it with their own identity, or a user might accidentally lock themselves out of their account.

Before unlinking, the application should:

- Verify the current user and require reauthentication according to risk.
- Check that the account retains another valid sign-in or recovery method.
- Explain the impact of unlinking on SSO, data, and access.
- Verify the external identity is not the sole mandatory method under organizational policy.
- Record an audit event and notify verified channels.

Do not allow unlinking the last method if doing so leaves the account inaccessible or unrecoverable, unless a verified alternative workflow exists and the user clearly understands the consequence.

Unlinking from an application account does not necessarily sign the user out of the Identity Provider. Nor does it necessarily revoke access tokens or refresh tokens issued to another client. If the application stores its own tokens, handle revocation and credential removal per policy; if the SSO session at the issuer must end, use the appropriate logout flow.

### 4.1. Account linking vs. account merging

| Operation | Meaning | Primary risk |
|---|---|---|
| Account linking | Adds an external identity as a method to access the same application account | Linking wrong identity or session hijacking |
| Unlinking | Removes an identity from an application account | User loses login method or locks account |
| Account merging | Combines two application accounts and business data | Data loss, permission conflicts, mis-transferring assets |
| Account recovery | Restores access to an application account | Attacker bypasses verification and takes over account |

Do not treat merging as a sub-step of linking. When two application accounts already exist, merging can affect transaction history, ownership, audit trails, tenants, subscriptions, and legal data. It requires a dedicated process verifying ownership on both accounts, resolving conflicts, and preserving traceability.

## 5. Account recovery: where does recovery happen?

In federated systems, distinguish two recovery types:

**Identity Provider recovery:** The user loses the ability to sign into their account at the issuer—for example, forgetting a password or losing an MFA factor. This workflow is managed by the issuer. Relying party applications should not reset passwords or fake recovery for external accounts.

**Application account recovery:** The user can still sign into an issuer but loses all methods linked to the application account, or loses access to a local account. This workflow is managed by the application and must verify ownership of the application account.

For example, if an employee cannot sign into their corporate Identity Provider, the relying party app should direct them to their organization's support workflow. If a user loses the phone holding their app passkey while still holding a registered recovery method, the app can use its own recovery flow to restore sign-in methods.

### 5.1. Assessing risk levels

Recovery is an attractive target for attackers because it can bypass MFA or alter sign-in methods. Before accepting recovery, assess:

- Does the account have access to sensitive data or transactions?
- Does the user still hold any trusted sign-in session?
- Is there another registered authentication factor available for verification?
- Was the recovery channel recently changed or showing signs of compromise?
- Does the request come from an unusual device, location, or behavioral pattern?
- Are email, phone, MFA, and password changes requested simultaneously?
- Were there recent link/unlink activities or permission changes?

A single risk signal does not prove fraud, but it may warrant stronger verification, delaying the operation, or escalating to manual support.

### 5.2. Recovery methods

Methods may include:

- Pre-generated recovery codes with high entropy stored safely by the user.
- Registered backup passkeys or authentication factors.
- Verification via a previously verified contact channel.
- Support workflow checking identity and evidence per policy.
- Organizational admin recovery for enterprise accounts, with auditing and clear authorization.

Never rely solely on guessable knowledge such as birth dates, security questions, or public information. Never treat access to a mailbox just changed within the same recovery flow as independent proof to recover the account.

Email or SMS can serve as a verification channel, but assurance depends on risks of mailbox takeover, SIM swapping, forwarding, and contact-change flows. For sensitive accounts, require an independent factor or enhanced verification step.

### 5.3. Recovery codes

Recovery codes should:

- Be generated with a cryptographic random number generator.
- Have sufficient entropy and contain no personal data.
- Be single-use only.
- Be stored hashed server-side if verified locally, never in plaintext.
- Have attempt limits and rate limiting.
- Be invalidated after use or when the user generates a new set of codes.
- Never appear in logs, analytics, or support emails.

Users should be instructed to store recovery codes securely and generate a new set if compromise is suspected. Recovery codes should not be re-sent in plaintext after creation.

### 5.4. Contact-channel verification

If using email or SMS:

1. Send only to an address or phone number verified prior to starting recovery.
2. Generate a random, short-lived, single-use token.
3. Store the token hash server-side bound to account, purpose, and expiration.
4. Rate-limit requests and verification attempts.
5. Do not change the primary email/phone in the same verification step unless the new channel is independently proven.
6. After successful recovery, notify both old and new channels per policy.
7. Record audit events without tokens or secret codes.

A recovery link should point to an official HTTPS origin, avoid forwarding through untrusted domains, and carry no sensitive data beyond the required random token. Recovery pages must prevent open redirects and avoid loading unnecessary third-party scripts.

### 5.5. Manual support

A support process may be needed when a user loses all factors. Support staff should not rely solely on name, email, phone number, or easily searchable public information.

The process should include:

- Consistent verification scripts matched to risk level.
- Separation of requester, approver, and executor for high-impact actions.
- Minimal evidence collection with clear retention limits.
- Full audit of handler, timestamp, reason, and outcome.
- Escalation mechanisms when account takeover is suspected.
- Post-recovery notifications and an option to report unauthorized action.

Support agents must never ask users to send passwords, OTPs, recovery codes, or private keys. No internal process should allow staff to learn or reuse a user's authentication secrets.

## 6. Completing recovery safely

Recovery does not end the moment a user resets a factor. The application must address old credentials and sessions that an attacker might control.

After successful recovery, consider:

1. Resetting or enrolling new authentication methods via a verified process.
2. Revoking old refresh tokens, grants, or sessions per policy.
3. Ending other sessions if risk suggests an attacker may be signed in.
4. Requiring fresh sign-in on trusted devices.
5. Inspecting linked identities and removing links identified as fraudulent.
6. Requiring reconfirmation of new contact information via a separate workflow.
7. Sending security alerts to channels registered prior to recovery.
8. Applying cooldown periods or restricting sensitive actions if risk is high.

Do not preserve all refresh tokens merely because the user just reset a password. An attacker may hold old sessions or tokens. Establish revocation policies matching credential types and architecture.

### 6.1. Session and token revocation

State layers may be independent:

- Application session.
- Refresh tokens and grants at the authorization server.
- Issued access tokens.
- SSO session at the Identity Provider.
- Device credentials such as passkeys or certificates.

Logging out of the application does not necessarily revoke the SSO session. Revoking a refresh token does not necessarily invalidate issued JWT access tokens immediately if APIs only verify signatures locally. Removing an external identity from an application account also does not automatically clear the session at the issuer.

Therefore, the recovery policy must specify which sessions and tokens are revoked, which mechanisms are invoked, the maximum window for old permissions to cease, and which APIs need additional state checks.

## 7. Protecting privacy during linking and recovery

Account linking and recovery often handle sensitive data such as email, phone numbers, issuer identifiers, sign-in history, devices, and verification evidence. Collect only the data needed for the stated purpose.

### 7.1. Claim minimization

When making OIDC requests, request only needed scopes and claims. Do not request profile, address, birth date, or contact information if only issuer and subject verification are needed for linking.

Do not copy the entire ID token into the user profile. Store required fields like issuer, subject, verification timestamp, and minimal metadata per policy. If tokens must be kept to call APIs, store them per purpose and separate retention periods with appropriate protection.

### 7.2. Preventing account enumeration

Recovery endpoints can be abused to probe whether an email or phone number has an account. Ensure:

- Consistent external responses for existing and non-existing accounts.
- Do not reveal the count of linked methods or full contact channels.
- Rate-limit across multiple dimensions such as IP, account identifier, and device.
- Apply appropriate anti-automation without creating excessive friction for legitimate users.
- Never put account IDs or internal details in public URLs.
- Log and alert on unusual repeated probing patterns.

Messages can say "If the information matches an account, we will send instructions" rather than confirming an email has an account.

### 7.3. Protecting audit logs

Audit logs must suffice for investigations:

- Who requested link, unlink, or recovery.
- Related application account and external identity using appropriate internal identifiers.
- Issuer and client ID used.
- Timestamp, outcome, denial reason, or verification steps.
- Which sessions and credentials were revoked.
- Support agent or administrator who intervened, if any.

Never log passwords, OTPs, recovery codes, authorization codes, access tokens, refresh tokens, raw ID tokens, or unnecessary sensitive evidence contents. Restrict log viewers, retention duration, and usage purposes.

## 8. Account linking flow model

A secure linking flow can be modeled as follows:

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Application
    participant IDP as OpenID Provider
    participant DB as Account store

    U->>APP: Signed in, selects Link identity
    APP->>APP: Reauthenticate / step-up
    APP->>APP: Create link transaction + state + nonce + PKCE
    APP->>IDP: Authorization request via browser
    IDP->>IDP: Authenticate user
    IDP-->>APP: Redirect callback + code + state
    APP->>APP: Validate state, issuer, and transaction
    APP->>IDP: Token request + code_verifier
    IDP-->>APP: ID token
    APP->>APP: Verify signature, iss, aud, exp, nonce
    APP->>DB: Check (iss, sub) not yet linked
    DB-->>APP: Identity available
    APP->>U: Confirm identity to be linked
    U-->>APP: Confirm
    APP->>DB: Persist link atomically
    APP-->>U: Display success and send notification
~~~

The key point is that the callback only completes an already initiated link transaction. Successful ID token verification alone does not permit writing the link; the application must still verify the session, target account, uniqueness, and confirmation per policy.

## 9. Common mistakes

### Auto-linking by email

**Mistake:** If emails from two issuers match, the application merges identities or accounts.

**Risk:** Emails can change, be reassigned, or be unverified; an attacker can take over an account using a matching address.

**Fix:** Use verified issuer and subject to identify external identities. Require verifying both the current application account and the new identity.

### Verifying only the external account

**Mistake:** Once the user finishes OIDC login, the application immediately links the identity to the currently open account.

**Risk:** Login CSRF or callback injection can attach the attacker's identity to the victim's account.

**Fix:** Reauthenticate the current account, use dedicated `state`/`nonce`/PKCE for the link transaction, bind the transaction to the account and session, and confirm before writing.

### Reusing the login callback for linking

**Mistake:** The same callback handles both login and linking without distinguishing transaction purpose.

**Risk:** A login response can be misinterpreted as a linking request or vice versa.

**Fix:** Bind an explicit purpose to the transaction record, verify purpose at the callback, and allow only valid state transitions.

### Reassigning an external identity belonging to another account

**Mistake:** Allowing re-linking when an identity is already in use simply because the user just authenticated with the issuer.

**Risk:** Can hijack the old account or mis-transfer data and permissions.

**Fix:** Enforce uniqueness constraints. Use a dedicated transfer/merge workflow verifying control of both application accounts with full auditing.

### Recovery relying only on a new email

**Mistake:** The user enters a new email and receives a recovery link at that address.

**Risk:** An attacker can change the contact channel before proving account ownership.

**Fix:** Send challenges to a previously verified channel or require an independent factor. Changing a contact channel is a separate transaction requiring verification.

### Failing to revoke old sessions after recovery

**Mistake:** Resetting a password while keeping all refresh tokens and sessions intact.

**Risk:** An attacker holding a session continues accessing the account.

**Fix:** Identify sessions, grants, and tokens to revoke; notify the user; require fresh sign-in per risk level.

### Allowing unlinking of the last method

**Mistake:** Letting a user remove the final identity without adding a recovery method.

**Risk:** The account becomes locked out or requires manual support intervention.

**Fix:** Check remaining login and recovery methods; require adding and verifying an alternative method before unlinking.

### Revealing accounts in recovery responses

**Mistake:** APIs return "email does not exist" or list linked methods.

**Risk:** Attackers enumerate user lists and prepare targeted attacks.

**Fix:** Use consistent external responses, rate limiting, information masking, and enumeration monitoring.

## 10. Implementation checklist

| Area | Verification question |
|---|---|
| Identity key | Is the external identity keyed by verified issuer and subject? |
| ID token | Are signature, `iss`, `aud`, `exp`, `nonce`, and OIDC conditions checked? |
| Link initiation | Has the user verified the current application account and stepped up when needed? |
| Transaction | Are `state`, `nonce`, PKCE verifier, and purpose dedicated per link transaction? |
| Session binding | Is the transaction bound to the initiating account ID and session? |
| Conflict | Is there a uniqueness constraint for external identities and concurrent linking handling? |
| Confirmation | Does the user clearly see the identity to be linked and confirm per policy? |
| Unlink | Are remaining login/recovery methods checked and security notifications sent? |
| Recovery | Is issuer recovery distinguished from application recovery? |
| Proof of ownership | Are recovery channels previously verified, and tokens short-lived and single-use? |
| Revocation | Are compromised sessions, refresh tokens, grants, and identities explicitly handled? |
| Privacy | Are claims minimized and responses free of account enumeration? |
| Audit | Are link, unlink, recovery, and manual support audited without logging secrets? |

Security tests should cover:

1. ID tokens with wrong issuer, audience, nonce, signature, or expiration.
2. Two issuers issuing the same `sub` value must create two separate external identities.
3. Two identities sharing an email must not be auto-linked.
4. Link transaction callback submitted in a different session.
5. Mismatched `state` or transaction purpose.
6. Two concurrent requests attempting to link the same external identity to two accounts.
7. Identity already linked to another account.
8. Unlinking the last method when no alternative exists.
9. Expired, replayed, or brute-forced recovery tokens.
10. Consistent external responses for recovery requests targeting existing vs. non-existing accounts.
11. Old refresh tokens or sessions persisting after successful recovery.
12. Support agents attempting recovery without policy-required evidence.

## 11. Practical scenario

A service management application lets users sign in with a local account or organizational SSO. A user created an account with a personal email and later wants to link an enterprise identity for convenient login.

The first version of the application automatically looked up application accounts by email in the ID token and attached the external identity on email match. This approach failed to verify that the user controlled the existing local account and did not distinguish issuers. Someone could receive a reassigned email, or an issuer might issue emails with different semantics.

The team changed the workflow:

- The user signs into their current application account and reauthenticates with a registered factor.
- The application creates a link transaction bound to account, session, issuer, and purpose.
- Authorization Code Flow uses PKCE; `state` and `nonce` are uniquely generated.
- The callback verifies `state` and issuer before exchanging the code.
- The application verifies the ID token, extracts `(issuer, subject)`, and checks the identity does not belong to another account.
- The user confirms the identity to be linked; the record is saved under a uniqueness constraint.
- The application sends a notification about the new method and provides an unlink option if the user did not initiate it.

Months later, the user loses the device holding their passkey. They still have a previously generated recovery code. The application verifies the single-use recovery code, requires enrolling a new method, revokes old sessions and refresh tokens per policy, and notifies the registered contact channel. If the user had no remaining recovery method, the request would route to a verified, audited support workflow.

This design cleanly separates application account ownership, external identity control, and recovery capabilities. One authentication event at an issuer does not automatically authorize altering every link or recovering all application data.

## 12. Self-check

**Scenario 1:** Two ID tokens from two different issuers have the same `sub` and email. Can the application treat them as the same external identity?

No. External identities must be identified by the issuer and subject pair. Email and subject alone are insufficient to merge identities across issuers.

**Scenario 2:** A user is signed into application account A and completes OIDC login for identity B. Can B be linked to A immediately if the ID token signature is valid?

Not sufficient. The application must verify `state`, `nonce`, issuer, audience, PKCE transaction, session/target account, uniqueness, and require confirmation per policy. It must also prove the user currently controls account A.

**Scenario 3:** An identity is already linked to another application account. The user proves they can sign into the issuer. Can the identity be moved to a new account?

Not automatically. A separate link transfer workflow is needed, verifying control of both the old and new accounts, evaluating data, and auditing. If the old account cannot be proven, use recovery/support workflows.

**Scenario 4:** A user forgets their password at their corporate Identity Provider. Should the relying party application reset that password itself?

No. Account recovery at the issuer is the responsibility of the Identity Provider or managing organization. The relying party directs the user to the appropriate support workflow and handles recovery only for its own application account.

**Scenario 5:** A user loses a device but still has a recovery code. After verifying the code, should the application preserve all old sessions?

No, not by default. Assess risk and revoke potentially compromised sessions, refresh tokens, or grants; require fresh sign-in and enrolling a new method per policy.

**Scenario 6:** A user wants to unlink the only identity currently used to sign in. What should the application do?

Require the user to set up and verify an alternative login or recovery method first, explain the impact, and reconfirm the action. Never leave an account locked out outside an explicitly designed workflow.

## 13. Key principles to remember

- Application accounts and external identities are two distinct objects.
- Use the verified issuer and subject pair to identify an OIDC identity; never auto-link by email.
- Account linking requires verifying control over both the current application account and the new external identity.
- Each link transaction needs its own `state`, `nonce`, PKCE verifier, issuer, and purpose, bound to the right account/session.
- Uniqueness constraints prevent one external identity from being simultaneously attached to multiple application accounts.
- Unlinking must ensure a valid login or recovery method remains.
- Distinguish Identity Provider recovery from application recovery; each side is responsible for the accounts it manages.
- Recovery requires strong proof of ownership, single-use tokens, rate limiting, notifications, and auditing.
- After recovery or an incident, evaluate revoking old sessions, grants, and tokens.
- Minimize claims, prevent account enumeration, and never log credentials or recovery secrets.
