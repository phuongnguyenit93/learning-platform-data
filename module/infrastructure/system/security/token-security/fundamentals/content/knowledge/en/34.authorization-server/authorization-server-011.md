# Revocation and Introspection

## 1. Lesson Objectives

In OAuth 2.0/OIDC systems, the **authorization server** issues tokens and must also help the system determine **whether a token is still permitted for use or has been invalidated**. Two key mechanisms are:

- **Token revocation:** an authorized party asks the authorization server (AS) to invalidate an issued token, typically per RFC 7009.
- **Token introspection:** a resource server (RS) or authorized party queries the AS regarding a token's status and metadata, per RFC 7662.

After this lesson, you will be able to distinguish revocation and introspection, describe the HTTP flows, explain the impact on JWT vs. opaque access tokens, design refresh token revocation policies, understand cache limitations, and build test cases for stolen or replayed tokens.

Running scenario: `auth.example.test` is the authorization server, `orders-web` is the client, and `orders-api` is the resource server. A user authorized `orders-web` to read orders with scope `orders:read`. Later the user logs out or reports a lost device. The question is: **how do we block old tokens from being used and prove the API actually rejects them?**

## 2. Distinguishing Revocation, Introspection, Expiration, and Logout

| Concept | Primary Action | Where Performed? | Key Impact to Remember |
| --- | --- | --- | --- |
| **Expiration** | Token automatically becomes invalid after `exp` or corresponding TTL. | AS sets lifetime; RS checks expiration when token is used. | Requires no revocation request, but the token remains usable prior to expiration. |
| **Revocation** | AS changes token/grant state to no longer valid. | Typically at the revocation endpoint; may also stem from internal security events. | Takes effect only where that state is **actually checked**. |
| **Introspection** | Authorized party asks the AS whether the token is `active` and what metadata is provided. | AS provides endpoint; RS calls it for authentication decisions. | Does not itself revoke tokens; serves as a way to learn current status subject to policy and caching. |
| **Logout** | Ends login session at client/AS per application or OIDC protocol. | Client, AS, and related OIDC mechanisms. | Does not guarantee all circulating access tokens are rejected immediately. |
| **Refresh token rotation** | Issues a new refresh token and invalidates the old one upon successful refresh. | AS/token endpoint. | Reduces window for reusing stolen refresh tokens; requires reuse detection. |
| **Denylist/blacklist** | Records identifiers or digests of blocked tokens and checks upon token receipt. | AS, RS, gateway, or centralized validation layer. | Can supplement JWTs, but introduces state, distribution, and latency. |

**Revocation is changing state; introspection is querying state.** For example, the AS marks refresh token `RT-1` as revoked; subsequently, requests exchanging `RT-1` for a new access token fail. A previously issued JWT access token may still pass signature validation at the RS if the RS only validates signatures/`exp` and is unaware of the revocation command.

Two standard protocols play distinct roles:

- **RFC 7009 — OAuth 2.0 Token Revocation:** defines how clients send token revocation requests to the AS.
- **RFC 7662 — OAuth 2.0 Token Introspection:** defines how authorized parties retrieve a token's `active` status and related metadata from the AS.

Both endpoints are extensions to OAuth 2.0. A deployment may use internal revocation or push state-change events differently, provided all parties share a **clear contract** on how resource servers learn of revocations.

## 3. Trust Model and High-Level Flow

Three parties hold distinct rights and responsibilities:

1. **Client** may ask the AS to revoke tokens under its ownership. If confidential, it authenticates via its registered method; if public, the AS must identify it and apply appropriate policies without treating `client_id` as a secret.
2. **Authorization server** authenticates revocation/introspection callers, checks authorization for the target token, updates token/grant state safely, and discloses only necessary metadata.
3. **Resource server** receives access tokens, verifies or introspects them, and checks audience, scope, and data permissions. The RS never grants access merely because the client claims a token was issued.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as Client orders-web
    participant AS as Authorization server
    participant RS as Resource server orders-api
    AS-->>C: Issue access token AT-1 and optionally RT-1
    C->>RS: GET /api/orders + AT-1
    RS->>AS: POST /introspect token=AT-1
    AS-->>RS: active=true, aud, scope, exp...
    RS->>RS: Check audience, scope, business permissions
    RS-->>C: 200 if authorized
    U->>C: Log out / report lost device
    C->>AS: POST /revoke token=RT-1
    AS->>AS: Revoke RT-1 and related tokens per policy
    AS-->>C: 200 OK (empty body)
    C->>RS: Resend AT-1
    RS->>AS: Introspect AT-1 again
    AS-->>RS: active=false if AT-1 was revoked and state propagated
    RS-->>C: 401 Unauthorized
```

This flow depicts the case where **the AS also revokes AT-1 per policy** and the RS introspects after the updated state takes effect. If only RT-1 is revoked, AT-1 may stay valid until `exp`; if the RS caches introspection results, AT-1 may still appear `active` while the cache entry remains valid. These boundaries must be defined before promising that "logout takes effect immediately."

## 4. Token Revocation: Client Requests AS Invalidation

### 4.1. Revocation Endpoint and HTTP Request

Per RFC 7009, the client sends an HTTP `POST` with an `application/x-www-form-urlencoded` body over HTTPS. The endpoint is typically named `/oauth2/revoke` or `/revoke` depending on the implementation; clients must obtain the real URL from trusted configuration/metadata.

Example client authenticating with HTTP Basic:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_CLIENT_ID_COLON_SECRET>
Content-Type: application/x-www-form-urlencoded

token=<REFRESH_TOKEN>&token_type_hint=refresh_token
```

Key fields:

| Field | Required? | Meaning |
| --- | --- | --- |
| `token` | Yes | The access token or refresh token value to revoke. |
| `token_type_hint` | No | Hint about token type, typically `access_token` or `refresh_token`, helping AS lookup efficiency. Not proof the token is of that type. |
| Client authentication | Per client type / registered method | AS controls who may request revocation. Confidential clients usually authenticate with secret, private-key JWT, or mTLS. |

In systems with public clients, `client_id` may be required in the body per the AS's implemented flow. `client_id` alone is not a secret; AS policy must prevent one client from revoking another client's tokens. Never put client secrets, refresh tokens, or access tokens in query strings, logged URLs, analytics, or pages loaded from untrusted sources.

### 4.2. How Does the AS Process Revocation?

A rigorous implementation follows these steps:

1. Verify HTTPS, POST method, valid request structure, anti-abuse limits, and authenticate the client via a supported mechanism.
2. Locate the token requested for revocation and verify **it was issued to the calling client**, or that the client is authorized to revoke it per design. Never allow one client to arbitrarily revoke another client's grants/tokens.
3. Determine the token type and its links to the authorization grant, session, user, client, scope, audience, and related tokens if relationships are stored.
4. Mark the token invalid via an **atomic and idempotent** state operation; if required, revoke related tokens per policy.
5. Ensure subsequent refreshes or introspection calls observe the updated state. With caches or multiple AS/RS nodes, revocation propagation mechanisms and maximum latency must be defined.
6. Write safe audit logs recording client/grant, reason, timestamp, and correlation ID; **never log the full token string**.

RFC 7009 specifies returning HTTP `200 OK` with an empty body on success. For invalid or non-existent tokens, the endpoint also returns `200` to avoid turning revocation into a token-enumeration oracle, provided the request/client passes required validation.

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

**`200 OK` means the revocation request was processed per protocol, not that every resource server has immediately stopped accepting all related access tokens.** Clients confirming access cutoff must verify token usage paths and state-synchronization policies.

### 4.3. When Can Revocation Return an Error?

| Scenario | Typical Handling |
| --- | --- |
| Token absent, invalid, or already revoked | `200 OK` empty body, disclosing no existence state. |
| Request missing required parameter or malformed syntax | OAuth error such as `invalid_request`; typically `400`. |
| Confidential client authentication failed | `invalid_client` with appropriate HTTP status/challenge; reject state changes. |
| AS does not support revoking the requested token type | May return `unsupported_token_type` per RFC 7009; `token_type_hint` itself is only a hint. |
| State storage service unavailable | Return appropriate system error; never report false success if state failed to persist. |

The AS must not disclose "this token belongs to another client" or "this token exists as a refresh token" in errors returned to unauthorized callers. Apply similar detail restrictions to logs and telemetry.

### 4.4. Is Revoking an Access Token the Same as Revoking a Refresh Token?

Not entirely.

**When revoking a refresh token:** the AS must stop that token from minting new access tokens. Depending on policy and token linkage, the AS may simultaneously revoke access tokens tied to the same authorization grant. If full session access cutoff is required, halting refresh alone is insufficient while issued access tokens remain unexpired.

**When revoking an access token:** the specific token must be rejected under the deployed verification mechanism. Whether to also revoke the grant's refresh token is a policy decision; never assume all AS implementations behave identically.

**When refresh token reuse is detected:** rotation and reuse detection can trigger revoking **the entire token family/authorization grant**. This is a theft-response measure, broader than revoking a single token.

```mermaid
flowchart TD
    A["Revocation request"] --> B{"Token type / policy"}
    B -->|Refresh token| C["Invalidate refresh token"]
    C --> D{"Revoke related ATs?"}
    D -->|Yes per policy| E["Mark ATs/grant revoked"]
    D -->|No| F["Issued ATs remain valid until expiry or separate revocation"]
    B -->|Access token| G["Invalidate that access token"]
    G --> H{"Revoke related RT/grant?"}
    H -->|Per policy| I["Apply cascading revocation"]
    H -->|No| J["Leave other RT/grants unchanged"]
    E --> K["RS must observe revocation state"]
    G --> K
```

## 5. Token Introspection: Resource Server Queries the AS

### 5.1. When Is Introspection Needed?

An opaque access token is typically just a random string containing no self-verifiable claims for the RS. The RS needs information from the AS or a trusted verification service. Introspection determines whether the token is `active` and retrieves metadata for authorization checks.

JWT access tokens can be verified locally by the RS for signatures and claims. However, JWTs **can also** be introspected if the architecture requires dynamic state checks, provided the AS supports it. Blanket statements like "JWTs never use introspection" or "opaque tokens must hit the AS on every request" are overgeneralizations: caching and concrete verification mechanics shape runtime behavior.

### 5.2. Calling the Introspection Endpoint

A registered and authorized RS may call:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_RS_CLIENT_ID_COLON_SECRET>
Content-Type: application/x-www-form-urlencoded

token=<ACCESS_TOKEN>&token_type_hint=access_token
```

Requirements to observe:

- Introspection uses `POST`, sending the token value in the body over HTTPS.
- The AS must enforce **authentication and/or authorization** for appropriate callers. In practice, each RS typically uses dedicated credentials issued by the AS. Never allow arbitrary browsers to call the endpoint directly to probe tokens.
- `token_type_hint` is an optional hint and must never allow skipping genuine token validation.
- The AS restricts returned metadata based on caller identity and resource server permissions. One RS must not retrieve details about tokens intended solely for another RS unless permitted by policy.

### 5.3. Response When the Token Is Active

Example JSON response for an unexpired access token issued for `orders-api`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "orders-web",
  "token_type": "Bearer",
  "scope": "orders:read",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893453000,
  "jti": "at-42c81"
}
```

This is an illustrative response; numeric timestamps do not reflect current time. **RFC 7662 requires only the `active` field** in a standard introspection response; other fields depend on token type, system design, and caller permissions. The resource server must establish a clear contract with the AS regarding required metadata for API policy.

| Field | What Does the RS Use It For? | Key Considerations |
| --- | --- | --- |
| `active` | Determines whether the AS considers the token valid at inspection time. | `true` is necessary, not sufficient to grant access to all resources. |
| `iss` | Matches trusted issuer if provided/required by contract. | Never accept arbitrary client-asserted issuers. |
| `aud` | Ensures the token is intended for `orders-api`. | If audience is required and missing from metadata, never assume the audience matches. |
| `sub` | Identifies the AS-asserted subject. | May be a user or service depending on grant/profile. |
| `client_id` | Identifies which client received the token. | Never equate the client with the resource owner. |
| `scope` | Determines granted API operations. | Still enforce resource/tenant-level authorization. |
| `exp`, `nbf`, `iat` | Validates lifetime and usage windows. | Never cache past `exp`; apply bounded clock skew. |
| `cnf` (if present) | Sender-binding metadata per profile. | RS must verify the corresponding DPoP/mTLS proof, not merely inspect the claim. |

Upon receiving `active: true`, the RS must still check audience, scope, token type, endpoint policy, order ownership, and tenant. Introspection does not replace business authorization.

### 5.4. Response When the Token Is Inactive

When a token does not exist, is invalid, expired, or revoked, the AS typically returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 from introspection does not mean the token is valid**; it only indicates the HTTP call to the endpoint succeeded. The `active` field conveys the token status result.

The AS must not return sensitive claims when `active: false`. Per RFC 7662, inactive tokens typically yield only `{"active": false}` to avoid leaking token existence and metadata.

If the RS fails authentication when calling introspection, the AS may return `401 Unauthorized` or an appropriate error. On timeouts, network failures, or `5xx` errors, the resource server **must never infer `active: true`**. Depending on availability and cache contracts, the RS rejects authentication or returns a service error, never granting access on unverified state.

## 6. How Does Revocation Actually Affect JWT vs. Opaque Tokens?

| Criterion | Opaque Access Token | JWT Access Token |
| --- | --- | --- |
| How RS typically verifies | Introspection queries status from AS. | Verifies JWT signature, `iss`, `aud`, `exp`, and claims locally at RS. |
| After revocation | Subsequent introspection can return `active: false` once AS updates state. | Old JWT still has a valid signature; RS needs external state checks beyond local verification if immediate blocking is required. |
| Cache impact | RS may accept cached `active: true` until cache expires. | JWKS cache is not a revocation-status cache; denylist/introspection may have separate caches. |
| Strength | Status can be centrally controlled by the AS. | RS can self-verify even when AS is unreachable (given trusted keys and unexpired token). |
| Cost | Introspection endpoint load, latency, and high-availability demands. | Key management, validation, and additional state if fast revocation is required. |

Example:

- `12:00:00` — AS issues JWT access token `AT-1` expiring at `12:10:00`.
- `12:02:00` — client calls revocation; AS marks `AT-1` revoked.
- `12:03:00` — RS checks only signature, issuer, audience, and `exp`: `AT-1` **may still be accepted** until `12:10:00`.
- If the RS checks a denylist or introspection and has received the updated state, `AT-1` must be rejected from that point onward.

This illustrates the gap between **the AS knowing a token was revoked** and **every RS enforcing revocation**. Choosing JWT or opaque tokens must come with an explicit commitment on the maximum window during which a compromised token remains usable.

Common strategies:

1. **Short access token TTL:** simple, bounds the exposure window, though not instantaneous blocking.
2. **Per-request introspection:** state closest to AS, trading off latency, network, and AS load; still subject to distributed timing races.
3. **Introspection with short cache:** balances performance and revocation speed; publish acceptable cache TTL.
4. **Denylist or session/grant versioning:** RS checks supplemental state before granting access; requires state store, invalidation, and synchronization.
5. **Push revocation events:** push changes to RS/gateways to evict caches or update denylists; handle dropped events, retries, and recovery reconciliation.

None of these options eliminates the risk of a valid token being stolen before expiration. Sender-constrained tokens and proof-of-possession checks mitigate that risk.

## 7. Introspection Caching: Performance vs. Revocation Latency

Calling the AS on every request introduces a network dependency. Caching introspection responses reduces latency, but requires strict bounds.

Suppose the AS returns `active: true` with `exp = 12:10` at `12:00`. The RS enforces a maximum result cache policy of **30 seconds**. When cached at `12:00:00`, expiration must be no later than `12:00:30` and never past `exp`. If the AS revokes the token at `12:00:10` without invalidation, the RS may accept the cached result until `12:00:30`.

Safe TTL formula in principle:

```text
cache_ttl = min(
    policy_max_introspection_cache_ttl,
    token_expiration - now,
    other_applicable_cache_limits
)
```

If `exp` is omitted or results cannot be trusted, cache only under a strictly agreed policy or do not cache. Enforcement must prevent caching `active: true` past the token's permitted lifetime and react appropriately to revocation events.

Implementation principles:

- **Cache key:** bind to the token value without leaking the secret, while factoring in issuer, resource server, and sender-binding conditions if the same token can be used across contexts. Never log plaintext tokens in logs/metrics.
- **Time bounds:** never cache `active: true` beyond `exp`; base TTL on security requirements and revocation SLA.
- **Audience isolation:** never reuse a positive result granted for `profile-api` to authorize requests at `orders-api`.
- **Refresh/invalidation:** if fast blocking is needed, design cache eviction when the AS revokes a token plus reconciliation if events are missed.
- **Network failures:** avoid "fail open." When verification status lacks sufficient proof, the RS must not authorize requests merely because the endpoint transiently errored.
- **Load and abuse control:** short timeouts, connection pooling, rate limits, backoff, and internal error monitoring; prevent the cache from becoming an uncontrolled secret store.

**Note:** The AS may instruct the RS not to cache or to bound caching; RS policies must honor published directives and API sensitivity.

## 8. Refresh Token Lifecycle, Rotation, and Replay Detection

Refresh tokens let clients obtain new access tokens without prompting users to log in every time. Because refresh tokens can be long-lived, they are prime targets if an attacker compromises a device, logs, or client storage.

With **refresh token rotation**, on each successful refresh:

1. The AS verifies the old refresh token `RT-1` is valid and authorized for use by the calling client.
2. The AS issues a new access token `AT-2`; with rotation, it also issues a new refresh token `RT-2`.
3. The AS invalidates `RT-1` **in the same consistent state operation** as recording `RT-2`, preventing two concurrent uses from both succeeding.
4. If `RT-1` is later re-presented, the AS treats it as token reuse per policy; it may revoke the entire token family, require re-authentication, and emit an alert.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization server
    participant X as Party with stolen RT
    C->>AS: Refresh using RT-1
    AS->>AS: Verify RT-1, atomically rotate RT-1 → RT-2
    AS-->>C: AT-2 + RT-2
    X->>AS: Attempt refresh again with RT-1
    AS->>AS: Detect reuse of RT-1
    AS-->>X: invalid_grant
    AS->>AS: Revoke token family per policy, audit/alert
```

Not every duplicate request proves an attack: races across tabs/workers or retries after a lost response can also trigger reuse. Client designs should maintain a single active refresh task per session; the AS must explicitly define concurrency, retry, and suspected-compromise handling, never letting two holders of the same token both sustain long-lived sessions.

**Clear distinction:** the revocation endpoint is invoked by clients to revoke refresh tokens on demand; reuse detection is an AS-initiated mechanism that identifies replay and performs revocation as a risk response.

## 9. OIDC Logout and Revocation: Related but Distinct

In OIDC, applications can perform client-side logout, terminate sessions at the OpenID Provider, and (if implemented) coordinate front-channel/back-channel logout. These mechanisms operate on **login sessions**, whereas RFC 7009 operates on **tokens**.

Example when a user clicks "Log out" in `orders-web`:

1. The client clears its application session and stops using held tokens.
2. If refresh tokens are stored where appropriate, the client asks the AS to revoke them or the AS revokes them under logout policy.
3. The client initiates OIDC logout if needed to end the OpenID Provider session and notify participating relying parties.
4. The AS and RS enforce mechanisms to cut off remaining access for unexpired access tokens according to the system's assurance level.

Clearing only client cookies leaves previously leaked Bearer access tokens usable. Logging out only at the AS also does not automatically invalidate JWT access tokens verified locally by an RS.

**Security targets must be written as measurable requirements:** e.g., "a revoked access token must be rejected on sensitive APIs within at most N seconds when systems are healthy." Only status checks, invalidation, and latency monitoring can substantiate that guarantee.

## 10. Authorization Server Data Design

For revocation and introspection to be meaningful, the AS needs to know who owns a token, which grant it belongs to, which resource it targets, and its current state. Depending on token format, data may live in token records or related authorization/grant records.

Illustrative logical model:

| Attribute | Purpose |
| --- | --- |
| `token_hash` or secure lookup identifier | Locate records without storing plaintext tokens when possible. |
| `token_type` | Distinguish access vs. refresh tokens and apply corresponding handling. |
| `client_id` | Enforce client binding during revocation/refresh. |
| `subject_id` / `grant_id` | Link to user, session, or authorization grant. |
| `audience`, `scope` | Provide policy and metadata for resource servers. |
| `issued_at`, `expires_at`, `not_before` | Define lifecycle bounds. |
| `revoked_at`, `revocation_reason` | Revocation status and incident forensics. |
| `token_family_id`, `parent_token_id` | Track rotation lineage and detect refresh token reuse. |
| `confirmation/binding metadata` | Support sender-constrained mechanisms if deployed. |

Example pseudo-logic for an AS to illustrate invariants (not production code):

```text
revoke(request):
    authenticate_or_identify_client_according_to_policy(request)
    validate_request_shape(request)

    tokenRecord = find_token_safely(request.token, request.token_type_hint)
    if tokenRecord is absent or not authorized_for_this_client(tokenRecord):
        return HTTP 200 with empty body  # do not disclose existence

    transaction:
        mark_revoked(tokenRecord)
        if policy_requires_cascade(tokenRecord):
            revoke_related_tokens_or_grant(tokenRecord)
        append_safe_audit_event()
    publish_invalidation_event_if_configured()
    return HTTP 200 with empty body

introspect(request):
    authenticate_and_authorize_introspecting_party(request)
    tokenRecord = find_token_safely(request.token, request.token_type_hint)
    if tokenRecord is absent or expired or revoked or not_visible_to_caller:
        return HTTP 200 with {"active": false}

    return HTTP 200 with least_privilege_metadata(tokenRecord, caller)
```

This is a processing model and does not imply client authentication failures return `200`. Returning `active: false` for tokens outside the RS's visibility scope prevents information leakage in many implementations; actual policies must align with deployed capabilities and protocols.

Three common pitfalls in distributed systems:

- **Atomicity:** updating refresh token families and token state cannot be a sequence of unguarded operations lacking race controls.
- **Cross-node consistency:** reading introspection from lagging replicas can miss recent revocations. Choose consistency, replication, and cache bounds matching revocation requirements.
- **Metadata visibility:** never let an arbitrary client/RS introspect tokens to harvest `sub`, scopes, or token existence belonging to other systems.

When generating opaque tokens, use a strong CSPRNG, store tokens or hashes per appropriate policy, and protect AS connections and credentials. Hashing high-entropy tokens for lookup reduces token leakage from datastores; actual storage must remain compatible with the AS library and query requirements.

## 11. Implementation With Java/Spring Security

### 11.1. Resource Server Side: Opaque Access Token Introspection

With Spring Boot 3 and Spring Security 6, resource servers typically use `spring-boot-starter-oauth2-resource-server`. Example configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${RS_INTROSPECTION_SECRET}
```

The `RS_INTROSPECTION_SECRET` credential must be configured in the backend/secret manager. The resource server never sends credentials to browsers, never logs full tokens, and never stores secrets in source code.

Illustrative security filter chain:

```java
@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

`import` statements are omitted to highlight the core concepts. Spring Security can map scopes from introspection to authorities prefixed with `SCOPE_`. However, default configuration **does not replace** custom policy checks such as requiring audience to contain `orders-api`, order owner/tenant verification, or sender-constrained token proof validation where applicable. When audience is mandatory, ensure metadata from the AS and an explicit verification step before granting access.

**Distinguish two errors:**

- Token expired/`active: false`/cannot be validly authenticated: RS rejects authentication (typically `401 Unauthorized` for invalid tokens).
- Token valid yet lacks `orders:read` or access to the specific order: RS rejects authorization (typically `403 Forbidden`; some APIs return `404` to avoid disclosing resource existence).

If AS introspection hits a network error, the RS must **fail closed**. How infrastructure failures map to HTTP responses may depend on the framework; the critical invariant is never allowing unauthenticated requests through.

### 11.2. Authorization Server Side: Revocation and Introspection

Spring Authorization Server supports OAuth 2.0 token revocation and token introspection endpoints when configured. In real deployments:

1. Register clients and resource servers permitted to call these endpoints, using appropriate authentication mechanisms (`client_secret_basic`, private-key JWT, mTLS, etc.).
2. Configure `OAuth2AuthorizationService` or an equivalent authorization store capable of persisting and reading token state, rather than relying solely on in-memory storage in multi-node production.
3. Configure appropriate token generators/formats, signing keys, issuer, lifetimes, and refresh token rotation.
4. Design cascading revocation across grants/token families and ensure the RS observes state via introspection, denylists, or another mechanism.
5. Emit metrics for token error rates, introspection latency, revocations, reuse detections, and cache effectiveness.

**Illustrative** configuration outline:

```text
Issuer:                 https://auth.example.test
Revocation endpoint:    https://auth.example.test/oauth2/revoke
Introspection endpoint: https://auth.example.test/oauth2/introspect
orders-web:             authorization_code + PKCE client (+ refresh per policy)
orders-resource-server: confidential caller authorized to introspect tokens for orders-api
Access token TTL:       10 minutes (example)
Introspection cache:    max 15 seconds at orders-api (example)
Revocation:             revoke refresh tokens; handle related ATs per system assurance level
```

Paths and durations above are illustrative assumptions. Never copy into production configuration before verifying actual endpoint settings, DB token storage strategy, and revocation SLAs.

## 12. Revocation and Introspection Test Scenarios

Test AS endpoints, the resource server, and state transitions together. A successful revocation call alone does not prove tokens are unusable.

| Scenario | What to Verify |
| --- | --- |
| Introspect valid opaque token | HTTP 200, `active: true`, and accurate metadata for authorized RS; RS still checks scope/audience. |
| Introspect unknown/expired/revoked token | HTTP 200 with `active: false`; RS rejects token. |
| Unauthorized introspection caller | AS rejects without leaking token metadata. |
| Introspection returns `active: true` but `aud` targets another API | RS rejects, grants no access. |
| Token has `orders:read` but user does not own order | RS rejects per object policy even though token is active. |
| Client revokes valid refresh token | AS returns `200` empty body; subsequent refresh fails. |
| Revoke expired/non-existent token | AS returns `200` empty body per RFC 7009 without leaking token existence. |
| Client attempts to revoke another client's token | Leaves target token's rights unchanged; response discloses nothing about the other party. |
| Revoke opaque access token and re-introspect | Per policy, subsequent introspection yields `active: false`; RS rejects. |
| Revoke JWT while RS verifies only signatures | Test demonstrates JWT may still pass validation until `exp`, confirming design limits. |
| Revoke JWT with denylist/introspection | Once state propagates, RS rejects within the committed time bound. |
| Introspection with positive caching | Measure maximum revocation delay and verify cache never exceeds `exp`. |
| AS introspection timeout or `5xx` | RS never grants access on unverified state. |
| Rotation `RT-1` → `RT-2`, then reuse `RT-1` | AS rejects, detects reuse, and enforces token-family policy. |
| Two parallel refresh requests with same RT | Only valid outcome per atomic/retry policy; never spawn two active RT branches unexpectedly. |
| Client/AS logout | Simultaneously confirm refresh prevention and remaining validity policy for issued ATs. |
| Access token with DPoP/mTLS binding | RS rejects if proof/certificate is missing or mismatched with token. |

For realistic testing, simulate at least two resource servers, two clients, multi-node/replica AS instances, and network disconnections; measure latency from when revocation is recorded until the last RS rejects the token. Never place production access tokens, refresh tokens, or credentials in test reports or CI logs.

## 13. Common Design Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Assuming `200` from revocation means every API blocked the token | JWTs or introspection caches may keep accepting the token. | Define assurance level and verify at the RS; measure propagation delay. |
| Assuming `200` from introspection means the token is valid | Invalid tokens also return HTTP 200 with `active: false`. | Always check the `active` field and required metadata. |
| Using introspection yet ignoring `aud` | Tokens meant for other APIs can be accepted mistakenly. | Validate audience against RS identity and AS contract. |
| Failing to restrict introspection callers | Leaks user metadata and token status. | Authenticate/authorize callers and return minimal info. |
| Caching `active: true` too long | Extends usability of revoked tokens. | Use short TTL, never exceed `exp`, invalidate when needed. |
| Letting any client revoke any token | Enables denial-of-service or interference with other sessions. | Bind tokens to clients/revocation rights; keep responses existence-neutral. |
| Revoking only RT when immediate full cutoff is required | Already-issued ATs remain usable. | Revoke/monitor ATs alongside an RS status-checking mechanism. |
| Using signed JWTs without a revocation state design | Fails to meet "instant lock" SLAs. | Appropriate TTL, denylist/introspection/events, sender constraints if needed. |
| Reading `cnf` claim without verifying proof | Stolen tokens remain usable as Bearer tokens. | Enforce DPoP/mTLS binding at RS with proof replay checks. |
| Logging full tokens/credentials | Anyone with log access can replay unexpired tokens. | Redact; log safe identifiers and correlation IDs. |

## 14. Case Study Exercise

A sales application uses an authorization server issuing:

- `AT-1`: opaque access token for `orders-api`, 8 minutes remaining.
- `RT-1`: refresh token for `orders-web`, 7 days remaining.
- `orders-api` caches introspection `active: true` for 20 seconds.

At `10:00:00`, the user reports a lost device. The system revokes only `RT-1`, not `AT-1`.

**Question 1:** Can the lost device continue using `AT-1`?

**Answer:** Possibly yes. Revoking `RT-1` prevents minting new access tokens from that refresh token, but `AT-1` has not been revoked and remains unexpired. The API can continue accepting `AT-1` if other checks pass.

**Question 2:** If the AS also revokes `AT-1` at `10:00:05`, will the API reject immediately at `10:00:06`?

**Answer:** Not necessarily. If the `active: true` cache entry was stored at `10:00:00` without invalidation, the API may keep accepting it until the cache expires near `10:00:20`. Actual revocation speed depends on cache TTL, invalidation mechanisms, and data synchronization lag.

**Question 3:** What if `AT-1` were replaced by a JWT and the RS checked only signature and `exp`?

**Answer:** The RS could continue accepting the JWT until `exp`, even after the AS recorded revocation. Blocking before `exp` requires designing the RS to perform dynamic status checks such as introspection, denylists, or trusted session/grant state.

**Question 4:** AS introspection returns `active: true` and `scope: orders:read`; can the API return all orders?

**Answer:** No. The resource server must still check audience `orders-api`, the `orders:read` permission on the endpoint, and the owner and tenant of each order. An active token with a scope does not grant access to every record.

**Remember:** Revocation establishes **that a token/grant is no longer valid at the AS**; introspection gives the RS **visibility into status and metadata**; actual access cutoff depends on how the RS validates, caches, checks audience/scope, and enforces token lifecycle policies. All three parts must be designed cohesively to defend against stolen and replayed tokens.
