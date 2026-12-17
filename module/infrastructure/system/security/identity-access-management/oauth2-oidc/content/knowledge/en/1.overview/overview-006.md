# OAuth 2.0, OIDC, JWT, and SAML in the Same Picture

When an application asks a user to sign in, requests permission to read data from another service, or allows employees to use a company account to access multiple systems, the terms OAuth 2.0, OpenID Connect (OIDC), JWT, and SAML often appear together. They are related, yet they solve different problems. Understanding the boundaries between them helps design secure sign-in and authorization flows, avoiding misusing tokens or treating an authorization mechanism as proof of identity authentication.

Within identity and access management, OAuth 2.0 is the authorization foundation enabling an application to receive resource access permissions; OIDC adds an identity authentication layer on top of OAuth 2.0; JWT is a format for representing information that can be signed or encrypted; and SAML 2.0 is an identity federation standard commonly used for Single Sign-On (SSO) across organizations. A single system might use OIDC for sign-in, OAuth 2.0 for calling APIs, JWT as the format for some tokens, and SAML to federate with another enterprise system.

## 1. Four Concepts, Four Roles

| Component | Key question | Role |
|---|---|---|
| OAuth 2.0 | What is the application allowed to do with which resources? | Authorization framework, granting limited access permissions to clients. |
| OpenID Connect (OIDC) | Who is the user signing in? | Identity authentication layer built on OAuth 2.0, providing ID tokens and user information. |
| JSON Web Token (JWT) | In what format is information packaged and verified for integrity? | A token/claim format; not a standalone sign-in protocol or authorization mechanism. |
| SAML 2.0 | How can one organization send proof of authentication to an application in another organization? | XML-based assertion exchange standard, common in enterprise identity federation and SSO. |

The most important distinction is **authorization** versus **authentication**. Authentication answers “who is accessing?”. Authorization answers “what actions is that principal allowed to perform on which resources?”. A user may have authenticated successfully yet still lack permission to call a specific API. Conversely, a service can receive API access permissions using the service's own credentials without an end user signing in.

OAuth 2.0 by itself does not define how a client proves user identity. If an application only receives an OAuth 2.0 access token, it should not infer that the token is proof of user sign-in. When standardized sign-in is needed, use OIDC and validate the ID token according to OIDC rules.

JWT is also not synonymous with access token. OAuth 2.0 does not mandate that access tokens use the JWT format: servers can issue random string tokens (opaque tokens) and maintain the corresponding information server-side. An access token may be a JWT, yet JWT can also be used for many other purposes. An OIDC ID token is a JWT per the OIDC standard; an access token is not necessarily one.

## 2. Participating Roles

In a typical OAuth 2.0/OIDC deployment, components have the following responsibilities:

- **Resource Owner:** typically the user who owns the data or permissions to be protected.
- **Client:** the application wanting to access resources on behalf of the user, such as a web app or mobile app.
- **Authorization Server:** authenticates the user when needed, handles consent and policies, and issues tokens to the client.
- **Resource Server:** the API that receives access tokens and decides whether to allow requests.
- **End User:** the person using the application; in OIDC, this person's identity is confirmed via the ID token and user info endpoints.

In OIDC, the Authorization Server typically also assumes the role of **OpenID Provider (OP)**. The OIDC application is the **Relying Party (RP)**: it trusts the OP per configuration and verifies authentication results before creating its own sign-in session.

In SAML, the **Identity Provider (IdP)** authenticates the user and issues a SAML assertion; the **Service Provider (SP)** receives the assertion, verifies it, and creates a session for the user. These role names are similar in their identity federation intent, but SAML's messages and protocol rules differ from OIDC.

## 3. OAuth 2.0 and the Authorization Code Flow

OAuth 2.0 provides flows (grants) for clients to receive access permissions. For applications with users interacting via a browser, the common choice today is the **Authorization Code Flow**. When used for OIDC sign-in, the client adds the `openid` scope and handles the ID token per the OIDC standard.

The basic flow proceeds as follows:

1. The client creates an authorization request and redirects the browser to the authorization endpoint. The request typically contains `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and PKCE parameters. With OIDC, the request includes `openid` in scope and usually `nonce`.
2. The Authorization Server authenticates the user according to its policy. The user may be asked to sign in, perform multi-factor authentication, or select an account.
3. The Authorization Server displays consent if needed, evaluating the permissions requested by the client and previously granted policies.
4. If the request is valid, the server redirects the browser back to the registered `redirect_uri` with an authorization code and the corresponding `state` value.
5. The client checks `state`, then sends the authorization code along with `code_verifier` to the token endpoint. Confidential clients also authenticate with the server using their registered method.
6. The Authorization Server validates the code, client, redirect URI, and PKCE. If valid, the server returns an access token; it may return a refresh token and, for OIDC, an ID token.
7. The client uses the access token to call the resource server. The resource server checks the token and permissions before returning data.

An authorization code has a short lifetime, is single-use, and is exchanged at the token endpoint. This prevents tokens from passing through browser redirect URLs. Do not log codes, access tokens, refresh tokens, or ID tokens in logs, URLs, or error tracking systems.

### How Does PKCE Protect the Authorization Code?

PKCE (Proof Key for Code Exchange, pronounced “pixy”) adds proof so the client demonstrates that the party exchanging the authorization code is the same party that initiated the request. This mechanism is especially important for public clients such as mobile apps and browser-executed apps, where a static `client_secret` cannot be kept secure.

Before redirecting the browser, the client generates an unpredictable random value called `code_verifier`, then computes `code_challenge` from it. With the recommended `S256` method, the challenge is the SHA-256 hash of the verifier, encoded as Base64 URL-safe without padding. The client sends the challenge and `code_challenge_method=S256` in the authorization request, while keeping the verifier on the client side. When exchanging the code, the client sends the verifier. The Authorization Server recomputes the challenge and issues tokens only if the two values match.

If an attacker intercepts the authorization code without having the verifier, they cannot exchange the code for tokens. PKCE does not replace TLS, `state` verification, client authentication, or redirect URI control; it adds an extra layer of protection for the code exchange.

### Other Flows and Use Cases

- **Client Credentials:** a service uses the client's own identity to obtain a token for calling APIs. This flow fits machine-to-machine communication, does not represent an end-user sign-in session, and does not produce an OIDC user sign-in.
- **Device Authorization:** devices with limited keyboard or browser capabilities display a code so the user can complete authentication on another device. The server associates the approval with the device's request.
- **Implicit Flow:** no longer a suitable choice for new applications; Authorization Code with PKCE provides a safer model.
- **Resource Owner Password Credentials:** should not be used for new applications because it forces the client to collect user passwords and undermines the benefits of federated delegation.

For web applications with a backend, the backend usually keeps tokens server-side and creates an application session for the browser. For mobile applications, the system browser should be used to perform sign-in along with Authorization Code with PKCE. For SPAs running entirely in the browser, XSS risks and token storage methods must be carefully evaluated; the Backend for Frontend (BFF) pattern can keep tokens in the backend and only issue a session cookie to the browser.

## 4. Scope, Consent, and Permission Limits

`scope` describes the group of permissions the client is requesting. For example, an application may request permission to read profile details and view a calendar instead of asking for full account permissions. Specific scope names and meanings are defined by the Authorization Server or API system; there is no universal scope list applicable across all providers.

Clients should request the minimum permissions actually required for the current task. The Authorization Server may limit granted scopes compared to requested scopes based on consent, organizational policies, client type, user, and resources. Therefore, clients need to read the actually granted permissions and handle cases where only partial permissions are received.

**Consent** is the user's approval for the client to access certain data or perform certain actions. Consent does not automatically make a request valid in every situation: the server must still apply policies, check account status, and enforce permission limits. Users or administrators can revoke consent; when that happens, the client must handle no longer being able to use the granted permissions.

Scopes do not replace authorization checks at the resource server. The API still needs to verify whether the token is intended for that API, whether the token is still valid, and whether the scope/role/permission permits the specific operation. One should not rely solely on the client showing a button or hiding a screen to protect data.

## 5. Access Tokens, ID Tokens, Refresh Tokens, and JWTs

The three common token types serve different purposes:

| Token | Primary user/consumer | Purpose | Key rule |
|---|---|---|---|
| Access token | Resource Server | Enables API access within granted scope and lifetime. | Send to the target API; the resource server must verify the token and permissions. |
| ID token | OIDC Client/Relying Party | Carries authentication information about the user and authentication session. | Client verifies per OIDC; do not use an ID token instead of an access token to call APIs. |
| Refresh token | Client sends to Authorization Server | Requests a new access token when the access token expires or needs renewal. | Keep secret, send only to the token endpoint, protect, and revoke when needed. |

### What Does a JWT Consist Of?

A JWT typically has three parts joined by dots: header, payload, and signature. The header describes the token type and algorithm; the payload contains claims; the signature lets the recipient verify integrity and issuing source against a trusted key. The JSON parts are typically Base64URL-encoded, which is merely a representation encoding, not secret encryption. Anyone holding the token can usually read the payload.

Common claims include:

- `iss` (issuer): the party that issued the token.
- `sub` (subject): the principal the token speaks about; in OIDC this is the user identifier within the issuer's scope.
- `aud` (audience): the intended recipient(s) of the token.
- `exp` (expiration time): the time when the token expires.
- `iat` (issued at): the time when the token was issued.
- `nbf` (not before): the time before which the token must not be accepted.
- `scope` or equivalent permission claims: the granted access boundary, depending on the system.

A JWT can be signed (JWS) or encrypted (JWE). A JWT that is only signed does not hide its payload contents. Therefore, do not place passwords, secrets, sensitive personal data, or unnecessary information into claims under the assumption that users cannot read them.

### Verifying OIDC ID Tokens

The client must verify the ID token before considering the user signed in. Base64URL decoding to read the payload is not verification. A verification process typically includes:

1. Fetch trusted OIDC configuration from the configured issuer, using metadata discovery and the JWKS URI to locate public keys.
2. Verify the signature with the appropriate key; accept only algorithms allowed by configuration, rejecting unexpected algorithms or weak configurations.
3. Match `iss` strictly against the trusted issuer and ensure `aud` contains the application's client ID. When there are multiple audiences, also check `azp` per OIDC rules.
4. Check `exp`, `iat`, and related time conditions, accounting for small clock skew within reasonable limits.
5. If the sign-in request sent `nonce`, match the nonce in the ID token against the value stored for that exact transaction to prevent replay or response swapping.
6. Only after all checks succeed should `sub` combined with `iss` be used as a stable identifier within the issuer's context. Do not use email or display name as the sole identifier key if the provider does not guarantee their stability and uniqueness.

`state` and `nonce` serve two distinct purposes. `state` binds the authorization response to the request initiated at the client and helps prevent CSRF in redirect flows. `nonce` binds the ID token to the specific OIDC authentication request and helps prevent token replay. Both must be generated randomly and unpredictably, bound to the session/transaction, and verified strictly once.

### Verifying Access Tokens at the API

The resource server needs to verify the access token according to the contract of the issuer and API. If the token is a JWT, checks typically include signature, issuer, audience, expiration, and required permission claims. The API must reject tokens with an audience intended for another client or API. If the token is opaque, the resource server can use the introspection endpoint or a server-side verification mechanism prescribed by the provider.

Not every JWT is a valid access token. The API needs to know the accepted token types and verify the right audience, issuer, purpose, and permissions. Simply checking the signature or reading the `sub` claim is insufficient. Do not accept arbitrary algorithms taken from the token header; algorithm and key policies must come from trusted configuration.

## 6. Sign-In Sessions, Refresh, and Revocation

Tokens and application sessions are two related but non-identical lifecycles. After verifying the ID token, the application typically creates its own sign-in session. This session can be represented by a high-entropy session cookie stored server-side. Browser cookies should use `Secure`, `HttpOnly`, and an appropriate `SameSite` policy; applications need to protect state-changing operations against CSRF, rotate session IDs after sign-in or privilege elevation, and expire sessions per policy.

Access tokens typically have short lifetimes to reduce impact if exposed. When needing continued access, the client can use a refresh token at the token endpoint. For public clients, refresh token rotation or reuse detection should be used according to Authorization Server capabilities. If an old refresh token is reused after having been rotated, the server can treat it as a sign the token was copied and revoke the entire related token family.

Refresh tokens are high-value because they can mint new access tokens. Store them only in locations suited to the application type: backends should keep them server-side; mobile apps should use OS secure storage; browser apps should consider the BFF pattern or XSS mitigation measures. Do not put refresh tokens in URLs, logs, event analytics, or client-side code readable by third parties.

**Token revocation** and **sign-out** are not a single action. A client can call the revocation endpoint to ask the Authorization Server to invalidate a refresh token or access token per policy. With self-contained JWTs, a resource server may continue accepting already-issued tokens until expiration if there is no revocation list, introspection, or other state-checking mechanism. Therefore, short token lifetimes, session control, and revocation strategies must be designed together.

When a user signs out, the application must at minimum destroy the local session and session cookie. If the product requires signing out of the identity provider or multiple applications, the relevant OIDC/SAML logout mechanism must be implemented and its scope understood. Destroying a session at one application does not automatically end the SSO session at the IdP; revoking a token also does not automatically clear every active session cookie.

## 7. SAML 2.0 in the Identity Federation Picture

SAML 2.0 (Security Assertion Markup Language) is an XML-based standard for exchanging authentication and attribute information across security domains. In the common SSO model, the SP sends an AuthnRequest to the IdP; the user authenticates at the IdP; the IdP returns a SAML Response, typically through the browser using HTTP POST binding, to the SP's Assertion Consumer Service (ACS). The SP verifies the response and assertion and then creates an application session.

A SAML assertion can contain a Subject, validity conditions, authentication information (AuthnStatement), and user attributes (AttributeStatement). Assertions are typically signed so the SP can verify integrity and issuing source. The SP must verify at minimum the elements suited to the flow: signature and trusted certificate, issuer, audience, recipient, `InResponseTo` when there is a corresponding request, time conditions, transaction state, and replay protection. XML processing must also be secure, avoiding XML parsing vulnerabilities and XML Signature Wrapping attacks.

The IdP and SP typically exchange metadata describing entity IDs, endpoints, bindings, and keys/certificates. Signing certificates have lifecycles and need planned rotation; systems must support transition periods when changing keys. Simply checking that XML has a signature is not enough: the signature must cover the exact assertion the SP consumes and the SP must validate contextual conditions.

SAML and OIDC both address identity federation/SSO needs, but differ in format and message model. SAML is commonly found in long-standing enterprise systems, HR portal integrations, or many internal applications. OIDC is often convenient for modern web and mobile apps, APIs, and JSON/HTTP-based development ecosystems. Both may need to be supported when an organization integrates with multiple partners or existing systems.

| Criterion | OIDC | SAML 2.0 |
|---|---|---|
| Purpose | Identity authentication on top of OAuth 2.0; commonly used for application sign-in. | Identity federation and SSO between IdP and SP. |
| Primary data | ID token in JWT format; can fetch additional claims from UserInfo endpoint. | XML Response and Assertion. |
| Common exchange | Browser redirect and code exchange at token endpoint. | AuthnRequest and SAML Response via bindings such as HTTP Redirect/POST. |
| Ecosystem | Modern web, mobile, and service applications. | Enterprise SSO and organizational system integration. |
| Verification points | Signature, issuer, audience, expiration, nonce, and transaction state. | Signature, issuer, audience, recipient, time conditions, request correlation, and anti-replay. |

Do not convert or use a SAML assertion as if it were a JWT/access token. If a system needs to bridge SAML to OAuth APIs, use a trusted identity federation component to verify the assertion, map identities/permissions per policy, and issue an appropriate token for the API.

## 8. Common Risks and Defenses

| Risk | Consequence | Primary defense |
|---|---|---|
| Overly broad redirect URI or open redirect | Authorization codes or responses sent to untrusted locations. | Register and match redirect URIs strictly; disallow arbitrary forwarding via user-controlled URLs. |
| Missing `state` or failing to verify value | Attackers can attach responses to another person's session/transaction. | Generate random state, bind to session, and verify on callback. |
| Missing PKCE or weak verifier | Intercepted authorization codes can be exchanged for tokens. | Use Authorization Code with PKCE, S256 method, and a sufficiently strong random verifier. |
| Not verifying `nonce` in OIDC | ID tokens can be replayed or bound to another request. | Send nonce when appropriate and verify strictly in the ID token. |
| Using ID token to call APIs | APIs receive the wrong token intended for client sign-in. | Send only access tokens to resource servers and verify audience. |
| Incomplete JWT validation | Forged, expired, or tokens issued for other services may be accepted. | Verify signature, issuer, audience, expiration, token type, and permissions per trusted configuration. |
| Token exposure via logs, URLs, browser, or analytics | Others can use the token as a bearer credential. | Transmit only over TLS, avoid URLs, redact log data, limit permissions and lifetimes, protect storage. |
| XSS or CSRF session hijacking | Attackers act under the user's session or steal tokens. | XSS defense, secure cookies, CSRF protection, appropriate CSP, and consider BFF. |
| Refresh token copied or reused | Attackers sustain access after the access token expires. | Rotation, reuse detection, secure storage, and revocation when compromise is indicated. |
| Unmanaged keys/certificates | Old or compromised keys continue to be trusted. | Key rotation, trusted JWKS/metadata, transition planning, and verification failure monitoring. |
| SAML assertion replayed or checked in wrong context | Sessions can be created from assertions not intended for the SP or current transaction. | Verify time conditions, audience, recipient, InResponseTo, signature on the right assertion, and anti-replay. |

A bearer access token can be used by any party holding it within its permission and lifetime limits. Therefore, protecting tokens is protecting actual access permissions. For systems with high assurance requirements, sender-constrained tokens such as mTLS or DPoP can be considered if supported by the client, Authorization Server, and API; these mechanisms must be deployed consistently and do not replace basic token verification.

## 9. Choosing the Right Mechanism for Each Application

- **User sign-in to a web or mobile app:** use OIDC Authorization Code Flow with PKCE. The client verifies the ID token, then creates an application session according to its architecture.
- **Application needing to call APIs on behalf of a user:** use OAuth 2.0 to obtain an access token with minimal scopes; the API verifies audience and permissions. If sign-in is also needed, combine with OIDC.
- **Service calling another service:** use Client Credentials or an appropriate workload identity mechanism; limit scope/audience per service and manage workload secrets or keys.
- **Devices with constrained input capabilities:** consider the Device Authorization Flow and clearly display the verification code and device the user is approving.
- **SSO integration with enterprise systems supporting SAML:** use SAML 2.0 via IdP/SP, thoroughly verify assertions, and map attributes to the internal identity model.
- **APIs needing self-contained tokens:** JWT can be chosen if the benefits of local verification and structured claims fit operational requirements. If immediate revocation or frequent permission changes are needed, consider opaque tokens/introspection or designing additional state checks.

Do not choose JWT solely because it is popular. JWT allows resource servers to verify tokens without looking up state on every request, but in exchange early revocation, permission updates, and key management become more complex. Opaque tokens can give servers more centralized state control, though they typically require calling introspection or internal lookups. The decision depends on latency, availability, scale, revocation, and trust model requirements.

## 10. Example Combining Components in One Sign-In

Suppose an employee opens a task management application. The application redirects the user to the OpenID Provider using the Authorization Code Flow with PKCE. The user authenticates and approves the required permissions. The application receives a code, exchanges the code along with the verifier, and receives an ID token, an access token, and possibly a refresh token.

The application verifies the ID token to confirm identity and creates a local sign-in session. When the user opens the task list, the application sends the access token to the API. The API checks that the token was issued by a trusted issuer, intended for the right API, still valid, and contains permission to read the task list. If the access token is a JWT, the API checks its signature and claims per policy; if it is an opaque token, the API uses introspection or the corresponding state verification mechanism.

When the access token expires, the application can send the refresh token to the token endpoint to obtain a new token if the session and permissions remain valid. When the employee signs out, the application destroys the local session and handles revocation/logout as required by the system. If the enterprise uses SAML for SSO with a legacy application, the IdP can authenticate the employee via SAML for that application; this SAML flow still needs assertion verification and separate session creation at the SP.

In this example, OIDC confirms the employee's identity, OAuth 2.0 limits API calling permissions, JWT may be a token's format, and SAML is an identity federation option for another system. Each component has its own verification contract and lifecycle.

## 11. Principles to Remember

1. Use OIDC when an application needs user authentication; use OAuth 2.0 when API access authorization is needed. Both can be used in the same application.
2. Access tokens are for resource servers; ID tokens are for OIDC clients; refresh tokens are used only with the Authorization Server to renew tokens.
3. JWT is a format, not a guarantee that a token is valid. Signature, issuer, audience, expiration, token type, and permissions must be verified.
4. Prefer Authorization Code with PKCE for user-facing applications; bind callbacks with state and authentication responses with nonce when using OIDC.
5. Request minimal scopes, handle consent clearly, and let the API independently check permissions on each resource/action.
6. Design sessions, refresh, logout, and revocation as a unified lifecycle; protect tokens in storage, transit, and logs.
7. Use SAML when identity federation/SSO compatibility with that standard is needed; verify assertions in context and do not treat assertions as access tokens.

When reading documentation or designing a system, always determine: who issues the information, who is the recipient, what the token/assertion proves, which permissions are granted, which party must verify, and which mechanism terminates access. Being able to answer those questions helps properly distinguish OAuth 2.0, OIDC, JWT, and SAML across the entire access lifecycle.
