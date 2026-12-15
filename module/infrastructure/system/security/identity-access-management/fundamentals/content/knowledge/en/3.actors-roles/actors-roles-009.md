# Relying Party

When a user selects “Log in with company account”, the application usually does not directly verify passwords or drive every MFA step. Instead, the application redirects the user to the login system, receives the result, and decides whether to create an access session.

In that relationship, the application plays the role of **Relying Party**, commonly abbreviated **RP**: a party that relies on authentication results or identity assertions from a trusted party to provide a service.

“Relying on” does not mean blindly trusting whatever arrives. The RP must establish the proper trust relationship, verify the result per protocol, map the identity accurately, and remain responsible for sessions and access rights at the application.

In IAM fundamentals, understanding the RP role helps separate SSO from authorization, connect external identities to internal accounts, and define responsibilities among applications, identity providers, APIs, and users.

## 1. Which party is the RP during a login?

### 1.1. Example of an invoice application using SSO

Lan opens the company’s invoice application:

1. The application does not yet have a session for Lan.
2. The application initiates a login flow with the configured identity provider.
3. Lan completes authentication at that party.
4. The application receives and verifies the result.
5. The application maps the external identity to an internal account.
6. If conditions are met, the application creates a session and applies appropriate permissions.

Here, the invoice application is the RP. It relies on an external authentication result yet still decides whether Lan may use the application and access which invoices.

An RP may be a web application, mobile application, or another client type depending on protocol and architecture. Not every RP has a backend capable of holding secrets the same way.

### 1.2. Protocol-dependent terminology

| Context | How to understand the role |
|---|---|
| General identity federation | RP uses authentication results or identity assertions under a trust relationship |
| OpenID Connect, OIDC | RP is an OAuth client using OIDC to authenticate users and receive information about them |
| SAML SSO | Service Provider (SP) role typically corresponds to the application-providing side relying on assertions from an IdP |
| WebAuthn | RP is the party using WebAuthn to register or authenticate credentials within its scope |

These usages are related yet do not have identical mechanisms throughout.

For example, an RP in WebAuthn is not necessarily receiving an ID token from an OIDC provider. Do not apply one protocol’s flow everywhere the term “Relying Party” appears.

This lesson focuses on RP in identity federation and uses OIDC as the primary example throughout.

### 1.3. RP is a role, not a standalone product

A system can play multiple roles across different relationships.

The invoice application is an RP when using OIDC to log in. That same application may act as a client when calling an API with an access token. The application’s API may act as a resource server when receiving token-protected calls.

A platform may also receive external identities and then provide identities to downstream applications. In that case, each trust relationship must be analyzed individually, rather than labeling the entire platform with one name and assuming all tokens have the same meaning.

## 2. Distinguishing RP from related actors

| Actor or role | Primary responsibility in OIDC example | What not to equate |
|---|---|---|
| User | Performs login interactions and uses the application | Not all self-sent user info has been verified |
| OpenID Provider, OP | Provides OIDC functionality, authenticates users per its mechanisms, and issues corresponding results | Does not implicitly manage all business permissions inside the RP |
| Identity Provider, IdP | Broad term for identity/authentication provider depending on context | Not every IdP uses the same protocol |
| Relying Party, RP | Initiates and verifies login flow, maps identity, manages application access | Not every API receiving tokens is the RP of the login flow |
| OAuth authorization server | Issues tokens per OAuth flows and system policies | OAuth alone does not fully define an OIDC login result |
| Resource server | Protects APIs or resources and checks access permissions | Should not use an RP-intended ID token as an API access token |

In OIDC, the OP handles relevant functions of the authorization system. Even so, user authentication responsibility and API authorization responsibility must still be distinguished architecturally.

Nor should `client_id` be treated as the user’s identity. It identifies the client in the protocol relationship; users are represented by other rules, such as `sub` at the issuer.

## 3. What does the RP trust and what is it responsible for?

### 3.1. Scoped trust

A trust relationship may allow an RP to rely on an OP to conclude:

- The result was issued by the exact configured source.
- It refers to a subject within that source’s identifier domain.
- It is intended for the corresponding RP or receiving context.
- Authentication info and attributes are interpreted per an appropriate agreement.

This relationship does not by itself allow the RP to conclude:

- Every user at the OP is allowed to use the application.
- The subject holds internal administrative permissions.
- Email is immutable and usable in place of an identifier.
- Every attribute is fresh and authoritative enough for every business operation.
- Logging out in one place immediately ends every session everywhere.

Trusting an OP for authentication does not mean handing over all security decisions of the application to the OP.

### 3.2. Responsibilities typically belonging to the RP

An RP needs to manage parts such as:

- Configuring accepted identity sources.
- Registering clients and appropriate callback addresses.
- Protecting login transactions and temporary data.
- Verifying results per protocol.
- Linking external identities to accounts.
- Deciding whether to create new accounts or deny when no link exists.
- Checking account status and memberships.
- Creating, protecting, and terminating application sessions.
- Applying RBAC, ABAC, and business conditions.
- Recording audit logs and handling permission changes.

Libraries or platforms can perform many of these parts, yet configuration and responsibility boundaries must be understood. Installing a login library does not define the application’s account, tenant, or permission policies.

### 3.3. Identity providers and RPs have different owners

The team operating the OP is responsible for the authentication system parts they manage. The application team is responsible for data, sessions, and access decisions at the RP.

For example, an OP may authenticate Lan accurately, yet the application assigns the wrong account due to using email as an unsafe linking key. The bug lies in the RP’s mapping step and is not solved merely by enabling MFA at the OP.

Conversely, an RP checking protocol rules properly still needs to know limits of attribute sources if using those attributes to grant permissions. Both sides must have clear contracts on data and change mechanisms.

## 4. Establishing trust relationships before login

### 4.1. Configuring accepted sources

The RP needs to know which OPs or issuers are permitted to participate.

Information may include:

- Issuer identifier.
- Protocol endpoints.
- Key sources and result verification mechanisms.
- Client ID, client type, and client authentication method if applicable.
- Registered callbacks.
- Used claims and mapping semantics.
- Session, authentication level, and account-linking policies.

Do not take an arbitrary issuer from a callback and automatically trust that source merely because it serves metadata or seemingly valid tokens.

In multi-issuer systems, choosing an issuer can be part of the login journey, yet the result must be bound to accepted configurations and the initiated transaction.

### 4.2. Metadata and keys also have trust boundaries

Metadata and key sets tell the RP which endpoints or keys verify tokens. They must be fetched from sources tied to the trust configuration per protocol.

A token must not be allowed to specify an arbitrary key URL and force the RP to fetch and trust that URL. Values like key identifiers assist selection within accepted mechanisms; they do not replace determining the key source.

Mechanisms are needed for updating keys, caching, and handling key rotation. At the same time, do not let any token with an unknown key identifier trigger unbounded external fetches.

### 4.3. Callbacks and post-login return addresses serve different purposes

A callback, commonly `redirect_uri` in OIDC, is where protocol responses are received per registration and corresponding checks.

The address a user wants to open after login is application navigation state. It should not become an arbitrary callback or an open redirect.

Example:

```text
Registered callback:
  https://invoice.example.test/login/callback

Post-login path:
  /invoices
```

The RP must validate navigation destinations per application policy. Do not redirect users to an arbitrary external URL merely because that URL was sent at the start of the flow.

## 5. Illustrative OIDC flow from the RP’s perspective

The example below uses the authorization code flow with PKCE and appropriate transaction-binding data. This is a model for understanding responsibilities, not a guide to hand-roll the entire protocol.

### 5.1. Initiating a login transaction

The RP creates a temporary record for a login attempt, bound to the corresponding browser or client context.

The record may contain:

```text
Expected issuer
Client configuration used
Allowed callback
State for binding the response
Expected nonce in the authentication result
Protected PKCE code verifier
Transaction lifetime
Validated internal navigation destination
Pending or consumed status
```

The RP sends the request to the configured endpoint. It does not send all temporary secrets outward the same way: for instance, the code challenge is used in the authorization request, while the code verifier is kept for exchanging the code.

If the RP is a confidential client, client authentication credentials must be protected appropriately. Public client applications must not treat a secret embedded in browser-facing packages as a secret inaccessible to users.

### 5.2. User authenticates at the OP

The OP may use an existing login session or require Lan to authenticate. MFA or additional conditions may apply per policy.

The RP should not infer which method was used solely because the OP’s UI showed a screen. If access requires a specific authentication level, the RP must verify context data supported by the protocol and trust contract.

### 5.3. Receiving callback and checking transaction

The RP receives the response, locates the matching pending transaction, and verifies corresponding bindings.

Do not treat every callback containing a `code` as a valid login.

Cases that must be handled include:

- Transaction not found.
- Transaction expired or already consumed.
- Response does not match the initiated context.
- Error from the OP.
- Issuer or client configuration does not match the transaction.

With multiple OPs, the RP must preserve the link between the response and the chosen OP. Do not let a callback switch the application to a different source unintended by the transaction.

### 5.4. Exchanging the code and verifying the result

The RP performs the authorization code exchange per the client’s mechanism, using the corresponding callback and PKCE verifier.

Afterward, the protocol library or component verifies the result, including the ID token per applicable rules.

This step must complete before creating an account link or authenticated session. A successfully decoded JSON is merely data; it is not yet a trusted login result.

### 5.5. Mapping the account, then creating the RP session

After obtaining a valid result, the RP identifies the external subject, applies linking policy, and checks the internal account.

The RP creates a new session context, handles any prior session per session fixation defenses, and redirects the user to the validated destination.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Invoice application RP
    participant O as Trusted OP
    U->>R: Open application requiring login
    R->>R: Create transaction and binding data
    R-->>U: Redirect to OP per configuration
    U->>O: Perform authentication flow
    O-->>U: Return response to RP callback
    U->>R: Send callback
    R->>R: Verify pending transaction
    R->>O: Exchange authorization code per client mechanism
    O-->>R: Return result per protocol
    R->>R: Verify ID token and context
    R->>R: Map account and check status
    R-->>U: Create RP session and open permitted destination
```

The diagram depicts the case where an RP has a backend performing the code exchange. Other client types may have different implementations while still preserving corresponding protocol constraints.

## 6. Checks an RP must not skip

### 6.1. State, nonce, and PKCE have different roles

| Component | Purpose in illustrative model | Note |
|---|---|---|
| State | Binds response to initiated transaction and helps protect callback flow | Must be verified within transaction context; seeing the field is not enough |
| Nonce | Binds ID token to authentication request and helps prevent reuse outside intended transaction | When transaction requires nonce, corresponding value in result must be checked |
| PKCE | Binds exchanging the authorization code to the party holding the transaction’s code verifier | Does not replace checking issuer, tokens, or account policy |
| Client authentication | Proves client to endpoint per configured method, when applicable | Does not prove the user or replace all transaction bindings |

These mechanisms have related roles rather than being three names for the same thing. Configuration must follow the protocol and library in use; do not replace the whole set with an arbitrary string called an “anti-forgery token”.

Transaction data requires appropriate lifetimes, protection, and consumption mechanisms to prevent old responses from creating unintended sessions.

### 6.2. ID tokens must be verified against expected configuration

Commonly involved verification groups include:

| Group | Question to answer |
|---|---|
| Issuer | Does the issuer match the source accepted by the transaction and configuration? |
| Authenticity and integrity | Does the token pass verification using permitted algorithms, keys, and trust sources? |
| Audience | Does audience match the RP’s client, and are rules like `azp` checked when applicable? |
| Time | Is the token still valid and meeting protocol, profile, and policy timing rules? |
| Transaction binding | Do nonce and related conditions match the transaction being processed? |
| Subject | Is there a valid identifier to interpret per issuer and result type? |
| Authentication requirements | Does the result meet timing or assurance requirements the RP actually needs? |

Do not check only one item and skip the others. For example, a valid signature yet a token intended for another client is still not a login result for this RP.

Verification should be performed by an appropriate protocol library under clear configuration. Do not build your own token checker by merely decoding the payload, reading an email, and creating a session.

### 6.3. Distinguishing timing and authentication level claims

Data such as `iat`, `auth_time`, `acr`, and `amr` do not have the same meaning:

- Token issuance time is not necessarily when the user last re-authenticated.
- Authentication time info helps evaluate recent-authentication requirements when supported by protocol and flow.
- Authentication level or class must be interpreted per issuer and applicable contract.
- Recorded methods should not automatically map into a business permission.

If an application needs MFA for a sensitive operation, do not merely send a desired request and assume the OP met it. The RP must check the result per supported mechanisms and policies.

Nor should you assume an `acr` string from issuer A has the same meaning as an identical string from issuer B.

### 6.4. Error results must not create partial sessions

If the result is invalid, the RP must not create a session based on “seemingly right” data fields like email, name, or `sub`.

A failed flow must terminate safely, record necessary reasons, and allow restarting per design. Do not keep reusing old transactions indefinitely or turn a verification failure into a “guest login” while retaining the account read from the token.

User-facing messages can be simple, while operational logs store appropriate detail without containing credentials or full tokens.

## 7. Mapping external identities to internal accounts

### 7.1. Use scoped identifiers

An illustrative link:

```text
Issuer: https://login.example.test
Subject: user-19c
    ↓
Internal account: account-2048
```

In OIDC, the pair `iss` and `sub` is usually the basis for linking external identities. Do not use a bare `sub` as a global key across all issuers.

Do not alter identifiers to force matches, such as arbitrary case folding or stripping part of the issuer without following protocol and identity-source rules.

Subjects can differ across client contexts under pairwise mechanisms. Therefore, do not assume every RP sees the same `sub` for the same person.

### 7.2. Email and display name are not default linking keys

Email can change or be reassigned. Two sources can provide the same email yet lack the same verification level or administrative authority.

Even verified email info supports conclusions only within the verification process’s scope; it does not prove administrative rights, current employment, or that two accounts must be merged.

Linking an additional login method to an account can change who can control that account. Thus, it is a security operation requiring ownership and appropriate verification workflows.

### 7.3. Lacking an account does not mean automatic creation

An RP may apply one of these policies:

- Allow only pre-provisioned accounts.
- Create accounts at login under approved conditions.
- Require an invitation or membership beforehand.
- Route to a registration or review workflow.
- Deny when identity source or relationship does not match.

Account creation at login, commonly called just-in-time provisioning, needs clear rules on accepted sources, account types, memberships, and initial permissions.

Do not grant an administrative role merely because a claim has the value `admin` if the RP does not trust that source for the corresponding authorization purpose.

### 7.4. Responsibility-boundary pseudocode

```text
function finishLogin(request):
    transaction = consumeBoundLoginTransaction(request)
    if transaction is missing or expired:
        rejectAndStop()

    result = oidcLibrary.completeAuthorizationCodeFlow(
        request = request,
        expectedIssuer = transaction.issuer,
        clientConfiguration = transaction.clientConfiguration,
        expectedRedirectUri = transaction.redirectUri,
        expectedNonce = transaction.nonce,
        pkceVerifier = transaction.pkceVerifier
    )

    if result is not valid:
        recordLoginFailureWithoutSecrets()
        rejectAndStop()

    externalIdentity = {
        issuer: result.validatedClaims.iss,
        subject: result.validatedClaims.sub
    }

    account = resolveAccountAccordingToProvisioningPolicy(externalIdentity)
    if account is missing or account.status != ACTIVE:
        denyAndStop()

    replaceSessionWithAuthenticatedContext(
        account,
        result.validatedAuthenticationContext
    )

    recordLoginSuccess(account, externalIdentity)
    redirectToValidatedInternalDestination(transaction.returnPath)
```

This is pseudocode, not the API of a specific library. The transaction consumption step represents checking and using the transaction under replay-prevention mechanisms; a failed transaction may require initiating a new one.

The code also does not mean every RP must share the same backend or account schema. It clarifies that protocol verification must precede trusting identity, and account policy must precede creating an application session.

## 8. The RP still must authorize at the application

### 8.1. Successful login is not enough to access data

After Lan logs in, the invoice application must check relationships such as:

```text
Active internal account
+ membership in the invoice’s tenant
+ invoice.read permission within that scope
+ resource and context conditions
→ allow or deny decision
```

The OP may authenticate Lan completely accurately, yet Lan lacks membership in tenant B. The RP must deny tenant B’s data despite the valid login session.

An issuer accepted for a customer group also does not automatically hold authority to create memberships in every organization.

### 8.2. Claims become policy inputs only under explicit rules

If an RP uses external roles or departments, it must determine:

- Which source is allowed to assert that value.
- What the value means in the application.
- Which tenant or scope it applies to.
- How it is updated and revoked.
- How policy handles missing or conflicting values.

For example, an `admin` role from a partner organization may only mean administration within that organization. It is not by default administration of the entire application.

The RP’s RBAC and ABAC must preserve scope and data sources. Do not import every claim into the session and use them as approved permissions.

### 8.3. Distinguishing ID token, application session, and access token

| Component | Primary purpose | Does not replace |
|---|---|---|
| ID token | User authentication result intended for RP per OIDC | Token to access all APIs |
| RP session | Maintains user context at the application per RP policy | Any OP sessions or other RPs |
| Access token | Accesses resource servers per token’s scope and conditions | An OIDC login result automatically valid for any RP |
| Refresh token, when issued | Allows requesting new tokens per issuing system’s policy | Permanent permissions or guarantee the internal account is still permitted |

If the browser sends requests to an API, the API needs authentication and authorization mechanisms matching its design. Do not accept an ID token merely because the token has the right name or email.

An application acting as both RP and resource server must still distinguish evidence types, audiences, and policies at each receiving point.

## 9. Sessions and logout are the RP’s own responsibility

### 9.1. OP session and RP session are two different contexts

A session at the OP helps users log into applications without re-entering credentials on every application switch, depending on policy.

A session at the RP governs how the user continues using that specific application.

The two sessions can have different lifetimes and conditions. The fact that an ID token was valid at login time does not mean the RP session may last indefinitely. Conversely, an ID token’s lifetime does not define the entire lifecycle of the application session.

The RP needs clear policies for inactivity timeouts, absolute lifetimes, re-authentication, and sensitive operations.

### 9.2. Protecting sessions after receiving identity

For web applications using cookies, the RP must consider:

- HTTPS and secure cookies.
- `Secure`, `HttpOnly`, and `SameSite` per functionality and deployment.
- Creating or rotating session context after login to avoid retaining access from a prior session.
- CSRF protection for appropriate operations.
- Invalidating sessions and clearing client-side data upon logout.
- Limiting exposure of session identifiers via URLs, logs, or unnecessary channels.

Cookie settings must fit the callback flow and library-supported mechanisms. Do not set values mechanically and assume every login flow works or is protected.

Tokens needed only at the backend should be kept and protected within that scope. Do not push all tokens and claims out to the browser merely so the UI has display info.

### 9.3. Logout has multiple scopes

It is necessary to distinguish:

- Logging out of the current RP.
- Ending the session at the OP.
- Notifying or handling session termination at related RPs.
- Revoking issued API access tokens and grants.

One action does not automatically execute all the others.

If only the RP session is destroyed while the OP session remains, the next login may complete without prompting for credentials again, depending on OP policy. If only the OP logs out without the RP receiving or processing the corresponding mechanism, the RP session may remain.

Logout and revocation mechanisms must be supported, configured, and operated per specific architecture. Do not promise “instant logout everywhere” merely because the application has a logout button.

### 9.4. Just-in-time provisioning does not replace lifecycle revocation

An RP may create an account upon receiving a valid login result. Yet a user who leaves the job or whose membership expires may not log in again before continuing to use an existing session.

Therefore, the application needs appropriate mechanisms to receive or check changes, such as provisioning sync, status updates, live checks, or bounding staleness of sessions and permissions.

You must clearly answer: after revocation, which sessions, tokens, or caches may still be accepted, and for at most how long?

## 10. Examples of decisions the RP must handle itself

### 10.1. Two issuers return the same email

The RP supports login from two organizations. Both results contain email `lan@example.test`.

**Reasoning:** two external identities remain distinguished by source and subject. The RP does not automatically merge accounts based solely on email.

If linking is needed, appropriate policy and evidence are required. Otherwise, a source with lower authority over email could become a login path into an account it does not control.

### 10.2. Valid token yet intended for another client

An ID token with a valid signature and unexpired time was issued for another application.

**Reasoning:** that token does not satisfy a login result for the current RP. Checking signature and lifetime is insufficient; audience and applicable binding rules must be checked.

The RP must deny it rather than creating a session based on the email looking right.

### 10.3. Has SSO yet lacks membership

Lan logs in successfully yet has not been invited to tenant A.

**Reasoning:** valid external authentication does not create internal membership if policy does not permit it. The RP may show a permission request flow or deny access per design.

Do not take a tenant from the query string and attach Lan to that tenant automatically.

### 10.4. Operation requiring recent authentication

Lan already has an RP session from earlier yet wants to perform a sensitive operation.

**Reasoning:** the RP evaluates re-authentication or required assurance conditions. If initiating an additional flow, it must verify the result meets requirements, rather than merely receiving a new token and assuming Lan just completed MFA.

When a token was issued does not by itself prove the user just re-authenticated.

### 10.5. OP locked the user yet RP session remains active

The source account was locked after the RP created a session.

**Reasoning:** revocation and status update design must be reviewed. Locking at the OP can block subsequent authentications yet does not implicitly end every already-issued RP context.

The RP must apply defined mechanisms and latency limits, rather than relying on “already using SSO” as a revocation guarantee.

## 11. Auditing and operating trust relationships

### 11.1. Recording enough to explain the outcome

An illustrative event:

```json
{
  "event": "federated_login_accepted",
  "rp_client_ref": "invoice-web",
  "identity_issuer": "https://login.example.test",
  "identity_subject_ref": "user-19c",
  "local_account_id": "account-2048",
  "mapping_result": "existing_link",
  "session_action": "new_authenticated_context",
  "request_id": "request-71f",
  "occurred_at": "2026-10-01T08:00:00Z"
}
```

This is an illustrative schema. A system can store other references matching data requirements, provided it still explains the identity source and mapping outcome.

Error categories must be distinguished such as transaction errors, protocol verification errors, disabled accounts, and missing permissions at the application. They have different causes, owners, and handling methods.

### 11.2. Do not turn logs into a credential store

Do not log full authorization codes, code verifiers, client secrets, session cookies, or tokens just to aid debugging.

Nor is it necessary to log every user claim in every event. Identifiers and mapping relationships can still allow activity correlation, so appropriate access permissions and retention periods are needed.

Untrusted inputs from callbacks must also be handled in ways that do not corrupt or mislead logs.

### 11.3. Managing configuration changes as security changes

The following changes can directly affect who can log in:

- Adding an issuer.
- Changing metadata or key sources.
- Changing callbacks and client configuration.
- Changing account linking rules.
- Allowing a claim to grant roles or memberships.
- Changing required authentication levels.
- Changing session and revocation policies.

You must know who may change them, who reviews them, and how misconfigurations are detected.

When the OP rotates keys, changes configuration, or encounters outages, the RP needs clear observability and error handling. Do not fix issues by disabling issuer, audience, signature, or lifetime checks to “let users log in temporarily”.

## 12. Common design mistakes

| Mistake | Consequence | Appropriate design |
|---|---|---|
| Calling every token receiver an RP with the same mechanism | Confusing roles and evidence types | Define protocols and roles at each boundary |
| Decoding ID token and trusting email | Creating sessions from unverified data | Complete protocol checks before mapping |
| Checking only the signature | Accepting results for wrong issuer, client, or transaction | Check all applicable conditions |
| Trusting arbitrary issuer or key URL from input | Expanding trust relationships unintentionally | Restrict to accepted configurations and transactions |
| Merging accounts by email by default | Attaching wrong login methods | Link using scoped identifiers and ownership workflows |
| Treating successful SSO as sufficient permission | Accessing ungranted tenants or features | Perform authorization at the application |
| Using ID token to call all APIs | Wrong token purpose and audience | Use access mechanisms suited to each resource server |
| Retaining access capabilities from prior session | Increases session fixation risk | Create session boundaries after authentication |
| Treating logout in one place as logout everywhere | Other sessions or tokens remain valid | Explicitly design logout and revocation scope |
| Using login provisioning instead of full deprovisioning | Old permissions persist after changes | Manage lifecycles of accounts, memberships, and sessions |
| Skipping checks when OP fails | Opening login paths without sufficient basis | Handle errors per policy, preserving trust boundaries |

## 13. Design questions you must be able to answer

1. Which source does the RP rely on, under which protocol, and to conclude what?
2. Where are issuers, clients, callbacks, metadata, and keys managed?
3. By which mechanism are responses bound to the right login transaction?
4. Which component verifies tokens and applicable protocol conditions?
5. With which identifier are external identities linked to accounts?
6. When no account exists yet, what is the policy for creation, invitation, or denial?
7. Which source manages roles, memberships, and authorization attributes?
8. What are the RP session’s lifetime, re-authentication conditions, and revocation mechanisms?
9. Within what scope does logout affect the RP, OP, and API tokens?
10. When identity sources or permissions change, at most how long until the application updates?
11. Do logs distinguish federated authentication errors, account errors, and authorization errors?
12. Who can modify trust relationships and mapping rules?

## 14. Key takeaways

An RP is the party using authentication results or identity assertions under a trust relationship. In OIDC, the RP is a client using the OP’s results to authenticate users; it is not simply a place reading a token containing personal info.

The RP’s responsibilities include transaction binding, protocol verification of results, identity mapping, and session protection. Scoped identifiers such as issuer and subject preserve accurate links, while email or display names should not decide account merging on their own.

SSO enables sharing authentication mechanisms, yet tenant permissions, application sessions, account lifecycles, and auditing still require clear design at the RP. The more specific the trust relationship, the better least privilege and access decision explainability can be applied.
