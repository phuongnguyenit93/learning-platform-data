# OAuth 2.0 Security Best Current Practice

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, OAuth 2.0 provides the authorization mechanism for clients to access protected resources; OpenID Connect (OIDC) adds the user identity authentication layer. A secure system must protect the entire chain from the moment the client initiates an authorization request, through user authentication and consent, code/token issuance by the authorization server, to token validation and permission checks at the resource server.

The **OAuth 2.0 Security Best Current Practice (BCP)** is standardized in RFC 9700. This document consolidates risks observed in OAuth deployments and specifies modern protection requirements. The focus is on reducing the likelihood of authorization code/token theft or replay, preventing authorization server and redirect spoofing, limiting token privileges, protecting refresh tokens, and maintaining clear trust boundaries between client, authorization server, and resource server.

The BCP applies to web applications, browser-based applications, native mobile apps, CLIs, and service-to-service workloads. No single configuration fits all clients: client type, ability to keep secrets, redirect handling, token type, and threat model determine the specific controls. This lesson presents protocol-level and architectural principles independent of Java, Spring, or Spring Security.

## 1. Security Goals and Boundaries of OAuth/OIDC

An implementation must protect the following assets:

- User identity and login sessions.
- Authorization codes pending token exchange.
- Access tokens and refresh tokens.
- Client credentials, private keys, and certificates.
- Consent, scopes, audiences, and delegation relationships.
- Data and operations at the resource server.
- Issuer metadata, endpoints, and token signing keys.

Key boundaries:

| Component | Security responsibility |
|---|---|
| User-Agent / browser | Renders authentication and consent pages and performs redirects; must not expose credentials to untrusted scripts or extensions |
| OAuth client / OIDC RP | Builds secure authorization requests, maintains transaction state, protects codes/tokens, and validates responses |
| Authorization server (AS) | Authenticates users/clients, validates requests, handles consent, issues codes/tokens, and supports revocation |
| OpenID Provider (OP) | Provides OIDC authentication and issues ID tokens |
| Resource server (RS) | Verifies access tokens, audiences, scopes, and policies before returning data or executing actions |
| Gateway / proxy | Enforces trust boundaries, protects headers, and prevents unintended token forwarding to upstreams |

Security must be enforced at every boundary. HTTPS does not fix a weak redirect URI; a valid JWT signature does not replace an audience check; PKCE does not replace issuer verification; consent does not replace API authorization.

## 2. Choose Authorization Code Flow with PKCE

For interactive user applications, the Authorization Code Flow is the default choice. The client receives an authorization code via redirect and exchanges it at the token endpoint. The code is short-lived, single-use, and does not directly grant API access.

PKCE per RFC 7636 binds the authorization request to the token request using a temporary secret verifier:

1. The client generates a cryptographically strong random `code_verifier` for each authorization transaction.
2. The client computes the `code_challenge`, typically using the `S256` method.
3. The client sends `code_challenge` and `code_challenge_method` in the authorization request.
4. The authorization server stores the challenge bound to the authorization code.
5. When exchanging the code, the client sends `code_verifier`.
6. The authorization server recomputes the challenge and issues tokens only if it matches.

~~~mermaid
sequenceDiagram
    participant C as OAuth/OIDC Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Generate code_verifier and S256 challenge
    C->>B: Authorization request + challenge + state
    B->>AS: Forward request
    AS->>B: Authenticate and obtain consent
    AS-->>B: Redirect to client with authorization code
    B-->>C: Code + state
    C->>C: Verify state
    C->>AS: Token request + code_verifier
    AS->>AS: Validate PKCE and code
    AS-->>C: Access token (and ID token if OIDC)
    C->>RS: API request with access token
    RS->>RS: Verify token and permissions
~~~

PKCE makes it difficult for an attacker to exchange a stolen authorization code without the verifier. Using PKCE for public clients is a critical protection requirement; confidential clients should also use it to mitigate code injection and interception risks.

## 3. Do Not Use Implicit Grant and Resource Owner Password Credentials

The Implicit Grant returns the access token directly in the user-agent authorization response. This passes the token through the front channel and increases exposure via browser history, URLs, scripts, referrers, or intermediaries. RFC 9700 recommends not using the implicit grant; applications should use the Authorization Code Flow with PKCE.

Resource Owner Password Credentials (ROPC), also known as the password grant, requires the client to collect the user's username and password directly. The client must then handle user credentials, weakening authentication boundaries and breaking compatibility with MFA, passkeys, federation, or step-up authentication. Do not use ROPC for new systems; migrate to the authorization code flow or a workload-appropriate grant.

Do not replace implicit with a custom variant that passes access tokens in URL fragments or query parameters. Tokens must be returned via the token endpoint over the back channel following a standardized flow.

## 4. Redirect URIs Must Be Registered and Exact-Matched

The redirect URI is the destination for the authorization response. If the authorization server accepts overly broad URIs, an attacker can abuse an open redirector, wildcard, or URI variation to steal the authorization code.

Principles:

- Register specific redirect URIs for each client.
- Perform exact matching against registered URIs per RFC 9700 rules.
- Do not use wildcard hosts/paths or overly broad patterns.
- Do not allow end users to supply arbitrary redirect URIs.
- Do not use a redirect endpoint that has an open redirect or can forward to external domains.
- Validate scheme, host, port, and path against registration; avoid encoding or normalization discrepancies between proxies and applications.
- Keep the redirect URI consistent between the authorization request and token request when required by the flow.

For native apps, follow RFC 8252 and use platform-appropriate redirect mechanisms such as claimed HTTPS URIs or loopback redirects. Do not assume a custom URI scheme is exclusive if another app can claim the same scheme. Regardless of the platform redirect mechanism, the authorization server must enforce registration rules and the client must match callbacks to the active transaction.

## 5. Protect `state`, `nonce`, and PKCE for Their Intended Purposes

Three values commonly appear in OIDC Authorization Code Flow, and they do not replace one another:

| Value | Purpose | Where it is verified |
|---|---|---|
| `state` | Binds the authorization response to the client-initiated transaction; helps prevent CSRF/callback injection | Client matches the response against the `state` stored for the transaction |
| `nonce` | Binds the ID token to the OIDC authentication request and prevents replay | Client matches the `nonce` claim inside the ID token |
| `code_verifier` / `code_challenge` | Binds the authorization code to the client that initiated the request | Authorization server verifies during code exchange |

Generate cryptographically strong random values, do not reuse them across transactions, and store them securely for the duration of the flow. Do not use a static `state` across all users. Do not put sensitive data directly in `state` unless it is protected and authenticated.

PKCE protects against code interception/injection; `state` remains useful for transaction management and callback verification. OIDC `nonce` protects authentication response binding; it does not replace `state` or PKCE.

## 6. Prevent Authorization Server Mix-Up

In systems with multiple authorization servers or issuers, a client can be tricked into sending a code to the wrong token endpoint or accepting a response from an unexpected issuer. This class of attacks is called authorization server mix-up.

Key countermeasures:

- Clients determine the expected issuer from trusted configuration or discovery metadata.
- Use issuer identification in the authorization response per RFC 9207 when supported and verify the `iss` value.
- Or use a distinct redirect URI per authorization server when appropriate.
- Only exchange the code at the token endpoint of the issuer that initiated the transaction.
- Never take the token endpoint from unverified response data or caller-supplied URLs.
- In multi-tenant/multi-issuer setups, map tenants/clients to a controlled issuer allow-list.

Do not rely solely on a code appearing valid. A code issued by issuer A must never be sent to the token endpoint of issuer B.

## 7. Use PAR and JAR to Protect Authorization Requests

An authorization request may contain redirect URI, scope, resource, state, nonce, and other parameters. If the request travels through the browser or is tampered with in transit, an attacker may alter parameters.

Two complementary mechanisms:

- **Pushed Authorization Requests (PAR, RFC 9126):** the client sends authorization parameters directly to the authorization server over the back channel; the server returns a short-lived `request_uri` for the browser to reference.
- **JWT-Secured Authorization Request (JAR, RFC 9101):** the client packages request parameters in a signed or profile-protected JWT so the authorization server can verify origin and integrity.

PAR reduces sensitive parameters passing through the front channel and enables the AS to enforce policy before user interaction. JAR protects the integrity of the authorization request. Both can be combined depending on provider support; neither replaces PKCE, redirect URI validation, or consent.

## 8. Protect Client Credentials

Confidential clients must authenticate at the token endpoint using their registered method. Do not treat `client_id` as a secret. Static client secrets must be stored in a secret manager, access-restricted, rotated, and monitored.

Stronger options depending on architecture:

- Private Key JWT: the client signs an assertion with its private key; the authorization server verifies it against the registered public key.
- Mutual TLS (mTLS, RFC 8705): the client proves certificate possession over TLS.
- Secret-based authentication only when aligned with protection capabilities and policy.

Public clients such as SPAs or native mobile apps cannot keep a shared `client_secret` confidential. Do not embed secrets into binaries, JavaScript bundles, or user-distributed configuration files. PKCE protects the authorization code; it does not turn a public client into a confidential client.

## 9. Protect the Token Endpoint

The token endpoint is where authorization codes, refresh tokens, or other grants are exchanged. It is sensitive because responses can contain access tokens and refresh tokens.

Required controls:

- Enforce HTTPS and verify TLS.
- Authenticate confidential clients per their registered method.
- Validate redirect URI and PKCE when exchanging authorization codes.
- Verify the code is unexpired, unused, and belongs to the requesting client.
- Bind refresh tokens to the appropriate client and grant.
- Restrict allowed grant types per client.
- Apply rate limiting and detect credential stuffing/token abuse.
- Return token responses with appropriate cache-control headers, typically `no-store`.
- Never log raw codes, tokens, client secrets, or assertions.

The token endpoint must reject grants or token types not permitted by the client registration. Do not infer permissions from client-supplied scope or audience parameters alone.

## 10. Restrict Access Token Audience and Resource

Access tokens should be issued for specific resource servers. If a token is accepted across multiple unrelated APIs, leaking a single token expands the blast radius.

Controls:

- Enforce audience/resource restrictions.
- Grant only the scopes needed by the target API.
- Use Resource Indicators per RFC 8707 when supported by the architecture.
- Do not forward a token meant for API A to API B.
- Resource servers verify `aud` and reject tokens intended for other resources.
- Downstream services use dedicated tokens or Token Exchange when a different audience is required.

Audience restriction limits token replay against other APIs. Scope restriction limits permitted actions within an API. Both must be verified at the resource server.

## 11. Protect Bearer Tokens and Consider Sender-Constrained Tokens

A bearer token can be used by any party that possesses it. Therefore:

- Transmit only over HTTPS.
- Never place tokens in URLs, query strings, or fragments.
- Never write tokens to logs, traces, analytics, crash reports, or telemetry.
- Never send tokens to arbitrary hosts or forward them across unsafe redirects.
- Keep tokens in memory or platform-appropriate secure storage.
- Use appropriately short lifetimes for access tokens.

For high replay risk, consider sender-constrained tokens:

- **mTLS-bound tokens:** bind the token to the client's certificate.
- **DPoP (RFC 9449):** bind the token to the client's key with a proof tied to the HTTP request.

Resource servers must enforce the corresponding binding. Do not treat a DPoP-bound token as a plain Bearer token and ignore the proof; do not assume merely enabling TLS client certificates automatically binds tokens unless the AS issues tokens under that profile.

## 12. Refresh Tokens: Rotation or Sender Constraints

Refresh tokens typically outlive access tokens and can mint new access tokens. If stolen, an attacker can maintain access after the original access token expires.

For public clients, RFC 9700 requires appropriate replay detection measures, typically:

- **Refresh token rotation:** on each use, the AS issues a new refresh token and invalidates the old one; if the old token is reused, the AS can detect reuse and revoke the token family/grant.
- **Sender-constrained refresh tokens:** bind the token to the client key/certificate so a copied token cannot easily be used from elsewhere.

Additionally:

- Bind refresh tokens to the original client and grant.
- Configure idle timeouts and absolute lifetimes based on risk.
- Restrict scopes/resources on newly issued tokens.
- Revoke the token family when reuse or compromise is detected.
- Store refresh tokens in OS-protected storage or a secret store.
- Never record refresh tokens in logs or URLs.

Do not implement rotation solely on the client. The authorization server must manage token family state and detect reuse consistently.

## 13. OIDC: Verify the ID Token and Do Not Confuse It with an Access Token

An ID token is an authentication assertion intended for the OIDC client (Relying Party). The client must verify at a minimum, per OIDC Core and issuer configuration:

- Valid signature using trusted keys and algorithms.
- `iss` matches the configured issuer.
- `aud` contains the RP's `client_id`.
- `azp` is verified when multiple audiences are present per OIDC rules.
- `exp` has not expired; `iat` is reasonable per policy.
- `nonce` matches the value sent by the client if the request included a `nonce`.
- Additional checks per flow/profile, such as `auth_time` when `max_age` was requested.

Do not merely decode the payload and trust its claims. Do not use an ID token as an access token to call APIs. Resource servers must validate access tokens against API audiences and token profiles.

OIDC asserts user identity and login context; OAuth access tokens authorize resource access. The two token types have different purposes and audiences.

## 14. Scope, Consent, and Least Privilege

Clients should only request scopes required for the user-initiated action. Overly broad scopes amplify the impact of token leakage or client compromise.

Principles:

- Partition permissions by action and resource.
- Do not request admin or wildcard scopes unless necessary.
- Display clear consent screens stating the client and requested data/permissions.
- Do not treat one-time consent as permanent permission if policy requires re-consent.
- Support revoking consent/grants when needed by users or administrators.
- Resource servers must still enforce object-level and tenant-level permissions rather than relying solely on scopes.

Consent is a user decision within a given context; the authorization server must still enforce policy, and the resource server must still enforce authorization.

## 15. Redirects, Browsers, and Cookie Sessions

Browser-based clients face risks such as XSS, CSRF, open redirects, and token leakage through storage. Required controls:

- Use Authorization Code Flow with PKCE.
- Exact-match redirect URIs.
- Avoid storing long-lived tokens where untrusted JavaScript can read them.
- Consider Backend for Frontend (BFF) to keep tokens server-side and use protected session cookies.
- When using cookies, set `Secure`, `HttpOnly`, and appropriate `SameSite` attributes; include CSRF protection for state-changing operations.
- Apply CSP, output encoding, dependency hygiene, and XSS prevention.
- Do not treat CORS as an authentication or authorization mechanism.

If an SPA holds access tokens, establish a clear threat model covering XSS, storage duration, and safeguards. A BFF keeps tokens away from JavaScript but introduces requirements to protect session cookies and prevent CSRF on the backend.

## 16. Native Mobile and Desktop Applications

Native apps are public clients and cannot protect a shared client secret. Per RFC 8252:

- Use an external user-agent/system browser for authorization.
- Use Authorization Code Flow with PKCE.
- Do not collect user passwords inside the app or an embedded WebView.
- Use registered native app redirect URIs.
- Protect tokens in OS-provided secure storage.
- Do not place tokens in clipboards, logs, notifications, or uncontrolled backups.
- Support logout, revocation, and lost-device handling.

Do not use an embedded user-agent for login when a system browser can be used; embedded browsers allow the app to observe user credentials or cookies. For desktop CLIs, the Device Authorization Grant can be suitable when an interactive browser is unavailable.

## 17. Client Credentials and Service-to-Service

The Client Credentials Grant fits workloads calling APIs under their own identity, without representing an end user. Use it for machine-to-machine calls, background jobs, or service accounts per policy.

Controls:

- Prefer `private_key_jwt` or mTLS where appropriate over static shared secrets.
- Issue minimal scopes and audiences.
- Rotate credentials and manage certificate/key lifecycles.
- Do not share one client credential across unrelated services.
- Resource servers must distinguish client/workload principals from user principals.
- Do not use Client Credentials to impersonate a delegated user context.
- When calling on behalf of a user, use supported delegation/token exchange flows per policy.

A Client Credentials token represents the client; it does not prove that a user logged in or approved an action.

## 18. Authorization Server and Signing Key Management

The authorization server is the trust anchor for tokens. Protect:

- Private signing keys in an HSM/KMS or appropriate key management system.
- Processes for key generation, access control, rotation, and revocation.
- Signing algorithms via an allow-list to prevent algorithm confusion.
- JWKS publishing only appropriate public keys.
- Metadata/discovery endpoints served over HTTPS.
- Never fetch `jku`/`x5u` or arbitrary key URLs from a token to verify that token.
- Rate limit login, consent, PAR, token, and revocation endpoints.
- Monitor changes to issuer config, redirect URIs, client credentials, and signing keys.

During key rotation, maintain an adequate overlap period so resource servers can refresh JWKS; on key compromise, have a procedure to purge caches and invalidate affected tokens within system capabilities.

## 19. Resource Servers Must Enforce Authorization Independently

A resource server must never assume a valid token means a request is authorized. For JWTs, check signature, `iss`, `aud`, `exp`, `nbf`, token profile, and scopes. For opaque tokens, use introspection or a trusted validation mechanism.

After token validation, check:

- Whether the principal is a user, client, or actor.
- Whether scopes are sufficient for the endpoint/action.
- Whether the resource belongs to an authorized tenant or owner.
- Whether sensitive fields may be read or updated.
- Whether contextual or relationship policies are satisfied.

If the token is invalid, typically return `401`. If the token is valid but lacks permissions, typically return `403`; `404` may be used consistently per policy to avoid disclosing resource existence.

## 20. Logout, Revocation, and Session Management

Local logout, OP logout, and token revocation have distinct scopes:

- Local logout clears state and credentials at the client.
- OIDC RP-Initiated Logout asks the OP to terminate the SSO session per supported endpoints and policies.
- OAuth Token Revocation per RFC 7009 asks the AS to revoke tokens/grants.
- Resource servers may require introspection, denylists, or short access token TTLs to reflect revocation.

Do not assume deleting a token from a device revokes stolen copies. Self-contained JWTs may remain accepted until `exp` unless resource servers check revocation state. Refresh tokens require rotation/sender constraints and remote revocation when a device is lost.

## 21. Legacy: Deprecating Weak Flows and Configurations

When upgrading legacy systems, prioritize replacing:

| Legacy config/flow | Migration path |
|---|---|
| Implicit grant | Authorization Code + PKCE |
| ROPC/password grant | OIDC Authorization Code or appropriate workload grant |
| Public client with embedded `client_secret` | Public client + PKCE; do not pretend a static secret is confidential |
| Wildcard/open redirect URI | Specifically registered URIs with exact matching |
| Token in URL | Authorization header or standard response handling |
| Access token shared across multiple APIs | Audience/resource restriction |
| Refresh token without replay detection | Rotation or sender constraint |
| Using ID token to call APIs | Access token with correct audience |
| Trusting role/tenant from client headers | Principal and attributes from trusted sources |
| JWKS URL read from token header | Preconfigured issuer and trusted JWKS URI |

Do not change flows while ignoring client capabilities, redirect URIs, and token semantics. Migrate in client cohorts, monitor compatibility errors, and disable legacy flows once clients have transitioned.

## 22. Attacks to Include in the Threat Model

| Attack | Risk condition | Primary mitigation |
|---|---|---|
| Authorization code interception | Code leaks via redirect or another app | PKCE, strict redirect URI, short-lived single-use codes |
| Code injection | Attacker injects a code into the callback | PKCE and state/transaction binding |
| CSRF/login CSRF | Callback not bound to client-initiated request | `state`, PKCE, and transaction validation |
| Mix-up | Client confuses issuer/token endpoint | Issuer identification or separate redirects |
| Open redirect | Redirect URI forwards to attacker domain | Exact redirect matching, eliminate open redirectors |
| Token replay | Bearer token is copied | TLS, audience restriction, short TTL, DPoP/mTLS |
| Refresh token replay | Old refresh token is reused | Rotation or sender constraint |
| Consent phishing | User tricked into granting broad permissions | Clear client/scope display, least privilege, revocation |
| SSRF via `jku`/`x5u` | Token controls key fetch URL | Never trust URLs from tokens; JWKS from trusted issuer |
| Client impersonation | Secret/public client spoofed | Proper client authentication, key protection |
| BOLA/BFLA | Valid token but API lacks object/function checks | Authorization at resource server |

The threat model must also cover misconfigurations, log leakage, dependency compromise, and key operations—not just protocol flaws.

## 23. Logging, Monitoring, and Incident Response

Monitor the following signals:

- Spikes in authorization errors, token errors, and PKCE failures.
- Redirect URI or issuer mismatches.
- Refresh token reuse.
- Unusual bursts of token requests from the same client.
- Unknown `kid` or abnormal JWKS refreshes.
- Scope or audience requests exceeding baseline.
- New consents for sensitive permissions.
- Tokens used from anomalous devices, locations, or workloads.

Logs should record request ID, client reference, issuer alias, audience, normalized scopes, decision, and reason code. Do not log authorization codes, access tokens, refresh tokens, client secrets, private keys, or full ID tokens. Subject and IP data must follow data protection policies.

When credentials or signing keys are compromised, execute an incident playbook: disable the client/key, revoke grants/token families, purge JWKS caches as needed, force re-authentication, review audit logs, assess accessed APIs, and notify per incident procedures.

## 24. OAuth/OIDC Security Best Current Practice Checklist

Before releasing a system, verify:

- [ ] Authorization Code Flow with PKCE is used for appropriate interactive clients.
- [ ] Implicit grant and ROPC are not used in new systems.
- [ ] Redirect URIs are registered and exact-matched; no open redirectors exist.
- [ ] `state`, `nonce`, and PKCE are randomly generated, stored per transaction, and verified for their intended purposes.
- [ ] Clients verify issuer/authorization server; mix-up is prevented via `iss` responses or distinct redirect URIs.
- [ ] PAR/JAR are considered for authorization requests needing high protection.
- [ ] Public clients do not embed `client_secret`; confidential clients protect credentials and authenticate at the token endpoint.
- [ ] Token endpoint verifies code, client, redirect URI, PKCE, grant, and expiration.
- [ ] Access tokens are restricted by audience/resource and scope.
- [ ] Bearer tokens travel only over HTTPS and never appear in URLs or logs.
- [ ] DPoP/mTLS are applied when replay protection is needed and fully enforced by the RS.
- [ ] Refresh tokens use appropriate rotation or sender constraints, detect reuse, and support revocation.
- [ ] OIDC clients verify signature, `iss`, `aud`, `azp`, `exp`, `iat`, and `nonce` where applicable.
- [ ] ID tokens are never used in place of access tokens.
- [ ] Consent screens clearly state the client and permissions; scopes follow least privilege.
- [ ] Resource servers enforce token validation and authorization across actions, objects, tenants, and fields.
- [ ] Logout, OP logout, revocation, and remote session management have clear semantics.
- [ ] Signing keys, JWKS, metadata, and rotation are securely managed.
- [ ] Logs/traces redact tokens and secrets; monitoring and incident response are in place.
- [ ] Negative tests cover redirect mismatch, state/nonce mismatch, PKCE failure, mix-up, replay, wrong audience/scope, and refresh token reuse.

## 25. Reference Standards

- **RFC 9700:** Best Current Practice for OAuth 2.0 Security.
- **RFC 6749:** The OAuth 2.0 Authorization Framework.
- **RFC 7636:** Proof Key for Code Exchange by OAuth Public Clients (PKCE).
- **RFC 8252:** OAuth 2.0 for Native Apps.
- **RFC 9207:** OAuth 2.0 Authorization Server Issuer Identification.
- **RFC 9126:** OAuth 2.0 Pushed Authorization Requests.
- **RFC 9101:** The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR).
- **RFC 8707:** Resource Indicators for OAuth 2.0.
- **RFC 8705:** OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens.
- **RFC 9449:** OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **RFC 7009:** OAuth 2.0 Token Revocation.
- **RFC 7662:** OAuth 2.0 Token Introspection.
- **OpenID Connect Core 1.0:** Authentication, ID Token, and RP validation.

When applying standards, read the exact profile and version supported jointly by the authorization server, client, and resource server. Never treat a vendor-specific parameter or behavior as a universal OAuth/OIDC rule.

## 26. Key Takeaways

- RFC 9700 is the modern BCP baseline for securing OAuth 2.0.
- Authorization Code Flow with PKCE is the primary choice for interactive clients; avoid implicit grant and ROPC.
- Redirect URIs must be specifically registered and exact-matched.
- `state`, `nonce`, and PKCE serve distinct purposes; verify each against the right transaction.
- Clients must verify the issuer to prevent authorization server mix-up.
- Public clients cannot hold client secrets; confidential clients require client authentication and credential management.
- Access tokens must restrict audience/resource and scope; resource servers always enforce authorization independently.
- Refresh tokens need rotation or sender constraints, replay detection, and revocation support.
- ID tokens are for OIDC clients; access tokens are for resource servers.
- HTTPS, secure storage, log redaction, key management, and monitoring are mandatory layers of defense.
- Logout, OP logout, and token revocation are distinct operations.
- BCP controls must be applied consistently across the client, authorization server, OpenID Provider, and resource server.

OAuth/OIDC is secure when every component trusts data only from verified sources, each token carries only the permissions needed, and every redirect, code, token, session, and authorization decision is bound to the right client, issuer, user, and resource. RFC 9700 provides the baseline for designing and reviewing those bindings across both new and legacy systems.
