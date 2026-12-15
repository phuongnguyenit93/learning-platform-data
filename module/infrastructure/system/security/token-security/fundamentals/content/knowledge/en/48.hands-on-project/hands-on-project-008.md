# Hands-on Project: Add Introspection and Token Revocation

## 1. Project Objectives

In this project, you add two token lifecycle management capabilities to an existing OAuth 2.0 system:

- **Token Introspection** per RFC 7662: the Resource Server asks the Authorization Server whether an access token is still active and retrieves the attributes needed for authorization.
- **Token Revocation** per RFC 7009: the client asks the Authorization Server to revoke a token; the revoked status is persisted and enforced during introspection or refresh.

The lab uses opaque access tokens to highlight the role of a central state store. The Resource Server does not decode tokens itself; it calls the introspection endpoint over an authenticated connection. When a client revokes a token, the next introspection returns `active=false` and the API rejects the request.

The expected outcome is an end-to-end testable flow: issue a token, call the API, introspect the token, revoke the token, verify the token can no longer be used, and check related refresh tokens/grants. Configuration examples target Spring Boot/Spring Security; Authorization Server endpoints and services are described via OAuth contracts so they can be applied to other frameworks.

## 2. Lab Architecture and Assumptions

The lab assumes three components already exist:

1. **Authorization Server (AS):** authenticates clients/grants, issues opaque access tokens, and manages the token store.
2. **Orders Resource Server (RS):** protects the `/api/orders` API and needs to validate access tokens before granting access.
3. **Database:** stores token metadata, grants, and revocation state. PostgreSQL can be used in the lab environment.

```mermaid
flowchart LR
    C[OAuth Client] -->|1. Token request| AS[Authorization Server]
    AS -->|2. Opaque access token| C
    C -->|3. Bearer token| RS[Orders Resource Server]
    RS -->|4. Authenticated introspection request| AS
    AS -->|5. active + scope + aud| RS
    RS -->|6. API response| C
    C -->|7. Authenticated revoke request| AS
    AS -->|8. Mark token/grant revoked| DB[(Token Store)]
    AS --> DB
    RS -->|9. Next introspection| AS
    AS -->|active=false| RS
```

Specific assumptions:

- The AS issues high-entropy opaque access tokens, not JWTs.
- Each token is bound to a client, subject (if applicable), audience/resource, scope, issued-at time, and expiration time.
- The RS is a confidential client separately registered to call introspection; application clients calling revoke are authenticated per AS policy.
- Token, introspection, and revocation endpoints are accessible over HTTPS only.
- The lab does not implement a full Authorization Server from scratch. Integrate both endpoints into an existing AS or use a compatible OAuth implementation to practice the contract and tests.

## 3. Distinguishing the Two Endpoints

| Attribute | Introspection (RFC 7662) | Revocation (RFC 7009) |
| --- | --- | --- |
| Who calls it? | Resource Server or protected resource authorized by the AS | OAuth client authenticated per policy |
| Purpose | Query whether a token is active and obtain necessary metadata | Request invalidation of a token/related grant |
| Main parameters | `token`; optional `token_type_hint` | `token`; optional `token_type_hint` |
| Success response | JSON containing `active` and permitted attributes | Typically HTTP 200, without disclosing whether the token existed |
| State effect | Read-only check of token state | Mutates token/grant state |
| When token is invalid | Returns `active=false` | Still returns success per RFC semantics to prevent token scanning |

Both endpoints require proper client authentication and authorization. Knowing an endpoint URL or possessing an arbitrary token must not allow any caller to introspect or revoke another client's tokens.

## 4. Designing the Token Store

Opaque tokens should be unpredictable random strings. Never use sequential IDs, emails, user IDs, or guessable UUIDs as access tokens. For example, generate tokens from 32 random bytes using `SecureRandom`, then encode as unpadded URL-safe Base64.

```java
byte[] randomBytes = new byte[32];
secureRandom.nextBytes(randomBytes);
String rawToken = Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(randomBytes);
```

Return `rawToken` to the client only at token issuance time. In the database, store the token's digest rather than its raw value. For high-entropy random tokens, SHA-256 is suitable for exact lookups; HMAC-SHA-256 with a server-side pepper can be used to add defense against offline matching. The pepper must be stored in a secret manager/KMS, not in the same database.

Minimal PostgreSQL schema example:

```sql
CREATE TABLE oauth_token_record (
    token_hash       CHAR(64) PRIMARY KEY,
    token_kind       VARCHAR(16) NOT NULL,
    client_id        VARCHAR(120) NOT NULL,
    subject_id       VARCHAR(160),
    audience         TEXT NOT NULL,
    scope            TEXT NOT NULL,
    issued_at        TIMESTAMPTZ NOT NULL,
    not_before       TIMESTAMPTZ,
    expires_at       TIMESTAMPTZ NOT NULL,
    grant_id         VARCHAR(160),
    token_family_id  VARCHAR(160),
    revoked_at       TIMESTAMPTZ,
    revoke_reason    VARCHAR(40)
);

CREATE INDEX idx_oauth_token_grant
    ON oauth_token_record (grant_id);

CREATE INDEX idx_oauth_token_family
    ON oauth_token_record (token_family_id);

CREATE INDEX idx_oauth_token_expiry
    ON oauth_token_record (expires_at);
```

This schema is only a starting point. In real systems, normalize grants, token families, client/resource ownership, and audit events according to your data model. `token_hash` in the example is 64-character hex SHA-256; adjust the column type if using binary or HMAC digests.

### Metadata to Store

- `token_kind`: `access` or `refresh`.
- `client_id`: client to which the token was issued.
- `subject_id`: user/service subject if the grant has a subject; Client Credentials may represent the client.
- `audience`: resource server permitted to use the token.
- `scope`: actual granted scopes, not merely the scopes initially requested by the client.
- `issued_at`, `not_before`, `expires_at`: validity window.
- `grant_id`: links the token to an authorization grant/session.
- `token_family_id`: links rotated refresh tokens within the same family.
- `revoked_at`: revocation status; `NULL` means not revoked.

Never store `rawToken`, Authorization headers, or tokens in logs. Expired records can be purged per retention policy once no longer needed for revocation, replay detection, or auditing.

## 5. Building the Introspection Endpoint

### 5.1. Request Contract

The Resource Server calls the endpoint via POST `application/x-www-form-urlencoded`. Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

`token_type_hint` is only a hint to help the AS locate the token faster; the AS must still identify the actual token and never trust the hint as proof. The Resource Server must be authenticated, e.g., using `private_key_jwt`, mTLS, or `client_secret_basic` per its registered method. Issue a separate client identity for each Resource Server or resource group sharing a trust boundary.

### 5.2. Rules for Determining `active`

The AS returns `active=true` only when the token exists, is unrevoked, unexpired, past `not_before` if present, belongs to a valid issuer/token store, and is permitted to be introspected by the resource caller. Unknown, expired, revoked, or invalid tokens must return `active=false`.

Illustrative active response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "active": true,
  "scope": "orders.read orders.write",
  "client_id": "orders-web-client",
  "sub": "user-42",
  "aud": "https://orders.api.example.test",
  "iss": "https://auth.example.test",
  "token_type": "Bearer",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "opaque-record-8f31"
}
```

An inactive response should be minimal as follows:

```json
{
  "active": false
}
```

Never return subject, client, scope, expiry, or specific reasons when a token is inactive. This limits the ability to use introspection to probe tokens or harvest metadata. Return only attributes needed by the Resource Server; never expose internal claims or unrelated PII.

### 5.3. Authorization Server Pseudocode

```java
IntrospectionResponse introspect(
        AuthenticatedResourceServer caller,
        String rawToken) {

    requireTlsAndAuthenticatedClient(caller);
    requireIntrospectionPermission(caller);

    String digest = tokenHasher.digest(rawToken);
    TokenRecord record = tokenRepository.findByHash(digest);

    if (record == null
            || record.revokedAt() != null
            || record.expiresAt().isBefore(clock.instant())
            || (record.notBefore() != null
                && record.notBefore().isAfter(clock.instant()))) {
        return IntrospectionResponse.inactive();
    }

    if (!resourcePolicy.mayIntrospect(caller, record.audience())) {
        // Do not disclose that the token exists for another resource.
        return IntrospectionResponse.inactive();
    }

    return IntrospectionResponse.active(
        record.scope(), record.clientId(), record.subjectId(),
        record.audience(), record.issuedAt(), record.expiresAt());
}
```

This is pseudocode, not a directly compilable framework API. `caller` must be the client just authenticated at the endpoint—never take `client_id` from the form body. `resourcePolicy` must verify that the Resource Server is only allowed to introspect tokens whose audience/resource it is permitted to serve. Also handle clock skew per policy, token type, issuer, and grant status.

## 6. Building the Revocation Endpoint

### 6.1. Request Contract

The client sends a POST to the revocation endpoint:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>&token_type_hint=refresh_token
```

The client must be authenticated per configuration. `token_type_hint` is a hint and does not replace token lookup. The Authorization Server must verify whether the client has permission to revoke that token—for instance, whether the token was issued to that client or belongs to a grant the client is authorized to manage.

### 6.2. Response and Non-Disclosure Principle

Per RFC 7009, if the request is valid and the client is authenticated, the Authorization Server typically returns `HTTP 200 OK` whether the token was valid, invalid, or already revoked. Clients cannot use the response to probe whether a token exists. If client authentication fails, the endpoint returns the appropriate client authentication error.

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
```

A 200 response does not mean the token definitely existed or was previously active. It means the AS processed the request per contract and did not disclose token state to the caller.

### 6.3. Revocation Rules

- Mark the target token revoked atomically.
- If the token is a refresh token, revoke access tokens associated with the same grant/family per policy and RFC 7009 recommendations.
- If the token is an access token, handle related tokens in the same grant per policy; do not allow refresh tokens to keep issuing new tokens contrary to the revocation intent.
- When refresh token reuse is detected after rotation, revoke the entire token family and record a security event.
- Do not allow client A to revoke tokens belonging to client B without corresponding administrative privileges.
- If the token does not exist or is already revoked, return a generic success response per RFC; create no distinguishable oracle.

### 6.4. Atomic Revocation Pseudocode

```java
void revoke(
        AuthenticatedClient caller,
        String rawToken,
        String tokenTypeHint) {

    requireClientAuthenticated(caller);
    String digest = tokenHasher.digest(rawToken);

    transactionTemplate.executeWithoutResult(tx -> {
        TokenRecord token = tokenRepository.findByHashForUpdate(digest);
        if (token == null || token.revokedAt() != null) {
            return; // External response remains HTTP 200.
        }

        if (!revocationPolicy.mayRevoke(caller, token)) {
            // Do not disclose tokens belonging to other clients; apply generic response policy.
            return;
        }

        tokenRepository.markRevoked(token.id(), clock.instant(), "client_request");
        grantRevocationPolicy.revokeRelatedTokens(token.grantId(), token.id());
        outbox.publish(new TokenRevokedEvent(token.id(), token.grantId()));
    });
}
```

The pseudocode illustrates processing order. In a real system, distinguish client authentication error responses from nonexistent tokens, enforce revocation permissions per RFC and AS contract, record minimal audits, and ensure events commit atomically with state via a transactional outbox. Never publish events before the transaction commits if consumers might process uncommitted state.

## 7. Integrating the Resource Server with Spring Security

With Spring Boot/Spring Security Resource Server, opaque token introspection can be configured via properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

Never commit real secrets to YAML. Use a secret manager or protected environment variables. For production, consider mTLS or `private_key_jwt` if supported by the AS and required by policy.

Example security filter chain:

```java
@Configuration
@EnableWebSecurity
class ResourceServerSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

Spring Security uses the introspection response to construct an `Authentication` and map scopes into authorities, usually prefixed with `SCOPE_`. For example, `orders.read` becomes `SCOPE_orders.read`. If the AS returns scopes in a different format or uses custom claims, configure an appropriate converter and write tests for the mapping.

Do not let API controllers call introspection manually per endpoint. Let the Resource Server filter chain perform centralized authentication, then apply authorization rules and object-level policies. With opaque tokens, if introspection is unavailable, the safe default behavior is to reject requests requiring verification; never treat a token as valid because the AS is experiencing errors.

## 8. Introspection Caching and Revocation Latency Bounds

Introspection is a network request, so systems may consider caching active results to reduce latency and AS load. However, caching `active=true` delays revocation enforcement.

For example, if an RS caches active responses for 60 seconds, a newly revoked token could still be accepted for nearly 60 seconds without cache invalidation. Therefore:

- Define a **revocation latency SLO**: the maximum time from when the AS commits revocation until all relevant RS instances reject the token.
- Choose a cache TTL shorter than the SLO, or emit invalidation events to evict caches early.
- For sensitive endpoints such as admin, billing, or permission changes, consider direct introspection or a very short cache TTL.
- Cache keys must include the token digest and resource server/issuer context; never log raw tokens as cache keys.
- Never cache `active=true` responses past the token's `exp`.
- Treat timeouts/5xx failures as fail-closed for unverifiable requests; never convert network errors into `active=true`.
- Caching `active=false` can reduce token probing, but must use a reasonable TTL so newly valid or restored states are not wrongly held inactive too long.

If using invalidation events, consumers must be idempotent, retry on failure, handle out-of-order events, and measure propagation time. Events are only a supplement to introspection; never skip issuer/resource and policy checks.

## 9. Practicing Endpoint Calls

The following commands are strictly for lab environments with dummy credentials. Avoid passing production secrets on the command line where shell history or process lists may retain them.

### 9.1. Introspect a Token

```bash
curl --request POST \
  --user 'orders-resource-server:<test-secret>' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'token=<opaque-access-token>' \
  --data-urlencode 'token_type_hint=access_token' \
  https://auth.example.test/oauth2/introspect
```

Expect `active=true` when the token is valid, unrevoked, and matches the audience. If the token does not exist, is expired, or is revoked, the response must return `active=false`.

### 9.2. Call the API Before Revocation

```bash
curl --request GET \
  --header 'Authorization: Bearer <opaque-access-token>' \
  https://orders.api.example.test/api/orders
```

With a token carrying `orders.read` and the right audience, the API returns test data. Never save commands containing real tokens in shell history.

### 9.3. Revoke the Token

```bash
curl --request POST \
  --user 'orders-web-client:<test-secret>' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'token=<opaque-access-token>' \
  --data-urlencode 'token_type_hint=access_token' \
  https://auth.example.test/oauth2/revoke
```

Expect the endpoint to return HTTP 200 per the revocation contract. Call introspection again and confirm `active=false`; then call the Orders API and confirm the Resource Server rejects the token with an authentication failure response.

## 10. Integration Test Matrix

| Scenario | Action | Expected Result |
| --- | --- | --- |
| Active token | Introspect newly issued token | `active=true`, metadata matches client, scope, audience, and lifetime. |
| Nonexistent token | Introspect random string | `active=false`, no metadata leaked. |
| Expired token | Introspect token with past `exp` | `active=false`. |
| Revoked token | Revoke then introspect | `active=false`. |
| Missing authentication at introspection | Call endpoint without credentials | Caller rejected per client authentication; no token metadata returned. |
| Unauthorized Resource Server | RS A client queries token meant only for RS B | No metadata leaked; returns inactive or handled per published policy. |
| Insufficient scope | Active token missing `orders.read` | Introspection active; API authorization returns 403. |
| Revoke valid token | Client authorized to revoke token | HTTP 200; token status transitions to revoked. |
| Revoke unknown token | Authenticated client sends random token | HTTP 200; does not disclose whether token existed. |
| Revoke another client's token | Client lacks permission to manage that token | Does not revoke token; response creates no token-probing oracle per policy. |
| Revoke refresh token | Revoke refresh token belonging to grant | Refresh blocked; related access tokens handled per grant revocation policy. |
| Refresh token reuse | Reuse old refresh token after rotation | Reuse detected and family revoked per policy. |
| AS timeout | RS calls introspection when AS does not respond | Protected request rejected; timeout/backoff/alert triggered. |
| Cache still active after revoke | Revoke while RS has cached response | Cache invalidation or TTL keeps revocation latency within SLO. |
| Two concurrent revoke requests | Revoke same token twice | Final state revoked; operation is idempotent. |
| Token revoked between two requests | First request succeeds, then revoke, then next request | Subsequent request rejected per cache/propagation SLO. |

### Spring MockMvc-Style Test Example

```java
@Test
void revokedOpaqueTokenCannotAccessOrdersApi() throws Exception {
    String token = fixtures.issueOpaqueToken(
        "orders-web-client", "orders.read");

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isOk());

    revocationClient.revoke(token);

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

This test assumes introspection caching is disabled or the cache was synchronously invalidated before the second request. If the lab enables caching, the test must wait for confirmed invalidation or check behavior within the defined revocation latency window; never rely on arbitrary sleeps as definitive proof.

## 11. Security, Auditing, and Operations

### Endpoint Protection

- Enforce HTTPS and client authentication on both introspection and revocation endpoints.
- Allow only registered Resource Servers to introspect tokens for their respective resources.
- Allow clients to revoke only tokens belonging to grants/clients they are permitted to manage.
- Rate limit per client and endpoint; prevent token brute-forcing or database overload.
- Never return detailed info for inactive tokens or tokens not belonging to the caller.
- Use timeouts, connection pooling, and bounded retries; never retry POST revoke in a way that causes divergent side effects.

### Auditing and Logging

Record minimal event metadata: client reference, token record reference/digest alias, grant reference, introspect/revoke action, outcome, timestamp, and correlation ID. Never log raw tokens, Authorization headers, client secrets, or refresh tokens. To correlate tokens, use an internal reference that cannot be used for authentication.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `oauth_introspection_requests_total` | Introspection count by client class and outcome. |
| `oauth_introspection_duration_seconds` | Introspection endpoint latency. |
| `oauth_revocation_requests_total` | Revocation count by token kind and generic outcome. |
| `oauth_revocation_propagation_seconds` | Time from revocation commit until RS rejects the token. |
| `oauth_refresh_token_reuse_total` | Count of detected refresh token reuse events. |

Labels must be enums or bounded categories; never use raw tokens, subjects, emails, tenant IDs, or request IDs as metric labels.

### Token Record Cleanup

Expired token records can be batch-purged once no longer needed for replay detection, auditing, or grant links. Ensure an index on `expires_at`, an appropriate batch size, and monitor lock durations. Never delete revoked records prematurely if they are still needed to prevent token replay or handle refresh families.

## 12. Project Completion Criteria

- [ ] AS issues high-entropy opaque access tokens and stores only digests in the token store.
- [ ] Introspection endpoint requires an authenticated Resource Server client.
- [ ] Introspection returns `active=true` only when the token is valid, unrevoked, unexpired, and passes resource policy.
- [ ] Unknown, expired, or revoked tokens return `active=false` without leaking metadata.
- [ ] Revocation endpoint requires client authentication and does not disclose whether a token exists.
- [ ] Revocation is idempotent and updates state transactionally.
- [ ] Related refresh token families/grants are handled per policy on revocation or reuse detection.
- [ ] Spring Resource Server calls introspection and maps scopes to authorities accurately.
- [ ] API rejects tokens after revocation within the revocation latency SLO.
- [ ] AS timeouts/5xx do not cause the RS to accept unverified tokens.
- [ ] Tests cover active/inactive, unknown, expired, unauthorized caller, wrong audience, insufficient scope, revocation, and caching.
- [ ] Logs, traces, metrics, and CI artifacts contain no raw tokens or secrets.

**What must be proven:** before revocation, an active token can call the API within its granted scope and audience; after revocation, introspection returns `active=false` and the Resource Server rejects the token within the committed timeframe. This provides practical proof that the system manages token state throughout its lifecycle.

## References

- IETF, **RFC 7662 — OAuth 2.0 Token Introspection**: requests, responses, and client authentication at the introspection endpoint. <https://www.rfc-editor.org/rfc/rfc7662>
- IETF, **RFC 7009 — OAuth 2.0 Token Revocation**: revocation endpoint, client authentication, and handling related tokens. <https://www.rfc-editor.org/rfc/rfc7009>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: access tokens, refresh tokens, client authentication, and the token endpoint. <https://www.rfc-editor.org/rfc/rfc6749>
- Spring Security Reference, **OAuth 2.0 Resource Server Opaque Token**: configuring introspection for Resource Server. <https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html>
