# Token Design — End-to-End Secure Token Architecture Practice

A learning platform has a web app, a mobile app, partner APIs, and multiple internal workloads. The development team wants to use a single JWT for every purpose: web sign-in, API calls, reading profiles, issuing certificates, and service-to-service calls. The token has a 30-day lifetime and contains email, role, tenant, course list, and some profile details. APIs validate only the signature without checking audience; logout merely deletes the token from the browser; refresh tokens are stored alongside access tokens in `localStorage`. A staging service shares the same signing key with production.

This design creates multiple attack paths: a stolen token can be used across many resources; an API may accept tokens not meant for it; data inside the JWT leaks through logs or browser storage; logout does not revoke already issued tokens; and a staging compromise can impact production.

This practice guides redesigning the token system by purpose, principal, resource, and trust boundary. A token is a bounded proof of an authentication event or granted permission. It does not replace authorization at the resource server, does not by itself prove the bearer is the account owner, and is not inherently immediately revocable.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners connect credentials, passwords, MFA, passkeys, certificates, OAuth/OIDC, sessions, federation, and workload identity to design a secure token lifecycle. The expected outcome is an explainable architecture: which token is issued to whom, by which issuer, for which audience, carrying which rights, living how long, stored where, validated how, and revoked how when credentials or sessions are compromised.

## 1. Practice Objectives and Requirements

Upon completion, learners can:

- Distinguish ID tokens, access tokens, refresh tokens, session cookies, and internal tokens.
- Choose JWT vs. opaque tokens based on validation, privacy, and revocation needs.
- Design issuer, subject, audience, scope, expiry, and token type.
- Select OAuth/OIDC flows per client type.
- Build issuance, validation, refresh, rotation, and revocation processes.
- Protect signing keys, JWKS, client credentials, and token storage.
- Mitigate theft, replay, token substitution, confused deputy, and privilege escalation risks.
- Handle tokens across web, mobile, partner APIs, and workloads.
- Test negative cases and verify revocation propagation.
- Deploy with versioning, monitoring, rollback, and incident response.

### 1.1. Hypothetical Context

The platform has these components:

| Component | Purpose | Trust Boundary |
| --- | --- | --- |
| Browser web app | Used by learners and instructors | Browser and user device |
| Mobile app | Sign in and learn on mobile | OS, app process, and secure storage |
| Identity provider (IdP) | Authenticates password, MFA, passkey | Identity control plane |
| Authorization server | Issues access/refresh tokens | Token issuance boundary |
| API gateway | Validates tokens at edge, rate limits | Gateway-to-service |
| Learning API | Profiles, courses, progress | Resource authorization |
| Certificate API | Issues and verifies learning certificates | High-sensitivity resource |
| Partner integration | Contract-bound API access | External client boundary |
| Workload services | Service-to-service calls | Workload identity boundary |
| KMS/HSM | Protects signing keys | Cryptographic trust boundary |
| Audit/SIEM | Records token lifecycle and access | Evidence boundary |

### 1.2. Functional Requirements

1. Users sign in with password + MFA or passkey.
2. Web app accesses Learning API and Certificate API.
3. Mobile app signs in using browser/system authentication sessions.
4. Partner clients call granted-scope APIs.
5. Internal workloads call each other using machine identities.
6. Users can log out, change passwords, reset MFA, or report lost devices.
7. Admins can revoke sessions/grants when compromise is detected.
8. APIs must distinguish reading profiles, updating progress, and issuing certificates.

### 1.3. Non-Functional Requirements

- Tokens must not be used across audiences or environments.
- Credentials and tokens must not appear in logs, analytics, or URLs.
- Access tokens have lifetimes aligned with revocation capability.
- Refresh tokens are protected and have rotation/reuse detection where appropriate.
- Resource servers check both authentication context and authorization.
- Signing keys have rotation, backup, and audit.
- Revocation has a measured SLA across all downstream services.
- Design supports multiple clients without sharing a single secret or token.

## 2. Threat Model and Trust Boundaries

Before choosing a token format, identify which components an attacker might control.

### 2.1. Assets

- Accounts, subject identifiers, and tenant memberships.
- Password verifiers, MFA factors, passkey credentials, and recovery channels.
- Access tokens, refresh tokens, authorization codes, and session cookies.
- Signing keys, client credentials, certificates, and workload identities.
- API resources, profiles, progress, exams, and certificates.
- Consents, scopes, roles, and policies.
- Audit events and key lifecycle metadata.

### 2.2. Attacker Capabilities

- Phishing passwords or tricking users into approving MFA.
- Stealing session cookies/tokens via malware, XSS, or compromised devices.
- Replaying refresh tokens or authorization codes.
- Abusing weak redirect URI, audience, or issuer validation.
- Using leaked client credentials to request tokens.
- Forging tokens from compromised signing keys.
- Attacking staging/dev to pivot into production.
- Exploiting caches, clock skew, key rotation, or revocation delays.
- Abusing overbroad-scope tokens to access other resources.

### 2.3. Trust Boundary Diagram

~~~mermaid
flowchart LR
    U[User] --> B[Browser / Mobile]
    B -->|Authorization request| I[IdP / Authorization Server]
    I -->|ID token to client| B
    I -->|Access token for API| B
    B -->|Bearer or bound token| G[API Gateway]
    G --> L[Learning API]
    G --> C[Certificate API]
    W[Workload identity] -->|Workload token| G
    K[KMS / HSM] --> I
    I --> A[Audit / SIEM]
    G --> A
    L --> A
    C --> A
~~~

Edges represent logical flows. Every arrow is a boundary requiring peer authentication, input validation, transport protection, and appropriate auditing. The gateway may perform preliminary token validation, yet resource servers must still enforce authorization for their own resources and tenants.

### 2.4. Trust Assumptions

- Browsers/mobile devices must not be treated as long-term secret stores.
- Clients must not self-assert subject, role, tenant, or assurance.
- The issuer is the token-issuing authority; APIs trust only configured issuers.
- Audience restricts which resource accepts the token.
- KMS/HSM protects private signing keys; applications hold only needed signing permissions.
- Resource servers never trust a token merely because it parses cleanly.
- Audit logs are evidence to protect, not an authentication source replacing tokens.

## 3. Distinguishing Token Types

Never use the word “token” as if all tokens share the same purpose.

| Type | Primary Recipient | Purpose | Sent to Business APIs? |
| --- | --- | --- | --- |
| ID token | OIDC client | Authentication info about user and auth event | Do not use instead of access token |
| Access token | Resource server/API | Grants bounded access | Yes, to the right audience |
| Refresh token | Authorization server | Requests new access tokens | No |
| Authorization code | Client via token endpoint | Exchanged for tokens in authorization flow | No |
| Session cookie | Application/session service | References server-side session | Sent only to matching host/path |
| CSRF token | Web application | Binds state-changing requests | Not a bearer authorization token |
| Workload token | Specific service/resource | Authenticates workload and S2S permissions | Only to defined audience |
| DPoP proof | Authorization/resource server | Proves request is signed by token-bound key | Accompanies access token per profile |

### 3.1. ID Token

ID tokens belong to OpenID Connect and tell the client an authentication event occurred. The client checks issuer, audience matching client ID, signature, expiry, nonce when present, and profile claims. An ID token is not a universal pass to call every API.

If Learning API accepts an ID token instead of an access token, the API confuses token audience and semantics. A token intended for a web client does not automatically grant permission to access data at a resource server.

### 3.2. Access Token

An access token represents permissions granted to a client/principal on a resource. It can be a JWT or an opaque string. The resource server validates the token per profile and then applies authorization per action/resource.

Access tokens should not contain full user profiles or business data. Claims should be minimal so the resource server can determine issuer, subject, audience, client, scope, and expiry.

### 3.3. Refresh Token

Refresh tokens are high-value credentials because they can mint new access tokens. Only the authorization server receives refresh tokens. Clients store them in platform-appropriate storage, send them over TLS, and handle rotation/revocation per policy.

Refresh tokens must never be sent to Learning API or Certificate API. Business APIs should not refresh tokens on the client's behalf.

### 3.4. Session Cookie

Session cookies typically hold an unpredictable session identifier referencing server-side state. They are not JWTs by default and should not share semantics with access tokens. Cookies have domain/path scopes, `Secure`/`HttpOnly`/`SameSite` flags, and appropriate CSRF protections.

## 4. JWT or Opaque Token?

Choose the format based on how resource servers need to validate and revoke tokens.

| Criterion | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| Validation | Local signature/claim validation | Introspection or lookup |
| Latency | Can be low, no round trip to issuer | Depends on introspection/cache |
| Revocation | Harder immediately if validated offline | Centralized state check possible |
| Data exposure | Claims readable by token holder | Claims hidden if just a random reference |
| Key distribution | Requires public key/JWKS management | Resource server needs introspection connectivity |
| Operational coupling | Less runtime dependence on issuer during validation | Depends on introspection availability |
| Token size | Can grow due to claims/signature | Usually short |
| Use case | Multiple resource servers needing distributed validation | Centrally controlled permissions or high privacy |

### 4.1. When to Use JWT

JWTs fit when:

- Resource servers can validate locally per standard profile.
- Issuer, audience, and claims are tightly controlled.
- Short token lifetimes align with the revocation model.
- Key rotation/JWKS distribution is reliable.
- Claim contents do not need to be hidden from the token holder.

JWT/JWS tokens are signed for integrity and authenticity. Standard JWT payloads are merely Base64URL-encoded, not encrypted. Anyone holding the token can decode and read claims. Never put passwords, OTPs, recovery codes, private data, or secrets in the payload.

### 4.2. When to Use Opaque Tokens

Opaque tokens fit when:

- Centralized revocation/disabling is needed.
- Sensitive claims should not reside inside the token.
- The issuer wants to keep policy and state at the authorization server.
- Resource servers can call introspection or use caches with suitable TTLs.

An opaque token is still a bearer credential if whoever holds it can use it. Never skip storage, TLS, logging, or replay protections just because the string is unreadable.

### 4.3. Do Not Invent Your Own Token Format

Prefer OAuth 2.0/OIDC standards and standardized token profiles. Do not invent a custom-signed, custom-encrypted, or custom-parsed string and treat it as an authentication protocol. If using JWT access tokens, follow an appropriate profile such as JWT Profile for OAuth 2.0 Access Tokens (RFC 9068) where applicable.

## 5. Designing Claims and Semantics

Claims are meaningful data inside a token. Every claim must have a trusted source, clear semantics, and defined consumers.

### 5.1. Core Claims for Access Tokens

| Claim | Meaning | Rule |
| --- | --- | --- |
| `iss` | Issuer | Exact match against configured issuer |
| `sub` | Subject | Stable identifier within issuer scope |
| `aud` | Audience | Resource server receiving the token |
| `exp` | Expiration time | Token rejected after this point |
| `nbf` | Not before | Rejected prior to this point if present |
| `iat` | Issued at | Used to check freshness/policy |
| `jti` | Token identifier | Can support correlation/replay controls per profile |
| `client_id` | Client issued the token | Distinguishes client application |
| `scope` | Granted permissions | Constrains actions, does not replace object authorization |
| `cnf` | Confirmation/key binding | Binds token to key when using sender-constrained tokens |
| `tenant_id` | Tenant context | Include only if managed by issuer and needed by API |

Not every system needs every claim. Avoid stuffing fields solely for convenience. Larger tokens increase transmission overhead, log leakage exposure, and stale authorization risk.

### 5.2. Subject and Identity Mapping

Subjects should be stable within the issuer's scope. Email is a poor subject if it can change, be recycled, or differ across tenants. With federation, use issuer + subject as the identifier; pairwise subjects may be used to reduce user correlation across clients.

Resource servers must not infer tenants from email domains. Tenant membership must be verified and bound into the authorization context per policy.

### 5.3. Audience

Audience limits where a token can be used:

- Learning API accepts tokens intended for Learning API.
- Certificate API accepts tokens intended for Certificate API.
- Partner API accepts tokens intended for the partner's resource contract.
- Workload tokens target only specific service audiences.

Do not use a catch-all audience like `all-services` if APIs have distinct trust boundaries or data. If a gateway forwards tokens, explicitly define token exchange or delegation semantics.

### 5.4. Scope, Role, and Object Authorization

Scopes express granted permissions at the API/action level, e.g.:

- `profile:read`
- `progress:write`
- `certificate:issue`
- `certificate:read`

Roles describe a principal's permission group in a context; scopes describe permissions granted to the client. APIs must still verify resource ownership, tenant, object state, and business rules. A `certificate:issue` claim does not let a user issue certificates for arbitrary learners if they lack rights on that object.

### 5.5. Authentication Context

In OIDC, ID tokens may contain claims such as `auth_time`, `acr`, and `amr` per profile. They tell the client when and how authentication occurred. Resource servers should rely on authentication context only when issuer, semantics, and policy are aligned; never trust client-submitted claims.

## 6. Recommended Token Model for the Platform

Separate tokens by client and resource:

| Client/Principal | Token | Audience | Example Scope |
| --- | --- | --- | --- |
| Web user | Access token or BFF session | Learning API | `profile:read`, `progress:write` |
| Web user | Dedicated access token | Certificate API | `certificate:read` |
| Mobile user | Access token | Learning API | `profile:read`, `progress:write` |
| Partner client | Access token | Partner API | `partner:course:read` |
| Reporting workload | Workload access token | Reporting API | `report:read` |
| Certificate worker | Workload access token | Certificate API | `certificate:issue` |

ID tokens go only to the OIDC client. Refresh tokens go only to the authorization server. Session cookies go only to the web application host per cookie scope.

### 6.1. Never Reuse One Token Across Multiple Resources

An access token with Learning API audience must not be accepted at Certificate API. If an operation must call two resources, the client can request separate tokens per audience or use token exchange per policy. This bounds blast radius if a token leaks.

### 6.2. Partner Tokens

Partner clients have distinct identities, specific scopes, and owners. Do not issue user tokens if the integration only needs machine-to-machine access. Never share an API key/token across multiple partners. Enforce per-client expiry, rotation, quotas, revocation, and audit.

### 6.3. Workload Tokens

Workloads use platform identity/federation or certificates instead of long-lived static secrets whenever possible. Tokens carry per-workload subject, audience, and scope. Staging and production have separate issuers/subjects/trust policies.

## 7. Selecting OAuth/OIDC Flows by Client

### 7.1. Web Application with Backend (BFF)

A Backend-for-Frontend can store access/refresh tokens server-side. The browser receives an `HttpOnly`, `Secure`, `SameSite` session cookie per flow. The backend calls APIs using appropriate access tokens. CSRF protection for cookie-backed requests and session lifecycle management are required.

The benefit is keeping OAuth tokens out of JavaScript/browser storage. A BFF does not eliminate XSS/CSRF risks; XSS can still perform actions within the session and CSRF still requires defense.

### 7.2. Single-Page Application

SPAs are public clients. Use Authorization Code + PKCE without embedding client secrets. Restrict token lifetimes and scopes; avoid storing long-lived refresh/access tokens in `localStorage` since same-origin scripts can read them during XSS. If using refresh tokens in SPAs, follow rotation, reuse detection, and authorization server rules; consider BFF where suitable.

### 7.3. Native Mobile Application

- Use the system browser/external user-agent for authorization.
- Authorization Code + PKCE S256.
- Do not embed client secrets in the app binary.
- Use claimed HTTPS App Links/Universal Links or a secure redirect URI profile.
- Store credentials in OS secure storage such as Keychain/Keystore.
- Handle device lock, backup/restore, and app uninstall per policy.
- Provide logout/revoke flows and check for revoked tokens.

### 7.4. Machine-to-Machine

Client credentials grant or equivalent is strictly for confidential clients. Prefer workload identity federation, mTLS, or `private_key_jwt` over shared static secrets where platform-supported. Scopes and audiences must be narrow, tokens short-lived, and keys/credentials rotated and audited.

### 7.5. Authorization Code Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource API
    U->>C: Choose sign-in
    C->>AS: Authorization request + state + PKCE challenge + nonce
    AS->>U: Authentication / MFA / passkey
    U->>AS: Verify
    AS->>C: Authorization code + state
    C->>AS: Code + PKCE verifier
    AS->>C: ID token + access token + optional refresh token
    C->>C: Validate ID token and session
    C->>API: Access token with matching audience
    API->>API: Validate token and authorize resource
~~~

Codes must be short-lived, one-time, and bound to the client/redirect URI/PKCE transaction. The client validates `state` and OIDC `nonce`; the authorization server validates the PKCE verifier.

## 8. Access Token and ID Token Examples

Illustrative access token payload following the JWT access token profile. This is hypothetical JSON for reading structure, not a usable token:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "user-7f31",
  "aud": "https://api.example.test/learning",
  "client_id": "web-bff-prod",
  "scope": "profile:read progress:write",
  "iat": 1795300000,
  "exp": 1795300600,
  "jti": "at-9b6e2d",
  "tenant_id": "tenant-42"
}
~~~

In the example, the access token targets the Learning API audience with restricted scope. Timestamps are hypothetical values. Do not place email, phone, full profile, exam scores, or unnecessary personal info in the token.

### 8.1. JWT Header

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-11",
  "typ": "at+jwt"
}
~~~

Resource servers accept only algorithms on a configured allowlist. `kid` is only used to select a key from trusted JWKS. Never fetch arbitrary `jku` or `x5u` URLs from token headers to load keys. Never allow algorithm downgrades or unsigned tokens.

### 8.2. ID Token vs. Access Token

The ID token has the client ID as its audience and may contain:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "user-7f31",
  "aud": "web-bff-prod",
  "iat": 1795300000,
  "exp": 1795300600,
  "nonce": "oidc-transaction-nonce",
  "auth_time": 1795299900,
  "acr": "urn:example:loa:2",
  "amr": ["passkey"]
}
~~~

The client validates the ID token per OIDC and verifies `nonce` was created for that exact transaction. Do not send this ID token to Learning API in place of an access token.

## 9. JWT Validation at the Resource Server

Resource servers must verify a token before using its claims:

1. Token received over TLS from the expected header/mechanism.
2. Parse safely with size limits.
3. Verify token type/profile.
4. Accept only allowlisted algorithms.
5. Fetch key from configured JWKS/keystore for the issuer.
6. Verify signature.
7. Exact-match issuer.
8. Verify audience contains this resource server.
9. Validate `exp`, `nbf`, `iat`, and bounded clock skew.
10. Validate client, scope, and claims per policy.
11. Check revocation/denylist/introspection if required by architecture.
12. Enforce authorization per resource, tenant, and action.

### 9.1. Validation Pseudocode Example

~~~java
public AuthenticatedPrincipal validateAccessToken(String compactToken) {
    ParsedJwt jwt = jwtParser.parse(compactToken);

    requireAllowedType(jwt.header().type(), "at+jwt");
    requireAllowedAlgorithm(jwt.header().algorithm());

    PublicKey key = trustedJwks.keyFor(
        configuredIssuer,
        jwt.header().keyId()
    );
    requireValidSignature(jwt, key);

    requireExactIssuer(jwt.claim("iss"), configuredIssuer);
    requireAudience(jwt.claim("aud"), learningApiAudience);
    requireNotExpired(jwt.claim("exp"), clock.instant(), allowedSkew);
    requireNotBefore(jwt.claim("nbf"), clock.instant(), allowedSkew);
    requireIssuedAtWithinPolicy(jwt.claim("iat"), clock.instant());

    Set<String> scopes = parseScopes(jwt.claim("scope"));
    requireNoForbiddenScopes(scopes);

    revocationService.checkIfRequired(
        jwt.claim("jti"),
        jwt.claim("sub"),
        jwt.claim("iat")
    );

    return new AuthenticatedPrincipal(
        jwt.claim("iss"),
        jwt.claim("sub"),
        jwt.claim("client_id"),
        scopes,
        jwt.claim("tenant_id")
    );
}
~~~

This is pseudocode, not a complete JWT library. Production should use maintained libraries and standardized profiles; never hand-roll cryptographic verification. Audience/issuer checks must follow the library's exact semantics. Handle duplicate JSON members, malformed tokens, oversized headers/claims, and key lookup failures fail-closed.

### 9.2. Clock Skew

Issuers and resource servers can have time drift. Allow small skew per policy and synchronize clocks. Never set huge skew to paper over misconfigured infrastructure clocks because it extends acceptance windows for expired or not-yet-valid tokens.

### 9.3. Claims Do Not Replace Authorization

Once a token is valid:

- Check scope/action.
- Identify tenant from verified identity context.
- Check user permissions on the specific object.
- Check business state, e.g., course still open or certificate not revoked.
- Record audit events for sensitive actions.

A valid token does not mean the request is permitted.

## 10. Opaque Tokens and Introspection

With opaque tokens, the resource server calls an introspection endpoint over an authenticated server-to-server connection. Responses may contain `active`, `scope`, `client`, `subject`, `audience`, and `expiry` per profile.

### 10.1. Introspection Controls

- Only resource servers are permitted to introspect.
- Protect the endpoint with mTLS or appropriate client authentication.
- Do not let browsers call introspection directly.
- Cache responses with TTL aligned to the revocation SLA.
- Do not cache `active` too long if rapid revocation is needed.
- Handle issuer/introspection outages with an explicit fail policy.
- Never log raw tokens in requests or responses.

### 10.2. Cache Trade-off

Caching lowers latency and load yet slows revocation. If a token is revoked at the authorization server, APIs may keep accepting it until cache expiration. Choose TTL based on sensitivity and measure actual propagation.

### 10.3. Fail Open vs. Fail Closed

If introspection is unavailable, failing open preserves availability yet lets revoked tokens continue working. Failing closed protects better yet can take the API offline. Define policies per resource tier with circuit breakers, alerts, and approved degraded modes; never let services choose arbitrarily.

## 11. Access Token Lifetime and Refresh Token Design

### 11.1. Access Token Lifetime

Lifetime depends on:

- Resource sensitivity.
- Ability to revoke or introspect.
- Whether clients store tokens long-term.
- Whether sender-constraining is applied.
- Risk of device compromise.
- Tolerance for authorization server outages.

Short-lived tokens shrink abuse windows after theft yet increase refresh volume and issuer dependency. Do not apply a single lifetime across all clients/resources without risk analysis.

### 11.2. Refresh Token Rotation

With rotation:

1. Client sends current refresh token to token endpoint.
2. Authorization server verifies grant, client, session, and policy.
3. Server issues a new access token and a new refresh token.
4. Old refresh token is marked consumed.
5. If the old token is used again after rotation committed, server evaluates reuse and may revoke the token family.

### 11.3. Reuse Detection and Race Conditions

A client may send two near-simultaneous refresh requests due to retries, app resume, or network timeouts. The server needs clear semantics:

- Use transactions/atomic state so only one consumption succeeds.
- Distinguish legitimate retries within a grace window if profile/policy allows.
- Never allow indefinite reuse of old tokens.
- Log audits by token family reference.
- When reuse is confirmed, revoke the family and require re-authentication.

### 11.4. Refresh Token Binding

Refresh tokens can be bound to a client or sender key. Confidential clients authenticate at the token endpoint; public clients need protections such as rotation and sender-constraining where supported. Never assume client ID alone proves possession.

## 12. Token Theft, Replay, and Sender-Constrained Tokens

A bearer token means whoever possesses the token can use it within policy bounds. Token theft is therefore a primary risk.

### 12.1. Sources of Token Theft

- XSS or malicious browser extensions.
- Malware/credential stealers.
- Logs, crash dumps, tracing, or analytics accidentally recording tokens.
- URLs/query strings, referrers, or browser history.
- Shared devices, backups, or insecure local storage.
- Insecure mobile backups.
- CI artifacts, source repositories, or environment dumps.
- Proxy/debug tools and support tickets.

### 12.2. Replay

Replay is reusing a valid credential/proof in an unintended context or time. Mitigations:

- One-time authorization codes and PKCE.
- Transaction-bound state/nonce.
- Refresh token rotation/reuse detection.
- Short-lived access tokens.
- Idempotency keys for side-effecting actions.
- Request timestamps/nonces and replay caches for signed requests.
- DPoP or mTLS sender-constrained tokens where appropriate.

Merely adding `jti` to a JWT does not prevent replay unless the resource server tracks or checks the necessary state.

### 12.3. DPoP

Demonstrating Proof of Possession (DPoP) binds tokens to a client's public key. The client signs a proof per request; the server checks the proof and token binding per profile. Typically checked components include HTTP method, target URI, timestamp, unique proof ID, access-token hash for resource requests, and key thumbprint linked to the token.

DPoP mitigates standalone use of a stolen token from another device, yet does not protect against malware able to use the key or issue requests on the compromised device. Manage keys, nonce/replay caches, and proxy/URI normalization compatibility.

### 12.4. Mutual TLS

mTLS sender-constrains tokens to a client certificate/identity in the corresponding profile. Useful for workloads and partner integrations. Requires certificate lifecycle, private key protection, SAN identity mapping, and revocation propagation.

## 13. Token Storage by Client Type

| Client | Storage Option | What to Avoid |
| --- | --- | --- |
| Web with BFF | Access/refresh tokens server-side; browser holds `HttpOnly`/`Secure`/`SameSite` session cookie | Putting refresh tokens in `localStorage` |
| SPA | Short-lived tokens in memory or BFF; refresh per policy | Persistent `localStorage` holding bearer tokens |
| Mobile | OS secure storage/Keystore/Keychain with appropriate key protection | Plain preferences, logs, uncontrolled backups |
| Desktop native | OS credential vault or hardware-backed key | Plaintext config files or shared profiles |
| Workload | Platform identity, projected tokens, KMS/HSM, or secret manager | Static shared tokens in images/repositories |
| Partner server | Managed secret/key store, rotation, and client authentication | Sharing API keys across partners |

### 13.1. Browser Storage

No browser storage option eliminates all XSS risk. If JavaScript can read a bearer token, XSS can steal it. BFF keeps OAuth tokens server-side while the browser holds only a session cookie; cookies need `HttpOnly`, `Secure`, appropriate `SameSite`, and CSRF defense.

### 13.2. Mobile Storage

Store tokens/refresh state in OS-protected storage. Never log tokens, embed secrets in binaries, or treat obfuscation as secret protection. Handle backup/restore, device migration, root/jailbreak signals, and logout per risk policy.

## 14. Signing Keys, JWKS, and Key Rotation

Signed JWTs are secure only when private keys and trust distribution are protected.

### 14.1. Key Custody

- Private signing keys live in KMS/HSM or an appropriate secure key service.
- Applications hold only needed signing permissions and cannot export private keys unnecessarily.
- Separate keys by issuer, environment, and token purpose where appropriate.
- Separate key administrator, signer, and auditor permissions.
- Audit sign operations, key policy changes, and key export attempts.
- Maintain backup/recovery and incident procedures.

### 14.2. JWKS

- Publish public keys via HTTPS endpoint of the configured issuer.
- APIs fetch JWKS from issuer trust configuration, never from URLs supplied inside tokens.
- Cache with refresh policies and safe handling of unknown `kid`.
- Retain old public keys long enough to validate still-valid tokens during the overlap window.
- Never accept keys from a different issuer solely because `kid` matches.

### 14.3. Rotation Sequence

1. Generate a new key pair in KMS/HSM.
2. Publish the new public key in JWKS.
3. Wait for consumer caches to update per plan.
4. Switch the issuer to sign with the new key.
5. Monitor validation failures and consumer lag.
6. Retain the old public key until tokens signed with it expire and cache windows pass.
7. Remove the old key from JWKS per policy.
8. Record audits, key ID, activation, and retirement timestamps.

### 14.4. On Key Compromise

Routine rotation is insufficient if a private key leaks. Run incident response: stop signing with the compromised key, publish trust updates, revoke/deny signed tokens where possible, force refresh/reauthentication, inspect downstream services, and preserve evidence. Assess all tokens issued during the compromise window.

## 15. End-to-End Revocation and Logout

Logout must explicitly define which layers terminate:

- Local UI state.
- Browser/application session.
- IdP session.
- Refresh token/grant.
- Current access token.
- Downstream API sessions/caches.
- Federated sessions at external IdPs.

### 15.1. JWT Revocation

Offline-validated JWT access tokens remain valid until `exp`. Options:

- Short lifetimes accepting a residual window.
- `jti` denylist for tokens needing revocation.
- Subject/session version or security stamp.
- Gateway lookup/introspection.
- Disabling principal or client.
- Sender-constrained key revocation.

Each option has state, latency, and availability costs. Document the maximum time a revoked token can still be accepted.

### 15.2. Logout and Account Compromise

Normal logout typically terminates the current client's session. Upon account compromise, revoke all related sessions/grants, reset factors, inspect recovery, and handle descendant tokens. Never treat client cookie deletion as server-side revocation.

### 15.3. Revocation Propagation Map

| Component | Mechanism | Evidence |
| --- | --- | --- |
| Authorization server | Revoke grant/token family | Refresh rejected |
| Session service | Invalidate session | Cookie/session reference no longer active |
| API gateway | Deny subject/`jti` or introspect | Requests with old token rejected |
| Resource API | Check session/version/policy when needed | Downstream no longer accepts token |
| Mobile app | Delete local credentials and prompt re-login | Tokens absent from secure store |
| Federation | Upstream/downstream logout/revoke per protocol | Session state verified |

## 16. Scope, Consent, and Least Privilege

Tokens should not grant broader permissions than the use case requires.

- Separate read, write, admin, and export.
- Separate resource audiences.
- Restrict `offline_access` and refresh tokens.
- Bind consent to client, user, scope, and purpose.
- Partner scopes must have owners and expiry/review.
- Workloads receive only scopes for the services they must call.
- Avoid global roles if permissions depend on tenant/course/object.
- Authorization servers must not issue unregistered scopes or scopes forbidden by policy.

Examples:

| Action | Scope | Additional Check |
| --- | --- | --- |
| Read own profile | `profile:read` | Subject matches owner |
| Update progress | `progress:write` | Course membership and state |
| Read certificate | `certificate:read` | Certificate belongs to user or permitted role |
| Issue certificate | `certificate:issue` | Workload/service role, course completion, and approval |
| Read reports | `report:read` | Tenant and reporting dataset |

Scope is one authorization layer and does not replace business-rule checks.

## 17. Tokens for Workloads and Service-to-Service Calls

### 17.1. Workload Identity

- Each service has a dedicated identity per environment and trust domain.
- Issuer, subject, and audience in federation policies must be tightly constrained.
- Tokens have short TTLs and minimal scopes.
- Never share service accounts between staging and production.
- Kubernetes workloads use projected service account tokens with proper audience/expiry.
- CI/CD receives production tokens only from approved workflows/repositories/branches/environments.

### 17.2. Client Authentication

Options:

- Workload identity federation.
- mTLS client certificate.
- `private_key_jwt` per profile.
- Managed client secret if no better option exists.

Do not embed client secrets in mobile apps, SPAs, or container images. For confidential clients, authenticate clients at the token endpoint and isolate credentials per client/environment.

### 17.3. Token Exchange

If service A must call service B on behalf of a user, explicitly define:

- Actor is service A.
- Subject is the originating user.
- Audience is service B.
- Scope is the minimal permissions for the operation.
- Delegation policy permits A to act on the user's behalf.
- Token exchange is audited and time-bounded.

Never forward a user's raw token blindly to every service. Token exchange downscopes privileges and constrains audience per hop.

## 18. Token Privacy and Logging

Tokens are credentials. Protect both token values and metadata that could link user activity.

- Never log `Authorization` headers, cookies, access/refresh tokens, or authorization codes.
- Never place tokens in URLs/query strings.
- Never send tokens to analytics, crash reports, or support tickets.
- Never put unnecessary PII into JWT payloads.
- Use safe token references or `jti` for correlation.
- Redact across application, gateway, proxy, APM, and SIEM.
- Restrict read permissions on token issuance/revocation events.
- Retain per purpose and data classification.
- Run canary tests to detect token leakage in logs.

JWT payloads remain readable whenever validly signed. If confidentiality is required, use appropriate standard encryption mechanisms or keep sensitive data server-side; never encrypt claims with homegrown algorithms.

## 19. Data Model and Lifecycle Design

The authorization server may need to store grant and refresh token state:

| Entity | Core Fields | Purpose |
| --- | --- | --- |
| Client | `client_id`, `type`, `redirect URI`, `auth method` | Identify application |
| Grant | `subject`, `client`, `scope`, `audience`, `consent time` | Granted permissions |
| RefreshTokenFamily | `family_ref`, `subject`, `client`, `status`, `created_at` | Rotation/reuse/revocation |
| RefreshToken | `token_hash`, `family_ref`, `issued_at`, `consumed_at`, `expires_at` | Track one-time tokens |
| SigningKey | `kid`, `algorithm`, `status`, `activated_at`, `retired_at` | Manage signing lifecycle |
| Session | `session_ref`, `subject`, `auth_time`, `assurance`, `status` | Session state |
| Revocation | `token/session/subject ref`, `reason`, `time`, `actor` | Deny state and audit |

Store refresh tokens as hashes/references where the architecture supports it rather than storing plaintext tokens for comparison. Use high-entropy random tokens; perform constant-time hash comparisons where applicable and protect databases/keys used for token digests.

### 19.1. Refresh Token State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Consumed: Successful rotation
    Consumed --> ReuseDetected: Old token used again
    Active --> Revoked: Logout / admin revoke
    Consumed --> Revoked: Family revoked
    Active --> Expired: TTL reached
    ReuseDetected --> Revoked: Revoke token family
    Revoked --> [*]
    Expired --> [*]
~~~

State transitions must be atomic. If an old token is reused, never issue a new token before evaluating reuse. Handle races/retries per explicit policy and emit audit events.

## 20. Java: Token Issuance Policy

The example below illustrates checking requested scopes/audience before issuing an access token. Do not implement signing primitives yourself; use standard authorization servers/libraries.

~~~java
public record TokenRequestContext(
    String subjectRef,
    String clientId,
    String requestedAudience,
    Set<String> requestedScopes,
    String tenantRef,
    String grantRef
) {}

public record AccessTokenClaims(
    String issuer,
    String subject,
    String audience,
    String clientId,
    Set<String> scopes,
    String tenantRef,
    Instant issuedAt,
    Instant expiresAt,
    String tokenId
) {}

public AccessTokenClaims buildClaims(
        TokenRequestContext request,
        ClientPolicy client,
        Instant now) {

    if (!client.allowedAudiences().contains(request.requestedAudience())) {
        throw new AccessDeniedException("Audience is not allowed");
    }

    Set<String> granted = authorizationPolicy.intersect(
        request.requestedScopes(),
        client.allowedScopes(),
        policyFor(request.subjectRef(), request.tenantRef())
    );

    if (granted.isEmpty()) {
        throw new AccessDeniedException("No permitted scope");
    }

    Duration lifetime = tokenPolicy.accessTokenLifetime(
        request.requestedAudience(),
        request.clientId()
    );

    return new AccessTokenClaims(
        configuredIssuer,
        request.subjectRef(),
        request.requestedAudience(),
        request.clientId(),
        granted,
        request.tenantRef(),
        now,
        now.plus(lifetime),
        secureIds.newTokenId()
    );
}
~~~

This example should be augmented with grant/consent checks, client authentication, authentication context, account status, tenant membership, sender constraints, and auditing. Granted scopes are the intersection of requested scopes, client registration, and subject/resource policy.

## 21. Java: Refresh Rotation Pseudocode

~~~java
public RefreshResult rotateRefreshToken(
        String presentedToken,
        ClientContext client,
        Instant now) {

    String tokenHash = tokenDigester.digest(presentedToken);

    return transactionManager.execute(() -> {
        RefreshTokenRecord current =
            refreshRepository.lockByHash(tokenHash);

        if (current == null || !current.clientId().equals(client.clientId())) {
            return RefreshResult.invalidGrant();
        }

        RefreshTokenFamily family =
            familyRepository.lock(current.familyRef());

        if (family.isRevoked() || family.isExpired(now)) {
            return RefreshResult.invalidGrant();
        }

        if (current.isConsumed()) {
            familyRepository.revoke(
                family.id(), "refresh_token_reuse", now
            );
            audit.recordRefreshReuse(family.safeRef(), client.safeRef());
            return RefreshResult.reauthenticationRequired();
        }

        current.markConsumed(now);
        String newRefreshToken = secureRandomTokens.create();
        refreshRepository.insert(
            tokenDigester.digest(newRefreshToken),
            family.id(),
            now,
            refreshPolicy.expiryFor(family, now)
        );

        String accessToken = accessTokenIssuer.issue(
            family.subjectRef(),
            family.clientId(),
            family.audience(),
            family.scopes()
        );

        audit.recordRefreshRotation(family.safeRef(), client.safeRef());
        return RefreshResult.success(accessToken, newRefreshToken);
    });
}
~~~

This pseudocode demonstrates transactions and token families. Production requires client authentication, grant verification, sender binding, account/session status, concurrent request semantics, secure random generation, constant-time digest comparison, response handling, and outbox/audit reliability. Never return new tokens if the transaction does not commit.

## 22. Java: Authorization at the Resource Server

~~~java
public Response readCertificate(
        AuthenticatedPrincipal principal,
        String certificateId) {

    authorization.requireScope(principal, "certificate:read");

    Certificate certificate = certificateRepository.find(certificateId)
        .orElseThrow(NotFoundException::new);

    authorization.requireTenant(
        principal.tenantRef(), certificate.tenantRef()
    );
    authorization.requireCanReadCertificate(
        principal.subjectRef(), certificate
    );

    audit.recordCertificateRead(
        principal.safeRef(), certificate.safeRef()
    );
    return Response.ok(certificate.publicView());
}
~~~

This example underscores that a valid token and matching scope still require object-level authorization. Never return private metadata merely because a token holds a broad scope.

## 23. Threat Scenarios and Mitigations

| Scenario | Common Vulnerability | Control |
| --- | --- | --- |
| Token theft via XSS | Token readable from `localStorage` | BFF, CSP/XSS defense, short token lifetime |
| Token sent to wrong API | Audience not validated | Audience-specific tokens and exact validation |
| ID token used as access token | Confused token semantics | Type/audience validation |
| Refresh token replay | Missing rotation/reuse detection | Token family, atomic rotation, and revoke |
| Authorization code replay | Non-one-time code or missing PKCE | Code binding, PKCE S256, and short TTL |
| Algorithm confusion | Server trusts `alg` from token | Algorithm allowlist and standard libraries |
| JWKS key substitution | Fetching key URL from token header | Issuer-bound JWKS configuration |
| Staging compromise | Shared issuer/key/client | Environment isolation |
| Scope escalation | Trusting client-requested scopes | Server-side policy intersection |
| Cross-tenant access | Trusting tenant header | Verified identity context and object policy |
| Logout without revocation | Only deleting local token | Server-side session/grant revocation |
| Clock skew abuse | Overly wide skew | Clock sync and bounded skew |
| Secret leakage via logs | `Authorization` header logged | Redaction across all layers |
| Workload impersonation | Shared static client secret | Workload identity, mTLS/federation |
| Token replay on side-effecting APIs | No idempotency/replay policy | Nonce, idempotency key, and transaction state |

## 24. Phased Implementation Plan

### Phase 1 — Inventory and Contracts

- List clients, APIs, issuers, audiences, grants, scopes, and workloads.
- Define token types per flow.
- Choose JWT/opaque based on revocation and privacy.
- Finalize claim contracts and token types.
- Define data owners and API authorization rules.

### Phase 2 — Authorization Server

- Configure client registrations by client type.
- Enable Authorization Code + PKCE for public clients.
- Restrict redirect URIs and grants.
- Design token lifetimes, refresh rotation, and reuse detection.
- Place signing keys in KMS/HSM and prepare JWKS rotation.
- Configure issuers/audiences and consent/scope policies.

### Phase 3 — Resource Server

- Validate signature, issuer, audience, expiry, type, and scope.
- Enforce object/tenant authorization.
- Add introspection/denylists if needed.
- Protect logs and error responses.
- Add audit events for issuance, refresh, revoke, and resource actions.

### Phase 4 — Client Storage and Sessions

- BFF cookies for web when appropriate.
- SPAs embed no secrets; token storage backed by a threat model.
- Mobile uses system browser + PKCE + OS secure storage.
- Workloads use platform identity and short-lived tokens.
- Build logout, recovery, and compromise flows.

### Phase 5 — Verification and Rollout

- Run positive/negative tests.
- Verify revocation propagation across all APIs.
- Canary by client/environment.
- Monitor login success, 401/403, refresh failures, and token validation errors.
- Prepare rollback and incident runbooks.
- Expand once metrics stabilize and findings are resolved.

## 25. Token Design Test Matrix

| Scenario | Expected Result |
| --- | --- |
| ID token sent to Learning API | API rejects wrong token type/audience |
| Access token with Learning API audience | Learning API validates and proceeds to authorization |
| Learning API access token sent to Certificate API | Certificate API rejects audience mismatch |
| Issuer not in allowlist | Token rejected |
| Invalid signature | Token rejected |
| Non-allowlisted algorithm | Token rejected |
| Unknown `kid` | Refresh JWKS from trusted issuer; if key still missing, fail closed |
| Expired token | Token rejected |
| Token before `nbf` | Token rejected |
| Clock skew exceeds policy | Token rejected or alerted per rule |
| Token missing audience | Token rejected |
| Scope not registered by client | Authorization server does not grant that scope |
| Valid scope but object belongs to another tenant | Resource server denies |
| Token contains unnecessary PII | Claim review/policy test fails |
| Modified JWT payload | Signature validation fails |
| JWT payload inspected | No secrets exposed because payload holds no secrets |
| Authorization code used twice | Token endpoint rejects |
| PKCE verifier mismatch | Token endpoint rejects |
| State/nonce mismatch | Client rejects callback/ID token |
| Refresh token rotated | Old token becomes consumed; new token works |
| Old refresh token reused | Token family revoked per policy |
| Two concurrent refresh requests | Only one valid transition or clear grace semantics |
| User logout | Session/grant revoked per policy |
| Account compromised | All related sessions/token families handled |
| Revoked but unexpired JWT | Gateway/resource policy blocks within committed SLA |
| Revoked opaque token | Introspection returns inactive after propagation/cache window |
| Stolen token lacking DPoP key | Resource server rejects sender binding |
| Replayed DPoP proof | Replay detection rejects |
| mTLS certificate wrong identity | Client authentication fails |
| Staging token sent to production | Production rejects issuer/audience/environment |
| Workload requests out-of-policy scope | Authorization server denies or downscopes |
| Signing key rotation | New tokens validate; old tokens validate only within approved overlap |
| Signing key compromise | Key untrusted; affected tokens handled per IR |
| `Authorization` header canary in logs | Redaction test fails prior to release |
| Introspection unavailable | System enforces approved fail policy and alerts |
| Lost revocation event | Reconciliation/completeness alert detects |

## 26. Comprehensive Practice Scenario

The platform has three clients: web BFF, mobile app, and partner integration. Learning API holds learning progress; Certificate API can issue certificates; Reporting workload aggregates data per tenant. Currently the system uses a shared JWT with audience `platform`, scope `all`, 30-day lifetime, and a shared signing key for dev/staging/prod. Refresh tokens sit in `localStorage` on web and mobile stores them in plain preferences. When users log out, the client only deletes tokens from the device.

**Task:** propose a new token architecture, describe issuance and revocation flows, and build a test plan.

### 26.1. Target Design

| Flow | Credential/Token | Audience | Storage |
| --- | --- | --- | --- |
| Web user | OIDC login, BFF session cookie | Web BFF | `HttpOnly`/`Secure` cookie; tokens on server |
| Web BFF → Learning API | Dedicated access token | Learning API | Server-side |
| Web BFF → Certificate API | Dedicated access token | Certificate API | Server-side |
| Mobile user | Authorization Code + PKCE | Mobile client / API resource | OS secure storage |
| Partner integration | Confidential client token | Partner API | Partner's secret/key store |
| Reporting workload | Federated workload token | Reporting API | Short-lived token, not persisted long-term |

### 26.2. Claims and Scopes

- Separate issuers/keys per environment.
- Each API has its own audience.
- Subject is a stable user/workload reference.
- Scopes separate read/write/issue.
- Tenant context is verified by issuer/policy.
- Omit email, profile, or learning data from tokens if APIs can look them up by subject.
- ID tokens serve only client authentication context.
- Refresh tokens go only to the authorization server.

### 26.3. Refresh and Revocation

- Enable refresh token rotation and reuse detection for appropriate clients.
- Revoke token families when reuse is confirmed.
- BFF logout terminates server-side sessions and revokes grants per policy.
- Account compromise triggers revoking sessions/token families, disabling principals, and denying downstream.
- JWT access tokens have suitably short lifetimes; gateways have deny or introspection mechanisms for incidents.
- Measure propagation from IdP to every API.

### 26.4. Rollout

1. Create new client registrations, issuers, keys, and audiences in parallel.
2. Update API validators to accept the new token contract; do not accept old tokens indefinitely.
3. Migrate web BFF first, verifying cookies/CSRF and downstream authorization.
4. Migrate mobile via releases supporting migration/re-authentication.
5. Migrate partners per versioned contract and deadlines.
6. Migrate workloads to federated identities.
7. Monitor token validation/refresh/revocation metrics.
8. Revoke old signing keys/client credentials after consumer migration completes.
9. Verify staging cannot request production tokens.
10. Close migration once legacy tokens are no longer accepted.

## 27. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One token for all purposes | Confused deputy and large blast radius | Dedicated token types/audiences |
| Using ID token to call APIs | Confuses authentication with authorization | Resource-targeted access tokens |
| JWT containing full profile | PII exposure and stale claims | Minimal claims, server-side lookups |
| Treating signed JWT as encrypted | Any holder reads payload | Omit secrets; use standard encryption when truly needed |
| Checking signature only | Validly signed token with wrong issuer/audience | Validate full profile |
| Trusting arbitrary `alg`/`kid`/`jku` | Algorithm/key substitution | Allowlist and issuer-bound JWKS |
| Overly long-lived refresh tokens | Large theft window | Rotation, TTL, binding, and revoke |
| Logout only clears local storage | Old tokens still work | Server-side session/grant revocation |
| Storing bearer tokens in URLs/logs | Leaks via history/referrer/telemetry | Headers/secure storage and redaction |
| One key across all environments | Staging compromise impacts production | Trust/key separation |
| Scope `all` | Excessive privileges | Least privilege and resource-specific scopes |
| Trusting tenant headers | Cross-tenant access | Verified identity context and object policy |
| Not handling refresh races | False positives or double issuance | Atomic state and retry semantics |
| Caching introspection too long | Slow revocation | SLA-aligned TTL and invalidation |
| Hand-rolling JWT parser/crypto | Protocol/crypto bugs | Use standard, maintained libraries |
| Not testing downstream | Token revoked at IdP yet API accepts | End-to-end revocation tests |

## 28. Acceptance Checklist

### Architecture and Semantics

- [ ] Inventory exists for clients, issuers, resources, audiences, and token types.
- [ ] ID tokens, access tokens, refresh tokens, and session cookies have distinct semantics.
- [ ] Every access token has an appropriate audience.
- [ ] Scopes and roles do not replace object-level authorization.
- [ ] Tokens contain no secrets or unnecessary PII.

### Issuance and Validation

- [ ] Public clients use Authorization Code + PKCE S256.
- [ ] Redirect URIs exact-match.
- [ ] State/nonce are transaction-bound.
- [ ] Issuer/audience/signature/algorithm/type/expiry are validated.
- [ ] JWKS is fetched only from issuer trust configuration.
- [ ] Client authentication and consent are controlled.

### Lifecycle and Storage

- [ ] Access token lifetimes match risk.
- [ ] Refresh token rotation/reuse policies are clear.
- [ ] Logout and compromise have server-side revocation.
- [ ] Token storage matches web/mobile/workload requirements.
- [ ] Signing keys reside in KMS/HSM or secure key services.
- [ ] Rotation, overlap, revocation, and recovery are tested.

### Abuse Resistance and Operations

- [ ] Replay controls cover authorization codes, refresh tokens, and API operations.
- [ ] DPoP/mTLS evaluated for token theft risk.
- [ ] Dev/staging/prod isolate issuers, keys, clients, and workload identities.
- [ ] Log redaction covers app, gateway, proxy, APM, and SIEM.
- [ ] Revocation propagation SLA is measured across all resources.
- [ ] Monitoring, incident playbooks, and rollbacks are ready.

## 29. Self-Check Questions

1. **How does an ID token differ from an access token?** An ID token provides authentication information for an OIDC client; an access token grants access to a resource server.
2. **Why is a JWT not confidential by default?** A JWS payload is only encoded, not encrypted; anyone holding the token can read its claims.
3. **What does audience protect against?** Prevents a token intended for one resource from being accepted at another resource.
4. **Should refresh tokens be sent to business APIs?** No; only the authorization server receives refresh tokens.
5. **Is JWT revocation instantaneous?** No, if APIs validate offline without denylists/introspection or other blocking mechanisms.
6. **Why is refresh rotation needed?** It helps detect reuse of old tokens and limits impact when a refresh token is stolen.
7. **What does DPoP solve?** Binds tokens to a proof-of-possession key to reduce standalone abuse of stolen tokens.
8. **Are scopes enough to authorize objects?** No; the resource server still checks tenant, ownership, and business rules.
9. **Why separate signing keys by environment?** Reduces blast radius and prevents staging tokens from being trusted in production.
10. **What defines a complete token design?** Clear semantics, trust boundaries, lifecycle, storage, validation, revocation, tests, and operational evidence.

**Remember:** Token design starts from principal, client, resource, and trust boundaries. Separate ID/access/refresh/session; constrain issuer, audience, scope, and lifetime; choose JWT or opaque based on validation/revocation needs; protect keys and token storage; rotate/revoke with clear semantics; and test end-to-end across all downstream services. A valid token only proves an issuer minted a credential under policy; the resource server must still verify the right audience and decide permissions on every action, tenant, and object.
