# Building a Support Matrix Before Integration

Before integrating an application with an Authorization Server (AS), OpenID Provider (OP), API gateway, or legacy identity system, engineering teams must build a **support matrix** of the standards and actual capabilities supported by each component. This matrix specifies the protocols, profiles, grants, client authentication methods, token types, protection mechanisms, endpoints, claims, operational limits, and test results supported by each party. It helps surface discrepancies early between specifications, vendor documentation, and the real behavior of the deployment environment.

OAuth 2.0 and OpenID Connect span multiple RFCs, profiles, and optional features. Two systems claiming "OAuth 2.0 support" are not necessarily compatible: one side may require PKCE `S256` while the other only supports client secrets; one may issue JWT access tokens with audiences while the other issues opaque tokens; one may offer PAR, DPoP, or mTLS while the other does not. A support matrix clarifies these conditions before writing adapters, configuring clients, or sending user data into an integration flow.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, the support matrix helps evaluate compatibility across web, mobile, services, APIs, and legacy systems using a single protocol vocabulary. It covers OAuth 2.0 authorization, OIDC authentication, tokens, sessions, consent, revocation, and defenses. The principles apply broadly and do not depend on Java, Spring, or Spring Security.

## 1. Why Build a Matrix Before Integration?

A standard name reveals only part of the contract. A vendor may claim OAuth 2.0 support while supporting only a few grants, one client authentication method, or one token format. A legacy system may support SAML 2.0 but not OIDC; a legacy API may accept API keys or session cookies without understanding bearer tokens. Without clarifying these up front, integration teams often discover missing features late in the project and end up weakening protections just to make things work.

The matrix helps answer key questions:

- Which components act as OAuth client, AS/OP, resource server, gateway, or identity broker?
- Which flows are supported for browsers, mobile apps, services, and workloads?
- Do PKCE, redirect URIs, client authentication, and the token endpoint follow the desired profile?
- Are access tokens JWT or opaque; how are audience, scope, issuer, and token type represented?
- Are JWKS, introspection, revocation, refresh token rotation, PAR, JAR, DPoP, or mTLS available?
- Are claims, consent, logout, MFA, and session semantics compatible?
- What limits apply to token lifetimes, request sizes, rate limits, clock skew, caching, or key counts?
- Which security requirements are unmet, and where can those risks be mitigated?

The matrix is also a decision-making document. It distinguishes mandatory, optional, unsupported, and unverified features. Never mark "supported" based merely on a brochure or a single happy-path test.

## 2. Defining Roles and Boundaries of Each System

Before comparing standards, document the role of each component. One product may fulfill multiple roles, yet each flow must identify which party is responsible for each step.

| Role | Primary responsibility | Questions to verify |
|---|---|---|
| OAuth client | Initiates authorization requests, receives codes/tokens, and calls APIs | Public or confidential? PKCE? Which client authentication? |
| Authorization Server (AS) | Authenticates clients, processes grants, issues tokens, and manages consent | Which grants, scopes, resources, refresh, revocation, and policies are supported? |
| OpenID Provider (OP) | AS providing OIDC functions to authenticate users | Which discovery, ID token, `nonce`, UserInfo, logout, and claims? |
| Resource server | Protects APIs and validates access tokens | JWT or introspection? How are audience/scope/actor checked? |
| API gateway | Routes, validates tokens, or enforces edge policies | Preserves original token? Token exchange? What do downstreams verify? |
| Identity broker | Connects external IdP/OIDC/SAML or directories | How are subject mapping, sessions, MFA, and logout handled? |
| Legacy application | Old app using sessions, SAML, LDAP, or custom mechanisms | Can identities be linked? Adapter available? Any unchangeable constraints? |

Sketch the trust flow before filling out the matrix. For example: browser → BFF → AS/OP → BFF → API gateway → resource server. At each hop, record credential type, issuer, recipient, verification method, and transmitted data. This prevents confusing ID tokens with access tokens or treating an application session cookie as an OAuth credential.

## 3. Support Status Conventions

Use explicit, evidence-backed statuses rather than free-form notes like "seems supported." A practical status set:

| Status | Meaning | Recording criteria |
|---|---|---|
| `REQUIRED` | Mandatory capability for the design | Approved by security/architecture requirements |
| `SUPPORTED` | Component supports and has verified it | Backed by version docs and test evidence |
| `PARTIAL` | Partially supported or conditional | Document conditions, limits, and impact |
| `UNSUPPORTED` | Component does not support it | Confirmed by docs/vendor or testing |
| `UNKNOWN` | Insufficient evidence | Needs vendor inquiry or testing |
| `NOT_APPLICABLE` | Not relevant to the role/flow in scope | Clear rationale; never used to hide gaps |
| `BLOCKED` | Unmet prerequisite dependency | Record dependency, owner, and unblocking plan |

Do not mark `SUPPORTED` simply because an endpoint exists. Verify happy paths, error paths, limits, and security configurations. If a vendor supports DPoP only at the token endpoint and not yet at the resource server, record `PARTIAL` rather than a blanket `SUPPORTED`.

Every critical cell should include fields for status, version/spec, evidence, tested environment, verifier, verification date, and limitation notes. A matrix without evidence or update dates quickly becomes stale.

## 4. Protocol and Profile Overview Matrix

Start with an overview table per component. The example below is a template to fill in, not an assertion that a specific vendor supports these features.

| Category | Capability to record | Client | AS/OP | Resource server/API |
|---|---|---|---|---|
| Protocols | OAuth 2.0, OIDC Core, SAML 2.0, SCIM | Flows used by client | Authorization/authentication protocols | Accepted tokens/profiles |
| Authorization flows | Authorization Code, Client Credentials, Device Authorization | Which grants initiated | Which grants issued | Not directly applicable, or checks resulting tokens |
| Public client | PKCE `S256`, redirect URI | Generates verifier/challenge | Enforces and verifies | Not directly applicable |
| Client authentication | `none`, client secret, `private_key_jwt`, mTLS | Methods client can use | Methods AS accepts | Token/peer validation if applicable |
| Tokens | JWT/opaque, access/ID/refresh | Parses/validates for intended purpose | Formats and claims issued | Verification method and policy |
| Key management | JWKS, `kid`, algorithms, rotation | Trusts issuer metadata | Publishes and rotates keys | Caching, refresh, and allowlists |
| Token protection | DPoP, mTLS-bound tokens | Holds keys/certificates | Binds tokens | Verifies sender proof |
| Request protection | PAR, JAR, `request_uri` | Sends pushed/signed requests | Validates and restricts URIs | Not directly applicable |
| Token lifecycle | Refresh rotation, revocation, introspection | Updates tokens atomically/safely | Supports rotation/revoke/introspect | Detects revocation |
| Identity | ID token, UserInfo, claim mapping | Validates OIDC | Issues claims | Uses only claims needed for API policy |
| Session | SSO, logout, timeouts | Terminates local session | Manages OP session | Maintains session/token state if needed |

The overview matrix is only the first layer. Follow it with detailed tables per flow and integration pair, because a capability may be supported on one endpoint but not another.

## 5. Authorization Flow and Client Type Matrix

Not every grant suits every client type. Document client type, flow, and client authentication method before implementation.

| Client type / scenario | Flows commonly considered | Capabilities to verify | Warnings |
|---|---|---|---|
| SPA running in browser | Authorization Code + PKCE | Public client, PKCE `S256`, redirect URI, CORS, refresh policy | Do not embed client secrets; browser tokens face XSS risk |
| Mobile/native app | Authorization Code + PKCE via external user-agent | Claimed HTTPS/custom scheme, browser handoff, PKCE, secure storage | Never use embedded webviews for credentials; no embedded secrets |
| Web app with BFF | Authorization Code, confidential client | Client authentication, server-side session/token store, CSRF | BFF must enforce permissions and protect proxy boundaries |
| Backend service | Client Credentials | Client authentication, audience/resource, scope, key rotation | Use only for workload permissions; never impersonate users |
| Input-constrained device | Device Authorization Grant | User code, verification URI, polling interval, expiry, `slow_down` | Guard against brute force and phishing; avoid excessive polling |
| App requiring user login | Authorization Code + OIDC | `openid`, `state`, `nonce`, ID token validation | OAuth authorization alone does not prove user identity |
| SAML-only legacy system | Identity broker/federation | SAML assertions, subject mapping, session/logout | Never convert SAML assertions into access tokens without a trust contract |

The Resource Owner Password Credentials Grant should not be used for new deployments; RFC 9700 recommends against using it. The Implicit Grant should also not be chosen for new applications; Authorization Code with PKCE is the standard direction for public clients.

## 6. PKCE, Redirect URI, and Client Authentication Matrix

These controls must be verified individually. A client might use PKCE while still leaving redirect URIs overly broad; a confidential client might authenticate with a private key while skipping `state` checks.

| Control | What client must do | What AS must do | Evidence to collect |
|---|---|---|---|
| PKCE | Generate fresh verifier, `S256` challenge | Enforce/verify verifier matches challenge | Tests with missing verifier, wrong verifier, and valid flow |
| Redirect URI | Use exact registered URI | Match per registration rules; no arbitrary redirects | Tests with altered host/path, wildcards, and open redirects |
| `state` | Generate randomly, bind to transaction, check callback | Preserve `state` in authorization response per flow | Tests with missing/wrong `state` and callback replay |
| `nonce` | Send fresh `nonce` for OIDC and verify ID token | Include matching `nonce` in ID token | Tests with wrong/missing `nonce` and token replay |
| Client authentication | Use registered method | Verify client at token/PAR endpoints | Tests with wrong credentials, key rotation, and method mismatch |
| Public client | Send no secret | Do not require secrets that cannot be kept confidential | Verify app contains no client secret |
| Confidential client | Keep credentials server-side | Accept only registered methods | Verify secrets/private keys never appear in browsers/logs |

If an AS permits omitting PKCE for public clients, document it as a blocker or risk to address. Never downgrade to `plain` solely because an older SDK lacks `S256` support without an approved security decision.

## 7. Token and Claim Matrix

Token format is a major compatibility boundary. An API might understand only JWTs while the AS issues opaque tokens; a client might attempt to parse claims from an access token even though the format is not meant for clients.

| Attribute | JWT access token | Opaque access token | ID token |
|---|---|---|---|
| Purpose | Call APIs | Call APIs | Verify OIDC login |
| Recipient | Resource server / audience | Resource server | OIDC client / client ID audience |
| Verification | Signature, issuer, audience, expiration, profile | Introspection or AS-published mechanism | Signature and OIDC Core rules |
| Claims to inspect | `iss`, `aud`, `exp`, scope, client/subject per profile | `active`, audience, scope, expiry, and returned metadata | `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`, `azp` where applicable |
| Should client parse? | Do not assume; depends on profile and purpose | No | Yes, but must verify before trusting |
| Use as API bearer credential? | Yes, if matching token/profile/audience | Yes, per opaque token mechanism | No |

The matrix must specify which claims an access token contains, which are mandatory, data types, custom claim namespaces, and semantics of `sub`, `client_id`, `scope`, `aud`, `act`, or `cnf`. Do not simply write "JWT support."

### Audience and resource matrix

| API | Resource identifier | Expected audience | Minimum scope | Multi-audience allowed? |
|---|---|---|---|---|
| Profile API | `https://api.example.org/profile` | Same resource identifier | `profile.read` | No, unless explicitly decided |
| Orders API | `https://api.example.org/orders` | Same resource identifier | `orders.read` | No, unless explicitly decided |
| Payments API | `https://api.example.org/payments` | Same resource identifier | `payments.read` / `payments.write` | Usually keep separate |

The identifiers in the table are examples. Use actual resource identifiers registered with the AS. An API must reject tokens whose audience is not meant for it; sharing an issuer or signing key does not make a token valid across all APIs.

## 8. Token Signing, JWKS, and Algorithm Matrix

For JWTs, verify algorithms, key types, JWKS sources, and key rotation procedures.

| Item | Verification questions | Minimum tests |
|---|---|---|
| Signing algorithm | Which algorithms does the AS sign access/ID tokens with? | Allowlisted algorithms succeed; non-allowlisted algorithms are rejected |
| Key type | RSA, EC, or OKP? | Mismatched key types are rejected |
| `kid` | Is it unique within the issuer? | Unknown `kid` triggers controlled refresh |
| JWKS URI | Which trusted discovery/config source provides it? | Never fetch arbitrary `jku`/`x5u` from tokens |
| Rotation | How long do old and new keys overlap? | Tokens signed with new keys verify after refresh |
| Cache | TTL, refresh rate, outage policy? | JWKS outages never disable signature verification |
| Issuer | How is `iss` exact-matched? | Tokens from other issuers are rejected |
| Token type | Is `typ=at+jwt` or a type profile used? | ID tokens are rejected as access tokens |
| Clock skew | What skew tolerance is permitted? | Boundary tests on `exp`, `nbf`, and `iat` |

Verifiers should enforce per-issuer and per-token-purpose algorithm allowlists. Never let `alg` in the JWT header dictate the algorithm or key type; never fall back between HMAC and RSA/ECDSA. Partition JWKS caches by issuer, not just by `kid`.

## 9. Token Protection Matrix: PAR, JAR, DPoP, and mTLS

Advanced protections are not uniformly supported everywhere. Specify exact endpoints, client types, and token types covered.

| Mechanism | Goal | Client | AS/OP | Resource server |
|---|---|---|---|---|
| PAR (RFC 9126) | Push authorization request over back channel, receive short-lived request URI | Sends authenticated request, uses handle before expiry | Validates and stores request, binds to client | Not directly applicable |
| JAR (RFC 9101) | Protect authorization request with a JWT Request Object | Builds/signs Request Object per profile | Verifies signature, issuer, audience, expiry, and policy | Not directly applicable |
| DPoP (RFC 9449) | Bind tokens to public key and per-request proof | Holds private key, generates fresh proofs | May bind authorization/token to key | Verifies proof, `ath`, `htm`, `htu`, `nonce`, and `cnf.jkt` |
| mTLS (RFC 8705) | Authenticate client and bind tokens to certificate | Holds certificate/private key | Verifies certificate and issues bound tokens | Verifies certificate binding per profile |
| PKCE (RFC 7636) | Prevent authorization code interception | Generates verifier/challenge | Verifies verifier during code exchange | Not directly applicable |

A single `SUPPORTED` entry for DPoP is insufficient. Confirm which endpoints (authorization/token) support DPoP, whether `token_type=DPoP` is issued, whether `cnf.jkt` is embedded, which resource servers verify proofs, and whether `nonce` and replay detection work. Similarly, mTLS support for client authentication does not mean access tokens are certificate-bound.

## 10. Token and Session Lifecycle Matrix

Token issuance is only part of the integration. Verify refresh, rotation, revocation, introspection, logout, and behavior when accounts or consent change.

| Capability | Verification questions | Impact if missing |
|---|---|---|
| Access token lifetime | Can lifetimes be configured per client/resource/scope? | Hard to balance security and UX |
| Refresh token | Which client types receive them? Are absolute/idle limits enforced? | Sessions may last too long or force frequent logins |
| Rotation | Does each refresh issue a successor and consume the old token? | Copied tokens are hard to detect |
| Reuse detection | Does reusing a predecessor get detected and revoke the token family? | Attackers can keep refreshing |
| Revocation (RFC 7009) | Which token types does the endpoint accept and what is the revocation scope? | Logout/compromise cannot stop new token issuance |
| Introspection (RFC 7662) | Do APIs check `active` and audience? | Opaque tokens are hard to verify or revoke quickly |
| Logout | Are RP-initiated/front-channel/back-channel supported? | OP and RP sessions can drift out of sync |
| Consent revocation | When a user revokes consent, which tokens/families are affected? | Old permissions may persist |
| Session timeout | Are idle and absolute timeouts separated? | Sessions can persist indefinitely |
| Account disable | How are active tokens/sessions handled? | Disabled accounts may retain access |

In particular, revoking a refresh token does not guarantee already-issued JWT access tokens become invalid immediately. If an API checks only signatures and `exp`, tokens remain usable until expiration. The matrix must record actual revocation lag, introspection caching, and compensating controls.

## 11. OIDC Matrix: Discovery, ID Token, and UserInfo

When integrating OIDC, inspect discovery metadata and claim semantics—not just `/authorize` and `/token`.

| Item | What to verify |
|---|---|
| Discovery | `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `userinfo_endpoint`, `end_session_endpoint` if present |
| Supported response types | Authorization Code and response types actually used by clients |
| Supported scopes | `openid`, `profile`, `email`, and custom scopes |
| ID token signing alg | Signing algorithms and client-side allowlist |
| Claims | `sub`, `iss`, `aud`, `exp`, `iat`, `nonce`, `auth_time`, `acr`, `amr`, `azp` where applicable |
| UserInfo | Bearer access token usage, subject consistency between UserInfo and ID token |
| `prompt`/`max_age` | Login, consent, and reauthentication behavior |
| Logout | Endpoint, post-logout redirect URI, `state`, and session semantics |
| Pairwise subject | Is `sub` stable per sector/client or does it vary across clients? |
| Claim release | Which claims always appear vs. require consent or specific scopes? |

Do not assume `email` is always present, unique, or verified. Never use email as an account-linking key when the system needs a stable subject and secure account-linking rules. `sub` is scoped per issuer; cross-issuer mapping must be explicitly governed.

## 12. Claim Mapping and Legacy Systems Matrix

When connecting directories, SAML IdPs, or legacy apps, build a mapping table between source identities and target claims/tokens.

| Source attribute | Target claim/attribute | Mapping rule | Risks to address |
|---|---|---|---|
| Directory object ID | `sub` or external ID | Use stable, non-reusable identifier | Mutated or reused IDs |
| Email | `email` | Normalize; determine `email_verified` from trusted source | Changed or unverified emails |
| Group | Role/entitlement claim | Map via allowlist and policy | Legacy groups holding overly broad rights |
| Department/organization | Tenant/org claim | Verify source and membership | Tenant spoofing / cross-tenant access |
| SAML NameID | External subject mapping | Specify format, issuer, and persistent/transient semantics | Transient NameIDs unsuitable as long-term IDs |
| Legacy role | API permission/scope | Translate through approved policy | Equating UI roles with API permissions |

Do not map every directory group directly into an OAuth scope. Scopes represent permissions granted by the AS to a client/resource per policy; groups represent membership or identity attributes. Use an authorization policy layer to convert memberships into API permissions in a controlled way.

### Account linking

If a person holds accounts across multiple IdPs, never link them automatically merely because their email matches. Verify issuer, subject, email verification status, proof of ownership of both accounts, and audit logs. Otherwise, an attacker could take over accounts via matching emails or stale directory entries.

## 13. Consent and Claim Release Matrix

Consent is more than a UI screen. Confirm how the AS records granted rights per client/resource, how revocation works, and how scope changes affect older tokens.

| Question | Details to record |
|---|---|
| Consent required? | By client, scope, resource, user, or organization policy |
| Consent granularity | By individual scope, scope group, resource, or purpose |
| Remember consent | Retention duration and re-prompt triggers |
| Admin consent | Who can grant organization-wide permissions? |
| Claim release | Which claims are returned per scope/consent? |
| Revocation | Where do users/admins revoke consent, and which families/sessions are affected? |
| Scope change | Does adding/removing scopes require fresh consent or authorization? |
| Audit | Are grantor/revoker, client, scope, resource, and timestamp logged? |

If a legacy system lacks granular consent, record the limitation and consider a broker/policy layer. Never assume user login implies approval for every API permission.

## 14. Operational Endpoint and Protocol Matrix

For each endpoint, record environment URLs, HTTP methods, authentication, TLS, request/response schemas, timeouts, rate limits, and error semantics.

| Endpoint | Method | What to record in the matrix |
|---|---|---|
| Authorization | Browser redirect/GET per profile | Response types, scopes, resource, `state`, `nonce`, PKCE/PAR/JAR |
| Token | POST back-channel | Grant types, client authentication, PKCE, DPoP/mTLS, error responses |
| PAR | POST | Client authentication, request fields, `request_uri`, `expires_in`, rate limits |
| JWKS | GET | Cache headers, key formats, `kid`, rotation, outage behavior |
| UserInfo | GET/POST per OIDC | Bearer access token, claims, subject consistency, errors |
| Introspection | POST | Client authentication, token type hints, `active`, cache policy |
| Revocation | POST | Token types, client authentication, idempotency semantics |
| Discovery | GET | Issuer metadata, supported algorithms, endpoint updates |
| Logout | Per deployed profile | RP-initiated/front/back-channel, redirects, `state`, session behavior |

An endpoint existing does not mean it is enabled for your client or strictly standard-compliant. Check discovery metadata, client registration, and real-environment tests.

## 15. Error, Retry, and Operational Limit Matrix

Compatibility also depends on how both sides handle errors and limits. Document both standard error codes and provider-specific errors.

| Scenario | Behavior to verify | What client/API should do |
|---|---|---|
| `invalid_request` | Missing/invalid parameter or malformed request | Fix the request; do not retry identically |
| `invalid_client` | Client authentication failed | Check registration/credentials; do not retry continuously |
| `invalid_grant` | Code/refresh token invalid, expired, or already used | Stop retrying old credential; run new authorization if needed |
| `invalid_scope` | Scope not permitted | Request policy-compliant scopes |
| `unauthorized_client` | Client not permitted for grant/response type | Update registration per approval |
| `unsupported_grant_type` | AS does not support the grant | Choose a supported flow; do not emulate another flow |
| `use_dpop_nonce` | Server requires a DPoP nonce | Generate a fresh proof with the nonce; cap retries |
| `slow_down` | Device flow polling too frequent | Increase interval per protocol rules |
| `temporarily_unavailable` | Service temporarily unavailable | Backoff with jitter and bounded deadline |
| Unknown JWKS `kid` | Key not yet in cache | Controlled JWKS refresh, then reject if still missing |

Also record connect timeouts, read timeouts, rate limits, request size limits, redirect counts, clock skew, cache durations, and concurrency limits. Never retry authentication or replay errors indefinitely; never disable security checks to work around an outage.

## 16. Assessing Legacy Systems

Legacy systems may not support modern OAuth/OIDC. The matrix classifies what can integrate directly, what needs an adapter/broker, and what is a blocker.

| Legacy mechanism | Possible approach | Limits/risks to document |
|---|---|---|
| SAML 2.0 | Use identity broker for authentication/federation | Assertion audience, recipient, expiry, replay, NameID, and logout semantics |
| LDAP/directory bind | Use as identity source via IdP/broker | Never turn LDAP bind into an API access token; protect passwords and LDAP channel |
| Custom session cookie | BFF or gateway can maintain sessions per contract | CSRF, session fixation, cookie scope, logout, and session revocation |
| API key | May keep temporarily for legacy integrations within narrow bounds | Hard to represent user delegation, rotation, audience, and granular scopes |
| Basic authentication | May require temporary adapter if irreplaceable immediately | Long-lived credentials, replay across TLS termination, and secret management |
| Internal identity headers | Use only across an authenticated, integrity-protected trust boundary | Header spoofing, proxy trust, and confused deputy |
| Proprietary token | Needs an adapter validating against a governed specification | Non-standard keys, algorithms, expiry, audience, replay, and revocation |

Never convert legacy credentials into OAuth tokens simply by copying usernames/roles into a JWT. The adapter must validate the source credential, map subject and permissions per policy, issue tokens with proper audience/lifetime, and emit audit logs. If origin or permissions cannot be proven, do not issue a token.

### Step-by-step migration plan

1. Inventory existing applications, user populations, APIs, credentials, and sessions.
2. Identify the authoritative identity source and authorization source.
3. Choose a broker/adapter or direct upgrade based on standard capabilities.
4. Design subject mapping, group/role mapping, and account linking.
5. Define token audiences, scopes, lifetimes, and revocation semantics.
6. Run in parallel in test environments with negative test cases.
7. Migrate a small cohort of clients/APIs while monitoring errors and audits.
8. Gradually revoke legacy credentials and retire old paths under a rollback-capable plan.

Do not let compatibility modes live indefinitely. Every exception needs an owner, rationale, scope, compensating controls, and review date.

## 17. From Matrix to Architectural Decisions

After gathering status, turn the matrix into concrete decisions. Categorize every security requirement:

- **Must-have:** integration cannot proceed without it, such as Authorization Code + PKCE `S256` for public clients.
- **Should-have:** required unless an approved exception exists, such as refresh token rotation or sender constraints when issuing refresh tokens to public clients.
- **Conditional:** applies only in specific architectures, such as mTLS for workloads with PKI.
- **Optional:** improves operations or UX but is not an integration gate.
- **Legacy exception:** temporarily accepted with an owner, expiry, and compensating controls.

Example decisions:

| Requirement | System status | Decision |
|---|---|---|
| Public client uses PKCE `S256` | AS supports only PKCE `plain` | Blocker; do not downgrade standards to proceed |
| API validates audience | Legacy API checks only signature | Blocker, or place behind a controlled gateway/adapter with an API fix plan |
| Opaque token introspection | AS exposes endpoint, API not yet integrated | `PARTIAL`; implement introspection or switch token profile |
| DPoP | AS supports it, API does not verify proofs | Do not claim end-to-end sender-constrained; tokens remain unprotected at resource server |
| Fast logout | AS revokes refresh tokens, API caches JWTs long-term | Document that access tokens stay valid until `exp`; shorten lifetime or add state checks |
| Legacy SAML | Broker supports SAML but claim mapping unverified | `BLOCKED` for production until mapping and account linking are tested |

Never trade off a mandatory control for an unrelated feature. For instance, CORS does not replace audience validation; TLS does not replace PKCE; client secrets do not replace user authorization; UI logout does not replace token revocation.

## 18. Layered Compatibility Testing

A reliable matrix requires multi-layer testing, not just checking that endpoints return HTTP `200`.

### Layer 1: Discovery and registration

- Issuer metadata is accurate and stable.
- Endpoints and JWKS URI match trusted configuration.
- Client registration has proper redirect URIs, grants, scopes, and authentication methods.
- Key/algorithm allowlists are enforced.

### Layer 2: End-to-end flows

- Authorization Code + PKCE succeeds.
- Callback `state` mismatch is rejected.
- ID token `nonce` mismatch is rejected.
- Unregistered redirect URI is rejected.
- Expired/used code cannot be exchanged again.
- Client secret is never sent from browser public clients.

### Layer 3: Tokens and APIs

- JWT with wrong signature, wrong issuer, wrong audience, or expired is rejected.
- ID tokens are not accepted by APIs as access tokens.
- Missing scope produces appropriate denial.
- Opaque tokens are introspected and verified for `active` and audience.
- Multi-tenant/object-level authorization is tested.

### Layer 4: Lifecycle and operations

- Refresh rotation and reuse detection.
- Revocation and propagation lag at APIs.
- RP/OP logout per profile.
- JWKS key rotation and unknown `kid` handling.
- Clock skew, outages, timeouts, rate limits, and retries.
- Audit logs contain no credentials.

### Layer 5: Negative/security tests

- Token substitution between two APIs.
- Open redirects and SSRF via request URIs.
- Algorithm confusion and key source injection.
- DPoP proof replay/wrong key if supported.
- CSRF/XSS for browser/BFF.
- Device code brute force/polling abuse if Device Authorization Grant is supported.
- Identity header spoofing and confused deputy in downstreams.

## 19. Support Matrix Template to Fill In

Copy the following table into your integration dossier. Every row should have status, evidence, and an owner.

| Category | Criterion | Status | Evidence/version | Owner | Notes/limits |
|---|---|---|---|---|---|
| Discovery | OIDC discovery metadata | `UNKNOWN` | Unverified | Identity team |  |
| Flow | Authorization Code | `UNKNOWN` | Unverified | Client team |  |
| Flow | Client Credentials | `UNKNOWN` | Unverified | Platform team |  |
| Public client | PKCE `S256` required | `UNKNOWN` | Unverified | Identity team |  |
| Client auth | `private_key_jwt`/mTLS/secret | `UNKNOWN` | Unverified | Identity team |  |
| Request | PAR/JAR | `UNKNOWN` | Unverified | Identity team |  |
| Token | JWT/opaque access token | `UNKNOWN` | Unverified | API team |  |
| Token | Audience/resource indicator | `UNKNOWN` | Unverified | API team |  |
| Key | JWKS/algorithm/key rotation | `UNKNOWN` | Unverified | Identity team |  |
| Lifecycle | Refresh rotation/reuse detection | `UNKNOWN` | Unverified | Identity team |  |
| Lifecycle | Revocation/introspection | `UNKNOWN` | Unverified | API team |  |
| Sender constraint | DPoP/mTLS-bound token | `UNKNOWN` | Unverified | Security team |  |
| Identity | ID token/claim mapping/UserInfo | `UNKNOWN` | Unverified | Identity team |  |
| Session | SSO/logout/timeouts | `UNKNOWN` | Unverified | App team |  |
| Legacy | SAML/LDAP/session adapter | `UNKNOWN` | Unverified | Integration team |  |
| Operations | Rate limits/clock skew/outage behavior | `UNKNOWN` | Unverified | Platform team |  |

Never leave `UNKNOWN` in production without a decision. Every `UNKNOWN` must resolve to `SUPPORTED`, `PARTIAL`, `UNSUPPORTED`, `BLOCKED`, or `NOT_APPLICABLE` backed by evidence.

## 20. Evidence Record Template per Capability

For each critical row, keep a compact evidence record:

```text
Capability: Authorization Code + PKCE S256
Component: Authorization Server A
Version / environment: staging, build or product version
Status: SUPPORTED
Specification/profile: RFC 6749 + RFC 7636 + RFC 9700
Configuration: public client, exact redirect URI, S256 required
Positive evidence: valid code + verifier returns token
Negative evidence: missing/wrong verifier rejected
Operational limits: code lifetime, token endpoint rate limit
Owner: Identity Platform
Verified at: YYYY-MM-DD
Next review: YYYY-MM-DD
Exceptions: none
```

Never place secrets, real tokens, or personal data in evidence records. Use test tokens, test clients, and synthetic data. Store redacted responses, request IDs, environment versions, and test outcomes.

## 21. Versions, Standards Changes, and Compatibility Management

Standards and products evolve over time. A working integration can break when an AS changes signing algorithms, JWKS URIs, claim mappings, redirect policies, or token lifetimes. Manage the matrix as a living artifact.

Change management workflow:

1. Monitor RFC/profile revisions and vendor release notes.
2. Record versions/builds of the AS, client SDKs, gateways, and resource servers.
3. Log changes to endpoints, algorithms, claims, grants, or token lifetimes.
4. Analyze impacted components and flows.
5. Run positive/negative regression tests in staging.
6. Update the matrix and evidence prior to production rollout.
7. Deploy in waves with telemetry and rollback readiness.
8. Retire compatibility modes/legacy exceptions once no longer needed.

Do not write simply "OAuth 2.0 version." OAuth 2.0 is a framework extended by numerous RFCs; enumerate the actual profiles and extensions used, such as PKCE RFC 7636, PAR RFC 9126, JAR RFC 9101, DPoP RFC 9449, mTLS RFC 8705, or Token Exchange RFC 8693.

## 22. Common Mistakes When Building a Matrix

| Mistake | Consequence | Fix |
|---|---|---|
| Writing "OAuth 2.0 supported" without listing grants | Clients select flows unsupported by the AS | Enumerate grants per client type and endpoint |
| Assuming OIDC support means every claim is supported | Apps depend on unguaranteed claims | Document claims, scopes, optionality, and semantics |
| Marking DPoP supported when only the AS supports it | APIs still accept bearer tokens without proof | Verify end-to-end from token issuance to resource server |
| Treating a revocation endpoint as instant logout | JWTs may remain valid until expiry | Measure propagation/caching and record actual lag |
| Skipping negative cases | System only works on happy paths | Test wrong issuer/audience/scope/state/nonce/key/replay |
| Mixing client secrets and public clients | Secrets leak in browsers/mobile apps | Separate registrations and authentication methods |
| Omitting versions/evidence | Matrix cannot be reproduced or audited | Record versions, environments, dates, and test artifacts |
| Using `NOT_APPLICABLE` to hide missing capabilities | Risks go unaddressed | Require rationale and an approver |
| Mapping groups directly to scopes | Directory privileges expand unintentionally | Use controlled authorization policies |
| Omitting legacy session/logout semantics | Cross-system sessions fall out of sync | Verify timeouts, revocation, and federation behavior |
| Leaving blockers without owners | Integration stalls or exceptions persist forever | Assign owners, deadlines, and resolution decisions |

## 23. Pre-Integration Checklist

- Are the OAuth/OIDC roles of every component clearly defined?
- Is there a flow and trust-boundary diagram covering browser, mobile, BFF, AS/OP, and APIs?
- Have client types and grant types been chosen for each exact use case?
- Is Authorization Code + PKCE `S256` supported and verified for public clients?
- Do redirect URIs, `state`, `nonce`, and client authentication have dedicated matrix checks?
- Are token format, token type, issuer, audience, scopes, and claim semantics clear?
- Have JWKS, algorithms, key types, caching, and rotation been verified?
- Have PAR/JAR, DPoP/mTLS, introspection, and revocation been verified end-to-end if required?
- Are refresh rotation, reuse detection, logout, consent revocation, and account disabling behaviors clear?
- Have claim mapping, subject stability, account linking, and tenant mapping been approved?
- Are legacy SAML/LDAP/session/API key adapters and their limitations documented?
- Are error codes, retries, timeouts, rate limits, clock skew, and outage behaviors clear?
- Is there test evidence for positive, negative, lifecycle, and security cases?
- Does every `UNKNOWN`, `PARTIAL`, `UNSUPPORTED`, or `BLOCKED` item have an owner and decision?
- Are versioning, regression, rollout, and rollback plans in place?
- Do legacy exceptions have scope, compensating controls, owners, and expiration dates?

## 24. Reference Standards

- **OAuth 2.0 – RFC 6749:** authorization framework, clients, grants, and token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** current OAuth security recommendations.
- **OpenID Connect Core 1.0:** authentication, ID tokens, UserInfo, and claims.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** authorization code protection for public clients.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** JWT access token profile.
- **OAuth 2.0 Token Introspection – RFC 7662:** opaque token status verification.
- **OAuth 2.0 Token Revocation – RFC 7009:** token revocation.
- **Pushed Authorization Requests (PAR) – RFC 9126:** pushing authorization requests over the back channel.
- **JWT-Secured Authorization Request (JAR) – RFC 9101:** protecting authorization requests with JWTs.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** binding tokens to client keys.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** client authentication and certificate-bound tokens.
- **OAuth 2.0 Token Exchange – RFC 8693:** delegation and downstream-targeted tokens.
- **OAuth 2.0 Resource Indicators – RFC 8707:** specifying target resource servers for tokens.
- **OAuth 2.0 for Native Apps – RFC 8252:** OAuth guidance for native applications.

A solid support matrix turns a vague "OAuth/OIDC supported" claim into a verifiable integration contract. Document roles, flows, client types, tokens, claims, keys, endpoints, lifecycles, legacy mappings, and operational limits; back every critical capability with positive/negative evidence, versions, an owner, and a verification date. Only begin production integration when mandatory requirements are confirmed or exceptions have explicit decisions, compensating controls, and clear deadlines.
