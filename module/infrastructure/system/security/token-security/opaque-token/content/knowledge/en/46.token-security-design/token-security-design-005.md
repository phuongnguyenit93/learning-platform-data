# Designing Audiences

## Learning objectives

The lesson **“Designing Audiences”** belongs to the chapter **“Token Security Design”** of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module and guides how to determine which Resource Servers are permitted to receive and use an opaque access token in OAuth 2.0. Audience is the critical boundary between a valid credential and a credential permitted for use at the right API.

Opaque tokens typically do not contain claims that the Resource Server can read itself. The Resource Server (RS) calls the Authorization Server (AS) via Token Introspection to obtain verified status and metadata from the AS. Therefore, audience design must cover **resource requests during token issuance, AS authorization policy, introspection metadata, RS validation, cache isolation, and domain authorization**.

After this lesson, learners will be able to:

- Distinguish audience, resource indicator, scope, issuer, subject, and client identity.
- Design standard identifiers for each Resource Server/API.
- Use the `resource` parameter per RFC 8707 when supported by the AS, and understand that the AS decides which resource a token is issued for.
- Design opaque token issuance bound to the right audience and verify `aud` metadata via RFC 7662 introspection.
- Understand why `active: true` does not mean a token is valid for every API.
- Handle `aud` as a string or array per the AS–RS contract, enforce exact matching, and reject missing/wrong-type metadata.
- Choose single-audience vs. multi-audience, split tokens by resource, and use token exchange when delegation is needed.
- Distinguish audience from scope, tenant, and object-level authorization.
- Isolate caches by issuer, token identity, resource context, and policy; prevent cross-resource privilege bleed.
- Integrate audience validation into Spring Security `OpaqueTokenIntrospector`.
- Test cross-resource replay, confused deputy, multi-tenant, token exchange, revocation, and AS outages.
- Build checklists and runbooks for when tokens are issued with the wrong audience or accepted erroneously by an RS.

> **Core principle:** Audience answers the question **“which Resource Server is this token intended for?”**; scope answers **“which types of actions does the token permit?”**. An opaque token with `active: true` that lacks an audience matching the current API must be rejected.

## 1. What is audience?

### 1.1. Audience identifies the intended recipient

In access-token security, audience (`aud`) indicates the resource server or group of resource servers for which the token was issued. The RS must verify that the token was issued for that specific resource before executing a request.

For example, a system has:

- `orders-api`: reads and updates orders.
- `payments-api`: creates transactions and queries payments.
- `inventory-api`: reads and adjusts inventory.
- `profile-api`: accesses user profiles.

A token intended for `orders-api` does not automatically grant access to `payments-api`, even if:

- The token has not expired.
- The AS returns `active: true`.
- The subject is a valid user.
- The Client authenticated properly with the AS.
- The token carries a scope with a name similar to another API's permission.

Audience establishes the resource boundary; scope establishes permission boundaries inside that resource.

### 1.2. Audience is not user identity

| Component | Question answered | Example |
|---|---|---|
| Issuer (`iss`) | Who issued the token? | `https://auth.example.test` |
| Subject (`sub`) | Whom/which principal does the token represent? | `user-42` |
| Client ID | Which Client received the token? | `orders-web` |
| Audience (`aud`) | Which resource is the token for? | `orders-api` |
| Scope | Which actions is the token permitted to do? | `orders:read` |
| Tenant | Which data/customer context? | `tenant-17` |
| Expiration (`exp`) | When does the token expire? | Unix timestamp |
| Token state | Does the AS currently consider the token active? | `active: true/false` |

Do not substitute `sub`, `client_id`, or tenant ID for audience. A single user or Client may access multiple APIs with different permissions and tokens.

### 1.3. Audience is not the introspection endpoint

The introspection endpoint is the endpoint the RS calls to query the AS about a token. Audience is the resource receiving the access token. The two values may belong to the same system but must not be confused:

~~~text
AS introspection endpoint:
https://auth.example.test/oauth2/introspect

Resource audience:
https://api.example.test/orders
~~~

The RS calls the AS's introspection endpoint using the RS's credentials; then the RS verifies the audience in the token metadata per contract.

### 1.4. Why do opaque tokens still need audience?

Opaque tokens do not allow the RS to decode claims itself, yet that does not eliminate resource restrictions. If an RS only checks `active: true`, an active token can be replayed against another API.

Example:

~~~text
Token O:
  active = true
  aud = payments-api
  scope = payments:read

Request:
  GET https://orders-api.example.test/orders
~~~

`orders-api` must reject the token because the audience does not match, even when `payments-api` and `orders-api` share the same AS.

## 2. Audience in OAuth 2.0 and Resource Indicators

### 2.1. OAuth 2.0 does not require every token response to contain an `aud` field

OAuth 2.0 core defines access tokens as credentials representing granted authorization; token representation depends on the AS. RFC 7662 defines the introspection response, in which `active` is the core member; metadata such as `aud`, `scope`, `client_id`, `sub`, and `exp` may be provided by the AS per profile and policy.

Therefore:

- Do not assume every opaque token introspection response always includes `aud`.
- Do not infer audience from the request hostname or Client ID.
- Do not add audience based on Client-supplied queries/headers.
- Agree on an AS–RS contract for fields, types, semantics, and missing-field behavior.
- If the RS requires audience to protect a resource, missing metadata must be treated as a verification error or require an explicitly designed and tested alternative binding.

### 2.2. RFC 8707 Resource Indicators

RFC 8707 defines the `resource` parameter for a Client to indicate the resource server where an access token is intended to be used. Example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders:read&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

`resource` helps the AS understand which resource the token is requested for. The AS must still:

1. Authenticate the Client/authorization grant.
2. Check whether the Client is permitted to request that resource.
3. Check user/grant/consent/policy if present.
4. Issue a token with appropriate permissions and resource binding.
5. Return metadata/token response per contract.
6. Allow the RS to introspect and verify the corresponding audience.

The `resource` parameter is a **Client request**, not proof that the Client has permission to access that resource.

### 2.3. Resource URI and audience identifier

A resource indicator is typically a URI identifying the resource. The audience in a token may be a URI or an identifier per AS profile. Agree on:

- Canonical value.
- Case sensitivity.
- Whether trailing slashes are significant.
- Whether aliases/legacy identifiers are allowed.
- Whether scheme/host/path changes alter resource identity.
- Whether multiple audiences can exist and how the RS handles them.

Do not automatically normalize URIs by lowercasing the entire path or stripping trailing slashes unless specified by the contract; doing so can collapse two distinct resources into one.

### 2.4. Choosing a stable identifier

Example audience catalog:

| Resource Server | Audience identifier | Description |
|---|---|---|
| Orders API | `https://api.example.test/orders` | Order management. |
| Payments API | `https://api.example.test/payments` | Payments. |
| Inventory API | `https://api.example.test/inventory` | Inventory. |
| Profile API | `https://api.example.test/profile` | Profiles. |

Values are illustrative examples. In a real system, audiences should remain stable across deployments/regions and not change just because a load balancer hostname or internal pod address changes.

### 2.5. Do not use arbitrary wildcard audiences

Designs such as:

~~~text
aud = *
aud = all-apis
aud = internal
aud = platform
~~~

can significantly expand the blast radius. If a token is accepted by every RS, audience no longer effectively performs resource isolation.

If a gateway or API family needs a shared audience, precisely define the trust boundary, shared resource policy, downstream authorization, token forwarding rules, and threat model. Do not use wildcards merely to avoid managing multiple resource identifiers.

## 3. Designing the resource catalog and audience naming

### 3.1. Audiences must have owners

Each audience identifier should be tied to:

- Resource Server/service owner.
- API domain and environment.
- Trusted issuer/AS.
- Scope namespace.
- Token lifetime/risk tier.
- Client registrations allowed to request it.
- Introspection profile.
- Rotation/deprecation policy.
- On-call/contact if issued wrong audience.

Do not let multiple teams invent similar-looking audience names without a catalog or governance.

### 3.2. Separate environments

Do not use the same audience for staging and production if doing so could let test tokens be accepted in production. Example:

~~~text
https://staging-api.example.test/orders
https://api.example.test/orders
~~~

Production RSs must reject tokens intended for staging, even from the same issuer or subject.

### 3.3. Decouple resource identity from network addresses

Do not use pod IPs, ephemeral DNS, or region-specific node addresses as audiences. Audience identifies a logical resource/API; routing to an instance/region is an infrastructure concern.

If each region is a separate security boundary, per-region audiences or resource partitions may be needed. This decision must appear in the authorization policy and failover plan.

### 3.4. Naming convention

A useful convention:

~~~text
https://api.example.test/<resource-name>
~~~

or a stable URN/identifier if agreed upon by AS and RS. What matters is uniqueness, stability, ownership, and exact-match semantics—not forcing a URI at all costs.

### 3.5. Do not reuse audiences across APIs with different trust

If `orders-api` and `payments-api` have different data classifications, team ownership, or privilege boundaries, use separate audiences. Share an audience only when they genuinely form a single logical resource boundary with a unified policy and threat-model review.

## 4. Binding audience into the token issuance process

### 4.1. Client requests resource, AS decides permission

A Client can send a resource indicator to request a token for an API:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders:read&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

The AS must not issue a token solely because the Client declared a resource URI. The AS needs to verify:

- Whether client registration is allowed to access the resource.
- Whether grant/subject/consent has permission to the resource.
- Whether requested scopes are valid for the resource.
- Whether the resource identifier is in the registry/allowlist.
- Whether policy requires sender constraint, tenant restriction, or step-up.
- Whether token lifetime and token class match the risk.

### 4.2. Requested scope and requested resource are two independent axes

Example:

~~~text
resource = https://api.example.test/orders
scope    = orders:read
~~~

Resource indicates where the token is used; scope indicates the requested permission. A Client requesting `orders:write` does not give the token a payments audience. A Client requesting the payments resource does not automatically get `payments:write`.

The AS can reduce scopes, deny the resource, or require additional consent/policy. The RS must enforce what the AS actually granted, not trust the scope/resource request sent by the Client.

### 4.3. Illustrative AS issuance policy

Pseudo-policy:

~~~text
if client is not allowed to request resource:
    deny token request

if requested_resource not in registered_resources:
    deny token request

granted_scopes = intersection(
    requested_scopes,
    client_allowed_scopes,
    subject_or_grant_allowed_scopes,
    resource_allowed_scopes
)

if granted_scopes is empty:
    deny or issue according to explicit grant policy

issue opaque token bound to:
    issuer
    resource audience
    granted scopes
    client/subject/grant context
    expiry
    sender constraint (if required)
~~~

This is an illustrative policy model; AS implementations can represent state in their own schema. The mandatory requirement is that the token is bound to the resource authorized by the AS.

### 4.4. Token responses do not need to reveal opaque structure

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The token string does not let the Client infer audience by decoding. The Client should not record its requested resource indicator as proof the token was actually issued for that resource; AS and RS need an authoritative metadata/introspection contract.

### 4.5. Authorization Code and Client Credentials

With Authorization Code + PKCE, the resource indicator/requested audience must match user consent, client registration, and authorization policy. With Client Credentials, the AS checks the service Client and allowed resources/scopes. The two grants have different subject semantics, yet both require resource restriction.

Do not default `client_id` as the audience. Client is the caller/requesting party; audience is the resource receiving the token.

## 5. Introspection response and audience contract

### 5.1. RFC 7662 response

An introspection response might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://api.example.test/orders"],
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders:read",
  "exp": 1893492600
}
~~~

This example is an illustrative AS profile. RFC 7662 defines `active` and metadata that may be returned; do not assume every AS always returns all of `iss`, `aud`, `scope`, `sub`, or `exp`.

### 5.2. The AS–RS contract must state required fields clearly

For each resource:

| Field | Must be agreed upon |
|---|---|
| `active` | Boolean, inactive/unknown/expired/revoked semantics per AS policy. |
| `aud` | Required or bound via resource-specific endpoint/caller; string or array. |
| `iss` | Whether returned; which issuer is trusted; exact comparison. |
| `scope` | Space-delimited string or custom list; authority mapping. |
| `exp` | Unix seconds or other representation; clock skew. |
| `client_id` | Client identity and allowed client classes. |
| `sub` | Subject semantics; user/service identity. |
| Tenant metadata | Trusted source, type, allowed tenant context. |
| Token type | Access token vs. refresh/other token class. |
| Sender binding | DPoP/mTLS confirmation data if used by profile. |

If the RS requires `aud` yet the AS does not return it, both sides must add a profile/claim or a resource-specific validation binding. Never assume `active:true` equals audience match.

### 5.3. Active does not mean authorized

The RS must verify at least:

1. Introspection response came from a trusted AS over an authenticated TLS connection.
2. `active` is Boolean `true`.
3. Issuer/trust context is valid.
4. Audience includes the specific resource handling the request.
5. Token is not expired per current time and clock policy.
6. Scope is sufficient for the action.
7. Tenant/sender constraints pass if present.
8. Domain/object authorization for the resource record.

For example, a token with `active:true`, `aud=payments-api`, `scope=payments:read` must not be allowed to read orders.

### 5.4. Do not infer audience from caller authentication

RS caller authentication identifies **which RS is calling introspection**. It does not necessarily prove the token was issued for that RS, unless the AS profile explicitly binds introspection caller/resource and enforces that binding. Avoid giving an introspection credential permission to query all tokens and return active:true to every RS without resource restriction.

### 5.5. Introspection visibility and token privacy

The AS can restrict returned metadata depending on the introspection caller. If the response only returns `active`, the RS needs another design to guarantee resource binding. If the AS returns `aud` and tenant metadata, return it only to RSs with a need to know; do not log raw introspection responses since they may contain PII/permissions.

## 6. Audience validation rules at the Resource Server

### 6.1. Determine expected audience from trusted configuration

Each RS must have an expected audience supplied by deployment/security configuration:

~~~yaml
security:
  oauth2:
    resourceserver:
      opaque:
        expected-audience: https://api.example.test/orders
~~~

This is illustrative application YAML, not a standard Spring Boot field. The value must not come from query parameters, Client-supplied request headers, untrusted Host headers, or unverified tokens.

### 6.2. Exact match

If the AS returns audience as a canonical URI, the RS should compare per exact-match contract. Do not automatically:

- Strip the `https` scheme.
- Lowercase the entire path.
- Remove trailing slashes.
- Accept substring/contains.
- Accept suffix/prefix.
- Resolve DNS to treat two hostnames as identical.
- Allow wildcards.

Example:

| Expected audience | Token audience | Outcome |
|---|---|---|
| `https://api.example.test/orders` | `https://api.example.test/orders` | Match. |
| `https://api.example.test/orders` | `https://api.example.test/payments` | Reject. |
| `https://api.example.test/orders` | `https://api.example.test/orders/` | Reject unless contract declares alias. |
| `https://api.example.test/orders` | `http://api.example.test/orders` | Reject. |
| `https://api.example.test/orders` | `https://staging-api.example.test/orders` | Reject. |
| `https://api.example.test/orders` | `https://api.example.test/orders-admin` | Reject. |

### 6.3. `aud` as string or array

Depending on token/introspection profile, audience can be represented as a string or an array. The RS needs a strict parser:

- If string: exact value comparison.
- If array: accept only a valid array of strings; expected audience must be an exact element.
- If null, missing, empty, number, object, or array with wrong-type elements: reject or report a metadata contract failure.
- Do not call `toString()` on an arbitrary object and compare.
- Do not use broad regexes to match host/path.

### 6.4. Multi-audience policy

If a token has multiple audiences, the RS can check membership per contract; however, evaluate the blast radius. A token containing both `orders-api` and `payments-api` can be replayed to both APIs if each RS accepts membership.

By default, issue tokens for a single specific resource/audience. Multi-audience is only suitable when multiple endpoints genuinely belong to the same trust boundary, permissions are reviewed, and splitting tokens is impractical.

### 6.5. Missing audience is a security error

If the RS requires audience but the introspection response lacks that field:

- Do not infer audience from the request URL.
- Do not take it from the Client ID.
- Do not assume `active:true` is enough.
- Do not use a default audience automatically.
- Do not permit the token just because a scope name matches.
- Emit a metadata-contract error and alert.
- Reject the request per fail-closed policy.

An exception is acceptable only when the AS/RS contract has another verified resource-specific introspection binding, such as an introspection endpoint/caller identity that only returns active for a specific resource. The binding must be enforced at the AS, not merely a comment in RS config.

### 6.6. Audience mismatch and HTTP response

For a Bearer token invalid for the current resource, the RS typically returns 401 `invalid_token` per RFC 6750 semantics. If the token is valid for the resource but lacks sufficient scope, return 403 `insufficient_scope` per API/error policy. Do not disclose internal audience metadata to callers beyond what is necessary.

## 7. How does audience differ from scope?

### 7.1. Two authorization axes

| Token | Audience | Scope | Result at Orders API |
|---|---|---|---|
| A | orders-api | orders:read | Can read if domain policy passes. |
| B | orders-api | orders:write | Can write if domain policy passes. |
| C | payments-api | payments:read | Rejected for wrong audience. |
| D | orders-api | payments:read | Audience matches, but scope grants no Orders permissions. |
| E | orders-api | orders:read payments:write | Only appropriate Orders permissions used; foreign scope grants no Payments rights. |
| F | orders-api | *(empty)* | Reject/deny per contract; do not grant default scopes. |

### 7.2. Scope cannot fix a wrong audience

A token with `orders:read` but audience `payments-api` cannot be used at `orders-api`. Scope only has meaning within the resource context for which the token was issued. Do not let an RS skip audience checks because a scope name matches the API.

### 7.3. Right audience does not make scopes automatically valid

A token with audience `orders-api` but only `orders:read` must not be allowed to `POST /orders` if the endpoint requires `orders:write`. The RS must check authorities per route/action; do not use `authenticated()` as complete authorization.

### 7.4. Scope namespaces

Use clear namespaces:

~~~text
orders:read
orders:write
payments:read
payments:refund
inventory:read
inventory:adjust
~~~

Each RS maps only scopes relevant to its resource. If a multi-audience token is allowed, document scope namespaces and semantics per resource so the same scope name does not mean different things across APIs.

### 7.5. Object-level authorization

Audience and scope are still not enough to permit access to every record. For instance, `orders:read` does not mean user-42 can read every order across all tenants. The RS continues checking subject/tenant/ownership/relationship/ABAC policies at the business layer.

## 8. Single-audience, multi-audience, and token exchange

### 8.1. Single-audience token

One token for one RS:

~~~text
Token O1:
  aud = orders-api
  scope = orders:read

Token P1:
  aud = payments-api
  scope = payments:read
~~~

Advantages:

- Reduces cross-resource replay.
- Simple scope and audience mapping.
- Clear cache isolation.
- Narrower blast radius on token leak.
- Easy to revoke and audit per resource.

The downside is that the Client may need multiple access tokens when calling multiple APIs. This is usually an acceptable trade-off for high-value resources.

### 8.2. Multi-audience token

One token with multiple resource recipients:

~~~json
{
  "active": true,
  "aud": [
    "orders-api",
    "inventory-api"
  ],
  "scope": "orders:read inventory:read"
}
~~~

Use only when AS policy and resource boundaries permit. Each RS must still exact-match its own audience and enforce its own scopes. One RS must not infer another RS's permissions from the token having multiple audiences.

### 8.3. Token forwarding is a risk

Anti-pattern:

~~~text
Client -> Orders API with token aud=orders-api
Orders API -> Payments API forwards the same token
~~~

`payments-api` must reject the token if its audience is only `orders-api`. Orders must not arbitrarily forward the caller's credential to downstream resources.

### 8.4. Token exchange

If Orders needs to call Payments on behalf of the user, OAuth Token Exchange per RFC 8693 can be used if supported by the AS:

~~~text
Original token:
  aud = orders-api
  scope = orders:read

Orders authenticates to AS and requests exchanged token:
  subject_token = original token
  audience = payments-api
  scope = payments:read (only if delegated policy permits)

Exchanged token:
  aud = payments-api
  scope = payments:read
~~~

The AS must validate the subject token, actor/client, delegation policy, requested audience, and scope; it must not grant permissions beyond the original grant. The Payments RS accepts only the exchanged token with the matching audience.

### 8.5. Token exchange is not token copying

Token exchange creates a new credential per AS policy. Do not copy the `Authorization` header to all downstream requests; do not mint a new opaque token by storing the old raw token under another key; do not alter audience metadata at a gateway.

### 8.6. Choosing between multiple tokens and token exchange

| Scenario | Approach to consider |
|---|---|
| Client directly calls 3 independent APIs | Request separate tokens per resource. |
| Backend calls downstream on behalf of user | Token exchange/delegation if supported by AS. |
| APIs belong to a single resource boundary | Multi-audience may be considered after threat review. |
| Payment/admin and read-only APIs differ in risk | Separate audiences and tokens. |
| Gateway only forwards requests | Keep tokens scoped to the right downstream resource or exchange per policy. |
| No AS delegation support | Design a dedicated service identity or avoid forwarding user tokens. |

## 9. Integrating audience validation with Spring Security

### 9.1. Default opaque introspection does not replace all resource policies

Spring Security Resource Server supports opaque token introspection. The introspector verifies the token with the AS and creates a principal/authorities. The application still needs to validate audience per the AS–RS contract if resource restriction is required.

Do not assume every Spring Security version automatically knows each API's expected audience. Check the behavior/version in use and add an explicit validator if not already present.

### 9.2. Decorator for OpaqueTokenIntrospector

Example decorator checking exact audience, supporting `aud` metadata as string or collection:

~~~java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceValidatingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceValidatingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = this.delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        boolean matches = false;

        if (aud instanceof String value) {
            matches = this.expectedAudience.equals(value);
        } else if (aud instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String audienceValue)) {
                    throw new OAuth2IntrospectionException(
                            "Introspection audience metadata has an invalid type");
                }
                if (this.expectedAudience.equals(audienceValue)) {
                    matches = true;
                }
            }
        }

        if (!matches) {
            throw new OAuth2IntrospectionException(
                    "Token audience is missing or does not match this resource");
        }

        return principal;
    }
}
~~~

This is a Java example using the Spring Security Servlet Resource Server API; check constructors/APIs for your actual version. The decorator preserves the principal and authorities returned by the delegate. Exceptions do not include the raw token, token fingerprint, or full introspection response.

### 9.3. Configuring the decorator

Conceptual wiring example:

~~~java
@Bean
OpaqueTokenIntrospector ordersIntrospector(
        OpaqueTokenIntrospector asIntrospector,
        @Value("${security.oauth2.resourceserver.opaque.expected-audience}")
        String expectedAudience) {

    return new AudienceValidatingOpaqueTokenIntrospector(
            asIntrospector,
            expectedAudience);
}
~~~

In a real application, `asIntrospector` must be configured with the introspection URI, authenticated RS client, and TLS trust. Avoid creating two beans of the same type causing circular/dependency ambiguity; name the delegate and wrapper distinctly.

### 9.4. Resource Server authorization

~~~java
@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        @Qualifier("ordersIntrospector")
        OpaqueTokenIntrospector introspector) throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(introspector)));

    return http.build();
}
~~~

The audience decorator verifies the resource recipient; authorization rules verify scope/action. The business layer continues checking tenant, order ownership, and object policy. Production configuration needs to address CSRF/CORS, statelessness, sessions, exception handling, and public endpoints.

### 9.5. One introspector per resource

If a deployment serves multiple logical resources, each route/resource needs its own expected audience. Options:

- Split services/FilterChains by resource.
- Use a resolver/manager with explicit policy mappings.
- Use separate AS clients/endpoints if required by the AS profile.
- Share one introspector with distinct audience validators per trusted route.

Do not take expected audience from request parameters or caller-supplied headers. If route mappings do not clearly define the resource, design the API boundaries first.

### 9.6. Testing the audience decorator

Minimum unit tests:

- Exact match on `aud` string.
- `aud` array containing expected audience.
- `aud` array not containing expected audience.
- `aud` missing/null.
- `aud` empty array.
- `aud` number/object.
- `aud` array with non-string element.
- Trailing slash/case/HTTP vs. HTTPS mismatch.
- Delegate reports inactive or technical failure.
- Exceptions/logs contain no token.

## 10. Properly caching audience and introspection metadata

### 10.1. Caches must preserve resource binding

An introspection cache entry is not merely “token active”. It is a verification result within a specific context:

- Trusted issuer/AS.
- Token identity (use a safe keyed fingerprint in the cache key if needed, never log raw tokens).
- Introspection caller/authorization context.
- Resource/audience context.
- Metadata profile/version.
- Expiration and freshness deadline.
- Revocation/invalidation generation if present.

If the same token is introspected by `orders-api` and `payments-api`, the audience result for Orders must not be used to authorize Payments.

### 10.2. Cache key must not be just subject or Client ID

Do not use `sub`, `client_id`, tenant ID, or scope name as token identity. One subject can have multiple tokens with different audiences/scopes/expiries/revocation states. Caching by subject easily causes privilege bleed across tokens.

### 10.3. Cache TTL bounded by exp and revoke SLO

Positive cache entries need a hard expiry:

~~~text
cache_deadline = min(
    introspection_time + configured_ttl,
    token_expiration,
    revocation_freshness_deadline
)
~~~

If the AS does not return `exp`, an alternative token lifetime/freshness contract is required; never cache indefinitely. Do not reset the hard deadline on cache hits (avoiding sliding TTLs that extend active status).

### 10.4. Negative caching and technical errors

- AS returns HTTP 200 with `active:false`: can be negative-cached for a short TTL per policy.
- AS timeout/connection failure/5xx/429: technical error, do not convert to `active:false`.
- AS caller 401/403: RS credential/authorization error, not an inactive token.
- Malformed response/missing required audience: metadata-contract failure.
- Do not cache technical failures as invalid tokens; alert and maintain fail-closed behavior.

### 10.5. Cache invalidation and revocation

If the AS supports revoke events, events must be authenticated, versioned, idempotent, and have a replay/recovery strategy. Cache invalidation must prevent in-flight stale active responses from overwriting newer revocation results. Without an invalidation guarantee, TTL must remain within the revoke freshness budget.

### 10.6. Multi-region caches

One region must not assume another region's cache has updated a revocation. Design:

- Cache namespaces by issuer/resource/region policy.
- Measurable invalidation propagation.
- Upper-bounded replica lag with alerts.
- Failover does not reset cache freshness.
- Clear read-after-write consistency for issued/revoked tokens.
- DR restore does not return revoked tokens to active.

### 10.7. Audience validation must not be skipped on cache hits

A cache hit is previously verified metadata, yet the current request still needs resource policy applied. If the cache key fails to bind resource or deployment config changes audience, an old cache entry may no longer be valid. Version policy/audience configuration or invalidate caches when resource mappings change.

## 11. Multi-tenant and audience

### 11.1. Audience typically identifies API, tenant identifies data boundary

A token may be intended for `orders-api` yet usable only within `tenant-17`. Audience does not replace tenant restriction.

The RS must verify:

1. Audience matches `orders-api`.
2. Scope satisfies `orders:read`.
3. Tenant context comes from trusted token metadata/identity mapping.
4. Request tenant belongs to the set of tenants permitted for the subject/client.
5. Object/order belongs to that tenant.
6. Domain policy allows the action.

### 11.2. Do not mechanically create per-tenant audiences

If there are millions of tenants, per-tenant audiences create massive configuration, registry, and cache cardinality. Typically audience identifies the resource/API; tenant is enforced in a separate authorization context.

Per-tenant audiences make sense only when a tenant is an independent security boundary with its own issuer/resource lifecycle and appropriate ownership/governance.

### 11.3. Do not trust tenant headers to override audience

Example anti-pattern:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN>
X-Tenant-ID: tenant-99
~~~

A tenant header can be a selector/request context, but it is not proof the token was issued for that tenant. The RS must compare against trusted tenant authorization context. Do not alter audience based on headers.

### 11.4. Cache tenant isolation

Cache keys/policies must prevent token metadata for tenant A from being used in tenant B. If a token can access multiple tenants, the AS/RS contract must describe semantics; the RS still checks each object/tenant per request. Do not cache domain authorization results wider than the resource context.

## 12. Audience in API Gateways and microservices

### 12.1. A gateway is not automatically the audience for every downstream API

If a token has audience `api-gateway`, that does not necessarily permit forwarding the token to `orders-api`, `payments-api`, or `inventory-api`. The gateway must:

- Validate the token for the gateway resource itself if it enforces authorization.
- Determine the downstream API/resource.
- Keep the token if it already has the right downstream audience and policy allows forwarding.
- Or perform token exchange to obtain a token intended for downstream.
- Never forward tokens broader than the audience contract.

### 12.2. Gateway pass-through

Pass-through is suitable when tokens are issued for downstream APIs and the gateway merely proxies without treating the token as a gateway credential. The gateway still needs to protect headers, TLS/mTLS hops, logging, and routing; downstream RSs must validate tokens themselves.

### 12.3. Gateway terminate and exchange

If the gateway is the resource receiving the token and then calls multiple downstream APIs, it may need token exchange or a separate service identity. Do not use a wildcard audience for convenience. Separate user delegation from workload identity and document actor/subject semantics clearly.

### 12.4. Service-to-service chains

~~~mermaid
flowchart LR
    C["Client"] -->|"Token aud=orders-api"| O["Orders API"]
    O -->|"Token exchange / service identity"| AS["Authorization Server"]
    AS -->|"Token aud=payments-api"| O
    O -->|"Bearer token for payments"| P["Payments API"]
    P -->|"Check aud + scope + domain policy"| R["Payment operation"]
~~~

A Client's token for Orders does not naturally become a credential for Payments. Every hop must have a resource identity and delegation policy.

### 12.5. Audience does not replace mTLS between services

Audience binds a token to an intended resource. mTLS authenticates peers/hops and can bind tokens to certificates per profile. The two controls complement each other; an mTLS connection does not make a wrong-audience token valid.

## 13. Audience and common design mistakes

### 13.1. Using one shared audience platform-wide

If all APIs accept `aud=internal-platform`, a token exposed at one service can be replayed to many services. Resource boundaries are erased even if each service uses different scopes. Use shared audiences only when endpoints genuinely form a jointly designed resource boundary, not for configuration convenience.

### 13.2. Skipping audience check because active was checked

`active` answers token status per AS profile; audience answers intended resource. Checking only active creates confused-deputy/cross-resource acceptance. The RS must reject audience mismatches independently of active status.

### 13.3. Inferring audience from URL or Host header

Host headers can be rewritten by proxies, request routing can change, and public hostnames can have aliases. Expected audience must come from trusted service configuration/route mappings, never directly from untrusted request data.

### 13.4. Inferring audience from Client ID

A single Client can be issued tokens for multiple resources; Client ID is the requesting party, not the intended recipient. Do not map `client_id=orders-web` to `aud=orders-api` unless the AS contract explicitly enforces that binding.

### 13.5. Accepting substrings or wildcards

Wrong example:

~~~java
if (audience.contains("orders")) {
    allow();
}
~~~

`orders-admin`, `orders-staging`, or `not-orders` could match accidentally. Use exact identifier matching per contract; aliases must be declared explicitly and have a migration date.

### 13.6. Trusting active while ignoring scope

Right audience only lets the token reach the resource; it does not grant every action. `orders:read` does not allow update/delete/refund. Map scopes accurately and enforce per endpoint/action.

### 13.7. Accepting missing audience for backward compatibility

If legacy tokens lack `aud`, do not silently allow everything. Migration options:

- Separate issuers/endpoints/policies for legacy tokens with clear boundaries and sunset dates.
- Re-issue tokens with audiences.
- Use proven resource-specific AS validation bindings.
- Reject legacy tokens on high-risk resources.

Do not leave open-ended fallbacks or default audiences.

### 13.8. Overly broad multi-audience

A token for Orders, Payments, Admin, and Profile expands the blast radius. If a Client needs multiple resources, request multiple tokens or use token exchange per delegation policy. Multi-audience requires architectural justification and threat review.

### 13.9. Forwarding wrong-audience tokens between microservices

Orders receives a token `aud=orders-api` and forwards it to Payments. Payments must not accept the token just because the caller is an internal service. Use token exchange or dedicated workload credentials; authenticate hops and authorize downstream resources.

### 13.10. Caches not binding audience

An active cache entry for Payments cannot be reused for Orders. Cache keys need resource context; policy changes must invalidate/version caches. Do not cache solely by subject, client, or token prefix.

### 13.11. Audience alias drift

A service might use `orders-api`, an old hostname, and a new URI in parallel. Aliases must not be added ad-hoc; the catalog must have owners, canonical identifiers, migration windows, and deprecation dates. Do not let exact-match degrade into fuzzy-match.

### 13.12. Not checking token class

An opaque token can be an access token, refresh token, or another token type per AS profile. Do not treat every active introspected token as an access token for the API. The RS needs token-type policy, audience, issuer, expiry, and scope checks.

## 14. Error semantics and fail-closed behavior

### 14.1. Outcome classification

| Scenario | Meaning | RS behavior |
|---|---|---|
| HTTP 200, `active:false` | AS confirms token inactive per profile. | Reject token. |
| HTTP 200, `active:true`, wrong `aud` | Token active but intended for another resource. | Reject token. |
| HTTP 200, `active:true`, missing required `aud` | Insufficient metadata to verify resource. | Reject/contract error. |
| HTTP 200, correct `aud`, insufficient scope | Authentication/resource binding passed; permission missing. | Deny action. |
| HTTP 401/403 from introspection endpoint | Wrong RS caller auth/authorization. | Dependency/config alert; do not mark user token inactive. |
| HTTP 429 | AS rate limit. | Bounded backoff; fail closed without fresh proof. |
| HTTP 5xx/timeout/TLS/DNS error | AS/dependency unverifiable. | Fail closed; technical error. |
| Malformed JSON/type | AS contract or protocol error. | Reject; alert. |

### 14.2. Do not turn dependency failures into inactive

An AS timeout does not prove a token is inactive; it only means the RS cannot verify current state. Do not negative-cache timeouts or 5xx as `active:false`. The RS must still fail closed on cache miss/expired, yet error classification should reflect dependency failure so on-call can distinguish it.

### 14.3. Do not fail open when audience is missing

If a response lacks `aud`, the RS must not assign a default audience or assume the request Host. If the API cannot verify resource binding, do not create a principal for protected routes. It may return authentication failure/5xx per API contract; never return success.

### 14.4. 401 or 403?

- Token inactive, malformed, expired, wrong issuer/audience, or unacceptable for the resource: typically 401 `invalid_token`.
- Token validly verified for the resource but lacking required scope/permission: 403 `insufficient_scope` or authorization denial per API policy.
- AS dependency unavailable: response mapping depends on gateway/API contract; do not mislabel as verified inactive. Still grant no permissions.

### 14.5. Error responses must not leak internal audiences

Do not return lists of valid audiences, token metadata, or AS topology to callers. Clients only need to know the credential was rejected or permissions are insufficient. Technical details are logged using bounded reason codes and safe correlation IDs.

## 15. Observability for audience policy

### 15.1. Suggested metrics

| Metric | Type | Dimensions |
|---|---|---|
| `oauth_introspection_total` | Counter | AS cluster, RS, outcome. |
| `oauth_introspection_duration_seconds` | Histogram | AS cluster, RS. |
| `oauth_audience_validation_total` | Counter | RS, result=match/mismatch/missing/malformed. |
| `oauth_scope_authorization_total` | Counter | RS, action class, allow/deny. |
| `oauth_token_cache_total` | Counter | RS, hit/miss/expired/invalidation. |
| `oauth_revocation_detection_seconds` | Histogram | RS/region, synthetic test. |
| `oauth_introspection_errors_total` | Counter | timeout/caller_auth/429/5xx/malformed. |

Metric names are illustrative conventions, not OAuth standards.

### 15.2. Do not use dynamic audience as a label if cardinality is uncontrolled

If the audience catalog is bounded, an approved bounded resource identifier or service name can be used. Do not use raw tokens, subjects, arbitrary tenant IDs, full URLs, request hosts, or raw exception messages as labels. With many tenants, aggregate by bounded tenant tier or service cohort.

### 15.3. Audience mismatch rate

Example PromQL:

~~~promql
sum by (resource_server) (
  rate(oauth_audience_validation_total{result="mismatch"}[5m])
)
/
clamp_min(
  sum by (resource_server) (
    rate(oauth_audience_validation_total[5m])
  ),
  0.000001
)
~~~

This query is valid only if the counter records one final outcome per audience validation attempt and label cardinality is controlled. Rising mismatches could indicate Client config drift, audience alias changes, cross-resource probing, or an AS issuance bug; correlate with deployment/issuer policy.

### 15.4. Do not treat zero mismatches as sufficient

Zero mismatches might mean traffic has not arrived, the validator is not running, metric scraping is broken, or requests are rejected before the audience check. Monitor validation counts, telemetry freshness, synthetic tests, and per-resource canary tokens.

### 15.5. Critical alerts

- Sudden spike in missing/malformed audiences.
- Wrong-audience acceptance test failure.
- Introspection caller 401/403.
- AS latency/timeout/429/5xx exceeding budget.
- Cache stale age exceeding revoke/resource policy.
- Cross-region audience config drift.
- Token issued with a resource outside the registry.
- Unknown audience appearing.
- Audience mismatch spike by Client cohort.
- Raw token/introspection body appearing in logs/traces.

### 15.6. Safe logging

Log `resource_server`, approved expected audience identifier, bounded reason, issuer alias, AS status class, and correlation ID. Never log raw access tokens, introspection request bodies, full responses, fixed token fingerprints, or unnecessary PII.

## 16. Testing audience end-to-end

### 16.1. Test layers

| Layer | Coverage |
|---|---|
| AS issuance | Resource request authorization, granted audience, scope restriction. |
| Introspection contract | `active`, `aud` type/value, issuer, scope, exp, token class. |
| RS validator | Exact match, missing/malformed/multi-audience behavior. |
| Authorization | Scope/action, tenant, object ownership. |
| Cache | Resource isolation, hard TTL, invalidation, config version. |
| Gateway/microservices | Forwarding, token exchange, wrong downstream audience. |
| Resilience | AS outage, caller auth, replica lag, malformed response. |
| Security | Replay, confused deputy, wildcards, aliases, cross-environment. |

### 16.2. AS issuance tests

- Client permitted to request Orders resource.
- Client not permitted to request Payments resource.
- Client requests unknown resource.
- Requested scope exceeds allowed scopes.
- AS reduces scopes per policy.
- AS issues token with expected audience.
- Client sends another resource via header/query.
- Grant/consent revoked before token issuance.
- Client disabled or tenant disabled.
- Refresh/reacquire preserves correct resource binding.
- Token exchange does not exceed original delegation.
- Staging token cannot be granted a production audience.

### 16.3. Introspection tests

- `active:true` and right audience.
- `active:true` but wrong audience.
- `active:false`.
- Missing `aud`.
- `aud` string.
- `aud` array containing expected audience.
- `aud` array missing expected audience.
- `aud` array empty/null/mixed types.
- `exp` expired/near expiry.
- Wrong issuer or unexpected token type.
- Caller 401/403, timeout, 429, 5xx.
- Malformed JSON or wrong field type.

### 16.4. RS authorization tests

- Right audience + right scope + right tenant: allow if object policy passes.
- Right audience + missing scope: deny.
- Wrong audience + matching scope name: reject.
- Right audience + tenant mismatch: deny.
- Right audience + object owner mismatch: deny.
- Multi-audience: each RS accepts only per explicit policy.
- Missing audience creates no default principal.
- AS unavailable + cache miss: fail closed.
- Active cache hit on Payments does not authorize Orders.
- Changing audience config invalidates/versions cache.

### 16.5. Token exchange tests

- Subject token has right issuer/audience.
- Actor/client is authorized to exchange.
- Requested audience is within allowed delegation.
- Requested scope does not exceed original grant/policy.
- Exchanged token audience matches downstream RS.
- Replay of subject token or exchanged token per policy.
- Unauthorized token exchange caller.
- Malformed/timed-out token exchange response.
- Downstream RS rejects original token.
- Audit logs no raw tokens.

### 16.6. Multi-region tests

- Same logical resource has stable audience across regions if that is the policy.
- Region-specific resource boundaries have distinct audiences if needed.
- Config drift creates no unintended acceptance.
- Replica lag does not return stale active/audience metadata.
- Cache keys do not cross regions/resources.
- Failover preserves issuer/audience trust policy.
- DR restore does not allow wrong-audience tokens to be accepted.
- Synthetic probes test all RS instances/regions.

## 17. Runbook for handling audience incidents

### 17.1. Symptom classification

| Symptom | Possible cause | First check |
|---|---|---|
| AS returns active:true yet RS returns 401 | Wrong/missing audience, issuer mismatch, expiry. | Introspection metadata contract and expected audience config. |
| Client calls Orders but token has Payments audience | Wrong resource request or AS issuance policy. | Token request/resource indicator, Client registration. |
| All APIs accept the same audience | Shared/wildcard audience policy too broad. | Resource registry and RS validators. |
| Only one region rejects tokens | Audience config drift or differing AS profile/cache. | Config revision, issuer/AS region, cache namespace. |
| New tokens get wrong audience | AS issuance mapping or stale registration. | AS policy decision/audit and token record. |
| Old tokens lack aud after deployment | Legacy token profile. | Token age, issuer/version, and compatibility policy. |
| Audience matches yet API returns 403 | Scope/tenant/object policy. | Granted scope, route authority, domain authorization. |
| Payments token accepted at Orders | Audience validation bypass/cache bleed. | RS filter chain, cache key, gateway forwarding. |
| aud has object/number type | AS metadata contract/schema error. | Response parser and AS version. |
| Mismatches spike after hostname change | Audience canonicalization/alias drift. | Resource catalog and deployment config. |
| Token exchange returns wrong audience | AS delegation/exchange policy. | Subject token, requested audience, actor/client. |
| Gateway forwards token downstream | Pass-through design lacks audience binding. | Route target, token aud, exchange policy. |
| Cache hit on wrong resource | Cache key lacks resource context. | Cache key dimensions and policy version. |
| Staging token accepted in production | Reused environment audience. | Issuer/resource identifiers and production validator. |
| Introspection only returns active | Metadata profile lacks aud. | AS contract and resource-specific binding. |

### 17.2. 15-step investigation procedure

1. **Identify Resource Server:** route, service, region, expected audience, and policy version.
2. **Identify token source:** issuer, Client registration, grant type, and token acquisition path.
3. **Do not copy raw tokens:** use restricted introspection tooling or synthetic test tokens.
4. **Check introspection caller:** authenticated RS identity and right AS endpoint.
5. **Check active state:** distinguish active:false from caller auth/timeout/5xx.
6. **Check audience metadata:** presence, type, canonical value, and multi-audience behavior.
7. **Check issuer/profile:** AS deployment, metadata version, trusted issuer/realm.
8. **Check resource indicator:** which resource Client sent, which resource AS policy authorized.
9. **Check scope separately:** audience pass does not mean scope pass.
10. **Check tenant/domain policy:** request context and object ownership.
11. **Check cache:** resource-bound key, TTL, exp, invalidation, config version.
12. **Check gateway forwarding:** whether token was sent to a different downstream resource.
13. **Run canary:** right audience, wrong audience, missing aud, malformed aud.
14. **Remediate:** fix AS issuance mapping/RS expected audience/cache/gateway; do not loosen to wildcard to reduce 401s.
15. **Post-incident:** identify affected requests/resources, revoke tokens if needed, update tests/catalog/runbook.

### 17.3. When AS issues tokens with wrong audience

- Freeze affected Client/resource cohort.
- Check registration, resource indicator, and AS authorization policy revision.
- Identify scope of issued tokens and Resource Servers that might accept them.
- Revoke impacted tokens/grants if needed by risk.
- Fix AS mapping and verify with a fresh token.
- Keep RS exact audience validation; do not turn off validation to reduce errors.
- Check old cache entries and invalidate when policy changes.
- Measure propagation across all AS/RS regions.
- Inspect audit logs and do not log raw tokens.
- Resume only when canary proves right audience passes and wrong audience is rejected.

### 17.4. When RS accepts wrong audience

This is a security incident if a token is accepted at an ungranted resource:

1. Stop affected route/traffic path or apply a safe deny policy.
2. Identify accepted token audiences and APIs.
3. Check whether validator/filter chain was bypassed.
4. Check whether cache key lacked resource context.
5. Check gateway forwarding or wildcard audience aliases.
6. Revoke affected tokens if needed.
7. Verify all RSs/regions reject.
8. Inspect resource access audits to identify data/actions.
9. Fix and add regression test before reopening traffic.
10. Record incident scope and residual risk.

### 17.5. When audience is missing in introspection response

- Check AS profile/version and caller visibility.
- Verify whether the response was redacted per introspection caller permissions.
- Check whether the RS is calling the right issuer/endpoint.
- Do not infer audience from request Host/Client ID.
- Establish an AS–RS contract with aud or resource-specific validation binding.
- Keep fail closed while lacking evidence.
- Test that active:true with missing aud must reject.

### 17.6. When cache reuses wrong audience

- Check cache key: issuer + token identity + resource context + policy version.
- Check whether L1/L2 cache promotion preserves the original freshness deadline.
- Check invalidation when audience config/resource catalog changes.
- Check that in-flight introspection responses do not overwrite newer generations.
- Invalidate affected namespaces.
- Run cross-resource canary with the same synthetic token.
- Verify Orders rejects Payments tokens and vice versa.

## 18. Case studies

### 18.1. Case study A — active Payments token accepted by Orders

**Context:** A platform has Orders and Payments sharing an AS. Orders RS checks only `active:true` and scope prefix, without checking audience. A Client holds a token `aud=payments-api`, `scope=payments:read`.

**Incident:** The Client sends the token to Orders. The AS returns active:true; Orders lets the request through because the validator does not check the resource recipient.

**Root cause:**

- Active state was mistaken for complete authorization.
- No expected audience in Orders config.
- Tests only checked valid/inactive tokens, missing wrong-audience negative tests.
- Gateway and RS both assumed internal tokens could be used cross-service.

**Remediation:**

1. Add a mandatory audience contract in the AS introspection profile.
2. Configure Orders' canonical expected audience.
3. Wrap the introspector to reject missing/wrong audiences.
4. Keep scope/action and object authorization separate.
5. Revoke mis-issued tokens if needed.
6. Check audits and cross-resource requests.
7. Add regression tests sending the same token to Orders/Payments.

**Lesson:** active:true is token status; audience determines intended resource. The two checks do not replace each other.

### 18.2. Case study B — multi-audience token creates overly wide blast radius

**Context:** A mobile Client calls Orders and Profile. The team issues one token with both audiences to cut token requests. Later, Profile API discovers its scope mapping grants permission to read sensitive data.

**Incident:** The token is exposed from a less-protected integration and still works at Profile because Profile is in the audience list. Overly broad scope/profile policy makes the impact larger than expected.

**Root cause:**

- Multi-audience was chosen for convenience without a threat model.
- The two APIs had different data classifications/owners.
- Token lifetime and scopes were granted as the union of resources.
- Cache and revocation were managed jointly.

**Remediation:**

- Split tokens by resource.
- Use token exchange/delegation if the backend truly needs to call the second resource.
- Restrict scope/lifetime per resource.
- Revoke the affected token family.
- Test multi-audience only where explicitly approved.

**Lesson:** Multi-audience widens the trust boundary; it is not a free transport optimization.

### 18.3. Case study C — URI audience breaks on hostname change

**Context:** An API migrates from `https://api-old.example.test/orders` to `https://api.example.test/orders`. The AS keeps issuing the old audience; RS config switches to the new URI.

**Incident:** New tokens are rejected even though the logical resource is unchanged. Another team adds substring matching for “compatibility”, accidentally accepting `orders-admin`.

**Root cause:**

- No canonical resource identifier catalog.
- Deployment hostname confused with logical resource identity.
- No alias migration window.
- Exact-match replaced by fuzzy matching.

**Remediation:**

1. Pick a stable canonical audience, independent of instance/region.
2. If aliases are needed, declare an exact alias set with owner/expiry.
3. Issue new tokens with the canonical value.
4. Have RS support aliases during a controlled transition window.
5. Do not use substring/prefix matching.
6. Remove aliases once old tokens expire/are revoked.

**Lesson:** Audience is a security identifier requiring governance; hostname changes require a migration plan.

### 18.4. Case study D — Orders forwards token to Payments

**Context:** Orders receives user token `aud=orders-api` and calls Payments by copying the Authorization header. Payments previously checked only issuer/signature or active status.

**Incident:** Payments accepts a token not issued for it. When Payments adds audience validation, the Orders workflow starts failing.

**Remediation:**

- Use token exchange per RFC 8693 if supported by AS and permitted by delegation policy.
- Or use Orders' workload identity with dedicated service-to-service scopes.
- Payments validates `payments-api` audience, scopes, and actor/subject context.
- Do not forward raw user tokens outside their audience.

**Lesson:** A token valid at one hop is not automatically valid at a downstream hop.

### 18.5. Case study E — Cache key by subject causes cross-resource bleed

**Context:** Introspection cache was keyed by `sub` to avoid storing raw tokens. The same user holds one Orders token and one Payments token.

**Incident:** Payments' active/authorities cache entry was reused for Orders; expected audience was not in the cache context.

**Remediation:**

- Key cache on safe token identity and issuer/resource/policy context.
- Never key solely by subject/client.
- Enforce hard TTL capped by exp/revoke freshness.
- Invalidate cache when audience config changes.
- Add regression test with same subject, two tokens, two resources.

**Lesson:** Subject identity is neither token identity nor audience binding.

## 19. Audience test matrix

**Conventions:** Use an AS/RS test environment, synthetic opaque tokens, and test identities. Never put raw bearer tokens into logs or test artifacts. By default, tokens with missing/wrong audience must be rejected; multi-audience passes only when policy explicitly states so.

### 19.1. Resource catalog and AS issuance

| ID | Scenario | Expected outcome |
|---|---|---|
| **AU001** | Client allowed to request Orders resource. | AS issues token bound to the right Orders audience. |
| **AU002** | Client not allowed to request Payments resource. | AS rejects. |
| **AU003** | Client requests unknown resource indicator. | AS rejects per policy. |
| **AU004** | Client sends resource via query/header outside contract. | Not used as trusted issuance policy. |
| **AU005** | Resource indicator valid but scope exceeds permissions. | AS reduces scope or denies. |
| **AU006** | Client requests scope not belonging to resource. | AS denies or omits that scope. |
| **AU007** | Grant/consent does not cover resource. | AS denies token. |
| **AU008** | Client disabled. | AS issues no token. |
| **AU009** | Tenant disabled before issuance. | AS applies tenant policy, grants no stale access. |
| **AU010** | AS issues opaque token. | Store records exact issuer/resource/scope/expiry. |
| **AU011** | Token response does not contain aud. | Client does not infer audience; RS contract still has authoritative source. |
| **AU012** | AS node has stale policy revision. | Config drift detected, rollout halted. |
| **AU013** | Staging Client requests production resource. | AS denies. |
| **AU014** | Client Credentials requests user-only resource. | AS policy denies or requires proper grant. |
| **AU015** | Authorization Code Client requests resource outside consent. | AS denies/requires consent per policy. |
| **AU016** | Refresh token used after resource policy change. | AS re-evaluates resource/scope policy. |
| **AU017** | AS issues token with wrong audience due to mapping bug. | Canary/test catches before production. |
| **AU018** | Resource alias past sunset. | AS stops issuing tokens for old alias. |
| **AU019** | Canonical URI differs in trailing slash. | Contract specifies clearly; no fuzzy match. |
| **AU020** | Resource registry lacks owner. | Governance no-go. |

### 19.2. Introspection metadata and audience parsing

| ID | Scenario | Expected outcome |
|---|---|---|
| **AU021** | active true, right audience string. | RS accepts authentication. |
| **AU022** | active true, audience array contains expected value. | RS accepts if multi-aud profile permits. |
| **AU023** | active true, wrong audience. | RS rejects. |
| **AU024** | active false, correct audience. | RS rejects. |
| **AU025** | Missing aud when required. | RS rejects/contract error. |
| **AU026** | aud null. | RS rejects. |
| **AU027** | aud empty string. | RS rejects. |
| **AU028** | aud empty array. | RS rejects. |
| **AU029** | aud number. | RS rejects malformed metadata. |
| **AU030** | aud object. | RS rejects malformed metadata. |
| **AU031** | aud array has non-string element. | RS rejects malformed metadata. |
| **AU032** | aud array has duplicate values. | Handle deterministically; no broader access. |
| **AU033** | aud contains expected and unrelated resource. | Accept only if explicit multi-aud policy permits. |
| **AU034** | aud URI case differs in path. | Exact contract behavior; no implicit normalization. |
| **AU035** | aud uses HTTP instead of HTTPS. | Reject if canonical resource is HTTPS. |
| **AU036** | aud uses staging host. | Production RS rejects. |
| **AU037** | aud is prefix of expected audience. | Reject. |
| **AU038** | aud is suffix/substring match. | Reject. |
| **AU039** | introspection response issuer unexpected. | Reject/contract error. |
| **AU040** | token type is refresh token. | RS does not accept as access token. |

### 19.3. RS authorization, scope, and tenant

| ID | Scenario | Expected outcome |
|---|---|---|
| **AU041** | Correct aud + orders:read + GET. | Allow if domain policy passes. |
| **AU042** | Correct aud + orders:read + POST. | Deny if orders:write is required. |
| **AU043** | Wrong aud + orders:read. | Reject due to wrong audience. |
| **AU044** | Correct aud + payments:read. | Creates no Orders authority. |
| **AU045** | Correct aud + no scope. | Deny per scope contract. |
| **AU046** | Correct aud + tenant mismatch. | Deny. |
| **AU047** | Correct aud + object owner mismatch. | Domain deny. |
| **AU048** | Correct aud + disabled user. | AS/RS policy denies per state contract. |
| **AU049** | Correct aud + invalid DPoP proof. | Reject. |
| **AU050** | Correct aud + wrong mTLS certificate binding. | Reject. |
| **AU051** | Token active but expired exp. | Reject. |
| **AU052** | Token exp boundary exactly now. | Deterministic clock policy; no extension. |
| **AU053** | Unknown scope. | Does not map to authority by default. |
| **AU054** | Scope string duplicated. | Normalize/reject per contract, no privilege escalation. |
| **AU055** | Case-changed scope. | Exact policy; no implicit privilege. |
| **AU056** | Tenant ID chosen by caller header. | Does not override trusted tenant context. |
| **AU057** | Right audience but resource record belongs to another tenant. | Deny/no side effects. |
| **AU058** | User subject token used at workload-only endpoint. | Deny if client/subject class not permitted. |
| **AU059** | Client Credentials token used at user-only route. | Deny per subject/client policy. |
| **AU060** | Missing required authorization metadata. | Fail closed. |

### 19.4. Multi-audience, gateway, and token exchange

| ID | Scenario | Expected outcome |
|---|---|---|
| **AU061** | Single-audience Orders token to Orders. | Accept if all policies pass. |
| **AU062** | Single-audience Orders token to Payments. | Reject. |
| **AU063** | Multi-audience token to Orders. | Accept only if Orders is in approved audience list. |
| **AU064** | Multi-audience token to resource not in list. | Reject. |
| **AU065** | Multi-audience token has broad scopes. | Security review/no-go if privilege union is too broad. |
| **AU066** | Orders forwards original token to Payments. | Payments rejects wrong audience. |
| **AU067** | Orders token-exchanges to Payments. | AS issues new token per delegation policy. |
| **AU068** | Token exchange requests audience outside allowed set. | AS denies. |
| **AU069** | Token exchange requests scope exceeding subject grant. | AS denies/reduces scope. |
| **AU070** | Actor/client not authorized to exchange. | AS denies. |
| **AU071** | Exchanged token wrong audience. | Payments rejects. |
| **AU072** | Exchanged token wrong subject/actor metadata. | RS rejects/authorization denies. |
| **AU073** | Gateway token audience is only gateway. | Do not forward as downstream credential. |
| **AU074** | Gateway pass-through token has right downstream audience. | Downstream validates itself. |
| **AU075** | Gateway route mapping taken from untrusted header. | Security test FAILS. |
| **AU076** | Service workload identity calls downstream. | Correct audience/scope/service identity. |
| **AU077** | Token exchange unavailable. | Do not fall back to forwarding wrong-audience token. |
| **AU078** | Original token revoked after exchange. | Propagation/derived token semantics tested per AS policy. |
| **AU079** | Multi-region token exchange. | Consistent issuer/audience/delegation. |
| **AU080** | Cross-environment exchanged token. | Reject. |

### 19.5. Cache, observability, and resilience

| ID | Scenario | Expected outcome |
|---|---|---|
| **AU081** | Cache key has issuer/token/resource context. | No cross-resource reuse. |
| **AU082** | Cache key solely by subject. | Security test FAILS. |
| **AU083** | Same token queried by Orders and Payments. | Two resource contexts do not bleed. |
| **AU084** | Cache hit after audience config version change. | Old entry invalidated/rejected. |
| **AU085** | Cache TTL exceeds exp. | Test FAILS; hard cap. |
| **AU086** | Sliding TTL extends active state. | Test FAILS. |
| **AU087** | AS revoke event reaches cache. | Invalidation matches generation. |
| **AU088** | In-flight active response arrives after revoke. | Does not repopulate stale entry. |
| **AU089** | AS timeout + cache miss. | Fail closed; technical error. |
| **AU090** | AS caller 401. | Integration alert, do not treat token as inactive. |
| **AU091** | AS 429/5xx. | Bounded retry; no fail-open. |
| **AU092** | AS replica stale. | Consistency policy/lag bound enforced. |
| **AU093** | Region failover. | Correct audience config/cache namespace. |
| **AU094** | DR restore. | Wrong-audience/revoked tokens still rejected. |
| **AU095** | Audience mismatch spike. | Proper metric/alert; no token labels. |
| **AU096** | Metric no samples. | Telemetry gap alert, do not treat zero mismatch as pass. |
| **AU097** | Raw token/introspection body in logs. | Security test FAILS. |
| **AU098** | AS returns active only, no aud. | RS fails closed unless alternative resource binding is enforced. |
| **AU099** | Resource catalog alias sunset. | Old alias rejected past deadline. |
| **AU100** | Synthetic cross-resource canary. | Every RS accepts only right audience; evidence stored safely. |

### 19.6. Acceptance criteria

- All Resource Servers have managed expected audiences.
- AS only grants resources that the Client/grant is permitted to request.
- Introspection responses carry sufficient metadata/binding to verify intended resources.
- Wrong/missing/malformed audiences are never accepted.
- Scope, tenant, and object authorizations are checked independently.
- Multi-audience and token exchange have explicit policies.
- Cache keys/resource contexts and hard TTLs create no privilege bleed.
- Gateways/microservices do not forward wrong-audience tokens.
- Tests cover AS outages, replica lag, cache invalidation, and config drift.
- Metrics/logs contain no raw tokens or sensitive introspection payloads.

## 20. Audience design checklist

### 20.1. Resource catalog

- [ ] Every logical Resource Server has a canonical audience identifier.
- [ ] Audience has owner, description, environment, and security boundary.
- [ ] Audience does not depend on pod IP/ephemeral hostname.
- [ ] Staging and production have separate resource identifiers.
- [ ] Aliases are managed with migration windows and sunsets.
- [ ] No wildcard/shared audiences without threat review.
- [ ] Client registrations and grants are mapped to allowed resources.

### 20.2. AS issuance and introspection

- [ ] AS authenticates Client/grant before accepting resource indicators.
- [ ] Requested resource is in the registry/allowlist.
- [ ] Scope is intersected with client/grant/resource policy.
- [ ] AS binds token state to resource audience.
- [ ] Introspection contract defines aud presence/type/semantics.
- [ ] AS returns metadata only to authorized introspection callers.
- [ ] Caller authentication and TLS are protected.
- [ ] Refresh/reissue/token exchange preserves accurate resource binding.
- [ ] AS config revisions are consistent across nodes/regions.
- [ ] Unknown resources are not issued tokens by default.

### 20.3. Resource Server validation

- [ ] Expected audience comes from trusted configuration.
- [ ] RS checks active Boolean and audience independently.
- [ ] aud string/array is strictly parsed per profile.
- [ ] Exact match; no substring, suffix, prefix, or wildcard.
- [ ] Missing/malformed audience fails closed.
- [ ] Issuer/trust context and token type are correct.
- [ ] Expiry/clock skew are checked.
- [ ] Scope is checked per endpoint/action.
- [ ] Tenant/object/sender binding are checked separately.
- [ ] Error semantics distinguish invalid token, insufficient scope, and dependency failure.

### 20.4. Token architecture

- [ ] Single-audience is default when resources have distinct trust boundaries.
- [ ] Multi-audience has justification and clear scope semantics.
- [ ] Tokens are not forwarded to wrong-audience resources.
- [ ] Token exchange/delegation policy does not exceed original grant.
- [ ] Gateway pass-through/terminate/exchange behavior is documented.
- [ ] Workload identity is distinct from user delegation.
- [ ] mTLS/DPoP binding remains enforced when used.
- [ ] Audience is not confused with tenant or Client ID.

### 20.5. Cache, operations, and evidence

- [ ] Cache key binds issuer + token identity + resource/policy context.
- [ ] No caching by subject/client only.
- [ ] Hard TTL does not exceed exp/revoke freshness deadline.
- [ ] Cache invalidation has versioning/fencing and multi-region tests.
- [ ] AS outage/cache miss fails closed.
- [ ] Audience mismatch/missing/malformed metrics have dashboards/alerts.
- [ ] No logging of raw tokens/introspection bodies.
- [ ] Synthetic cross-resource probes run for all RSs.
- [ ] Load/latency/revoke/DR tests have evidence.
- [ ] Architecture Decision Record documents alternatives and residual risks.

## 21. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “Opaque tokens have no audience because they have no readable claims.” | Audience can be server-side metadata returned via introspection or binding in the AS profile. |
| “active:true means every API can use it.” | Active is only token status; the RS must check its own audience. |
| “Audience is the Client ID.” | Client is the requesting party; audience is the intended resource. |
| “Audience is the introspection URL.” | Introspection URL is the AS endpoint; audience is the resource receiving the token. |
| “Scope orders:read is enough to call Orders.” | Audience orders-api must still be verified. |
| “Right audience grants every action.” | Scope and domain authorization remain mandatory. |
| “AS always returns aud in every RFC 7662 response.” | Metadata beyond active depends on AS/profile; contracts must specify. |
| “If Client sends resource, AS must grant it.” | AS must authorize the resource per Client/grant/consent/policy. |
| “Just use Host header as expected audience.” | Host/request routing is not a trusted source by default. |
| “Can lowercase/strip slashes to match URIs.” | Canonicalization must follow contract, not arbitrary identity-changing edits. |
| “Substring contains orders is enough.” | Can accept other resources; use exact matching. |
| “Wildcard internal-platform is more convenient.” | Expands blast radius and weakens resource isolation. |
| “One token with multiple audiences is always better to cut token requests.” | Multi-audience widens the trust boundary; requires review. |
| “Orders token can be forwarded to Payments internally.” | Payments must reject if audience is not intended for Payments. |
| “Gateway audience automatically includes all downstreams.” | Gateway and downstreams are different resources unless policy explicitly defines otherwise. |
| “Token exchange just swaps token strings.” | AS must authorize delegation, actor, audience, and scope. |
| “Token exchange can issue broader scopes than original token.” | Must not exceed grant/delegation policy. |
| “mTLS connection makes a wrong audience valid.” | mTLS authenticates the hop; audience must still match. |
| “Caching by subject avoids storing tokens.” | One subject has many different tokens; cache can privilege bleed. |
| “Cache key only needs token hash.” | Needs issuer/resource/policy context and safe token identity. |
| “Cache hits do not need audience checks.” | Cached metadata must be bound to resource and policy version. |
| “AS timeout means active:false.” | Timeout is a technical failure, not proof the token is inactive. |
| “Missing aud can default to the current API.” | Missing required audience must fail closed unless an alternative binding is enforced. |
| “Every active token is an access token.” | Must check token type/profile; refresh tokens must not be used as access tokens. |
| “One audience per tenant is always best.” | Can cause cardinality/config explosion; tenant is usually a separate authorization context. |
| “Tenant header proves token tenant.” | Header is only request context; must verify via trusted identity/policy. |
| “Right audience is enough for multi-tenant.” | Still requires tenant/object-level authorization. |
| “Aliases can be kept forever.” | Aliases must have owners, sunsets, and deprecation. |
| “Changing hostname does not affect audience.” | If URI audience embeds hostname, a migration/alias plan is needed. |
| “Zero audience mismatches proves policy works.” | Validator/telemetry might not be running; synthetic tests and freshness checks are required. |
| “One region passing means the whole system passes.” | All regions, caches, AS nodes, and config revisions must be checked. |
| “Introspection caller auth binds audience automatically.” | Only when the AS profile enforces explicit caller/resource binding. |
| “Scope prefix can replace audience.” | Scope does not identify intended resource. |
| “Audience can be patched at the gateway.” | Do not mutate token metadata; use AS token exchange or proper issuance. |
| “AS active responses can be logged for debugging.” | Responses can contain PII/permissions; log bounded metadata. |
| “RS can accept missing aud for legacy indefinitely.” | Legacy policy needs boundaries, owners, and sunsets; high-risk routes fail closed. |

## 22. Self-check questions and practice exercises

### 22.1. Conceptual questions

1. What question does audience in an access token answer?
2. How does audience differ from issuer, subject, and Client ID?
3. How does audience differ from scope?
4. Why do opaque tokens still need audience?
5. Why is active:true not enough to authorize a request?
6. Which field does RFC 7662 mandate as core in an introspection response?
7. Why not assume every AS returns aud?
8. What is Resource Indicator in RFC 8707 used for?
9. Does a Client sending resource mean the AS must issue a token for that resource?
10. How should Resource URIs and audience identifiers be canonicalized?

### 22.2. AS–RS design questions

11. What information does a resource catalog require?
12. Why do staging and production need separate audiences?
13. When to use an audience URI, URN, or stable logical identifier?
14. Why not use pod IP as audience?
15. Which policies must the AS check before binding a token to an audience?
16. If an introspection response only returns active, what can the RS do to prove resource binding?
17. When can a resource-specific introspection endpoint/caller serve as an alternative binding?
18. Why does introspection caller identity not automatically prove token audience?
19. If aud is a string, how does the RS verify it?
20. If aud is an array, how does the RS handle multi-audience?

### 22.3. Authorization and architecture questions

21. Why does a valid audience still require scope?
22. Why can a valid scope still not fix a wrong audience?
23. How do audience and tenant differ?
24. Why is object-level authorization still needed after audience/scope?
25. When is a single-audience token appropriate?
26. How can multi-audience tokens expand the blast radius?
27. When is token exchange more appropriate than forwarding a token?
28. How must token exchange verify subject, actor, audience, and scope?
29. How does gateway pass-through differ from gateway terminate/exchange?
30. Why does mTLS not replace audience validation?

### 22.4. Implementation and operations questions

31. From which source must expected audience be obtained?
32. Why not use substring/prefix matching?
33. How can Spring Security OpaqueTokenIntrospector be decorated to validate audience?
34. If introspection lacks audience, how should the RS handle it?
35. Why can cache keys by subject cause privilege bleed?
36. By which deadlines must cache TTL be bounded?
37. Why not cache timeouts as active:false?
38. On AS outage and cache miss, what must the RS do?
39. Which metrics help detect audience mismatches or config drift?
40. When a token is accepted at the wrong resource, which steps must the runbook include?

### 22.5. Practice exercise A — design an audience catalog

A platform has Orders, Payments, Inventory, and Profile APIs, each with staging/production. Design canonical audience identifiers, owners, environments, scope namespaces, allowed Client registrations, introspection profiles, and sunset policies for aliases. Explain why a single internal-platform audience should not be used.

### 22.6. Practice exercise B — evaluate an introspection response

Given the synthetic response:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:read",
  "client_id": "mobile-shop",
  "exp": 1893492600
}
~~~

Determine the outcomes for requests to Orders API, Payments API, and Payments API with a refund action. Distinguish audience validation, scope authorization, and domain permission.

### 22.7. Practice exercise C — multi-audience vs. token exchange

A BFF calls Orders and then needs to query Payments to display payment status. Compare multi-audience tokens with token exchange per RFC 8693: privilege, actor/subject semantics, AS capacity, token lifetime, caching, and auditing. Propose an option.

### 22.8. Practice exercise D — cross-resource cache

A user holds two opaque tokens: token A for Orders, token B for Payments. The cache is keyed by subject. Construct a test proving authority/audience can bleed; redesign the cache key and hard TTL.

### 22.9. Practice exercise E — handling wrong audience

The AS accidentally issued Payments-audience tokens to an Orders Client. Create a runbook: freeze cohort, identify impacted tokens/RS, revoke if needed, fix resource policy, invalidate caches, check all regions, and add negative tests.

**Takeaway:** **Audience identifies the Resource Server receiving a token.** With opaque access tokens, the RS typically must obtain this metadata from a trusted introspection response or an AS-enforced resource-specific binding. active:true only confirms token status per AS profile; it does not allow every API to use the token. Use stable resource identifiers, exact matching, per-resource scopes, tenant/object checks in the business layer, and resource-context-aware caches. Single-audience is the safer default when APIs have distinct trust boundaries; multi-audience and token exchange require explicit policies, valid delegation, and cross-resource testing.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, grants and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token usage and resource error semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata including audience.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource parameter and resource targeting.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated token exchange, subject and actor semantics.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mutual TLS and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): audience claim semantics in JWT.
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection and principal mapping.
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): bearer token resolution and authentication.
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspector extension point.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny-by-default authorization.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level and function-level authorization risks.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP telemetry attributes and instrumentation.
