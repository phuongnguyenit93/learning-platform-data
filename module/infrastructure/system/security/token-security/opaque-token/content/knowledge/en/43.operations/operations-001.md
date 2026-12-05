# Production Configuration

> **Chapter:** Operations  
> **Lesson:** Production Configuration  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Context:** Designing and operating a Resource Server (RS) that receives opaque access tokens in OAuth 2.0, verifies validity via the Authorization Server (AS) using introspection, enforces scopes and audience, expiration, revocation, caching, and fault tolerance.  
> **Objective:** Build a deployable, verifiable, and safely operable production configuration for **opaque access tokens**: choosing architecture and the AS–RS contract, hardening TLS and Client authentication, configuring Spring Security Servlet/WebFlux, checking metadata/scope/audience/tenant, timeouts/retries/bulkhead/circuit breaker, bounded positive cache and revocation, secrets management, credential-leak-free observability, Kubernetes/CI/CD, canary/rollback, runbooks, and test release gates.

## 1. How does production configuration differ from a demo?

A demo usually needs three values: introspection URI, Client ID, and Client secret. However, production must also determine **whom to trust, which tokens to accept, how to reject, when to call the AS, when the cache is still trustworthy, how to handle outages, and who is allowed to view secrets/telemetry**.

### 1.1. Example of a request that needs protection

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders-api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The Resource Server sends the token to the Authorization Server via the introspection protocol:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.internal.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS may return according to RFC 7662:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

**active=true is not enough** to grant access. The RS must verify that the token is intended for its own API, is within its accepted lifetime, has the right token class/sender binding if required by the profile, has sufficient scope, and has sufficient permissions on the record/domain.

### 1.2. Three invariant criteria

1. **Fail closed:** Without still-valid verification evidence, do not create a new Authentication or execute protected operations.
2. **Least privilege:** Only grant the exact permissions confirmed by the AS, restricting scope/audience/tenant and object ownership; do not assume a valid token works for every API.
3. **Do not leak credentials:** Do not log/trace, store in metrics labels, or export tokens, Client secrets, introspection form bodies, or refresh tokens to telemetry.

### 1.3. Do not equate availability with bypassing authentication

If the AS does not respond, letting all requests pass to maintain uptime is **authentication bypass**. Valid fault tolerance includes AS HA, timeouts, throttling, and bounded cache within the risk budget, but **never** granting access without verified state.

### 1.4. Language of operations

| Concept | Meaning in production |
|---|---|
| Trust boundary | Who is allowed to verify tokens and who is allowed to access metadata |
| Token validation | Active/profile/aud/exp/token class/sender proof |
| Scope authorization | Whether there is permission to call this type of operation |
| Domain authorization | Whether there is permission to act on this object/tenant/record |
| Revocation lag | Interval from AS revoke until RS stops accepting the token |
| Positive cache TTL | Time limit for reusing verified introspection results |
| Validation unavailable | Unable to verify token due to AS/network error, distinct from invalid token |
| Blast radius | The APIs, tenants, tokens, and Clients affected if one configuration is wrong |

## 2. Reference architecture: components and responsibilities

~~~mermaid
flowchart LR
    C["OAuth Client"] --> G["API Gateway / WAF"]
    G --> RS["Orders Resource Server"]
    RS --> K["Local verified introspection cache"]
    K -->|"miss/expired"| AS["Authorization Server introspection"]
    AS --> K
    RS --> P["Scope + audience + exp + tenant policy"]
    P --> D["Order domain service / database"]
    RS -.-> O["Structured metrics/traces/logs"]
    AS -.-> O
    S["Secret Manager + KMS"] -.-> RS
    N["Policy / configuration control"] -.-> RS
~~~

### 2.1. The Gateway must not be the only security layer

The Gateway can authenticate or enforce rate limits, but if the RS can be called over the internal network, **the RS must still have appropriate authentication/authorization**. Do not trust headers like X-User, X-Scope, or X-Tenant-ID from the Client if they are not established across a protected trust boundary.

### 2.2. Role of the AS

- Issue tokens with the right Client, scope, audience, grant, and policy.
- Maintain token active/revoked state by design.
- Return introspection responses to authorized callers, possibly limiting disclosed information per RS caller.
- Protect the introspection endpoint with TLS, client authentication, and rate limits.
- Provide capacity/availability commensurate with token validation request volume.

### 2.3. Role of the RS

- Safely extract the Bearer token.
- Verify via the AS or valid verified cached state.
- Accept only tokens matching the **exact resource**, lifetime, and token type.
- Deny if scopes or tenant/ownership are missing or incorrect.
- Handle AS outages without failing open.
- Never log bearer tokens/introspection credentials.
- Make 401/403/5xx decisions observable and testable.

### 2.4. Cache is not a permission-issuing source

The cache only temporarily holds **verified evidence** from the AS according to TTL/security policy. It cannot modify scopes on its own, extend exp, or turn a never-verified request into an authenticated principal.

### 2.5. Do not equate opaque tokens with JWTs

JWTs can self-contain claims/signatures, which the RS can verify offline according to a profile. An opaque token is a value whose syntax the RS should not rely on to infer permissions; the model typically uses remote introspection and AS-controlled state. Which type to choose depends on the trust model, latency, revoke/control, and operational requirements.

## 3. Define the AS–RS contract before setting environment variables

A resilient production configuration starts with a **documented contract** instead of writing code around a few JSON samples.

### 3.1. Contract checklist to align on

| Topic | Questions that must be answered |
|---|---|
| Introspection endpoint | What is the fixed URI? Are there multiple ASes by tenant/issuer? |
| RS caller authentication | client_secret_basic, private_key_jwt, mTLS, or which method? |
| active semantics | What does active=false mean for this RS caller? |
| Scope | Space-delimited string? Which list of scope names can appear? |
| Audience | What is the canonical Resource ID? Is the aud field required in this profile? |
| Expiration | Is exp required? Can the AS return tokens very close to expiration? |
| Token class | Access token only? How to prevent refresh/ID tokens at Resource APIs? |
| Sender constraint | Bearer, DPoP, mTLS-bound access token, or multiple profiles? |
| Client/user grants | User-delegated vs Client Credentials scopes; per-Client policy? |
| Tenant | Where are tenant grants obtained from, what data type, and what freshness? |
| Revocation | Does revoke/permission change affect AS introspection immediately? |
| Failure taxonomy | How does active=false differ from introspection caller 401/403, 429/5xx/timeouts? |
| Caching | Maximum positive TTL, is there negative caching, revoke-lag budget? |
| Audit | Who is allowed to know subject/tenant data, audit retention/PII policy? |
| Quotas | QPS, burst, connection limit, rate limit of the introspection endpoint? |

### 3.2. RFC 7662 and required fields

Under RFC 7662, the response indicates **active**; fields such as scope, client_id, sub, aud, and exp may be present depending on token type and AS policy. A production RS that wants to **require aud/exp** must specify that in the **AS–RS profile** and test missing/wrong-type cases.

### 3.3. Token type hint is not proof

The RS may send token_type_hint=access_token, but the AS must still verify the actual token type. Do not let refresh tokens or OIDC ID tokens be used as API access tokens just because they contain a scope field.

### 3.4. Do not treat scopes as an implicit hierarchy

orders:write does not automatically mean orders:cancel or orders:read. If a role/scope mapping exists, it must be an explicit, versioned policy with negative tests.

### 3.5. Separate AS identity from Client identity

Client ID in token metadata only identifies the Client known to the AS; it **does not replace** the RS verifying audience and scope for each request. Do not cache authorization by Client ID.

## 4. Establish security baseline and threat model

### 4.1. Assets to protect

- Access tokens and refresh tokens.
- RS introspection caller secret/private key.
- Opaque-token AS active/revocation database.
- Verified scopes/audience/tenant metadata.
- Domain objects such as orders, payments, or account records.
- Caches, diagnostic/telemetry pipelines, and AS credentials rotation.
- Deployment configuration, policy rules, and root certificates.

### 4.2. Typical attack paths

1. A stolen Bearer token is replayed before exp/revoke.
2. A payments-api token is used to call orders-api if the RS skips the audience check.
3. Invalid tokens are accepted due to an AS outage fallback.
4. Scope prefix matching escalates orders:read to orders:admin.
5. Client sends X-Tenant-ID to read another tenant.
6. Introspection Client secret is leaked via debug HTTP logs.
7. Positive cache TTL is too long and retains revoked permissions.
8. Internal gateway bypass because the RS only trusts the reverse proxy.
9. AS is overloaded because token spray creates millions of cache misses.
10. A sender-bound token is accepted without checking proof/certificate.

### 4.3. Risk is always per endpoint

A read-only endpoint can tolerate a different revoke-lag than a money-transfer/order-cancellation endpoint. Consider lower TTL or no cache for sensitive actions; do not let general availability policy override permission impact.

### 4.4. Establish policy before optimizing

Example directional baseline, **not a mandatory numeric standard**:

~~~yaml
security_policy_example:
  token_profile:
    require_audience: true
    require_expiration: true
    accept_only_access_token: true
  positive_cache:
    hard_ttl_max: "5s"
    never_exceed_exp: true
    revocation_lag_budget: "5s"
  remote_validation:
    fail_open: false
    total_timeout_budget: "800ms"
    bounded_retries: true
  telemetry:
    capture_authorization_headers: false
    capture_introspection_bodies: false
~~~

These values are only for discussing risk/capacity. You must measure actual AS p95, request deadlines, and compliance/revocation requirements before choosing configurations.

## 5. Separate production configuration into code, config, secret, and policy

### 5.1. Four distinct groups

| Group | Example | Storage/control |
|---|---|---|
| Code | SecurityFilterChain, strict validator, retry guard | Source control + CI code review |
| Non-secret config | AS endpoint ID/URI, audience, connect/read timeouts | Versioned config, environment |
| Secrets | RS Client secret, private key, keystore passwords | Secret manager, workload identity |
| Authorization policy | Route-scopes, tenant constraints, risk tiers | Reviewed/versioned policy |
| Runtime security state | AS revoke status, positive cache | Controlled state + TTL |

### 5.2. Environment separation

Dev/staging/prod must have separate AS URIs, resource audiences, Client credentials, and token namespaces. **Do not** use production secrets to run integration tests or copy active production tokens into fixtures.

### 5.3. Configuration validation at startup

If a required variable is missing or a URI uses disallowed HTTP/plaintext, the application should **not start up as a healthy production service**. A default localhost/http fallback or empty Client secret in prod can cause the RS to fail unsafe/misroute.

### 5.4. Versioned config

When changing route-scope mappings or audience, record policy_version and deploy with rollout/rollback; invalidate/version cached principals if the old mapping alters authorities.

### 5.5. Do not commit .env files containing secrets

Template files with placeholders can be stored in source control. Real values must only be injected at deploy time according to secret-manager policy. CI logs, Helm values, Terraform state, crash diagnostics, and support bundles are also sinks that must be checked.

## 6. Spring Boot: configuring opaque tokens for Servlet Resource Server

A Spring MVC/Servlet application with Spring Boot and Spring Security Resource Server typically has:

~~~yaml
# application-prod.yml — placeholder only, no live credentials.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  endpoint:
    health:
      probes:
        enabled: true
~~~

Environment variable values must be provided by the secret/config system; do not hardcode credentials. The strings ${...} are Spring Boot property placeholders and are resolved when the application loads configuration.

### 6.1. Environment variables are a bridge, not a secret manager

Example:

~~~text
OAUTH_INTROSPECTION_URI=https://auth.internal.example.vn/oauth2/introspect
OAUTH_RS_CLIENT_ID=orders-resource-server
OAUTH_RS_CLIENT_SECRET=(injected from secret manager, never printed)
~~~

Process environment can still be read by process/debug tools or printed during config dumps. Restrict read access, avoid config endpoints that expose credentials, and prefer secret mounts/workload identity when supported by the platform.

### 6.2. Fixed introspection URL

Do not allow callers to control introspection-uri via HTTP request headers/queries because it can cause SSRF, tenant confusion, or sending tokens/Client secrets to an attacker endpoint. Multi-AS must only route based on **verified trusted issuer/tenant routing metadata**, allowlists, and exact mapping.

### 6.3. Spring Boot auto-config is a starting point, not the entire policy

The properties above help the framework configure introspection. They **do not by themselves prove** that every deployment enforces the right custom audience/expiration/token-class/tenant profile. A strict wrapper/policy and integration tests are required if the contract demands it.

### 6.4. Actuator health must not leak secrets

Liveness/readiness/metrics require authentication/network restrictions; do not expose env/configprops/heapdump/threaddump/loggers broadly over the Internet. The Prometheus endpoint should only be accessible from the authorized monitoring plane.

### 6.5. Pay attention to Spring version differences

Introspector implementation/builder names, bean wiring, and HTTP client timeout customization change across Spring Security versions. Use the exact-version Boot BOM/Javadoc; do not mix sample APIs from Spring Security Servlet with WebFlux.

## 7. Spring Security Servlet: authorization rules and fail-closed

An API that only accepts Bearer credentials can use a SecurityFilterChain as follows:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Only for a reviewed Bearer-only API without ambient cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/export")
                    .hasAuthority("SCOPE_orders:export")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
~~~

### 7.1. The configuration is a skeleton, not a complete security profile

The rule GET /api/orders/export illustrates requiring SCOPE_orders:export. If the contract requires **read AND export**, you must add the read condition using AuthorizationManager or method security, and test that an export-only token receives 403. Do not conclude that hasAuthority(export) already enforces AND.

### 7.2. securityMatcher("/api/**") covers only one chain

Paths **outside /api/** need a separate chain or network policy. If a request does not match any SecurityFilterChain, it may not be subject to the desired rules. Test exposed routes, actuator, admin, internal endpoints, and alternative base paths. Do not use this configuration as a guarantee that all URLs are protected.

### 7.3. Disable CSRF only when the threat model allows

A truly stateless Resource API that accepts Bearer headers and does not rely on ambient cookies/sessions can choose to disable CSRF. If there is browser cookie auth, WebSocket handshakes, or session endpoints, CSRF must be reviewed according to reality. **Do not disable CSRF just to make POST tests pass.**

### 7.4. HTTP Basic/Form login and session

If the RS is a Bearer-only API, avoid accidentally enabling formLogin/HTTP Basic on the same protected API routes; decide based on actual app configuration. Stateless session policy reduces the risk of session security context persisting across requests, but does not replace the AS token check.

### 7.5. Minimum negative tests

- No Authorization header → 401.
- Token active=false → 401 invalid_token.
- Active token with correct audience but missing orders:cancel → 403.
- Token with right scope but wrong tenant/order owner → deny 403/404.
- Token with right scope/tenant/owner → operation allowed.
- Unknown path/method does not fall through to permitAll.
- AS unavailable → fail closed, no principal fallback.

## 8. WebFlux production: ReactiveOpaqueTokenIntrospector

WebFlux uses Reactive Resource Server, with **SecurityWebFilterChain** and **ReactiveOpaqueTokenIntrospector**. Do not copy synchronous Servlet OpaqueTokenIntrospector onto the event loop.

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveOrdersSecurity {

    @Bean
    SecurityWebFilterChain reactiveApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .authorizeExchange(ex -> ex
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .pathMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyExchange().denyAll())
            // CSRF policy only after separate browser/session threat review.
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(org.springframework.security.config.Customizer
                    .withDefaults()))
            .build();
    }
}
~~~

### 8.1. Be careful with matcher order

If GET /api/orders/export requires the export scope, a dedicated rule must be placed before GET /api/orders/**. The code above only illustrates read/cancel; add missing routes and explicit policies before production.

### 8.2. Non-blocking introspection

The reactive HTTP client should have real connect/read/response timeouts, bounded concurrency, and must not call Mono.block() on the WebFlux event loop. If using a synchronous client in an adapter, an appropriate scheduler is needed and backpressure must be measured; prefer a true Reactive implementation.

### 8.3. Reactive error mapping

An exception from the introspect Mono can be emitted **after subscribe**, before the controller. Do not assume @RestControllerAdvice always catches all authentication errors from SecurityWebFilterChain. Choose reactive Security exception handlers/entry points according to version and test with a raw Bearer header.

### 8.4. CSRF pattern differs from Servlet

WebFlux uses ServerHttpSecurity.csrf(...) according to the security profile. If a business API has cookie/session auth, do not simply disable it just because it accepts Bearer for some routes.

### 8.5. Config parity

Dev/staging/prod use the same auth rules, strict profile checks, AS routing, and trust roots; differences are only in endpoints/credentials/capacity/telemetry sampling per environment. Test the full network path because test-only principal injection does not reflect production authn.

## 9. Controlling config drift and startup failure

### 9.1. Prioritized config sources

Separate:

~~~text
Git-reviewed Security code + policy
  + environment-specific nonsecret config
  + protected secret manager reference
  + trusted deployment identity
  => immutable release configuration
~~~

### 9.2. Fail startup when secret is empty or endpoint is insecure

Deployment preflight checks should reject:

- Empty, malformed AS URI or one not matching the trusted allowlist.
- Production AS URI using plaintext HTTP outside test exceptions.
- Unprovisioned or expired Client secret/key.
- Unconfigured Resource audience ID when required by the contract.
- Profile version incompatible with the AS.
- TLS truststore missing the approved CA chain.
- A debug configuration logging headers/bodies being enabled.
- Caching TTL exceeding token exp or revocation budget in config.

### 9.3. Do not create permissive defaults

Wrong when config is missing:

~~~text
if (introspectionUriMissing) {
    authenticationEnabled = false;
    permitAll = true;
}
~~~

Right: prevent the Pod from becoming ready or fail startup, reporting the config error **without printing secrets**.

### 9.4. Secrets rotation must be planned

During Client secret/credential changes, the AS and RS need a transition window according to mechanisms supported by the AS. Do not abruptly replace a key across all replicas and cause mass introspection 401/403s.

### 9.5. Config checksum and release annotation

Record non-secret policy/config versions in deployment/telemetry to easily identify which rollout caused a 401/403 spike. Do not compute a checksum from a raw secret and publish it in logs if it helps correlation or brute-forcing.
## 10. RS introspection caller authentication: not just Client secret

The introspection endpoint must authenticate the **Resource Server or authorized caller** to prevent outsiders from probing tokens and harvesting metadata. The appropriate method depends on the AS and profile.

### 10.1. Common methods

| Method | Strengths | Operational risks |
|---|---|---|
| client_secret_basic | Easy to integrate, common | Shared secret must be rotated and protected |
| client_secret_post | Supported by some AS profiles | Body contains secret, do not log; consider stronger methods |
| private_key_jwt | Authenticates caller via asymmetric signature | Managing private key/key IDs/clock skew/JWKS rotation |
| mTLS client authentication | Authenticates via TLS certificate | Cert lifecycle, trust anchors, proxy termination |
| Workload identity/adapter | Fewer static secrets if supported by AS | Complete contract and trust infrastructure |

mTLS for the RS → AS introspection caller **does not** automatically make the end-user access token an mTLS-bound token at the Resource API.

### 10.2. Least privilege

The RS caller is only allowed to introspect tokens belonging to the necessary AS/resource context. Do not grant token issuance, revoke, or admin permissions if not required. For multiple APIs, consider separate caller identities to limit blast radius.

### 10.3. Controlled rotation

1. Create new credential/key in the AS and secret manager.
2. If supported by the AS, create an old+new overlap window.
3. Canary one RS replica, verify AS HTTP 200 and token active/inactive behavior.
4. Roll out in batches and monitor RS–AS caller 401/403s.
5. Disable old credential, delete unnecessary copies.
6. Record credential version and rollback plan; do not record secret values.

### 10.4. Secret exposure

Base64-encoded Basic credential is still a secret, not encryption. Do not enable HTTP interceptors/debug instrumentation that record Authorization, Client secret, POST body/AS response. Restrict access to memory/process env/config endpoints.

### 10.5. RS caller 401/403 is an integration failure

HTTP 401/403 from the AS due to wrong RS caller auth does not prove the end-user Bearer token is inactive or missing scopes. Fail closed, trigger ops alerts, and use proper error taxonomy.

### 10.6. Security context in cache

If the introspection caller credential is revoked due to an incident, positive cache entries may still have remaining TTL. Consider invalidating by trust-context/security policy; do not extend cache when the AS cannot verify tokens.

## 11. TLS, DNS, egress, and redirect hardening

### 11.1. Fundamental requirements

- Call only **trusted AS URIs**, HTTPS/TLS with certificate chain and hostname validation.
- Do not use a trust-all SSLContext or disable hostname verification.
- Manage CA/truststore/cert rollover according to the platform.
- Introspection URI is in a static allowlist, never taken from untrusted tokens/headers.
- Restrict RS egress to AS/DNS/approved dependencies via network policy/firewall.
- Have connect/response timeouts, connection pool, and bounded retry.
- Do not automatically follow redirects carrying tokens/Client secrets to unauthorized hosts.
- Pin a trust domain for AS identity to avoid DNS rebinding/SSRF.

### 11.2. mTLS termination

If mTLS terminates at the API Gateway or service mesh, you must know which component **actually** inspects the peer client certificate and creates the signed/trusted identity context. An X-Client-Cert header sent by the Client itself is not proof of mTLS.

### 11.3. Certificate rotation

Canary new trust/old trust within an approved window; alert before cert expiration; do not make liveness probes depend on AS TLS and cause mass Pod restarts during an AS incident.

### 11.4. DNS and load balancing

The AS endpoint may use an HA service. Test DNS changes, stale pooled connections, failover, and retry. Never silently send bearer tokens and Client secrets via HTTP 302/307 to an arbitrary host.

### 11.5. Certificate pinning requires planning

Pinning can increase security but causes outages during rotation. Use only when the threat model requires it and there is multi-key overlap, emergency rotation, and monitoring.

### 11.6. Network isolation does not replace caller authentication

Firewall/mesh only limits reachability; RS caller credentials and authorization at the AS introspection endpoint are still required.

## 12. Strict token profile: active, audience, exp, and token class

The AS may return active=true for a valid token in the AS namespace, but the token is not necessarily usable for the **current Resource API**.

### 12.1. Acceptance conditions

~~~text
Accept token at orders-api iff:
  trusted AS confirms active=true
  AND token class is accepted access token
  AND audience includes orders-api
  AND current time is inside accepted token lifetime
  AND sender binding is satisfied if profile uses it
  AND verified metadata freshness is within budget
THEN:
  evaluate required scopes + domain authorization
~~~

### 12.2. Profile is not RFC 7662 default specification

RFC 7662 does not require every AS response to include aud/exp/iss. If orders-api needs them, the AS–RS private profile must specify the format; missing required fields must fail closed. Do not assume Spring's default introspector automatically enforces all custom audience, exp, token class, and tenant conditions.

### 12.3. Audience

The RS checks the exact allowlisted resource ID (e.g., orders-api); a token intended only for payments-api must be rejected, even if the scope string looks right. If aud is a list, define profile semantics for resource-bound scopes.

### 12.4. Expiration

- Compare exp against a server-controlled Clock.
- now >= exp means the token is expired according to the profile.
- Synchronize RS/AS clocks with NTP/chrony, and monitor drift.
- Leeway, if any, must be bounded and risk-reviewed.
- Cache must not outlive accepted token expiration.

### 12.5. Java strict wrapper (Servlet) — checking aud and exp

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class StrictOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector remote;
    private final Clock clock;

    public StrictOrdersIntrospector(
            OpaqueTokenIntrospector remote, Clock clock) {
        this.remote = remote;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            remote.introspect(token);

        Object audience = principal.getAttribute("aud");

        boolean audOk = "orders-api".equals(audience)
            || (audience instanceof Collection<?> values
                && values.contains("orders-api"));

        if (!audOk) {
            throw new BadOpaqueTokenException(
                "Token profile rejected");
        }

        Object exp = principal.getAttribute("exp");
        Instant expiresAt;

        if (exp instanceof Instant instant) {
            expiresAt = instant;
        } else if (exp instanceof Number seconds) {
            expiresAt = Instant.ofEpochSecond(
                seconds.longValue());
        } else {
            throw new BadOpaqueTokenException(
                "Token profile rejected");
        }

        if (!clock.instant().isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Token profile rejected");
        }

        // Separate policies must validate token class, issuer,
        // tenant and sender binding if the AS-RS contract requires.
        return principal;
    }
}
~~~

**Limitations:** The example only enforces aud and exp, and is **not** a complete token-class/issuer/DPoP/mTLS validator. The delegate must itself verify active via the AS. Test converted claim types, malformed data, and expiration boundaries with Clock.injected. Do not log raw tokens or metadata in exceptions.

### 12.6. Bean wiring

~~~text
TrustedRemoteIntrospector
  -> StrictOrdersIntrospector
      -> BoundedPositiveCacheDecorator (optional)
         -> effective SecurityFilterChain
~~~

**Decorator order matters:** placing cache before/after the strict wrapper changes which checks run on a cache hit. The cache must hold verified evidence, enforce hard TTL/exp/context, and not bypass aud or policy updates. With multiple beans, avoid circular dependencies and ambiguity between @Primary/@Qualifier; integration tests verify exactly which instance the chain uses.

### 12.7. WebFlux

The reactive wrapper implements ReactiveOpaqueTokenIntrospector and returns Mono<OAuth2AuthenticatedPrincipal>. Do not use synchronous remote calls/Mono.block on the event loop. Pure validation logic for aud/exp can be reused.

## 13. Scope and HTTP/method authorization

Spring Security typically converts granted OAuth scopes into authorities prefixed with **SCOPE_**.

### 13.1. Rule mapping

| Method/route | Scopes required | Domain check |
|---|---|---|
| GET /api/orders/{id} | orders:read | Tenant + owner |
| POST /api/orders | orders:write | Tenant create permission |
| PATCH /api/orders/{id} | orders:write | Editor permission |
| POST /api/orders/{id}/cancel | orders:cancel | Owner + cancellable state |
| GET /api/orders/export | orders:read **AND** orders:export | Export approval |
| DELETE /api/orders/{id} | orders:delete | Admin approval |
| Unknown /api/** | Deny | No fallback |

### 13.2. Exact-match scope names

Wrong:

~~~java
authority.getAuthority().startsWith("SCOPE_orders:");
~~~

Right:

~~~java
"SCOPE_orders:cancel".equals(authority.getAuthority());
~~~

Do not allow orders:cancel-preview or orders:read to match orders:cancel.

### 13.3. AND vs OR

- hasAnyAuthority uses **OR**, e.g., read OR audit.
- Export requires read **AND** export; use a combined AuthorizationManager or @PreAuthorize:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
  + "hasAuthority('SCOPE_orders:export')"
)
public ExportResult exportOrders() {
    // Still enforce tenant and domain permissions.
}
~~~

Enable @EnableMethodSecurity on Servlet and @EnableReactiveMethodSecurity on WebFlux, and invoke through a Spring-managed proxy; use reactive return types when using reactive method security.

### 13.4. Route matcher ordering

GET /api/orders/export can match /api/orders/**. The specific rule must come first, and tests must verify read-only/export-only tokens cannot bypass the AND requirement.

### 13.5. Policy versioning

When changing scope→permission mappings, record the policy version, roll out synchronized with AS grant changes, and invalidate/re-map caches if cached authorities contain old mappings.

### 13.6. HTTP 403 when missing permission

A valid token missing the required scope typically returns 403 Forbidden and may include Bearer error="insufficient_scope" per RFC 6750. Do not return 401 invalid_token if the token has already been verified valid and is only missing a scope.

## 14. Tenant, subject, and object ownership

### 14.1. Scope does not grant access to every row

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "tenant_id": "alpha",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

tenant_id is profile-specific metadata, not a required RFC 7662 field.

### 14.2. BOLA example

Token user-42 of tenant Alpha has read scope and calls GET /api/tenants/beta/orders/987. The domain must deny; path beta does not prove permission.

### 14.3. Do not trust Client header as a grant

X-Tenant-ID: beta sent by the Client is only the requested tenant. Verified tenant grants must come from the AS or trusted domain policy. The row's tenant in the database must also be checked.

### 14.4. Example domain check

~~~java
if (!verifiedActor.canAccessTenant(requestedTenant)) {
    throw new AccessDeniedException("Denied");
}

Order order = repository
    .findByIdAndTenantId(orderId, requestedTenant)
    .orElseThrow(OrderNotFoundException::new);

authorizationPolicy.requireCanView(
    verifiedActor, order);
~~~

Types/methods are application-defined. Do not forget ownership/delegation within the same tenant.

### 14.5. 403 vs 404 concealment

You may return 403 or 404 to conceal object existence according to policy. Domain denial does not equate to missing_scope. Test that responses do not leak object/tenant data and have no side effects.

### 14.6. Multi-AS routing

If there are multiple AS/tenant issuers, do not select the AS solely based on a self-declared string from the Client or an untrusted raw opaque token. A trust mapping/routing allowlist per deployment profile is required, so an AS-A token is never accepted under AS-B context.
## 15. Expiration, nbf, lifecycle, and token revocation

### 15.1. exp may be absent in RFC 7662 introspection

If the profile requires exp, missing that field must be rejected. If the AS only manages lifetime server-side and does not return exp, there must be a documented policy on another max age/freshness; do not fabricate a far-future exp to cache.

### 15.2. nbf and iat

The AS may send not-before and issued-at per token profile. If processing nbf, check that now < nbf is not yet valid. iat helps assess token age when policy requires it, but does not by itself prove authenticity.

### 15.3. Access token and refresh token

Refresh tokens are used with the token endpoint to request a new access token per grant; OIDC ID tokens are for Client identity context. Resource APIs must not accept these two types as access tokens just because they have scopes/claims.

### 15.4. Revocation

AS revoking a token can make introspection return active=false. However, an RS with a positive cache may still hold the old state during the hard TTL. RFC 7009 has no magic that makes all RS caches automatically invalidate immediately.

### 15.5. Rotation

A new access token has separate state/permissions from the previous access token. Do not cache by sub/client_id such that two different tokens borrow the same authorities.

### 15.6. Clock monitoring

Large NTP drift affects exp/nbf/DPoP iat, audits, and TLS certificate validity. Monitor sync status and decide to fail closed when the clock is untrustworthy per security policy.

## 16. Sender-constrained access tokens: DPoP and mTLS

### 16.1. Plain Bearer

Anyone who obtains a Bearer token can present it to the RS during its usable window. TLS, token handling, short lifetime, revocation, and no-logging are critical; there is no proof-of-possession mechanism to distinguish the token holder.

### 16.2. DPoP-bound token

RFC 9449 allows binding an access token to a public key via confirmation metadata such as cnf.jkt. The RS must check:

- Authorization scheme and DPoP proof header match the profile.
- Signed proof JWT signature and public JWK.
- htm/htu match the HTTP method/target URI.
- ath hashes the exact presented access token.
- iat within the freshness window, jti unique/replay cache.
- nonce if required by the profile.
- cnf.jkt matches the proof public key.

A token with orders:read must still be rejected if the DPoP proof is invalid.

### 16.3. mTLS-bound access token

RFC 8705 can use cnf.x5t#S256 to bind a token to a client certificate. The RS checks the certificate from the trusted TLS session, and **never** trusts an arbitrary X-Client-Cert from an Internet caller.

### 16.4. Cache hit does not exempt proof

AS-verified token metadata can be cached, but **every request** with a sender-bound token must still prove possession of the right key/certificate; DPoP jti replay must be detected even on a cache hit.

### 16.5. Spring default opaque does not automatically guarantee DPoP

Do not assume the default oauth2ResourceServer opaqueToken configuration performs full DPoP proof or mTLS token binding. Middleware/AS–RS contract/profile and dedicated tests are required.

### 16.6. Distinguish RS→AS mTLS

mTLS for the RS to authenticate when calling the introspection endpoint is caller authentication, **different** from the Client→RS certificate-bound access token mechanism.

## 17. Introspection remote-call budgets, timeouts, and pool

### 17.1. Why timeout is mandatory

Every cache miss must call the AS before granting Authentication; a hanging AS call can hold a Servlet thread or reactive chain, increasing p95/p99 latency and queue/backpressure.

### 17.2. Deadline model

~~~text
Gateway request deadline
  > RS authentication + authorization + domain + response budget

RS authentication budget:
  AS connect + response wait + bounded retries + backoff
  <= allocated RS validation deadline
~~~

Due to network jitter, DNS, TLS handshake, and connection-pool queue, margin must be reserved. Do not only set read timeout while omitting pool-acquire/connect/total deadlines.

### 17.3. Illustrative figures, not defaults

~~~yaml
example_budgets:
  api_deadline_ms: 2000
  authn_total_budget_ms: 700
  as_connect_timeout_ms: 150
  as_response_timeout_ms: 400
  additional_retries_max: 1
  backoff_initial_ms: 40
  as_total_time_ms: 700
~~~

Do not apply directly: if two attempts of 550ms each plus backoff already exceed 700ms; the implementation must compute **remaining deadline** and stop on time. Choose values from actual AS latency distribution and SLOs.

### 17.4. Connection pool

- Max connections per AS host/zone.
- Keepalive and idle timeout per AS/proxy support.
- Max pending acquisition and bounded wait.
- Test stale pooled connections after failover/DNS rotation.
- Monitor pool queue wait, connection errors, AS HTTP time.
- Do not use debug interceptors that record bearer/Client credentials.

### 17.5. Servlet and WebFlux

Servlet clients block worker threads → thread/circuit/bulkhead capacity. WebFlux needs a reactive client and must not call Mono.block() on the event loop. Use the right timeout APIs per Spring/BOM; do not assume spring.security.oauth2.resourceserver.opaquetoken.* provides all timeout properties out of the box.

### 17.6. Retry must consider idempotency and AS contract

Introspection is usually a read-only query via POST; retrying transport errors may be reasonable when the AS contract allows it, but never retry active=false or missing scope. Limit retries/budget to avoid amplification when the AS is already overloaded.

## 18. Authentication error vs validation unavailable

### 18.1. Production error taxonomy

| Situation | Evidence | Reasonable outcome |
|---|---|---|
| Missing Bearer token | Credential absent | 401 challenge |
| Malformed token presentation | Invalid request form | Reject per RFC 6750 |
| AS active=false | Authoritative invalid state | 401 invalid_token |
| Expired/revoked | Token invalid per verified policy | 401 invalid_token |
| Wrong audience/class | Token unusable for RS | Reject, usually 401 per token profile |
| Token valid, missing scope | Authorization deny | 403 insufficient_scope |
| Valid scope, wrong tenant/owner | Domain deny | 403 or 404 concealment |
| AS timeout/TLS/429/5xx | No authoritative new state | Fail closed; infrastructure error mapping |
| AS 401/403 RS caller | Caller auth/permission failure | Fail closed, ops alert |
| Cache backend down | Cannot access cache | Fresh AS call if safe, or fail closed |

### 18.2. Wrong: every exception becomes invalid_token

An AS timeout is not active=false. If you map 401 invalid_token for a dependency outage, the Client may refresh/re-login futilely. Use typed errors according to the trust boundary.

### 18.3. Worse: fail-open

~~~java
try {
    return remote.introspect(token);
} catch (Exception ex) {
    return defaultAuthenticatedPrincipal();
}
~~~

Never grant Authentication from a catch-all. A principal cached by subject is also not proof for a new raw token.

### 18.4. 503 is an option per API contract

The RS can return HTTP 503 when unable to validate due to an AS outage, but Spring Security does not by default map all introspection exceptions to 503. Typed authentication error handling in the security filter/entry-point for Servlet/WebFlux and integration tests with raw Bearer tokens are required.

### 18.5. AS HTTP 200 active=false is a dependency success

Metrics and traces must record AS call success, token invalid. AS HTTP 401 due to wrong caller credentials belongs to integration failure, not end-user insufficient_scope.

### 18.6. Safe exception reporting

Do not log full HTTP headers, introspection POST bodies, Client secrets, or stacktraces containing tokens. Only record category, static AS ID, request ID/trace ID, status, and bounded duration.

## 19. Retry, circuit breaker, bulkhead, and backpressure

### 19.1. Classification of retryable errors

| Outcome | Retry? | Explanation |
|---|---|---|
| AS active=false | No | Authoritative token invalid |
| Valid token missing scope | No | Repeating AS call does not change grant |
| HTTP 401/403 caller credential | Do not auto-retry many times | Must fix config/rotate secret |
| HTTP 429 | Can be bounded per Retry-After/capacity | Avoid exceeding AS quota |
| HTTP 500/502/503/504 | Can be bounded | If budget remains |
| Connect/read timeout | Can be bounded | But AS overload easily causes retry storms |
| TLS trust error | Usually no | Do not try to bypass TLS or route arbitrarily |
| Invalid AS JSON | Do not blindly retry | Needs contract alert |
| Circuit open | Do not send remote | Fail closed if no verified cached state |

### 19.2. Circuit breaker

The circuit breaker can open when the dependency failure rate is high. When open, the RS does not make new AS calls; tokens without cached verified state must be rejected as **validation unavailable**, and must not receive a default principal.

### 19.3. Bulkhead

Limit concurrent AS introspection requests per tenant/AS pool. An attacker can send countless random unique tokens → cache miss for all of them; per-token single-flight does not help a unique-token flood.

### 19.4. Retry storms

If 100 RS replicas all retry 3 times during AS HTTP 503, the request rate to the AS can surge sharply. Use jittered backoff, max attempts, circuit/bulkhead, global quotas, and load shedding.

### 19.5. Backpressure in WebFlux

Reactive code can build unbounded queues when the AS is slow. Use concurrency limits and bounded waits, and cancel properly when the Client deadline ends; do not block the event loop.

### 19.6. Do not confuse retry policy with HTTP client response 403

A Client receiving 403 insufficient_scope should not infinitely refresh tokens or spam the AS; that is authorization policy, not a transient infra failure.

## 20. Introspection positive cache: performance vs security

### 20.1. What is the cache used for?

The RS reuses **already-verified active/metadata** for a short period to reduce latency and AS load. The cache can live in-memory in the application, in a shared cache, or at the gateway; every location requires its own security controls.

### 20.2. TTL bounding equation

~~~text
positiveTTL = max(0, min(
    configuredPositiveMaxTTL,
    tokenExpiration - now - safetyMargin,
    approvedRevocationLagBudget
))
~~~

This is a model; it must be executed properly for missing/invalid exp, overflow, and Clock drift. Without an exp contract, do not arbitrarily use a long TTL.

### 20.3. Hard TTL, not infinite sliding

If a cache uses expireAfterAccess extending after every request, a hot token can retain old authorities indefinitely after revocation. Use a **hard security freshness deadline** from the time of verified introspection; cache eviction policy can be independent but must not extend hard TTL.

### 20.4. Positive cache and negative cache

- Positive cache: store only state verified by the AS as meeting the full profile.
- Negative cache: can be short and bounded when AS returns authoritative active=false; consider token reuse/AS state changes.
- **Do not negative-cache AS outage/timeout as active=false**.
- Do not cache AS caller 401/403 responses as Client invalid-token state.

### 20.5. Cache entry does not mean authorization allow

A cached principal with orders:read must still pass required scope and tenant/ownership/domain checks on the current request. A policy version change may require invalidating/re-mapping cached authorities.

### 20.6. Cache storage and memory

Keep entries small with bounded size and eviction; check whether raw tokens are stored as keys in heap dumps/diagnostics. An HMAC-derived opaque fingerprint as key can reduce raw token exposure but is still sensitive correlation material; do not log fingerprints. All cache data containing PII/scopes requires TTL/RBAC/compromise review.

### 20.7. Distributed cache

A shared cache improves hit ratio but increases network hops, compromise blast radius, and tenant/AS key-mixing risk. Do not assume Redis is automatically better than local Caffeine; choose based on QPS/TTL/risk and test cache outage policy.

## 21. Cache key partitioning and authority isolation

### 21.1. Bad key

~~~text
Bad:
  key = sub
  key = client_id
  key = tenant_id

Problem:
  T1: same sub, scope=orders:read orders:cancel
  T2: same sub, scope=orders:read
  T2 may inherit T1 cancel permission.
~~~

### 21.2. A controlled key structure

~~~text
tokenFingerprint = HMAC-SHA256(cacheKeySecret, rawOpaqueToken)

cacheKey = unambiguousEncode(
    trustedASIdentity,
    rsIntrospectionCallerIdentity,
    resourceAudience,
    tokenProfileVersion,
    policyMappingVersion,
    tokenFingerprint
)
~~~

All context fields must come from trusted config/validated routing, not from arbitrary request headers. The HMAC key must be protected and rotated on schedule; do not put fingerprints/tokens into logs, traces, or metrics labels.

### 21.3. Two-token isolation tests

T1 and T2 with the same sub but different scopes: T2 must not get cancel from T1. Same Client with different tenants/ASes must also never share attributes or authorities.

### 21.4. Single-flight

Multiple concurrent requests with the same token and cache miss can coalesce into one remote introspection load **per instance**, avoiding stampedes. Test cancellation, leader timeout, followers, and ensure responses are not shared across different cache keys.

### 21.5. Multi-replica limitations

Local single-flight does not coalesce across the whole cluster. 20 replicas with cold caches can still generate 20 AS calls. Use AS capacity planning, jitter, bounded retries, and cautious shared cache if needed.

### 21.6. Cache invalidation on trust events

Secret compromise, policy mapping change, audience change, AS migration, or revoke campaigns may require invalidating affected partitions. Do not rely solely on TTL when risk level is high; build a targeted purge/flush runbook.

## 22. Revocation propagation and testing bounded stale acceptance

### 22.1. Illustrative timeline

~~~text
t=0   AS introspection: active=true, scope=orders:cancel.
      RS caches positive entry for hard TTL 6 seconds.
t=2   AS revokes token.
t=3   RS cache hit may still allow cancel under approved risk budget.
t=6   Cache entry expires.
t=7   New request must introspect.
      AS active=false -> RS denies; no domain side effect.
~~~

This is accepted eventual consistency **only when** the security risk budget permits. High-risk endpoints may require no cache or a shorter TTL.

### 22.2. Do not promise instant revocation if cache is enabled

SLA/UX and incident runbooks must clearly state worst-case propagation delay and cache flush strategy. Test with a fake Clock/Ticker to measure after hard TTL. Do not treat AS revoke API success as proof that all RS instances have stopped immediately.

### 22.3. Scope downgrade differs from full token revocation

The AS may change permissions or issue new tokens under grant policies. An already-issued old token may continue carrying old scopes until expiration/revocation. To reduce permissions early, there must be an AS revoke or corresponding RS policy/data-level check.

### 22.4. High-risk operations

For money transfer, key rotation, account deletion, and data export, consider fresh introspection or additional authorization controls, because the risk of stale grants can be high.

### 22.5. Outage after cache expiration

AS unreachable at t=7 → no fresh verified state. Do not extend stale cache to serve high-risk requests. Fail closed and report validation unavailable.

### 22.6. Mandatory revoke-lag measurement

Run synthetic revoke probes in staging/prod-approved test tenants, measuring the time from AS revoke to RS denial against policy. Do not use production customer tokens or leak raw tokens in test artifacts.
## 23. Secret management and credential rotation in production

Introspection Client credentials are **machine credentials of the RS**, not tokens sent by the API Client. Leaking them can allow an attacker to probe introspection metadata or abuse caller permissions per AS policy.

### 23.1. Preferred secret sources

- Cloud secret manager/enterprise vault with workload identity and RBAC.
- Kubernetes Secrets encrypted at rest and restricted by RBAC; do not assume base64 Secret is encryption.
- CSI Secret Store or sidecar injector if suitable for the platform.
- Short-lived Client authentication credentials/certificates when supported by the AS.

### 23.2. Do not commit secrets to Git

Avoid:

~~~yaml
# ANTI-PATTERN — NEVER COMMIT
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-secret: "real-production-secret"
~~~

Right direction: placeholder/env or secret mount, with values provided by the secret manager after deploy.

### 23.3. Access scope

- Runtime only has permission to read secrets of its own service and environment.
- CI/CD deployer should not by default be able to view plaintext secrets if a reference mechanism exists.
- Do not allow arbitrary developers to export prod Secrets or open Actuator env/configprops.
- Debug/heapdump/logging must not capture secrets.
- Audited access and rotation SLAs for credentials.

### 23.4. Hot reload vs rolling restart

If the application reads secrets at startup, rotation requires a rolling restart or a tested reload mechanism. Do not assume changing a Kubernetes Secret mount/env makes every running Java process automatically refresh credentials; env is typically fixed from process start.

### 23.5. Rotation playbook

~~~text
Provision new secret at AS
 -> grant temporary overlap if AS supports
 -> update secret manager version
 -> deploy canary RS replica
 -> verify introspection caller success/failure metrics
 -> roll remaining replicas
 -> revoke old secret
 -> check old secret no longer works
 -> remove old copies/support artifacts
~~~

If the AS does not support overlap, a cutover procedure with a clear rollback/short outage budget is needed.

### 23.6. Emergency secret compromise

- Isolate the leak source and access to telemetry/CI.
- Rotate or revoke RS caller credentials.
- Check whether any access tokens/refresh tokens were also leaked and need separate revocation.
- Check positive cache holding verified token state and AS caller trust domain.
- Monitor AS unauthorized caller attempts and approve incident communications.

### 23.7. Configuration fingerprint does not replace access control

Record secret version/reference IDs in a controlled way to know which rollout uses the new secret; do not publish hashes of low-entropy secrets or metadata sufficient for offline attacks.

## 24. Kubernetes deployment baseline for Resource Server

Kubernetes does not provide OAuth security by itself. It helps deploy workloads with liveness/readiness, secret injection, NetworkPolicy, and controlled rollouts.

### 24.1. Deployment skeleton

~~~yaml
# MINIMAL ILLUSTRATION: adapt API server, namespace and platform controls.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      # Set automountServiceAccountToken according to actual
      # workload identity integration; avoid needless mounting.
      containers:
        - name: orders-api
          image: registry.example.vn/orders-api@sha256:REPLACE_WITH_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: OAUTH_INTROSPECTION_URI
              value: https://auth.internal.example.vn/oauth2/introspect
            - name: OAUTH_RS_CLIENT_ID
              value: orders-resource-server
            - name: OAUTH_RS_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              cpu: "1500m"
              memory: 768Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
~~~

This sample **does not run out-of-the-box on every cluster**: the image digest is a placeholder, readOnlyRootFilesystem may require emptyDir mounts for writable directories, and serviceAccount/RBAC and probes must suit the app. No real Secret object is included in this lesson.

### 24.2. Do not hardcode secret values

secretKeyRef is only a reference; the Secret still needs encryption-at-rest, RBAC, and lifecycle/rotation. If using CSI/Vault/workload identity, change the injection method according to platform security policy.

### 24.3. Probes should not call the AS every time

- **Liveness:** the app process is alive and processing the event loop/thread pool; it should not depend on AS health to avoid restart storms during an AS outage.
- **Readiness:** the Pod is ready to serve requests per local prerequisites. Whether to check AS dependency health must be weighed carefully to avoid marking the entire pool unready during temporary AS errors.
- **Startup:** the application completes necessary initialization before liveness/readiness take effect.

If the AS is down, requests needing fresh introspection will fail closed; restarting 100% of Pods does not fix the AS.

### 24.4. Health endpoint security

Expose liveness/readiness only to kubelet/internal plane; do not make full health details or Actuator environment/config properties public. With multiple SecurityFilterChains, ensure /actuator/** does not accidentally fall under permitAll.

### 24.5. PodDisruptionBudget and topology spread

Distribute replicas across zones/nodes with a PDB aligned to availability goals. A single-node cluster cannot achieve multi-zone availability even with 3 Pods.

### 24.6. NetworkPolicy / service mesh

NetworkPolicy can restrict pod ingress/egress by labels/namespaces/IPs, but standard Kubernetes NetworkPolicy **does not match FQDNs**. If the AS is external, use an egress gateway, firewall, CNI policy, or service mesh supporting domain-based allowlists; test DNS/TLS trust.

### 24.7. CPU/memory limits

The authentication path can spike CPU/memory during a random-token flood or slow AS. Load test heap, thread pools, HTTP connection pools, pending retries, and tracing exporter queues; resource values in the YAML are illustrative only.

## 25. API Gateway, CORS, WAF, and forwarded headers

### 25.1. Protect both external and internal paths

Do not rely solely on Gateway scope checks if the backend RS can be called directly. The RS must enforce exact token/profile/domain policies unless there is a documented, authenticated trusted-proxy architecture with non-bypass guarantees.

### 25.2. Authorization header forwarding

The Gateway must forward the Authorization header per policy, never log its value, and never inject arbitrary Bearer strings. Avoid header ambiguity, duplicate Authorization headers, and case-sensitive sanitizers being bypassed.

### 25.3. Forwarded identity headers

If the Gateway sends X-User, X-Tenant, or X-Scope, the RS must only trust them when there is an mTLS/authenticated hop and proxy stripping/replacement; the same headers sent by an Internet Client must be stripped. Prefer independent RS token verification if feasible.

### 25.4. CORS is not authentication

Browser preflight OPTIONS may not send a Bearer token; CORS must match allowed origins/methods/headers but does not grant access. Do not open Access-Control-Allow-Origin:* combined with credentials improperly or expose resources via misconfiguration.

### 25.5. 401/403 and WWW-Authenticate

If the frontend needs to read WWW-Authenticate on cross-origin responses, CORS may need Access-Control-Expose-Headers: WWW-Authenticate. Do not put raw tokens/sensitive scopes in error challenges; test browser behavior rather than just curl.

### 25.6. WAF 403 differs from Spring 403

An HTTP 403 may come from WAF/IP allowlist/CSRF/tenant domain. Observability must distinguish denial_source and request ID, not label every 403 as insufficient_scope.

### 25.7. Cache-Control for protected responses

Ensure shared proxies do not cache/mix private object responses across users/tenants. Cache-Control policy should match sensitivity; do not let the Gateway cache 200/403 by URL while ignoring Authorization.

### 25.8. Redirects, URLs, and token leakage

Do not accept access_token in URL query parameters if the API profile requires the Authorization header; query tokens are easily logged in analytics/referrers/proxies. Avoid redirecting from HTTP to HTTPS after a token has appeared in cleartext.

## 26. Logging and distributed tracing without leaking credentials

A secure production configuration must aid debugging without copying access tokens.

### 26.1. Safe structured event

~~~json
{
  "event": "oauth2_validation",
  "service": "orders-api",
  "route_template": "/api/orders/{id}",
  "request_id": "req-27af",
  "validation_outcome": "valid",
  "authorization_outcome": "deny",
  "deny_reason": "missing_required_scope",
  "policy_version": "orders-v4",
  "http_status": 403
}
~~~

### 26.2. Strictly avoid

~~~text
Authorization: Bearer <raw token>
Authorization: Basic <RS Client credential>
http.request.body: token=<raw token>
http.response.body: {full introspection JSON}
access_token=<token> in URL/query/log/trace
refresh_token, DPoP proof or private key
full user email, tenant membership list, customer record ID
~~~

### 26.3. Do not record token fingerprint as a metric label

An HMAC-derived token fingerprint can serve as an internal cache key, but is still a stable correlator and high-cardinality. Do not put it in tracing, Prometheus labels, or dashboard URLs.

### 26.4. W3C traceparent and baggage

traceparent is correlation metadata, not user authentication. Incoming baggage/tracestate from the Client is untrusted; do not propagate access tokens/user emails/tenant grants via baggage to the AS or vendors.

### 26.5. Minimum metric set

| Signal | Purpose |
|---|---|
| auth.validation.outcomes | valid/invalid/unavailable by route/service |
| auth.authorization.denied | missing_scope/tenant/owner |
| introspection.http.latency | AS p50/p95/p99 |
| introspection.http.errors | timeout, 429, 5xx, TLS, caller auth |
| introspection.cache.hit_ratio | Cache effectiveness and AS load |
| introspection.cache.expired | Fresh verification demand |
| bulkhead.rejected | Saturation |
| circuit.open | Dependency health |
| API HTTP p95/p99 | User-visible SLO |
| revoked-token probe lag | Freshness/revocation compliance |

Metric names are internal suggestions, not created by default by Spring/OTel. Attach route templates and stable low-cardinality dimensions; do not label by raw token/user/tenant ID.

### 26.6. Sampling does not replace metrics

Trace sampling can drop many 401/403s, so aggregate counters/histograms must be independent and complete at the designed level. Security audit data has its own pipeline and retention; do not treat sampled traces as complete audit records.

### 26.7. Collector and APM vendors

Disable capturing sensitive headers/bodies **at the source**; collector sanitization is defense-in-depth. Once a token enters an SDK buffer/collector/vendor, UI masking does not erase copies. RBAC, retention, region, export audit, and incident purge procedures must be defined.

## 27. Capacity planning: AS QPS, cache, and burst

### 27.1. Simple model

Assume the Resource API receives R requests/second and the cache miss rate is m:

\[
Q_{\mathrm{AS}} \approx R \times m
\]

This is an approximation assuming each miss generates one AS call. Retries, concurrent duplicate misses, and multi-replica cold starts make actual AS QPS potentially higher.

### 27.2. Numeric example

~~~text
API request rate: 2,000 requests/s
Verified cache hit ratio: 90%
Cache miss ratio: 10%

Estimated introspection: ~200 AS requests/s
If each miss retries once:
  worst-case AS calls could approach ~400/s
  during transient errors, before limits/circuit apply.
~~~

Capacity-plan for p95/p99/burst, not just averages. With a token spray, cache hit ratio can approach 0, driving AS load up to the number of requests admitted into the auth pipeline.

### 27.3. Little's Law concurrency (approximate)

~~~text
In-flight AS calls ≈ AS QPS × average AS response seconds

200 calls/s × 0.15 s ≈ 30 concurrent calls
~~~

When latency rises to 1 second, in-flight calls can rise to ~200 if QPS is not limited. Use connection pools/bulkheads/deadlines rather than increasing unbounded thread pools.

### 27.4. Cold start / rolling deployment

Simultaneous rollout across many replicas empties local caches, immediately spiking AS introspection QPS. Use gradual rollout, canary, and controlled connection pool warmup; do not pre-introspect user tokens from logs.

### 27.5. Cache churn and token entropy

With many short-lived unique tokens, cache hits are low and churn is high; a large cache size may not help. Measure the unique-token rate in aggregate, without logging token IDs to count.

### 27.6. Rate limit in front of the AS

The Gateway can limit per-IP/Client requests before the RS needs to introspect, but do not trust unverified client_id from tokens/raw requests to authenticate quotas. Multi-layer rate limiting + circuit breaker protect the AS from token spray.

### 27.7. SLO budget

SLOs for API latency/availability must separate:
- Cache-hit traffic.
- Cache-miss traffic.
- AS dependency availability.
- Security denial traffic (401/403 is not by default a server failure).
- Validation unavailable due to AS outage.

## 28. Canary rollout, blue/green, and policy migration

### 28.1. Why partial rollout is needed

Wrong audience, client secret, route matcher, truststore, or timeout can make all requests return 401/403/5xx. Canary reduces blast radius and provides telemetry for rollback.

### 28.2. Recommended sequence

1. Freeze versioned security config and the AS–RS contract.
2. Run unit/policy/AS HTTP stub tests.
3. Deploy one replica/canary with production-like AS trust.
4. Synthetic probe valid token, inactive token, wrong scope/audience.
5. Compare 401 invalid, 403 missing_scope, AS errors, and p95 signals against baseline.
6. Increase traffic in steps as guardrails pass.
7. Monitor cold-cache QPS, connection pools, auth errors, and memory.
8. Complete rollout, then revoke old creds per rotation plan.
9. On error, roll back code/config/policy together and check cache invalidation.

### 28.3. Policy migration requires AS coordination

For example, old orders:write is no longer enough to cancel; the new API requires orders:cancel. If the AS has not updated Client allowed/granted scopes, 403s will rise. Do not solve this by automatically mapping all write→cancel; a documented rollout/consent/grants migration is needed.

### 28.4. Time-bounded backward compatibility

If overlapping policies are needed, clearly decide on a sunset date and responsible owner. An indefinitely extended permissive compatibility rule defeats least privilege.

### 28.5. Rollback must not bypass security

Rollback restores a known-good policy but must never enable permitAll or skip audience validation. Prepare a security-reviewed last-known-good artifact/version.

## 29. Liveness, readiness, and degraded mode during AS outage

### 29.1. Define three health layers

| Layer | Question | Handling |
|---|---|---|
| Liveness | Is the JVM/WebFlux thread/event-loop still responsive? | Do not restart due to external AS outage |
| Readiness | Does the Pod meet local prerequisites to receive traffic? | Per traffic and reliability policy |
| Dependency health | Are AS/DB/cache responsive? | Metrics/alerts and load shedding |

### 29.2. During AS downtime

If the RS has verified positive cache entries with remaining TTL, some requests may still pass. Cache misses/expired tokens cannot be freshly verified and must fail closed. Fleet-wide readiness depends on policy; do not mark all Pods unready just because the AS is down and trigger a cascading outage.

### 29.3. External dependency health probes must have limits

Do not send real production tokens in health checks. Probe AS connectivity/caller authentication if a safe contract exists, rate-limited and not queried too frequently. A health check token in code/config is also a secret if it can grant access.

### 29.4. App startup with AS unavailable

The app can start in a degraded state with authn failing closed, or fail startup if initialization requires trusted config/credentials. Decide per reliability model; **never** default to permitAll when the AS is unreachable.

### 29.5. Hysteresis and alert thresholds

To avoid readiness flapping, use stable thresholds/circuit state per policy. AS health recovery must not cause the RS to accept an unverified token.

### 29.6. Planned AS maintenance

Coordinate capacity/failover windows, announce impact, minimize cold-cache rollouts, and test degraded-mode behavior in staging before maintenance.

## 30. Backup, disaster recovery, and operational boundaries

### 30.1. Separate RS from the AS security database

The RS may hold a short-lived verified cache; authoritative token state resides at the AS. Do not build a local long-lived token database to replace the AS without a specific trust/revocation design.

### 30.2. AS disaster recovery

- Have HA AS endpoints and a replica data consistency strategy.
- Synchronize revocation state/Client registrations across regions.
- TLS trust and caller auth work in the failover region.
- Test failover before an incident occurs.
- Do not arbitrarily redirect introspection bearer tokens to a region not on the allowlist.
- Set DR RPO/RTO and security rollback expectations.

### 30.3. Secrets DR

If the secret manager is unavailable, running RS instances may still hold credentials in memory; fresh Pods may fail to start. An availability strategy for secrets, rotation audits, and recovery is required without copying plaintext secrets into Git/config maps.

### 30.4. Cache in DR

A shared cache failover can leak cross-region/tenant data if key partitioning is flawed. Cache invalidation/hard TTL must remain intact across DR; do not let long-stale entries revive after restore.

### 30.5. Telemetry DR

When the APM/Collector fails, the RS must still enforce authentication and authorization. Exporter queues must be bounded, dropped telemetry must be metered, and the trace exporter must not block the request pipeline.

### 30.6. Restore testing

Test config/secret rehydration, AS caller auth, active/invalid tokens, current audience, cache expiry, and default deny—do not only test that the Pod returns 200 on /health.
## 31. Release gates: do not deploy configurations to production without testing

A production-like staging environment must verify both **authentication** and **authorization** with an AS stub/staging, TLS, policy, caching, and error mappings.

### 31.1. Test suite classification

| Test layer | Why needed |
|---|---|
| Unit policy | Exact scopes, AND/OR, audience/exp, tenant/owner rules |
| Spring Security Web/MockMvc | Request matcher, CSRF, 401/403, method-security enforcement |
| Raw Bearer integration | Goes through filter and real/controlled fake OpaqueTokenIntrospector |
| AS HTTP contract | POST form, caller auth, RFC 7662 active/scope metadata conversion |
| AS staging | Issuance/grant/real caller trust/rotate/revoke |
| Resilience/chaos | Timeout/TLS/5xx/429, retry, breaker, cache hard TTL |
| Deployment E2E | Gateway route, production-like TLS/network/secrets |
| Load/security | Introspection QPS, unique-token flood, cache stampede, tenant isolation |
| Observability | No raw token/Client secret in traces/logs, correct error taxonomy |

### 31.2. Golden positive path

~~~text
AS active=true, aud=orders-api, exp=future,
scope=orders:read, tenant=alpha
GET /api/tenants/alpha/orders/123 (owned)
=> HTTP 200 and expected data
~~~

### 31.3. Negative controls

~~~text
No Authorization:
  protected GET -> 401

AS active=false:
  protected GET -> 401 invalid_token

Valid but wrong audience:
  protected GET -> reject as invalid for RS

Valid but only read scope:
  POST cancel -> 403 insufficient_scope

Valid scope but tenant mismatch:
  protected GET -> 403/404, no cross-tenant data

AS timeout, cache miss:
  no verified principal; fail closed
~~~

### 31.4. Why 403-only tests are dangerous

A POST test may return 403 due to invalid CSRF rather than missing scope. With Spring tests, proper CSRF fixtures or a reviewed stateless profile are needed, and a positive control with cancel scope must pass. Check service/DB side effects.

### 31.5. Expiration boundaries

Test now before exp, equal to exp, and after exp; missing/wrong-type/large-value claims, and Clock drift. Do not use a fixed timestamp that happens to expire after a few months and makes CI flaky.

### 31.6. AS caller credential failures

Mock AS returning HTTP 401/403 when RS uses wrong client credentials. Test fail closed, without tagging end-user insufficient_scope; alert the right dependency failure class and do not leak credentials.

### 31.7. Reject raw debug instrumentation

Run a synthetic token/secret canary and assert it does not appear in logs, spans, traces, vendor exporter payloads, CI logs, or errors. If any secret appears, block release.

## 32. Pre-production AS contract and synthetic smoke test

### 32.1. An AS stub must return the right profile

~~~json
{
  "active": true,
  "sub": "test-subject",
  "client_id": "test-client",
  "scope": "orders:read orders:export",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Use synthetic tokens and test-only AS credentials. A fixed exp in year 2100 is only for testing parsing, **not** guiding production token lifetimes.

### 32.2. Check outbound requests

- RS sends POST to the exact introspection URI.
- Body is application/x-www-form-urlencoded with token value and optional token_type_hint.
- Caller authentication per the AS contract.
- TLS host/certificate validation in the integration suite.
- Valid Content-Type and response size limits.
- Redirects do not carry tokens/credentials to unknown hosts.
- HTTP status 200 + active=false is distinguished from HTTP 200 + active=true.

### 32.3. When scope mapping differs from expectations

Spring Security typically creates SCOPE_ authorities from the scope string. A custom mapper may forget conversion or grant overly broad roles. Test directly with the Spring introspection adapter; do not only test mockOpaqueToken/opaqueToken injection because the helper bypasses mapping from AS JSON.

### 32.4. Token type and audience profile

AS HTTP 200 active=true with aud=payments-api must fail at orders-api, even if scope=orders:read. Refresh/ID tokens must not work as access tokens at the RS. Test token class if the AS provides distinguishing profile metadata.

### 32.5. AS HTTP transport errors

Mock AS 429, 500, 503, bad JSON, timeout, TLS mismatch, and caller HTTP 401. Each case must prove no new principal, no business side effects, and the right typed dependency outcome.

### 32.6. Scope policy migration smoke

If a release changes orders:write→orders:cancel for POST cancel, staging must have simulated old/new tokens and test exact denied/allowed behavior before deployment; do not assume backward compatibility.

### 32.7. Limited synthetic prod probe

If the organization allows automated smoke tests in production, use a dedicated test Client/tenant with minimal grants, fixed allowlisted endpoints, no real mutations, low rate limits, clear auditing, and no storing test tokens in telemetry. Ensure test grants cannot access customer records.

## 33. Runbook: spike in 401 Unauthorized after deploy

### 33.1. Objective

Distinguish Client token errors from RS config/AS response errors without needing raw tokens.

### 33.2. Investigation steps

1. Identify affected routes/regions/policy version.
2. Check whether the Gateway forwards the Authorization header.
3. Inspect validation outcomes: missing/malformed/inactive/expired/wrong_audience.
4. If AS caller HTTP 401/403, check secret version/rotation and AS caller permissions.
5. If AS HTTP 200 active=false, investigate Client grants, token issuance, revoke campaigns, token class.
6. If wrong_audience rises, check AS audience issuance and RS expected resource config.
7. If expired rises, check AS token lifetime and host Clock drift.
8. Check non-secret release config checksum and rollout cohort.
9. Reproduce using a synthetic token on staging.
10. Never log/print real tokens to debug; use only safe request IDs/traces.

### 33.3. Signature: broken AS caller credentials

~~~text
Before deploy:
  AS introspection HTTP 200
  RS protected requests mostly success

After deploy:
  AS introspection HTTP 401
  Validation unavailable / caller_unauthorized
  Client protected requests fail closed
~~~

This is an **RS→AS machine authentication failure**, not proof that all user tokens are invalid. Roll back secret version/rotate per the approved playbook; never disable authentication.

### 33.4. Signature: token active=false

~~~text
AS HTTP 200 rate normal
AS response active=false rate rises
401 invalid_token rises
AS network p95 remains normal
~~~

Check token revocation, Client sending wrong token class/old tokens, AS policy, or issuer routing.

### 33.5. Do not use 401 rate alone as an SLO outage

Many random invalid tokens from scanners increase 401s, while the API is still enforcing security properly. Use an availability error budget that clearly defines 5xx, validation_unavailable, and synthetic success paths.

## 34. Runbook: 403 after policy rollout and tenant isolation

### 34.1. When missing scope spikes

- Review the new policy version and route matcher ordering.
- Compare AS-issued scopes with endpoint required scopes.
- Test AND/OR, exact SCOPE_ authorities, and method-security enabled.
- Check whether Client registration/grants were updated.
- Check cached principal mapping version/invalidation.
- Do not grant broader permissions just to reduce 403 counts.

### 34.2. When domain denials spike

- Did the scope check pass or fail?
- Did verified tenant/membership claims change?
- Does the domain repository still apply tenant-filtered queries?
- Did owner/delegation policy change?
- Do 403/404 responses leak object existence?
- Is there an alternate API action path bypassing object authorization?

### 34.3. 403 does not come only from Spring scope

WAF, CSRF, Gateway IP ACL, and CORS can make the frontend see 403/preflight failures. Distinguish deny sources via safe traces/request IDs and test positive controls.

### 34.4. Remediation

If the bug is in policy mapping, roll back to a known-good version or roll forward with a reviewed corrective rule. Never drop the audience check, and never use authenticated in place of required scopes.

### 34.5. Verification

Test read-only, write-only, cancel-only, wrong audience, wrong tenant/owner tokens, and no side effects on denied writes. Monitor metrics by route template and rule ID, never by raw token.

## 35. Runbook: AS outage, throttling, and cache pressure

### 35.1. Symptoms

~~~text
AS timeout/HTTP 429/5xx rises
RS validation_unavailable rises
cache_miss traffic is most affected
API p95/p99 increases
invalid_token rate may remain stable
~~~

### 35.2. Ordered actions

1. Classify AS DNS/TLS/latency/rate limit/caller credentials.
2. Determine affected blast scope (one AS, one region, one RS caller, all tenants).
3. Check retry amplification/circuit breaker/Bulkhead/connections.
4. Reduce unnecessary cache misses/token spray via rate limits if possible.
5. Scale/failover AS per documented HA policy.
6. Only use verified cache entries **within hard TTL and exp**; never extend stale entries.
7. Check whether health probes are causing a restart storm.
8. Never raise max positive cache TTL in an emergency beyond the revoke-lag budget.
9. Measure recovery: AS HTTP latency, error rate, cache hit/miss, and RS request success.
10. Record incident timeline and regression chaos tests.

### 35.3. Fail-closed choice

Requests without a valid verified state must not execute; the API can return 503 via custom error mapping, never defaulting to 403 missing scope or creating a fallback principal.

### 35.4. If token spray is the cause

Many random unique tokens drive cache miss ~100%; single-flight does not help. Protect with ingress quotas/AS-specific bulkheads, bounded rejections, and deny invalid tokens. Never log raw tokens to identify scanners.

### 35.5. Recovery validation

AS returning healthy is not enough; verify revoked/expired tokens are being rejected, cache policy TTL was not raised, Client retries do not create a second wave, and the RS caller secret is valid.

## 36. Runbook: token or Client secret leaked via telemetry

### 36.1. Risk

Debug HTTP middleware recording Authorization: Bearer or form POST /introspect sends tokens into APM/Collector, CI logs, or support exports. An RS caller Basic secret leak can allow an attacker to access AS introspection with the caller's permissions.

### 36.2. Assumed leak path

~~~mermaid
flowchart LR
    A["RS outbound introspection"] --> B["HTTP body/header capture"]
    B --> C["APM SDK buffer"]
    C --> D["Collector exporter queue"]
    D --> E["Vendor raw trace storage"]
    E --> F["Dashboard/support export"]
~~~

### 36.3. Handling sequence

1. Stop producer capture/sanitize code immediately.
2. Restrict access to sinks and block unnecessary exports.
3. Determine the exposure window and token/secret **class**, without putting raw values in tickets.
4. Evaluate revoking/rotating access/refresh tokens and RS caller secrets/private keys by exposure severity.
5. Check RS cached revocation lag and affected APIs.
6. Inventory SDK buffers, queues, dead-letter, vendor storage, backups, and exports.
7. Purge per permissions/retention with transparency regarding immutable/legal-hold limitations.
8. Use synthetic canaries to check the capture source and all sinks after the fix.
9. Add tests to CI and review access logs/vendor policies.
10. Document incident owner, containment, credential rotation, and verification.

### 36.4. Dashboard masking is not a purge

Hiding content in the UI does not guarantee removal from raw storage, exporter queues, or backups. Prioritize never collecting at the app/HTTP instrumentation layer; collector sanitization is defense-in-depth.

### 36.5. Do not turn an incident into an excuse to disable auth

If the RS caller secret is leaked, rotate it per plan; never let tokens pass without introspection just because the AS Client credential must be replaced. Safety and availability must be handled separately.

## 37. Production case studies: misconfigurations and consequences

### 37.1. Case A — payments-api token accepted at orders-api

**Context:** The AS serves multiple resources and issues the same scope name read. Orders RS checks only active=true and SCOPE_orders:read, omitting aud.

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

**Mistake:** The RS treats a token meant for payments-api as valid for orders-api. This is cross-resource token use, which can lead to unauthorized API access if grants conflict.

**Remediation:** The AS–RS contract requires aud to contain orders-api; strict wrapper checks aud on every fresh introspection, and cached state is also bound to the target resource and cannot be reused from payments-api. Test that tokens with matching scope but wrong aud are rejected. Do not use matching scope names as proof of resource identity.

**Lesson:** AS active=true is part of authentication, not a replacement for the validation profile; audience is a boundary.

### 37.2. Case B — AS outage, app extends cache, and revoked token still cancels orders

**Context:** RS caches active=true and orders:cancel for 10 seconds. AS revokes the token after 2 seconds, then AS suffers an outage. The implementation uses stale-while-revalidate without a hard security deadline.

~~~text
t0  AS active=true, orders:cancel. RS caches.
t2  AS revokes.
t10 AS unavailable; RS extends stale cache.
t30 Request POST cancel still accepted.
~~~

**Mistake:** The 10-second revocation-lag guarantee is violated. A leaked and revoked Bearer token can still perform operations.

**Remediation:** Hard TTL never extends on cache hits/AS outages; check exp, tenant, and scope against trusted state; no principal on expired entries. Improve AS HA, capacity, and token spray protection instead of failing open. Test with fake Clock/Ticker.

**Lesson:** Availability must never expand access rights beyond the risk budget.

### 37.3. Case C — Secret rotation breaks the entire API due to missing overlap

**Context:** AS disables the old introspection Client secret before the RS rolling update. All replicas still use the old credential; AS returns HTTP 401.

~~~text
AS caller auth HTTP 401 rises
RS token validation unavailable rises
No active=false evidence
Protected API requests fail closed
~~~

**Debugging mistake:** The application team assumed all user tokens were invalid and asked Clients to re-login. This does not fix caller authentication.

**Remediation:** Rotate using handshake/overlap if supported by the AS; canary the new secret before revoking the old secret. Deploy last-known-good config, add caller_unauthorized metric, and do not log secrets. Test rotation/runbooks periodically.

**Lesson:** AS caller credentials are machine identities with their own lifecycle, separate from end-user access tokens.

### 37.4. Case D — export endpoint shadowed by a general matcher

**Context:** GET /api/orders/export requires read AND export, but an earlier GET /api/orders/** rule only requires read.

~~~text
Token: SCOPE_orders:read
Request: GET /api/orders/export
Expected: DENY (missing export)
Actual with bad matcher order: ALLOW
~~~

**Remediation:** Place specific matchers before general matchers; enforce AND explicitly at the HTTP/method layer; unit + integration test export-only/read-only/combined tokens. Check owner/tenant and data classification before export.

**Lesson:** A syntactically valid configuration can still grant wrong permissions due to precedence.

## 38. Production configuration test matrix

| Scenario | Expected behavior |
|---|---|
| No Bearer token protected GET | 401 challenge, no AS call |
| Bearer malformed/multiple transports | Reject per RFC 6750 |
| AS HTTP 200 active=true and right profile | Proceed to scope/domain checks |
| AS HTTP 200 active=false | 401 invalid_token, no principal created |
| Expired token | Do not authorize even with scopes |
| Missing exp when profile requires it | Fail closed |
| Exp exact timestamp equals now | Reject per exp boundary |
| nbf in future when profile applies | Reject |
| Token class is refresh token | Reject at RS |
| OIDC ID token presented as access token | Reject |
| Token active but aud=payments-api | Reject at orders-api |
| aud missing when profile requires it | Reject |
| aud wrong type | Profile-invalid, no principal |
| Same string token from two AS namespaces | Do not share trust/cache across namespaces |
| Scope orders:read calls allowed GET order | Pass scope; domain still checks |
| Scope orders:read calls POST cancel | 403 insufficient_scope |
| Scope orders:cancel-other | Does not exact-match cancel |
| Scope orders:Cancel | Does not exact-match cancel if case-sensitive |
| Scope orders:* | Does not auto-wildcard |
| ROLE_ADMIN but missing required scope | Deny without explicit mapping |
| GET export read only | Deny due to missing export |
| GET export export only | Deny due to missing read |
| GET export read + export | Pass scopes, continue domain check |
| Unknown route/method | Default deny |
| Protected path misses SecurityFilterChain | Test must catch it |
| Actuator public configprops/heapdump | Block exposure |
| Tenant Alpha token on Beta path | Deny 403/404 |
| Token Alpha path Alpha, DB row Beta | Tenant-filtered query rejects |
| Right scope/tenant, wrong owner | Domain deny |
| Denied POST mutates order | Test FAIL: unauthorized side effect |
| Request with X-Scope: admin | Does not elevate authority |
| Request with X-Tenant-ID: beta | Does not self-grant Beta rights |
| Missing RS caller Client secret at startup | Startup/readiness fail safe |
| Plaintext HTTP AS URI in prod | Config validation rejects |
| AS URI from caller header | Reject SSRF/untrusted routing |
| Invalid AS TLS cert/hostname | No trusted connection |
| AS redirect to unknown host | Do not forward credential |
| AS caller HTTP 401 | Infrastructure failure, not user invalid |
| AS caller HTTP 403 | Infrastructure failure, not insufficient_scope |
| AS HTTP 429 | Bounded backoff/circuit; fail closed |
| AS HTTP 500/503 | Bounded retry/circuit; fail closed |
| AS timeout | No principal/new success |
| Invalid AS JSON/missing active | No principal, typed error |
| Connection pool exhausted | Bounded queue/capacity reject |
| Unique invalid token spray | Rate limits/Bulkhead |
| Many requests same token | Single-flight if configured |
| Cache hit within hard TTL | Use verified metadata per policy |
| Cache expired | Fresh validation required |
| AS revoked T but positive cache within budget | Behavior per documented lag |
| AS revoked T, hard TTL elapsed | Deny after revalidation |
| AS outage after TTL | Do not extend stale authority |
| Cache key = sub/client_id | Isolation test catches bug |
| Two tokens same user, different scopes | Do not borrow authority |
| Two tenants same Client, same scope | Do not borrow tenant |
| Cache exceeds token exp | Test FAIL |
| Cache sliding TTL extends indefinitely | Test FAIL |
| Scope policy version change | Re-map/invalidate verified cache |
| DPoP-bound token no proof | Reject |
| DPoP proof wrong ath/jti replay | Reject |
| mTLS-bound token wrong cert | Reject |
| RS→AS mTLS configured, no Client→RS binding | Do not treat access token as sender-bound |
| CSRF-on POST missing CSRF token | Rejected by CSRF, do not treat as scope |
| API Gateway drops Authorization | Protected RS does not anonymously allow |
| Gateway WAF 403 | Separate from OAuth missing_scope |
| Browser CORS preflight | Per origin/method policy, does not grant permission |
| API protected response cached shared | No user/tenant data leak |
| Rotation overlap success | Zero or bounded caller 401 spike |
| Rotation old credential revoked | Old no longer works |
| Wrong Secret version rollout | Canary rollback, no permitAll |
| Kubernetes probes AS outage | No liveness restart storm |
| AS cold-cache rollout | Bounded QPS and latency |
| Multi-zone AS failover | TLS/identity/active state intact |
| Secret manager unavailable on Pod start | Do not log/fallback to plaintext secret |
| Telemetry exporter unavailable | Does not alter auth decision |
| Logs contain Bearer token | Security test FAIL |
| APM POST introspection body captured | Security test FAIL |
| CI artifact contains RS Client secret | Security test FAIL |
| Alert metric has token ID label | Privacy/cardinality test FAIL |
| 401 inactive rises while AS healthy | Do not mistake for dependency outage |
| 403 missing_scope rises after policy deploy | Alert exact rule/policy version |
| AS timeout rises and validation_unavailable rises | AS/RS dependency incident |
| Production includes fake all-active test introspector | Release blocked |
| Rollback changes expected audience/grants | Validate compatibility before traffic |
| RFC/AS custom profile fields type drift | Contract test catches regression |
| High risk operation uses stale permission | Risk test enforces stronger policy |

### 38.1. Tests that are release blockers

Do not release without proving:
- Inactive/wrong-audience/expired tokens are rejected.
- Missing scope and wrong tenant/owner are denied.
- AS unavailable creates no principal.
- Secrets do not appear in telemetry.
- Positive cache never exceeds exp/hard TTL.
- AS caller authentication and TLS are not bypassed.
- Negative paths cause no side effects.
- Exact SecurityFilterChain/route matchers.

### 38.2. Testing across deployment boundaries

MockMvc/opaqueToken helpers with fake principals test HTTP scopes, **not remote introspection**. Raw Bearer headers + AS HTTP stubs test filters, caller auth, and conversion. Live/staging HTTPS tests trust/network; security controls require multiple layers.

### 38.3. Mutation tests

Try deliberately removing the audience check, changing AND to OR, removing the tenant DB filter, letting cache live by expireAfterAccess, disabling TLS hostname verification, or replacing anyRequest().denyAll with authenticated. The test suite must fail on every dangerous mutation.

## 39. Production readiness checklist

### 39.1. Contract and identity

- [ ] AS–RS RFC 7662 contract has owner/version.
- [ ] Introspection URI static allowlist, HTTPS only.
- [ ] Caller authentication method is verified.
- [ ] RS caller privileges are as minimal as possible.
- [ ] AS authorizes introspection per RS resource context.
- [ ] Required token metadata (aud/exp/type/tenant) is defined and tested.
- [ ] active=false, no-scope, missing-field behavior is clear.
- [ ] Audience exact match and resource isolation.
- [ ] Access token class verified; reject refresh/ID token use.
- [ ] DPoP/mTLS sender binding enforced if profile uses it.
- [ ] Multi-AS routing and tenant mapping do not depend on untrusted headers.

### 39.2. Spring Security policies

- [ ] Servlet uses HttpSecurity/SecurityFilterChain; WebFlux uses ServerHttpSecurity/SecurityWebFilterChain.
- [ ] App has Spring Boot/Spring Security BOM pinned and verified.
- [ ] Effective introspector bean/wrapper is verified via raw Bearer tests.
- [ ] Unknown routes/methods deny by default.
- [ ] API chains fully protect external/internal/admin paths.
- [ ] GET export matcher precedes GET general matcher.
- [ ] AND/OR scope semantics are tested.
- [ ] No prefix matching or implicit wildcards.
- [ ] @PreAuthorize method security enabled if used.
- [ ] Scopes do not replace domain tenant/owner policies.
- [ ] CSRF/CORS decided per browser/session threat model.
- [ ] 401/403/404/5xx mapping matches exact source.
- [ ] No auth side effects occur after deny.

### 39.3. TLS, secrets, and deployment

- [ ] No trust-all TLS or disabled hostname verification.
- [ ] AS TLS cert/CA rollover has a plan and alerts.
- [ ] AS redirects never send tokens/credentials to unknown hosts.
- [ ] Egress and ingress network policies follow trust zones.
- [ ] Client secrets/private keys not in Git, YAML values, or images.
- [ ] Secret-manager RBAC and audits are reviewed.
- [ ] Kubernetes Secret encryption-at-rest if used.
- [ ] Rotation has overlap/canary or documented cutover.
- [ ] Pods use non-root/least privilege/immutable digest when feasible.
- [ ] Actuator env/configprops/heapdump are not public.
- [ ] Liveness does not depend on external AS health.
- [ ] Readiness does not trigger restart/empty-pool storms during AS outage.
- [ ] Image/OS/CVE scanning and SBOM have release gates.
- [ ] Deploy has policy/config version and rollback artifact.

### 39.4. Performance, cache, and resilience

- [ ] AS connect/response/total timeouts have explicit deadlines.
- [ ] Connection pool/concurrency/queue bounded.
- [ ] Retries bounded, jittered, never retrying invalid tokens.
- [ ] Circuit breaker/Bulkhead fail closed.
- [ ] Cache hard TTL never exceeds exp/revoke-lag budget.
- [ ] No indefinite sliding positive TTL.
- [ ] Cache key per token + AS/caller/resource/policy context.
- [ ] AS timeouts not negative-cached as active=false.
- [ ] Cache invalidation/policy-version strategy in place.
- [ ] Unique-token flood/load tests in place.
- [ ] Cold-cache rollout QPS estimated and canaried.
- [ ] Sender-proof verification still runs on cache hits.
- [ ] AS multi-zone/DR failover tested.
- [ ] Token revoke propagation measured via synthetic lag probes.

### 39.5. Observability, compliance, and incidents

- [ ] 401 invalid_token separated from AS validation_unavailable.
- [ ] 403 missing_scope separated from tenant/owner/CSRF/WAF.
- [ ] AS caller HTTP 401/403 has a dedicated dependency alarm.
- [ ] AS latency, cache hit ratio, API p95 observed.
- [ ] Trace spans do not capture Authorization/POST introspection bodies.
- [ ] Never log raw access/refresh tokens, Basic secrets, DPoP proofs.
- [ ] Token fingerprints and arbitrary user/tenant/object IDs not used as metric labels.
- [ ] Collector/vendor retention/RBAC/data residency policy defined.
- [ ] Synthetic canary tests cover SDK/collector/exporter.
- [ ] Runbooks for 401/403/AS outage/secret leak reviewed.
- [ ] Incident revoke/rotate/purge limits defined.
- [ ] Release CI runs security regression suite.
- [ ] Risk owner signs off on TTL/revocation lag budget.
- [ ] Do not deploy if release blockers remain.

## 40. Practice questions and exercises

### 40.1. Theory questions

1. What does an opaque token Resource Server production configuration need beyond URI/Client secret?
2. Is AS active=true enough for an RS to allow an endpoint?
3. Does RFC 7662 require every response to contain aud/exp?
4. Why must a private AS–RS profile specify token class, aud, and exp?
5. When does an RS need a strict OpaqueTokenIntrospector wrapper?
6. Why does scope orders:read not allow orders:cancel?
7. Does hasAnyAuthority express AND or OR?
8. What is the significance of the ordering between GET /api/orders/export and GET /api/orders/**?
9. For an API with browser cookies, should CSRF be disabled just because the API accepts Bearer tokens?
10. What risk arises if no SecurityFilterChain matches a route?
11. What does AS caller HTTP 401 mean, and how does it differ from end-user invalid_token?
12. How does client_secret_basic differ operationally from private_key_jwt/mTLS?
13. Is an HTTPS URL sufficient if code disables hostname verification?
14. Why must raw tokens/client requests not choose the introspection URI?
15. How does audience mismatch differ from missing scope?
16. Is a Tenant ID in a request path a permission grant?
17. Can an opaque token be used like a refresh token at an RS?
18. How does token revocation relate to positive cache TTL?
19. How does hard TTL differ from sliding TTL?
20. How can caching keys by sub/client_id leak permissions?
21. Is an AS timeout proof that a token is inactive?
22. When is HTTP 503 reasonable for validation unavailable?
23. How can retrying AS HTTP 429 cause a retry storm?
24. How should an open circuit breaker handle unverified tokens?
25. Can same-token single-flight solve a unique-token spray?
26. Why should WebFlux not use Mono.block() in an auth filter?
27. When does mTLS on RS→AS not prove Client→RS sender binding?
28. Can a cache hit skip DPoP proof verification?
29. Why should a liveness probe not call the AS?
30. How can AS-dependent readiness cause a cascading outage?
31. Is Kubernetes Secret base64 encryption?
32. Why are overlap/canary needed when rotating RS Client secrets?
33. Why is a 403 response not automatically insufficient_scope?
34. What bug can Gateway caching of protected API responses cause?
35. How do you estimate AS QPS from API QPS and cache hit ratio?
36. Why is tailing raw Authorization logs in production dangerous?
37. What is the purpose of a synthetic canary leak test?
38. What is needed before rolling back a faulty security policy?
39. If the AS is down, can expired cache entries be extended to maintain uptime?
40. Which test result must halt a release immediately?

### 40.2. Exercise 1 — create a production configuration checklist

An API only has three properties: introspection-uri, client-id, and client-secret. Add:
- Required audience and strict exp profile.
- Deny-by-default scope/route policy.
- AS TLS trust, caller authentication, secret manager.
- Timeout/pool/retry/bulkhead budgets.
- Positive cache TTL and revocation budget.
- Logs/trace redaction, readiness/liveness, and rollback.

Explain why each setting must exist and what happens if it is missing.

### 40.3. Exercise 2 — design a strict audience validator

The AS has these tokens:

~~~text
T1 active=true, aud=orders-api, scope=orders:read, exp=future
T2 active=true, aud=payments-api, scope=orders:read, exp=future
T3 active=true, aud=orders-api, scope=orders:read, exp=past
T4 active=true, aud missing, scope=orders:read, exp=future
T5 active=false, aud=orders-api, scope=orders:read
~~~

Design unit/integration tests proving only T1 passes token profile checks; T2–T5 are rejected for the exact right reasons without relying on scope strings to accept wrong tokens.

### 40.4. Exercise 3 — configure timeouts for the AS

An API has a 1500ms request deadline, domain handler needs at least 500ms, and overhead is at least 100ms. Propose the remaining AS validation budget; choose connect/read timeouts, retries, and circuit limits so total time does not exceed budget. State assumptions and how to verify actual AS p95/p99; do not pick infinite numbers.

### 40.5. Exercise 4 — token revoke and cache

The AS confirms a token has cancel scope at t=0; RS positive cache hard TTL is 6s; the token is revoked at t=2s. Describe behavior at t=3/t=7, the case where AS is unavailable at t=7, and a test plan using fake Clock/Ticker. Explain the difference between accepted revoke lag and fail-open.

### 40.6. Exercise 5 — design a Kubernetes deployment

From the Deployment skeleton in section 24, describe how to:
- Inject AS URI, Client ID, and secret reference.
- Avoid exposing secrets in ConfigMaps/logs/Actuator.
- Create readiness/liveness decoupled from AS dependency.
- Apply serviceAccount/NetworkPolicy/TLS trust.
- Rolling update/canary and secret rotation.
- Test cold-cache AS QPS during rollout.

Do not create or submit real production Client secrets in the deliverable.

### 40.7. Exercise 6 — handle 401 after deploy

Assume AS HTTP 401 caller authentication spikes after a release, while AS HTTP 200 active=false stays unchanged. Write a runbook distinguishing Client invalid tokens from RS machine secret failures; state recovery/rollback and verification tests.

### 40.8. Exercise 7 — verify security regressions

Perform mutation tests in an isolated environment:
- Remove audience validation.
- Change AND scopes to OR.
- Remove tenant filter in repository.
- Change cache hard TTL to sliding access TTL.
- AS timeout returns a fallback principal.
- Enable debug HTTP Authorization body capture.

For each mutation, identify a test guaranteed to fail. Do not test against live production traffic.

### 40.9. Exercise 8 — design a production dashboard

Propose a dashboard with:
- API p95/p99 by route template.
- AS HTTP latency, 429/5xx/timeout/TLS.
- active=false vs validation_unavailable.
- 401 missing/invalid vs 403 missing_scope/tenant denied.
- Positive cache hit/miss/expiry.
- Introspection circuit/bulkhead metrics.
- Revocation lag probes.
- Trace sampling and no-token canary alerts.

Explain why metric labels must not contain raw tokens or arbitrary user/tenant IDs.

**Remember:** **Production configuration** of an OAuth 2.0 system using opaque tokens cannot stop at the three introspection properties. The RS must have a trusted AS–RS contract, TLS/caller credentials, strict profile acceptance (active, audience, expiration, token class/sender binding), scope and domain authorization, hard positive-cache freshness, bounded remote-call resilience, secrets rotation, network isolation, safe telemetry, and release/incident controls. When the AS cannot verify a new token, **fail closed**; when a token is valid but lacks scope, deny with proper HTTP semantics; when scope is sufficient but tenant/owner is wrong, still deny. A configuration is only ready when negative tests, rollback, canary, revocation lag, and no-credential-leak tests prove safe behavior.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access token, Client roles and OAuth flows.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, caller authentication, AS–RS introspection response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer Authorization, invalid_token and insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation implications.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource target and audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): caller mTLS and certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): proof of possession, sender binding, nonce and replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security baseline.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status, caching and resource responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): safe structured error response contracts.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OAuth2 introspection for Servlet stack.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): introspection in WebFlux.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matcher authorization rules.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize and Spring proxy enforcement.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): env variables, placeholders, configuration precedence.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health/readiness/metrics and exposure controls.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, security caveats and consumption.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network isolation constraints.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): deployment health semantics.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): safe instrumentation and traces.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): telemetry pipeline and processing.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, object access.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secrets storage, rotation, incident response.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging without credentials.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization and API risks.

**Version and scope note:** The Spring Security/Boot examples, Kubernetes manifests, cache formulas, and runtime policies are academic models and must be adjusted to the **exact Spring Boot/Spring Security BOM, AS introspection contract, workload platform, and security risk budget**. All timeout/TTL/CPU-memory/replica numbers are illustrative, not production defaults. Do not treat helper classes or bean skeletons as complete solutions for DPoP/mTLS, multi-AS, and secret rotation without testing against standards/AS profiles. This document was written in **STEP 4**; the specialist Content QA/refactor cycle in STEP 6 has not been performed.
