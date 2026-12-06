# Session Cookies, Stateless Auth, and Session Management Choices

A platform serves web, mobile, and partner APIs. Browsers automatically send cookies, mobile apps use bearer tokens, and backends hold service identities. Each model imposes different requirements for **CSRF, logout, revocation, and scaling**. Picking stateless auth merely because it is "easy to scale" can overlook token revocation; using cookies while disabling CSRF is equally dangerous.

This lesson belongs to the **Authentication** chapter of **INTEGRATION_API_REST**, combining session management with REST HTTP, Java/Spring Security, authorization, error handling, and testing.

## 1. Objectives and Foundational Concepts

After this lesson, you can:

1. Distinguish **authentication**, **authorization**, **session**, **cookie**, **bearer token**, and **stateless request handling**.
2. Design **Set-Cookie → Cookie → session lookup → logout** flows, understanding **Secure, HttpOnly, SameSite, Path, Domain, Max-Age**.
3. Compare server-side sessions with **self-validated JWT access tokens**, **opaque tokens/introspection**, and the **BFF (Backend for Frontend)** pattern.
4. Evaluate **CSRF, XSS, session fixation, hijacking, replay, token theft, logout, and revocation** across approaches.
5. Configure **Spring Security 6 / Spring Boot 3** for session-based REST APIs and bearer-JWT APIs without arbitrarily mixing policies.
6. Decide how to scale, manage TTLs, propagate permission changes, and rotate/revoke credentials while testing HTTP/security and failure cases.

**Authentication** verifies identity; **authorization** controls operations/resources. A **session** is the state of a login instance; a **cookie** is the browser's mechanism for storing/sending a value, which may be a session ID or a token.

**Stateless** means not looking up a login session on every request—it **does not eliminate** the need to store resources, rate limits, refresh tokens, revocations, or permissions in a DB.

## 2. Decisions Before Picking a Framework

| Criterion | Server-Side Session Cookie | Self-Validated Bearer JWT | Opaque Bearer Token |
|---|---|---|---|
| Credential in request | Cookie holding session ID | Authorization: Bearer JWT | Authorization: Bearer opaque string |
| Where login data primarily lives | Server-side session store | Claims inside signed token | Authorization server/store, checked via introspection |
| Per-request check | Session lookup + policy | Signature, issuer, audience, time, scopes + policy | Call introspection or TTL-cached result |
| Revoking a login | Typically delete/invalidate session | Hard to revoke instantly if purely self-validated | Revoked at issuing server, subject to cache |
| Multi-instance scaling | Shared session store or sticky routing | Local verification, key management | Availability/introspection cache |
| Browser CSRF | Must defend because cookies auto-send | Bearer in Authorization normally does not auto-attach; check storage | Similar to bearer, unless opaque token is placed in a cookie |
| Credential theft risk | Session hijacking | Token replay until expiration | Token replay until expiration/revocation |
| Strengths | Clear logout/revocation; well suited for web | Fewer session lookups; well suited for API/mobile/service | Centralized revocation; can hide claims |
| Costs | Session store/expiry/CSRF | Key management, TTL, revocation, and token leaks | Introspection latency/cache/availability |

Same-origin web apps needing fast logout often fit cookie sessions/BFF; mobile/partners typically use OAuth2/OIDC bearer tokens; service-to-service uses client credentials/mTLS. **A user cookie is not a service identity**.

### 2.1. Diagram of the Two Authentication Approaches

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant API as Spring API
    participant S as Session store
    participant AS as Authorization server
    B->>API: POST /login + credential + CSRF (when needed)
    API->>S: Create/rotate session ID
    API-->>B: Set-Cookie: __Host-session=...; Secure; HttpOnly
    B->>API: GET /v1/me + Cookie
    API->>S: Resolve session
    API-->>B: 200 / 401
    Note over B,API: Alternative: API client sends Authorization Bearer
    B->>AS: OAuth2/OIDC authorization flow
    AS-->>B: Access token via appropriate client
    B->>API: GET /v1/me + Authorization: Bearer ...
    API->>API: Validate token, permissions, and resource
    API-->>B: 200 / 401 / 403
~~~

Never hand-roll OAuth2 login inside an SPA; consider **Authorization Code + PKCE** or a BFF keeping tokens on the backend.

## 3. HTTP Session Cookies: Stateful Requests on the Server

### 3.1. Login Creates a Session ID Instead of Stuffing a Profile into a Cookie

A form-based login or properly protected login endpoint can create a server session and return:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=s_very_random_opaque; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
~~~

~~~http
GET /v1/me HTTP/1.1
Host: api.example.test
Cookie: __Host-session=s_very_random_opaque
Accept: application/json
~~~

The server looks up the session ID to retrieve the security context, then checks permissions. Cookies should hold a **high-entropy random ID**, never passwords or PII; **never put session IDs in URLs/queries**.

The **__Host-** prefix requires **Secure, Path=/, and no Domain**. Servlets commonly use **JSESSIONID**; renaming requires configuration, not just changing the example.

### 3.2. Cookie Attributes Do Not Replace One Another

| Attribute | Effect | Does Not Guarantee |
|---|---|---|
| **Secure** | Browser sends only over HTTPS (with environment-specific exceptions) | Does not prevent XSS, CSRF, or server leaks |
| **HttpOnly** | JavaScript cannot read the cookie via document.cookie | XSS can still make the browser send requests |
| **SameSite=Strict** | Stronger restriction on cross-site sending | Can break page redirects/OIDC flows |
| **SameSite=Lax** | Mitigates some CSRF while usually keeping top-level navigation working | Does not replace CSRF tokens for state-changing actions |
| **SameSite=None** | Allows cross-site sending when conditions are met | Requires Secure; increases need for CSRF defense/third-party cookie handling |
| **Path** | Limits URL paths where cookie is sent | Does not create a secure authorization boundary |
| **Domain** | Specifies hosts/subdomains receiving the cookie | Widening scope increases subdomain risk |
| **Max-Age/Expires** | How long the browser keeps the cookie | Does not delete server sessions or revoke tokens |

**SameSite differs from same-origin**; different origins on the same site still need CORS/CSRF analysis. Cross-site SSO/iframes must be tested against browsers and third-party-cookie policies.

### 3.3. Auto-Sent Cookies: Source of CSRF Risk

Because browsers attach cookies automatically, another site can trigger write operations without CSRF protection. **POST /v1/payments** is not safe solely because it uses a cookie.

Defense layers include: **CSRF tokens**, SameSite, Origin/Referer, Fetch Metadata, safe GET/HEAD semantics, and CORS. Choose based on actual browser/client patterns.

**CORS does not replace CSRF**: browsers can still send requests even when scripts cannot read the response.

## 4. Server-Side Session Lifecycle

### 4.1. Creation, ID Rotation, and Expiration

A session needs a clear lifecycle model:

~~~text
ANONYMOUS -> AUTHENTICATED -> ACTIVE
                       |-> IDLE_EXPIRED
                       |-> ABSOLUTE_EXPIRED
                       |-> REVOKED (logout/admin)
                       |-> REPLACED (session rotation)
~~~

- **Session fixation:** change the session ID after login or privilege elevation.
- **Idle vs. absolute timeout:** bound both inactivity time and maximum session age where needed.
- **Logout:** invalidate the server session/security context and clear the cookie; clearing the cookie alone **does not revoke** a stolen ID.
- **Concurrent sessions:** cap devices/sessions and support single-session or global logout.
- **Password change, account lock, role change:** revoke or re-evaluate permissions in active sessions.

Session IDs are **bearer credentials**; never log them. Login endpoints must defend against credential stuffing with rate limits, step-up authentication, and safe auditing.

### 4.2. Stateful Does Not Mean User Data Lives in One Node's RAM

Across multiple replicas, in-memory local sessions break when requests hit another node. Options include:

- **Shared store** such as Redis/Spring Session with TTL, HA, and proper serialization.
- **Sticky sessions**, which still need failover and do not replace revocation/durability.
- **Stateless tokens** when suitable for the client and revocation constraints.

A shared store is a dependency: a Redis outage can break session lookups. Measure lookup latency, TTL, active sessions, and errors; never use session IDs as metric labels.

## 5. Spring Security: Configuring Session-Cookie REST/Web Apps

Example in **Spring Boot 3 / Security 6 / Java 17** for **stateful form login**, not a JSON endpoint. Spring Security uses a login page and redirects by default; a real identity store is required.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SessionSecurityConfig {
    @Bean
    SecurityFilterChain sessionChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/health").permitAll()
                    .requestMatchers("/web/admin/**").hasRole("ADMIN")
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
                    .sessionFixation(fixation ->
                            fixation.changeSessionId()))
            .csrf(Customizer.withDefaults())
            .logout(logout -> logout
                    .logoutUrl("/logout")
                    .invalidateHttpSession(true)
                    .clearAuthentication(true)
                    .deleteCookies("__Host-session"));
        return http.build();
    }
}
~~~

**IF_REQUIRED** creates sessions when needed; **changeSessionId()** prevents fixation. **CSRF stays enabled**; logout uses POST + CSRF, not a state-changing GET.

Form login uses **302 redirects** by default. APIs wanting 401 JSON or POST JSON sessions must configure **AuthenticationEntryPoint/SuccessHandler** plus proper **SecurityContextRepository, rotation, and CSRF**—never just store a username in HttpSession.

### 5.1. Cookie Configuration in Spring Boot

~~~properties
server.servlet.session.cookie.name=__Host-session
server.servlet.session.cookie.path=/
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
server.servlet.session.timeout=20m
~~~

Assumes public **HTTPS**, with no Domain attribute per **__Host-** prefix rules. Test behind TLS-terminating proxies; forwarded headers and trust chains must be configured accurately.

**20 minutes** is an idle timeout, not an absolute expiry. Spring Session Redis requires consistent TTL/serialization/namespaces; account responses should carry **Cache-Control: no-store**.

### 5.2. Method and Resource Permission Checks

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderReader {
    private final OrderRepository orders;

    public OrderReader(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('orders:read')")
    public OrderView findVisibleOrder(String orderId, Actor actor) {
        return orders.findByIdAndTenantIdAndOwnerId(
                    orderId, actor.tenantId(), actor.userId())
                .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

This pattern requires **@EnableMethodSecurity**, repository/DTO/`Actor` types, and a principal resolver. Authority checks the operation, while tenant/owner queries prevent **BOLA/IDOR**; role changes must refresh authorities or invalidate sessions.

## 6. CSRF, Session Fixation, and Common Security Misconceptions

### 6.1. Why `HttpOnly + SameSite` Is Not Enough for Write APIs

**HttpOnly** does not stop XSS from issuing same-origin requests. **SameSite** does not block every same-site cross-origin scenario; cookie-backed POST/PUT/PATCH/DELETE requests require CSRF protection.

A common pattern: the server issues a **session-bound CSRF token**; forms or SPAs send it in a body/header; the server validates it on unsafe methods. Example:

~~~http
POST /v1/profile HTTP/1.1
Host: app.example.test
Cookie: __Host-session=s_opaque
Content-Type: application/json
X-CSRF-TOKEN: token-issued-for-this-session

{"displayName":"An"}
~~~

For an SPA, the CSRF token can be served via a same-origin GET endpoint (after auth or per token design), kept in client memory, and sent in a header. If using **CookieCsrfTokenRepository.withHttpOnlyFalse()** for an SPA, that token cookie is readable by JavaScript by design, **while the session cookie must still stay HttpOnly**; account for Spring Security 6 **deferred CSRF tokens/BREACH masking** and matching request handlers rather than copying one snippet blindly. A severe **XSS** flaw can still read the CSRF token and act as the victim, so **output encoding, CSP, and XSS prevention** remain essential.

**Origin/Referer validation** is an auxiliary layer requiring clear rules for missing headers and proxies. **Content-Type: application/json** or CORS preflight must not be treated as absolute CSRF protection when other endpoints or submission paths exist in the same app.

### 6.2. Anti-Patterns to Avoid

| Misconception | Why It Is Wrong | Right Approach |
|---|---|---|
| "The cookie is HttpOnly so CSRF cannot happen" | Browsers still auto-send the cookie | CSRF token + SameSite + origin checks |
| "CORS blocks all requests from malicious sites" | CORS mainly governs script read access to responses | Validate actual requests; never disable CSRF |
| "Logging out by deleting the cookie kills the old token" | Server-side session may remain active | Invalidate server session and clear cookie |
| "Secure cookie prevents XSS" | Secure only restricts transport to HTTPS | CSP, sanitization/output encoding, authz |
| "Keeping session IDs out of JSON responses prevents theft" | Malware or proxy/error logs can still expose cookies | HTTPS, HttpOnly, bounded TTL, no logging |
| "Session IDs are hard to guess so owner checks aren't needed" | Valid callers can still guess other resource IDs | Enforce per-resource authorization |

### 6.3. Cross-Origin Requests with Cookies

If a cross-origin frontend calls a cookie-based API and needs browsers to send cookies, **fetch** may require **credentials: include**. The server must return CORS headers for an **explicit allowed origin** with **Access-Control-Allow-Credentials: true**, never combining a wildcard Allow-Origin with credentials. CSRF, SameSite, and third-party-cookie policies must be verified independently; not all browsers send cross-site cookies as expected.

Where a **same-origin BFF** is feasible, the frontend calls only a same-origin backend; the BFF uses a protected session cookie for the browser and keeps OAuth access/refresh tokens server-side. This avoids exposing bearer tokens directly to JavaScript, though it **does not eliminate** CSRF, XSS, or authorization checks in the BFF and downstream APIs.

## 7. Stateless Bearer Access Tokens in REST APIs

Mobile/partner APIs commonly accept OAuth2 access tokens:

~~~http
GET /v1/orders/o-918 HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
Accept: application/json
~~~

The server does not look up a **login HTTP session**, yet it must validate the token: **signature/key**, allowed algorithms, **issuer**, **audience**, **exp/nbf**, scopes, and required policies. Never trust JWT contents just because Base64 decoding succeeds; **signed does not mean encrypted**, so never store PII or secrets in claims.

### 7.1. Spring Security OAuth2 Resource Server

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class StatelessApiSecurity {
    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                        .hasAuthority("SCOPE_orders:read")
                    .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                    session.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable());
        return http.build();
    }
}
~~~

This example is **for a dedicated API accepting only bearer tokens via Authorization**, using no cookie-based authentication for writes and no browser sessions. **Only under that premise** is disabling CSRF intentional; if any endpoint accepts auto-sent cookies, evaluate CSRF separately. Add exception handling so the API consistently returns **401/403 + Problem Details** rather than HTML login redirects.

~~~properties
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://identity.example.test/realms/shop
~~~

Issuer discovery/JWKS requires TLS, high availability, key caching, and exact issuer configuration. **Audience validation is mandatory** for the target API via a matching validator (in addition to standard issuer/resource-server checks, depending on version/config); never assume a token validly signed by the issuer was issued for this service. Restrict algorithms and trusted key sources; never accept attacker-chosen algorithms or sign JWTs with hardcoded shared secrets in source code.

### 7.2. 401, 403, and Session State

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

When tokens are missing, expired, badly signed, have wrong issuer/audience, or are rejected, the API returns **401** with an appropriate **WWW-Authenticate** header. Valid tokens lacking permission typically return **403 Forbidden**; insufficient scopes can be communicated via the Bearer challenge per applicable standards. Never reflect overly detailed reasons like user lists, internal account state, or raw tokens in responses.

**Session-cookie APIs do not necessarily emit Bearer challenges**; default form-login redirects **302** to a login page, whereas REST APIs usually want **401 JSON**. This is a contract decision driven by **client type**, not simply "whatever Spring returns by default."

### 7.3. Even with a JWT, Resource Permissions Must Still Be Checked

~~~java
@GetMapping("/v1/orders/{id}")
public ResponseEntity<OrderView> get(
        @PathVariable String id,
        @AuthenticationPrincipal Jwt jwt) {
    String tenant = tenantResolver.resolveValidated(jwt);
    String user = subjectResolver.resolveValidated(jwt);
    OrderView view = orderService.findVisible(tenant, user, id);
    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(view);
}
~~~

This illustrative controller requires imports, validators/resolvers, and a concrete service; **tenant/user claims must have verified issuer origin and semantics**, never read tenant from a query string. **SCOPE_orders:read** only grants permission to invoke the operation category; the service must filter by **tenant, owner, and order state**. Never treat "bearer token valid" as access to every order ID.

## 8. Logout, Refresh Tokens, and Revocation in Stateless Systems

A self-validated JWT access token normally stays valid until **exp** if its signature and claims match. Deleting the token on a device **does not invalidate a stolen copy**. Client "logout" and "revocation effective across every API node" are two distinct requirements.

| Solution | Revocation Effectiveness | Trade-Off |
|---|---|---|
| **Short TTL** access tokens | Bounds replay window; not instant revocation | More frequent refreshes, clock skew sensitivity |
| **Denylist** by jti/token hash | Can block before exp if all nodes check the list | State storage/lookup, availability, and TTL management |
| **Token version** / per-user session epoch | Blocks older tokens after version bumps if checked by API | DB/cache lookup; no longer purely stateless |
| **Opaque token + introspection** | Authorization server can mark inactive | Latency, caching, and AS dependency |
| **Key rotation** | Needed for key lifecycle and broad incidents | Can invalidate many tokens; complex rollout |
| **Hold credentials in a BFF** | Browser holds only a session cookie; backend controls refresh | BFF/session store is stateful |

**Refresh tokens** live longer than access tokens and must be kept securely on suitable clients with **rotation/reuse detection** and per-device revocation. Public clients/native apps should use appropriate OAuth2/OIDC flows with the system browser/secure OS storage; never mint refresh tokens via an unguarded custom endpoint. Browser apps can use a **BFF** to hold refresh tokens server-side; avoid storing refresh tokens in **localStorage** by default where XSS can read them.

If a refresh token is stolen, rotation and reuse detection help trigger token-family revocation per policy. Every design must still specify **single-device logout** vs. **logout everywhere**, the impact on active access tokens, and the acceptable revocation lag.

### 8.1. Validly Signed JWT After Privileges Are Reduced

Suppose ADMIN privileges are revoked at 10:00, while an access token issued at 09:55 remains valid until 10:10. If the API trusts role claims inside the JWT alone, the old privilege remains active during that window. Options include short-lived access tokens, querying an authorization service on sensitive requests, token versions, or denylists—choose based on **revocation requirements, latency, and availability**. For sensitive resources, **token scopes never replace resource authorization**.

### 8.2. Logout HTTP Semantics and Caching

~~~http
POST /v1/session/logout HTTP/1.1
Host: app.example.test
Cookie: __Host-session=s_opaque
X-CSRF-TOKEN: token-valid
~~~

~~~http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

This is a **custom-designed logout API contract**, not the default Spring formLogin response. The server must invalidate the session in the store **before or within the appropriate handler flow**, and the clearing cookie must match the **name/path/domain** of the original cookie. **204 has no body**. In bearer-only APIs, never assume a logout endpoint clearing cookies revokes all issued access tokens.

## 9. Decision Matrix by Client Type

| Context | Preferred Option to Evaluate | Questions to Answer |
|---|---|---|
| Same-origin web, user accounts | **Cookie session** | CSRF, fixation, idle/absolute TTL, logout, HA session store |
| SPA with OAuth/OIDC | **BFF cookie session** or Authorization Code + PKCE per client | Token exposure, CORS, SameSite, callbacks, and refresh |
| Mobile/native | **OAuth2 access token** with secure storage | Refresh rotation, device logout, offline/revocation |
| Partner API | Standard **Bearer token** with audience/scope | Tenant scope, rotation, rate limits, token revocation |
| Service-to-service | **Client credentials/mTLS/workload identity** | Service identity, key/secret rotation, least privilege |
| Instant per-session revocation needed | **Server session or opaque/introspection** | Store latency, outage behavior, cache staleness |
| Per-record permission checks needed | Any model **+ domain authz** | BOLA, owner/tenant, caching, resource state |

**Never mix two identity sources on one endpoint without a clear policy**: if an endpoint accepts both session cookies and Authorization bearer headers, decide credential precedence, whether CSRF is still needed, how authorization works, and error handling. A cleaner design is **separating security filter chains by route group** or splitting the BFF and API resource server into independent services.

**Choosing stateful does not mean unscalable**, and **stateless does not mean more secure**. The trade-off lies in client experience, logout/revocation requirements, and operational complexity—not merely requests per second.

## 10. HTTP and Security Testing with Spring

| Test | Session Cookie | Stateless Bearer |
|---|---|---|
| Request without credentials | API 401 or web redirect per contract | 401 + appropriate WWW-Authenticate |
| Valid credentials | Resolves right session and user | Validates JWT issuer/audience/signature/time |
| Missing permissions | 403 or hiding 404 | 403 or hiding 404 |
| Tenant A cookie/JWT accessing B | Rejected, no body/Link leak | Same, verify service query |
| POST missing CSRF | **403** for cookie sessions needing CSRF | N/A if bearer-only header with no cookie auth |
| Session fixation | ID changes after login | Session cookies N/A, still prevent token theft |
| Logout and replay | Old session no longer usable | Old token may still work until exp without revocation |
| Expired session/token | Requires re-login | 401, refresh via safe flow |
| Multi-replica / store outage | Fail-closed with clear error policy | JWKS/identity dependency and key caching |
| Cross-origin browser | CORS credentials + SameSite + CSRF | CORS for Authorization, XSS/token-leak defenses |

Example **MockMvc + spring-security-test** verifying CSRF for the form-login session chain in section 5:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SessionCsrfTest {
    @Autowired MockMvc mvc;

    @Test
    void logoutWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/logout").with(user("demo")))
                .andExpect(status().isForbidden());
    }

    @Test
    void logoutWithCsrfPassesSecurityCheck() throws Exception {
        mvc.perform(post("/logout")
                .with(user("demo"))
                .with(csrf()))
                .andExpect(status().is3xxRedirection());
    }
}
~~~

This test assumes the Spring context/session chain is configured and needs JUnit/Spring test imports. The second test verifies the default redirect-based logout flow, **not that a JSON logout API is implemented**. Fixation tests must perform a real form login, compare session IDs before/after, and verify the old ID no longer works.

For resource servers, **MockMvc .with(jwt())** can verify authorities/routes, yet **bypasses real signature/issuer validation** per test-support behavior. To prove crypto and policy enforcement, write integration tests using JWTs signed by valid test keys, **mock issuer/audience/JWKS**, expired tokens, wrong audiences, bad signatures, and key rotation. Never treat a unit test with a mock `Authentication` as proof of secure production authentication.

## 11. Practice Exercise

An ordering platform has a same-origin admin web app, a mobile app, and a partner API. Web must **log out all devices immediately when an account is locked**; mobile permits brief offline usage; partners use tokens with dedicated scopes. The system runs four replicas behind a CDN.

Do the following: **(1)** choose a model for each client; **(2)** design `Set-Cookie` with Secure/HttpOnly/SameSite, TTL, and invalidation; **(3)** describe CSRF protections; **(4)** design JWT audience/scope/TTL and revocation on account lock; **(5)** handle GET/POST when user A accesses order B; **(6)** list at least six security tests including logout/replay and cross-origin.

**Hints:** web uses cookie session/BFF + shared session store with per-user session revocation on lock; mobile uses short-lived OAuth2/OIDC access tokens and refresh rotation with explicit revocation requirements; partners use dedicated tokens with audience/scope. All three still check ownership/tenant and avoid leaking private data via shared caches. Specify an acceptable **revocation lag** rather than promising "instant JWT logout" when APIs only verify signatures offline.

## 12. Checklist and References

- [ ] Identify client type, trust boundaries, and auth vs. authz before picking sessions/tokens.
- [ ] Cookies have Secure/HttpOnly/SameSite/Path, proper prefixes, and HTTPS in deployment.
- [ ] Cookie-backed writes enforce CSRF; prevent session fixation/hijacking; logout invalidates server state.
- [ ] JWTs verify signature, issuer, audience, timestamps, and scopes; TTL and key rotation have policies.
- [ ] Plan token revocation, multi-device logout, refresh rotation, and privilege changes.
- [ ] Check tenant/owner per resource; 401/403/404 leak no information.
- [ ] Test browser/proxy/CDN, CSRF, fixation, replay, expiry, cross-origin, and multi-node behavior.

References: **Spring Security Servlet Authentication/Session Management**, https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html; **Spring Security CSRF**, https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html; **Spring OAuth2 Resource Server JWT**, https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html; **OWASP Session Management Cheat Sheet**, https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html; **OWASP CSRF Prevention Cheat Sheet**, https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html; **RFC 6750 Bearer Token Usage**, https://www.rfc-editor.org/rfc/rfc6750.html.

**Conclusion:** **Session cookies and stateless bearer tokens are not opposites in security quality**; they distribute state storage, CSRF, and revocation responsibilities differently. Choose based on client type, logout requirements, authentication boundaries, operational capability, and acceptable permission-revocation lag—and always enforce **per-resource authorization**.
