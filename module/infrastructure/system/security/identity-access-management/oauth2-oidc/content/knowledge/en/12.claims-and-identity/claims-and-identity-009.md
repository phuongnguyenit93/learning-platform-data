# Account Linking and Account Ownership Verification

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, a user can sign in to the same application using multiple Identity Providers (IdPs) or multiple accounts at the same provider. **Account linking** allows verified identities to be bound to one internal account so the user can use multiple sign-in methods while still accessing their proper profile and permissions.

Account linking is a sensitive security operation: if an application attaches someone else's identity by mistake, an attacker can sign in to the victim's account or hijack data access. Therefore, the application must verify that the user controls both the current account and the external account being linked. Never automatically link solely because two accounts share the same email address.

OAuth 2.0 provides the authorization mechanism; OpenID Connect (OIDC) adds identity authentication. In OIDC, the application uses a verified ID token to identify an identity from an issuer; an access token is used to call a resource server with appropriate scopes and audience. This lesson applies to web, SPA, mobile, and services generally, independent of Java or Spring Security.

## 1. What Problem Does Account Linking Solve?

An application may allow users to sign in with a corporate account, a partner account, or an external identity provider. If every sign-in creates a new internal profile, the same person ends up with multiple profiles, fragmented data, and hard-to-manage access rights.

Account linking creates a relationship between one internal account and one or more verified external identities. For example, a user can link an organizational OIDC account with a personal login account to use either method to sign in to the same profile.

Three operations must be distinguished:

| Operation | Meaning | Primary risk |
|---|---|---|
| Account linking | Attaching an external identity to an existing internal account | Attaching the wrong identity, account takeover |
| Account merging | Combining two internal profiles into one profile | Data loss, wrong permissions, tenant boundary violation |
| Account recovery | Restoring account control when a login method is lost | Attackers exploiting the recovery flow |

Linking does not automatically mean merging. When two internal profiles already exist, the application needs a separate verified merging workflow checking data conflicts, permissions, and audit history. Never silently merge two profiles just because they share the same email.

## 2. External Identification: Using the Issuer and Subject Pair

In OIDC, the **issuer (iss) and subject (sub)** pair is the basis for identifying a subject at an OP. Issuer identifies the identity provider; subject is the user identifier assigned by the issuer.

For example, two ID tokens might contain:

~~~json
{
  "iss": "https://login.corp.example",
  "sub": "user-83a91",
  "aud": "portal-client"
}
~~~

~~~json
{
  "iss": "https://accounts.partner.example",
  "sub": "user-83a91",
  "aud": "portal-client"
}
~~~

Even though sub is identical, the two identities are still different because the issuers differ. Never use sub alone as a global key. An external identity is typically represented by the verified issuer and subject pair:

~~~text
external_identity = (issuer, subject)
~~~

Some OPs use pairwise subject identifiers, meaning the same user can receive different sub values depending on the client or sector identifier. Applications should not try to infer that two subjects are the same person solely from email, display name, or profile data.

In multi-tenant systems, issuer and connection configuration must be scoped per tenant. Never use a user-supplied issuer to create an identity link. If the same issuer is configured across multiple provider connections or tenants, the data model must also store connection/tenant context to distinguish the exact scope.

## 3. Email Is Insufficient to Prove Account Ownership

Email is a mutable profile attribute that can be reassigned or unverified. Two accounts having the same email do not mean they belong to the same person or that the signed-in user controls both.

Cases that can cause confusion:

- A provider returns an email without confirming it has been verified.
- A user changes their email at one provider while the old email is assigned to someone else.
- An organization reuses the email address of a departed employee.
- Two providers have different rules for email verification.
- An account uses email as a username without guaranteeing the user currently controls the mailbox.
- A provider issues email aliases or anonymized email addresses.

The claim email_verified=true can be a useful signal under the provider's contract, yet it still does not replace verifying control of both accounts in a linking flow. Email is also not a stable linking key equivalent to the issuer and subject pair.

**Principle:** never automatically link or merge solely based on matching emails. Require the user to sign in to the internal account they own and separately authenticate the external account to be linked.

## 4. Verifying Ownership of Both Accounts

A secure workflow requires proof for both sides:

1. **Current internal account:** the user is already signed in to the exact target account and that session is protected.
2. **External account:** the user completes a new OIDC Authentication Request with the provider they want to link; the client verifies the returned ID token and identity.
3. **Linking intent:** the user sees the provider/account to be added and confirms the action.
4. **Transaction binding:** the callback is bound to the exact internal session, state, issuer, redirect URI, nonce, and PKCE verifier of the linking transaction.
5. **Uniqueness:** the external identity is not already attached to another internal account per data constraints.

Merely having an internal login session does not prove the user owns the external account. Conversely, merely authenticating successfully at an external provider does not prove the user is authorized to attach that identity to an arbitrary internal account.

For accounts holding sensitive data or privileges, the application should require recent re-authentication of the internal account near the time of linking, such as using an appropriate max_age and verifying auth_time. If policy requires a higher assurance level, request the provider-committed authentication context and verify the acr/amr result per contract. Never treat the mere fact that an application session is still valid as proof that the user just re-authenticated.

## 5. Linking Flow with OIDC

A typical flow starts when the user is signed in to an internal account and chooses "Link account". The application creates a dedicated transaction, redirects the user to the external provider, and receives the callback. After verifying the external identity, the application checks the original internal session and asks the user to confirm.

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Application
    participant OP as OpenID Provider
    U->>APP: Signed in to internal account
    U->>APP: Selects Link external account
    APP->>APP: Create link transaction, state, nonce, PKCE
    APP->>U: Redirect to authorization endpoint
    U->>OP: Authenticate external account
    OP->>U: Redirect callback with code and state
    U->>APP: Callback
    APP->>APP: Verify state, session, and issuer
    APP->>OP: Exchange code with PKCE verifier
    OP->>APP: Token response and ID token
    APP->>APP: Verify ID token, iss, sub, aud, nonce
    APP->>U: Display identity to be linked
    U->>APP: Confirm
    APP->>APP: Check conflicts and write link atomically
    APP->>U: Notify link succeeded
~~~

In practice, the authorization request must use response_type=code, registered client ID, and registered redirect URI. The client generates a fresh state, nonce, and PKCE verifier for the linking attempt. If the application supports multiple issuers, the transaction record must store the expected issuer and the callback must have an appropriate issuer-binding mechanism.

Linking does not need broad API scopes if the goal is solely identity authentication. Request only openid and the minimum scopes/claims needed. Do not ask for access to external data such as email, contacts, or calendar if the linking feature does not need them.

## 6. Verifying the ID Token Before Creating a Link

The ID token is the OP's authentication assertion. The client may use iss and sub only after verifying the ID token per OIDC.

Minimum checks:

- **Signature:** verify the signature using the issuer's trusted key, using an allowed algorithm.
- **Issuer (iss):** exact match with the selected issuer bound to the transaction.
- **Audience (aud):** contains the application's client ID; check azp when applicable.
- **Expiration:** exp is not expired; check time claims such as iat per policy.
- **Nonce:** matches the nonce stored in the transaction record.
- **Subject (sub):** present, valid, and stored verbatim together with the issuer.
- **Authentication time:** check auth_time when the request uses max_age or policy requires recent authentication.
- **Authentication context:** check acr/amr if linking policy requires a specific assurance level or method.

Never just decode the JWT payload and trust claims. Decoding does not verify the signature or issuer. Never take sub from query strings, user-entered forms, or an access token lacking an appropriate identity contract.

If calling the UserInfo endpoint to fetch additional attributes, the client sends the access token over HTTPS via the proper mechanism and must confirm that sub in UserInfo matches sub in the verified ID token. UserInfo data must never replace the verified identifier or automatically overwrite sensitive internal attributes.

## 7. Binding the Link Transaction to the Internal Session

This is especially critical: the callback from the external provider must return to the exact internal account that initiated the linking operation.

A transaction record may include:

| Field | Purpose |
|---|---|
| link_transaction_id | Linking transaction identifier |
| internal_account_id | Target signed-in internal account |
| internal_session_id | Internal session initiating the action |
| state | Matching the authorization response |
| issuer | Expected provider |
| client_id | Client registration in use |
| redirect_uri | Registered callback |
| code_verifier | PKCE verifier for the transaction |
| nonce | OIDC nonce for the transaction |
| created_at, expires_at | Creation and expiration timestamps |
| status | pending, processing, confirmed, completed, or failed |

The record must be stored server-side or in appropriately protected storage. It needs a short lifetime and must be single-use. When the callback arrives, the application verifies state, transaction status, session binding, and issuer before exchanging the code.

Never take internal_account_id from callback parameters. Never let the user alter an account ID in the confirmation request to change the target account. The link target must come from the transaction record created within the authenticated internal session.

If the internal session expires, the user logs out, or the user switches accounts while the transaction is pending, the client must cancel or require re-initiating the transaction. Never attach the newly authenticated external identity to a new internal account just because the callback is still valid.

## 8. Preventing CSRF, Login CSRF, and Account-Linking CSRF

CSRF attacks can trick a victim's browser into submitting an unintended linking request. Login CSRF can log a victim into an attacker's account; in a linking context, an attacker may try to attach an attacker-controlled identity to the victim's account.

Required controls:

- Generate a random state per transaction, store it with the internal session, and verify it strictly at callback.
- Use PKCE S256 to bind the authorization code to the initiating client.
- Use a dedicated nonce and verify it in the ID token.
- Bind the transaction to the authenticated internal session, not merely relying on generic browser cookies.
- Protect the link start, confirm, and cancel endpoints with appropriate CSRF protection.
- Require an explicit confirmation action after displaying the external identity.
- Do not write the link solely because the callback arrived; the callback only verifies identity, while the link operation requires a policy-based confirmation step.
- Process transactions once and guard against race conditions.

State, PKCE, and nonce address different risks. Never use one value to replace all others. In particular, PKCE does not prove the user is authorized to attach an external identity to an internal account; session binding and linking confirmation remain necessary.

## 9. Conflict Checks and Unique Data Constraints

Before writing a link, the application must check whether the external identity is already attached to any account. A unique constraint at the data layer is needed so that two concurrent requests cannot attach the same external identity to two different accounts.

A conceptual model:

~~~text
ExternalIdentity
  id
  internal_account_id
  issuer
  subject
  provider_connection_id
  linked_at
  linked_by
  last_authenticated_at

UNIQUE(provider_connection_id, issuer, subject)
~~~

The exact unique key depends on the multi-tenant model and how provider connections are identified. If the issuer is a global identifier in the system, the issuer and subject pair may suffice; if the same issuer is configured across multiple tenants or connections, the corresponding scope must be included.

The write process needs atomicity:

1. Start a data transaction.
2. Verify the target internal account still exists and the user still has permission to modify it.
3. Verify the external identity is not attached to another account.
4. Verify the internal account does not already have a conflicting link under policy.
5. Write the association and audit event within the same transaction.
6. Commit; if the unique constraint is violated, reject and require the conflict-handling workflow.

Do not rely on a pre-write check while ignoring race conditions. Two concurrent requests can both observe the identity as unlinked. Unique constraints and data transactions are the final line of defense.

## 10. Handling an External Identity Already Belonging to Another Account

If the issuer and subject pair is already linked to another internal account, the application should not automatically transfer the link or merge profiles. This could indicate the user picked the wrong account, an account is compromised, or pre-existing data.

Safe handling:

- Reject the current linking operation.
- Display a generic message without revealing personal details of the account currently owning the identity.
- Write an audit event with an internal reason code, without logging tokens or sensitive authentication data.
- Direct the user to an account recovery or verified support workflow.
- Transfer or remove the old link only when the current account owner is verified and policy permits.
- Never use matching emails as grounds to automatically transfer ownership.

The message might say "This identity cannot be linked to the current account; please use the recovery flow or contact support." Avoid revealing the email, name, or ID of the other account, as such information can facilitate account enumeration.

## 11. Confirming Intent and Notifying the User

After verifying the provider identity, the application should display enough information for the user to recognize the account being added, such as the provider name and verified account name per display policy. Do not display tokens, sensitive internal subjects, or unnecessary data.

The confirmation prompt should clarify:

- Which external account will be linked.
- Which internal profile that account will be permitted to sign in to.
- Which attributes the application will receive or store.
- Which API access rights are requested, if any.
- Where the user can unlink it and what happens after unlinking.
- That linking does not automatically share all data from the provider without corresponding scopes/consent.

Displaying confirmation helps users catch mistaken choices or unexpected providers. For high-risk accounts, internal re-authentication may be required immediately before the final confirmation action.

## 12. Unlinking and Protecting Recovery Capability

Unlinking removes the relationship between an external identity and an internal account. This is not a logout, token revocation, or account deletion at the provider.

Before allowing unlinking, the application must verify that the user still has another sign-in or recovery method. If the external identity is the sole method, unlinking could permanently lock the user out.

Steps to perform:

1. Authenticate the user acting on the exact internal account.
2. Clearly display the identity to be removed.
3. Verify another active login/recovery method exists.
4. Require re-authentication if policy demands it.
5. Delete the association in a data transaction and log an audit event.
6. Revoke related tokens or grants if the application holds them and policy requires it.
7. Notify the user and record the outcome.

Do not delete the account at the IdP when the user only asks to unlink. Do not automatically revoke all application sessions unless policy requires it; unlink, logout, and revoke are separate operations. If the provider supports event notifications or grant revocation, execute them per contract and record success/failure status.

## 13. Auditing, Notifications, and Anomaly Detection

Account linking changes the methods usable to access an account, so clear auditing is required. Logs should capture:

- Internal account ID and external identity reference protected or hashed per policy.
- Verified issuer/provider connection.
- Link, unlink, rejection, or conflict action.
- Timestamp, request/correlation ID, and outcome.
- Internal session or actor that initiated the action.
- Policy reason or appropriate internal error code.

Never log authorization codes, access tokens, refresh tokens, full ID tokens, PKCE verifiers, session cookies, or authentication secrets. If subjects need correlation in logs, use a de-identified reference or appropriate protection mechanism.

Security notifications should be sent to the user when a new identity is linked or removed, especially for sensitive accounts. You may prompt the user to review recent activity if anomalous linking occurs, such as from a new device or right after account recovery.

## 14. Attack Scenarios and Defenses

| Scenario | Consequence | Mitigation |
|---|---|---|
| Auto-linking on matching email | Someone else's identity can be attached to the account | Verify both accounts; use issuer+sub |
| Not binding callback to internal session | External identity can attach to the wrong account | Transaction record and session binding |
| Skipping state verification | Forged or swapped callbacks may be accepted | Random, single-use, session-bound state |
| Skipping PKCE or using wrong verifier | Authorization codes can be stolen/improperly exchanged | Per-transaction PKCE S256 |
| Trusting unverified ID tokens | Attackers can spoof issuer/subject | Verify signature and OIDC claims |
| Using sub alone without iss | Two providers can issue the same subject | Use issuer and subject pair |
| Two concurrent link requests | One identity could be attached to multiple accounts | Unique constraint and atomic transaction |
| Automatically transferring linked identity to another account | Takeover or loss of valid link | Recovery workflow verifying owner |
| Unlinking the last login method | User loses access | Check alternative methods before unlinking |
| Logging tokens or callback URLs | Credential leakage | Redact logs and strip code from URL after callback |

## 15. Applying Across Web, SPA, Mobile, and Services

### Web Backend

The backend stores the session and link transaction server-side. When a signed-in user chooses to link a provider, the backend generates state, nonce, PKCE, and binds the transaction to the internal account/session. The callback is handled server-side, verifies the ID token, and writes the link only after user confirmation.

Session cookies need appropriate protection attributes such as Secure, HttpOnly, and SameSite. Link/unlink endpoints require CSRF protection and server-side authorization checks.

### SPA and BFF

An SPA can initiate Authorization Code + PKCE, but should not make the final sensitive account-linking decision using JavaScript data alone. XSS can read or manipulate transaction state. A BFF can hold the transaction record, verifier, and session binding on the server, while performing token verification and writing the association.

Without a BFF, the backend still needs to verify the OIDC result and bind the link request to the internal session. Never trust a frontend flag such as linkConfirmed=true without server-side authentication.

### Mobile

Mobile apps typically use the system browser for OIDC and return to the app via an app link/claimed HTTPS link or securely configured URI scheme. The app must maintain transaction state, nonce, and PKCE verifier per link attempt, bind them to the current internal account, and reject callbacks not belonging to the transaction.

If the device is lost or the user switches accounts while linking is pending, cancel the transaction or require restarting. Never attach an old callback to a new account session.

### Services and Multi-Tenant Systems

Service-to-service client credentials represent a workload, not proof that an end-user owns an account. If a service performs linking on a user's behalf, it requires delegated user context and a trusted component verifying both identities.

In multi-tenant systems, associations must have clear tenant boundaries. Never allow an external identity from tenant A to link into an account in tenant B if policy forbids it. Check the tenant from the authenticated session and configured provider connection; never trust a client-supplied tenant ID.

## 16. End-to-End Example: Linking an Organizational Account with a Personal Account

An employee is signed in to an internal portal using a personal account. They want to link an organization-issued OIDC account so they can sign in via SSO next time.

The internal portal creates a link transaction bound to the current personal account, session ID, organizational issuer, redirect URI, state, nonce, and PKCE verifier. The browser redirects to the organization's OP. The user authenticates at the OP; the callback returns code and state.

The backend looks up the transaction by state, verifies the session still belongs to the initiating personal account, checks the response issuer, and exchanges the code at the stored issuer's token endpoint using the corresponding PKCE verifier. The backend verifies the ID token signature, iss, aud, exp, nonce, and sub. If recent authentication is required, the backend checks auth_time.

The internal portal displays the organizational account to be linked and asks the user to confirm. Before writing, the backend verifies that the issuer and sub pair does not belong to another internal account and writes within a transaction enforced by a unique constraint. Upon success, the portal logs an audit event and sends a notification to the user.

If the issuer-sub pair is already attached to another account, the system rejects linking and directs the user to a verified recovery workflow. Never transfer the association merely because the two accounts share the same email.

## 17. Implementation Checklist

Before enabling account linking, verify:

- [ ] Linking, merging, and recovery are clearly defined as distinct processes.
- [ ] External identities are identified by verified issuer and subject, along with tenant/provider connection when needed.
- [ ] Accounts are never automatically linked or merged based solely on matching emails.
- [ ] The user is authenticated into the target internal account.
- [ ] The external account is authenticated via OIDC Authorization Code Flow and a valid ID token.
- [ ] The ID token is verified for signature, iss, aud, exp, nonce, and required time claims.
- [ ] The link transaction stores internal account/session, issuer, redirect URI, state, nonce, and PKCE verifier.
- [ ] The callback is verified for state, issuer, session binding, TTL, and single-use status.
- [ ] The user sees the identity to be linked and explicitly confirms.
- [ ] A unique constraint and atomic transaction prevent duplicate links/race conditions.
- [ ] Identity conflicts are handled via verified recovery; links are never auto-transferred.
- [ ] Unlinking checks for remaining login/recovery methods.
- [ ] Audits and notifications are recorded without storing tokens or secrets.
- [ ] Backend/API enforces policy; never rely solely on frontend state.
- [ ] Tests cover CSRF, login CSRF, wrong-session callbacks, already-linked identities, concurrent requests, and unlinking the last method.

## 18. Key Takeaways

- Account linking attaches a verified external identity to an internal account; account merging and recovery are separate workflows.
- In OIDC, use the issuer (iss) and subject (sub) pair to identify an external identity; never use sub alone or email.
- Matching emails do not prove ownership of two accounts and are not grounds for automatic linking.
- Both the target internal account and the external account must be verified; callbacks must bind to the exact session and transaction.
- ID tokens are trusted only after verifying signature, issuer, audience, expiration, nonce, and required claims.
- State, PKCE, nonce, and session binding complement one another; no single mechanism replaces all the others.
- Check conflicts with a unique constraint and write links atomically to avoid race conditions.
- Unlinking must ensure the user retains a login/recovery method; unlinking does not mean logout or account deletion at the provider.
- Record audits and security notifications, while never storing authorization codes, tokens, verifiers, or session cookies.

When designing account linking, clearly define which internal account is the target, which issuer-sub is being verified, which session initiated the transaction, and how the system responds if the identity already belongs to another account. Those constraints ensure identities link to their rightful owners and prevent a convenient sign-in feature from becoming an account-takeover path.
