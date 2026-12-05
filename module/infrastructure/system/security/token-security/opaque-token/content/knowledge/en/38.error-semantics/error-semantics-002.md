# 403 Forbidden

> **Chapter:** Error semantics  
> **Lesson:** 403 Forbidden  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Master the meaning of **HTTP 403 Forbidden** at the Resource Server (RS), specifically the OAuth 2.0 Bearer token **insufficient_scope** error per RFC 6750; distinguish 403 from 400, 401, 404, 429, and infrastructure errors when Authorization Server (AS) introspection is unavailable. Know how to verify scope, audience, tenant, role, and object ownership of an opaque access token, handle WWW-Authenticate, implement Spring Security, and test to avoid both **granting wrong permissions** and **semantically wrong error responses**.

## 1. Why understand 403 in an opaque token system?

A Resource API receives an opaque access token:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The RS usually cannot decode an opaque access token itself to extract claims like when handling a self-verifying JWT. The RS calls the **Token Introspection Endpoint** per RFC 7662. The AS may return:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

The token is active and has the **orders:read** scope, yet if the Client requests the **orders:cancel** action, the required permission is not granted. **A valid token does not mean every operation is allowed**.

~~~text
Token: active=true, aud=orders-api, scope=orders:read
Request: POST /orders/123/cancel
Required scope: orders:cancel

Result:
  Token validation succeeds.
  Authorization fails.
  HTTP 403 Forbidden is appropriate for insufficient_scope.
~~~

Key point: 403 does not necessarily prove a token was authenticated beforehand. HTTP 403 can also come from a WAF, IP allowlist, or CSRF. You must know **which layer** rejected the request.

### 1.1. Safety objectives

- Do not treat active=true as permission on every endpoint.
- Do not use 403 to mask an invalid token or an AS outage.
- Do not call it missing scope when the real cause is wrong tenant/object owner.
- Do not leak raw tokens, sensitive scopes, or tenant/object metadata through errors.
- Help the Client distinguish between needing to log in, request permission, fix the request, or handle a temporary outage.

## 2. HTTP 403 per RFC 9110

According to **RFC 9110 §15.5.4**, 403 Forbidden means the server understood the request but **refuses to fulfill it**. The server may explain the reason, but is not required to disclose sensitive information.

### 2.1. 403 scenarios

A request can be rejected because:

1. The token is valid but lacks permission to access the resource.
2. A user belongs to organization Alpha but requests Beta's data.
3. A user has permission to view a list but not sensitive records.
4. A Client is prohibited from exporting by business policy.
5. Gateway/WAF/IP policy rejects the request.
6. CSRF protection rejects an operation in a session/cookie flow.

Among these, **only the case where a Bearer token lacks an OAuth scope** directly corresponds to RFC 6750's **insufficient_scope** error; this error code should not be attached arbitrarily to every 403.

### 2.2. 404 may be used to conceal a resource

RFC 9110 allows using 404 Not Found instead of 403 if you want to hide the existence of a resource.

~~~text
GET /tenants/beta/orders/987

Verified caller belongs to tenant alpha.
Order 987 belongs to tenant beta.

Response option A: 403 Forbidden
Response option B: 404 Not Found, to avoid object enumeration

Both require:
  no beta data disclosure;
  no successful business operation;
  stable, deliberate authorization policy.
~~~

Not every denial should be converted to 404; this is a domain/API design decision and needs testing against side-channel enumeration.

### 2.3. 403 is not token expiration

An expired/revoked access token usually takes the **401 invalid_token** branch on a Bearer Resource API. Returning 403 for an expired token makes it hard for the Client to know whether it should acquire a new token.

## 3. RFC 6750: insufficient_scope and HTTP 403

**RFC 6750 §3.1** defines the Bearer error **insufficient_scope** for requests requiring higher privileges than the access token provides. The RFC recommends (SHOULD) the RS use **HTTP 403 Forbidden**.

Example token:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Endpoint:

~~~text
POST /orders/123/cancel
requires SCOPE_orders:cancel
~~~

Typical response:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
Content-Length: 0
~~~

### 3.1. Suggested scope may appear in the challenge

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

The **scope** attribute in the challenge is optional. Only disclose required scopes if permitted by API policy. Do not expose the entire secret admin/tenant permission matrix to arbitrary callers.

### 3.2. Distinguishing invalid_scope and insufficient_scope

| OAuth error | Where commonly seen | Interpretation |
|---|---|---|
| **invalid_scope** | AS authorization/token endpoint | The scope requested by the Client is invalid or not permitted |
| **insufficient_scope** | RS protected resource | The presented access token lacks sufficient privileges to perform the request |

Do not turn an AS token endpoint response into an RS Bearer challenge or vice versa.

### 3.3. Must verify the token before concluding insufficient scope

A fake, inactive, expired, or wrong-resource-audience token is not yet a valid access token at orders-api. Do not synthesize an untrusted principal and report insufficient scope. **Authentication must have a trusted basis before authorization is evaluated**.

## 4. HTTP status decision flow in a Resource Server

~~~mermaid
flowchart TD
    A["Protected API request"] --> B{"Bearer credential present and usable?"}
    B -->|"Missing"| C["401: Bearer challenge"]
    B -->|"Malformed Bearer usage"| D["400: invalid_request as applicable"]
    B -->|"Provided"| E["Trusted AS introspection or verified cache"]
    E --> F{"Validation outcome"}
    F -->|"inactive/expired/revoked/wrong resource"| G["401 invalid_token"]
    F -->|"AS unavailable / timeout"| H["Fail closed; infrastructure error policy"]
    F -->|"Verified active access token"| I["Authenticated principal"]
    I --> J{"Required scope present?"}
    J -->|"No"| K["403 insufficient_scope"]
    J -->|"Yes"| L{"Tenant, object owner, business policy allowed?"}
    L -->|"No"| M["403 Forbidden or conceal with 404"]
    L -->|"Yes"| N["Process authorized operation"]
~~~

The diagram depicts a typical architecture; **it does not claim Spring Security returns every status like this by default**. HTTP mapping, authentication entry point, and handlers depend on the version/configuration.

### 4.1. Authentication and authorization are different

**Authentication**: whether the token is verified by the AS/RS into a trusted identity/grants?

**Authorization**: whether that identity/grants is permitted to perform a specific action on a specific resource?

### 4.2. active=true still needs aud, exp, and token class

If the AS returns active=true for a payments-api token yet orders-api receives the token, an audience/resource policy must be enforced. A token meant for another API must not become a qualified principal merely because it is active.

### 4.3. Authorization has multiple layers

HTTP scope check → method permission → tenant check → object ownership/data classification. Allowing at one layer does not remove the requirements of the remaining layers.

## 5. Table of 400, 401, 403, 404, 429, and 5xx

| Scenario | Typically appropriate status | Explanation |
|---|---|---|
| Protected API missing Bearer token | 401 | Authentication challenge |
| Token wrong/inactive/revoked/expired | 401 | Bearer invalid_token |
| Token wrong audience/not accepted at RS | 401 per invalid-token policy | Credential unusable for this resource |
| Bearer used in malformed way or multiple methods simultaneously | 400 in invalid_request cases per RFC 6750 | Wrong request representation |
| Valid token lacking OAuth scope | 403 | Bearer insufficient_scope |
| Valid token, role/tenant/object policy denies | 403 or 404 | Domain authorization denial |
| CSRF, WAF, IP deny | 403 may occur | Not necessarily OAuth |
| Rate limit | 429 common | Too Many Requests, not missing scope |
| AS introspection timeout or 5xx | 5xx/503 per application policy | Validation unavailable, fail closed |
| Business database outage | 5xx | Not missing permission |
| AS introspection endpoint returns 401/403 to RS caller | Internal RS–AS failure | Do not infer Client lacks OAuth scope |

### 5.1. 401 needs an appropriate Bearer challenge

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

If a token was presented but invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Per RFC 6750, when a request sends no authentication information at all, the RS typically does not include an error code or detailed error_description.

### 5.2. 403 should not trigger a token refresh loop

A Client seeing 403 should not call the refresh-token endpoint by default and retry infinitely. A new access token with the **same grant/scopes** may still lack permission. Requesting higher privileges requires an appropriate AS flow/policy; the Client must not self-escalate scopes.

### 5.3. 429 and AS unavailable are two different layers

A rate limiter rejecting for exceeding quota does not prove the access token lacks scope. An unresponsive AS also does not prove the token is inactive. Maintain a consistent error taxonomy.

## 6. 403 insufficient_scope vs. 403 domain permission

There are three independent conditions:

~~~text
1. Token valid for orders-api.
2. Token has orders:read scope.
3. User/Client is permitted to read Order 123 in Tenant Alpha.
~~~

### 6.1. Missing scope

~~~text
Token: scope=profile:read
Endpoint: GET /orders/123 requires orders:read

Result:
  authentication succeeds;
  required scope absent;
  403 insufficient_scope appropriate.
~~~

### 6.2. Sufficient scope but wrong tenant

~~~text
Token: scope=orders:read, verified tenant=alpha
Request: GET /tenants/beta/orders/987

Result:
  token can be valid;
  tenant authorization denies;
  403 or concealment 404;
  do not mislabel as missing orders:read scope.
~~~

### 6.3. Sufficient scope and tenant but wrong owner

~~~text
Token: scope=orders:read, sub=user-42, tenant=alpha
Order 123: tenant=alpha, owner=user-99
Rule: owner or delegated reader only

Result:
  domain authorization denies;
  403/404, not necessarily insufficient_scope.
~~~

### 6.4. Scopes can carry granular permissions

An AS may issue scopes such as orders:cancel:own; when a protected route genuinely requires that scope and the token lacks it, insufficient_scope remains appropriate. What matters is **classifying by the failing rule**, not by the habit of "any AccessDeniedException is missing scope."

## 7. WWW-Authenticate of Bearer 403

RFC 6750 describes the Bearer authentication challenge and attributes such as **realm, error, error_description, error_uri, scope**.

### 7.1. Minimal response

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

### 7.2. Can suggest the required scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

Include the required scope only when it is safe and helpful. Do not list internal roles/permission matrices if disclosure increases enumeration risk.

### 7.3. Do not use insufficient_scope for every 403

You should not automatically return Bearer insufficient_scope for cases like:

- CSRF or WAF.
- AS timeout/unavailable.
- Token revoked/expired.
- Wrong audience or token class.
- Object belonging to another tenant while token has the right scope.
- Deliberate concealment policy using 404.

### 7.4. realm is not a tenant ID

Realm helps the Client know the protection space for HTTP authentication; it cannot replace checking the verified tenant scope or audience. Do not use realm to contain raw tokens, internal tenant mappings, or PII.

### 7.5. error_description must be safe

Example:

~~~http
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", error_description="Required permission is not granted"
~~~

Do not echo raw AS responses, bearer tokens, Client secrets, SQL details, internal role hierarchies, or object owners in the description.

### 7.6. 403s without a Bearer challenge

A domain-level 403 can return Problem Details/application body without an insufficient_scope challenge. Header decisions must examine which Bearer authorization rule the request actually hit and what information the Client is permitted to receive.

## 8. HTTP transcripts: four easily confused errors

### 8.1. Missing access token

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

### 8.2. Revoked token

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer <REVOKED_TOKEN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

### 8.3. Token still active but insufficient scope

~~~http
POST /orders/123/cancel HTTP/1.1
Authorization: Bearer <READ_ONLY_TOKEN>

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

### 8.4. Valid token but object not permitted to access

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_VALID_TOKEN>

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.vn/problems/resource-not-found",
  "title": "Not Found",
  "status": 404
}
~~~

404 is a **chosen concealment policy**; a domain service could also choose 403. Whichever code is used, Beta's content/metadata must not leak.

## 9. AS introspection: 403 on which end of the connection?

The Resource Server sends a separate HTTP request to the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**This request is not the request the Client sent to orders-api.** Therefore the AS HTTP response must not be copied verbatim as the RS HTTP status.

### 9.1. active=false is not 403

An AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
~~~

This is a valid response from the introspection endpoint: the token is not active for the caller context. For a protected Resource API receiving that token, the appropriate branch is usually **401 invalid_token**; do not call it insufficient_scope.

### 9.2. active=true but RS lacks scope

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

When the Client calls POST /orders/123/cancel, the RS verifies the token and applies authorization policy; if orders:cancel is needed, missing scope may return **403 insufficient_scope**.

### 9.3. AS returns 401 to the RS caller itself

If RS introspection credentials are wrong, the AS may reject the request at its endpoint:

~~~text
RS -> AS: POST /introspect, bad RS caller credential
AS -> RS: 401 Unauthorized
~~~

It **does not** prove the access token presented by the end-user is revoked. This is an **RS–AS integration identity/configuration** error, requiring alerting and fail closed.

### 9.4. AS returns 403 to the RS caller itself

An AS may indicate the RS caller is authenticated but not permitted to use the endpoint or introspect that token type. This HTTP 403 also belongs to the **RS → AS** boundary, not Bearer insufficient_scope on the protected API.

### 9.5. Do not relay the AS error body to the Client

The AS may send information about authentication method, Client ID, internal routing, or endpoint configuration. Do not return the raw body to external Clients and do not log raw credentials.

### 9.6. token_type_hint is not proof

The value token_type_hint=access_token is a **hint** in the introspection request. The RS/AS must ensure refresh tokens, authorization codes, or ID tokens are not accepted as access tokens merely because of this parameter.

## 10. Spring Security Servlet: where do errors arise?

Spring Security Resource Server using opaque tokens typically has these components:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant Z as HTTP/Method Authorization
    participant D as Domain Policy
    C->>F: Authorization Bearer token
    F->>I: introspect(rawToken)
    I->>A: HTTPS introspection
    A-->>I: active + metadata
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>Z: Verified Authentication with SCOPE_ authorities
    alt HTTP scope fails
        Z-->>C: 403 insufficient_scope where applicable
    else Scope passes
        Z->>D: Domain operation
        alt Tenant/ownership denies
            D-->>C: 403 or 404
        else Allowed
            D-->>C: Authorized result
        end
    end
~~~

### 10.1. Classes in Spring

| Component | Function |
|---|---|
| BearerTokenAuthenticationFilter | Reads Bearer access token, authenticates request |
| OpaqueTokenIntrospector | Verifies token/reads metadata from AS or verified cache |
| SpringOpaqueTokenIntrospector | A standard introspection implementation depending on Spring version |
| OAuth2AuthenticatedPrincipal | Verified attributes and GrantedAuthorities |
| BearerTokenAuthentication | Authentication representing an authenticated Bearer request |
| SecurityFilterChain | Rules protecting HTTP paths/methods |
| AuthorizationManager | Evaluates permissions at the HTTP boundary |
| @PreAuthorize / method security | Rules for Java methods |
| AuthenticationEntryPoint | Responds with authentication challenge |
| AccessDeniedHandler | Handles authorization denial |
| Domain permission service | Tenant, owner, record, business conditions |

### 10.2. SCOPE_ authorities

Spring Resource Server typically converts scopes into GrantedAuthority with the SCOPE_ prefix:

~~~text
Introspection scope = "orders:read profile:read"

Authorities:
  SCOPE_orders:read
  SCOPE_profile:read
~~~

If configured with .hasAuthority("SCOPE_orders:cancel"), a principal with the scopes above will fail the requirement.

### 10.3. Role of AuthenticationEntryPoint

When a protected request is unauthenticated or credentials are invalid, the Bearer authentication entry point/challenge typically leads to **401**. It should not diagnose missing scope before a verified principal exists.

### 10.4. Role of AccessDeniedHandler

For an authenticated principal not granted permission, AccessDeniedHandler usually returns **403**. Spring Security provides **BearerTokenAccessDeniedHandler** to support Bearer error semantics.

**Subtlety:** The default handler may express a denied request of an authenticated OAuth2 Bearer principal as **insufficient_scope**, even when the actual business reason is owner/tenant policy. If the API needs accurate classification, you must build a separate domain error path and test HTTP headers end-to-end rather than assuming every AccessDeniedException is always a scope error.

### 10.5. Do not assume exceptions always go through ControllerAdvice

An exception thrown by an authentication filter may be handled by the security machinery before the controller. @ControllerAdvice is not guaranteed to catch those errors. Test with MockMvc or HTTP integration on the exact Spring version.

## 11. SecurityFilterChain: 403 due to missing SCOPE_ authority

An illustrative Spring MVC configuration:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authz -> authz
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

### 11.1. Reading the rule accurately

- GET /orders/**: requires SCOPE_orders:read.
- POST /orders/*/cancel: requires SCOPE_orders:cancel.
- Remaining requests: authenticated, but without specific per-operation rules yet.

**This example only illustrates semantics.** In production, you must check all routes, other HTTP methods, pattern matching, URL canonicalization, precedence, and fallback authorization. An anyRequest().authenticated() rule is insufficient for sensitive operations needing dedicated scopes.

### 11.2. If the token only has orders:read

~~~text
Request: POST /orders/123/cancel
Token active: yes
Token audience: orders-api
Authorities: SCOPE_orders:read

Required: SCOPE_orders:cancel

Expected: Denied; 403, with Bearer insufficient_scope behavior if handler configured.
~~~

### 11.3. Do not misplace permitAll

If an earlier filter chain or .permitAll() matcher applies to the cancel endpoint, the HTTP scope rule might not run. Integration tests with a raw Bearer header and a missing-scope token are needed.

### 11.4. Do not add permissions from untrusted tokens

Do not construct SCOPE_orders:cancel from the URL, X-Scope header, or subject name. Authorities must originate from **verified AS introspection metadata** or trusted policy mapping.

### 11.5. HTTP method matching

GET and POST on the same path can have different permission requirements; review PUT/PATCH/DELETE/OPTIONS/HEAD. A route not matching a matcher might only require authenticated even for a sensitive business operation.

### 11.6. CSRF/CORS can make status confusing

If the application uses browser cookies/sessions, CSRF policy must be evaluated. A 403 from CSRF is not a missing OAuth scope. CORS preflight may be blocked by the browser/gateway; frontend error messages are not necessarily an HTTP 403 caused by bearer authorization.

## 12. Method Security: checking permissions right before the action

HTTP route authorization protects the entry point, but domain operations can be invoked across multiple paths, events, or internal code. Spring method security provides an additional layer of defense.

### 12.1. Enable method security

~~~java
package example.orders.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodAuthorizationConfiguration {
}
~~~

### 12.2. Method requiring scope

~~~java
import org.springframework.security.access.prepost.PreAuthorize;

@Service
public class OrderCancellationService {

    @PreAuthorize("hasAuthority('SCOPE_orders:cancel')")
    public void cancelOrder(long orderId) {
        // Cần kiểm thêm ownership và business state trước khi ghi DB.
    }
}
~~~

Imports @Service from Spring Framework. Code is a guiding skeleton, not a complete business implementation.

### 12.3. Permissions at the method and domain layers

You can use:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:cancel') and "
  + "@orderAuthorization.canCancel(authentication, #orderId)"
)
public void cancelOrder(long orderId) {
    // Cancel only after authorization.
}
~~~

**orderAuthorization** is a project-defined application bean. It must use verified actor/tenant context and real data; do not trust the requested orderId as proof of ownership.

### 12.4. Why might @PreAuthorize not run?

- @EnableMethodSecurity was not enabled.
- Self-invocation within the same bean bypasses the Spring AOP proxy in proxy-based configurations.
- The method is not called through the proxy as expected.
- A custom method security setup alters semantics.
- Tests call a business helper directly without crossing the authentication boundary.

Do not assume an annotation guarantees enforcement without actually testing it.

### 12.5. How to classify denial

If the scope check fails, insufficient_scope is reasonable. If domain policy denies because the order belongs to someone else, prefer an appropriate domain 403/404 instead of emitting scope="orders:cancel", which misleads callers into thinking requesting more scope would resolve it.

## 13. Data objects and tenants: 403 cannot rely on scope alone

A token has:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "tenant_id": "alpha",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Client calls:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_TOKEN>
~~~

The AS may return active=true because the Alpha token is valid, but the RS must reject Beta's resource.

### 13.1. Three data sources

| Value | Source | Meaning |
|---|---|---|
| Verified tenant_id | Trusted AS/RS policy | Which tenant grant the actor holds |
| Requested tenant | URL/route/header | Which tenant the request targets |
| Object tenant_id | Database authoritative row | Which tenant the data actually belongs to |

### 13.2. Check both requested tenant and object tenant

~~~java
String verifiedTenant =
    (String) principal.getAttribute("tenant_id");

if (!verifiedTenant.equals(requestedTenant)) {
    throw new AccessDeniedException("Tenant mismatch");
}

Order order = orderRepository
    .findByIdAndTenantId(orderId, verifiedTenant)
    .orElseThrow(OrderNotFoundException::new);

orderAuthorization.requireCanRead(actor, order);
~~~

This is domain-layer pseudocode; types OrderRepository, actor, orderAuthorization, OrderNotFoundException belong to the application.

### 13.3. Querying by ID alone is wrong

~~~java
Order order = orderRepository.findById(orderId).orElseThrow();
return order;
~~~

If the API only checked scope beforehand, an Alpha user could read a Beta order by guessing its ID. This is the **Broken Object Level Authorization (BOLA)** vulnerability.

### 13.4. When to return 404 instead of 403?

When hiding the existence of another tenant's orders, the application may choose 404. However, response schemas, logging, and timing behavior must be consistent to reduce object enumeration. Do not disclose owner/tenant in error_description.

### 13.5. Do not infer tenant from Client ID

client_id is not equivalent to tenant_id, especially for a Shared OAuth Client. Custom tenant_id is only valid if verified by the AS/RS from trusted registration/membership policy.

## 14. Scope checks: exact match and least privilege

An OAuth scope is a string representing granted permissions per the AS–RS contract. It has no automatic hierarchy unless the application **explicitly defines and checks one**.

### 14.1. Examples

~~~text
orders:read
orders:write
orders:cancel
orders:export
orders:admin
~~~

Each scope can represent a different action. Do not assume orders:write includes orders:cancel or orders:admin.

### 14.2. Prefix matching bug

Wrong:

~~~java
boolean allowed = authorities.stream()
    .anyMatch(a -> a.getAuthority().startsWith(
        "SCOPE_orders:"));
~~~

In that case, any orders:read could pass a route that actually needs orders:cancel because the logic is overly broad.

Better when policy requires an exact scope:

~~~java
boolean allowed = authorities.stream()
    .anyMatch(a -> "SCOPE_orders:cancel"
        .equals(a.getAuthority()));
~~~

### 14.3. Do not coerce scopes into ROLE_ADMIN

A buggy mapper might produce ROLE_ADMIN if it sees the word orders or a client_id containing admin. Mapping from scopes to application permissions must use an **exact allowlist** and a verified source to prevent privilege escalation.

### 14.4. Scope in AS response may be missing

If the introspection response has active=true without scope, Spring may create no SCOPE_ authorities. Protected scope guards will deny; however, if the AS–RS contract mandates scope metadata, missing metadata can be treated as a token failing the profile at the authentication stage. Choose clear semantics and test; never grant all scopes by default.

### 14.5. Multiple scopes

~~~text
scope = "orders:read orders:cancel"
~~~

An endpoint check is usually **required scope present**; if an endpoint requires all scopes, the logic must enforce **AND**, not accidentally OR. Spring expression/AuthorizationManager semantics must be verified in tests.

## 15. Spring Security error handlers

Spring Security provides classes related to Bearer error semantics:

- **BearerTokenAuthenticationEntryPoint**: authentication challenge when Bearer credentials are invalid/missing.
- **BearerTokenAccessDeniedHandler**: authorization denial, supporting insufficient_scope semantics when appropriate for an authenticated OAuth2 principal.

### 15.1. Reference configuration

~~~java
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;

http
    .exceptionHandling(errors -> errors
        .authenticationEntryPoint(
            new BearerTokenAuthenticationEntryPoint())
        .accessDeniedHandler(
            new BearerTokenAccessDeniedHandler()))
    .oauth2ResourceServer(oauth2 -> oauth2
        .opaqueToken(Customizer.withDefaults()));
~~~

This is a **configuration snippet inserted into an HttpSecurity builder**, not a complete bean/configuration. Actual behavior depends on Spring Security version, config order, and multiple SecurityFilterChains.

### 15.2. By default, not every 403 is missing scope

A denial from business policy can share the same exception family as a scope denial. **BearerTokenAccessDeniedHandler may emit insufficient_scope when detecting an OAuth2 authenticated context**, so if you want to accurately describe a domain cause, you need custom handling/typed domain exceptions or a dedicated 404 concealment decision.

Do not rely solely on the AccessDeniedException class to infer which rule failed.

### 15.3. AuthenticationEntryPoint cannot fix missing permissions

Turning 403 into 401 so the Client logs in again will not fix permissions not granted by the AS. A Client using a new token with the same grant may still lack the scope.

### 15.4. 403 body can be generated by another layer

Nginx/Ingress/WAF, Spring CSRF, ControllerAdvice, and domain policy can each produce different 403s. Collect correlation IDs and denial-source telemetry to debug; do not guess from the HTTP status alone.

### 15.5. Do not wrap every exception into AccessDeniedException

An AS outage, bad introspection caller credentials, or DB failure is not a role/scope denial. Turning them into AccessDeniedException makes callers see a semantically wrong 403 and suppresses operational alarms.

## 16. Classifying authorization denials with explicit types

An application can use **typed denial reasons** to ensure tenant/owner denials are not accidentally called insufficient_scope.

### 16.1. Decision model

~~~java
public enum AuthorizationDenialReason {
    MISSING_REQUIRED_SCOPE,
    TENANT_NOT_ALLOWED,
    OBJECT_NOT_OWNED,
    BUSINESS_POLICY_DENIED
}
~~~

### 16.2. Processing flow

~~~text
Check token validity via trusted delegate.
Check required SCOPE_ authority.
  If missing -> MISSING_REQUIRED_SCOPE
Check verified tenant membership.
  If denied -> TENANT_NOT_ALLOWED
Check resource owner/role and business state.
  If denied -> OBJECT_NOT_OWNED / BUSINESS_POLICY_DENIED
If all pass -> Execute operation.
~~~

### 16.3. Mapping to responses

| Reason | External HTTP behavior |
|---|---|
| MISSING_REQUIRED_SCOPE | 403 + Bearer insufficient_scope when applicable |
| TENANT_NOT_ALLOWED | 403 or concealment 404, do not leak membership |
| OBJECT_NOT_OWNED | 403 or concealment 404 |
| BUSINESS_POLICY_DENIED | 403 when truly forbidden; may use another domain code per contract |
| VALIDATION_UNAVAILABLE | Does not belong to authorization enum, fail closed and infrastructure error |
| INVALID_ACCESS_TOKEN | Authentication failure 401, does not belong to authorization enum |

### 16.4. Not necessary to pass the reason to the Client

Internally, the service can record the enum for audit/metrics; externally it may return only a neutral message. Information such as "this order belongs to user-99 of tenant Beta" should not appear in the response to caller Alpha.

### 16.5. Avoid conflating operational state errors with permissions

An operation that cannot be executed due to business state (e.g., an already canceled order) may belong to **409 Conflict**, not necessarily 403. Choose statuses according to the actual HTTP/domain contract, avoiding a catch-all 403.

## 17. JSON error response: Problem Details and no-store

An API may use [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) to standardize errors.

### 17.1. 403 domain denial

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-77ad

{
  "type": "https://api.example.vn/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "instance": "/requests/req-77ad"
}
~~~

This is an illustrative response. Do not place sensitive internal information into the instance URL or type URI.

### 17.2. 403 OAuth insufficient_scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.vn/problems/insufficient-scope",
  "title": "Insufficient permission",
  "status": 403
}
~~~

You can combine an OAuth challenge with a JSON body per the API contract. **Challenge semantics must be consistent with the body**; do not put error="invalid_token" in the header and status 403 insufficient_scope in the body.

### 17.3. 403 response caching

Authorization decisions and protected resource errors often contain metadata that differs per caller. Use **Cache-Control: no-store** or an appropriate response caching policy to prevent shared proxies from returning one user's cached 403/200 to another user.

Also distinguish **HTTP response caching** from **introspection-result caching**: one caches Resource API responses, while the other caches AS-verified token state. TTLs and cache keys of the two layers differ.

### 17.4. Do not use the 403 body to leak sensitive scopes

Do not return full token metadata, user roles, tenant membership, object owners, or an AS internal policy snapshot. Callers should only receive what they need to handle the error safely.

### 17.5. Correlation ID is not a credential

Use a random request/trace ID independent of the raw access token. Do not use a token suffix/fingerprint as a public X-Request-ID because it can be unintentionally correlated.

## 18. Dedicated domain denial pattern to avoid misreporting missing scope

In Spring MVC, you can use a **typed domain exception** to select a dedicated response when the token and scope are verified, yet access to a specific object is denied.

### 18.1. Typed exception

~~~java
package example.orders.api;

public final class OrderNotAccessibleException
        extends RuntimeException {

    public OrderNotAccessibleException() {
        super("Requested order is not accessible");
    }
}
~~~

Do not pass the object owner, another user's tenant, or the token into the exception message.

### 18.2. Domain service binds tenant before reading

~~~java
package example.orders.domain;

import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository repository;
    private final OrderAuthorizationPolicy policy;

    public OrderQueryService(
            OrderRepository repository,
            OrderAuthorizationPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    public OrderView getOrder(
            VerifiedActor actor,
            String requestedTenant,
            long orderId) {

        if (!actor.canActInTenant(requestedTenant)) {
            throw new OrderNotAccessibleException();
        }

        Order order = repository
            .findByIdAndTenantId(orderId, requestedTenant)
            .orElseThrow(OrderNotAccessibleException::new);

        if (!policy.canRead(actor, order)) {
            throw new OrderNotAccessibleException();
        }

        return OrderView.from(order);
    }
}
~~~

Types OrderRepository, VerifiedActor, Order, OrderView, and OrderAuthorizationPolicy are **application-defined**. The example shows domain rules, not built-in Spring classes.

### 18.3. Mapping 404 object concealment in the controller layer

~~~java
package example.orders.api;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderErrorAdvice {

    @ExceptionHandler(OrderNotAccessibleException.class)
    ResponseEntity<ProblemDetail> concealedOrder(
            OrderNotAccessibleException failure) {

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Not Found");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

### 18.4. Why not use AccessDeniedException for everything?

If Spring Security catches AccessDeniedException and uses **BearerTokenAccessDeniedHandler**, the 403 response may carry insufficient_scope whenever an authenticated OAuth2 principal is present. For domain object concealment, a **typed domain exception + 404** can better express a policy of not disclosing object existence.

### 18.5. Limitations

This handles exceptions **arising inside MVC/domain invocation**. Errors in BearerTokenAuthenticationFilter and the HTTP authorization filter still have their own security entry points/handlers. Do not claim @RestControllerAdvice automatically covers all paths.

### 18.6. When choosing 403 instead of 404

If the app needs an explicit domain 403, you can write a **dedicated DomainForbiddenException** and a similar 403 Problem Details mapping. Do not attach an OAuth insufficient_scope header unless scope is genuinely missing. Test exact status and headers through the filter chain.

## 19. Introspection outage: why not return 403?

A request carrying a Bearer token may **not yet be verified**, rather than lacking permission.

### 19.1. AS slow or timing out

~~~text
Client -> orders-api: Bearer T
orders-api -> AS introspection: timeout
orders-api: no verified state for T
~~~

Wrong:

~~~java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    throw new AccessDeniedException("No permission");
}
~~~

It causes infrastructure errors to be reported as a domain 403, masking the AS status and potentially making Clients request permissions in the wrong direction.

### 19.2. Also must not return a fallback principal

More dangerous:

~~~java
catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback-user",
        Map.of("sub", "fallback-user"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

This is an **authentication bypass**, especially when an attacker can trigger an AS outage or send a fake token.

### 19.3. A proper classification

| Scenario | Security conclusion |
|---|---|
| AS confirms active=false | Credential invalid |
| AS confirms active=true + valid profile | Can create trusted principal |
| AS returns 401/403 to RS caller | RS integration credential/policy issue |
| AS 429/5xx | Dependency unavailable or rate-limited |
| AS timeout/TLS fail/malformed response | Insufficient evidence to verify new token |
| Local Bulkhead full | No capacity to verify new token |

**No unavailable case may infer active=true.** Yet unavailable is also not proof that the token is inactive.

### 19.4. HTTP 503 is an API option that requires configuration

An RS can design HTTP 503 when introspection is unavailable, along with non-sensitive Problem Details and Retry-After if justified. **Spring Security does not guarantee returning 503 automatically** for every exception from the introspector. It must be implemented at the right authentication filter/error boundary and integration-tested.

### 19.5. Unexpired cached verified entry?

An RS may use an **unexpired verified positive cache entry** within an approved risk budget. Once the entry passes TTL, it must not be extended just because the AS is slow. Revocations and scope changes can make an entry stale within the accepted TTL.

### 19.6. Do not turn AS errors into scope denied

If a Client sees 403 insufficient_scope when the AS is down, automation may prompt users to request higher privileges and increase load. Keep metrics/challenge taxonomy accurate.

## 20. Cached introspection and 403 semantics

Caching opaque introspection reduces remote calls, but authorization outcomes can change over time.

### 20.1. A dangerous example

~~~text
t0:
  Token T active=true.
  scope=orders:cancel.
  RS caches principal for 30 seconds.

t5:
  AS revokes T or removes its grant.

t10:
  RS cache hit.
  Cached scope still orders:cancel.
~~~

If the RS keeps using the cached principal, there is a **revocation/authorization lag** within the TTL. No 403 header adjustment can fix a stale cache.

### 20.2. TTL must have a hard bound

~~~text
positive_cache_ttl = max(0, min(
    configured_positive_ttl,
    exp - now - safety_margin,
    revocation_lag_budget
))
~~~

Thresholds are determined by the risk/security profile; there is no fixed OAuth TTL.

### 20.3. Cache key must not be by sub or client_id

Two access tokens for the same user/Client can have different scopes, audiences, and tenants. If principals are cached by subject, a read-only token could borrow cancel rights from another token.

A conceptually safe structure:

~~~text
fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

key = encode_unambiguously(
    trusted_issuer_id,
    introspection_caller_identity,
    resource_audience,
    policy_version,
    fingerprint
)
~~~

Do not log the raw token/HMAC secret. Do not let a single subject represent all tokens.

### 20.4. Policy changed while cache retains old authorities

If the application changes a rule from SCOPE_orders:write to SCOPE_orders:cancel, a cached principal mapped under the old rule might still hold PERM_ORDER_CANCEL. You must invalidate/version the cache or re-map per the new policy on each request.

### 20.5. Do not cache HTTP 403 under the wrong identity

A shared proxy must not return user-42's cached 403 to user-99 when authorizations differ. Separate **HTTP response cache** from **verified introspection cache**; maintain separate Cache-Control/no-store and key policies.

### 20.6. Failed introspection is not negative caching by default

An AS timeout should not be negative-cached as active=false. If short-lived caching of invalid tokens is desired, base it only on an **authoritative inactive result**, with bounded capacity and without letting floods of random tokens cause memory DoS.

## 21. Multi-tenant: 403 for another tenant's resource

A token with sufficient OAuth scope does not grant rights across all tenants:

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Client:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_VALID_TOKEN>
~~~

### 21.1. Three values that must not be mixed

- **Verified tenant grant**: trusted AS/RS policy source.
- **Requested tenant**: path/host/header is the target, not proof.
- **Object tenant**: actual data in the DB.

### 21.2. Branches

~~~text
Verified tenant = alpha
Requested tenant = beta
=> Deny: 403 or conceal 404.

Verified tenant = alpha
Requested tenant = alpha
Order 987 belongs to beta
=> Deny by tenant-filtered query, often 404.

Verified tenant = alpha
Requested tenant = alpha
Order 123 belongs to alpha, owner=user-99
=> Need per-object ownership/delegation policy.
~~~

### 21.3. Why does the right scope still get 403?

The orders:read scope only indicates the token has read privileges as defined by AS/RS; it does not confirm the user owns every order. The API must check BOLA/IDOR.

### 21.4. Do not use X-Tenant-ID as a grant

~~~http
X-Tenant-ID: beta
~~~

A client-supplied header can select a target, but does not verify membership. If the Gateway issues a trusted header, the backend must protect against spoofing, require authenticated transport, and block direct bypass.

### 21.5. 403 must not leak tenant membership

Do not return: "This order exists in Beta and belongs to user-99". Return neutral information and store detailed reasons in an access-controlled audit log.

## 22. DPoP and mTLS: missing proof is not missing OAuth scope

An access token may be **sender-constrained** rather than plain Bearer.

### 22.1. DPoP-bound access token

~~~http
GET /orders/123 HTTP/1.1
Authorization: DPoP <DPOP_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

Per RFC 9449, the RS needs to check signature, public key thumbprint, htm/htu/ath, iat, jti, nonce/replay policy, and binding to the token.

### 22.2. Do not confuse proof failure with insufficient_scope

If the token has orders:read yet the DPoP proof is wrong/missing, **sender possession has not been proven**. This is an authentication/proof problem, not missing scope. RFC 9449 has its own error/challenge semantics and must not arbitrarily return 403 insufficient_scope.

### 22.3. mTLS-bound token

If the token has cnf.x5t#S256, the RS must match the certificate presented on the trusted TLS connection. Do not use a cached introspection principal as proof that the new Client possesses the certificate.

### 22.4. Cached active=true does not bypass proof

Every new request requires its own proof/connection binding. Do not downgrade a token to Bearer semantics just because of a cache hit.

### 22.5. Client authentication differs from token binding

A Client using mTLS/private_key_jwt at the AS token endpoint **does not automatically** receive an mTLS-bound/DPoP-bound access token at the RS. The token profile must explicitly specify it.

## 23. Gateway, WAF, CSRF, and CORS can also cause 403

A frontend receiving 403 is not necessarily hitting an OAuth scope guard.

### 23.1. Gateway/WAF 403

Infrastructure may block IPs, country restrictions, suspicious payloads, or URI policies before the request reaches Spring Security.

~~~text
Client -> Gateway/WAF [403]
      -> orders-api never receives request
~~~

Do not alter Resource Server scopes when the error originates at the Gateway.

### 23.2. CSRF 403

If a browser calls an endpoint via cookie/session, CSRF protection may return 403 due to a missing/wrong CSRF token. Bearer access token authentication does not dictate all CSRF policies by itself; inspect actual transport (cookie vs. Authorization header) and Spring configuration.

### 23.3. CORS differs from Bearer authorization

Preflight OPTIONS may fail due to misconfigured CORS/Gateway; browsers display CORS errors, sometimes accompanied by 403/4xx from the server. Observe safe network traces and actual responses rather than assuming missing SCOPE_.

### 23.4. Should preflight pass authentication?

CORS preflight requests usually do not carry Bearer credentials like application requests. Configure CORS processing at the appropriate layer so preflight is not challenged in a way browsers cannot satisfy, while **never letting a preflight rule become permitAll for business requests**.

### 23.5. Reverse proxy rewrite and path rules

If the Gateway rewrites /api/orders to /orders, and Spring security matchers are not updated, a route can be denied 403 or bypass permissions. Test the external URL path through the Gateway rather than only direct localhost calls.

### 23.6. Diagnose by request ID

Attach a correlation ID and a **deny_source** metric at Gateway, authentication, HTTP authorization, and domain policy. Do not put raw Authorization into traces/logs.

## 24. What should the Client do on 403?

An OAuth Client should act based on **HTTP status + Bearer error code + API error contract**, not status code alone.

### 24.1. General handling rules

| Response | Generally appropriate action |
|---|---|
| 401 invalid_token | May use bounded refresh flow if Client is entitled; do not retry infinitely |
| 401 missing token | Run appropriate authentication/challenge flow |
| 403 insufficient_scope | Inform user of insufficient permissions; request scope only via authorized/consent flow |
| 403 domain denial | Do not retry the same request infinitely; show denied/hide resource |
| 404 concealment | Do not attempt to enumerate resource IDs |
| 429 | Back off per Retry-After/rate policy |
| 503 auth unavailable | Bounded retry/jitter if idempotency allows; do not auto-refresh token as if expired |

### 24.2. Do not auto-refresh tokens on 403

A new access token with the same scopes will typically still lack permission. Refreshing on 403 can trigger a retry/login storm.

### 24.3. Do not request higher scopes without authorization

The Client can only request scopes; **the AS decides whether to grant or deny** based on registration, user consent, admin approval, and grants. Do not inject SCOPE_orders:cancel into HTTP headers/claims.

### 24.4. Handling business retries

For POST/DELETE or operations with side effects, automatic retries can duplicate transactions. If an API needs retry after a transient 503, use idempotency keys/domain semantics, bounded attempts, and a total deadline.

### 24.5. UI messaging should differ

- Missing scope: "Your account or app has not been granted permission to perform this action."
- Forbidden resource: "Unable to access the resource."
- AS unavailable: "Temporarily unable to verify access permissions."

Do not display raw role/tenant mappings or AS stacktraces.

## 25. Example JavaScript Client handling 403 properly

This is illustrative application logic, not tied to a specific SDK.

~~~javascript
async function callOrdersApi(accessToken, orderId) {
  const response = await fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  });

  if (response.ok) {
    return await response.json();
  }

  const challenge = response.headers.get("WWW-Authenticate") || "";

  if (response.status === 401) {
    // Do not blindly refresh forever.
    throw new Error("Authentication required or token invalid");
  }

  if (response.status === 403) {
    // Challenge is illustrative; a robust parser must follow RFC grammar.
    if (challenge.includes('error="insufficient_scope"')) {
      throw new Error("Your app lacks the required granted scope");
    }
    throw new Error("Access to this resource is forbidden");
  }

  if (response.status === 404) {
    throw new Error("Resource not found or inaccessible");
  }

  if (response.status === 429 || response.status === 503) {
    throw new Error("Retry only with bounded backoff and idempotency policy");
  }

  throw new Error("Request failed");
}
~~~

### 25.1. Challenge parsing

The includes call in the example is **illustrative**; production needs to parse WWW-Authenticate according to grammar, especially when the response contains multiple challenges, escaping, or different attribute ordering.

#### 25.1.1. Browsers and CORS expose headers

If a JavaScript Client calls a **cross-origin** API, the browser may not allow code to read the **WWW-Authenticate** header unless the CORS response exposes this header via appropriate configuration, e.g., **Access-Control-Expose-Headers: WWW-Authenticate**. Do not assume response.headers.get can return the challenge in every deployment; test actual browsers, CORS credentials policies, and reverse proxies. Exposing the header does not replace authentication/authorization checks and is no reason to put tokens or sensitive info into the challenge.

### 25.2. Do not re-login infinitely

If login/refresh keeps producing a token without the scope, retrying the same action will loop 403. UX needs a permission/consent/admin workflow rather than a silent retry loop.

### 25.3. Do not log tokens

Do not console.log(accessToken), request Authorization headers, bearer challenges with secrets, or full response bodies containing metadata. Tracing/analytics need redaction.

## 26. Observability and incident response for 403

Counting all 403s in a single counter is insufficient for diagnosis.

### 26.1. Safe event schema

~~~json
{
  "event": "resource_access_denied",
  "service": "orders-api",
  "request_id": "req-b93d",
  "http_status": 403,
  "deny_source": "resource_authorization",
  "reason": "missing_required_scope",
  "route_template": "/orders/{id}/cancel",
  "policy_version": "orders-authz-v4"
}
~~~

Do not include raw tokens, Client secrets, entire introspection responses, or full principal attributes. For audits needing subject/tenant IDs, limit retention and enforce RBAC.

### 26.2. Useful metrics

| Metric / signal | Purpose |
|---|---|
| http_403_total by reason | Distinguish scope, tenant, policy, CSRF |
| bearer_insufficient_scope_total | Missing OAuth grants |
| authn_invalid_token_total | AS inactive/expired/revoked, belongs to 401 |
| introspection_unavailable_total | AS 5xx/timeout/TLS errors |
| wrong_audience_total | Token sent to wrong API |
| object_level_denied_total | Ownership/BOLA control |
| tenant_denied_total | Cross-tenant blocked attempts |
| gateway_waf_denied_total | Infrastructure policy |
| client_retry_after_403_total | Detect retry loops |
| scope_policy_version | Track rollout/mapping regressions |

Metric names are suggestions, not guaranteed to exist by default in Spring/Micrometer.

### 26.3. Do not put raw scope lists into metric labels

Required scope names may be finite, but custom tenant IDs, subjects, token fingerprints, or resource IDs often have high cardinality and may be sensitive information. Use outcome enums and route templates.

### 26.4. Alerts when 403 spikes

A 403 spike may be caused by:

- A deploy changing required route scopes.
- Broken AS/RS scope mapping.
- Changed token issuance policy.
- Clients losing scopes during refresh.
- Cached principals holding old authorities.
- WAF/CSRF/Gateway deploy.
- BOLA/tenant enumeration attack.
- Invalid tokens mis-mapped to 403.
- An AS outage converted into AccessDeniedException by a handler.

### 26.5. Short runbook

1. Identify deny_source: Gateway, authentication, HTTP authorization, method, domain.
2. Check type/status/challenge without logging tokens.
3. Measure AS introspection availability and active=false rates.
4. Compare required scopes with verified authorities (in secure diagnostics).
5. Check audience, tenant, and object policies.
6. Check policy version and introspection cache freshness.
7. Reproduce with synthetic test tokens having different scopes.
8. Roll back faulty rules if confirmed; do not bypass authentication.
9. Assess security impact, especially cross-tenant attempts.
10. Record remediation, test coverage, and audit trail.

## 27. Unit tests for classifying scope vs. domain denial

A good test must identify the **exact denial reason**. Asserting HTTP status 403 alone is not enough: 403 can result from CSRF, WAF, endpoint scope, or data ownership.

### 27.1. Check exact scope match

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.junit.jupiter.api.Assertions.*;

class OrdersPermissionTest {

    static boolean hasScope(
            List<? extends GrantedAuthority> authorities,
            String requiredScope) {
        String expected = "SCOPE_" + requiredScope;
        return authorities.stream()
            .anyMatch(a -> expected.equals(a.getAuthority()));
    }

    @Test
    void readScopeDoesNotIncludeCancel() {
        var authorities = List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read"));

        assertTrue(hasScope(authorities, "orders:read"));
        assertFalse(hasScope(authorities, "orders:cancel"));
    }

    @Test
    void similarScopeDoesNotMatch() {
        var authorities = List.of(
            new SimpleGrantedAuthority("SCOPE_orders:cancel-other"));

        assertFalse(hasScope(authorities, "orders:cancel"));
    }
}
~~~

A local predicate test does not verify the AS token yet; it only proves startsWith/contains is not used to over-grant permissions.

### 27.2. Test domain authorization separately

Create a verified Alpha actor with SCOPE_orders:read, while the object belongs to Beta. Assert no Beta object is returned, no side effect occurs, and domain refusal uses 403/404 per policy without confusing it with an invalid token.

### 27.3. Branches to separate

~~~text
Token valid, aud=orders-api, scope=orders:read.

POST cancel:
  Missing orders:cancel -> MISSING_REQUIRED_SCOPE.

GET tenant beta:
  Token tenant alpha -> TENANT_NOT_ALLOWED.

GET tenant alpha, order owned by user-99:
  Caller user-42 -> OBJECT_NOT_OWNED.

AS active=false:
  INVALID_ACCESS_TOKEN, not domain denial.

AS timeout:
  VALIDATION_UNAVAILABLE, not missing scope.
~~~

### 27.4. Mock principals can hide bugs

If every fixture defaults to ROLE_ADMIN, an HTTP route missing policy will still pass tests. Test using **least privilege fixtures** and thorough negative cases.

## 28. MockMvc: distinguishing 401, 403 missing scope, and 403 CSRF

Spring Security Test has the **opaqueToken()** helper to create an Authentication for unit-style authorization tests. This helper **does not automatically call** OpaqueTokenIntrospector or the AS.

### 28.1. Missing Bearer token

~~~java
mvc.perform(get("/orders/123"))
    .andExpect(status().isUnauthorized());
~~~

The result assumes the route is protected and the Spring SecurityFilterChain is wired properly.

### 28.2. Read-only cannot cancel

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

**.with(csrf()) is crucial if CSRF is enabled.** If omitted, you may see 403 **because of CSRF**, not due to missing SCOPE_orders:cancel.

### 28.3. Sufficient scope does not guarantee 200

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:cancel"))))
    .andExpect(status().is2xxSuccessful());
~~~

Condition: the controller/fixtures actually allow cancellation. If the order does not belong to the caller or is already canceled, domain policy may still deny or return 409.

### 28.4. Right scope but wrong tenant

~~~text
Token: tenant=alpha; scope=orders:read.
Request: GET /tenants/beta/orders/987.
Expected: 403 or concealment 404.
Never return beta data.
~~~

The test must construct principal attributes/tenant context matching the AS contract, rather than only attaching an authority and assuming tenant checks ran.

### 28.5. Test 403 due to CSRF separately

Keep a principal with sufficient scope, but omit csrf() in a test for a Servlet app with CSRF enabled on an unsafe method. When 403 is observed, verify the CSRF failure reason. Do not attribute every 403 in POST tests to missing scope.

### 28.6. Challenge and body need accurate semantics

On the Bearer missing-scope path, the test header may contain **error="insufficient_scope"** if the corresponding handler is configured. On domain concealment 404, do not emit a challenge reporting missing scope. Exact behavior depends on Spring version/custom handlers.

## 29. Integration testing with raw Authorization headers

To test token extraction and OpaqueTokenIntrospector, **do not use the opaqueToken() helper as sole proof**. Send real headers through the SecurityFilterChain in tests.

### 29.1. Illustrative MockMvc request

~~~java
mvc.perform(get("/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_READ_TOKEN"))
    .andExpect(status().isOk());
~~~

The test context must have an OpaqueTokenIntrospector test delegate or an AS HTTP stub for the synthetic token. The controller and object authorization fixture must allow GET; do not expect 200 when domain policy denies.

### 29.2. Fixture set to test

~~~text
TEST_READ:
  active=true, aud=orders-api, scope=orders:read, exp=future
  -> GET allowed if domain allows
  -> POST cancel 403 insufficient_scope

TEST_CANCEL:
  active=true, aud=orders-api, scope=orders:cancel, exp=future
  -> POST cancel allowed if domain allows

TEST_INACTIVE:
  active=false
  -> 401 invalid_token

TEST_OTHER_AUD:
  active=true, aud=payments-api
  -> Reject as credential unusable for orders-api

TEST_EXPIRED:
  active=true, exp=now/past
  -> Reject, not insufficient_scope

TEST_AS_TIMEOUT:
  No authoritative response
  -> Fail closed; no trusted principal
~~~

### 29.3. Stub introspector vs. AS integration

Tests using a fake delegate verify Spring bean/filter wiring, but do not prove HTTP TLS, AS caller authentication, timeouts, active=false JSON parsing, or claim conversions. Separate AS HTTP stub/staging tests are needed.

### 29.4. Multiple security chains

If Spring has multiple SecurityFilterChains, a request may match a chain that does not use the custom introspector or lacks the scope guard. Test raw headers across all sensitive external routes, including wrong-scope and wrong-audience cases.

### 29.5. Do not put security test doubles into production

An always-active mock introspector can become an authentication bypass if the test profile is enabled at runtime. Enforce config/build controls and negative tests ensuring production never instantiates fake beans.

## 30. AS HTTP integration and testing error classification

To truly distinguish 401/403, test the AS HTTP responses:

| Introspection outcome | RS expected handling |
|---|---|
| 200 active=true, read-only, correct aud/exp | GET allowed; cancel denied 403 |
| 200 active=true, cancel scope, correct aud/exp | Cancel allowed if domain policy permits |
| 200 active=false | 401 invalid_token |
| 200 active=true but aud=payments-api | Reject token for orders-api |
| 200 active=true but exp before now | Reject invalid credential |
| 200 missing required metadata | Fail closed per AS–RS contract |
| 200 malformed scope type | Do not create fake authorities |
| AS 401 due to wrong RS caller credential | RS–AS integration failure, do not copy as Client 401 |
| AS 403 due to RS caller denied | RS–AS integration failure, not insufficient_scope |
| AS 429/500/503 | Dependency unavailable, fail closed |
| DNS/TLS/timeout/reset | Do not create principal |
| Revoked token after positive-cache TTL | Reject per revocation freshness budget |
| Expired cache entry | Do not use old principal |

### 30.1. Testing timeout beyond HTTP status

When the AS times out, assert:

~~~text
No new authenticated principal.
No controller/domain side effect executed.
No default/fallback user is returned.
No token information is leaked.
No stale cache entry after hard TTL is used.
~~~

Seeing HTTP 503 alone is not enough; you must verify the business path did not execute while lacking verified state.

### 30.2. Token cache tests with a fake clock

Use a fake Clock for exp and a cache Ticker if the implementation supports it, rather than long sleeps. A revoked token might be accepted within the positive-cache TTL per risk budget, but never outside the TTL.

### 30.3. Separate AS caller 401 from RS 401

An AS 401 on the RS caller secret is an integration error; an RS 401 invalid_token to the Client is an end-user credential error. The two paths need separate metrics, logs, and alerts; never log raw credentials.

## 31. Case study 1: Token can read orders but cannot cancel

### 31.1. Mobile app token

The AS issues an opaque access token with verified metadata:

~~~json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Assuming **now < exp** in the environment, the token is valid for reading orders.

### 31.2. Valid GET

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer <READ_ACCESS_TOKEN>
~~~

The RS introspects, checks audience/expiration, then requires SCOPE_orders:read. If the order belongs to the caller/tenant and business rules permit, it can return 200.

### 31.3. POST rejected by scope guard

~~~http
POST /orders/123/cancel HTTP/1.1
Authorization: Bearer <READ_ACCESS_TOKEN>
Content-Type: application/json

{"reason":"duplicate"}
~~~

The route requires SCOPE_orders:cancel. The principal only has SCOPE_orders:read:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

### 31.4. What should the Client NOT do?

- Do not alter the scope in JavaScript and pretend the AS granted it.
- Do not infinitely retry POST with the same token.
- Do not repeatedly refresh the token because of 403.
- Do not move the token to the query string to bypass filters.
- Do not request all sensitive scopes if AS policy prohibits it.

### 31.5. Proper fix

If cancel permission can be granted via consent/admin approval, the Client needs to go through an AS-supported OAuth grant flow. **The AS** checks registration/user permissions and issues a token with the appropriate scope. The RS still must verify ownership/business state of Order 123.

### 31.6. Lesson

**403 insufficient_scope** signals that the token is valid yet **lacks OAuth permissions for the request**. Obtaining the scope still does not guarantee every order can be canceled.

## 32. Case study 2: Valid token used at the wrong tenant

### 32.1. Context

Verified token for Alpha:

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Client attempts:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_ACCESS_TOKEN>
~~~

### 32.2. AS may still return active=true

Introspection answers that the token is still active. It does not necessarily know whether object 987 belongs to Beta or application-level tenant authorization.

### 32.3. Why not return insufficient_scope?

The token already has orders:read. The real error is that **verified tenant alpha is not permitted to access tenant beta's resource**. If the response says orders:read is missing, the Client might try requesting unrelated scopes.

### 32.4. Domain checks both path and row

~~~text
verified tenant = alpha
requested tenant = beta
=> deny

Nếu requested tenant = alpha
nhưng Order 987 row.tenant = beta
=> tenant-filtered lookup denies.

Nếu row.tenant = alpha
nhưng owner khác và policy hạn chế
=> object-level authorization denies.
~~~

### 32.5. Choosing external 403 or 404?

If the API wants the Client to clearly know tenant permission is lacking, choose 403 with a neutral body. If hiding Beta object existence, choose 404 consistently. In both cases, log a safe audit event and never return Beta data.

### 32.6. Lesson

**Read permission by scope and permission on an object are two different layers.** Never use access token validity to bypass BOLA protection.

## 33. Case study 3: AS timeout mis-mapped to 403

### 33.1. Context

During peak hours, AS introspection latency rises from 50 ms to 5 seconds. The RS has an HTTP timeout and bulkhead. Some Clients use tokens not in the verified cache.

~~~text
Client -> orders-api: Bearer T
orders-api -> AS: introspection
AS -> orders-api: timeout
~~~

### 33.2. Anti-pattern

~~~java
try {
    return delegate.introspect(rawToken);
} catch (RuntimeException error) {
    throw new AccessDeniedException("No permission");
}
~~~

The AS outage is turned into authorization denied; a handler might emit 403, misleading Clients into thinking they lack scope and preventing alerts from reflecting the AS outage.

### 33.3. More dangerous bypass

If code returns a previously cached DefaultOAuth2AuthenticatedPrincipal of some user/tenant, an unverified token could be treated as authenticated. This is an **authentication bypass**, not fault tolerance.

### 33.4. Correct approach

- Propagate AS dependency failures with an appropriate exception taxonomy.
- Do not create principals from unverified tokens.
- Only use verified positive cache entries **not past their hard TTL** if policy permits.
- Do not extend stale entries when the AS times out.
- HTTP 503 may suit the API contract if a custom security handler has been configured/tested.
- Do not use a Bearer insufficient_scope challenge for an AS outage.
- Alert on AS latency, HTTP errors, caller credential failures, bulkhead rejections, and cache misses.

### 33.5. Regression test

Simulate an AS timeout; assert the controller/domain side effect **does not run**. The response does not report fake missing scopes. Logs contain no token/RS secret. Once cache TTL expires, no authenticated principal remains. When the AS recovers, expired/revoked tokens are handled properly.

### 33.6. Lesson

**403 must reflect a valid denial decision**, not a generic label for every error during opaque token verification.

## 34. Anti-patterns: misuses of 403 and their risks

| Anti-pattern | Consequence | Correct approach |
|---|---|---|
| Inactive token → 403 insufficient_scope | Client thinks it lacks permission instead of bad token | 401 invalid_token |
| Expired token → 403 | Wrong refresh/login UX and diagnostics | 401 invalid_token |
| Wrong-audience token → 403 missing scope | Hides wrong-resource token error | Authentication invalid for RS |
| Missing token → 403 | Lacks proper challenge | 401 Bearer challenge |
| AS timeout → 403 | Hides outage, causes refresh/permission confusion | Fail closed, infrastructure error mapping |
| AS 403 to RS caller → relayed verbatim to Client | Confuses trust boundary | Handle RS–AS integration failure |
| Catch-all → AccessDeniedException | Merges dependency failures and policy denials | Layer-specific typed errors |
| AS error → fallback principal | Authentication bypass | Never create unverified principal |
| active=true → allow all endpoints | Privilege escalation | Scope/domain checks |
| Skip audience because token is active | Cross-resource token use | Enforce trusted audience |
| Map scopes with startsWith | Similar scopes get granted permission | Exact match/allowlist |
| orders:read → automatic orders:cancel | Escalation beyond AS grant | Explicit approved mapping |
| Every 403 → insufficient_scope header | Domain/CSRF/WAF misdescribed | Exact reason or generic domain denial |
| Scope present yet 403 suggests re-requesting same scope | Client retry/consent loop | Safe tenant/ownership policy explanation |
| Return full permission matrix in error_description | Leaks permission structure | Minimal generic message |
| Return other object owner/tenant in 403 body | Object enumeration/privacy | Generic denial/404 conceal |
| Query order by ID only | Cross-tenant BOLA | Query by verified tenant and ID |
| Trust X-Tenant-ID as permission | Header spoofing | Verified grants + compare target |
| Use Client ID as tenant/scope | Shared Client confusion | Explicit trusted metadata/policy |
| Cache principal by subject | Permissions from another token get used | Per-token fingerprint/context |
| Unbounded positive cache TTL | Revoked/expired tokens keep accessing | TTL bounded by exp/revoke budget |
| AS outage → extend cache forever | Fail-open via stale validation | No extension after hard TTL |
| CSRF 403 diagnosed as scope | Fixes wrong layer, endpoint stays broken | CSRF-specific tests/telemetry |
| CORS/Gateway 403 diagnosed as Spring token | Debugs wrong component | Source-aware request traces |
| Omit CSRF test when checking POST scope | Test passes for the wrong reason | With csrf() or accurate config |
| Only MockMvc opaqueToken() then claim AS is tested | Introspection path untested | Raw Bearer header + HTTP AS stub |
| Every 403 makes Client refresh token | Refresh storm | Handle insufficient_scope vs. domain |
| HTTP cache 403 without proper context | Wrong user gets cached deny/allow | No-store/context-safe response cache |
| Log raw Authorization/AS body | Credential leak | Redaction and structured metadata |
| DPoP proof error → insufficient_scope | Wrong sender possession semantics | Proof-specific auth failure |
| ROLE_ADMIN from untrusted claim/header | Privilege escalation | Verified authority mapping |
| No negative tests for other HTTP methods | Route bypass or wrong 403 | Full method/route matrix |

### 34.1. Recognizing semantics bugs vs. authorization bugs

If a read-only token can perform a cancel: **authorization security bug**. If cancel is blocked but the response reports 401 expired instead of 403 missing permission: **error semantics bug**. Both need fixing, though their impact severity differs.

### 34.2. Do not optimize user messages alone

An API can return a polished, accurate 403 code while still allowing illegal side effects via a background worker or another route. Testing must cover **business state and data access**, not just response status/body.

## 35. Test matrix for HTTP 403 and related statuses

| Scenario | Result to verify |
|---|---|
| Protected GET missing token | 401 + Bearer challenge |
| Raw token present but inactive | 401 invalid_token |
| Revoked token | 401 once freshness budget/invalidation takes effect |
| Expired token, now >= exp | Not accepted; usually 401 invalid_token |
| Token signature/format unrelated to opaque contract | Do not create principal from inferred data |
| Malformed Bearer request per RFC 6750 | invalid_request/400 when applicable |
| Token sent via multiple disallowed methods simultaneously | Reject invalid_request per contract |
| Active token, aud=orders-api, scope orders:read, GET | May pass HTTP scope |
| Active token, only orders:read, POST cancel | 403 insufficient_scope |
| Active token, orders:cancel, POST cancel | Passes scope, still checks domain |
| Active token missing SCOPE_orders:cancel | Must not synthesize replacement permission |
| Scope orders:cancel-other | Does not match orders:cancel |
| Scope differing in uppercase/lowercase | Exact match per contract |
| Multiple required scopes | Do not mistakenly use OR instead of AND |
| AS active=true but aud=payments-api | Reject as invalid for orders-api |
| AS active=true but token class refresh | Do not accept as access token |
| AS metadata missing required exp | Fail closed per AS–RS contract |
| AS metadata missing scope | Do not grant default admin scopes |
| Token has right scope but wrong tenant | 403 or 404; return no data |
| Token right tenant but row belongs to another tenant | Query/filter denies |
| Token right scope/tenant but not owner | 403/404 domain policy |
| Token right scope but account suspended | Deny per current policy/freshness |
| Admin user in Alpha accessing Beta | Does not automatically get Beta admin rights |
| Role from untrusted HTTP header | Grant no authority |
| OAuth Client saas-web shared across tenants | Do not infer tenant from client_id |
| 403 insufficient_scope | Appropriate WWW-Authenticate Bearer error when handler used |
| 403 domain denial | Do not suggest re-requesting already present scope |
| 403 resource concealment policy | May map to 404 |
| 404 concealment | Do not leak object existence in body |
| HTTP 403 from WAF | Do not diagnose as Spring scope |
| HTTP 403 from CSRF | Do not diagnose as OAuth insufficient_scope |
| Browser CORS preflight failed | Check right Gateway/CORS boundary |
| POST MockMvc missing csrf() when CSRF enabled | Test recognizes CSRF denial |
| POST MockMvc with csrf(), missing scope | Tests right scope denial |
| GET MockMvc opaqueToken() helper | Only tests fake principal authorization |
| Raw Authorization header | Invokes real security filter/introspector bean |
| Wrong OpaqueTokenIntrospector bean | Integration test detects |
| AS active=false via HTTP stub | 401 invalid_token at RS |
| AS caller HTTP 401 | Do not copy baselessly as user invalid_token |
| AS caller HTTP 403 | Do not copy as user insufficient_scope |
| AS HTTP 500 | Fail closed, infrastructure failure |
| AS HTTP 429 | Bounded load/retry policy, not missing scope |
| AS TLS hostname/cert invalid | Do not trust response |
| AS introspection timeout | Do not create principal, no fake 403 scope |
| Bulkhead full | Validation unavailable, do not create principal |
| AS outage with unexpired verified cache entry | Use only per accepted freshness policy |
| AS outage expired cache entry | Fail closed |
| Cache principal by user subject | Security test detects privilege bleed |
| Cached principal retains scope after revocation | Lag does not exceed budget |
| Scope policy changed | Cache version/invalidation applied |
| DPoP proof missing/wrong | Reject per sender-proof policy |
| mTLS-bound token wrong certificate | Reject |
| HTTP response Problem Details 403 | Consistent status/body/challenge |
| 403 error_description leaks tenant/owner | Security test fails |
| Logs contain raw Bearer token/RS secret | Security test fails |
| Client auto-refreshes infinitely on 403 | Retry-loop test detects |
| Unknown HTTP method/path | Does not bypass authorization |
| Multiple SecurityFilterChains | Each protected path uses right chain |
| Domain 403/404 | Business side effects do not happen |
| 401 invalid_token response | No successful authenticated principal |
| 403 insufficient_scope response | Caller is not permitted to perform action |
| 503 authentication unavailable | No new trusted principal, no side effect |

### 35.1. Three independent test layers

~~~text
UNIT:
  Exact SCOPE_ matching, denied reason classification,
  tenant/object ownership, role mapping, Clock boundaries.

SPRING INTEGRATION:
  SecurityFilterChain, raw Authorization header,
  BearerTokenAccessDeniedHandler/entry point,
  POST with CSRF context and method security,
  domain 403/404 and response headers.

AS / INFRA INTEGRATION:
  Real/mock HTTP introspection active=true/false,
  AS caller credential/TLS/timeout/500,
  cache revocation lag, Gateway/WAF/CORS,
  DPoP/mTLS proof validation, multi-replica behavior.
~~~

### 35.2. Test code must prove deny source

Seeing status().isForbidden() alone is not enough. Check reason logs/metrics in test scope, confirm the CSRF filter did not block earlier; for domain denial, verify the object is truly not returned and the operation does not mutate the database.

### 35.3. Do not use live tokens

Use synthetic tokens or a staging AS; never put production credentials, bearer tokens, or private keys into test code, CI logs, or screenshots.

## 36. Safe 403 Forbidden implementation checklist

### 36.1. RFC semantics

- [ ] Distinguish 400 invalid_request, 401 invalid_token, 403 insufficient_scope.
- [ ] When Bearer token is missing, return appropriate authentication challenge.
- [ ] Inactive/expired/revoked tokens are not labeled missing scope.
- [ ] Wrong audience is not treated as an authorizable token.
- [ ] 403 insufficient_scope is emitted only when OAuth privilege is genuinely missing.
- [ ] Domain 403/404 does not fake scope in WWW-Authenticate.
- [ ] Header and Problem Details body agree consistently.
- [ ] Error descriptions do not leak internal policy or user data.
- [ ] Policy exists for 403 vs. 404 concealment for protected objects.
- [ ] Do not use 403 as a catch-all for system errors.

### 36.2. Authentication and opaque introspection

- [ ] RS uses trusted OpaqueTokenIntrospector/AS endpoint.
- [ ] AS introspection caller credentials/TLS are protected.
- [ ] AS active=false results in no authenticated principal.
- [ ] Token class is constrained to access tokens.
- [ ] aud and exp are checked per contract.
- [ ] Do not use token_type_hint as proof of token type.
- [ ] AS HTTP 401/403 is classified as RS–AS failure.
- [ ] AS timeout/5xx is not mapped to missing scope.
- [ ] No fallback principal is created during an AS outage.
- [ ] Positive cache TTL does not exceed exp/revocation budget.
- [ ] DPoP/mTLS sender constraints are checked per request.

### 36.3. Authorization

- [ ] SCOPE_ authorities are mapped from verified metadata.
- [ ] Required scopes use exact match/allowlist.
- [ ] POST/PUT/PATCH/DELETE methods have appropriate policies.
- [ ] @EnableMethodSecurity is present if using @PreAuthorize.
- [ ] Method-security self-invocation/proxy pitfalls are tested.
- [ ] Target tenant is compared against verified tenant grants.
- [ ] Database queries are constrained by tenant and object ID.
- [ ] Object owner/relationship/business permissions are checked.
- [ ] Admin roles do not automatically apply across other tenants.
- [ ] Shared Clients are not confused with tenant identity.

### 36.4. Spring error handling

- [ ] BearerTokenAuthenticationEntryPoint is configured properly.
- [ ] BearerTokenAccessDeniedHandler or custom handler is tested.
- [ ] Missing scope from an authenticated bearer principal produces a denied response.
- [ ] Domain errors are classified without mixing insufficient_scope.
- [ ] CSRF/CORS policy suits browser/token transport.
- [ ] Multiple SecurityFilterChains do not allow bypass or wrong-route 403s.
- [ ] MockMvc tests use csrf() when needed to avoid false positives.
- [ ] Raw Authorization integration tests call real/stub introspectors.
- [ ] AS outage status mapping is tested from the HTTP filter boundary.
- [ ] Cache-Control/no-store is appropriate for sensitive responses.

### 36.5. Client, operations, and monitoring

- [ ] Clients do not auto-refresh tokens infinitely upon receiving 403.
- [ ] Permission/consent escalation goes through AS policy, not editing Client claims.
- [ ] 429/503 retries are bounded and aligned with business idempotency.
- [ ] Metrics separate 403 reasons, 401 invalid, and AS unavailable.
- [ ] Gateway/WAF/CSRF deny sources have safe tracing.
- [ ] Never log raw tokens, Client secrets, or DPoP proofs.
- [ ] A runbook exists to investigate 403 spikes after policy deploys.
- [ ] Negative tests exist for read-only tokens, wrong tenant, and owner mismatch.
- [ ] Chaos tests exist for AS timeout and cache freshness.
- [ ] Verify against Javadoc and actual Spring Security version/BOM.

## 37. Self-check questions and exercises

### 37.1. Theory questions

1. What does HTTP 403 Forbidden mean per RFC 9110?
2. Does an HTTP 403 prove the caller was authenticated?
3. When does RFC 6750 insufficient_scope apply?
4. Which status does RFC 6750 recommend for insufficient_scope?
5. Why can a token with active=true still encounter 403?
6. Should a missing token usually return 401 or 403?
7. What status and error code do expired/revoked tokens usually return?
8. How should an active token with the wrong audience be handled?
9. Distinguish the AS's invalid_scope from the RS's insufficient_scope?
10. When is the WWW-Authenticate scope attribute used, and is it mandatory?
11. Why does a domain-denial 403 not necessarily include a Bearer challenge?
12. When is 404 allowed in place of 403 to conceal object existence?
13. Why does the orders:read scope not permit canceling an order?
14. Should scope orders:cancel-other match orders:cancel?
15. Why does client_id not identify the tenant by default?
16. Is a tenant from a URL a verified grant?
17. What vulnerability does a domain query by orderId without filtering by tenant have?
18. How does AS introspection active=false differ from HTTP 403 insufficient_scope?
19. Does the AS returning HTTP 403 to the RS caller mean the user lacks scope?
20. Does an AS timeout prove an access token is invalid or lacks permissions?
21. When can a verified cache entry be used during an AS outage?
22. Can a cache hit skip exp and the revocation budget?
23. Is an invalid DPoP proof a missing OAuth scope?
24. How do Spring BearerTokenAuthenticationEntryPoint and AccessDeniedHandler differ?
25. Why might AccessDeniedException fail to express the full reason?
26. What configuration condition does @PreAuthorize need to work?
27. Why does MockMvc opaqueToken() not prove AS introspection?
28. How can a POST request missing CSRF produce a misleading 403 test result?
29. Should a Client infinitely refresh a token after insufficient_scope?
30. What does RFC 9457 Problem Details help standardize?
31. Why should error_description not contain the tenant owner?
32. Which metrics are needed to distinguish a policy-driven 403 spike from an AS outage?
33. Why can a 403 response with the right status still have a security bug?
34. Which tests detect a misconfigured SecurityFilterChain?
35. Why must we not grant SCOPE_ authority from HTTP X-Scope?

### 37.2. Exercise 1 — choose the right status

Given the scenarios:

~~~text
A. Token inactive.
B. Token active, aud=orders-api, scope=orders:read,
   request POST /orders/123/cancel requires orders:cancel.
C. Token active, same read scope, but Order 987 belongs Beta.
D. AS introspection timeout.
E. Gateway WAF denies request before orders-api.
F. Client sends no token.
G. Token valid for payments-api used against orders-api.
H. Client exceeds API rate quota.
~~~

Assign **the status and handling layer**; state when there is a Bearer challenge, when to use 404 concealment, and why D is not insufficient_scope.

**Hint:** A usually 401 invalid_token; B 403 insufficient_scope; C 403/404 domain deny; D fail closed with infrastructure-error policy; E by WAF; F 401 challenge; G unusable token for Resource API; H usually 429.

### 37.3. Exercise 2 — find the security bugs

~~~java
@GetMapping("/tenants/{tenant}/orders/{orderId}")
Order read(
        @PathVariable String tenant,
        @PathVariable long orderId,
        Authentication auth) {

    if (auth.getAuthorities().stream().anyMatch(
        x -> x.getAuthority().equals("SCOPE_orders:read"))) {
        return repository.findById(orderId).orElseThrow();
    }
    throw new AccessDeniedException("No scope");
}
~~~

Name at least three bugs:

- Does not compare verified tenant with requested tenant.
- Does not query the row by tenant.
- Does not check actor ownership.
- Does not check token class/audience metadata if the security pipeline omitted that step.
- If a domain failure is thrown as a generic AccessDeniedException, the response may falsely report insufficient_scope.

Fix with verified tenant context + tenant-filtered query + domain owner policy, keeping the HTTP scope guard separate.

### 37.4. Exercise 3 — fix AS timeout handling

~~~java
try {
    return introspector.introspect(rawToken);
} catch (Exception e) {
    throw new AccessDeniedException("Not allowed");
}
~~~

Propose an exception taxonomy for invalid token, missing scope, and AS unavailable; do not return a fallback principal. Write integration tests proving timeout does **not** become 403 insufficient_scope and the controller does not run.

### 37.5. Exercise 4 — frontend design

Design the Client flow upon receiving:

~~~text
401 invalid_token
403 insufficient_scope
403 domain forbidden
404 concealed resource
429 rate limited
503 authentication unavailable
~~~

Distinguish login/refresh, requesting authorization/admin approval, generic denial messages, no object enumeration, bounded/backoff retries, and idempotency. Add an attempt limit to prevent retry storms.

### 37.6. Exercise 5 — test API routes and responses

Create three tokens:

~~~text
T1: active, orders:read, aud=orders-api
T2: active, orders:cancel, aud=orders-api
T3: inactive, orders:cancel, aud=orders-api
~~~

Test GET /orders/123, POST /orders/123/cancel, and GET /tenants/beta/orders/987 with tenant Alpha. For each request record: **authentication result, HTTP scope check, domain check, final status/challenge**. Add a CSRF test (if enabled) and an AS timeout test.

**Remember:** **403 Forbidden is a refusal to fulfill a request**, not synonymous with an expired access token. For **OAuth 2.0 Bearer**, the **insufficient_scope** error is used when the token has a verified basis yet lacks sufficient privileges for the resource/action; RFC 6750 recommends HTTP 403 and optionally Bearer WWW-Authenticate. For tenant/owner/business denial, 403 or 404 concealment may fit without labeling it missing scope. **Inactive/revoked/expired tokens belong to 401 invalid_token**, whereas an AS introspection timeout is **validation unavailable**, not 403 or proof of a valid token. In Spring Security, verify the right filter chain, scope authorities, method security, domain queries, challenges, and exception handling, then confirm with unit + raw-header + AS HTTP integration tests.

## References and standards

- [RFC 9110 — HTTP Semantics, 403 Forbidden](https://www.rfc-editor.org/rfc/rfc9110#section-15.5.4): HTTP 403 and the option to conceal resources with 404.
- [RFC 9110 — HTTP Semantics, 401 Unauthorized](https://www.rfc-editor.org/rfc/rfc9110#section-15.5.2): WWW-Authenticate and authentication challenges.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, WWW-Authenticate, invalid_token, and insufficient_scope.
- [RFC 6750 §3.1 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750#section-3.1): invalid_request, invalid_token, insufficient_scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, aud, exp, Client credentials, and introspection semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth Clients, AS, RS, access tokens, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping access tokens by target resource.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): per-request proof, replay, and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): access token sender binding via certificate.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): standard HTTP error responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [Spring Security — Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection and scopes/authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspect(String) contract.
- [Spring Security — BearerTokenAuthenticationEntryPoint API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): authentication challenge.
- [Spring Security — BearerTokenAccessDeniedHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): Bearer access denial handling.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize and @EnableMethodSecurity.
- [Spring Security — OAuth 2.0 MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): BOLA/access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, object-level authorization.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): non-leaking error messages.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): handling credentials and sensitive metadata in logs.

**Version and scope note:** Java/Spring Security code is illustrated for modern versions; API constructors, Bearer handlers, security matcher behavior, method security, and exception mapping may vary by Spring Security/BOM. Check Javadoc for the exact dependency version, test actual HTTP responses via SecurityFilterChain/AS stub, and verify data-level permissions before production. This is a Knowledge lesson authored in **STEP 4**, prior to the STEP 6 expert Content QA/refactor cycle.
