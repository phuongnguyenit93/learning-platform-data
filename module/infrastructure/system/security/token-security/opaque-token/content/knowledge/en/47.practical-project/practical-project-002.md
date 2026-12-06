# Issuing Opaque Tokens

## 1. Hands-on problem

Build a small OAuth 2.0 system that can **issue opaque access tokens**, store token state on the Authorization Server (AS), allow the Resource Server (RS) to verify via introspection, and only permit access to the granted resource/scope.

An opaque token is a high-security bearer credential even though its string contains no directly readable claims. The RS does not decode the token to extract `sub`, `scope`, or `exp`; the RS sends the token to the AS introspection endpoint, receives the `active` result along with authorized metadata, and then validates audience, scope, and API policy.

This lesson belongs to the **Hands-On Project** chapter, topic **Issuing Opaque Tokens**, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The module focuses on the opaque access token mechanism in OAuth 2.0, distinguishing it from JWT, introspection, scope, audience, lifetime, revocation, caching, and resilience. The project combines those parts into a testable vertical slice from token request to protected API.

### 1.1. Target outcome

A validly registered Client calls the token endpoint over TLS and receives an opaque access token. The Client uses the token in `Authorization: Bearer` to call the Orders API. The RS calls AS introspection using the RS's own credential, verifies that the token is active, has the right audience, and has the required scope before processing the request.

**Project target**

- Token endpoint issues reference/opaque access tokens.
- AS stores authorization/token state and provides introspection.
- RS validates tokens via introspection.
- API distinguishes `401 invalid_token` from `403 insufficient_scope`.
- Expired or revoked tokens are no longer accepted.
- Token responses and logs do not leak credentials.
- Retries, timeouts, caches, and AS outages have bounded, fail-closed behavior.

### 1.2. Baseline scope and extensions

To complete a clear vertical slice, the baseline uses the **Client Credentials Grant** for a confidential machine client. This grant is suitable for demonstrating issuance, client authentication, scope, audience, expiry, and introspection without building a user login UI.

Extensions can add the Authorization Code Grant + PKCE for user-facing clients, refresh-token rotation, a revocation UI, and multi-tenant policies. Do not use the Resource Owner Password Credentials Grant; do not build a custom login mechanism to replace the OAuth authorization flow.

Client Credentials does not represent a user. The token should be bound to `client_id`/client principal and only grant scopes/resources the client is allowed to use. According to OAuth 2.0, refresh tokens are typically not issued for the Client Credentials Grant; do not add refresh tokens to the baseline solely for demo convenience.

### 1.3. Technical assumptions

Examples target Java 17+, Spring Boot 3.x, Spring Security 6.x, and a Spring Authorization Server version compatible with the Spring Boot version in use. Pin exact versions in a real project; API builders, exceptions, and configuration can vary across releases.

Values such as `orders-api`, `orders.read`, `orders.write`, `orders-service`, URLs, and tokens in this lesson are illustrative mock examples. They are not production environment details.

## 2. Functional and non-functional requirements

### 2.1. Functional requirements

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-01 | Confidential client registration | AS recognizes the exact client and auth method. |
| FR-02 | Client authentication | Only valid client credentials may call the token endpoint. |
| FR-03 | Issue opaque AT | Token is a high-entropy reference with no readable claims. |
| FR-04 | Grant restriction | Only registered grant types are permitted. |
| FR-05 | Scope issuance | Issued scopes are a subset of allowed scopes. |
| FR-06 | Resource/audience binding | Token is restricted to APIs/resources authorized by the AS. |
| FR-07 | Lifetime | Access token has finite TTL; AS and RS enforce expiry. |
| FR-08 | Persist authorization | AS stores sufficient state for introspection/revocation. |
| FR-09 | Introspection | Only authenticated RS callers may query token state. |
| FR-10 | Resource validation | RS checks active, audience, scope, and policy. |
| FR-11 | Revocation | Revoked tokens/grants become inactive per consistency policy. |
| FR-12 | Error semantics | Invalid token, insufficient scope, and dependency failure are distinguished. |
| FR-13 | Secret hygiene | Do not log raw AT/RT, client secrets, or Authorization headers. |
| FR-14 | Resilience | Timeouts, retries, breakers, bulkheads, and caches are all bounded. |

### 2.2. Non-functional requirements

- **Confidentiality:** bearer tokens and client secrets travel only over TLS and never appear in URLs/logs.
- **Integrity:** client registrations, grants, scopes, audiences, and token state cannot be altered without authorization.
- **Availability:** the AS/token store has capacity, timeout, and recovery plans.
- **Freshness:** expiry/revocation and positive cache TTL adhere to the security freshness budget.
- **Isolation:** clients/resources/tenants cannot read or exercise each other's privileges.
- **Observability:** measure issuance, introspection, revocation, latency, and failures without putting tokens in labels.
- **Auditability:** issuance, revocation, client changes, and key rotation emit safe audit events.

## 3. Overall architecture

```mermaid
flowchart LR
    C[Confidential OAuth Client] -->|1. Token request over TLS| AS[Authorization Server]
    AS -->|2. Opaque access token| C
    C -->|3. Bearer token| RS[Orders Resource Server]
    RS -->|4. Authenticated introspection| AS
    AS --> TS[(Authorization / Token Store)]
    AS --> POL[Client, scope and resource policy]
    RS --> AUTHZ[Audience + scope + API policy]
    AUTHZ --> API[Orders API]
    AS --> AUDIT[(Security audit / outbox)]
    RS --> OBS[Metrics / logs / traces]
```

### 3.1. Components and responsibilities

| Component | Responsibility | Source of decision |
|---|---|---|
| OAuth Client | Request tokens and call APIs | Client registration + granted permissions |
| Token endpoint | Authenticate client/grant, issue token | AS policy |
| Authorization service/store | Persist token/grant state | AS authoritative state |
| Introspection endpoint | Return token state to authorized RS | AS token store/policy |
| RS authentication layer | Verify token and build principal | Trusted introspection result |
| RS authorization layer | Check audience, scope, tenant/object policy | RS policy + principal |
| Secret manager/KMS | Protect client credentials and keys | Key access policy |
| Audit/outbox | Record issuance/revocation/rotation events | Durable event contract |

### 3.2. Trust boundaries

- Client → AS: client authentication, TLS, grant validation, and scope/resource policy.
- Client → RS: bearer credential over TLS; a token can be replayed if stolen.
- RS → AS: the RS must authenticate with its own credential; do not send token introspection using a public client identity.
- AS → database: least-privilege DB identity and transaction integrity.
- AS/RS → telemetry: redact credentials and sensitive metadata.

### 3.3. Who has authority to decide?

The AS is the authority on token lifecycle: issued, active, expired, revoked, and grant/client state. The RS remains the authority on API policy: route, method, resource ownership, object-level access, and tenant isolation. `active=true` does not automatically mean the user/client is allowed to perform every action.

## 4. Choosing the grant type for the project

### 4.1. Client Credentials Grant for the baseline

Example token request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

The AS must verify:

1. The client exists and is enabled.
2. The client authentication method matches the registration.
3. The client is permitted to use `client_credentials`.
4. The client is authorized to request the `orders.read` scope.
5. The target resource/audience is in the client's allowlist/policy.
6. The grant is not disabled and the current policy version is applied.
7. The TTL does not exceed policy for the client/resource/risk tier.

### 4.2. Why not trust Client-supplied scopes?

The `scope=orders.admin` request is only a request. The AS must intersect it with the client allowlist, admin-granted permissions, resource policy, and grant context. A client cannot escalate its own privileges by adding scope names.

If scope is omitted, the AS applies default scopes according to the approved registration/policy. Do not default "no scope sent" to mean "grant everything".

### 4.3. Audience/resource restriction

A resource indicator may be sent via the `resource` parameter per RFC 8707, yet the AS must still verify the client is allowed to use that resource. Do not echo an arbitrary URL from the request into the audience claim.

In the example, the canonical resource identifier is `https://api.example.test/orders`. The Orders RS only accepts tokens with the matching audience. A token issued for Billing must not be accepted by the Orders API even if the AS reports `active=true`.

### 4.4. Authorization Code + PKCE extension

For user-facing clients:

- Use Authorization Code Grant + PKCE.
- Verify the exact redirect URI against client registration.
- Validate `state` and OIDC `nonce` if using OpenID Connect.
- Bind the token to subject/user, client, consent, and grant.
- Do not place access tokens in browser URLs.
- Restrict scopes/resources according to consent and policy.
- Protect codes against replay and require a valid PKCE verifier.

Do not use Client Credentials to impersonate a user identity. The two grants have different actors and authorization semantics.

## 5. Designing the opaque token handle

### 5.1. Tokens carry no readable claims

An opaque token can be a random string such as:

```text
ot1_q3j5Qx9hK6Yx4cT9u0vF3h8rV2mP7aL1dN5sB0wZkE
```

The example above only illustrates the format. The `ot1_` prefix may denote the token/key format version; the remainder is encoded random bytes. The prefix contains no subject, scope, audience, or expiry.

The token handle is not a JWT. Do not parse it into three segments, do not base64-decode it looking for claims, and do not trust any client-interpreted metadata.

### 5.2. Entropy and random generator

It is recommended to generate at least 256 bits of entropy using a cryptographically secure random generator. With 32 random bytes, unpadded Base64URL produces roughly 43 characters.

```java
private static final SecureRandom SECURE_RANDOM = new SecureRandom();

static String newOpaqueToken() {
    byte[] random = new byte[32]; // 256 bits
    SECURE_RANDOM.nextBytes(random);

    String handle = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(random);

    return "ot1_" + handle;
}
```

Do not use `java.util.Random`, UUIDs as bearer secrets, timestamps, sequential IDs, user IDs, emails, or predictable values. Never reuse token handles.

### 5.3. Version prefix and opacity

A version prefix does not turn the token into a JWT; the token still carries no authorization claims. However, the format must be treated as an internal handle contract. Do not put sensitive information or permissions into the prefix.

If prefixless tokens are desired, the AS can try HMAC digests against still-supported key versions; this makes lookup more expensive computationally and requires a key retirement policy. Either way, key versions and token formats must be managed explicitly.

### 5.4. Do not expose tokens in URLs

Send bearer tokens only in the `Authorization` header or body per the defined protocol. Do not use query parameters, path segments, referrers, analytics events, or browser history. TLS is mandatory for the token endpoint, introspection, and protected APIs.

## 6. Storing token state securely

There are two valid implementation approaches; choose one clear authority.

### 6.1. Approach A — Using Spring Authorization Server reference tokens

With Spring Authorization Server, configure the access token format to `REFERENCE` to issue reference/opaque tokens. Use an appropriate `OAuth2AuthorizationService` (e.g., the JDBC implementation) as the persistence authority and use the framework's corresponding introspection support.

Benefits:

- The framework manages many OAuth protocol details.
- Token format and authorization persistence are integrated.
- Reduces custom code for grant processing, token endpoint, and introspection.
- Lets the project focus on client registration, policies, RS, and tests.

Verify API/configuration for the exact Spring Authorization Server version in use. Do not add a separate raw token table alongside the framework authorization store without a clear rationale and consistency contract.

### 6.2. Approach B — Custom token store for learning purposes

If implementing token issuance manually for deeper learning, store only the HMAC digest/reference and required metadata; do not store raw bearer tokens long-term.

Illustrative PostgreSQL schema example:

```sql
CREATE TABLE opaque_access_token (
    id UUID PRIMARY KEY,
    token_digest BYTEA NOT NULL,
    digest_key_version VARCHAR(32) NOT NULL,
    client_id VARCHAR(200) NOT NULL,
    subject_id VARCHAR(200),
    grant_id VARCHAR(200) NOT NULL,
    issuer VARCHAR(500) NOT NULL,
    audience JSONB NOT NULL,
    scope TEXT[] NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    token_status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT opaque_token_expiry CHECK (expires_at > issued_at),
    CONSTRAINT opaque_token_status CHECK (
        token_status IN ('ACTIVE', 'REVOKED', 'EXPIRED')
    )
);

CREATE UNIQUE INDEX uq_opaque_token_digest
    ON opaque_access_token(digest_key_version, token_digest);

CREATE INDEX ix_opaque_token_client
    ON opaque_access_token(client_id);

CREATE INDEX ix_opaque_token_expiry
    ON opaque_access_token(expires_at);
```

This is a learning schema, not the default Spring Authorization Server schema. Adjust column types, indexing, partitioning, retention, and foreign keys for a real DB.

### 6.3. HMAC digest instead of raw tokens

You can compute:

\[
digest = HMAC\text{-}SHA256(K_{version}, rawToken)
\]

The AS receives the raw token from an introspection request, identifies the key version from the handle prefix, computes the digest, and looks up the record. A database dump contains only digests; an attacker cannot use a digest as a bearer token.

Java example:

```java
static byte[] tokenDigest(SecretKey hmacKey, String rawToken)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(hmacKey);
    return mac.doFinal(rawToken.getBytes(StandardCharsets.US_ASCII));
}
```

- The HMAC key lives in KMS/HSM/secret manager, never stored alongside DB dumps.
- Record the key version in the record/handle for controlled rotation.
- Retain old keys only as long as needed to look up unexpired tokens.
- Upon key compromise, revoke/rotate per incident policy.
- Do not log the digest as a public token identifier; it remains a stable correlator.

### 6.4. What to store and what not to store?

| Data | Store? | Reason |
|---|---|---|
| Raw access token | Not long-term in custom store | Bearer credential can be replayed. |
| HMAC digest | Yes | Look up record without retaining raw handle. |
| Key version | Yes | Supports rotation/lookup. |
| Client/grant/subject reference | Yes, per privacy policy | Determines authority and lifecycle. |
| Scope/audience | Yes | Introspection and authorization context. |
| Issued/expiry/revoked timestamps | Yes | Enforce lifecycle. |
| Token status/version | Yes | State transitions and audit. |
| Client secret/private key | No, not in token row | Managed separately by secret manager/KMS. |
| Full Authorization header | No | Prevent credential leaks. |

### 6.5. A token record is not a grant record

A single grant can issue multiple access tokens over time. The token record must reference the grant; revoking a grant/client can render multiple tokens inactive. Do not collapse grant state into a simple `active` column if revocation by user consent, client, family, or resource is required.
## 7. Client registration and policy before issuance

Do not issue a token merely because a client sends `client_id` and `scope`. The AS requires a governed registration.

### 7.1. Sample client registration

| Field | Illustrative value | Purpose |
|---|---|---|
| client_id | `orders-service` | Identifies the client. |
| authentication method | `client_secret_basic` | Authenticates the confidential client. |
| grant type | `client_credentials` | Restricts allowed flows. |
| allowed scopes | `orders.read`, `orders.write` | Permissions the client may request. |
| allowed resources | `https://api.example.test/orders` | Permitted resource/audience. |
| access token TTL | 5 minutes | Reduces replay window if leaked. |
| status | enabled | Client can request tokens. |
| owner | Orders platform team | Accountability and rotation contact. |

Production may use `private_key_jwt` or mTLS instead of shared client secrets depending on the threat model. If using a client secret, store the secret hash/secret manager reference per the framework contract; never commit plaintext to source/config repositories.

### 7.2. Spring Authorization Server: reference token format

Registration configuration example (verify API against version):

```java
RegisteredClient ordersClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("orders-service")
    .clientSecret(passwordEncoder.encode(secretFromSecretManager))
    .clientAuthenticationMethod(
        ClientAuthenticationMethod.CLIENT_SECRET_BASIC
    )
    .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
    .scope("orders.read")
    .scope("orders.write")
    .tokenSettings(TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .build())
    .build();
```

Register clients via a protected provisioning/admin path; do not expose a public endpoint allowing anyone to create confidential clients or assign scopes to themselves.

### 7.3. Authorization Server settings

The issuer must be stable, accurate, and use HTTPS in deployed environments:

```java
@Bean
AuthorizationServerSettings authorizationServerSettings() {
    return AuthorizationServerSettings.builder()
        .issuer("https://auth.example.test")
        .build();
}
```

Do not take the issuer from an untrusted `Host` header. Issuer/resource metadata must come from approved server-side configuration.

### 7.4. Persistence service

Spring Authorization Server uses `OAuth2AuthorizationService` to persist authorization/token state. A JDBC implementation may fit database-backed projects. Choose the schema/migration matching your framework version and test restart/reload.

If using framework-managed reference tokens, do not simultaneously implement a custom HMAC token table as a second authority. If custom digest lookup is required, replace the persistence/introspection integration under a clear design and test transactions/rotation end-to-end.

### 7.5. Client secret rotation

- Use a secret manager and versioned secrets.
- Provide an overlap window if the provider/framework supports multiple credential versions.
- Roll out client and AS updates in a verified sequence.
- Revoke old credentials after clients have transitioned.
- Monitor AS 401/403 errors from introspection callers separately from invalid user tokens.
- Do not log secrets or Basic Authorization headers while debugging.

## 8. Step-by-step token issuance flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authorization Store

    C->>AS: POST /oauth2/token + client authentication
    AS->>AS: Authenticate client
    AS->>AS: Validate grant, scope and resource
    AS->>DB: Persist authorization and reference token
    DB-->>AS: Commit
    AS-->>C: access_token, token_type, expires_in, scope
    C->>C: Store token in protected memory/secret store
```

### 8.1. Receiving requests per protocol

- Accept HTTPS only.
- Token endpoint uses HTTP POST.
- Form encoding per the OAuth token endpoint contract.
- Authenticate the client using the registered authentication method.
- Validate content type, request size, and parameter duplication.
- Do not accept access tokens in query strings.
- Rate-limit appropriately by client/IP/trust context.

### 8.2. Authenticate the Client before granting privileges

With `client_secret_basic`, the AS authenticates the client via HTTP Basic per OAuth client authentication rules. Do not accept a client ID in the body and treat it as authentication. Public clients must not be protected by an embedded shared secret in the app; use a proper public-client flow such as Authorization Code + PKCE.

### 8.3. Validate grant

- Client exists and is enabled.
- Grant type is registered.
- Client auth method matches registration.
- For authorization code: code exists, is unused, unexpired, and redirect URI/PKCE are valid.
- For refresh token: token belongs to client/grant, is not revoked/expired/used, and meets rotation policy.
- For client credentials: client is authorized to request tokens for its own workload identity.

### 8.4. Compute granted scopes

Let `requestedScopes` be the set of scopes requested by the client; `allowedScopes` is the AS policy set for the client/resource. If the request omits scope, set `effectiveRequestedScopes` to the approved default scopes; if the request includes scope, set it to the requested scopes. Granted scopes must be an allowed subset:

\[
grantedScopes \subseteq effectiveRequestedScopes \cap allowedScopes
\]

If the request includes invalid scopes, return `invalid_scope` per contract; do not silently grant broader scopes. Default scopes must also be within the client/resource allowlist.

### 8.5. Select audience/resource

The AS determines the resource from the validated registration/grant/request. A client might be permitted to call Orders but not Admin. A resource indicator is not self-granted permission; the AS must map allowlists and the RS must enforce the audience.

### 8.6. Compute TTL

TTL can depend on client, grant, risk tier, and resource. Example 5-minute baseline:

\[
expiresAt = issuedAt + accessTokenTTL
\]

Do not let the client send `expires_in` to dictate lifetime. `issuedAt` and `expiresAt` are generated by the AS using a trusted server clock.

### 8.7. Create token and persist

1. Generate the token handle using a CSPRNG.
2. Create a token record/authorization object bound to client, grant, scope, audience, issuer, and expiry.
3. Persist token state within a transaction.
4. Send the token response only after the commit succeeds.
5. Return the raw token only once in the response.
6. Do not log the raw token or store it in audit events.

If the transaction fails, do not return a token that the AS cannot introspect. If commit succeeds but the response is lost, the Client may not receive the token; do not assume token endpoint retries are always idempotent. Apply grant/provider semantics and short lifetimes.

### 8.8. Transactions and outbox

If audit/revocation events need to be emitted, use a transactional outbox or another mechanism ensuring durable events. Do not commit a token and then publish events best-effort without recovery. Event publishing can be retried idempotently; token issuance/refresh must not share a generic retry policy.

## 9. Token endpoint response and cache headers

An illustrative successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot1_<random-opaque-value>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

Per RFC 6749, `access_token` and `token_type` are core response components; `expires_in` is recommended, and `scope` is returned when granted scope differs from requested scope per spec semantics. The example still returns scope so the Client knows its actual permissions.

### 9.1. `Cache-Control: no-store` and `Pragma: no-cache`

The token response contains a bearer credential. Send cache headers per RFC 6749 to prevent intermediaries/browsers from caching the response. Reverse proxies, APMs, and HTTP client logging must also be configured to redact.

### 9.2. Token type

For bearer access tokens, `token_type` is `Bearer`. The token is opaque/reference but still has bearer semantics; anyone holding the token can use it unless sender constraints apply.

### 9.3. Do not return excessive metadata

Return only fields required by the protocol/client contract. Do not return raw token digests, DB IDs, HMAC key versions if unnecessary, internal policy debug details, user PII, or full authorization records.

### 9.4. Do not put tokens in logs or exceptions

Do not log token response bodies, `Authorization` request headers, introspection form bodies, or HTTP client wire dumps in production. Log outcomes, client aliases, correlation IDs, and bounded error categories.

## 10. Token endpoint error semantics

| Error | Example | Handling |
|---|---|---|
| `invalid_request` | Missing grant_type, duplicate parameter | Reject request. |
| `invalid_client` | Wrong client auth | Do not issue token; return status/challenge per OAuth contract. |
| `unauthorized_client` | Client not allowed to use grant | Reject. |
| `unsupported_grant_type` | Unsupported grant type | Reject. |
| `invalid_scope` | Scope outside allowlist | Reject per policy. |
| `invalid_grant` | Invalid code/refresh token | Reject; do not retry blindly. |

### 10.1. Do not disclose client existence

Responses should not reveal more about the client registry than the protocol requires. Rate-limit and audit authentication failures; do not record secrets or tokens.

### 10.2. Retrying does not fix invalid_client

If the client secret is wrong, retrying the same request only produces more failures. Fix secret rotation/configuration; do not place `invalid_client` in a transient retry classifier.

### 10.3. Error responses also need cache policies

Do not cache token endpoint error responses containing auth context information. Apply no-store/no-cache per OAuth token response handling.

## 11. Example of calling the token endpoint with curl

Use dummy credentials only in local/test environments:

```bash
curl --fail-with-body \
  --request POST \
  --user 'orders-service:LOCAL_TEST_SECRET' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'scope=orders.read' \
  https://auth.example.test/oauth2/token
```

Do not enable verbose wire logging in production. Do not place secrets in shell history/shared CI logs; use a secret manager or test-only environment variables.

### 11.1. Verifying the response

- HTTP 200.
- `token_type` is Bearer.
- `access_token` is an opaque string, not a JWT.
- `expires_in` matches TTL policy.
- Scope does not exceed request + allowlist.
- `Cache-Control: no-store` and `Pragma: no-cache`.
- Token is sent only over TLS.

### 11.2. Do not inspect tokens by pasting into jwt.io

An opaque token is not a JWT. Never paste real bearer tokens into public decoders, online tools, tickets, chats, or screenshots. To inspect, call introspection using an AS-authorized test client.

## 12. Client-side token protection

- Keep access tokens in memory/secure credential stores appropriate for the client type.
- Do not store tokens in localStorage if a browser XSS threat model leaves tokens vulnerable to theft; consider a BFF/HttpOnly secure cookie architecture where appropriate.
- Do not commit tokens to `.env`, source, mobile bundles, or test fixtures.
- Do not share tokens across dev/staging/prod environments.
- Do not send tokens to resource hosts outside the audience.
- When a token nears expiry, the client obtains a new token per grant policy; Client Credentials can request a new access token using client auth.
- Synchronize token acquisition with single-flight to avoid bursts.
- Do not retry an old refresh token if a refresh rotation response is lost, unless the AS contract provides recovery semantics.
## 13. Introspection endpoint: verifying opaque tokens

The RS does not read claims from the token handle. The RS sends the token to the introspection endpoint via HTTP POST; the AS authenticates the RS caller before looking up token state.

### 13.1. Sample request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64(orders-resource-server:RS_SECRET)>
Content-Type: application/x-www-form-urlencoded

token=ot1_<random-opaque-value>
```

The token in the example is a placeholder. Do not use production tokens in documentation, screenshots, or test fixtures.

### 13.2. Authenticating the introspection caller

- The RS is a registered confidential resource server/client.
- The AS only permits clients with introspection authority to call the endpoint.
- The RS's credential is completely separate from user/client access tokens.
- `client_secret_basic`, `private_key_jwt`, or mTLS can be used per threat model.
- Apply rate limits, network policies, and auditing to the introspection endpoint.
- Do not return token metadata to unauthorized callers.

### 13.3. Active response

Illustrative response:

```json
{
  "active": true,
  "client_id": "orders-service",
  "scope": "orders.read",
  "aud": ["https://api.example.test/orders"],
  "iss": "https://auth.example.test",
  "iat": 1796472000,
  "exp": 1796472300,
  "token_type": "Bearer"
}
```

`active` is a Boolean. Other attributes are returned only when present and when AS policy permits sharing them with the RS caller. With Client Credentials, a subject/user attribute may not exist; do not fabricate `sub` as a user ID.

### 13.4. Inactive response

```json
{
  "active": false
}
```

Unknown, expired, revoked, or AS-rejected tokens typically return `active=false` per contract. Do not expose details allowing a caller to distinguish which tokens ever existed unless explicitly approved.

### 13.5. Active does not mean allowed to call every API

The AS confirms token state. The RS must still verify audience/resource, scope, tenant, object ownership, method, and business policy. An active token issued for Billing must not be accepted by the Orders API.

### 13.6. Introspection responses and privacy

Do not return email, full profile, PII, or excessive grant metadata if the RS does not need it. The introspection endpoint is a disclosure boundary; `active=true/false` itself can also reveal token existence.

## 14. Resource Server: configuring opaque-token authentication

### 14.1. Spring Boot configuration

Example application configuration (secret injected from a secret manager):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: RS_INTROSPECTION_SECRET_FROM_SECRET_MANAGER
```

Property names and auto-configuration must be checked against the Spring Boot version in use. Do not commit real secrets to YAML or `.env` files in the repository.

### 14.2. SecurityFilterChain

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
```

This is an illustrative configuration. Add CORS/CSRF/session policies appropriate for your API type and application architecture; do not disable controls merely to make tests pass. Stateless APIs may use `SessionCreationPolicy.STATELESS` if aligned with the design.

### 14.3. Authentication and authorization are two steps

Opaque-token introspection builds the authenticated principal/authorities. Request matchers/method security decide whether that principal has the required scope. Do not lump all errors together as "token invalid".

### 14.4. Scope mapping

Spring Security commonly represents scopes as authorities prefixed with `SCOPE_`, but verify the actual mapping in your project's version/adapter. A scope `orders.read` is used as `SCOPE_orders.read`.

Do not take scopes from request headers or query params. Scope authorities must come from the validated trusted AS response.

### 14.5. Method-level authorization

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public Order getOrder(String orderId) {
    return orderService.get(orderId);
}

@PreAuthorize("hasAuthority('SCOPE_orders.write')")
public Order createOrder(CreateOrder command) {
    return orderService.create(command);
}
```

Method security does not replace object-level checks. For example, `orders.read` still does not allow a client to read orders belonging to another tenant if business policy requires ownership/tenant isolation.

## 15. Audience validation at the RS

### 15.1. Why check audience?

Scope answers "what kind of action is allowed"; audience/resource answers "which API is this token intended for". If audience checks are omitted, a token issued for service A can be replayed at service B when both understand the same scope string.

### 15.2. Validation rules

The Orders RS only accepts the token if `aud` contains the exact configured resource identifier:

`https://api.example.test/orders`

`aud` may be represented as a string or collection depending on the AS contract. Normalize types in a controlled manner; if missing or wrong type, reject. Do not use loose substring matching or hostname suffix matching.

### 15.3. Custom introspector validation

A wrapper can validate trusted metadata after delegating successful introspection. Pseudocode:

```java
OAuth2AuthenticatedPrincipal principal =
    delegate.introspect(rawToken);

Object aud = principal.getAttribute("aud");
if (!audienceMatches(aud, configuredOrdersAudience)) {
    throw new BadOpaqueTokenException("Audience mismatch");
}

Object issuer = principal.getAttribute("iss");
if (!configuredIssuer.equals(issuer)) {
    throw new BadOpaqueTokenException("Issuer mismatch");
}

return principal;
```

This is pseudocode; constructors, principal wrappers, and exception types must be checked against your Spring Security version. `audienceMatches` must compare exact canonical identifiers, properly handle the string/array contract, and reject malformed values.

### 15.4. Audience and resource registration

- The AS only issues resources the client is authorized for.
- Each RS has a fixed expected audience in server-side config.
- Do not let the Client specify an arbitrary audience.
- Do not share tokens across resource domains without an explicit policy.
- Test cross-audience denial.

## 16. Expiration and time

### 16.1. Short, bounded TTLs

For example, a 5-minute access token TTL for a workload service. Actual TTL depends on risk, call frequency, AS capacity, revocation SLA, and client behavior. No single TTL fits every use case.

### 16.2. The AS is the authority on expiry

The AS stores `issued_at` and `expires_at`; introspection must return inactive when a token has expired according to server time. Do not use the client clock as the source of truth.

### 16.3. RS validates metadata per contract

If the response includes `exp`, the RS can perform an additional check to guard against contract/config mismatches; use a small, explicit clock skew. Do not extend token lifetime due to RS clock skew. The AS must remain the authority for active state.

### 16.4. Cache TTL clamped by exp

If caching positive introspection snapshots:

\[
cacheNotAfter = \min(now + configuredCacheTTL,\ tokenExpiresAt)
\]

A revocation freshness budget must also be applied. Never cache longer than expiry or policy freshness.

### 16.5. Clock synchronization

AS/RS/database nodes require time synchronization. Monitor clock drift; timestamp validation and auditing become unreliable if clocks diverge significantly. Use UTC for persisted timestamps and a monotonic clock for durations/deadlines.

## 17. Revocation and token lifecycle

### 17.1. Revoking a token

The AS transitions token state to revoked (or marks the authorization token inactive) in the authoritative store. Subsequent introspection must return inactive. The revoke API endpoint must authenticate the caller/grant and adhere to RFC 7009 semantics.

### 17.2. Revoking a grant/client

Disabling a client, revoking a grant/consent, or revoking a user session can affect multiple tokens. Introspection must check both the token record and parent grant/client status; checking only `ACTIVE` on the token row is not sufficient.

### 17.3. Consistency and propagation

If the AS uses replicas/caches, define a revoke-to-denial SLA. The revoke transaction should commit before reporting success; invalidation/outbox events must be durable. The RS positive cache TTL must stay within the revocation freshness budget.

### 17.4. Do not use the token endpoint to revoke

Issuance and revocation are distinct operations. Use the revocation endpoint or a protected AS admin flow. Do not let clients mutate token state inside a token request.

### 17.5. Token status is a derived decision

A token is active only when all necessary conditions hold:

- Record exists and digest/handle lookup is valid.
- Issuer/key version is valid.
- Not expired.
- Not revoked.
- Grant/session/client are still valid.
- Resource/scope policy has not been disabled per contract.
- Not excluded by a security epoch/compromise fence.

## 18. Refresh tokens: an extension with rotation

The Client Credentials baseline does not issue refresh tokens. If Authorization Code + PKCE is added for user clients, refresh tokens may be used to obtain new access tokens per grant/policy.

### 18.1. Refresh tokens are separate credentials

Refresh tokens have their own lifetime, storage, audience/holder, rotation, and revocation policies. Do not use an access token as a refresh token and do not ambiguously share the same DB field/TTL.

### 18.2. Rotation

Each successful refresh consumes the old token and issues a new token. Store family/sequence/reuse markers; the transaction must be atomic. Reuse of an old token can be a replay signal and trigger revocation of the entire family per policy.

### 18.3. Lost response after commit

A client timeout does not prove the AS did not commit. Do not blindly retry an old refresh token. If the provider offers a recovery/idempotency contract, follow that exact contract; otherwise handle re-authentication per policy.

### 18.4. Client single-flight refresh

Multiple concurrent API requests detecting an expiring access token must join a single refresh operation per session/grant. Persist the access/refresh pair atomically; do not let one thread save R2 while another overwrites it with R1.

### 18.5. Do not issue refresh tokens for every grant

Issue them only when permitted by grant/AS policy. With Client Credentials, the client can typically request a new access token via client authentication; no refresh token is needed.

## 19. Introspection caching: bounded optimization

### 19.1. Positive cache

The cache stores only verified active snapshots from a trusted AS. The key must bind a secure token fingerprint and trust context such as issuer, audience/resource, and RS identity if responses depend on those factors.

### 19.2. Negative cache

Only cache negative results when the AS confirms `active=false`; use a short TTL and bounded size. Unknown tokens may be negative-cached to reduce lookup abuse, but avoid revealing too much about token existence.

### 19.3. Do not cache dependency failures as inactive

Timeouts, HTTP 401 caller errors, 429, 5xx, TLS failures, and malformed responses are not confirmed `active=false`. Do not negative-cache these errors.

### 19.4. Freshness

- Positive TTL must not exceed token exp.
- Positive TTL must not exceed the revoke freshness budget.
- Revoke events can invalidate cache entries early.
- High-risk routes may require fresh introspection.
- Cache misses when the AS is unavailable must fail closed if no eligible verified snapshot exists.

### 19.5. L1/L2 and single-flight

Local L1 caches are fast but fragmented across pods. Shared L2 caches add consistency/dependency considerations. Single-flight reduces duplicate same-token misses; bounded leaders, queues, and retry budgets are still needed for unique tokens.

## 20. Resilience when the AS is unavailable

### 20.1. Timeouts

Set connect/response/overall deadlines aligned with the API SLO. Never let an introspection call block a thread indefinitely.

### 20.2. Bounded retries

Retry only whitelisted transient network/AS statuses; enforce max attempts, exponential backoff, jitter, Retry-After, and a shared retry budget. Do not retry `active=false`, invalid client, TLS trust failures, or malformed responses.

### 20.3. Circuit breakers and bulkheads

- Breaker OPEN: fail fast, do not send AS requests.
- HALF_OPEN: allow only a bounded number of probes.
- Bulkhead: cap concurrent introspection leaders/HTTP connections.
- Bounded queues; reject early when capacity/deadline is exhausted.
- Do not hold connections open while backing off.

### 20.4. Fail closed

If there is no verified token result and no policy-eligible cached snapshot, do not create a principal and do not allow the request through. You may return 503 dependency unavailable per the API contract; do not pretend it is `active=false` or `active=true`.

### 20.5. Avoid retry storms

A logical operation has an overall deadline; each layer has a clear retry owner. Gateways, service meshes, and RS clients must not stack retries uncontrollably. Measure HTTP attempts on the wire.
## 21. Package layout and responsibilities in the application

An illustrative layout:

```text
authorization-server/
  client/
    RegisteredClientProvisioningService
    ClientCredentialRotationService
  token/
    TokenEndpointPolicy
    AccessTokenIssuer
    TokenLifetimePolicy
    TokenHandleGenerator
    TokenDigestService
    TokenRevocationService
  introspection/
    IntrospectionController
    IntrospectionService
    IntrospectionResponseMapper
  persistence/
    AuthorizationRepository
    TokenRecordRepository
    OutboxRepository
  security/
    ClientAuthenticationConfig
    IntrospectionClientAuthorization
  audit/
    SecurityEventPublisher

resource-server/
  security/
    SecurityFilterChainConfig
    AudienceValidatingIntrospector
    ScopeAuthorityMapper
    AuthenticationFailureHandler
  orders/
    OrderController
    OrderService
    OrderAuthorizationPolicy
  observability/
    IntrospectionMetrics
```

Package names are suggestions, not mandatory. Separate protocol boundaries from domain policy so token issuance/introspection can be tested without booting the entire business application.

### 21.1. AccessTokenIssuer

Responsible for orchestration:

1. Receive authenticated client and validated grant context.
2. Compute granted scopes/resources.
3. Compute TTL per policy.
4. Generate opaque handle.
5. Persist authorization/token state.
6. Return token response object after commit.

Do not read the client ID from the body to construct the principal. Use the client authentication result from the OAuth framework.

### 21.2. TokenLifetimePolicy

Compute TTL from trusted policy. Example:

```java
Duration accessTokenTtl(
    RegisteredClient client,
    ResourcePolicy resource,
    GrantContext grant
) {
    Duration requested = resource.defaultAccessTokenTtl();
    Duration clientMaximum = clientPolicy.maximumTtl(client);
    Duration riskMaximum = riskPolicy.maximumTtl(grant);

    return min(requested, clientMaximum, riskMaximum);
}
```

This is pseudocode. Do not allow Clients to request a TTL longer than policy permits. For grants with session expiry, the access token must not outlive the session/grant if policy requires it.

### 21.3. ScopePolicy

- Normalize scopes per protocol syntax.
- Reject scopes outside the client/resource allowlist.
- Apply approved default scopes when the request omits scope.
- Do not automatically add admin scopes.
- Persist exact granted scopes so introspection returns them accurately.
- Retain policy version or audit references if decisions need to be explained.

### 21.4. ResourcePolicy

Resource identifiers must be canonical, stable, and configured server-side. Compare exact identifiers; do not use URL substrings, wildcard hosts, or redirect URIs as default audiences.

### 21.5. IntrospectionService

Return active only when token, grant, client, issuer, expiry, and security policy are all valid. The controller handles only HTTP/authentication; the domain service decides token state.

## 22. Custom issuance: transaction and digest lookup

This section applies to the custom store approach in section 6.2. If using the Spring Authorization Server JDBC reference token, the framework authorization service is the authority; do not copy this SQL in parallel without designing migration/consistency.

### 22.1. Issue transaction

```text
BEGIN;

1. Lock/read validated client + grant policy.
2. Generate random opaque token handle.
3. Select active HMAC key version.
4. Compute HMAC-SHA-256 digest.
5. Insert token row with scope, audience, issuer, iat, exp.
6. Insert durable audit/outbox event (no raw token).
7. Commit.

Only after COMMIT:
8. Return raw handle in OAuth token response.
```

If inserting the token succeeds but the audit/outbox insert fails in the same transaction, roll back everything. Never return a token before persistence commits.

### 22.2. Unique constraint and collision

A 256-bit CSPRNG collision is extraordinarily rare, yet a unique constraint is still required. If a digest unique conflict occurs, generate a new handle within the transaction up to a small bounded limit; do not loop indefinitely. Distinguish collisions from DB unavailability/constraint bugs.

### 22.3. Digest key version

The token prefix may contain a format/key version selector such as `ot1_`. Key version is not a secret. The AS maps the prefix to an active key; unknown/retired versions return inactive or a controlled error per privacy contract. Do not try hundreds of key versions endlessly.

### 22.4. HMAC key rotation

1. Create a new key version in KMS/HSM.
2. AS starts issuing new tokens using the new version.
3. Retain the old key only to look up unexpired tokens and revoke state.
4. Wait for lifetime + operational grace window.
5. Delete/retire the old key once no valid token records need lookup.
6. Upon key compromise, apply incident response and revoke tokens tied to that key.

### 22.5. Cleanup of expired records

Cleanup jobs can partition/batch-delete expired records after the retention window. Cleanup must not remove audit evidence prematurely or erase parent grant/family state needed for revocation. Cleanup jobs need bounded batches, metrics, and bounded retries.

### 22.6. Do not use cache as the source of truth

The custom token database holds authoritative state. Redis/L1 cache is only a derived verification snapshot; flushing/rebuilding must not alter token issuance/revocation truth.

## 23. Custom introspection algorithm

Pseudocode for the custom HMAC digest store:

```text
introspect(rawToken, authenticatedRsClient):
    authorizeRsClient(authenticatedRsClient, "token.introspect")

    if rawToken is missing or exceeds maximum length:
        return inactiveResponse()

    version = parseAllowedHandleVersion(rawToken)
    if version is unknown or retired:
        return inactiveResponse()

    key = keyProvider.getLookupKey(version)
    digest = HMAC_SHA256(key, rawToken)

    record = tokenRepository.findByDigest(version, digest)
    if record does not exist:
        return inactiveResponse()

    now = trustedClock.instant()

    if record.revokedAt != null:
        return inactiveResponse()
    if now >= record.expiresAt:
        return inactiveResponse()
    if record.issuer != configuredIssuer:
        return inactiveResponse()
    if record.grant is disabled or revoked:
        return inactiveResponse()
    if record.client is disabled:
        return inactiveResponse()
    if record.securityEpoch != currentSecurityEpoch:
        return inactiveResponse()

    return activeResponse(allowlistedMetadata(record))
```

This is a modeling algorithm. In real implementations, DB/KMS outages must be handled as dependency failures rather than pretending a token is inactive when authoritative state is unreachable. The `active=false` response is for negative token-state results; dependency unavailability requires a separate error path.

### 23.1. Caller authorization before token lookup

Authenticate/authorize the RS caller before looking up the token. If the caller has invalid credentials, return an introspection endpoint error per the OAuth contract; do not return `active=false` for every token to mask caller errors.

### 23.2. Response allowlist

Map only approved fields such as `active`, `scope`, `client_id`, `sub` (if applicable), `aud`, `iss`, `iat`, `exp`, `token_type`, and necessary extensions. Do not serialize raw DB entities directly.

### 23.3. Unknown tokens and timing

Do not produce overly detailed differing responses for unknown, expired, and revoked tokens unless necessary. Mitigate enumeration via caller authorization, rate limiting, response minimization, and consistent error behavior. Do not claim constant-time full DB lookups unless proven.

### 23.4. KMS/database failure

If the HMAC key provider or token database is unavailable, the AS cannot verify tokens. Return a server/dependency failure; the RS fails closed. Do not return `active=false` and negative-cache it as a verified token.

## 24. Spring Authorization Server and Resource Server integration

### 24.1. Prefer the framework for the OAuth protocol

For real projects, use Spring Authorization Server to manage the token endpoint, client authentication, grant processing, reference token format, and authorization persistence. Write custom policy extensions at appropriate extension points rather than reimplementing entire RFCs unnecessarily.

### 24.2. Reference token format

Registrations can specify `OAuth2TokenFormat.REFERENCE`. Verify that generated access tokens are not JWTs and that the framework authorization service can still look up tokens after a restart.

### 24.3. Introspection endpoint authorization

Only registered resource servers/clients may call introspection. Access can be authorized by client registration, authentication method, network boundary, and resource access. Do not open the endpoint to public clients.

### 24.4. RS opaque introspector

The RS configures opaque token support to call the introspection endpoint. If custom audience/issuer validation is needed, wrap `OpaqueTokenIntrospector` in a dedicated adapter. Preserve invalid-token errors and distinguish dependency failures.

### 24.5. Verify actual scope mapping

Create an integration test proving that `scope=orders.read` in the introspection response produces the exact authority required by the SecurityFilterChain. Do not rely solely on a mapper unit test; test through the real filter chain.

### 24.6. Do not confuse an Authorization Server with an OpenID Provider

OAuth access tokens grant permission to call resource servers. If user authentication/ID tokens are needed, that is the OpenID Connect layer. Client Credentials does not create a user login and has no ID token simply because an access token was received.

## 25. Revocation endpoint and admin controls

### 25.1. RFC 7009 revocation

The client sends the token to be revoked to the revocation endpoint over TLS and authenticates per contract. The AS returns a response following RFC 7009 semantics; do not let responses leak excessive information about token existence.

### 25.2. Revoking a token, grant, or client

Admin workflows can disable a client, revoke a grant, revoke a refresh family, or revoke a specific token. Record actor, reason code, timestamp, correlation ID, and impact scope; do not record the raw token.

### 25.3. Durable events

If RS caches must be invalidated, emit durable events via outbox/CDC/bus. Consumers must be idempotent, sequence-aware, and support replay/reconciliation. Do not rely solely on best-effort message publishing.

### 25.4. Revocation race

If an API request's introspection returned active just before a revoke commits, that request may still be in flight. Define a revoke-to-denial SLA, maximum in-flight duration, and transaction boundaries. For highly sensitive actions, authorization freshness/online checks near the side effect may be needed.

### 25.5. Emergency kill switch

You can disable a client/resource or bump a security epoch during a credential compromise. This requires dual control, auditing, monotonic generations, and runbooks. Never allow the epoch to roll back with a database snapshot.
## 26. Integration testing: proving issuance through protected API

A project is only considered end-to-end when tests traverse the token endpoint, authorization store, introspection endpoint, and real RS security filter chain. Unit tests of a token generator alone do not prove the API used the right AS or right audience.

### 26.1. Test environment

Set up a test environment with:

- A real AS in a test application context or container.
- An ephemeral database with migrations matching the target environment.
- A registered confidential client.
- An RS application with opaque-token introspection pointing to the test AS.
- Mock secrets injected via test configuration.
- A controllable clock or short test TTLs.
- No production credentials/data.

### 26.2. Testing successful issuance

1. Call the token endpoint with valid client authentication.
2. Send `grant_type=client_credentials`.
3. Request `orders.read`.
4. Select the allowlisted Orders resource.
5. Assert HTTP 200 and `token_type=Bearer`.
6. Assert the access token is not a JWT.
7. Assert `expires_in` is within TTL policy.
8. Assert no-store/no-cache headers.
9. Call the protected GET API with the received token.
10. Assert RS introspection succeeds and the API returns the expected response.

### 26.3. Testing invalid clients

Send a wrong client secret or wrong authentication method. Assert the token endpoint rejects it; no new token record is created; no raw secrets/tokens appear in logs. Do not retry this request as a transient failure.

### 26.4. Testing scope boundaries

- Client allowed `orders.read`, requests `orders.read`: success.
- Client not allowed `orders.admin`, requests `orders.admin`: reject `invalid_scope`.
- Token with only `orders.read`, calls GET: allow.
- Token with only `orders.read`, calls POST requiring `orders.write`: 403.
- Token with no scope: apply default policy or reject per configuration, never grant all scopes.

### 26.5. Testing audience boundaries

Issue a token intended for Billing. Send the token to the Orders RS. Even though introspection returns active, the RS must reject the audience mismatch. Assert no business handler invocation occurs.

### 26.6. Testing expiry

Use a controllable clock or very short token TTL in tests. After expiry, introspection returns inactive and the RS does not create an authenticated principal. Do not use long sleeps in tests when advancing a clock is possible.

### 26.7. Testing revocation

Issue token T, assert protected API success, revoke T, then introspect T and call the API again. Assert inactive/401 per contract and that cache invalidation/freshness stays within SLA. Also test revoking a parent grant/client if supported by the project.

### 26.8. Testing AS outage

When AS introspection times out / returns 503:

- RS does not build a principal from new requests.
- API does not return a 200 protected response.
- Dependency error mapping follows contract.
- Retry attempts do not exceed caps/deadlines.
- Circuit breaker/bulkhead operate as configured.
- Do not negative-cache the token as AS-confirmed inactive.
- Do not fail-open.

## 27. Test matrix for token issuance and validation

| # | Scenario | Expected token endpoint | Expected introspection / RS |
|---|---|---|---|
| 1 | Valid client auth, allowlisted scope | 200, opaque token | Active; RS allows valid route. |
| 2 | Wrong client secret | invalid_client | No user-token verdict. |
| 3 | Client disabled | unauthorized_client/contract error | Old tokens inactive per policy. |
| 4 | Unsupported grant type | unsupported_grant_type | No token issued. |
| 5 | Scope outside allowlist | invalid_scope | Do not issue broader scopes. |
| 6 | Unauthorized resource | invalid_target/policy error per contract | Not accepted at other RS instances. |
| 7 | Missing scope | Default/reject per policy | Do not grant all scopes. |
| 8 | Token handle duplicate collision | Generate new handle bounded | Never return duplicate token. |
| 9 | DB insert fail | Server error | Never return unpersisted token. |
| 10 | Commit succeeds, response lost | Ambiguous client outcome | Do not assume token endpoint idempotency. |
| 11 | Token active | Not applicable | active=true, allowlisted metadata. |
| 12 | Token unknown | Not applicable | active=false per contract. |
| 13 | Token expired | Not applicable | Inactive; RS rejects. |
| 14 | Token revoked | Not applicable | Inactive within consistency SLA. |
| 15 | Parent grant revoked | Not applicable | Tokens of the grant are inactive. |
| 16 | Client disabled after issuance | Not applicable | Tokens inactive per policy. |
| 17 | Wrong issuer | Not applicable | RS rejects. |
| 18 | Wrong audience | Not applicable | RS rejects despite active. |
| 19 | Missing audience | Not applicable | RS rejects if resource binding required. |
| 20 | Scope insufficient | Not applicable | 403, do not retry introspection. |
| 21 | Wrong AS caller credential | Not applicable | Dependency/config failure, alert. |
| 22 | AS 429 | Not applicable | Bounded retry/Retry-After or fail closed. |
| 23 | AS 503 | Not applicable | Bounded retry then fail closed. |
| 24 | TLS trust failure | Not applicable | Fail closed, never trust-all. |
| 25 | Malformed introspection JSON | Not applicable | Protocol failure, never coerce active. |
| 26 | Redis stale positive entry | Not applicable | Invalidation/TTL policy prevents token resurrection. |
| 27 | Cache TTL greater than exp | Not applicable | Test must fail; cache expiry is clamped. |
| 28 | Duplicate revocation event | Not applicable | Idempotent consumer. |
| 29 | Revocation event gap | Not applicable | Alert/reconcile; never open fail-open path. |
| 30 | AS restart | Not applicable | Authorization persistence still looks up tokens. |
| 31 | RS restart | Not applicable | No stale in-memory principal/cache. |
| 32 | Unknown HMAC key version | Not applicable | Controlled inactive/error, no unbounded attempts. |
| 33 | HMAC key unavailable | Not applicable | Dependency failure; fail closed. |
| 34 | Raw token in logs | Not applicable | Redaction test detects violation. |
| 35 | Token in query string | Reject/never support | Gateway/access logs contain no token. |
| 36 | Cross-client token use | Per policy | RS only accepts matching audience/scope. |
| 37 | Cross-tenant object access | Not applicable | Business authorization denies. |
| 38 | Token expired in cache | Not applicable | Do not use cache past exp. |
| 39 | Retry storm | Not applicable | Attempts/budget bounded. |
| 40 | Full end-to-end | 200 for valid request | Protected API allows/denies per full policy. |

### 27.1. Assert side effects, not just status codes

For example, audience mismatch returning 401 is not enough; assert the controller/service did not run and the database was unchanged. Insufficient scope returns 403 and must not create an order. Invalid client must not create an authorization record.

### 27.2. Test the actual request path

Send raw Bearer tokens through an HTTP test client to protected routes. This verifies filter ordering, introspector, converter, scope authorities, and error handlers working together.

### 27.3. Test restart persistence

Issue a token, restart the AS/test context, and introspect the token. If a reference token only works before restart, the persistence service/schema is incorrect.

### 27.4. Test concurrent issuance

Send multiple parallel token requests from a valid client. Assert unique token handles, no duplicate authorization IDs, DB constraints preserving integrity, and rate limits protecting the AS.

## 28. Manual testing with curl

### 28.1. Obtaining a token

```bash
curl --request POST \
  --user 'orders-service:LOCAL_TEST_SECRET' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'scope=orders.read' \
  https://auth.example.test/oauth2/token
```

Store the token in a test environment variable or temporary secret store; do not record the token in command history or output artifacts.

### 28.2. Calling the API

```bash
curl --request GET \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/api/orders
```

This is a local shell example. Never enable shell tracing (`set -x`) while a token is present in the environment.

### 28.3. Testing negative scope

Use a token with only `orders.read` to call a POST route requiring `orders.write`. Expect 403; the token may still be active. Do not require the Client to request a new token merely for one missing route scope unless grant policy changed.

### 28.4. Testing expired/revoked tokens

Use a short-TTL test token or test revocation endpoint. Expect subsequent requests to be rejected within the revoke freshness SLA. Never paste tokens into online tools to "view the payload".

### 28.5. Checking headers

Inspect status, content type, cache headers, and Bearer challenges. Do not print raw tokens into shared terminal transcripts or CI logs. If inspecting responses is necessary, redact the `access_token` field.

## 29. Observability and auditing

### 29.1. Recommended metrics

| Metric | Type | Purpose |
|---|---|---|
| `oauth_token_issued_total` | Counter | Number of tokens issued. |
| `oauth_token_issue_failures_total` | Counter | Breakdown of issue failures. |
| `oauth_introspection_requests_total` | Counter | Introspection volume. |
| `oauth_introspection_duration_seconds` | Histogram | AS latency. |
| `oauth_introspection_active_total` | Counter | Active verdicts. |
| `oauth_introspection_inactive_total` | Counter | Inactive verdicts. |
| `oauth_introspection_dependency_errors_total` | Counter | Timeout/429/5xx/KMS/DB failures. |
| `oauth_token_revocations_total` | Counter | Revocation activity. |
| `oauth_revocation_propagation_seconds` | Histogram | Revoke-to-denial delay. |
| `oauth_introspection_cache_hits_total` | Counter | Cache effectiveness. |
| `oauth_introspection_cache_stale_rejections_total` | Counter | Rejected stale snapshots. |
| `oauth_introspection_retry_attempts_total` | Counter | Retry amplification. |
| `oauth_introspection_breaker_state` | Gauge | Circuit state. |

### 29.2. Bounded labels

Use allowlisted labels such as `as_alias`, `grant_type`, `outcome`, `status_class`, `resource_alias`, and `environment`. Never use raw tokens, HMAC digests, subjects/emails, Authorization headers, arbitrary tenant IDs, or full URL paths containing object IDs.

### 29.3. Audit events

Audit issuance/revocation/client changes/key rotation with:

- Event ID and UTC timestamp.
- Verified actor/client alias.
- Operation and result.
- Grant/resource/scope policy reference per privacy rules.
- Correlation ID.
- Reason code and approval reference if needed.

Do not record access tokens, refresh tokens, client secrets, private keys, or introspection bodies.

### 29.4. Alerts

- Spike in invalid_client rate after secret rotation.
- Increase in AS 429/5xx/timeouts.
- Introspection p95/p99 exceeding SLO.
- Revocation propagation exceeding freshness budget.
- Stale cache admission or fail-open invariant violation.
- Unusual token issuance by client/grant/resource.
- HMAC/KMS/database unavailable.
- Audit/outbox lag or event sequence gaps.

### 29.5. Security telemetry differs from business telemetry

Do not use token fingerprints as user tracking keys. If investigative correlation is required, use restricted-access audit IDs with proper retention; metric labels must remain bounded and aggregate.
## 30. Threat model and security controls

### 30.1. Threat actors

- Attacker stealing bearer tokens from client memory, logs, or proxies.
- Attacker impersonating a confidential client using a leaked client secret.
- Attacker compromising RS credentials and using introspection to enumerate token state.
- Insider with read/write access to the token store or client registrations.
- Attacker sending a token spray to exhaust the AS/database.
- Attacker exploiting stale caches, replication lag, or revoke races.
- Compromised workload identity accessing the secret manager/KMS.
- Misconfigured operator accidentally granting overly broad scopes/audiences.

### 30.2. Threat and control mapping

| Threat | Impact | Primary control | Evidence |
|---|---|---|---|
| Token theft/replay | Unauthorized API access | TLS, secure client storage, short TTL, sender constraint where appropriate | Token leakage test |
| Client secret theft | Client impersonation | Secret manager, rotation, least privilege | Secret access review |
| Introspection enumeration | Token existence disclosure | Authenticate RS, caller authorization, rate limiting, minimal response | Unauthorized caller test |
| Scope escalation | Excess privilege | AS allowlist, granted-scope subset, RS scope checks | Negative scope test |
| Audience confusion | Cross-API replay | Resource binding, exact audience checks | Cross-audience test |
| Token record tampering | False active/privilege | DB least privilege, transactions, audit | DB role/integrity test |
| Stale positive cache | Revoked token accepted | Bounded TTL, invalidation, freshness SLO | Revoke-to-denial test |
| AS overload | Auth outage | Timeouts, bounded retries, breakers, bulkheads | Chaos/load test |
| Key compromise | Forged lookup/trust | KMS/HSM, key versioning, rotation, incident fence | Key recovery drill |
| Log leakage | Credential exposure | Redaction, access control, retention | Sentinel test |
| Tenant mix-up | Cross-tenant data access | Trusted mapping, audience and object checks | Tenant isolation test |
| Refresh replay | Family compromise | Rotation, reuse detection, atomic persistence | Refresh reuse test |

### 30.3. Bearer semantics and sender constraints

Opaque formatting alone does not prevent replay. Anyone obtaining a bearer token can use it within its lifetime and scope. If the threat model requires sender constraints, evaluate mTLS-bound access tokens or DPoP per the respective RFCs. The RS must validate proof/binding per the protocol; do not merely add a custom header.

### 30.4. The introspection endpoint is a privileged API

This endpoint can reveal active state and metadata. Require authenticated RS callers, least privilege, TLS, request limits, safe error responses, auditing, and abuse monitoring. Never expose introspection publicly to arbitrary clients.

### 30.5. Token entropy does not replace authorization

Unpredictable tokens do not prevent a valid client from being granted overly broad scopes. Independent authorization policies are required for client, grant, scope, resource, and tenant.

## 31. Environment configuration and deployment

### 31.1. Separate configuration by environment

Each environment requires its own issuer, DB, secret manager, client registrations, and resource identifiers. Never copy opaque tokens or client secrets from production to staging.

### 31.2. Secrets

- Inject client secrets/RS introspection credentials from a secret manager.
- Use workload identity so workloads fetch secrets.
- Restrict read permissions by service/environment.
- Rotate per runbook with auditing.
- Do not pass secrets via command line/logs.
- Do not embed secrets in Docker images or source control.

### 31.3. Database

- Use TLS connections and a least-privilege DB user.
- Migrations are reviewed and executed via deployment pipelines.
- Index digest/token lookup, expiry, and client/grant queries per workload.
- Rehearse backups/encryption/restores.
- Do not grant the RS direct access to the token database; the RS calls introspection.

### 31.4. Network

- Public Clients access only necessary endpoints.
- The introspection endpoint accepts traffic only from trusted RS/network boundaries while still authenticating callers.
- The token endpoint has rate limits and abuse controls.
- TLS certificate/hostname verification is always enabled.
- Do not use trust-all or disable hostname verification to work around environment errors.

### 31.5. Deployment order

1. Deploy DB schema/compatible migrations.
2. Provision issuer/resource/client registrations.
3. Deploy AS with token persistence and introspection.
4. Verify AS health, token issuance, and introspection synthetic probes.
5. Provision RS introspection credentials.
6. Deploy RS audience/scope validation and default-deny routes.
7. Canary Client issuance + protected API.
8. Verify revocation, expiry, and AS outage behavior.
9. Expand traffic through capacity gates.

Do not open protected traffic before AS/RS contracts and negative tests pass.

### 31.6. Rollback

Binary rollbacks must not blindly roll back token/revocation state or key epochs. Schemas must maintain backward compatibility; if rollback code cannot read the current schema, halt rollout and follow an approved migration strategy. Never restore a stale positive cache to reduce errors.

## 32. Operations runbook when issuance or introspection fails

1. **Classify the endpoint:** token endpoint, introspection endpoint, protected API, or database/KMS dependency.
2. **Check status/error category:** invalid_client, invalid_scope, active=false, 429, 5xx, timeout, or TLS/protocol error.
3. **Check client registration:** enabled status, grant type, auth method, scope/resource allowlist.
4. **Check secret version:** whether the client and AS/RS are using the right version.
5. **Check issuer/resource config:** endpoint, TLS hostname, audience identifier, and policy version.
6. **Check AS dependencies:** DB pool, KMS, replication lag, outbox, and thread/connection capacity.
7. **Check retry behavior:** attempts per logical operation, retry ratio, deadline, retry budget.
8. **Enable load shedding if needed:** rate-limit clients/routes without bypassing authentication.
9. **Check circuit breaker/bulkhead:** fail fast when AS is overloaded, avoiding unbounded queues.
10. **Check cache freshness:** positive entry expiry, revocation invalidation, stale snapshots, and cache namespaces.
11. **Probe synthetic tokens:** active, inactive, expired, revoked, wrong audience, and insufficient scope.
12. **Check RS filter path:** raw Bearer requests through real protected endpoints.
13. **If revocation is slow:** check outbox/CDC/event gaps and cache invalidation.
14. **If key compromise occurs:** rotate/revoke credentials, fence token generation per incident policy.
15. **Reopen traffic gradually:** canary, monitor p95/p99, 401/403/429/503, and AS load.
16. **Document the incident:** timeline, affected clients/resources, revocation gap, data exposure, and remediation.
17. **Add regression tests:** reproduce the exact failure that occurred.
18. **Review policy:** update TTL/scope/audience/secret/retry/cache based on evidence.

### 32.1. Do not use fail-open as a mitigation

If the AS is unavailable, do not permit requests because a token "looks like a token" or because the cache is stale. Only use verified snapshots still eligible per policy; without evidence, fail closed.

### 32.2. Distinguishing 401 and 503

- Confirmed invalid/inactive token: authentication failure, typically 401 with Bearer error invalid_token.
- Missing scope: authorization failure, typically 403 with insufficient_scope.
- AS dependency unavailable: service/dependency failure, possibly 503 per API contract.
- RS caller authentication to AS fails: internal configuration/dependency error; do not conclude the user token is invalid.

### 32.3. Post-incident

Check logs/traces to ensure no bearer tokens or client secrets were recorded; revoke affected tokens/credentials, delete/redact copies per retention policy, and verify cache invalidation.

## 33. Milestone-based project implementation plan

| Milestone | Work | Output |
|---|---|---|
| M0 — Design | Finalize grants, clients, resources, scopes, TTL, issuer, trust boundaries | Architecture + threat model |
| M1 — AS registration | Provision client, auth method, grant/scope/resource policy | Registered client |
| M2 — Token issuance | Configure reference token, persistence, token response | Working token endpoint |
| M3 — Introspection | Authenticate RS caller, introspect active/inactive | Introspection contract |
| M4 — RS integration | Opaque introspector, audience/scope checks, default deny | Protected Orders API |
| M5 — Lifecycle | Expiry, revoke, grant/client disable | Lifecycle tests |
| M6 — Resilience | Timeouts, bounded retries, caching, breakers, bulkheads | Failure behavior |
| M7 — Security | Redaction, audit, key/secret rotation, tenant boundaries | Security evidence |
| M8 — Release | Load/chaos tests, canary, runbook, sign-off | Release-ready project |

### 33.1. Definition of Done

- Tokens are issued only to authenticated/authorized clients.
- Scopes and audiences do not exceed policy.
- Token handles have high entropy and contain no readable claims.
- Token state is persisted before returning responses.
- Introspection serves only authenticated RS callers.
- RS enforces audience, scope, and business authorization.
- Expiry/revocation have integration tests.
- AS outages never fail-open.
- Logs/metrics contain no raw tokens/secrets.
- Restarts preserve authorization state.
- Runbooks and owners are identified.
- Acceptance tests are executed on exact dependency versions.
## 34. Code review and release readiness checklist

### 34.1. OAuth protocol and Client registration

1. Is the issuer fixed and configured server-side?
2. Is the token endpoint HTTPS-only?
3. Are confidential clients authenticated with the right method?
4. Do public clients avoid embedded shared secrets?
5. Are grant types allowlisted per registration?
6. Are disabled clients prevented from requesting new tokens?
7. Are requested scopes intersected with allowed policy?
8. Are resources/audiences selected from an allowlist?
9. Is Client Credentials prevented from impersonating user identities?
10. Does the Authorization Code extension use PKCE and exact redirect URIs?

### 34.2. Token generation and persistence

11. Does the token handle use a CSPRNG?
12. Is entropy at least 256 bits?
13. Does the token contain no readable subject/scope/audience/expiry?
14. Is the token not a disguised JWT?
15. Does a custom store avoid keeping raw bearer tokens long-term?
16. Are HMAC keys stored outside the database?
17. Do key versions/rotation have a clear lifecycle?
18. Does the token digest have a unique constraint/index?
19. Are token records linked to grant/client/resource?
20. Are expiry and state persisted transactionally?
21. Does commit succeed before returning the token?
22. Are audit/outbox events free of raw tokens?
23. Does cleanup of expired records preserve state needed for revocation/auditing?
24. Do framework reference stores and custom stores avoid becoming two competing authorities?

### 34.3. Introspection and Resource Server

25. Are introspection callers authenticated?
26. Can only authorized RS instances call the endpoint?
27. Is response metadata allowlisted?
28. Do unknown/revoked/expired tokens never return active?
29. Are AS DB/KMS outages prevented from masquerading as active=false?
30. Does the RS verify issuer and audience by exact match?
31. Does the RS enforce scopes at route/method boundaries?
32. Does the RS still enforce tenant/object ownership?
33. Does active token not equate to permitAll?
34. Is dependency unavailable distinct from invalid_token?
35. Is wrong audience rejected even when active=true?
36. Does insufficient scope return 403 per contract?

### 34.4. Lifecycle and resilience

37. Does TTL have a maximum policy?
38. Does expiry use trusted server time?
39. Does revocation have durable state/events?
40. Is the revoke-to-denial SLA measured?
41. Is positive cache TTL clamped by exp/freshness?
42. Are AS errors prevented from being negative-cached?
43. Do retries have max attempts and an overall deadline?
44. Does the retry classifier whitelist transient errors?
45. Are retry budgets/circuit breakers/bulkheads verified?
46. Is refresh rotation single-use and atomic if enabled?
47. Are old refresh tokens prevented from blind retries?
48. Do AS outages never fail-open?
49. Can AS restarts still look up token state?
50. Do restores/DR never resurrect revoked tokens?

### 34.5. Observability, privacy, and release

51. Are raw access/refresh tokens excluded from logs?
52. Are client secrets/private keys excluded from logs?
53. Are metric labels bounded and free of token fingerprints?
54. Are issuance/introspection/revocation audited?
55. Are AS 401 caller errors separated from user invalid tokens?
56. Are dashboards available for p95/p99, active/inactive, and dependency errors?
57. Are alerts configured for revoke propagation/cache freshness?
58. Are load/chaos tests run for unique-token and hot-token bursts?
59. Are outage, secret rotation, and revocation incident runbooks ready?
60. Has the security owner signed off before opening production traffic?

### 34.6. PASS criteria

The project PASSES only when token issuance, introspection, audience/scope authorization, expiry/revocation, persistence, error semantics, and operational controls are all proven together by integration tests/evidence. A token endpoint returning HTTP 200 is not enough to prove the project is secure.

## 35. Self-check questions and answers

**1. What is an opaque access token?**  
A bearer/reference token whose handle carries no directly readable claims; the RS queries the AS via introspection to verify state and metadata.

**2. Is an opaque token inherently more secure than a JWT?**  
No. It reduces claim exposure inside the handle, yet it remains a credential that can be replayed if stolen.

**3. Who decides if a token is active?**  
The AS authoritative state per RFC 7662 and the system contract.

**4. Does the RS need to check audience after active=true?**  
Yes. Active does not prove the token was issued for the intended resource/API.

**5. How does scope differ from audience?**  
Scope describes permitted permissions/actions; audience/resource identifies which APIs/resources are allowed to accept the token.

**6. Can a Client grant itself scopes via request parameters?**  
No. The request scope is only a request; the AS must intersect it with client/grant/resource policy.

**7. Why use Client Credentials for the baseline project?**  
It demonstrates machine-to-machine issuance without user login; it must not be used to represent a user.

**8. Why not issue refresh tokens for Client Credentials?**  
The client can request a new access token via client authentication; OAuth 2.0 states refresh tokens should generally not be issued for this grant.

**9. Why do tokens need high entropy?**  
An opaque handle is a bearer secret; high entropy makes guessing/brute-forcing infeasible.

**10. Should raw opaque tokens be stored in the DB?**  
Custom stores typically store only an HMAC digest/reference and metadata; framework stores must follow the framework's security model/documentation.

**11. What does an HMAC digest help with?**  
It enables looking up token records without retaining raw bearer values; the key must be managed separately and versioned.

**12. Why not use UUIDs as access tokens?**  
Standard UUIDs do not provide a sufficiently clear entropy/security contract for bearer credentials; use a CSPRNG with defined entropy.

**13. Which cache headers does a token response require?**  
RFC 6749 requires no-store and no-cache directives to prevent caching bearer responses.

**14. Which HTTP method does an introspection request use?**  
HTTP POST per RFC 7662.

**15. Which credential does the RS use to authenticate introspection?**  
The registered RS/client's own credential; never use a user's access token for caller authentication.

**16. Should HTTP 200 active=false from the AS be retried?**  
No. That is a valid negative token-state result.

**17. Does AS HTTP 401 mean the user's access token is invalid?**  
Not necessarily; the RS caller credentials may be wrong. Separate error categories must be maintained.

**18. Should an AS timeout construct a principal from the token handle?**  
No. Without a verified result or an eligible verified snapshot, fail closed.

**19. Why is a transaction needed when issuing tokens?**  
So that the token record, grant linkage, and durable events commit consistently before returning the bearer credential.

**20. What if DB commit succeeds but the token response is lost?**  
The client faces outcome ambiguity; do not assume the token endpoint is idempotent. Follow grant/provider semantics and TTL/rotation policies.

**21. Why is audience validation needed at the RS?**  
To prevent a token issued for one API from being replayed at a different resource server.

**22. What should be returned for insufficient scope?**  
Typically 403 insufficient_scope per the Bearer/API contract; the token may still be active.

**23. When is a token inactive?**  
When it is unknown, expired, revoked, or fails AS lifecycle/security policy.

**24. What bounds positive cache TTL?**  
It must not exceed token expiry or the revocation freshness budget.

**25. Should AS timeouts be negative-cached?**  
No. A timeout is a dependency failure, not a confirmed inactive token.

**26. What risk does refresh token rotation carry?**  
Retrying an old refresh token after the AS already consumed it can trigger reuse detection and revoke the family.

**27. Why is single-flight refresh needed?**  
Multiple concurrent API calls should join a single refresh operation for the same grant/session.

**28. Can both a service mesh and an RS client retry?**  
Only when upper bounds and semantics are controlled; typically assign a single retry owner to avoid amplification.

**29. Which metrics are important?**  
Logical issuance/introspection operations, HTTP attempts, latency, active/inactive counts, dependency errors, retry ratios, and revoke propagation.

**30. What is the most important Definition of Done?**  
A token is accepted only when the AS verifies it is active, the RS verifies the exact audience/scope and business policy, and lifecycle/resilience never create a fail-open path.

## 36. Tiered hands-on labs

### 36.1. Lab A — Register a confidential client

Create an Orders client with client authentication, client_credentials grant, scopes orders.read/orders.write, and the Orders resource. Test disabled clients, wrong secrets, and disallowed grants.

**Output:** Client registration and negative tests.

### 36.2. Lab B — Issue reference tokens

Configure Spring Authorization Server reference token format, short token TTL, and persistent authorization service. Call the token endpoint with a test client.

**Output:** Redacted token response and evidence that the token is not a JWT.

### 36.3. Lab C — Verify persistence across restarts

Issue a token, restart the AS, and introspect again. If the token loses state, inspect the JDBC service, schema/migrations, and transactions.

**Output:** Persistence integration test.

### 36.4. Lab D — Integrate Orders Resource Server

Configure opaque-token introspection, require orders.read for GET orders, require orders.write for POST, and apply default deny. Call the API with a real token in the test environment.

**Output:** Real filter-chain integration tests.

### 36.5. Lab E — Audience isolation

Create a Billing token and an Orders token. Send each across to the other RS; assert wrong audience is rejected even when the AS reports active.

**Output:** Cross-resource negative tests.

### 36.6. Lab F — Expiry and revocation

Issue a token, advance the test clock to expiry, revoke a token before expiry, and verify introspection. Measure revoke-to-denial when caching is enabled.

**Output:** Lifecycle tests and freshness measurements.

### 36.7. Lab G — Custom HMAC store

On a separate learning branch, generate 256-bit handles, store HMAC digests, look up by key version, and rotate HMAC keys. Do not run alongside the framework store as two authorities.

**Output:** Digest/key-rotation test suite.

### 36.8. Lab H — Resilience game day

Simulate AS 429/503/timeouts, KMS unavailability, DB pool exhaustion, and cache cold starts. Verify max attempts, deadlines, retry budgets, breakers, bulkheads, and fail-closed behavior.

**Output:** Chaos report and retry metrics.

### 36.9. Lab I — Secret rotation

Rotate the client secret and RS introspection credential via the secret manager. Verify overlap/rollout, old credential rejection, and proper alert classification.

**Output:** Rotation runbook + audit evidence.

### 36.10. Lab J — Full release rehearsal

Run the test matrix, load-test hot/unique tokens, verify redaction, backup/restore, and canary traffic. Obtain security owner review.

**Output:** Signed-off release checklist.

## 37. Extended test matrix: scenarios 41–100

The table in section 27 covers 40 baseline scenarios. This table adds 60 scenarios to reach 100 test cases, covering concurrency, persistence, privacy, lifecycle, caching, deployment, and recovery.

| # | Group | Scenario | Required outcome |
|---|---|---|---|
| 41 | Client | Client secret expired/rotated | Secret version mismatch detected; no token issued. |
| 42 | Client | Client authentication method mismatch | Reject per protocol; safe audit. |
| 43 | Client | Public client sends fake shared secret | Do not treat body/client ID as authentication. |
| 44 | Client | Client requests scope outside allowlist | invalid_scope; do not widen permissions. |
| 45 | Client | Client requests unregistered resource | Reject; do not echo arbitrary resource as audience. |
| 46 | Client | Client disabled after token issuance | Old tokens inactive per policy. |
| 47 | Client | Client registration scopes modified | Policy change audited and affects proper grants. |
| 48 | Client | Concurrent token requests | Unique handles and bounded rate. |
| 49 | Client | Token endpoint receives duplicate parameter | invalid_request; no ambiguity. |
| 50 | Client | Token endpoint receives oversized request | Reject before wasting unnecessary resources. |
| 51 | Handle | Random generator replaced with Random | Security review/test fails. |
| 52 | Handle | Entropy lower than policy | Release gate fails. |
| 53 | Handle | Token handle contains subject/scope | Privacy/design review fails. |
| 54 | Handle | Token sent in URL | Gateway/test detects; unsupported. |
| 55 | Handle | Raw token appears in logs | Redaction test fails. |
| 56 | Handle | Digest collision/unique conflict | Generate new handle bounded; no infinite loop. |
| 57 | Handle | Unknown token version prefix | Controlled inactive/contract response. |
| 58 | Handle | HMAC key version retired | Token not accepted outside key lifecycle policy. |
| 59 | Handle | HMAC key unavailable | Dependency failure; fail closed. |
| 60 | Handle | DB dump leaked | No raw bearer tokens; independent key. |
| 61 | Persistence | DB transaction rollback | No token response returned. |
| 62 | Persistence | Outbox insert fails | Token + event transaction rolls back per design. |
| 63 | Persistence | AS restart after issuance | Token state remains lookable. |
| 64 | Persistence | Backward-incompatible schema migration | Deployment gate halts. |
| 65 | Persistence | DB replica lag | Introspection consistency policy enforced. |
| 66 | Persistence | Duplicate revoke event | Idempotent state transition. |
| 67 | Persistence | Revocation event sequence gap | Alert/reconcile; never assume complete. |
| 68 | Persistence | Cleanup job deletes grant state too early | Retention/integrity test fails. |
| 69 | Persistence | Token record missing issuer | Reject; do not assume configured issuer. |
| 70 | Persistence | Token record missing audience | Reject when resource binding required. |
| 71 | Introspection | Public client calls endpoint | 401/403 per caller auth contract. |
| 72 | Introspection | RS credential expired | Dependency/config alert, not user invalid token. |
| 73 | Introspection | RS caller lacks introspection permission | Deny and audit. |
| 74 | Introspection | Response active field has wrong type | Protocol failure; do not coerce. |
| 75 | Introspection | Response metadata contains excess PII | Response allowlist/redaction fails. |
| 76 | Introspection | Response has active=true but wrong issuer | RS rejects. |
| 77 | Introspection | Response has active=true but wrong audience | RS rejects. |
| 78 | Introspection | Response has active=true but past exp | Reject per contract/current time. |
| 79 | Introspection | AS returns 200 active=false | Single request; do not retry. |
| 80 | Introspection | AS returns 401 for RS caller | Stop retrying; config failure category. |
| 81 | RS | Correct scope, correct audience | Protected route allowed. |
| 82 | RS | Missing scope | 403; controller does not execute. |
| 83 | RS | Different audience | Reject; controller does not execute. |
| 84 | RS | Different issuer | Reject. |
| 85 | RS | Unknown route | Default deny. |
| 86 | RS | Client-supplied Tenant ID | Never use as trusted authorization context. |
| 87 | RS | Cross-tenant order ID | Object authorization denies. |
| 88 | RS | DPoP/mTLS-bound token without valid proof | Reject if sender constraint enabled. |
| 89 | RS | Method GET/POST scope mapping | Each method requires exact authority. |
| 90 | RS | AS outage with no eligible cache | Fail closed/dependency unavailable. |
| 91 | Cache | Positive TTL longer than exp | Cache entry clamped or test fails. |
| 92 | Cache | Revoke event arrives while entry alive | Invalidate within SLA. |
| 93 | Cache | AS timeout is negative-cached | Test fails. |
| 94 | Cache | Redis restores stale positive snapshot | Flush/rotate namespace or revalidate. |
| 95 | Cache | L1 cache persists across restart/deploy | No stale principal reuse. |
| 96 | Cache | Cache key does not bind audience | Cross-resource cache collision test fails. |
| 97 | Cache | Cache key uses raw token | Security/privacy test fails. |
| 98 | Cache | Single-flight leader timeout | Future/permit cleanup, proper waiter outcome. |
| 99 | Cache | Unique-token spray | Bounded leaders/queues/retry budget. |
| 100 | Release | Full end-to-end canary | Issue, introspect, authorize, revoke, expire, and outage probes all pass. |

### 37.1. Running the matrix

Group tests by unit, integration, contract, load, chaos, and E2E. Use test-only clients/keys/tokens; never place production bearer credentials in test artifacts. Record expected call counts and side effects, not merely HTTP statuses.

## 38. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, token endpoint, access token and refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token presentation, invalid_token and insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and lifecycle semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): authenticated introspection, active state and metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth and sender-constrained token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigation and modern security practices.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, response status and cache semantics.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): registered clients, token settings, authorization service and protocol endpoints.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection integration.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorities, authorization managers and method security.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage, access, rotation and lifecycle.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redaction and sensitive data exclusion.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): cryptographic key/data storage.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default and object-level authorization.
- [PostgreSQL Documentation — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): atomic commit/rollback.
- [PostgreSQL Documentation — Indexes](https://www.postgresql.org/docs/current/indexes.html): index selection and lookup performance.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle and protection.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, audit, identification and contingency controls.

**Implementation note:** The schemas, token prefixes, TTLs, metrics, Java snippets, and test examples in this lesson are hands-on models. Verify against actual Spring Boot/Spring Security/Spring Authorization Server versions, database engines, KMS/secret managers, grant semantics, and API error contracts. Do not treat the custom HMAC store example as the default schema of Spring Authorization Server. No builds/tests were executed on a repository in STEP 4.

## 39. Conclusion: issuing a token is a stateful authorization decision

Issuing an opaque access token is not merely generating a random string and returning it to the Client. The AS must authenticate the client/grant, compute granted scopes, bind resource/audience, apply lifetime, persist authorization state, and return the token only after the transaction succeeds. The RS must verify the token via introspection, then check audience, scope, and business authorization on every request.

A solid hands-on implementation preserves the following principles:

1. **Tokens are bearer credentials:** generated with a high-entropy CSPRNG, protected over TLS, and never logged.
2. **The AS is the authority:** token state, grants, clients, expiry, and revocation are decided on the AS.
3. **Clients cannot self-grant scopes:** the AS grants only allowlisted/approved privileges.
4. **Audience restricts the resource:** the RS checks exact resource identifiers rather than trusting active=true alone.
5. **Persistence before response:** tokens must not be returned before authorization state commits.
6. **Clear authority between reference tokens and custom stores:** never create two competing sources of token state.
7. **Controlled introspection:** only authenticated/authorized RS callers receive metadata.
8. **Complete lifecycle:** expiry, revocation, client/grant disabling, and refresh rotation are tested.
9. **Bounded resilience:** timeouts, retry budgets, cache freshness, breakers, and bulkheads must never fail-open.
10. **Evidence before release:** integration tests traversing the real filter chain, negative tests, auditing, metrics, runbooks, and security sign-off.

**The project is complete when the Client obtains policy-compliant opaque tokens, the RS accepts only active tokens for the right audience/scope, and expired or revoked tokens lose access within the committed freshness objective.**
