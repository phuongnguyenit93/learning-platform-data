# Audience and scope limit the impact of exposure

A Bearer access token is accidentally written into an application log. An attacker reads the log and tries sending the token to several APIs. If the token has only `aud = orders-api` and `scope = orders.read`, the payments API must reject it due to the **wrong audience**; the orders API must deny approval operations due to **missing scope**. Nevertheless, the attacker **can still read whichever orders the token actually holds read permission for**, as long as the token remains valid and lacks sender binding. This is a vital boundary: **audience and scope narrow the blast radius, they do not prevent replay of an exposed Bearer token**.

This lesson belongs to the **Bearer security** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It explains the trust model when tokens are stolen, how to design audience and scope under least privilege in OAuth 2.0/OIDC, validating JWT and opaque tokens at resource servers, combining resource-level authorization, revocation, secure storage, DPoP/mTLS, and incident response.

## 1. Understanding the real risk of an exposed Bearer token

A **Bearer token** is a credential that any holder can present to access resources within granted permissions. With pure Bearer tokens, the resource server (RS) does not require extra cryptographic proof that the sender is the original client issued the token.

Places where tokens can leak include:

- The `Authorization` header captured by reverse proxies, gateways, tracing, APM, or error reporting.
- Tokens placed into URL queries, browser history, `Referer`, analytics, or screenshots.
- Malicious JavaScript via XSS reading tokens from JS-accessible storage.
- Compromised client apps, extensions, devices, or servers.
- Tokens accidentally forwarded to untrusted APIs, third parties, webhooks, or services.

If an attacker obtains the **raw Bearer token string**, an unguessable, long token with a valid JWT signature can still be reused. **High entropy resists guessing unknown tokens; signatures resist tampering; neither proves the current presenter is the legitimate subject.**

### Factors determining the scope of damage

You can picture the exploitable scope as conditions that must hold simultaneously:

```text
A request can execute when all hold simultaneously:
  token is unexpired/active and accepted by the resource server
  AND the resource server belongs to the permitted audience
  AND the token contains the scope required for the action
  AND the principal passes resource/tenant permission policies
  AND any sender-binding and other constraints (if present) pass
```

Audience and scope are **two narrowing layers** in this chain. They are not the entire chain. With opaque access tokens, the AS can check the token via introspection; with JWT access tokens, the RS can verify signatures/claims locally. Either way, a still-valid Bearer token can be replayed within its bounds.

## 2. Audience restricts where a token is accepted

**Audience** (typically the `aud` claim in JWTs) identifies the intended recipients of a token. For access tokens, audience usually binds the token to one or more **resource servers/APIs**, not automatically to a user ID or application client ID.

Suppose a system includes:

| Component | Illustrative identifier | Role |
|---|---|---|
| Authorization Server (AS) | `https://id.example.test` | Issues and manages tokens |
| OAuth client | `shop-web` | Application using tokens |
| Orders API | `orders-api` | Reads and manages orders |
| Payments API | `payments-api` | Processes payments |
| Reports API | `reports-api` | Exports reports |

An illustrative JWT payload for an access token dedicated to the Orders API:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410900
}
```

The timestamps illustrate a 900-second duration; the JSON snippet **is not a complete signed JWT**.

- `orders-api` may continue validating the token if issuer, signature/state, token type, and timestamps align.
- `payments-api` must **reject** this token because `aud` does not contain its audience.
- `reports-api` must also **reject** it as an unintended recipient.

**Mandatory condition:** every API must validate its own audience. Putting `aud` in the token without checking it at the resource server **creates no security boundary**.

### Audience is not arbitrary hostname matching

An audience can be a logical identifier `orders-api` or a resource URI like `https://api.example.test/orders` per contract. Do not treat these as equivalent automatically:

```text
orders-api
orders-api-v2
https://api.example.test/orders
https://api.example.test/orders/
```

In JWTs, `aud` can be a string or an array of strings. Verification must compare **exact, case-sensitive values**, without unspecified prefixes, substrings, or wildcards.

### Why can multiple audiences increase damage?

A token with:

```json
{
  "aud": ["orders-api", "payments-api"],
  "scope": "orders.read payments.charge"
}
```

can be accepted at **both APIs** if each accepts that multi-audience token and remaining checks pass. If leaked, the attacker gains more targets to probe.

Multiple audiences **do not inherently violate JWT specs**. Yet if the architecture has no need to share a single credential across multiple RSs, issuing **narrow per-API audience tokens** reduces the blast radius. APIs can pick one of two clear policies:

1. Accept if the `aud` set contains the API's exact identifier.
2. Accept only tokens carrying solely this API's audience, when AS and RS agree on that contract.

Never unilaterally adopt a stricter rule that silently breaks valid AS flows, and never allow multi-audience tokens by default merely because the signature verifies.

## 3. Scope restricts what a token can be used to do

**Scope** is the permission boundary the AS grants an access token under OAuth 2.0. Exact scope names are system-defined; for instance:

| Scope | API-level permission granted | What must **not** be inferred |
|---|---|---|
| `orders.read` | Permits evaluating order read operations. | Does not allow reading orders of all users/tenants. |
| `orders.write` | Permits evaluating order create/update operations. | Does not allow approving or deleting orders. |
| `orders.approve` | Permits evaluating approval operations. | Does not bypass monetary limits or approver assignment rules. |
| `payments.read` | Permits evaluating payment data queries. | Does not allow executing payments. |
| `payments.charge` | Permits evaluating payment creation operations. | Does not bypass fraud checks, limits, or data ownership. |

The names in the table are **examples of system permission contracts**, not a mandatory OAuth 2.0 scope set.

If an attacker steals only a token carrying `orders.read`, `POST /orders/42/approve` must still be denied when the endpoint requires `orders.approve`. Still, **reading data** within the granted scope can be severe; read-only scopes do not equate to low risk.

### Requested scope is not granted scope

A client may request:

```http
GET /authorize?...&scope=openid%20orders.read%20orders.approve HTTP/1.1
Host: id.example.test
```

The AS may grant only `orders.read` due to client/user/grant policy. Both client and RS must rely on the **actually granted scope**, not what the client requested.

Illustrative token response:

```json
{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

In OIDC, the `openid` scope requests protocol login and **does not** grant business API permissions. ID tokens let clients verify identity; **never** use an ID token as an API access token merely because it contains `sub`, roles, or other claims.

### Never infer permissions from scope substrings

For a token containing `orders.read-all`, never use substring matching to conclude it holds `orders.read`:

```java
// Insecure: returns true for "orders.read-all".
boolean wrong = scopeString.contains("orders.read");

// Correct when parsed into a scope set from a verified token.
boolean allowed = grantedScopes.contains("orders.read");
```

Under common OAuth 2.0/RFC 9068 JWT access token conventions, scopes are case-sensitive space-delimited tokens. Some ASs use alternative claims like `scp` with their own schema; the resource server must parse according to the agreed profile.

## 4. Upon exposure: comparing blast radius per token

Assume three APIs properly enforce audience and scope, while an attacker holds an unexpired Bearer token string. These examples **describe only what passes audience/scope checks**; object and state permissions still apply.

| Leaked token | Audience | Scope | What the attacker can try | What audience/scope blocks |
|---|---|---|---|---|
| T1 | `orders-api` | `orders.read` | Read orders the token is authorized to read. | Charges on `payments-api`; order approvals lacking scope. |
| T2 | `orders-api` | `orders.read orders.write` | Read or modify data within permissions. | Calls to Payments API; `orders.approve` if separate scope is needed. |
| T3 | `payments-api` | `payments.read` | Read permitted payment info. | Calling Orders API; creating charges lacking `payments.charge`. |
| T4 | `["orders-api","payments-api"]` | `orders.read payments.charge` | Attempt actions on both Orders and Payments when multi-audience is accepted. | Operations ungranted by scope or policy. |
| T5 | `orders-api` | `orders.approve` | Attempt order approval; may still hit role/limit blocks. | `payments.charge` actions on Payments API. |

Three observations emerge:

- **Narrow audience limits where a credential is accepted.** Tokens for Orders API cannot be used at Payments API.
- **Narrow scope limits action categories.** Read-only tokens cannot write, approve, or delete.
- **Object authorization limits the exact dataset.** Tokens with `orders.read` cannot cross tenant/owner/ACL lines in properly designed APIs.

Never assume `orders.read` is always less dangerous than `orders.write`: reading PII, payment details, or internal reports can have severe impact without mutating a single record.

## 5. Combining both layers to shrink the "blast radius"

*Blast radius* is the set of systems, actions, and data exposed after an incident. For an exposed token, it can be summarized loosely as:

```text
Potential exploitation scope =
  Resource servers accepting the token
  ∩ actions permitted for consideration by scope
  ∩ records/tenants satisfying permission policies
  ∩ window during which the token remains valid
  ∩ presentation constraints the attacker can satisfy
```

This is a mental model of **conjunctive conditions**, not a probabilistic risk formula.

```mermaid
flowchart TD
    L[Exposed Bearer token] --> API{Is resource server in aud?}
    API -- No --> X[Reject: token not meant for this API]
    API -- Yes --> V{Valid issuer, type, status, and lifetime?}
    V -- No --> Y[Reject credential]
    V -- Yes --> SC{Has scope for action?}
    SC -- No --> Z[Deny operation for missing permission]
    SC -- Yes --> OB{Principal permitted on specific resource?}
    OB -- No --> D[Deny out-of-scope data]
    OB -- Yes --> R[Bearer token can still be exploited]
```

With pure Bearer tokens, an attacker clears the final checks if the token stays valid and granted permissions are broad. Stopping **credential reuse by another party** requires extra measures such as sender-constrained access tokens (DPoP/mTLS), anomaly monitoring/detection, short lifetimes, and revocation.

**Separate two incident types:**

1. **Token leakage:** exposure of one or more credential strings; usually requires revoking tokens/grants and reviewing active permissions.
2. **Signing key compromise:** exposure of the AS's JWT private signing key; enables minting arbitrary forged tokens, far wider in impact, requiring key and issuer remediation.

Never rotate system-wide signing keys as a knee-jerk reaction to **a single leaked access token** if the signing key itself is uncompromised; responses must fit the incident's root cause.

## 6. Token issuance: picking exact resources and needed scopes

Limiting damage must start **at the authorization server and client**, not wait until a resource server rejects calls.

### Issuance principles

1. **Specify target resources deliberately.** Clients ask for tokens scoped to the API actually needed, not a "whole-system token."
2. **Scope to the functional workflow.** An order-viewing screen needs `orders.read`, not `orders.approve` by default.
3. **The AS governs granted permissions.** The AS never grants scopes blindly because a client requested them; check client, grant, consent/policy, and constraints.
4. **Do not merge audiences by default.** When a client calls two independent APIs, prefer separate audience- and scope-specific tokens over one multi-audience token.
5. **Risk-appropriate lifetimes.** Sensitive tokens need narrow scope and short lifetimes; consider reauthentication or step-up authorization when needed.
6. **Service identity differs from user identity.** `client_credentials` tokens represent a service client per contract, never carrying end-user privileges automatically.

OAuth 2.0 **Resource Indicators** (RFC 8707) defines the `resource` parameter so clients identify the target resource expecting the access token:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.test%2Forders&scope=orders.read
```

This example shows only the core parameters, **omitting client authentication** required by the AS (such as client secret, `private_key_jwt`, or mTLS). The AS must support RFC 8707 for `resource` to carry protocol semantics. Actual resource identifiers must match the AS/RS contract; never assume they automatically equal an arbitrary `aud` string.

If the Orders API calls the Payments API on a client/user's behalf, it must not simply forward the `aud=orders-api` token to Payments. Use an appropriate grant, token exchange (RFC 8693 when supported by the AS), or authorized service-to-service issuance to get a token **tailored for `payments-api`**.

### Conditional downscoping

Clients can be designed to request a **narrower-permission** token for short tasks rather than holding a broad-privilege token. However, OAuth 2.0 **does not let clients self-downgrade/alter scopes or audiences by modifying a token**. Issuing a narrower token must be supported and validated by the AS through a legitimate flow; the resource server still verifies the new token.

## 7. How must the resource server check aud and scope?

A stolen token can still have a **valid signature and remain unexpired**. Hence the RS must never skip any validation step.

### JWT access tokens

For JWT access tokens, the RS should verify:

- **Issuer:** `iss` belongs to the allowed issuer list. Never trust an arbitrary issuer asserted by the token.
- **Keys and signature:** JWKS tied to the trusted issuer; signing algorithm on an allowlist; never blindly follow `alg`, `kid`, or `jku` supplied in the token to swap key sources.
- **Token type:** JWT matches the access-token profile; never accept an OIDC ID token just because the same issuer signed it. RFC 9068 describes `typ` such as `at+jwt` for JWT access token profiles.
- **Lifetimes:** `exp`, `nbf` if present, and profile timing rules; small controlled clock skew.
- **Audience:** `aud` contains the exact value permitted at this RS, with explicit rules for multi-audience tokens.
- **Scope:** extracted from the profile-compliant verified claim, split into discrete values, and matched exactly.
- **Business permissions:** verify tenant/owner, roles, state, limits, and delegation relationships.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client or token holder
    participant O as Orders API
    participant P as Payments API
    C->>P: Bearer token aud=orders-api, scope=orders.read
    P->>P: Verify token and check aud
    P-->>C: 401 invalid_token due to audience mismatch
    C->>O: Same Bearer token, call POST /orders/42/approve
    O->>O: aud valid, but missing orders.approve
    O-->>C: 403 insufficient_scope
    C->>O: Same Bearer token, call GET /orders/42
    O->>O: aud + scope valid, check owner/tenant
    O-->>C: Read succeeds if data policy allows
```

The diagram highlights both the **value and the weakness** of Bearer tokens: the first two attempts fail via audience/scope, yet the final read succeeds if the token holds sufficient rights.

### Opaque access tokens

For opaque tokens, the RS typically calls **OAuth 2.0 Token Introspection** (RFC 7662) at the trusted AS rather than decoding JWT claims locally:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "shop-web",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

Fields beyond `active` may be optional per standard/contract. The RS must ensure the introspection response comes from a trusted AS over a protected channel, authenticates the caller, and applies **the same audience, scope, and data permission policies**. `active=true` alone is insufficient to allow a request. If mandatory audience/scope evidence is missing, never infer permissions.

An API checking only `active` while skipping `aud` becomes an entry point accepting **tokens issued for other resources**, even when the AS returns `active=true`.

## 8. Spring Security: enforcing audience and scope together

Java/Spring Security 6.x example for `orders-api`. This snippet illustrates an **RS accepting JWT access tokens**, not a complete configuration for all environments:

```java
@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.test";
        String audience = "orders-api";

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            boolean matches = jwt.getAudience() != null
                    && jwt.getAudience().contains(audience);

            return matches
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Audience mismatch", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audienceValidator));

        return decoder;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                .hasAuthority("SCOPE_orders.approve")
            .anyRequest().denyAll()
        );

        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

The snippet omits `import`s and dependencies, assuming libraries, JWT decoder, and `SecurityFilterChain` are properly configured for Spring Security 6.x. **Issuer/audience values are illustrative.** A production RS must verify access-token type/profile, accepted signing algorithms, JWKS, claims, Bearer error handling, CORS/CSRF per architecture, and ensure no other filter chain accidentally leaves endpoints open. Checking `iss` does not automatically validate `aud`; hence the dedicated audience validator.

Spring Security commonly maps `scope` or `scp` to `GrantedAuthority` values like `SCOPE_orders.read`. This is a **framework mapping convention**, not strings required inside OAuth 2.0 tokens. For other claims or providers, configure and test an explicit converter.

### Object-level authorization cannot be skipped

```java
@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView getOrder(
            UUID orderId,
            JwtAuthenticationToken authentication) {

        String subject = authentication.getToken().getSubject();

        return repository.findVisibleToSubject(orderId, subject)
                .map(OrderView::from)
                .orElseThrow(() ->
                    new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

This snippet uses hypothetical repository/model types. In **multi-issuer or multi-tenant** systems, `sub` alone is insufficient: bind the issuer or map to an internal principal and tenant in queries/policies. Scope checks never replace record-level checks, especially when tokens leak.

**For opaque tokens**, Spring Security uses `OpaqueTokenIntrospector`/`opaque-token` configuration; add an audience validator on introspection metadata per contract. Never assume `active=true` and default scope authorities automatically validate target audience.

## 9. Common status codes when testing audience and scope

| Scenario | Typical result | Cause |
|---|---|---|
| No access token sent to protected endpoint | `401 Unauthorized` | Missing valid credentials. |
| Wrong issuer, signature, type, audience, or expired token | `401 Unauthorized` | Token is invalid for this resource server. |
| Opaque token introspection `active=false` | `401 Unauthorized` | AS does not recognize the token as active. |
| Valid token, right audience, missing scope | `403 Forbidden` | Credential accepted, but insufficient operational scope. |
| Valid token, sufficient scope, no record permission | `403` or `404` | Data policy denies access, optionally hiding resource existence. |

Per OAuth 2.0 Bearer Token Usage (RFC 6750), the API may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
```

When a valid token lacks scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.approve"
```

Never place raw tokens in HTTP bodies or logs to explain errors. When a request omits tokens completely, the challenge usually needs only `WWW-Authenticate: Bearer` without `invalid_token`.

## 10. Narrow scope does not replace record-level authorization

A token holding `orders.read` can still cause massive data leakage if `GET /orders` returns all records without tenant filtering. Combine scope limits with:

- **Tenant isolation:** access only resources of the permitted tenant, using a tenant ID from a verified source.
- **Owner/relationship checks:** subjects view only their own, their group's, or delegated records; prevents BOLA/IDOR.
- **Business conditions:** e.g., expose sensitive fields only after checking specific roles/contracts.
- **Query-level enforcement:** filter data in repositories/policies, not just hiding UI buttons.
- **Distinguishing user vs. service accounts:** `client_credentials` tokens represent service clients, not end users; never apply user ownership ambiguously.
- **Current permission checks:** permissions can change after token issuance; design refresh/lookup strategies for sensitive actions.

If an attacker steals a read-scoped token and the API omits tenant checks, **any record reachable by ID** is exposed. Audience keeps the token at the right API; read scope limits action types; **record permissions bound the actual data**.

## 11. Lifetimes, revocation, and refresh tokens

Audience and scope curb damage, while **how long a token stays accepted** governs the exploitation window.

### JWT access tokens

Self-contained JWT access tokens can be verified locally by the RS via JWKS. If stolen while unexpired, the RS **does not automatically know it was compromised**. The AS can revoke the grant or refresh token, yet issued JWT access tokens keep passing validation until `exp` unless a denylist, introspection, or extra revocation mechanism exists.

### Opaque access tokens

The AS can flip server-side state so subsequent introspection returns `active=false`. However, **introspection caching** at the RS can extend how long a revoked token remains accepted. Cache TTL must fit remaining token lifetime and maximum acceptable revocation delay.

### Refresh tokens

Refresh tokens obtain new access tokens at the **AS token endpoint**, never sent to resource APIs. If a refresh token leaks, an attacker can attempt to mint new access tokens well past a single access token's lifetime. The AS should protect refresh tokens according to client type, support rotation or sender binding when appropriate, detect reuse, and revoke families/grants per policy.

Comparison table:

| Exposed credential | Priority action | Remaining risk |
|---|---|---|
| Short-lived JWT access token | Block/revoke via supported controls, verify permissions, and audit until expiry. | May remain usable until `exp` if the RS lacks a revocation channel. |
| Opaque access token | AS invalidates state and coordinates RS cache invalidation. | Cached `active=true` can delay revocation enforcement. |
| Refresh token | Revoke token/grant/family per policy; require client re-authentication when appropriate. | Previously issued access tokens may remain valid. |
| AS signing key | Execute signing-key compromise playbook, rotate and purge affected keys. | Attackers can forge new tokens while the compromised key stays trusted. |

**Key takeaway:** short lifetimes shrink the exploitation window; audience/scope shrink where and what can be exploited; revocation and state management cut off continued use. These are complementary layers, not substitutes.

## 12. When replay must be stopped: sender-constrained access tokens

Audience and scope limit **what a token can do**, without binding the token to **who holds it**. When stronger protection is required, use *sender-constrained access tokens*:

| Mechanism | Extra proof at resource server | Impact if only the access token string leaks |
|---|---|---|
| **Plain Bearer** | No separate proof-of-possession. | Token string can be replayed while valid. |
| **DPoP (RFC 9449)** | Proof JWT signed by client key, bound to HTTP method, URI, access token, and replay protection. | Token string alone is typically insufficient without valid key/proof. |
| **mTLS-bound token (RFC 8705)** | TLS client certificate matches thumbprint bound to token. | Exposed token without the matching private key/cert is difficult to reuse elsewhere. |

### Does DPoP require more validation?

Yes. When an RS implements DPoP, beyond token/audience/scope validation it must verify the DPoP proof properly: signature, public key, `htm`, `htu`, `iat`, replay-protected `jti`, `ath` binding the access token, nonce when policy requires, and matching the proof key against the confirmation claim such as `cnf.jkt` from verified token/metadata. Never let a request pass simply because a `DPoP` header is present.

With mTLS, the RS checks the certificate on the live connection or trusted proof propagated internally by the TLS gateway, matching against token binding metadata. **Never trust client certificate headers forged by Internet callers.**

Sender constraints still have limits: if both the token **and its matching key** are stolen, or the client runtime is compromised, attackers can still issue requests. Sender constraints never replace scope, audience, or data authorization.

## 13. Reducing leak risks at storage and transport

Architectural choices directly affect the odds of token leakage:

| Surface | Risk | Mitigation |
|---|---|---|
| **Browser JavaScript** | XSS reads tokens from JavaScript-accessible storage. | Consider Backend-for-Frontend (BFF), `HttpOnly`, `Secure`, `SameSite` session cookies with CSRF defense; prevent XSS. |
| **Native applications** | Tokens extracted from memory, devices, or unprotected files. | OS credential stores, restrict debugging/logs, device locks, and session management. |
| **API gateways, reverse proxies** | Access logs/tracing record Bearer headers. | Redact `Authorization`, cookies, secret queries; restrict log access and retention. |
| **Network transport** | Tokens intercepted on unprotected channels. | HTTPS/TLS, server verification, never send tokens to untrusted endpoints. |
| **URLs and redirects** | Tokens enter history/referrer/third parties. | Avoid query parameters with access tokens; never pass tokens across unsafe redirects. |
| **Internal services** | Credentials forwarded with wrong audience; services trusting arbitrary `X-User` headers. | Resource-specific tokens, authenticated internal networks, enforce every trust boundary. |
| **Logs and customer support** | Staff reading logs/tickets extract tokens. | Redaction, least privilege, secrets scanning, token-leak response procedures. |

**Never assume `HttpOnly` cookies solve everything.** Cookies curb direct JavaScript reads of credentials yet still require CSRF defenses, XSS prevention, and session protection. The right choice depends on browser, server, and client architecture.

## 14. Testing matrix for damage-containment controls

Suppose RSs trust issuer `https://id.example.test`, Orders API has `aud=orders-api`, Payments API has `aud=payments-api`; GET order requires `orders.read`, approve requires `orders.approve`, and charge requires `payments.charge`.

| ID | Scenario | Expectation |
|---|---|---|
| B01 | Token `aud=orders-api`, `scope=orders.read` sent to Payments API. | Rejected at token validation, typically HTTP `401`. |
| B02 | Same token calls `POST /orders/{id}/approve`. | Valid token, missing `orders.approve`: `403`. |
| B03 | Same token calls `GET /orders/{id}` belonging to authorized principal. | May succeed: **demonstrates Bearer limitation**. |
| B04 | Same token calls GET on another tenant's order. | `403`/`404` per owner/tenant policy. |
| B05 | Token `aud=["orders-api","payments-api"]` with scopes for both APIs. | Under multi-audience policy, accepted at multiple APIs; assess blast radius. |
| B06 | Token `aud=orders-api` with invalid JWT signature. | Reject; never trust unverified `aud`/`scope`. |
| B07 | Token with wrong issuer, identical `aud` and `scope`. | Reject per trust anchor. |
| B08 | Token with right audience, expired. | Reject even if scope suffices. |
| B09 | Token with right audience, `scope=orders.read-all`, endpoint needs `orders.read`. | Reject absent explicit mapping; no substring matching. |
| B10 | Opaque introspection `active=true` but `aud=payments-api` at Orders API. | Reject due to audience mismatch. |
| B11 | Opaque introspection `active=false`. | Reject even if previously valid. |
| B12 | JWT access token revoked at AS, RS checks only signature/`exp`. | Test exposes revocation gap; add state mechanism if immediate cutoff is needed. |
| B13 | Introspection cache still holds `active=true` after revocation. | Measure revocation latency per TTL/invalidation; do not claim instant revocation. |
| B14 | Refresh token mistakenly sent to Orders API. | Reject due to wrong type and recipient. |
| B15 | Client credentials token with right scope on user-only route. | Reject if policy demands a user principal. |
| B16 | DPoP-bound access token sent without proof/mismatched key. | Reject. |
| B17 | Bearer token copied to another device, same RS and permissions. | May be accepted absent sender constraints/extra detection controls. |
| B18 | New endpoint declares no scope/role. | Deny by *default deny*, never leave open. |
| B19 | Valid scope and owner, order state forbids approval. | Reject per business policy. |
| B20 | Token issued with broader aud/scope than needed. | Test AS downscoping/issuing restricted tokens per contract. |

**Distinguish unit tests from integration tests:** using Spring Security Test with mock principals/JWTs tests route/authority rules, yet **does not prove JWT signatures and issuer/audience are truly validated**. Add integration tests using test keys and a trusted mock issuer/JWKS, plus protected mock introspection for opaque tokens. Never use production secrets or signing keys in tests.

## 15. Playbook when an exposed Bearer token is detected

Once a credential exposure is confirmed, operators need a plan guided by **token type, acceptance points, and scope**.

1. **Isolate the leak source:** stop ongoing writing to logs/tracing, pull down public channels holding the token, restrict log read permissions. Avoid pasting raw tokens into tickets/chats during investigation.
2. **Determine scope:** identify issuer, client, token type, audience, scope, issuance/expiry times, and affected resource servers using trusted metadata; never trust unverified JWT payloads.
3. **Stop continued use:** revoke tokens/grants/sessions where AS supports it, revoke/rotate refresh tokens per policy, apply denylists or cache invalidation at RSs if needed. For self-contained JWTs, assess the **window until `exp`** if no revocation channel exists.
4. **Investigate executed actions:** query audits by principal, action, resource, tenant, and timestamp; inspect suspicious `PERMIT` requests. A valid token check **does not prove the real user acted**.
5. **Assess affected data and business impact:** `orders.read` tokens alone can enable data exfiltration; `payments.charge` tokens require reviewing transactions. Do not count only blocked `401`/`403` calls.
6. **Fix root cause and recover:** improve redaction, protect clients, narrow audience/scope, consider sender constraints, monitoring, and retention policies; notify per security/legal procedures if applicable.

If **only the token leaked**, prioritize revoking tokens and checking impacted data. If **the JWT private signing key leaked**, initiate the dedicated signing-key incident process, potentially invalidating tokens broadly and rotating keys.

### What should be logged in audits without leaking more tokens?

Log `trace_id`, verified issuer, reference principal, audience/scope needed to explain decisions, endpoint, action, policy version, `PERMIT`/`DENY`, and reason codes like `AUDIENCE_MISMATCH`, `MISSING_SCOPE`, `TOKEN_REVOKED`. **Never log raw access tokens, refresh tokens, ID tokens, `Authorization` headers, or full JWT payloads.** If token correlation is needed, use securely designed derived references/identifiers with managed keys.

## 16. Scenario exercises

An order management page uses token `T-A`, while a payment dashboard uses token `T-B`:

```json
{
  "T-A": {
    "aud": "orders-api",
    "scope": "orders.read"
  },
  "T-B": {
    "aud": "payments-api",
    "scope": "payments.read payments.charge"
  }
}
```

These are **illustrative metadata**, not two real tokens. Assume both tokens are valid, unexpired, and issued to the principal under proper policies.

**Question 1.** `T-A` leaks. Can the attacker call `POST /payments/charge`? Why?

> No, if the Payments API checks audience properly. `T-A` was not issued for `payments-api` and also lacks `payments.charge`.

**Question 2.** The attacker uses `T-A` to read orders within the principal's existing permissions. Can audience and scope stop this?

> No. `T-A` has the right audience and scope for reading at the Orders API. Exposed bearer tokens can still be replayed; additional protections/state/sender constraints or revocation are needed.

**Question 3.** Replace `T-A` with a token having `aud=["orders-api","payments-api"]` and `scope="orders.read payments.charge"`. How does the blast radius change?

> If both APIs accept multi-audience tokens and remaining conditions hold, one leaked credential works across **more APIs and more action types**. Therefore issue narrow tokens per resource and privilege when design allows.

**Question 4.** A user has `orders.read`, yet `GET /orders?tenant=any` returns all orders. Where is the bug?

> In **data-level authorization**: the API lacks tenant/owner/relationship controls. Read scopes do not bound specific resources unless the API enforces corresponding policies.

**Question 5.** JWT access token `T-A` is revoked at the AS, yet the RS uses only JWKS to verify JWTs until `exp`. Is the token immediately invalidated?

> Not necessarily. An RS checking only signature/timestamps can keep accepting the JWT until expiration. Fast revocation requires extra state mechanisms at RS/AS and accounting for caches.

### Self-check

1. Along which two distinct dimensions do audience and scope limit damage?
2. Why can a token with `aud=orders-api` not be used at `payments-api` even though the same AS signed it?
3. Why can scope `orders.read` still lead to severe data leakage when a token is exposed?
4. Why can multi-audience tokens widen the blast radius?
5. Why must you not infer that if a JWT has a valid signature, the presenter is the account owner?
6. When should DPoP/mTLS be used, and which checks do they **not** replace?
7. How is opaque token revocation affected by introspection caching?
8. What should an API check after a token passes audience and scope validation?

## 17. Key takeaways

- **Audience narrows where a token is accepted; scope narrows which actions a token is authorized to attempt.** Both conditions must be verified by the resource server.
- **Audience and scope do not stop replay of exposed Bearer tokens on their own.** Anyone holding the token can invoke permitted actions within its granted scope while it stays valid.
- **Limit audience and scope from issuance:** clients request only needed resources and privileges, the AS grants only permitted scope, and the RS verifies strictly.
- **Never confuse access tokens with ID tokens or refresh tokens.** ID tokens are for OIDC clients; refresh tokens are for the AS's token endpoint.
- **Never omit data-level authorization.** Owner, tenant, role, state, limits, and permission relationships are crucial damage-containment layers.
- **Short lifetimes, revocation, and caching** govern the exploitation window. Self-contained JWTs may need extra revocation mechanisms; opaque tokens can lag behind caches.
- **Protect in transit/storage, keep tokens out of logs**, and consider sender-constrained tokens (DPoP/mTLS) when replay must be restricted.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access tokens, refresh tokens, and client grants.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token properties, credential exposure risks, and HTTP errors.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `aud`, `exp`, and claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `aud`, `scope`, token types, and validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources when requesting tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens for another audience/context when supported by the AS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): status lookup and token revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): limiting privileges, protecting tokens, and preventing abuse.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to senders.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and separating authentication from API access.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) and [Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): validation and scope enforcement in Java APIs.
