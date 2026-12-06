# Introspection URI

## Learning Objectives

After the **“Introspection URI”** lesson in the **Spring Boot configuration** chapter, you will be able to:

- Explain what an **introspection URI** is, which endpoint of the **Authorization Server (AS)** it points to, and why a **Resource Server (RS)** uses that endpoint when receiving an **opaque access token**.
- Accurately distinguish **introspection URI**, **issuer URI**, **authorization endpoint**, **token endpoint**, **revocation endpoint**, and **JWKS URI**.
- Configure `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` along with the RS's dedicated credentials in Spring Boot, and know when an explicit `SecurityFilterChain` configuration is needed.
- Describe **RFC 7662 Token Introspection**: `POST` request, `token` parameter, caller authentication, `active`, `scope`, `aud`, `exp` responses, and revoked state.
- Protect the URI and AS connection with **HTTPS, TLS verification, trusted configuration, egress restrictions, SSRF/redirect protection**, and avoid sending Bearer tokens to endpoints specified by the Client.
- Distinguish **RS introspection credentials** from **application client secrets used to request tokens**; operate secrets safely in local, staging, and production.
- Check **active, audience, scope, expiry, and object permissions**; understand that a correct introspection URI is only a foundational condition and does not automatically guarantee full authorization.
- Handle **HTTP 401 due to wrong RS caller authentication**, `active:false`, AS timeouts/5xx, caching, and revocation lag without **failing open**.
- Write configurations, AS stub test scenarios, incident matrices, deployment checklists, and operational runbooks.

> **Version scope:** This lesson uses properties configuration and typical DSL of **Spring Boot 3.x / Spring Security 6.x**. Future major versions may change APIs/constructors or auto-configuration behavior; consult the documentation **for the exact version being deployed**. Examples such as `https://auth.example.test` and token/secret values are **simulated**, not real callable endpoints.

## 1. What is an Introspection URI?

An **Introspection URI** is the endpoint address that the RS uses to send an **opaque access token** to the AS or a token verification service trusted by the AS, in order to query the status and metadata needed for an access decision.

Example:

~~~text
https://auth.example.test/oauth2/introspect
~~~

In a Spring Boot application, the commonly used configuration field is:

~~~properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
~~~

This address is **not** a business API URI, not a token string, not a Client redirect URL, and not implicitly an issuer URL. It is the **HTTP target that the RS actively calls according to its security configuration**.

### 1.1. OAuth 2.0 opaque access token context

A Client receives an opaque access token from the AS:

~~~json
{
  "access_token": "<OPAQUE_TOKEN_GIA_LAP>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Then the Client calls the Resource Server:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>
~~~

The RS **should not infer permissions by parsing the opaque token string**. Instead, the RS uses the introspection URI to query token status from the AS per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

### 1.2. Information the RS expects to receive

If the AS considers the token active and the caller is permitted to know metadata:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

If the token is inactive, the AS may return:

~~~json
{"active": false}
~~~

**`active` is a required Boolean field in the response per RFC 7662; other metadata is optional.** Spring Security must receive the response from a **trusted** endpoint, and the application still needs to verify **audience, scope, and data permissions** per the AS–RS contract.

### 1.3. There is no fixed URI path for all Authorization Servers

RFC 7662 defines the **introspection protocol**, and does not require every AS to place the endpoint at `/oauth2/introspect`. Depending on the provider/system, it may be:

~~~text
https://auth.example.test/oauth2/introspect
https://identity.example.test/connect/introspect
https://login.example.test/realms/example/protocol/openid-connect/token/introspect
~~~

These are only **illustrative URL shapes**, not instructions to use a specific vendor. Do not concatenate `issuer-uri + "/introspect"` yourself and assume the path is definitely right. You must obtain the endpoint from AS documentation, trusted metadata, or provider-confirmed configuration.

## 2. Role of the URI in the token authentication path

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant T as AS Token Store
    participant RS as Spring Boot Resource Server
    participant D as Orders Database

    C->>AS: Token request theo grant và Client policy
    AS->>T: Lưu token state, scope, audience, expiry
    AS-->>C: Opaque access token
    C->>RS: GET /api/orders/123 + Authorization Bearer
    RS->>AS: POST introspection URI + token và RS authentication
    AS->>T: Lookup token và revocation status
    T-->>AS: Active, exp, aud, scope theo policy
    AS-->>RS: Introspection response qua HTTPS
    RS->>RS: Kiểm tra active, audience, scope, expiry
    RS->>D: Kiểm tra subject/tenant có quyền đọc order 123
    D-->>RS: Dữ liệu được phép
    RS-->>C: API response
~~~

There are **three separate communication paths**:

1. **Client → AS token endpoint:** The Client requests a new access token.
2. **Client → RS business API:** The Client presents the access token to access resources.
3. **RS → AS introspection URI:** The RS verifies the token, rather than asking the Client itself whether the token is valid.

### 2.1. Trust boundary of introspection

The RS typically sends two types of sensitive data to the AS:

- The **raw access token** that the Client just presented.
- **RS introspection credentials** (e.g., the RS's own client-id/client-secret) if required by the AS.

Therefore, the URI is not just “an ordinary HTTP configuration”. If changed to an attacker's endpoint, the RS risks **leaking both access tokens and introspection credentials**.

**The endpoint must come from a controlled configuration source; do not construct the URI from a Host header, X-Introspection-URL, query parameter, token prefix, or Client input.**

### 2.2. What role does Spring Security perform?

In a Spring Security Servlet application configured for opaque tokens, the conceptual processing path is:

~~~text
HTTP Bearer request
  -> SecurityFilterChain
  -> BearerTokenAuthenticationFilter
  -> AuthenticationManager / OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS introspection URI (HTTP client tin cậy)
  -> OpaqueTokenAuthentication / GrantedAuthorities
  -> authorizeHttpRequests + method/business authorization
~~~

Class names and implementation details depend on the version. What matters is that **the introspection URI only serves token verification with the AS**; route/object rules are still defined inside the Resource Server.

## 3. Distinguishing the introspection URI from other URIs

One of the common configuration errors is filling in the right AS domain name but the **wrong endpoint type**.

| Address | Function | Typical caller | Used as `opaquetoken.introspection-uri`? |
|---|---|---|---|
| **Issuer URI** | Identifies the AS/issuer, e.g., `https://auth.example.test`. | Client/RS per profile. | **Does not replace the introspection endpoint itself.** |
| **Authorization endpoint** | Starting point of a user authorization flow. | Browser/Client. | **No.** |
| **Token endpoint** | Exchanges codes, refresh tokens, or client credentials to issue tokens. | OAuth Client. | **No.** |
| **Introspection endpoint** | Returns token status per RFC 7662. | Authorized RS/introspection caller. | **Yes, this is the right endpoint.** |
| **Revocation endpoint** | Requests token revocation per RFC 7009. | Authorized Client/caller. | **No.** |
| **JWKS URI** | Publishes public keys for verifying JWT/JWS signatures. | JWT verifier. | **No.** |
| **Business API base URL** | Accesses orders, payments, etc. | Client. | **No.** |

### 3.1. Is `issuer-uri` used for JWT the same as the introspection URI?

Example JWT Resource Server configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Opaque token configuration instead uses:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

**The two configuration branches serve two different verification strategies.** Do not move `jwt.issuer-uri` into `opaquetoken.introspection-uri` and expect Spring to discover the endpoint from the issuer automatically. Nor should you put the **JWKS URI** into the introspection configuration.

### 3.2. RFC 8414 and AS metadata discovery

In environments supporting [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414), the AS metadata document may provide:

~~~json
{
  "issuer": "https://auth.example.test",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "introspection_endpoint": "https://auth.example.test/oauth2/introspect",
  "introspection_endpoint_auth_methods_supported": [
    "client_secret_basic"
  ]
}
~~~

This is **illustrative metadata**. Not every AS publishes this field; fields in metadata are conditional/optional per the standard. Even when metadata is present, the RS must still:

1. Trust an approved **issuer and metadata source**.
2. Check HTTPS/TLS and issuer consistency per profile.
3. Confirm the endpoint and appropriate caller authentication method.
4. Never let Client requests arbitrarily specify metadata URLs.
5. Put the final URI into governed, audited, and tested configuration/registries.

**Spring Boot opaque-token configuration should not be assumed to automatically discover the introspection URI from the issuer**. If dynamic discovery is needed, that is a separate design that must be vetted for SSRF, metadata caching, trust, and safe updates.

### 3.3. Do not confuse with a JWT parser

An opaque token may contain dots, digits, or look like a JWT because the provider uses an internal format. **Do not switch verification modes based on the shape of the token string.** The AS–RS contract decides whether to use introspection or local JWT verification.

## 4. Minimal configuration in Spring Boot

In a Spring Boot application using Spring Security, the appropriate Resource Server dependency is required, for example Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Depending on the BOM/version, specific security modules may be needed; use **official dependency management** rather than manually assembling incompatible versions.

### 4.1. `application.yml` configuration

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

The three values have different meanings:

| Property | Meaning | Protection rule |
|---|---|---|
| **introspection-uri** | AS endpoint address receiving RFC 7662 introspection requests. | HTTPS, trusted endpoint/issuer, not from untrusted requests. |
| **client-id** | Identity of the RS/introspection caller registered with the AS. | Right environment, right permissions; ID is not necessarily a secret. |
| **client-secret** | Credential used for the introspection caller to authenticate to the AS. | Never hardcode; inject from secret manager/runtime. |

**Do not put shopping-web's Client secret here.** The entity using this property is the **Resource Server** querying the AS, not the user-facing OAuth Client.

### 4.2. Equivalent configuration in `application.properties`

~~~properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-rs
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH_RS_INTROSPECTION_SECRET}
~~~

Property names and YAML/flat structures are equivalent under Spring Boot's binding rules. **Do not configure both sources differently without verifying the final value**; understand config source precedence.

### 4.3. Environment variables

Spring Boot has relaxed binding, but the clearest approach when using property files is to use a **secret placeholder**:

~~~text
OAUTH_RS_INTROSPECTION_SECRET=<gia-tri-duoc-secret-manager-cung-cap>
~~~

Environment variables are not inherently completely safe: they can leak through process dumps, diagnostics, or deployment consoles if access controls are weak. In production, provide secrets directly from a managed secret manager/secret injection mechanism; **do not put real values into documentation, logs, Git, or CI output**.

### 4.4. Insecure configuration example

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://auth.internal/introspect
          client-id: orders-rs
          client-secret: my-production-secret-in-git
~~~

Two errors to spot:

- **Plaintext HTTP** can expose access tokens and RS credentials in transit; production must have channel security equivalent to requiring TLS, preferring verified HTTPS.
- **Hardcoded secrets** in source/config can spread into Git, images, artifacts, support bundles, or backups.

Do not treat an `internal` domain name as a reason to skip TLS/certificate validation.

## 5. Configuring SecurityFilterChain to protect the API

A correct `application.yml` does not itself describe **permissions per endpoint**. Spring Security must be configured to accept Bearer access tokens and enforce scopes.

Typical Java DSL example for Servlet Spring Security 6.x:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable()) // Chỉ với API thuần Bearer, không dựa cookie
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**Explanation:**

- `oauth2ResourceServer().opaqueToken()` enables the pipeline receiving Bearer tokens and performing introspection per configuration.
- `hasAuthority("SCOPE_orders:read")` requires the authority mapped from the introspection response's scope.
- `STATELESS` suits APIs that do not use HTTP sessions as the primary authentication source.
- `anyRequest().denyAll()` reduces the risk of new endpoints being left open by default.
- Disabling CSRF **is only appropriate when endpoints do not accept credentials automatically sent by browsers** such as cookies/sessions. For BFF/hybrid apps, design CSRF protection separately.

**Note:** Request matcher ordering and path matching behavior vary by version/configuration; run integration tests for **POST /api/orders/123/cancel** and real route variants. Do not infer from configuring the introspection URI that routes are properly protected.

### 5.1. How does Spring Security create authorities?

With the introspection response:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

A typical Spring Security opaque-token configuration maps this to:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

It **does not automatically create ROLE_ADMIN** or permission to view all orders. Spring Security route authorization is one layer; the service layer still needs to check **user/tenant/object**.

### 5.2. If a custom SecurityFilterChain replaces auto-config

When an application declares its own `SecurityFilterChain`, do not assume Spring Boot still auto-creates all previous security defaults. Enable `oauth2ResourceServer(...opaqueToken(...))` **explicitly**, and test unmatched routes, other filter chains, and management/actuator endpoints.

### 5.3. Distinguishing Servlet and WebFlux

Spring Security supports two different stacks:

- **Servlet / Spring MVC:** `HttpSecurity`, `SecurityFilterChain`, `OpaqueTokenIntrospector`.
- **Reactive / WebFlux:** `ServerHttpSecurity`, `SecurityWebFilterChain`, `ReactiveOpaqueTokenIntrospector`, and corresponding HTTP clients.

**Do not mix Servlet classes/APIs with WebFlux** when configuring. The introspection URI concept remains the same, but how the HTTP client, timeouts, and context are built differs.

## 6. RFC 7662: What does the request to the introspection URI actually contain?

An illustrative HTTP request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CREDENTIAL_DA_DUOC_BAO_VE>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

This is the common shape; the AS may support/require **other caller authentication mechanisms** per contract.

### 6.1. `token` and `token_type_hint`

| Field | Meaning |
|---|---|
| **token** | Raw token whose status the RS wants to query; required parameter of an RFC 7662 introspection request. |
| **token_type_hint** | Hint about the token type, which can help the AS lookup; optional, not proof verifying the type. |

The token can be sent form-urlencoded; never put the raw token in a URL/query string because it is easily recorded in access logs, browser history, and reverse proxy logs.

### 6.2. Caller authentication

The RS must be authorized by the AS to introspect so the endpoint does not become a **token-state oracle** for everyone. With Boot's `client-id/client-secret` configuration, the typical authentication method is **HTTP Basic client authentication** over TLS.

Some ASs use:

- **mTLS client authentication**.
- **private_key_jwt / signed Client assertion**.
- **A dedicated Bearer token to call introspection**.
- Other mechanisms per AS policy.

**If the AS requires a method not supported by auto-configuration, implement an appropriate custom OpaqueTokenIntrospector/HTTP client**. Do not “fix” it by putting secrets in the query or removing endpoint authentication.

### 6.3. Active response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

**`active: true` only indicates that the AS currently considers the token active for the caller/conditions.** It does not replace:

- Audience restriction for orders-api.
- Scope of the endpoint being called.
- Sender binding if the token is mTLS/DPoP-bound.
- Object and tenant permissions.
- Business-specific policies (such as order status).

### 6.4. Inactive response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RFC 7662 allows the AS to return `active:false` when the token does not exist, is expired, is revoked, or the caller is not permitted to know metadata. In this case the RS does not accept the token.

**HTTP 200 does not mean the token is active.** You must check the Boolean `active` field. A response missing `active` or having `"active": "true"` as a string **does not match a trusted schema**.

### 6.5. Introspection errors that are not inactive

| Return from AS/HTTP client | What may be concluded |
|---|---|
| HTTP 200, JSON `{"active":false}` | Token is inactive per AS/caller. |
| HTTP 200, JSON `{"active":true}` and valid metadata | Passed the active step; still needs audience/scope/policy. |
| HTTP 401/403 due to wrong RS credentials | **RS caller is not authenticated/authorized**; no conclusion about the token yet. |
| Timeout, TLS handshake error, 429/5xx | AS/verification path is failing; **unverifiable**. |
| HTTP 200 but malformed JSON/missing active/wrong type | Untrusted response; do not grant access. |
| HTTP redirect to another host | Policy needed to block/check; do not auto-forward raw token/secret. |

When lacking an unexpired trusted result, the RS must **fail closed**. Availability errors must be classified separately from invalid tokens so Client refresh/login loops are not triggered for the wrong reason.

## 7. Introspection URI and environment-specific configuration

An organization typically has **local, test, staging, and production**. Each environment has its own issuer, client registrations, token DB, and credentials.

### 7.1. Profile configuration example

`application.yml` only declares the shared parts:

~~~yaml
spring:
  application:
    name: orders-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}

security:
  expected-audience: ${OAUTH_EXPECTED_AUDIENCE}
~~~

The production environment provides values from deployment/secret infrastructure:

~~~text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-rs-prod
OAUTH_EXPECTED_AUDIENCE=orders-api-production
OAUTH_RS_INTROSPECTION_SECRET=<PROTECTED_SECRET_NOT_IN_GIT>
~~~

The staging environment uses **separate** endpoints, Client registrations, and audiences. Do not copy production credentials into dev just to “avoid creating an account”.

### 7.2. Configuration precedence order (property sources)

Spring Boot has multiple configuration sources such as:

- `application.yml` / `application.properties`.
- Profile-specific configuration.
- Environment variables and command-line arguments.
- Secret manager/config server or other injection mechanisms.

**The final value is the result of precedence across the actual sources.** An unexpected environment variable or startup argument can override the right URI in YAML. Check the **effective configuration after binding** in a way that **does not print credentials**.

### 7.3. Do not expose all of Actuator /env

Endpoints like /actuator/env, /configprops, or debug endpoints can display application configuration. Although Spring Boot typically has mechanisms to sanitize sensitive information depending on the version, **do not rely solely on default masking**:

- Restrict access to Actuator.
- Do not export client-secret to logs/traces/metrics.
- When displaying the introspection URI for diagnostics, only show the approved host/path without userinfo/secret/query.
- Do not embed credentials in the URL in the form `https://user:password@host/path`.

### 7.4. Fail fast on invalid configuration

For production, validate at startup/deployment:

- Introspection URI is provided and is an absolute URI.
- Scheme is HTTPS; host/path are in a trusted allowlist.
- Does not contain username/password in the URL, secrets in query, or fragments.
- Client ID is non-empty and matches the AS registration.
- Credentials are provided securely; not printed in error messages.
- Expected audience has the right value for the environment.
- Health/readiness probes show application configuration is ready without leaking test tokens.

**Startup validation does not prove the AS is always available**. Live probes must be designed not to log credentials/tokens and not to spam the AS with requests.

## 8. URI configuration is a trust anchor, not caller data

### 8.1. SSRF and credential exfiltration

Seriously flawed pattern:

~~~java
// ANTIPATTERN: Client quyết định địa chỉ mà server sẽ gửi token đến.
String url = request.getHeader("X-Introspection-URI");
httpClient.post(url, rawBearerToken, rsSecret);
~~~

If an attacker specifies `https://attacker.example/collect`, the RS can send both the raw token and RS credentials outside. This is **Server-Side Request Forgery (SSRF) combined with credential exfiltration**, not merely a network bug.

**Correct pattern:** Take the URI from trusted server-side security configuration, not from HTTP requests/unverified tenant strings.

### 8.2. Redirect risks

If an introspection endpoint returns HTTP 302/307 to another host, an HTTP client may follow redirects automatically depending on its configuration. For a request containing Authorization Basic and a raw token, **following uncontrolled redirects** risks sending credentials to another host.

Secure designs usually:

- Disallow automatically following cross-host redirects on introspection POSTs.
- Treat redirects outside the AS contract as a configuration error or incident.
- When needing to change endpoints, update trusted config with review/rollout.
- Test the actual HTTP client/proxy/redirect policy; do not assume all clients handle redirects identically.

### 8.3. DNS, TLS, and egress

| Risk | Control |
|---|---|
| DNS manipulation/AS hostname resolves to unauthorized IP | Use trusted hostnames, DNS policies, network egress controls. |
| AS certificate wrong hostname/expired | Verify TLS chain and hostname; fail closed. |
| Bypassing certificate validation because “internal AS” | **Do not do this**; use an official CA/trust store. |
| Proxy logs Basic credentials or token body | Proper TLS, redaction, restricted access to proxy logs. |
| Broad egress to the Internet | Only allow RS to call approved AS/collectors when feasible. |
| URI has unexpected userinfo/query/fragment | Validate/reject; never embed secrets in the URL. |
| New AS in staging used by mistake in production | Issuer/resource env separation, deployment validation, integration tests. |

**HTTPS is an important condition, but not sufficient**: if configuration points to an attacker's HTTPS endpoint, TLS is still “valid” while tokens are sent to the wrong destination. You need **destination trust** and **config integrity**.

## 9. A right introspection URI still does not guarantee the token is valid for the API

Configuring `introspection-uri` specifies **where to ask the AS**. It does not define which audience this API may accept tokens for.

Suppose the AS returns:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"]
}
~~~

If the `orders-api` only looks at `active:true` and `SCOPE_orders:read`, a token intended for payments-api can be accepted at the wrong target. That is **cross-resource token substitution**.

### 9.1. Different validation layers

| Step | Question | Mechanism |
|---|---|---|
| AS trust | Did the result come from an approved introspection endpoint/issuer? | Trusted URI, TLS, caller authentication. |
| Token active | Does the AS recognize the token for the caller? | RFC 7662 `active` Boolean. |
| Audience | Is the token meant for orders-api? | `aud` or other trusted resource-binding evidence. |
| Scope | Does the token have `orders:read` for GET? | SCOPE_ authorities/route policy. |
| Time/state | Is the token unexpired/unrevoked, not from stale cache? | AS state, `exp`, TTL, and policy. |
| Sender binding | Does a DPoP/mTLS-bound token have valid proof? | RFC 8705/9449 where applicable. |
| Object/tenant | Is the subject permitted to view order 123? | RS business authorization. |

**Each RS must verify its own audience**. Do not take expected audience from a Client's `X-Audience` header, and do not match ambiguous prefixes/wildcards.

### 9.2. Sufficient scope still does not replace audience

~~~text
Token O:
    active = true
    aud = ["payments-api"]
    scope = "orders:read"

RS = orders-api:
    REQUIRED aud = orders-api
    => DENY, dù scope text chứa "orders:read".
~~~

Scope defines the **action**; audience defines the **target resource**. They are independent boundaries.

### 9.3. Missing `aud` must be handled per contract

RFC 7662 does not require the AS to return `aud` in every response. If the application requires audience restriction:

- Prefer configuring the AS to return the issued audience for the RS caller.
- Or use another explicitly designed and trusted resource/issuer partitioning mechanism.
- If no equivalent evidence exists, **reject** rather than assuming “the token works for every API”.

A Client may request a resource using [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) if the AS supports it, but **the AS decides the actual issued audience**; the RS does not trust the Client's claim that it requested the right resource.

## 10. Customizing OpaqueTokenIntrospector to enforce audience

Spring Security's minimal configuration authenticates Bearer tokens via introspection, but **the application must not assume the right audience is automatically enforced based on the API's name**. There should be an **audience checking layer** on the metadata returned from the trusted AS.

### 10.1. Decorator example for Servlet Spring Security 6.x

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
public class OpaqueIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsSecret,
            @Value("${security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri, rsClientId, rsSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            Object rawAud = principal.getAttribute("aud");

            boolean accepted = expectedAudience.equals(rawAud)
                || (rawAud instanceof Collection<?>
                    && ((Collection<?>) rawAud).contains(expectedAudience));

            if (!accepted) {
                throw new BadOpaqueTokenException("Token audience is not accepted");
            }
            return principal;
        };
    }
}
~~~

Additional configuration:

~~~yaml
security:
  expected-audience: orders-api
~~~

**Why is this example important?**

1. **delegate.introspect(token)** queries the AS using the RS's URI and credentials.
2. Only once the delegate provides a **verified principal** is audience metadata examined.
3. Audience is compared using **exact equality**, not `startsWith`, substring, or wildcard.
4. Missing `aud` field or invalid type → does not match → **reject**.
5. **expectedAudience** comes from server configuration, **not a header sent by the Client**.
6. Exceptions do not contain raw tokens or secrets.

**Limitations of the example:** This is a guide based on Spring Security 6.x APIs, not code guaranteed compatible across every version. Production must verify the `aud` data contract returned by the AS, test token type, issuer, and temporal constraints, and use the implementation/constructor matching the version.

### 10.2. Attaching the introspector bean to SecurityFilterChain

If Spring Boot auto-detects the **OpaqueTokenIntrospector** bean in the active stack, the bean may be used for opaque token configuration. To make it clear and avoid ambiguous configuration, it can be attached explicitly:

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector audienceCheckingIntrospector)
        throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(audienceCheckingIntrospector)));

    return http.build();
}
~~~

This is an **alternative variant replacing** the `apiSecurity` method in section 5; **do not paste it as a second SecurityFilterChain matching all requests**. In a real project, combine matchers, CSRF/session policy, role/scope rules, and the custom introspector into **one configuration with clear ordering**.

### 10.3. If the AS supports multi-audience

A token with:

~~~json
{"active": true, "aud": ["orders-api", "inventory-api"], "scope": "orders:read"}
~~~

can pass orders-api's audience check if AS policy allows multi-resource tokens. However, **every RS still checks its own scope and data permissions**. Multi-audience increases the number of places a token can be replayed if leaked, so only use it when clearly needed.

### 10.4. Do not use audience from the request URL

Flawed pattern:

~~~text
expectedAudience = request.headers["X-Audience"]
expectedAudience = request.parameters["audience"]
expectedAudience = request.host
~~~

A Client can try sending a token meant for payments-api and set `X-Audience: payments-api` to make the request pass at orders-api. **The RS must compare against the audience assigned by the AS/architecture for the RS itself**.

## 11. Caller authentication methods at the introspection endpoint

Two systems with the same introspection URI but different **caller authentication methods** can behave completely differently.

### 11.1. Client secret Basic in the common configuration

When the RS has `client-id` and `client-secret`, the HTTP client may use **Basic authentication** with the AS:

~~~http
Authorization: Basic <BASE64_CUA_RS_CLIENT_ID_VA_SECRET>
~~~

**Base64 is not security encryption**. Credentials must be protected by TLS, stored in a secret manager, and never logged.

### 11.2. Other options

| Method | Mechanism | What to watch out for |
|---|---|---|
| **client_secret_basic** | RS sends client_id/secret via HTTP Basic to the AS. | Usually configured directly via Boot properties. |
| **client_secret_post** | RS sends client credentials in form body if the AS allows. | Body contains secret; must disable log/trace capture and check HTTP client support. |
| **private_key_jwt** | RS signs a Client assertion with a private key. | Key management/rotation, assertion audience, exp/jti, AS policy. |
| **mTLS** | RS authenticates with a TLS Client certificate. | Key/cert lifecycle, TLS termination, and binding. |
| **Bearer caller credential** | Dedicated token used to call introspection. | This token has its own audience/permissions/TTL; do not confuse with application access tokens. |

**Do not assume the three Boot properties `introspection-uri`, `client-id`, `client-secret` support all methods above.** With mTLS/private_key_jwt or specialized profiles, a custom HTTP client/Introspector matching the version is needed and must be tested against the AS.

### 11.3. The AS may restrict metadata per caller

For example, orders-rs is only allowed by the AS to verify tokens for orders-api; payments-rs verifies payments-api tokens. The AS may return:

~~~json
{"active": false}
~~~

when a caller is not authorized to know about tokens from another domain. That does not change the meaning of `active:false` for the caller, but helps reduce disclosure of `sub`, `client_id`, and `scope` metadata of other APIs.

**A compromised RS credential should not have permission to inspect every token across the entire organization.** Restrict introspection caller permissions, isolate tenants/APIs, audit, and rate limit.

### 11.4. Rotating introspection credentials

If the AS invalidates the old secret while the RS has not yet loaded the new secret, all requests needing introspection can fail, even though the Client's access token is still active.

Safe steps:

1. Inventory every RS instance/region and gateway using the old credential.
2. Issue the new credential at the AS per policy.
3. Distribute via secret manager, canary first then rolling deploy.
4. Test one active token and one inactive token through introspection.
5. Verify `aud`/`scope`/metadata still match caller policy.
6. Invalidate the old credential (immediately if compromise is suspected; after a short overlap if planned rotation and supported by the AS).
7. Monitor AS 401/403 introspection caller errors, RS 503/401, and cache freshness.

**Changing the RS introspection secret does not automatically revoke Client access tokens.** When a compromise occurs, separately assess tokens/grants that may have been abused.

## 12. Timeouts and circuit breakers for the introspection URI

Opaque token introspection adds a network dependency to the API processing path. Timeouts, retries, and performance must be planned rather than letting the HTTP client wait indefinitely.

### 12.1. Latency model

~~~text
T_API =
    T_gateway
  + T_bearer_extraction
  + T_introspection_or_cache
  + T_route_authorization
  + T_business_authorization
  + T_database_and_business
~~~

An introspection taking 30 ms can dominate the latency of an API that otherwise takes only a few ms. **Figures must be measured in practice** per service/region, distinguishing cache hit/miss and AS p95/p99.

### 12.2. Required timeouts

- **Connection timeout:** limits time to connect to the AS.
- **Read/response timeout:** limits waiting for the AS to return a result.
- **Request deadline:** total budget of the API request; do not let introspection consume all of it.
- **Connection pool timeout/size:** prevents the RS thread pool from being tied up when the AS is slow.
- **DNS/TLS timeout:** needs monitoring per client/network stack.

**How timeouts are configured depends on the HTTP client inside OpaqueTokenIntrospector and the Spring version.** Do not assume `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` automatically configures timeouts, pooling, or retries.

### 12.3. Custom HTTP client by version

In Spring Security versions whose constructors/builders support `RestOperations` or `RestClient`, you can build an HTTP client with timeouts, TLS, redirect policy, and connection pooling, and pass it into the Introspector. However, specific APIs can differ between versions; check the exact Javadoc of the dependency in use.

Architectural pseudocode:

~~~text
trustedUri = readValidatedConfig("introspection-uri")
client = buildHttpClient(
    connectTimeout = bounded,
    readTimeout = bounded,
    redirectPolicy = rejectUnexpectedCrossHostRedirects,
    TLS = verifyServerCertificateAndHostname,
    maxConnections = bounded
)

introspector = createOpaqueTokenIntrospector(
    uri = trustedUri,
    auth = introspectionCallerCredentialsFromSecretManager,
    httpClient = client
)
~~~

This is **not a complete Java API**, but the requirements to implement per your current version. The key is **never allowing an HTTP fallback to untrusted URLs/token validation**.

### 12.4. Retries must have a budget

Some network/5xx errors may be retried with bounded backoff/jitter, but avoid:

- Infinite retries on `active:false` (this is a valid result, not an outage).
- Burst retries when the AS rate limits with 429, worsening overload.
- Retrying by switching the URI to another host supplied by the request.
- Retrying introspection POSTs while logging body/Basic credentials.
- Retrying timeouts without an overall deadline.
- Solving an AS outage with **permitAll** or skipping introspection.

### 12.5. Circuit breaker and fail closed

~~~mermaid
flowchart TD
    A["RS nhận opaque token"] --> B{"Có cache tin cậy còn TTL và đúng ngữ cảnh?"}
    B -->|"Có"| C["Validate metadata, audience, scope, expiry, object"]
    B -->|"Không"| D{"Circuit/AS sẵn sàng gọi?"}
    D -->|"Không"| E["Fail closed; dependency unavailable"]
    D -->|"Có"| F["POST trusted introspection URI"]
    F --> G{"Kết quả có đáng tin?"}
    G -->|"active=true"| C
    G -->|"active=false"| H["Từ chối invalid_token"]
    G -->|"Timeout, 401 caller, 5xx, schema lỗi"| E
    C --> I{"Mọi policy đạt?"}
    I -->|"Có"| J["Cho phép business request"]
    I -->|"Không"| K["401/403 tùy lý do"]
~~~

If the AS is unavailable, the RS **does not assume the token is active**. An unexpired verified cache entry may be used per policy; outside that scope, fail safely by rejecting.

## 13. Introspection caching: saving the AS while widening the revocation window

### 13.1. Why is caching a security decision?

If every request calls the AS, the RS can learn revocation status fairly quickly at the cost of network/AS DB overhead. If `active:true` is cached, the RS reduces latency and load, yet can continue accepting a recently revoked token.

**Do not assume Spring Security opaque-token mode automatically provides a standard positive introspection cache with a TTL matching your requirements**. If caching is desired, verify the behavior of the implementation in use or explicitly implement it with a clear contract.

### 13.2. Capping TTL by `exp`

Suppose the AS returns:

~~~json
{"active": true, "scope": "orders:read", "aud": ["orders-api"], "exp": 1893492600}
~~~

Then:

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(maxConfiguredTTL, remainingLifetime)
~~~

If the AS does not return `exp`, the positive cache policy still needs a **finite** and approved TTL. Never extend a token past `exp` just because the AS is in an outage.

### 13.3. Revocation lag example

~~~text
10:00:00  RS introspect Token A; active=true; cache 30 giây.
10:00:05  AS revoke Token A.
10:00:12  RS có thể còn cache active.
10:00:30  RS cache hết hạn; introspect lại; AS trả active=false.
~~~

In this simplified example, the AS revoking at second 5 still leaves up to nearly **25 seconds** of acceptance due to the earlier RS cache. In practice, account for:

- AS database/replica propagation.
- Internal cache of the AS/introspection service.
- Gateway and multi-instance RS caches.
- Event invalidation and retries.
- Requests that already passed the auth layer just as the AS revoked.

**Revocation SLOs must be measured end-to-end**, not just taken from a single RS's TTL.

### 13.4. Cache keys scoped by caller/issuer

A global cache keyed solely by raw token can mix metadata across RSs:

~~~text
orders-rs introspect Token O -> active=true, aud=orders-api
payments-rs đọc cùng cache entry -> bị đánh lừa nếu bỏ audience
~~~

When the AS returns different metadata per caller, the cache should be context-scoped:

~~~text
cacheNamespace = (trustedIssuer, rsCallerIdentity, tenantContext, tokenType)
cacheKey = HMAC(cacheKeySecret, opaqueToken)
cacheValue = trustedIntrospectionMetadataWithTTL
~~~

The pattern above is **conceptual**. Never log raw tokens in cache keys shown in logs/metrics, and always evaluate audience/scope/authorization per current policy.

### 13.5. Negative caching also needs consideration

Caching `active:false` can reduce AS load during token guessing, yet can also cause newly issued tokens to be temporarily rejected if AS read replicas are not yet synchronized. Separate negative TTL policies, issuance timing, consistency, and anti-enumeration are needed. **Do not cache AS timeout/401 caller errors as `active:false`** without a corresponding RFC 7662 result.

## 14. Multi-environment and multi-issuer: choosing the URI of the right trust domain

### 14.1. Separating production and staging

| Environment | Trusted introspection URI | Expected audience | RS caller |
|---|---|---|---|
| **Staging** | `https://auth-staging.example.test/oauth2/introspect` | `orders-api-staging` | `orders-rs-staging` |
| **Production** | `https://auth.example.test/oauth2/introspect` | `orders-api-production` | `orders-rs-prod` |

**Do not accept staging tokens in production** just because both systems share the `orders:read` scope. Verify issuer/trust boundaries, audience, and metadata source.

### 14.2. One API with multiple tenants/ASs

Some legitimate APIs accept tokens from multiple ASs/tenants. A single shared URI may not suffice then. However, **never take the AS address directly from the Client-presented token**, because an opaque token must not be used as an arbitrary URL selector and can cause SSRF/token exfiltration.

A safer model:

1. Register trusted ASs/tenants on the server.
2. Map **authenticated** tenant routes/hostnames or trusted bindings to the AS config.
3. Select the right introspection URI **from an allowlist registry**, never from unverified Client data.
4. Use dedicated RS credentials per AS and corresponding audience/scope policies.
5. Never share positive caches across issuers/tenants/callers.
6. Test that tokens from AS A are not accepted under AS B's configuration.
7. Have a process to add/remove issuers and rotate keys/creds with change control.

### 14.3. Gateways do not replace audience

When a gateway receives `https://api.example.test/orders/**` and routes to orders-api, the client connecting to the same gateway hostname does not allow a payments-api token to pass through to orders-api.

If the gateway verifies on behalf of the backend:

- The gateway must determine audience by the **actual route/backend**.
- Metadata passed to the backend must have integrity and authentication.
- Direct-backend bypass must be blocked, or equivalent checks enforced.
- The backend still performs object/tenant authorization.

**Do not treat Client-sent `X-Verified-Audience` or `X-User` as trusted evidence**.

### 14.4. Do not forward wrong-audience opaque tokens between microservices

If orders-api needs to call payments-api, **do not forward the raw Bearer token having only aud=orders-api** and hope payments-api accepts it. A new token with the right audience is needed, via an AS grant/policy, or token exchange/on-behalf-of when supported by the AS and delegation is approved.

**A right introspection URI cannot turn a wrong-audience token into a valid one**. It only helps query the AS for the token's true bindings.

## 15. Logging, tracing, and sensitive data when calling the introspection URI

The introspection HTTP client can be a major credential leak source if debug logging is turned on.

### 15.1. Data that must never be logged verbatim

- `Authorization: Bearer <raw token>` from Client to RS.
- `Authorization: Basic ...` or RS Client assertions to AS.
- Form body `token=<raw opaque access token>`.
- Response bodies containing `sub`, `client_id`, scope/audience/tenant when unnecessary.
- HTTP client request/response dumps, retry exceptions containing headers/bodies.
- Query strings if a token was accidentally put in the URL.
- Raw cache keys containing tokens and secrets from configuration properties.
- Actuator /env or config dumps exposing client-secret.

### 15.2. Safer trace attributes

~~~text
span.name = "POST /oauth2/introspect"
http.request.method = "POST"
http.route = "/oauth2/introspect"
http.response.status_code = 200
security.introspection.outcome = "active"
security.introspection.latency_bucket = "10-50ms"
security.dependency = "authorization-server"
~~~

The `security.*` attributes are **illustrative custom fields**, not a mandatory convention. Use route templates, error classes, and latencies; do not attach tokens, secrets, or full metadata.

### 15.3. Observability data needed for operations

| Metric/event | Purpose |
|---|---|
| Introspection request rate per RS/env | Detect abnormal traffic spikes. |
| Introspection p50/p95/p99 latency | Observe AS dependency health. |
| Active/inactive counts | Understand failure patterns without exposing raw tokens. |
| AS 401/403 caller authentication failures | Detect wrong RS credentials/config. |
| AS 429/5xx/timeouts | Detect AS overload/outage. |
| Cache hit/miss and TTL distribution | Measure performance and freshness. |
| Wrong-audience rejection | Detect tokens used on wrong APIs or wrong caching. |
| Revocation propagation lag | Measure AS/RS awareness of revoked status. |
| Approved configured URI identity/hostname | Detect cross-environment misconfiguration without logging secrets. |

Do not use raw Bearer token values or raw subjects as **metric labels**, as that both leaks credentials and causes **high-cardinality**.

## 16. Semantically accurate HTTP error handling at the Resource Server

A classification table helps prevent Client tokens from entering an “infinite re-login” loop when the actual fault is an AS outage:

| Case | What evidence does the RS have? | Usually appropriate behavior |
|---|---|---|
| No Bearer token on a protected route | Missing credential. | **401** Bearer challenge. |
| Introspection HTTP 200, `active:false` | Token inactive per AS/caller. | **401 invalid_token**. |
| `active:true`, wrong audience for RS | Token invalid for this RS. | **401 invalid_token** is usually appropriate. |
| Right audience, missing endpoint scope | Token not granted the operation. | **403 insufficient_scope**. |
| Sufficient scope but unauthorized object/tenant | Insufficient data permission. | **403/404** per business policy. |
| AS timeout/5xx, no valid cache | Token could not be verified. | **Fail closed**, may return **503**. |
| AS 401 due to wrong RS credentials | RS not authenticated to AS. | **Fail closed**; fix config/secret; do not blame user's token. |
| AS returns JSON missing `active` or wrong type | Off-contract response. | Do not grant access; alert on dependency/schema. |
| Untrusted AS TLS/certificate | AS could not be verified. | Fail closed, fix TLS/trust store. |

Example `401 invalid_token`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example `403 insufficient_scope`:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Example `503` when the AS is unavailable:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

**The 503 body is an illustrative API convention**, not required by RFC 7662. Across Spring Security versions, default exception translation may handle introspection errors differently; to distinguish 503/401, you must **design exception classification/handlers and test them in practice**. What never changes is **never fail open**.

## 17. Case study: Introspection URI pointing to wrong endpoint and environment

### 17.1. Context

An orders system:

- **Production AS:** `https://auth.example.test`.
- **Staging AS:** `https://auth-staging.example.test`.
- **Spring Boot RS:** `orders-api`.
- **Expected audience:** `orders-api-production`.
- **Introspection credential:** `orders-rs-prod`, stored in secret manager.
- **Opaque Bearer token:** 10-minute lifetime, scope `orders:read`.
- **Gateway:** forwards requests to orders-api; does not replace AS authority.
- **Cache if present:** max 15-second positive TTL by assumption.

AS publishes:

~~~text
issuer                = https://auth.example.test
authorization_endpoint = https://auth.example.test/oauth2/authorize
token_endpoint         = https://auth.example.test/oauth2/token
introspection_endpoint = https://auth.example.test/oauth2/introspect
revocation_endpoint    = https://auth.example.test/oauth2/revoke
~~~

This is a **simulated case-study configuration**, not mandatory endpoints for every AS.

### 17.2. Error A: Using the token endpoint instead of the introspection endpoint

Misconfiguration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/token
~~~

When orders-api receives a Bearer token, Spring sends a request with form `token=...` to the **token endpoint**, which usually expects `grant_type` and token-issuance parameters. The AS may return 400, 401, 404, or a non-introspection body, depending on implementation.

**Errors must never be turned into `active:true`.** The fix is verifying the right introspection URL from AS metadata/docs and testing the RFC 7662 response.

### 17.3. Error B: Using the issuer URI as the introspection URI

Misconfiguration:

~~~properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test
~~~

The AS root may return HTML, a redirect, or 404, without an `active` Boolean. **The URI looks valid and uses HTTPS, yet has the wrong function**. Do not attempt to parse HTML/redirects to infer token state.

### 17.4. Error C: Production calling the staging AS

Misconfiguration:

~~~text
introspection-uri = https://auth-staging.example.test/oauth2/introspect
client-id = orders-rs-staging
expected-audience = orders-api-production
~~~

Possible outcomes:

- Staging AS does not know production tokens → `active:false`.
- Caller credentials mismatch → 401.
- Staging and production configurations share registrations by mistake → cross-environment risk if audience/issuer are not isolated.

**Action:** Inspect the effective runtime configuration without printing client-secret; verify issuer, host, client-id, and expected audience against approved deployment manifests.

### 17.5. Error D: AS changes endpoint while RS keeps old configuration

During a planned migration, the AS might move `/oauth2/introspect` to `/oauth2/v2/introspect` under an internal contract. If one RS pod uses the new URI while another retains the old URI, the API can exhibit **inconsistent errors per instance**.

Runbook:

1. Record the config/deployment version of each instance.
2. Verify the AS supports both old and new URIs during cutover; do not auto-follow redirects.
3. Canary an RS with active/inactive **test tokens** against the new endpoint.
4. Roll out across regions/instances; monitor caller 401/5xx/timeouts.
5. Decommission the old URI after confirming zero remaining callers.
6. Check whether a rollback risks sending credentials to the old endpoint.

### 17.6. Error E: Token is still active, yet RS returns 401 due to introspection credentials

If the AS returns HTTP 401 to the RS:

~~~text
AS introspection caller auth:
    client_id = orders-rs-prod
    client_secret = stale_secret

=> Unauthorized caller; NOT a definitive statement about Bearer token.
~~~

**Do not force all users to log in again** when the cause is an expired RS credential. Restore the right RS secret or registered auth mechanism, keeping fail closed if no valid cache exists.

### 17.7. Desired outcome after fixing

With token O having the right audience/scope:

~~~text
GET /api/orders/123 + Token O
    -> RS POST đúng introspection URI production
    -> AS caller authentication thành công
    -> active=true, aud=orders-api-production, scope=orders:read
    -> service kiểm tra user/tenant/order
    -> 200 nếu đủ quyền
~~~

With token P issued specifically for payments-api:

~~~text
GET /api/orders/123 + Token P
    -> active=true có thể được AS xác nhận
    -> aud=payments-api-production
    -> orders-api REJECT vì wrong audience
~~~

**Key learning takeaway:** A right URI lets the RS query the **right authority**, while only **audience/scope/object policies** decide whether a specific request is accepted.

## 18. Two-tier testing of Spring Boot configuration

### 18.1. MockMvc: checks routes and scopes, does not prove the URI

Spring Security Test includes the `opaqueToken()` helper for testing authorization without necessarily sending real HTTP introspection.

Example Servlet MockMvc mocking an authority:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void requiresOrdersReadAuthority() throws Exception {
    mvc.perform(get("/api/orders/123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_payments:read"))))
        .andExpect(status().isForbidden());
}
~~~

This illustrative snippet lives in a test class with `MockMvc mvc`, JUnit imports, and appropriate fixtures. **Do not use the test helper as proof that the introspection URI is called properly**; the helper can bypass both the HTTP introspector and custom audience checks.

### 18.2. Integration testing with an AS stub

Use WireMock, MockWebServer, or a mock HTTP server at a fixed test address to:

1. Start the RS with the real `SecurityFilterChain`.
2. Configure the introspection URI to point to the test-controlled **AS stub**.
3. Stub the `POST /oauth2/introspect` endpoint.
4. Verify the request contains the `token` form field and contract-compliant caller auth.
5. Return different `active:true`/`false`, audience/scope/time JSON payloads.
6. Send Bearer requests into the RS via HTTP/MockMvc **without using `opaqueToken()` mock authentication**.
7. Assert the RS HTTP responses and the number of times the AS stub was called.
8. Ensure raw tokens/RS credentials are not written to logs/traces.

An active mock response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api-production"],
  "sub": "user-test",
  "exp": 1893492600
}
~~~

The `exp` timestamp is **illustrative only**; in real tests use a fixed clock or generate an `exp` far enough in the future relative to execution time to avoid flakiness.

### 18.3. Integration test diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Boot orders-api
    participant AS as Mock AS Introspection
    T->>RS: GET /api/orders/123 + Bearer testTokenA
    RS->>AS: POST /introspect + testTokenA + test RS credential
    AS-->>RS: active=true, aud=orders-api-production, scope=orders:read
    RS-->>T: 200 nếu business fixture cho phép
    T->>RS: GET /api/orders/123 + Bearer testTokenB
    RS->>AS: POST /introspect + testTokenB
    AS-->>RS: active=true, aud=payments-api-production, scope=orders:read
    RS-->>T: 401 invalid_token / deny wrong audience
    T->>RS: GET /api/orders/123 + Bearer testTokenC
    RS->>AS: POST /introspect + testTokenC
    AS-->>RS: HTTP 200, active=false
    RS-->>T: 401 invalid_token
~~~

**Do not use production Basic secrets in tests**; tests should use fake credentials registered in the mock AS. Verify request headers inside the AS stub, but **do not print them into test reports**.

### 18.4. Tests when changing the URI

| Simulated input | Expected |
|---|---|
| Right URI, AS returns active:true and right audience/scope | Passes token/route policy; proceeds to business authorization. |
| URI is issuer root | AS stub does not return valid schema → fail closed, alert. |
| URI is token endpoint | No valid RFC 7662 response → fail closed. |
| URI points to staging AS | Production token is not accepted under production policy. |
| URI changed to non-allowlisted host | Startup validation/deployment policy rejects. |
| AS 302 to external domain | HTTP client must not send token/secret to external domain. |
| Invalid TLS certificate | Do not disable hostname verification; fail closed. |
| AS timeout | Do not allow; classify dependency failure. |
| AS returns 401 due to wrong caller secret | Do not treat Client token as inactive; alert RS auth. |
| HTTP 200, `active:false` | Reject token. |
| HTTP 200, `active:"true"` | Wrong schema → do not allow. |
| HTTP 200, missing `active` | Wrong schema → do not allow. |
| Active=true but different audience | Reject at RS. |
| Active=true, right audience, missing scope | 403 insufficient_scope. |
| Right audience/scope but object in different tenant | 403/404 per business policy. |

### 18.5. Testing URI/HTTP client without issuing real tokens

Some tests can use **harmless placeholder tokens** with an AS stub: the stub is configured to return data per placeholder, unrelated to the production AS. For real integration tests against a real AS in staging, use approved, short-lived, least-privilege test tokens.

**Never test production tokens against unverified endpoints or unfamiliar provider endpoints.**

## 19. Comprehensive test matrix for Introspection URI

| ID | Scenario | Expected |
|---|---|---|
| **V01** | Missing `introspection-uri` property when opaque mode requires it. | Startup/config checks fail safely; never silently skip authentication. |
| **V02** | URI missing scheme/host. | Rejected by config validation/binder. |
| **V03** | URI uses plaintext HTTP in production. | Rejected by policy/deployment checks. |
| **V04** | URI points to right AS introspection path. | RS calls endpoint per RFC 7662. |
| **V05** | URI is `issuer-uri` root. | Do not interpret HTML/redirect as an active token. |
| **V06** | URI is token endpoint. | Do not treat token grant errors as introspection success. |
| **V07** | URI is revocation endpoint. | Do not send tokens to revoke by mistake; test catches/schema fails. |
| **V08** | URI is JWKS endpoint. | Do not parse key JSON as an introspection response. |
| **V09** | URI taken from Client-sent `X-Introspection-URL`. | Design rejects; URI comes from trusted config. |
| **V10** | URI contains `user:secret@host`. | Disallow userinfo or credentials in URL. |
| **V11** | URI points to hostname outside allowlist. | Do not send raw token/RS credentials. |
| **V12** | AS cross-host redirect. | Do not auto-follow redirects carrying credentials. |
| **V13** | TLS cert wrong hostname. | Handshake/validation fails; fail closed. |
| **V14** | TLS handshake fails. | Do not fall back to plaintext HTTP. |
| **V15** | AS DNS resolves to disallowed IP. | Network/egress policy blocks when configured. |
| **V16** | AS returns active=true and right aud/scope. | Passes validation, proceeds to object permissions. |
| **V17** | AS returns active=false HTTP 200. | 401 invalid_token. |
| **V18** | AS returns active="true" as string. | Reject schema. |
| **V19** | AS returns 200 with response missing active. | Reject schema. |
| **V20** | AS returns active=true but missing aud, RS requires aud. | Reject or check equivalent trusted binding source. |
| **V21** | AS returns aud=payments-api for orders-api. | Reject wrong audience. |
| **V22** | AS returns right aud but missing orders:read. | 403 insufficient_scope. |
| **V23** | Subject not allowed to view order/tenant. | 403/404 per policy. |
| **V24** | AS returns 401 caller due to wrong RS secret. | Fail closed and alert config; do not mark token inactive. |
| **V25** | AS returns 403 caller authorization. | Do not skip introspection; address dependency. |
| **V26** | AS returns 429/5xx. | Bounded retry if policy allows; fail closed without evidence. |
| **V27** | AS timeout/downtime. | Bounded timeouts/circuit breaker; no permitAll. |
| **V28** | Active cache exceeds `exp`. | RS rejects expired token. |
| **V29** | AS revokes token while RS has cache. | Measure propagation lag and bound per SLO. |
| **V30** | AS returns active=false then token is usable after replica sync. | Negative cache does not hold denial too long outside policy. |
| **V31** | Staging RS misconfigured with production AS. | Deployment/env policy errors out; no production secret leaked to staging. |
| **V32** | Two RSs share global cache keyed by raw token. | Test blocks cross-caller/issuer metadata confusion. |
| **V33** | RS caller credential rotated, one pod still uses old secret. | Pod fails closed; detected via 401 metrics, rollout fixed. |
| **V34** | HTTP tracing enables Authorization/body capture. | Does not export raw token/RS credential to APM. |
| **V35** | Config URI overridden via unexpected environment variable. | Verify effective config/allowlist; do not send tokens to wrong AS. |
| **V36** | MockMvc opaqueToken() tests pass while URI is wrong. | Add AS stub integration tests to detect. |
| **V37** | Gateway accepts token with right issuer but wrong backend audience. | Backend/gateway rejects cross-resource token. |
| **V38** | Multi-issuer API and Client presents unregistered issuer token. | Do not pick arbitrary endpoint from token/header; reject. |
| **V39** | RS receives refresh token instead of access token. | AS/RS policy rejects unsuitable token type. |
| **V40** | Introspection status fails while Spring exception handler returns generic 401. | Fails closed; test classification of outage/invalid token per product requirements. |

### 19.1. How to verify an integration test actually calls the URI

A test aiming to prove the `introspection-uri` property works must have at least:

- An HTTP Bearer request to the RS through the filter chain.
- An AS stub receiving `POST` at the configured path.
- Verification of stub invocation count and request method/content type.
- Verification of caller authentication matching the method expected by the AS.
- RFC 7662 responses affecting the RS decision.
- AS error/timeout scenarios resulting in safe failure.

If the test only mocks principal/Authentication or uses the `opaqueToken()` test helper, it **does not prove the real HTTP path and configured URI**.

### 19.2. Property source conflict test scenario

Example:

~~~text
application.yml:
    introspection-uri = https://auth.example.test/oauth2/introspect

deployment environment:
    SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI =
        https://auth-staging.example.test/oauth2/introspect
~~~

With relaxed binding, environment variables can override YAML values. **Do not memorize precedence order from simplified examples**; check Spring Boot config sources/versions and test the effective config in real deployments.

## 20. Introspection URI incident runbook

When a wave of APIs starts returning 401/503 after deployment, distinguish **URI errors**, **RS credential errors**, **genuinely invalid tokens**, and **AS outages**.

### 20.1. Investigation procedure

1. **Determine scope:** production/staging, RS instances, regions, routes, error start time.
2. **Check deployment/config version:** effective URI, client-id, expected audience, and profile, without exposing secrets.
3. **Confirm right host/path:** compare endpoint with approved AS metadata/documentation.
4. **Confirm TLS/DNS/egress:** cert chain, hostname, network route, proxy, and redirect policy.
5. **Classify AS response:** `active:false` vs 401 caller, 429, 5xx, timeout, malformed schema.
6. **Check caller auth method:** does actual Basic/mTLS/private_key_jwt match AS registration?
7. **Check data contract:** scope, aud, exp, issuer, token type, caller visibility.
8. **Check RS cache:** TTL, expiration, invalidation, differences across pods/regions.
9. **Verify logs/traces are redacted:** not printing tokens, secrets, or full introspection bodies.
10. **Recover safely:** fix URI/credential under change control; canary one pod before rollout.
11. **Regression test:** valid target active token, inactive, wrong audience, missing scope, and AS outage.
12. **Postmortem:** audit config changes, secret permissions, runbooks, and alert thresholds.

### 20.2. Quick differentiation table

| Observation | Suggested cause | Action to take |
|---|---|---|
| 404/405 on introspection request | Wrong path, wrong endpoint, or wrong method. | Check AS metadata; fix URI config. |
| AS returns HTML/redirect | Using root/login page instead of introspection. | Do not parse HTML; select the right endpoint. |
| Mass AS 401 right after secret rotation | Stale RS caller credential/wrong auth method. | Check secret manager/rollout; do not mass-refresh Client tokens. |
| AS 200 active:false for all production tokens | URI points to wrong AS/env, grants revoked, or AS lookup logic bug. | Verify issuer/env, token store/AS audit. |
| New TLS errors appear | Cert/hostname/trust store changed. | Restore right certificate/trust; do not bypass TLS. |
| Only one region fails | Pod config drift, DNS, network policy, secret version. | Compare config version per region, canary, and routes. |
| API latency increases | Introspection RTT/AS capacity/cache misses. | Measure p95/p99, pooling, appropriate cache TTL. |
| Cache expired while AS is down | No fresh evidence. | Fail closed; restore AS HA; do not permitAll. |
| 401 wrong audience when Client switches API | Client requested token for wrong resource; RS audience mapping misconfigured. | Fix token request/AS policy; do not relax RS to accept any audience. |
| 403 insufficient_scope | AS did not grant route scope. | Check authorization/grant; do not change URI arbitrarily. |

### 20.3. When the URI was changed to an untrusted endpoint

This can be a **credential leak incident**, not just downtime:

- Stop sending raw tokens/RS credentials to the wrong endpoint.
- Determine how long the config was wrong, which instances, and how many requests were affected.
- Assess **raw access tokens that were sent**, their scopes/audiences/lifetimes, and still-active tokens.
- Rotate/revoke **RS introspection credentials** if potentially exposed.
- Assess exposed access tokens/grants to revoke as needed and measure cache lag.
- Check HTTP proxies, logs/traces, exporters, vendors, and backups for copies.
- Record audits by ID/correlation without **copying raw tokens/secrets** into incident reports.
- Restore the approved URI with review/change control mechanisms.

**Placing the URI under security configuration management** helps distinguish deployment mistakes from hijacking of the credential transmission path.

## 21. Introspection URI configuration checklist

### 21.1. Before deployment

- [ ] Clearly identify which RS is protected (e.g., orders-api) and which issuer/AS is the authority.
- [ ] AS provides a **real introspection endpoint** per RFC 7662; do not derive URLs from tokens/issuers by blind string concatenation.
- [ ] Document that the endpoint came from AS metadata or approved docs/contracts.
- [ ] Configure `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` with the right host/path.
- [ ] Do not confuse with `jwt.issuer-uri`, JWKS, token endpoint, revocation endpoint, or business APIs.
- [ ] URI is HTTPS, containing no secrets, unexpected queries, fragments, or userinfo.
- [ ] AS certificate/hostname/CA are verified; do not disable TLS validation.
- [ ] Network egress only reaches trusted AS/proxies when architecture permits.
- [ ] Introspection HTTP client does not auto-follow cross-host redirects with credentials.
- [ ] Select the right **caller authentication method** supported by the AS.
- [ ] `client-id`/credentials belong to the RS/introspection caller; do not use a public Client's secret.
- [ ] Secrets are injected from managed secret sources and never printed to logs/traces.
- [ ] Environment/profile does not mistakenly use production AS or secrets in staging.
- [ ] Expected audience of the API is explicitly defined, separate from Client requests.
- [ ] Scope mapping and object/tenant permissions are defined separately.

### 21.2. While running the application

- [ ] SecurityFilterChain enables `oauth2ResourceServer(...opaqueToken(...))`.
- [ ] Route matchers fully protect the API and have appropriate fallback deny rules.
- [ ] `active` from the AS must be Boolean true and the response has a trusted schema.
- [ ] Wrong-audience tokens are rejected, even if active=true and scope names match.
- [ ] Tokens missing scope are rejected at required endpoints.
- [ ] Domain layer verifies object/tenant permissions.
- [ ] Expired/revoked tokens are rejected per policy, not served from stale cache.
- [ ] DPoP/mTLS proofs are verified separately if the API uses sender-constrained tokens.
- [ ] Connection/read/request timeouts are finite.
- [ ] Bounded retries and circuit breakers do not fail open.
- [ ] Cache (if any) has finite TTL, does not exceed `exp`, and matches issuer/RS caller.
- [ ] AS 401 due to wrong RS credentials is distinguished from inactive tokens.
- [ ] 401 invalid_token, 403 insufficient_scope, and dependency failures are explicitly tested.
- [ ] Raw tokens/RS credentials are not exposed through logs, APM, exceptions, or actuator.
- [ ] Monitor AS latency/error metrics and revocation propagation SLO.

### 21.3. After rollout or URI change

- [ ] Canary one instance with **test tokens**, checking active and inactive cases.
- [ ] Verify AS stub/integration tests confirmed the URI matches the real path.
- [ ] Verify wrong-audience tokens are still rejected.
- [ ] Check config version/URI identity across pods and regions.
- [ ] Monitor AS 401/403 caller, 429, 5xx, timeouts, and API 401/403/503.
- [ ] Decommission old secrets/endpoints per rotation plan; do not extend overlap indefinitely.
- [ ] Verify exporters/logs do not record Basic headers or raw token forms.
- [ ] If the URI ever pointed to the wrong host, assess credentials/tokens that may have been sent out.
- [ ] Update runbooks, owners, AS inventory, and periodic check schedules.

## 22. Common misunderstandings

| Misunderstanding | Correct understanding |
|---|---|
| “The introspection URI is the issuer address.” | Issuer identifies the AS; the introspection URI is the HTTP endpoint for querying token status. |
| “Any URI under auth.example.test works.” | Only the endpoint implementing RFC 7662 per the AS contract is valid. |
| “RFC 7662 requires `/oauth2/introspect`.” | RFC 7662 **does not mandate a universal path** for all ASs. |
| “Spring automatically discovers the introspection URI from JWT issuer-uri.” | Do not assume that; configure the opaque token branch properly. |
| “A JWKS URI can verify opaque tokens.” | JWKS serves public keys; opaque introspection is a different mechanism. |
| “The Client sends X-Introspection-URL so the RS knows whom to ask.” | Never trust Client-supplied endpoints; SSRF/credential leak risk. |
| “Simply using HTTPS guarantees the endpoint is trusted.” | HTTPS verifies channel/hostname; you must still trust the **configured destination** and protect config integrity. |
| “If the URI returns a redirect, just follow it for convenience.” | Cross-host redirects can leak Basic credentials and raw tokens. |
| “An internal AS only needs HTTP.” | Tokens and credentials still need protection in transit; do not skip TLS arbitrarily. |
| “`client-secret` in opaque config is shopping-web's secret.” | It is normally the **RS introspection caller's** credential. |
| “Client ID is a secret that must be strictly hidden.” | Client ID is an identifier; the secret/private key needs confidential protection. |
| “With the right URI configured, all Bearer requests are safe.” | Active, audience, scope, expiry, binding, and data permissions still apply. |
| “Spring automatically checks the API's audience from application name.” | Explicit audience policy/validation and tests are required. |
| “`active=true` allows using the token at any Resource Server.” | A token may be intended for a specific audience only. |
| “Scope `orders:read` proves the token is for `orders-api`.” | Scope and audience are two independent axes. |
| “HTTP 200 introspection means the token is active.” | Must read the Boolean `active`, which may be false. |
| “AS HTTP 401 means the access token was revoked.” | The RS's introspection credentials may be wrong. |
| “A timeout means treat the token as inactive.” | It is **unverifiable**; dependency error handling is needed. |
| “On timeout, temporarily allow to preserve uptime.” | Failing open breaks security boundaries; use unexpired cache or fail closed. |
| “Spring Security has a default introspection cache suitable for every system.” | Verify the implementation; explicitly design TTL, expiry, and revocation SLOs. |
| “Keep using the active cache forever if the AS is down.” | Cache must be finite and never exceed token expiration. |
| “Changing the RS client secret makes Client access tokens inactive.” | Token state is managed separately by the AS; secret rotation does not auto-revoke access tokens. |
| “Adding the OAuth resource-server dependency already protects every route.” | Must verify SecurityFilterChain, auto-config, and actual matchers. |
| “MockMvc `opaqueToken()` already tested the right URI.” | The helper may not call HTTP AS; integration tests with a stub are needed. |
| “A CORS allowlist replaces token validation.” | CORS is a browser policy, not audience/scope authorization. |
| “Changing the URI to an unfamiliar host only causes availability errors.” | It can **leak raw tokens and RS credentials**. |

## 23. Self-check questions

1. What is an **Introspection URI**, and at what stage of an API request does a Resource Server use it?
2. Why can an opaque access token not be fully verified just by reading the string in the Authorization header?
3. Distinguish issuer URI, token endpoint, introspection endpoint, revocation endpoint, and JWKS URI.
4. Does RFC 7662 require the endpoint to be named `/oauth2/introspect`? Why?
5. In Spring Boot, which property configures the introspection URI for opaque tokens?
6. Whom do the `client-id` and `client-secret` fields in opaque token configuration belong to?
7. Why should a public Client/SPA not hold credentials to call introspection itself instead of the RS?
8. Does configuring `jwt.issuer-uri` automatically replace `opaquetoken.introspection-uri`?
9. Which HTTP method and form field does an RFC 7662 introspection request use?
10. The AS returns HTTP 200 with `active:false`: what must the RS do?
11. When the AS returns 401 because RS credentials are wrong, can we conclude the user's access token has been revoked?
12. If the AS returns `active:true` with `aud=["payments-api"]` to orders-api, how must the RS handle it?
13. How do scope and audience differ in an access decision?
14. If the AS does not return `aud` while the API requires audience, what evidence should be designed?
15. Why can `startsWith("orders-api")` cause a security bug across production/staging?
16. In Java Spring Security 6.x, what does `OpaqueTokenIntrospector` do, and which policy does a custom decorator support?
17. Why not take expectedAudience from a Client-sent Host/X-Audience header?
18. A URI is configured with HTTPS yet points to an attacker's host: does TLS prevent token leakage?
19. Why does an introspection HTTP client need redirect and egress controls?
20. When changing an AS certificate or DNS, what must a Resource Server do to remain both secure and quick to recover?
21. Distinguish client_secret_basic from mTLS/private_key_jwt at the introspection endpoint.
22. Why must secret rotation be tested across all RS instances/regions?
23. How must a multi-issuer API select the introspection URI to avoid SSRF/token substitution?
24. Active token with right scope yet wrong tenant object: why is SecurityFilterChain not enough?
25. Why does introspection caching reduce latency yet potentially delay revocation reaching the RS?
26. RS caches active for 30 seconds; AS revokes after 5 seconds. In this simplified example, how long does the risk window remain?
27. When `exp` is present in the introspection response, how must cache TTL be bounded?
28. Are `active:false` and an HTTP 503 AS outage the same state?
29. When a URI change causes errors across the whole API, which HTTP signals should be classified before asking users to log in again?
30. What does MockMvc's `opaqueToken()` test fail to prove about the real introspection URI?
31. Design AS stub tests for four cases: valid token, wrong audience, inactive, and wrong caller credentials.
32. If production is discovered to have sent tokens to an untrusted introspection host, which credential types and copies must be assessed?
33. How do CORS and CSRF relate to a Spring Boot API using Bearer-only tokens?
34. Design a checklist for deploying a new introspection URI to production without leaking secrets and without accepting wrong-audience tokens.
35. If a service migrates from Spring MVC to WebFlux, which token verification and HTTP client components need to be re-evaluated?

**Remember:** In a **Spring Boot Resource Server using opaque access tokens**, configuring **`spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`** determines the **trusted AS endpoint** to which the RS sends tokens for verification via **RFC 7662**. The URI must be the right endpoint, the right environment, over verified HTTPS, and never taken from Client input. The two properties **`client-id`/`client-secret`** normally identify the **RS introspection caller**, not the Client using the API. An `active:true` result must still be bound by **audience, scope, expiry, sender proof, and object/tenant permissions**; AS/credential errors must **fail closed** and never be turned into active tokens. Test with an **AS stub through the real filter chain**, monitor latency/revocation/caching, and protect raw tokens/secrets from logs/traces.

## References

- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
