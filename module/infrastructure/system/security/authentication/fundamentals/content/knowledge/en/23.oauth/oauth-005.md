# Resource Server — The Resource Server in OAuth 2.0

A mobile application authenticates a user through an identity provider, receives an access token, and calls an orders API. The API receives that token and decides whether to return data. The API component responsible for receiving and validating access tokens, identifying the principal, enforcing permissions, and protecting resources is called the **resource server**.

The resource server is a critical trust boundary in OAuth 2.0. It typically neither authenticates user passwords nor issues access tokens; that is the responsibility of the authorization server or identity provider depending on the architecture. The resource server must verify that the token was issued by a trusted issuer, intended for the exact API, still valid, and carries appropriate permissions. Afterward, it must still verify permissions on the specific resource, such as whether the user is allowed to view orders belonging to their account.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, this lesson connects credentials, authentication, tokens, sessions, and authorization. Learners will learn how to implement a resource server for JWT and opaque tokens, verify issuer/audience/expiry/signature, use JWKS or introspection, map scopes to authorities, handle revocation and errors, and defend against token theft, replay, confused deputy, and cross-tenant access.

## 1. Where Does the Resource Server Sit in OAuth?

OAuth 2.0 is an authorization framework. The core roles include:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity with authority over the resource; usually a user | Owner of an order |
| **Client** | Application requesting an access token and calling APIs | Mobile app, web backend, service |
| **Authorization server (AS)** | Authenticates/authorizes per flow, issues access tokens, and manages grants | Identity platform or OAuth server |
| **Resource server (RS)** | Protects APIs/resources and validates access tokens | Orders API, Payments API |

Simplified flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    U->>C: Start login / grant permission
    C->>AS: Authorization request
    AS->>AS: Authenticate user and apply consent/policy
    AS-->>C: Authorization code
    C->>AS: Exchange code for token
    AS-->>C: Access token
    C->>RS: API request + access token
    RS->>RS: Validate token and policy
    RS-->>C: Resource if permitted
~~~

The resource server receives the **access token** as a credential to access resources. The token can be an opaque string or a JWT. The resource server must not infer permissions from client-side login state, a cookie from another domain, or user information self-reported in the request body.

### Resource Server Is Not the Authorization Server

- The authorization server decides whether to issue a token to the client based on grant, client, subject, consent, and policy.
- The resource server decides whether to accept the token for a specific API, then verifies permissions on the resource.
- A system may combine both roles in one product, but logical boundaries and administrative permissions must remain clear.

The resource server should not self-issue tokens simply because a request has a valid username or API key. Nor should the authorization server decide all object-level access across every API when the resource server holds the business data that needs checking.

## 2. What Does an Access Token Carry?

An access token represents granted permissions within a defined scope and timeframe. It is typically associated with a subject, client, audience, scope, and lifetime. A token does not necessarily prove the user entered a password directly into the resource server.

Common claims/attributes:

| Claim / field | Meaning | What the Resource Server Must Do |
| --- | --- | --- |
| `iss` | Issuer that issued the token | Trust only configured/onboarded issuers |
| `sub` | Subject the token represents | Map to a stable principal within the exact issuer/tenant |
| `aud` | Resource/API the token was issued for | Require match with the current API or allowed audience |
| `exp` | Expiration timestamp | Reject after expiry, with small clock skew per policy |
| `nbf` | Not-before timestamp | Do not accept before that time |
| `iat` | Issued-at timestamp | Can be used to evaluate token age and policy |
| `jti` | Token ID | Can support denylists or replay investigation |
| `scope` | Granted scope permissions | Map to authorities and enforce per endpoint/action |
| `client_id` / `azp` | Issued or authorized client | Apply client-specific policy when needed |
| `tenant` / organization claim | Organizational scope | Trust claim only per verified profile; check resource tenant |
| `cnf` | Confirmation info binding token to a key/certificate in some profiles | Verify corresponding proof-of-possession if required by token |

Not every access token contains all the fields above. Opaque tokens may not expose claims to clients or resource servers; the resource server checks status via introspection. JWTs may also use custom profiles. Implement according to the token contract agreed with the issuer rather than guessing structure from a sample token.

### Do Not Confuse Access Token with ID Token

An ID token in OpenID Connect tells the client the user authentication result. An access token is intended for the resource server to call APIs. An ID token with a valid signature whose audience is the web client is not a valid access token for the Orders API. The resource server must reject tokens of the wrong type or wrong audience, even if the signature is valid.

### Tokens Are Bearer Credentials

With a bearer token, whoever possesses the token can use it within the granted scope and lifetime. Therefore:

- Transmit tokens only in the Authorization header over HTTPS.
- Never place tokens in URLs, query strings, fragments, logs, or analytics.
- Never send tokens to hosts or APIs outside the audience.
- Store tokens in storage suited to the client type; reduce exposure from XSS, malware, and crash dumps.
- Use access tokens with reasonable lifetimes; consider sender-constrained tokens if risk warrants.

## 3. Verification Pipeline at the Resource Server

A secure resource server does not stop at parsing a token or verifying a single signature. Typical pipeline:

~~~mermaid
flowchart TD
    A[Receive API request] --> B[Read Authorization Bearer]
    B --> C[Check syntax and input bounds]
    C --> D[Select validator per token profile]
    D --> E[Verify signature or introspection]
    E --> F[Check issuer, audience, expiry, token type]
    F --> G[Check status / revocation if policy requires]
    G --> H[Build principal and authorities]
    H --> I[Endpoint and object-level authorization]
    I --> J[Execute business logic]
~~~

Actual ordering may adjust some steps for optimization, but **unverified claims must never be used to grant permissions or access data**. The resource server must determine the token profile before trusting structure, then apply all mandatory validation rules.

### Key Steps

1. **Extract token:** read from the Authorization header in Bearer format or configured sender-constrained mechanism. Reject ambiguous multiple token sources.
2. **Determine token type:** JWT, opaque, or another profile per endpoint/issuer; never pick a verifier arbitrarily based on untrusted data.
3. **Cryptographic/status verification:** for JWTs, verify signature using trusted keys; for opaque tokens, introspect or query status.
4. **Context verification:** issuer, audience, lifetime, token type/profile, client, and mandatory claims.
5. **Revocation check:** denylist, introspection, session/account version, or corresponding policy if access must be cut off before expiry.
6. **Build principal:** obtain subject, tenant, client, and authorities from the verified token or trusted introspection response.
7. **Authorization:** check scopes/roles and permissions on the object, tenant, and business state.
8. **Execution:** perform the action only after all checks pass; record appropriate audits and never log tokens.

## 4. Validating JWT Access Tokens

A JWT typically consists of header, payload, and signature. The payload is Base64url-encoded, not encrypted by default; anyone holding the token can read claims. The signature protects integrity and origin under a trusted key.

### 4.1. Signature and Algorithm Verification

The resource server must:

- Select allowed algorithms from server configuration; never trust arbitrary algorithms in the JWT header.
- Reject unsupported or policy-disallowed algorithms; never accept `alg=none` for tokens requiring signatures.
- Use keys bound to the configured issuer, typically retrieved from a trusted JWKS endpoint.
- Verify the signature before trusting claims in the payload.
- Never fetch keys from untrusted token-declared URLs like `jku`/`x5u`, unless a tightly controlled profile permits it.
- Verify key type, algorithm, and intended usage; prevent algorithm confusion.

### 4.2. Issuer and Audience

`iss` identifies the authorization server that issued the token. `aud` identifies the resource server or set of resources the token was issued for. Both values must be validated independently:

- Accept only issuers in the API's trust configuration.
- Audience must contain the exact identifier of the current resource server or match the deployed profile.
- Never accept a token solely because its signature is valid if `aud` belongs to another API.
- In multi-issuer systems, prevent tokens from issuer A from being verified with keys or policies of issuer B.
- With multiple audiences, apply `azp`/authorized party rules per the token profile if applicable.

Audience restriction helps prevent token substitution: a token issued for the profile API must not automatically work at the payments API.

### 4.3. Timestamps and Token Type

Validate `exp` and `nbf` if present; a small clock skew may be allowed to handle clock drift, but it must be bounded and monitored. `iat` can be used to cap token age or detect anomalous tokens. Do not widen lifetimes excessively just to avoid clock errors.

If the issuer issues JWT access tokens under an OAuth profile, the resource server should verify the token type/profile per contract, such as `typ` matching access tokens when required by the profile. Never share a permissive decoder across ID tokens, access tokens, logout tokens, and other business JWTs.

### 4.4. Scopes and Claims

Once the token is valid, the resource server converts scopes into checkable permissions. Examples:

| Scope | Illustrative Meaning | API Requirement |
| --- | --- | --- |
| `orders.read` | Read orders | GET `/api/orders/**` |
| `orders.write` | Create/update orders | POST/PATCH `/api/orders/**` |
| `payments.refund` | Request a refund | POST `/api/payments/*/refund` |
| `profile.read` | Read profile | GET `/api/profile` |

Scope is a coarse-grained granted permission. It does not automatically permit accessing every object of that type. For instance, `orders.read` does not mean a user may read every customer's orders; owner/tenant checks are required at the data layer.

## 5. JWKS and Signing Key Management

A JWT verifier typically obtains public keys from the issuer's JWKS (JSON Web Key Set). The token header includes `kid` to hint at the corresponding key. The resource server needs clear caching and rollover policies.

### Key Selection Process

1. Select the issuer from trust configuration or transaction/resource policy.
2. Fetch JWKS from the configured endpoint for that issuer over HTTPS with TLS verification.
3. Select the key matching `kid`, key type, algorithm, and appropriate metadata.
4. Verify the signature.
5. If `kid` is unknown, refresh JWKS once within bounds and rate limits; if still not found, reject.

Never call an arbitrary JWKS URL from the token header; doing so can create SSRF or cause the API to trust an attacker's key. Never refresh unboundedly upon receiving many unknown `kid` values, as an attacker could exhaust the issuer or resource server.

### Rotation and Caching

The issuer may publish a new key before signing tokens with it, then retire the old key after old tokens expire. The resource server should:

- Cache JWKS per HTTP cache headers/reasonable TTL and support rate-limited refreshes.
- Accept overlap of old/new keys per trust policy during planned rollovers.
- Never continue trusting a key removed from trust policy indefinitely due to stale cache.
- Handle JWKS outages: use cached keys only if still trusted by policy and the token passes all checks; never skip signature validation.
- Monitor unknown `kid`s, signature errors, cache age, and key-change events.

If a signing key is compromised, perform emergency distrust/rotation, evaluate tokens signed during the exposure window, and update verifiers. Rotating a signing key differs from revoking a single token; it can affect many tokens simultaneously.

## 6. Opaque Tokens and Introspection

Opaque tokens are typically random strings containing no directly readable claims. The resource server sends the token to the authorization server's introspection endpoint over an authenticated channel. The AS returns the active status and permitted attributes.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: Request + opaque access token
    RS->>AS: Introspection request over TLS with client auth
    AS->>AS: Validate token, grant, status, and expiry
    AS-->>RS: active, sub, aud, scope, exp...
    RS->>RS: Validate audience, scope, and object permissions
    RS-->>C: API response
~~~

An `active=true` response indicates the token is active according to the issuer at introspection time; the resource server still must check audience, scope, tenant, and business permissions. Never treat `active=true` as full access to the entire API.

### Securing Introspection

- Only registered/authorized resource servers may call the endpoint.
- Use appropriate client authentication, such as `private_key_jwt`, mTLS, or a protected client secret per policy.
- Never send tokens in URLs; use POST over HTTPS.
- Never log token requests/responses.
- Cache results only within a TTL aligned with the revocation latency budget.
- Define fail-open/fail-closed behavior when the AS or network is unavailable.

Opaque tokens make centralized revocation easier, but depend on introspection availability and latency. Caching too long can allow revoked tokens to continue being accepted.

## 7. Building the Principal and Mapping Authorities

After validating the token, the resource server constructs the principal. The principal is the identity used by the API in authorization; it must originate from the verified token or trusted introspection response.

An internal principal may include:

| Attribute | Source | Usage |
| --- | --- | --- |
| `issuer` | Verified `iss` claim | Namespace for subject and trust policy |
| `subject` | Verified `sub` claim | User/service identifier within the issuer |
| `clientId` | Verified claim/profile | Client- or workload-specific policy |
| `tenantId` | Profile-trusted claim or server-side mapping | Organizational data isolation |
| `scopes` | Scope claim/introspection | Coarse-grained permissions |
| `roles` | Mapped from groups/claims per policy | Application permissions; do not trust arbitrary claims |
| `tokenId` | `jti` if present | Auditing, denylist, or investigation |
| `authContext` | Profile assurance claims | Step-up or sensitive policy when supported |

Never use email as the sole principal key if email can change or collide across issuers. With federation, a stable identifier typically must preserve both issuer and subject. For service accounts, identity must bind to the authorized workload/client.

### Scope Mapping

For example, scope `orders.read` may map to internal authority `SCOPE_orders.read`. The GET endpoint checks that authority. However, mapping must remain consistent between the issuer and the API; do not automatically turn every group claim into an admin role.

If the issuer uses arrays, space-separated strings, or nested claims, the parser must match the exact profile. Never let clients send headers like `X-User`, `X-Roles`, or `X-Tenant` to override the verified principal. If a gateway forwards the principal to a backend via internal headers, authenticate the gateway, strip matching headers from external requests, and protect the internal hop.

## 8. Authorization: Scope Does Not Replace Resource Checks

The resource server enforces at least two layers of authorization:

1. **Endpoint/function-level:** does the token carry the required scope or authority for the operation?
2. **Object/resource-level:** does the principal have permission on the specific resource in the current tenant/scope?

Example:

~~~text
Valid token:
  sub = user-42
  tenant = org-a
  scope = orders.read

Request:
  GET /api/orders/order-900

Policy:
  - requires orders.read scope
  - order-900 must belong to tenant org-a
  - user-42 must be the owner or hold granted support permission
~~~

If only scope is checked, `user-42` could try swapping order IDs to read someone else's data. This is Broken Object Level Authorization (BOLA/IDOR). Enforce permissions in the service/repository based on the principal and target object, rather than relying on hard-to-guess IDs.

### Multi-Tenant Isolation

For multi-tenant APIs:

- The tenant must come from a verified claim/mapping or trusted server-side context.
- Never rely solely on a tenant ID in the path/body to determine permission scope.
- Every data query must enforce a tenant constraint.
- Verify the resource actually belongs to the identified tenant; do not merely check that a tenant claim is present.
- Never map groups/roles from different issuers into the same role without an explicit policy.
- Test tokens from tenant A attempting to access tenant B resources.

### Service-to-Service Permissions

The client credentials flow typically issues tokens representing an application/workload without an end user. The resource server must distinguish user tokens from workload tokens, validating client identity, audience, and scope. Never assume every token with `sub` is a human user; depending on the profile, the subject may be a client or service principal.

## 9. HTTP Token Handling and Standard Errors

For bearer tokens, clients typically send:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

Never accept bearer tokens via query strings because URLs can appear in browser history, reverse proxy logs, analytics, and Referer headers. Avoid accepting tokens simultaneously across multiple channels; if a header and cookie contain two different tokens, reject or enforce a single contract.

### 401 and 403

| Status | Typical Meaning | Example |
| --- | --- | --- |
| `401 Unauthorized` | No valid credential or token rejected | Missing token, invalid signature, expired, wrong issuer/audience |
| `403 Forbidden` | Authenticated but insufficient permissions | Valid token but missing scope or does not own resource |

For bearer tokens, responses may include `WWW-Authenticate: Bearer` and appropriate error codes like `invalid_token` or `insufficient_scope` per RFC 6750. Never return sensitive details like internal public keys, full token claims, or stack traces to clients.

### CORS Is Not Authentication

CORS controls whether browser JavaScript can read cross-origin responses; it does not replace access token validation. A request can reach the resource server even if the browser prevents scripts from reading the response. The resource server must still validate tokens and authorization on every request, regardless of CORS.

## 10. Token Revocation and Current Status

Self-contained JWT access tokens can continue passing signature verification until `exp`, even if the authorization server has marked the token revoked. The resource server must choose mechanisms based on risk level:

- Short-lived access tokens to limit the remaining validity window.
- Introspection to query centralized status.
- Denylist by `jti` or token identifier.
- Session/account version or credential version checked per request.
- Sender-constrained tokens to reduce usability of stolen tokens.

### Revocation Latency Budget

Define the time from when the issuer commits a revocation until the last resource server rejects the token. Latency can stem from:

- JWKS or introspection caches;
- denylist replication;
- delayed event buses or consumers;
- stale account/session versions;
- gateway principal caches;
- long-lived connections or session contexts.

Set concrete targets based on risk and test across multiple replicas/regions. Never claim instant revocation if verifiers hold unbounded stale caches.

### Fail-Open and Fail-Closed

If introspection or revocation status is unreachable:

- **Fail-closed:** reject requests when required status cannot be verified; suitable for payment APIs, sensitive data, or administrative operations.
- **Controlled degraded mode:** permit certain low-risk requests based on verified tokens and remaining lifetime; must be strictly bounded.
- **Arbitrary fail-open:** accept every token because the AS failed; should not be used.

Decisions must be documented in the threat model and configured per endpoint sensitivity, rather than letting library defaults decide for the product.

## 11. Sender-Constrained Tokens: Reducing Bearer Theft Risk

A bearer token only needs to be stolen to be used. Some profiles bind the token to a client key/certificate to require proof-of-possession.

### mTLS-Bound Access Tokens

The authorization server issues a token bound to the client's certificate. The resource server verifies the TLS client certificate and checks the confirmation (`cnf`) claim in the token per profile. Copying the token to a device lacking the matching private key is insufficient to call the API.

### DPoP

Demonstrating Proof of Possession (DPoP) uses an asymmetric client key to create a proof for each request. The resource server checks the proof signature, method/URI, timestamp, proof ID, and binding to the access token per profile. DPoP reduces the risk of standalone token theft, but does not protect if an attacker compromises the endpoint or client private key.

Never invent a custom proof format. Use standard libraries and profiles, verify nonces if required by the server, prevent proof replay, and bind exact URIs/methods. Sender constraints supplement token validation; they do not replace issuer/audience/scope checks or revocation.

## 12. Spring Security Resource Server Configuration Example

The example below illustrates an API using JWT access tokens. Use a supported Spring Security version and configure issuer/audience for the real environment.

~~~java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults())
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            );

        // Disable CSRF only when the API strictly uses the Authorization bearer header
        // and does not rely on cookies automatically sent by browsers.
        http.csrf(csrf -> csrf.disable());
        return http.build();
    }
}
~~~

Spring Security can verify JWTs against issuer and JWKS via resource server configuration. However, applications must add audience validators and custom claim/policy checks; never assume minimal configuration satisfies all requirements.

Audience validator example:

~~~java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.com";
    String requiredAudience = "orders-api";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withIssuerLocation(issuer)
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }
        OAuth2Error error = new OAuth2Error(
            "invalid_token", "Required audience is missing", null
        );
        return OAuth2TokenValidatorResult.failure(error);
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience)
    );
    return decoder;
}
~~~

This snippet is a starting example. Verify how the Spring Security version in use handles algorithms, token types, custom claims, and key rollover; add validators for access token profiles and tenant policies if needed. If the API uses cookie sessions instead of bearer-only tokens, do not disable CSRF as shown here.

### Opaque Tokens in Spring Security

Spring Security also supports opaque tokens via introspection. Configuration must specify the introspection URI, client authentication, and authority mapping. Secrets/client credentials must be loaded from a secret manager or secure configuration, never hardcoded in source code.

~~~java
http.oauth2ResourceServer(oauth -> oauth
    .opaqueToken(opaque -> opaque
        .introspectionUri("https://auth.example.com/oauth2/introspect")
        .introspectionClientCredentials(
            introspectionClientId,
            introspectionClientSecret
        )
    )
);
~~~

In production, manage timeouts, retries, caching policies, and introspection failure modes. Never cache `active=true` longer than the committed revocation budget.

## 13. Common Resource Server Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Checking only JWT signature | Validly signed tokens with wrong issuer/audience accepted | Check issuer, audience, expiry, type, and profile |
| Using ID token to call APIs | Client-intended token accepted at resource server | Distinguish token type/profile and audience |
| Accepting `alg=none` or unexpected algorithms | Bypass/algorithm confusion | Server-side algorithm allowlist, use standard libraries |
| Fetching JWKS URL from untrusted token | SSRF or trusting attacker keys | Configure JWKS endpoints per onboarded issuer |
| Unbounded JWKS refresh on unknown `kid` | DoS against resource server/issuer | Rate-limited and cached refreshes |
| Skipping audience check | Token issued for another API reused | Dedicated audience per resource server |
| Trusting scope without object checks | BOLA/IDOR, reading others' data | Object-level and tenant authorization |
| Trusting role/tenant from client headers | Client escalates privileges or switches tenant | Principal from verified token/server-side mapping |
| Ignoring revocation | Stolen JWT works until exp | Introspection/denylist/version/short TTL per risk |
| Caching status too long | Revoked tokens still accepted | TTL/invalidation aligned with revocation latency |
| Logging Authorization header | Tokens leaked in logs/traces | Redact tokens and cookies at every layer |
| Accepting tokens via query string | Tokens appear in URLs/history/referrer | Accept only via header or explicitly designed profile |
| Disabling CSRF in cookie-using APIs | Cross-site requests can perform actions | Disable only when bearer-only; if cookie, keep CSRF defense |
| Fail-open on introspection error | Revoked tokens might still be used | Fail-closed for sensitive endpoints |
| Sharing one key/issuer config across all tenants | Trust boundaries mixed | Explicit issuer/tenant config, never trust arbitrary issuers |

## 14. Testing the Resource Server

| Scenario | Expected Result |
| --- | --- |
| JWT with valid signature, issuer, and audience | Verified; authorization still checked |
| JWT with invalid signature or untrusted key | `401`, no principal created |
| JWT `iss` differs from configured issuer | Rejected |
| JWT `aud` does not contain current API | Rejected |
| JWT expired or before `nbf` | Rejected per clock policy |
| ID token with valid signature but wrong audience/type | Rejected |
| JWT using disallowed algorithm or `none` | Rejected |
| New `kid` after JWKS rollover | Bounded refresh; accepted only after verifying new key |
| JWKS endpoint timeout with valid trusted cached key | Continue per cache policy only; never skip signature validation |
| Opaque token `active=false` | Rejected |
| Introspection endpoint failure | Apply defined fail-closed/degraded policy |
| Valid token missing required scope | `403`/`insufficient_scope` |
| Correct scope but object belongs to another tenant | Object access rejected |
| Revoked token with still-valid JWT signature | Rejected per revocation mechanism if endpoint requires it |
| Token sent in query string | Rejected or channel unsupported; URL containing token not logged |
| Client credentials token calling user-only endpoint | Rejected per principal type/policy |
| Client sends fake `X-User` or `X-Role` | Does not affect principal/authorities |
| Resource server receives duplicate Authorization headers | Ambiguous request rejected |
| DPoP proof replay or wrong method/URI | Proof/token rejected |
| Logs, tracing, and exceptions | Contain no raw access tokens or refresh tokens |

### Practical Scenario

A system has two APIs: `profile-api` and `payments-api`. The authorization server issues a JWT with scope `profile.read` and audience `profile-api`. Because both share a decoder that only checks signatures, `payments-api` accepts this token too. The refund endpoint only checks whether the caller is authenticated, without checking scopes or payment permissions. A user can send a profile token to the payments API and trigger a refund.

**Requirement:** identify the flaws and propose a design fix.

**Solution approach:**

1. Configure a dedicated audience per resource server; `payments-api` must accept only tokens with audience `payments-api`.
2. Validate issuer, signature, algorithm, expiry, `nbf`, and token profile; never check signature alone.
3. The refund endpoint must require an appropriate scope like `payments.refund` and assurance/step-up policy if business logic demands it.
4. Verify the principal has permission on the specific payment, tenant, transaction state, and business limits.
5. Distinguish user tokens from client credentials/service tokens; never let workload tokens automatically represent a user.
6. Use TTL, introspection/denylist, or session state aligned with revocation requirements; never log bearer tokens.
7. Add tests ensuring a profile token with `profile-api` audience calling `payments-api` is rejected before executing business logic.

## 15. Self-Check Questions

1. **How does a resource server differ from an authorization server?** The authorization server issues tokens; the resource server validates tokens and protects APIs/resources.
2. **Why is a valid JWT signature not enough?** You must verify issuer, audience, lifetime, token type/profile, status, and permissions.
3. **Why not use an ID token as an access token?** An ID token is for the client to represent the authentication result; an access token is for the resource server with appropriate audience/scope.
4. **How are opaque tokens verified?** The resource server typically calls introspection or checks status at the authorization server/trusted data store.
5. **Is scope enough to protect an object?** No. You must check owner, tenant, and permissions on the specific resource.
6. **Does a revoked JWT automatically lose cryptographic validity?** No. The resource server needs state mechanisms, denylists, introspection, or suitably short lifetimes.
7. **Does CORS replace token validation?** No. Every request must still validate tokens and authorization server-side.
8. **What problem do mTLS/DPoP solve?** Binding tokens to client keys/certificates to reduce the risk of stolen bearer tokens being used elsewhere.

**Key Takeaway:** The resource server is where an access token turns into an API access decision. Verify the **exact issuer, audience, signature/status, lifetime, and token profile**, construct the principal from trusted data, enforce both scopes and per-resource permissions, and manage revocation/caching within committed latency budgets. A valid token does not mean every action is permitted.
