# Incremental Client Migration

## Learning Objectives

The lesson **"Incremental Client Migration"** belongs to the **"Migration"** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module and guides migrating OAuth 2.0 clients in waves from JWT access tokens to **opaque access tokens**, or onboarding a new group of Clients to the opaque model while the system continues serving active Clients and Resource Servers.

Opaque access tokens are typically verified by a Resource Server (RS) using **RFC 7662 Token Introspection** at the Authorization Server (AS). Therefore, migration is more than changing the token string the AS returns. It affects **Client behavior, token issuance policy, Resource Server validation, AS availability/capacity, revocation semantics, caching, audience/scope enforcement, observability, and rollback**.

After this lesson, learners can:

- Inventory OAuth clients, grants, audiences, scopes, Resource Servers, and dependencies before migration.
- Distinguish **client-by-client migration** from a system-wide token format switch; understand why per-client token format is an AS/vendor-dependent capability rather than a rule guaranteed by RFC 7662.
- Design a JWT + opaque token coexistence phase with trusted routing and clear validation policies.
- Prepare RSs to support both local JWT validation and opaque introspection before flipping the first Client.
- Migrate Clients to treat access tokens as opaque Bearer credentials without decoding/parsing claims or depending on JWT structure.
- Configure AS client registrations, token format, issuer, audience, scope, lifetime, and introspection caller authorization per cohort.
- Roll out canary, pilot, and production waves with metrics, security gates, capacity limits, and stop conditions.
- Manage already-issued legacy tokens, expiry/revocation, refresh-token rotation, logout, and rollback without weakening authentication.
- Test Spring Security, AS introspection, caching, fail-closed behavior, wrong audience/scope, tenant isolation, and mixed-token traffic.
- Build runbooks and completion plans to deprecate the JWT path, rotate credentials, and clean up legacy configuration.

> **Example assumption:** An AS currently issues JWT access tokens for OAuth clients. The team wants to migrate individual Clients to opaque access tokens; RSs may receive traffic from both migrated and unmigrated Clients. Client names, issuers, endpoints, metrics, and YAML below are simulated data or illustrative configs. Not every AS supports selecting JWT/opaque per Client registration; verify your actual AS capabilities before adopting this strategy.

## 1. What Does "Incremental Client Migration" Mean?

### 1.1. The unit of migration is the OAuth Client

An **OAuth Client** is an application/service registered with the AS using an appropriate grant to obtain access tokens. Examples:

- `web-storefront` using Authorization Code + PKCE.
- `mobile-shop` using Authorization Code + PKCE via native-app redirect.
- `orders-worker` using Client Credentials.
- `partner-portal` as a confidential Client with a dedicated audience.
- `legacy-batch` using refresh tokens or client credentials from a legacy system.

"Incremental client migration" means each Client is evaluated, configured, tested, and switched to the new token format in an observable/rollbackable wave. Do not assume all Clients simultaneously change SDKs, issuers, scopes, or refresh-token policies in a single deploy.

### 1.2. Token format is not the OAuth grant type

| Attribute | Example | Meaning |
|---|---|---|
| Grant type | Authorization Code + PKCE, Client Credentials | How the Client obtains a token. |
| Access token format | JWT, opaque | How the AS represents the access token. |
| Token type | Bearer | How the credential is sent to the Resource Server. |
| Audience | `orders-api` | Resource/intended recipient of the token. |
| Scope | `orders:read` | Permissions granted in the token. |
| Lifetime | 10 minutes | Access token duration. |
| Client authentication | private_key_jwt, mTLS, client secret | How the Client authenticates to the AS. |
| RS validation | JWT signature/local claims, opaque introspection | How the RS verifies the access token. |

A Client can keep the same grant type, redirect URI, PKCE, scopes, audience, and Client authentication while changing access token format. However, this depends on AS policy and contract; migration should not inadvertently change multiple attributes at once.

### 1.3. Clients usually do not need to know whether a token is a JWT

A compliant OAuth Client should:

- Receive the access token from the token endpoint.
- Keep the token secure.
- Send the token in `Authorization: Bearer ...`.
- Use `expires_in` or AS-provided metadata to manage lifecycle.
- Refresh/reacquire tokens per grant contract.
- Never parse the access token to make authorization decisions.

If a Client decodes JWT access tokens to read `sub`, `scope`, `aud`, `roles`, or `exp`, that is **coupling that must be eliminated**. UI/business info should come from OIDC ID tokens (for their intended purpose), UserInfo, or authorized APIs, not from internal access token claims.

### 1.4. Parties that must coordinate

| Party | Responsibility |
|---|---|
| OAuth Client team | Avoid depending on token string format; secure token storage/refresh/rotation. |
| Authorization Server team | Issuance policy, token store, introspection endpoint, client registration, revocation. |
| Resource Server team | Support validation coexistence, introspection, audience/scope/tenant checks. |
| Platform/SRE | AS capacity, connection pools, caches, rollout, dashboards, alerts, rollback. |
| Security/IAM | Threat model, caller auth, token lifetimes, revocation SLO, sign-off. |
| Product/partner owners | Test user journeys, partner integrations, and migration windows. |

## 2. Architecture Before, During, and After Migration

### 2.1. Before migration: local JWT validation

~~~mermaid
flowchart LR
    C["OAuth Client"] --> AS["Authorization Server"]
    AS -->|"JWT access token"| C
    C -->|"Bearer JWT"| RS["Resource Server"]
    RS --> J["JWT decoder: signature, issuer, exp, aud"]
    J --> API["Protected API"]
~~~

The RS can verify JWT signatures with public keys/JWKS and check configured claims. No AS call is required per request, but early revocation can be hard to reflect if the RS checks only signatures/expiry without another revocation mechanism.

### 2.2. During migration: coexistence

~~~mermaid
flowchart TD
    C1["Client cohort A: opaque"] --> AS["Authorization Server"]
    C2["Client cohort B: JWT"] --> AS
    AS --> C1
    AS --> C2
    C1 --> RS["Resource Server"]
    C2 --> RS
    RS --> R{"Trusted token validation policy"}
    R -->|"Configured JWT issuer/resource"| J["JWT validation"]
    R -->|"Configured opaque issuer/client context"| O["RFC 7662 introspection"]
    J --> P["Common issuer/audience/scope/tenant policy"]
    O --> P
    P --> API["Protected API"]
~~~

The diagram depicts **trusted configured policy routing**. Never take an unverified token, decode it arbitrarily, and treat `iss`/`aud` contents as a trusted source to bypass a validator.

### 2.3. After migration: opaque path is standard

~~~mermaid
flowchart LR
    C["Migrated OAuth Clients"] --> AS["Authorization Server"]
    AS -->|"Opaque access tokens"| C
    C -->|"Bearer opaque"| RS["Resource Server"]
    RS --> CACHE{"Approved introspection cache"}
    CACHE -->|"Fresh hit"| V["Token + resource policy"]
    CACHE -->|"Miss / expired"| I["RFC 7662 introspection"]
    I --> AS
    AS --> I
    I --> V
    V --> API["Protected API"]
~~~

The JWT path is removed only when no legitimate JWT tokens/clients remain, all downstream consumers have migrated, expiry/revocation windows have closed, and the rollback plan no longer needs to keep the old path.

## 3. Standards Scope and What Depends on the Authorization Server

### 3.1. Relevant standards

- **RFC 6749** defines the OAuth 2.0 authorization framework and token endpoint/grants.
- **RFC 6750** describes Bearer access token usage over HTTP.
- **RFC 7662** defines the token introspection protocol and Boolean `active` response.
- **RFC 7009** defines the token revocation endpoint.
- **RFC 8414** describes AS metadata discovery.
- **RFC 8707** describes resource indicators for audience/resource targeting.
- **RFC 8705** describes mutual TLS and certificate-bound access tokens.
- **RFC 9449** describes DPoP proof-of-possession.
- **RFC 9700** provides OAuth 2.0 Security Best Current Practice.

These RFCs **do not** guarantee every AS has a "JWT/opaque per Client ID" setting, nor do they define a universal API to switch a specific Client's token format. That is typically a vendor/AS-specific capability/configuration or an architecture using separate issuers/realms/authorization servers.

### 3.2. Mandatory questions for the AS vendor/team

1. Does the AS support token format per client registration?
2. Does that setting apply to access tokens, refresh tokens, or both?
3. Can it be chosen per resource/audience/grant/client combination?
4. Is the format selected at issuance time or introspection time?
5. Can JWT and opaque run simultaneously on a single issuer?
6. Does the introspection endpoint support the current caller authentication method (mTLS/private_key_jwt/client secret)?
7. Does introspection metadata include sufficient `iss`/`aud`/`scope`/`exp`/tenant context per RS contract?
8. How does token revocation take effect on already-issued opaque and JWT tokens?
9. Can tokens be revoked by Client/grant/session/family?
10. Are there test/staging environments and capacity limits for rollout?
11. Does the AS support key/versioned policy rollback?
12. Does changing format affect refresh token rotation or existing sessions?

If the AS does not support per-client token formats, **do not assume** you can flip a single registration. Architectural options may include separating issuers/realms/ASs, using migration cohorts via new Client registrations, or migrating an entire isolated resource boundary after preparation; decisions must be approved by AS/security owners.

## 4. Safe Migration Principles

### 4.1. Resource Server ready before Client switches

Safe dependency order:

1. Verify AS opaque issuance/introspection capability.
2. Deploy and test RS validator/cache/policy support.
3. Measure AS capacity and revoke SLO.
4. Deploy Client changes (if Clients have token parsing/storage coupling).
5. Switch one canary Client.
6. Observe security/performance gates.
7. Expand cohorts per plan.

Switching Clients before RSs have opaque support can cause all requests to fail. Turning on opaque issuance before AS introspection/capacity is ready can prevent RSs from verifying tokens.

### 4.2. Do not change multiple variables at once

Each Client wave should hold steady or explicitly document separate changes to:

- Grant type.
- Scopes/consent.
- Audience/resource indicator.
- Access token lifetime.
- Refresh token lifetime/rotation.
- Client authentication method.
- Redirect URIs/CORS.
- RS route and tenant policy.
- Token format.

If token format, audience, scope, and refresh behavior all change together, debugging failures becomes very hard.

### 4.3. Fail closed when verification is not possible

- Opaque token introspection cache miss + AS unavailable: create no principal.
- Cached positive entry past TTL or `exp`: do not use.
- AS HTTP 401 caller differs from HTTP 200 `active:false`.
- Malformed responses/timeouts/5xx must never become `active:true`.
- Never fall back to a JWT decoder simply because opaque introspection failed.
- Never use `permitAll`, default principals, or stale authorization to rescue a rollout.

### 4.4. Keep authorization semantics consistent

JWT and opaque tokens for the same Client must share the same intended authorization contract: issuer, audience, scopes, tenant, subject/client identity, expiry, and sender constraints. If switching formats accidentally grants extra scopes or changes audience, migration becomes a privilege change requiring separate security review.

### 4.5. Every Client wave must have stop conditions

Do not open the next cohort if:

- Authentication/authorization regressions exceed threshold.
- Wrong audience/scope/tenant tests fail.
- AS introspection p95/error rate exceeds budget.
- Revocation detection lag violates SLO.
- Client refresh/login storms or AS DB saturation occur.
- Tokens/secrets leak via logs/traces.
- The rollback path has not been tested.

## 5. Inventory Before Switching Clients

### 5.1. Listing Clients and dependencies

| Attribute | What to collect | Why |
|---|---|---|
| Client ID / owner | Stable ID and owning team | Coordinate waves, alerts, and rollback. |
| App type | Browser/BFF/mobile/workload/partner | Token handling and deployment cadence. |
| Grant type | Authorization Code + PKCE, Client Credentials… | Issuance/refresh flows differ. |
| Token consumer | RS/API/gateway/services | All consumers must support the new format. |
| Audiences | Resource list | Prevent cross-resource tokens. |
| Scopes | Allowed/required scopes | Authorization parity. |
| Lifetime | Access/refresh token policy | Expiry/revoke/rollback windows. |
| Client auth | public/confidential, mTLS/private_key_jwt… | AS registration/introspection boundary. |
| JWT coupling | Decode claims, parse prefixes, library assumptions | Must refactor before switch. |
| Traffic profile | Average/peak RPS, cacheability | AS capacity planning. |
| Risk tier | Read-only, PII, financial/admin | Choose pilot and rollout speed. |
| Region/tenant | Deployment and data boundary | Coexistence routing/isolation. |
| Rollback owner | Named team/on-call | Recovery capability. |

### 5.2. Grouping migration risk

| Cohort | Example | Recommendation |
|---|---|---|
| Low risk | Internal read-only workload, one RS, low traffic | Pilot early after tests. |
| Medium risk | BFF/browser app, multiple APIs, refresh sessions | Pilot after client compatibility and RS canary. |
| High risk | Payment/admin/PII, multi-tenant, partner APIs | Threat-model review, isolated canary, revoke/DR tests. |
| Unknown | Unknown owner, undocumented token parsing | Do not migrate until inventoried/owned. |

### 5.3. Detecting JWT coupling

Search Client code and shared libraries for patterns:

- Decoding access tokens to read role/tenant/user.
- Splitting JWTs by dots or base64-decoding payloads.
- Inspecting `alg`/headers or claims on the Client.
- Relying on `exp` parsed from JWT instead of `expires_in`/trusted metadata.
- Comparing token prefixes/lengths/formats.
- Using a JWT parser to "validate" access tokens client-side.
- Logging token payloads/claims.
- Passing access tokens to analytics/URLs.
- Assuming token format when storing in DB/cookies/schemas.

Refactor Clients to treat access tokens as **opaque credentials**. OIDC ID tokens remain JWTs in many systems; do not accidentally delete ID token verification logic thinking it is for access tokens.

### 5.4. Dependency graphs must include machine-to-machine clients

A Client may be invoked indirectly by cron jobs, queue consumers, batch workers, integration partners, or service-to-service jobs. Migration inventories must not pull solely from browser app registrations. Use authorized AS audit/registration catalogs and aggregate telemetry; do not build per-token dashboards.

## 6. Preparing the Authorization Server for Per-Client Rollout

### 6.1. Client registration and format policy

**Simulated** config example, not a standard OAuth/AS YAML schema:

~~~yaml
clients:
  orders-worker:
    grant_types:
      - client_credentials
    access_token_format: opaque
    audiences:
      - orders-api
    scopes:
      - orders:read
      - orders:write
    access_token_ttl_seconds: 600

  legacy-reporting:
    grant_types:
      - client_credentials
    access_token_format: jwt
    audiences:
      - reporting-api
    scopes:
      - reports:read
    access_token_ttl_seconds: 600
~~~

The config above is only valid if your actual AS supports per-client format selection. Do not invent an `access_token_format` field in a product config that lacks it; map to verified vendor-specific settings/extensions.

### 6.2. Per-client format selection might not exist

If the AS supports only a global token format:

- Do not safely assume registration A can issue opaque while B issues JWT.
- You can separate issuers/realms or AS instances, while managing signing keys, issuer trust, audience, discovery metadata, client registrations, and revocation.
- You can migrate by resource boundary or isolated API domain instead of individual Clients, if that unit can coexist.
- You can use an AS migration feature/tenant routing if explicitly supported by the vendor.
- Never build a DIY token format switch by modifying tokens after the AS issues them.

### 6.3. Introspection caller is separate from the OAuth Client

The RS is the caller of the introspection endpoint and needs appropriate credentials. **An OAuth Client obtaining access tokens is not by default an introspection caller.** Design:

- Dedicated RS introspection client registration or approved auth method.
- Least privilege: introspect only tokens within the needed issuer/resource/policy scope.
- mTLS/private_key_jwt or an AS-supported client authentication method.
- Secret/cert rotation and expiry monitoring.
- Never ship introspection caller secrets to browser/mobile apps.
- Never use an end-user's token as credentials to call introspection.
- Rate limits/bulkheads per AS contract; never leak tokens in logs.

### 6.4. Metadata contract must be agreed

The RS needs to know what the AS response profile may provide:

~~~json
{
  "active": true,
  "iss": "https://issuer.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "client_id": "orders-worker",
  "exp": 1893492600
}
~~~

This example has illustrative fields; RFC 7662 requires `active`, while other metadata depends on the AS/profile. Define data types, optionality, clock skew, multiple audiences, scope serialization, tenant binding, sender constraints, and error semantics before enabling a cohort.

### 6.5. Issuer separation and trust configuration

If migration uses a new issuer/realm, the RS must trust the exact issuer via configuration. Never accept issuers sent by the Client in headers; never automatically trust arbitrary issuer discovery URLs. Pin/allowlist metadata endpoints, TLS, signing keys (for the JWT path), introspection endpoints, and caller auth per security policy.

## 7. Preparing the Resource Server to Support Coexistence

### 7.1. The RS needs two validation paths with clear policies

During coexistence, the RS may need:

- JWT decoder: checks signature, trusted issuer, exp/nbf/iat per policy, audience, and claims.
- Opaque introspector: calls AS under RFC 7662, checks Boolean active and metadata profile.
- Common authorization layer: enforces consistent scope, audience/resource, tenant, sender binding, and domain/object policies.

Do not duplicate separate policies across two validators and let them drift apart. Test **authorization parity**: given the same permission set, JWT and opaque tokens must produce equivalent decisions on the same resource/action.

### 7.2. Routing JWT vs. opaque: must have a trustworthy signal

Preferred options:

1. **Separate issuer/realm/resource boundaries:** RS config knows which issuer issues which format.
2. **Separate route/API boundaries during migration:** endpoints/hostnames have dedicated validator configs when product constraints allow.
3. **AS introspection for both token formats during transition:** only if the AS supports it and policy is designed; legacy JWTs can also pass through introspection during this phase.
4. **Disjoint token syntax per AS contract:** e.g., opaque handles have a dedicated grammar and JWTs have compact serialization. Use grammar only to select the validator, never as proof of token validity; a contract must guarantee zero overlap.

If JWT and opaque tokens share the same issuer/audience and same endpoint with no trusted discriminator, **there is no universal automatic routing**. Redesign the boundary/issuer or use a single AS-supported validation path for both.

### 7.3. Never fall back to another validator when the first fails

Anti-pattern:

~~~text
try JWT signature validation
if it fails:
    try opaque introspection
if that fails:
    allow cached identity
~~~

Attackers can exploit format confusion, parser errors, or dependency failures to reach a weaker validator. A token routed to the JWT path with an invalid signature must **reject**, never falling back to opaque; an opaque-routed token whose AS times out must also fail closed, never trying JWT decode to mint a principal.

### 7.4. JWT-looking bytes are not a trust signal

It is possible to parse a JWT header/payload without verifying the signature. Claims `iss`, `aud`, `sub` from an unverified payload **are untrusted** for picking issuer/tenant/validator. If token shape is used as a routing hint, restrict it strictly to choosing the decoder; full validation remains mandatory, with no fallback.

### 7.5. Spring Security: two chains by configured route

Conceptual configuration when API boundaries are separated:

~~~java
@Bean
@Order(1)
SecurityFilterChain opaqueApi(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    http.securityMatcher("/opaque-api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/opaque-api/health").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(resource -> resource
            .opaqueToken(opaque -> opaque.introspector(introspector)));

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain legacyJwtApi(
        HttpSecurity http,
        JwtDecoder jwtDecoder) throws Exception {

    http.securityMatcher("/legacy-api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(resource -> resource
            .jwt(jwt -> jwt.decoder(jwtDecoder)));

    return http.build();
}
~~~

This is a **Servlet Spring Security** example for separated routes; configure CSRF/CORS, exception handling, stateless sessions, audience validators, request matchers, and API versions per your application. You cannot simply copy these two chains to handle mixed clients on the same endpoint without a trustworthy route discriminator.

### 7.6. Same route, mixed formats

If the same endpoint accepts both formats, a custom `AuthenticationManagerResolver<HttpServletRequest>` or trusted gateway routing can select the manager under a reviewed contract. The resolver must:

- Use trusted information from configuration/connection/route or strict AS-guaranteed token grammar.
- Never trust arbitrary Client-supplied request headers.
- Never decode unverified JWTs to grant tenant/client identity.
- Never fall back to a second manager after authentication failure.
- Emit metrics `validation_path=jwt|opaque` and bounded failure classes.
- Test token confusion, malformed tokens, cross-issuer, wrong audience, and outages.
- Optionally keep one shared introspection path if the AS introspects both legacy JWTs and opaque tokens.

### 7.7. Common authorization policy

After the validator, map authorities with identical semantics. For example:

| Policy | JWT path | Opaque path |
|---|---|---|
| Issuer | Trusted `iss` + signing key | Trusted AS/issuer context + introspection |
| Audience | `aud` validator | AS response `aud` per contract |
| Scope | `scope`/authorities mapping | Introspection `scope` mapping |
| Expiry | JWT `exp` | AS active state + exp freshness contract |
| Tenant | Validated claim/context | Introspection metadata or trusted lookup |
| Sender constraint | DPoP/mTLS binding | DPoP/mTLS proof + token binding |
| Object access | Domain policy | Domain policy |

If the AS does not return audience, the RS needs an explicitly designed binding (e.g., resource-specific introspection endpoint/caller policy); never assume active:true means every resource server is a valid audience.

## 8. Preparing OAuth Clients: Removing Dependency on JWT Structure

### 8.1. Client access-token contract

The Client should handle the access token as a string whose structure the application never inspects:

~~~java
public final class AccessToken {
    private final String value;
    private final Instant expiresAt;

    public AccessToken(String value, Instant expiresAt) {
        this.value = value;
        this.expiresAt = expiresAt;
    }

    public String authorizationHeaderValue() {
        return "Bearer " + value;
    }

    public boolean isExpired(Clock clock) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

This is an illustrative wrapper; access tokens must be protected in memory/storage, never exposed via `toString()`, never serialized to logs, and never leaked to analytics. `expiresAt` should come from `expires_in`/trusted token response metadata, never by decoding JWT access tokens.

### 8.2. What needs fixing in the Client

- Remove decoding/parsing of access-token claims for UI rendering or role decisions.
- Remove checks on segment count, prefix, or JWT headers.
- Never verify access token signatures locally on the Client to decide API access.
- Keep OIDC ID token processing per the OIDC contract; access tokens and ID tokens serve different purposes.
- Never send access tokens in query parameters/URLs; use the Authorization header.
- Keep tokens in secure storage appropriate to the app type (server-side BFF, OS secure storage for native).
- Refresh/reacquire per AS responses and refresh-token rotation semantics.
- Handle 401/invalid_token with bounded retries; avoid infinite refresh loops.
- Never alter scopes/audience locally to "fix" a 403 after migration.
- Never log tokens in crash reports, debug logs, or support bundles.

### 8.3. Refresh behavior needs separate testing

Switching access token format does not necessarily change refresh token format. The AS may keep refresh tokens opaque, rotate refresh tokens, or revoke families on reuse detection. Test:

- Is the current refresh token still valid when the Client switches to opaque access tokens?
- Does the refresh response issue a new refresh token or keep the existing one?
- How does the Client atomically store the new access/refresh token pair?
- Do two concurrent refresh requests trigger reuse detection/family revocation?
- What happens if the Client restarts/crashes between the token response and secure storage update?
- How does the logout/revoke endpoint handle new and old tokens?
- If rolling back to JWT issuance, can refresh tokens issued in the opaque cohort still be used?

Never assume refresh tokens and access tokens always share the same format.

### 8.4. Do not use access tokens as user profiles

If a Client needs a name, avatar, locale, or user role for display, use the OIDC ID token per its validation contract, UserInfo, or a backend API. Do not depend on the access token previously being a JWT with claims; access tokens are for resource authorization, not arbitrary user profile APIs.

### 8.5. Testing Client backward compatibility

Older Client versions may still run on mobile devices or partner environments. If old Clients decode access tokens, issuing opaque tokens can crash the app or log users out. Establish:

- Minimum supported app version and forced/soft upgrade policy.
- Server-side cohort mapping not relying on Client self-reporting.
- Telemetry by verified app version.
- Partner certification/test windows.
- Session migration/reauth plans for Clients that cannot update.
- Sunset dates and communication owners.

## 9. Preparing Introspection Capacity Before Enabling a Cohort

### 9.1. AS load changes when RS moves from local JWT validation

Local JWT validation may not call the AS on every request. Opaque introspection can add AS HTTP traffic, even though caching reduces calls:

~~~text
RS requests/sec = 20,000
Positive cache hit ratio = 95%
Approx cache misses/sec = 1,000
AS local cache hit ratio = 60%
Approx token-store lookups/sec = 400
~~~

This is an illustrative calculation; miss patterns, token cardinality, TTL, pods/regions, and cache key design affect actual ratios. Capacity planning must measure both **RS→AS calls** and **AS→token-store reads**.

### 9.2. Estimating load by Client cohort

A cohort at 100 requests/sec where every request uses a new token can generate more introspection calls than a cohort at 10,000 requests/sec reusing one stable cached token. Measure:

- Protected API requests/sec by Client class/resource (low-cardinality).
- Distinct token churn estimates via safe aggregates, never per-token metrics.
- Cache hits/misses/expiries/bypasses.
- AS introspection attempts/operations and retries.
- Token-store lookup reads/sec.
- AS DB pool, p95/p99, error rate, replica lag.
- Revocation SLO and cache entry age.

### 9.3. Cache TTL is a security/performance trade-off

- Long TTL: reduces AS/DB load but can increase revoke detection lag.
- Short TTL: increases fresh checks, AS capacity/latency pressure.
- Token exp: absolute bound; caches must never extend past exp.
- Revoke events: can shorten invalidation lag if propagation is reliable.
- Negative cache: cache only valid inactive results with bounded TTL; never cache timeouts/caller 401/5xx as inactive.
- Cache key: issuer, RS caller/trust context, resource/audience/tenant policy context per contract.
- L1/L2 promotion: never reset absolute freshness.

Do not pick a TTL merely to make hit ratios look good; it must satisfy the revocation SLO.

### 9.4. Capacity gates before rollout

Example gates (actual thresholds must derive from baselines/SLOs):

| Signal | Illustrative gate |
|---|---|
| AS introspection p95/p99 | Within approved latency budget. |
| AS technical error ratio | Does not exceed error budget. |
| DB pool pending/timeouts | Not climbing steadily; headroom remains. |
| Cache hit ratio | Reaches expected range without violating security freshness. |
| Revocation detection | Within SLO across all RSs/regions. |
| AS CPU/DB IOPS/connection use | Peak headroom available for next cohort. |
| RS authz denials | No anomalous wrong-audience/scope/tenant spikes. |
| Client refresh/login errors | No refresh storms or session loss. |

### 9.5. Load tests must reflect token reuse and bursts

Run profiles for:

- Many requests with the same token (hot cache).
- Every request with a different token (cold/high cardinality).
- Token rotation/expiry bursts.
- RS pod restarts (cold L1 caches).
- AS cache cold starts.
- DB read replica failover.
- Revocation event bursts.
- Negative token floods.
- AS 429/503/timeout and recovery stampede.
- Multi-region traffic shifts.

Measure p95/p99, connection pool pending counts, queues, cache hit/miss, store reads, and revoke latency. Never measure happy-path throughput alone.

## 10. Planning Client-by-Client Rollout

### 10.1. Recommended phases

~~~mermaid
flowchart TD
    A["0. Inventory and AS capability"] --> B["1. RS dual-validation ready"]
    B --> C["2. Non-production end-to-end"]
    C --> D["3. Internal low-risk canary"]
    D --> E{"Security and capacity gates pass?"}
    E -->|"No"| F["Stop, investigate, rollback cohort"]
    F --> D
    E -->|"Yes"| G["4. Small production cohort"]
    G --> H{"Stable through token lifetime?"}
    H -->|"No"| F
    H -->|"Yes"| I["5. Expand client waves"]
    I --> J["6. Freeze new JWT issuance"]
    J --> K["7. Drain old JWT tokens/sessions"]
    K --> L["8. Remove legacy JWT path"]
~~~

### 10.2. Phase 0 — inventory and AS capability

Deliverables:

- Owned Client/resource inventory.
- Verified AS vendor per-client format capability.
- Token issuance/introspection/revocation contract.
- Token lifetime and refresh semantics.
- RS list/traffic mapping.
- Security threat model, data classification, and SLO.
- Rollback/stop criteria and communications plan.

Do not flip an opaque flag in production based solely on a demo token endpoint.

### 10.3. Phase 1 — RS dual-validation ready

- Deploy the opaque introspector with authenticated AS caller.
- Configure issuer/endpoint allowlist, TLS, timeouts, bounded retries.
- Audience/scope/tenant mapping and authorization parity.
- Cache policy TTL/exp/negative-caching.
- Technical error mapping and fail-closed.
- Metric/trace redaction, dashboards, and alerts.
- Verify the JWT path is unaffected; test the opaque path from AS stub to protected endpoint.
- Canary RS pods/routes before switching token issuance.

### 10.4. Phase 2 — non-production end-to-end

Use a dedicated test Client and non-sensitive test data:

1. AS issues an opaque token for the right registration (if per-client capability exists).
2. Client sends Bearer to the RS.
3. RS introspects against the right AS/issuer.
4. RS verifies audience/scope/tenant.
5. Test expired/revoked tokens.
6. Test AS caller 401, DB timeout, AS 503.
7. Test cache TTL/revoke lag.
8. Verify existing JWT Clients continue working.
9. Test missing Bearer/invalid tokens and absence of business side effects.
10. Test rolling back to the old token issuance policy.

### 10.5. Phase 3 — internal low-risk canary

Pick an internal, read-only Client with a ready owner, low traffic, and an initial RS. Canary proportions should follow **Client registrations or isolated traffic cohorts**, never randomly flipping token formats for the same Client if that makes refresh/session behavior indeterminate.

Observe through at least an appropriate token lifetime/refresh cycle, including peak hours if traffic patterns differ. Do not open the next cohort just because a 5-minute smoke test passed.

### 10.6. Phase 4 — small production cohort

Migrate one or a few Clients that have rollback owners:

- Update AS registration/feature flag per approved config.
- Client receives new opaque tokens as old tokens expire/refresh/re-auth per policy.
- Monitor mixed-token traffic on RSs.
- Keep audience/scopes/lifetimes steady for comparison.
- Check revocation, refresh rotation, logout, and multi-region.
- Record wave start/end, Client config versions, and AS policy revisions.

### 10.7. Phase 5 — expand by risk tiers

Open the next wave only after the previous wave clears its gates. Reference ordering:

1. Internal read-only workloads.
2. Internal service-to-service Clients with clear owners.
3. BFF/web applications.
4. Native/mobile applications after upgrade coverage.
5. Partner/external integrations.
6. High-risk payment/admin/PII Clients last with separate threat reviews.

This order is not mandatory; traffic, data sensitivity, release cadence, and AS support govern the sequence.

### 10.8. Phase 6–8 — freeze, drain, and remove JWT

- Block **new JWT issuance** for completed cohorts per AS policy.
- Determine how long already-issued JWT access tokens remain valid.
- Wait out lifetimes/refresh sessions or revoke per approved plan.
- Confirm zero valid JWT traffic remains across all RSs/regions/partners.
- Remove the JWT decoder/JWKS dependency only after owners confirm zero remaining consumers.
- Delete legacy secrets/keys/configs after change review; retain audit evidence per retention.
- Update runbooks, incident response, and support docs.

### 10.9. Example rollout schedule

| Wave | Client class | Scope | Promotion gate |
|---|---|---|---|
| W0 | Internal test client | Non-production | Full integration suite. |
| W1 | Read-only worker | One RS | Stable through expiry/revoke tests. |
| W2 | Internal BFF | One region | AS capacity + user journey parity. |
| W3 | Mobile cohort | Versioned app cohort | Upgrade coverage + refresh success. |
| W4 | Partner client | One partner | Contract test/sign-off. |
| W5 | High-risk service | Isolated canary | Security review + revoke/DR gates. |
| W6 | Remaining clients | Phased waves | No legacy JWT usage, rollback window closed. |

Do not treat traffic percentage as sufficient proof if a low-volume, high-privilege Client has not yet migrated.

## 11. Migration State Machine and Per-Client Feature Flags

### 11.1. Explicit migration states

A Client should not use only a Boolean `opaqueEnabled=true/false` when the process has multiple gates. A state machine can be used:

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> CLIENT_READY
    CLIENT_READY --> RS_READY
    RS_READY --> NONPROD_VERIFIED
    NONPROD_VERIFIED --> CANARY
    CANARY --> OPAQUE_ENABLED: Gates pass
    CANARY --> ROLLBACK: Gate fail
    OPAQUE_ENABLED --> STABLE
    STABLE --> JWT_ISSUANCE_DISABLED
    JWT_ISSUANCE_DISABLED --> DRAINING
    DRAINING --> COMPLETE
    OPAQUE_ENABLED --> ROLLBACK: Incident
    STABLE --> ROLLBACK: Incident
    ROLLBACK --> STABLE: Recovered and re-approved
~~~

The state machine is a **migration governance model**, not an OAuth standard. Each transition requires an owner, evidence, timestamp, configuration version, and risk-tier-appropriate approval.

### 11.2. Example migration ledger

~~~yaml
migration:
  client_id: orders-worker
  owner: orders-platform
  wave: W1
  source_format: jwt
  target_format: opaque
  state: CANARY
  issuer_profile: auth-prod-primary
  resource_servers:
    - orders-api
  audience:
    - orders-api
  policy_version: 17
  started_at: "2026-12-05T08:00:00Z"
  rollback_owner: identity-oncall
~~~

This is an **illustrative rollout management schema**, not a standard AS config. Never store Client secrets, tokens, HMAC keys, or PII in the migration ledger.

### 11.3. Feature flags should be clearly scoped

A feature flag can be scoped by:

- AS environment/issuer.
- Authenticated Client registration.
- Grant type if supported by AS.
- Audience/resource if supported by AS.
- Effective time/config revision.
- Allowed target format.
- Rollback/disable owner.

Do not let a Client send an `X-Token-Format: opaque` header and have the AS trust that header to alter issuance policy. Policy belongs in protected AS registration/config.

### 11.4. Config changes must be audited and versioned

On every change:

1. Record Client ID/registration reference (never secret).
2. Record old/new token format and policy revision.
3. Record approver, change ticket, start/end.
4. Record AS nodes/regions that received the config.
5. Test issue + introspect before opening traffic.
6. Record rollback revision and trigger conditions.
7. Check for config drift across regions.

An old pod running JWT policy alongside a new pod issuing opaque for the same Client can emit unexpected mixed tokens; RSs must support coexistence and observability must detect it.

## 12. Procedure to Migrate a Specific Client

Example: migrating `orders-worker` from JWT to opaque, Client Credentials grant, audience `orders-api`.

### 12.1. Before the change

- Inventory every workload/cron/queue consumer using this Client ID.
- Confirm no JWT access token decoding exists in application/shared libraries.
- Confirm RS `orders-api` already has the opaque validation path.
- Test audience `orders-api` and minimal scopes.
- Verify AS per-client format support.
- Verify RS introspection caller auth and AS endpoint.
- Measure baseline JWT request success, latency, and token acquisition rate.
- Record lifetime/refresh policy and rollback owner.
- Confirm already-issued legacy tokens have expiry/revoke handling.

### 12.2. Switching AS registration

Change the format using the setting confirmed by the AS vendor/team. Pseudo-operation example:

~~~text
client_id = orders-worker
old access_token_format = jwt
new access_token_format = opaque
grant_type = client_credentials
audience = orders-api
scopes = orders:read, orders:write
lifetime = unchanged
effective rollout revision = 18
~~~

Do not run unverified vendor-specific commands. If the AS does not support per-client selection, use the approved architectural boundary instead of pretending to edit a registration field.

### 12.3. New tokens and still-valid tokens

- Already-issued JWT tokens can continue to be used by the Client/RS until exp if the RS still accepts JWTs and tokens are unrevoked per policy.
- New opaque tokens must be recorded in the AS store and introspected properly by the RS.
- Within the same Client session/grant, JWT and opaque access tokens may appear at different times.
- The Client must not depend on format when sending Bearer.
- The RS must route/validate under the trusted coexistence policy.
- Do not change scope/audience/lifetime if the wave's goal is format only.

### 12.4. Verify before opening to 100%

Run tests:

1. Obtain a new token from the Client registration.
2. Verify it carries no data the Client needs to parse; Client does not decode.
3. RS sends introspection to the right AS caller/issuer.
4. AS returns active:true with right audience/scope.
5. RS authorizes an allowed request.
6. Wrong audience/scope is rejected.
7. Revoke the token and measure time until the RS stops accepting it.
8. AS timeout/503 on cache miss must fail closed.
9. Old JWT tokens still work properly within the coexistence window.
10. Metrics/alerts distinguish JWT validation and opaque introspection.

### 12.5. Recording wave results

Do not merely record "deploy succeeded." The migration ledger should record:

- Number of Client instances/workloads migrated (aggregate).
- Version/region coverage.
- Token issuance outcomes.
- JWT vs opaque validation traffic.
- AS introspection/cache/store performance.
- 401/403 reason distribution.
- Revocation latency test results.
- Client refresh/login errors.
- Incident/rollback counts.
- Owner sign-off.

## 13. Token Lifecycle During Coexistence

### 13.1. A single Client can hold two access token formats

Example:

~~~text
T0: orders-worker receives JWT access token J1.
T1: AS registration switches to opaque.
T2: refresh/reacquire issues opaque access token O1.
T3: old J1 still within exp and used by another worker instance.
T4: O1 is revoked; J1 may still be active under its own policy.
T5: J1 expires; only O1/opaque path remains.
~~~

Do not assume changing the setting converts already-issued JWTs into opaque tokens or revokes them automatically.

### 13.2. Refresh token format is independent

Refresh tokens can remain opaque credentials even when the access token changes format. On refresh, the AS may:

- Keep the refresh token and issue only a new access token.
- Rotate the refresh token per policy.
- Revoke the refresh token family on reuse detection.
- Switch the access-token format per updated registration/policy.
- Reject old refresh tokens if migration/revocation policy requires reauthentication.

The Client must handle response atomicity and rotation per contract. Never save a new pair half-way or retry an old token infinitely.

### 13.3. JWT revocation during coexistence

Local JWT validation checking signatures/claims alone does not automatically learn when a token was just revoked. If legacy JWTs require early revocation, the AS/RS must have an appropriate mechanism: introspection, denylist, short lifetime, grant/session checks, or another designed method. Never claim "AS revoke succeeded so every RS JWT decoder will reject immediately."

### 13.4. Logout and session semantics

Logout may involve:

- Clearing Client local token storage.
- Revoking refresh tokens/sessions/grants per AS contract.
- Revoking access tokens if endpoints/policies support it.
- Invalidating BFF/server-side sessions.
- RS cache invalidation if event integration exists.
- End-session/OIDC logout if needed.

Do not confuse clearing a token from browser storage with revoking the token at the AS; also do not promise simultaneous logout across all RSs while caches remain un-invalidated.

### 13.5. Token lifetime during migration

Keeping access token lifetimes steady aids comparison. If JWT lifetime must be shortened before drain, that is a policy change that can increase refresh traffic; capacity plans and Client session behavior must be tested. Opaque token TTL must also satisfy UX and revocation freshness; long lifetimes cannot be compensated by infinite caching.

## 14. Rollback: Stopping Issuance Differs from Disabling Validation

### 14.1. Rollback is not a single button

There are at least three separate actions:

1. **Stop new opaque issuance** for the Client cohort.
2. **Restore previous issuance policy** (if the AS still supports JWT issuance).
3. **Continue accepting already-issued opaque tokens** until exp/revocation or a safe plan executes.

If you turn off the opaque validator immediately after rolling back issuance, all live opaque access tokens will be rejected, potentially causing outages for running workers.

### 14.2. Rollback decision tree

~~~mermaid
flowchart TD
    A["Opaque cohort incident"] --> B{"Security bypass or wrong authorization?"}
    B -->|"Yes"| C["Contain: stop cohort, deny affected tokens, revoke as needed"]
    B -->|"No"| D{"AS introspection dependency unhealthy?"}
    D -->|"Yes"| E["Stop new opaque issuance; protect AS; use only fresh approved cache"]
    D -->|"No"| F["Investigate Client compatibility/config"]
    E --> G["Restore prior issuance if supported"]
    F --> G
    C --> H["Keep validation strict; revoke affected credentials"]
    G --> I["Keep opaque validator until old opaque tokens expire/revoke"]
    I --> J["Verify JWT and opaque cohorts, then recover"]
    H --> J
~~~

### 14.3. Rollback checklist

- Stop new opaque issuance per audited Client registration/policy.
- Restore JWT issuance only when confirmed by AS and security owners.
- Keep RS dual-validation until opaque tokens expire/revoke.
- Never let a JWT decoder process opaque tokens or vice versa via fallback.
- Ensure legacy JWT tokens continue under current policy, including revoke semantics.
- Monitor Client refresh/session behavior and AS issuance load.
- If AS outage is the cause, rolling back issuance does not automatically restore introspection for live tokens.
- Revoke compromised tokens if there is security impact.
- Verify cache invalidation and audience/scope/tenant policies.
- Record rollback revision, owner, timestamps, and stop conditions.

### 14.4. When can rollback introduce extra risk?

- AS global format setting affects all Clients, not just the cohort.
- Client refresh token rotation has already advanced state.
- JWT signing keys have already rotated/decommissioned.
- JWT lifetime is short while offline Clients have not refreshed.
- Opaque tokens remain active while the RS path was removed.
- Old JWT revocations have not propagated to RSs.
- New issuer/realm is already serving other Clients.
- Rollback creates mixed formats without trusted routing.

If rollback is unsafe, you may need to **contain/stop traffic from affected Clients**, perform targeted revocations, and force reauthentication per the incident plan rather than enabling a weak validator.

### 14.5. Keep the compatibility window intentional

The coexistence window needs an expiry/maximum date, an owner, and metrics showing when it ends. Do not keep the JWT path indefinitely "just in case" because it expands attack surface, config complexity, and key management. Yet do not remove it prematurely before all legacy tokens/sessions have drained.

## 15. Observability for Each Client Wave

### 15.1. Separating traffic by validation path

Suggested metrics (custom names):

| Metric | Type | Meaning |
|---|---|---|
| `oauth_migration_token_validation_total` | Counter | Validation outcomes by `path=jwt|opaque`, result enum. |
| `oauth_migration_client_wave_requests_total` | Counter | Requests by approved cohort label. |
| `oauth_opaque_introspection_operations_total` | Counter | Logical introspection operations. |
| `oauth_opaque_introspection_errors_total` | Counter | Caller auth, timeout, 429/5xx, malformed, store error. |
| `oauth_opaque_introspection_duration_seconds` | Histogram | AS introspection latency. |
| `oauth_opaque_cache_lookups_total` | Counter | Positive/negative hit, miss, expired, bypass. |
| `oauth_migration_authz_decisions_total` | Counter | Allowed/denied by bounded reason class. |
| `oauth_migration_client_token_acquisition_total` | Counter | Token endpoint outcomes by grant/client cohort. |
| `oauth_migration_refresh_failures_total` | Counter | Refresh/rotation failures. |
| `oauth_migration_revocation_latency_seconds` | Histogram | Revoke commit→last relevant RS reject, canary. |

Names and dimensions are illustrative conventions, not standard OAuth/Spring metrics.

### 15.2. Labels and privacy

Bounded dimensions may include:

- `validation_path=jwt|opaque`.
- `client_cohort=internal_read|bff|mobile|partner|high_risk`.
- `resource_server=orders-api|payments-api` if the catalog is bounded.
- `as_cluster=auth-primary|auth-region-b`.
- `outcome=accepted|rejected|dependency_error`.
- `reason=expired|wrong_audience|insufficient_scope|inactive|timeout`.

Never use raw access tokens, token fingerprints, subjects/emails, full client IDs without cardinality/PII approval, dynamic tenant IDs, raw exception messages, or arbitrary issuer URLs as labels. When per-Client drill-down is needed, use access-controlled dashboards or migration ledgers/audit queries instead of unbounded series.

### 15.3. Validation path ratio

Example PromQL if the counter records one final validation outcome per request:

~~~promql
sum by (validation_path, client_cohort) (
  rate(oauth_migration_token_validation_total[5m])
)
~~~

Opaque path ratio:

~~~promql
sum by (client_cohort) (
  rate(oauth_migration_token_validation_total{validation_path="opaque"}[5m])
)
/
clamp_min(
  sum by (client_cohort) (
    rate(oauth_migration_token_validation_total[5m])
  ),
  0.000001
)
~~~

Do not use this query to claim percentage of migrated Clients when the metric counts **requests** rather than unique Client registrations. A low-traffic Client may remain unmigrated even when the opaque request share is very high.

### 15.4. AS introspection active share

~~~promql
sum by (as_cluster) (
  rate(oauth_opaque_introspection_results_total{result="active"}[5m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_opaque_introspection_results_total{result=~"active|inactive"}[5m])
  ),
  0.000001
)
~~~

This is the active share among **classified AS introspection results**, not Client success rate, not opaque requests allowed rate, and not active token inventory. Caller HTTP 401/timeout/5xx must not be counted as inactive.

### 15.5. Comparing JWT vs. opaque outcomes fairly

Compare along identical dimensions:

- Same Resource Server, route class, and time window.
- Similar Client/grant/risk cohort.
- Same scope/audience/domain policy.
- JWT signature validation outcomes separated.
- Opaque introspection outcomes and technical errors separated.
- Shared authentication accepted/rejected after validation.
- Shared business authorization outcomes after route/domain policy.
- Latency p95/p99, dependency load, and revoke freshness.

Do not compare "JWT validation errors" against "opaque inactive results" to conclude which path is safer; those are different outcome categories.

### 15.6. Migration success metrics

A Client wave is considered stable only when:

- Token issuance and refresh success stay within SLO.
- RS validation/authentication success matches baseline.
- Zero increase in wrong audience/scope/tenant acceptances.
- Opaque introspection technical errors/latency remain within budget.
- DB pool/store capacity retains headroom.
- Revocation propagation meets SLO.
- Client logs/crash reports leak no tokens.
- Legacy JWT traffic follows the expected drain curve.
- Zero unowned consumers/partners remain on the old format.

### 15.7. Annotations and ledger correlation

Every wave needs dashboard annotations with migration state, AS policy revision, Client app release, RS deployment, cache TTL, and issuer/region changes. The migration ledger is the governance source of progress; metrics show aggregate behavior. Never infer a Client is complete solely from a label counter.

## 16. Security Controls During Coexistence

### 16.1. Format confusion and downgrade

- Never fall back JWT→opaque or opaque→JWT when the first validation fails.
- Never trust unverified JWT claims to pick issuer/tenant.
- Never trust Client-controlled token format headers.
- Never automatically trust a new issuer just because it appears in a token.
- Token grammar routing is only a hint per AS contract; the validator remains mandatory.
- Never use default principals or `permitAll` on AS timeout.
- Unknown/malformed formats must reject per contract.

### 16.2. Audience isolation

If `orders-worker` is issued only audience `orders-api`, that token must not be accepted at `payments-api`. During migration, having two validators must never drop audience checks on either path. Test cross-resource tokens on both JWT and opaque paths.

### 16.3. Scope parity and privilege drift

A pre-migration JWT may carry roles/claims from a custom mapper; an opaque introspection response may return only scopes. Mappings are not equivalent if the RS previously relied on custom role claims. Before rollout:

1. List granted permissions per Client/resource.
2. Identify legacy claims/authorities and their source of truth.
3. Map to new AS scopes/authorities via an approved policy.
4. Test allow/deny parity by route/action.
5. Conduct security review if scopes must be added to match old behavior.
6. Never grant broad scopes just to avoid 403s.

### 16.4. Tenant isolation

Tenant context may come from validated claims, AS metadata, or trusted domain lookups. Never let Clients send `X-Tenant-ID` to override the token's tenant binding. Cache keys/policies must bind tenant context; never reuse cached principals/roles across tenants.

### 16.5. Token leakage

Opaque tokens remain Bearer credentials:

- Never log raw tokens at the Client, gateway, RS, AS, or APM.
- Never put tokens in query strings, analytics, or support tickets.
- Restrict access to the token store, introspection logs, and backups.
- Never treat an HMAC fingerprint as a token-free public identifier.
- If a token leaks, revoke it and measure propagation to all RSs.
- Audit refresh token rotation and client secure storage.

### 16.6. Sender-constrained tokens

If using DPoP or mTLS-bound tokens, changing formats must never drop proof-of-possession validation. Introspection `active:true` alone does not prove the current request holds the right sender proof/certificate. Check binding metadata and proof on every request per profile.

### 16.7. Client registration and introspection caller credentials

- Never reuse mobile/browser Client secrets for RS introspection.
- Use a dedicated confidential RS caller identity.
- Least privilege per issuer/resource.
- Rotate secrets/certs before migration waves.
- Rate limit/bulkhead per AS capacity.
- Never let Clients pick the introspection URI/caller credentials.
- Audit config changes and disable abandoned registrations post-migration.

### 16.8. JWT key retirement after migration

Do not retire JWT signing keys solely because issuance switched to opaque. Verify:

- Zero remaining valid JWT access tokens need validation.
- Whether ID tokens/OIDC clients still require JWT signing keys.
- Whether other OAuth clients/realms share the same keys.
- JWKS consumers/cache refresh behavior.
- Rollback window and disaster recovery needs.
- Key retirement/rotation per key management policy.

Opaque migration does **not** mean eliminating all JWTs from the system.

## 17. Test Strategy: Proving Coexistence and Parity

### 17.1. Test layers

| Layer | Content |
|---|---|
| Client unit | No access token decoding; secure storage, refresh, bounded retries. |
| AS integration | Per-client format policy, issuance, introspection, revoke, expiry. |
| RS validator | JWT signature/JWKS path and opaque RFC 7662 path. |
| Policy parity | Same audience/scope/tenant/object decisions across both formats. |
| Cache/resilience | TTL, exp, invalidation, AS outage, negative cache, concurrency. |
| End-to-end | Browser/mobile/workload Client to RS in mixed cohorts. |
| Rollout/rollback | Feature flags, token lifetimes, existing token drain, old config restore. |
| DR/security | Revoked tokens never revive; no fail-open/no token leakage. |

### 17.2. JWT path regression

- Valid signature + trusted issuer/audience/scope → expected allow.
- Wrong signature, alg, issuer, audience, exp/nbf → reject.
- JWKS key rotation/cache refresh works.
- Legacy Clients remain operational during opaque cohorts.
- Early-revoked JWTs: behavior matches the declared revocation mechanism; do not assume local signature validators automatically know about revocations.

### 17.3. Opaque path integration

- AS returns HTTP 200 active:true with expected metadata.
- AS returns HTTP 200 active:false.
- AS caller 401/403, 429, 5xx, timeout, TLS/DNS failure.
- Missing/malformed Boolean active response.
- Wrong issuer/audience/scope/tenant.
- Expired/not-before conditions per AS contract.
- Positive/negative cache TTL, exp bound, revoke invalidation.
- AS outage cache miss fails closed.
- RS introspection caller secret rotation.

### 17.4. Authorization parity matrix

| Token permission | JWT path | Opaque path |
|---|---|---|
| Right audience + `orders:read` + same tenant | Allow GET order if object policy passes. | Same. |
| Wrong audience | Reject. | Reject. |
| Missing `orders:write` | Deny POST/update. | Deny POST/update. |
| Revoked | Reject per legacy JWT revocation design. | AS inactive/cache invalidated within SLO. |
| Expired | Reject. | AS inactive/exp freshness rejects. |
| Tenant mismatch | Deny. | Deny. |
| Wrong subject/object owner | Domain deny. | Domain deny. |
| Invalid DPoP/mTLS proof | Reject. | Reject. |
| AS outage | Local JWT path may stay verifiable if policy allows; opaque miss fails closed. | No fallback to JWT. |

### 17.5. Client compatibility tests

- Client accepts opaque string lengths/characters without parsing.
- Client uses `expires_in`/trusted metadata.
- Authorization header formatting is right.
- Access tokens are not exposed in logs/URLs/crash reports.
- Refresh rotation and concurrent refreshes are safe.
- OIDC ID token validation is unaffected.
- Old app version handling and partner contracts work.
- 401 invalid_token refresh policy does not loop.
- 403 insufficient_scope does not trigger infinite refreshes.
- Secure storage migration does not corrupt existing sessions.

### 17.6. Coexistence routing tests

- JWT-looking invalid token does not fall back to introspection.
- Opaque token cannot enter the JWT decoder via accidental string shape.
- Unknown format is rejected.
- Untrusted issuer/tenant headers cannot select a permissive validator.
- Route/host/issuer mapping uses trusted configuration.
- Zero mixed issuer/audience cache contamination.
- Both validation paths emit distinct low-cardinality metrics.
- Validator dependency errors never become authenticated principals.

### 17.7. Load and revocation tests

- Cold cache after RS restart.
- 95% hot cache + high request load.
- Unique token churn and negative token floods.
- AS DB pool saturation and token-store read latency.
- Revoke while introspection request is in flight.
- Revoke event delay/loss/duplication.
- Read replica lag and failover.
- Client refresh storm after AS 503.
- Rollback while opaque tokens remain active.
- Revocation SLO measured through last relevant RS rejection.

## 18. Promotion Gates for Each Wave

### 18.1. Gate matrix

| Gate | Evidence | If unmet |
|---|---|---|
| Client ready | No JWT access-token parsing, refresh/secure storage tests. | Hold wave, fix Client. |
| AS ready | Per-client issuance capability/issuer policy validated. | Stop; do not flip global format. |
| RS ready | Opaque + JWT paths, common authz tests. | Hold issuance switch. |
| Metadata contract | active Boolean, issuer/aud/scope/exp profile. | Do not let RS guess. |
| Capacity | AS/DB/connection/cache headroom. | Shrink cohort or scale capacity. |
| Revocation | End-to-end revoke SLO. | Do not migrate high-risk Clients. |
| Security | No wrong audience/scope/tenant, no fallback. | Stop/rollback/incident. |
| Observability | Metrics, alerts, log redaction, owner. | Do not open production wave. |
| Partner/user readiness | App version/contract/sign-off. | Wait for upgrade/certification. |
| Rollback | Tested issuance rollback and token drain. | Do not enable cohort. |

### 18.2. Sufficiently long time window

Do not pick a fixed duration for every Client. Pilots should cover:

- Peak and off-peak traffic.
- At least one appropriate access-token expiry/refresh cycle.
- Revocation/logout tests.
- Restarts/cold caches and one AS/RS dependency degradation.
- App/worker deployments/restarts if applicable.
- Region failover if multi-region and risk requires it.

High-risk Clients may need longer canaries, security reviews, and separate sign-offs.

### 18.3. Immediate stop conditions

Halt the wave and declare an incident if:

- Opaque tokens are accepted for the wrong audience/tenant.
- AS timeout causes fallback or default principals.
- Revoked tokens remain accepted beyond the security SLO.
- Introspection caller credentials leak.
- RS cache keys suffer cross-client/cross-issuer contamination.
- Refresh token families are unexpectedly revoked.
- AS/DB overload impacts unmigrated clients.
- Metrics/logs record raw tokens.

### 18.4. Never promote based on a single metric

Good hit ratios, high active share, or steady API HTTP 200s are not enough. Promotion requires **Client correctness + RS security decisions + AS capacity + revoke freshness + privacy**.

## 19. Operational Runbook for Each Client Wave

### 19.1. Before flipping the feature

- Confirm Client ID/owner matches registration.
- Confirm AS per-client format capability or issuer boundary is approved.
- Check config revision across all AS nodes/regions.
- Confirm RS route/issuer mapping and opaque introspector are running.
- Test active/inactive tokens, wrong audience/scope, and AS caller auth.
- Check cache TTL, token exp, revoke invalidation, and AS capacity.
- Verify Clients do not decode access tokens.
- Confirm rollback owner/on-call and stop conditions.
- Record baselines and deployment annotations.

### 19.2. During canary

Monitor continuously:

- Token endpoint issue/refresh successes/failures.
- JWT vs opaque validation path volume.
- RS authentication accepted/rejected reasons.
- Route/domain authorization denials.
- AS introspection active/inactive and technical errors.
- AS latency p95/p99, retries, DB pool/store read load.
- RS/AS cache hit/miss/expired/entry age.
- Revoke commit→last RS reject.
- Client app version/worker deployments/restarts.
- Log/trace redaction and suspicious token parsing.

Do not promote without enough traffic/sample, without passing an expiry/revoke cycle, or without testing AS dependency degradation.

### 19.3. Signals requiring an immediate stop

| Signal | Action |
|---|---|
| Wrong-audience opaque token accepted | Stop wave, contain resource exposure, revoke/incident. |
| AS timeout causes RS fallback to JWT decoder | Stop traffic path, fix resolver and regression test. |
| AS caller 401 spikes due to secret mismatch | Stop wave, fix caller registration/secret rollout. |
| Store/AS p99 breaches budget, DB pool pending rises | Freeze cohort, protect AS capacity, reduce retries. |
| Revoke SLO violated | Stop high-risk waves, investigate replica/cache propagation. |
| Client refresh storm | Stop wave, inspect rotation/retries and session handling. |
| Token/secret leaked in telemetry | Security incident response, revoke/rotate, eliminate source capture. |
| Legacy JWT consumers lack clear owners | Do not remove JWT validation path. |

### 19.4. If an opaque Client receives 401 after migration

1. Distinguish whether the RS returned `invalid_token` due to AS active:false or an AS dependency/caller error.
2. Check AS introspection caller credentials and issuer endpoint.
3. Verify new tokens are committed in the store before Client use.
4. Check token type, exp, audience, scopes, tenant, and issuer metadata.
5. Check whether the Client sends the exact Bearer header without truncating/trimming/URL-encoding.
6. Check cache key namespaces/stale negative cache entries.
7. Check AS replica read-after-write lag.
8. Check that the RS filter chain uses the right opaque introspector.
9. Never disable authentication or grant broad scopes as a "quick fix."
10. If unverifiable, remain fail closed and return the appropriate dependency error contract.

### 19.5. If legacy JWT Clients break during coexistence

- Check JWT decoder/JWKS path and signing key rotation.
- Verify the RS resolver does not route JWTs to the opaque path.
- Check that legacy JWT issuer/audience/exp/nbf policies did not change unintentionally.
- Verify the AS did not accidentally disable JWT issuance for the entire issuer instead of one cohort.
- Check whether old tokens still have remaining lifetime or were revoked/expired.
- Never auto-switch legacy Clients to opaque while they still depend on claims.
- Restore the approved config revision if a global AS setting caused the break.

### 19.6. While rollback is in progress

- Stop issuing the new token format for the cohort per AS policy.
- Keep RS support for all formats that still have active tokens.
- Restore old issuance policy only when tested/approved.
- Monitor opaque token drain/revocation; do not remove the introspector prematurely.
- Check JWT signing keys/JWKS and legacy audience/scopes.
- Check refresh token rotation/family state.
- Document which Clients rolled back, which tokens remain alive, and which owner is accountable.
- Close rollback only when authz correctness, AS capacity, and Client journeys stabilize.

## 20. Case Study A: Migrating a Client with JWT Parsing in a Shared Library

### 20.1. Context

Worker `orders-worker` uses Client Credentials. Application code never decodes JWTs directly, yet a shared library reads `roles` and `tenant_id` from the JWT access token to build an internal principal. After registration switches format, the AS issues opaque tokens; the Client acquires tokens successfully, but the library throws a parse exception before calling the API.

### 20.2. Symptoms

- Token endpoint succeeds normally.
- Client sends no requests to the RS or request counts drop.
- Application logs show JWT parser/invalid segment errors.
- RS opaque introspection metrics do not rise.
- Client keeps retrying token acquisition or restarting.

### 20.3. Root cause

JWT coupling lived inside a shared dependency rather than primary app code. The Client violated the principle of treating access tokens as opaque Bearer credentials. Role/tenant values previously read from the access token need to move to a verified API/authorization contract.

### 20.4. Remediation

1. Hold the cohort and keep issuance/RS compatibility in a safe state.
2. Refactor the shared library so it never decodes access tokens.
3. Obtain service identity/permissions from trusted API/config/AS metadata per design.
4. Keep OIDC ID token handling separate if present.
5. Test opaque tokens through secure storage, headers, and the RS.
6. Re-canary with identical scopes/audience/lifetime to isolate the change.
7. Monitor Client app version and RS introspection traffic.

### 20.5. Lesson

**A successful opaque response from the token endpoint does not prove Client compatibility.** Inventory must include shared libraries, SDKs, gateways, and background consumers.

## 21. Case Study B: RS Falls Back to JWT After Introspection Timeout

### 21.1. Context

The RS deployed dual validation. A developer wrote a resolver: if a token looks like a JWT, try JWT; if signature fails or the decoder times out, call opaque introspection. When the AS slows down, an unfamiliar token format can enter an unintended path.

### 21.2. Risks

- Validation path depends on parser/format confusion.
- Invalid JWT tokens can be sent to the AS and return active under a different policy.
- Opaque tokens may accidentally be treated as JWT claims.
- Dependency failure turns into a downgrade opportunity.
- Metrics stop telling you which contract validated a token.

### 21.3. Design fix

- Prefer separate issuer/route/resource boundaries, or a shared AS introspection path if the AS supports both formats.
- If token grammar serves as a routing hint, only select the validator; never fall back when a validator fails.
- Reject unknown/malformed formats.
- Never let the resolver read arbitrary headers to trust Client-supplied formats.
- Emit validation path/reason metrics.
- Test invalid JWT signatures, opaque tokens, AS timeouts, and forged format hints.

### 21.4. Lesson

**Coexistence requires deterministic routing and strict validators.** "Try both until one passes" is a downgrade surface.

## 22. Case Study C: Rolling Back Issuance While Removing the Opaque Validator Too Early

### 22.1. Context

An opaque cohort hits an AS introspection issue. On-call re-enables JWT issuance for the Client and simultaneously removes the opaque validator from the RS to "recover fast." However, worker instances received opaque tokens 8 minutes ago with a 10-minute lifetime.

### 22.2. Consequences

- New token acquisitions return to JWT.
- Existing opaque access tokens can no longer be validated by the RS.
- Running workers get 401/invalid_token, and job queues retry.
- Refresh-token rotation may leave states inconsistent across instances.
- Underlying DB/AS outages may remain unresolved even after issuance rollback.

### 22.3. Proper rollback

1. Stop new opaque issuance for the Client cohort.
2. Restore JWT issuance policy if supported by the AS.
3. Keep the RS opaque validator while opaque tokens remain active.
4. Let old opaque tokens expire or revoke them per incident plan.
5. Maintain the JWT validator for new/old JWT tokens.
6. Monitor queue retries, refresh rotation, and AS capacity.
7. Remove the opaque path only after confirming no tokens/consumers need it.

### 22.4. Lesson

**Issuance rollback ≠ validation support rollback.** Already-issued tokens have their own lifecycle; drain or revoke them under control before removing the validator.

## 23. Client-by-Client Migration Test Matrix

**Convention:** Use AS/RS staging, Client fixtures, and synthetic tokens. Never use real user bearer credentials in tests/logs. Cases must verify exact issuer/audience/scope/tenant and grant semantics; never assert only that the token endpoint returns HTTP 200.

### 23.1. AS capability, registration, and issuance

| ID | Scenario | Expected result |
|---|---|---|
| **MG001** | AS supports per-client access token format. | Capability verified by official config/tests. |
| **MG002** | AS supports only global format. | Do not assume per-Client switching; pick another boundary. |
| **MG003** | Client A selects opaque, Client B selects JWT. | Works only if AS contract supports it and policies are isolated. |
| **MG004** | Format setting mistakenly applied to refresh token. | Test catches it; do not roll out. |
| **MG005** | Client registration lacks an owner. | Exclude from cohort. |
| **MG006** | Token issuance commit fails. | Do not return uncommitted token. |
| **MG007** | DB commit succeeds but response times out. | Retry/idempotency per grant policy. |
| **MG008** | New token active with right issuer/aud/scope. | Introspection returns the right metadata profile. |
| **MG009** | New token missing contract-required audience. | RS denies/malformed policy; never infer audience. |
| **MG010** | Client disabled after issuance. | Active predicate follows AS policy, not default active. |
| **MG011** | Grant revoked during migration. | Tokens handled per grant semantics. |
| **MG012** | HMAC key version changes across AS nodes. | No false-not-found/wrong-token mapping. |
| **MG013** | Old AS node still issues JWT after config switch. | Drift detected, wave stopped until consistent. |
| **MG014** | New AS issuer/realm. | RS trusts exact metadata/key/endpoint, never arbitrary issuers. |
| **MG015** | Unauthorized AS introspection caller. | Caller error/visibility policy; no token metadata leak. |
| **MG016** | Token format policy changes while scopes/audience stay constant. | Authorization contract parity. |

### 23.2. Client compatibility and refresh

| ID | Scenario | Expected result |
|---|---|---|
| **MG017** | Client receives opaque access token. | No decode/parse; sends Bearer accurately. |
| **MG018** | Shared library reads JWT role claim. | Refactor before switching. |
| **MG019** | Client checks JWT segment count. | Remove format coupling. |
| **MG020** | Client reads expiry from `expires_in`. | Expires per trusted token response. |
| **MG021** | Client decodes access-token exp. | Do not use as source of truth. |
| **MG022** | OIDC ID token remains JWT. | ID token validation stays intact. |
| **MG023** | Refresh token stays opaque after access token switch. | Client handles formats independently. |
| **MG024** | Refresh rotation returns new token. | Persist atomically; handle old token properly. |
| **MG025** | Two workers refresh concurrently. | Do not accidentally trigger reuse detection/family revoke. |
| **MG026** | Client crashes between response and secure storage update. | Recovery neither loses token family nor leaks. |
| **MG027** | Old un-upgraded Client. | Clear cohort policy/forced upgrade; never send surprise opaque tokens. |
| **MG028** | Partner app parses JWT. | Contract test/sign-off before migration. |
| **MG029** | Client gets 401 invalid_token. | Bounded refresh/re-auth, no infinite loop. |
| **MG030** | Client gets 403 insufficient_scope. | No refresh loop or requesting broad scopes. |
| **MG031** | Token in logs/crash reports. | Privacy test FAILS; redact at source. |
| **MG032** | Access token placed in URL. | Security test FAILS; Authorization header only. |

### 23.3. RS coexistence and authorization parity

| ID | Scenario | Expected result |
|---|---|---|
| **MG033** | JWT valid signature, issuer, aud, exp. | JWT path accepts authentication. |
| **MG034** | JWT invalid signature. | Reject, no fallback to opaque. |
| **MG035** | Untrusted JWT issuer. | Reject, no dynamic discovery trust. |
| **MG036** | Wrong JWT audience. | Reject. |
| **MG037** | Expired/future nbf JWT. | Reject per clock policy. |
| **MG038** | Opaque token active:true. | Introspector returns principal with exact metadata. |
| **MG039** | Opaque active:false. | Reject invalid token, no authorization. |
| **MG040** | Opaque introspection HTTP 401 caller. | Dependency/config error; do not treat user token as inactive. |
| **MG041** | Opaque introspection timeout/503. | Fail closed on cache miss. |
| **MG042** | Opaque malformed active Boolean. | Reject; never coerce strings. |
| **MG043** | Wrong issuer/realm. | Reject. |
| **MG044** | Wrong audience on opaque path. | Reject. |
| **MG045** | Missing scope on opaque path. | Deny action. |
| **MG046** | Tenant mismatch. | Deny, no cross-tenant data. |
| **MG047** | Object owner mismatch. | Domain deny. |
| **MG048** | Invalid DPoP/mTLS sender proof. | Reject despite active:true. |
| **MG049** | JWT/opaque with identical permissions. | Same authorization outcome for same resource/action. |
| **MG050** | JWT/opaque scope mapping diverges. | Test fails, mapping review required. |
| **MG051** | Same route receives mixed formats. | Trusted deterministic routing, no fallback. |
| **MG052** | Untrusted format header sent by Client. | Ignored/rejected; cannot select permissive validator. |

### 23.4. Cache, load, revoke, and resilience

| ID | Scenario | Expected result |
|---|---|---|
| **MG053** | Opaque cache cold miss. | Bounded AS call, metadata verified. |
| **MG054** | Positive cache hit. | No new AS response count; policy checks still run. |
| **MG055** | Negative cache hit. | Deny, no active result. |
| **MG056** | Cache entry expired. | Revalidate; never accept stale. |
| **MG057** | Cache TTL exceeds token exp. | Test FAILS; cap TTL. |
| **MG058** | AS timeout + cache miss. | Fail closed, technical error class. |
| **MG059** | AS timeout + fresh cache hit. | Reuse only within approved TTL/exp/policy. |
| **MG060** | AS caller 401. | Never negative-cache as inactive. |
| **MG061** | AS 429/5xx. | Bounded retry/backoff; technical breaker. |
| **MG062** | 100 concurrent misses for same token. | Single-flight/capacity bounded per design. |
| **MG063** | 10k random tokens. | Rate/negative-cache/cardinality budgets hold. |
| **MG064** | Token revoked while request in flight. | Stale response does not repopulate after fence. |
| **MG065** | Duplicate/out-of-order revoke events. | Idempotent versioned invalidation. |
| **MG066** | Stale AS read replica. | Strong-read/fail-closed policy when lag exceeds bound. |
| **MG067** | RS L1/L2 promotion resets TTL. | Test FAILS; preserve absolute freshness. |
| **MG068** | RS restart cold cache. | AS capacity does not suffer a stampede. |
| **MG069** | Revoke opaque token. | RS denies within approved SLO. |
| **MG070** | Revoke legacy JWT. | Behavior matches declared JWT revocation mechanism. |
| **MG071** | AS circuit breaker opens. | No principal created; no JWT fallback. |
| **MG072** | DB pool exhausted. | AS technical error, RS fails closed. |

### 23.5. Rollout, rollback, and observability

| ID | Scenario | Expected result |
|---|---|---|
| **MG073** | Internal canary stable. | Promotion only after gates. |
| **MG074** | High-risk Client lacks owner. | Do not open cohort. |
| **MG075** | Unintended global JWT issuance switch. | Stop; restore config revision. |
| **MG076** | One AS region uses old config. | Config drift alert, halt wave until consistent. |
| **MG077** | Opaque issue rate causes DB saturation. | Freeze next cohort, scale/limit traffic. |
| **MG078** | Wrong audience accepted. | Immediate stop/security incident. |
| **MG079** | Refresh/login failures spike. | Stop wave, inspect Client/rotation. |
| **MG080** | Opaque introspection p99 breaches budget. | Freeze cohort, capacity remediation. |
| **MG081** | Revoke latency breaches SLO. | Stop high-risk migration. |
| **MG082** | Raw token appears in metrics/traces. | Security incident, source remediation. |
| **MG083** | Rollback stops opaque issuance. | RS still validates already-issued opaque tokens. |
| **MG084** | Opaque token still active after issuance rollback. | Keep opaque validator until drain/revoke. |
| **MG085** | JWT signing key retired before drain. | Rollback readiness FAILS. |
| **MG086** | Legacy JWT traffic remains at a partner. | Do not remove JWT path; contact owner. |
| **MG087** | Metrics count requests only, not unique Clients. | Do not use to report % Clients migrated. |
| **MG088** | Prometheus has no samples during canary. | No-data/telemetry alert, never treat as 0% error. |
| **MG089** | AS active share shifts after TTL change. | Correlate cache metrics; do not infer token population. |
| **MG090** | Feature flag changed without audit. | Governance test FAILS. |
| **MG091** | Rollback config fails to restore refresh semantics. | Halt rollback completion, test token family. |
| **MG092** | Remove opaque validator before expiry. | Regression test FAILS. |
| **MG093** | Remove JWT decoder while ID tokens still use JWT. | Test FAILS; retain OIDC signing validation. |
| **MG094** | Old JWT tokens still within exp. | Keep legacy validation/revocation path. |
| **MG095** | Disaster restore makes revoked token active. | Security recovery FAILS. |
| **MG096** | Final migration wave has zero JWT traffic. | Validate all issuers/regions/partners before decommission. |

### 23.6. Acceptance criteria

- Zero remaining Client access-token parsing/decode dependencies.
- RS verifies both paths cleanly with zero fallback downgrade.
- Authorization parity achieved across issuer/audience/scope/tenant/object.
- AS/DB/cache capacity and revocation SLOs satisfied.
- Client refresh/rotation/session behavior is stable.
- Rollback retains validation for all still-live issued tokens.
- Metrics/logs/traces leak no tokens or secrets.
- All consumers/partners have owners and migration status.
- Legacy path is removed only after expiry/refresh/revoke/drain finish.

## 24. Client-by-Client Migration Implementation Checklist

### 24.1. Inventory and ownership

- [ ] Inventory covers all OAuth Clients, grant types, audiences, scopes, regions, and token consumers.
- [ ] Named owner/on-call exists for every Client and Resource Server.
- [ ] Risk classification exists: read-only, PII, financial, admin, partner, multi-tenant.
- [ ] JWT parsing in Clients/shared SDKs/gateways/background workers has been detected.
- [ ] Minimum supported app versions and partner upgrade plans exist.
- [ ] Migration ledger, state machine, config revisions, and rollback owners exist.
- [ ] No ownerless Client is included in rollout.

### 24.2. AS capability and registration

- [ ] Per-client token format capability has been verified with the AS team/vendor.
- [ ] If AS has only global format, an issuer/realm/resource boundary architecture is approved.
- [ ] Client registrations and token format policies are versioned/audited.
- [ ] Issuer, audience/resource, scopes, grants, and lifetimes are preserved accurately.
- [ ] Refresh token format/rotation/family semantics are checked separately.
- [ ] Introspection endpoint metadata/active Boolean contract is agreed.
- [ ] RS introspection caller auth uses dedicated credentials with least privilege.
- [ ] Secret/cert rotation, rate limits, timeouts/retries/bulkheads have owners.
- [ ] AS store commit/read-after-write/revocation consistency is tested.

### 24.3. Client readiness

- [ ] Access tokens are treated as opaque Bearer credentials.
- [ ] No decoding JWT access tokens, reading roles/tenant/exp, or checking segment counts.
- [ ] OIDC ID token validation stays separate and accurate.
- [ ] Clients derive expiry from trusted token response metadata.
- [ ] Authorization headers are valid; zero query-string tokens.
- [ ] Secure storage/refresh rotation/concurrent refreshes are tested.
- [ ] 401/403 handling has bounded retries, no infinite refresh loops.
- [ ] Logs, crash reports, and analytics leak no access/refresh tokens.
- [ ] Old apps/un-upgraded partners have migration/sunset strategies.

### 24.4. Resource Server readiness

- [ ] JWT validator and opaque introspector are deployed before Client switches.
- [ ] Coexistence routing uses clear issuer/route/trusted contracts.
- [ ] Zero validator fallback on signature/introspection failure.
- [ ] Common audience/scope/tenant/object policies are reused/parity-tested.
- [ ] Token expiry, nbf/clock skew, and issuer validation are accurate.
- [ ] DPoP/mTLS sender proofs remain enforced.
- [ ] Cache keys/TTLs/exp/negative caching/invalidation are reviewed.
- [ ] AS timeout/cache misses fail closed.
- [ ] HTTP error mapping distinguishes inactive from dependency outages.
- [ ] Spring Security filter chains/resolvers are integration-tested with real Bearer headers.

### 24.5. Capacity and observability

- [ ] Load model includes RS requests, cache misses, AS calls, and DB reads.
- [ ] Load tests include hot/cold caches, token churn, bursts, failover, and negative floods.
- [ ] AS/DB pools, store p95/p99, IOPS, and replica lag have headroom.
- [ ] Cache hit ratios do not violate the revocation freshness SLO.
- [ ] Metrics separate JWT validation, opaque introspection, authentication, and business authorization.
- [ ] Active share denominator includes only valid AS active/inactive results.
- [ ] Error classes separate AS caller 401, timeout, 429/5xx, and malformed.
- [ ] Client cohort labels are bounded; never label raw tokens/subjects/tenants.
- [ ] Dashboards include deployment/AS policy/TTL annotations.
- [ ] Alert owners, thresholds, min samples, and runbooks are confirmed.
- [ ] No-data and scrape failures are never treated as zero errors.

### 24.6. Rollout, rollback, and completion

- [ ] Non-production end-to-end passes before canary.
- [ ] Canary Client/RS is low risk, owner ready, with stop conditions.
- [ ] Each wave is observed across an appropriate expiry/refresh/revoke cycle.
- [ ] Wrong audience/scope/tenant tests have zero false allows.
- [ ] AS technical errors/latency/revoke lag stay within SLO.
- [ ] Issuance rollback has been tested with still-live opaque tokens.
- [ ] RS keeps the opaque validator until tokens expire/revoke/drain.
- [ ] JWT keys are not retired while access tokens, ID tokens, or consumers remain.
- [ ] All partners/regions/clients are verified before decommission.
- [ ] Legacy JWT path is removed with change review, audit, and rollback plan.
- [ ] Migration ledger/ownership/docs are updated to final status.

## 25. Common Misconceptions and Anti-Patterns

| Misconception/anti-pattern | Correct understanding |
|---|---|
| "Just switch the Client token parser to opaque." | RS, AS, cache, revoke, observability, and downstream consumers all must be ready. |
| "OAuth grant type changes when token format changes." | Grant type and access-token format are two separate attributes. |
| "RFC 7662 requires the AS to support format per Client ID." | Per-client selection is an implementation-specific capability. |
| "Every AS has an access_token_format field." | There is no universal YAML/setting; verify actual vendor/config. |
| "Clients must decode opaque tokens to know the user." | Clients should treat access tokens as Bearer; use ID tokens/UserInfo/APIs properly. |
| "OIDC ID tokens must also switch to opaque." | ID tokens have a separate OIDC contract, usually JWT; do not confuse with access tokens. |
| "Opaque tokens can be reused across any API." | Audience/resource isolation remains mandatory. |
| "AS active:true means the request is allowed." | RS still checks aud/scope/tenant/sender/object policies. |
| "A token with read scope can call write on a cache hit." | Scope checks still run on every action. |
| "RS can decode JWTs itself to pick an issuer and trust payload." | Unverified claims are not a trust source. |
| "Try JWT first, on error try opaque." | Fallback validation creates format-confusion/downgrade risks. |
| "On AS timeout, use the JWT decoder as a backup." | Never fall back validators due to dependency failure; fail closed. |
| "Same issuer/audience means both formats auto-route cleanly." | Requires a trusted discriminator or an AS-supported common path. |
| "Token prefix is security proof." | Token grammar can only be a routing hint per AS contract. |
| "Enable opaque issuance first, deploy RS later." | RS opaque path must be ready and tested beforehand. |
| "Migrate a Client via random 10% of requests." | Rollout should use deterministic cohort/registration/session semantics. |
| "One migrated Client means every worker instance migrated." | Old processes/queues/mobile/partner consumers may still hold old tokens/logic. |
| "Token endpoint returning 200 means the Client is compatible." | Shared libraries may crash when parsing the token. |
| "Refresh tokens also change format with access tokens." | Both token types have independent lifecycles/formats per AS. |
| "Refresh retries are always safe." | Rotation/reuse detection can revoke the token family. |
| "Revoking JWT at AS informs every local RS decoder immediately." | Local signature validation lacks automatic revocation state. |
| "Revoking opaque makes RS reject instantaneously." | Cache/replica/event lag governs propagation. |
| "Increasing cache TTL is always good for AS capacity." | It can violate revoke freshness. |
| "Negative-cache all errors to cut AS load." | Timeouts/caller 401/5xx are not active:false. |
| "High active response share proves migration success." | Must check authz correctness, technical errors, cache, refresh, revoke, and capacity. |
| "Low opaque p95 means we're ready." | Must test cold caches, token churn, bursts, and failover. |
| "Rolling back issuance means removing the opaque validator." | Existing live opaque tokens still need validation or revoke/drain. |
| "JWT keys can be retired right after a wave." | ID tokens/other clients/legacy access tokens may still need them. |
| "All JWTs are access tokens." | ID tokens and access tokens serve distinct purposes. |
| "Client ID in token/header can decide the cohort itself." | Use trusted AS registrations/configs, not Client-controlled hints. |
| "Widen scopes to dodge 403s during migration." | Scope expansion is a privilege change requiring security approval. |
| "Mobile migration finishes after one store release." | Old app versions linger; need version coverage/sunset. |
| "Delete the JWT decoder once opaque traffic hits 99%." | Even one partner/high-privilege client on JWT still needs the path. |
| "Migration complete means every Client called opaque once." | Must drain tokens, refresh sessions, partners, regions, and remove dependencies. |
| "Zero JWT traffic for one hour means it's gone." | Needs a window spanning token lifetimes/refreshes and full inventory. |
| "Metrics by raw client ID/token are easier to debug." | Cardinality/privacy; use cohorts/controlled audits. |
| "Post-migration RS 401 always means inactive token." | Could be caller auth, wrong aud/scope, resolver, AS outage, or clock. |
| "AS HTTP 401 means Client access token is wrong." | Could be wrong RS introspection caller credentials. |
| "Production bearer tokens are fine in canary logs." | Synthetic/test credentials only, redacted at source. |
| "Config rollbacks don't need revision tracking." | Must audit old/new configs, owners, and state transitions. |
| "Changing config on one AS node means the whole cluster changed." | Must verify config drift/replica/region consistency. |
| "Opaque migration eliminates all JWTs." | ID tokens and other OAuth clients may still use JWTs. |

## 26. Self-Check Questions and Exercises

### 26.1. Questions on concepts and AS capability

1. Distinguish OAuth grant type, token type, access-token format, audience, and scope.
2. How does "incremental client migration" differ from a global token format switch?
3. Why is per-client JWT/opaque selection not guaranteed by RFC 7662?
4. If the AS supports only a global format, what rollout architectures can be considered?
5. Why should Clients not decode access tokens to read roles/tenants?
6. How do OIDC ID tokens differ from access tokens in intended use?
7. Which parties must participate in migration and what are their responsibilities?
8. Why must the RS support the opaque path before the AS issues opaque tokens to Clients?
9. Why should migration hold grant, audience, scope, and lifetime steady in early waves?
10. Which questions must be verified with the AS vendor before enabling per-client formats?

### 26.2. Questions on coexistence and validation

11. Why do JWT and opaque paths need a common authorization layer?
12. Which trusted JWT/opaque routing approaches are appropriate?
13. Why can unverified JWT `iss`/`aud` not serve as a trust source?
14. If JWT signature fails, why must you not fall back to opaque introspection?
15. If opaque introspection times out, why must you not try the JWT decoder?
16. When the same issuer/audience and route accept mixed formats, what discriminator is required?
17. When is separating issuer/realm/resource boundaries a good approach?
18. What limitations do two route-based Spring Security FilterChains have when Client cohorts share an endpoint?
19. If the opaque introspection response omits audience, what contract does the RS need?
20. How do you test authorization parity between JWT and opaque?

### 26.3. Questions on Clients and token lifecycle

21. What signs indicate a Client/shared library depends on JWT format?
22. Which metadata source should Clients use to compute expiry?
23. Must refresh tokens change format alongside access tokens?
24. What race conditions can refresh token rotation trigger?
25. Should OIDC ID token validation be removed when access tokens move to opaque?
26. How should Clients handle 401 invalid_token versus 403 insufficient_scope differently?
27. Why should broad scopes not be used to paper over migration errors?
28. How long do JWTs issued before migrating a Client remain valid?
29. Do opaque tokens issued before an issuance rollback still need a validator?
30. How does local Client logout differ from revocation at the AS?

### 26.4. Questions on rollout, capacity, and rollback

31. What phases belong in a Client wave?
32. Why is canarying by Client registration/session cohort better than randomly flipping requests?
33. Which lifecycle events should a canary cover?
34. Which metrics help calculate AS load when moving from local JWT validation to opaque?
35. How does cache TTL affect AS capacity and revoke freshness?
36. Why can token churn/high-cardinality clients generate many introspection calls?
37. What conditions block promotion to the next wave?
38. How do you determine when mobile app/partner upgrade coverage is sufficient?
39. Distinguish stopping new opaque issuance from removing the opaque validation path.
40. What conditions must be met before decommissioning the JWT path?

### 26.5. Questions on security and operations

41. What are common format confusion/downgrade risks?
42. Why must a Client-sent token format header never serve as trusted policy?
43. How should audience and tenant isolation be tested on both validators?
44. Can DPoP/mTLS sender binding be skipped simply because the AS returned active:true?
45. Why must RS introspection caller credentials be separate from browser/mobile Clients?
46. When AS caller returns HTTP 401, how should investigation differ from active:false?
47. Why can JWT keys not be retired right when access token issuance switches to opaque?
48. How do you protect access tokens from logs, crash reports, and traces?
49. Why do active share metrics alone not prove migration success?
50. If revocation lag breaches SLO, which wave must stop first?

### 26.6. Exercise A — building a Client inventory

A system has 8 OAuth Clients: 2 browser/BFF, 2 mobile, 2 internal workers, 1 partner, 1 payment admin. Build an inventory with owner, grant, RS consumers, audience, scopes, token lifetime, JWT parsing, traffic, risk tier, upgrade path, and rollback owner. Choose the pilot order and explain.

### 26.7. Exercise B — choosing a coexistence architecture

The AS does not support per-client token format on the same issuer. The RS currently serves the same route for all Clients. Propose at least two deployable migration architectures, analyzing issuer trust, route/resource boundaries, token consumers, observability, and rollback. Explain why unverified JWTs must not be decoded to pick the validator.

### 26.8. Exercise C — calculating capacity

~~~text
RS requests = 12,000 / second
Opaque cohort share = 20%
Cache hit ratio = 90%
AS local cache hit ratio = 50%
~~~

Estimate RS opaque introspection misses/sec and AS token-store lookups/sec. Simple answer: ~2,400 opaque requests/s; ~240 RS cache misses/s; ~120 AS store lookups/s. Explain why peaks/cold caches/restarts and token churn can make actual numbers higher.

### 26.9. Exercise D — rollback

A Client received opaque tokens with 8 minutes of remaining lifetime; AS introspection suffers an outage. The team wants to switch issuance back to JWT and remove the opaque validator. Describe the proper rollback sequence, RS validation, token drain/revoke, Client refresh behavior, and incident closure conditions.

### 26.10. Exercise E — authorization parity

For the same Client, construct JWT and opaque token fixtures with:

- Valid issuer/audience/scope/tenant.
- Wrong audience.
- Missing scope.
- Expired/revoked.
- Wrong tenant/object owner.
- Invalid DPoP/mTLS proof.

Build an expected allow/deny matrix across both paths; identify valid differences caused by JWT revocation mechanisms and opaque introspection freshness.

**Takeaway:** **Incremental client migration** is a controlled migration across AS issuance, Client compatibility, and RS validation. The Resource Server must be ready first; Clients must treat access tokens as opaque Bearer credentials; the AS must have clear capability/issuer policies; coexistence routing must never fall back on validation errors; audience/scope/tenant semantics must stay intact. Every wave needs an owner, metrics, capacity/revocation gates, and a tested rollback. **Issuance rollback does not mean removing the validator**: already-issued opaque tokens still need verification until they expire or are revoked. Never expand a wave when security correctness, AS capacity, refresh behavior, or revocation SLOs are unmet.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
