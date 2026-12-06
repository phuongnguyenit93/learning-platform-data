# Testing CORS, CSRF, and Invalid Tokens

## 1. The Problem: One 403, Three Completely Different Reasons

A retail REST API is called by an SPA on **https://app.example.com** targeting **https://api.example.com**. The browser reports a *CORS error*, while curl hitting the exact same URL gets **200 OK**. Another POST request returns **403 Forbidden** due to a missing CSRF token; yet another returns **401 Unauthorized** due to an expired JWT. If a team checks only “status is not 200”, they will not know which layer works properly and may accidentally overlook real attack paths.

Three mechanisms must be tested **both independently and together**:

- **CORS:** Is the browser permitted to send certain cross-origin requests via preflight and let scripts read responses? Which Access-Control-* headers does the server return for trusted vs unknown origins?
- **CSRF:** Is a request using **session cookies or browser-attached credentials** rejected when missing or sending a bad CSRF token before mutating state?
- **Invalid tokens:** Does the resource server reject Bearer access tokens with bad signatures, expired lifetimes, wrong issuers/audiences, or insufficient scopes? How does **401 differ from 403**?

This lesson belongs to the **Testing** chapter of the **INTEGRATION_API_REST** module, where learners design REST APIs with resources/URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, and error handling in Java/Spring. The focus here is **evidence-backed testing strategy at HTTP boundaries and browsers**, rather than rewriting all CORS, OAuth, or CSRF fundamentals.

**Objectives:** build fixtures with clear security boundaries, write MockMvc/JUnit tests for CORS/CSRF, test a real JWT decoder (never mistaking mock authentication for real signature checks), confirm zero side effects on rejection, and run a CI regression matrix.

## 2. Designing Fixtures: Which Security Layer Are We Testing?

Suppose a Spring Boot 3.x / Spring Security 6 (Servlet MVC) app has two endpoint groups:

| Route Group | Credential | Example | CSRF | Authorization |
| --- | --- | --- | --- | --- |
| **/browser/** | Browser-sent session cookie | POST /browser/orders/{id}/cancel | **Enabled** on unsafe methods | User must own the order. |
| **/bearer/** | Access token sent explicitly in Authorization: Bearer | GET /bearer/orders/{id} | May be disabled **only if truly accepting no ambient browser credentials** | Token has valid audience/scope, then check owner/tenant. |

Every test must know which layer produced the outcome:

~~~mermaid
flowchart TD
    R["HTTP request"] --> C{"CORS origin/preflight?"}
    C -->|Rejected| X["CORS denial: no permission to read/call"]
    C -->|Allowed/not applicable| A{"Authenticated?"}
    A -->|No| U["401 or login redirect per entry point"]
    A -->|Yes| S{"CSRF required and token valid?"}
    S -->|No| F["403; no side effect"]
    S -->|Yes| P{"Scope/resource permission?"}
    P -->|No| D["403/404 per policy"]
    P -->|Yes| H["Controller + domain service"]
~~~

This diagram shows **how to structure tests**, not a fixed filter order across all configurations: in Spring Security, CSRF checks may run before certain authentication steps. Consequently, a request **missing both credentials and CSRF** can return different statuses depending on chain order. **To isolate one cause, keep all other conditions valid**: to test CSRF, supply a logged-in principal; to test JWTs, issue a safe GET requiring no CSRF.

### 2.1. Outputs to Assert in Tests

On rejected requests, beyond status codes, verify:

1. **Zero side effects:** the cancel service is never invoked; DB row counts and order statuses stay unchanged.
2. **Meaningful headers:** Access-Control-Allow-Origin, WWW-Authenticate, Content-Type when a body exists, and Vary when required.
3. **No data leaks:** responses omit tokens/sessions, stack traces, internal SQL, and tenant data.
4. **No bypass via alternate routes:** OPTIONS handles preflight cleanly, GET never mutates business state, and wildcard paths never bypass security chains.
5. **Browser outcomes:** network requests/responses, cookie policies, and JS response readability must be observed; **curl and MockMvc are not browsers**.

## 3. Testing CORS: Preflight vs Actual Responses

**https://app.example.com** and **https://api.example.com** are **cross-origin** because their hosts differ, even though they are typically **same-site** under schemeful SameSite. CORS is a browser policy keyed by **origin = scheme + host + port**; it is distinct from SameSite/cookie policies.

### 3.1. Accepted Preflight

An OPTIONS request sent by a browser before a cross-origin JSON POST with a custom CSRF header looks like:

~~~http
OPTIONS /browser/orders/11111111-1111-4111-8111-111111111111/cancel HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Valid response under the illustrative configuration:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PATCH,DELETE,OPTIONS
Access-Control-Allow-Headers: content-type,x-csrf-token
Vary: Origin
~~~

Exact header values and ordering depend on the framework and policy. **Preflight needs neither session cookies nor CSRF tokens**; it must be processed before authentication blocks OPTIONS. Tests should assert **exact ACAO origin** and permitted methods/headers without brittle string ordering on Allow-Methods if unnecessary.

### 3.2. Unknown Origins and Simple Requests

~~~http
OPTIONS /browser/orders/11111111-1111-4111-8111-111111111111/cancel HTTP/1.1
Host: api.example.com
Origin: https://attacker.example.net
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

The server's CORS filter may return **403 Invalid CORS request** or a response **omitting Access-Control-Allow-Origin**. The browser must not be granted CORS permission to use the response; **do not assume status 403 is the only mechanism** since servers can signal denial differently.

**False inference to avoid:** “An unknown origin cannot read the response ⇒ it cannot cause side effects.” An HTML form with a simple content type can send a cross-site POST **without CORS permission**; if the browser attaches credentials, **CSRF tokens must still block the mutation**.

### 3.3. Credentialed CORS Must Never Use Wildcard

With **credentials: include**, never return **Access-Control-Allow-Origin: *** alongside **Access-Control-Allow-Credentials: true**. Return the specific allowlisted origin; if responses can hit shared caches, **Vary: Origin** separates variants. Cookie-less APIs may use different CORS settings, yet that never justifies skipping authorization or XSS defenses.

Browsers may block third-party cookies even when CORS succeeds. Tests must therefore distinguish **CORS failure**, **cookies omitted**, and **server auth/CSRF rejection**. Valid CORS alone does not make SameSite=None, Secure, or third-party cookie policies work.

## 4. Spring MVC Fixture for Testing CORS and Session CSRF

This is an illustrative configuration. In real applications, place **/browser/** and **/bearer/** in two explicit security chains rather than registering competing chains on the same route.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class BrowserSecurityConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PATCH", "DELETE", "OPTIONS"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/browser/**", cors);
        return source;
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserChain(HttpSecurity http)
            throws Exception {
        return http
                .securityMatcher("/browser/**")
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().authenticated())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

**Assumption:** authentication for /browser/** is handled by another session login flow/config. This chain illustrates **CORS + CSRF + authorization** without defining a login screen. With form login, unauthenticated requests may redirect 302; for JSON APIs specifying 401, configure a dedicated entry point. **Never disable CSRF simply because clients send JSON.**

A minimal controller for testing:

~~~java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CancelCommand(String reason) {}

interface OrderCancelService {
    void cancelAuthorized(String actor, UUID id, String reason);
}

@RestController
@RequestMapping("/browser/orders")
class BrowserOrderController {
    private final OrderCancelService service;

    BrowserOrderController(OrderCancelService service) {
        this.service = service;
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            @RequestBody CancelCommand request,
            Authentication authentication) {
        service.cancelAuthorized(
                authentication.getName(), id, request.reason());
        return ResponseEntity.noContent().build();
    }
}
~~~

The service must enforce **tenant, ownership, order state, concurrency, and authorization**, even when the CSRF token is valid. Tests with fake services focus on filters; business tests must run real services/DBs. When integrating fully, add validation for `reason` and Problem Details error mapping.

## 5. MockMvc: Testing CORS Preflight and Actual Requests

Use **spring-boot-starter-test** and **spring-security-test** matching your Spring Boot/Security versions. These tests assume the application context loads the Section 4 CORS config and the matching controller/mocked service.

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class BrowserCorsCsrfIT {
    private static final String TRUSTED = "https://app.example.com";
    private static final UUID ORDER_ID =
            UUID.fromString("11111111-1111-4111-8111-111111111111");

    @Autowired MockMvc mvc;
    @MockBean OrderCancelService cancelService;

    @Test
    void allowedPreflightDoesNotRequireSessionOrCsrf() throws Exception {
        mvc.perform(options("/browser/orders/{id}/cancel", ORDER_ID)
                .header(HttpHeaders.ORIGIN, TRUSTED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                        "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                    HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, TRUSTED))
            .andExpect(header().string(
                    HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));

        verifyNoInteractions(cancelService);
    }

    @Test
    void untrustedPreflightCannotGainCorsPermission() throws Exception {
        mvc.perform(options("/browser/orders/{id}/cancel", ORDER_ID)
                .header(HttpHeaders.ORIGIN, "https://attacker.example.net")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                        "content-type"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                    HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));

        verifyNoInteractions(cancelService);
    }

    @Test
    void permittedOriginStillNeedsCsrfOnPost() throws Exception {
        mvc.perform(post("/browser/orders/{id}/cancel", ORDER_ID)
                .header(HttpHeaders.ORIGIN, TRUSTED)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"requested\"}"))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                    HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, TRUSTED));

        verifyNoInteractions(cancelService);
    }

    @Test
    void correctCsrfAndAuthorizedPrincipalAllowMutation()
            throws Exception {
        mvc.perform(post("/browser/orders/{id}/cancel", ORDER_ID)
                .header(HttpHeaders.ORIGIN, TRUSTED)
                .with(user("alice"))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"requested\"}"))
            .andExpect(status().isNoContent())
            .andExpect(header().string(
                    HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, TRUSTED));

        verify(cancelService).cancelAuthorized(
                "alice", ORDER_ID, "requested");
    }

    @Test
    void invalidCsrfHeaderIsRejectedBeforeService()
            throws Exception {
        mvc.perform(post("/browser/orders/{id}/cancel", ORDER_ID)
                .with(user("alice"))
                .with(csrf().useInvalidToken().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"requested\"}"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(cancelService);
    }
}
~~~

**Fixture note:** Spring Boot 3.x uses **@MockBean** in the example; newer Spring Framework/Boot versions provide **@MockitoBean**, so pick the annotation supported by your project. Mocks reset automatically between tests by default. **with(user("alice"))** creates a synthetic principal to isolate CSRF/CORS; **it does not test real browser login or cookies**. **with(csrf())** also supplies a test-configured token without proving SPA token lifecycle. If the CORS filter returns a denial other than 403, untrusted-origin tests should assert **no CORS permission granted** per contract and verify browser behavior separately.

### 5.1. Mandatory Additional Variants to Test

- **Allowed origin with disallowed method:** OPTIONS requesting TRACE → Allow-Methods must not include TRACE.
- **Allowed origin with disallowed custom header:** preflight requesting X-Admin-Override → header must not be allowed.
- **Same hostname, wrong scheme/port:** http://app.example.com or https://app.example.com:8443 → no ACAO unless explicitly allowlisted.
- **Actual requests:** valid GET/POST must include exact ACAO and **Vary: Origin** when cacheable; never use wildcard on credentialed responses.
- **No Origin header:** backend/non-browser calls need no CORS permission, yet must still pass the route's authentication, CSRF, and business authorization checks.

A test **asserting headers only on preflight** does not prove actual responses are configured properly. A test **sending only curl OPTIONS** does not prove browsers send cookies or JS can read responses.

## 6. Testing CSRF: Missing, Invalid, Valid, and Session Lifecycle

CSRF guards a different property than authentication: browsers automatically attach **SESSION** cookies, whereas untrusted sites must not obtain the session-bound CSRF token. In Spring Security, **unsafe methods** like POST/PATCH/PUT/DELETE are protected; GET/HEAD/OPTIONS are considered safe by default, so applications **must never execute commands over GET**.

### 6.1. Four Cases Never to Omit

| Request (Authenticated) | Token | Expectation |
| --- | --- | --- |
| POST /browser/orders/{id}/cancel | Missing | **403**, domain service does not run. |
| Same POST | Wrong or another session's token | **403**, no mutation. |
| Same POST | Valid token | Proceeds to authorization/domain; **204** if order is authorized and valid. |
| GET /browser/orders/{id} | No CSRF token | Not rejected **merely for missing CSRF**; still enforces authentication/permissions. |

With a real DB test, inspect order state before and after both denied branches; **403 status alone is insufficient** if a filter/handler caused side effects before returning the error. In Section 5's MockMvc test, **verifyNoInteractions(cancelService)** proves only that the controller's service was not invoked; DB integration tests provide stronger proof.

### 6.2. Session Rotation, Logout, and SPA Tokens

Browser workflow to verify:

1. Log in and fetch the token from a form or CSRF-token endpoint on the **same/allowlisted origin**; session-bound responses should use **Cache-Control: no-store**.
2. Send valid cookie + token: POST clears the CSRF filter and reaches domain authorization.
3. Logout/re-login or session expiration: **tokens from the prior session must fail** per repository/handler config; the SPA fetches a fresh token.
4. Verify **session cookie Secure, HttpOnly, SameSite**, Domain/Path, and TLS; CSRF tokens never appear in URLs, logs, CDN caches, or CORS responses to unknown origins.

**Spring Security 6** defaults to **deferred CSRF tokens** and **masked** token handling; if an SPA reads tokens from cookies, configure **CookieCsrfTokenRepository and SpaCsrfTokenRequestHandler** compatible with your version rather than simply setting **withHttpOnlyFalse()** and assuming tokens work. Test against real browsers/HTTP responses to catch masked-vs-plain token mismatches.

### 6.3. Origin / Fetch Metadata Are Only Supplementary Layers

Headers like **Origin**, **Referer**, **Sec-Fetch-Site**, and **Sec-Fetch-Mode** can reinforce rules rejecting unsafe cross-site requests. However, a compromised subdomain is still **same-site** with the API; **SameSite=Lax** can send cookies on top-level safe navigations; older browsers may omit Fetch Metadata. Test both **cross-site** and **cross-origin same-site** if trust boundaries exclude subdomains, rather than assuming “SameSite prevents CSRF”.

An HTML form with **application/x-www-form-urlencoded** from an unknown origin can be submitted by a browser without a CORS preflight. If cookies are attached, the server **must reject the request for missing a CSRF token**. Never let form POSTs bypass CSRF merely because the API primarily expects JSON.

## 7. Bearer Resource Server: Classify Token Errors Before Testing

**JWT signature verification, claim validation, and resource authorization are three separate layers.** The resource server must accept access tokens from trusted issuers, targeting this API's audience, within validity windows, with matching scopes; then the domain service decides permissions on the specific order.

| Token / Request Condition | Expected HTTP | Reason and Verification Layer |
| --- | --- | --- |
| No Bearer credential on protected endpoint | **401**, Bearer challenge | Unauthenticated. |
| Malformed token, bad signature, disallowed alg | **401**, usually invalid_token | Token cannot be verified. |
| **exp** expired; **nbf** not yet valid | **401** | Token outside validity window per clock-skew policy. |
| Wrong **iss**, **aud** omits this API | **401** | Token outside trust boundary or issued for another API. |
| Web client ID token used as access token | **401** with proper aud/token-profile checks | Prevents token substitution. |
| Valid token lacking **orders.read** | **403**, optionally insufficient_scope | Authenticated yet lacks authority. |
| Has orders.read, order belongs to another tenant | **403/404** per policy | Business object permission, not signature. |
| Valid token & permissions, resource exists | **200** with right representation | Both layers pass. |

For **opaque tokens**, test via introspection: active=false, expired/revoked, or unreachable introspection must reject (fail closed); verify audience/scope from the configured AS response. Never treat any string shaped like a JWT as proof of a valid access token.

### 7.1. Separating the Bearer Chain from Session Auth

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerSecurityConfig {
    @Bean
    @Order(1)
    SecurityFilterChain bearerChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/bearer/**")
                .sessionManagement(s -> s.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .csrf(AbstractHttpConfigurer::disable)
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/bearer/orders/**")
                            .hasAuthority("SCOPE_orders.read")
                        .anyRequest().denyAll())
                .oauth2ResourceServer(oauth -> oauth.jwt(
                        Customizer.withDefaults()))
                .build();
    }
}
~~~

**Preconditions for this example:** /bearer/** accepts no session/Basic/browser-managed credentials, and **JwtDecoder is configured** to verify issuer, audience, signature, and exp/nbf. Disable CSRF **only on this chain**, never on **/browser/**. Never let wildcard matchers pull session routes into the Bearer-only chain. When both chains exist, verify `@Order` and matchers with integration tests.

Spring Security maps scopes in JWTs to authorities like **SCOPE_orders.read** by default. HTTP status alone does not prove object permissions; controllers/services must check tenant/owner. **Never disable JWT validation to make tests easier**; synthetic auth is fine in pure authorization tests, provided real decoder tests exist in another layer.

## 8. MockMvc: Testing Authorization Once a Valid Principal Exists

Spring Security Test provides the **jwt()** request post-processor to inject a **synthetic JwtAuthenticationToken**. It is useful for testing route scopes and domain services, yet **skips signatures, exp, nbf, issuer, and audience**. Never name a test “rejectsExpiredJwt” if it merely calls **with(jwt())** with a past expiry claim; that test might still let the request through.

Example fixture with controller **GET /bearer/orders/{id}**:

~~~java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record OrderResponse(UUID id, String status) {}
interface OrderReadService {
    OrderResponse findAuthorized(String subject, UUID id);
}

@RestController
@RequestMapping("/bearer/orders")
class BearerOrderController {
    private final OrderReadService service;
    BearerOrderController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderResponse> get(
            @PathVariable UUID id, Authentication authentication) {
        return ResponseEntity.ok(
                service.findAuthorized(authentication.getName(), id));
    }
}
~~~

Testing the SecurityFilterChain with synthetic pre-authenticated tokens:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class BearerScopeIT {
    @Autowired MockMvc mvc;
    @MockBean OrderReadService orderReadService;

    @Test
    void noBearerIsUnauthorized() throws Exception {
        mvc.perform(get("/bearer/orders/11111111-1111-4111-8111-111111111111"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().exists("WWW-Authenticate"));
        verifyNoInteractions(orderReadService);
    }

    @Test
    void authenticatedWithoutReadScopeIsForbidden() throws Exception {
        mvc.perform(get("/bearer/orders/11111111-1111-4111-8111-111111111111")
                .with(jwt().authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
        verifyNoInteractions(orderReadService);
    }
}
~~~

This tests **401 when missing a token** and **403 when lacking authority**. It **does not test cryptography**. Testing invalid tokens requires sending a real Bearer string in the Authorization header against a configured test JwtDecoder/AS rather than using jwt(). In an application context using a JWT resource server, you may supply a test fake/JWKS decoder so the context boots without contacting a production issuer.

### 8.1. Object/Tenant Permissions Must Be Tested in Service and DB

To test BOLA, seed two orders in two tenants and two principals holding **orders.read**. A tenant A token requesting tenant B's order must return **403 or 404** per policy without exposing order B. **Do not mock the repository to always return order A**: that test proves nothing about query tenant predicates. Never assume SCOPE_orders.read grants access to all orders.

### 8.2. Never Mix OAuth JWT Tests with Session CSRF

A **Bearer GET** missing a token returns 401; a **session POST** missing CSRF returns 403 before reaching the service. If a single chain accepts both cookies and Bearer tokens, explicitly document under what conditions CSRF is exempted, why it is safe, and test each branch. **Token format (JWT vs opaque) does not determine CSRF risk**; whether the browser attaches credentials automatically does.

## 9. Real JwtDecoder: Testing Signatures, Issuer, Audience, and Time

To prove forged/invalid tokens are rejected, generate a **test-only RSA key pair**, sign JWTs with the test private key, and decode/verify using the trusted public key. Never connect to production issuers, hardcode production secrets, or use the **jwt()** post-processor in this test.

### 9.1. JUnit Testing Cryptography and Claims

Spring Security OAuth2 JOSE + Nimbus JOSE JWT example (included in the Resource Server JWT stack):

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.*;

import static org.junit.jupiter.api.Assertions.*;

class AccessTokenDecoderTest {
    private static final String ISSUER =
            "https://issuer.test.example/realms/shop";

    private static KeyPair newRsaKey() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    private static NimbusJwtDecoder decoder(KeyPair trustedKey) {
        NimbusJwtDecoder result = NimbusJwtDecoder
                .withPublicKey((RSAPublicKey) trustedKey.getPublic())
                .build();
        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains("orders-api")
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error("invalid_token",
                                "Wrong token audience", null));
        result.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        JwtValidators.createDefaultWithIssuer(ISSUER),
                        audience));
        return result;
    }

    private static String signed(
            KeyPair signingKey, String issuer, String audience,
            Instant expiresAt) throws Exception {
        var claims = new JWTClaimsSet.Builder()
                .issuer(issuer)
                .subject("alice")
                .audience(audience)
                .issueTime(Date.from(Instant.now().minusSeconds(10)))
                .expirationTime(Date.from(expiresAt))
                .claim("scope", "orders.read")
                .build();
        SignedJWT token = new SignedJWT(
                new JWSHeader.Builder(JWSAlgorithm.RS256)
                        .type(JOSEObjectType.JWT).build(),
                claims);
        token.sign(new RSASSASigner(
                (RSAPrivateKey) signingKey.getPrivate()));
        return token.serialize();
    }

    @Test
    void acceptsValidSignatureIssuerAudienceAndLifetime()
            throws Exception {
        KeyPair trusted = newRsaKey();
        String token = signed(trusted, ISSUER,
                "orders-api", Instant.now().plusSeconds(300));
        assertEquals("alice", decoder(trusted).decode(token).getSubject());
    }

    @Test
    void rejectsSignatureFromUntrustedKey() throws Exception {
        KeyPair trusted = newRsaKey();
        String forged = signed(newRsaKey(), ISSUER,
                "orders-api", Instant.now().plusSeconds(300));
        assertThrows(JwtException.class,
                () -> decoder(trusted).decode(forged));
    }

    @Test
    void rejectsWrongAudienceAndIssuer() throws Exception {
        KeyPair trusted = newRsaKey();
        var verifier = decoder(trusted);
        String wrongAudience = signed(trusted, ISSUER,
                "other-api", Instant.now().plusSeconds(300));
        String wrongIssuer = signed(trusted,
                "https://untrusted.test.example",
                "orders-api", Instant.now().plusSeconds(300));
        assertThrows(JwtException.class,
                () -> verifier.decode(wrongAudience));
        assertThrows(JwtException.class,
                () -> verifier.decode(wrongIssuer));
    }

    @Test
    void rejectsExpiredToken() throws Exception {
        KeyPair trusted = newRsaKey();
        String expired = signed(trusted, ISSUER,
                "orders-api", Instant.now().minusSeconds(300));
        assertThrows(JwtException.class,
                () -> decoder(trusted).decode(expired));
    }
}
~~~

**Verification point:** a validly signed JWT with the **wrong audience** is still rejected; a JWT with the right issuer/audience signed by an **untrusted key** is also rejected. Expire tokens by several minutes to avoid flakiness from small clock-skew tolerances. Also test **future nbf**, malformed tokens, disallowed JWT algorithms, and **web-client ID tokens** per your authorization server's profile.

In the application, JwtDecoder must check **both issuer and audience**: some setups configure only an issuer URI without **automatically enforcing Orders API's audience**. If a resource server checks only signature/issuer/exp, the wrongAudience test catches that missing validator. For opaque tokens, replace cryptographic checks with an introspection stub testing **active=false, wrong audience/scope, AS timeouts, and fail-closed**.

### 9.2. Wiring the Real JwtDecoder into HTTP Integration Tests

Unit tests on the decoder prove validation logic, yet do not prove **BearerTokenAuthenticationFilter** maps failures to 401 properly. An integration fixture should inject a **JwtDecoder trusting the test public key** into the Spring context and pass real signed JWTs over the HTTP header:

~~~java
// Inside @SpringBootTest with a test JwtDecoder trusting the fixture's public key.
mvc.perform(get("/bearer/orders/{id}", orderId)
        .header("Authorization", "Bearer " + invalidSignedToken))
    .andExpect(status().isUnauthorized())
    .andExpect(header().exists("WWW-Authenticate"));
~~~

**The snippet** depends on **mvc, orderId, and invalidSignedToken** from the integration fixture. Valid JWTs missing authorities must be tested for 403; valid tokens with scopes targeting another tenant must be tested in domain service/DB tests. **Never mock JwtDecoder to always return a valid token** and claim signature/issuer/expiry checks are tested.

### 9.3. Challenges and Displayed Errors

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
~~~

The Bearer challenge may include error when a token is invalid; a missing token may include only **WWW-Authenticate: Bearer** without an error parameter. **403 insufficient_scope** may include a Bearer challenge describing the scope, without necessarily sharing the same body as 401. Assert statuses/headers against the **configured security entry point / AccessDeniedHandler**, rather than locking down internal library error prose as a contract. Never put raw tokens, keys, secret claims, or stack traces into Problem Details or logs.

## 10. Browser-Level Tests: Why MockMvc and curl Are Not Enough

**MockMvc** tests Spring filters and controllers without enforcing real browser cookie or CORS policies. **curl** can send any Origin/cookie/header and always reads the response regardless of Access-Control-Allow-Origin. For “browser-only” bugs, test in a real browser via Playwright, Selenium/WebDriver, or authorized manual verification on staging.

### 10.1. Two Test Origins and Three Request Patterns

Set up:

- **https://app.example.com**: trusted SPA allowlisted in API CORS.
- **https://attacker.example.net**: simulated untrusted origin **excluded** from the allowlist.
- **https://api.example.com**: API cleanly separating cookie session routes and Bearer routes.

For each origin, observe **whether the request is sent, whether cookies attach, whether JS can read the response, and whether the DB mutates**. Use synthetic test data, never real orders.

| Browser Experiment | Key Observation |
| --- | --- |
| Trusted SPA fetches cross-origin GET with credentials include | CORS lets JS read response; cookies attach only if Domain/SameSite/Secure/browser policy permit. |
| Trusted SPA fetches JSON POST + valid X-CSRF-TOKEN | Preflight passes, actual POST runs, service checks permissions, mutates only authorized order. |
| Trusted SPA POSTs missing or invalid CSRF token | May pass CORS, yet server rejects **403**, DB unchanged. |
| Unknown origin fetches JSON POST + custom header | Preflight grants no CORS permission; browser blocks sending the subsequent non-simple actual request. |
| Unknown origin submits simple HTML form POST | Browser can send POST; if ambient credentials attach, **server CSRF still blocks it**. |
| Unknown origin attempts GET fetch and reads response | JS cannot read response when CORS denies, yet never cite that as proof auth/domain checks work. |
| Same-site subdomain yet cross-origin | Never assume trusted purely from SameSite; test CORS/Origin and CSRF tokens separately. |

**Never draw conclusions solely from “CORS blocked” in DevTools.** A form-style actual request may already have hit the server. Tests must cross-check **redacted access logs, trace IDs, and post-request DB state**. If cookies were withheld due to SameSite or third-party-cookie rules, the test has not yet proven the CSRF filter works; ensure a fixture where session credentials actually transmit.

### 10.2. A Command to Inspect Headers, Not a Replacement for Browser Tests

~~~bash
curl -i -X OPTIONS \
  'https://api.example.com/browser/orders/11111111-1111-4111-8111-111111111111/cancel' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

This command is purely for inspecting HTTP/CORS headers **in authorized environments**. Curl neither enforces SameSite nor runs CORS blocking, and does not prove browser cookies/CSRF tokens work. Never put production session cookies or access tokens into shell history or test logs.

## 11. Regression Matrix and Avoiding False-Positive Tests

| ID | Target | Test Layer | Assertion |
| --- | --- | --- | --- |
| R01 | Preflight for allowed origin, valid method/header | MockMvc + browser | Exact ACAO, proper credentials, preflight succeeds without login/CSRF. |
| R02 | Disallowed origin, scheme, port, or method | MockMvc + browser | No CORS permission granted; browser cannot read/send non-simple actual requests. |
| R03 | Actual response for allowed origin | MockMvc | ACAO, Vary, and content match contract. |
| R04 | HTML form POST without CSRF token | Browser + DB | Zero side effects even though CORS does not block forms. |
| R05 | Session POST missing or wrong token | MockMvc + DB | 403, service skipped / DB unchanged. |
| R06 | Session POST with valid token | MockMvc + service/DB | Clears CSRF, still checks owner/tenant; succeeds per contract. |
| R07 | Safe GET without CSRF token | MockMvc | Zero mutations; authentication/authorization still run. |
| R08 | Login/logout/session rotation | Browser | Old tokens fail lifecycle policy; cookie flags accurate. |
| R09 | Missing or malformed Bearer token | MockMvc with real decoder | 401, Bearer challenge, domain service skipped. |
| R10 | JWT wrong signature/alg/iss/aud; invalid exp/nbf | Decoder + HTTP integration | Token rejected; response matches contract. |
| R11 | Valid JWT lacking scope | MockMvc | 403 for missing authority; service skipped. |
| R12 | Valid JWT, right scope, wrong tenant | Service/DB + HTTP | 403/404, resource never leaked. |
| R13 | Opaque introspection active=false/timeout | AS stub + HTTP | Never fails open; status/challenge per policy. |
| R14 | CORS/CSRF/Authorization combined | Browser end-to-end | No chain ordering or config lets one control bypass another. |

### 11.1. Common False Positives

**“CORS test passed because OPTIONS returned 200.”** If OPTIONS lacks valid ACAO or has wrong allowed headers/methods, browsers still reject requests. Inspect response headers and real browser behavior.

**“CSRF test passed because POST returned 403.”** The 403 could stem from missing authorization or CORS rejection before reaching the CSRF filter. Supply an **authorized principal**, a valid origin, and vary only the CSRF token while asserting zero side effects.

**“Token expiry test passed because I set a past exp in jwt().”** The test post-processor creates a synthetic Authentication and **bypasses the decoder**. Use a real signed JWT with a real decoder via the Authorization header.

**“Token is valid so 200 is enough.”** You may have skipped audience, tenant, or scope checks; add negative tests distinguishing authorities and include foreign-tenant resources in fixtures.

**“Swagger UI works, so any browser can call it.”** Swagger differs in origin, auth flow, and cookie state from production frontends. Test using the application's actual scheme, host, port, and browser configuration.

### 11.2. Organizing CI Execution

- **Fast, every pull request:** pure validator/unit tests, Spring MockMvc CORS/CSRF/scope checks; never contact production issuers or databases.
- **Integration on security/config changes:** DB fixtures, test RSA-signed tokens, real JwtDecoder, opaque introspection stubs, expiry/issuer/audience errors, tenant data.
- **Browser/security regression:** app/API over HTTPS across two or more test origins, cookie policies, preflights, session rotation, cross-site forms, side-effect checks.
- **Pre-deploy:** audit CORS allowlists, cookie Domain/SameSite/Secure flags, public endpoints, login redirects, CSRF exemptions, proxy Forwarded headers, token issuer/JWKS/audience, and gateway integration tests.

Run tests with **stable clocks and key material**; avoid tokens expiring within milliseconds to prevent flakiness. When tests require ports/TLS, isolate environments and clean up fixtures afterward. Never call production authorization servers or use real sessions in automated security tests.

## 12. Exercise: Three Faulty Outcomes on the Same Orders API

**Scenario:** an SPA on **https://app.example.com** calls Orders API on **https://api.example.com** with two route branches: **/browser/orders** (session cookies) and **/bearer/orders** (access tokens). Current test findings:

1. Preflight from app.example.com to /browser/orders returns 401.
2. Preflight from attacker.example.net receives **Access-Control-Allow-Origin: *** and **Access-Control-Allow-Credentials: true**.
3. POST with a valid session and no CSRF token still cancels the order.
4. A JWT with aud=other-api can still read /bearer/orders.
5. A token with valid issuer/audience lacking orders.read returns 200.

**Tasks:** (a) identify the defect at each layer and how to fix it, (b) write at least six tests covering both allow and deny cases, (c) explain why jwt() does not prove audience validation, (d) state when to use 401, 403, and 404, and (e) propose checks showing how browser outcomes differ from MockMvc.

**Guidance:** CORS must process preflights before authentication; allowlist only **https://app.example.com** with credentials, never wildcard. Session routes must enable CSRF and reject missing/bad tokens before side effects. JwtDecoder needs validators for **aud=orders-api**, issuer, lifetime, and signature; GET requires scope orders.read, followed by domain-service tenant checks. Test allowed/rejected CORS, missing/bad/valid CSRF, wrong-aud/bad-sig/expired JWTs, valid JWT missing scope, and foreign-tenant objects. Use **401** for unauthenticated/invalid tokens; **403** for missing permissions or CSRF (distinguishing reasons in logs); **404** per resource-hiding policy. Browser tests must confirm cookies actually transmit, JS can read responses, and the DB stays unchanged on denial.

## 13. Checklist Before Declaring “Security Tests Pass”

- [ ] CORS: verified **preflight and actual responses**, exact scheme/host/port, methods/headers, credentials, and Vary; no wildcard on credentialed CORS.
- [ ] CSRF: **session/cookie unsafe methods** require tokens, with missing/invalid/valid tested; GET never executes commands.
- [ ] Tested from an untrusted origin using **HTML forms** and a real browser, not fetch preflight alone.
- [ ] Cookie flags **Secure/HttpOnly/SameSite/Domain/Path** and post-login/logout token lifecycle verified.
- [ ] Stateless Bearer-only routes and browser-session routes have **separate security chains/matchers** without misapplying CSRF exemptions.
- [ ] Bearer/JWT: tested malformed, bad signature, issuer, audience, and exp/nbf through a **real decoder**; never used synthetic jwt() to prove cryptography.
- [ ] Valid token missing scope → **403**; valid scope targeting foreign tenant → **403/404** with zero content leaked.
- [ ] Appropriate **WWW-Authenticate** on 401; no tokens, stack traces, or PII leaked in error responses or logs.
- [ ] Every key negative test confirms **services do not run or DB data stays unchanged**.
- [ ] CI runs unit/MockMvc/decoder tests, DB/AS-stub integration tests, and HTTPS browser tests at their proper boundaries.

**Conclusion:** testing CORS, CSRF, and invalid tokens cannot be reduced to a single “200 or 403” check. You must **prove the exact trust boundary** at each layer: browsers may send/read valid CORS requests, unsafe cookie requests carry valid CSRF tokens, Bearer tokens undergo real signature and claim verification, and every actor acts only on authorized resources. **MockMvc, decoder integration tests, and browser tests complement one another**—none replaces the others.
