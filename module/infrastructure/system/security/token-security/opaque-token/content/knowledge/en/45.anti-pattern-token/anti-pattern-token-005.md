# Skipping Audience Validation

An opaque access token can be active, unexpired, and confirmed valid by the Authorization Server (AS), yet still **not be permitted for use at the current Resource Server (RS)**. If the Orders API only checks whether the introspection result has `active=true` without verifying the token was issued for the Orders API, a token intended for Billing, Inventory, or another service may be mistakenly accepted.

This is the **skipping audience validation** anti-pattern. It creates confused deputy and cross-resource token substitution risks: a credential issued for one resource server is taken to another resource server, where data and permissions may differ. In multi-service systems, this bug is often masked because all services share the same AS, introspection endpoint, or client authentication.

The lesson **"Skipping Audience Validation"** belongs to the **Token Anti-Patterns** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. It explains what audience is, why `active=true` does not substitute for resource binding, how to read introspection metadata, how to design an audience allowlist, handle multi-audience/missing audience, configure Spring Security, control gateways and downstream services, caching/revocation, migration, testing, and remediation runbooks.

**Core principle:** a token may only be used at the resource server to which the AS bound that token, according to a trusted contract between the AS and RS. The RS must verify audience/resource after introspection or rely on an equivalent resource-specific mechanism defined and tested by the AS contract. Without proof of resource binding, you must not assume the token is intended for you.

## 1. What is audience?

### 1.1. Audience identifies the intended token recipient

In an access token, the audience denotes the resource server or group of resource servers for which the token was issued.

~~~text
Orders API:
  https://api.example.com/orders

Billing API:
  https://api.example.com/billing

Inventory API:
  https://api.example.com/inventory
~~~

If a token is intended only for the Orders API, the Billing API should not accept that token merely because the AS says the token is active.

Audience answers: **"Which resource was this credential issued for?"**

Scope answers: **"Which permissions was this credential granted within that resource?"**

These are two different questions and must be checked separately.

### 1.2. Example of tokens with the same scope but different audiences

Suppose two introspection responses:

~~~json
{
  "active": true,
  "scope": "read",
  "aud": "https://api.example.com/orders"
}
~~~

~~~json
{
  "active": true,
  "scope": "read",
  "aud": "https://api.example.com/billing"
}
~~~

Both have a scope named `read`, but the first token is for Orders and the second is for Billing. If the Billing API accepts the Orders token merely because `active=true` and `read` is present, resource isolation has been broken.

Scope names should also be designed with resource context, such as `orders.read` and `billing.read`, yet scope naming does not replace audience validation.

### 1.3. Audience is not identity

Audience does not answer who the user is. Common metadata fields have distinct roles:

| Metadata | Meaning | Must not be confused with |
| --- | --- | --- |
| `sub` | Subject/principal per AS contract | Resource recipient |
| `client_id` | OAuth client that requested/is associated with the token | Audience |
| `iss` | Authorization Server/issuer | Audience |
| `aud` | Intended resource recipient(s) | Role or scope |
| `scope` | Granted OAuth scopes | Audience |
| `azp` | Authorized party in profiles that use it | Audience |
| `exp` | Expiration timestamp | Audience |
| `jti` | Token identifier if present | Raw bearer token |

A client may request tokens for Orders, Billing, or multiple resources per policy. `client_id` does not prove which API a token was issued for.

### 1.4. Audience and tenant are two different dimensions

Audience usually identifies the **resource server/API**. Tenant identifies the **data boundary or organization** inside that resource.

For example, a token intended for the Orders API may still belong only to tenant Alpha. The Orders API must check both audience and tenant/object ACLs. Never use `audience=orders-api` as a substitute for tenant isolation.

## 2. RFC 7662 and the limits of `active`

### 2.1. Introspection returns token status

RFC 7662 defines Token Introspection. A Resource Server sends a token to a protected introspection endpoint and receives JSON metadata. The `active` field is a Boolean indicating whether the AS considers the token currently active.

Illustrative request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
~~~

The response may include:

~~~json
{
  "active": true,
  "sub": "synthetic-user-42",
  "client_id": "orders-web",
  "scope": "orders.read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example",
  "exp": 1893456000
}
~~~

This is an illustrative example; RFC 7662 leaves many metadata fields optional. The AS implementation and AS–RS contract determine which claims are returned and their exact semantics.

### 2.2. `active=true` does not automatically prove the right audience

`active` confirms token status per the AS's decision. An AS may implement resource-aware introspection and return `active=true` only when the token is valid for the calling RS. However, you must not assume every AS does this or every deployment binds `active` to each RS's audience.

Confirm one of two models:

1. **Explicit audience metadata:** the introspection response returns `aud`/resource and the RS checks the expected value.
2. **Resource-specific introspection contract:** the AS authenticates the caller/resource context and guarantees `active` is true only when the token was issued for that resource; contract, configuration, and negative tests prove this.

Without `aud` and without a confirmed resource-specific guarantee, the RS has no proof that the token is intended for it.

### 2.3. RFC 7662 does not require every response to have `aud`

The `aud` field in an introspection response is optional metadata. An RS cannot conclude that every AS will always return `aud`.

If an API needs audience validation, the AS–RS contract must ensure verifiable metadata/resource binding. When `aud` is missing and policy requires it, the RS must reject/fail closed or use another designed and tested resource-specific mechanism. Never treat a missing audience as a wildcard.

### 2.4. Do not confuse HTTP 200 with an active token

Different responses:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": true, "aud": "https://api.example.com/billing"}
~~~

Both are HTTP 200. The first response states the token is inactive. The second states the token is active according to the AS, yet the Orders API must still reject it if the expected audience is Orders.

Introspection HTTP status, `active` state, and resource authorization are three separate layers.

## 3. Anti-pattern: checking only `active=true`

### 3.1. Wrong code

~~~java
// Pseudocode only: the application must also validate audience/resource binding.
OAuth2AuthenticatedPrincipal principal = introspector.introspect(token);

if (Boolean.TRUE.equals(principal.getAttribute("active"))) {
    return authenticate(principal);
}
throw invalidToken();
~~~

The code above skips resource binding. It can accept a token meant for a different API.

An even more dangerous variant:

~~~java
if (introspectionHttpResponse.statusCode().is2xxSuccessful()) {
    allowRequest();
}
~~~

HTTP 2xx is only the outcome of the HTTP call. The RS must still parse the response, require `active` to be Boolean `true`, and validate token/policy conditions.

### 3.2. Why is this bug easily missed?

- Dev/test uses only one AS and one API, so every token has the same audience.
- All services share the same client registration or shared introspection credentials.
- The gateway already validated the token, so downstream RSs assume the gateway always checks audience.
- Test fixtures have only a single `aud` value.
- Spring Security builds a principal and scope authorities, making the team think all claims were validated.
- Dashboards only count active/inactive without categorizing audience mismatches.
- Cache keys omit resource identity, so metadata from one API is reused at another API.
- Migrating from JWT to opaque keeps the authority mapper intact while forgetting to add an audience validator.

### 3.3. Consequences

- A Billing token is accepted at Orders.
- A staging token is accepted in production if issuer/trust configs are not clearly separated.
- A gateway token is used directly at a downstream service outside its intended audience.
- A broad-privileged service becomes a confused deputy for a narrower token.
- An active cache entry from resource A is reused at resource B.
- Overlapping scope names like `read` or `admin` cause cross-service privilege confusion.
- Incidents are hard to investigate because AS logs still show the token as active.

## 4. Threat model: confused deputy and cross-resource substitution

### 4.1. Confused deputy

A client obtains a token intended for the Billing API, then sends that token to the Orders API. The Orders API trusts the AS's `active=true` and executes operations using the Orders API's own authority mapping.

If token metadata is not resource-bound, Orders can become a deputy exercising permissions the client was never granted for Orders.

### 4.2. Cross-resource token substitution

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant B as Billing API
    participant O as Orders API

    C->>AS: Request token for Billing resource
    AS-->>C: Opaque token T, audience=Billing
    C->>O: Authorization: Bearer T
    O->>AS: Introspect T
    AS-->>O: active=true, aud=Billing
    Note over O: Expected audience is Orders
    O-->>C: Reject token for this resource
~~~

If Orders skips the last step and checks only `active`, the request can be wrongly allowed.

### 4.3. Shared Authorization Server does not mean shared audience

One AS can issue tokens for dozens of APIs. All APIs trusting the same issuer only proves the issuing source is within the trust domain. It does not make every token usable at every API.

### 4.4. Shared client ID does not mean shared resource grant

A single client registration may be permitted to request multiple resource-specific tokens. `client_id` identifies the client, not which intended recipient a given token has.

### 4.5. A gateway token is not inherently a downstream token

If a gateway receives a token intended for the gateway, do not blindly forward that token to Orders, Billing, and Inventory. Downstream services need tokens with appropriate audiences, typically issued via token exchange/delegation or an approved delegation architecture.

## 5. Audience, scope, issuer, client, and tenant

### 5.1. Distinguishing five checks

| Check | Purpose | Example |
| --- | --- | --- |
| Issuer | Trust the right AS | `as-primary` |
| Audience | Token is intended for this RS | `orders-api` |
| Scope | Token holds coarse-grained grant | `orders.read` |
| Tenant | Which tenant the principal belongs to | `tenant-alpha` |
| Object ACL | Principal has permission on specific object | `order-17` |

These checks complement one another. Never substitute one check for another.

### 5.2. Scope cannot fix an audience mismatch

A Billing token has scope `billing.read` and audience `Billing`. The Orders API must not accept it merely because a route requires a scope named `read`, or because a mapper produces a generic authority `READ`.

Designing resource-namespaced scope names helps reduce confusion, yet the RS still needs an audience/resource check.

### 5.3. Issuer does not replace audience

Issuer identifies the AS that issued the token. One issuer can issue tokens for many resource servers. A token with the right issuer yet wrong audience must still be rejected.

### 5.4. `client_id` does not replace audience

A client may be `orders-web`, yet the token was issued for Billing in another flow, or a backend client requests tokens for multiple services. Never use `client_id` as an audience fallback.

### 5.5. Tenant does not replace audience

Audience `Orders` does not tell whether a token may access tenant Alpha or Beta. After the audience check, the RS must determine the tenant from the verified principal/context and check object access.

### 5.6. An ID token is not an access token

An OIDC ID token is issued for a client to receive user authentication info per the OIDC contract. Do not use an ID token as a Bearer access token to an API just because its `aud` matches a client ID or its signature is valid. The RS needs an access token issued for its resource.

## 6. Audience in introspection responses

### 6.1. Possible data types

RFC 7662 defines `aud` as optional audience metadata; the value can be a string or an array of strings per the response contract.

Single audience:

~~~json
{
  "active": true,
  "aud": "https://api.example.com/orders"
}
~~~

Multiple audiences:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/exports"
  ]
}
~~~

The RS must handle the data type properly per contract. Do not blindly cast to `String` or grab only the first element.

### 6.2. A string is not an array

If a parser supports only `String`, an AS switching from one audience to an array can cause the validator to error or skip. Conversely, if code forces every object to a string, an array can turn into a textual representation that cannot be compared accurately.

### 6.3. Reject malformed values

Cases that must fail closed when audience is required:

- Missing/`null`.
- Empty string.
- Empty array.
- Array containing a non-string element.
- Object/number/Boolean.
- Value not in the allowlist.
- Response schema not matching the contract.

Do not turn malformed values into an empty allowlist or wildcard.

### 6.4. Audience metadata is data from a trusted AS

Trust only responses from the configured AS endpoint with verified TLS/caller authentication. Do not trust `aud` fields sent by the client in request headers, query parameters, or body.

### 6.5. Do not dereference audience URIs

Audience URIs are typically identifiers. Do not make an HTTP GET to the `aud` value to "verify the API exists"; that can create SSRF or network side effects. Compare against configured resource identifiers.

## 7. Exact matching and allowlists

### 7.1. Use a fixed expected audience per RS

For example, the Orders API configures its resource identifier:

~~~text
EXPECTED_AUDIENCE=https://api.example.com/orders
~~~

The RS compares against a value managed by deployment/configuration, not taken from `Host` headers, `Forwarded` headers, URL queries, or client-supplied tenants.

### 7.2. Do not use substring matching

Wrong:

~~~java
audience.contains("orders")
~~~

Wrong:

~~~java
audience.endsWith("example.com")
~~~

Wrong:

~~~java
audience.startsWith("https://api.example.com")
~~~

These approaches can accept lookalike values, wrong paths, foreign hosts, or attacker-controlled identifiers.

Right: compare exact identifiers per the contract agreed with the AS. If URI normalization is needed, define canonicalization on both the issuer and resource server; do not arbitrarily strip paths, queries, ports, trailing slashes, or change casing.

### 7.3. URI strings and canonicalization

The following values can be distinct per contract:

~~~text
https://api.example.com/orders
https://api.example.com/orders/
https://api.example.com/orders-v2
https://api.example.com:8443/orders
~~~

Do not automatically treat them as equivalent. URI hostnames have specific normalization rules, yet resource identifiers also carry path/version semantics agreed upon by AS and RS. Use a fixed, versioned canonical identifier with an owner.

### 7.4. Do not use wildcards by default

An allowlist like `*.example.com` can accept audiences outside intended APIs or environments. Only use patterns if the protocol/AS contract explicitly defines them, the parser is safe, and security review approves. The default should be explicit identifiers.

### 7.5. Multi-audience must be an architectural decision

The RFC allows multiple audiences. That does not mean every RS must accept every multi-audience token. Choose an explicit policy:

- Single-resource token: `aud` must contain strictly the one expected identifier.
- Multi-resource token: the expected audience must be present and the list is restricted to an approved policy.
- Prohibited multi-audience: reject if any recipient outside the expected set is present.

Do not pick the broadest policy merely for client convenience.

## 8. RFC 8707 Resource Indicators

### 8.1. The `resource` parameter

RFC 8707 defines Resource Indicators for OAuth 2.0. A client can indicate the resource for which an access token is requested via the `resource` parameter in authorization/token requests across supported flows.

Illustrative example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read&
resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

This is a schematic example; flow, client authentication, parameter support, and policy depend on the AS. Not every AS supports RFC 8707 merely because it supports OAuth 2.0.

### 8.2. Resource request does not replace RS validation

A client requesting `resource=Orders` does not prove the AS issued the token with the right audience. The AS must enforce policy, and the RS still needs to validate metadata/resource-specific introspection guarantees.

### 8.3. Do not let clients pick arbitrary resources

The AS must check whether the client is authorized to request that resource. Do not let the `resource` request parameter become an SSRF vector, dynamic issuer routing, or permission to select any internal API.

### 8.4. Token exchange for downstream APIs

When service A needs to call service B, token exchange per RFC 8693 can mint a new token with appropriate audience/resource and scopes for B. That is delegated token issuance, not mutating the old token's `aud` on the client or forwarding a broad credential.

### 8.5. Resource identifiers should be stable

Choose identifiers with clear ownership, environment, and versioning policies. Do not let dev/staging/prod share audiences merely because they share a domain or an AS.

## 9. Spring Security Servlet: enforcing audience after introspection

### 9.1. Default opaque token support does not automatically complete all policies

Spring Security Resource Server supports opaque token introspection and builds an authenticated principal/authorities. Default scope mapping typically creates authorities prefixed with `SCOPE_`. However, the application must define and test its own audience/resource policy; do not assume all business-specific audience checks happen automatically just by enabling `opaqueToken()`.

### 9.2. Security filter chain

~~~java
@Configuration
@EnableMethodSecurity
public class OrdersResourceServerSecurity {

    @Bean
    SecurityFilterChain api(
            HttpSecurity http,
            OpaqueTokenIntrospector audienceCheckedIntrospector)
            throws Exception {

        return http
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(audienceCheckedIntrospector)))
            .build();
    }
}
~~~

This is a wiring sketch; the `audienceCheckedIntrospector` bean must decorate a properly configured trusted AS introspector. Do not inject an `OpaqueTokenIntrospector` bean into itself causing circular dependency. Use explicit bean names/qualifiers per your Spring version.

### 9.3. Audience-checking decorator

~~~java
import java.util.Collection;
import java.util.HashSet;
import java.util.Set;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final Set<String> allowedAudiences;
    private final boolean allowAdditionalAudiences;

    public AudienceCheckingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            Set<String> allowedAudiences,
            boolean allowAdditionalAudiences) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
        this.allowedAudiences = Set.copyOf(allowedAudiences);
        this.allowAdditionalAudiences = allowAdditionalAudiences;
        if (!this.allowedAudiences.contains(expectedAudience)) {
            throw new IllegalArgumentException(
                "Expected audience must be in the configured allowlist"
            );
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            this.delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        Set<String> audiences = parseAudiences(aud);

        boolean containsExpected =
            audiences.contains(this.expectedAudience);

        boolean allAudiencesApproved =
            this.allowedAudiences.containsAll(audiences);
        boolean accepted = containsExpected
            && allAudiencesApproved
            && (this.allowAdditionalAudiences || audiences.size() == 1);

        if (!accepted) {
            throw new OAuth2AuthenticationException(
                new OAuth2Error(
                    OAuth2ErrorCodes.INVALID_TOKEN,
                    "Token is not intended for this resource server",
                    null
                )
            );
        }

        return principal;
    }

    private Set<String> parseAudiences(Object aud) {
        Set<String> result = new HashSet<>();

        if (aud instanceof String value) {
            if (!value.isBlank()) {
                result.add(value);
            }
            return result;
        }

        if (aud instanceof Collection<?> values) {
            for (Object value : values) {
                if (!(value instanceof String audience)
                        || audience.isBlank()) {
                    return Set.of();
                }
                result.add(audience);
            }
            return result;
        }

        return Set.of();
    }
}
~~~

This snippet illustrates modern Java/Spring Security. Verify imports/constructors/APIs against your project version. If the AS contract returns `aud` in a different schema, write a dedicated adapter and reject unknown types. Never turn `client_id`, `iss`, or `scope` into audience.

### 9.4. Configuring `allowAdditionalAudiences`

- `false`: accept strictly the single expected audience.
- `true`: accept if the expected audience is in the list and all other audiences also belong to the configured allowlist.

The default should be strict. Enable multi-audience only with a clear use case, scope isolation, downstream model, and security approval.

### 9.5. Audience mismatch and HTTP status

Wrong audience is usually treated as an invalid token for the current resource server because the credential is not intended for that resource. Spring Resource Server can map authentication failures to `401 invalid_token`. Insufficient scope is when the token is authenticated/audience-valid yet lacks grants, typically returning `403 insufficient_scope`.

Do not return `403 insufficient_scope` for wrong-audience tokens to avoid conflating authentication with authorization.

### 9.6. The audience validator must run before controllers

Place the validator in the introspector/authentication pipeline so requests are rejected before controllers/services run. Do not check audience only inside controllers of certain routes, because new routes or alternate entry points can forget to check.

## 10. Spring WebFlux: reactive audience validation

### 10.1. Principles

Reactive Resource Server uses `ReactiveOpaqueTokenIntrospector`. Audience checks must occur in the reactive authentication pipeline before controllers are invoked. Do not use `block()` or fire-and-forget `subscribe()`.

### 10.2. Decorator sketch

~~~java
public final class AudienceCheckingReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return this.delegate.introspect(token)
            .map(principal -> {
                Object aud = principal.getAttribute("aud");
                if (!AudiencePolicy.containsExact(aud, this.expectedAudience)) {
                    throw new OAuth2AuthenticationException(
                        new OAuth2Error(OAuth2ErrorCodes.INVALID_TOKEN)
                    );
                }
                return principal;
            });
    }
}
~~~

`AudiencePolicy` is an application-defined helper: handles `String`/`Collection<String>`, rejects missing/malformed values, requires the expected audience to be present, and restricts any additional audiences to the allowlist. This snippet is a sketch needing imports and APIs matching your Spring Security version.

### 10.3. Cancellation and timeout

If introspection times out or the publisher errors, do not emit a principal. Audience validation must not be skipped in timeout fallbacks. Never use `Mono.empty()` as an authenticated result.

### 10.4. Reactive tests

Use `StepVerifier` for audience parser logic and reactive errors; use a mock HTTP server/AS test double to verify actual introspection, transport timeouts, and body schemas. `StepVerifier` does not replace network integration tests.

## 11. Gateways and downstream Resource Servers

### 11.1. Gateway validation does not replace downstream validation

A gateway can validate tokens at the edge. Yet if a downstream service is an independent resource server, it needs to know whether the token was issued for that downstream service itself.

Two common models:

1. The gateway is the sole resource server and downstream services only accept internal workload identities/credentials per a separate trust model.
2. The gateway forwards user delegation using tokens with appropriate audiences for each downstream RS.

Do not mix both models without defining the trust boundary.

### 11.2. Do not forward gateway tokens to every service

A token with `audience=edge-gateway` does not automatically become a token with `audience=orders-api`. If the Orders API accepts it, the gateway token becomes a cross-service credential.

### 11.3. Token exchange

If downstream needs user identity/delegation, the gateway/service can use token exchange or an AS-specific delegation flow to obtain a new token with the downstream's resource/audience. The new token must have restricted scopes and verified actor/delegation context.

### 11.4. Service-to-service identity

A service can use client credentials to obtain tokens for a specific resource. Never use a broad token with `audience=*` or a shared admin audience across all downstream services.

### 11.5. Gateway and RS policy drift

If the gateway checks audience yet an RS skips it, an attacker can call the RS directly via an alternate ingress. Every RS needs enforcement or a documented architecture proving requests can arrive only through a trusted gateway with independently authenticated downstream identity.

## 12. Multi-tenant and multi-environment

### 12.1. Audience usually identifies the API, not the tenant

A token with `audience=orders-api` can have permissions in tenant Alpha or Beta. The RS must validate tenant membership/claims per the AS contract and object ACLs after the audience check.

### 12.2. Do not extract tenant from audience via string parsing

Do not infer tenant from URI paths/hostnames in the audience unless that is an explicit, versioned contract. Use a trusted tenant registry/claim/identity context and validate independently.

### 12.3. Dev/staging/prod

Separate resource identifiers across environments if trust boundaries require it:

~~~text
https://dev-api.example.com/orders
https://staging-api.example.com/orders
https://api.example.com/orders
~~~

Do not allow staging tokens into production merely because they share an issuer. Issuer trust, audience, client grants, and environment policies must all be checked.

### 12.4. Regions and API versions

If the same API has multiple regions/versions, define a resource identifier policy: one global audience or per-region/per-version audiences. Do not loosen allowlists to wildcards to handle rollouts. Have a documented compatibility window.

### 12.5. Tenant-aware caching

Introspection caches must isolate issuer/resource contexts and prevent one RS's audience/tenant result from being used by another RS. Tenant authorization may need separate policy freshness outside the token metadata cache.

## 13. Cache anti-pattern: omitting audience from the cache key

### 13.1. Failure example

Suppose the cache key is only `HMAC(token)`. Orders RS introspects the token and stores `active=true` metadata. Billing RS uses the same key and retrieves the metadata without running its own audience check.

Even if the cache entry contains `aud=Orders`, if Billing does not re-check audience, the token is wrongly accepted.

### 13.2. Cache keys should contain trusted context

A suggested design:

~~~text
cache key =
  trusted issuer alias
  + resource server alias / expected audience
  + caller authentication profile
  + HMAC(cache-key-secret, raw-token)
~~~

Do not use the raw token directly as a key if cache/metrics/debug tools could expose keys. HMAC keys must be protected and have a rotation plan.

### 13.3. Cache values must preserve verified audience metadata

~~~text
verified metadata:
  active
  audience set
  scopes
  issuer/resource context
  subject/client reference
  exp
  sender-binding metadata
  fetched_at
  absolute_expires_at
  policy version
~~~

Every cache hit must still ensure the resource context matches the RS's expected audience. Never cache just a single Boolean `active`.

### 13.4. TTL and expiration

Positive TTL must not exceed `exp` when `exp` is in the contract:

\[
TTL_{positive}=\max(0,\min(TTL_{max},exp-now-skew)).
\]

If `exp` is missing from metadata, require an AS–RS contract with a bounded TTL or do not positive-cache. Never refresh absolute TTL on every hit.

### 13.5. Negative caching by resource context

A token active for Billing yet wrong-audience for Orders does not mean the token is inactive system-wide. If caching denials per resource, the key must contain the expected audience/resource alias and reason code. Never write a global inactive marker merely because one RS is not a recipient.

### 13.6. Revocation still beats positive caching

Audience validation does not replace revocation. Newer deny markers/generations must override stale in-flight active responses. When the cache/event channel is untrusted, fail closed per policy.

## 14. Error semantics and fail-closed

### 14.1. Classification

| Result | Meaning | Handling |
| --- | --- | --- |
| AS `active` false | Token inactive | 401 `invalid_token` |
| AS `active` true, valid `aud` | Continue checking expiry/scope/tenant | Continue |
| AS `active` true, wrong `aud` | Token not intended for RS | 401 `invalid_token` per contract |
| Missing `aud` when required | Resource binding unproven | Fail closed |
| Malformed `aud` | Protocol/metadata error | Fail closed |
| Missing scope | Token valid for resource but insufficient permissions | 403 `insufficient_scope` |
| AS caller 401/403 | RS integration/caller auth error | Dependency/config incident |
| AS 429/5xx/timeout | No fresh trusted token decision | Fail closed; bounded retry per policy |
| Cache timeout | No fresh proof/deny state | Revalidate or fail closed |

### 14.2. Do not map every error to 401

If the AS caller secret is wrong, returning 401 to the end client can cause a refresh storm. Internal telemetry must separate caller-auth failures from invalid tokens. The API response can be 503 per contract when the dependency is unavailable.

### 14.3. Do not fail open when the audience field is missing

Wrong:

~~~java
if (aud == null) {
    return principal;
}
~~~

Right: if policy requires audience and metadata lacks a valid value, reject the token or require the AS to provide a tested resource-specific guarantee.

### 14.4. Do not fall back to `client_id`

Wrong:

~~~text
if aud missing:
    expectedAudience = client_id
~~~

`client_id` identifies the OAuth client, not proving the token is intended for the resource server.

## 15. Token issuance anti-patterns related to audience

### 15.1. Issuing tokens with overly broad audiences

A token intended for all internal APIs increases blast radius upon exposure and makes resource isolation difficult to prove.

Better design: resource-specific tokens, least-privilege scopes, and appropriate lifetimes.

### 15.2. Clients requesting arbitrary resources

The AS should not accept arbitrary `resource` parameters merely because a client sends them. The AS must authorize the client/requested resource and issue tokens per policy.

### 15.3. Shared audiences across environments

Staging and production sharing an audience can allow test tokens to be accepted in production if other trust conditions permit. Separate environment resources/clients/keys/policies per risk model.

### 15.4. Token exchange retaining old audiences

When changing actors or calling downstream, do not reuse the old token's audience and merely swap headers. Token exchange/delegation must issue a new credential with the intended audience and scopes.

### 15.5. Over-scoped multi-audience tokens

If multiple recipients are placed in the same token, every recipient may receive the same token grants depending on AS semantics. Avoid granting broad scopes to multi-audience tokens. Evaluate per resource, least privilege, and holder binding.

## 16. Security testing: proving audience isolation

### 16.1. Basic test matrix

| Token state | Audience | RS | Expected |
| --- | --- | --- | --- |
| Active | Orders | Orders | Pass audience |
| Active | Billing | Orders | Reject |
| Active | Orders | Billing | Reject |
| Inactive | Orders | Orders | Reject |
| Active | Missing | Orders | Reject if contract requires |
| Active | Orders + Billing | Orders | Per explicit multi-aud policy |
| Active | Wrong environment | Production Orders | Reject |
| Active | Correct audience, missing scope | Orders | 403 `insufficient_scope` |
| Active | Correct audience/scope, wrong tenant | Orders | Domain deny |
| AS unavailable | Unknown | Orders | Fail closed |

### 16.2. Unit tests for audience matcher

Test exact equality, string/array representations, duplicate entries, empty values, malformed arrays, case differences, trailing slashes, ports, unexpected URIs, and multiple audiences allowed/disallowed. Do not test substring matchers as if that were valid behavior.

### 16.3. Integration tests through the filter chain

Send synthetic Bearer tokens through the actual `SecurityFilterChain`/WebFlux security chain, mock AS introspection HTTP responses, and verify:

- Controllers are never invoked when `aud` is wrong.
- Correct audience proceeds to the scope gate.
- Correct audience with insufficient scope returns 403.
- AS timeouts do not create an `Authentication`.
- Malformed/missing `aud` is rejected.
- Multi-audience policy behaves properly.
- Cache hits from Orders are not reused for Billing.
- Gateway bypass/direct RS access remains protected.

### 16.4. Testing the AS contract

Verify whether the AS returns `aud` as string or array, when `aud` is missing, when token resources mismatch, when the caller is unauthorized to introspect, on multi-resource requests, and on token exchange. Do not test only self-written mock responses; maintain contract tests against an AS test environment.

### 16.5. Property/fuzz tests

Fuzz the parser with null, numbers, booleans, nested arrays, oversized arrays, Unicode confusables, whitespace, and malformed URI-like identifiers. The matcher must never crash into allowing or normalize two distinct identifiers into the same resource unless specified by the contract.

## 17. Observability for audience mismatches

### 17.1. Metrics

Illustrative metric names:

| Metric | Purpose |
| --- | --- |
| `oauth_audience_validation_total` | Number of validations |
| `oauth_audience_mismatch_total` | Mismatches by resource alias |
| `oauth_audience_missing_total` | Missing `aud` |
| `oauth_audience_malformed_total` | Schema-invalid metadata |
| `oauth_audience_multi_value_total` | Multi-audience decisions |
| `oauth_introspection_active_total` | Active/inactive decisions |
| `oauth_introspection_dependency_unknown_total` | AS/network unknown |
| `oauth_cache_audience_context_miss_total` | Cache context mismatches |
| `oauth_cross_resource_reject_total` | Synthetic/observed cross-resource rejections |

### 17.2. Bounded labels

Use `issuer_alias`, `resource_alias`, `environment`, `result`, `route_template`. Do not use raw audience URLs from responses as labels if values are uncontrolled; use configured aliases. Do not use tokens, subjects, client secrets, or request bodies.

### 17.3. PromQL

Audience mismatch rate:

~~~promql
sum by (resource_alias) (
  rate(oauth_audience_mismatch_total[5m])
)
~~~

Missing audience rate:

~~~promql
sum by (resource_alias) (
  rate(oauth_audience_missing_total[5m])
)
~~~

Dependency failures must be viewed separately, not lumped into audience mismatches.

### 17.4. Logs

You can log event reason `WRONG_AUDIENCE`, configured resource alias, issuer alias, policy version, and trace ID. Do not log raw tokens or full introspection bodies. If inspecting exact `aud` is required, use a protected audit path with retention/access controls.

### 17.5. Alerting

- High/Critical: sudden audience mismatches on sensitive routes.
- Critical: synthetic wrong-audience token is ALLOWED.
- High: missing audiences spike after an AS rollout.
- High: multi-audience rises outside approved client/resource profiles.
- Medium: cache context mismatches or policy version drift.
- Operational: AS dependency unknown rises; do not call this an audience mismatch.

## 18. Migrating from JWT to opaque: do not forget audience

### 18.1. The JWT path may already validate `aud`

A JWT Resource Server may already have an audience validator depending on config/application. When switching to opaque introspection, local signature verification disappears, yet **audience policy must still be preserved**.

### 18.2. Inventory legacy behavior

Document the legacy issuer allowlist, audience values, multi-audience acceptance rules, missing `aud` behavior, URI canonicalization, scope/role mapping, tenant/object ACLs, error/status semantics, and cache/revocation behavior.

Do not merely copy the role converter and drop the validator because opaque tokens lack a JWT payload to decode.

### 18.3. AS contract parity

Require AS introspection to return audience metadata or guarantee explicit resource-specific `active` semantics. If the target response lacks `aud` while the legacy path required `aud`, that is a contract gap to resolve before cutover.

### 18.4. Shadow mode

Run legacy audience decisions and target audience decisions on the same canonical resource context. Shadowing only observes; it does not grant permissions and does not affect live responses.

### 18.5. Canary

Start with low-risk routes and synthetic probes. Before privileged routes, verify zero unexplained cross-resource allows, missing-audience handling, multi-audience policies, cache isolation, and rollback.

### 18.6. Rollback

Roll back to the legacy validator only when the token format and validator correspond. Do not feed opaque tokens into a JWT decoder, do not drop audience checks, and do not let all tokens pass when the AS is unavailable.

## 19. Runbook: wrong-audience token detected as accepted

### 19.1. Trigger incident

Treat as a security incident if a synthetic wrong-audience token or confirmed evidence shows access to an unintended resource. Halt canaries/rollouts for the affected RS.

### 19.2. Scoping

1. Identify RS/resource aliases, routes, regions, and deployment versions.
2. Identify the token issuance/resource flow via protected AS audit references.
3. Inspect the introspection response contract and actual audience validation path.
4. Check whether cache keys/values include resource context.
5. Check gateway/direct access and downstream services.
6. Check whether authority mappers use `scope`/`client_id` instead of `aud`.
7. Check multi-audience policies and allowlists.
8. Check AS caller/resource-specific introspection guarantees.
9. Preserve redacted evidence without copying raw tokens.

### 19.3. Mitigation

- Enforce exact expected audience in the trusted authentication pipeline.
- Reject missing/malformed audiences when required by contract.
- Disable unsafe cache reuse/cross-resource sharing.
- Limit or halt multi-audience issuance if needed.
- Separate resource identifiers/environment policies.
- If metadata is insufficient, coordinate with the AS owner to add contract/resource-specific guarantees.
- Fail closed for affected resource paths until proven.
- Do not indiscriminately mark all tokens inactive at the AS if the error is only a resource mismatch; distinguish resource-specific denial from global revocation.

### 19.4. Recovery

- Wrong-audience synthetic tokens are rejected.
- Correct-audience tokens still pass the audience stage.
- Insufficient scope still returns 403.
- AS outages still fail closed.
- Caches do not share audience context.
- Direct RS access is protected.
- Revocation deny-wins still works.
- Canaries/rollouts resume only after security owner review.

## 20. Audience anti-patterns to avoid

1. Checking only `active=true`.
2. Treating HTTP 200 as a valid token.
3. Ignoring `aud` because RFC 7662 marks it optional.
4. Default-allowing if `aud` is missing.
5. Using `client_id` instead if `aud` is missing.
6. Using `scope` as proof of resource recipient.
7. Using `iss` as audience.
8. Using substring/prefix/suffix matching.
9. Stripping path/trailing slash/port when comparing URIs.
10. Accepting wildcard audiences by default.
11. Checking audience only at the gateway while the RS is directly reachable.
12. Forwarding gateway tokens to all downstream services.
13. Using the same audience for dev/staging/prod without a threat model.
14. Cache keys containing only token fingerprints.
15. Caching Boolean `active` while discarding audience metadata.
16. Sharing Orders cache entries with Billing.
17. Single-flighting by `sub`/`client_id` instead of token + resource context.
18. Unioning scopes/authorities from multiple tokens.
19. Trusting tenant headers to choose the audience.
20. Letting clients pick arbitrary resource URIs.
21. Not testing array audiences.
22. Parsing only the first element of `aud`.
23. Accepting malformed audience types.
24. Mapping wrong audience to `insufficient_scope`.
25. Mapping AS caller 401 to user `invalid_token` without telemetry.
26. Using ID tokens as access tokens.
27. Testing only mock-principal helpers without testing introspection HTTP.
28. Dropping the audience validator when migrating JWT to opaque.
29. Reusing old-audience tokens after token exchange.
30. Not alerting when wrong-audience synthetic probes are ALLOWED.

## 21. Test matrix — 100 scenarios

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 001 | Active token audience Orders at Orders RS | Pass audience |
| 002 | Active token audience Billing at Orders RS | Reject |
| 003 | Active token audience Orders at Billing RS | Reject |
| 004 | Active token audience Inventory at Orders RS | Reject |
| 005 | Inactive token audience Orders | Reject invalid token |
| 006 | Active true yet missing `aud` and contract requires it | Fail closed |
| 007 | Active true, `aud` null | Fail closed |
| 008 | Active true, `aud` empty string | Fail closed |
| 009 | Active true, `aud` empty array | Fail closed |
| 010 | `active` field missing | Reject protocol response |
| 011 | `active` is string `"true"` | Reject schema |
| 012 | HTTP 200 active false | Invalid token |
| 013 | HTTP 200 active true wrong `aud` | Invalid for this RS |
| 014 | AS HTTP 401 caller credential | Integration failure |
| 015 | AS HTTP 403 caller authorization | Integration failure |
| 016 | AS timeout | Dependency unknown, fail closed |
| 017 | AS HTTP 429 | Bounded retry/fail closed |
| 018 | AS HTTP 503 | Dependency unknown |
| 019 | Malformed introspection JSON | Fail closed |
| 020 | Partial response body | Fail closed |
| 021 | `aud` is exact string | Match |
| 022 | `aud` is array containing expected | Per multi-audience policy |
| 023 | `aud` array missing expected | Reject |
| 024 | `aud` array contains number | Reject malformed |
| 025 | `aud` array contains null | Reject malformed |
| 026 | `aud` is object | Reject malformed |
| 027 | `aud` is Boolean | Reject malformed |
| 028 | `aud` has duplicate values | Normalize set per contract, do not crash |
| 029 | `aud` has extra whitespace | Do not auto-trim if contract disallows |
| 030 | `aud` differs in case | Exact contract comparison |
| 031 | `aud` has different trailing slash | Reject if identifier differs |
| 032 | `aud` has different port | Reject |
| 033 | `aud` path `orders-v2` | Does not match `orders` |
| 034 | `aud` URI has query component | Per exact resource contract |
| 035 | `aud` uses lookalike spoofed host | Reject |
| 036 | `aud` substring contains word `orders` | Does not match |
| 037 | `aud` prefix matches yet path wrong | Reject |
| 038 | `aud` suffix `example.com` yet different host | Reject |
| 039 | `aud` wildcard | Reject if wildcard is unapproved |
| 040 | Expected audience taken from trusted config | Accept config path |
| 041 | Expected audience taken from `Host` header | Test detects unsafe source |
| 042 | Expected audience taken from `X-Forwarded-Host` | Never trust directly |
| 043 | Expected audience taken from query parameter | Reject design |
| 044 | `client_id` shares name `Orders` | Does not substitute for `aud` |
| 045 | `iss` matches yet `aud` wrong | Reject |
| 046 | `scope` matches yet `aud` wrong | Reject |
| 047 | `aud` matches yet `scope` missing | 403 `insufficient_scope` |
| 048 | `aud` and `scope` match yet tenant wrong | Domain deny |
| 049 | `aud` and `scope` match, object ACL wrong | Domain deny |
| 050 | `aud` matches yet token expired | Reject |
| 051 | `aud` matches, token revoked | Deny |
| 052 | Token for gateway sent to Orders | Reject if `aud` excludes Orders |
| 053 | Token for Orders sent to gateway | Per gateway resource policy |
| 054 | Token for Billing sent to Inventory | Reject |
| 055 | Multi-audience Orders+Billing, strict single-aud policy | Reject |
| 056 | Multi-audience Orders+Billing, explicit allow policy | Accept only if policy permits |
| 057 | Multi-audience contains expected plus extra unapproved recipient | Reject under strict recipient policy |
| 058 | Multi-audience list empty after parsing | Reject |
| 059 | AS returns `aud` as string then array after upgrade | Both handled by contract |
| 060 | AS stops returning `aud` unexpectedly | Alert/fail closed |
| 061 | Resource-specific introspection active semantics documented | Contract tests pass |
| 062 | Resource-specific endpoint returns active true for foreign token | Security test fails |
| 063 | Introspection caller not authorized for resource | Caller denial, no principal |
| 064 | Token request uses approved RFC8707 resource | AS issuance policy applies |
| 065 | Client requests arbitrary unapproved resource | AS rejects request |
| 066 | `resource` parameter is malformed | AS/client contract rejects |
| 067 | Token exchange creates downstream audience | Downstream validates new token |
| 068 | Forward old gateway token without exchange | Reject at downstream |
| 069 | ID token presented to API | Reject as wrong token kind/audience |
| 070 | Same AS issues tokens for multiple APIs | Each RS enforces own resource |
| 071 | Same `client_id` has Orders and Billing grants | Audience separates tokens |
| 072 | Staging token presented to production | Reject environment audience |
| 073 | Production token presented to staging | Follow explicit environment policy |
| 074 | API v1 token presented to v2 | Reject unless explicit compatibility |
| 075 | Region-specific audience changes | Apply configured region policy |
| 076 | Tenant ID embedded in `aud` URI | Do not infer tenant without contract |
| 077 | Tenant Alpha token accesses Beta object | Deny ACL |
| 078 | Cache key omits resource alias | Security test catches cross-resource reuse |
| 079 | Cache key includes issuer and expected `aud` | Context isolated |
| 080 | Cache value stores only active Boolean | Design test fails |
| 081 | Cache value stores verified `aud` and `exp` | Revalidate context |
| 082 | Orders cache entry read by Billing | Cache miss/context mismatch |
| 083 | Cache hit skips audience validation | Security regression |
| 084 | Cache TTL exceeds `exp` | Security regression |
| 085 | Missing `exp` gets infinite positive TTL | Security regression |
| 086 | Cache hit slides absolute TTL | Security regression |
| 087 | Revocation deny marker exists | Deny before positive cache |
| 088 | Late active response after revoke | Deny-wins fencing |
| 089 | AS timeout cached as inactive | Error classification regression |
| 090 | Wrong-audience denial cached globally inactive | Cache scope regression |
| 091 | Wrong-audience token cached as valid for other RS | Isolation regression |
| 092 | Gateway validates `aud`, direct RS bypasses gateway | RS remains protected |
| 093 | Downstream service assumes gateway checked `aud` | Architecture test fails |
| 094 | Spring Security filter chain uses audience decorator | Integration pass |
| 095 | Spring controller reached on wrong audience | Test must fail |
| 096 | WebFlux reactive decorator receives wrong `aud` | Mono error, no principal |
| 097 | WebFlux introspection timeout | No default allow |
| 098 | DPoP proof valid but audience wrong | Reject |
| 099 | mTLS certificate matches but audience wrong | Reject |
| 100 | Synthetic cross-resource end-to-end drill | Wrong audience never ALLOW |

## 22. Exercise: implementing audience validation

1. Pick the Orders API in staging. Record expected resource identifier, trusted issuer alias, introspection endpoint, and owner.
2. Confirm whether the AS returns `aud` as string/array or provides a resource-specific introspection guarantee. Document behavior when the token is for another resource, `aud` is missing, and multi-audience occurs.
3. Create synthetic token fixtures for Orders, Billing, Inventory, wrong environment, missing audience, multi-audience, expired, and inactive.
4. Send introspection tests using the AS test environment and test RS caller credentials. Confirm HTTP status, Boolean `active`, `aud` shape, scope, `exp`, and caller permissions.
5. Implement a strict matcher. Compare exact configured identifiers. Reject null/malformed values. Choose single-audience or explicit multi-audience policy; never substring match.
6. Wrap the trusted `OpaqueTokenIntrospector` with an audience decorator. Place the decorator in the filter chain before controllers. Keep scope mapping and route authorization separate.
7. If the service is reactive, use a `ReactiveOpaqueTokenIntrospector` decorator; verify cancellation/error propagation and never block the event loop.
8. Send wrong-audience tokens through the gateway and directly to the RS in staging. Both paths must enforce the proper trust boundary.
9. Introspect a token for Orders, then try the same token at Billing. Metadata must never be reused into successful authorization at Billing. Verify the cache key includes resource context.
10. Revoke a synthetic token and verify deny markers beat positive caches/late responses. Passing audience must not bypass revocation.
11. Test status semantics: wrong audience -> invalid token; right audience missing scope -> insufficient scope; AS caller credential failure -> dependency/config incident; AS timeout -> fail closed.
12. Add bounded metrics by resource alias and result. Never log raw `aud` if values are uncontrolled, and never log tokens.
13. If migration is underway, run read-only audience comparisons, then canary an approved resource/route. Shadowing must never authorize requests.
14. Simulate AS missing `aud`, wrong audience, and timeouts. Roll back by feature flag while keeping the corresponding legacy validator; never drop audience checks.
15. Save config/resource aliases, contract version, synthetic test results, metrics, and approvals. Never save raw credentials.

## 23. Runbook: wrong-audience token detected as accepted

### 23.1. Symptoms

- `401 invalid_token` rises after an AS rollout.
- `oauth_audience_mismatch_total` increases.
- Missing/malformed `aud` increases.
- An RS accepts tokens from another resource.
- Unusual cache hits when multiple APIs share tokens.
- Client refresh/retry loops after audience mismatches.

### 23.2. Triage

1. Identify resource alias, issuer alias, region, deployment, and start time.
2. Distinguish `active:false` from `active:true`/wrong audience.
3. Inspect the AS introspection response schema/version.
4. Check whether expected audience config changed.
5. Check URI canonicalization, trailing slash, port, and API version.
6. Check `resource` parameter/issuance policies.
7. Check cache key/value context and multi-audience settings.
8. Check gateway and direct RS paths.
9. Check Spring custom introspectors/authority mappers.
10. Check staging/prod config drift.
11. Use synthetic valid/wrong-audience probes.
12. Fail closed if resource binding is unclear.

### 23.3. Mitigation

- Halt rollouts with critical mismatches.
- Restore expected audience from approved trusted configuration.
- Reject missing/malformed/wrong audiences.
- Disable unsafe cache reuse/cross-resource sharing.
- Limit or halt multi-audience issuance if needed.
- Separate resource identifiers/environment policies.
- If metadata is insufficient, coordinate with the AS owner to add contract/resource-specific guarantees.
- Fail closed for affected resource paths until proven.
- Do not indiscriminately mark all tokens inactive at the AS if the error is only a resource mismatch; distinguish resource-specific denial from global revocation.

### 23.4. Recovery

- Wrong-audience synthetic tokens are rejected.
- Correct-audience tokens still pass the audience stage.
- Insufficient scope still returns 403.
- AS outages still fail closed.
- Caches do not share audience context.
- Direct RS access is protected.
- Revocation deny-wins still works.
- Canaries/rollouts resume only after security owner review.

## 24. Production checklist

### AS contract and issuance

- [ ] AS–RS contract defines audience/resource semantics.
- [ ] Know whether `aud` can be a string or array.
- [ ] Know behavior when `aud` is missing.
- [ ] Resource-specific `active` semantics are documented if used instead of `aud`.
- [ ] AS callers are authenticated and authorized.
- [ ] Resource indicators/target resources are controlled by the AS.
- [ ] Clients cannot request arbitrary resources.
- [ ] Token grants follow least privilege.
- [ ] Multi-audience has approval and explicit policy.
- [ ] Dev/staging/prod resource identifiers are separated per trust model.

### Resource Server validation

- [ ] RS gets expected audience from trusted config.
- [ ] `active` must be Boolean `true`.
- [ ] Exact-match audience is checked before controllers.
- [ ] Missing/null/malformed `aud` is rejected when required.
- [ ] Multi-audience policy is explicit.
- [ ] No substring/prefix/suffix matching is used.
- [ ] `client_id`/`iss`/`scope` are never used instead of `aud`.
- [ ] Issuer trust is validated separately.
- [ ] Expiry/token kind are validated separately.
- [ ] Scope and domain ACLs are validated separately.
- [ ] Tenant/object authorization is enforced.
- [ ] DPoP/mTLS is not treated as replacing audience.

### Gateway, downstream, and caching

- [ ] Both gateway and direct RS paths have clear trust boundaries.
- [ ] Gateway tokens are never arbitrarily forwarded.
- [ ] Downstream tokens have appropriate audiences or separate workload identities.
- [ ] Token exchange/delegation is used when needed.
- [ ] Cache keys include issuer/resource context and token HMAC.
- [ ] Cache values keep verified audience/expiry.
- [ ] Cache hits still verify expected audience.
- [ ] TTL does not exceed `exp`.
- [ ] Deny markers/revocation beat stale positives.
- [ ] Wrong-audience negative decisions do not become global inactive markers.

### Testing, telemetry, and responses

- [ ] Synthetic tokens exist for each resource.
- [ ] Wrong-audience cross-resource tests exist.
- [ ] Missing/malformed/multi-audience tests exist.
- [ ] Spring Servlet/WebFlux integration tests exist.
- [ ] Gateway bypass/direct RS tests exist.
- [ ] Cache isolation and revocation race tests exist.
- [ ] Mismatch/missing/malformed metrics exist.
- [ ] Labels are bounded, with no raw tokens/PII.
- [ ] Alert exists if synthetic wrong-audience tokens are ALLOWED.
- [ ] Runbooks/owners/rollbacks are clear.
- [ ] Incident evidence contains no credentials.

## 25. Conclusion

**Skipping audience validation** is a severe anti-pattern because it allows a Resource Server to accept an opaque access token issued for a different resource server. Successful introspection and `active=true` are only part of the trust decision; the RS must prove the token was intended for its own resource through audience metadata or a confirmed resource-specific AS contract.

Audience must be validated independently of issuer, scope, tenant, expiry, sender binding, and object ACLs. Use expected audiences from trusted configuration, exact matching, handle string/array/missing/malformed values per contract, control multi-audience, isolate caches by resource, and protect both gateways and direct downstream paths.

When audience cannot be verified, **fail closed**. Never substitute `client_id`, `scope`, or `iss` for audience; never use wildcards/substrings; never forward gateway tokens to every service; never let an `active` Boolean cache cross a resource boundary. Only consider migration complete when synthetic wrong-audience tokens are rejected on every RS path while correct-audience controls remain working.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, grants, clients and access tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token use and error semantics.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and optional aud/token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource parameter and resource targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream token issuance.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay mitigation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth deployment security.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** OpaqueTokenIntrospector and principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** ReactiveOpaqueTokenIntrospector.
- **Spring Security Reference — Authorization:** request authorization and method security.
- **OWASP API Security Top 10:** broken object-level authorization and broken authentication.
- **OWASP Authorization Cheat Sheet:** least privilege and deny-by-default.
- **OWASP Logging Cheat Sheet:** protect access tokens and secrets in telemetry.
- **OWASP Secrets Management Cheat Sheet:** protect introspection caller credentials.
