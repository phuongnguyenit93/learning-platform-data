# Identity federation — Federating authentication across trust domains

> **Chapter:** Federation  
> **Topic:** Identity federation  
> **Scope:** A lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on how an application trusts authentication results from an Identity Provider (IdP), maps external identities to internal accounts, and maintains trust boundaries across OIDC, SAML, claims, sessions, and account lifecycle workflows.

## 1. What is identity federation?

**Identity federation** is a model in which a system accepts authentication results or identity attributes issued by another identity management domain, based on a configured trust relationship and protocol. Users can authenticate at an **Identity Provider (IdP)** and then access one or more **Relying Party (RP)** applications without each application having to collect and verify the user's password itself.

For example, a university manages student accounts at the university's IdP. An external learning platform redirects the user to the IdP to sign in. After authentication, the IdP sends the result via OpenID Connect (OIDC) or SAML. The learning platform validates the message against its trust configuration, maps the identity to an internal account, and creates an application-specific session.

Federation does not mean an application hands over full control to the IdP. The RP remains responsible for validating the protocol, deciding whether to accept the result, mapping to the right account, enforcing internal policy, managing sessions, and authorizing resources.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish between identity federation, Single Sign-On (SSO), authentication, and delegated authorization.
2. Describe the roles of the IdP, RP, user agent, assertion, ID token, and access token.
3. Explain the OIDC Authorization Code flow with PKCE and its mandatory checks.
4. Identify a SAML assertion, signature, audience, recipient, and validity period.
5. Map external identities to internal accounts without relying solely on email.
6. Evaluate claims regarding authentication methods, MFA, and authentication time.
7. Design tenant mapping, provisioning, logout, key rotation, and trust relationship revocation workflows.
8. Detect token substitution, issuer mix-up, replay, account-linking takeover, and confused deputy attacks.

## 2. Roles and trust boundaries

A federation flow typically involves the following parties:

| Component | Role | Security responsibilities |
| --- | --- | --- |
| **User** | The user wanting to access the application | Protects authenticators and verifies the login context. |
| **User Agent** | Browser or client application | Performs redirects and transports messages; not a trusted source to self-assert authentication results. |
| **Identity Provider (IdP)** | Authenticates users and issues results | Manages credentials, MFA, account lifecycle, signs assertions/tokens, and publishes metadata/keys. |
| **Relying Party (RP)** | Application receiving federation results | Validates messages, maps identities, enforces policy, creates sessions, and handles authorization. |
| **Resource Server** | API or service protecting resources | Validates access tokens and per-resource access permissions. |
| **Trust configuration** | Configuration of the relationship between IdP and RP | Defines issuer, endpoints, keys, client ID, redirect URI, audience, and policy. |

~~~mermaid
flowchart LR
    U["User"] --> B["Browser / User Agent"]
    B -->|"Authorization request"| I["Identity Provider"]
    I -->|"Authentication at IdP"| U
    I -->|"Code / Assertion / Token"| B
    B -->|"Callback / Response"| R["Relying Party"]
    R -->|"Verify + map identity"| P["Internal principal"]
    P --> S["RP session"]
    S --> A["Authorization and APIs"]
~~~

**The IdP authenticates; the RP decides whether to trust and how to use that result.** The IdP may state "this subject signed in using method X," but the RP must still verify the signature, issuer, audience, expiration, transaction, and trust contract. The RP must also decide which account in its own system corresponds to that subject.

### Trust does not arise automatically from a redirect

The browser returning to a callback URL does not prove a successful login. An attacker can manipulate the URL, send a forged response, or exploit a misconfigured client. Only a message verified according to the protocol and matching an active pending transaction may be used to establish a principal.

## 3. How do federation, SSO, and delegated authorization differ?

These three concepts often appear together but are not synonymous:

- **Identity federation:** establishing a trust relationship so that one domain accepts identity/authentication results from another domain.
- **Single Sign-On (SSO):** the user experience of signing in once and accessing multiple applications without re-entering credentials in each application. SSO is often built on top of federation.
- **Delegated authorization:** allowing an application or client to access resources on behalf of a user with limited scopes/permissions, typically via OAuth 2.0.

| Concept | Core question | Example |
| --- | --- | --- |
| Authentication | Who is proving control of the credential? | The IdP verifies a password and passkey. |
| Federation | Which domain's results does the RP trust, and under what contract? | The application trusts the university's issuer. |
| SSO | Does the user have to sign in again at every application? | One IdP session is used for both the student portal and the library. |
| Delegated authorization | Which APIs is the client allowed to call, and within what scope? | A calendar app is granted read-only calendar scope. |

OAuth 2.0 is primarily an authorization framework; it does not itself define a user authentication standard. **OpenID Connect (OIDC)** adds an identity layer on top of OAuth 2.0, including the ID Token and authentication rules. An arbitrary OAuth access token must not be used as proof of identity just because it contains a subject or is signed.

## 4. OIDC: core components

OIDC builds on the OAuth 2.0 authorization framework and defines how an RP receives authentication results.

Key concepts:

- **Issuer (iss):** identifier of the IdP issuing the token, usually the authorization server's URL.
- **Client ID:** identifier of the RP registered at the IdP.
- **Redirect URI:** registered callback where the IdP returns the browser after authorization.
- **Subject (sub):** user identifier scoped to the issuer.
- **ID Token:** a JWT carrying authentication claims for the client/RP.
- **Access Token:** a credential for calling a resource server according to audience/scope; it does not replace an ID Token.
- **Authorization Code:** a short-lived code passed via the browser back to the RP so the RP can exchange it for tokens at the token endpoint.
- **State:** an RP-generated value that binds the callback to a pending browser transaction and protects against CSRF/login injection.
- **Nonce:** a value generated by the RP and bound to the authentication request; the RP checks it in the ID Token to prevent flow-level replay/substitution.
- **PKCE:** Proof Key for Code Exchange, binding the authorization code to the client that initiated the transaction.

The RP must retrieve IdP configuration from a governed and verified issuer, such as discovery metadata, JWKS URI, authorization endpoint, token endpoint, and supported signing algorithms. Do not accept an arbitrary issuer URL from a user and automatically trust whatever metadata that URL returns.

## 5. OIDC Authorization Code Flow with PKCE

For modern web and native apps, the Authorization Code Flow with PKCE is the standard pattern. For confidential web clients, the RP also authenticates the client at the token endpoint as configured; PKCE still provides an additional binding layer.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as RP
    participant I as IdP
    U->>B: Choose sign in
    B->>R: Initiate login
    R->>R: Generate state, nonce, code_verifier
    R-->>B: Redirect to authorization endpoint + code_challenge
    B->>I: Authorization request
    I->>U: Authenticate credential/MFA
    U->>I: Complete authentication
    I-->>B: Redirect callback with authorization code + state
    B->>R: Callback
    R->>R: Verify state and pending transaction
    R->>I: Token request + code_verifier
    I-->>R: ID Token + Access Token (as requested)
    R->>R: Verify ID Token, nonce, issuer, audience, time
    R->>R: Map (iss, sub) -> internal account
    R->>R: Create new RP session
~~~

### Steps on the RP side

1. The user requests to sign in.
2. The RP generates a random state, random nonce, and PKCE code verifier.
3. The RP stores these values in a short-lived login transaction bound to the initiating browser/session.
4. The RP redirects the browser to the configured IdP's authorization endpoint with client ID, exact redirect URI, response type `code`, required scopes, state, nonce, and PKCE code challenge.
5. The IdP authenticates the user and may require MFA/step-up per policy.
6. The IdP redirects back to the registered callback with the authorization code and state.
7. The RP verifies that state matches a pending, unexpired, unused transaction.
8. The RP sends the code to the token endpoint over a back channel, along with the code verifier and client authentication credentials if required.
9. The RP thoroughly validates the ID Token.
10. The RP maps issuer + subject to an internal account, checks account/tenant status, and creates its own session.

### What does PKCE protect against?

The RP generates a random code verifier and sends the corresponding code challenge in the authorization request. When exchanging the code, the RP sends the verifier. An attacker who intercepts only the authorization code via the browser without the corresponding verifier cannot exchange the code for tokens.

PKCE does not replace state, nonce, redirect URI validation, client authentication, or ID Token validation. Each mechanism mitigates a different class of risk.

## 6. Validating state, nonce, and the authorization response

### State

State binds the callback to the login transaction initiated by the RP. If state is wrong, missing, expired, or does not match the browser transaction, the RP must reject the callback. Do not use a static state for all users or store state only in a shared cookie without proper correlation.

State is not proof of user authentication. It helps prevent CSRF and login injection during redirect transactions.

### Nonce

Nonce is generated by the RP for the authentication request and verified in the ID Token. It binds the ID Token to the current request, helping detect stale tokens or tokens transplanted from another transaction. The nonce must have sufficient entropy, be stored securely, and only be accepted within its corresponding transaction.

### Redirect URI

The redirect URI must match the registered URI exactly according to the IdP's rules. Avoid broad wildcards, prefix matching, or allowing the client to pass an arbitrary URL. An open redirect on the RP can cause authorization codes/tokens to be sent to an attacker's domain.

### Response mode and callback

The callback must process responses according to the protocol, checking state and authorization errors. Do not treat every request to the callback as a successful login. If the response contains a code, the RP must still exchange the code at the token endpoint and verify the result.

## 7. Validating the ID Token

An ID Token is typically a JWT signed by the IdP. The RP must verify all OIDC conditions, not merely decode the payload.

Critical checks:

| Component | What must be verified |
| --- | --- |
| **Signature** | Valid signature using the appropriate key from a trusted JWKS; algorithm is in the allowlist. |
| **iss** | Matches the exact configured issuer for the client/tenant. |
| **aud** | Contains the RP's client ID in the audience. |
| **azp** | When applicable, the authorized party matches the client receiving the token. |
| **exp** | Token has not expired under the clock-skew policy. |
| **iat** | Issuance time is reasonable and within policy limits. |
| **nonce** | Matches the nonce of the pending login transaction. |
| **sub** | Present and used as the subject identifier scoped to the issuer. |
| **auth_time** | If the RP requires fresh authentication, verify the actual authentication timestamp. |
| **acr / amr** | Interpret only according to the contract and policy agreed upon with the IdP. |

Do not accept unexpected algorithms, such as a token declaring an insecure algorithm or misconfigured unsigned tokens (`alg=none`). Do not fetch keys from a URL in the token header and trust them immediately; the JWKS URI must come from the trusted issuer configuration.

### JWKS and key rotation

An IdP may publish multiple public keys in its JWKS. The RP selects a key based on the matching `kid`/`alg`, while still enforcing issuer and algorithm policies. During key rotation:
- The IdP publishes the new key before signing with it according to an appropriate rollout schedule.
- The RP refreshes the JWKS when encountering an unknown `kid` or cache expiration, with rate limits to prevent attackers from causing a request storm.
- The RP retains old keys long enough to verify tokens still within their valid lifetime per policy.
- If a key is compromised, an emergency procedure is needed to remove the key, revoke sessions/tokens, and handle affected assertions.
- Do not cache the JWKS indefinitely without an update/revocation mechanism.

### An ID Token is not an Access Token

An ID Token is intended for the client/RP to confirm authentication results. An Access Token is intended for the resource server to call APIs. The resource server must check its own audience/scope; an RP must not use an access token as an ID Token simply because it is a JWT.

## 8. Identity mapping: issuer + subject, not just email

A common mistake is looking up an internal account by email and automatically signing the user in or merging identities. Emails can change, be reassigned, be unverified, or collide across multiple IdPs.

In OIDC, the fundamental federated identifier is the pair:

~~~text
(issuer, subject)
  = (iss, sub)
~~~

The same `sub` value from two different issuers can represent two different people. Conversely, the same person can have different subjects at two IdPs.

Example mapping table:

~~~sql
CREATE TABLE federated_identities (
    id UUID PRIMARY KEY,
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    account_id UUID NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL,
    UNIQUE (issuer, subject)
);
~~~

This table illustrates the unique mapping principle. A production system also needs status, tenant/policy fields if required, auditing, and an unlink workflow. Do not place a unique constraint on email instead of issuer + subject.

### Secure account linking

When a user wants to link a new IdP to an existing account:

1. Require the current session to be authenticated at an appropriate level.
2. Optionally require step-up using an existing authenticator.
3. Initiate a new federation flow with its own state/nonce.
4. Verify the IdP result and extract issuer + subject.
5. Verify that this identity is not already linked to another account.
6. If policy requires, require confirmation proof from both the existing account and the new IdP.
7. Record the relationship, timestamp, actor, and trust source in the audit log.
8. Notify the user through an existing verified channel.

Do not automatically merge accounts simply because the email from a new IdP matches an internal email. If two accounts already exist, the merge process must have its own policy and conflict checks.

## 9. Claims: identity attributes and authentication context

Claims are data issued by the IdP about the subject or the authentication event. Examples:
- `sub`: subject identifier within the issuer.
- `email`/`email_verified`: email address and verification status according to the IdP's semantics.
- `name`, `given_name`, `family_name`: profile attributes.
- `groups`/`roles`: groups or roles if issued by the IdP under contract.
- `auth_time`: time at which the IdP authenticated the user.
- `amr`: authentication methods used.
- `acr`: authentication context class/level.

RPs should apply **claim minimization**: request and store only the claims truly needed. Do not request full profile details if only subject and a contact attribute are needed. Claims can be personal data and require access/retention policies.

### email_verified is not an access grant

The `email_verified` claim is meaningful relative to the issuer and time of issuance. It does not by itself grant tenant membership, does not guarantee the email will always belong to the same person, and should not be used as a sole identifier key. For enterprise domains, separate domain verification and membership processes are required.

### groups and roles must be mapped

Do not blindly copy every group from the IdP into application permissions. The RP needs an allowlist mapping from agreed-upon groups/claims to internal roles, scoped by tenant and permissions. If the IdP returns unexpected roles, the RP should ignore or reject them per policy rather than automatically escalating privileges.

## 10. MFA assurance across federation: acr, amr, and auth_time

An RP may need to know which method the user authenticated with and how recently. OIDC provides claims that can help with this, but **their meaning must be agreed upon between the IdP and the RP**.

- **amr (Authentication Methods References):** indicates authentication methods used according to the issuer's vocabulary/semantics.
- **acr (Authentication Context Class Reference):** authentication class or context as defined by the IdP.
- **auth_time:** time when the user was authenticated; useful for freshness policies when issued and verified properly.

Do not assume that an `amr` array containing `"mfa"` automatically satisfies phishing-resistant requirements. Password + SMS and passkey/WebAuthn have different properties. The RP must understand the exact `acr`/`amr` values the IdP emits, what methods sit behind those claims, the authenticator assurance level, UV requirements, and recovery flows.

For example, an RP requires administrators to sign in with a phishing-resistant method. The IdP returns claims indicating password + SMS were used. This may be multi-step/multi-factor, but it does not prove phishing resistance. The RP must require a different authentication context or deny the privileged action.

### Requesting step-up

The RP can send an appropriate authentication context request (such as `acr_values` or `max_age` per OIDC capabilities and contract). After callback, the RP must verify the new ID Token and the actual returned claims. Do not elevate assurance simply because the browser redirected through the IdP or the IdP returned HTTP success.

## 11. SAML 2.0: assertions and trust

**SAML 2.0** is a standard for exchanging authentication/attribute assertions widely used in enterprise and education environments. In the Web Browser SSO model:
- **Identity Provider (IdP):** authenticates the user and issues a SAML Response containing an assertion.
- **Service Provider (SP):** the application consuming the assertion; conceptually equivalent to the RP role.
- **Assertion:** a message containing subject, conditions, authentication statement, and attribute statement.
- **Metadata:** describes entity IDs, endpoints, bindings, and certificates used to establish the trust relationship.

A typical SP-initiated flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant SP as Service Provider
    participant IdP as Identity Provider
    U->>SP: Access application
    SP->>SP: Create AuthnRequest + request ID
    SP-->>B: Redirect/POST to IdP
    B->>IdP: AuthnRequest
    IdP->>U: Authenticate credential/MFA
    U->>IdP: Complete
    IdP-->>B: SAML Response
    B->>SP: POST ACS endpoint
    SP->>SP: Verify signature, issuer, audience, recipient, time, InResponseTo
    SP->>SP: Map subject -> internal account
    SP->>SP: Create local session
~~~

### Validating a SAML assertion

The SP must verify:
- Signature is valid and the signing certificate belongs to the configured IdP.
- Issuer matches the trusted entity ID.
- Destination and Recipient match the expected endpoint.
- AudienceRestriction contains the SP's entity ID.
- Conditions `NotBefore`/`NotOnOrAfter` are valid under the clock skew policy.
- `SubjectConfirmationData` is valid, with matching recipient and validity window.
- `InResponseTo` matches a pending `AuthnRequest` for SP-initiated flows.
- Assertion/response ID has not already been used, preventing replay.
- Subject/`NameID` is mapped per contract, without blindly treating email as a stable key.

SAML XML Signatures must be verified on the exact node and signed content. Beware of **XML Signature Wrapping**: a parser might verify one assertion while the application reads a different assertion if the code does not strictly bind the verified node to the consumed node. Use a vetted SAML library; do not roll your own XML signature validation.

### SP-initiated vs. IdP-initiated

The SP-initiated flow allows the SP to generate an `AuthnRequest` and correlate the response via `InResponseTo`. The IdP-initiated flow starts from an IdP portal and may lack a corresponding pending request at the SP. IdP-initiated flows carry a higher risk of login CSRF/unsolicited responses if not implemented carefully. Enable it only when needed, strictly validate audience/recipient/signature/time/replay, and design appropriate user-intent binding.

## 12. Federation does not replace the RP session

After verifying an OIDC ID Token or SAML assertion, the RP typically creates its own **local session**. Do not keep the IdP assertion/token directly as an indefinite session.

The RP session should:
- Bind to a stable internal account ID.
- Store the linked issuer + subject and authentication timestamp.
- Store the verified authentication method/assurance context if required by policy.
- Enforce idle/absolute expiry, cookie security, rotation, and revocation.
- Check tenant/membership and authorization on every request.
- Provide logout workflows and handle account status changes.

The IdP session and RP session are two separate states. A user logging out of one RP does not necessarily log out of the IdP or other RPs. Conversely, an IdP logout does not automatically terminate all RP sessions without a coordination mechanism and proper message handling by the RP.

### Token refresh is not reauthentication

An access token being refreshed does not mean the user just re-entered credentials. The RP must use `auth_time` or a newly verified authentication event to evaluate freshness; do not infer authentication time from the access token's issuance timestamp.

## 13. Account provisioning and deprovisioning

Federation authenticates identity, but the application also needs to manage accounts and memberships.

### Just-in-Time (JIT) provisioning

The RP creates an account or membership when a user signs in for the first time with a valid assertion. JIT is convenient but requires clear policy:
- Only create accounts from governed issuers.
- Map a stable subject and prevent email collisions.
- Extract only necessary claims.
- Determine tenant, role, and status based on configured mappings.
- Do not automatically grant admin privileges based on uncontrolled group claims.
- Handle cases where the IdP stops issuing assertions or the user is no longer eligible.

### SCIM and out-of-band provisioning

SCIM can be used to create, update, and deactivate users/groups from an identity governance system. It solves account lifecycle in the provisioning plane, distinct from OIDC/SAML used in the authentication flow.

When an employee leaves the organization, SCIM deprovisioning can deactivate the account/membership and revoke RP sessions and tokens per policy. Do not wait until the user tries to sign in next time to discover they have lost access.

### Deprovisioning and stale claims

An already-issued ID Token does not automatically update when groups or memberships change at the IdP. RPs need reasonable token/session lifetimes, sync/introspection/event mechanisms, or internal status checks for sensitive operations. Stale claims must not preserve privileges indefinitely.

## 14. Tenant federation and organization mapping

One RP may connect to multiple IdPs, or one IdP may serve multiple tenants. Clear tenant mapping is required, and users must not be allowed to pick an arbitrary issuer.

Example internal configuration:

~~~text
tenant-alpha:
  issuer = https://id.alpha.example
  client_id = learning-alpha
  allowed_domains = [alpha.example]
  role_mapping = { "students" -> LEARNER, "staff" -> INSTRUCTOR }

tenant-beta:
  issuer = https://login.beta.example
  client_id = learning-beta
  allowed_domains = [beta.example]
  role_mapping = { "employees" -> LEARNER }
~~~

This is an illustrative configuration. In production, store client secrets/private keys in a secret manager, never in public files or source control.

Principles:
- Tenant/issuer mapping is configured and verified by administrators.
- Do not select an issuer solely from a user-entered email domain.
- Verify issuer, audience, redirect URI, and tenant mapping before mapping the subject.
- Internal membership and roles are checked independently of claims.
- The same `sub` across two issuers represents two distinct federated identities.
- If a single IdP serves multiple tenants, organization claims must be verified under contract; do not treat an arbitrary string as a tenant ID.
- Account switching must terminate or transition context cleanly to avoid mixing sessions/tenants.

## 15. Logout and Single Logout

Logout in federation has multiple layers:
- **RP local logout:** invalidates the current application's session.
- **IdP logout:** ends the session at the identity provider.
- **Single Logout (SLO):** coordinates sign-out between the IdP and multiple RPs via a supported protocol.

Do not assume local logout automatically terminates the IdP session. A user may be logged back in immediately upon returning to the RP because the IdP session is still active. Conversely, logging out at the IdP does not guarantee every RP receives or properly processes the logout message.

OIDC provides mechanisms such as RP-Initiated Logout and front-channel/back-channel logout depending on implementation. SAML has a Single Logout profile. These mechanisms differ in reliability, browser reliance, message formats, endpoints, and deployability; check the specifications and capabilities of your specific IdP/RP.

Even with SLO, the RP still needs to:
- Verify logout messages/tokens per protocol.
- Bind properly to the issuer, client/session, and state.
- Prevent replay of logout messages if required by the profile.
- Revoke the local session and associated refresh tokens.
- Handle timeouts/IdP unavailability according to policy.
- Never delete another account's session simply because an invalid logout request was received.

## 16. Keys, metadata, and trust relationship lifecycle

Federation depends on the trust configuration between two domains. A small change in issuer, signing key, endpoint, or redirect URI can affect all logins.

### Metadata and configuration

Manage:
- issuer/entity ID;
- authorization/token/userinfo/JWKS endpoints for OIDC;
- SAML SSO/ACS/SLO endpoints and bindings;
- client ID, redirect URI, and audience;
- signing/encryption certificates or JWKS;
- allowed algorithms;
- claim mappings and assurance contracts;
- metadata cache TTL and refresh schedule;
- owner, approval date, environment, and applicable tenants.

Do not fetch metadata from an arbitrary client-supplied URL. Discovery metadata must be bound to a configured issuer, enforce HTTPS, check issuer consistency, and enforce protections against SSRF/unexpected redirects.

### Key rotation and compromise

When an IdP rotates its signing key, the RP must update its JWKS/metadata on schedule, support a reasonable overlap window, and stop trusting the old key when expired or compromised. If a signing key is compromised:
1. Identify the issuer, key ID, and exposure window.
2. Stop accepting the compromised key under emergency procedures.
3. Update JWKS/trust metadata and caches.
4. Assess tokens/assertions issued during the risk window.
5. Revoke potentially affected RP sessions/refresh tokens.
6. Audit account mappings, roles, and actions taken.
7. Log audit trails and notify stakeholders under the incident response process.

Do not retain old public keys indefinitely just to avoid login errors; however, do not remove old keys too early while valid tokens still need verification. The overlap schedule must be governed.

## 17. Common federation attacks

| Attack/flaw | How it happens | Defense |
| --- | --- | --- |
| **Issuer mix-up** | RP confuses which IdP/issuer returned the current response | Bind the transaction to the issuer, perform exact `iss` checks, and isolate per-IdP configs. |
| **Authorization code interception** | Attacker captures the code from the redirect | PKCE, TLS, exact redirect URI, and short-lived codes. |
| **Login CSRF / injection** | Attacker causes victim's browser to receive a response from the attacker's transaction | State, nonce, browser-bound transaction, and callback validation. |
| **Token substitution** | Using an ID Token/access token from another client, issuer, or flow | Verify issuer, audience, `azp`, nonce, signature, and token type/use. |
| **Replay** | Reusing an old code, assertion, or token | One-time codes, nonce, assertion ID cache, expiry, and replay policy. |
| **Open redirect** | Redirect URI or return URL leads to an attacker domain | Exact redirect URI, route allowlist, and never trusting arbitrary query params. |
| **Account-linking takeover** | Merging accounts solely based on matching email | Issuer + subject mapping, reauthentication, and proof from the existing account. |
| **SAML signature wrapping** | Application reads a different node than the verified one | Standard library, verify and consume the exact same signed node, test XML parser. |
| **Audience/recipient confusion** | Assertion issued for another RP is accepted | Check audience, recipient, destination, and client ID. |
| **Claim privilege escalation** | Unexpected group/role is mapped to admin | Allowlist mapping, least privilege, tenant-scoped roles, and auditing. |
| **Stale claims** | Role/membership was revoked, but old token/session remains valid | Token/session expiry, sync, revocation, and current permission checks. |
| **Metadata/key compromise** | Trust configuration or signing key is taken over | Change governance, key rotation, alerts, and incident response. |
| **Confused deputy** | RP uses one party's token/identity to call an API beyond its scope | Proper audience/scope, independent authorization, and explicit delegation. |

### Token substitution example

An RP receives a validly signed JWT from IdP A, but the token was issued for client B. If the RP checks only the signature without checking the audience, it could accept a token not intended for it. A valid signature does not mean a token is valid for every RP.

## 18. Pseudocode for handling an OIDC callback at the RP

The example below illustrates core responsibilities and does not replace a vetted OIDC library:

~~~java
LoginResult handleOidcCallback(Callback callback, BrowserSession browser) {
    PendingLogin pending =
        pendingLoginStore.requireActive(browser, callback.state());

    if (!constantTimeEquals(callback.state(), pending.state())) {
        throw genericLoginFailure();
    }

    TokenResponse tokens = oidcClient.exchangeCode(
        pending.issuerConfiguration(),
        callback.code(),
        pending.redirectUri(),
        pending.pkceCodeVerifier());

    VerifiedIdToken idToken = idTokenVerifier.verify(
        tokens.idToken(),
        pending.expectedIssuer(),
        pending.clientId(),
        pending.nonce(),
        allowedAlgorithms());

    FederatedIdentity identity = new FederatedIdentity(
        idToken.issuer(), idToken.subject());

    Account account = identityStore.findAccount(identity)
        .orElseGet(() -> provisioningPolicy.resolveOrCreate(identity, idToken));

    accountPolicy.requireActive(account);
    tenantPolicy.requireAllowedMembership(account, pending.tenantContext());

    pendingLoginStore.consumeAtomically(pending.id());

    // The RP creates its own session; do not use the ID Token as a session cookie.
    return sessionService.createFreshSession(
        account.id(), idToken.authenticatedAt(),
        idToken.authenticationMethods(),
        idToken.assuranceContext());
}
~~~

Production additions needed:
- Handle error responses and authorization denials without leaking internal details.
- Use the configured redirect URI rather than reading it from the callback.
- Verify the ID Token using a trusted JWKS and full claim checks; the sample code represents a verifier doing all of that.
- Ensure the pending login binds tightly to the browser transaction, issuer, client, redirect URI, and tenant.
- Do not create accounts automatically from claims not permitted by policy.
- Consume the pending transaction atomically to prevent callback replay.
- Handle account/membership changes occurring between callback and commit.
- Never log codes, tokens, or secrets.

## 19. Testing federation

| Test case | Expected result |
| --- | --- |
| OIDC callback with valid state and code | Exchange code and verify ID Token; create new RP session. |
| Wrong state or missing pending transaction | Reject, do not create session. |
| Nonce mismatch | Reject ID Token. |
| Wrong PKCE verifier | Token endpoint rejects code exchange. |
| ID Token with wrong issuer | Reject. |
| Audience does not contain RP's client ID | Reject. |
| Invalid `azp` when required | Reject. |
| Expired token or unreasonable `iat` | Reject per clock-skew policy. |
| Invalid signature or `kid` not in trusted JWKS | Reject. |
| Algorithm outside allowlist | Reject. |
| Access token sent to an endpoint expecting an ID Token | Reject due to mismatched token type/use/audience. |
| Same `sub` but different issuer | Do not auto-merge accounts. |
| Email matches existing account but new issuer + `sub` | Run account-linking policy, do not auto-link. |
| Role claim contains unmapped value | Do not grant roles outside allowlist. |
| `auth_time` claim too old for step-up | Require fresh authentication or reject. |
| `amr` shows only password + SMS when policy requires phishing resistance | Do not treat as meeting policy. |
| Wrong SAML audience/recipient/destination | Reject assertion. |
| SAML `InResponseTo` mismatch | Reject SP-initiated response. |
| SAML assertion ID already used | Reject replay. |
| XML contains signature wrapping attempt | Reject; consume only the library-verified node. |
| JWKS key rotation | Verify new key via metadata and stop trusting old key on schedule. |
| IdP signing key compromised | Execute trust/key incident procedure, revoke related sessions. |
| SCIM deprovision user | Deactivate account/membership and handle sessions within SLA. |
| User membership removed after RP session created | Tenant-scoped requests are rejected under current policy. |
| Forged or replayed logout message | Do not revoke another account's session; verify message and correlation. |

### Negative-path testing is critical

Do not test only successful logins. Intentionally mutate issuer, audience, nonce, state, redirect URI, tenant, subject, signature, and timestamps. Every error must result in rejection before creating an RP session or granting permissions. Verify side effects as well: a failed callback must not create an account, add membership, alter roles, or issue tokens.

## 20. Operations, monitoring, and privacy

Useful metrics:
- login success/failure rates by issuer and protocol;
- state, nonce, PKCE, signature, issuer/audience, and metadata errors;
- assertions/tokens rejected due to replay or expiration;
- IdP response latency and timeout rates;
- counts of JIT-created accounts, linked/unlinked identities, and deprovisioned memberships;
- key rotation age, JWKS refresh failures, and certificate expirations;
- step-up rates by `acr`/`amr` and MFA outcomes;
- sessions revoked following IdP/SCIM events;
- claim mapping or tenant mapping errors.

Logs should include request/correlation ID, configured issuer ID, client ID, check outcome, reason code, and internal account ID once resolved. Never log authorization codes, raw ID/access/refresh tokens, client secrets, private keys, or sensitive assertions. Profile claims are personal data; store only what is necessary and enforce retention/access policies.

## 21. Case study

A learning platform connects to two IdPs: University A and Enterprise B's SSO provider. Both IdPs can emit users with the same email address. The application currently looks up accounts by email, assigns tenants based on the email domain, and maps any group named `ADMIN` to the administrative role. The application verifies only the JWT signature, without checking audience or nonce. When a user logs out, the application clears only the local cookie.

**Analysis questions:**

1. Why is email insufficient as a federation identifier?
2. How should the account mapping table be designed using issuer + subject?
3. Why must audience and nonce be checked even when the signature is valid?
4. How should tenant and group role mappings be changed?
5. How must ID Tokens and Access Tokens be distinguished?
6. How does local logout differ from SSO/SLO?
7. When an employee is deprovisioned at the IdP, how should the RP handle the account/session?

**Analysis guide:** Use `(issuer, subject)` as the federation key; email is a profile claim and can collide or change. Verify signature, issuer, audience, nonce, timestamps, and required claims before mapping identity. Tenants are determined from governed IdP/tenant configurations and membership policies, not email domains alone. Groups are mapped only through an explicit allowlist per issuer/tenant. ID Tokens confirm authentication for the RP; Access Tokens are for resource servers. Local logout destroys the RP session; SLO requires a coordinated protocol and must still handle timeouts/unsupported profiles. SCIM or provisioning events can deprovision accounts and revoke memberships/sessions within SLA.

## 22. Review checklist

- [ ] Each IdP has a clearly governed issuer/entity ID, endpoints, keys, and owner.
- [ ] The RP does not trust arbitrary issuer or metadata URLs from clients.
- [ ] OIDC uses the appropriate flow, preferring Authorization Code with PKCE.
- [ ] State, nonce, code verifier, and pending transactions are randomly generated, bound, and expire.
- [ ] Redirect URI matches the configuration exactly; no open redirects exist.
- [ ] ID Token is verified for signature, issuer, audience, `azp`, expiry, `iat`, nonce, and subject.
- [ ] ID Tokens and Access Tokens are used for their intended purpose/audience.
- [ ] JWKS/metadata caching and key rotation have policies, refresh controls, and incident paths.
- [ ] SAML assertions validate signature, issuer, audience, recipient, destination, conditions, and `InResponseTo`.
- [ ] XML signature validation uses a vetted library and the exact verified node.
- [ ] Federated identity is mapped using issuer + subject, not email alone.
- [ ] Account linking requires current account authentication and auditing.
- [ ] Claims/groups/roles are minimized and mapped via allowlists.
- [ ] `acr`/`amr`/`auth_time` are interpreted per the trust contract, not assumed to mean MFA/phishing resistance.
- [ ] Tenant and membership are checked independently after authentication.
- [ ] The RP creates its own session with expiry, rotation, and revocation.
- [ ] JIT/SCIM provisioning and deprovisioning have clear lifecycles.
- [ ] Logout/SLO is properly understood, validates messages, and revokes local sessions.
- [ ] Logs do not contain codes, tokens, secrets, or sensitive assertions.
- [ ] Negative tests cover issuer, audience, nonce, replay, tenant mapping, and account linking.

## 23. Takeaways

**Identity federation allows an RP to rely on authentication results from another IdP, but only within a fully configured and verified trust relationship.** OIDC and SAML provide protocols to transmit the result; the RP must still verify the signature, issuer, audience, expiration, transaction, claims, and replay, then map the subject to an internal account per policy. Afterward, the RP creates its own session, verifies tenant/membership, enforces authorization, and manages logout/provisioning.

When reviewing a federation flow, ask: **Which issuer does the RP trust and why? Is the response bound to the exact transaction, client, and audience? Which stable key maps the subject? What do MFA claims mean under contract? If an account is deprovisioned or a signing key is compromised, how does the RP stop trusting old sessions/tokens?**
