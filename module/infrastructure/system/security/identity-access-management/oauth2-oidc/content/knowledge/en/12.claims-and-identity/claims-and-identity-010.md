# Never Automatically Merge Accounts Solely Because Emails Match

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then explores authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson addresses the situation where a person signs in with multiple identity providers, or an existing application account shares the same email address as an identity newly received from OIDC. **Matching emails are insufficient to conclude that two identities belong to the same account and are not grounds to automatically merge data or access permissions.**

Applications must distinguish three concepts:

- **External identity:** a user account managed by an OpenID Provider (OP).
- **Account linking:** attaching a verified external identity to an internal account that the user controls.
- **Account merging:** transferring or combining data, permissions, history, and resources from two internal accounts into a single account. This is a separate operation with a larger impact than linking.

The scope is general protocol and architecture security, applicable to web apps, SPAs, mobile/native apps, and services. It does not use instructions specific to Java, Spring, or any particular framework.

After this lesson, learners can:

- Explain why OIDC identification should rely on the issuer and subject pair instead of email.
- Distinguish account linking from account merging.
- Understand the limitations of the email and email_verified claims.
- Design an identity-linking workflow requiring the user to prove control of both the current account and the new identity.
- Handle conflicts when an external identity is already attached to another account.
- Prevent login CSRF, account pre-hijacking, session swapping, and account-linking vulnerabilities.
- Design unlinking, recovery, notification, and auditing processes.

## 2. Why Do Matching Emails Not Prove Two Accounts Are One?

Email is commonly used as a username or contact detail. However, email does not guarantee global stability or uniqueness; addresses can change or be reassigned to someone else. There are many reasons why two records with the same email should not automatically be treated as one person:

- Users can change their email addresses over time.
- Mailboxes can be reassigned to someone else after the previous owner leaves an organization or closes an account.
- An address may be a shared email, group email, or organization-managed alias.
- Providers have different rules for email normalization, verification, and updates.
- One OP may return an unverified email; another OP may return email_verified=true under its own policy.
- An attacker can register or control an account at another provider with an email matching the victim's email.
- Email can change after an account has already been linked; that does not mean the external identity changed.

Example: Alice's internal account is created with alice@example.com. Another person gains control of that mailbox after the address is reassigned by the organization, then signs in via another OP. If the application automatically merges by email, the new person can be granted access to Alice's data.

Even when both OPs return email_verified=true, the application must not merge by default. This claim only shows that the OP verified the email address under that OP's own policy. It does not prove that the two external accounts share the same owner at all times, nor does it prove the owner has the right to inherit the internal account's data.

Email is suitable for display, contact, or assisting account lookup. Email should not be the primary key for linking external identities.

## 3. OIDC Identification: Issuer and Subject

OIDC identifies users via the **sub** claim in the ID token. The subject is a unique identifier within the issuer scope. Therefore, applications should recognize an external identity by the pair:

    (iss, sub)

Where:

- iss is the issuer configured by the application or verified via discovery.
- sub is the subject issued by the issuer in the verified ID token.

Example:

    iss = https://login.example.com
    sub = 00u123abc

Another OP may return the same email yet a different iss or sub. That is a different external identity until the user completes a linking workflow approved by the application.

### 3.1. Why Keep Both Issuer and Subject?

Storing sub alone is insufficient because two issuers can issue the exact same subject value for two different people. Storing iss alone is also insufficient because one issuer manages many subjects. The issuer + subject pair distinguishes identities within an established trust scope.

Never take iss from an unverified ID token to automatically select an OP or JWKS. The application must know expected issuers from configuration/trust registry, verify the signature, and check iss before using sub.

### 3.2. Public and Pairwise Subjects

OIDC supports public subject identifiers and pairwise subject identifiers. With pairwise subjects, the same person can receive different sub values across different clients or sectors to restrict cross-application activity linking.

Therefore:

- Never assume the same person always has the same sub across all clients.
- Never try to join different subjects solely because emails match.
- If an organization needs to recognize users across multiple clients, a separately designed and trusted identification/federation mechanism is required.
- Respect the OP's subject identifier policy and do not infer global identity outside the granted scope.

## 4. Distinguishing Account Linking and Account Merging

| Attribute | Account linking | Account merging |
|---|---|---|
| Purpose | Add a login method/external identity to an existing internal account | Combine two internal accounts |
| Result | Multiple external identities map to one internal principal | One principal receives data/permissions from multiple old principals |
| Required proof | Control of the current internal account and successful authentication with the new identity | Proof of control over both accounts, plus confirmation and data-handling workflow |
| Data impact | Typically does not move business data | Can transfer history, permissions, resources, ownership, and relationships |
| Primary risk | Attaching an attacker's identity to a victim's account | Mis-merging data, permissions, or identities of two people |

A person can link a corporate account and a partner account to the same internal account if the application supports it and the user proves control of both. That does not automatically mean the system should merge two internal accounts just because they share the same email.

If a product needs a merge feature, design it as a separate workflow with explicit confirmation, ownership conflict checks, and recoverability. Never silently turn an OIDC login into a merge operation.

## 5. What Do the email and email_verified Claims Mean?

OIDC may return these claims:

| Claim | Meaning | Limitations when linking accounts |
|---|---|---|
| email | Email address associated with the subject by the OP | Can change, be missing, be shared, or be reassigned |
| email_verified | OP asserts the email was verified per the OP's policy | Does not prove two issuers refer to the same subject or the same internal account ownership |
| sub | Subject identifier within the issuer scope | Must be used with issuer; may be pairwise |
| iss | Issuer that issued the ID token | Must match a trusted issuer |

email_verified=true is a useful signal regarding the OP's email verification status. Yet applications should not interpret it as "permitted to access the internal account with this email". An address verified at an earlier point in time can still be reused or change ownership later.

If an application needs to prove control of a mailbox for a specific task, it can perform separate email verification under its own policy. Even so, verifying a mailbox does not replace requiring the user to authenticate into the existing internal account before linking.

Do not normalize emails yourself by stripping dots, dropping +tag parts, changing case rules, or applying one provider's rules to every domain. Such transformations can cause two distinct addresses to be treated as one. If email comparison is needed, use documented normalization rules solely for appropriate display/lookup purposes, never as the sole basis for merging accounts.

## 6. Secure Account Linking Workflow

A linking workflow should start from an internal account that the user is already signed in to and controls.

### 6.1. Step 1 — Authenticate the Current Internal Account

The user signs in to the existing internal account. For sensitive operations like adding a login method, the application should require re-authentication or step-up authentication per policy, especially if the current session has existed for a long time.

Do not allow someone to sign in solely with a new external identity and claim an internal account with a matching email. The user must prove control of the internal principal first.

### 6.2. Step 2 — Create a Dedicated Linking Transaction

The backend creates a transaction record bound to:

- The signed-in internal principal_id.
- Authenticated browser/session context.
- Trusted configured issuer/provider.
- Dedicated state, nonce, and PKCE code_verifier.
- Redirect URI and token endpoint of the selected issuer.
- Transaction purpose set to link_identity, not ordinary login.
- Creation timestamp, expiration time, and pending status.

Never embed principal_id, verifier, or sensitive data into state for the client to echo back. State should be an opaque random value used to look up the transaction server-side.

### 6.3. Step 3 — Authenticate with the New OP

The client executes the OIDC Authorization Code Flow with PKCE. The authorization request uses the issuer selected from the trusted list, a registered redirect URI, and the minimum required scopes, usually including openid. Request email or profile only if the linking UI genuinely needs to display that information.

The user signs in at the OP. The application does not ask for or collect the OP password.

### 6.4. Step 4 — Verify Callback and ID Token

When the callback returns:

1. Look up the transaction by state and verify browser/session binding.
2. Check that the transaction is unexpired, pending, and unprocessed.
3. Verify the response issuer via an appropriate mix-up mitigation if multiple OPs exist.
4. Exchange the code at the token endpoint bound to the transaction using the PKCE verifier.
5. Verify the ID token: signature, algorithm, iss, aud, azp when needed, exp, iat, and nonce.
6. Extract sub from the verified ID token; never take subject from query parameters or unverified UserInfo.
7. If calling UserInfo for display info, verify UserInfo sub matches sub in the ID token.

Email may be displayed so the user recognizes the newly authenticated account, but never use it to automatically select the internal principal.

### 6.5. Step 5 — Check Conflicts and Write Link Atomically

The application looks up the external identity by the (iss, sub) pair:

- If not linked to any principal, proceed after user confirmation.
- If already linked to the current principal itself, handle idempotently and inform the user that the identity is already added.
- If already linked to another principal, reject linking. Do not auto-transfer the identity, do not merge two principals, and do not overwrite the existing link.

Checking and creating the mapping must be atomic with a unique constraint at the storage layer. Two concurrent linking requests must never create two invalid mappings.

Conceptual data model example:

    local_principal
      principal_id
      status

    external_identity
      issuer
      subject
      principal_id
      linked_at
      linked_by

    UNIQUE (issuer, subject)

Each external identity maps to only one principal under this policy. If a product has a multi-tenant model allowing the same identity to hold different relationships across tenants, clearly define tenant boundaries and unique keys; never blindly add tenant to the key just to bypass conflicts.

### 6.6. Step 6 — Confirm, Notify, and Audit

Before completing, clearly display the provider and appropriate identifying details for the user to confirm. After linking succeeds:

- Record an audit event containing principal, issuer, subject reference, timestamp, and outcome.
- Notify the internal account's registered contact channel if policy requires it.
- Delete transaction state, verifier, and nonce upon completion.
- Never write authorization codes, ID tokens, access tokens, or refresh tokens to the audit log.

Security notifications help account owners detect unauthorized linking of a new login method.

## 7. Handling Matching Emails When Accounts Are Unlinked

Suppose a user signs in with a new OP. The verified ID token returns:

    iss = https://identity.partner.example
    sub = partner-user-884
    email = alex@example.com
    email_verified = true

The application finds an internal account with email alex@example.com, yet no (iss, sub) mapping exists.

Safe behavior:

1. Do not automatically log in to the internal principal based solely on email.
2. Do not automatically merge profiles, data, or permissions.
3. Inform the user that this email is already in use and guide them to sign in to the existing account.
4. Once the user authenticates into the existing internal account, allow them to initiate an explicit linking flow.
5. If the user no longer has access to the old account, direct them to a recovery workflow with identity verification per policy.

Do not reveal excessive details about the existing account to an unauthenticated person. Error messages should avoid leaking personal data or enabling account enumeration.

## 8. Attack Types Related to Account Linking

### 8.1. Account Pre-Hijacking

An attacker can pre-create an account in the application using the victim's email, then link an external identity controlled by the attacker. When the victim registers or signs in later, the system may drop them into the attacker-prepared account.

Mitigations:

- Never auto-link external identities by email.
- Require authentication into the existing internal account before adding an identity.
- Do not let someone who has not verified a mailbox or proved account control squat on an identifier.
- Provide recovery and alerts when new login methods are added.

### 8.2. Login CSRF and Identity Injection

An attacker can initiate an OIDC flow with their own account and trick the victim's browser into completing that callback. If the application does not bind the callback to a transaction and browser session, the attacker's identity may be attached to the victim's session.

Mitigations:

- Random state, verified against transaction and browser/session binding.
- Dedicated PKCE S256 per transaction.
- Dedicated nonce verified in the ID token.
- Allow linking only when the transaction was initiated from an authenticated internal principal session.
- Complete callbacks once via atomic operations.

### 8.3. Session Swapping

If an application uses global state like current_user or pending_provider, one tab can overwrite another tab's transaction. The user might accidentally link an identity to the wrong principal.

Mitigations:

- Store principal ID, issuer, state, nonce, and verifier per transaction.
- Look up the exact transaction on callback using state.
- Verify principal/session binding is still valid before committing.
- Never select the principal by email or most recent transaction.

### 8.4. Issuer Mix-Up and Provider Substitution

If a client supports multiple OPs without binding the issuer to the transaction, a code from OP A could be sent to OP B's token endpoint, or a token could be verified against the wrong keys.

Mitigations:

- Permit only approved issuers.
- Store issuer and token endpoint in the transaction.
- Check the response issuer per RFC 9207 when supported or use dedicated redirect URIs per issuer.
- Verify ID token iss matches the expected issuer.
- Never let an email domain automatically select an issuer without a trusted discovery/federation process.

### 8.5. External Identity Already Belonging to Another Account

An attacker may attempt to link an identity already used by another principal. The system must not transfer the mapping merely because emails match or a new request authenticated successfully.

Mitigations:

- Unique constraint (iss, sub) at the data layer.
- On conflict, reject and direct to a controlled recovery process.
- Never disclose which principal owns the identity to unauthorized parties.
- Log conflict events for monitoring.

## 9. Unlinking and Account Recovery

Identity linking needs a complete lifecycle. Users may want to remove an OP, change login methods, or recover an account when losing access.

Before unlinking:

- Require the user to re-authenticate or step-up if the action is high-risk.
- Verify the account retains at least one valid login or recovery method.
- Warn if removing the identity will make the account impossible to sign in to.
- Clearly confirm which identity/issuer will be removed.
- Execute the change atomically and write an audit event.
- Notify the user per security policy.

If an identity is removed, the application must decide whether to revoke OP tokens or only delete the internal mapping. These two actions differ: deleting the mapping does not necessarily revoke issued tokens; revoking tokens does not necessarily delete internal sessions. Apply separate session/token policies and do not retain unneeded credentials.

Do not allow users to unlink the identity currently used in the active transaction if doing so leaves session state inconsistent. You may require signing in again with another method before completing.

## 10. Account Merge Is a Separate Workflow

If two internal accounts genuinely belong to the same person and the product requires merging, the merge workflow needs stricter controls than linking:

1. The user signs in and proves control of both accounts.
2. Identify the primary principal and the principal to be merged.
3. List data, resources, permissions, subscriptions, history, and relationships to transfer.
4. Detect conflicts in ownership, tenant, roles, and retention policies.
5. Require explicit confirmation before committing.
6. Execute data migration in a transaction or recoverable workflow.
7. Disable or mark the old principal per policy without erasing the audit trail.
8. Send notifications and store a full audit record.

Never use matching emails as an automatic trigger for merging. Never treat successful authentication with one OP as proof that the user controls two internal accounts.

## 11. Applying by Architecture

### 11.1. Web App with Backend or BFF

The backend is the right place to manage linking transactions and (iss, sub) mappings. The backend keeps principal_id, state, nonce, PKCE verifier, and issuer in a server-side transaction store. Session cookies use appropriate Secure, HttpOnly, and SameSite flags.

Callbacks must verify state, browser binding, issuer, and ID token before creating a mapping. Use unique constraints to prevent the same external identity from being attached simultaneously to two principals. Never use email as a join key between the internal user table and external identity table.

### 11.2. SPA

An SPA is a public client and requires authorization code with PKCE. It can store per-state transactions in sessionStorage, but should not use a single fixed key shared across tabs. XSS can read web storage data; if high protection is needed, consider a BFF holding verifiers and tokens server-side.

Linking decisions must be confirmed by the backend against the signed-in principal. Never let JavaScript send an arbitrary principal_id and have the backend trust that value.

### 11.3. Mobile/Native

Native apps use the system browser, authorization code with PKCE, and an app-bound redirect URI. Each linking action has its own state, nonce, and verifier. Callbacks are matched against a securely stored transaction and the active internal account session.

If the app is closed and reopened, restore only unexpired transactions with valid bindings. Never extract email from deep links or local data to decide which principal to link.

### 11.4. Services and Workloads

Backend services can manage external identity mappings on behalf of frontends. Service-to-service workflows should not automatically merge user identities by email in payloads. If identity must be propagated, use verified subject and issuer while preserving tenant context per trust policy.

With multi-tenancy, never infer tenant solely from the email domain part. Tenant membership must be determined from organizational configuration, trusted claims/authorization context, or an invitation/approval workflow. A company-domain email does not automatically prove a user has access to every tenant of that company.

## 12. Data Model and Processing Rules

A minimal model may include:

| Table/entity | Key fields | Role |
|---|---|---|
| Principal | principal_id, status, created_at | Internal account |
| External identity | issuer, subject, principal_id, linked_at | Mapping from OIDC identity to principal |
| Contact email | principal_id, email, verified_at, source | Contact email, separated from identifier key |
| Linking transaction | transaction_id, principal_id, issuer_id, state_hash, nonce, verifier, expires_at, status | Pending linking transaction |
| Audit event | principal_id, event_type, identity_reference, timestamp, result | Tracking linking/unlinking/merging |

Rules:

- External identities are looked up by verified issuer + subject.
- Email is stored as a contact attribute, not a linking key.
- One external identity must not be attached to multiple principals unless the product has an explicitly designed identity-sharing model.
- Checking and inserting mappings must be atomic.
- Do not update existing mappings when email changes.
- Do not delete audit trails when unlinking or merging.

Conceptual pseudocode:

    function linkIdentity(currentPrincipal, verifiedIdToken, transaction):
        require transaction.intent == "link_identity"
        require transaction.principalId == currentPrincipal.id
        require transaction.status == "processing"
        require transaction.notExpired()

        claims = verifyOidcIdToken(
            token = verifiedIdToken,
            expectedIssuer = transaction.issuer,
            expectedClientId = transaction.clientId,
            expectedNonce = transaction.nonce
        )

        identity = (claims.iss, claims.sub)

        atomically:
            existing = findExternalIdentity(identity)

            if existing belongs to currentPrincipal:
                return ALREADY_LINKED

            if existing belongs to another principal:
                return CONFLICT

            insertExternalIdentity(
                issuer = claims.iss,
                subject = claims.sub,
                principalId = currentPrincipal.id
            )

            writeAuditEvent("identity_linked")

        return LINKED

This pseudocode describes business constraints. Signature, issuer, audience, expiration, nonce, transaction, and session verification must be implemented using a trusted OIDC library.

## 13. Account Linking Security Checklist

- [ ] Never automatically merge or link accounts solely because emails match.
- [ ] Use the issuer + subject pair from a verified ID token as the external identity identifier.
- [ ] Issuer comes from configuration/trust registry; never from an unverified token or arbitrary email domain.
- [ ] Verify signature, algorithm, iss, aud, azp when needed, exp, iat, and nonce.
- [ ] If calling UserInfo, the sub claim must match the ID token.
- [ ] Treat email_verified solely as a claim per OP policy, not permission to access an internal account.
- [ ] Users must sign in to the internal principal before starting linking.
- [ ] For sensitive linking, require re-authentication or step-up.
- [ ] Every linking transaction has its own state, nonce, PKCE verifier, and issuer.
- [ ] Transactions are bound to the principal/session and callbacks are processed once.
- [ ] External identities already belonging to another principal are rejected; mappings are never auto-transferred.
- [ ] (issuer, subject) has a unique constraint in the data model.
- [ ] Email is stored separately from identifier keys; never use arbitrary email normalization rules.
- [ ] Unlinking checks remaining login/recovery methods and writes an audit event.
- [ ] Account merge is a separate workflow verifying both accounts, checking data, and requiring confirmation.
- [ ] Never write authorization codes, ID tokens, access tokens, refresh tokens, or verifiers to logs.
- [ ] Security notifications are sent when an identity is linked or removed.

## 14. Practice Exercises

1. An internal account and an ID token from another OP share the same email with email_verified=true. Explain why they must not be automatically merged.
2. Two OPs issue the same sub with different iss values. Show why using sub alone as the external identity key causes confusion.
3. A user signs in to internal account A and starts linking a new OP. List the fields that must be stored in the linking transaction and the callback verification steps.
4. External identity (iss, sub) is already linked to principal B while the user is signed in to principal A. Define a safe response and an appropriate recovery flow.
5. An SPA stores currentPrincipalId in localStorage and sends that value on callback. Analyze the risk and redesign so the backend obtains the principal from the authenticated session.
6. A user wants to remove the only OP currently allowing sign-in to the account. Propose the checks required before unlinking.
7. An organization has multiple tenants sharing the same email domain. Explain why the email domain does not automatically prove tenant membership.
8. Distinguish linking two external identities to one principal from merging two internal principals; state the evidence and data impact of each workflow.

## 15. Key Terms to Remember

| Term | Meaning |
|---|---|
| External identity | Identity managed by an issuer/OP |
| Issuer (iss) | Identifier of the OP issuing the ID token |
| Subject (sub) | User identifier within the issuer scope |
| Account linking | Attaching an external identity to an existing internal principal |
| Account merging | Combining data/permissions of two internal accounts |
| email_verified | Claim where OP confirms email was verified per the OP's policy |
| Pairwise subject | Subject identifier differing per client/sector to reduce cross-linking |
| Login CSRF | Tricking a browser into completing login with an unintended identity |
| Account pre-hijacking | Preparing or squatting on an account before the legitimate subject uses it |
| Session swapping | Mistakenly attaching an authentication result to another session or principal |
| Identity mapping | Record mapping issuer + subject to an internal principal |
| Recovery | Workflow for restoring account control when a login method is lost |

**Design principle:** use verified issuer and subject to identify an external identity; use email as contact info; require the user to prove control of the current account before linking; and treat account merging as a separate workflow. This prevents matching emails from becoming an avenue to grant unintended access or merge data belonging to two different people.
