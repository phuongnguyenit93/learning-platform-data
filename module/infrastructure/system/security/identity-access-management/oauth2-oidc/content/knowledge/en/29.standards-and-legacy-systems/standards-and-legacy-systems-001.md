# OAuth 2.0 Core and Extensions

OAuth 2.0 is an authorization framework that allows a client to obtain access to protected resources through an authorization server (AS), subject to the approval of the resource owner or an organization's policy. OAuth does not define a complete user login protocol on its own. OpenID Connect (OIDC) builds an identity authentication layer on top of OAuth 2.0, adding ID tokens, UserInfo, and identity verification rules.

RFC 6749 defines the OAuth 2.0 core: roles, endpoints, authorization grants, token requests/responses, and errors. Other RFCs add individual capabilities such as PKCE, device authorization, token revocation, introspection, resource indicators, token exchange, PAR, JAR, DPoP, and mTLS. An extension should only be used when the AS, client, and resource server all support it and understand the corresponding profile and configuration. Combining multiple extensions does not automatically produce a secure system if trust boundaries, audiences, scopes, and token lifecycles have not been defined.

## 1. Roles and Boundaries of OAuth 2.0

OAuth 2.0 has four foundational roles:

| Role | Responsibility | Example |
|---|---|---|
| Resource owner | Entity capable of granting access to a resource; usually a user or organization. | A user allows an application to read orders. |
| Client | Application requesting access to resources on behalf of the resource owner or using the client's own permissions. | Website, mobile app, CLI, or backend service. |
| Authorization server (AS) | Authenticates/evaluates requests, handles consent, and issues tokens. | Identity and access management service. |
| Resource server (RS) | Protects APIs/resources and validates access tokens. | Orders API, Payments API, or User Profile API. |

An organization can deploy the AS and RS within the same product or across separate systems. Regardless of architecture, a token is issued for a specific resource/audience; the RS only accepts tokens matching the agreed contract.

OAuth answers the question: **which resources is the client allowed to access, and within what scope?** OAuth does not on its own fully answer who the user is, whether the login session is still active, or whether an email address is verified. Those concerns require OIDC or another identity mechanism.

## 2. OAuth 2.0 Core: Endpoints, Grants, and Tokens

RFC 6749 defines the basic endpoints and grant types. Depending on the client type and flow, a system may use:

- **Authorization endpoint:** where the client directs the user-agent to request authorization; the user can authenticate and grant consent here.
- **Token endpoint:** where the client exchanges an authorization code, refresh token, or executes another grant to obtain tokens.
- **Redirection endpoint:** the client's registered callback to receive the authorization response.
- **Access token:** credential that the client presents to the resource server to access an API.
- **Refresh token:** credential sent to the token endpoint to obtain a new access token under the granted authorization.
- **Scope:** string or set of permissions that the client requests and the AS grants according to policy.

An access token can be opaque or a JWT. OAuth core does not require every access token to be a JWT. The RS needs to know how to validate tokens according to the contract: verifying signatures/claims for JWTs, or using introspection/state checks for opaque tokens.

### Grants that remain relevant in modern systems

| Grant/flow | Use case | Security notes |
|---|---|---|
| Authorization Code | Applications requiring access on behalf of a user. | Use PKCE; public clients must use PKCE per OAuth Security BCP. Prefer `S256`. |
| Client Credentials | Machine-to-machine services accessing APIs using the client's own permissions. | Does not represent an end user; restrict scopes and enforce strong client authentication. |
| Refresh Token | Requesting a new access token within the scope of an existing grant. | Protect as a long-lived credential; apply rotation/reuse detection or sender constraints depending on client type. |
| Device Authorization Grant | Input-constrained devices such as TVs, CLIs, or IoT devices. | Use device code/user code, adhere to the polling interval, and show clear consent. |
| Extension Grant | An additional grant mechanism standardized or supported by the AS. | Must understand its profile, trust boundary, and specific policy; do not invent arbitrary grants. |

The Authorization Code Flow is usually the default choice for applications with users. The client receives an authorization code via the redirect URI and exchanges the code at the token endpoint. PKCE binds the code to the transaction that generated the verifier, reducing the risk of a stolen code being exchanged by another client.

## 3. OAuth Core and OpenID Connect Are Not the Same Specification

OIDC is an authentication layer built on top of OAuth 2.0. An OIDC Authentication Request typically includes the `openid` scope; the OP can return an ID token containing the authentication result. OIDC Core defines how to create and verify ID tokens, the UserInfo endpoint, Authentication Requests, and standard claims.

| Aspect | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Goal | Authorize access to resources. | Authenticate users and convey identity information to the client. |
| Primary token | Access token; may include refresh token. | ID token alongside access token; may include refresh token. |
| Consumer | Access token is consumed by the resource server. | ID token is verified by the OIDC client; UserInfo uses the access token. |
| Scope | API/resource scopes per policy. | `openid` scope along with OIDC scopes such as `profile`, `email`, `address`, `phone`. |
| Question | What can the client do with the resource? | How was the user authenticated by the OP? |

Do not send an ID token to an API in place of an access token. The audience of an ID token is typically the client ID; the audience of an access token must match the resource server. A valid signature does not make the two token types interchangeable.

OIDC Discovery typically publishes the issuer, authorization endpoint, token endpoint, JWKS URI, UserInfo endpoint, and supported capabilities. Clients must retrieve metadata from a trusted issuer, verify the exact issuer, and never guess URLs.

## 4. Map of Foundational RFCs

The following RFCs form the common foundation in an OAuth 2.0/OIDC system:

| RFC | Topic | Role in architecture |
|---|---|---|
| RFC 6749 | OAuth 2.0 Authorization Framework | Defines core roles, endpoints, grants, and basic token exchange. |
| RFC 6750 | Bearer Token Usage | Rules for sending bearer access tokens to resource servers and handling errors. |
| RFC 8414 | OAuth 2.0 Authorization Server Metadata | Publishes AS endpoint metadata and capabilities. |
| RFC 7636 | Proof Key for Code Exchange (PKCE) | Binds an authorization code to the client that created the code verifier. |
| RFC 8252 | OAuth 2.0 for Native Apps | Guidance for native apps, using external user-agents and PKCE. |
| RFC 9700 | OAuth 2.0 Security Best Current Practice | Consolidates modern security measures and recommends deprecating several legacy flows. |

RFC 9700 is a key Best Current Practice document when designing new systems or reviewing legacy ones. You should not merely implement the syntax of RFC 6749 while ignoring newer security recommendations.

## 5. Extensions for Requests, Clients, and Devices

| RFC | Extension | When is it useful? |
|---|---|---|
| RFC 7591 | OAuth 2.0 Dynamic Client Registration | Allows dynamic client registration per AS policy. Requires controlling registration permissions, redirect URIs, and metadata. |
| RFC 8628 | OAuth 2.0 Device Authorization Grant | Devices without a convenient keyboard/browser ask the user to confirm on another device. |
| RFC 9101 | JWT-Secured Authorization Request (JAR) | Encapsulates authorization parameters in a signed and/or encrypted Request Object JWT. |
| RFC 9126 | Pushed Authorization Requests (PAR) | Sends the authorization request via back-channel to the AS before redirecting the browser. |
| RFC 9207 | Authorization Server Issuer Identification | Adds issuer identification in the authorization response to prevent issuer mix-up in certain architectures. |
| RFC 9396 | Rich Authorization Requests (RAR) | Expresses fine-grained permission requests using `authorization_details`, going beyond simple string scopes when needed. |

JAR and PAR can be combined: the client signs a Request Object and sends it to the PAR endpoint; the AS validates and stores the request, then returns a short-lived `request_uri` reference. JAR by reference with a client-provided `request_uri` differs from a PAR `request_uri` issued by the AS. When the AS dereferences a client-provided URI, it must guard against SSRF, DNS rebinding, redirect abuse, and internal network access.

The Device Authorization Grant has its own polling protocol: the client obeys `interval` and handles `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`. Do not poll continuously and do not confuse `device_code` with `user_code`.

## 6. Extensions for Tokens, Resources, and Delegation

| RFC | Extension | Purpose |
|---|---|---|
| RFC 7009 | Token Revocation | Revokes a refresh token or access token according to AS capabilities. |
| RFC 7662 | Token Introspection | Allows an RS to ask the AS whether a token is active and retrieve related metadata. |
| RFC 8707 | Resource Indicators | Allows a client to specify the resource/audience for which the access token is requested. |
| RFC 8693 | OAuth 2.0 Token Exchange | Exchanges an existing token for one suited to a different resource or delegation context. |
| RFC 9068 | JWT Profile for OAuth 2.0 Access Tokens | Standardizes claim/header profiles for JWT access tokens. |

Token Exchange is useful when a service needs to call a downstream API on behalf of a subject. The AS validates the subject token, actor token if present, client, resource, scope, and policy before issuing a new token. It is not OIDC login, account linking, or application session issuance.

Resource Indicators help distinguish which API a token is intended for. If a client calls `orders-api` and `shipping-api`, it should not use a single access token with an arbitrarily broad audience across every service. Request tokens with the appropriate resource, or use Token Exchange to swap tokens within permitted delegation boundaries.

Introspection is commonly used with opaque tokens and can also be used when the architecture requires online status checks. Caching introspection improves performance but introduces revocation lag; the TTL must be chosen based on risk and must not exceed the token's lifetime.

## 7. Extensions for Client Authentication and Token Binding

| RFC | Mechanism | Primary protection |
|---|---|---|
| RFC 7523 | JWT Bearer Assertion / JWT Client Authentication | Uses a JWT assertion in a grant or client authentication; must verify issuer, subject, audience, timestamps, and replay. |
| RFC 8705 | OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens | Authenticates the client with a TLS certificate and can bind access tokens to that certificate. |
| RFC 9449 | Demonstrating Proof of Possession (DPoP) | Binds tokens/requests to the client's private key via a proof JWT. |

Client secrets are only suitable when the client operates in an environment capable of keeping secrets confidential. SPAs and widely distributed native apps are public clients; do not embed a shared secret in a JavaScript bundle or binary. Confidential clients can use `client_secret_basic`, `private_key_jwt`, or mTLS depending on operational capability.

DPoP and mTLS reduce the risk of a stolen bearer token being replayed from another party. Resource servers must verify the proof/certificate and its binding to the token; merely seeing a DPoP header or having TLS enabled is not enough. Sender constraints also do not replace checking issuer, audience, expiration, and scope.

## 8. OIDC Specifications and Boundaries with OAuth Extensions

OIDC has its own set of specifications alongside OAuth RFCs:

- **OpenID Connect Core 1.0:** Authentication Request, ID token, UserInfo, and verification rules.
- **OpenID Provider Configuration / Discovery:** OP metadata and endpoints/capabilities.
- **OpenID Connect Dynamic Client Registration:** client registration rules for OIDC.
- **RP-Initiated Logout:** RP requests the OP to end the SSO session using `end_session_endpoint`.
- **Front-Channel Logout and Back-Channel Logout:** OP notifies RPs of logout via browser or server-to-server.
- **Session Management:** iframe/session state mechanism for RPs to detect OP session changes, subject to browser cookie policies.

OIDC specifications do not turn OAuth into a generic authentication protocol. For example, `id_token_hint` is an OIDC logout parameter; it is not an access token. Logging out of the OP also does not automatically revoke every access token or refresh token. The RP must terminate its local session and handle token revocation separately according to policy.

When a product claims "OAuth/OIDC support," ask specifically which versions and profiles are supported: Authorization Code + PKCE, Device Flow, PAR, JAR, DPoP, mTLS, Token Exchange, OIDC UserInfo, cross-channel logout, or only a subset. Do not infer capabilities from marketing labels.

## 9. Legacy Grants and Patterns to Deprecate or Restrict

Several flows that were once common are no longer suitable for new deployments:

| Legacy flow/pattern | Primary risk | Remediation |
|---|---|---|
| Implicit Grant (`response_type=token`) | Access token travels through the front channel, increasing exposure via browser history, redirects, and scripts. | Do not use for new applications; migrate to Authorization Code + PKCE. |
| Resource Owner Password Credentials (ROPC/password grant) | Client collects user passwords, breaking credential separation and failing to fit MFA/federation. | RFC 9700 states MUST NOT be used; replace with Authorization Code + PKCE or a device-appropriate flow. |
| Authorization Code without PKCE | Code can be intercepted and exchanged without verifier binding. | Add PKCE `S256`; validate exact redirect URIs and `state`/OIDC `nonce` where applicable. |
| Bearer token in query string | Token easily leaks into logs, history, referrers, and observability systems. | Send via the `Authorization` header or profile-defined mechanism; never put tokens in URLs. |
| Wildcard/overly broad redirect URIs | Code or response can be sent to untrusted endpoints. | Register exact URIs; allow exceptions only under strict control. |
| Shared client secret in SPA/mobile | Secret can be extracted from bundles, binaries, or runtime. | Classify as public client; use PKCE and do not embed shared secrets. |
| Custom/unprofiled JWTs | Inconsistent claims, audiences, algorithms, and verification logic. | Use an agreed profile such as RFC 9068 or opaque tokens with introspection. |

RFC 9700 requires not using the Resource Owner Password Credentials Grant. The Implicit Grant should not be used in new designs; Authorization Code with PKCE mitigates the risks of returning tokens directly through the front channel. Legacy systems may still have endpoints or clients using old flows; create a migration plan and track deprecation rather than abruptly disabling them and causing outages.

## 10. Integrating Legacy Systems Across Trust Boundaries

Legacy systems may use session cookies, API keys, HTTP Basic, SAML 2.0, proprietary tokens, or an outdated OAuth profile. Do not pass legacy credentials verbatim across trust domains and call it OAuth. Define the boundary where modern tokens are verified and where legacy credentials are used.

### Gateway or broker pattern

An API gateway or token broker can sit between modern clients and legacy services:

```text
Modern client
    |
    | OAuth access token (audience=legacy-gateway)
    v
API gateway / token broker
    |-- verify issuer, audience, expiry, scope
    |-- map subject, actor, tenant and permission
    |-- enforce policy and audit
    |-- use narrowly scoped legacy credential if required
    v
Legacy service
```

The gateway must fully validate the token before forwarding the request. If the legacy service only understands an internal credential, the gateway can perform translation at a controlled boundary, provided it:

- Does not forward refresh tokens or ID tokens to legacy APIs.
- Does not turn a token for one audience into a token with broader privileges.
- Maps subject, actor, tenant, and permissions using deterministic, auditable rules.
- Uses dedicated, narrowly scoped legacy credentials with rotation; never uses a shared admin password for all requests.
- Protects the gateway-to-service connection and prevents clients from calling the service directly to bypass policy.
- Records correlation IDs and authorization decisions without logging tokens or secrets.

### Integrating SAML or legacy identity providers

SAML 2.0 and OIDC are different federation/identity protocols; a SAML assertion is not an OAuth access token. An identity broker can validate a SAML assertion, map the identity using a stable issuer and subject, and then participate in an OIDC Authorization Code Flow to issue appropriate ID/access tokens. Do not merge accounts solely by email; require a source identifier and an explicit linking process.

If a legacy system only supports session cookies, the gateway can maintain a server-side session after validating a modern access token. The legacy session needs its own timeout, logout, and audit controls; do not assume revoking an OAuth token automatically clears the legacy cookie.

## 11. Client and API Modernization Roadmap

A migration roadmap can be rolled out in stages:

1. **Inventory:** identify clients, public/confidential classification, active grants, issuers, audiences, scopes, redirect URIs, token formats, and consuming services.
2. **Define the contract:** align on issuer, audience/resource, token type, scopes, claims, client authentication, lifetimes, and revocation.
3. **Prioritize modern flows:** Authorization Code + PKCE for user-facing apps; Client Credentials/workload identity for machine-to-machine; Device Authorization for input-constrained devices.
4. **Upgrade RS validation:** check issuer, audience, expiration, token profile, scopes, and business permissions; use JWKS or introspection based on token type.
5. **Add extensions as needed:** PAR/JAR for request protection, DPoP/mTLS for sender constraint, Token Exchange for delegation, revocation/introspection for lifecycle control.
6. **Controlled legacy transition:** use a gateway/broker, apply least-privilege mapping, and keep legacy credentials within a narrow trust zone.
7. **Eliminate weak flows:** migrate off ROPC, Implicit Grant, shared secrets in public clients, and broad redirect URIs; monitor remaining client usage.
8. **Test and monitor:** test replay, wrong-audience tokens, excessive scopes, invalid redirects, revoked tokens, key rotation, and provider error behavior.
9. **Revoke and decommission:** disable legacy clients/grants after verifying traffic has migrated; delete unused credentials and redirect URIs.

Do not enable every extension at once. Select them based on your threat model and provider capabilities; prioritize foundational security controls first, then add extensions when there is a clear requirement. Every extension must have an owner, configuration, compatibility tests, and an operational plan.

## 12. Checklist for Reading and Applying Standards

When designing or reviewing an OAuth 2.0/OIDC system, verify:

1. OAuth authorization is distinguished from OIDC authentication; access tokens and ID tokens are not used interchangeably.
2. Each client is classified as public or confidential based on its actual ability to keep credentials secret.
3. User-facing apps use Authorization Code + PKCE `S256`; public clients do not embed secrets.
4. ROPC is not used; Implicit Grant and legacy front-channel patterns have a deprecation plan.
5. The AS publishes trusted metadata; clients do not guess endpoints or JWKS URIs.
6. The RS checks issuer, audience, token type, expiration, scopes, and business permissions.
7. Tokens have narrow resources/audiences; scopes follow least privilege.
8. Refresh tokens are protected, with rotation/reuse detection or sender constraints applied per client type.
9. PAR/JAR, Device Flow, Token Exchange, DPoP/mTLS, and RAR are used only when supported by the provider and governed by clear policy.
10. Revocation/introspection has cache/TTL settings and failure behavior aligned with security requirements.
11. OIDC logout, local session logout, and token revocation are handled as separate operations.
12. Legacy systems are integrated across explicit trust boundaries; tokens/credentials are not forwarded unchecked or escalated during mapping.
13. Inventory, auditing, key/secret rotation, security testing, and a legacy flow decommissioning plan are in place.

OAuth 2.0 core provides the authorization framework; RFC extensions add request protection, token binding, introspection, revocation, device support, and delegation. OIDC adds a dedicated identity authentication layer. By selecting the right specification for each responsibility and integrating legacy systems across clear trust boundaries, organizations can modernize access control incrementally while preserving compatibility and managing risk.
