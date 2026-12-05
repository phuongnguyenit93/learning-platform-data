# What OpaqueTokenIntrospector Is

> **Chapter:** OpaqueTokenIntrospector  
> **Lesson:** What OpaqueTokenIntrospector Is  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand the **OpaqueTokenIntrospector** interface in Spring Security Resource Server, its role in verifying an **opaque access token** using **OAuth 2.0 Token Introspection (RFC 7662)**, how to use metadata such as **active, scope, audience, exp**, conversion to **OAuth2AuthenticatedPrincipal/GrantedAuthority**, Spring Boot configuration, and distinguishing token errors from Authorization Server incidents. After this lesson, you can explain the boundary of responsibilities between the Authorization Server, introspector, authentication filter, authorization policy, cache, and downstream API; implement, extend, and test without weakening security.

## 1. Concise Definition

**OpaqueTokenIntrospector** is a **Spring Security interface** used in OAuth 2.0 Resource Server to **inspect an access token through the introspection mechanism**, then return an **OAuth2AuthenticatedPrincipal** object if verification succeeds.

Class path:

~~~java
org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector
~~~

Core contract:

~~~java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

This is a **simplified signature for learning**, omitting imports and Javadoc documentation; it is not a full copy of the framework source.

- **Input:** the token string received by the Resource Server from the Client.
- **Processing:** the implementation checks the token against an authoritative source and maps the trusted result. A common implementation calls the Authorization Server's (AS) introspection endpoint.
- **Success output:** an **OAuth2AuthenticatedPrincipal** carrying a name, attributes, and authorities.
- **Failure output:** a corresponding exception; must not create a principal with permissions on its own if the token is invalid or has not been verified.

Put simply:

> OpaqueTokenIntrospector answers the question: “After verifying the presented token, what are the trusted principal and the permission information that can be used for this request?”

**Do not confuse it with an object that issues tokens itself, a database token store, or a controller receiving an Authorization header.**

### 1.1. Context Example

The Client calls the API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Resource Server **orders-api** cannot decode claims on its own the way JWT does because the token may simply be a random string. Spring Security uses OpaqueTokenIntrospector to ask the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RESOURCE_SERVER_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

The AS returns an example response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Spring creates a principal containing the subject, metadata, and corresponding authority. Only after that does policy check scope, ownership, tenant, and route to decide whether reading order 123 is allowed.

### 1.2. What Must Not Be Inferred

Do not conclude:

- That a token is valid simply because it is a long string or has high randomness.
- That a token has permissions on every API simply because the AS returns **active=true**.
- That Spring automatically verifies all **audience, token class, tenant, and domain rules** simply because opaque token is configured.
- That OpaqueTokenIntrospector revokes or refreshes tokens on its own.
- That manually creating **DefaultOAuth2AuthenticatedPrincipal** means the token was issued by the AS.
- That an introspection failure due to timeout means the user's token has expired.

## 2. Why Does a Resource Server Using Opaque Tokens Need an Introspector?

An **opaque access token** usually does not carry a format that the Resource Server is permitted to decode or whose signature it can verify on its own. The AS holds the authoritative state and metadata, such as whether the token exists, is still active, its expiration, and its scopes.

An illustrative token example:

~~~text
nqK3z9wQ4Vc1P7Yx8hD0sR5M...opaque...
~~~

A token does not necessarily have to be a three-part header.payload.signature JWT. To verify this token, the RS needs to communicate with the AS or a trusted state source authorized by the AS.

### 2.1. Opaque vs JWT

| Property | Opaque access token + introspection | JWT access token + local validation |
|---|---|---|
| Token form | String that does not need decodable claims | JWT with header/payload/signature |
| Who provides state? | AS/authoritative token state | AS issues a signed token |
| Common RS verification method | Call introspection to check state | Verify signature, issuer, exp, aud, claims |
| Early revocation | Can be reflected on a new introspection call | Requires additional mechanisms for immediate revocation |
| Network dependency | Usually requires AS or verified cache | Can be verified offline with trusted keys |
| Failure mode | AS timeout/introspection unavailable | Key rotation/JWKS/config/signature errors |
| Spring object | OpaqueTokenIntrospector | JwtDecoder/validators |

**A JWT can still be inspected via introspection** if the architecture chooses that flow. A string looking like a JWT does not force using JwtDecoder; what matters is the verification contract applied by the AS and RS.

### 2.2. Why Not Check the Format Yourself?

An incorrect code snippet:

~~~java
// KHÔNG DÙNG: token trông hợp lệ không chứng minh AS đã cấp.
if (token != null && token.length() > 32) {
    return buildAuthenticatedPrincipal("user-42");
}
~~~

An attacker-generated string can also be longer than 32 characters. The interface requires implementations to **actually verify**, not guess.

### 2.3. When Has a Token Expired?

The AS can determine whether a token is expired/revoked. The RS may additionally need **exp** to bound cache TTL and re-check expiration. Do not treat a previously created principal as evidence that the token remains active indefinitely.

## 3. Position of OpaqueTokenIntrospector in the Architecture

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque token"| G["Gateway / TLS"]
    G --> R["Spring Resource Server"]
    R --> F["Bearer token authentication filter"]
    F --> I["OpaqueTokenIntrospector"]
    I -->|"HTTPS + RS auth"| A["Authorization Server"]
    A --> T[("Token state")]
    A -->|"active, scope, aud, exp"| I
    I --> P["OAuth2AuthenticatedPrincipal"]
    P --> X["BearerTokenAuthentication"]
    X --> S["SecurityContext"]
    S --> Z["Controller + domain authz"]
    Z --> D[("Orders data")]
~~~

Reading from left to right:

1. The Client obtains an access token through an appropriate OAuth grant.
2. The Client presents the token to the Resource API via the Authorization header.
3. Spring Security identifies that the request carries a Bearer credential.
4. The authentication provider calls **OpaqueTokenIntrospector.introspect(rawToken)**.
5. The implementation contacts the AS or uses a trusted data/token status source.
6. If successful, a principal is created from the verified metadata.
7. The framework creates **BearerTokenAuthentication** and stores it in SecurityContext.
8. HTTP authorization, method security, and domain services use the principal/authorities to decide permissions.

### 3.1. The Introspector Sits at the Authentication Step

**Authentication** answers whether the token/principal is trusted. **Authorization** answers whether this principal is allowed to perform a specific action.

OpaqueTokenIntrospector sits on the authentication side, though it may enforce necessary **policy gates** before creating a principal, such as requiring the right audience. Afterward, the route/service continues checking scope and object-level permissions.

### 3.2. The Introspector Does Not Replace AuthorizationManager

An active token with scope orders:read is not guaranteed to be allowed to view another person's order. Domain authorization must verify the object/tenant.

### 3.3. AS and RS Need a Clear Contract

It is necessary to agree on:

- Which AS is trusted?
- Introspection endpoint and authentication method for the RS caller?
- Which metadata does the AS return?
- Does the AS guarantee that only access tokens are considered active for the RS?
- Is audience required and in what format?
- How is exp expiration guaranteed/normalized?
- What prefix do AS-issued scopes receive when mapped to GrantedAuthority?
- Does the token have a DPoP/mTLS sender constraint?
- What are the cache TTL and revocation budget?

These policies cannot be fully inferred from the interface name alone.

## 4. Two Core Interfaces and Related Classes

| Component | Primary Package | Responsibility |
|---|---|---|
| **OpaqueTokenIntrospector** | oauth2.server.resource.introspection | Token introspection contract |
| **OAuth2AuthenticatedPrincipal** | oauth2.core | Principal name/attributes/authorities |
| **DefaultOAuth2AuthenticatedPrincipal** | oauth2.core | Implementation wrapping the principal |
| **SpringOpaqueTokenIntrospector** | oauth2.server.resource.introspection | Spring's HTTP introspection implementation |
| **BearerTokenAuthentication** | oauth2.server.resource.authentication | Authentication object from Bearer opaque flow |
| **BearerTokenAuthenticationFilter** | oauth2.server.resource.web.authentication | Extracts token and starts authentication flow |
| **BearerTokenResolver** | oauth2.server.resource.web | Extracts Bearer credential from request |
| **SecurityFilterChain** | web/config | Security configuration for Servlet API |
| **ReactiveOpaqueTokenIntrospector** | oauth2.server.resource.introspection | Reactor-style introspection contract |
| **JwtDecoder** | oauth2.jwt | Verifies JWT, not an opaque introspector |

### 4.1. OpaqueTokenIntrospector Has Only One Primary Responsibility

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

If the implementation cannot verify the token, **it must not return a fake valid principal**. It must report an appropriate error.

### 4.2. What Does OAuth2AuthenticatedPrincipal Contain?

~~~java
String name = principal.getName();
Map<String, Object> attributes = principal.getAttributes();
Collection<? extends GrantedAuthority> authorities = principal.getAuthorities();

Object audience = principal.getAttribute("aud");
~~~

- **getName():** the principal's name according to the mapper/AS profile.
- **getAttributes():** metadata mapped from a trusted source.
- **getAuthorities():** Spring permissions used for authorization.
- **getAttribute():** single-field accessor, may be null and type depends on the mapper.

### 4.3. Authentication Differs from Principal

A **BearerTokenAuthentication** includes the principal and Spring's Authentication information. In the Servlet Resource Server opaque flow, **Authentication#getPrincipal()** is usually **OAuth2AuthenticatedPrincipal**, not Jwt.

Do not force-cast to **OAuth2User**, **OidcUser**, or **Jwt** simply because the application uses OAuth2.

### 4.4. Class Names and APIs May Change Across Versions

The examples below use modern Spring Security 6.x (especially 6.5+) and should be checked against the project's dependency BOM. Older APIs such as **NimbusOpaqueTokenIntrospector** and instantiation patterns may differ. Do not mechanically mix Spring Security 5.x guides with 7.x.

## 5. Introspection According to RFC 7662

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) describes how a protected resource can ask the AS about a token's **state and metadata**.

### 5.1. Request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

- **token:** the token string to inspect.
- **token_type_hint:** only a hint to help the AS look up the token; **does not** prove the credential type.
- **Authorization:** credential of the RS/introspection caller; **not** the end user's access token.
- **HTTPS:** protects the token and caller credential from eavesdropping in transit.

The example using Basic Client Authentication is a common profile; the AS may require a different form of introspection caller authentication as agreed.

### 5.2. Response active=true

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300,
  "iat": 1893488400
}
~~~

**active=true** means the AS confirms the token is currently active within that introspection context. It **does not automatically grant permissions on every Resource Server**.

### 5.3. Response active=false

~~~json
{
  "active": false
}
~~~

The AS may return false if the token does not exist, is inactive, is not within the scope permitted for the introspection caller, or for reasons the AS does not disclose. The RS should not log the raw token to “debug” active=false.

### 5.4. Metadata Fields and Optionality

| Field | Role | Notes |
|---|---|---|
| **active** | Token status | Core/required field of the response |
| **scope** | OAuth scope | May be absent; usually a space-separated string |
| **client_id** | Client recorded by the AS | May be absent or not a user identity |
| **sub** | Token subject | May be a user or another entity |
| **aud** | Resource/audience | May be absent; RS should have a contract requiring it if needed |
| **iss** | Token issuer | May be absent depending on profile |
| **exp** | Expiration in Unix time seconds | May be absent; contract needed for safe caching |
| **iat/nbf** | Issued-at / not-before time | Profile-dependent |
| **token_type** | OAuth token usage type | Not always present, and does not prove credential type |
| **cnf** | Sender confirmation metadata per profile | Extension from related standards |

**Do not assume all fields are required by RFC 7662.** Additional mandatory fields come from the AS/RS contract and policy.

### 5.5. The Introspection Caller Must Also Be Authorized

An RS having introspection credentials does not mean it is allowed to view metadata of every token in the organization. The AS must **authenticate and authorize the caller**, limiting audience/resource/tenant and disclosed metadata. This is especially important if an RS is compromised.

### 5.6. RFC 7662 Does Not Define a Refresh Flow

Introspection only queries status. It does not issue a new access token, does not issue a refresh token, and is not synonymous with **RFC 7009 token revocation**. Keep token issuance/revocation separate from validation.

## 6. Transforming the Introspection Response into a Principal

A typical opaque introspector processes:

~~~text
AS introspection response
  -> kiểm tra active và response có thể tin
  -> chuẩn hóa fields theo Spring
  -> lấy name (thường từ sub)
  -> xây attributes Map<String, Object>
  -> ánh xạ scope thành GrantedAuthority
  -> OAuth2AuthenticatedPrincipal
~~~

### 6.1. Scope → GrantedAuthority

The AS may return:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "user-42"
}
~~~

Spring Resource Server opaque token usually maps scopes to authorities:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

With changes across Spring Security versions, the authorities collection may contain additional authorities representing authentication factors; you should not assert that there are **only** two SCOPE_ entries if policy only needs to check the presence of a specific permission.

### 6.2. Name Usually Comes from sub

~~~java
String name = principal.getName();
~~~

Do not assume every name is a user ID:

- For a **client_credentials** token, the principal may represent a Client/workload.
- In a multi-AS system, the same sub string does not mean the same identity.
- A custom introspector may set name from another verified field.

### 6.3. Claim Types

JSON data:

~~~json
{"exp": 1893489300, "aud": ["orders-api"]}
~~~

may be represented by the Spring converter with exp as an **Instant**, aud as a List, or a normalized type. Custom code must validate types and handle null.

Wrong:

~~~java
Long exp = principal.getAttribute("exp");  // có thể không phải Long
~~~

Better:

~~~java
Object expValue = principal.getAttribute("exp");
if (expValue instanceof Instant expiration) {
    // Policy expiration với Clock thích hợp.
} else if (expValue instanceof Number unixSeconds) {
    // Chuẩn hóa Unix epoch seconds.
} else {
    // Từ chối nếu policy RS yêu cầu exp.
}
~~~

### 6.4. Principal Is a Snapshot, Not a Token State Store

After the AS revokes a token, a cached principal does not update itself. Cache duration must be bounded and revocation must be accounted for according to policy.

## 7. Configuring Spring Boot Resource Server to Use Opaque Tokens

A Spring Boot Servlet REST API project can use application.yml configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_RUNTIME_SECRET
~~~

**The secret value is only a placeholder.** Do not put real Client secrets into Git, docs, logs, or shared examples. Use a secret manager/environment/config injection protected by infrastructure.

### 7.1. Maven Dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
~~~

Let the Spring Boot BOM manage versions. Do not pick random versions that cause Spring Framework/Security API mismatches.

### 7.2. Configuring SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authz -> authz
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

This is an illustrative **authentication** configuration for an API; production needs additional policies for scope, audience, domain, API methods, contextual CORS/CSRF, and Actuator protection.

### 7.3. Auto-configuration

When the right dependencies and properties are present and not overridden by another bean/DSL, Spring Boot can auto-create an introspector so Spring Security calls the AS endpoint.

If the application registers its own **OpaqueTokenIntrospector** bean, you must verify that Spring uses that exact bean and does not bypass policy decorators under the actual configuration.

### 7.4. Do Not Put Secrets in Source

~~~java
// ANTI-PATTERN:
.clientSecret("production-secret-written-in-code")
~~~

Do not use for real. If using a secret manager, access must be restricted and rotation lifecycle controlled.

### 7.5. CSRF Note

A REST API using only the Authorization Bearer header typically has a different CSRF assessment than a cookie-based application. **Do not blindly copy a CSRF-disable configuration** from a minimal example into an application that uses sessions/cookies; base the decision on the API's threat model.

## 8. Java DSL: Specifying OpaqueTokenIntrospector Explicitly

Besides properties, you can create a Spring bean.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(settings.introspectionUri())
            .clientId(settings.clientId())
            .clientSecret(settings.clientSecret())
            .build();
    }
}
~~~

**IntrospectionSettings is an illustrative application abstraction**, which needs to be backed by properties/secret manager. This builder pattern applies to Spring Security versions that support the builder; in older versions, consult the corresponding API rather than forcing it to compile.

### 8.1. Why Use SpringOpaqueTokenIntrospector?

This implementation provides the foundation for calling the introspection endpoint, authenticating the caller, handling the HTTP response, and creating a principal according to Spring. You do not need to write a new HTTP client yourself just to POST a token if the default satisfies the integration.

### 8.2. When Is Customization Needed?

- Checking audience when the AS does not enforce it per RS audience.
- Enforcing exp/token class/issuer metadata according to policy.
- Mapping custom roles/authorities from verified metadata.
- Tuning network timeouts/HTTP client appropriate for the version.
- Adding safe telemetry or bounded caching.
- Supporting special verified contracts with the AS.

However, a custom implementation must not turn a **raw input token** directly into an authenticated principal while bypassing authoritative verification.

### 8.3. Should You Use NimbusOpaqueTokenIntrospector?

Some older projects and Spring Security docs use **NimbusOpaqueTokenIntrospector**. Current API lines also have **SpringOpaqueTokenIntrospector**; constructors, builders, and deprecated status may change across versions. Do not choose a class based on old advice without checking your project's BOM/Javadoc.

## 9. Concrete Spring Authentication Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager/Provider
    participant I as OpaqueTokenIntrospector
    participant A as AS Introspection Endpoint
    participant S as SecurityContext
    participant B as Business API

    C->>F: Authorization Bearer AT
    F->>M: BearerTokenAuthenticationToken
    M->>I: introspect(rawAT)
    I->>A: POST token + caller auth qua TLS
    A-->>I: active, scope, sub, aud, exp
    I-->>M: OAuth2AuthenticatedPrincipal
    M-->>F: BearerTokenAuthentication
    F->>S: set Authentication
    F->>B: Continue chain
    B->>S: @AuthenticationPrincipal / Authentication
    B->>B: Authorize route + object
    B-->>C: Response
~~~

### 9.1. BearerTokenAuthenticationToken Is the Request Credential

Before verification, Spring uses an Authentication request/token object containing the raw access token. Do not treat it as an authenticated principal.

### 9.2. BearerTokenAuthentication Is the Result

After the introspector succeeds, the provider creates a **BearerTokenAuthentication** from the OAuth2AuthenticatedPrincipal and authorities. This is the Authentication object placed by the framework into the request's SecurityContext.

### 9.3. SecurityContext Does Not Verify Tokens on Its Own

SecurityContext only holds the authentication state of the execution context. If you manually set SecurityContext with a principal self-claimed by the Client, the framework may trust false data.

### 9.4. OpaqueTokenIntrospector Does Not Run Everywhere Code Reads the Principal

When a Controller receives @AuthenticationPrincipal, Spring reads the result from SecurityContext; it does not send a new introspection request for every call to getName() or getAttribute().

## 10. Reading the Principal in Controller and Service

### 10.1. Controller Receiving @AuthenticationPrincipal

~~~java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WhoAmIController {

    @GetMapping("/whoami")
    Map<String, Object> whoami(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of("name", principal.getName());
    }
}
~~~

This endpoint should only be used after the security chain protects the request; keep in mind principal.getName() may not be a user identity depending on the grant.

### 10.2. Protecting Scope in Method Security

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
~~~

In the service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOrder(
            String orderId,
            TrustedActorContext actor) {
        return authorizedOrderRepository.read(orderId, actor);
    }
}
~~~

**TrustedActorContext/authorizedOrderRepository are illustrative application classes**, requiring ownership/tenant checks to be implemented. Distinguish between scope permission and domain authorization.

### 10.3. getAuthorities() Differs from getAttributes()

- **getAuthorities():** list of permissions for Spring to check.
- **getAttributes():** Map of metadata mapped by the introspector, requiring type/trust checks.
- **getName():** principal identifier according to the mapping.

Do not use an attributes map from a user profile sent by the Client as GrantedAuthorities.

### 10.4. Avoid Returning All Attributes

Do not implement a debug endpoint returning principal.getAttributes() directly in an HTTP response: metadata may contain subject information, roles, tenant, exp, cnf, or internal data.

Only return allowed DTOs/fields according to domain policy and privacy rules.

## 11. How Do HTTP 401 and 403 Relate to the Introspector?

| Situation | Authentication or authorization? | Usually appropriate result |
|---|---|---|
| No access token sent for protected route | Authentication | HTTP 401 |
| Unknown or revoked token | Authentication | 401 invalid_token |
| Expired token | Authentication | 401 invalid_token |
| Active token with wrong audience | Authentication/RS audience policy | Reject before route permissions |
| Token has insufficient scope | Authorization | 403 insufficient_scope |
| Token has right scope but wrong tenant/owner | Domain authorization | 403 or deny policy |
| AS timeout, no valid cache | Dependency unavailable | Fail closed; infrastructure response per mapping |
| Wrong introspection caller credential | Authentication error between RS and AS | Do not create principal; investigate config/identity |
| Invalid DPoP/mTLS proof | Sender verification | Reject per corresponding profile |

### 11.1. active=false Differs from AS HTTP Errors

- **HTTP 200 + active=false**: the AS does not confirm the token is active.
- **HTTP 401/403 at the introspection endpoint**: the RS caller lacks sufficient permissions.
- **HTTP 500/timeout**: the AS or connection path does not allow concluding fresh status.

Do not turn a timeout into **active=true** to maintain availability. Do not assume an AS 401 means the end-user token expired.

### 11.2. Spring Does Not Always Return 503 by Default

By design, you can choose HTTP 503 when token verification is unavailable; **do not claim that every Spring Security exception automatically maps to 503**. Proper exception handling configuration and version-specific integration tests are needed.

### 11.3. Do Not Print Raw Tokens in Error Logs

Wrong:

~~~java
log.warn("Could not introspect token {}", rawToken);
~~~

Replace with:

~~~text
event=token_introspection_failed
service=orders-api
reason=as_timeout
request_id=req-...
latency_ms=...
~~~

Do not log Authorization, raw tokens, Client secrets, or the full introspection body.

## 12. Default Limitations to Be Aware Of

Configuring introspection successfully does not mean all layers of protection are in place:

| Requirement | Automatically guaranteed by OpaqueTokenIntrospector alone? |
|---|---|
| Ask the AS about token status | Proper HTTP implementation: usually yes |
| AS Caller authentication | Requires credential/contract configuration |
| active=false is rejected | Standard introspector: yes |
| Scope → SCOPE_ authorities | Standard mapping: usually yes |
| Each RS's audience is checked | Requires policy/contract verification |
| Resource ownership/tenant isolation | No; domain authorization |
| Token class is definitely an access token | Requires AS/RS contract |
| DPoP proof jti/htu/ath/cnf is checked | Not a consequence of default Bearer opaque |
| mTLS token–certificate binding | Requires profile validation |
| Instant token revocation through cache | No; cache TTL/invalidation policy |
| Safe retries, timeouts, circuit breaker | Requires environment-specific configuration |
| Secrets in logs are redacted | Requires observability controls |
| AS outage is handled fail closed | Does not create principal; separate HTTP mapping |
| Client refresh token management | No; separate responsibility |

**Clearly separate “the token has been verified by an authoritative source” from “the request is allowed to act on this data”.** Both are necessary.

## 13. Custom OpaqueTokenIntrospector: Decorator Principle

When a Resource Server needs additional policy, the safe approach is to **wrap an introspector already configured to verify against the real AS** using a decorator class. The decorator receives the verified principal, checks additional audience/metadata, and then returns the principal or rejects.

~~~text
Raw access token
    |
    v
Trusted SpringOpaqueTokenIntrospector
    |   gọi AS, xác minh active, ánh xạ principal
    v
OrdersPolicyIntrospector
    |   kiểm tra audience, exp, metadata bắt buộc
    v
OAuth2AuthenticatedPrincipal
    |   method/security/domain policy
    v
Resource access
~~~

### 13.1. Do Not Replace the Delegate with a Fake

An anti-pattern:

~~~java
@Bean
OpaqueTokenIntrospector unsafeIntrospector() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
        "anyone",
        Map.of("sub", "anyone"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
~~~

If this bean is used in production, **any token string** becomes an authenticated principal with read permission. Only use a fake introspector in isolated unit tests.

### 13.2. What Should a Decorator Do?

- Call a delegate configured with a trusted AS.
- Do not swallow exceptions when the delegate reports invalid/unavailable.
- Check that **aud** belongs to the RS if required by the AS contract.
- Check **exp** and metadata types if required by policy.
- Map authorities from verified claims.
- Do not elevate privileges from HTTP headers, request body, or query.
- Do not write raw access tokens to logs.
- Do not create a cache entry if the token/policy is invalid.

### 13.3. What a Decorator Typically Does Not Do

- Does not request a refresh token.
- Does not issue access tokens on behalf of the AS.
- Does not alter AS token status.
- Does not guarantee DPoP merely by seeing cnf.jkt.
- Does not decide all row-level permissions for the domain.

## 14. Java Example: Decorator Checking aud and exp

The following example assumes modern Spring Security, Java 17+, an AS returning **aud** and **exp**, and a delegate that already verifies the token. To test deterministically, inject **Clock**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceAndExpiryIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;
    private final String requiredAudience;

    public AudienceAndExpiryIntrospector(
            OpaqueTokenIntrospector delegate,
            Clock clock,
            String requiredAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
        this.requiredAudience = Objects.requireNonNull(requiredAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Quan trọng: delegate phải xác minh token qua AS/nguồn tin cậy.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Map<String, Object> attrs = principal.getAttributes();

        if (!matchesAudience(attrs.get("aud"), requiredAudience)) {
            throw new BadOpaqueTokenException("Token audience is not allowed");
        }

        Instant expiration = parseExpiration(attrs.get("exp"));
        if (expiration == null ||
                !Instant.now(clock).isBefore(expiration)) {
            throw new BadOpaqueTokenException(
                "Token missing or expired according to RS policy"
            );
        }

        // Trả principal của delegate; không tự cấp thêm quyền.
        return principal;
    }

    private static boolean matchesAudience(
            Object rawAudience,
            String required) {
        if (rawAudience instanceof String audience) {
            return required.equals(audience);
        }
        if (rawAudience instanceof Collection<?> audiences) {
            return audiences.stream()
                    .anyMatch(item -> required.equals(item));
        }
        return false;
    }

    private static Instant parseExpiration(Object rawExp) {
        if (rawExp instanceof Instant instant) {
            return instant;
        }
        if (rawExp instanceof Number numeric) {
            return Instant.ofEpochSecond(numeric.longValue());
        }
        return null;
    }
}
~~~

### 14.1. Contract of the Sample Code

This is a **sample policy**, not an RFC 7662 rule requiring all introspection responses to have aud/exp. If the AS does not return those two fields, you need an **AS–RS contract agreement** or another suitable validation design. In this example, missing fields are rejected.

### 14.2. Why Inject Clock?

A test can fix the time:

~~~text
exp > now   -> token chưa hết hạn.
exp = now   -> token hết hạn.
exp < now   -> token hết hạn.
~~~

Using Instant.now() buried deep inside a class makes testing exp boundaries unstable and dependent on execution time.

### 14.3. Do Not Turn AS Timeout into BadOpaqueTokenException

The decorator above **does not** catch errors from the delegate. As a result, connection errors/AS unavailability are not intentionally conflated with an invalid token. HTTP status mapping for outages is the responsibility of a separately configured error-handling layer.

### 14.4. Be Careful with Overflowing/Wrong-Type exp

The short code uses Instant.ofEpochSecond with Number and does not handle all bad inputs; production should:

- Restrict numeric inputs to a valid range.
- Control epoch seconds vs milliseconds.
- Reject NaN/Infinity or floating types if inappropriate.
- Not accept arbitrary strings via toString().
- Check skew/leeway under an explicit policy.

An application should not grant an extra 24 hours for a missing or unparseable exp.

### 14.5. Where to Add Token Class Check?

If the AS provides a standardized extension indicating **credential class** (for example, token_use=access), the decorator can require it via its own policy. However, **token_use is not a mandatory standard field in RFC 7662** and is meaningless if sent by the Client itself. Ideally, the AS ensures that a resource's introspection caller only receives valid access tokens intended for that exact resource.

## 15. Registering the Decorator as a Spring Bean

Example of a bean with AS endpoint and credentials provided by configuration/secret manager:

~~~java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueTokenConfiguration {

    @Bean
    Clock securityClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector audienceAwareIntrospector(
            IntrospectionSettings settings,
            Clock securityClock) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.introspectionUri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new AudienceAndExpiryIntrospector(
            delegate,
            securityClock,
            "orders-api"
        );
    }
}
~~~

### 15.1. IntrospectionSettings Is an Application Class

This is an interface/record defined by the project itself, not a built-in Spring Security class:

~~~java
// Ví dụ record dự án:
record IntrospectionSettings(
    String introspectionUri,
    String clientId,
    String clientSecret
) {}
~~~

When building for real, map from configuration, secret manager, and handle rotation. Do not copy the record into production without binding and validation.

### 15.2. Only One Trusted Validation Path

If a project declares multiple OpaqueTokenIntrospector beans, check whether Spring Security picks the intended bean or uses explicit DSL. A new bean accidentally replacing the decorator bean can drop the audience check.

### 15.3. Safety When Changing Configuration

Changing the AS endpoint, client ID, or scope of the introspection caller requires security review. Do not let the Client choose the introspection URI via request query/header, as this leads to SSRF or trusting a spoofed AS.

### 15.4. Do Not Write Secrets to Startup Logs

Do not log the entire environment/settings object if it contains clientSecret. Redact in diagnostics and restrict configuration read permissions.

## 16. Custom Authority Mapping

When the AS returns scope:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write"
}
~~~

Spring usually maps it to:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

An advanced requirement may be adding **ROLE_ORDER_SUPPORT** when there is a trusted internal policy, though this is application logic, not an RFC default.

### 16.1. Only Add Permissions from Authoritative Sources

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

    Collection<GrantedAuthority> authorities =
        new ArrayList<>(verified.getAuthorities());

    if (trustedRolePolicy.grantsOrderSupport(verified)) {
        authorities.add(
            new SimpleGrantedAuthority("ROLE_ORDER_SUPPORT")
        );
    }

    return new DefaultOAuth2AuthenticatedPrincipal(
        verified.getName(),
        verified.getAttributes(),
        authorities
    );
}
~~~

This is an **illustrative snippet of another decorator**, not a complete standalone Java class. The trustedRolePolicy reference must be a protected policy system and must not allow the Client to write roles itself.

### 16.2. Role Differs from Scope

- **SCOPE_orders:read**: authority corresponding to the granted OAuth scope.
- **ROLE_ORDER_SUPPORT**: application-defined permission.
- **Order ownership**: data/tenant condition in the business service.

Do not equate SCOPE_orders:read with ROLE_ADMIN.

### 16.3. Do Not Trust Roles from HTTP Headers

~~~http
X-Role: ROLE_ADMIN
~~~

This header can be sent by the Client itself. It is not sufficient evidence to create a GrantedAuthority.

### 16.4. Additional Claims Need to Be Trusted

For custom fields such as roles, tenant_id, organization_id:

- Does the AS issue/verify this field?
- Which callers are allowed to see the field?
- Does it match the RS's audience?
- Can the data be modified by the Client?
- When a role changes, does it need to be re-checked immediately?
- Does mapping claims to authorities follow the right naming convention?

## 17. SecurityFilterChain and Checking Authorities by Route

Authentication with an opaque token is only the **first condition**. Permissions must be enforced for each route or method.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authz -> authz
            .requestMatchers(org.springframework.http.HttpMethod.GET,
                    "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(org.springframework.http.HttpMethod.POST,
                    "/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        );
    return http.build();
}
~~~

This is an illustrative example inside a configuration class that already has other appropriate imports; production needs to handle PUT/PATCH/DELETE, admin routes, and domain policy.

### 17.1. hasAuthority Differs from hasRole

To check an OAuth scope mapped by Spring:

~~~java
.hasAuthority("SCOPE_orders:read")
~~~

Do not replace it with hasRole("orders:read"), because hasRole uses the ROLE_ convention in many configurations.

### 17.2. Route Has Scope Without Ownership

A user with orders:read is not implicitly allowed to read another user's order. The domain service still needs to check:

~~~text
token active
AND audience includes orders-api
AND authorities include SCOPE_orders:read
AND subject/tenant permitted for target order
~~~

Otherwise, there is a risk of BOLA/IDOR even though the introspector works properly.

### 17.3. Method Security

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOrder(String orderId, TrustedActor actor) {
        return repository.readAuthorized(orderId, actor);
    }
}
~~~

The TrustedActor and repository classes illustrate domain logic, not Spring built-ins.

### 17.4. If Only authenticated() Is Configured

~~~java
.anyRequest().authenticated()
~~~

This configuration ensures the request has an accepted Authentication, **without automatically guaranteeing** the write scope for POST or tenant ownership. Additional rules are needed.

## 18. Audience: AS active Is Not Necessarily Enough for Every RS

Suppose the AS issues a token:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:read"
}
~~~

If **orders-api** calls introspection and the AS returns active=true while the RS only checks active, the token could be misused on the wrong resource.

### 18.1. Audience Restriction

The RS must ensure the token has an appropriate audience:

~~~text
required_audience = "orders-api"

if audience does not include required_audience:
    deny
~~~

The contract may be that the AS does not return active=true for a caller outside the token aud, or that the RS checks the returned aud. There should be **explicit conditions and tests**.

### 18.2. Resource Indicators

[RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) enables the Client to specify the resource in the token issuance request when supported by the AS. This is one way to reduce overly broad multi-audience tokens.

### 18.3. Multiple Audiences

~~~json
{"aud": ["orders-api", "payments-api"]}
~~~

The token may be presented to both if scopes/policy allow. If the token leaks at orders-api, its potential replay blast radius is larger than a token restricted to orders-api only.

### 18.4. Do Not Take aud from Client Headers

~~~text
X-Token-Audience: orders-api
~~~

An arbitrary field from an HTTP request does not change the token's actual audience. Validation must rely on verified metadata and the AS contract.

## 19. Expiration, Not-Before, and Active State

The introspection response may include:

~~~json
{
  "active": true,
  "exp": 1893489300,
  "iat": 1893488400,
  "nbf": 1893488400
}
~~~

### 19.1. Expiration

A token is invalid from **now >= exp** according to time policy; governed clock skew must be considered. With opaque tokens, the AS may already check exp when deciding active, but the RS/caching needs a sufficiently precise contract.

### 19.2. Not-before

If nbf is provided and RS policy applies, times before nbf must not be accepted. AS active is expected to reflect policy state, yet contracts for additional checks should not be omitted when needed.

### 19.3. Early Revocation

A token with an exp far in the future can still be revoked immediately:

~~~text
t0: AS phát token có exp=t0+15min
t1: user logout / admin revoke token
t2: AS introspection trả active=false
~~~

If the RS positively caches active=true from t0, it may continue accepting within the TTL boundary. That is **revocation lag**, which must be measured and accepted according to the threat model.

### 19.4. Do Not Infer TTL from Token Length

An opaque token does not indicate its lifetime through length or prefix. Do not invent a fake exp value just to make caching work.

## 20. Introspection Cache: Performance and Risks

Every opaque request may require a network call to the AS. Under high load, introspection requests increase latency and resource usage, and the AS becomes a dependency of the Resource API.

Caching helps, but must bound the **scope of the verified result** and staleness duration.

### 20.1. Positive Cache

~~~text
First request:
  token -> AS -> active=true -> principal P1 -> cache

Next request within TTL:
  token -> verified cache P1 -> authorization

AS revokes token before TTL ends:
  cache P1 có thể stale cho tới TTL expiry/invalidation.
~~~

### 20.2. Bounded TTL

~~~text
remaining_seconds = token_expiry - now

positive_ttl = max(
    0,
    min(
        max_policy_ttl_seconds,
        remaining_seconds - safety_margin_seconds
    )
)
~~~

Do not positive-cache past exp. Factor in the revocation-lag budget, policy updates, and trustworthiness of AS metadata.

### 20.3. Cache Key Must Not Contain the Raw Token

Wrong:

~~~text
redis-key: Bearer nqK3z9wQ4Vc1P7Yx8hD0sR...
~~~

You can use:

~~~text
HMAC-SHA256(cache_secret, raw_access_token)
 + trusted_issuer_id
 + resource_audience
 + policy_version
 + tenant_context_if_relevant
~~~

Combine components using unambiguous encoding. Namespace the key adequately so responses are not applied to the wrong issuer/audience/tenant.

### 20.4. Cache Entry Is Created After Policy

Do not positive-cache when:

- The AS returns active=false.
- The token class is inappropriate.
- The audience is not meant for the RS.
- Exp or required metadata is invalid.
- The introspection request fails due to AS outage/TLS error.
- Confirmation binding cannot be satisfied under the profile.

### 20.5. Cached Claims Do Not Replace Domain Authorization

Even if the cache returns a principal with SCOPE_orders:read, the RS must still check ownership/tenant on the current request. Do not cache object-level authorization decisions indefinitely.

### 20.6. Do Not Use Cache to Fail Open

When the AS loses connectivity:

- A verified cached entry still within policy TTL: may be used if the threat model allows.
- No valid entry: fail closed, do not create a new principal.
- Expired cache: do not extend it merely because the AS is failing.
- Infrastructure HTTP status must be handled separately, without claiming the AS returned inactive.

### 20.7. Thundering Herd

When many requests with the same token arrive simultaneously, single-flight/request collapsing can reduce AS load. Rate-limit nonexistent tokens to prevent attackers from causing many cache misses and DoSing the AS.

## 21. Failure Handling: Invalid Token vs AS Unavailable

A production introspector has two major failure groups.

### 21.1. Invalid Credential

~~~text
unknown token
expired token
revoked token
wrong token class
wrong audience according to RS policy
required metadata missing/invalid
~~~

These states must not create a trusted principal.

### 21.2. Infrastructure Unavailable

~~~text
AS HTTP timeout
AS 5xx
TLS trust error
DNS/network failure
RS introspection credential rejected
rate limiting at AS
~~~

These are incidents that do not allow confirming a fresh token. The system **must not create a principal with permissions on its own**, yet should preserve accurate error classification so incident response does not misinterpret it as an expired user token.

### 21.3. Two Common Exception Types

- **BadOpaqueTokenException:** usually represents a token that is invalid according to policy.
- **OAuth2IntrospectionException / OAuth2AuthenticationException** and HTTP-layer exceptions depending on Spring version: may represent introspection or authentication failures.

Do not assume all framework exceptions have a single type across versions. Test against the dependency version in use.

### 21.4. Do Not Catch-All and Return a Principal

Anti-pattern:

~~~java
try {
    return delegate.introspect(token);
}
catch (Exception ex) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback-user",
        Map.of("sub", "fallback-user"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
~~~

This bug grants permissions to any unverified token — more severe than an outage.

### 21.5. Do Not Turn Every Error into 401

An AS outage is not evidence of an invalid token. Default Spring filters/error handlers have behavior depending on the exception path; if the product requires 503 for validation unavailable, configure it properly and write integration tests. Regardless of status, **never grant access when unverified**.

## 22. Introspection Caller Authentication and Secrets

The Resource Server must authenticate to the AS introspection endpoint according to AS policy.

### 22.1. Two Different Credentials

~~~text
Bearer AT:
  Credential Client trình tới Resource Server.

RS introspection credential:
  Credential Resource Server trình tới Authorization Server.
~~~

Do not send the user's access token as the RS caller authentication credential unless the AS specifies such a profile. Do not use the RS secret to call the Resource API as an end-user AT.

### 22.2. Least Privilege

An RS serving only orders-api should have its own introspection identity and only be allowed to query metadata for appropriate tokens, without token issuance or AS administration privileges.

### 22.3. TLS

Introspection must use HTTPS and verify endpoint trust. Do not disable certificate verification to “fix” handshake errors. Do not allow the Client to choose the introspection URI via header/query.

### 22.4. Credential Rotation

When the RS secret is rotated:

- The AS must invalidate the old credential on schedule/incident.
- The RS fetches the new credential via the secret/config pipeline.
- Test that proper introspection permissions work.
- Do not log the new secret in startup logs.
- Detect that introspection from the old identity is rejected.

### 22.5. Compromised RS

If the RS is compromised, an attacker can obtain tokens passing through and the introspection credential in process. The AS needs caller authorization and independent telemetry; principal mapping cannot turn a compromised RS into a safe trust boundary.

## 23. Sender-constrained Opaque Tokens: DPoP and mTLS

**OpaqueTokenIntrospector does not automatically perform full proof-of-possession verification** merely because the introspection response has **cnf** metadata.

### 23.1. DPoP

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_DPOP_BOUND_AT>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

If the AS returns confirmation:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

The RS must additionally verify:

- Valid DPoP proof signature, protected header, JWK, and algorithm.
- htm and htu match the trusted method/external URI.
- ath matches the presented access token.
- The proof JWK thumbprint matches cnf.jkt confirmed by the AS.
- iat, jti, and nonce/replay policy are valid.
- Scope, audience, and domain authorization.

**Do not treat configuring .opaqueToken(Customizer.withDefaults()) for Bearer tokens as full support for the DPoP scheme**. Properly integrated request parsing and an RFC 9449 proof validator are needed.

### 23.2. mTLS-bound Access Token

The AS may return:

~~~json
{
  "active": true,
  "cnf": {
    "x5t#S256": "<CERTIFICATE_THUMBPRINT>"
  }
}
~~~

The RS needs to match the Client's certificate on the trusted connection against the thumbprint. Reading cnf.x5t#S256 in the principal **is not enough to prove the TLS Client certificate is valid**.

### 23.3. Do Not Downgrade to Bearer

If the AS issues a token with sender binding and the Client fails to provide a valid proof/certificate, the RS must reject it. Do not ignore the binding just because the AS says active=true.

### 23.4. Cache and Sender Proof

Caching introspection metadata can reduce calls to the AS, but a fresh DPoP proof must still be verified on every request; the jti replay cache is separate state from the introspection cache.

## 24. Servlet and Reactive/WebFlux: Do Not Use the Wrong Introspector

**OpaqueTokenIntrospector** is the synchronous interface of Spring Security's Servlet-style Resource Server.

If the application uses WebFlux/Reactor, use the corresponding interface:

~~~java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
~~~

Simplified signature; Reactor/Spring imports are required.

### 24.1. Comparison

| Aspect | Servlet / MVC | Reactive / WebFlux |
|---|---|---|
| Introspector | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Return type | OAuth2AuthenticatedPrincipal | Mono<OAuth2AuthenticatedPrincipal> |
| Security chain | SecurityFilterChain | SecurityWebFilterChain |
| HTTP security | HttpSecurity | ServerHttpSecurity |
| Context | SecurityContextHolder | Reactor/ReactiveSecurityContextHolder |
| Token authz test | MockMvc opaqueToken() | WebTestClient mockOpaqueToken() |

### 24.2. Do Not Call block() Arbitrarily

A WebFlux implementation that uses a blocking HTTP client or calls .block() on the event loop can starve resources and reduce throughput. Choose a reactive implementation and test timeouts/cancellation properly.

### 24.3. Principal Semantics Are Similar

In WebFlux, principal data still consists of name, attributes, and authorities; the difference lies in **how verification and security context propagation work**, not automatically granting extra permissions.

### 24.4. Do Not Mix SecurityContextHolder with Reactor Context

Servlet thread-local context does not automatically propagate safely across every reactive pipeline. Use the reactive APIs and test context propagation properly.

## 25. Testing in Controller: MockMvc opaqueToken()

Spring Security Test provides **SecurityMockMvcRequestPostProcessors.opaqueToken()**, used to test controllers/authorization **without calling a real AS**.

### 25.1. Dependency

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

MockMvc configuration needs to integrate Spring Security filters and appropriate dependencies.

### 25.2. Testing Principal Injection

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Bên trong test class đã có MockMvc mvc.
@Test
void acceptsMockOpaquePrincipal() throws Exception {
    mvc.perform(get("/whoami")
            .with(opaqueToken()
                .attributes(attrs -> attrs.put("sub", "user-42"))))
       .andExpect(status().isOk());
}
~~~

This snippet assumes the /whoami route is appropriately protected and the controller reads the principal. It tests **SecurityContext handling/controller**, not HTTP introspection.

### 25.3. Testing Scope

~~~java
@Test
void readsOrdersWithReadScope() throws Exception {
    mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
        .andExpect(status().isOk());
}
~~~

For the test to return 200, set up the corresponding mock data/ownership. If domain policy denies, the HTTP response may be 403; do not remove domain guards just to make a unit test pass.

### 25.4. Testing Missing Scope

~~~java
@Test
void deniesOrdersWithoutReadScope() throws Exception {
    mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read")
        )))
        .andExpect(status().isForbidden());
}
~~~

If only authenticated() is used in the config, the test may not be rejected, exposing a **missing scope authorization** vulnerability.

### 25.5. Testing Custom Principal

~~~java
Map<String, Object> attrs =
    Map.of("sub", "user-42", "tenant_id", "tenant-a");

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        attrs,
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mvc.perform(get("/orders/123")
    .with(opaqueToken().principal(principal)));
~~~

This is how to test logic that reads attributes/name from the principal. **Do not use this fake principal as a production implementation of OpaqueTokenIntrospector.**

### 25.6. Important Limitations

The opaqueToken() test helper **does not**:

- Connect to the AS.
- Verify that the token is real.
- Test the introspection credential.
- Check active=false.
- Check exp/aud returned by the AS.
- Detect TLS misconfiguration.
- Check revocation propagation.

Additional separate unit/integration tests are needed.

## 26. Unit Tests for the aud/exp Decorator

For the AudienceAndExpiryIntrospector class in section 14, you can use a fixed Clock and a stub delegate in **test-only code**.

### 26.1. Preparing a Fixed Clock

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2030-01-01T00:00:00Z"),
    ZoneOffset.UTC
);
~~~

Using a fixed time keeps tests independent of the day they run.

### 26.2. Valid aud Case

~~~java
@Test
void acceptsExpectedAudience() {
    Clock fixed = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    OpaqueTokenIntrospector delegate = rawToken ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:05:00Z")
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

    var introspector =
        new AudienceAndExpiryIntrospector(delegate, fixed, "orders-api");

    assertEquals("user-42", introspector.introspect("TEST_TOKEN").getName());
}
~~~

This test does not prove the delegate connects to the AS. It **only tests the decorator once the delegate has returned a principal**.

### 26.3. Wrong aud Case

~~~java
@Test
void rejectsWrongAudience() {
    Clock fixed = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    OpaqueTokenIntrospector delegate = rawToken ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "aud", List.of("payments-api"),
                "exp", Instant.parse("2030-01-01T00:05:00Z")
            ),
            List.of()
        );

    var introspector =
        new AudienceAndExpiryIntrospector(delegate, fixed, "orders-api");

    assertThrows(BadOpaqueTokenException.class,
        () -> introspector.introspect("TEST_ONLY_OPAQUE_TOKEN"));
}
~~~

### 26.4. exp Equal to Current Time

~~~java
@Test
void rejectsAtExpirationBoundary() {
    Clock fixed = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    OpaqueTokenIntrospector delegate = rawToken ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "aud", "orders-api",
                "exp", Instant.parse("2030-01-01T00:00:00Z")
            ),
            List.of()
        );

    assertThrows(BadOpaqueTokenException.class,
        () -> new AudienceAndExpiryIntrospector(
                delegate, fixed, "orders-api"
            ).introspect("TEST_ONLY_OPAQUE_TOKEN"));
}
~~~

The examples require JUnit, ZoneOffset, Clock, Map, List, and the corresponding Spring types imports; they can be placed in an appropriate test class.

### 26.5. Testing Delegate Failure

~~~java
@Test
void propagatesDelegateRejection() {
    OpaqueTokenIntrospector delegate = token -> {
        throw new BadOpaqueTokenException("invalid token");
    };

    var introspector = new AudienceAndExpiryIntrospector(
        delegate, Clock.systemUTC(), "orders-api"
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> introspector.introspect("TEST_BAD_TOKEN"));
}
~~~

Do not turn an upstream error into a fallback principal.

### 26.6. Testing Malformed Schema

Additional tests are needed:

~~~text
aud=null                      -> reject
aud=123                       -> reject
aud=["payments-api"]          -> reject
aud=["orders-api", "other"]    -> allow if policy accepts
exp=null                      -> reject
exp="not-a-date"              -> reject
exp=now                       -> reject
exp=Instant in future         -> allow if other checks pass
scope malformed               -> reject or map only under explicit AS contract
~~~

## 27. Integration Tests: Verifying a Real AS or Controlled HTTP Mock

A test that only mocks OpaqueTokenIntrospector cannot detect configuration errors between Spring Security and the AS. The HTTP introspection path must be tested.

### 27.1. Mandatory Test Cases

1. Token issued by the test AS, still active, right aud/scope.
2. Nonexistent token.
3. Expired token.
4. Revoked token.
5. Token belonging to another resource.
6. Token missing metadata required by the RS.
7. AS returns active=false.
8. AS returns 401/403 due to incorrect RS caller credential.
9. AS returns 500, 429, or times out.
10. Invalid TLS certificate.
11. Abnormal response schema.
12. Cache hit/expiry and revocation lag.
13. Sender-constrained token missing proof.
14. No logging of raw token/RS secret on 4xx/5xx errors.

### 27.2. AS HTTP Stub

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

**This exp timestamp is illustrative only.** When writing integration tests meant to run for years, compute exp from a fake Clock/test time and avoid hardcoding timestamps that become past dates.

### 27.3. Testing the Metadata Contract

The AS may omit aud/exp under RFC 7662 if the contract has not been agreed upon. If the RS policy requires them, test that **missing fields fail closed**.

### 27.4. Testing AS Outage

Simulate an AS timeout and confirm:

- Without a trusted cache: the request is rejected/business logic is not executed.
- Response/error code classifies infrastructure failure according to the designed mapping.
- No fake principal is created.
- Metrics record the failure reason without containing the raw token.

### 27.5. Testing Revoke + Cache

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Test Client
    participant R as Resource Server
    participant C as Verified Cache
    participant A as Authorization Server

    T->>R: Call with active opaque AT
    R->>A: Introspect
    A-->>R: active=true; exp
    R->>C: Store bounded verified metadata
    A->>A: Revoke token
    T->>R: Call again
    R->>C: Read cached value if still valid by policy
    Note over R,C: Revocation lag may remain until TTL end
    T->>R: Call after cache TTL/invalidation
    R->>A: Introspect again
    A-->>R: active=false
    R-->>T: Reject
~~~

Measure the **revocation-lag budget** instead of claiming that token revocation takes effect instantaneously in every RS cache.

## 28. Real-World Scenario: orders-api

### 28.1. Context

~~~text
Authorization Server:
  https://auth.example.vn

Resource Server:
  orders-api (Spring Security)

Opaque access token:
  Authorization: Bearer <AT>

Introspection caller:
  orders-rs with narrowly scoped credential

Required:
  aud includes orders-api
  token class is access token
  exp in future
  scope orders:read or orders:write depending on operation
~~~

### 28.2. Success Flow

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

AS:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

**OpaqueTokenIntrospector** receives the verification result, the policy decorator checks aud/exp; the principal contains user-42 and authority SCOPE_orders:read. The domain service verifies that user-42 has permission on order 123.

### 28.3. Token with Wrong Audience

The AS may return active=true for a token with aud=payments-api if the introspection profile does not block it. The orders-api decorator must reject it. Do not rely solely on the existence of a principal.

### 28.4. Token Missing Scope

The introspector creates a principal with authority SCOPE_profile:read. If the Client calls GET /orders/123, HTTP/method security requires SCOPE_orders:read, so it rejects.

### 28.5. Token with Right Scope but Wrong Object

User-42 has SCOPE_orders:read, but order 123 belongs to user-99 in another tenant. The domain service rejects it. **The introspector does not replace object-level authorization**.

### 28.6. Revoked Token

The AS returns active=false after revocation. While the cache is still stale, the RS may temporarily use the old verified result within the policy TTL. If near-instant revocation is required, an invalidation mechanism or stricter caching policy is needed.

### 28.7. AS Outage

No valid unexpired verified cache → fail closed. Monitoring and AS HA are needed; do not create DefaultOAuth2AuthenticatedPrincipal manually to bypass errors.

### 28.8. DPoP-bound Token

A DPoP token with cnf.jkt must not be handled by plain Bearer introspection if proof verification is missing. DPoP jti/iat/htm/htu/ath/key binding must be verified per RFC 9449.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating the introspector as a token issuer | Confusing AS/RS roles | Only verify credentials |
| Assuming long/opaque tokens are valid | Accepting forged tokens | Use AS authoritative validation |
| Custom introspector returning a principal for any token | Complete authentication bypass | Delegate to the AS |
| active=true while ignoring aud | Cross-resource token reuse | Check audience |
| Using token_type_hint as proof of access token | Token class confusion | AS/RS credential-class contract |
| Treating getName as user ID in all cases | Confusing client_credentials | Identify actor type |
| Mapping ROLE_ADMIN from user header | Privilege escalation | Trusted policy only |
| Using only authenticated() on all routes | Scopes not enforced | HTTP/method authorization |
| Sufficient scope without checking ownership | BOLA/IDOR | Domain permissions |
| Caching principal past exp | Expired tokens still accepted | Bounded TTL |
| Caching raw token as key | Credential leakage | HMAC digest |
| Caching by token without audience | Cross-RS metadata reuse | Namespace key by policy |
| Treating AS timeout as active=true | Fail open | Fail closed |
| Treating AS timeout as token expired | Misdiagnosis | Classify errors |
| Using HTTP introspection without TLS trust | Token/credential exposure | HTTPS validation |
| Letting Client choose AS URI | SSRF and trusting fake AS | Trusted configuration |
| Hardcoding introspection secret | Credential leak | Secret manager |
| Logging raw Authorization on 401 | Token leakage | Safe structured events |
| DPoP with cnf without checking proof | Sender constraint bypass | RFC 9449 validator |
| mTLS with cnf without matching certificate | Sender constraint bypass | Verify certificate |
| Using blocking introspector in WebFlux | Blocking reactive threads | Reactive implementation |
| Using only MockMvc opaqueToken tests | Not testing HTTP introspection | AS integration tests |
| Using JWT decoder to parse opaque token | Wrong validation path | Choose per contract |
| Assuming exp is always Long | Claim type failure | Normalize Instant/Number |
| Treating principal as a permanent session | Revocation/expiry bypass | Revalidation policy |

## 30. Security and Behavior Test Matrix

| Case | Expected Result |
|---|---|
| No Authorization for protected route | Reject authentication |
| Nonexistent token | No principal |
| Token active=false | No principal |
| Token active=true and matches policy | Principal created |
| Expired token | Reject |
| now = exp | Reject per policy |
| Response missing aud when RS requires it | Reject |
| Response aud of another API | Reject |
| Response aud contains orders-api | May proceed |
| Token belongs to refresh class | Must not be used as access token |
| token_type_hint=access_token with RT token | AS/RS not fooled |
| Scope orders:read | Corresponding authority |
| Missing scope | Deny protected operation |
| Right scope but different owner | Domain deny |
| Unusual scope claim type | Do not blindly map to permissions |
| Wrong exp claim type | Reject or normalize per contract |
| Missing subject on user-only route | Reject |
| Client-only token on user-only route | Do not treat as a user |
| Wrong RS Client secret | AS rejects caller; no principal created |
| AS HTTP 500 | Fail closed |
| AS timeout | Do not create fallback principal |
| Invalid TLS certificate | Do not trust introspection response |
| Raw token appears in logs | Fail security test |
| Introspection response contains extra PII | Do not automatically export full metadata |
| Valid unexpired verified cache exists | Use per TTL policy |
| Cache exceeds exp | Do not accept |
| AS revokes within cache TTL | Lag is bounded/measured |
| Cache key collision across different issuers | Do not reuse wrong metadata |
| Cache key collision across different resources | Do not reuse wrong audience |
| Multiple concurrent calls with same token | Do not overload the AS |
| AS returns malformed JSON | Do not create principal |
| AS returns HTTP 200 missing active | Reject per contract |
| AS returns active="true" instead of boolean | Reject/parse strictly per contract |
| DPoP token missing proof | Reject per RFC 9449 profile |
| DPoP proof key does not match cnf.jkt | Reject |
| DPoP jti replay | Reject |
| mTLS token with wrong Client certificate | Reject |
| MockMvc opaqueToken with scope | Test route authorization |
| MockMvc opaqueToken missing scope | 403 under proper policy |
| MockMvc opaqueToken does not call AS | Supplement with integration tests |
| Custom decorator does not delegate | Detected by security test |
| Reactive path uses blocking code | Review and fix |
| Recovery after AS outage | Revalidation works |
| Rotate introspection secret | Old credential blocked, new credential works |

### 30.1. Boundary Tests

Execute with a fixed Clock:

~~~text
exp = now - 1s     -> reject
exp = now          -> reject
exp = now + 1s     -> accept nếu điều kiện khác đúng

aud = "orders-api" -> allow theo contract
aud = ["orders-api"] -> allow
aud = ["payments-api"] -> reject
aud = null         -> reject nếu required
~~~

### 30.2. Testing Invalid vs Unavailable

~~~text
AS: 200 active=false -> authentication invalid.
AS: 401 caller auth  -> introspection identity/config issue.
AS: 503 / timeout   -> AS unavailable.
RS: unknown token   -> không tạo trusted principal.
~~~

Do not conflate them in alerts or API error mapping.

## 31. OpaqueTokenIntrospector Implementation Checklist

- [ ] Understand OpaqueTokenIntrospector as the **introspect(String) → principal** contract.
- [ ] Distinguish the AS issuing tokens from the RS verifying tokens.
- [ ] Configure the introspection endpoint with HTTPS and endpoint verification.
- [ ] Separate RS introspection credential with restricted permissions.
- [ ] Do not commit Client secrets into public source/config.
- [ ] Standard or custom introspector actually verifies against a trusted source.
- [ ] Do not create a principal for unknown/inactive tokens.
- [ ] Token class must be access token per AS/RS contract.
- [ ] Do not trust token_type_hint as proof of credential class.
- [ ] Correct RS audience is explicitly verified.
- [ ] Expiration/nbf policy is defined.
- [ ] Scopes are properly mapped to SCOPE_ authorities.
- [ ] HTTP/method security checks scopes per route/action.
- [ ] Domain service checks subject, tenant, ownership, and permissions.
- [ ] Do not map authorities from untrusted request headers/body.
- [ ] Do not return full principal attributes from the REST API.
- [ ] Do not log raw access tokens, Client secrets, or the introspection body.
- [ ] Positive cache entries have TTL bounded by exp/revocation budget.
- [ ] Cache keys do not contain the raw bearer token.
- [ ] Cache keys separate issuer, audience, and policy context.
- [ ] Cache does not turn an AS outage into active=true.
- [ ] Classify invalid token vs AS unavailable.
- [ ] Have appropriate retry/timeout/rate-limit settings for introspection.
- [ ] Have AS capacity/SLO/circuit-breaker design.
- [ ] DPoP/mTLS sender constraints are verified beyond merely reading cnf.
- [ ] Do not downgrade DPoP-bound tokens to Bearer.
- [ ] WebFlux uses the appropriate ReactiveOpaqueTokenIntrospector.
- [ ] MockMvc tests verify authorities/principal injection.
- [ ] Unit tests for custom decorators and metadata validation.
- [ ] Integration tests cover AS 200/401/500/timeout, TLS, and revocation.
- [ ] Test exp boundaries, claim types, and missing metadata.
- [ ] Confirm builder/constructor API matches Spring Security version/BOM.

## 32. Review Questions

1. Which package does OpaqueTokenIntrospector belong to in Spring Security?
2. What does the introspect(String token) method signature return?
3. Why does an RS using opaque tokens usually need AS introspection?
4. How does an opaque access token differ from a JWT access token in validation?
5. Does OpaqueTokenIntrospector issue or revoke tokens?
6. Does the interface make HTTP calls itself, or does the implementation do that?
7. What is SpringOpaqueTokenIntrospector used for?
8. How does OpaqueTokenIntrospector differ from JwtDecoder?
9. Does the AS returning active=true guarantee the token has the right audience for every API?
10. Why is token_type_hint=access_token not proof of credential type?
11. What two types of credentials does an introspection request contain?
12. Why must the AS restrict the permissions of an introspection caller?
13. How does a principal created from a token differ from a raw access token?
14. How does OAuth2AuthenticatedPrincipal allow reading name/attributes/authorities?
15. How is the scope orders:read represented as a GrantedAuthority?
16. Why does having principal.getName() not imply there is an end-user?
17. Why might getAttribute("exp") not be a Long?
18. In what order must a safe decorator call its delegate?
19. If a decorator returns a principal for every token on its own, what is the consequence?
20. If the AS does not return aud but the RS requires it, what should be done?
21. How do you use hasAuthority to protect GET /orders?
22. Why is having SCOPE_orders:read still not enough to read every order?
23. What does an introspection cache improve, and how does it delay revocation?
24. Why should raw tokens not be used as Redis cache keys?
25. How should a cache be namespaced by issuer/audience/policy?
26. How does an AS timeout differ semantically from active=false?
27. Is it acceptable to fail open if the AS is failing?
28. What evidence must a DPoP token verify in addition to active?
29. Does mTLS cnf.x5t#S256 in metadata alone prove the certificate is valid?
30. Why do Servlet and WebFlux use different introspectors?
31. What can MockMvc opaqueToken() test and what can it not test?
32. Which failure paths should a good integration test verify?
33. When rotating the RS introspection credential, what needs to be confirmed?
34. Why is logging raw Authorization on 401 still dangerous?
35. Which controls at the AS, RS, and domain layer must work together to protect data?

**Remember:** **OpaqueTokenIntrospector is the opaque access token verification gateway of Spring Security Resource Server**. It receives the raw token, uses a trusted source — typically the **AS's OAuth 2.0 Introspection Endpoint** — to verify status and map metadata, and then returns **OAuth2AuthenticatedPrincipal** or fails. Spring continues by creating **BearerTokenAuthentication** and applying authorization. **Introspection does not replace audience/scope/domain authorization**, does not make revocation invalidate all caches immediately, and does not automatically support DPoP/mTLS proof-of-possession when only Bearer opaque is configured. Writing your own introspector must **delegate to a real verifier, fail closed, protect secrets, bound caches, and test the AS HTTP path as well**, rather than merely checking a token string or creating a fake principal.

## References

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Resource Server configuration, introspection, principal, and authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspect(String) interface.
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation and builder.
- [Spring Security — OAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): getName, getAttributes, getAuthorities.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): common principal implementation.
- [Spring Security — MockMvc OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector and WebFlux.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token active, caller authorization, request/response metadata.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client roles and token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to present Bearer tokens and HTTP errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender binding, proof validation, replay handling.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS certificate-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.

**Version note:** The SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build() builder and certain constructors belong to recent Spring Security lines; older versions may use different APIs. Always check the **Javadoc for the exact Spring Security version used by your project** before copying code, especially when migrating between Spring Security 5.x, 6.x, and 7.x.