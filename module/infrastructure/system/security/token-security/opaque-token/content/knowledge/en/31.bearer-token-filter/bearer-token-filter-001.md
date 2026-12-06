# Reading the Authorization Header

> **Chapter:** Bearer token filter  
> **Lesson:** Reading the Authorization Header  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand precisely how HTTP requests carry an **OAuth 2.0 Bearer access token** in the **Authorization header**, the mechanism of Spring Security's **BearerTokenAuthenticationFilter** and **DefaultBearerTokenResolver**, how to distinguish **credential extraction** from **verifying an opaque token via introspection**, and how to handle missing, malformed, duplicate, proxy-modified headers, or headers carrying the wrong credential type. Know how to configure, test, and protect the token-receiving path without leaking tokens through logs, URLs, or diagnostics systems.

## 1. What does "reading the Authorization header" mean?

In an **OAuth 2.0 Resource Server** architecture, a Client sends an HTTP request to an API accompanied by a credential so the API recognizes that the request requires verification. With a Bearer token, the standard and recommended transport is the **Authorization request header** per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).

Example:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

At the **reading the Authorization header** step, the system:

1. Looks for the HTTP field named **Authorization**.
2. Determines that the request presents a credential using the **Bearer** authentication scheme.
3. Extracts the **access token** string according to the supported syntax.
4. Passes that string to the **authentication** component for verification.
5. If there is no Bearer credential or there is a syntax error, handles it accordingly per the filter chain and policy.

**Reading the header does not mean the token is valid.** Even if the token string matches the format, it may be expired, revoked, have the wrong audience, lack scopes, or not have been issued by a trusted Authorization Server (AS).

### 1.1. Two steps that must not be merged into one

~~~text
Bước A — Credential extraction:
  HTTP Authorization header
       |
       v
  BearerTokenResolver
       |
       v
  raw access-token string

Bước B — Token authentication:
  raw access-token string
       |
       v
  OpaqueTokenIntrospector
       |
       v
  AS introspection + token validation
       |
       v
  OAuth2AuthenticatedPrincipal / Authentication
~~~

A bug in **step A** can drop a token or accept ambiguous syntax. A bug in **step B** can allow a fake token or a token with the wrong permissions to be trusted. Both need to be tested separately.

### 1.2. Lesson context

This lesson focuses on **opaque access tokens** in Spring Security. The token is a string whose claims the Resource Server does not decode on its own, so after the filter reads the token, the RS typically uses **OAuth 2.0 Token Introspection (RFC 7662)** to learn its state and metadata.

In addition to reading the header correctly, the RS must still check **active, token class, audience, scope, expiration, revocation, and sender binding** when required by contract/policy, and enforce authorization checks on business objects.

## 2. Components of the Authorization header

Example:

~~~http
Authorization: Bearer qT8wF_4Xy.7s~9PL2-ExampleOpaqueValue
~~~

There are three important parts:

| Component | Meaning | Notes |
|---|---|---|
| **Authorization** | HTTP request field name | HTTP field names are case-insensitive |
| **Bearer** | HTTP authentication scheme | The scheme is case-insensitive per HTTP semantics |
| **qT8wF_4Xy...** | Credential/token string | **Case-sensitive**; the exact bytes/value sent must be preserved |

### 2.1. "Bearer" does not describe the internal format

The strings:

~~~text
Authorization: Bearer v9K3f2G1h...
Authorization: Bearer eyJhbGciOi...eyJ9.signature
~~~

can both use **Bearer** at the HTTP layer, yet the first token may be an **opaque access token**, while the second may be a **JWT access token**. The header does not decide which validation pipeline the RS uses.

**The Resource Server configuration and the contract with the AS** determine whether a token is introspected or verified via JWT signature/claims.

### 2.2. What does "Bearer" say about security?

A Bearer token is a credential that whoever **possesses** it can present to access resources within the token's scope. If copied intact, an attacker can attempt to replay it at an RS that accepts that token.

Protection is needed via:

- HTTPS from the Client to a trusted TLS termination point.
- Not writing the Authorization header to logs/traces/dumps.
- Checking active/audience/scope/expiration.
- Short token TTL and a revocation mechanism.
- Sender-constrained tokens when replay risk requires it.
- Limiting API permissions and scope.

### 2.3. An opaque token must not be decoded on its own

Wrong:

~~~java
// Không dùng đối với opaque token:
String[] parts = rawToken.split("\\.");
String claims = new String(
    Base64.getUrlDecoder().decode(parts[1])
);
~~~

There is no rule that an opaque token must consist of three segments or contain a readable payload. Even for a JWT, decoding the payload does not replace **signature/issuer/audience validation**.

## 3. Bearer syntax of RFC 6750

[RFC 6750, Section 2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1) describes using the **Authorization request header**:

~~~text
Authorization: Bearer <access_token>
~~~

The credential part uses the **b64token** syntax comprising common characters such as letters, digits, and the character set **- . _ ~ + /**, with **=** allowed to appear at the end per the grammar. This does **not** mean the token must be Base64-encoded or a JWT; this is the wire transmission syntax.

### 3.1. Correct header per the common profile

~~~http
Authorization: Bearer abcDEF123-._~+/=
~~~

The string here only illustrates syntax and is **not a real credential**.

### 3.2. Scheme with different casing

~~~http
Authorization: bearer ABCd9
Authorization: BEARER ABCd9
Authorization: Bearer ABCd9
~~~

The HTTP scheme name is case-insensitive; the token **ABCd9** must be kept exactly as is. Do not **lowercase the token**.

### 3.3. Header name with different casing

~~~http
Authorization: Bearer abc123
authorization: Bearer abc123
AUTHORIZATION: Bearer abc123
~~~

In HTTP, field names are case-insensitive. Frameworks/Servlet containers typically provide case-insensitive retrieval methods.

### 3.4. Whitespace

The RFC syntax requires separating the scheme from the credential with a space; in practice, parsers can differ in strictness regarding **the number of spaces, tabs, and trailing spaces**. Use the canonical representation:

~~~text
Bearer<SP>opaque-token
~~~

with exactly one space character, without allowing tabs/newlines or inserting whitespace into the token. **Do not write a custom parser that accepts arbitrary whitespace**, as this can create discrepancies between the proxy and the backend, especially when headers are normalized multiple times.

### 3.5. Access tokens are not URL-encoded in the header

Wrong:

~~~http
Authorization: Bearer abc%2Fdef%3D
~~~

If the actual token is a string containing a slash and an equal sign:

~~~text
abc/def=
~~~

it must not be replaced with a percent-encoded form in Authorization. Another server/parser may compare the altered value, and the token will no longer match what the AS issued.

### 3.6. Do not alter token case or trim by guesswork

A token is a secret string that may be case-sensitive and have a custom format issued by the AS. **Do not**:

- Lowercase/uppercase the token.
- Split the token on dots to guess a JWT.
- Strip a prefix or suffix to use as an ID.
- Replace `+` with a space following form-encoding logic.
- Base64-decode without a contract.
- Put the token into a URL when making requests to the AS.
- Write the token to logs when the parser fails.

## 4. Spring Security: related classes

Spring Security Servlet OAuth2 Resource Server has separate roles:

| Component | Role |
|---|---|
| **BearerTokenAuthenticationFilter** | Filter that receives the request, reads the token via a resolver, and passes it to authentication |
| **BearerTokenResolver** | Contract for extracting a token from an HttpServletRequest |
| **DefaultBearerTokenResolver** | Default implementation that reads the Bearer header and supports configuring certain other transports |
| **BearerTokenAuthenticationToken** | Authentication request carrying an unverified credential |
| **AuthenticationManager** | Coordinates authentication |
| **OpaqueTokenAuthenticationProvider** | Invokes the opaque introspector and creates the resulting Authentication |
| **OpaqueTokenIntrospector** | Verifies the token with the AS/authoritative source and returns an OAuth2AuthenticatedPrincipal |
| **BearerTokenAuthentication** | Authentication after successful opaque validation |
| **SecurityContext** | Stores the Authentication for the request/execution context |
| **BearerTokenAuthenticationEntryPoint** | Generates the challenge when Bearer authentication fails |
| **BearerTokenAccessDeniedHandler** | Handles insufficient-permission scenarios for protected resources |

### 4.1. Important imports

~~~java
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationFilter;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
~~~

Do not confuse **BearerTokenAuthenticationFilter** with form login filters or OAuth2 Login callback filters: they participate in different authentication flows.

### 4.2. A complete diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant V as BearerTokenResolver
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContext
    participant R as Resource API

    C->>F: Authorization: Bearer opaque-token
    F->>V: resolve(HttpServletRequest)
    V-->>F: raw token / null / error
    F->>M: authenticate(BearerTokenAuthenticationToken)
    M->>P: Select appropriate provider
    P->>I: introspect(raw token)
    I->>A: POST /introspect + caller auth over TLS
    A-->>I: active, exp, scope, aud, sub...
    I-->>P: OAuth2AuthenticatedPrincipal
    P-->>M: BearerTokenAuthentication
    M-->>F: Authenticated result
    F->>S: Set Authentication
    F->>R: Continue filter chain
    R->>R: Scope + audience + tenant + owner checks
    R-->>C: HTTP response
~~~

Across different versions of Spring Security, details of applying the provider/manager and conversion may change, but the **resolve → authenticate → authorize** boundary remains the same.

## 5. Three different outcomes of BearerTokenResolver

In terms of contract, a resolver takes an **HttpServletRequest** and returns:

~~~java
String resolve(HttpServletRequest request);
~~~

The outcomes:

1. **Returns a token string:** A recognized Bearer credential is present; the filter will pass the token to authentication.
2. **Returns null:** No Bearer credential is detected per the resolver/policy; the filter typically continues the chain without authenticating on its own.
3. **Throws OAuth2AuthenticationException:** Credential presentation is malformed or the transport method is invalid; the filter handles the authentication error.

### 5.1. Missing token ≠ invalid token

~~~http
GET /public-info HTTP/1.1
Host: api.example.vn
~~~

Without a header, the resolver can return **null**, letting other filters and HTTP authorization rules decide.

If the endpoint is **permitAll()**, the request can succeed without a token. If the endpoint requires authentication, it usually leads to **401**, though this depends on the filter chain/security configuration.

### 5.2. Non-Bearer header

~~~http
Authorization: Basic <CREDENTIAL>
~~~

In a flow with only Bearer Resource Server enabled, DefaultBearerTokenResolver normally does not treat a Basic credential as a Bearer token. Another filter may handle Basic if the application configures it. If the API only accepts Bearer on protected routes, the request must not be automatically authenticated just because a Basic string is present.

### 5.3. Malformed Bearer header

~~~http
Authorization: Bearer
~~~

Or having multiple parts not matching the syntax:

~~~http
Authorization: Bearer abc def
~~~

This is a Bearer credential presentation error, **different** from the case where a syntactically valid token returns active=false from the AS.

### 5.4. Syntactically valid but invalid token

~~~http
Authorization: Bearer completelyMadeUpToken123
~~~

The resolver can extract the token successfully; then **OpaqueTokenIntrospector** queries the AS and rejects it because the token is not active.

**A valid parse does not prove successful authentication.**

## 6. DefaultBearerTokenResolver: core API and behavior

Class:

~~~java
org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver
~~~

This is the standard **BearerTokenResolver** implementation used in Servlet Resource Server.

### 6.1. Default configuration that should be kept

Typically:

- Reads the Bearer token from the **Authorization header**.
- **Does not enable** query parameter transport by default.
- **Does not enable** form-encoded body transport by default.

This is the safe choice for most REST APIs; access tokens should not appear in the request URL or body, which middleware might automatically log.

### 6.2. An illustrative bean

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    return resolver;
}
~~~

A separate bean may not be necessary because Spring Security already provides a default resolver when using the resource server DSL. The example above makes the token transport choice explicit.

### 6.3. Customizing the header name

DefaultBearerTokenResolver supports the **setBearerTokenHeaderName(String)** method in specialized integrations.

**Do not arbitrarily change it to a Client-supplied header** such as X-Forwarded-Access-Token. A Gateway that does not strip/overwrite the corresponding header could let an attacker inject a forged value or create ambiguity about the identity source.

### 6.4. Do not rely on an implementation-specific regex to define the entire system

The HTTP RFC describes Bearer syntax; Spring Security has a specific parser in the version in use. When the Client/proxy/RS differ on whitespace and duplicate headers, you must **test end-to-end on the exact version**, rather than assuming every syntax that looks roughly right will be accepted.

## 7. Configuring Resource Server with opaque tokens

### 7.1. Maven dependencies

Spring Boot example:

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

Use the Spring Boot BOM to manage a compatible Spring Security version.

### 7.2. application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_RUNTIME_SECRET_REFERENCE
~~~

**Do not commit real secrets.** Credentials must be loaded via a protected secret manager/environment, rotated, and have introspection caller permissions restricted at the AS.

### 7.3. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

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

Spring Security will set up resource server authentication, including **Bearer token extraction** and **opaque introspection**, if the appropriate dependencies/properties/beans are present.

### 7.4. Explicit resolver configuration

~~~java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
SecurityFilterChain apiSecurityWithResolver(HttpSecurity http)
        throws Exception {
    DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    http
        .authorizeHttpRequests(authz -> authz
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
~~~

This is **an alternative** to the bean in section 7.3, not a requirement to register both SecurityFilterChains on the same routes. If there are multiple chains, clear matchers and processing order must be defined.

### 7.5. Do not disable CSRF out of habit

For an API that only accepts a Bearer header (no cookie/session auth), CSRF evaluation differs from browser apps using cookies. Even so, do not put **csrf.disable()** in a generic example and then reuse it for a web app with cookie-based authentication. Decide based on the threat model and actual endpoints.

## 8. Processing sequence in BearerTokenAuthenticationFilter

An execution view:

~~~text
doFilterInternal(request, response, filterChain):
  1. token = bearerTokenResolver.resolve(request)
  2. Nếu lỗi parsing -> authentication entry point xử lý.
  3. Nếu token == null -> filterChain.doFilter(...).
  4. Nếu token có giá trị:
       authenticationRequest = BearerTokenAuthenticationToken(token)
       authenticated = authenticationManager.authenticate(...)
       update SecurityContext với authenticated
       filterChain.doFilter(...)
  5. Nếu authentication thất bại -> không cho request qua như authenticated.
~~~

This is **explanatory pseudocode**, not an exact copy of Spring's source. The filter implementation may save/restore SecurityContext, handle exception details, and use RequestAuthenticationManagerResolver depending on the version.

### 8.1. The unverified token sits in the Authentication request

**BearerTokenAuthenticationToken** only represents the presented token. It carries no proof of active=true.

### 8.2. After authentication

With opaque introspection, Spring typically creates:

~~~java
org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication
~~~

This object holds the verified principal (usually **OAuth2AuthenticatedPrincipal**) and GrantedAuthorities.

### 8.3. SecurityContext

Spring uses SecurityContext for the request's authentication context. Controllers use **@AuthenticationPrincipal** to receive the principal; method security checks authorities. Do not manually set SecurityContext from an untrusted header to bypass introspection.

### 8.4. The filter is not a policy engine for every resource

Even when the filter authenticates the token properly, the API must still evaluate:

- Audience intended for orders-api.
- Scope appropriate for GET/POST.
- Expiration/revocation.
- Correct type of subject/client identity.
- Tenant and object ownership.
- Sender proof if the token is DPoP/mTLS-bound.

## 9. Reading headers at the HTTP layer: small but dangerous mistakes

### 9.1. Header names are case-insensitive

~~~text
Authorization
authorization
AUTHORIZATION
~~~

Do not write:

~~~java
if (headerName.equals("Authorization")) { ... }
~~~

on a list of names that can vary in casing without normalizing.

### 9.2. Authentication schemes are case-insensitive

~~~text
Bearer
BEARER
bearer
~~~

**However, the token value must preserve its case**; do not lowercase the entire header and then pass the token to the introspector.

### 9.3. Headers with unusual whitespace

~~~text
Authorization: Bearer     token-value
Authorization: Bearer<TAB>token-value
Authorization: Bearer token-value<TAB>
~~~

Do not trim/replace by guesswork. Test the behavior of the Spring resolver and the proxy. If strictness is desired, enforce canonical representation at the edge per policy to avoid two components processing it differently.

### 9.4. Header with only "Bearer"

~~~text
Authorization: Bearer
~~~

There is no credential. Do not turn an empty string into a token and query the AS; generate an appropriate error without echoing the input.

### 9.5. Header containing multiple tokens

~~~text
Authorization: Bearer tokenA, Bearer tokenB
~~~

This is not a valid representation of a single Bearer token. Do not pick "the first token" or "the last token". **Reject ambiguity** at the edge/API per policy.

### 9.6. Duplicate Authorization fields

~~~http
Authorization: Bearer tokenA
Authorization: Bearer tokenB
~~~

Authorization is a field that must not be arbitrarily treated as a list of comma-separated credentials. An HTTP server/proxy may take the first value, the last value, or merge them differently.

**Do not claim that every Spring version detects all duplicate headers by default**: Servlet getHeader may return one value out of many. If security requirements are high, a Gateway or a trusted validation boundary needs to check for duplicate Authorization headers and reject them before authentication.

### 9.7. Overly long or abnormal headers

An attacker may send a multi-MB Authorization header to put pressure on parsing, proxies, or AS introspection. Configure **request/header size limits at the web server/ingress** and reject malformed requests. Practical limits must match the token format/lifecycle issued by the AS.

Do not log the raw header when a request is rejected for being too long.

### 9.8. Unicode/control characters

Authorization Bearer is defined over HTTP syntax; if CR/LF/control chars or arbitrary Unicode strings are present, the request may be rejected at the HTTP parser before Spring. Do not perform "flexible" decoding/normalization that alters the meaning of the credential.

## 10. Authorization headers that are not opaque Bearer

| Header | Interpretation in a Bearer Resource Server |
|---|---|
| Authorization: Bearer ABC | Bearer credential, requires introspection |
| Authorization: bearer ABC | Bearer credential per case-insensitive scheme |
| Authorization: Basic ... | Not a Bearer token |
| Authorization: Digest ... | Not a Bearer token |
| Authorization: DPoP ABC | Separate DPoP scheme, not Bearer |
| Authorization: Bearer | Missing token |
| Authorization: Bearer ABC DEF | Invalid syntax |
| No Authorization | No Bearer credential presented |
| Authorization: Bearer <REFRESH_TOKEN> | Still a Bearer string to the parser; must be rejected by token class/AS policy |
| Authorization: Bearer <JWT> | Token can be extracted, but verification follows opaque/JWT configuration |

### 10.1. A refresh token is not an access token

A token passed in the Bearer header does not automatically become an access token. **RFC 7662 token_type_hint** does not prove its type either. The AS/RS must ensure the Resource API only accepts access tokens.

### 10.2. ID tokens are not for API access

OpenID Connect ID tokens are used to provide Client/OIDC authentication information, not as a substitute for an OAuth access token for a Resource Server. If someone puts an ID token in the Bearer header, the RS must reject it based on token profile/audience/class.

### 10.3. DPoP cannot be treated as Bearer with an extra header

~~~http
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

This is a scheme/token profile with its own key-binding and proof-checking requirements. Do not simply change **DPoP** to **Bearer** and proceed with opaque introspection while skipping proof verification.

## 11. Missing, malformed headers and HTTP status codes

### 11.1. Request without Authorization

If the route is protected and no other authentication mechanism exists, typically:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
~~~

If the route is permitAll, a request without a token can still proceed normally. **The responsibility for 401 lies with the overall security policy/filter chain**, not necessarily generated by the resolver alone.

### 11.2. Invalid Bearer token

If the resolver extracts the token successfully but introspection determines it is inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

This is an example per Bearer error semantics, not a claim that Spring always emits the exact same header in every configuration.

### 11.3. Malformed/ambiguous request

[RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750#section-3.1) defines the error code **invalid_request** for requests missing a required parameter, containing duplicate parameters, or using multiple token transmission methods. **HTTP 400** is typically recommended for invalid_request, though the exact result also depends on the parser/filter/entry point.

### 11.4. Valid token but insufficient scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
~~~

Some endpoints may include the required scope in the challenge per RFC and policy. Do not include raw tokens or sensitive internal metadata in error_description.

### 11.5. Authorization Server timeout

AS disconnection does not prove the token is inactive. The Resource Server must **fail closed** when there is no valid cached verification. HTTP status 503 is an application choice for unavailable validation, **not a guaranteed default status of every Spring Security version**; error handling and integration tests must be configured.

### 11.6. Do not echo credentials on error

Wrong:

~~~json
{
  "error": "invalid_token",
  "presented_token": "<RAW_OPAQUE_TOKEN>"
}
~~~

HTTP responses can be recorded by the Client, Browser, or APM. Only return an error code, a safe description, and a request correlation ID.

## 12. The WWW-Authenticate header: the response direction

**Authorization** is the header the **Client sends to the RS**. **WWW-Authenticate** is the header the **RS sends back to the Client** to describe an authentication challenge.

~~~text
Request:
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Response:
  WWW-Authenticate: Bearer error="invalid_token"
~~~

Do not confuse the two directions.

### 12.1. Purpose of the challenge

The Client can rely on **invalid_token** to know it should try obtaining a new access token via the appropriate OAuth flow. If the error is **insufficient_scope**, refreshing the same grant may not automatically create additional permissions; the Client needs authorization with the proper scope/consent.

### 12.2. Avoid disclosing verification details

A message such as:

~~~text
WWW-Authenticate: Bearer error="invalid_token"
~~~

is generally safer than exposing token contents, internal AS keys, Client secrets, tenant IDs, or the raw introspection JSON response.

### 12.3. Do not confuse 401 with 403

- **401:** authentication is missing or the token is invalid per the profile.
- **403:** a valid identity is present but lacks permission for the operation.
- **503/infrastructure:** unable to verify due to AS outage, per enforcement policy.

The same request can have multiple reasons; you must pinpoint where it failed to avoid returning 403 for an unverified token or 401 due to an AS system error.

## 13. Why should tokens not be read from URLs or form bodies?

[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) describes passing a Bearer token via the **Authorization header** (preferred approach), form-encoded body under restricted conditions, and URI query parameter (not recommended).

### 13.1. Tokens in queries easily leak

~~~http
GET /orders/123?access_token=<OPAQUE_ACCESS_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

Risks:

- Reverse proxy, CDN, and WAF access logs automatically record the full URL.
- Browser history, bookmarks, and shared links.
- Distributed tracing/APM records **url.full**.
- HTTP caches, analytics, and certain Referrer paths.
- Support screenshots and error reports.

For new REST APIs, **use the Bearer Authorization header over HTTPS**, and do not push access tokens into the query just for convenience.

### 13.2. Tokens in form bodies

~~~http
POST /orders/query HTTP/1.1
Host: api.example.vn
Content-Type: application/x-www-form-urlencoded

access_token=<OPAQUE_ACCESS_TOKEN>&order_id=123
~~~

The body can be recorded by an HTTP debug logger, APM, or support bundle. Form-based token transport is not a general-purpose choice for GET/JSON APIs.

### 13.3. Spring allows configuring two additional transports

~~~java
DefaultBearerTokenResolver resolver =
    new DefaultBearerTokenResolver();

resolver.setAllowUriQueryParameter(false);
resolver.setAllowFormEncodedBodyParameter(false);
~~~

These two options are **not enabled by default** in a standard DefaultBearerTokenResolver. If they must be enabled for legacy compatibility, a risk assessment and deprecation plan are required.

### 13.4. Do not use more than one method in a request

~~~http
POST /orders HTTP/1.1
Authorization: Bearer tokenA
Content-Type: application/x-www-form-urlencoded

access_token=tokenB
~~~

Per RFC 6750, Clients **must not use more than one method to transmit an access token at the same time**. If two layers read different values, credential confusion can occur. Reject ambiguous requests.

### 13.5. Do not invent a new transport via JSON

Do not let Clients submit:

~~~json
{"access_token": "<OPAQUE_ACCESS_TOKEN>", "order_id": "123"}
~~~

and write a custom parser that ignores Authorization. Doing so increases the places holding secrets, complicates proxy coordination, and increases the risk of body logging. Only change the transport when there is a verified profile and dedicated protections.

## 14. When is a custom BearerTokenResolver needed?

**BearerTokenResolver** is an extension point for extracting a token from an HttpServletRequest. It is not the place to perform introspection, map permissions, or create a principal.

Cases to consider customization:

- Rejecting **duplicate Authorization headers** at the Servlet boundary.
- Having an internal header transport guaranteed by an authenticated Gateway.
- Migrating a legacy transport style within a narrow scope.
- Adding safe pre-parser validation per the API contract.

Principles:

1. Do not pull raw tokens from arbitrary Client sources.
2. Do not grant an authenticated principal.
3. Do not alter the token value with unusual lowercasing/decoding/trimming.
4. Do not log raw Authorization.
5. Do not accept two different tokens from two channels.
6. Let **OpaqueTokenIntrospector** perform the actual verification.
7. Have integration tests behind the proxy and container.

### 14.1. Example: duplicate-header-rejecting decorator

~~~java
import java.util.Collections;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenErrors;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class DuplicateRejectingBearerTokenResolver
        implements BearerTokenResolver {

    private final DefaultBearerTokenResolver delegate =
            new DefaultBearerTokenResolver();

    @Override
    public String resolve(HttpServletRequest request) {
        List<String> values = Collections.list(
            request.getHeaders(HttpHeaders.AUTHORIZATION)
        );

        if (values.size() > 1) {
            throw new OAuth2AuthenticationException(
                BearerTokenErrors.invalidRequest(
                    "Multiple Authorization headers are not allowed"
                )
            );
        }

        return delegate.resolve(request);
    }
}
~~~

**This example uses compatible Jakarta Servlet/Spring Security versions.** It only sees the values retained by the Servlet container. If a proxy merges multiple fields into one or has already stripped fields, Java cannot reliably recover the original request. **Ingress/Gateway must check for duplication** when that is a security boundary.

### 14.2. Using the resolver in SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    BearerTokenResolver resolver =
        new DuplicateRejectingBearerTokenResolver();

    http
        .authorizeHttpRequests(authz -> authz
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
~~~

This snippet is **an alternative** to the chain in section 7; do not register two security chains with the same matcher without understanding the order of application.

### 14.3. Combined Authorization fields

~~~http
Authorization: Bearer tokenA, Bearer tokenB
~~~

Do not split and use tokenA or tokenB on your own. The default parser may reject this syntax, but you must test the entire request path because proxies may handle it differently.

### 14.4. Do not use a resolver for privilege escalation

Anti-pattern:

~~~java
// SAI VỀ TRÁCH NHIỆM:
if ("admin".equals(request.getParameter("role"))) {
    SecurityContextHolder.getContext().setAuthentication(
        createAdminAuthentication()
    );
}
~~~

The resolver is only responsible for returning the credential for the authentication step to verify. Without a verified token, identity/permissions must not be established.

## 15. Gateway, CDN, reverse proxy and Authorization forwarding

A real-world deployment:

~~~mermaid
flowchart LR
    C["OAuth Client"] --> W["CDN / WAF"]
    W --> G["API Gateway"]
    G --> L["Load Balancer"]
    L --> R["Spring Resource Server"]
    R --> A["Authorization Server"]
~~~

Intermediaries can forward, strip, rewrite, duplicate, merge, or log Authorization.

### 15.1. Forwarding the token with its exact value

When the **RS** is responsible for introspection, the Gateway must forward the header with protection:

~~~text
Client -> Gateway:
  Authorization: Bearer AbC123xyz

Gateway -> RS:
  Authorization: Bearer AbC123xyz
~~~

If the Gateway strips Authorization, the RS sees **no Bearer credential**, even though the Client sent it properly.

### 15.2. TLS termination does not protect raw logs after decryption

TLS protects each connection. At the TLS termination point, the Gateway can read the header. If continuing to the RS over an internal network, TLS/mTLS and network policy must be considered. Do not enable verbose header logging at the Gateway.

### 15.3. Gateway authenticating on behalf of the RS is a different model

~~~text
Client -> Gateway introspects token
       -> Gateway gửi trusted actor context
       -> Backend áp trusted authorization
~~~

To use this design, ensure:

- There is no public path calling the backend bypassing the Gateway.
- The identity context has integrity/authentication.
- The Gateway strips/overwrites Client-supplied headers.
- Audience, expiration, scopes, and revocation policies are clear.
- The backend does not blindly trust X-Role/X-User-Id.
- Domain/tenant permissions are still checked.

**Do not enable a custom resolver that reads X-Forwarded-User from the Client** as a replacement for introspection.

### 15.4. Special header replacement

If infrastructure forces renaming the header, ensure that name cannot be injected by the Client, the Gateway is authenticated, and there are tests for spoofing/direct-backend access. **setBearerTokenHeaderName** does not automatically provide trust boundary guarantees.

### 15.5. Proxies must not record raw tokens

Access logs should only contain:

~~~text
method=GET route=/orders/{id} status=200
request_id=req-442a duration_ms=24
~~~

Do not log Authorization, token prefixes, introspection form bodies, or the RS's credentials for calling the AS.

## 16. Ambiguous HTTP parsing: multiple layers processing differently

### 16.1. Duplicate Authorization

If a Client sends:

~~~http
Authorization: Bearer tokenA
Authorization: Bearer tokenB
~~~

an intermediary might pick the first token, the last token, or merge the lines; the backend might see a different value. This is an **authentication interpretation mismatch** risk.

Do not claim Spring detects all duplicates by default: some Servlet containers return one value via **getHeader()**. At trusted ingress, **reject duplicate/conflicting Authorization headers**.

### 16.2. HTTP/1.1, HTTP/2 and reverse proxies

A request may switch protocols and change header representation. When checking:

- Field names are case-insensitive.
- Single-value fields must not be arbitrarily merged like a list.
- Proxies must consistently reject malformed values.
- Do not let two proxies pick two different tokens.
- Do not pass identity via untrusted forwarded headers.

### 16.3. Header size limits

An oversized Authorization header can cause memory/CPU pressure and flood the introspection endpoint if batches of fake tokens are presented. Set HTTP header size limits at the web server/Gateway, per-client rate limits, and AS timeout/concurrency caps.

Do not log the raw token when a request gets 400/431 for exceeding size limits.

### 16.4. Do not "repair" malformed credentials

For example, do not automatically turn:

~~~text
Bearer tokenA,tokenB
Bearer%20tokenA
Bearer<TAB>tokenA
~~~

into an arbitrarily chosen token. If the Gateway and RS normalize differently, token confusion can occur. Use a standard parser and fail closed.

### 16.5. Forwarded headers are not proof of identity

X-Forwarded-For, X-Forwarded-Proto, Forwarded, or X-Forwarded-Host have routing meaning when a trusted proxy is configured; they **do not replace Authorization** or prove a token was issued by the AS.

## 17. Browser fetch, Authorization and CORS

A Browser SPA can call an API:

~~~javascript
const response = await fetch(
  "https://api.example.vn/orders/123",
  {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  }
);
~~~

This is only an example of sending the header. Safely obtaining and storing accessToken in the browser requires designing OAuth Authorization Code + PKCE and dedicated XSS defenses.

### 17.1. Authorization triggers CORS preflight

For cross-origin requests, the browser may send OPTIONS:

~~~http
OPTIONS /orders/123 HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

The preflight **does not contain the actual request's Bearer token**. If the API forces OPTIONS preflight requests to introspect a token, the browser may report a CORS error before the main request is ever sent.

### 17.2. Sample CorsConfigurationSource for Servlet

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.vn"));
    config.setAllowedMethods(List.of("GET", "POST"));
    config.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "Accept"
    ));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/orders/**", config);
    return source;
}
~~~

In HttpSecurity:

~~~java
http
    .cors(Customizer.withDefaults())
    .authorizeHttpRequests(authz -> authz
        .anyRequest().authenticated()
    )
    .oauth2ResourceServer(oauth2 -> oauth2
        .opaqueToken(Customizer.withDefaults())
    );
~~~

Spring Security needs **CORS processing before authentication** with an appropriate source configuration. Do not require a Bearer token for browser preflight. The example configuration must be adjusted for the application's endpoints, methods, response headers, and credentials policy.

### 17.3. CORS is not authorization

Allowing a valid origin does not prove user identity and does not grant OAuth scopes. The actual request must still present a token and pass introspection/audience/ownership checks.

### 17.4. CORS and cookies

If the application uses session cookies, **allowCredentials**, SameSite, and CSRF protection must be considered. Do not configure wildcard allowed origins for credentialed browser requests without a security assessment.

## 18. Servlet and WebFlux: different token extraction APIs

**BearerTokenAuthenticationFilter** and **DefaultBearerTokenResolver** belong to the Servlet stack.

| Topic | Spring MVC/Servlet | Spring WebFlux/Reactive |
|---|---|---|
| Request | HttpServletRequest | ServerWebExchange |
| Token extraction | BearerTokenResolver | Reactive ServerAuthenticationConverter |
| Common converter | DefaultBearerTokenResolver | ServerBearerTokenAuthenticationConverter |
| Security DSL | HttpSecurity | ServerHttpSecurity |
| Security chain | SecurityFilterChain | SecurityWebFilterChain |
| Opaque validation | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Security context | SecurityContextHolder | Reactor Context |
| Test | MockMvc | WebTestClient |

### 18.1. Reactive converter

~~~java
org.springframework.security.oauth2.server.resource.web.server.authentication.ServerBearerTokenAuthenticationConverter
~~~

It performs token parsing in the **ServerWebExchange** context and does not implement the Servlet BearerTokenResolver interface.

### 18.2. Illustrative WebFlux configuration

~~~java
@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(authz -> authz
            .anyExchange().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        )
        .build();
}
~~~

A suitable **ReactiveOpaqueTokenIntrospector** must be present. Do not call a blocking introspector arbitrarily on the Reactor event loop.

### 18.3. SecurityContext propagation

Reactive chains use Reactor Context; do not assume ThreadLocal SecurityContextHolder propagates across all schedulers. Read the principal using reactive authentication APIs or @AuthenticationPrincipal with the proper setup.

## 19. After header parsing comes opaque introspection

A request whose token has been extracted:

~~~text
BearerTokenResolver.resolve(request) -> rawAccessToken
~~~

does not yet confirm the token is valid. The Resource Server continues with OpaqueTokenIntrospector.

### 19.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Two different credentials:**

- The raw token presented by the Client for the RS to verify.
- The credential used by the RS to authenticate with the AS introspection endpoint.

The AS must authenticate and authorize the caller, and must not disclose token metadata outside the RS's scope.

### 19.2. AS response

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

RFC 7662 requires active, while exp/aud/scope may be optional. The RS must have an additional contract if policy requires certain metadata.

### 19.3. Principal after validation

A trusted OpaqueTokenIntrospector verifies the token and returns an **OAuth2AuthenticatedPrincipal**. Spring can create a **BearerTokenAuthentication**, in which authorities include **SCOPE_orders:read**.

### 19.4. Do not invert the order

Wrong:

~~~text
Read Authorization
  -> Tạo authenticated principal / admin role
  -> Kiểm tra token sau (hoặc bỏ luôn)
~~~

Right:

~~~text
Read Authorization
  -> Introspect / verify
  -> Kiểm required audience/expiry/class
  -> Tạo trusted principal
  -> Scope + domain authorization
~~~

## 20. Scope, audience, expiration and object-level authorization

### 20.1. Scope

A token with **orders:read** does not automatically grant **orders:write**. GET/POST HTTP routes require the corresponding scope. With Spring:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

Method security must be enabled or an equivalent HTTP authorization rule used.

### 20.2. Audience

A token intended for payments-api must not be accepted at orders-api even if the AS may return active=true. Audience enforcement must take place per the AS–RS contract or at a trusted validation/policy layer.

### 20.3. Expiration and revocation

- **exp**: token expiration.
- **revoke**: AS invalidates the token before exp.
- **introspection cache**: may retain active=true short-term, creating revocation lag.

This state cannot be inferred solely from the HTTP header.

### 20.4. Tenant and resource ownership

A token with the right scope and audience cannot automatically view every object. Required:

~~~text
Access token verified
AND audience includes orders-api
AND scope includes orders:read
AND subject/client has access to orderId
AND tenant/ownership policy permits request
~~~

### 20.5. Client tokens do not always represent a user

With the client_credentials grant, the principal may be a workload/Client. Do not assume principal.getName() is a user ID unless the AS profile states so.

## 21. DPoP and mTLS: must not downgrade to Bearer

### 21.1. DPoP uses a separate scheme

~~~http
GET /orders/123 HTTP/1.1
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF>
~~~

**DefaultBearerTokenResolver is meant for the Bearer scheme by default** and does not automatically turn into a DPoP proof validator.

If a token has **cnf.jkt** returned by the AS, the RS must check:

1. DPoP proof JWT signature/JWK/algorithm.
2. Public key thumbprint matching cnf.jkt.
3. Method **htm** and URI **htu** matching the request.
4. **ath** binding the proof to the access token.
5. **iat/jti/nonce** and replay checks.
6. Token active, exp, audience, scope.
7. Domain authorization.

Do not just change the **DPoP** scheme to **Bearer** and ignore key binding.

### 21.2. mTLS-bound tokens

If a token contains **cnf.x5t#S256**, the RS must verify the Client certificate on a trusted connection and compare the thumbprint. The Bearer header alone does not prove the Client possesses the corresponding private key.

### 21.3. DPoP proofs through a proxy

The htu value depends on the URI the Client actually called. When a Gateway rewrites host/scheme/path, the verifier needs trusted external URI reconstruction; do not trust raw X-Forwarded-* set by the Client.

### 21.4. Key compromise

DPoP/mTLS reduces the value of a token leaked on its own, but does not protect when an attacker has both the token and the private key. Key rotation/token revocation per incident policy is required.

## 22. Logging and telemetry: do not print Authorization

### 22.1. Anti-pattern

~~~java
String rawAuth = request.getHeader("Authorization");
logger.info("Incoming authorization={}", rawAuth);
~~~

Or:

~~~java
logger.warn("Invalid token {}", rawToken);
~~~

This can leak credentials via SIEM/APM/error logs/support exports.

### 22.2. Safe structured event

~~~json
{
  "event": "bearer_authentication_attempt",
  "request_id": "req-d15b",
  "service": "orders-api",
  "route_template": "/orders/{id}",
  "token_transport": "authorization_header",
  "auth_result": "invalid_token",
  "http_status": 401,
  "duration_ms": 17
}
~~~

No raw token, token prefix, cookies, or full headers.

### 22.3. Log only enough information for diagnosis

- Request ID/trace ID independent of the token.
- HTTP method and route template.
- Result category: absent, malformed, invalid, insufficient_scope, AS_unavailable.
- Introspection latency.
- Cache hit/miss.
- Policy version, safe resource identity.

### 22.4. Sinks that must be controlled

- Proxy/WAF access logs.
- Spring DEBUG/TRACE and HTTP client wire logs.
- APM spans and exception reporters.
- Tracing baggage.
- CI test outputs.
- Browser HAR and support attachments.
- Crash dumps/heap snapshots.
- SIEM search query history, alerts, tickets.

**Not seeing a token on a dashboard does not prove raw agent buffers and export APIs are clean.**

### 22.5. Do not log tokens on validation failure

A token invalid at orders-api due to the wrong audience may still be valid at payments-api. Exposing a raw token via 401 logs is still an incident.

### 22.6. Do not use a token as a correlation ID

Do not use a token/prefix as trace_id, metric label, or raw Redis cache key. If a fingerprint is genuinely needed, use HMAC with a dedicated key, RBAC, and limited retention.

## 23. Threat model for the Authorization reading step

| Threat | Example | Control |
|---|---|---|
| Credential theft | Gateway logs Authorization | Redact at source, TLS, RBAC |
| Token replay | AT is copied and replayed | Aud/scope/exp, revocation, sender constraint |
| Duplicate header ambiguity | Proxy and RS pick different tokens | Reject at trusted ingress |
| Parser normalization mismatch | Proxy fixes whitespace on its own | End-to-end canonicalization tests |
| Token class confusion | Refresh token presented as AT | AS/RS token-type policy |
| Audience confusion | payments-api AT sent to orders-api | Enforce audience |
| Header spoofing | Client sends X-Role | Strip/overwrite and authenticated Gateway |
| AS unavailable | Introspection timeout | Bounded verified cache, fail closed |
| DoS | Flood of very long fake tokens | Header limit, rate limit, AS capacity |
| CORS preflight broken | OPTIONS without token blocked | CORS before authentication |
| DPoP bypass | DPoP token treated as Bearer | Proof validation, reject downgrade |
| Filter chain bypass | Route matches unprotected chain | Review SecurityFilterChain matchers |
| Excessive transport | Token in query/body | Disable alternatives |
| Secret disclosure | Error echoes token | Safe error categories |

### 23.1. Attack tree

~~~mermaid
flowchart TD
    A["Abuse Bearer authentication path"] --> B["Steal credential"]
    A --> C["Confuse parsing boundaries"]
    A --> D["Bypass verification"]
    A --> E["Exploit authorized-but-overbroad token"]
    B --> B1["Logs / HAR / APM"]
    B --> B2["Network / leaked token"]
    C --> C1["Duplicate Authorization"]
    C --> C2["Conflicting token transports"]
    C --> C3["Forwarded header spoofing"]
    D --> D1["Fake principal from resolver"]
    D --> D2["AS outage fail-open"]
    E --> E1["Wrong audience accepted"]
    E --> E2["Missing scope or owner checks"]
    E --> E3["Stale cache after revoke"]
~~~

### 23.2. Defense in depth

- Validate HTTP transport at ingress.
- Use version-appropriate Spring parsers/filters.
- AS introspection over TLS or JWT decoder per contract.
- Enforce token class/audience/expiration.
- Scope + object-level authorization.
- Protect logs/dumps/error messages.
- DPoP/mTLS proof validation if the token is sender-constrained.
- Integration tests on the real request path.

## 24. Case study: 401 because Gateway dropped the Authorization header

### 24.1. Architecture

~~~text
Browser SPA:
  GET https://api.example.vn/orders/123
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Gateway:
  /orders/** -> orders-api

Spring Resource Server:
  BearerTokenAuthenticationFilter
  DefaultBearerTokenResolver
  OpaqueTokenIntrospector
~~~

### 24.2. Symptoms

The Client sees:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
~~~

AS introspection metrics show no new requests.

### 24.3. Checking each boundary

1. Browser network/request capture confirms the Client sent the header (without sharing the raw token).
2. Did CORS preflight pass properly?
3. Did the Gateway strip/overwrite Authorization?
4. Did TLS termination and upstream proxy preserve the value?
5. Did the Spring resolver see null, a token, or a parsing exception?
6. Which SecurityFilterChain handled the route?
7. Was there an introspection request to the AS?
8. Was the 401 due to no credentials or invalid credentials?

### 24.4. Assumed result

~~~text
Client: Authorization Bearer <TOKEN>
Gateway: drops Authorization
RS: getHeader("Authorization") == null
DefaultBearerTokenResolver.resolve(...) == null
Route requires authentication -> 401
~~~

This is a **missing credential at the RS**; it does not prove the token is expired or that the AS returned active=false.

### 24.5. Proper fix

- Gateway forwards Authorization over a trusted channel.
- Do not log the header in the Gateway/RS.
- Run integration tests through the real/staging Gateway.
- Check for direct-backend bypass.
- If using delegated authentication at the Gateway, a separate trusted actor context must be designed.

### 24.6. Wrong fix to avoid

Do not enable token query parameters just to bypass Gateway stripping. It creates additional browser/proxy/URL log risks. Fix the forwarding policy at the proper boundary.

## 25. Unit testing DefaultBearerTokenResolver

Unit tests help verify Bearer syntax and **token / null / error** behavior without calling the AS.

JUnit 5 example with **MockHttpServletRequest**:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

import static org.junit.jupiter.api.Assertions.*;

class BearerTokenResolverTest {

    private final DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    @Test
    void extractsBearerTokenFromAuthorization() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");
        request.addHeader(
            HttpHeaders.AUTHORIZATION,
            "Bearer ExampleOpaqueTokenABC_123"
        );

        assertEquals(
            "ExampleOpaqueTokenABC_123",
            resolver.resolve(request)
        );
    }

    @Test
    void returnsNullWhenAuthorizationIsMissing() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");

        assertNull(resolver.resolve(request));
    }

    @Test
    void doesNotTreatBasicAsBearer() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");
        request.addHeader(
            HttpHeaders.AUTHORIZATION,
            "Basic dXNlcjpwYXNzd29yZA=="
        );

        assertNull(resolver.resolve(request));
    }

    @Test
    void rejectsBearerWithoutToken() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer");

        assertThrows(
            OAuth2AuthenticationException.class,
            () -> resolver.resolve(request)
        );
    }
}
~~~

**Version note:** Parser behavior tests need to run on the exact dependency version; exception/error codes for specific malformed syntax may differ when the library changes. Do not generalize one case to all whitespace or all proxies.

### 25.1. Testing header scheme casing

~~~java
@Test
void bearerSchemeIsCaseInsensitive() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders/123");

    request.addHeader(
        HttpHeaders.AUTHORIZATION,
        "bEaReR AbCdEf123"
    );

    assertEquals("AbCdEf123", resolver.resolve(request));
}
~~~

The token still remains **AbCdEf123**, not lowercased to abcdef123.

### 25.2. Testing query transport disabled by default

~~~java
@Test
void queryTokenIsIgnoredByDefault() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders/123");
    request.setParameter("access_token", "queryToken123");

    assertNull(resolver.resolve(request));
}
~~~

Do not put real raw tokens in production URLs for testing; use dummy data with no OAuth permissions.

### 25.3. Testing form body transport disabled by default

~~~java
@Test
void formTokenIsIgnoredByDefault() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("POST", "/orders/query");
    request.setContentType("application/x-www-form-urlencoded");
    request.setParameter("access_token", "formToken123");

    assertNull(resolver.resolve(request));
}
~~~

This only checks the resolver's default; with real Servlet requests, form parsing also depends on filters/containers and content type.

### 25.4. Testing custom resolver rejecting duplicate headers

~~~java
@Test
void rejectsDuplicatedAuthorizationHeaders() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders/123");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer first123");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer second456");

    BearerTokenResolver resolver =
        new DuplicateRejectingBearerTokenResolver();

    assertThrows(
        OAuth2AuthenticationException.class,
        () -> resolver.resolve(request)
    );
}
~~~

This is a Servlet-level test; **it does not replace testing through the Gateway** because a proxy may transform duplicate fields before they reach MockHttpServletRequest.

### 25.5. Testing that the value is not modified

~~~text
Input:  Authorization: Bearer AbCd123
Output: AbCd123

Không được:
  abcd123
  AbCd
  URL-encoded hoặc Base64-decoded theo suy đoán
~~~

If the Client sends an altered value, the token may not match the lookup at the AS even though the user thinks the credentials are correct.

## 26. MockMvc: test helpers differ from testing real Authorization headers

Spring Security Test has the helper:

~~~java
SecurityMockMvcRequestPostProcessors.opaqueToken()
~~~

This helper is convenient for testing controllers, principals, and authorities, **but it may directly set up a test Authentication/SecurityContext**, bypassing the real **DefaultBearerTokenResolver → OpaqueTokenIntrospector** path.

### 26.1. Test helper does not check the parser

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken()
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )
    ))
    .andExpect(status().isOk());
~~~

This test verifies route policy when a test principal is already present. It **does not prove** that a real HTTP Authorization header is read and introspected.

### 26.2. Testing the header-reading path properly

To prove the filter sees the header, send the request:

~~~java
mvc.perform(get("/test/me")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer TEST_ONLY_OPAQUE_TOKEN"))
    .andExpect(status().isOk());
~~~

A **real SecurityFilterChain** must be configured in the test along with a **test-only OpaqueTokenIntrospector** that returns a verified-like principal for that exact synthetic token.

### 26.3. Example test with a mocked introspector in the test context

The example below is for projects supporting **@MockitoBean** from newer Spring Test. Older Spring Boot lines may use a different annotation/override method. The test assumes a **GET /test/me** endpoint exists that returns 200 if authenticated and a properly configured SecurityFilterChain.

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class BearerHeaderIntegrationTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void filterPassesExactBearerValueToIntrospector() throws Exception {
        given(introspector.introspect("TEST_ONLY_OPAQUE_TOKEN"))
            .willReturn(new DefaultOAuth2AuthenticatedPrincipal(
                "test-actor",
                Map.of("sub", "test-actor"),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
            ));

        mvc.perform(get("/test/me")
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer TEST_ONLY_OPAQUE_TOKEN"
                ))
            .andExpect(status().isOk());

        verify(introspector).introspect("TEST_ONLY_OPAQUE_TOKEN");
    }
}
~~~

**Important:** This is a filter + parser integration test with a **mocked Introspector**. It does not verify HTTP introspection to the AS or actually issued tokens. Real AS/HTTP stub tests belong in the next layer.

### 26.4. Testing missing header

~~~java
@Test
void protectedRouteWithoutBearerIsUnauthorized() throws Exception {
    mvc.perform(get("/test/me"))
        .andExpect(status().isUnauthorized());
}
~~~

If the route is configured as permitAll, this expectation cannot be used. Tests must tie into the real security policy.

### 26.5. Testing Basic in a Bearer-only API

~~~java
@Test
void bearerOnlyApiDoesNotAcceptBasic() throws Exception {
    mvc.perform(get("/test/me")
            .header(HttpHeaders.AUTHORIZATION, "Basic dGVzdDp0ZXN0"))
        .andExpect(status().isUnauthorized());
}
~~~

The test is valid when **HTTP Basic or another auth mechanism is not enabled** for the route. If both Basic and Bearer are configured, expectations must differ per policy.

### 26.6. Testing invalid token from introspector

~~~java
@Test
void invalidOpaqueTokenIsRejected() throws Exception {
    given(introspector.introspect("INVALID_TEST_TOKEN"))
        .willThrow(new BadOpaqueTokenException("inactive"));

    mvc.perform(get("/test/me")
            .header(
                HttpHeaders.AUTHORIZATION,
                "Bearer INVALID_TEST_TOKEN"
            ))
        .andExpect(status().isUnauthorized());
}
~~~

Add the BadOpaqueTokenException import and apply only in the test context. Do not return raw tokens or full AS details in error responses.

## 27. Testing HTTP introspection with an AS stub

Testing header extraction only confirms the parser works. You still need to test that Spring Resource Server actually **sends the right token to the AS**.

### 27.1. An AS stub response with active=true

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

The exp timestamp in the example is **fixed and illustrative only**. When writing long-lived tests, generate exp from a test Clock to prevent the value from becoming in the past.

### 27.2. The active=false case

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The test path should verify:

- BearerTokenResolver extracts the token.
- Introspector sends a request with the token.
- AS returns active=false.
- No trusted principal is created.
- The protected route is denied.
- No raw token is logged.

### 27.3. Different AS errors

| AS/HTTP result | Meaning | Expectation |
|---|---|---|
| 200 active=true | Token active at AS | Continue checking audience/exp/scope |
| 200 active=false | Token inactive/not disclosed by AS | Does not authenticate |
| 401/403 from AS introspection | RS caller wrong or lacks permission | Do not accept token, alert on configuration |
| 500/timeout | AS/unavailable | Fail closed, classify as infrastructure |
| TLS certificate invalid | Untrusted endpoint | Stop introspection |
| Malformed JSON | Cannot parse/verify reliably | Do not create principal |
| Missing active | Response violates contract | Reject |
| Missing scope/aud/exp | Depends on AS–RS contract; reject if required | Fail closed per policy |

### 27.4. Do not make the stub AS always return active=true

If the mock AS always returns success for every token, tests do not check wrong audience, revocation, or unknown tokens. Both positive and negative fixtures should exist for each policy.

### 27.5. Proxy integration tests are equally important

Tests must run through the Gateway/ingress when verifying:

- Proper Authorization forwarding.
- Duplicate header handling.
- HTTP/2 → HTTP/1.1 translation.
- CORS preflight.
- TLS termination/Backend TLS.
- Raw tokens not appearing in logs.

### 27.6. Preventing tests from leaking credentials

Use **TEST_ONLY_...** synthetic tokens or low-privilege staging AS tokens. Do not put production access tokens into fixtures, CI commands, snapshots, or issue trackers.

## 28. Second scenario: syntactically valid token but wrong audience

### 28.1. Request

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_FOR_PAYMENTS_API>
~~~

The resolver returns the token string successfully. AS introspection may return:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:read",
  "exp": 1893489300
}
~~~

### 28.2. What must not be done?

**active=true** must not be treated as the sole condition to allow orders-api access to orders.

### 28.3. Proper handling

- Resource audience validation from the AS caller context or RS policy.
- Reject tokens not belonging to orders-api.
- Do not map payments:read scope to orders:read.
- Do not create a trusted principal for a wrong-resource token per policy.
- Do not log the raw token even when rejected.

### 28.4. Lesson

**The Bearer header parser only knows how the credential is presented**, not which Resource API the credential belongs to. Audience belongs to **token verification/authorization**, not string parsing.

## 29. Third scenario: 401 or 403 when scope is missing?

### 29.1. Valid token

AS:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Client calls:

~~~http
POST /orders HTTP/1.1
Authorization: Bearer <VALID_READ_ONLY_TOKEN>
Content-Type: application/json

{"item_id": "sku-123", "quantity": 1}
~~~

### 29.2. Filter succeeds but authorization fails

- Resolver reads the Bearer token.
- Introspector verifies active=true.
- Principal has authority **SCOPE_orders:read**.
- Route/method policy requires **SCOPE_orders:write**.
- Returns **403** or an error corresponding to insufficient_scope in the Bearer profile.

Do not call this "unable to read Authorization header" or "token expired".

### 29.3. With sufficient scope, ownership must still be checked

A Client with orders:write may only be allowed to modify orders belonging to themselves/their tenant. Domain policy checks object authorization independently.

### 29.4. Error descriptions should be minimal

Do not echo the raw token, RS introspection credential, full claims, or internal tenant data. Only return an appropriate error code and request ID.

## 30. Layer-by-layer troubleshooting

A debugging triage table:

| Symptom | Likelihood | Safe verification step |
|---|---|---|
| Browser reports CORS error | Preflight not allowed | OPTIONS, Origin, allowed headers/methods |
| 401, no introspection call | Header lost/not resolved | Gateway forwarding, filter chain |
| 401, AS returns active=false | Token invalid/revoked | Issuer, exp, token class; do not log raw token |
| 401, malformed header | Incorrect Bearer syntax | Parser/casing/whitespace, error code |
| 401, Client sends Basic | API only accepts Bearer | Client authentication scheme |
| 401, token via query | Query disabled | Client uses Authorization header |
| 401, token via form body | Form token disabled | Client uses Authorization header |
| 403, token active | Missing scope or domain rule | Authorities, ownership/tenant |
| 500/503, AS timeout | Dependency unavailable | AS availability, timeout, circuit breaker |
| Authentication differs between Gateway and RS | Header/identity mismatch | Canonicalization, duplicated header policy |
| DPoP token rejected | Wrong scheme/proof/key binding | RFC 9449 validation, htu/htm/ath |
| mTLS token rejected | Certificate mismatch | TLS client certificate/cnf checks |
| Still temporarily accepted after revocation | Stale positive introspection cache | TTL, invalidation, budget |
| Login succeeds but API fails | Client token acquisition differs from RS authz | Scope/audience/token_type |
| Controller does not see principal | Filter chain/context mismatch | SecurityContext, MVC/WebFlux injection |

### 30.1. Safe logging fields

~~~text
request_id
trace_id
service_id
method
route_template
status_code
token_transport_present (boolean)
authentication_outcome
error_category
introspection_latency_ms
cache_hit
policy_version
~~~

Do not log raw headers, token prefix/suffix, complete request body, or full Authentication objects.

### 30.2. Error classification model

~~~mermaid
flowchart TD
    A["HTTP request đến RS"] --> B{"Có Bearer header?"}
    B -->|"Không"| C["Không có Bearer principal"]
    C --> D{"Route yêu cầu auth?"}
    D -->|"Không"| E["Public request"]
    D -->|"Có"| F["401 challenge"]
    B -->|"Có"| G{"Parser hợp lệ?"}
    G -->|"Không"| H["Authentication error"]
    G -->|"Có"| I["AS introspection / verified cache"]
    I --> J{"Đã xác minh token?"}
    J -->|"Không: invalid"| K["401 invalid_token"]
    J -->|"Không: AS outage"| L["Fail closed / infrastructure response"]
    J -->|"Có"| M{"Aud, scope, domain checks?"}
    M -->|"Không"| N["Reject / 403 theo nguyên nhân"]
    M -->|"Có"| O["Allow operation"]
~~~

Simplified diagram: wrong audience may be rejected at the authentication boundary before scope checks; specific status codes require a consistent policy.

### 30.3. A Client error is not necessarily an AS error

If the Header never reaches the RS, the AS has never been queried. Do not spend time looking for "AS token expired" when parsing/forwarding has not succeeded. Use layered metrics to pinpoint it.

## 31. Test matrix for protecting the Bearer Authorization header

| Scenario | Expected result |
|---|---|
| Syntactically valid Authorization: Bearer token | Resolver extracts exact token value |
| Lowercase field name authorization | Parser still accepts |
| All-uppercase BEARER scheme | Recognizes scheme per HTTP semantics |
| Mixed-case token value | Does not change case |
| Missing Authorization | Resolver returns null |
| Bearer only without token | Parsing error |
| Authorization: Basic | Not treated as Bearer |
| Authorization: Digest | Not treated as Bearer |
| Authorization: DPoP | Not automatically treated as Bearer |
| Authorization token with -._~+/= characters | Parser handles per supported grammar |
| Header token containing internal whitespace | Reject malformed |
| Header token with CR/LF | HTTP parser rejects or security boundary denies |
| Duplicate header with two values | Reject at trusted boundary |
| Proxy merges two Authorization fields | Reject combined malformed value |
| Gateway takes last token, RS takes first | Test catches normalization mismatch |
| Overly long header | Edge/server rejects with limit |
| Token in URL query, no header | Not accepted by default |
| Token in form body, no header | Not accepted by default |
| Both header and query contain token | Reject/do not accept second channel per policy |
| Client puts token in JSON body | Do not automatically extract to authenticate |
| Opaque token with dots | Do not automatically treat as JWT |
| JWT token in Bearer header | Verification path per RS configuration |
| Refresh token presented as AT | AS/RS rejects token class |
| ID token presented as AT | AS/RS rejects profile |
| AS returns active=false | Do not create principal |
| AS HTTP 401 due to wrong RS credential | Do not fail open |
| AS HTTP 500 or timeout | Do not self-authenticate token |
| AS TLS invalid | Do not trust response |
| Token active but wrong aud | Reject |
| Token right aud but missing scope | Deny protected operation |
| Token right scope but wrong tenant | Deny object access |
| Token just revoked but cache stale | Stale window within budget |
| Cache key uses raw token | Security review must reject |
| DPoP token missing proof | Do not downgrade to Bearer |
| DPoP proof jti replay | Reject per RFC 9449 |
| mTLS token wrong Client certificate | Reject |
| CORS OPTIONS without Authorization | Preflight handled per CORS policy |
| Actual CORS request sends Authorization | Passes through Bearer filter |
| Gateway strips Authorization | 401 missing Bearer and config alert |
| Gateway spoofed X-User-Id | Do not create trusted principal |
| WebFlux uses Servlet resolver | Test/config review detects |
| MockMvc opaqueToken helper | Tests authz, not considered a parser test |
| MockMvc raw Authorization header | Resolver + mocked Introspector invoked |
| AS integration active=false | 401 and no principal |
| Debug HTTP 401 | Do not record raw token |
| Proxy access logs | Do not record Authorization |
| Error reporter captures request | Do not record credential |
| Browser HAR support export | Sanitize before sharing |
| Overlapping SecurityFilterChain matchers | Do not bypass protected chain |
| Token-bearing request rate flood | Rate/concurrency/AS budget limited |

### 31.1. End-to-end testing should have multiple levels

~~~text
Unit:
  DefaultBearerTokenResolver
  Strict custom resolver
  Malformed/duplicate headers

Spring integration:
  MockMvc + real SecurityFilterChain + raw header
  Mock introspector that verifies exact passed token

AS integration:
  Test AS/stub HTTP introspection
  Invalid, expired, revoked, wrong audience
  AS outage, RS credential invalid

Infrastructure:
  Gateway, load balancer, CORS
  HTTP/2 -> HTTP/1.1, duplicate header policy
  Log redaction and resource limits
~~~

### 31.2. Do not use production secrets as fixtures

Use test-only strings and low-privilege AS staging tokens. Do not put real access tokens into CI logs, screenshots, fixtures, HTTP traffic captures, or test reports.

## 32. Pre-deployment checklist

- [ ] Understand that Authorization is a request header and WWW-Authenticate is a response header.
- [ ] Use the Bearer scheme with a syntactically valid access token.
- [ ] Token value preserves case and encoding.
- [ ] Do not "repair" malformed Authorization headers.
- [ ] Spring Security uses BearerTokenAuthenticationFilter and a standard resolver.
- [ ] Distinguish resolving a token from verifying a token.
- [ ] Have a trusted OpaqueTokenIntrospector/AS introspection.
- [ ] Clients use the Authorization header over HTTPS, not queries.
- [ ] Form/query token transports are disabled unless there is a justified reason.
- [ ] Do not accept multiple channels carrying access tokens in the same request.
- [ ] Duplicate Authorization headers are handled consistently at ingress.
- [ ] Header size/rate/concurrency limits are configured.
- [ ] Gateway forwards the header with its exact value when the RS performs introspection itself.
- [ ] Backend only accepts a trusted Gateway if using delegated auth.
- [ ] Do not trust X-Role, X-User-Id sent by the Client.
- [ ] CORS preflight OPTIONS are handled without inappropriately requiring a token.
- [ ] CORS allowedOrigins/methods/headers follow policy.
- [ ] Spring Security filter-chain matchers protect the right endpoints.
- [ ] Do not mix MVC Servlet resolvers with WebFlux converters.
- [ ] Do not use refresh/ID tokens as access tokens.
- [ ] AS authenticates and authorizes the introspection caller.
- [ ] Token class, audience, and expiration are checked per the AS–RS contract.
- [ ] Scopes are mapped to authorities and checked per route/action.
- [ ] Tenant/record ownership is checked at the domain layer.
- [ ] active=true cache does not exceed expiration/revocation budget.
- [ ] AS outage does not cause the system to fail open.
- [ ] DPoP/mTLS sender constraints are properly checked.
- [ ] Do not downgrade a DPoP-bound token to Bearer when proof is missing.
- [ ] Do not log raw Authorization, tokens, Client secrets, or DPoP proofs.
- [ ] Error responses do not echo tokens and do not expose internal secrets.
- [ ] Resolver unit tests cover missing, Basic, malformed, and case-insensitive cases.
- [ ] MockMvc tests send raw Authorization through the filter chain.
- [ ] MockMvc opaqueToken() is only used to check controllers/authorities.
- [ ] AS integration tests cover active=false, timeout, revoked, and wrong aud.
- [ ] Test through a real proxy for duplicates, forwarding, and CORS.
- [ ] Check API Javadocs for the exact Spring Security BOM/version.

## 33. Review questions

1. What is the basic syntax of the Authorization header in OAuth Bearer?
2. Are Authorization header names case-sensitive?
3. Is the Bearer authentication scheme case-sensitive?
4. Can the token value be lower-cased for easier comparison?
5. Does the Bearer header tell whether a token is opaque or a JWT?
6. Why does a parser successfully reading a token not prove the token is valid?
7. Which step of the security pipeline does BearerTokenAuthenticationFilter belong to?
8. What does DefaultBearerTokenResolver do?
9. What is the difference between a resolver returning null and throwing an exception?
10. Is a Basic header treated as a Bearer token?
11. Why are duplicate Authorization headers dangerous?
12. Can getHeader be relied upon to detect all duplicate headers?
13. Does DefaultBearerTokenResolver read query access_token by default?
14. Why are query tokens more dangerous than the Authorization header?
15. What should be done when header and body tokens differ?
16. Must a token with dots go through JwtDecoder?
17. Does a refresh token placed in a Bearer header automatically become an access token?
18. What does OpaqueTokenIntrospector do after the resolve step?
19. What two types of credentials are in an introspection request?
20. Is active=true sufficient for every audience?
21. How do scope and domain ownership differ?
22. When the AS times out, may a principal be granted automatically?
23. How does WWW-Authenticate differ from Authorization?
24. How does 401 invalid_token differ from 403 insufficient_scope?
25. Why does a browser OPTIONS preflight not need to carry a Bearer token?
26. Does a CORS allowed origin prove user identity?
27. How can a Gateway cause the RS to read a missing Authorization?
28. If the Gateway performs authentication itself, how must the backend trust boundary be protected?
29. Which converter does WebFlux use instead of DefaultBearerTokenResolver?
30. Can a DPoP token be verified with a Bearer parser alone?
31. Does a MockMvc opaqueToken() test check header parsing?
32. How do you properly test that the resolver and Introspector receive the raw token?
33. Why must Authorization still not be printed in logs on a 401?
34. Why can expired or revoked tokens still affect the RS cache?
35. Which tests need to be run through a real Gateway/proxy?

**Remember:** In Spring Security, **reading the Authorization header** is the job of extracting the Bearer credential via **BearerTokenAuthenticationFilter/BearerTokenResolver**, **not** the step of proving the token is valid. With an **opaque access token**, the RS must proceed to check the token with **OpaqueTokenIntrospector/Authorization Server**, and then evaluate **audience, expiration, revocation, scope, tenant, and ownership**. Use **Authorization: Bearer ... over HTTPS**, preserve the token value, reject ambiguous header representations, do not enable query/form transports when not truly needed, protect Gateway/CORS, and do not log raw tokens. For DPoP/mTLS-bound tokens, dedicated sender-proof validation is required. Test helpers that synthesize principals do not replace tests where the filter reads real HTTP headers.

## Official documentation and standards

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, token transport methods, error codes, and WWW-Authenticate.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP field names, Authorization, and WWW-Authenticate semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, token metadata, and caller authentication.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access token, Client/RS/AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting tokens by Resource Server/audience.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP Authorization scheme and proof binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens and certificates.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Resource Server introspection configuration.
- [Spring Security — BearerTokenAuthenticationFilter Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): Bearer authentication filter.
- [Spring Security — DefaultBearerTokenResolver Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html): resolver and header/query/form configuration.
- [Spring Security — BearerTokenResolver Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenResolver.html): resolve(HttpServletRequest) contract.
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): verifying tokens and returning principals.
- [Spring Security — Testing OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc opaqueToken() and testing authorities.
- [Spring Security — Reactive OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux and ReactiveOpaqueTokenIntrospector.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): keeping credentials out of logs/traces/diagnostics.

**Version note:** DSL syntax, Servlet packages using **jakarta.servlet**, and test annotations such as **@MockitoBean** depend on the Spring Boot/Spring Security/Spring Framework version. Java examples are illustrative for modern Spring; always check the actual Javadoc and BOM before copying into production. Test helpers may bypass the token extraction path, so dedicated tests for raw Authorization + SecurityFilterChain + HTTP introspection are necessary.
