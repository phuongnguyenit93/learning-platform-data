# End-to-End Client-to-Resource Flow

## 1. Goal: Tracing a Protected Request from Start to Finish

A user opens an ordering application, logs in, views orders, and then sends an order cancellation request. The application needs to prove to the API that it is carrying a valid access token, that the token was issued for the right resource, has the appropriate scope, and has not been revoked.

With an **opaque access token**, the Client receives a reference token string managed by the Authorization Server (AS). The Client sends that string to the Resource Server (RS) in the HTTP Bearer header. The RS does not decode the token itself to trust claims; it verifies the state via introspection with the AS, then applies the API's authorization policy.

The **“End-to-End Client-to-Resource Flow”** lesson belongs to the **“Opaque Token Summary”** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module helps understand opaque access tokens in OAuth 2.0, distinguish them from JWTs, and understand how the RS verifies validity through introspection, while designing scope, audience, expiration, revocation, caching, and resilience.

After this lesson, the learner can:

- Accurately describe the roles of Client, Resource Owner, Authorization Server, and Resource Server.
- Trace Authorization Code + PKCE from sign-in to API call.
- Explain why opaque tokens must be introspected.
- Distinguish authentication, token validation, and business authorization.
- Identify where scope, audience, expiry, revocation, and sender binding are checked.
- Design caching, error handling, observability, and end-to-end tests.

## 2. Four Roles in OAuth 2.0

| Role | Responsibility in the flow |
| --- | --- |
| Resource Owner | User or subject with authority to permit resource access |
| Client | Application requesting access tokens and sending tokens to the API |
| Authorization Server (AS) | Authenticates/authorizes per grant, issues tokens, manages state, and provides introspection/revocation |
| Resource Server (RS) | Protects APIs, verifies access tokens, and decides whether a request is allowed |

Example:

- The user is the Resource Owner.
- orders-web is the OAuth Client.
- https://auth.example.test is the AS.
- https://orders.example.test is the RS/audience.

An AS and RS may be operated by the same organization, yet remain two distinct logical roles. The RS must not trust a token just because the Client sends it from a familiar domain.

## 3. Overall Diagram: Client → AS → RS → resource

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    participant D as Protected Data
    U->>C: Start sign-in
    C->>A: Authorization request + PKCE challenge
    A->>U: Authenticate and obtain consent
    U->>A: Approve requested access
    A-->>C: Authorization code
    C->>A: Code + PKCE verifier
    A-->>C: Opaque access token
    C->>R: API request + Bearer token
    R->>A: Introspect token (authenticated RS)
    A-->>R: active + permitted metadata
    R->>R: Validate audience, scope, time and policy
    R->>D: Read/update authorized resource
    D-->>R: Result
    R-->>C: Protected response
```

This is a logical flow. Certain implementation details such as consent, token exchange, gateway, cache, or sender-constraining may vary by system. Trust points and verification responsibilities must still be clearly defined.

## 4. Main Sequence and Where Each Decision Occurs

| Step | Component | Action | What Must Be Guaranteed |
| --- | --- | --- | --- |
| 1 | Client | Start authorization request | Redirect URI and PKCE are valid |
| 2 | AS | Authenticate Resource Owner/consent | Login policy and granted permissions |
| 3 | Client + AS | Exchange authorization code | Code is valid, matches Client/redirect URI/PKCE |
| 4 | AS | Issue opaque access token | Scope, audience, lifetime, and grant are valid |
| 5 | Client | Send Bearer token to RS | TLS, right resource, no token leakage |
| 6 | RS | Extract token and introspect | RS authenticates with AS |
| 7 | AS | Return token state | active reflects authoritative state |
| 8 | RS | Check metadata and policy | Audience, scope, time, binding, tenant |
| 9 | RS | Enforce business authorization | Object/tenant ownership and operation |
| 10 | RS | Return response | Error semantics and no credential leakage |

Key point: **The AS decides whether the token is active; the RS decides whether that active token has sufficient permission for the specific resource/action.**

## 5. Step 1 — Client Creates an Authorization Code + PKCE Request

For web/mobile public Client applications, Authorization Code + PKCE is typically the right choice. The Client generates a random code_verifier, computes code_challenge, stores the verifier in the sign-in transaction, and redirects the browser to the AS.

Illustrative request:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
  scope=openid%20orders.read%20orders.write&
  state=<random-state>&
  code_challenge=<base64url-sha256-challenge>&
  code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

This is a wrapped example for readability; a real request must properly encode the query. openid belongs to OIDC when the Client needs authentication/an ID token; API access still uses an access token with a dedicated audience/scope.

The Client must verify state to prevent login CSRF and bind the callback to the browser transaction. Use PKCE S256; do not use plain verifier unless there is an approved compatibility reason.

## 6. Step 2 — AS Authenticates the User and Applies Consent/Policy

The AS authenticates the Resource Owner using a login mechanism supported by the AS. Then the AS evaluates:

- Which grant type is the Client allowed to use?
- Does the Redirect URI match the registration exactly?
- Is the requested scope permitted to be granted?
- What is the target resource/audience?
- Are the User, Client, tenant, and grant currently active?
- Is consent or step-up authentication required?

The Client cannot grant itself additional scope by sending scope=admin. The AS only issues permissions allowed by policy.

## 7. Step 3 — Client Exchanges Authorization Code for Token

The Client sends the authorization code to the token endpoint along with code_verifier. Confidential Clients must also authenticate using the registered method; public Clients cannot protect a client secret the way confidential Clients can.

Illustrative request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=orders-web&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
code_verifier=<original-random-verifier>
```

The AS verifies the code, Client, redirect URI, PKCE verifier, and grant state. The authorization code is a single-use credential per flow; do not send the code to the Resource Server.

## 8. Step 4 — AS Issues an Opaque Access Token

Illustrative response:

```json
{
  "access_token": "<opaque-random-reference>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read orders.write",
  "refresh_token": "<refresh-token-if-issued>"
}
```

This is an illustrative response. Whether a refresh token, scope in the response, lifetime, and format are present depends on the grant/policy/AS. The Client treats the access token as a credential string; do not decode or modify the token itself.

The AS needs to:

- Generate tokens with high entropy using a CSPRNG.
- Bind the token to the Client, grant, audience/resource, scope, and expiry.
- Securely store token state for introspection/revocation.
- Protect tokens in databases, logs, and backups.
- Issue refresh tokens only when grant/client policy permits.

## 9. What Is an Opaque Token Actually?

An opaque/reference token is an identifier string that the RS cannot self-verify by parsing claims. The token value may be a random string or a custom-designed reference; the Client does not need to know its internal structure.

Example:

```text
access_token = "r4ndom-reference-value"
```

The example string above is not a real token. Do not rely on length, dots, or characters to infer that a token is active. Do not base64-decode or parse a token and then grant access.

**Opaque does not mean the token is stateless.** The AS typically stores or can look up metadata such as subject, client, grant, scope, audience, expiry, and revoke status.

## 10. Step 5 — Client Sends Access Token to the Right API

The Client calls the API over TLS:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Principles:

- Use HTTPS/TLS; do not send Bearer tokens over plain HTTP.
- Send the token in the Authorization header; do not place it in the URL/query string.
- Do not send a refresh token or ID token to the API.
- Only send the access token to the granted resource/audience.
- Do not log the Authorization header at the Client, proxy, gateway, or RS.
- Do not retry indefinitely with a rejected token.

A Bearer token is a credential: anyone possessing a copy of the token can use it, unless sender-constraining is properly enforced.

## 11. Step 6 — RS Extracts the Bearer Token

The RS or gateway receives the HTTP request, checks the Bearer scheme, and extracts the token. If the header is missing, malformed, or uses an unsupported scheme, authentication fails.

Example:

```text
Authorization: Bearer abc123

scheme = Bearer
credential = abc123
```

Do not put raw tokens into exception messages, access logs, tracing spans, or metric labels. If correlation is needed, use a request ID that contains no credential; a token digest/reference is only used in controlled internal systems.

## 12. Step 7 — RS Authenticates with the Introspection Endpoint

The RS calls the AS's RFC 7662 Token Introspection endpoint. The RS is an authorized introspection caller; end Clients must not freely use this endpoint to look up other people's tokens.

Illustrative request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-rs-client-credentials>

token=<url-encoded-opaque-access-token>
```

The RS needs to:

- Call the trusted configured AS endpoint.
- Authenticate with a credential dedicated to the RS.
- Use TLS and verify the server certificate.
- Have timeouts, connection pool, circuit breaker, and bounded retry.
- Not log the form body or Authorization header.
- Distinguish AS/caller credential errors from an inactive token.

The introspection credential is the RS's own credential; do not use the user's access token as client authentication.

## 13. Step 8 — AS Returns Introspection Response

Illustrative active response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-17",
  "client_id": "orders-web",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read orders.write",
  "iat": 1796446800,
  "exp": 1796447700
}
```

Inactive response:

```json
{
  "active": false
}
```

According to RFC 7662, active is a required boolean in the introspection response. Other metadata depends on the AS, token, and contract. Do not assume every AS always returns all of iss, aud, exp, or custom claims unless agreed upon.

active=true means the AS considers the token active per policy at the time of introspection. It **does not by itself prove** the token is intended for the current RS, has sufficient scope, or is permitted to operate on a specific object.

## 14. Step 9 — RS Checks Token State and Metadata

Recommended check order:

1. Introspection response is valid and comes from a trusted AS.
2. active == true.
3. Issuer/resource context matches trust configuration if the contract has corresponding metadata.
4. Audience contains the current resource.
5. Expiry has not passed per clock policy; check exp if required/provided by the contract.
6. Scope is sufficient for the endpoint/action.
7. Sender binding is valid if the token is DPoP/mTLS-bound.
8. Tenant/account/object/business authorization passes.

If active=false, reject the token. Do not use a stale principal/cache to override an inactive response. If the response is malformed or lacks required metadata, handle per contract and fail closed.

## 15. Step 10 — Audience: Which Resource Is the Token For?

Audience restricts where the token can be used. For example, a token has:

```json
{
  "active": true,
  "aud": ["https://orders.example.test"]
}
```

orders-api can accept this audience. billing-api must reject it if its expected audience is https://billing.example.test.

Do not accept a token just because of:

- Same AS/issuer.
- Same subject.
- Same Client.
- The token is currently active.
- Similar-looking scope name.

Each RS has a specific expected audience. If the AS supports resource indicators or an audience parameter, the Client requests the resource per contract; the AS still decides whether to issue a token for that resource.

## 16. Step 11 — Scope: What Is the Token Allowed to Do?

Scope represents granted permissions for a Client/resource. Example:

```text
orders.read
orders.write
orders.cancel
```

Illustrative mapping:

| HTTP operation | Required scope |
| --- | --- |
| GET /api/orders/** | orders.read |
| POST /api/orders/** | orders.write |
| POST /api/orders/*/cancel | orders.cancel |

Do not widen orders.read into orders.write. Do not treat an admin role self-sent by the Client in JSON/header as a scope granted by the AS. Scope is one part of authorization; object ownership and tenant policy still need separate checks.

## 17. Step 12 — Authentication Differs from Authorization

Two separate questions:

- **Authentication:** Is the token active, from the right issuer/resource, unexpired, and from a valid sender?
- **Authorization:** Does the subject/client have the scope, tenant membership, and permission to operate on the specific resource?

Example:

```text
Token:
  active = true
  aud = orders-api
  scope = orders.read
  sub = user-17

Request:
  GET /api/orders/42

Token checks: PASS
Scope check: PASS
Tenant/object ownership: FAIL

Decision: DENY
```

A valid token does not mean the user is allowed to read every order. The RS must verify ownership, tenant, and business policy before returning data.

## 18. Bearer Token Is a Credential That Must Be Protected

With a Bearer token, possession is generally sufficient to use the token. If an attacker obtains the token from browser storage, proxy logs, crash dumps, screenshots, URLs, or a lost device, the attacker can replay the token until it expires or is blocked.

Required controls:

- TLS across the entire transport path, including between gateway and RS.
- Do not put tokens into URLs, query strings, referrers, analytics, or telemetry.
- Redact the Authorization header and introspection form body at every logging layer.
- Keep tokens in memory or secure storage appropriate to the Client type.
- Use short access token lifetimes according to the risk model.
- Evaluate DPoP/mTLS if bearer replay risk is high.
- Revoke tokens/grants upon logout or compromise per policy.

An opaque token does not inherently prevent replay. The name opaque only describes how the RS views the token, not a sender-binding mechanism.

## 19. Step 13 — Checking Expiration

The AS issues tokens with an expiration. When the introspection contract returns exp, the RS needs to check the current time before accepting the principal:

```text
now < exp  -> token may still be time-valid
now >= exp -> token expired, reject
```

Example:

```text
issued_at = 10:00:00
expires_at = 10:15:00
request_at = 10:14:59 -> time-valid
request_at = 10:15:00 -> expired
```

This is an illustrative example. Clock skew must be bounded and NTP-synchronized. Do not extend expiry just because the AS timed out or a cache entry still exists.

RFC 7662 does not require every introspection response to contain exp; if the RS needs exp to enforce a hard deadline, that must be an AS–RS contract. When required metadata is missing, reject per contract or do not cache positive results.

## 20. Step 14 — Revoking an Access Token

When a user logs out of a device, an administrator disables a session, or a credential compromise is detected, the Client/authorized component can call the RFC 7009 Token Revocation endpoint.

Illustrative request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=<url-encoded-token>&token_type_hint=access_token
```

The AS authenticates the Client, locates the token within the permitted scope, and updates the revoke state. If the token does not exist or is already inactive, a success response per RFC semantics helps avoid disclosing token existence.

An HTTP 200 response **does not prove** that every RS has received the revoke, caches have been invalidated, or in-flight requests have been cancelled. It is the result of the revocation endpoint; enforcement must be verified at the RS.

## 21. Step 15 — Introspection After Revoke Must Return Inactive

After the AS commits the revoke, introspection for that token should return:

```json
{
  "active": false
}
```

The RS must reject inactive tokens and not reuse an old cached principal as if the AS still returned active. Unknown, expired, and revoked are typically all represented by inactive; there is no need to disclose detailed reasons to the caller.

An active token with the wrong audience or missing scope must also be rejected at the RS. Revocation, authentication, and authorization are distinct control layers.

## 22. Revoke Token, Grant, or Refresh-Token Family?

Before implementing, define the scope:

| Scope | Scenario | Behavior |
| --- | --- | --- |
| Access token | Single token compromised | Revoke the specific token |
| Refresh token | Refresh credential compromised | Revoke refresh credential; AS handles related access tokens per grant policy |
| Grant/session | Single-device logout | Revoke tokens belonging to that session/grant |
| Client | Client credential compromise | Block issuance and handle grants/tokens belonging to the Client |
| User/account | Account disabled | Invalidate authorization per account policy |

Per RFC 7009, when revoking a refresh token, the AS SHOULD invalidate access tokens based on the same authorization grant if supported by the AS; when revoking an access token, the AS MAY revoke the corresponding refresh token. You must verify the actual AS behavior and document the contract clearly.

If only the access token is revoked while the refresh token remains active, the Client or an attacker holding the refresh token can obtain a new access token. Therefore, logout/session revocation needs to consider the grant and token family, not only the access token currently being sent.

## 23. Spring Security 6: Resource Server Opaque

Spring Security Resource Server can handle Bearer tokens and call introspection via opaque token support.

Illustrative properties configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: secret-manager-injected-at-runtime
```

Secrets must be injected from a secret manager/workload identity, not committed to the repository. Production needs TLS verification, timeouts, connection pool, credential rotation, and metrics configured.

Illustrative filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersResourceServerSecurity {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(
            org.springframework.security.config.Customizer.withDefaults()))
        .build();
  }
}
```

This is a Servlet API pattern for a stateless Bearer API not relying on browser cookies/sessions. Only disable CSRF in that context; if using cookie authentication, CSRF must be kept and configured appropriately. The chain only matches the orders path; the application needs a fallback chain protecting remaining URLs.

Spring Security uses an opaque token introspector to verify the token. Scopes are mapped to authorities according to the converter/default behavior of the version and configuration in use; verify with tests rather than assuming every custom AS response has the same mapping.

## 24. OpaqueTokenIntrospector and Authentication Order

Conceptually, the filter path consists of:

```text
HTTP Authorization header
  -> BearerTokenAuthenticationFilter
  -> BearerTokenAuthenticationToken
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> OAuth2AuthenticatedPrincipal
  -> GrantedAuthorities
  -> AuthorizationFilter
  -> Controller / Service
```

The introspector must delegate to the configured trusted AS. When the AS returns inactive, authentication fails. When the AS times out, the RS must not synthesize a principal from the token string or hold cached state indefinitely.

A custom introspector can add audience validation, required metadata, caching, or mapping. Every custom behavior needs tests; do not skip issuer/resource trust just because the token is opaque.

## 25. Step 16 — Bounded Introspection Caching

Positive cache stores an active=true snapshot. It reduces network calls but can retain stale state after revoke.

TTL bounds:

```text
positive_ttl =
  min(configured_max_ttl,
      token_expiry - now,
      approved_revocation_staleness_budget)
```

For example, if the revoke SLO is 5 seconds, a 60-second positive cache TTL does not meet the requirement. TTL must also account for replica lag, event propagation, invalidation processing, and in-flight loader races.

Do not use expire-after-access so that each request extends the snapshot's age. Check hard deadline and token expiry on every cache hit.

If the AS contract lacks expiry while the RS needs to bound cache, define a maximum age by contract/policy or do not positive-cache. Do not invent an arbitrary expiry.

## 26. Cache Key Must Represent Token and Trust Context

Do not use subject, username, or client_id as the cache key. One subject can have multiple tokens differing in scope, audience, expiry, and revoke state.

A reference design:

```text
cache_key = HMAC-SHA-256(
  secret,
  trusted_issuer_alias || trusted_resource_alias || raw_token
)
```

HMAC avoids storing the raw token as the cache key. It does not verify that the token is active. The secret needs rotation and protection; issuer/resource aliases come from deployment trust configuration, not from headers self-supplied by the Client.

Do not put raw tokens, digests, or subjects into metric labels. If an internal reference is needed for event invalidation, use an identifier with a clear purpose/retention.

## 27. Cache Invalidation and Race Conditions

An introspection request may start before revoke, return active=true late, and write back to the cache after an event has already deleted the entry.

```mermaid
sequenceDiagram
    participant L as RS cache loader
    participant A as Authorization Server
    participant E as Revoke event consumer
    L->>A: Introspect T1
    Note over A: Reads active=true
    A-->>L: Delayed active=true response
    E->>L: Revoke event for T1
    E->>L: Write tombstone and invalidate
    L->>L: Loader attempts cache write
    Note over L: Reject old generation/fenced write
```

Simply calling cache invalidate is insufficient if an in-flight loader can still write a stale result. Needed:

- Tombstone/deny marker taking precedence over positive entries.
- State version/generation or fencing token.
- Idempotent consumer and ordering checks.
- Durable event delivery and replay/reconciliation.
- Hard TTL as the final bound if invalidation is delayed.

Events must not contain raw access tokens. If using a token reference extension between AS and RS, version the contract and restrict access permissions.

## 28. Multi-Pod and Multi-Region

Each RS pod may keep its own local cache. Revoke events must reach every instance, gateway, and sidecar that may accept the token.

```text
AS commit revoke
  -> transactional outbox
  -> event broker
  -> RS pod 1: tombstone + cache invalidate
  -> RS pod 2: tombstone + cache invalidate
  -> RS pod 3: tombstone + cache invalidate
  -> gateway / sidecar / other region
```

A transactional outbox prevents losing events between DB commit and publish. Consumers must handle duplicates, out-of-order delivery, retries, dead-lettering, and replay.

During an event bus outage, cache may only be used within the approved hard TTL; once TTL expires, re-introspect or fail closed. Do not claim the revoke SLO is met if a region has not been probed.

## 29. Step 17 — Handling AS and Dependency Errors

| Situation | RS Behavior |
| --- | --- |
| Introspection returns active=false | Reject token |
| Token expired | Reject token |
| Missing scope | Authentication may succeed; authorization returns 403 |
| Wrong audience | Reject token |
| AS timeout, cache miss | Do not create principal; fail closed |
| AS 5xx/429 | Bounded retry/circuit breaker; do not pretend active/inactive |
| Event consumer lag | Alert; do not claim propagation is complete |
| JWKS outage in an opaque system | Not directly related to introspection |

Invalid tokens typically return 401. Missing scope typically returns 403. An unverifiable dependency may require a 503 response per API contract. Do not say token expired when the real cause is an AS timeout.

**Fail closed does not mean hiding operational errors.** Internal logs/metrics must distinguish inactive token, AS outage, RS credential error, and malformed response without containing raw credentials.

## 30. Opaque and JWT in the Same Flow

| Question | Opaque/reference | JWT/self-contained |
| --- | --- | --- |
| How does the RS verify? | Introspection with AS | Signature + issuer/audience/time/profile validation |
| Remote call per request needed? | Usually on cache miss | No if offline validation |
| Revocation | AS state can be updated; cache/events still create lag | Offline tokens may remain valid until exp without extra state |
| Key operation | Introspection caller credential | Signing key, JWKS, rotation |
| Privacy | Token string does not self-disclose claims | JWS payload is usually readable |
| Main outage | AS/network/replica/cache | JWKS/key rotation; online state if revocation is needed |

JWT is a token format, not a synonym for an OAuth access token. ID tokens do not replace access tokens. Opaque tokens are also not automatically more secure; both need issuer/resource trust, scope, lifetime, and authorization policy.

## 31. Step 18 — Sender-Constrained Tokens When Bearer Replay Risk Is High

DPoP (RFC 9449) or mTLS-bound access tokens (RFC 8705) can bind a token to the Client's key/certificate. Then the RS/gateway checks the sender proof or certificate binding alongside token state.

Sender constraints reduce the ability for someone who only obtained the token to replay it. It does not replace:

- Introspection/active-state check.
- Expiration and revocation.
- Audience and scope validation.
- DPoP proof/replay/nonce checks or mTLS certificate checks on the request.
- Tenant/object/business authorization.

If the key/certificate is compromised, an attacker may be able to create valid proofs. Do not cache one proof as permission for subsequent requests.

## 32. Observability: Measuring Both Token State and Request Outcomes

Suggested metrics (application-defined names):

```text
oauth_rs_introspection_requests_total{resource_server, outcome}
oauth_rs_introspection_latency_seconds{resource_server}
oauth_rs_introspection_cache_total{resource_server, result}
oauth_rs_token_rejections_total{resource_server, reason_class}
oauth_rs_revocation_consumer_lag_seconds{resource_server, region}
oauth_rs_revocation_staleness_seconds{resource_server, region}
oauth_rs_new_accepts_after_revoke_total{resource_server, region}
```

Do not use raw tokens, sub, email, session ID, or dynamic tenant ID as labels. Use bounded labels such as resource profile, region, and reason class.

Dashboards should display:

- Introspection latency p50/p95/p99 and error rate.
- Cache hit/miss, positive entry age, and invalidation count.
- AS availability, caller credential failures, and circuit breaker state.
- Revoke event publish/consumer lag by region.
- Synthetic probe for revoked tokens across all pods.
- 401 invalid_token separated from 403 insufficient_scope and dependency-unavailable.
- Token expiry/revoke outcomes and refresh failures in aggregate form.

## 33. Revocation SLO: Measuring from Commit to Last Accept

Definition:

```text
revocation_staleness =
  last successful NEW authentication at any in-scope RS
  - authoritative AS revocation commit time
```

Internal SLO example:

```text
AS commit revoke:                12:00:00.000
Last RS pod accepts new request: 12:00:03.200
Observed staleness:              3.2 seconds
Approved SLO:                    <= 5 seconds
Result:                          PASS
```

This is an example, not a deadline mandated by an RFC. The SLO must specify whether it applies when AS/broker/region fails and whether it includes transactions authenticated prior to revoke or only newly authenticated requests.

Do not measure using HTTP 200 from the revoke endpoint. Every pod/region/gateway must be probed, and missing telemetry must be detected separately.

## 34. End-to-End Testing: Proving the Token Traverses the Right Trust Path

| ID | Scenario | Expectation |
| --- | --- | --- |
| E01 | Valid Authorization Code + PKCE | AS issues token per policy |
| E02 | Wrong PKCE verifier | Token endpoint rejects |
| E03 | Active Bearer token, right aud/scope | API permits per business policy |
| E04 | Unknown/revoked token | Introspection inactive, RS 401 |
| E05 | Expired token | RS rejects |
| E06 | Wrong audience | RS rejects |
| E07 | Missing scope | 403 insufficient_scope |
| E08 | Subject does not own object | Business authorization denies |
| E09 | AS timeout, cache miss | Does not create principal |
| E10 | Positive cache near hard TTL | Does not exceed freshness budget |
| E11 | Revoke event arrives while loader is running | Does not resurrect positive entry |
| E12 | Duplicate/out-of-order event | Idempotent consumer, correct version |
| E13 | Pod misses event | Probe detects, hard TTL/fallback protects |
| E14 | Refresh token of revoked grant | Does not issue new access token |
| E15 | Raw token appears in logs | Security test fails |

Tests must send the Authorization header through a real Spring Security filter chain. Do not substitute a mock principal if the goal is to test Bearer extraction, introspection, or revocation.

## 35. Short Runbook: Token Revoked Yet API Still Returns Data

1. Identify the token/grant by internal reference; do not request raw tokens via tickets.
2. Confirm the authoritative AS revoke commit time and revoke scope.
3. Probe each RS pod, region, gateway, and sidecar.
4. Check replica lag, event outbox/consumer lag, and dead-letter queues.
5. Check positive cache age, hard TTL, tombstone, and in-flight loader race.
6. Check whether the refresh token/grant family is issuing new tokens.
7. Contain via revoke/tombstone/deny marker per incident policy.
8. Measure last successful authentication and determine SLO breach.
9. Verify unrelated tokens are unaffected.
10. Add regression tests, preserve evidence, and update the runbook.

If stale acceptance exceeds the security SLO, handle it as a security incident. Do not wait for caches to expire naturally when safe approved containment is available.

## 36. Checklist When Reviewing a Client-to-Resource Request

| Question | Evidence |
| --- | --- |
| Does the Client use the right grant and PKCE? | Authorization/token endpoint tests |
| Was the token issued for the right resource? | Expected audience |
| Does the Client send the right credential type? | Access token to API; refresh token to AS |
| Does the Bearer token traverse TLS? | TLS configuration/probe |
| Does the RS authenticate with the right AS? | Trusted introspection endpoint/RS credentials |
| Is the introspection response active? | RFC 7662 contract test |
| Are issuer/audience/scope/time valid? | Negative test vectors |
| Does object/tenant authorization pass? | Business policy tests |
| Is revocation propagated to every instance? | Event/replica/cache SLO probe |
| How is an AS outage handled? | Timeout/circuit/fail-closed tests |
| Do tokens/claims leak into logs? | Redaction scan |
| Can it be proven that new requests with the revoked token are rejected? | End-to-end test evidence |

## 37. Self-Check Questions

1. What are the four OAuth 2.0 roles involved in an opaque token flow?
2. Does Authorization Code + PKCE occur before or after the API request?
3. Why does the Client not need to understand the opaque token's structure?
4. Why does the RS need to authenticate when calling introspection?
5. Which field does RFC 7662 require in the response?
6. Does active=true automatically grant permission to read every resource?
7. How does audience differ from scope?
8. Why are authentication and business authorization two separate steps?
9. Why should access tokens not be sent in URLs?
10. What does an HTTP 200 from the revocation endpoint prove?
11. Why can a positive cache delay revocation?
12. Which boundaries must limit the cache TTL?
13. Why must refresh tokens be considered during logout/revocation?
14. On AS timeout and cache miss, how should the RS behave?
15. How do opaque and JWT differ regarding state source?
16. Why does offline JWT not automatically know a token has been revoked?
17. DPoP/mTLS reduces replay, but which checks does it not replace?
18. From which point to which point is revocation staleness measured?
19. Why is probing every pod needed instead of a single request through a load balancer?
20. What evidence shows that new requests using a revoked token have been blocked?

## 38. Exercise: Tracing a Request and a Revocation

Assumptions:

```text
Client: orders-web
AS issuer: https://auth.lab.example
RS: orders-api
Audience: https://orders.lab.example
Scopes: orders.read, orders.cancel
Access token lifetime: 15 minutes
Positive cache maximum age: 3 seconds
Revocation SLO: 5 seconds in normal operation
RS replicas: 3 pods
```

**Submit 8 deliverables:**

1. Sequence diagram from Authorization Code + PKCE to protected API response.
2. Set of HTTP requests/responses for the token endpoint and introspection.
3. Validation order table: active, issuer, audience, expiry, scope, sender, tenant/object.
4. Spring Security 6 filter-chain configuration and authority mapping.
5. Revocation sequence with outbox, event bus, tombstone, and cache invalidation.
6. Failure matrix for AS timeout, replica lag, broker outage, and stale loader.
7. End-to-end tests across all three pods, measuring last successful authentication.
8. Dashboard/runbook proving the revoke SLO and zero credential logging.

### PASS Criteria

- No confusion among access token, refresh token, and ID token.
- RS only trusts configured AS/introspection endpoints.
- Inactive, expired, wrong audience, or malformed responses are rejected.
- Scope is not escalated; business authorization is checked separately.
- Positive cache has hard TTL/expiry guard and safe invalidation.
- AS timeout does not become active=true.
- Revoke propagation is measured across every instance.
- No raw token in logs, metrics, traces, or events.

## 39. Common Mistakes in the End-to-End Flow

1. Client parses the opaque token itself and trusts the claims.
2. Using an ID token instead of an access token.
3. Sending a refresh token to the Resource Server.
4. Not using PKCE for a public Client.
5. Sending Bearer tokens over HTTP or in a query string.
6. Logging the Authorization header or introspection request body.
7. Allowing an end Client to call the introspection endpoint without authorization.
8. RS using a user's introspection credential instead of its own credential.
9. Trusting active=true without checking audience.
10. Treating scope as permission to access every object.
11. Not checking expiry because the AS returned active=true.
12. Treating revoke HTTP 200 as every RS having blocked the token.
13. Caching active=true for too long or using expire-after-access.
14. Failing open on AS timeout.
15. Invalidating one pod while forgetting gateways/other regions.
16. Failing to prevent late-loader resurrection.
17. Revoking the access token while forgetting the refresh-token family.
18. Testing the service directly while bypassing the Bearer filter chain.
19. Measuring revoke endpoint latency instead of commit-to-last-acceptance.
20. Optimizing cache hit ratio by sacrificing the revocation SLO.

## 40. Takeaways

**The opaque access token flow begins with the Client requesting permission at the AS and ends when the RS verifies the token and applies authorization policy to the resource.** The Client uses Authorization Code + PKCE to obtain an access token; it sends the token as Bearer over TLS to the right audience. The RS extracts the token, authenticates with the AS, and calls RFC 7662 introspection. The AS returns active along with contract metadata; the RS checks active, issuer/resource context, audience, expiry, scope, sender binding, and business authorization before processing the request. RFC 7009 enables revocation, but HTTP 200 does not prove every RS has stopped accepting: positive caches, replicas, and event propagation must have hard freshness bounds, invalidation, and testing. Refresh tokens/grant families must be handled per logout policy; AS timeouts must be distinguished from inactive tokens and must not fail open. **The final evidence is that new requests using a revoked token are rejected across all instances within the approved SLO, while unrelated tokens and valid permissions continue to work.**
