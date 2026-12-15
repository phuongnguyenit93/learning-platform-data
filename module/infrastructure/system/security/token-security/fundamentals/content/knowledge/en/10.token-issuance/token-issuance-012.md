# Protecting the Issuance Endpoint

## 1. Why Is the Token Issuance Endpoint a Special Security Boundary?

In the **Token issuance** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, a central responsibility is protecting the **endpoint where the system decides to issue credentials**. Here, a valid request can be turned into an access token granting data access or a refresh token maintaining future access. A flaw at issuance time can impact numerous resource servers even when every individual API verifies JWTs properly.

Imagine an e-commerce app: a user logs in via the Authorization Server (AS), the app exchanges an authorization code for an access token, and calls Orders API with it. If an attacker captures the authorization code and exchanges it before the legitimate client, or tricks the AS into granting scopes broader than approved permissions, the resource server may receive a token that is **cryptographically valid** yet wrongly issued.

A secure issuance endpoint must simultaneously answer:

1. **Who is requesting the token?** Which client, user, or workload has been authenticated using an appropriate mechanism?
2. **What authority is the request based on?** Are the authorization code, refresh token, client credentials, or other supported grant valid and bound to the right client?
3. **What privileges are granted?** Which scopes, audience/resource, subject, tenant, and lifetime fall within policy limits?
4. **How is the token protected after issuance?** Can the credential leak over networks, redirects, logs, browsers, caches, or storage?
5. **Can reuse be detected and prevented?** Are authorization codes single-use, refresh tokens protected against replay, and can the AS revoke when needed?

**Core principle:** a request arriving at the issuance endpoint is not yet a granted privilege. Only after **authenticating the right parties, verifying the grant, applying policy, and minting tokens securely** may the AS return credentials.

## 2. Distinguishing Common OAuth 2.0/OIDC Endpoints

The term "issuance endpoint" usually refers to the **token endpoint**, yet protecting token issuance requires looking at the **authorization endpoint** and related supporting endpoints as well.

| Endpoint | Example Path | Role | Key Protections |
|---|---|---|---|
| **Authorization endpoint** | `/oauth2/authorize` | Receives authorization requests, authenticates users, handles consent/policy, and returns authorization codes | Redirect URI, `client_id`, PKCE challenge, `state`, login session, anti-CSRF and anti-mix-up |
| **Token endpoint** | `/oauth2/token` | Exchanges authorization codes/refresh tokens or processes applicable grants to issue access tokens and sometimes refresh/ID tokens | Client authentication, grant checks, PKCE verifier, scope, audience, replay, rate limits |
| **Device authorization endpoint** (if present) | `/oauth2/device_authorization` | Initiates device flows with `device_code`/`user_code` | Code issuance limits, expiry, polling, code-to-client binding |
| **Revocation endpoint** | `/oauth2/revoke` | Requests token revocation per policy | Client authentication, binding token to client, anti-abuse |
| **Introspection endpoint** | `/oauth2/introspect` | Allows authorized resource servers/clients to inspect tokens | Caller authentication, limiting returned data, anti-token probing |
| **Metadata/JWKS endpoint** | `/.well-known/...`, `/jwks` | Publishes configuration and public keys per protocol | Configuration integrity, key source control, rotation |

Paths in the table are **examples**. OAuth does not force every product to use these exact URLs. Revocation, introspection, and JWKS **are not endpoints that issue access tokens**; they are included because they directly affect the trust model and token lifecycle.

### 2.1. Three Roles That Must Not Be Confused

- **Client:** web app, mobile app, SPA, or backend requesting tokens.
- **Authorization Server/Issuer:** party deciding whether to issue tokens, to whom, with what scope, and for how long.
- **Resource server:** API receiving access tokens, verifying them, and enforcing permissions on specific resources.

An API can act as both a resource server when receiving tokens and an OAuth client when requesting tokens to call another API. Yet issuance authority and acceptance authority remain distinct responsibilities.

### 2.2. Authentication Differs From Authorization at Issuance

**Client authentication** proves which application is contacting the token endpoint; **user authentication** proves which user participated in login; **authorization** decides which scopes/resources the client receives. Having the right client secret does not imply the client can access all user data, nor does a user logging in mean every client is entitled to tokens for that user.

## 3. Threat Model for the Issuance Endpoint

| Threat | Attack Vector | Impact |
|---|---|---|
| **Authorization code interception** | Authorization code captured during redirect or via compromised client | Another party exchanges the code for tokens |
| **Authorization code injection** | Code from another flow injected into client callback | Wrong account login or mismatched session binding |
| **Redirect URI manipulation** | AS allows arbitrary redirects, wildcards, or open redirects | Codes/tokens leak to attacker-controlled domains |
| **CSRF / login CSRF** | Client fails to bind response to initiated request/session | Victim forced into completing unintended authentication flow |
| **Client impersonation** | Leaked client secret, weak client auth configuration | Attacker requests tokens posing as another application |
| **Code/refresh token replay** | Grants reusable or rotation missing reuse detection | Issuing multiple tokens or maintaining unauthorized access |
| **Scope/audience escalation** | AS blindly trusts client-requested scopes/resources | Tokens issued with excess privileges or for disallowed APIs |
| **Cross-issuer mix-up** | Client interacts with multiple ASs and confuses authorization response source | Codes/tokens sent to wrong AS |
| **Token response leakage** | Tokens cached, logged, leaked over HTTP, or unsafe paths | Credentials usable by third parties |
| **Key/signature confusion** | Signing or verification uses wrong algorithm/key | Forged tokens accepted or reliable verification broken |
| **Brute force, credential stuffing, DoS** | Login/token endpoints flooded with invalid requests | Account takeover, resource exhaustion, service outage |

Not every deployment includes all endpoints or flows above. Build a **threat model from your actual grants, client types, redirect points, secret stores, and target APIs**.

## 4. Trust Boundaries of Authorization Code + PKCE

For user-interactive apps, a common flow is **Authorization Code combined with PKCE**.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Open feature needing access
    C->>C: Generate state, code_verifier, and code_challenge
    C->>AS: Authorization request with client_id, redirect_uri, scope, PKCE
    AS->>U: Authenticate, consent or policy if needed
    AS->>AS: Bind code to client, redirect URI, and challenge
    AS-->>C: Redirect to registered URI with code and state
    C->>C: Verify state and matching issuer/flow
    C->>AS: Token request: code, redirect_uri, code_verifier
    AS->>AS: Auth client if applicable, verify single-use code and PKCE
    AS-->>C: Access token; ID/refresh token if eligible
    C->>RS: Call API with access token matching audience
    RS->>RS: Verify token, scope, and resource permissions
    RS-->>C: Permitted data or error
~~~

If any component fails to check along those arrows, tokens can still be issued to the wrong person or wrong client. Therefore, protecting the token endpoint cannot be separated from how authorization requests are built and responses processed.

### 4.1. Client Registration and Redirect URIs

The AS needs a trusted client record containing:

- **`client_id`**, client type (public/confidential), permitted grants.
- Registered redirect URIs validated per contract.
- Token endpoint client authentication method if confidential.
- Scopes and resources/audiences the client may receive.
- Consent rules, tenant rules, session bindings, or additional security policies.

Upon receiving an authorization request, the AS must validate the redirect URI per protocol rules and client profile. For web apps, require **exact registered URI matching**, avoiding wildcards, prefix checks, or domain-only comparisons. Standard exceptions for native app loopback redirects must follow the exact profile rather than turning into broad wildcards.

An **open redirect** on the client app can forward codes to unintended addresses even when the AS redirects strictly to the registered URI. Clients must also avoid placing callback endpoints behind an open redirect.

### 4.2. `state`, Sessions, and CSRF Defense

Clients typically generate an **unpredictable `state`**, bound to the session and original authorization request. Upon receiving the callback, the client checks `state` before exchanging the code. This detects responses that did not originate from a flow initiated by the client itself.

With OIDC, **`nonce`** further binds ID tokens to authentication requests and mitigates replay in flows requiring it. `nonce`, `state`, and PKCE are **not synonymous**; each has distinct roles and verification rules. Depending on profile/implementation, PKCE contributes to CSRF protection, yet full request-response and client session binding requirements must still be satisfied.

If a client talks to multiple Authorization Servers, guard against **authorization server mix-up** using mechanisms like issuer identification in authorization responses per RFC 9207, or appropriate per-issuer redirect URI isolation. Never send an authorization code from AS A to AS B's token endpoint.

## 5. PKCE and Single-Use Authorization Codes

**Proof Key for Code Exchange (PKCE, RFC 7636)** protects codes from interception and unauthorized exchange. The client generates a strong random `code_verifier` and derives `code_challenge`; the AS stores the challenge bound to the code. At the token endpoint, the client presents the verifier for AS verification.

With the recommended **S256** method:

~~~text
code_verifier  = cryptographically random string matching RFC 7636 syntax and length
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

`code_verifier` is a secret for **a single authorization transaction**. Never reuse a static verifier across sessions or expose it in URLs/logs. The AS must issue tokens only when the verifier **matches the challenge bound to the original code**.

### 5.1. Authorization Codes Must Carry Bindings

A secure authorization code should be managed by the AS with at least these attributes:

| Attribute | Purpose |
|---|---|
| `code_hash` or unpredictable code ID | Look up and verify code securely |
| `client_id` | Code may be exchanged only by the matching client |
| `redirect_uri` | Binds original request's redirect URI per OAuth rules |
| `code_challenge`, `method` | Verifies PKCE at the token endpoint |
| `subject` and authorization context | Binds AS-verified identity/delegation |
| `granted_scopes` and `resource` | Issues only approved privileges |
| `expires_at` | Limits code exchange window |
| `consumed_at` or usage state | Prevents exchanging the code multiple times |

This is **illustrative metadata**, not a fixed OAuth schema. The AS can persist state server-side, use integrity-protected codes with stateful revocation, or combine approaches, provided all bindings are enforced.

### 5.2. What Must the Token Endpoint Do When Exchanging a Code?

Example request from a public client using PKCE:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=shop-web&code_verifier=<CODE_VERIFIER>
~~~

This is an illustrative request. For confidential clients, the token endpoint must also **authenticate the client via its registered method**; merely sending `client_id` is insufficient to prove a confidential client.

The AS must:

1. Verify the grant type is allowed for the client.
2. Authenticate confidential clients if applicable; recognize public clients via registration without pretending they can hold secrets.
3. Verify the code exists, is unexpired, and has not been consumed.
4. Check the code belongs to the **right client** and `redirect_uri` matches the initial authorization request per OAuth rules.
5. Check `code_verifier` matches the registered challenge and PKCE method on the code.
6. Issue only permitted subject, scope, and audience; never adopt new privileges from self-declared token request parameters.
7. **Consume the code atomically**, preventing two concurrent requests from redeeming the same code.

If a code is reused, the AS must deny and trigger policy responses; RFC 6749 requires never accepting a code more than once and advises revoking tokens derived from that code when feasible. Never use an unsynchronized "check unused then update later" pattern, as racing requests can both pass the check.

### 5.3. PKCE Does Not Replace Other Checks

PKCE does not on its own:

- Authenticate users or guarantee proper consent.
- Authenticate confidential clients in place of client authentication.
- Enforce audience/scope or resource permissions.
- Protect access tokens after leakage.
- Fix invalid redirect URIs, client mix-up, or open redirects.

These controls must work together, and the AS must prevent **PKCE downgrade/stripping**: never let a code issued with a challenge be exchanged as if PKCE were absent.

## 6. Distinguishing Public Clients vs. Confidential Clients

| Client Type | Examples | Token Endpoint Auth Characteristics |
|---|---|---|
| **Public** | SPAs, mobile/native apps | Cannot hold trustworthy long-term shared secrets; Authorization Code + PKCE, verification and bindings per profile |
| **Confidential** | Organization-controlled backends | Can hold secrets/private keys and authenticate at the token endpoint using an AS-permitted method |

**`client_id` is an identifier, not a secret.** Anyone can see a `client_id` in an authorization request; supplying `client_id` alone does not prove the sender is a legitimate app.

### 6.1. Confidential Client Authentication Methods

- **`client_secret_basic`:** uses an issued secret sent via HTTP Basic per OAuth over TLS. Secrets must live in a secret manager, never hardcoded in SPAs/mobile apps.
- **`private_key_jwt`:** client proves private key possession via a properly signed JWT client assertion with matching audience/token endpoint and valid timestamps per profile. AS must verify assertions and prevent replay per policy.
- **mTLS client authentication (RFC 8705):** authenticates clients via TLS certificates per registration and infrastructure policy.

Supported methods are governed by the AS and client registration. Never accept a weaker method as an automatic fallback when a client registered a stronger method without an explicit policy.

### 6.2. Client Secrets Are Not Access Tokens

Client secrets **authenticate clients when requesting tokens**; access tokens **call resource servers**. Never send a client secret to Orders API in place of a bearer access token. Never place a global secret in mobile apps or JavaScript downloaded to browsers: users can extract it.

Public clients can still receive tokens from an AS upon completing a properly designed flow; that does not mean a public app possesses strong cryptographic proof of the software binary running on a user's device.

## 7. Protecting the Token Endpoint per Grant

Different issuance requests must flow through **dedicated grant policies**. Never let a single endpoint infer privilege levels from an untrusted parameter while bypassing bindings.

### 7.1. Authorization Code

Apply all **client, single-use code, redirect URI, PKCE, grant, and scope/audience** checks outlined above. A token request cannot simply pass `sub=user123` and force the AS to issue an access token representing that user.

### 7.2. Client Credentials

In OAuth 2.0, the Client Credentials Grant fits confidential clients performing work under **the application's own** permissions. Example:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <BASE64_OF_REGISTERED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
~~~

Example for learning only. The AS must authenticate the client, verify the grant is enabled for that client, and restrict scope/resource per workload policy. Never assign `sub` as a logged-in user or allow a client to use a service token in place of a user outside authorized delegation.

Normally do not issue refresh tokens in Client Credentials Grant per standard OAuth 2.0; confidential clients can re-authenticate with the token endpoint to get fresh access tokens.

### 7.3. Refresh Token

Example request:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=shop-web
~~~

For confidential clients, the request must also authenticate the client per registration. For public clients, binding refresh tokens and preventing replay must follow modern policies, such as **refresh token rotation** or **sender-constrained refresh tokens** when supported by profile/infrastructure.

The AS must verify:

1. The refresh token is genuine, valid, unrevoked, and matches the right client and grant.
2. The client is permitted to use refresh tokens per client type and configured auth method.
3. Newly requested scopes **do not exceed scopes granted to the original grant**; audience/resource cannot self-expand.
4. User or workload permissions still satisfy current policy.
5. If using rotation, atomically swap old and new tokens; detect reuse of consumed refresh tokens.

Refresh tokens **are not sent to resource servers** and never substitute for access tokens. When reuse is detected, the AS should apply strategies revoking the token family/grant and requiring re-authorization per threat model; avoid letting old tokens keep minting access tokens after replacement.

### 7.4. Grants That Should Not Be Enabled Unconditionally

Legacy grants or grants mismatched to client types create high risk. For instance, Resource Owner Password Credentials Grant (ROPC) is discouraged in modern OAuth security practices. Use Authorization Code + PKCE for user-interactive apps, client credentials for eligible workloads, or extended grants only when explicitly implemented and protected by the AS.

Never enable a grant just because a client sends that `grant_type` name; **allowlist grants per client**.

## 8. Issue Only Valid Scopes, Audiences, and Subjects

The token endpoint is prime ground for **privilege escalation** if the AS grants permissions based on self-declared client data. Suppose a client sends:

~~~text
scope = orders:read orders:admin
resource = https://payments.example.com
requested_subject = ceo-user
~~~

The AS must never grant admin rights, Payments API, or an arbitrary subject simply because those parameters exist. The AS must verify the **issued grant, identity/actor, client registration, permitted resources, tenant, and authorization policy**.

### 8.1. Granted Privileges Do Not Equal Requested Privileges

Suppose a client is allowed `orders:read` yet requests `orders:read orders:delete`. The AS must deny or constrain to allowed bounds per contract. Clients must inspect actually granted scopes; lacking delete permissions means the client must never treat the access token as authorizing deletes.

### 8.2. Audience Prevents Cross-Service Token Misuse

Resource indicators (RFC 8707) let clients request tokens for specific resources when supported by the AS. The AS must enforce policy checking **whether the client/grant may request tokens for that resource**; the resource server must verify `aud` targets itself.

~~~text
Access token for Orders API:
    iss   = https://login.example.com
    aud   = https://orders.example.com
    scope = orders:read

Access token for Payments API:
    aud   = https://payments.example.com
    scope = payments:read
~~~

A JWT validly signed for Orders API **is not automatically valid** at Payments API. If Orders API needs to call Payments API, it must obtain a downstream access token with the right audience, via client credentials or token exchange/on-behalf-of per architecture.

### 8.3. Subject, Client, and Actor

**Subject (`sub`)** may be a user or service account depending on token/grant type. **Client (`client_id`)** is the application issued the token, not automatically the user. In delegation or token exchange, an actor can be represented per specific profile. The AS must keep these separate so application rights never morph into user rights.

An access token with matching scope still does not prove permission to read a specific order; the resource server must evaluate ownership, tenant, relationships, and actions against business data.

## 9. Minting Secure Access Tokens: JWT and Opaque

### 9.1. When Issuing JWT Access Tokens

The AS must:

- Pick allowed signing algorithms, using signing keys protected by KMS/HSM or appropriate key infrastructure.
- Issue contract-compliant claims, including issuer, subject, audience, issuance/expiration timestamps, and required profile claims.
- Bound TTL to risk; avoid overly long lifetimes merely to skip refreshes.
- Never embed secrets, passwords, or unnecessary personal data in payloads; signed JWTs **do not mean encrypted**.
- Manage `kid` and public JWKS with rotation procedures; RSs must use only keys from **trusted issuers**, never loading keys from arbitrary URLs inside unverified tokens.
- Use token typing/profiles when needed so resource servers never confuse access tokens with ID tokens or other token kinds.

**Illustrative** JWT access token payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-271",
  "aud": ["https://orders.example.com"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893492000,
  "exp": 1893492900,
  "jti": "at-18f0c5"
}
~~~

This is not a signed JWT and contains no usable credentials. NumericDate values here are UTC seconds.

### 9.2. When Issuing Opaque Access Tokens

The AS can generate a cryptographically random string with strong entropy, linked to server-side metadata such as issuer, client, subject, scope, audience, expiry, and revocation status. The RS uses **introspection** or another agreed verification mechanism; never assume opaque tokens contain readable claims.

Benefits include tighter server-side state control; costs include dependency on the introspection endpoint and caching. Both signed JWTs and opaque tokens must be **issued with right privileges**; format choice does not replace AS authorization logic.

### 9.3. Distinguishing Access, ID, and Refresh Tokens

| Token | Who Uses It and Where? | Key Issuance Rules |
|---|---|---|
| **Access token** | Client calling resource servers with matching audience | Issue scope/resource matching grant, TTL, and token type |
| **ID token (OIDC)** | Client verifying login info | Issued per OIDC, audience is client, claims/nonce per requirements; never use as API access token |
| **Refresh token** | Client calling token endpoint for new tokens | Bound to client/grant, protected by rotation/replay rules, never sent to resource servers |

A system may return both an ID token and an access token in one OIDC token response, yet **their purposes and recipients differ**. Never take a validly signed ID token as a bearer access token for Orders API.

## 10. Protecting Transport, Responses, and Secret Storage

### 10.1. TLS and Where Credentials Travel

- Authorization Server and clients must use properly configured **HTTPS/TLS** when transmitting credentials, outside protocol-permitted development/native loopback exceptions.
- At the token endpoint, pass grant parameters in an **HTTP POST** body per protocol; never put refresh tokens or client secrets in query strings.
- Never log codes, tokens, client secrets, or secret assertions in logs, URLs, crash reports, telemetry, or traces.
- Avoid returning access tokens directly in redirect URLs when Authorization Code + PKCE is possible; avoid flows leaking tokens in URL fragments.
- When token responses contain tokens/secrets, attach anti-caching headers such as **Cache-Control: no-store** and **Pragma: no-cache** per OAuth 2.0.

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

`expires_in` is a **relative duration in seconds** in the OAuth response; JWT `exp` is an **absolute timestamp in NumericDate**. Never mix seconds and milliseconds when calculating TTLs.

### 10.2. CORS Is Not an Authorization Mechanism

A token endpoint may serve public browser clients under appropriate architecture and CORS configuration. Never configure overly permissive CORS and treat it as authentication. **CORS only restricts certain browser-based access**, never stopping non-browser HTTP clients from sending requests. Client checks, PKCE, grants, scopes, and audiences remain mandatory.

### 10.3. Secret Stores and Key Rotation

Client secrets, private keys signing client assertions, refresh tokens, and AS signing keys must live in architecture-appropriate protected storage with access controls and auditing. For AS JWT signing keys, prepare to:

1. Provision/introduce the new key into trusted infrastructure.
2. Publish the corresponding public key via JWKS/metadata.
3. Switch signing to the new key while keeping the old key long enough for RSs to verify unexpired old tokens per policy.
4. Retire the old key once no longer needed for valid tokens, or follow emergency response if compromised.

Never delete the old key immediately upon rotating without accounting for already-issued tokens and RS JWKS caches. When a private key is compromised, handling differs from scheduled rotation.

## 11. Rate Limiting, Brute Force, and Resilience

Issuance endpoints are frequent targets for credential stuffing, code guessing, replay, and DoS. Implement appropriate controls:

| Surface | Measures |
|---|---|
| Login/authorization | Session protection, multi-dimensional rate limits, anomaly detection, anti-account enumeration |
| Authorization code exchange | Strong random codes, short TTL, single-use, PKCE, error limits, and monitoring |
| Token endpoint | Rate limits/quotas per client, workload, source, and grant type; auth resource caps |
| Refresh token | Rotation or sender constraint, reuse detection, frequency limits, and grant lifecycles |
| Client assertion | Signature/audience/time/`jti` validation per profile; replay detection |
| Metadata/JWKS/introspection | Caching, resource caps, and protection against overload polling |

**Rate limiting is a complementary defense, not a replacement for proper authentication.** Attackers using many IPs can bypass per-IP limits; overly strict per-IP blocks can lock out legitimate users behind NAT. Balance security and usability, backed by metrics and alerts.

### 11.1. Error Responses Without Leaking Credentials

OAuth token endpoint errors may include:

| Error | Typical Situation |
|---|---|
| `invalid_request` | Missing or malformed mandatory parameter, invalid request |
| `invalid_client` | Client authentication failed |
| `invalid_grant` | Wrong, expired, used, or wrong-client code/refresh token |
| `unauthorized_client` | Client not allowed to use this grant |
| `unsupported_grant_type` | Grant type unsupported by AS |
| `invalid_scope` | Invalid, unknown, or out-of-policy scope |

HTTP status codes and headers must follow the AS specification/contract; e.g., `invalid_client` has specific response and `WWW-Authenticate` rules when clients use the Authorization header. Never expose secrets, codes, tokens, user existence, or sensitive internals in `error_description`. Audit metadata should capture the cause without logging raw credentials.

## 12. Java Design Illustration for Token Issuance Layer

The code below is **pseudocode** depicting token endpoint responsibilities. Types `ClientRegistration`, `AuthorizationGrant`, `IssuancePolicy`, `AtomicGrantStore`, and `TokenService` are hypothetical classes, **not built-in APIs** of Spring Security or Spring Authorization Server.

### 12.1. Wrong Example: Issuing Tokens From Client-Declared Data

~~~java
// WRONG EXAMPLE: no client/grant binding and arbitrary scope issuance.
TokenResponse issueToken(TokenRequest request) {
    String subject = request.getParameter("sub");
    String scope = request.getParameter("scope");
    String audience = request.getParameter("aud");
    return tokenService.signAccessToken(subject, scope, audience);
}
~~~

This is a critical flaw: attackers can demand arbitrary subjects, scopes, and audiences beyond their rights. Signing with the AS's real private key **does not fix** a flawed issuance decision.

### 12.2. Principled Example

~~~java
// Architectural pseudocode. Never roll your own cryptography/protocol from scratch.
TokenResponse exchangeAuthorizationCode(
        HttpRequest request,
        Instant now) {

    ClientRegistration client =
        clientAuthenticator.resolveAndAuthenticate(request);

    require(client.allowedGrantTypes().contains("authorization_code"));

    AuthorizationGrant grant = grantStore.find(request.code());
    require(grant != null);
    require(!grant.isExpiredAt(now));
    require(grant.clientId().equals(client.clientId()));
    require(redirectPolicy.matchesOriginalRequest(
        grant.redirectUri(), request.redirectUri()
    ));
    require(pkcePolicy.matchesChallenge(
        grant.codeChallenge(),
        grant.codeChallengeMethod(),
        request.codeVerifier()
    ));

    // Check/consume grant atomically.
    require(grantStore.consumeOnce(grant.id(), now));

    ApprovedAuthority authority = issuancePolicy.evaluate(
        client,
        grant.subject(),
        grant.grantedScopes(),
        grant.allowedResources()
    );
    require(authority.isAllowed());

    return tokenService.issueForApprovedAuthority(authority);
}
~~~

In real implementations, **code checks/consumption must be atomic** ahead of sensitive issuance paths; safe idempotency/replay handling is needed for concurrent requests. A reputable Authorization Server framework should manage most of this; the example highlights required invariants rather than runnable production code.

### 12.3. Checking Refresh Tokens Against Original Grant

~~~java
// Pseudocode: refresh scope may only remain equal or narrow.
TokenResponse refresh(VerifiedClient client, String refreshToken, Set<String> requested) {
    RefreshGrant grant = refreshStore.findAndVerify(refreshToken);
    require(grant != null && grant.isActive());
    require(grant.clientId().equals(client.id()));
    require(grant.grantedScopes().containsAll(requested));
    require(grant.resourcePolicy().allowsRequestedResources());

    // If rotating: swap token once and detect old token reuse.
    require(refreshStore.rotateAtomically(grant));
    return tokenService.issueWithinGrant(grant, requested);
}
~~~

`requested` must follow OAuth rules: if the client omits `scope`, use the original grant's scopes per contract rather than an arbitrary empty set. Such flows must also validate client auth, token binding, user status, consent, lifetime, audience, and replay handling. **This is merely a responsibility diagram, not a replacement for maintained OAuth libraries.**

## 13. Spring Authorization Server and Spring Security in Architecture

In the Java ecosystem, you can use:

- **Spring Authorization Server** to manage OAuth/OIDC endpoints, client registration, client auth, token generation, grants, and extensions per framework capabilities/version.
- **Spring Security OAuth2 Client** for apps executing OAuth flows like authorization code or client credentials.
- **Spring Security OAuth2 Resource Server** for APIs validating JWT/opaque access tokens and mapping authorities.

These are **three distinct configuration roles**. When building an AS, never hand-roll a `POST /token` endpoint accepting email/password to spit out JWTs and call it OAuth 2.0.

### 13.1. Configurations to Audit During Deployment

| Topic | Verification Question |
|---|---|
| Client registration | Does the client have exact type, grants, redirect URIs, token endpoint authentication method? |
| Authorization Code | Does the AS enforce PKCE, redirect/client bindings, and single-use? |
| Client Credentials | Granted only to eligible clients? Workload scopes/audiences constrained? |
| Refresh Token | Rotation or sender constraint, reuse detection, and client/grant bindings configured? |
| Token generation | Issuer, audience, subject, scopes, `iat`/`exp`, and algorithms/keys compliant with contract? |
| Consent/approval | Sensitive permissions issued per policy without over-granting? |
| Resource Server | Do APIs check issuer, signature/active, audience, expiry, and resource/action authorization? |
| Operations | Secrets/JWKS rotation, logging, rate limits, metrics, backups, and incident response ready? |

Never assume a framework validates **every business API audience** simply because an issuer is configured. The Authorization Server must emit contract-compliant audiences; resource servers require audience validators and matching policies.

## 14. Issuance Endpoint Testing Checklist

### 14.1. Authorization Code and PKCE Tests

| Test | Expected Outcome |
|---|---|
| Valid code, right client, redirect URI, PKCE, unused | May issue tokens per grant and policy |
| Code used a second time | Denied; replay response applied |
| Two requests exchange same code nearly simultaneously | At most one exchange succeeds |
| Expired code | Denied (`invalid_grant` or equivalent) |
| Client A's code exchanged by client B | Denied |
| Code has challenge yet missing/wrong verifier | Denied |
| Downgrade S256 to plain or strip PKCE against profile | Denied; no downgrade |
| Redirect URI differs from original request | Denied |
| Authorization redirects to unregistered URI | Denied |
| Callback has wrong state or from another issuer | Client denies and does not exchange code |

### 14.2. Client Authentication and Grant Tests

| Test | Expected Outcome |
|---|---|
| Confidential client missing/wrong secret or assertion | No token issued |
| Client registered for `private_key_jwt` sends disallowed method | Denied |
| Public client sends `client_id` pretending to be confidential | Must not be treated as authenticated confidential client |
| Public client requests `client_credentials` against config | Denied |
| Client A requests scope belonging to client B | No out-of-bounds scopes issued |
| Client allowed Orders API requests token for Payments API | Denied if audience/resource not allowed |
| Client self-sends `sub=admin` | Does not alter AS-verified subject |
| ID token presented as access token at API | Resource server denies |
| Client A's refresh token sent by client B | Denied |
| Old rotated refresh token reused | Replay detected and grant/family handled per policy |
| Refresh token with read grant asks for delete | No privilege expansion |

### 14.3. Operational Tests

- **TLS:** endpoints reject or safely redirect unprotected requests per architecture; never expose bodies containing secrets via redirects.
- **Responses:** include no-cache headers; tokens never leak into logs, query strings, referrers, or telemetry.
- **Rate limits:** enforced per client and context, resistant to bypass via parallel requests.
- **Key rotation:** valid older tokens verify during grace windows; tokens signed with untrusted keys fail.
- **Clock skew:** anomalous `nbf`, `iat`, `exp` handled per policy and small leeway.
- **JWT/opaque:** each verified per exact profile; opaque tokens never decoded and trusted like makeshift JWTs.
- **Revoked privileges:** system responds within published TTL, introspection/cache, and revocation policies.
- **Multi-tenant:** tenant A grants never issue tokens with tenant B privileges.
- **Observability:** audit issuances/denials via safe metadata without logging raw tokens.

## 15. Incident Response When the Issuance Endpoint Is Abused

| Indicator | Actions to Consider |
|---|---|
| Client secret leaked | Revoke/rotate secret, audit client token issuance history, restrict scopes and access |
| Refresh token reuse | Block token family/grant per policy, force re-login/re-authorization, investigate leak source |
| Codes reused frequently | Audit PKCE, redirects, replay, and atomicity of the code store |
| AS signed tokens with wrong audience/scope | Halt faulty issuance, scope blast radius, revoke/block tokens if needed |
| AS signing key suspected compromised | Execute key compromise response, rotate keys, coordinate RS trust-store updates |
| Brute force or DoS on token endpoint | Rate limits, infrastructure shields, investigate client/source patterns while preserving valid users |

In incident reports, distinguish **expired access tokens**, **revoked refresh tokens**, and **changed business permission policies**. Revoking a refresh token does not guarantee offline-verified JWT access tokens invalidate immediately. Conversely, an unexpired token is not necessarily allowed to read resources after a user loses membership.

## 16. Common Pitfalls

| Pitfall | Why It Is Dangerous | Fix |
|---|---|---|
| Token endpoint checks only `client_id` | `client_id` is not a secret | Authenticate confidential clients with right method; public clients use proper flow/PKCE |
| Reusing authorization codes multiple times | Issuing multiple tokens from one invalid grant | Single-use codes and atomic consumption |
| Skipping PKCE verifier on code exchange | Enables code interception | Verify bound challenge/verifier |
| Prefix/wildcard redirect URI matching | Codes can leak to attackers | Exact-match policy per profile |
| Issuing whatever scope client requests | Privilege escalation | Bound by client, grant, consent, and policy |
| Letting client pick subject/audience freely | Validly signed token with wrong authority | Derive claims from verified context |
| Unlimited unmonitored refresh token reuse | Attacker with old token keeps session alive | Rotation/sender constraint and reuse detection |
| Storing client secrets in SPA/mobile | Secrets get extracted | Classify as public client; PKCE |
| Logging raw tokens | Credential leakage | Redaction; log metadata only |
| Assuming valid JWT signature removes AS scope controls | Resource servers trust AS-issued tokens | Issuance policy must be accurate before signing |
| Resource server checks signature only | Wrong-issuer/aud or wrong-type tokens pass | Full JWT/opaque validation and resource/action permissions |
| Treating CORS as authentication | Non-browser HTTP clients ignore CORS | Authenticate grants/clients independently |
| Using ID tokens to call APIs | Wrong purpose/audience | APIs accept only profile-compliant access tokens |
| Revoking refresh token and assuming old access tokens vanished | Offline JWTs may remain unexpired | TTL and revocation/blocking mechanisms as needed |

## 17. Self-Check Scenarios

### Scenario A: Stolen Code

An authorization code leaks on a user's device. An attacker tries exchanging it at the token endpoint without the right `code_verifier`.

**Expected outcome?** Token endpoint rejects. PKCE S256 makes intercepted codes difficult to exchange while the verifier stays protected. The AS must still check client, redirect URI, and single-use code.

### Scenario B: Client Authenticates Yet Requests Excess Scope

Backend A presents the right client secret and requests `orders:read orders:delete`, whereas the client is approved only for read.

**Should the AS issue delete?** No. Client authentication proves the application, not delete authority. The AS must deny or restrict per grant/policy and report the actually granted scope.

### Scenario C: Refresh Token Reuse

A legitimate client exchanges refresh token `R1` for `R2`. Another party subsequently sends `R1`.

**Can this be ignored because `R1` is already invalid?** Do not treat it as an ordinary error. Under rotation, reuse signals possible credential compromise. The AS must apply replay detection and handle the grant/token family per policy.

### Scenario D: Valid Signature, Wrong Audience

The AS issues an access token with `aud=https://orders.example.com`, and the client sends it to Billing API.

**Should Billing API accept because it trusts the issuer?** No. Billing must verify the token was issued for itself. A valid signature does not replace audience verification.

### Scenario E: New Scope on Refresh

A client holds a `reports:read` grant and an unexpired refresh token. It attempts to request `reports:export` via a refresh request.

**Can it be granted?** Not merely because the refresh token is valid. The client must receive additional permissions via an appropriate authorization/policy flow; refresh cannot self-expand the initial grant.

### Scenario F: OIDC ID Token

After login, the client receives an ID token with `aud=shop-web` and uses it as a bearer token calling Orders API.

**What must the API do?** Reject the wrong-purpose token. ID tokens are for clients verifying login outcomes; APIs require access tokens with the right audience and profile.

### Scenario G: System-Wide Signing Key Rotation

The AS switches to a new signing key. Some resource servers still cache the old JWKS; new access tokens get rejected.

**Operational lesson?** Prepare public key publishing, cache/rotation strategies, and sufficient overlap windows before cutting over signing keys. Compromised keys require separate emergency workflows that may revoke urgently.

### Scenario H: Public Client With a "Client Secret"

A SPA ships a `client_secret` right inside its JavaScript bundle and uses client credentials.

**Is it as secure as a confidential client?** No. Any user can inspect the bundle and extract the secret. The client must be registered as public and use an appropriate flow such as Authorization Code + PKCE for users.

## 18. Key Takeaways

When evaluating an issuance endpoint, ask six questions in order:

1. **Who is the client and user/actor?** Is the client authenticated appropriately for its type, and is user identity confirmed when required by the flow?
2. **Which grant is used?** Is the authorization code bound to client/redirect/PKCE and single-use? Is the refresh token valid, bound to the right client, and protected from replay?
3. **Is this permission allowed?** Do scope, audience, subject, tenant, and consent/grant comply with policy?
4. **Is the token constructed properly?** JWT or opaque, issuer, audience, `iat`/`exp`, algorithms and keys, TTL, and token type all valid?
5. **Are credentials protected in transit and at rest?** TLS, secret managers, no-cache headers, log redaction, no tokens in URLs?
6. **Can it be monitored and revoked?** Rate limits, replay detection, auditing, refresh rotation, key rotation, and plans for already-issued tokens?

**Protecting the issuance endpoint protects the boundary that converts a request into privileges usable across multiple services.** Signing JWTs properly is not enough: the AS must issue for the right subject, client, resource, and scope; clients must keep credentials safe; resource servers must verify tokens and per-resource permissions throughout the entire lifecycle.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization endpoint, token endpoint, grants, client authentication, and scopes.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE, `code_verifier`, and S256.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, PKCE, redirects, refresh tokens, and anti-mix-up.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer in authorization responses to prevent mix-up.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126): protecting and binding authorization requests via PAR where applicable.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting access tokens for target resources/audiences.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and sender-constrained tokens using mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constraining and replay protection for OAuth tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream tokens, actors, and policy delegation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims, token typing, and validating JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, nonce, issuer, audience, and OIDC authentication rules.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): Authorization Server framework and endpoint configuration for OAuth/OIDC.
