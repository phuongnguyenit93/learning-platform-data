# Terminology and Learning Path from Basic Flows to Advanced Security

## 1. Objectives and Scope

This lesson opens the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module builds knowledge on how OAuth 2.0 supports authorization and how OpenID Connect (OIDC) adds identity authentication mechanisms. Learners will progress from authorization code flow, PKCE, scopes, and tokens to token validation, session management, consent, refresh, revocation, and defending against common attack patterns. This knowledge applies to web applications, mobile applications, and networked services.

The scope of this module is identity and access security in general. Examples focus on protocols, roles, HTTP messages, and architectural decisions; they do not depend on a specific programming language, Java platform, or framework.

After this overview lesson, learners will be able to:

- Explain which authorization problems OAuth 2.0 solves and which authentication problems OIDC solves.
- Identify the roles, endpoints, artifacts, and token types in an OAuth 2.0/OIDC system.
- Describe the authorization code flow with PKCE and know when to choose other flows.
- Distinguish access tokens, ID tokens, refresh tokens, scopes, and claims.
- Understand core checkpoints when validating tokens, managing sessions, and protecting the token lifecycle.
- Build a learning path from basic flows to secure implementation in web, mobile, and services.

## 2. Two Different Problems: Authorization and Authentication

**Authorization** answers the question: what is an application or principal permitted to do with which resources? For example, a user allows a calendar app to read their calendar list. OAuth 2.0 is the framework for an application to obtain limited access permissions to resources via an access token.

**Authentication** answers the question: who is the principal signing in? OpenID Connect extends OAuth 2.0 with an identity layer. When requesting the **openid** scope, the client participates in an OIDC flow and receives an ID token containing claims about the authentication event and subject.

| Aspect | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Primary goal | Resource access authorization | User authentication and exchanging identity information |
| Question to answer | What is the client allowed to access? | Who is the authenticated user? |
| Typical artifacts | Access token, refresh token, authorization code | ID token; often still uses an access token to call UserInfo or APIs |
| Where result is checked | Resource server validates access token and permissions | OIDC client validates ID token and authentication context |
| Scope | Can operate without user sign-in in the OIDC sense | Built on OAuth 2.0 and requires the **openid** scope |

An access token should not be used as proof of sign-in for an application. Access tokens are issued so the resource server can decide whether to allow a request to an API. ID tokens are issued to the OIDC client to describe the authentication result. The two tokens have different purposes, audiences, and processing rules.

A system can use both protocols in the same interaction: OIDC helps the application know the user has signed in, while OAuth 2.0 enables the application to call APIs with granted permissions. Successful sign-in does not automatically mean the user is allowed to perform every action in an API.

## 3. Roles in the System

Roles are defined by responsibilities in the protocol. An organization may operate multiple roles on the same infrastructure, but when analyzing flows, the boundaries of responsibility must be kept clear.

| Role | Meaning | Primary responsibility |
|---|---|---|
| Resource owner | Owner of the resource, typically the user | Decides whether to grant access permissions to resources |
| Client | Application requesting permissions | Initiates authorization requests, receives and uses tokens for their intended purpose |
| Authorization server (AS) | Authorization server; in OIDC typically also the OpenID Provider (OP) | Authenticates users when needed, obtains consent, issues codes and tokens, publishes metadata and keys |
| Resource server (RS) | Server protecting APIs or resources | Verifies access tokens, checks permissions, and enforces access policies |
| User agent | User agent, typically the system browser | Displays sign-in/consent pages and handles redirects between client and AS |
| OpenID Provider (OP) | Identity provider under OIDC | Authenticates subjects and issues ID tokens to clients |

In a small system, AS/OP and RS may be operated by the same provider. That does not erase the difference in responsibilities: the place issuing tokens is not necessarily the place enforcing permissions on individual resources.

### 3.1. Client Types

- **Confidential clients** can keep client credentials secret in a protected environment, such as an application running on a server controlled by the organization. The client can authenticate with the token endpoint using a method supported by the AS.
- **Public clients** cannot keep long-term secrets, such as native applications on user devices or code running directly in the browser. A client secret embedded in an application must not be considered secret.

This classification affects how the client authenticates at the token endpoint. It does not replace PKCE: public clients need PKCE to bind the authorization code to the request initiation, and confidential clients should also use PKCE whenever possible.

## 4. Core Terminology and Artifacts

| Term | Meaning and usage |
|---|---|
| Authorization endpoint | Endpoint receiving authorization requests via a browser or user agent |
| Token endpoint | Endpoint exchanging an authorization code for tokens or executing a supported grant |
| Redirect URI | Callback address to which the AS redirects the browser after processing the request |
| Authorization code | Short-lived, single-use code for the client to exchange for tokens |
| Access token | Credential for calling a resource server within the granted scope and audience |
| Refresh token | Longer-lived credential than an access token, used to obtain new access tokens per AS policy |
| ID token | JWT per OIDC, carrying information about the authentication event and subject for the client |
| Scope | Permissions or capability groups requested by the client, e.g., **calendar.read** |
| Claim | An attribute asserted within a token or identity response, e.g., **sub**, **iss**, **aud** |
| Issuer (**iss**) | Identifier of the token-issuing party |
| Subject (**sub**) | Subject identifier within the issuer's scope |
| Audience (**aud**) | Intended recipient of the token; helps prevent a token from being used at the wrong service |
| Consent | Resource owner's permission-granting decision according to AS presentation and policy |
| PKCE | Mechanism proving the client exchanging the code is the client that initiated the original request |
| State | Random value generated by the client and matched at callback to bind responses to initial requests while reducing CSRF risk |
| Nonce | Value included by the client in an OIDC request and verified in the ID token to bind the token to the authentication session |
| JWKS | Set of public keys published by an issuer for recipients to verify token signatures |
| Introspection | Mechanism for querying an authorization server about the status and info of a token, typically used with opaque tokens |
| Revocation | Mechanism for requesting revocation of tokens or credentials according to authorization server capabilities |

### 4.1. Scopes and Claims Are Not the Same

Scopes describe permissions or permission groups requested by and granted to the client. Claims are data asserted about the subject, authentication event, or token. For example, **profile** is a standard OIDC scope; **name** can be a profile claim. A scope may allow a client to receive a group of claims, yet the scope name is not itself the claim.

Scopes are also not necessarily business roles. The API needs to map scopes and related information to specific policies, and then check permissions on the requested resource and action. Having an **orders.read** scope does not mean the caller is allowed to read all orders of all users.

### 4.2. JWTs and Opaque Tokens

JWT is a format for representing structured, typically signed claims. An opaque token is an identifier string carrying no content that the resource server can self-interpret. An access token can be a JWT or opaque; OAuth 2.0 does not mandate that every access token be a JWT. OIDC ID tokens are defined in the JWT format.

One cannot conclude a token is valid simply because a JWT payload can be decoded. The recipient must still check the signature, issuer, audience, expiration, and protocol conditions. For opaque tokens, the resource server typically relies on introspection or a dedicated state-checking mechanism.

## 5. The Authorization Code Flow with PKCE

The authorization code flow is the right default choice for most applications with user interaction. PKCE adds proof so only the client holding the corresponding **code_verifier** can exchange the authorization code. This approach is especially important for public clients such as mobile apps and browser-executed apps.

### 5.1. General Sequence

1. The client generates unpredictable random values: **state**, **code_verifier**; if using OIDC, it also generates **nonce**. The client computes **code_challenge** from **code_verifier**, typically using the **S256** method.
2. The client redirects the browser to the authorization endpoint with **response_type=code**, **client_id**, **redirect_uri**, **scope**, **state**, **code_challenge**, and **code_challenge_method=S256**. OIDC requests include the **openid** scope and usually **nonce**.
3. The authorization server checks the client, redirect URI, request, and sign-in session. The user authenticates if needed, reviews permission details, and provides consent per policy.
4. If the request is approved, the authorization server redirects the browser to the redirect URI along with the authorization code and state value.
5. The client matches state against the value stored for the initial request. If mismatched or missing in required situations, the client rejects the callback.
6. The client sends the authorization code, redirect URI, and **code_verifier** to the token endpoint. Confidential clients simultaneously perform client authentication using their registered method. Public clients do not send a client secret assumed to be confidential.
7. The authorization server checks that the code is unexpired, unused, and issued to the appropriate client and redirect URI; then it verifies PKCE. If valid, the server returns tokens per request and policy.
8. The OIDC client verifies the ID token. When needing API access, the client sends the access token to the resource server; the resource server independently validates the token and permissions before returning data.

Simplified diagram:

    Client                 User agent                 Authorization server
       |                         |                               |
       |-- generate state, verifier --|                          |
       |                         |                               |
       |-- authorize request --->|------------------------------>|
       |                         |<-- sign in / consent -------->|
       |<-- redirect with code --|<------------------------------|
       |                         |                               |
       |-- code + verifier ------------------------------------->|
       |<-- access token, possibly ID/refresh token -------------|
       |                         |                               |
       |-- access token -----------------------------------------> Resource server
       |<-- data if token and permissions are valid -------------|

The diagram only shows the main stages. How user authentication, consent, token formats, client authentication methods, and refresh token issuance policies work depends on the authorization server's configuration.

### 5.2. How Does PKCE Work?

The client generates a random **code_verifier** for each transaction. With the **S256** method, the client computes:

    code_challenge = BASE64URL(SHA256(code_verifier))

The client sends **code_challenge** in the authorization request, but keeps **code_verifier** until code exchange. Upon receiving the code, the token endpoint requires the verifier and recomputes the challenge to compare. An attacker who only intercepts the authorization code will be unable to exchange the code without the matching verifier.

PKCE does not replace TLS, secure redirect URIs, state, nonce, or token verification. It protects a specific boundary: binding the authorization code to the client that initiated the request.

### 5.3. Why Are State and Nonce Needed?

- **state** binds the callback to the request the client created. The client must store state per transaction and match it strictly at callback; never accept an externally chosen value.
- **nonce** binds the ID token to the OIDC authentication request. The client checks the nonce in the ID token against the stored value.
- **code_verifier** proves the party exchanging the code possesses the ephemeral secret of the PKCE transaction.

These three values address different risks. Do not use a single value in place of all of them or skip checks merely because the flow includes PKCE.

## 6. Choosing a Flow by Application Type

| Scenario | Common approach | Notes |
|---|---|---|
| Web app with backend | Authorization code + PKCE; client authenticates at token endpoint if confidential | Backend keeps tokens; browser usually keeps only a secure application session cookie |
| Single-page application (SPA) | Authorization code + PKCE | Code running in the browser is a public client; do not embed a client secret. Consider the Backend for Frontend pattern to reduce token presence in JavaScript |
| Mobile/native app | Authorization code + PKCE via system browser | Use a redirect URI bound to the app; prefer Universal Links/App Links or platform-supported secure callback mechanisms |
| Service-to-service | Client credentials when suited to the permission model | Does not represent an end user; workload credentials must be managed and rotated securely |
| Device with limited input UI | Device authorization grant | User authenticates on another device; client must adhere to the polling interval and device code lifetime |
| API receiving tokens | Resource server validates access token | Check audience, issuer, signature or status, expiration, and permissions |

Legacy grants such as the implicit grant and resource owner password credentials are unsuitable for new designs. The implicit grant passes tokens over the front channel and increases token leakage risk; the password grant forces the client to handle user passwords directly and breaks protocol boundaries. Use authorization code with PKCE for user-facing apps and choose appropriate workload mechanisms for machine-to-machine communication.

## 7. Validating and Using Tokens Properly

Tokens are credentials that can be stolen or misused. Recipients must validate tokens according to their role and the issuer's metadata/policies.

### 7.1. Resource Server Validating Access Tokens

For JWT access tokens, the resource server typically needs to:

1. Obtain issuer configuration and verification keys from a trusted source, typically metadata discovery and JWKS of a pre-configured issuer.
2. Accept only signing algorithms in an allowlist. Do not trust algorithms or keys self-specified by the token if they do not match trust policy.
3. Verify the signature with the appropriate key; handle key rotation and **kid** per JWKS.
4. Check that **iss** matches the expected issuer and **aud** includes the specific API receiving the token.
5. Check **exp**, **nbf** if present, along with time bounds and reasonable clock skew.
6. Check scopes, permissions, tenant, subject, and business conditions required for the specific endpoint and resource.
7. Reject malformed, expired, wrong-issuer/audience, invalid-signature, or under-privileged tokens. Never downgrade checks when validation errors occur.

For opaque access tokens, the resource server can call the introspection endpoint over a protected channel or use a state mechanism specified by the provider. The introspection response must be checked, including the active status and relevant permission/audience attributes. Do not place tokens into logs or error messages.

### 7.2. OIDC Client Validating ID Tokens

The OIDC client validates the ID token per OIDC rules, including:

- Signature and algorithm per the issuer's trusted configuration.
- **iss** strictly matches the issuer the client selected.
- **aud** contains the application's client ID. If there are multiple audiences, also check **azp** per OIDC rules.
- **exp** is still valid along with related time conditions.
- **nonce** matches the initiated sign-in request if the client sent a nonce.
- Additional conditions when using **max_age**, **auth_time**, **acr**, or **amr**.

An ID token proves authentication information intended for the client with the corresponding audience; it is not a credential to send to APIs in place of an access token. Similarly, do not use an access token with another API's audience to establish a sign-in session for an application.

### 7.3. Safe Usage Rules

- Send access tokens only to the intended resource server and audience, typically via the Authorization header with the Bearer scheme when specified by the protocol and API.
- Do not place tokens in URLs, query strings, browser history, or referrers.
- Do not write access tokens, refresh tokens, authorization codes, client secrets, or session cookies to logs.
- Limit token lifetimes and permissions to actual needs; do not grant broad permissions just to avoid handling authorization errors.
- Treat tokens as credentials: protect them in storage, in transit, in backups, and when displaying errors.

## 8. Sign-In Sessions, Consent, and Token Lifecycle

### 8.1. Authorization Server Sessions and Application Sessions

The sign-in session at the authorization server and the application session are two separate sessions. A user may already be signed in at the OP without having a session at the client; conversely, the client can maintain an application session while the OP session has expired.

Web applications typically create their own session after completing the OIDC callback. Session cookies should have **Secure**, **HttpOnly**, and **SameSite** attributes appropriate to the navigation flow; session identifiers should be rotated after sign-in or privilege level changes. Cookies do not replace CSRF defenses on state-changing operations.

Signing out of an application may only clear the local session. Signing out of the OP, single logout across multiple applications, and token revocation are distinct operations; their scopes must be clearly defined and the UI must accurately communicate results.

### 8.2. Consent and the Principle of Least Privilege

Consent is the user's decision regarding granting permissions to a client. The authorization server may remember prior consent, re-prompt when scopes increase, or apply organizational governance policies. The consent interface needs to clearly state which application is requesting permissions and what those permissions allow.

Clients should request the minimum scopes required for the current feature. Avoid requesting all permissions at initial sign-in if permissions can be requested on demand. Resource servers must still enforce permission checks; the fact that a user consented does not automatically authorize every business operation.

### 8.3. Refresh Tokens

Refresh tokens allow a client to request new access tokens without forcing the user to re-authenticate each time an access token expires. Due to their longer lifetime and sensitive permissions, refresh tokens must be strictly protected.

- Issue refresh tokens only when the client and flow permit; store them in platform-appropriate protected storage.
- Use refresh token rotation when supported by the provider: each refresh issues a new token and invalidates the old one.
- Detect reuse of a replaced refresh token; depending on policy, revoke the entire token family and require re-authentication.
- Bind refresh tokens to the client, device, or a sender-constrained mechanism when supported.
- Revoke when the user signs out, disconnects permissions, loses a device, has their account locked, or risk is detected.

Refresh token rotation helps detect certain cases of token copying, yet does not prevent all forms of credential theft. Clients must still protect storage locations and handle refresh errors safely.

### 8.4. Token Revocation and Sign-Out

The revocation endpoint allows a client to ask the authorization server to revoke tokens per policy. Introspection allows resource servers to query token status. The two mechanisms have different purposes, and applicability depends on token type, provider, and how the API verifies tokens.

Self-validating JWT access tokens may continue to be accepted until expiration if the resource server does not perform online status checks or lacks an additional blocking mechanism. Therefore, designs need to balance token lifetime, revocation latency, availability, and the cost of status checks. For sensitive operations, checking status or permission versions close to execution time may be needed.

Do not assume clearing an application cookie automatically revokes refresh tokens; also do not assume revoking a refresh token immediately invalidates all issued access tokens. Clearly define sign-out, revocation, expiration, and re-login behaviors.

## 9. Common Security Risks

| Risk | How it occurs | Mitigation |
|---|---|---|
| Authorization code interception | Attackers capture the code on the callback path | PKCE with S256, strict redirect URIs, TLS, single-use short-lived codes |
| CSRF or login CSRF | Callback response is attached to another session/transaction | Generate and verify state; manage transactions per browser and session |
| OIDC response replay or confusion | ID token is replayed or paired with another request | Nonce, check expiration, issuer, audience, and signature |
| Redirect URI manipulation | Client accepts callbacks outside the valid list | Register and match redirect URIs strictly; no arbitrary wildcards; avoid open redirects |
| Token substitution/confusion | Valid token intended for another issuer, client, or API is accepted | Verify issuer, audience, token type, and usage context |
| Token exposure via browser or logs | Token appears in URLs, logs, telemetry, or analytics tools | Do not put tokens in URLs/logs; restrict log access; protect memory and storage |
| XSS stealing tokens | Malicious script running in the app's origin reads tokens | Reduce XSS surface, proper CSP, output encoding, dependency hygiene; consider BFF and HttpOnly cookies |
| CSRF on application sessions | Browser automatically sends cookies in forged requests | Appropriate SameSite, CSRF tokens or equivalent measures, Origin/Referer checks per policy |
| Refresh token reuse | Old token is reused after rotation | Rotation, reuse detection, token family revocation, and requiring re-authentication |
| Overly broad permissions | Scopes or API permissions exceed actual needs | Least privilege, clear consent, per-resource and per-action permission checks |
| Poorly managed signing keys | Private key leaked or public keys not rotated properly | Protect private keys, controlled JWKS, rotation procedure, and old key handling |
| Mix-up across multiple authorization servers | Client sends code/token to the wrong issuer or endpoint | Bind transactions to the selected issuer, verify issuer/metadata, use appropriate mix-up defenses |

TLS protects data in transit but cannot fix logic flaws like wrong audience, overly broad redirect URIs, or excessive permission grants. PKCE likewise does not protect tokens after they have been issued. Controls must be combined across the client, authorization server, resource server, and operational infrastructure.

## 10. Applying by Architecture

### 10.1. Web Apps with a Backend

The backend is usually a confidential client and can keep tokens server-side. After callback, the backend validates the OIDC response, creates an application session, and sends a session cookie to the browser. Tokens are stored in appropriate server-side storage; only send access tokens to target APIs. Protect cookies, defend against CSRF, rotate session identifiers, and enforce session expiration policies.

### 10.2. Single-Page Applications

An SPA is a public client because JavaScript code is distributed to the browser. SPAs cannot hold a client secret. When integrating directly, use authorization code with PKCE, keep tokens in memory when feasible, and assess the risks of any persistent browser storage mechanisms. XSS can take over the origin and read or use tokens, so XSS defense is part of session protection.

For systems needing to keep tokens out of the browser, the Backend for Frontend (BFF) pattern can hold tokens in the backend and let the browser use a session cookie. BFF still needs CSRF, cookie, session, and API permission controls; it does not automatically eliminate all risks.

### 10.3. Mobile/Native Applications

Native applications should open authentication pages using the system browser to leverage platform sessions and protections. Use authorization code with PKCE and an app-bound redirect URI. Avoid app-controlled embedded webviews for collecting credentials; do not package a client secret in the binary.

Store tokens in OS-provided secure storage when appropriate. Account for rooted/jailbroken devices, backups, diagnostic logs, hijacked deep links, push notifications, and lost devices. Logout needs to clear local credentials and call revocation when appropriate.

### 10.4. Services and Workloads

Machine-to-machine communication typically uses client credentials or an equivalent workload identity mechanism. Permissions should be tied to the specific workload, with an audience matching the API, short lifetimes, and credential rotation capability. Do not use client credentials to simulate a user session. If an action must be tied to an end user, there must be an authorization model capable of representing that user's identity and permissions.

## 11. Learning Path from Basics to Advanced Security

| Stage | Topics to learn | Expected outcomes |
|---|---|---|
| 1. Identity and access foundations | Authentication, authorization, principal, resource, client, session, trust boundary | Distinguish sign-in, permission granting, and API permission checking |
| 2. OAuth 2.0 fundamentals | Roles, endpoints, redirect URI, authorization code, access token, scope, grant | Draw and explain a basic authorization flow |
| 3. OIDC and sign-in | OP, ID token, issuer, subject, audience, claim, discovery, UserInfo | Explain how a client verifies identity after callback |
| 4. Authorization code and PKCE | State, nonce, verifier, challenge, token endpoint, public/confidential client | Describe the entire flow and explain what each value protects |
| 5. Validation and permission enforcement | JWT/opaque, signature, JWKS, introspection, audience, scope, policy | Build a token validation checklist for clients and APIs |
| 6. Lifecycle and sessions | Cookie, session, consent, refresh rotation, revocation, logout | Design a session and credential lifecycle with clear expiration/revocation behavior |
| 7. Advanced security | CSRF, XSS, code interception, mix-up, token replay, key rotation, least privilege | Analyze threats and select defenses by trust boundary |
| 8. Platform application | Web backend, SPA/BFF, mobile, workload, API gateway | Select the flow and token storage suited to each architecture |

### 11.1. Suggested Practice Exercises

1. Draw a diagram of the roles and trust boundaries for a note-taking application with its own API.
2. Describe the authorization code flow with PKCE using mock requests/responses; mark where state, nonce, and code verifier are generated, stored, and checked.
3. Given a sample access token, list the conditions for an API to decide whether to accept or reject it. Include issuer, audience, expiration, signature/status, and permissions.
4. Compare the application session with the OP session in three scenarios: cookie expiration, refresh token revocation, and signing out of the identity provider.
5. Analyze an SPA and a mobile app: identify client type, where tokens are kept, redirect URI, XSS/deep link risks, and mitigations.
6. Build a permission matrix for a simple API, ensuring both requested scopes and permissions on individual resources are checked.

## 12. Misconceptions to Avoid

- **“OAuth 2.0 is a sign-in protocol.”** OAuth 2.0 focuses on authorization. Use OIDC when standardized user authentication is needed.
- **“Having an access token means knowing who the user is.”** Access tokens are for resource servers; subject info inside them, if any, does not turn them into ID tokens.
- **“Every access token is a JWT.”** OAuth 2.0 does not mandate this format. Systems can use opaque tokens.
- **“Decoding a JWT is verifying a JWT.”** Decoding only reads the contents; verification must check the signature and required claims.
- **“Scopes are user roles.”** Scopes are permissions granted to the client; effective permissions still depend on policies and resources.
- **“PKCE makes state and nonce unnecessary.”** Each mechanism protects a different part of the flow.
- **“A client secret in a mobile app or SPA is secret.”** Public client-side code and configurations can be extracted.
- **“Signing out means all tokens are immediately invalidated.”** Sessions, refresh tokens, and access tokens have different lifecycles and revocation mechanisms.
- **“Consent means the API must allow access.”** The resource server must still validate tokens and enforce access policies.

## 13. Starter Checklist for a Secure Integration

- [ ] Clearly determine whether authorization, authentication, or both are needed; choose OAuth 2.0 and OIDC for their proper purposes.
- [ ] Classify the client as public or confidential and determine where credentials can be held.
- [ ] Choose authorization code with PKCE for user flows; use S256 and strictly registered redirect URIs.
- [ ] Generate, store, and verify state; with OIDC, generate and verify nonce.
- [ ] Request only minimal scopes and present clear consent.
- [ ] Verify the ID token at the OIDC client and the access token at the resource server against the right audience.
- [ ] Define policies for token storage, lifetimes, refresh rotation, reuse detection, and revocation.
- [ ] Protect application sessions, cookies, callbacks, and state-changing operations.
- [ ] Maintain procedures for key management, safe logging, error handling, and response when credentials are exposed.
- [ ] Test edge cases including invalid signatures, wrong issuer/audience, expired tokens, missing scopes, mismatched state/nonce, and invalid redirect URIs.

## 14. Vocabulary to Remember

| Category | Keywords |
|---|---|
| Protocols | OAuth 2.0, OpenID Connect, grant, authorization code flow |
| Roles | Resource owner, client, authorization server, resource server, OP |
| Permissions and identity | Scope, claim, consent, subject, issuer, audience |
| Credentials | Access token, ID token, refresh token, authorization code |
| Flow protection | PKCE, code verifier, code challenge, state, nonce, redirect URI |
| Validation | JWT, opaque token, signature, JWKS, introspection, expiration |
| Lifecycle | Session, refresh rotation, revocation, logout |

As you study the upcoming lessons, always ask three questions: **who is requesting permissions**, **for whom is the token issued and where is it used**, and **which component is responsible for verifying and enforcing permissions**. Being able to answer these three questions will connect OAuth 2.0/OIDC concepts with design decisions and security controls in each architecture.
