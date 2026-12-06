# OAuth2AuthenticatedPrincipal

> **Chapter:** Spring Security  
> **Topic:** OAuth2AuthenticatedPrincipal  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Properly understand the role of the **OAuth2AuthenticatedPrincipal** interface in Spring Security, how it is created from **opaque access token introspection**, how to read **name, attributes, authorities**, use it in **BearerTokenAuthentication, SecurityContext, Controller and method security**, as well as how to build/customize **DefaultOAuth2AuthenticatedPrincipal** without weakening checks for **active, audience, scope, expiration, revocation, sender constraint**, and caching safety. The content targets Spring Security 6.x–7.x with Java Servlet Resource Server examples, distinguishing Reactive/WebFlux and API changes across versions.

## 1. What is OAuth2AuthenticatedPrincipal?

**OAuth2AuthenticatedPrincipal** is a Spring Security interface describing an **authenticated principal associated with an OAuth 2.0 token**. It provides information about the principal and its authorities so that application components can make authorization decisions.

Full name:

~~~java
org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal
~~~

In an **OAuth 2.0 Resource Server configuration using opaque tokens**, the typical flow is:

~~~text
HTTP request:
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Spring Security:
  đọc Bearer token
  -> gọi OpaqueTokenIntrospector
  -> introspect/verify token qua Authorization Server
  -> nhận OAuth2AuthenticatedPrincipal
  -> tạo Authentication, thường BearerTokenAuthentication
  -> đặt Authentication vào SecurityContext
  -> áp authority và chính sách quyền
  -> Controller/Service đọc principal theo nhu cầu
~~~

**Most important point:** the principal **is not the access token string**, is not the Authorization Server, and **does not verify the token itself**. It is the **verified and mapped result** that the application uses after the authentication process. <small>This concept is completely different from a JWT payload sent by the Client without signature verification.</small>

### 1.1. Short Example

Suppose the AS returns the introspection response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

After checking the token according to the security contract, Spring Security can create an **OAuth2AuthenticatedPrincipal** representing:

~~~text
name:        user-42
attributes:  sub=user-42, client_id=order-web,
             scope, aud, exp, ...
authorities: SCOPE_orders:read, SCOPE_orders:write
~~~

At the Controller:

~~~java
@GetMapping("/whoami")
Map<String, Object> whoami(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return Map.of("subject", principal.getName());
}
~~~

The example intentionally returns **a minimal field**; do not return the entire principal or token attributes to the Client.

## 2. Interface Contract: Three Types of Information

According to the Spring Security Java API, this interface extends **AuthenticatedPrincipal** and has the main methods:

~~~java
// Diễn giải chữ ký API, không phải định nghĩa source đầy đủ.
public interface OAuth2AuthenticatedPrincipal extends AuthenticatedPrincipal {
    Map<String, Object> getAttributes();
    Collection<? extends GrantedAuthority> getAuthorities();

    default <A> A getAttribute(String name) {
        // Truy xuất thuộc tính được ánh xạ.
        return null; // PSEUDOCODE: thực tế đọc từ getAttributes()
    }

    // Kế thừa từ AuthenticatedPrincipal:
    // String getName();
}
~~~

Four ways to read:

| API | Value | What is it used for? |
|---|---|---|
| **getName()** | Mapped principal name String | Identifying the subject at the application level |
| **getAttributes()** | Map String → Object | Reading claims/metadata verified by the Introspector |
| **getAttribute(name)** | Generic value by key, possibly null | Reading a claim such as sub, client_id |
| **getAuthorities()** | Collection GrantedAuthority | Representing normalized authorities for Spring authorization checks |

**This is a data interface**; it has no **introspect**, **revoke**, **validateSignature**, **validateAudience**, or **refreshToken** methods.

### 2.1. Imports

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
~~~

Do not confuse the **oauth2.core** package with **oauth2.server.resource.introspection**, where OpaqueTokenIntrospector is defined.

### 2.2. Why does the interface use Map<String, Object>?

An introspection response may contain:

- **sub**: subject (usually String).
- **client_id**: OAuth Client ID.
- **scope**: scope string in the RFC response; the library may normalize it into a collection.
- **aud**: audience, which can be a String or a list depending on the response/mapper.
- **exp/iat/nbf**: timestamps in the form of Number/Instant depending on the mapping class.
- **cnf**: confirmation metadata when using sender-constrained tokens.
- **Custom claims**: tenant_id, roles... when the AS and RS have a trust contract.

A Map allows extensibility, but **does not guarantee every key exists or has the exact Java type you assume**. Therefore, you must validate the schema and use controlled accessors.

## 3. Distinguishing Principal, Raw Token, Authentication, and SecurityContext

| Concept | Example Class/Object | Responsibility |
|---|---|---|
| **Raw opaque access token** | String in HTTP Authorization | Credential presented by the Client |
| **OpaqueTokenIntrospector** | Interface with introspect(String token) | Verifies the token, returns principal or fails |
| **OAuth2AuthenticatedPrincipal** | Interface covered here | Holds name, attributes, authorities |
| **DefaultOAuth2AuthenticatedPrincipal** | Common implementation class | Encapsulates principal values |
| **BearerTokenAuthentication** | Resulting Authentication of opaque Resource Server | Holds principal, authorities, token context |
| **SecurityContext** | SecurityContextHolder | Holds the Authentication of the request context |
| **AuthorizationManager/method security** | hasAuthority, hasScope, domain policy | Decides whether an operation is permitted |

### 3.1. Principal Is Not Authentication

An **Authentication** additionally has:

~~~text
getPrincipal()
getAuthorities()
getCredentials()
getDetails()
isAuthenticated()
getName()
~~~

**OAuth2AuthenticatedPrincipal** is only the value behind **Authentication#getPrincipal()** in the corresponding flow. Do not cast the entire Authentication to OAuth2AuthenticatedPrincipal.

### 3.2. Principal Is Not OAuth2User by Default

**OAuth2User** and **OidcUser** are interfaces related to OAuth2AuthenticatedPrincipal, commonly encountered in OAuth2 Login/OIDC. However, a **Resource Server handling opaque tokens** does not return **DefaultOAuth2User** or **OidcUser** by default.

Do not write:

~~~java
// Sai giả định nếu đang dùng Resource Server opaque token:
DefaultOAuth2User user =
        (DefaultOAuth2User) authentication.getPrincipal();
~~~

Replace with the contract:

~~~java
OAuth2AuthenticatedPrincipal principal =
        (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();
~~~

Or better yet, use **@AuthenticationPrincipal** so Spring injects it if the authentication type matches.

### 3.3. Principal Is Not Jwt

In a Resource Server configured for **JWT**, an Authentication may be **JwtAuthenticationToken**, and the typical principal is **Jwt**. With **opaque introspection**, the default Authentication is **BearerTokenAuthentication**, and the principal is **OAuth2AuthenticatedPrincipal**.

| Mechanism | Verification Component | Default Principal |
|---|---|---|
| JWT resource server | JwtDecoder/validators | Jwt |
| Opaque resource server | OpaqueTokenIntrospector | OAuth2AuthenticatedPrincipal |
| OAuth2 Login | OAuth2UserService | OAuth2User |
| OpenID Connect Login | OidcUserService | OidcUser |

A JWT access token can **be processed via introspection** if the application chooses the opaque-token path, so do not assume that “if a token contains dots, the principal is Jwt”. **The verification configuration determines the pipeline**, not merely the string format.

## 4. Flow of Creating a Principal from Introspection

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContext
    participant R as Controller / Service

    C->>F: Authorization: Bearer opaque-token
    F->>I: introspect(rawToken)
    I->>A: HTTPS introspection + RS authentication
    A-->>I: active, sub, scope, aud, exp...
    I->>I: Token verified; map claims/authorities
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>S: BearerTokenAuthentication
    F->>R: Tiếp tục filter chain
    R->>S: Đọc Authentication/principal
    S-->>R: Principal và authorities
    R->>R: Scope + ownership/tenant policy
    R-->>C: HTTP response khi được phép
~~~

In practice, providers/converters/filters may differ depending on the Spring Security version or custom configuration; the diagram above illustrates **responsibilities**.

### 4.1. The AS Is the Source of active

[OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) describes the endpoint returning token status:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

When the AS returns **active=false**, the introspector must not produce a trusted principal from that raw token.

### 4.2. When Introspection Fails

For example:

- The token does not exist or has been revoked.
- The token is expired according to AS policy.
- The introspection caller is not authenticated.
- The AS returns HTTP 500 or times out.
- The TLS connection to the AS is untrusted.

These cases **are not equivalent**. The library may throw different exceptions; operations must distinguish **token invalid** from **AS infrastructure unavailable**. Never fabricate a privileged principal when the token cannot be verified.

### 4.3. token_type_hint Is Not Proof

An introspection request may send:

~~~text
token_type_hint=access_token
~~~

This is only a hint per RFC 7662. Do not treat that hint as verification of the credential type. The AS/RS must ensure it is validating a valid **access token** for the Resource API, not a refresh token/authorization code.

## 5. Configuring a Spring Boot Resource Server with Opaque Tokens

Example configuration using **Spring Boot properties**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: REPLACE_WITH_SECURE_SECRET_REFERENCE
~~~

**Do not commit real client-secrets.** Illustrative values must be supplied securely via environment/secret manager and an appropriate configuration mechanism. The AS must authenticate **orders-rs-introspection** and restrict it to querying only tokens within the necessary scope.

### 5.1. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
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

When properties are appropriate and dependencies are installed, Spring Boot can auto-configure **OpaqueTokenIntrospector**. This is the **Servlet Resource Server pattern**. Do not use the same code for WebFlux without replacing SecurityWebFilterChain and ReactiveOpaqueTokenIntrospector.

### 5.2. Dependencies

For Spring Boot, the commonly used artifact is:

~~~xml
<!-- Maven dependencies minh họa, versions do Spring Boot BOM quản lý. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Do not hardcode a version that does not match Spring Boot/Spring Security. Check API compatibility against the project's BOM.

### 5.3. Do Not Mix JWT and Opaque Configurations Arbitrarily

JWT decoder and opaque introspection have separate verification paths. Choose according to the AS/RS contract, token issuer/audience, and threat model. Do not do “if JWT parses, trust claims” because a raw access token could be forged or contain unverified content.

### 5.4. Do Not Arbitrarily Disable CSRF

An API that only uses the Bearer header and does not rely on cookies has its own CSRF assessment; do not copy an example configuration that disables CSRF into a web application with sessions/cookies without understanding the risks. This lesson focuses on the principal and does not provide an excuse to weaken HTTP protection configuration.

## 6. OpaqueTokenIntrospector: Where Token Verification Actually Happens

Interface:

~~~java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

**This is a simplified signature.** The contract states: if the method returns a principal, the token has been verified as valid per the implementation/policy; otherwise, it must report an appropriate failure.

### 6.1. Configuring with the SpringOpaqueTokenIntrospector Builder

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Bean
OpaqueTokenIntrospector tokenIntrospector() {
    return SpringOpaqueTokenIntrospector
        .withIntrospectionUri("https://auth.example.vn/oauth2/introspect")
        .clientId("orders-rs-introspection")
        .clientSecret(loadFromSecretManager())
        .build();
}
~~~

**This is an illustrative snippet inside a @Configuration class**, where the app-defined **loadFromSecretManager()** method needs to be implemented via a real configuration mechanism. The Builder API is available in current Spring Security; other constructors and classes may be marked deprecated across version lines.

### 6.2. Do Not Return a Principal Unconditionally

Severe anti-pattern:

~~~java
@Bean
OpaqueTokenIntrospector introspector() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
        "any-user",
        Map.of("sub", "any-user"),
        List.of(new SimpleGrantedAuthority("SCOPE_admin"))
    );
}
~~~

**If applied in production, any token string would be treated by the application as authenticated with admin privileges**, because the custom introspector unilaterally asserts the token is valid without verifying with the AS.

Do not use mock code like this outside isolated unit tests.

### 6.3. Customization Must Delegate

A custom introspector typically:

1. Calls a trusted delegate to introspect/verify.
2. Receives the principal that already has trusted metadata.
3. Checks additional policies: issuer/AS, audience, exp, client/tenant if required by the contract.
4. Maps authorities from **verified** attributes.
5. Returns a new principal or throws an exception if policy is not met.

**Custom principal mapping must not bypass an inactive result or upstream errors.**

## 7. From AS Response to Attributes

An illustrative RFC response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300
}
~~~

Spring OAuth2 opaque support maps metadata into principal attributes and authorities. Some values may be normalized to Spring Security Java types, **not necessarily keeping the raw JSON types**.

### 7.1. Do Not Confuse active with an Attribute to Use in the App

**active=true** is the AS's introspection decision; it does not mean every Resource API can trust the token for **every audience/scope**. If the RS requires the token to have aud or exp, it must check them via additional policy or the AS contract.

### 7.2. Scope May Be Normalized

The RFC response uses a space-separated scope string:

~~~json
{"scope": "orders:read orders:write"}
~~~

In the principal created by Spring, the library may represent scope as **Collection<String>**. Do not always cast to String, or always cast to List<String> when you replace the introspector with another custom implementation.

### 7.3. exp May Not Be Long

In Spring claim conversion, time claims may be in the form of **Instant**. If you receive raw JSON from a custom service, it may be a **Number** (Unix epoch seconds). You should normalize at the mapping boundary and standardize the type for the application.

### 7.4. Do Not Expose All Attributes via REST

Wrong:

~~~java
@GetMapping("/me")
Map<String, Object> me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal p) {
    return p.getAttributes();
}
~~~

This may leak unnecessary information such as client_id, tenant, internal claims, exp, cnf, or other user information. The returned DTO should only include fields actually needed.

## 8. getName(): Principal Name Does Not Always Equal User ID

**getName()** returns the identifier string implemented in the principal. With the default opaque Resource Server, Spring usually uses **sub** as the name if the AS returns sub; custom mapping can choose a different name.

~~~java
String name = principal.getName();
~~~

### 8.1. Sub, client_id, and Subject

**sub** describes the subject of the token within the issuer context. A token in a **client_credentials** grant may represent a Client workload, without necessarily having an end-user.

If an API requires an end user:

- Define a policy accepting only **delegated/user tokens**.
- Check the token/grant class and metadata guaranteed by the AS.
- Do not assume every principal name is a user ID belonging to the application's database.

### 8.2. Name Is Not Unique Across Issuers

If the system accepts tokens from multiple ASs:

~~~text
Issuer A / sub=user-42
Issuer B / sub=user-42
~~~

Two identical subject strings **do not prove the same person**. Identity mapping requires the appropriate issuer/trust domain source. With opaque tokens, the issuer usually comes from the configured introspection endpoint or metadata trusted by the AS, rather than blindly trusting a field sent by the Client.

### 8.3. GetName Is Not Operation Permission

Even if principal.getName() is valid, you must still check scope, audience, tenant, and object permissions. A valid name does not allow reading every record.

### 8.4. Name Can Be Set Explicitly

~~~java
Map<String, Object> attributes =
    Map.of("account_id", "acct-17", "client_id", "internal-service");

Collection<GrantedAuthority> authorities =
    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"));

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "internal-service/account-17",
        attributes,
        authorities
    );
~~~

This snippet **only describes constructing a principal from already trusted data**. It does not verify the token. Do not use a name self-declared by an HTTP request as a trusted principal name.

## 9. getAttributes() and getAttribute(): Reading Claims Safely

~~~java
Map<String, Object> attrs = principal.getAttributes();

Object subjectValue = principal.getAttribute("sub");
Object audienceValue = principal.getAttribute("aud");
Object scopeValue = principal.getAttribute("scope");
~~~

### 9.1. Generic Accessors Do Not Check Runtime Types for You

The following snippet can cause a **ClassCastException** if the mapper returns a Number/List:

~~~java
String scope = principal.getAttribute("scope"); // không đảm bảo String
~~~

You should use:

~~~java
Object rawSub = principal.getAttribute("sub");

if (!(rawSub instanceof String sub) || sub.isBlank()) {
    throw new IllegalStateException("Trusted principal has no valid sub");
}

// Dùng sub sau validation.
~~~

### 9.2. Fields Needing Explicit Policy

| Attribute | Example | Check |
|---|---|---|
| sub | user-42 | Is it actually a user principal when the API requires a user? |
| client_id | order-web | Is the Client allowed to use this resource? |
| scope | orders:read orders:write | Has it been mapped to verified authorities? |
| aud | orders-api | Does it contain the RS audience? |
| exp | Unix epoch or Instant | Is the token still valid according to policy? |
| iss | AS identifier | Only trust from an authenticated and contracted AS? |
| cnf | jkt/x5t#S256 | If sender-bound, does the proof match the key/cert? |
| tenant_id | tenant-a | Does it have a trusted source and match object ownership? |

### 9.3. Nulls, Missing Fields, and Schema Evolution

RFC 7662 requires **active**, while many other metadata fields are optional. A new AS might change how it issues aud/scope or omit custom fields; code should not:

~~~java
principal.getAttribute("tenant_id").toString()
~~~

when the field may be null. Depending on policy, if required tenant metadata is missing, **deny access**, and do not assign a default tenant with broad privileges.

## 10. getAuthorities(): Scope Becomes Spring Permissions

Spring Security opaque token support maps scopes by default to authorities with the **SCOPE_** prefix.

AS example:

~~~json
{"active": true, "scope": "orders:read orders:write"}
~~~

Expected authorities contain:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

Some Spring Security versions may add an authority identifying the authentication factor such as **FACTOR_BEARER**. Do not assume the entire collection **only** contains SCOPE_ authorities; check the required set rather than asserting the exact element count when unnecessary.

### 10.1. Authority Differs from Attribute

- **scope** in metadata represents OAuth permissions granted by the AS.
- **GrantedAuthority** is the normalized representation used by Spring method/HTTP authorization.
- **getAuthorities()** does not itself determine whether a data record belongs to a subject/tenant.

### 10.2. Do Not Arbitrarily Use hasRole for SCOPE_

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

This is the correct way to check the authority.

~~~java
@PreAuthorize("hasRole('orders:read')")
~~~

Not equivalent: **hasRole** normally handles the ROLE_ prefix, not SCOPE_. When checking OAuth scopes, use **hasAuthority('SCOPE_...')** or the version-appropriate hasScope API.

### 10.3. Case-Sensitive

~~~text
SCOPE_orders:read
SCOPE_ORDERS:READ
~~~

These are normally two different strings. Do not automatically lowercase scope names if the AS/client contract does not define it that way.

### 10.4. Do Not Take Roles from Client Headers

Wrong:

~~~text
X-Role: ROLE_ADMIN
~~~

A raw header sent by the Client must not be turned into an authority. Custom mapping must only use **verified** claims from the AS and authoritative internal policy.

## 11. BearerTokenAuthentication and SecurityContext

After successful authentication in the Servlet opaque flow, Spring Security typically creates a **BearerTokenAuthentication**. It holds the principal and authorities, and is placed into **SecurityContextHolder**.

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null &&
        authentication.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p) {
    String name = p.getName();
    // Không log token hoặc cả attributes map.
}
~~~

### 11.1. Prefer Dependency Injection in Controllers

Instead of reading SecurityContextHolder everywhere, a controller can receive:

~~~java
@GetMapping("/orders")
ResponseEntity<?> orders(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return ResponseEntity.ok(Map.of("subject", principal.getName()));
}
~~~

However, for **service methods**, pass a normalized identity/permission context rather than passing the entire Spring Security object across every layer.

### 11.2. Principal May Not Be OAuth2AuthenticatedPrincipal

If the application has multiple security filter chains or also uses form login, Authentication#getPrincipal may be a different type. Do not cast blindly. Use the appropriate method/controller endpoint in the OAuth Resource Server configuration path.

### 11.3. Do Not Log Authentication.toString()

Authentication may contain token/attribute information. Do not log the entire object, credentials, or principal map. Log a safe request ID, auth outcome, and error reason code.

### 11.4. Thread and Request Boundaries

SecurityContextHolder is typically bound to the request/thread context per Spring Security. With @Async, task executors, or Reactive, propagation requires dedicated mechanisms. Do not cache the principal in a static/global variable and do not assume thread-local automatically propagates across all worker threads.

## 12. @AuthenticationPrincipal in REST Controllers

An endpoint reading the principal:

~~~java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/me")
    Map<String, Object> currentUser(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        Object rawSub = principal.getAttribute("sub");

        if (!(rawSub instanceof String sub)) {
            throw new IllegalStateException("User token expected");
        }

        return Map.of("subject", sub);
    }
}
~~~

**This is not complete authorization code.** If you need to distinguish a Client-only token from a user token, check the grant/profile via a trusted policy before accessing domain data. Additionally, a DTO can be used instead of Map when building production APIs.

### 12.1. Does @AuthenticationPrincipal Call Introspection Again?

No. It reads the principal already placed into the request's SecurityContext by the authentication filter. It **does not** normally call the AS every time a method receives the principal.

### 12.2. BearerTokenAuthentication Can Be Used Directly

~~~java
@GetMapping("/diagnostic-subject")
Map<String, Object> subject(BearerTokenAuthentication authentication) {
    return Map.of("name", authentication.getName());
}
~~~

Remember to import:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
~~~

Do not return **authentication.getToken()** or full token attributes in the API response.

### 12.3. Return Only Approved Fields

Do not return the raw principal:

~~~java
@GetMapping("/debug")
OAuth2AuthenticatedPrincipal debug(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return principal; // Tránh: có thể làm lộ toàn bộ claims/authorities.
}
~~~

Use a safe DTO or return only valid subject/display fields, depending on the caller's permissions.

## 13. @PreAuthorize and Method Security

If a controller or service requires scopes, configure method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Example:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderSummary getOrder(String orderId, String requester) {
        // PSEUDOCODE:
        // repository phải đảm bảo resource ownership/tenant policy.
        return repositoryGetOrderAfterDomainCheck(orderId, requester);
    }
}
~~~

### 13.1. Scope Does Not Mean Object Authorization

A token with **SCOPE_orders:read** is not necessarily allowed to read **every** order. You need:

~~~text
Authenticated principal
AND token audience includes orders-api
AND token scope includes orders:read
AND order belongs to subject/tenant or delegated authority
AND other domain policy
~~~

Do not rely solely on **@PreAuthorize("isAuthenticated()")** for multi-tenant APIs with private data.

### 13.2. HTTP Authorization Instead of Method Security

Routes can be protected with SecurityFilterChain:

~~~java
@Bean
SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/orders/**")
            .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        );
    return http.build();
}
~~~

The example only permits the read scope; a real system needs to separate HTTP methods, read/write endpoints, and service-level ownership checks. Do not configure a shared read rule for **POST /orders/** if POST requires a write scope.

### 13.3. Authorization Decisions Need a Trusted Source

Having sufficient authority on a principal does not mean you can skip audience or expiration checks. Mandatory checks must be enforced in the introspector/validation layer or a trusted enforcement boundary before the method runs.

## 14. DefaultOAuth2AuthenticatedPrincipal: Creating a Principal from Verified Data

Class:

~~~java
org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal
~~~

It is a common implementation encapsulating **name + attributes + authorities**.

### 14.1. Example of Constructing a Principal

~~~java
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Map<String, Object> attributes = Map.of(
    "sub", "user-42",
    "client_id", "order-web",
    "aud", List.of("orders-api"),
    "exp", Instant.parse("2030-01-01T09:15:00Z")
);

Collection<GrantedAuthority> authorities =
    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"));

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        attributes,
        authorities
    );
~~~

**This is an example of creating the object after validation or in tests.** Do not use it directly in an endpoint receiving a token to treat every token as valid.

### 14.2. Constructor Can Omit Name

One overload takes attributes and authorities without explicitly passing a name; the implementation may derive the name from attributes according to its rules. If the system needs a specific name, **pass the verified name** to avoid incorrect assumptions.

### 14.3. Do Not Use This Class as a Token Store

DefaultOAuth2AuthenticatedPrincipal is a **metadata snapshot** for a request/Authentication; it does not manage revocation, expiration storage, token lookup, caching, or HTTP introspection.

### 14.4. Do Not Modify Principal Attributes to “Escalate Scope”

If a service transforms a verified principal into another object with **SCOPE_admin** added from user-declared data, privileges are escalated without basis. Extending authorities must be based on verified AS claims and trusted internal policy.

## 15. Custom OpaqueTokenIntrospector: Adding Policy and Authorities

A common requirement is checking **audience/expiration** and then mapping authorities granted by the AS. Below is an **illustrative skeleton pattern** that avoids taking authorities from untrusted input.

### 15.1. Decorator Class

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPolicyIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public OrdersPolicyIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Delegate phải thực hiện token verification thật.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(rawToken);

        Map<String, Object> attributes = verified.getAttributes();

        Object aud = attributes.get("aud");
        boolean audienceMatches =
                "orders-api".equals(aud)
                || (aud instanceof Collection<?> list
                    && list.contains("orders-api"));

        if (!audienceMatches) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        Object exp = attributes.get("exp");
        Instant expiry = null;

        if (exp instanceof Instant instant) {
            expiry = instant;
        }
        else if (exp instanceof Number seconds) {
            expiry = Instant.ofEpochSecond(seconds.longValue());
        }

        // Đây là policy của orders-api, trong khi RFC 7662
        // không yêu cầu AS luôn trả exp/aud.
        if (expiry == null || !Instant.now().isBefore(expiry)) {
            throw new BadOpaqueTokenException("Token expired or missing exp");
        }

        Collection<GrantedAuthority> authorities =
                new ArrayList<>(verified.getAuthorities());

        // Chỉ giữ quyền do delegate và AS đã cấp.
        // Không tự thêm ROLE_ADMIN từ request/body/header.
        return new DefaultOAuth2AuthenticatedPrincipal(
                verified.getName(), attributes, authorities
        );
    }
}
~~~

**Implementation warning:** this code is an illustrative example and does not yet handle every edge case of claim typing, clock injection optimization, tenant, issuer, permission changes, or sender constraints. In production, use a configurable clock, full schema validation, and tests.

### 15.2. Registering the Bean

~~~java
@Bean
OpaqueTokenIntrospector ordersIntrospector() {
    OpaqueTokenIntrospector delegate =
        SpringOpaqueTokenIntrospector
            .withIntrospectionUri("https://auth.example.vn/oauth2/introspect")
            .clientId("orders-rs-introspection")
            .clientSecret(loadFromSecretManager())
            .build();

    return new OrdersPolicyIntrospector(delegate);
}
~~~

The **loadFromSecretManager()** methods and Bean/container declarations are illustrative only and require real configuration. Do not create another OpaqueTokenIntrospector bean for the same role and accidentally bypass the OrdersPolicyIntrospector class.

### 15.3. Why Not Inspect the Token String Yourself?

~~~java
// ANTI-PATTERN:
if (rawToken.length() > 30) {
    return somePrincipalWithAuthorities();
}
~~~

Token length does not prove the AS issued that token or that it is still active. **OpaqueTokenIntrospector must use a trusted state source**.

### 15.4. Easily Forgotten Constraints

- The token class must be **access token**, not refresh token.
- The audience must target the RS; the scope must be sufficient for the route/action.
- Past expiration must be rejected.
- The AS may revoke a token before expiration.
- If sender-constrained (DPoP/mTLS), validation must verify key/cert proof on every request.
- Multi-tenant resource ownership must be enforced at the domain layer.
- If the AS does not return metadata required by the RS policy, reject or agree on an additional contract.

## 16. Trust Boundary: Who Is Allowed to Create a Principal?

**OAuth2AuthenticatedPrincipal is data the application will trust for authorization.** Therefore, only components that have verified identity/tokens according to the contract may create principals used in SecurityContext.

~~~mermaid
flowchart TD
    A["Client trình opaque AT"] --> B["Bearer token filter"]
    B --> C["OpaqueTokenIntrospector"]
    C --> D["AS introspection / token store"]
    D --> E{"Token valid, caller authorized?"}
    E -->|"Không"| F["Authentication failure"]
    E -->|"Có"| G["Verified attributes"]
    G --> H{"RS policy: token class, aud, exp?"}
    H -->|"Không"| F
    H -->|"Có"| I["OAuth2AuthenticatedPrincipal"]
    I --> J["BearerTokenAuthentication"]
    J --> K["Method/HTTP và domain authorization"]
~~~

### 16.1. Do Not Build a Principal from Request Body/Headers

Wrong:

~~~java
// ANTI-PATTERN: không dùng trong production.
String sub = request.getHeader("X-Subject");
String scope = request.getHeader("X-Scope");

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        sub,
        Map.of("sub", sub),
        List.of(new SimpleGrantedAuthority(scope))
    );
~~~

An attacker can send X-Scope: SCOPE_admin. If the application creates a trusted principal from such headers, the authorization system is broken.

### 16.2. Proxy-Authenticated Context Only Trusted at Explicit Boundaries

A gateway sometimes authenticates the token and forwards context over an internal channel. In that case, the RS must know:

- Has the gateway fully verified the token/proof?
- Can the backend be called directly, bypassing the gateway?
- Does the gateway strip/overwrite headers sent by the Client?
- Does the Gateway–RS channel have integrity and authentication?
- Where are audience/tenant/route policies enforced?
- How is revocation/cache delay controlled?

Without those conditions, **do not read X-Authenticated-User and construct a principal yourself**.

### 16.3. Test Principal Differs from Production Principal

In unit tests, a fake DefaultOAuth2AuthenticatedPrincipal can be constructed. In production, this object must be the **result of valid authentication**, not a shortcut.

## 17. Scope, Role, and Domain Permissions Are Not the Same

### 17.1. Three Layers of Permissions

~~~text
OAuth scope:
  SCOPE_orders:read

Internal application role:
  ROLE_ORDERS_SUPPORT

Domain permission:
  mayReadOrder(principal, orderId, tenantId)
~~~

Scope belongs to the token, role usually belongs to application policy, and domain permission is permission on a specific object. A Client with SCOPE_orders:read is not automatically a support agent allowed to read every order.

### 17.2. Do Not Map Roles from Arbitrary Headers or User Profiles

Wrong:

~~~text
X-Role: ROLE_ADMIN
~~~

Or from custom attributes that the Client can modify without AS guarantees. Mapping roles requires determining:

- Does the AS have authority to grant roles?
- Does the role belong to the right service/tenant?
- Have claims been verified and cannot be altered by the Client?
- Is there an independent policy service as the source of permissions?
- When are role changes/revocations reflected?

### 17.3. Custom Authority Mapping Can Rely on Dedicated Policy

~~~java
Collection<GrantedAuthority> authorities =
    new ArrayList<>(verified.getAuthorities());

if (trustedPolicyService.isOrdersSupportAgent(
        verified.getName(),
        trustedIssuerContext,
        trustedTenantContext)) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ORDERS_SUPPORT"));
}
~~~

This is pseudocode for results **after** AS validation. TrustedIssuerContext and trustedTenantContext must come from verified data/connections, not arbitrarily from the HTTP request.

### 17.4. Principal Does Not Auto-Update When Policy Changes

A principal is typically a snapshot for a single request/authentication. If the AS revokes a scope or role, a cached principal may be stale. Cache/invalidation policies must fit within the revocation budget.

## 18. Audience and Expiration Cannot Be Inferred from Principal Existence

Standard Spring Security opaque Resource Server verifies via introspection and maps scopes. **Do not infer that every integration automatically enforces sufficient audience, token class, tenant, ownership, and additional expiration policies.**

### 18.1. Audience

A token:

~~~json
{"active": true, "aud": ["payments-api"]}
~~~

must not be used at orders-api just because the AS returned active=true. The RS must require aud intended for itself if that is the policy.

### 18.2. Expiration

RFC 7662 allows exp as optional metadata. If the RS requires exp to decide permissions/caching, establish a mandatory contract with the AS or an equivalent verification guarantee.

Do not write:

~~~java
// ANTI-PATTERN: kéo dài thời gian token thiếu exp.
Instant exp = principal.getAttribute("exp");
if (exp == null) {
    exp = Instant.now().plusSeconds(86400);
}
~~~

### 18.3. Token-Class Confusion

A raw refresh token must not be used as an access token at a Resource Server. Per RFC 7662, token_type_hint=access_token is only a hint, not proof. The AS/RS must ensure the appropriate credential class.

### 18.4. Domain Authorization

A principal having:

~~~json
{
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

must not read an order belonging to tenant-b just because the scope is present. The domain service must check ownership/tenant on the actual resource.

### 18.5. Responsibility Matrix

| Condition | Trusted Enforcement Point |
|---|---|
| Token actually issued by AS | AS and OpaqueTokenIntrospector |
| active, revocation | AS and introspection/cache freshness |
| Access token class | AS contract/RS policy |
| Expiration | AS and RS policy |
| Audience for Resource Server | RS/AS contract |
| Scope for route/action | HTTP/method authorization |
| Subject and tenant ownership | Domain service/data boundary |
| Sender proof DPoP/mTLS | Validator per token profile |

**The principal carries the verified result; it does not enforce every row in the table itself.**

## 19. Caching Principals and Introspection: Performance vs. Freshness

An opaque access token often leads to a network call to the AS. The RS can cache **verified principal/introspection metadata**, but must understand revocation lag.

### 19.1. Sequence

~~~text
09:00  AT-1 được xác minh: active=true; principal=P1.
09:00  RS cache P1 với TTL ngắn.
09:01  AS revoke AT-1.
09:01  RS cache có thể còn P1 tới khi TTL hết.
09:02  RS introspect lại, token inactive.
~~~

This is a logical example; actual timestamps depend on TTL/invalidation.

### 19.2. Positive TTL

~~~text
remaining = token_expiry - now

cache_ttl = max(
    0,
    min(
        policy_max_positive_ttl,
        remaining - safety_margin
    )
)
~~~

Do not cache active=true past exp. If exp is absent from introspection as allowed by contract, there must be another strategy with an acceptable freshness bound.

### 19.3. Safe Cache Key

~~~text
HMAC(cache_secret, raw_access_token)
  + trusted_issuer_id
  + resource_audience
  + policy_version_or_tenant_context
~~~

Combine data unambiguously. Do not let the raw token appear as a Redis key, metric label, or in logs. A cache entry for orders-api is not automatically valid at payments-api.

### 19.4. Cache Only Verified Principals

Do not positive-cache when:

- The AS returns active=false.
- The token has the wrong aud/exp/class.
- The AS times out or the introspection caller credential is invalid.
- Policy-required metadata is missing.
- The AS returned body is untrusted over TLS.

### 19.5. Sender Proof Must Still Be Verified per Request

When a token is bound with DPoP/mTLS, caching introspection metadata does not allow skipping key/cert proof on subsequent requests. **Introspection cache differs from DPoP replay cache and business idempotency store**.

## 20. DPoP/mTLS: Limitations of OAuth2AuthenticatedPrincipal

A principal may carry cnf.jkt or cnf.x5t#S256 metadata from the AS, but **merely having cnf in the Map does not mean the RS has verified proof of key possession**.

### 20.1. DPoP-Bound Opaque Token

A DPoP HTTP request:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

The RS must verify:

1. Token is still active, with valid class/exp/audience/scope.
2. DPoP proof signature and JWT profile are valid.
3. Public JWK thumbprint matches cnf.jkt issued by the AS.
4. htm/htu match the method and trusted external request URI.
5. ath matches the raw access token being presented.
6. iat, jti, nonce, and replay store conform to RFC 9449.
7. Permissions on data/tenant.

**Configuring opaqueToken(Customizer.withDefaults()) is the Bearer token introspection flow. It is not automatically equivalent to a full DPoP system.** DPoP requires a request resolver, proof validation, binding/replay checks, and token endpoint support conforming to the profile, or a dedicated verified library/framework.

### 20.2. mTLS Certificate-Bound Token

For mTLS-bound tokens, the RS must verify the Client certificate presented on the trusted connection and compare it against cnf.x5t#S256. A Map containing a thumbprint does not prove the actual TLS Client certificate matches.

### 20.3. Do Not Downgrade Sender Constraints

A token bound with DPoP/mTLS whose request lacks or has an invalid proof must not be accepted under the Bearer scheme just because the AS returns active=true.

### 20.4. Private Key Compromise

If an attacker steals both the token and the private key, they can generate valid proofs. The principal has no built-in mechanism to detect key compromise; revocation, key rotation, and anomaly detection are required.

## 21. Handling 401, 403, and Outages

| Situation | Meaning | Appropriate Behavior |
|---|---|---|
| Missing token on protected resource | Unauthenticated | 401 challenge |
| Token active=false | Credential invalid | 401 invalid_token |
| Token past exp | Credential invalid | 401 invalid_token |
| Token wrong aud | Token not intended for RS | Reject at authentication boundary |
| Valid token but missing scope | Insufficient permission for operation | 403 insufficient_scope per Bearer profile |
| Valid token but object belongs to wrong tenant | Domain forbidden | 403/deny per policy |
| AS timeout/5xx | Unable to verify | Fail closed and classify infrastructure error |
| Introspection caller wrong credential | RS not permitted to query AS | RS integration/identity error |
| DPoP proof invalid | Sender authentication failed | Error/challenge per RFC 9449 |

### 21.1. Do Not Treat AS Timeout as a Revoked User Token

If you catch all exceptions and throw BadOpaqueTokenException, metrics and UX misinterpret it as an invalid credential. An AS outage does not prove the user's token has expired. Classify errors and handle infrastructure failures separately, **do not create a fake principal**.

### 21.2. Do Not Promise Spring Automatically Returns 503

An API may decide to return 503 for unavailable validation, but **Spring Security does not map every introspection exception to 503 by default**. Configure exception handling/AuthenticationEntryPoint appropriate to the version and test HTTP behavior. Never turn an error into authentication success.

### 21.3. Safe Logging

Wrong:

~~~java
logger.error("introspection failed for token={}", rawToken);
~~~

Better:

~~~text
service=orders-api
event=token_validation_unavailable
issuer_id=trusted-as
reason=timeout
request_id=req-...
~~~

Do not log tokens, DPoP proofs, Client secrets, request bodies, or full principal attributes.

## 22. Servlet vs. Reactive/WebFlux: Same Principal, Different Pipelines

The OAuth2AuthenticatedPrincipal interface can be used in both MVC and WebFlux, but verification APIs and security contexts differ.

| Item | MVC / Servlet | WebFlux / Reactive |
|---|---|---|
| Introspector | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Result | OAuth2AuthenticatedPrincipal | Mono<OAuth2AuthenticatedPrincipal> |
| HTTP security | SecurityFilterChain | SecurityWebFilterChain |
| Configurator | HttpSecurity | ServerHttpSecurity |
| Controller principal | @AuthenticationPrincipal | @AuthenticationPrincipal |
| Context | SecurityContextHolder | ReactiveSecurityContextHolder / Reactor Context |
| Test | MockMvc opaqueToken() | WebTestClient mockOpaqueToken() depending on version |

### 22.1. Reactive Contract

~~~java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
~~~

This is a simplified signature. In reactive execution, do not use a blocking introspector and call .block() arbitrarily on the event loop. Use ReactiveOpaqueTokenIntrospector and an appropriate HTTP client.

### 22.2. WebFlux Controller

~~~java
@GetMapping("/reactive/me")
Mono<Map<String, String>> current(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return Mono.just(Map.of("name", principal.getName()));
}
~~~

Depending on the filter chain, security annotations, and method security, configure reactive authorization properly. Do not assume thread-local context behaves identically to Servlet.

### 22.3. Avoid Losing Context

With Reactor pipelines, @Async, or task executors, propagation must be designed according to the framework. Do not store OAuth2AuthenticatedPrincipal in static/global variables and share it across requests.

## 23. Testing Principals with Spring Security MockMvc opaqueToken()

Spring Security Test provides **SecurityMockMvcRequestPostProcessors.opaqueToken()** to set up a **simulated BearerTokenAuthentication** in tests, with an **OAuth2AuthenticatedPrincipal** and authorities. This helps test controller/method authorization without needing a real Authorization Server.

### 23.1. Installing Test Dependencies

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Keep versions managed by Spring Boot dependency management/BOM. With MockMvc, enable Spring Security integration in test setup.

### 23.2. Testing @AuthenticationPrincipal

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Trong một class test có MockMvc mvc và cấu hình Security FilterChain.
@Test
void readsAuthenticatedPrincipal() throws Exception {
    mvc.perform(get("/me").with(
            opaqueToken().attributes(attrs -> attrs.put("sub", "user-42"))
        ))
        .andExpect(status().isOk());
}
~~~

The method above assumes the /me endpoint is implemented and allows a valid test principal. Do not assume opaqueToken() has checked the AS or a real token.

### 23.3. Testing Sufficient Scope

~~~java
@Test
void readOrderWithScope() throws Exception {
    mvc.perform(get("/orders/123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")
            )))
        .andExpect(status().isOk());
}
~~~

The test assumes domain data and ownership permissions are set up appropriately. If the actual controller requires tenant or order ownership, mock the domain boundary accurately.

### 23.4. Testing Missing Scope

~~~java
@Test
void cannotReadWithoutScope() throws Exception {
    mvc.perform(get("/orders/123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_profile:read")
            )))
        .andExpect(status().isForbidden());
}
~~~

If the route only configures authenticated() without an authority rule, the test may return 200. This indicates **HTTP/method security configuration is insufficient**.

### 23.5. Testing Custom Principal/Name

~~~java
Map<String, Object> attributes = Map.of(
    "sub", "user-42",
    "tenant_id", "tenant-a"
);

Collection<GrantedAuthority> authorities =
    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"));

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        attributes,
        authorities
    );

mvc.perform(get("/orders/123")
        .with(opaqueToken().principal(principal)));
~~~

Useful for verifying that the controller reads **getName()**, custom attributes, and authorities according to contract.

### 23.6. Limitations of Test Helpers

**opaqueToken() only sets up a mock SecurityContext**; it does not call the introspection endpoint, nor verify TLS, Client credentials, active, expiration, audience, or token revocation. Add unit tests for the introspector and integration tests with the AS.

**Do not use test implementations that return a principal unconditionally in production beans.**

## 24. Unit Tests for Custom OpaqueTokenIntrospector

The delegate can be stubbed in **unit tests** only to verify the policy of the OrdersPolicyIntrospector class in section 15.

### 24.1. Rejecting Wrong Audience

~~~java
@Test
void rejectsWrongAudience() {
    OpaqueTokenIntrospector delegate = token ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("payments-api"),
                "exp", Instant.now().plusSeconds(300)
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

    OrdersPolicyIntrospector subject =
        new OrdersPolicyIntrospector(delegate);

    assertThrows(
        BadOpaqueTokenException.class,
        () -> subject.introspect("TEST_ONLY_FAKE_TOKEN")
    );
}
~~~

This is a **test fake**, with no real AS verification.

### 24.2. Rejecting Expired Tokens

~~~java
@Test
void rejectsExpiredToken() {
    OpaqueTokenIntrospector delegate = token ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "aud", List.of("orders-api"),
                "exp", Instant.now().minusSeconds(10)
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

    OrdersPolicyIntrospector subject =
        new OrdersPolicyIntrospector(delegate);

    assertThrows(
        BadOpaqueTokenException.class,
        () -> subject.introspect("TEST_ONLY_EXPIRED_TOKEN")
    );
}
~~~

### 24.3. Do Not Create a Principal When Delegate Rejects

~~~java
@Test
void propagatesTokenValidationFailure() {
    OpaqueTokenIntrospector delegate = token -> {
        throw new BadOpaqueTokenException("invalid token");
    };

    OrdersPolicyIntrospector subject =
        new OrdersPolicyIntrospector(delegate);

    assertThrows(
        BadOpaqueTokenException.class,
        () -> subject.introspect("TEST_ONLY_INVALID_TOKEN")
    );
}
~~~

### 24.4. Testing Clock Boundaries with a Fake Clock

In production, replace Instant.now() in the policy decorator with an injected **Clock** for deterministic testing:

~~~text
now = exp - 1 ns  -> chưa expired theo điều kiện thời gian.
now = exp         -> expired.
now > exp         -> expired.
~~~

The example in section 15 uses the real clock for brevity; production implementations should separate clock and error mapping.

### 24.5. Verifying Claim Schema

Test both:

~~~text
aud = "orders-api"
aud = ["orders-api", "other-api"]
aud = null
aud = 12345 (invalid)

exp = Instant
exp = Unix epoch seconds
exp = null
exp = "not-a-timestamp" (invalid)

scope = String hoặc Collection tùy mapper
~~~

Do not use toString() to turn a malformed type structure into valid permissions.

## 25. Integration Tests: Verifying the Real AS and HTTP Boundary

MockMvc opaqueToken() is convenient, but **insufficient** to prove real opaque token verification is secure. An integration test suite needs to cover:

1. The RS can call the introspection endpoint over HTTPS with proper trust.
2. RS Client credentials are authenticated properly.
3. The AS returns active=true with valid scope, aud, exp.
4. The AS returns active=false.
5. Tokens with wrong audience, token class, and scope.
6. Tokens revoked before exp.
7. The AS returns missing/wrong-type metadata.
8. The AS returns 401/403 due to RS caller identity.
9. The AS returns 500 or times out.
10. Cache has the proper TTL and does not stay active past exp.
11. Positive cache staleness is bounded per revocation policy.
12. Sender-constrained access tokens do not fall back.
13. Error branches do not log raw tokens or Client secrets.

### 25.1. Stub AS

An HTTP stub can simulate:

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

**Do not use this fixed exp timestamp to run tests after that time has passed.** Tests should compute exp from the test clock or inject a corresponding fake clock.

### 25.2. Do Not Use an active=true Stub for Every Input

If a mock AS always returns active=true, tests can mask failures to reject unknown, revoked, or malformed tokens. You must have both positive and negative fixtures.

### 25.3. Safe Telemetry Measurement

- Introspection latency and availability.
- Authentication reject reason categories.
- Audience/scope mismatch.
- Cache hit, expiry, and revocation propagation.
- Caller authentication failures.
- DPoP/mTLS proof failures if the profile is used.

Never log raw tokens, introspection request bodies, secrets, or full principal attributes.

## 26. Availability and Principal Lifecycle

### 26.1. AS Outage

~~~text
Token được trình
 -> AS introspection unavailable
 -> Không có verified cached state còn hạn
 -> Không có trusted OAuth2AuthenticatedPrincipal
 -> Fail closed
~~~

A system may use a short positive cache, but must accept revocation lag according to its threat model.

### 26.2. Negative Caching

Caching invalid results can reduce load, but requires attention:

- Do not treat an AS outage as a definitively invalid token.
- Do not negative-cache for too long, causing false rejections.
- Do not use the raw token as the cache key.
- Protect against attackers filling the cache with millions of random tokens.
- Namespace by issuer/audience/policy.

### 26.3. Thundering Herd

Many requests with the same token may call the AS concurrently; single-flight or short caching helps reduce introspection load. However, a request after revocation must not use a result past its TTL.

### 26.4. Do Not Treat a Principal as a Permanent Session

A principal created while a token was active does not automatically update when the token expires/is revoked. Do not store it in an unbounded global cache or use it in multi-hour jobs without a reauthorization policy.

### 26.5. Long-Running Requests

A request starting before exp and committing after exp needs a clear policy for sensitive APIs: it may recheck before commit or require reauthentication per the threat model. OAuth does not define a single rule for all HTTP streams/jobs.

## 27. Domain Design: Principal to Minimal ActorContext

~~~mermaid
flowchart TD
    A["Verified OAuth2AuthenticatedPrincipal"] --> B["Extract trusted subject/tenant/scope"]
    B --> C["Build ActorContext"]
    C --> D["OrdersAuthorizationService"]
    D --> E{"Actor allowed to read order?"}
    E -->|"Không"| F["403/deny"]
    E -->|"Có"| G["Read authorized order"]
~~~

### 27.1. Do Not Pass the Full Principal Down to Repositories

A domain abstraction:

~~~java
record ActorContext(
    String trustedIssuerId,
    String subject,
    String tenantId
) {}

OrderSummary getAuthorizedOrder(
    String orderId,
    ActorContext actor
);
~~~

**ActorContext must be created from verified claims and trusted policy**; never take actor fields arbitrarily from the request body.

### 27.2. Reducing Framework Coupling

- The HTTP/security boundary receives the principal.
- An adapter normalizes subject, Client identity, and tenant.
- The domain service applies ownership and permissions.
- The repository accesses data within the exact boundary.
- Do not make every business method read SecurityContextHolder.
- Never pass the raw access token to the database.

### 27.3. Client-Only Token

Tokens issued via client_credentials usually represent a Client/workload, not an end user. APIs requiring delegated user access must verify the grant/profile rather than assuming principal.getName() is a user ID.

## 28. Case Study: orders-api Using OAuth2AuthenticatedPrincipal

### 28.1. Design

~~~text
Authorization Server: auth.example.vn
Resource Server:      orders-api
Framework:            Spring Security Servlet Resource Server
Token format:         opaque
Authorization scheme: Bearer
Audience:             orders-api
Scope:                orders:read, orders:write
Principal name:       sub nếu AS contract bảo đảm
~~~

### 28.2. Request

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

AS introspection:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

After verification, the principal may represent:

~~~text
name = user-42
attributes.aud = ["orders-api"]
authorities include SCOPE_orders:read
~~~

The service continues checking whether order 123 belongs to the authorized subject/tenant.

### 28.3. Wrong Audience

The AS may return active=true for a token belonging to payments-api. **The RS must reject** if aud does not include orders-api, instead of relying merely on a principal having been created.

### 28.4. Wrong Scope

If a token only has SCOPE_orders:read but calls POST /orders, the policy must require the corresponding write scope. Using only authenticated() does not protect operation permissions automatically.

### 28.5. Revocation

After the AS revokes the token, a new introspection must not create a principal. A short-lived cache may exist per policy; delay must be bounded and invalidation supported when needed.

### 28.6. AS Timeout

Without a valid verified cache, never fabricate a principal. Classify availability errors rather than falsely reporting that the user's credential has definitely expired.

### 28.7. DPoP-Bound Token

If the AS issues a DPoP-bound token with cnf.jkt, plain Bearer introspection configuration does not provide sufficient proof-of-possession. The RS must integrate genuine DPoP validation.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Cast principal to DefaultOAuth2User | Wrong type in opaque flow | OAuth2AuthenticatedPrincipal |
| Cast Authentication to principal | Abstraction confusion | authentication.getPrincipal() |
| Treat getName as user ID across issuers/grants | Confusing client_credentials or subject collision | Issuer/grant context |
| Return entire getAttributes() via REST | Metadata leakage | DTO field allowlist |
| Always cast getAttribute("scope") to String | ClassCastException | Type normalization |
| Always cast exp to Long | Fails when Spring converts to Instant | Verify type |
| Grant default privileges when attribute is missing | Privilege escalation | Reject required missing claims |
| Use getName as ownership proof | IDOR/BOLA | Domain authorization |
| Only authenticated() on every route | Scopes not enforced | HTTP/method rules |
| Use hasRole for SCOPE_ | Wrong ROLE_ prefix | hasAuthority |
| Map ROLE_ADMIN from Client header | Privilege escalation | Trusted AS/policy |
| Custom introspector returns principal for every token | Verification bypass | Real delegation |
| active=true but skip audience check | Cross-resource token reuse | aud validation |
| Cache principal long-term without checking exp | Revoked/expired token used | Bounded TTL |
| Raw token as cache key | Token leakage | HMAC digest + context |
| Treat DPoP token as Bearer | Skips ownership proof | RFC 9449 enforcement |
| Fail open on AS timeout | Unauthorized access | Fail closed |
| Turn AS timeout into BadOpaqueTokenException | Wrong operations/UX | Failure classification |
| Test only with opaqueToken() | Does not verify AS | Integration tests |
| Log Authentication.toString() | Metadata/credentials leakage | Safe event schema |
| Use ThreadLocal in reactive flow | Wrong context propagation | Reactor Context |

## 30. Testing Matrix: Token → Principal → Authorization

| Scenario | Expected Result |
|---|---|
| AS active=true, unexpired, valid aud | Principal after policy validation |
| AS active=false | No trusted principal |
| Expired token | Reject |
| Wrong audience token | Reject |
| Token of credential class other than AT | Reject |
| Wrong RS introspection credentials | Fail closed, log infrastructure error safely |
| AS HTTP 500/timeout | Do not fabricate principal |
| Untrusted AS TLS endpoint | Do not accept metadata |
| Missing exp when RS requires exp | Reject |
| Missing aud when RS requires aud | Reject |
| Scope orders:read | Has authority SCOPE_orders:read |
| Scope with different schema | Controlled normalization/validation |
| Read token calling write route | Deny |
| Valid scope token but different tenant | Deny |
| Valid scope token but does not own object | Deny |
| 3-parameter principal constructor | Correct name/attributes/authorities |
| Unknown attribute | No privilege escalation |
| Name differs from sub per policy | Correct actor identity mapping |
| JWT vs opaque authentication path | Verify correct principal type |
| Custom introspector not delegating | Detected by tests/security review |
| Policy decorator aud/exp | Unit tests PASS |
| Now = exp | Reject |
| Positive cache entry past exp | Do not use |
| AS revokes mid-TTL | Delay within budget, then reject |
| Cache key missing audience | Tests catch cross-resource reuse |
| DPoP token missing proof | Do not downgrade to Bearer |
| DPoP proof jti replay | Reject |
| mTLS-bound token wrong certificate | Reject |
| MVC @AuthenticationPrincipal on right filter chain | Injects right principal |
| Test login flow different from opaque | No wrong type cast |
| @PreAuthorize without method security enabled | Tests catch missing guard |
| MockMvc opaqueToken() sufficient authority | Enters route if policy permits |
| MockMvc opaqueToken() missing authority | 403 |
| MockMvc opaqueToken() does not call AS | Supplemented by integration tests |
| WebFlux using blocking Introspector | Review and replace with reactive |
| Whole principal logged | Blocked by safe logging tests |
| AS outage not cached | Does not fail open |

### 30.1. End-to-End Negative Authorization Test

~~~text
Given:
  T1 do AS test cấp cho orders-api.
  T2 có audience payments-api.
  T3 đã revoked.

When:
  Gọi orders-api bằng T1, T2, T3.

Then:
  T1 chỉ qua scope/ownership checks phù hợp.
  T2 bị từ chối sai audience.
  T3 bị từ chối inactive.
~~~

This test must verify AS/RS interaction, not merely inject a fake SecurityContext.

## 31. Implementation Checklist

- [ ] Know the package and contract of OAuth2AuthenticatedPrincipal.
- [ ] Distinguish raw token, Introspector, principal, Authentication, SecurityContext.
- [ ] Opaque Resource Server configures the correct AS introspection URI and caller credentials.
- [ ] Never hardcode secrets in source code or logs.
- [ ] AS introspection uses HTTPS with endpoint verification.
- [ ] Introspector returns a principal only after the token is verified.
- [ ] Custom Introspector does not return a principal for arbitrary token strings.
- [ ] Policies exist for token class, active, exp, aud, revocation.
- [ ] Missing/wrong-type required metadata fails closed.
- [ ] getName is not assumed to be a user DB ID for all grants/issuers.
- [ ] getAttribute is checked for null/type.
- [ ] Authorities are mapped only from trusted sources.
- [ ] SCOPE_ authorities are checked using hasAuthority.
- [ ] HTTP/method security protects scopes per route/action.
- [ ] Domain layer still checks tenant, ownership, and permissions.
- [ ] Never return entire attributes or principal via debug endpoints.
- [ ] Never log Authentication/Client secret/raw token.
- [ ] Positive cache TTL does not exceed exp/revocation budget.
- [ ] Cache keys isolate issuer, audience, policy; never use raw tokens.
- [ ] Sender-constrained tokens have proofs verified per profile.
- [ ] Default opaqueToken() is not treated as full DPoP support.
- [ ] AS unavailability does not cause the system to fail open.
- [ ] Distinguish infrastructure errors from invalid tokens.
- [ ] Security context propagation fits Servlet/Reactive model.
- [ ] MockMvc opaqueToken() tests exist for controllers/authorities.
- [ ] Unit tests exist for custom Introspector aud/exp/mapping.
- [ ] Integration tests exist for AS timeout, invalid, revoked, TLS, credentials.
- [ ] Test exp boundaries and claim normalization.
- [ ] Check Spring Security API/BOM before copying builders/snippets.

## 32. Review Questions

1. Which package is OAuth2AuthenticatedPrincipal in?
2. Which interface does it extend?
3. How do getName, getAttributes, getAttribute, and getAuthorities differ?
4. Does the principal call AS introspection itself?
5. What is the return signature of OpaqueTokenIntrospector?
6. If an introspector returns a principal with admin privileges for every token, what is the consequence?
7. How does Authentication differ from BearerTokenAuthentication and principal?
8. How does the default principal of a JWT Resource Server differ from an opaque Resource Server?
9. Why should you not cast an opaque principal to OAuth2User/OidcUser?
10. Why is getName not automatically a user DB ID?
11. Why must issuer and sub be evaluated together?
12. Is getAttribute("scope") guaranteed to be a String?
13. Why can exp be an Instant instead of a Long?
14. Is active=true sufficient to protect an API for the right audience?
15. How does Spring map scopes to GrantedAuthority?
16. How do hasAuthority and hasRole differ regarding SCOPE_?
17. Does SCOPE_orders:read grant viewing of every order?
18. At what stage does @AuthenticationPrincipal receive its data?
19. Should the entire getAttributes() be returned via REST?
20. Why must a custom introspector delegate to a real verifier?
21. Why should ROLE_ADMIN not be mapped from a Client header?
22. Does RFC 7662 require exp/aud?
23. If the AS omits exp while the RS requires it, what must be done?
24. Does a cached principal automatically know if the AS revokes the token?
25. How should cache TTL be bounded relative to exp?
26. Why does a DPoP token require additional key binding proof?
27. How does an AS timeout differ from active=false?
28. What can MockMvc opaqueToken() test, and what does it skip?
29. Why does WebFlux require ReactiveOpaqueTokenIntrospector?
30. Why are domain ownership checks needed in addition to scopes?
31. Can a Client-only token be treated as a user token?
32. Which negative tests are needed before deployment?

**Remember:** **OAuth2AuthenticatedPrincipal is an authenticated principal data model**, not a raw token and not a component that verifies tokens itself. With a Spring Security opaque Resource Server, **OpaqueTokenIntrospector** verifies the token via the AS and returns the principal; Spring creates **BearerTokenAuthentication** in SecurityContext. The application uses getName/getAttributes/getAuthorities and scope/authority checks alongside domain authorization. **Constructing DefaultOAuth2AuthenticatedPrincipal does not mean a token is valid**: there must be a verification source, active/token class/exp/audience, revocation policy, scope, and sender proof if needed. Caching/custom mappings and fail-closed behavior must be tested independently.

## Official Documentation and Standards

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection configuration, authorities, principal, and BearerTokenAuthentication.
- [Spring Security — OAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): principal contract.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): constructors and accessors.
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspect(String token).
- [Spring Security — SpringOpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): builder and introspection implementation.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc opaqueToken() and custom principal/authorities.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector and WebFlux.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, exp, aud, and caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, grants, and Client/RS roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer Authorization and error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof key binding, jti, and nonce.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security.

**Version note:** The syntax SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build() belongs to the builder API of newer Spring Security versions (from the 6.5 branch onward); older branches may use different constructors/APIs. For real projects, always check the Java API and BOM of the running version rather than assuming every example from 6.x to 7.x is identical.
