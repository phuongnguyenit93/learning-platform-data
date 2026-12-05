# Mobile Clients Sharing a Backend That Serves Browsers

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a single Spring Security backend may serve **browser websites/SPAs**, **native mobile apps (Android/iOS)**, and sometimes **WebViews** embedded inside mobile apps. These three environments do not necessarily use the same credential types or face the same Cross-Site Request Forgery (CSRF) risk.

A common but flawed decision is "mobile doesn't need CSRF, so disable CSRF across the entire REST API." That can leave endpoints for **cookie-based login, account updates, payments, logout, or browser session refresh** exposed to forged requests. Conversely, enforcing session-cookie CSRF tokens on a native mobile client that only sends **Authorization: Bearer** can trigger unnecessary 403 errors.

The goal is to identify **which authentication mechanism the server accepts on each request path**, then organize SecurityFilterChains, CSRF, CORS, sessions, and tests accordingly. This lesson covers both **Servlet** and **Reactive/WebFlux**, connecting with security headers, CSP, HSTS, the HTTP firewall, and session protection.

After this lesson, learners will be able to:

1. Distinguish **native mobile**, **mobile browser**, **WebView**, and **web SPA** without inferring safety solely from device labels.
2. Explain why cookie/browser-managed authentication enables CSRF, while **Bearer-only** APIs where clients explicitly attach tokens follow a different model.
3. Separate **mobile Bearer APIs** and **browser cookie APIs** with clear security chains/routing while reusing backend business services.
4. Use **OAuth 2.0 Authorization Code + PKCE** for native apps when an appropriate authorization server is present; store tokens in OS secure storage rather than hardcoding secrets.
5. Design a CSRF bootstrap GET for browsers and handle tokens across login/logout or session changes.
6. Configure **HttpSecurity** on Servlet and **ServerHttpSecurity** on WebFlux without mixing classes across stacks.
7. Test that mobile POSTs need no CSRF when Bearer is valid, while browser POSTs lacking CSRF are still rejected.
8. Evaluate **WebViews, HTTP library cookie jars, CORS, session fallbacks, and refresh/logout endpoints** as exceptions needing dedicated policies.

## 1. Architectural Problem: One Backend, Multiple Client Environments

Suppose an e-commerce system has:

- **Web SPA** at https://shop.example.com, logging in via **JSESSIONID** session cookie and calling https://api.example.com.
- **Native mobile app** on iOS/Android, obtaining access tokens from an OAuth/OIDC provider and sending **Authorization: Bearer** to https://api.example.com.
- **Spring Security backend** with shared business services for accounts, carts, orders, and payments.
- **WebView** occasionally opening a checkout or support page; HTML inside a WebView can carry cookies/sessions and must never be assumed "native."

Two requests may both create an order while carrying different credentials:

~~~http
POST /api/mobile/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json

{"sku":"P100","quantity":1}
~~~

~~~http
POST /api/web/orders HTTP/1.1
Host: api.example.com
Origin: https://shop.example.com
Cookie: JSESSIONID=session-abc
X-CSRF-TOKEN: token-from-this-session
Content-Type: application/json

{"sku":"P100","quantity":1}
~~~

Both endpoints can invoke the same **OrderApplicationService.placeOrder(...)**. What needs separation is the **HTTP security boundary**, not necessarily duplicating business logic.

~~~mermaid
flowchart TD
    W["Web SPA in browser"] -->|Session cookie + CSRF header| WB["/api/web/**"]
    M["Mobile native HTTP client"] -->|Authorization Bearer| MB["/api/mobile/**"]
    V["Mobile WebView or browser"] -->|Cookies and browser behavior| WB
    WB --> WC["Browser SecurityFilterChain: CSRF + CORS + session"]
    MB --> MC["Mobile SecurityFilterChain: Bearer-only + stateless"]
    WC --> S["Shared application services"]
    MC --> S
    S --> D["Repositories and business data"]
~~~

This is **one clear routing pattern**, not a requirement that every application create two URLs for every business action. If a system insists on a single URL, it must carefully design authentication selection and policies before skipping CSRF checks. Separate URL paths are usually easier to verify, audit, and keep mistake-free.

### 1.1. Table for Determining CSRF by Credential Delivery

| Actual Client | Credential Accepted by API | Does Browser Auto-Attach Credential? | CSRF Assessment |
| --- | --- | --- | --- |
| Desktop/mobile browser, cookie-session SPA | Session cookie | Yes on matching requests | **Requires CSRF** for unsafe operations |
| Browser using JWT in an HttpOnly cookie | JWT cookie | Yes | **Requires CSRF evaluation**, even if server is stateless |
| Native iOS/Android via HTTP library, Bearer only | App-attached Authorization | No browser auto-attaching token for another site's requests | **Usually no synchronizer CSRF token needed** on Bearer-only API |
| Native HTTP library managing session cookies | Cookie jar auto-sends on matching requests | Library-level auto-sending; does not mean arbitrary websites control the library | Evaluate actual threat model, especially WebViews and deep links |
| Cookie-logged-in WebView | Cookies inside WebView | Can be auto-sent by web engine | **Protect like a website** |
| Native app using system browser for OAuth login | Authorization server cookies in browser | Yes on authorization web pages | Authorization server still needs CSRF/state; native client follows PKCE/state |
| Mobile app opens website in system browser | Browser cookies | Yes | Target website keeps normal CSRF |
| SPA sends JS-attached Bearer only, backend strictly rejects cookie fallback | Authorization Bearer | Not auto-attached in cross-site HTML forms | Traditional CSRF generally inapplicable to that route; **XSS remains dangerous** |

**Never rely on User-Agent, app name, X-Mobile-App headers, or absent Origin to drop CSRF.** Any of those can be spoofed by HTTP clients; malicious websites can send simple requests and browsers can attach cookies. The protection boundary should come from **routing + authentication contracts** that the server truly enforces.

## 2. CSRF Belongs to the Credential Mechanism, Not the Device Type

CSRF occurs when an attacking site can make a victim's browser send a request to a target site and **the browser automatically attaches server-accepted credentials**. The attacker does not need to know the session cookie value to submit an HTML form POST; whether the browser sends the cookie depends on SameSite and request context.

### 2.1. Browser Cookie Sessions

For example, a user is logged into shop.example.com. Another site can attempt a form POST to the shop's API. If the endpoint relies on session cookies without CSRF checks, the browser may send valid credentials in certain contexts. **CORS does not replace CSRF**, because simple form requests reach the server even when JavaScript cannot read the response.

Defense layers should work together:

- **HttpOnly, Secure, SameSite** session cookies per deployment.
- **CsrfFilter** (Servlet) or **CsrfWebFilter** (Reactive) for state-changing methods.
- **Authentication and authorization** independent of CSRF tokens.
- **CORS allowlists** when SPAs run cross-origin and need cookies.
- **CSP/encoding against XSS**, since same-origin XSS can leverage CSRF tokens.
- **HTTPS/HSTS**, Origin/Fetch Metadata checks if adding supplementary policies, and an HTTP firewall to drop anomalous requests.

### 2.2. Mobile Bearer-Only

On a native app, normal requests are constructed by an HTTP library; arbitrary web pages cannot force the app's library to attach its access token. If the resource server **only** accepts Bearer tokens in the Authorization header, an attack HTML form in a browser does not automatically know the mobile Bearer token.

Therefore, **do not force native mobile apps to send CSRF cookies + headers just to call a Bearer-only API**. Instead, the mobile API needs:

- Verification of token signature, issuer, audience, expiration, and scopes per JWT or opaque token type.
- Per-user and business-level authorization; a valid Bearer token does not authorize modifying every order.
- Standard TLS and certificate validation; never disable certificate checks in production.
- Protecting tokens from leaking on devices, logs, screenshots, analytics, and URLs.
- Refresh/revocation and token lifecycles aligned with the token issuer.

**Bearer-only is a mandatory condition for this decision.** If the same route also accepts **session cookies** or HTTP Basic as fallback, seeing an Authorization header is insufficient to drop CSRF: a browser could still authenticate requests via the fallback path.

### 2.3. WebViews and Mobile Browsers Are Not Native HTTP

**Android WebView**, **WKWebView**, browser tabs, and HTML pages run inside a browser engine and share web characteristics:

- Cookie jars, navigation, same-origin/CORS, and form or fetch submission under browser rules.
- When an API accepts WebView cookies, **CSRF still applies**.
- An HTML screen inside an app does not automatically become a "trusted native request."
- JavaScript bridges, if present, must enforce origin/content checks and never expose tokens/native credentials to untrusted pages.
- Cookie sharing between WebView, system browser, and native HTTP clients **depends on platform and APIs**; never assume cookie stores are shared.

OAuth logins for native apps should prefer **external user-agents / system browsers** per native app guidelines rather than collecting passwords inside an embedded WebView. And if a website is later opened, that website must keep its own defenses.

## 3. Designing Two API Contracts on the Same Backend

A highly testable approach is separating browser and mobile routes:

| Endpoint Group | Authentication | CSRF | CORS | Session |
| --- | --- | --- | --- | --- |
| **/api/mobile/** | Bearer-only resource server | No traditional CSRF token required **if guaranteed no cookie acceptance** | Native HTTP needs no CORS; browsers calling this group need separate assessment | Stateless |
| **/api/web/** | Cookie session | Enable CSRF for unsafe requests | SPA origin allowlist with credentials | Browser session |
| **GET /api/csrf** | Anonymous or authenticated per contract | Token-issuing GET | Only trusted origins may read JSON token | Bound to session |
| **POST /login and POST /logout** | Browser form/session | Typically requires CSRF | CORS if SPA calls cross-origin | Cookie auth lifecycle |
| **/oauth2/** or auth server endpoints | Per OAuth/OIDC | Flow-specific state/PKCE/CSRF defenses | Do not assume identical policy to business APIs | Per authorization server |

**If you use /api/mobile/** to disable CSRF while that endpoint still automatically accepts session cookies, the design violates the Bearer-only condition. Block cookie fallback in the authentication chain and test it explicitly. Never treat a URL prefix alone as proof of safety.

### 3.1. Shared Logic Belongs in Application Services

Example application structure:

~~~text
HTTP /api/web/orders
    -> Spring Security browser chain (session + CSRF)
    -> WebOrderController
    -> OrderApplicationService.placeOrder(currentUser, request)

HTTP /api/mobile/orders
    -> Spring Security mobile chain (Bearer JWT, stateless)
    -> MobileOrderController
    -> OrderApplicationService.placeOrder(currentUser, request)

Both flows:
    -> Domain validation, ownership checks, transactions, audit, rate limits
~~~

Controllers or adapters must read the **authenticated request principal**, never trusting a client-supplied userId in JSON. The same service must enforce business invariants and object-level authorization regardless of whether the caller is web or mobile.

### 3.2. Never Disable CSRF by User-Agent or Self-Declared Headers

A dangerous anti-pattern:

~~~java
// DO NOT USE: User-Agent/Headers can be spoofed.
// If the backend still accepts cookies, this rule punches a hole in CSRF.
.csrf(csrf -> csrf.ignoringRequestMatchers(request ->
    "mobile".equals(request.getHeader("X-Client-Type"))
))
~~~

Likewise, never bypass CSRF simply because a request carries an **Authorization header** if that chain can still authenticate via cookies when Authorization is empty, wrong, or handled by another authentication provider.

What tests must prove is that **each route allows only the authentication mechanism matching its CSRF policy**.

## 4. Native Clients: Tokens and Secure Login Lifecycles

A native app is a **public OAuth client**: code running on a user's device cannot hold a static client secret like a backend server. When using an OAuth/OIDC provider, the standard choice is **Authorization Code Flow with Proof Key for Code Exchange (PKCE)** and the system browser.

### 4.1. Illustrative OAuth2 Authorization Code + PKCE Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Native app
    participant Browser as System browser
    participant AS as Authorization server
    participant API as Spring Resource Server
    App->>App: Generate code_verifier, code_challenge, and state
    App->>Browser: Open authorization request + challenge + state
    Browser->>AS: Sign in and consent
    AS-->>App: Registered redirect URI, code, and state
    App->>App: Verify state and redirect URI
    App->>AS: Exchange code + code_verifier for tokens
    AS-->>App: Access token; refresh token if issued
    App->>API: Authorization Bearer access_token
    API->>API: Validate token, scope, permissions
    API-->>App: Authorized data
~~~

Here:

- **PKCE** binds the authorization code to the device/client that initiated the transaction, mitigating code interception.
- **state** binds responses to requests and prevents authorization response injection/CSRF in the OAuth flow.
- Use a **redirect URI** properly registered for native apps (app-claimed HTTPS link/universal link/app link or protected custom scheme).
- **OIDC nonce** when using ID tokens must follow the spec; never use an ID token instead of an access token to call APIs unless explicitly designed that way.
- The authorization server's browser pages have their own cookies and web defenses; a Bearer-only native resource API does not need XSRF cookies because of that.

**Never embed a static client secret inside an APK/IPA** expecting it to stay secret. Never mint JWTs inside the client app; access tokens must be issued and verified by trusted authorities.

### 4.2. Storing Credentials in Native Apps

Use **iOS Keychain** or **Android Keystore paired with platform-supported secure credential storage**. Avoid storing raw refresh tokens in plain SharedPreferences, WebView localStorage, logcat, or crash reports.

Tokens should carry least-privilege scopes, appropriately short access token lifetimes, and refresh token rotation/revocation per authorization server policy. On mobile logout, clear local credentials **and** call token revocation or sign-out endpoints if supported; clearing UI state does not invalidate issued tokens.

### 4.3. Native HTTP Requests Attach Credentials Explicitly

For example, Retrofit/OkHttp or URLSession on native creates HTTPS requests and explicitly attaches Authorization from a token manager:

~~~http
PATCH /api/mobile/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer access-token-issued-for-mobile
Content-Type: application/json

{"displayName":"Nguyen A"}
~~~

A normal native HTTP client **is not blocked by browser CORS**. Never add Access-Control-Allow-Origin: * or enable credentials=true just to "support mobile"; CORS is a browser mechanism, not API authorization.

However, native apps must protect credentials, verify TLS, and handle **401** errors when tokens expire. A **403** response may indicate missing scopes/roles rather than missing CSRF.

## 5. Browsers: Auto-Sent Cookies and CSRF Token Lifecycle

For browser apps using session cookies, the browser can automatically attach cookies on matching requests. CSRF tokens are obtained from HTML/JSON responses or JS-readable cookies depending on the chosen repository and request handler.

~~~http
GET /api/csrf HTTP/1.1
Host: api.example.com
Origin: https://shop.example.com
Cookie: JSESSIONID=browser-session
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/json

{"headerName":"X-CSRF-TOKEN","token":"masked-or-raw-per-handler"}
~~~

On POST:

~~~http
POST /api/web/orders HTTP/1.1
Host: api.example.com
Origin: https://shop.example.com
Cookie: JSESSIONID=browser-session
X-CSRF-TOKEN: masked-or-raw-per-handler
Content-Type: application/json

{"sku":"P100","quantity":1}
~~~

**HeaderName and token must match the active request handler.** In Spring Security 6 Servlet, request attributes can emit XOR-masked tokens to mitigate BREACH. If the frontend GETs a JSON token, send back the exact JSON value to a handler that decodes masked headers; do not pair it with a handler assuming every header is a raw token from an XSRF cookie.

### 5.1. Browser Login/Logout Can Clear CSRF Tokens

In Servlet, **CsrfAuthenticationStrategy** and **CsrfLogoutHandler** may clear old CSRF tokens when authentication or logout succeeds. A new token may be materialized on the next GET due to deferred loading.

Recommended cycle:

~~~text
GET /api/csrf while anonymous -> token A
POST /login with A and anonymous session cookie
Login succeeds -> session may rotate, A may be cleared
GET /api/csrf with current cookie -> token B
POST /api/web/orders with B
POST /logout with current token B
Logout succeeds -> fetch token C for anonymous state if needed
~~~

**Never clear the frontend CSRF token before sending POST logout.** Cookie-based logout can be CSRF-protected; clearing the token beforehand causes the logout request itself to be blocked.

### 5.2. Cross-Origin SPAs Must Coordinate Credentials and CORS

If the SPA is at **https://shop.example.com** and the API is at **https://api.example.com**, they are cross-origin even if same-site. For cookie-based APIs:

~~~javascript
const API = "https://api.example.com";

async function fetchCsrf() {
  const response = await fetch(API + "/api/csrf", {
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("CSRF bootstrap failed: " + response.status);
  }
  return response.json();
}

async function createOrder(order) {
  const csrf = await fetchCsrf();

  const response = await fetch(API + "/api/web/orders", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(order)
  });

  if (!response.ok) throw new Error("Request denied: " + response.status);
  return response.status === 204 ? null : response.json();
}
~~~

**credentials: include does not let JavaScript read host-only cookies belonging to api.example.com** via document.cookie on shop.example.com. Therefore, a JSON token-issuing endpoint with a CORS allowlist is usually better than widening the XSRF cookie Domain just so the frontend can read it.

Token GET and POST must share the same session/cookie. CORS responses need **Access-Control-Allow-Origin: https://shop.example.com** (no wildcard) and **Access-Control-Allow-Credentials: true**. OPTIONS preflight typically carries no session cookie and must be handled by CORS before authentication.

## 6. Decision Matrix Before Writing Configuration

Before disabling CSRF for an API group, answer every question:

| Question | If Yes | Action |
| --- | --- | --- |
| Can a browser send server-accepted credentials without knowing a secret? | Cookie/session/Basic | CSRF must be evaluated/enabled for unsafe methods |
| Does the route accept only client-attached Bearer with zero cookie fallback? | Bearer-only | Can disable CSRF on a chain restricted to that route, keeping authz/token validation |
| Does the native app use WebView/embedded HTML logging in with cookies? | Web credential | Treat routes under browser policy |
| Does a mobile HTTP library have a cookie jar without browser-origin interaction? | Native-only cookies | Analyze threat model rather than inferring from the word "mobile" |
| Do refresh/logout use cookies? | Browser-managed refresh | Protect those endpoints per cookie policy, even when business APIs use Bearer |
| Does the API accept both cookies and Bearer on the same path? | Mixed credentials | Design explicit separation/constraints; never drop CSRF just by header presence |
| Does a cross-origin SPA call a cookie-auth API? | Cross-origin browser | credentials include + exact CORS allowlist + CSRF |
| Does the app support offline/deep-link flows? | External input into native app | Validate links/intents and actions; never auto-fire sensitive requests from links |

The next sections implement this policy using **two SecurityFilterChains** in Servlet and **two SecurityWebFilterChains** in WebFlux, sharing business logic.

## 7. Servlet: Two SecurityFilterChains with Different Auth Policies

Reference approach for **Spring Boot 3, Spring Security 6.x, and Java 17+**. Assumptions:

- **/api/mobile/** accepts only JWT Bearer access tokens.
- **/api/web/** accepts browser session cookies and keeps CSRF enabled.
- GET **/api/csrf** issues tokens for browsers.
- Web formLogin/logout default to **/login** and **/logout** in this demo config.
- Business actions are handled by a shared service.

### 7.1. Higher-Priority Filter Chain for Mobile Bearer-Only

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MultiClientSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mobileApiSecurity(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/mobile/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .requestCache(cache -> cache.disable())
            .formLogin(form -> form.disable())
            .httpBasic(basic -> basic.disable())
            .logout(logout -> logout.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/mobile/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserSecurity(HttpSecurity http)
            throws Exception {
        return http
            // Catch-all chain: handles /api/web/**, /api/csrf,
            // /login, and /logout.
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/web/**").authenticated()
                .anyRequest().permitAll())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
~~~

**Why two filter chains?**

1. Spring Security selects **the first chain with a matching securityMatcher**. Thus **@Order(1)** captures mobile paths before the catch-all browser chain.
2. The mobile chain configures only **JWT resource server**, disables formLogin and HTTP Basic, sets stateless session policy, and imposes no CSRF requirement on the Bearer-only group.
3. The browser chain retains default CSRF for unsafe methods alongside session login and logout.
4. The browser chain does **not** restrict its securityMatcher to /api/web/**, because in this example it must also protect **POST /login** and **POST /logout** at their default paths. Narrowing the chain improperly could leave login/logout outside the intended chain.
5. Mobile scope **SCOPE_orders.write** is enforced on POST order creation; scopes alone do not replace ownership and business authorization in services.
6. Only the mobile chain has **csrf.disable()**. Never interpret this as "REST APIs always disable CSRF."

**Mandatory design constraint:** The resource server must be configured with **issuer-uri**, **jwk-set-uri**, or a matching decoder/introspection setup to validate access tokens, verifying issuer/audience/scope per system rules. The Java snippet above **does not issue access tokens itself**. Never use an ID token as an API access token.

### 7.2. Why Not Disable CSRF by Authorization Header?

Anti-pattern:

~~~java
// DO NOT USE when the same chain also accepts session cookies.
.csrf(csrf -> csrf.ignoringRequestMatchers(request ->
    request.getHeader("Authorization") != null
))
~~~

A request containing an Authorization header does not prove the backend ultimately authenticates **via Bearer**. If cookie fallback or multiple authentication providers exist, another path may still accept cookies. **User-Agent**, empty Origin, or X-Client-Type headers are likewise untrustworthy security signals.

In the split-path pattern, the mobile chain is strictly bounded by route and credential mechanism, making code review, testing, and blast-radius control clear.

### 7.3. CORS for Browser Origins, Not Mobile Authorization

If a browser SPA at https://shop.example.com calls the API at https://api.example.com with cookies, configure CORS for the browser chain. Native HTTP clients are not governed by browser CORS; there is no reason to allow every Origin just so mobile works.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://shop.example.com"));
    cors.setAllowedMethods(List.of(
        "GET", "POST", "PUT", "PATCH", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/web/**", cors);
    source.registerCorsConfiguration("/api/csrf", cors);
    source.registerCorsConfiguration("/login", cors);
    source.registerCorsConfiguration("/logout", cors);
    return source;
}
~~~

**CORS must cover login/logout paths if the SPA calls them cross-origin**, not just business APIs. OPTIONS preflight usually lacks JSESSIONID, so the CORS processor must run before authentication.

Never combine **allowedOrigins("*")** with credentials, and never arbitrarily reflect every Origin. If the mobile API is not meant for browser JavaScript, do not open CORS on /api/mobile/** unnecessarily.

### 7.4. Servlet Browser CSRF Bootstrap Controller

With HttpSessionCsrfTokenRepository and Servlet 6.x's default request handler, browsers can GET a JSON token:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class BrowserCsrfBootstrapController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException(
                "Browser CSRF filter is not active");
        }

        // Deferred token is materialized here.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                token.getHeaderName(), token.getToken()));
    }
}
~~~

With **Spring Security 6**, the request attribute may contain an **XOR-masked** token to mitigate BREACH. JavaScript echoes the exact JSON token in the returned header; the matching handler decodes it. Never pair a masked JSON response with a handler that only expects raw cookie tokens.

### 7.5. Same Business Service, Two HTTP Adapters

The two controllers below are an **integration skeleton**, requiring your project's real OrderService and DTOs:

~~~java
import java.security.Principal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderEndpoints {

    private final OrderApplicationService orders;

    OrderEndpoints(OrderApplicationService orders) {
        this.orders = orders;
    }

    record CreateOrder(String sku, int quantity) {}

    @PostMapping("/api/mobile/orders")
    Object createFromMobile(
            Principal principal,
            @RequestBody CreateOrder input) {
        return orders.placeOrder(principal.getName(), input);
    }

    @PostMapping("/api/web/orders")
    Object createFromBrowser(
            Principal principal,
            @RequestBody CreateOrder input) {
        return orders.placeOrder(principal.getName(), input);
    }
}
~~~

**OrderApplicationService is an application interface/service you must implement**, not a Spring Security class. Sharing logic does not mean merely checking that a principal exists. The service must enforce ownership, inventory, idempotency, rate limits, and business rules; never trust an arbitrary userId in the request body.

### 7.6. Common Filter Chain Ordering Mistakes

| Error | Likely Cause |
| --- | --- |
| Mobile POST with valid Bearer demands CSRF | Mobile request fell into the browser chain or another CSRF rule matched |
| Browser POST missing CSRF still succeeds | Browser path accidentally matched the CSRF-disabled mobile chain |
| Form login stops working | Browser chain only matched /api/web/** while /login sits outside |
| Mobile token accepted via cookie | Unexpected fallback authentication configuration exists |
| OPTIONS receives 401 | CORS runs after authentication or path lacks a CORS policy |
| Browser has token yet POST gets 403 | Session cookie mismatch, raw/XOR handler mismatch, or insufficient permissions |

**Never fix chain misordering by disabling CSRF on both chains.** Fix matchers, ordering, authentication mechanisms, and add regression tests.

## 8. Reactive/WebFlux: Equivalent SecurityWebFilterChain Separation

**WebFlux** apps use **ServerHttpSecurity**, **SecurityWebFilterChain**, **CsrfWebFilter**, **ServerWebExchange**, and **WebSession**—never copy HttpSecurity or HttpServletRequest verbatim from Servlet.

### 8.1. Reactive Mobile Resource Server

Spring Security 6.x WebFlux example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain mobileReactiveSecurity(
        ServerHttpSecurity http) {
    return http
        .securityMatcher(new PathPatternParserServerWebExchangeMatcher(
            "/api/mobile/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(csrf -> csrf.disable())
        .httpBasic(basic -> basic.disable())
        .formLogin(form -> form.disable())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.POST, "/api/mobile/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}
~~~

Here WebSession is not used to store mobile principals. JWT decoder/issuer/audience config and business authorization are still required. Never assume the `/api/mobile` prefix alone is safe if the chain or a custom authenticator still accepts cookies.

### 8.2. Reactive Browser Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Bean
@Order(2)
SecurityWebFilterChain browserReactiveSecurity(
        ServerHttpSecurity http,
        CorsConfigurationSource browserCorsSource) {
    return http
        .cors(cors -> cors.configurationSource(browserCorsSource))
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/web/**").authenticated()
            .anyExchange().permitAll())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build();
}
~~~

Just like Servlet, this browser chain acts as a **catch-all after the mobile chain**, letting default login/logout pass through the chain with CSRF and sessions. **CorsConfigurationSource must come from the reactive package**, and policy must expose credentialed responses only to trusted browser origins.

### 8.3. Reactive CORS Source

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource browserCorsSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://shop.example.com"));
    cors.setAllowedMethods(List.of(
        "GET", "POST", "PUT", "PATCH", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/web/**", cors);
    source.registerCorsConfiguration("/api/csrf", cors);
    source.registerCorsConfiguration("/login", cors);
    source.registerCorsConfiguration("/logout", cors);
    return source;
}
~~~

Do not mistakenly import Servlet's **org.springframework.web.cors.UrlBasedCorsConfigurationSource**. Avoid stacking two overlapping CORS filters, especially behind a gateway or separate CorsWebFilter.

### 8.4. Reactive CSRF Token GET

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class BrowserReactiveCsrfController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "Browser CSRF WebFilter is not configured"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken())));
    }
}
~~~

The token loads inside the **Mono pipeline**; never call `block()` in a reactive controller. With WebFlux 6.x's WebSessionServerCsrfTokenRepository and XOR handler, clients must submit JSON tokens per the active handler contract.

### 8.5. Distinguishing Reactive and Servlet When Organizing Routes

| Task | Servlet | WebFlux |
| --- | --- | --- |
| Separate priority chains | SecurityFilterChain, securityMatcher, @Order | SecurityWebFilterChain, securityMatcher, @Order |
| JWT bearer resource server | HttpSecurity.oauth2ResourceServer | ServerHttpSecurity.oauth2ResourceServer |
| Browser CSRF | CsrfFilter + HttpSession/Cookie repo | CsrfWebFilter + WebSession/Cookie repo |
| Read CSRF token | HttpServletRequest attribute | ServerWebExchange Mono attribute |
| CORS | Servlet CorsConfigurationSource | Reactive CorsConfigurationSource |
| Security testing | MockMvc | WebTestClient |

Never try using Servlet's **CsrfAuthenticationStrategy** or **CsrfLogoutHandler** in WebFlux; Reactive auth and logout have separate implementations. What tests must prove is **which token/session actually remains valid after an auth transition**.

## 9. Shared-URL Endpoints: Possible, Yet Non-Trivial

Some systems want a single POST **/api/orders** for both mobile and browsers. Attaching a CSRF policy to a shared route is more complex:

- If both **Bearer and session cookies** are allowed on the same route, never skip CSRF simply because an Authorization header is present.
- CsrfFilter runs at a fixed position in the filter chain; any matcher based on "which mechanism authenticated the request" must be designed around real filter ordering and implementations, never guessed from header names.
- If CSRF applies to all POSTs, Bearer-only native clients may be forced into unneeded token dances—which usually motivates splitting API boundaries rather than introducing unsafe bypasses.
- If a **gateway/BFF** sits between clients and services, enforce cookie/CSRF policies at the browser-facing boundary; internal services can use service-to-service tokens and dedicated authorization.
- If two client types genuinely share the exact same auth policy, no device-based split is needed. **Split by credential mechanism**, not merely by client name.

**The safest, most verifiable approach for this lesson is two separate routes/chains sharing a service.** Only deviate when real technical constraints demand it and integration tests cover every credential combination.

## 10. Refresh Tokens, Logout, and Security Exceptions

### 10.1. Mobile Refresh Tokens

Native apps using refresh tokens issued by an OAuth/OIDC authorization server call the token endpoint per protocol. Store refresh tokens securely, apply rotation and revocation where supported, and never put tokens in URLs, deep links, or web analytics. The authorization server's token endpoint has its own protocol defenses, not web sessions' GET /api/csrf.

A **Bearer-only resource server** does not need XSRF cookies when mobile refresh runs through a standalone OAuth flow. Yet if your backend implements a custom refresh endpoint reading a browser-auto-sent HttpOnly cookie, that endpoint requires **CSRF evaluation** like any browser cookie action.

### 10.2. Browser Refresh Tokens in Cookies

An SPA may hold short-lived access tokens in memory while keeping an **HttpOnly refresh cookie** for /auth/refresh. Even if business APIs use Bearer headers, **POST refresh** still accepts a browser-managed credential and must undergo exact CSRF, Origin/Fetch Metadata, SameSite, and CORS scrutiny.

Never conclude "since business APIs use Bearer, all /auth endpoints can skip CSRF." Define dedicated policies for cookie-based refresh and logout.

### 10.3. Logout Must Match the Real Mechanism

| Client Type | Logout Typically Involves | What Not to Assume |
| --- | --- | --- |
| Browser session | POST logout with CSRF + clear session/SecurityContext/cookie | No CSRF needed because it is a JSON API |
| Mobile Bearer-only | Delete device tokens, revoke refresh/token or server session if supported | Clearing UI immediately revokes access tokens |
| WebView cookie session | Logout via browser/web security flow | WebView is exempt from CSRF because it sits inside a native app |
| BFF | Log out browser session at BFF and handle server-side tokens | Backend tokens can be handed straight to JS/mobile |

### 10.4. Deep Links, Callbacks, and WebViews

An OAuth callback URI or deep link entering a native app is **external untrusted input**. The app must validate state, redirect targets, and parameters rather than triggering sensitive transactions merely because a deep link looks valid.

Never pass access/refresh tokens via URLs into an untrusted WebView. If the native app opens HTML pages with authentication cookies, those pages still need web CSRF protection, XSS defense, and JavaScript bridge/navigation controls.

## 11. Testing Servlet: Cleanly Separating Mobile Bearer and Browser CSRF

Do not merely test that mobile calls succeed. Prove that mobile routes **accept only Bearer** with zero browser cookie fallback, while browser routes **reject POSTs missing CSRF** even when logged in.

### 11.1. Mobile POST with Mock JWT Needs No CSRF Token

The example below uses **spring-security-test**, assuming /api/mobile/orders exists and returns 2xx for valid inputs:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MobileBearerOnlyTests {

    @Autowired MockMvc mvc;

    @Test
    void mobileBearerWithScopeDoesNotNeedCsrf() throws Exception {
        mvc.perform(post("/api/mobile/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }

    @Test
    void mobileRequestWithoutBearerIsDenied() throws Exception {
        mvc.perform(post("/api/mobile/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

**Limitations:** The **jwt()** helper mocks an already-succeeded Authentication and **does not verify JWT signatures, issuer, audience, JWKS, or expiration**. Test resource servers with real tokens from a test authorization server. Exact 401/403 codes depend on entry points and scopes, yet invalid requests must produce zero side effects.

### 11.2. Browser POST Missing CSRF Remains Blocked

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BrowserCsrfIsolationTests {

    @Autowired MockMvc mvc;

    @Test
    void browserPostWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/web/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanPassFilter() throws Exception {
        mvc.perform(post("/api/web/orders")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**user()** and **csrf()** only mock principal/CSRF in tests, without simulating real browser cookies or login. Keep chain tests distinct from end-to-end cookie-jar and login/logout tests.

### 11.3. Browser JSON Token GET Then POST in the Same Session

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class BrowserSessionTokenTests {

    @Autowired MockMvc mvc;

    @Test
    void getTokenMustMatchCurrentSession() throws Exception {
        MvcResult bootstrap = mvc.perform(get("/api/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        String body = bootstrap.getResponse().getContentAsString();
        String header = JsonPath.read(body, "$.headerName");
        String token = JsonPath.read(body, "$.token");
        MockHttpSession session =
            (MockHttpSession) bootstrap.getRequest().getSession(false);

        if (session == null) {
            throw new AssertionError("Session-backed CSRF expected");
        }

        mvc.perform(post("/api/web/orders")
                .session(session)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/web/orders")
                .session(session)
                .with(user("alice"))
                .header(header, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

With **HttpSessionCsrfTokenRepository**, GET can create a session to store the anonymous token. Assert **unchanged data** on the 403 request. The sample assumes a real POST controller exists and payload is valid.

### 11.4. Mandatory Integration Test: Browser Cookies Must Not Authenticate Mobile

Do not use mock helpers for this test:

1. Perform a real browser login and capture a valid JSESSIONID.
2. POST /api/mobile/orders **with only the JSESSIONID cookie**, no Authorization Bearer.
3. Verify it is rejected and no order is created.
4. POST the mobile route with a valid Bearer JWT and sufficient scope, **without** a CSRF header; verify it is processed.
5. POST the browser route with the cookie but no CSRF header; verify it is rejected.
6. Send the cookie to the mobile route alongside an expired Bearer JWT; the cookie must not make the request succeed.
7. If using custom auth, HTTP Basic, or remember-me, verify none accidentally act as a credential fallback on the mobile route.

The goal is verifying the **Bearer-only** assumption through behavior rather than just reading config.

## 12. WebTestClient: Testing Two SecurityWebFilterChains

### 12.1. Mobile with mockJwt Sends No CSRF

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Test body snippet with WebTestClient and real endpoint.
webTestClient.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_orders.write")))
    .post().uri("/api/mobile/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Import **java.util.Map** and spring-security-test. **mockJwt()** does not validate real tokens; test JWT decoders and authorization server integration separately.

### 12.2. Browser with mockUser Must Supply CSRF

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; requires real browser route.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/web/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/web/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Test helpers do not prove WebSession cookies were stored by browsers or that JSON tokens are issued properly. In Reactive, run integration tests: **GET /api/csrf → preserve WebSession cookie → POST missing/invalid/valid token → real login/logout → fresh token GET**.

A system combining a WebFlux gateway and Servlet services must identify its **browser-facing boundary**. The BFF/gateway handles cookies and CSRF; service-to-service calls can use dedicated JWT/mTLS/authorization without copying browser CSRF policies onto internal calls.

## 13. End-to-End Test Matrix by Client and Credential

| Scenario | Security Outcome to Prove |
| --- | --- |
| Native POST /api/mobile/orders with valid JWT and sufficient scope | Processed, no CSRF token required |
| Native POST without Bearer | Rejected, zero side effects |
| Native POST with expired / bad signature / wrong issuer or audience JWT | Rejected by resource server |
| Native POST with valid JWT yet missing scope | Rejected by authorization |
| Native POST carrying only browser JSESSIONID | **Must not authenticate on the mobile route** |
| Native POST carrying valid cookie and invalid Bearer | Cookie must never bypass Bearer verification |
| Browser POST /api/web/orders with session yet no CSRF | Rejected by CSRF filter, data unchanged |
| Browser POST with valid token yet unauthenticated | Action not authorized |
| Browser POST with valid CSRF yet user lacks permission | Rejected by authorization |
| Browser GET /api/csrf and POST sharing session | JSON token accepted per active handler |
| Browser GET token in session A, POST in session B | Old session token must not be accepted |
| Browser login/logout invalidates old CSRF token | Fresh token fetched on state transition |
| OPTIONS preflight from allowed origin without cookies | CORS handles before authentication |
| CORS request from origin outside allowlist | Not permitted to read credentialed response |
| WebView sending cookies/session | Protected with CSRF just like a browser |
| WebView trying to POST mobile route using cookies only | Must not be recognized as mobile Bearer |
| Native library with cookie jar | Do not blindly treat as browser; check backend-accepted auth mechanisms |
| Mobile refresh token revoked | Authorization/resource server enforces revocation per design |
| Browser refresh token in HttpOnly cookie | Has dedicated CSRF/Origin/CORS policy |
| OAuth callback / deep link | Validate state, PKCE, redirect URI, and input data |
| Multiple browser tabs changing login/logout | Old token not automatically reused |
| Gateway forwarding identity via headers | Downstream trusts headers only from trusted channel, never arbitrary clients |
| XSS on web page / WebView | CSRF does not replace CSP, output encoding, and bridge restrictions |

**Never conclude from status codes alone.** For rejected requests, check audit trails and unchanged data; for sensitive actions, also check object-level authorization (order ownership) and transactions.

### 13.1. Real Browser Testing to Catch Bugs Hidden by MockMvc

Open DevTools in an authorized SPA or WebView test environment:

1. Verify GET /api/csrf uses **credentials: include** if cross-origin, is CORS-allowlisted, and carries Cache-Control: no-store.
2. Verify **OPTIONS preflight** for JSON + custom CSRF headers does not demand JSESSIONID.
3. Verify the API's session Cookie stays HttpOnly; JavaScript does not need to read it for browsers to send it.
4. Verify POST /api/web/orders actively attaches the right-format CSRF header and properly scoped session cookie.
5. Intentionally omit the CSRF header: the server must block it and create no order.
6. Test real native mobile: requests carry only Authorization Bearer; no XSRF cookies or browser CORS responses are needed.
7. When a WebView calls the API, check its actual origin, cookie jar, and HTML page instead of labeling everything "mobile."
8. Verify login/logout, timeouts, multiple tabs, and refresh tokens never open a cookie-auth bypass on the mobile route.

Browsers may report a CORS error even after the server already processed a simple request before blocking the response. **CsrfFilter must operate independently of CORS.**

## 14. Diagnosing Multi-Client Deployment Errors

### “Mobile POST returns 403 MissingCsrfTokenException”

The request likely hit the **browser chain**, route mappings mismatched, or a gateway rewrote URLs so the matcher missed. Check the actual SecurityFilterChain, `@Order`, post-proxy URLs, and csrf rules. **Never disable CSRF across the entire backend** just to silence mobile errors.

### “Browser POST without CSRF still creates an order”

This is a critical pre-release risk. The browser route may have matched the CSRF-disabled mobile chain, or an overly broad **ignoringRequestMatchers** exists. Audit paths, filter chains, and any legacy routes sharing the same side effect. Write regression tests proving data stays unchanged when tokens are missing.

### “Mobile sends a Bearer token yet receives 401”

This is usually an **authentication failure**, not CSRF. Check the JWT decoder, issuer, audience, signature, expiration, authorization server, whether a gateway strips Authorization headers, and whether the app sent an ID token instead of an access token.

### “Mobile is allowed to call the API with JSESSIONID cookie instead of Bearer”

The mobile chain is not truly **Bearer-only**, or the browser chain matched the URL by mistake. Check SecurityContext repositories, remember-me, Basic, formLogin, and custom filters. **If cookies remain valid credentials for unsafe requests**, immediately revisit the decision to omit CSRF on the mobile path.

### “WebView gets 403 CSRF while the same action succeeds over native HTTP”

This may be correct policy: WebView is a browser environment with cookies, whereas Bearer-only native does not auto-send cookies for external websites. Deliver CSRF tokens to the WebView via HTML/JSON and protect it like a web app; never turn off CSRF simply because WebView lives inside an app.

### “Mobile needs Access-Control-Allow-Origin: * to call the API”

Native HTTP clients like URLSession/OkHttp **do not enforce browser CORS**. The error likely comes from a WebView or website calling the API rather than the native network stack. Keep an exact CORS allowlist for browsers and never issue credentialed CORS wildcards.

### “Logged in via system browser, yet the mobile API demands CSRF”

The **authorization server** pages have cookies and OAuth state/PKCE checks. Once the native app obtains an access token and calls the **Bearer-only resource server**, that route needs no web CSRF synchronization. Distinguish both sides of the protocol clearly.

### “Browser business APIs use Bearer, why does /auth/refresh still need CSRF?”

If the **refresh endpoint reads an HttpOnly cookie**, the browser automatically sends that credential. Even when business APIs do not use cookies, refresh still needs CSRF/Origin/CORS evaluation and proper session policies. Split filter chains by endpoint group rather than putting everything in one allowlist.

### “Android/iOS is logged in, yet pages opened in WebView remain anonymous”

Cookie stores of native HTTP libraries, system browsers, and WebViews may **not be shared** depending on OS/configuration. Never copy refresh tokens into a WebView as a shortcut. If SSO across environments is genuinely required, design a dedicated protected token exchange/handshake.

### “External deep link causes mobile to submit sensitive transactions”

That is an **untrusted intent/deep-link input and confused-deputy** issue, not simply web CSRF. Validate source, state, transaction details, and user confirmation before sensitive actions; never let a URI automatically trigger money transfers or password changes.

### “Mobile access token appears in logs”

This is a credential leak incident. Never log Authorization headers, JWTs, refresh tokens, CSRF tokens, or session IDs. Use correlation IDs, error types, and non-sensitive metadata when troubleshooting, and revoke leaked tokens where supported.

## 15. Practice Exercises

**Exercise A — Threat model:** Diagram native mobile, Web SPA, and WebView calling the same backend. For each request, note which credential the server accepts, whether a browser auto-attaches credentials, and whether the server requires a CSRF token.

**Exercise B — Two Servlet chains:** Implement mobile Bearer-only and browser cookie/CSRF chains per section 7. Prove valid mobile Bearer needs no CSRF while cookie-based browser requests missing CSRF are always rejected.

**Exercise C — Misordered chains:** Intentionally alter `@Order` or matchers in a test environment to trigger failures. Fix using explicit scopes rather than disabling CSRF across all routes.

**Exercise D — Testing cookie fallback:** Perform a real browser login and send the JSESSIONID cookie to the mobile route without Authorization. Verify it is rejected and no order is created.

**Exercise E — Native OAuth:** Outline Authorization Code + PKCE, state, redirect URI, Keychain/Keystore, rotation, and revocation; explain why native apps cannot safely hold static client secrets.

**Exercise F — WebView:** Open a cookie-using HTML page inside a WebView and test POSTs with and without CSRF tokens. Contrast with URLSession/OkHttp calling the mobile route with Bearer; check cookie jars and CORS when cross-origin.

**Exercise G — WebFlux:** Build two SecurityWebFilterChains using mockJwt for mobile and WebTestClient mockUser/csrf for browsers. Add real WebSession integration tests.

**Exercise H — Cookie refresh:** Simulate a browser business API using Bearer while refreshing via an HttpOnly cookie. Design a dedicated security policy for refresh/logout, testing CSRF and SameSite.

**Exercise I — BFF/gateway:** Have a gateway receive browser cookies and pass service tokens downstream to the backend. Identify where CSRF applies, where service identity is verified, and how to stop clients from forging identity headers.

## 16. Principles to Remember

1. **CSRF depends on the authentication mechanisms accepted by the server**, not labels like mobile, REST, SPA, or stateless.
2. **Native Bearer-only APIs usually do not need traditional CSRF tokens**, yet must enforce token validation, scopes, issuer/audience, permissions, and on-device credential protection.
3. **Cookie-using browsers and WebViews still need CSRF**, even when sharing a backend with native apps.
4. **Splitting chains by route and credential contract** bounds `csrf.disable()` safely; never skip CSRF based on User-Agent or self-declared headers.
5. **Application/domain services can be shared** while HTTP authentication, token lifecycles, and CORS/CSRF policies remain distinct.
6. **Native OAuth uses Authorization Code + PKCE**, state, system browsers, and secure storage—never hardcoded client secrets.
7. **CORS serves browsers and WebViews**, not authorization for native HTTP clients.
8. **Cookie-based refresh/login/logout** must be evaluated for CSRF independently even if business APIs use Bearer.
9. **WebFlux uses dedicated ServerHttpSecurity/WebSession/Mono APIs**; never copy Servlet classes into Reactive.
10. **Test both success and bypass cases**: browser cookies cannot access mobile routes, browser requests lacking CSRF cause zero side effects, and mobile Bearer requires proper scopes and authz.

**Conclusion:** When one backend serves both native mobile and browsers, do not force a single rigid CSRF policy onto every request. **Identify which credentials the server trusts at each boundary**, keep Bearer-only and stateless guarantees on appropriate native routes, and maintain CSRF, CORS, session, and cookie protections for browsers/WebViews. Placing targeted security tests on each route prevents "fixing mobile" by accidentally weakening the website.

## Official References

- [Spring Security 6.5 — Servlet CSRF and SPAs](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/jwt.html)
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — Reactive/WebFlux CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — Reactive JWT Resource Server](https://docs.spring.io/spring-security/reference/6.5/reactive/oauth2/resource-server/jwt.html)
- [Spring Security 6.5 — WebFlux CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html)
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636.html)
- [MDN — Fetch credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Set-Cookie and SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)


