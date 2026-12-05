# Verifying Spring Boot Configuration

In an **OAuth 2.0 Resource Server** system, Spring Boot configuration is more than just a few lines in `application.yml`. An application can start up successfully yet **fail to validate access tokens properly**, or validate active tokens while **omitting audience, scope, data permissions, revocation latency, and Authorization Server error handling**. With **opaque access tokens**, this distinction is especially critical because the Resource Server (RS) normally **cannot read claims inside the token directly**: it needs to verify state via **token introspection (RFC 7662)**.

**Verifying Boot configuration** is the systematic verification that the layers **dependency → property binding → Spring Security filter chain → introspection → authorization → operations** match the security model. This lesson belongs to the **Spring Boot Configuration** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, connecting opaque token topics, JWT comparison, scope, audience, expiry, revocation, caching, and fault tolerance.

Examples focus on **Spring Boot using Spring Security on Servlet/Spring MVC**, with modern Spring Security Java DSL. Package names, beans, and certain APIs may change across Spring Security 6.x/7.x or corresponding Boot versions; consult the **documentation for the exact version locked by your project** before copying code. No configuration snippet here replaces integration testing on its own.

> **Security invariant:** **Successful startup does not mean the security configuration is correct.** You must prove that requests without a token are blocked, `active:false` tokens are blocked, valid tokens are accepted **only when** audience/scope/permissions match, and when the AS is unavailable the system **does not grant access automatically**.

## 1. What questions must Boot configuration verification answer?

A useful checklist should be separated into **four verification layers**:

| Layer | Questions to answer | Desired evidence |
| --- | --- | --- |
| **1. Initialization** | Are the dependencies and auto-configuration for **opaque Resource Server** correct? | Beans/filter chain created, no JWT/session conflicts |
| **2. Configuration** | Are `introspection-uri`, RS credentials, profiles, TLS, and property precedence correct? | Non-sensitive values verified; secret is present without being printed |
| **3. Authentication and authorization** | Do Bearer tokens pass through introspection, and are scope and audience checked? | 401, 403, and happy-path tests pass properly |
| **4. Operations** | How are AS timeouts, token revocation, stale caches, secret rotation, proxies, and logs handled? | Fault-injection tests, monitoring, runbooks, revocation SLO |

Frame verification questions in the form **one hypothesis → one test → one conclusion**. For example, “entered the introspection URI” does not prove Spring Security **actually calls that URI**; there must be an integration test verifying that an AS test stub receives the request.

### What is NOT sufficient evidence

- Console prints “Started Application” or the HTTP server opens a port.
- Health endpoint returns `200 OK`.
- A controller manually reads the `Authorization` header and prints the token.
- A MockMvc test using `with(opaqueToken())` returns 200, without testing a real AS.
- The AS returns HTTP 200 for introspection while code **does not check JSON `active`**.
- A request with a valid scope to an API **not belonging to `aud`** is still allowed through.

## 2. Architecture and trust boundaries to verify

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant GW as API Gateway / Proxy
    participant RS as Spring Boot Resource Server
    participant AS as Authorization Server
    C->>GW: HTTPS Authorization: Bearer opaque T1
    GW->>RS: Request tới upstream đáng tin
    RS->>RS: BearerTokenAuthenticationFilter
    RS->>AS: POST /introspect, xác thực RS caller
    AS-->>RS: active, scope, aud, exp, sub... theo policy
    RS->>RS: Tạo Authentication khi token hợp lệ
    RS->>RS: Kiểm audience + scope + quyền tài nguyên
    RS-->>C: API response / 401 / 403 / lỗi phụ thuộc
```

Verify **who trusts whom**:

1. The Client can present a token, but **cannot self-declare** a valid user ID, role, audience, or scope.
2. The Gateway must forward `Authorization` properly upstream, protect internal connections, and not log raw bearer secrets.
3. The RS trusts the **configured Authorization Server**, not an introspection URI sent by a caller in a header.
4. The AS authenticates/authorizes the **RS introspection caller**; it does not expose token metadata arbitrarily to the Internet.
5. The RS still performs **object-level authorization** on business data, rather than relying solely on `active:true`.

**Opaque token does not mean encrypted JWT.** Clients/RS do not rely on decoding a payload to extract permissions. The AS holds state and returns verified metadata per contract, which can be affected by caching/replication or the introspection caller's permission policy.

## 3. Checking dependencies: is Spring Boot actually in Resource Server mode?

With Maven, typical dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

This is an **illustrative POM snippet**, assuming the project uses matching Spring Boot dependency management; it is not a complete POM file. For reactive/WebFlux, follow the Security WebFlux documentation rather than copying Servlet configuration.

| Dependency check | Why it matters |
| --- | --- |
| Spring Boot and Spring Security have **compatible versions** | Avoids missing DSL/APIs and classpath conflicts |
| Appropriate Resource Server module present | Required for bearer authentication filter/provider |
| Spring Security module for OAuth2 opaque token present | Required for `OpaqueTokenIntrospector` and authentication integration |
| No unverified custom authentication libraries mixed in | A custom filter reading Bearer manually may bypass introspection |
| If needed for tests, add `spring-security-test` | MockMvc integration with Security context |
| If using Bean Validation to fail fast | Appropriate validation dependency needed; do not assume it is always present |

Do not force-add a JWT decoder and **automatically fall back to JWT** if opaque introspection fails. Accepting tokens across multiple profiles/issuers is a **security architecture decision** that requires independent verification for each token type.

**How to verify:** observe the actual beans/filter chain in a test application, run requests with no token and with a dummy token, and verify they go through the intended authentication flow. Merely having a library on the classpath **does not guarantee the filter chain is configured properly**.

## 4. Minimum property set: what must be checked in application.yml

In a Spring Boot Resource Server configured for opaque tokens, the core property group is:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

**Exact definitions:**

| Property | Meaning | What to verify |
| --- | --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | AS introspection endpoint URL | HTTPS, right issuer/tenant/environment, not taken from client |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | Identity of the **RS when calling introspection** | AS grants introspection permission to this RS |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | RS credential at the introspection endpoint | Injected safely; not hardcoded or logged |

In the example, `orders-api-introspection` is **different** from `client_id=sales-portal` that might appear in the metadata of a token issued by the AS. Confusing these two client IDs easily leads to authorization errors or secret leaks.

With a custom `OpaqueTokenIntrospector`, some properties may no longer be used automatically by Boot; verify **which bean is actually wired**. Do not treat the presence of a property as proof that a custom filter uses it.

### Common typos

```yaml
# SAI: viết nhầm nested key, Boot có thể không bind như mong muốn.
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:                # không phải key opaquetoken ở ví dụ này
          introspection-url: https://auth.example.test/oauth2/introspect
```

An unknown key in YAML does not always trigger a parse error; the application might **start with defaults or a different bean**, creating the illusion that the configuration was applied. Therefore, verify both the **bound configuration and the real AS call flow**.

## 5. Profiles, environment variables, and configuration precedence

Spring Boot has multiple **property sources**: config files, environment variables, system properties, command-line arguments, imports, and deployment infrastructure configs. The effective bound value can **differ** from the value you see in a single `application.yml`.

Example environment separation:

```yaml
# application.yml — những giá trị chung, không chứa credential thật
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

```yaml
# application-prod.yml — chỉ thêm endpoint theo môi trường
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.prod.example.test/oauth2/introspect
```

These are **two example files in documentation**, not an instruction to create files outside the lesson scope. The `prod` profile must be activated properly via Spring Boot mechanisms; never rely on filename alone to assume every deployment has enabled the profile.

When using environment variables with relaxed binding, the group of variables can be supplied via:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

**Do not print the value of `...CLIENT_SECRET` while diagnosing.** Only verify: the variable is present, the application can authenticate with the AS, the secret version is correct, and there is no fallback to a development value. Check property precedence for the **exact Spring Boot version in use**, rather than assuming `application-prod.yml` always overrides every environment override.

### How to spot configuration drift

- Development calls the staging AS, while production **has its introspection URI overridden by an old environment variable**.
- The container has the right YAML, but the secret mount is only present in another pod.
- A Helm/deployment template uses the wrong `opaque-token` property name while code keeps working thanks to an old custom bean.
- The `dev` profile is accidentally activated in production.
- Two application versions enforce different audience/scope policies during a rolling deployment.

**Recommendation:** run **post-deploy configuration checks** for non-sensitive fields such as active profile, expected audience, approved host URL, and security build version; secrets should only be verified by **successful authentication in a controlled test channel**, never by logging their values.

## 6. Verifying client secret, TLS, and introspection caller permissions

Introspection is an endpoint with permission to query token status. If credentials/transport are misconfigured, the RS may be unable to validate tokens; if permissions are misconfigured, the RS may learn metadata of tokens not intended for it.

For configurations based on `client-id`/`client-secret`, illustrative communication:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-rs-client-credential-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

**Mandatory checks:**

1. The endpoint is **HTTPS** and verifies server identity/certificate chain properly; never disable TLS verification to “fix staging errors” and leave it in production.
2. The credential belongs to the **Resource Server introspection client**, has permission to query the tokens under check, and has its lifecycle managed by the AS.
3. The AS restricts metadata by **RS caller/audience** when needed; it must not return all subjects/clients/grants to any client holding a secret.
4. Proxies in front of the AS **do not log raw `token=...` form payloads** or the RS Authorization header.
5. HTTP timeouts and connection limits are appropriate to prevent threads/requests from hanging during an AS outage.
6. Do not retry excessively on `401/403` credential errors; distinguish credential misconfiguration from transient network errors.
7. Secret rotation must support safe cutover when needed, without reusing a compromised secret just to restore connectivity.

**Do not hardcode Basic credentials by manually concatenating `client-id:client-secret` in multiple places.** Use a framework-managed introspector/HTTP client or a client authentication mechanism supported by the AS, and verify secret transmission conforms to OAuth/HTTP Basic.

## 7. SecurityFilterChain: confirming routes are truly protected

A typical Servlet configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ phù hợp cho API không xác thực bằng cookie/session.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Version note:** The Java DSL above reflects configuration style used in Spring Security 6.x and must be checked against corresponding APIs when upgrading to 7.x. The configuration is only an example; in real environments, actuator endpoints may run on a **separate management context/port**, so the liveness matcher must be verified against the actual address.

| Check | Expectation |
| --- | --- |
| `GET /api/orders/42` without Bearer | Blocked from protected handler, typically 401 |
| Active Bearer token with `orders.read` | Passes GET scope gate; order permissions still checked |
| Bearer token with only `orders.read` using POST | 403 when token is authenticated but scope is missing |
| New undeclared route | `denyAll()` prevents accidental public exposure |
| Permitted health route | Exposes only liveness per policy, without exposing other actuators |
| Request from browser with cookie-authenticated session | Requires dedicated CSRF policy; do not copy `csrf.disable()` to a BFF |

**`STATELESS` does not mean “no `SecurityContext` needed”**: the context is still needed during the **request**, but should not become an indefinite login session. Do not cache an entire `Authentication` by user and reuse it instead of introspection for tokens with different scopes/audiences.

## 8. Multiple SecurityFilterChains and match order: subtle bugs

A Spring Boot application can have multiple chains:

```text
Chain A: /internal/**    -> mTLS hoặc service authentication
Chain B: /api/**         -> OAuth opaque Bearer Resource Server
Chain C: /actuator/**    -> management/health policy
```

Spring Security selects a chain based on **security matchers and order**. When misconfigured:

- A broad chain can intercept requests before the intended chain.
- `/internal/**` gets handled by a chain without introspection or client certificate checks.
- Health/Actuator/Swagger endpoints are exposed more widely than intended.
- An endpoint accepts **two credential types** without a clear ordering/token-type policy.
- A custom filter runs outside `SecurityFilterChain`, breaking authentication or exception handling.

**Checklist for multiple chains:**

1. Document the list of matchers, `@Order` sequence, authentication methods, and fallbacks.
2. Test requests for each route against the **correct chain** with integration tests; do not just read the code.
3. For URLs not matching any chain, verify they **do not accidentally bypass security**.
4. Block direct backend entry if the architecture requires the gateway to authenticate first.
5. Actuator admin accounts/credentials must be separate from OAuth clients using the API.

Do not enable DEBUG logs containing real request headers/tokens to guess which chain ran. In test environments, use request IDs, controlled filter chain diagnostics, and synthetic tokens.

## 9. Verifying the introspection contract: `active` is not enough

The AS may return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Or:

```json
{"active": false}
```

**RFC 7662 requires the `active` field**, while `scope`, `client_id`, `sub`, `aud`, and `exp` are **optional metadata** per the standard. However, “optional in the RFC” does not mean “optional for the RS to ignore.” If the application needs audience/scope/subject for authorization, the **contract between AS and RS must guarantee sufficient fields or an alternative trust policy**.

### Verifying validation principles

| Introspection situation | What is known | Action |
| --- | --- | --- |
| HTTP 200 + `active:true` and valid metadata | AS recognizes the token at check time | Proceed to verify aud/scope/resource |
| HTTP 200 + `active:false` | Token is not recognized in caller context | 401 invalid_token on protected API |
| HTTP 200 but missing `active` or malformed JSON schema | Invalid response | Do not create principal |
| AS HTTP 401/403 for introspection caller | RS credential/permission issue | Do not fail-open; raise operations alert |
| AS timeout, TLS fail, HTTP 5xx | Token could not be verified | Do not grant access; handle dependency failure |
| Valid token but `aud` is another API | Not intended for current RS | Reject token |
| Valid aud/scope but subject belongs to another tenant | Lacks object permission | Reject per domain policy |

**Do not rely on HTTP 200 from introspection to allow a request**, because `active:false` tokens are normally returned in a **protocol-level HTTP 200 success**.

## 10. Verifying scope-to-GrantedAuthority mapping

With default opaque token support, `OpaqueTokenIntrospector` converts scopes recognized by the AS into authorities prefixed with **`SCOPE_`**.

```text
Introspection response:
  "scope": "orders.read orders.write"

Authentication.getAuthorities():
  SCOPE_orders.read
  SCOPE_orders.write
```

Verify:

- Exactly `SCOPE_orders.read`, not `ROLE_orders.read`.
- Scopes are case-sensitive and must match **whole tokens**, without using `String.contains("read")`.
- Do not infer that `orders.write` automatically implies `orders.read` unless AS/RS policy specifies so.
- Do not stuff every system-wide scope into every token for configuration convenience.
- Do not treat `active:true` with an empty `scope` as “full access.”

In Spring Security, `hasRole("X")` normally checks authorities of the form `ROLE_X`, **unlike** `hasAuthority("SCOPE_orders.read")`. A prefix error can cause unexpected 403s; “fixing” it with `permitAll` is a vulnerability.

**Scopes do not replace object-level permissions:** user A's `orders.read` token must not read order B belonging to another tenant. Verify `sub`, trusted tenant claims, and ownership/business policy in the service or database.

## 11. Audience validation: often missing by default when enabling opaqueToken()

The AS issues a token with `aud=orders-api`. If a client sends that token to `billing-api`, Billing must **reject** it even if the token is still active.

**Audience verification must check against the expected audience configured at the RS**, not taken from `Host` or `X-Audience` supplied by the caller. A decorator around `OpaqueTokenIntrospector` is an appropriate place to reject misdirected tokens **before an Authentication is created**.

Example for Spring Security versions providing the `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder (available in the 6.5+ line; verify against the version used in your project):

```java
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector validatingIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret
    ) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            Object audience = principal.getAttribute("aud");
            boolean allowed = "orders-api".equals(audience)
                || (audience instanceof Collection<?> values
                    && values.contains("orders-api"));

            if (!allowed) {
                throw new BadOpaqueTokenException("Invalid token audience");
            }
            return principal;
        };
    }
}
```

**What to consider when using this example:**

- A custom bean **changes the auto-configuration flow**; verify the chain uses the right bean, without accidentally creating two beans or a self-referential decorator.
- The builder illustrates the modern API; older Spring Security projects must use the constructor/factory matching their version rather than forcing a non-existent method.
- The `aud` type must match the AS contract (string or collection); production code should strictly validate structure, multi-issuer setups, and unexpected data.
- `BadOpaqueTokenException` is used when **a token violates policy**, **not** to disguise network errors/AS outages as invalid tokens.
- If the AS already returns `active:false` for an out-of-audience RS, the decorator may never receive metadata; that is a valid privacy/policy choice under RFC 7662.
- Token binding, expiry, and grant state still need to be enforced; an audience decorator **is not sufficient for DPoP/mTLS**.

## 12. Verifying object/tenant permissions and method security

The `scope` model only grants general operation permissions:

```text
Token A: sub=user-123, scope=orders.read, aud=orders-api
Order 42: owner=user-999, tenant=tenant-B
=> Scope đạt nhưng object-level authorization không đạt.
```

Enable method security if the application uses `@PreAuthorize`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

In the service:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read') and "
                + "@orderPolicy.canRead(authentication, #orderId)")
    OrderDto getOrder(UUID orderId) {
        return loadOrderWithTenantGuard(orderId);
    }
}
```

`OrderDto`, `loadOrderWithTenantGuard`, and `orderPolicy` are **illustrative domain pieces** that must be implemented and tested. `orderPolicy` must derive identity/tenant from the principal or a **server-trusted** source, not from a client-supplied `X-User-ID` header. When using SpEL `#orderId`, ensure parameter names are visible to the framework (e.g., via appropriate compiler metadata).

**Common pitfall:** `@PreAuthorize` on a method called internally via **self-invocation** may bypass the Spring AOP proxy. Run integration tests across **all call paths** (HTTP, jobs, messaging) rather than assuming annotations always trigger.

## 13. Comparing opaque and JWT configuration: do not confuse the two verification modes

| Aspect | Opaque Resource Server | JWT Resource Server |
| --- | --- | --- |
| Typical DSL | `oauth2ResourceServer().opaqueToken()` | `oauth2ResourceServer().jwt()` |
| Verification source | AS introspection or trusted equivalent | JWT decoder and keys/issuer/claims |
| Default Principal/Authentication | `OAuth2AuthenticatedPrincipal` / `BearerTokenAuthentication` | `Jwt` / `JwtAuthenticationToken` |
| Scope/authority data | Introspection metadata | JWT claims verified by decoder |
| Early revocation | AS can update state; RS cache adds delay | Local JWT validation does not detect revocation automatically |
| Can it be sender-constrained? | Yes, requires proof policy and `cnf` | Yes, requires matching binding verification |
| If profile is misconfigured | RS might try to parse token as JWT or skip authentication | RS might unexpectedly try to introspect JWT |

**Do not treat a decoded JWT as trustworthy without verifying signature/issuer/audience/token profile.** And do not try to decode an opaque string to infer `sub` or scope. Regardless of format, the **RS must still enforce resource permissions**.

With multiple issuers or multiple authentication methods in one application, design explicit **matchers, authentication manager resolvers, and trust policies**, rather than “trying every verifier until one accepts” without restricting issuer/token type.

## 14. Configuring timeouts, TLS, and fault tolerance for introspection

Opaque validation creates a **runtime dependency** on the AS unless an appropriate cache is used. A slow AS can slow down all API endpoints or exhaust thread pools.

### What needs to be checked?

| Category | Verification question | Expectation |
| --- | --- | --- |
| **Connect timeout** | How long does the RS wait if the AS host does not respond to TCP/TLS? | Bounded according to latency budget |
| **Read/response timeout** | How does the RS handle an AS holding the request open? | Does not hold threads indefinitely |
| **TLS trust** | Are hostname, CA/truststore, and certificate valid? | Do not disable verification just to “make it work” |
| **Connection pooling** | Do many concurrent requests exhaust resources? | Pool and concurrency sized for load |
| **Retry/backoff** | Do 5xx/timeouts trigger a retry storm? | Bounded retries with jitter; do not infinitely retry 401 client auth |
| **Circuit breaker** | Does a prolonged AS outage bring down the RS? | Stops flooding and reports dependency failure |
| **AS rate limiting** | Is RS introspection throttled during traffic spikes? | Capacity and per-caller quotas measured |
| **Audit** | Are raw access tokens/client secrets kept in error logs? | No |

**The core `opaquetoken.*` properties alone do not express every HTTP-client timeout/circuit breaker policy.** When transport customization is needed, use a **version-supported introspector/HTTP client** with corresponding TLS, timeout, pooling, and metrics settings; do not write a custom REST call that only checks HTTP 200 while skipping schema/active checks.

**There is no single standard timeout for every system**: base it on the endpoint's latency budget and AS/RS SLOs. For example, an API with a 500 ms total budget must allocate explicitly across introspection, database, and network; this example is illustrative, not a universal recommendation.

## 15. Startup checks: property binding, beans, and profiles without leaking secrets

Startup checks are valuable because configuration errors can be caught **before receiving traffic**.

### Three levels of startup checks

1. **Syntax and binding:** configuration parses cleanly, and required URI/credential properties have valid values.
2. **Bean wiring:** `SecurityFilterChain` selects opaque token support; `OpaqueTokenIntrospector` targets the right AS and is not bypassed by a custom bean.
3. **Startup readiness:** the application has finished initializing; if the AS must be ready before accepting traffic, a **controlled readiness check** is needed beyond property binding.

**Do not misunderstand:** Spring Boot can start up normally while AS introspection is **down** if no request requiring introspection has arrived yet. Therefore, `Started Application` only proves **startup**, not **runtime validation**.

### Fail fast for required configuration

If using `@ConfigurationProperties` with `@Validated` to check **application-specific** properties, include an appropriate bean validation dependency and enforce clearly:

- URI must be HTTPS in production, with host in an approved allowlist.
- Expected audience must have a value, never taken from requests.
- Introspection secret must come from a trusted source.
- TTL/cache policies cannot be negative or exceed architectural thresholds.
- Production profile must not use test/default values.

Avoid printing the entire configuration object in error messages if the object contains secrets. A “missing secret” exception is sufficient without echoing values.

### ApplicationContextRunner and context tests

For auto-configuration libraries, `ApplicationContextRunner` can test beans/conditions when explicitly importing the relevant auto-configuration classes. For a full Spring Boot application, `@SpringBootTest` is a stronger choice for integrated configuration verification. **Do not assume a test context that merely creates an `OpaqueTokenIntrospector` bean has verified that the route filter chain works properly.**

## 16. Actuator and diagnostics: seeing enough information without leaking credentials

Spring Boot Actuator can help inspect readiness/health and certain configuration conditions, yet it is itself a security surface.

| Tool/endpoint | How it can help | What must be protected |
| --- | --- | --- |
| `/actuator/health` | Liveness/readiness per design | Do not treat `200` as proof of token validation |
| `/actuator/info` | Minimal build/version metadata | Do not expose secrets or sensitive internal URLs |
| `/actuator/env` | Property sources/effective settings | **Do not expose publicly**; sanitize sensitive values |
| `/actuator/configprops` | Bound configuration | Protect endpoint and mask all credentials |
| Condition evaluation report | Bean auto-config matches/mismatches | Use only in controlled environments, avoid logging secrets |
| Filter chain diagnostics | Identify actual active chains/matchers | Do not log Bearer headers/proofs |
| Metrics/traces | Latency, auth failures, AS timeouts | Do not label with tokens/users/client secrets |

**Do not enable `management.endpoints.web.exposure.include=*` in production just for debugging.** Expose only needed endpoints, require auth/ACLs/mTLS as appropriate, check management port/network controls, and prevent unauthorized Internet access to Actuator.

When enabling Spring Security DEBUG logging for investigation, use **dummy/staging tokens** and review sinks/retention carefully. Do not assume every framework always masks raw credentials across all logging configurations or plugins.

## 17. Runtime probes: proving requests are processed correctly

After startup, test using a **suite of test tokens** created by a test AS: active token with matching audience/scope, expired token, revoked token, wrong-scope token, wrong-audience token, and non-existent dummy token.

Illustrative HTTP test (placeholder, using no real credentials):

```http
GET /api/orders/42 HTTP/1.1
Host: orders.staging.example.test
Authorization: Bearer <opaque-test-token-with-orders-read>
```

Expected behavior after passing through **gateway, Spring Security, introspection, and service**:

- Valid tokens are **verified via the AS**, build an Authentication, and access only authorized orders.
- Missing or inactive tokens are rejected.
- Insufficient scope returns **403** when the token is valid but lacks permission.
- Wrong audience is rejected even when the token is active and has matching scope.
- During an AS outage/invalid credentials, requests **must not** be allowed automatically.

### Distinguishing health probes from auth probes

`/actuator/health` may be configured not to require a token; it is **not** a test of Resource Server authentication. To evaluate the auth path, use an **internal test endpoint** or an authorized staging request suite with dedicated synthetic tokens; do not send production bearer credentials to monitoring systems outside the trust boundary.

### Measuring correctness and availability separately

An API can be **securely correct yet temporarily unavailable** during an AS outage; that is no reason to fail-open. Designs should track separate SLOs for:

- Successful auth rate of valid tokens.
- Introspection latency/errors per AS and caller.
- Revocation propagation time at the RS.
- Rates of 401 invalid token, 403 insufficient scope, and dependency errors.
- Cache hit ratio if intentional caching is used.

## 18. Testing Spring Security config with MockMvc

Spring Security Test supports `opaqueToken()` to create a simulated authenticated context in MockMvc; useful for checking routes/authorities, but **it does not test real AS introspection**.

Example test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Example JUnit + MockMvc (assuming the app has an order 42 fixture and corresponding controller):

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiAuthorizationTest {

    @Autowired MockMvc mvc;

    @Test
    void correctReadAuthorityAllowsRoute() throws Exception {
        mvc.perform(get("/api/orders/42").with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void unrelatedAuthorityCannotReadOrders() throws Exception {
        mvc.perform(get("/api/orders/42").with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_unrelated"))))
            .andExpect(status().isForbidden());
    }
}
```

**Critical limitation:** `opaqueToken()` from `spring-security-test` **skips calling a real AS** and attaches a mocked principal for the test. It **does not prove** that Boot bound `introspection-uri`, authenticated the RS client, checked active/expiry/audience, or enforced revocation properly.

If the controller/service returns `404` because order 42 does not exist or the object owner does not match, fix the **test fixture** instead of removing permissions to make the test pass. Separate **authorization with mocked principal** from **real filter + introspection integration**.

## 19. Integration testing with an AS stub: verifying the full flow

To confirm Boot configuration **actually connects to the AS**, test with real Bearer HTTP requests against the test app and an AS introspection stub with predictable behavior.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Boot RS + filter chain thật
    participant AS as Stub AS (introspection)
    T->>RS: Bearer opq_test_active_orders
    RS->>AS: POST /introspect + RS test credentials
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS-->>T: 200 nếu object policy cho phép
    T->>RS: Bearer opq_test_revoked
    RS->>AS: POST /introspect
    AS-->>RS: active=false
    RS-->>T: 401
    T->>RS: Bearer opq_test_wrong_audience
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=billing-api
    RS-->>T: 401 / reject
```

**For the test harness:**

1. The stub AS must verify the **exact path/method**, `token` form field, client authentication header (without logging secrets), and content type.
2. The Boot test app has its introspection URI pointed to the **stub**, not the production AS.
3. Integration tests must go through the **real filter chain**, without calling controllers directly or using `with(opaqueToken())` here.
4. Return both valid-schema metadata and malformed/empty responses, `active:false`, and missing exp/aud/scope.
5. Simulate AS timeouts, HTTP 401/403, 429, 500, and TLS failures per scenario; verify the system never fails open.
6. If introspection caching is customized, test token reuse, TTL, invalidation, revocation, and partitioning by RS/caller.

**Do not write a test that only mocks `OpaqueTokenIntrospector.introspect()` and claim URL/secret/TLS have been verified**: such a mock helps test authorization, but does not test **Boot property binding and outbound HTTP**.

## 20. Verifying cache and revocation: configuration must not resurrect tokens

Spring Security opaque Resource Server **does not automatically cache all introspection results to meet a single revocation SLO**. If the team adds caching:

| Component | Risk if wrong | What to check |
| --- | --- | --- |
| RS `active:true` cache | Revoked tokens remain usable within TTL | Short TTL aligned with risk/SLO, invalidation when needed |
| Cache key by user ID only | Tokens with different scopes/audiences share wrong permissions | Key by token fingerprint + issuer + RS context |
| Cache response by token without caller identity | RS-A metadata leaks to RS-B | Partition by caller/projection policy |
| Caching tokens past `exp` | Abuse of expired tokens | TTL must not exceed remaining lifetime |
| Negative cache `active:false` | Expired/revoked tokens cached | Appropriate TTL/policy, never conflate with AS timeout |
| Stale AS/DB replica cache | Revocation propagates slowly | Measure end-to-end delay, consistency |
| “Fallback” returning active on AS error | Fail-open, forged/invalid tokens accepted | Prohibited; only use cache still within TTL per policy |

**Per-request `SecurityContext` is not an introspection cache.** Do not store `BearerTokenAuthentication` in a singleton for reuse on new requests. When the AS revokes a token, an already-finished request context does not break on its own; the problem is when the **RS still retains active metadata** or AS checks fail to reflect revocation on time.

### Defining the revocation SLO

Measure from the moment the **AS commits revocation** to the moment **all RS instances in scope reject that token**. Measuring only when the AS returns `active:false` on one node does not prove system-wide enforcement. Check gateway caches, RS local caches, replica lag, and rolling deployments.

## 21. Sender-constrained access tokens: enabling opaqueToken() alone is not enough

Opaque access tokens can still be **Bearer** (anyone holding the string can use it), or **sender-constrained** via DPoP/mTLS when supported by both AS and RS.

| Method | AS stores/returns on introspection | RS must additionally verify |
| --- | --- | --- |
| Bearer opaque | active, aud, scope, exp, grant state | Bearer token over HTTPS, full authorization |
| DPoP-bound opaque (RFC 9449) | `cnf.jkt` (public JWK thumbprint) | DPoP proof JWT, `htm`, `htu`, `iat`, `jti`, `ath`, nonce if required, key thumbprint |
| mTLS certificate-bound (RFC 8705) | `cnf["x5t#S256"]` | Client certificate verified at TLS/trusted gateway and matching hash |

**Do not assume default `oauth2ResourceServer().opaqueToken()` provides complete DPoP/mTLS verification.** If the AS issues sender-constrained tokens, the RS needs filters/authentication/policies matching the profile; **never accept a DPoP-style token as Bearer merely because introspection returns `active:true`**.

When TLS terminates at the gateway, the backend must not trust an `X-Client-Cert` header set by an Internet client. TLS must be verified at a trusted ingress, forged headers stripped/overwritten, the gateway→RS channel protected, and binding metadata cross-checked.

## 22. Troubleshooting: from symptoms to configuration root causes

| Symptom | Possible cause | Safe way to check |
| --- | --- | --- |
| All requests return 401 | Missing Bearer, inactive token, wrong introspection URI | Inspect test request, AS response, filter chain |
| AS returns 401 to RS | Introspection client credential wrong/expired | Check secret/version config, without printing value |
| Valid request returns 403 | Wrong scope mapping or object policy denied | Check authorities/path and tenant data |
| New endpoint returns 200 without token | Wrong chain/matcher/fallback or `permitAll` | Test specific route through filter chain |
| `active:true` but API B accepts API A's token | Missing audience validation | Add per-RS audience validation |
| Startup fails due to missing property | Wrong profile/env var/secret binding | Check property source and injection path, without dumping secret |
| Startup succeeds but first request returns 5xx | AS only called at runtime; TLS/timeout error | Test AS dependency readiness and fault paths |
| Boot starts with correct YAML yet never calls AS | Custom bean/filter chain or wrong JWT/opaque mode | Inspect beans/conditions and AS stub integration |
| Second request from different user gets old permissions | Improperly cached Context/Authentication or ThreadLocal leak | Test pooled threads, context cleanup |
| Token still accepted after revocation | Stale RS/AS cache, missing invalidation event | Measure TTL and revocation SLO |
| DPoP-bound token accepted as Bearer | Missing sender proof validation | Test token type/binding, do not downgrade |
| Debug log contains raw token | Full HTTP request capture/plugin logging | Disable logging source, redact, handle incident |
| AS suffers retry storm when slow | Improper HTTP client timeout/retry/circuit breaker | Check concurrency, backoff, rate limits |
| Production calls staging AS | Wrong property precedence/profile | Check non-sensitive config host + outbound AS test |

**Diagnostic workflow:** trace **request path → chain → provider → AS → principal → authorization → domain service**. Do not switch to `permitAll` or disable audience checks just to silence 401/403 errors. Record correlation IDs and outcomes, without posting tokens/secrets in tickets or chat.

## 23. Pre-production Boot configuration test matrix

| Test | Expected outcome |
| --- | --- |
| Missing Resource Server dependency | Caught by test/build, never assume auth works automatically |
| Wrong key `opaque-token` instead of `opaquetoken` | Caught by binding/AS integration test |
| Missing `introspection-uri` when using required auto-config | Startup/config test fails clearly, no unchecked fallback |
| Running production pointing to staging AS | Deployment validation fails |
| Missing/lost introspection client secret | Access denied; alert raised, value not logged |
| Introspection client secret rotated | RS updates credential per cutover, does not fail-open |
| AS certificate wrong hostname/untrusted | TLS verification blocks, verification never disabled |
| `GET /api/orders/42` without Bearer | 401 with challenge |
| Unknown non-existent Bearer token | AS `active:false`, RS 401 |
| Introspection HTTP 200 but `active:false` | RS does not treat as authenticated |
| Active token with right audience, read scope, right owner | Allowed per policy |
| Active token with right audience, missing read scope | 403 |
| Scope with different casing | Does not unintentionally match `SCOPE_` |
| Active token with right scope but different audience | Rejected |
| Introspection response missing `aud` when required by RS | Rejected |
| Token belonging to another tenant | 403/404 per policy |
| Client Credentials token sent to user-scoped endpoint | Does not impersonate a user |
| Endpoint with no matcher | Denied by default policy |
| Two SecurityFilterChains with overlapping matchers | Test verifies correct chain/precedence |
| Public Actuator env/configprops | Blocked/flagged by security test |
| CSRF on cookie-authenticated endpoint | Appropriate anti-CSRF present, not globally disabled |
| AS timeout with no valid cache | Access denied, dependency failure |
| AS returns 401 client auth | Never mistaken for active token or user access |
| AS returns malformed JSON | Does not create valid `Authentication` |
| AS returns `active:true` but lacks required scope | Blocks operation requiring that scope |
| HTTP 200 from health endpoint | Never treated as proof auth path works |
| `with(opaqueToken())` test succeeds | Confirms only authorization with mocked context |
| AS stub receives POST introspection at right URI with RS credential | Verifies property binding + outbound HTTP |
| Revoked token while RS previously cached active | Bounded delay per TTL/invalidation SLO |
| Cache key by subject only | Test catches confused token authority |
| DPoP/mTLS-bound token missing proof | Rejected, no Bearer fallback |
| HTTP logs/traces contain raw Authorization or secret | Redaction test detects and strips them |
| ThreadLocal auth after request ends | Does not leak to another user's request |

**Use synthetic tokens and an AS test stub in approved environments.** Avoid placing production access/refresh tokens, client secrets, or DPoP keys in logs, screenshots, test fixtures, or benchmarks.

## 24. Deployment checklist and self-check questions

### Final pre-release checklist

- Correct dependencies, Spring Boot/Spring Security versions, and Servlet/WebFlux stack.
- Correct `spring.security.oauth2.resourceserver.opaquetoken.*`, profiles, env overrides; no JWT/opaque confusion.
- Introspection URI belongs to trusted AS and right environment, with HTTPS/TLS verification enabled.
- RS introspection caller credentials granted least privilege, stored in secret manager, not logged.
- `SecurityFilterChain` routes and order correct; default deny for undeclared endpoints.
- Stateless Bearer API disables CSRF only when not relying on browser cookie/session authentication.
- Auth path tested **actually calling the AS**, not just MockMvc `with(opaqueToken())`.
- Treat `active:true` and valid metadata only as sufficient to **begin** authorization; check aud/scope/expiry and data permissions.
- Audience compared against RS trusted configuration, never taken from client headers.
- Scope authority mapping exact `SCOPE_...`; method security and tenant/object guards tested.
- On AS failure, application never creates `Authentication`, never falls back to permitAll, and never extends cache past TTL.
- Introspection cache, if used, partitioned by issuer/token/RS caller, with TTL, invalidation, and revocation SLO.
- DPoP/mTLS-bound tokens verified for proof/cert on every request if AS issues such tokens.
- Actuator, debug logs, tracing/APM do not expose tokens, secrets, or sensitive metadata.
- Fault-injection tests for timeouts/TLS/429/5xx, plus deployment rollback tests ensuring revoked state is not resurrected.
- Monitoring separates 401/403/dependency failures, alerting on config drift and revocation delay.

### Self-check questions

1. Why does a Spring Boot application starting up not prove opaque token validation works?
2. What are the three main properties under `spring.security.oauth2.resourceserver.opaquetoken`, and whom does that `client-id` represent?
3. If YAML contains wrong `opaque-token`/`introspection-url` keys, which methods can detect it?
4. How does `SecurityFilterChain` differ from `OpaqueTokenIntrospector` and `SecurityContext`?
5. Why is a token with `active:true` and `scope=orders.read` still rejected at `billing-api`?
6. Are `hasAuthority("SCOPE_orders.read")` and `hasRole("orders.read")` equivalent?
7. Why does route `GET /orders/42` need ownership/tenant checks even when the scope is valid?
8. What does `with(opaqueToken())` help test, and what does it NOT test?
9. What must a good integration test for the `introspection-uri` property observe at the AS stub?
10. When the AS returns HTTP 200 + `{"active":false}`, how must the RS respond?
11. When the AS times out, why should tokens not be treated as `active:true` or cached forever?
12. What risk does an introspection cache keyed by user ID pose if a user has multiple tokens with different scopes/audiences?
13. To verify DPoP/mTLS, is enabling `opaqueToken()` sufficient?
14. Why does `/actuator/health` `200 OK` not prove client secret, TLS, and audience validation are correct?
15. What must a safe secret rotation plan verify on both the AS and the RS?

**Key takeaway:** **verifying Spring Boot configuration for opaque tokens means proving security invariants across multiple layers**, not confirming that YAML has three properties. A solid Resource Server must have correct **dependencies, profiles/secrets/TLS, SecurityFilterChain, RFC 7662 introspection, audience, scope, object permissions, expiration/revocation handling, caching, and fail-closed behavior**. Use **MockMvc** to test authorization with a mocked context, but you must have **AS stub integration tests** to verify property binding and real HTTP introspection. Only when all negative tests are rejected properly is the system ready for production.

**Official documentation and RFC references:**

- Spring Boot — *Externalized Configuration*: https://docs.spring.io/spring-boot/reference/features/external-config.html
- Spring Boot — *Profiles*: https://docs.spring.io/spring-boot/reference/features/profiles.html
- Spring Boot — *Actuator Endpoints*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
