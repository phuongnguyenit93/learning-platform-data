# OAuth Threat — Threat Modeling and Securing OAuth 2.0 Flows

## 1. What Is an OAuth Threat?

**OAuth threats** are threats targeting the issuance, exchange, use, and revocation of access permissions under OAuth 2.0. OAuth allows a client to receive bounded access to protected resources through an authorization server without knowing the user's password at the resource server. Because this flow spans multiple parties and often involves browser redirects, authorization codes, tokens, and different communication channels, a flaw at one trust boundary can leak tokens or grant access to the wrong party.

Example: a user grants a third-party calendar app permission to read their work calendar. The app redirects the user to the authorization server, the user signs in and approves scopes, and the client receives an authorization code and exchanges it for an access token. If the redirect URI is loosely validated, an attacker can intercept the code. If the client does not bind the code to the initiated transaction via PKCE, an intercepted code can be exchanged for a token. If the resource server fails to check audience and scope, the token may be misused on an unintended API or resource.

In the **OAuth** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this content connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners must model trust boundaries among the resource owner, client, authorization server, and resource server; recognize phishing, replay, redirect abuse, token theft, and privilege abuse; and design secure authorization flows.

**OAuth 2.0 is an authorization framework, not by itself a user identity authentication protocol.** If an application needs sign-in and user authentication claims, OpenID Connect (OIDC) on top of OAuth 2.0 is commonly used. Never treat an arbitrary OAuth access token as proof of login or decode a token yourself to infer identity.

## 2. Roles and Assets to Protect

OAuth has four primary roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Entity capable of granting access to resources. | User who owns a work calendar. |
| **Client** | Application requesting permissions and using tokens to call APIs. | Third-party calendar app. |
| **Authorization Server (AS)** | Authenticates the resource owner, collects consent, and issues authorization codes/tokens. | Organization's OAuth service. |
| **Resource Server (RS)** | Protects APIs/resources and validates access tokens. | Calendar API. |

Sensitive assets include:

- User credentials and login sessions at the authorization server.
- Authorization codes, access tokens, refresh tokens, and client credentials.
- Redirect URIs, client IDs, client authentication methods, and issuer metadata.
- Scopes, audiences, consent, tenants, and links between principals and resources.
- PKCE code verifier/challenge, state, OIDC nonce, and transaction-binding data.
- Token signing keys, JWKS, DPoP keys, or mTLS certificates.

### Trust Boundaries

~~~mermaid
flowchart LR
    U["Resource owner"]
    C["Client application"]
    AS["Authorization server"]
    RS["Resource server / API"]
    B["Browser / user agent"]
    U <--> B
    B <--> AS
    B <--> C
    C <-->|"Code + token endpoint"| AS
    C -->|"Access token"| RS
    RS -->|"Protected resource"| U
    X["Attacker<br/>phishing, redirect, malware,<br/>network/token theft"]
    X -.-> B
    X -.-> C
    X -.-> AS
    X -.-> RS
~~~

The browser and client are generally not absolute trust boundaries. The authorization server must verify transactions and clients; the resource server must independently validate tokens and permissions; the client must protect tokens; users must be shown the exact application and permissions they are approving.

## 3. Distinguishing Authorization, Authentication, and OIDC

| Concept | Question Answered | Common Evidence |
| --- | --- | --- |
| **Authentication** | Who is the user/principal? | Password, passkey, MFA, certificate, IdP session. |
| **Authorization** | What may the principal/client do on which resources? | Scopes, roles, policies, consent, and access tokens. |
| **OAuth 2.0** | How is a client granted access to resources? | Authorization code, access token, refresh token. |
| **OpenID Connect** | How was the user authenticated to the RP? | ID token and verified OIDC claims. |

Access tokens are issued for resource servers or defined resources/audiences. ID tokens are issued in OIDC for clients to verify login events. A token can be a JWT or an opaque string; **never guess a token's purpose solely from its format**.

If an application uses OAuth to call APIs and simultaneously needs to sign users in, use OIDC with validation of issuer, audience, signature, expiry, nonce, and required claims. Never use the UserInfo endpoint or an access token with the wrong audience as a substitute for validating the ID token.

## 4. Authorization Code Flow and Potential Attack Points

For modern web/native applications, Authorization Code Flow is the foundational choice. PKCE binds the code to the client that initiated the transaction:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    U->>C: Start connection
    C->>C: Generate state, code_verifier, code_challenge
    C-->>U: Open authorization request
    U->>AS: Client ID, redirect URI, scope, state, challenge
    AS->>U: Authenticate / consent
    U->>AS: Complete per policy
    AS-->>C: Redirect with authorization code + state
    C->>C: Match state
    C->>AS: Exchange code + code_verifier
    AS->>AS: Validate code, client, redirect URI, PKCE
    AS-->>C: Access token (and refresh token if issued)
    C->>RS: API request + access token
    RS->>RS: Validate token and authorization
    RS-->>C: Protected resource
~~~

Values have distinct roles:

- **state:** binds the authorization response to the client-initiated login/authorization transaction; helps prevent CSRF and response injection.
- **code_verifier/code_challenge (PKCE):** proves the party exchanging the authorization code holds the verifier generated at initiation.
- **nonce (OIDC):** binds the ID token to the OIDC authentication request; does not replace state or PKCE.
- **redirect_uri:** registered callback address matched under exact matching policy.

Never reuse the same value across transactions. State, nonce, and verifier require high entropy, must be stored bound to the transaction, and consumed exactly once.

## 5. Redirect URI Manipulation and Open Redirects

A critical flaw occurs when the authorization server accepts overly broad redirect URIs, such as prefix matching or permitting any URL under an inadequately controlled domain.

Scenario:

1. A legitimate client registers an HTTPS callback on the application host.
2. The authorization server also accepts similar URLs or an open redirect on that domain.
3. An attacker crafts a request with a redirect URI pointing to a forwarding endpoint they control.
4. The user authenticates and the authorization code is sent to the attacker.
5. Without PKCE or other bindings, the attacker can exchange the code for a token.

Measures:

- Register and match redirect URIs **strictly/exactly** per client configuration; never use wildcards or loose prefix checks.
- Prevent redirect URIs from containing open redirects or parameters redirecting to arbitrary domains.
- For native apps, use redirect URI patterns suited to native app guidance; prefer claimed HTTPS redirects when supported by the platform, or loopback/private-use schemes per allowed profile.
- Never place access tokens in fragments or query strings of redirect URIs.
- Use PKCE S256 to reduce impact when an authorization code is intercepted.
- Test encoded URLs, dots, userinfo, ports, lookalike subdomains, and normalization edge cases.

An open redirect on the client itself is equally dangerous: even if the authorization server matches a valid callback, the callback could forward the code to an attacker URL. Never let callbacks accept arbitrary redirect parameters; if an internal destination is needed, use an allowlist and transaction state.

## 6. CSRF, Login CSRF, and Response Injection

An attacker can cause a victim's browser to send or receive an authorization response that does not belong to a transaction initiated by the victim. Consequences include signing the victim into the attacker's account, approving unintended permissions, or linking the wrong account.

**Login CSRF** occurs when the client fails to bind callbacks to the initial transaction. An attacker starts a flow with their own account, captures the response, and tricks the victim into completing that callback. The victim believes they are using their own account while actually operating on data in the attacker's account.

Controls:

- Generate a random `state`, bind it to the browser session/transaction, and verify it exactly at callback.
- Consume `state` once; reject missing, wrong, expired, or already-used state.
- Use PKCE; do not rely solely on state to protect authorization codes.
- In OIDC, verify the `nonce` in the ID token against the transaction's nonce.
- Bind callbacks to the client, issuer, redirect URI, and initiated transaction.
- Protect transaction cookies and callback endpoints per the application's CSRF policy.

**State does not replace PKCE.** State identifies whether a response matches the client's transaction; PKCE protects the code exchange. A secure implementation typically requires both when applicable.

## 7. Authorization Code Interception, Injection, and Replay

An authorization code is a short-lived, single-use credential exchanged for tokens. Nevertheless, if a code leaks via redirects, logs, browser history, proxies, or app links, an attacker can try to use it.

Risks:

- **Interception:** attacker steals the code from callbacks or redirect channels.
- **Injection:** client receives a code not belonging to the transaction it initiated.
- **Replay:** an already-used code is resubmitted or used concurrently in two places.
- **Code substitution:** a valid code from another client/issuer/transaction is injected into a callback.

Measures:

- PKCE S256 for public clients and broad use across Authorization Code Flow.
- Authorization codes must bind to the registered client, redirect URI, and PKCE challenge.
- Codes must be short-lived and exchangeable successfully only once.
- Token endpoint must verify client authentication for confidential clients.
- Callbacks must verify state, issuer, and matching transaction before exchanging the code.
- Never log authorization codes or tokens; redact at reverse proxies/APMs.
- With multiple authorization servers, use issuer identification and transaction binding to prevent mix-up.

Do not use the implicit flow to return access tokens directly in browser redirects. Authorization Code + PKCE reduces token exposure in the front channel and is the appropriate model for modern clients.

## 8. PKCE Downgrade and Misimplementation

PKCE uses a random `code_verifier` and sends the corresponding `code_challenge` in the authorization request. When exchanging the code, the client sends the verifier; the authorization server recomputes the challenge and compares.

With the S256 method:

~~~text
code_verifier  = BASE64URL(random_bytes)
code_challenge = BASE64URL(SHA256(code_verifier))
code_challenge_method = S256
~~~

Common mistakes:

- Letting clients omit PKCE when it should be required.
- Accepting weak/unsuitable methods or silently falling back when the verifier is wrong.
- Failing to bind the challenge to the authorization code.
- Using fixed, short, or cross-transaction reused verifiers.
- Storing verifiers in readable locations or sending them through redirects.
- Checking PKCE client-side while the server fails to verify it at the token endpoint.

The authorization server must store the challenge per code and verify the verifier at the token endpoint. If a client started with PKCE, never allow skipping the check simply because the exchange request omits the verifier. Public clients require PKCE; confidential clients should also use PKCE for additional code protection.

## 9. Authorization Server Mix-Up and Issuer Confusion

A client may work with multiple authorization servers/issuers. If a response from issuer A is mistaken for a response from issuer B, the client may send the code to the wrong token endpoint or trust tokens from the wrong trust domain.

Mix-up scenario:

1. Client initiates a transaction with one of several issuers.
2. Attacker manipulates the flow so a callback from another issuer appears in the same flow.
3. Client fails to clearly identify the response's issuer.
4. Client sends the code to the wrong token endpoint or applies the wrong trust configuration.

Measures:

- Bind the chosen issuer to each authorization transaction.
- Use issuer identification in authorization responses per profile/protocol capability and validate strictly.
- With OIDC, check that the `iss` claim in the ID token equals the expected issuer; never read issuer from untrusted token data to look up keys dynamically.
- Bind authorization endpoint, token endpoint, JWKS URI, and metadata to trusted sources.
- Use separate client IDs and redirect URIs per issuer when architecture requires.
- Never share an ambiguous callback across multiple issuers without a safe mechanism to distinguish transactions.

## 10. Token Leakage and Token Exfiltration

Access tokens and refresh tokens are typically bearer credentials. If an attacker obtains a token, they can use it within the scope/audience/lifetime accepted by the resource server.

Common leakage sources:

- URLs, query strings, fragments, or browser history.
- Access logs, reverse proxies, APMs, tracing, exceptions, and analytics.
- Local storage or client config files read via XSS/malware.
- Repositories, CI/CD logs, build artifacts, or backups.
- Referrer headers when a page with a token in its URL navigates to another domain.
- Debug output, screenshots, or support tickets.

Controls:

- Never pass access tokens in URLs; use the Authorization header over TLS.
- Redact tokens, authorization codes, refresh tokens, and cookies in logs/APMs.
- Protect tokens on the client; for web apps consider a Backend for Frontend (BFF) keeping tokens on the server and using secure session cookies.
- Restrict scope/audience, lifetime, and refresh capability.
- Never share tokens across dev/staging/production environments.
- Use CSP, output encoding, and script controls to reduce XSS risk.
- Maintain capability to revoke tokens, refresh-token families, or related sessions upon exposure.

**TLS protects tokens in transit, not against exposure at endpoints.** If the browser, client machine, logs, or backend is compromised, TLS cannot keep tokens secret at that point.

## 11. Access Token Confusion and Audience Restriction

A resource server must not accept a token simply because its signature is valid or it has JWT structure. It must verify the token was issued for the **exact resource server** and carries appropriate permissions.

Flaws:

- A token intended for API A is accepted at API B.
- An OIDC ID token is used as an access token.
- Tokens from another issuer are trusted because they appear validly signed under the same algorithm.
- Overly broad scopes or resource server fails to check scopes.
- A token for tenant A is used to access tenant B data.
- A JWT with an unclear or missing audience is still accepted by the server.

Measures:

- Validate issuer, audience/resource, expiry, not-before, and signature against a configured algorithm allowlist.
- Check scopes/permissions at the resource server and enforce resource/action authorization.
- Bind the principal to tenant/resource; never rely solely on client-supplied claims.
- Distinguish ID tokens, access tokens, and internal tokens by type/issuer/audience.
- For JWTs, check claims/types per the agreed token profile; never accept tokens merely because they parse.
- For opaque tokens, use introspection or a defined verification mechanism.

### JWT Validation Pitfalls

Never take the algorithm from the JWT header to decide verification policy. Verifiers must:

- Allowlist algorithms matched to the issuer and key type.
- Fetch keys only from trusted configured/safely discovered JWKS URIs.
- Treat `kid` as a selector within the trusted key set; never use it to access arbitrary files, URLs, or queries.
- Never trust `jku`/`x5u` self-declared by an unverified token to download keys.
- Validate issuer, audience, timestamps, and token type per profile.
- Handle JWKS rotation with caching, bounded refreshes, and limits when the issuer is unavailable.

## 12. Refresh Token Theft, Rotation, and Reuse Detection

Refresh tokens can outlive access tokens and enable clients to obtain new tokens. If stolen, an attacker can maintain access after the initial access token expires.

Measures:

- Issue refresh tokens only when allowed by client/flow/policy.
- Protect refresh tokens in secure storage; never put them in URLs or logs.
- Use refresh token rotation: on every successful refresh, the old token is invalidated and a new token is issued.
- Detect reuse of already-rotated old tokens; revoke the token family or related grant per policy.
- Bind tokens to client, scope, resource, and consent.
- Enforce absolute lifetimes, idle lifetimes, and revocation mechanisms.
- For public clients, enforce rotation or sender-constrained refresh tokens per security requirements.

When two concurrent refresh requests use the same refresh token, the system can trigger false reuse detection due to a race condition. Clients should serialize refresh operations; authorization servers need clear concurrency handling policies without inadvertently letting old tokens live indefinitely.

## 13. Client Impersonation and Client Authentication

Client IDs are generally public identifiers, **not secrets**. Confidential clients must authenticate at the token endpoint using an appropriate method, such as a protected client secret, `private_key_jwt`, or mTLS. Public clients like SPAs or native apps cannot reliably hold static client secrets.

Risks:

- Client secret committed to repositories or bundled into JavaScript/mobile apps.
- Attackers impersonating confidential clients because the server skips client authentication checks.
- Multiple apps sharing a single client secret, preventing incident isolation.
- Unauthorized changes to redirect URIs and client registrations.

Measures:

- Classify public/confidential clients accurately by secret-keeping capability.
- Never embed client secrets in SPAs or user-distributed binaries.
- Use strong client authentication for confidential clients per authorization server capabilities.
- Separate client registrations by app, environment, and trust boundary.
- Rotate client secrets/certificates and revoke compromised client credentials.
- Protect administrative rights over client registrations, redirect URIs, scopes, and consent.

Native apps should use an external user-agent (system browser) for authorization, PKCE, and appropriately registered redirect URIs; never embed user passwords or rely on custom embedded webviews to collect credentials.

## 14. Consent Phishing and Scope Abuse

An application may be a legitimate client yet request overly broad permissions or present misleading consent. Users might grant read access to emails, contacts, or files for an app that does not need them.

Measures at the authorization server:

- Clearly display verified client name, publisher, and specific scopes.
- Distinguish read, write, admin, and offline/refresh permissions.
- Avoid bundling many sensitive permissions under one vague description.
- Restrict scopes per client registration and policy; apply incremental authorization where suitable.
- Support users in viewing and revoking granted grants/consents.
- Warn or require administrative approval for high-risk scopes.

Measures at the client:

- Request only scopes necessary for the current feature.
- Never misrepresent why permissions are needed.
- Protect callback screens and never silently expand scopes.
- Handle access denied/consent denied clearly; avoid repeated pressuring prompts.

Consent is not proof that a client is safe. Users can be tricked into approving a malicious application; therefore, client registration processes, publisher verification, and behavior monitoring also matter.

## 15. Device Authorization Grant and Phishing

The Device Authorization Grant (device flow) is designed for input-constrained devices, such as TVs or devices without a full browser. The device displays a code and verification address; the user uses another device to sign in and approve.

A distinct risk is **device code phishing**: an attacker initiates a device flow on their own device and persuades a victim to enter the user code on the legitimate page. If the victim authenticates and approves, the attacker receives tokens for their device.

Measures:

- Clearly display the requesting device/application on the verification page.
- Require the user to verify the device and scopes before approving.
- Short-lived, sufficiently unpredictable user codes, attempt limits, and rate limits.
- Clear device code lifetimes, polling intervals, and rejection rules.
- Never approve solely because the user is already signed in; require explicit consent for the exact transaction.
- Monitor user-code phishing campaigns and anomalous polling behavior.

Users should never enter device codes received from strangers or unexpected prompts. Authorization servers must design verification pages to clarify who is requesting permissions and which device will receive tokens.

## 16. Grants and Flows to Avoid or Restrict

| Flow/Grant | Risk | Action |
| --- | --- | --- |
| **Implicit grant** | Access token traverses the front channel, easily leaked via browser/redirects, and lacks code-exchange protection. | Use Authorization Code + PKCE for modern applications. |
| **Resource Owner Password Credentials (password grant)** | Client directly receives user password, breaking credential separation and incompatible with modern MFA/passkeys/federation. | Do not use for new systems; migrate to redirect-based authorization. |
| **Authorization Code without PKCE** | Intercepted codes may be exchanged if client binding is lacking. | Mandate PKCE for public clients and apply broadly. |
| **Client secret in SPA/native app** | Secrets can be extracted from code/binaries. | Treat as public client; use PKCE and suitable controls. |
| **Wildcard redirect URI** | Can route codes/tokens to attacker callbacks. | Exact redirect URI matching. |
| **Tokens in URLs** | Leaked via history, logs, Referer, and telemetry. | Pass tokens in headers/protected channels. |

Do not add legacy flows simply because an old SDK or example still supports them. Evaluate against current OAuth security guidance and authorization server/client capabilities.

## 17. Protecting Tokens with Sender-Constrained Mechanisms

Bearer tokens allow whoever holds the token to use it. **Sender-constrained tokens** add proof that the request was sent by the party possessing an associated key or certificate.

### DPoP

Demonstrating Proof of Possession (DPoP) lets a client create a signed proof JWT using a private key per request. The resource server/token endpoint validates the proof per specification, including public key, HTTP method, URI, timestamp, proof identifier, and appropriate token binding.

DPoP reduces the risk of simply copying a token and replaying it from elsewhere. However, if an attacker steals the private key as well or controls the client runtime, the benefit drops significantly. DPoP does not replace TLS, audience, scope, expiry, or authorization.

### mTLS-Bound Access Tokens

An access token can be bound to a client certificate. The resource server verifies the certificate on the TLS connection and checks that the token was issued for that matching certificate. This mechanism fits certain service-to-service and workload systems.

Private keys/certificates must be protected, rotated, and revoked. If TLS terminates at a proxy, a clear trust boundary between proxy and backend is required; never trust client-supplied certificate headers.

## 18. PAR, JAR, and Reducing the Authorization Request Surface

Authorization requests can contain sensitive parameters: client, redirect URI, scope, state, nonce, PKCE challenge, and assurance requirements. If these parameters travel in long browser URLs, they can appear in logs or be tampered with if not properly bound.

- **Pushed Authorization Requests (PAR):** the client sends authorization parameters directly to the authorization server over an authenticated back-channel, receives a short-lived request URI, and places only that URI in the front-channel.
- **JWT-Secured Authorization Request (JAR):** wraps request parameters inside a signed (and optionally profile-encrypted) JWT to protect integrity/origin.
- **Rich Authorization Requests (RAR):** expresses fine-grained business-context access permissions instead of relying solely on coarse scopes.

These mechanisms strengthen request binding and reduce parameter exposure, yet do not solve every threat alone. Client validation, redirect URI checks, state/PKCE, token validation, and consent remain essential; request URIs/JARs also need lifetimes, replay protection, and proper key management.

## 19. Rate Limiting, Abuse Detection, and Operations

Authorization servers and resource servers are targets for enumeration, brute force, consent abuse, token replay, and denial of service.

Measures:

- Rate limit authorization requests, token endpoints, device polling, introspection, and revocation endpoints by client, account, source, and behavior.
- Limit attempts for credentials, user codes, consent, or MFA; avoid account lockout mechanisms easily abused by attackers for DoS.
- Monitor anomalous client ID/redirect URI patterns, spikes in authorization code failures, or token exchange failures.
- Detect tokens used from implausible multiple sources/contexts, treating IP/UA as risk signals rather than absolute proof.
- Provide grant/token revocation endpoints and client credential revocation workflows.
- Monitor key rotation, JWKS refreshes, client secret/certificate expirations, and redirect URI configurations.
- Never write credentials, codes, access tokens, refresh tokens, or raw cookies to logs.

### Recommended Audit Events

| Event | Useful Metadata |
| --- | --- |
| Authorization request | Client ID, issuer, redirect URI ID, scope, state outcome, request ID. |
| Consent | Internal user/principal, client, approved/denied scopes, timestamp. |
| Code exchange | Client ID, key ID if any, outcome, PKCE validation result; omit code/verifier. |
| Token issuance | Token ID/reference if any, subject/client, audience, scope, expiry; omit token. |
| Refresh reuse | Client, token family reference, timestamp, minimized source. |
| Revocation | Actor, client/grant/token reference, reason, and commit timestamp. |
| Validation failure | Error code, issuer/client, request ID, and minimal metadata. |

## 20. Pseudocode: Securely Validating Callbacks and Tokens

The following code illustrates OIDC/OAuth client logic conceptually; it does not replace a tested protocol library:

~~~text
handleAuthorizationCallback(callback, browserSession):
    tx = loadPendingAuthorizationTransaction(browserSession)
    require tx exists and not expired
    require callback.state exists
    require constantTimeEqual(callback.state, tx.state)
    require callback.issuer matches tx.expectedIssuer

    if callback contains authorizationError:
        consumeTransactionAtomically(tx)
        return handleDeniedOrFailedAuthorization()

    require callback.code exists
    require consumeTransactionAtomically(tx)

    tokenResponse = tokenEndpoint.exchange(
        code = callback.code,
        redirectUri = tx.exactRedirectUri,
        codeVerifier = tx.codeVerifier,
        clientAuthentication = configuredClientAuthentication()
    )

    accessToken = tokenResponse.accessToken
    if thisIsOidcLogin:
        verifyIdToken(
            signature = trustedIssuerKeysOnly,
            issuer = tx.expectedIssuer,
            audience = tx.clientId,
            expiry = trustedClock,
            nonce = tx.nonce
        )

    storeTokensSecurelyAccordingToClientArchitecture()
    createLocalSessionOnlyAfterRequiredValidation()
    return success()
~~~

At the resource server, the flow differs:

~~~text
authorizeApiRequest(request):
    token = extractBearerTokenFromAuthorizationHeader(request)
    if token is missing:
        return unauthorized()

    claims = verifyTokenUsingConfiguredIssuerAndKeys(token)
    require claims.issuer == expectedIssuer
    require expectedResourceIn(claims.audience)
    require claims.notExpired and claims.notBeforeSatisfied
    require allowedTokenTypeAndAlgorithm(claims.header, claims)
    require requiredScopesPresent(claims, request.action)
    require tenantAndResourcePolicyAllows(claims.subject, request.resource)
    return executeAuthorizedRequest()
~~~

Do not use pseudocode to write your own JWT parser, signature verifier, PKCE, or OIDC handler. Use standard libraries, explicit issuer/client/redirect URI configurations, and test negative cases. Token storage must suit the client type; never assume `localStorage` is safe for bearer tokens.

## 21. Practical Scenario: Authorization Code Redirected Externally

A reporting app requests scope **reports:read**. The authorization server permits prefix-based redirect URIs on the app host. On that same domain exists an open redirect endpoint for users accepting a `next` parameter. An attacker crafts an authorization request pointing the callback through this endpoint with `next` directed to their server.

### Chain of Events

| Step | Event | Control Point |
| --- | --- | --- |
| 1 | Attacker crafts authorization request with near-valid redirect URI. | Exact redirect URI matching. |
| 2 | User signs in and approves scopes. | Consent clearly displays client and permissions. |
| 3 | Authorization server forwards code to valid callback containing an open redirect. | Eliminate open redirects; disallow arbitrary callback forwarding. |
| 4 | Endpoint forwards code to attacker. | PKCE S256 binds code to client's verifier. |
| 5 | Attacker attempts to exchange code for token. | One-time code, client/redirect binding, PKCE, and client authentication. |

### Remediation

- Register exact callbacks; never use wildcards or prefix matching.
- Remove open redirects or restrict targets using an internal allowlist.
- Mandate PKCE S256 and bind codes to the exact client.
- Keep codes/tokens out of logs, Referer headers, and telemetry.
- Monitor anomalous callbacks and failed code exchanges.

**One control layer does not replace another.** Exact redirect URIs reduce sending codes to the wrong place; PKCE reduces damage if a code is intercepted; state binds callbacks to transactions; one-time codes limit replay.

## 22. Secure OAuth Design Checklist

- [ ] Distinguish OAuth authorization from OIDC authentication; never use access tokens as ID tokens.
- [ ] Use Authorization Code Flow with PKCE S256 for public clients; apply PKCE broadly.
- [ ] Exact-match redirect URIs; no wildcards or open redirects.
- [ ] Random state, bound to transaction, verified and consumed once.
- [ ] OIDC nonce validated in ID token; do not confuse with state or PKCE.
- [ ] Authorization code short-lived, one-time, bound to client, redirect URI, and PKCE.
- [ ] No implicit grant or password grant for new applications.
- [ ] Public clients contain no client secrets; confidential clients use suitable client authentication.
- [ ] Bind issuer/authorization server to transactions to prevent mix-up.
- [ ] Resource server verifies issuer, audience, signature, expiry, token type, and scope.
- [ ] Never accept tokens from URLs; redact codes/tokens/cookies in logs and telemetry.
- [ ] Refresh tokens have rotation/reuse detection or sender constraints per policy.
- [ ] Support grant/token/client credential revocation and consent lifecycle controls.
- [ ] Display client, publisher, and scopes clearly to reduce consent phishing.
- [ ] Device flow enforces user code TTL, rate limits, and clear device/permission confirmation.
- [ ] Consider DPoP/mTLS-bound tokens for high-risk APIs.
- [ ] Use PAR/JAR/RAR when stronger authorization request binding is needed.
- [ ] Maintain rate limits, audits, incident response, and negative test cases.

## 23. Self-Check Questions

**Q1.** Why does OAuth 2.0 not by itself prove user identity?

**Hint:** OAuth grants resource access permissions to a client. When user login is needed, use OIDC and validate the ID token for issuer, audience, signature, expiry, and nonce.

**Q2.** What distinct problems do state, PKCE, and nonce solve?

**Hint:** State binds responses to the client transaction and prevents CSRF; PKCE binds the code to the party holding the verifier; nonce binds the OIDC ID token to the authentication request.

**Q3.** Why is prefix-based redirect URI checking dangerous?

**Hint:** URLs can traverse open redirects or attacker-controlled hosts/paths; exact matching against registered URIs is required.

**Q4.** If a JWT signature is valid, can the resource server skip checking audience?

**Hint:** No. A signature only verifies the token was signed by the corresponding key; audience specifies which resource the token is intended for.

**Q5.** Why does refresh token rotation need reuse detection?

**Hint:** An already-rotated old token reappearing can indicate the token was copied; the server can revoke the related token family/grant.

**Q6.** What weakness does device code phishing exploit?

**Hint:** The victim enters an attacker-supplied user code and approves permissions for the attacker's device; the verification page must clearly display the client/device/scope.

**Q7.** What risk do sender-constrained tokens reduce, and what do they fail to solve?

**Hint:** They reduce simply copying a bearer token and using it from another client; they do not protect if the client's private key or runtime is compromised.

## 24. Key Takeaway

**OAuth threats center on protecting boundaries among the client, authorization server, resource server, and user during permission issuance.** Key risks include redirect manipulation, CSRF/login CSRF, code interception/replay, PKCE downgrade, issuer mix-up, token leakage, audience confusion, refresh token theft, client impersonation, and consent/device-code phishing. Secure design requires Authorization Code + PKCE, exact redirect URIs, state/nonce in their proper roles, complete token validation, minimal scopes, token protection and revocation, suitable client authentication, and operational monitoring. OAuth grants authorization; OIDC adds the user identity authentication layer. Every token must be validated for exact issuer, audience, client, and resource before use.
