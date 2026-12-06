# Resource Server in Spring Security

## Learning Objectives

After the **“Resource Server in Spring Security”** lesson in the **Spring Security** chapter, you can:

- Describe the role of an **OAuth 2.0 Resource Server (RS)** in the Client – Authorization Server (AS) – API architecture and why the RS must not trust a token merely because it exists.
- Configure a **Spring Boot + Spring Security** application as an RS that accepts **opaque access tokens** using the **RFC 7662 Token Introspection** mechanism.
- Understand the **BearerTokenAuthenticationFilter → authentication provider → OpaqueTokenIntrospector → authorization rules** chain at the architectural level, and distinguish authentication from authorization.
- Use **SecurityFilterChain**, configure a dedicated token endpoint for introspection, **SCOPE_** rules, and check **audience**, scope, issuer/AS, expiration, revocation status, and object-level permissions.
- Know the default limitations of a minimal configuration, especially: **active=true does not by itself prove the token belongs to the current API**.
- Protect **RS credentials when calling the AS**, avoid logging access tokens into logs/traces, and never let the Client determine the introspection URL.
- Classify **401 invalid_token**, **403 insufficient_scope**, and **AS timeout/5xx** dependency errors; design **fail closed**, cache limits, and revocation lag.
- Write unit tests, MockMvc tests, and integration tests with a simulated AS; use deployment and operations checklists.

> **Version scope:** The Java DSL examples below illustrate the familiar configuration style of **Spring Security 6.x / Spring Boot 3.x**. APIs, constructors, class names, or auto-configuration behavior may change across versions, especially when upgrading major versions. When implementing, you must verify against the documentation of the **actual dependency version**; do not copy legacy code if there are deprecation warnings or contract changes.

## 1. What Is a Resource Server in OAuth 2.0?

A **Resource Server** is the service that owns protected resources and accepts an **access token** when a Client wants to access an API. For example:

- **Authorization Server (AS):** auth.example.test, issues tokens, stores state, grants permissions to the Client.
- **Client:** shopping-web or billing-worker, requests an access token using an appropriate grant.
- **Resource Server (RS):** orders-api, serves APIs to view, create, and cancel orders.
- **Opaque access token:** an unguessable string that the Client places in the HTTP Authorization header.
- **Introspection endpoint:** an AS endpoint allowing the RS to query token status via RFC 7662.

The RS must answer **two independent questions**:

1. **Authentication/token validation:** Is this token currently recognized by the AS, from a trusted source, and intended for the current service?
2. **Authorization:** Does the token have sufficient scope for this route, and does the principal have permission on the corresponding order/tenant?

A token with **active=true** does not automatically permit all requests. It may be intended for another API, lack a scope, be sender-constrained, or lack permission on the object.

### 1.1. Overall Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as AS Token Store
    participant RS as Spring Security Resource Server
    participant S as Order Service

    C->>AS: Xin token qua grant được AS cho phép
    AS->>DB: Lưu token state, scope, audience, expiry
    AS-->>C: Opaque access token
    C->>RS: GET /api/orders/123 + Authorization Bearer
    RS->>AS: POST /introspect + raw token + credential riêng của RS
    AS->>DB: Tra token, trạng thái thu hồi và metadata
    DB-->>AS: Token state
    AS-->>RS: active, scope, aud, exp... theo quyền caller
    RS->>RS: Check active, audience và request authority
    RS->>S: Kiểm tra quyền subject/tenant trên order 123
    S-->>RS: Dữ liệu nếu được phép
    RS-->>C: HTTP response
~~~

**Do not use shopping-web's Client secret to introspect.** The RS authenticates to the AS using its own credential/method approved by the AS. A Public Client may not possess a trustworthy Client secret; the RS can still verify that Client's token.

### 1.2. Separated Responsibilities

| Component | Responsibility | Must Not Do by Default |
|---|---|---|
| **Client** | Requests an access token, sends the Bearer token to the intended API. | Set audience/scope in a header itself and expect the RS to trust it. |
| **AS** | Issues tokens, decides Client/grant, scope/audience, state, and revocation. | Assume every RS needs to see all metadata. |
| **Spring Security RS** | Extracts Bearer token, introspects/validates, builds Authentication, and checks routes. | Grant all permissions merely upon seeing active=true. |
| **Service/domain layer** | Checks subject, tenant, record-level permissions, and business rules. | Rely solely on scope to read every object. |
| **APM/logging** | Tracks timing, outcome, and normalized errors. | Capture raw Authorization headers or token/introspection bodies. |

## 2. How Does an Opaque Access Token Differ from a JWT in Spring Security?

An **opaque token** is a value from which the RS should not infer metadata by decoding it itself. The AS can manage a token handle and return information via introspection. A token can look like:

~~~text
Authorization: Bearer opq_DY9vT6xU3aL7rQ2bN5eK8pS1
~~~

This string is only illustrative; **OAuth does not require the opq_ prefix**.

With a JWT access token, the RS can use **JwtDecoder** and verify the signature/claims according to a trusted profile. With an opaque token via introspection, the RS asks the AS whether the token is still active, along with its audience/scope/expiry.

| Criterion | Opaque token + introspection | JWT access token + local verification |
|---|---|---|
| Does the RS read claims directly from the string? | No need, usually no. | Can read claims from a structured JWT. |
| Typical verification mechanism | Call **RFC 7662** to the AS/trusted endpoint. | **JwtDecoder**, signature, and claim validation. |
| Revocation awareness | Depends on AS state and freshness of introspection/cache. | Depends on blacklist, TTL, backchannel, or additional mechanisms. |
| Network dependency per request? | Possible if not cached; an architectural decision. | Usually does not require calling the AS per request once keys are obtained. |
| Audience/scope | The RS must check the received metadata. | The RS must check claims/token validation. |
| Token looks like a JWT? | **Not sufficient by itself** to classify; the RS mode/contract decides. | JwtDecoder requires a valid JWT/profile. |

**Choosing opaque-token mode does not mean Spring Security will automatically enable JwtDecoder.** If a string has three dot-separated segments but the RS is configured for opaque introspection, it is still sent to the AS according to the contract. Do not choose the verification path based on untrusted string syntax.

### 2.1. Why Is Checking State at the AS Necessary?

An opaque access token can be:

- Expired according to the lifetime issued by the AS.
- Revoked by the AS or based on grant/session state.
- Issued for **payments-api**, not orders-api.
- Granted a read-only scope, while the API currently requires order cancellation permission.
- DPoP/mTLS-bound and missing sender proof.
- Changed in status due to an account incident or policy change.

Merely checking that “the Authorization header has a value” **does not prove** the token is valid.

## 3. Spring Security Components Involved in Verification

In a servlet-based Spring Security Resource Server (Spring MVC), the key classes/functions include:

| Component | Function |
|---|---|
| **SecurityFilterChain** | Creates the filter chain and configures per-request authentication/authorization. |
| **BearerTokenAuthenticationFilter** | Extracts the Bearer token from the request via the configured resolver and passes it into the authentication flow. |
| **BearerTokenResolver** | Decides where the token is extracted from; by default prioritizes the Authorization header per Bearer usage. |
| **AuthenticationManager/Provider** | Orchestrates the token authentication step. |
| **OpaqueTokenAuthenticationProvider** | Uses OpaqueTokenIntrospector to verify the token and build an Authentication. |
| **OpaqueTokenIntrospector** | Abstraction for introspecting a token and creating a principal based on trusted metadata. |
| **NimbusOpaqueTokenIntrospector** | A commonly used implementation for RFC 7662, using an HTTP client to the AS. |
| **BearerTokenAuthentication** | An Authentication type storing the principal and authorities after successful authentication. |
| **AuthorizationFilter / authorization rules** | Compares Authentication/authorities against route policies. |
| **SecurityContext** | Holds the Authentication for the request being processed according to the framework's configuration. |

Detailed class/implementation names may change across versions. **The invariant in responsibility:** the token must be verified through a trusted source, and only then used to make authorization decisions.

### 3.1. Request Decision Diagram

~~~mermaid
flowchart TD
    A["HTTP request tới /api/orders/123"] --> B{"Có Bearer token hợp lệ về cú pháp?"}
    B -->|"Không"| U["401 Unauthorized / Bearer challenge"]
    B -->|"Có"| C["OpaqueTokenIntrospector gọi AS hoặc cache được phê duyệt"]
    C --> D{"Có kết quả tin cậy?"}
    D -->|"AS lỗi, timeout hoặc schema sai"| E["Không cho phép request; xử lý lỗi phụ thuộc"]
    D -->|"Có"| F{"active chính xác là true?"}
    F -->|"Không"| U
    F -->|"Có"| G{"audience/token constraints đúng?"}
    G -->|"Không"| U
    G -->|"Có"| H{"Scope đáp ứng chính sách route?"}
    H -->|"Không"| I["403 Forbidden / insufficient_scope"]
    H -->|"Có"| J{"Subject/tenant được phép truy cập order?"}
    J -->|"Không"| K["403 hoặc 404 theo policy"]
    J -->|"Có"| L["Thực thi nghiệp vụ và trả response"]
~~~

**An AS error is not an inactive token.** When lacking valid, unexpired evidence, the RS must fail closed and classify outages separately, avoiding turning every verification error into “the user needs to log in again”.

## 4. Initializing a Spring Boot Resource Server

In a Spring Boot project compatible with the example configuration, you can declare the dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

To test filters and authorization with MockMvc, use the corresponding test dependency:

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

**Manage dependency versions via BOM/parent and check the API for the version in use**. For example, do not add a JWT decoder when the system only uses opaque token introspection.

### 4.1. Configuration via application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

The fields above represent:

- **introspection-uri:** the trusted AS endpoint that the RS calls to verify tokens.
- **client-id:** the identifier of the RS/introspection caller, e.g. orders-rs.
- **client-secret:** the RS's own credential; in the example, read from the deployment environment or an equivalent injection mechanism.

**Do not commit real secrets** into Git, test fixtures, or Docker images. In production, use a secret manager/KMS and grant read permission only to the RS runtime. Environment variables are not inherently immune to debug dumps, process inspection, or deployment mistakes.

### 4.2. Spring Security Needs to Know Which Config Is Authentication and Which Is Authorization

Configuring the endpoint/secret only gives the RS the ability to **call introspection**; it does not say which endpoint requires which scope. You must add a **SecurityFilterChain** to define route-based permissions, and usually an additional policy to check **audience**.

In many cases, Spring Boot can auto-configure a resource server from properties when no overriding configuration bean exists. When defining your own SecurityFilterChain, **explicitly enable opaque-token resource-server support** to avoid assuming auto-config still works the same way.

## 5. SecurityFilterChain for Authentication and Scope-Based Authorization

In the example, the orders API only accepts Bearer tokens and does not use cookie sessions to authenticate requests. The following Java DSL illustrates Spring Security 6.x:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable()) // Chỉ khi API không dựa vào cookie/session
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain denyUnmatched(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
        return http.build();
    }
}
~~~

**Key rules:**

1. **securityMatcher("/api/**")** selects the filter chain for the API; requests outside the API must have another chain or a fallback. The example uses a **deny all** fallback to avoid forgetting to protect routes.
2. **SessionCreationPolicy.STATELESS** fits a Bearer-only API; do not use HTTP sessions as the primary authentication source.
3. **CSRF disable** should only be done when the routes **truly do not accept credentials automatically sent by browsers** such as cookies/sessions. If the application also serves web pages/a BFF with cookies, CSRF must be evaluated separately; do not copy unconditionally.
4. **authorizeHttpRequests** binds permissions to method/path. Route order matters: the specific cancel route must be checked properly, and the broad POST rule is placed after the specific route.
5. **oauth2ResourceServer(...opaqueToken(...))** enables the Bearer + introspection mechanism.
6. **anyRequest().denyAll()** prevents endpoints without a defined policy from being accessible merely because the request is authenticated.

**Matcher note:** Wildcard/path matching syntax depends on the version and matcher type (MVC/Ant/PathPattern). Test actual URLs specifically, especially POST /api/orders/{id}/cancel and trailing slashes, rather than assuming every pattern works as expected.

### 5.1. Do Not Abuse CSRF Disable

A system combining cookie sessions and Bearer APIs needs to separate authentication paths carefully. Browsers automatically sending cookies can create CSRF risk even when some endpoints also support Bearer.

Disabling CSRF because “this is a REST API” is not a sufficient argument. The condition is **which credentials are accepted** and **whether a browser can automatically send those credentials when a victim is navigated**.

### 5.2. Do Not Assume Every Protected Endpoint Needs the Same Scope

| Endpoint | Required Scope in Example | Business Permission Still Needed |
|---|---|---|
| GET /api/orders/{id} | orders:read | Subject has permission to view the order/tenant. |
| POST /api/orders | orders:write | Subject is allowed to create an order in the tenant. |
| POST /api/orders/{id}/cancel | orders:cancel | Order is in scope, status allows cancellation. |
| GET /api/admin/audit | No rule in example | **denyAll**, do not automatically expose access just because authenticated. |

**Roles/authorities do not replace object authorization**. A Client with SCOPE_orders:read is not automatically allowed to view every order.

## 6. Analyzing the Introspection Request/Response

### 6.1. HTTP Request per RFC 7662

Upon receiving a Bearer token, the RS can call:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CREDENTIAL_DUOC_BAO_VE>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

- **token** is a required parameter of the introspection request.
- **token_type_hint** is an optional hint; it does not by itself turn a token into an access or refresh token.
- The RS must authenticate/be authorized by the AS using a mechanism the AS supports. The Basic example only illustrates the client-secret authentication case.
- The AS URL is configured from a **trusted** source, never taken from a request header/host specified by the Client.
- Requests/responses and credentials must travel over verified TLS, without logging headers/bodies into traces/logs.

### 6.2. Active Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

In RFC 7662, **active** is a required Boolean field; other attributes may be **optional** and the AS may limit returned information based on the caller.

**Must not infer:**

- HTTP 200 = token is active.
- active=true = accepted by every API that trusts the AS.
- scope named orders:read = audience is definitely orders-api.
- Token from the right Client ID = automatically allowed to view every object.
- Missing aud = all audiences accept it.

### 6.3. Inactive Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The AS can return active=false when the token does not exist, is expired, has been revoked, or the caller is not authorized to know about that token. The RS must inspect the **active value**, not just the HTTP status.

### 6.4. Introspection Errors

| Status | Conclusion |
|---|---|
| active=false with valid HTTP 200 | The token is not considered active by the AS for the caller. |
| HTTP 401/403 from AS due to wrong RS caller credentials | The RS is not authenticated/authorized to introspect; **do not conclude the token is inactive**. |
| AS timeout/5xx/429 | Token status **cannot be verified**; must not fail open. |
| HTTP 200 but JSON lacks active or has active="true" as a string | Invalid schema; do not grant access. |
| Response from an untrusted endpoint/TLS | Do not use as authentication evidence. |

**Dependency errors must be classified separately from invalid tokens.** Spring Security versions may route exceptions into the authentication failure handler; if the product requires HTTP 503 during an AS outage, you must design exception translation/entry points and test them, rather than assuming the framework always distinguishes them properly.

## 7. How Is a SCOPE_ Authority Formed?

In a typical opaque-token configuration, Spring Security converts scopes provided by the AS into **GrantedAuthority** instances prefixed with **SCOPE_**.

For example, the AS returns:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

After successful introspection, the authorities are typically:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

Therefore:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

matches the authority generated for the corresponding scope.

### 7.1. Do Not Confuse SCOPE_ with ROLE_

| Authority | Typical Meaning | Are They Automatically Equivalent? |
|---|---|---|
| **SCOPE_orders:read** | OAuth scope permission returned by the AS. | **Not** automatically equal to ROLE_READER. |
| **ROLE_ADMIN** | Spring Security convention for roles. | Not automatically generated from Client ID or token audience. |
| **orders:read** | Scope name in AS metadata. | Needs to be mapped to the exact authority. |

The **hasRole("ADMIN")** method typically relies on the ROLE_ADMIN convention and does not automatically accept SCOPE_orders:read. When changing authority mapping via a custom introspector, all authorization rules/tests must be updated.

### 7.2. Scope Matching Must Be Unambiguous

Scopes per RFC 6749 are space-separated tokens. Do not use:

~~~text
scopeText.contains("read")
~~~

because orders:read:any or payments:read can cause false matches. Do not infer that orders:write implies orders:read, unless the AS–RS defines a clear policy that has been reviewed.

### 7.3. Introspection Is Active but Scope Is Not Returned

If the AS does not return scope while the endpoint requires SCOPE_orders:read, the hasAuthority rule will not be satisfied under the default mapping. That is a **deny**; do not default to granting broad permissions due to missing metadata.

If the AS has custom claims or a custom scope format, write **custom mapping** strictly from data authenticated by the AS, never from headers passed by the Client.

## 8. Distinguishing Route Authorization from Data Permissions

Example controller:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public OrderDto getOrder(@PathVariable String id,
                             Authentication authentication) {
        // Service này PHẢI xác minh subject/tenant/quyền với order id.
        return orderService.findVisibleTo(id, authentication);
    }
}
~~~

Suppose user-42's token has SCOPE_orders:read. If user-42 calls GET /api/orders/999 where order 999 belongs to user-99, the service **must deny** based on data permissions even though SecurityFilterChain let the route through.

You can use **@EnableMethodSecurity** and **@PreAuthorize** to move policies into the service layer, while testing the rules and how Authentication/subject is passed. You must not merely check authenticated and then query an order by an ID supplied by the Client.

### 8.1. A Complete API Decision

~~~text
allow(request) =
  trustedIntrospectionResult
  AND activeExactlyTrue
  AND receivingRSPresentInTrustedAudience
  AND tokenTemporalConstraintsSatisfied
  AND senderConstraintSatisfiedIfRequired
  AND routeRequiredScopesSatisfied
  AND objectTenantPolicyAllows(subject, object, action)
~~~

**Spring Security helps organize the pipeline**, but responsibility for defining audience, scope, and business permissions still belongs to the API and AS design teams.

## 9. Audience Validation: What Must Be Added Beyond a Minimal Configuration

In a multi-API system, **the right scope with the wrong audience must still be rejected**.

For example:

~~~text
Resource Server nhận request: orders-api
Token introspection:
    active = true
    aud = ["payments-api"]
    scope = "orders:read"

Kết quả:
    DENY: Token không dành cho orders-api.
~~~

A Resource Server configuration that only enables introspection and the **hasAuthority("SCOPE_orders:read")** rule must not be treated as proof that audience is checked. **By default, do not assume Spring Security automatically enforces an audience appropriate for your application.** Create an explicit policy and test it using tokens from another API.

### 9.1. Contract Between AS and RS

| Attribute | Who Decides? | RS Must Check |
|---|---|---|
| **Trusted Issuer / AS** | Configured/permitted AS. | Query only trusted endpoints and verify TLS; if the profile includes iss, check per contract. |
| **Audience** | Issued by AS per Client/grant/resource policy. | Matches current Resource Server; do not trust Client-supplied values. |
| **Scope** | Issued by AS per approved permissions. | Sufficient authority for the endpoint. |
| **Active/revocation/expiry** | AS manages token state. | Use only trusted metadata; do not accept expired/inactive tokens. |
| **Subject/tenant** | AS and domain identity/policy. | Valid user/tenant/object at the service layer. |
| **Sender constraint** | AS issues binding, RS verifies proof. | DPoP/mTLS if required by the token/API, no downgrade. |

**RFC 7662 defines aud as optional metadata**. If the AS does not return aud, the RS cannot infer “allowed for every API”. There are two safe options: require the AS to provide audience per contract, or use an **equivalent trusted per-RS token separation mechanism** that is designed and tested. Do not default to allowing access when metadata is missing.

### 9.2. Custom OpaqueTokenIntrospector Checking Audience

The following sample uses a typical **Spring Security 6.x** configuration style, delegating to **NimbusOpaqueTokenIntrospector**:

~~~java
package example.orders.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${security.expected-audience}") String expectedAudience) {

        OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                        introspectionUri, rsClientId, rsClientSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            Object aud = principal.getAttribute("aud");

            boolean matches = expectedAudience.equals(aud)
                    || (aud instanceof Collection<?>
                        && ((Collection<?>) aud).contains(expectedAudience));

            if (!matches) {
                throw new BadOpaqueTokenException("Token audience is not accepted");
            }
            return principal;
        };
    }
}
~~~

Configuration addition:

~~~yaml
security:
  expected-audience: orders-api
~~~

**Control points:**

1. **delegate.introspect(token)** must verify active status and the response against the trusted AS. If the delegate reports an invalid token/error, do not swallow the exception.
2. **expectedAudience** comes from the protected server's configuration; **do not take it from X-Audience, a Client-supplied host, or a query parameter**.
3. If **aud** is a string or collection, use **exact equality** matching. Do not use startsWith, substring contains, or vague wildcards.
4. If **aud** is missing or has the wrong type, the logic above **rejects**, matching the API's required-audience policy.
5. The snippet illustrates audience protection; production also needs validation for time, issuer/profile, token type, and sender constraint per the AS contract.
6. **NimbusOpaqueTokenIntrospector** is used to illustrate the Spring Security 6.x API; check the corresponding implementation/builder when upgrading versions.

### 9.3. Wiring the Custom Introspector into the Filter Chain

When Spring Boot uses an application-provided **OpaqueTokenIntrospector** bean, the corresponding Resource Server configuration can be used. To make the dependency explicit, the explicit configuration inside the SecurityFilterChain method is:

~~~java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http,
                        OpaqueTokenIntrospector audienceCheckingIntrospector)
        throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(audienceCheckingIntrospector)));
    return http.build();
}
~~~

This is a **replacement sample** for the API method part of the example in section 5, **not an extra SecurityFilterChain declaration for overlapping routes**. In real integration, combine rules, session/CSRF policy, and the introspector into **one properly ordered chain**. If there are multiple SecurityFilterChains, check that matchers and Order do not overlap incorrectly.

### 9.4. Issuer and Expiration Also Need Specific Policies

**Issuer:** If the application trusts only one AS, a fixed introspection URL configuration is an important boundary. If supporting multiple issuers, select the AS from a trusted mapping (tenant/route), not from the token string or a Client-supplied host; prevent tokens from AS A from being accepted under AS B's policy.

**Expiration:** The AS is responsible for evaluating whether a token is still active. If the AS returns **exp**, the RS/cache must not use the response after expiration. If the AS does not return exp, the cache policy must be finite and match freshness requirements.

**nbf/iat:** Temporal metadata, when returned, must be interpreted consistently per Unix timestamp/profile. **iat does not replace active/exp**, and cannot by itself prove a token is still allowed to be used.

**Token type:** Do not let refresh tokens or authorization codes be used as access tokens merely because they go through introspection; an AS/RS contract is needed to restrict accepted token types.

### 9.5. Avoiding Mistakes When Requesting Resources

If the AS supports [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707), the Client can request a token for a specific resource:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_AUTH>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

**resource** in the token request is an input request; **the AS still decides what audience to actually issue**. An AS might map the resource URI to the audience ID **orders-api**. Do not assume every AS returns aud as the exact URI or supports RFC 8707; verify your system's mapping.

## 10. Principal, Authentication, and Method Security

After Spring Security authenticates the token, controllers/services can read Authentication or OAuth2AuthenticatedPrincipal. However, they must come from the **authenticated Spring Security context**, not from claims taken from self-asserted request headers.

### 10.1. Reading Subject/Client When Needed

~~~java
@RestController
@RequestMapping("/api/me")
public class MeController {

    @GetMapping
    public Map<String, String> current(Authentication authentication) {
        // Tên principal đến từ dữ liệu authentication được xác minh.
        String name = authentication.getName();
        return Map.of("principal", name);
    }
}
~~~

The example only illustrates accessing the principal. A real backend **should not assume username is the database user ID**. With the client credentials grant, the principal may represent a Client rather than a user; the AS profile/contract determines how **sub/client_id/tenant** are mapped.

### 10.2. Method Security for Domain Permissions

With **@EnableMethodSecurity** enabled, you can use a bean to check object permissions:

~~~java
@Service
public class OrderQueryService {
    private final OrderRepository repository;
    private final OrderAuthorization orderAuthorization;

    public OrderQueryService(OrderRepository repository,
                             OrderAuthorization orderAuthorization) {
        this.repository = repository;
        this.orderAuthorization = orderAuthorization;
    }

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    public OrderDto getVisibleOrder(String orderId) {
        return repository.findProjectedOrder(orderId)
                .orElseThrow(NotFoundException::new);
    }
}
~~~

This is an **architectural pattern**; the dependent types (OrderDto, OrderRepository, OrderAuthorization, NotFoundException) must be defined in the project. The **canRead** method must check the tenant/subject and permission on **orderId**, not merely return true when the token has SCOPE_orders:read. For @PreAuthorize referencing parameter names, configure/discover parameter names properly per the build.

**Do not pass raw tokens into business services** when Authentication already provides sufficient information. This reduces Bearer credential exposure through logs, exceptions, or tracing at the business layer.

### 10.3. User-Delegated Tokens Differ from Workload Tokens

| Grant/Context | Principal May Represent | Permissions to Check |
|---|---|---|
| User-delegated authorization code | User and authorized Client. | Scope, tenant/object, consent/session. |
| Client credentials | Workload/Client. | Service account permissions and objects the workload may access. |
| Token exchange/on-behalf-of | May contain subject + actor depending on profile. | AS delegation policy, downstream audience, action permissions. |

**Do not create an all-powerful virtual user from client_id**. If client credentials are granted a read scope, the RS must still determine which data that workload is allowed to read.

## 11. Secret Management and the AS–RS Boundary

The credentials configured at **opaquetoken.client-id/client-secret** are the **Resource Server's (introspection caller's) credentials** in the example design. They are not the token the Client sends to the API.

### 11.1. Credential Classification

| Credential | Who Uses It? | Purpose | If Leaked |
|---|---|---|---|
| **Bearer access token** | Client presents to RS. | Permission to call APIs for allowed audience. | Can be replayed at the RS for the right audience while still active. |
| **billing-worker's client secret** | Confidential OAuth Client calling AS token endpoint. | Request new tokens per grant. | Can impersonate the Client to request tokens. |
| **orders-rs secret for introspection** | RS calling AS. | Query token status as an authorized caller. | Can abuse introspection/metadata within AS-permitted bounds. |
| **Refresh token** | Client uses at AS token endpoint. | Request new access tokens. | Can abuse grant repeatedly without additional protections. |
| **DPoP/mTLS private key** | Sender holds key, signs proof/proves mTLS. | Binds token to the key holder. | Can weaken sender constraint. |

### 11.2. Protection Principles

- Do not hardcode Client/RS secrets in Java/YAML repositories, Docker images, or frontend bundles.
- Use a secret manager, KMS, or controlled runtime injection with permissions scoped by service identity.
- TLS and certificate verification when the RS calls the AS.
- Do not send tokens/RS credentials to endpoints from Client input, avoiding SSRF/credential exfiltration.
- Do not log **Authorization Bearer headers**, Basic headers, token endpoint bodies, introspection form bodies, or sensitive response metadata.
- Rotate RS credentials independently from the client secret of applications requesting tokens.
- Separate production/staging and scope introspection permissions by audience/tenant when the AS supports it.
- Restrict introspection caller permissions: the orders-api RS does not need metadata for tokens intended only for payments-api.

### 11.3. Do Not Expose Introspection to the Browser

An SPA/public Client must not hold an introspection secret to ask the AS about a token itself and then inform the API that the token is active. **The RS must perform verification using a trusted source**, because self-reported Client data is not authorization evidence.

## 12. Introspection Performance and AS Outages

With an online introspection model, every request to the RS can trigger another HTTP request to the AS if there is no caching. This has a clear impact on **latency, throughput, tail latency, and failure dependency**.

### 12.1. Simple Latency Model

~~~text
T_total_API =
  T_gateway
  + T_authentication_and_introspection
  + T_authorization
  + T_business_logic
  + T_network
~~~

If introspection adds 25 ms to every request, a very fast API can be dominated by the verification path. The figure above is only an example; you must measure actual p50/p95/p99 and distinguish cache hits/misses.

**Do not assume opaque token introspection has a built-in positive cache in every Spring Security configuration.** The default mechanism may call the AS for every authentication; if caching is needed, inspect the actual implementation and design explicitly rather than guessing.

### 12.2. Timeout, Retry, and Circuit Breaker

A production design needs:

- **Finite connect/read timeouts** when calling the AS.
- Connection pooling and concurrency limits.
- Retries with a budget/deadline and backoff/jitter for transient errors **when safe**.
- A circuit breaker to avoid amplifying an AS outage.
- Per-client/per-API rate limiting when there is a risk of token guessing or request floods.
- Metrics for introspection p95/p99, 429/5xx, 401 caller errors, cache hits, and dependency unavailable.
- HA/multi-zone for the AS/token store according to API criticality.

Builders, HTTP client adapters, and timeout APIs of **OpaqueTokenIntrospector** can vary across Spring Security/Spring Boot versions. **Do not rely on default timeouts without verification**; configure/test the actual timeouts of the HTTP client used by the introspector.

### 12.3. AS Errors Must Fail Closed

~~~mermaid
flowchart TD
    A["RS cần xác minh token"] --> B{"Có cached introspection còn TTL và đúng ngữ cảnh?"}
    B -->|"Có"| C["Kiểm tra active, audience, scope, expiry, policy hiện tại"]
    B -->|"Không"| D["Gọi AS introspection qua TLS"]
    D --> E{"AS trả kết quả xác minh tin cậy?"}
    E -->|"Có"| F["Áp dụng metadata và quyền domain"]
    E -->|"Không, timeout/5xx/401 của caller"| G["Từ chối truy cập; lỗi phụ thuộc theo policy"]
    C --> H{"Mọi điều kiện đạt?"}
    F --> H
    H -->|"Có"| I["Cho phép thao tác"]
    H -->|"Không"| J["401/403 tùy nguyên nhân"]
~~~

**Do not do this:**

~~~text
catch (introspectionTimeout) {
    return permitAll();
}
~~~

If the AS returns active:false, that is an inactive-token result and must be rejected. If the AS times out or RS credentials are wrong, the RS **has no evidence the token is active**. You can use a valid, unexpired verified cache per policy, but must not allow requests merely to preserve uptime.

### 12.4. Do Not Equate 401 Invalid Token with 503 Dependency Outage

Spring Security may route some introspection exceptions into the authentication failure path. If the system wants to return **503 Service Unavailable** for an AS outage while still using **401 invalid_token** for genuinely inactive/wrong-audience tokens, you must:

1. Classify token errors vs transport/AS dependency errors **before** translating into HTTP.
2. Configure failure handlers/exception translation appropriate for the version.
3. Prevent attackers from triggering the 503 branch arbitrarily with malformed tokens.
4. Test AS timeout, 500, 429, TLS failure, and invalid RS credentials.
5. Preserve fail-closed behavior; do not let stale cache live indefinitely.

Do not copy a generic exception handler for all OAuth2AuthenticationException cases and blindly decide 503; invalid token errors still need the appropriate auth status code.

## 13. Introspection Caching: Speed and Freshness

A **positive cache** helps reduce AS load, but can delay awareness that a token has been revoked. Setting the TTL is a **security decision**, not merely a performance one.

### 13.1. Bound Cache TTL by Expiration

If the response has exp:

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

If exp is missing, an approved finite TTL is needed; never use an infinite TTL. When the AS returns active:false, negative caching, if any, must be **very cautious**, aligned with policy and the threat model (for example, a newly issued token not yet replicated to a read replica).

### 13.2. Cache Keys Need Proper Context

Do not build a global cache keyed only by raw token and reuse RS A's metadata as a result authorized by the AS for RS B. A safe cache may need:

~~~text
cache_namespace:
    trusted_issuer_id
    resource_server_identity
    tenant_context
    token_type_or_grant_context
    current_policy_version

lookup_key:
    HMAC(cache_key, raw_opaque_token)
~~~

This is a **conceptual model**; key encoding must be unambiguous, the HMAC key must be protected, and the cache must not log raw tokens. If the cache only stores introspection metadata, audience/scope must still be evaluated against the **current** policy after a cache hit.

### 13.3. Revocation and Cache Lag

Example:

~~~text
10:00:00 RS introspect token A -> active=true, cache 30 giây.
10:00:05 AS revoke token A.
10:00:10 RS còn cache active nếu chưa nhận invalidation.
10:00:30 Cache hết TTL, RS introspect lại -> active=false.
~~~

In a simple scenario, revocation awareness lag can be close to **25 seconds** after the AS revokes the token. In practice, AS state replication, caching at the AS, multiple regions, clock skew, and in-flight requests also affect this.

**Do not claim “immediate revocation” when relying solely on a database update.** Measure the revocation propagation SLO from the AS to requests being rejected by the RS.

### 13.4. Caching Must Not Extend Expired Tokens

When a cache entry has active:true, the RS must still not use the result after exp. During an AS outage, an expired-TTL cache entry must not be treated as “still active for a little longer” unless the system has another proven trust/freshness policy; in secure API design, **fail closed**.

### 13.5. Separate Token Cache and Data Permission Cache

- **Introspection cache** holds token status/scope/audience.
- **Authorization decision cache** may hold whether user-42 is allowed to read order-123 per policy/version.

The two types carry different risks. A token remaining active after a user's permissions are removed in the business database does not permit using an old allow decision cache indefinitely. An authorization decision cache must be bound to **subject, tenant, action, resource ID, policy version, and expiration** according to risk level.

## 14. Error Handling per RFC 6750 and API Behavior

Commonly used HTTP outcomes:

| Condition | Outcome to Consider | Notes |
|---|---|---|
| Missing Bearer token on protected route | **401 Unauthorized** with Bearer challenge. | Client needs to present an access token. |
| Malformed token or AS returns active:false | **401 invalid_token**. | Do not include raw token in error body. |
| Token active but wrong audience | **401 invalid_token** is usually appropriate. | Token is invalid for this RS. |
| Token right audience, missing route scope | **403 insufficient_scope**. | Refreshing the same grant does not automatically elevate permissions. |
| Token has scope but lacks object/tenant permission | **403/404** per policy. | Do not reveal object existence if policy requires concealment. |
| DPoP/mTLS-bound token missing proof | Reject per profile, usually **401** branch. | Do not downgrade to Bearer. |
| AS introspection timeout, 5xx, bad schema | **Fail closed**; **503** may be the status chosen by the application. | Do not conclude the token is inactive. |
| AS returns 401 due to wrong RS introspection credentials | RS configuration/credential error. | Do not turn this into “user must log in again” as the root cause. |

### 14.1. Illustrative Challenges

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

503 dependency notice:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

The HTTP 503 JSON body is an **illustrative API convention**, not a required body in RFC 7662. Do not return specifics like “this token exists but is for payments-api” to an unauthorized caller if it leaks token metadata.

### 14.2. 401 Must Not Cause an Infinite Refresh Loop

A Client may request a new token when the RS returns invalid_token according to policy. However, if the cause is **wrong audience**, a new token with the same old audience configuration will still be wrong.

**Do not retry infinitely:** the Client must select the right resource/scope from the AS and bound retry loops; 403 insufficient_scope or 503 introspection outage are not valid reasons to keep refreshing the same token family.

### 14.3. CORS Differs from CORS/Preflight and Authorization

CORS is a browser mechanism controlling cross-origin calls; it **does not verify access tokens**. You can configure CORS separately for browser APIs, but do not use a CORS allowlist as a substitute for audience, scope, or introspection.

An OPTIONS preflight may be handled per CORS configuration without requiring a Bearer token, yet the **actual API request** must still pass through SecurityFilterChain. Do not open up all routes just so preflight works.

## 15. A Resource Server Is Neither OAuth2 Login nor an Authorization Server

Spring Security provides several OAuth-related features, each with a different responsibility:

| Feature | When to Use | What It Does Not Mean |
|---|---|---|
| **oauth2ResourceServer().opaqueToken(...)** | API receives Bearer access tokens and introspects them. | Does not log users in or issue tokens. |
| **oauth2ResourceServer().jwt(...)** | API receives JWT access tokens and verifies via JwtDecoder. | Does not automatically introspect opaque tokens. |
| **oauth2Login(...)** | Web app logs users in via OAuth/OIDC. | Does not replace filters protecting Bearer APIs. |
| **oauth2Client(...)** | App acts as an OAuth Client calling other services/requesting tokens. | Does not automatically turn an API into a Resource Server. |
| **Authorization Server implementation** | Component issuing tokens, managing grants/revocation. | Not the default role of a Spring Security Resource Server. |

**An application can hold multiple roles**, such as a BFF acting as both an OAuth Client and having a Resource Server API, but it must separate SecurityFilterChain, secrets, session/CSRF, and trust boundaries appropriately.

### 15.1. A Common Design Mistake

Do not send requests like:

~~~http
GET /api/orders/123 HTTP/1.1
X-Token-Active: true
X-Token-Scope: orders:read
~~~

and treat that as token verification. Self-asserted headers from the Client do not replace AS introspection. Similarly, do not call introspection from the browser and then send `active:true` JSON to the backend.

**Only trusted sources and policies at the RS have the authority to decide access**.

## 16. Testing SecurityFilterChain with MockMvc

Tests should clearly separate **authorization policy** from **introspection integration**. MockMvc can simulate a successful Authentication to test routes/authorities; that does not prove the AS returned active or that audience was verified.

### 16.1. Example Testing Scope with opaqueToken() in spring-security-test

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void getOrderWithReadScopeReachesBusinessLayer() throws Exception {
        mvc.perform(get("/api/orders/123")
                .with(opaqueToken()
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void getOrderWithoutReadScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/orders/123")
                .with(opaqueToken()
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_payments:read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

**Conditions:** For the first test to return 200, the test application must have a valid endpoint/service fixture, order-123 data, and properly prepared object permissions. If the service layer rejects due to missing data/permissions, **returning 403/404 can also be valid**; in practice, mock the business service in a controlled way or assert the right result at the intended boundary.

**Important limitation:** the **opaqueToken() test helper** creates an authentication state for testing and **does not necessarily call the introspection endpoint**. A PASS result does not prove NimbusOpaqueTokenIntrospector connected to the AS or that the custom audience check works.

### 16.2. Route Matching Tests

Tests should include:

| Request | Authority | Expected at Route Layer |
|---|---|---|
| GET /api/orders/123 | SCOPE_orders:read | Passes route authorization, object policy still applies. |
| GET /api/orders/123 | SCOPE_payments:read | 403 due to missing scope. |
| POST /api/orders/123/cancel | SCOPE_orders:cancel | Passes route, cancellation conditions still apply. |
| POST /api/orders/123/cancel | SCOPE_orders:write | 403 if cancel requires its own scope. |
| POST /api/orders | SCOPE_orders:write | Passes route, order creation permission still applies. |
| GET /api/admin/audit | SCOPE_orders:read | Denied by fallback/rule, unless a separate policy exists. |
| GET /api/orders/123 with no token | No authentication | 401 per Bearer entry point. |

In addition, test **trailing slashes, URL-encoded paths, case sensitivity, routes outside /api/**, and other ordered filter chains. A route bypassing security due to a wrong matcher can nullify every token policy.

## 17. Integration Test: Simulating AS Introspection and Checking All Token States

An integration test needs to send a Bearer request through the **real filter chain** and have the **real OpaqueTokenIntrospector** call an **AS stub** over HTTP in a controlled environment. You can use WireMock, MockWebServer, or an appropriate stub service.

### 17.1. AS Stub Data

**Valid token** intended for orders-api:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

**Active token with wrong audience:**

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 1893492600
}
~~~

**Inactive token:**

~~~json
{"active": false}
~~~

The exp timestamps in the examples are illustrative Unix timestamps. In runnable tests, generate exp relative to a test clock or fixed clock; do not hardcode a past date that makes results time-dependent.

### 17.2. Test Flow to Prove

~~~mermaid
sequenceDiagram
    autonumber
    participant Test as Integration Test
    participant RS as Spring Security RS
    participant AS as Mock Introspection AS
    Test->>RS: GET /api/orders/123 + Bearer test_token_A
    RS->>AS: POST /introspect, client auth + token A
    AS-->>RS: active=true, aud=orders-api, scope=orders:read
    RS->>RS: Custom audience validation và scope rule
    RS-->>Test: Kết quả đúng business fixture
    Test->>RS: GET /api/orders/123 + Bearer test_token_B
    RS->>AS: POST /introspect, token B
    AS-->>RS: active=true, aud=payments-api, scope=orders:read
    RS-->>Test: 401 / token invalid tại orders-api
~~~

**Important:** If a test replaces OpaqueTokenIntrospector with a mock returning an allowed principal, it **does not test** the code that builds the HTTP introspection call, caller auth, HTTP error handling, or custom audience wrapper. Maintain **a separate suite that goes through a real HTTP stub**.

### 17.3. Verify Secrets/Authorization Headers Do Not Leak

With a mock AS, assert that the RS sends the correct Client authentication per contract while **not writing credentials into logs/traces**. Use **dummy test-only** tokens/caller credentials, never production secrets.

Mandatory integration cases:

1. AS returns active:false.
2. AS returns active:true, wrong aud.
3. AS returns active:true, missing aud.
4. AS returns active:true, missing scope.
5. AS returns HTTP 200 but active is a string instead of a Boolean.
6. AS returns timeout, 429, 5xx.
7. AS returns 401 due to wrong RS credentials.
8. Introspection endpoint has invalid TLS/certificate.
9. AS returns a past exp or RS cache exceeds exp.
10. AS returns a token with a different issuer/profile than the contract if the app requires checking it.
11. Multiple issuers/tenants coexist without metadata cross-contamination.
12. Sender-bound token missing DPoP/mTLS proof if the system supports binding.

### 17.4. Separate Unit Test for the Custom Audience Decorator

Real HTTP is not needed to test audience matching. Create a fake delegate returning OAuth2AuthenticatedPrincipal with:

~~~text
Case A: aud = "orders-api"                      => ACCEPT
Case B: aud = ["orders-api"]                    => ACCEPT
Case C: aud = ["payments-api"]                  => REJECT
Case D: aud = "orders-api-staging"              => REJECT
Case E: aud = null                             => REJECT
Case F: aud = 123                              => REJECT
Case G: aud = ["payments-api","orders-api"]     => ACCEPT chỉ khi AS policy cho phép multi-audience
~~~

**ACCEPT** here only means passing the **audience step**, not having sufficient route/object permissions. The data types tested must match the response schema/claim conversion returned by the real introspector.

## 18. Case Study: orders-api and payments-api Sharing an AS

### 18.1. Context and Requirements

A platform has:

- **AS:** auth.example.test.
- **Client:** shopping-web.
- **Spring Security RS O:** orders-api, expected audience **orders-api**.
- **Spring Security RS P:** payments-api, expected audience **payments-api**.
- **Token O:** opaque token, scope orders:read, aud orders-api.
- **Token P:** opaque token, scope payments:read, aud payments-api.
- **RS introspection credentials:** separate orders-rs and payments-rs.

The system requires rejecting tokens meant for the wrong API even when both RSes trust the same AS.

### 18.2. Mistake When Checking Only Scope

A request to orders-api:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_P>
~~~

The AS might return:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"]
}
~~~

If the application only checks **hasAuthority("SCOPE_orders:read")**, token P can pass the route step despite not being meant for orders-api. That is **cross-resource token substitution**.

**Proper fix:** A custom OpaqueTokenIntrospector or equivalent policy from a trusted source checks **audience orders-api** before treating the token as authenticated/authorized for this API.

### 18.3. Token O Leaked via Trace

If a proxy logs:

~~~text
http.request.header.authorization =
    "Bearer <TOKEN_O>"
~~~

anyone reading the trace can try using token O at orders-api. Audience restriction **does not by itself prevent same-audience replay**.

Additional measures:

- Do not capture raw tokens in logs/traces; apply redaction at the source.
- Short lifetime and revocation via the AS on incidents.
- RS introspection cache TTL aligned with the security SLO.
- Object/tenant authorization on order ID.
- Sender-constrained tokens such as DPoP/mTLS if the AS, Client, and RS support the right profile.

### 18.4. Case Study Conclusion

Three distinct layers:

~~~text
Lớp 1 — AS: token active, issuer/resource, lifetime, revoke.
Lớp 2 — Spring Security RS: đúng audience + scope theo route.
Lớp 3 — Domain Service: đúng user/tenant/order/action, policy nghiệp vụ.
~~~

Omitting one layer can create a vulnerability even if the other two layers work properly.

## 19. Practical Implementation Checklist

### 19.1. Spring Security Configuration

- [ ] Selected **opaque-token introspection** instead of a JWT decoder when tokens follow the opaque model.
- [ ] Spring Resource Server dependency and DSL version match.
- [ ] Introspection URI points to a trusted AS, verifies TLS, and is not taken from Client requests.
- [ ] RS's own credentials are injected from a secret source, not hardcoded.
- [ ] SecurityFilterChain protects the right routes and has an appropriate deny fallback.
- [ ] HTTP method/path matchers are tested, including specific routes and URL encoding.
- [ ] Authentication is stateless when the API is truly Bearer-only.
- [ ] CSRF policy matches how browsers send credentials; not disabled mechanically.
- [ ] CORS is handled separately and not treated as authorization.
- [ ] Health/metrics endpoints have clear policies and do not accidentally expose sensitive data.

### 19.2. Tokens and Permissions

- [ ] Accept only trusted AS/issuers and introspection responses with valid schema.
- [ ] **active must be Boolean true**, never inferred from HTTP 200.
- [ ] Audience matches this RS or has a trusted mapping; missing aud does not default to allow.
- [ ] Scopes match endpoints and map to authorities per convention.
- [ ] Expiration, revocation, token type, and binding are enforced per contract.
- [ ] Object/tenant/business authorization is checked independently of SCOPE_.
- [ ] Tokens for other API audiences are rejected at both gateway and backend.
- [ ] Multi-audience, multi-issuer, and tenant boundaries have dedicated policies/tests.
- [ ] If DPoP/mTLS is required, proof is verified and never downgraded to Bearer.

### 19.3. Reliability and Operational Security

- [ ] Introspection client has finite connect/read timeouts and pooling.
- [ ] Retry/backoff/circuit breaker are tested when the AS is slow/down.
- [ ] AS errors never lead to fail open.
- [ ] Invalid tokens are distinguished from introspection unavailable per HTTP policy.
- [ ] Introspection cache (if any) bounds TTL by exp and revocation SLO.
- [ ] Cache separates issuer, RS identity, tenant, and policy context when needed.
- [ ] Process exists to rotate/revoke RS introspection credentials.
- [ ] Never log Bearer tokens, Basic credentials, token form bodies, or sensitive response metadata.
- [ ] AS token issuance/revocation and RS cache propagation are observed via metrics.
- [ ] Plans exist for AS outage/DB replica lag and incident response.

### 19.4. Pre-Deployment Testing

- [ ] MockMvc tests route scopes and fallbacks, without treating test helpers as real introspection.
- [ ] Integration tests include an AS stub and Bearer requests through the filter chain.
- [ ] Test active:false, wrong audience, missing aud, missing scope, expired, and revoked.
- [ ] Test AS timeout/401 caller/429/5xx/invalid schema.
- [ ] Test object/tenant authorization across different subjects.
- [ ] Test header spoofing and backend gateway bypass.
- [ ] Test that credentials are not leaked via traces/error responses.
- [ ] Test revocation latency with caches/replicas enabled.
- [ ] Ensure sample/test credentials are not production secrets.

## 20. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| “Spring Security receives a Bearer header so the token is accepted.” | Introspection or validation, audience/scope policies, and object permissions are required. |
| “An opaque token is a JWT that has been encrypted.” | Opaque is a handle/string that does not self-provide claims the way decoding a JWT does. |
| “Just setting introspection-uri makes every route automatically secure.” | You must design SecurityFilterChain and authorization rules, and test fallbacks. |
| “active:true automatically proves the right audience.” | A token can be active yet intended for another API. |
| “Spring checks audience by application name by default.” | Must not be assumed; explicit mapping/validation is required. |
| “HTTP 200 introspection means active.” | active is a Boolean in the body and may be false. |
| “AS returning 401 on introspection means the user's token was revoked.” | The RS credentials may be wrong; that is a dependency error. |
| “SCOPE_orders:read is the same as ROLE_ADMIN.” | Authority and role are two different conventions. |
| “A read scope allows reading every order.” | Subject, tenant, and object must still be checked. |
| “Client ID is the subject of every grant.” | Client credentials and user-delegated grants differ. |
| “Spring Security automatically revokes tokens on logout.” | Token state/revocation belongs to the AS/policy; an explicit mechanism is required. |
| “Opaque tokens always call the AS on every request with standard automatic caching.” | Behavior depends on configuration/implementation; do not assume caching. |
| “An active cache can be used forever when the AS is down.” | Caches need TTL, must not exceed exp, and must match context. |
| “If the AS is down, temporarily allow requests.” | Fail open creates a vulnerability; fail closed when lacking trusted evidence. |
| “401 invalid_token, 403 insufficient_scope, and 503 AS outage are the same.” | Their causes and handling differ. |
| “Disabling CSRF is mandatory for REST.” | Depends on credential type/browser flow; evaluate the threat model. |
| “CORS protects the API instead of authentication.” | CORS neither verifies access tokens nor authorizes data. |
| “Using MockMvc opaqueToken() already proves real introspection.” | The helper may skip network/validators; an AS stub integration test is needed. |
| “If there is an AS, all data in the token is trustworthy for granting access.” | The RS must still verify the contract, audience, scope, subject, and business policy. |
| “Opaque tokens do not need protection from logs.” | Raw Bearer tokens can still be replayed. |
| “Client secrets in application.yml are harmless because they are server-side.” | Secrets in repositories/images/logs can still leak; secret management is needed. |

## 21. Self-Check Questions

1. Distinguish Resource Server, Authorization Server, and OAuth Client in the orders-api example.
2. Why must Spring Security verify a Bearer token instead of trusting any Authorization header?
3. How does an opaque token differ from a JWT in its verification mechanism?
4. What are the roles of BearerTokenAuthenticationFilter and OpaqueTokenIntrospector?
5. Which Boot properties define the introspection URI and RS caller credentials?
6. Why must the RS's introspection credentials differ from a public Client's permissions?
7. An introspection call returns HTTP 200 and active:false: what must the RS do?
8. A token with active:true, aud=payments-api, scope=orders:read is sent to orders-api. Why must it be rejected?
9. If the AS does not return aud but the API requires an audience, what are the safe options?
10. Why must a custom audience validator use exact match rather than startsWith?
11. Distinguish SCOPE_orders:read from ROLE_ADMIN and hasRole/hasAuthority.
12. When scope is missing from introspection, should a rule requiring SCOPE_orders:read allow the request?
13. Why is SessionCreationPolicy.STATELESS useful for a Bearer-only API?
14. In what cases can disabling CSRF pose a risk even on a REST endpoint?
15. Can a Client with orders:read view another tenant's orders?
16. When AS introspection times out, why can it not return active:false or true as if verified?
17. When RS AS credentials are wrong and the AS returns 401, should the client app keep refreshing tokens?
18. How must the introspection cache bound TTL by exp?
19. If the AS revokes a token 5 seconds after the RS caches active for 30 seconds, how much lag risk remains in the simple example?
20. Why does metadata cached by orders-rs not automatically apply to payments-rs?
21. What does MockMvc opaqueToken() verify and what does it skip?
22. Design an AS stub integration test for an active token with the wrong audience.
23. Distinguish Spring oauth2ResourceServer, oauth2Client, oauth2Login, and Authorization Server.
24. When gateway route /payments is misconfigured, where must audience be tested?
25. Propose a production checklist to protect RS credentials while maintaining introspection SLO during an AS outage.

**Remember:** **Spring Security Resource Server** protects APIs by extracting Bearer access tokens, verifying via **RFC 7662 introspection** in opaque mode, and then applying **SCOPE_ authorities**, audience, and business permissions. **Introspection active=true is necessary but not sufficient**: the token must match the Resource Server, scope/expiry/binding, and subject permissions on the data. Keep **introspection credentials server-side**, configure timeouts/cache/revocation explicitly, **fail closed** when unable to verify, and test with both MockMvc and a real AS stub. Spring Security is the enforcement layer, not a replacement for authorization policy design in the AS and domain service.

## References

- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 mTLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
