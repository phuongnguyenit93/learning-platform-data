# Validating Redirect Destinations and Saved Request Data

## Objectives and Scope

A user visits a protected page, gets redirected to the login form, signs in successfully, and expects to return to the original page. This is a common Spring Security experience. However, this flow introduces **two pieces of data easily mistaken as trusted**: the post-authentication redirect target and the **saved request** captured prior to authentication.

An application can verify passwords accurately, prevent CSRF, and protect sessions yet still suffer **open redirect** vulnerabilities if returnUrl parameters, Referer headers, or session-stored URLs control navigation without validation. Even more serious issues arise when URLs contain auth codes, tokens, or personal data, or when they can be manipulated via Host/Forwarded headers at a reverse proxy.

This lesson belongs to the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module's goal is configuring HTTP and browser protection layers in Spring Security — CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, and sessions — across both **Servlet** and **Reactive**, while troubleshooting deployment conflicts.

After this lesson, you can:

1. Explain **ExceptionTranslationFilter, AuthenticationEntryPoint, RequestCache, SavedRequestAwareAuthenticationSuccessHandler**, and **RequestCacheAwareFilter** in Servlet.
2. Distinguish **the saved URL, the redirect response, and the browser's actual post-redirect request**; explain why POST/bodies are not automatically replayed.
3. Identify fields inside a saved request that originate from an **unauthenticated client**.
4. Defend against **open redirects, URL parsing bypasses, Host header poisoning, query-string leakage, and login CSRF**.
5. Design a **redirect target allowlist** with fixed origins, explicit paths, controlled queries, and safe fallbacks.
6. Configure **HttpSessionRequestCache**, request matchers, and login success handlers in Spring Security Servlet.
7. Understand the Reactive/WebFlux equivalents: **ServerRequestCache/WebSessionServerRequestCache** and redirect success handlers.
8. Distinguish post-login saved requests from **OAuth2/OIDC state, authorization request repositories, redirect_uri, and post-logout redirects**.
9. Write MockMvc, WebTestClient, and browser tests covering redirect/session/CSRF/proxy boundaries.
10. Diagnose landing on the wrong page after login, redirects to external websites, lost query params, login loops, 403s, or leaked internal URLs.

## 1. The Practical Problem: Where to Return After Login?

An application has a protected URL:

~~~text
https://accounts.example.com/app/orders
~~~

An unauthenticated user visits this URL. Spring Security can send them to the login page and return them afterward:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant R as Session / RequestCache

    B->>S: GET /app/orders (unauthenticated)
    S->>R: Save request requiring authentication
    S-->>B: 302 Location: /login
    B->>S: GET /login
    S-->>B: HTML form + CSRF token
    B->>S: POST /login + credentials + CSRF token
    S->>S: Authentication succeeds
    S->>R: Read saved request
    S-->>B: 302 Location: /app/orders
    B->>S: GET /app/orders
    S->>S: Verify session and authorization
    S-->>B: Content only if user is authorized
~~~

This is **post-login navigation behavior**, not a new authorization grant. `/app/orders` must still be checked by Spring Security and business authorization after the redirect.

### 1.1. What If an Attacker Controls the Redirect Target?

Suppose the app adds:

~~~http
POST /login HTTP/1.1
Host: accounts.example.com
Content-Type: application/x-www-form-urlencoded

username=learner&password=...&returnTo=https%3A%2F%2Foutside.test%2Fsignin
~~~

If login succeeds and returns:

~~~http
HTTP/1.1 302 Found
Location: https://outside.test/signin
~~~

the user is navigated to an external site right after signing in. This is an **open redirect** whenever the app has no policy allowing that target.

Risks include phishing piggybacking on a trusted domain, confusing users about the authentication step, or enabling chained attacks. **An open redirect does not automatically mean the app's HttpOnly cookie is sent to outside.test**: browsers only send cookies matching Domain/Path/SameSite/Secure. Still, if URLs, Referers, or query params carry sensitive info, redirects can cause data leakage in certain flows.

### 1.2. A Saved Request Is Not "Permission to Return Anywhere"

A **saved request** describes the request the user attempted before being asked to authenticate. It is stored to restore navigation UX, **not to certify that the URL or its parameters are safe**.

Core principle:

> **Data placed into a session after arriving from a client still requires validation at the original trust boundary.** "Sitting inside a session" never turns a client-influenced URL into a trusted URL.

### 1.3. Two Independent Questions

- **Is navigation to this destination allowed?** Verify origin, path, scheme, query, business context, and post-login intent.
- **Is viewing the resource at that destination allowed?** Authorization must still run on the fresh GET request, never relying on the login success handler having redirected there.

A user allowed to log in yet lacking permission to view someone else's order **must receive 403/404 per policy** on `/app/orders/{id}`, even if that URL came from their own session's saved request.

## 2. How Do Saved Requests Work in Spring Security Servlet?

### 2.1. Components to Recognize

| Component | Role | Do NOT confuse with |
| --- | --- | --- |
| **ExceptionTranslationFilter** | Translates authentication-required / access-denied exceptions into the matching entry point flow. | AuthenticationManager or authorization policies. |
| **AuthenticationEntryPoint** | Starts the authentication flow, typically redirecting unauthenticated browser requests to /login. | Login success handler. |
| **RequestCache** | Saves, retrieves, and removes remembered requests per chosen strategy. | HTTP response caching or CDNs. |
| **HttpSessionRequestCache** | A RequestCache implementation storing saved requests in HttpSession. | Session authentication state. |
| **SavedRequest / DefaultSavedRequest** | Describes the original request and the redirect URL built from it. | The request subsequently re-sent by the browser. |
| **SavedRequestAwareAuthenticationSuccessHandler** | After login succeeds, may pick the URL from the saved request for redirection. | A replay engine for old POST/bodies. |
| **SimpleUrlAuthenticationSuccessHandler** | Redirects to a default target, target parameter, or Referer when configured. | An automatic URL validator for any input source. |
| **RequestCacheAwareFilter** | Recognizes returning requests and can wrap requests with cached info per config. | A replay engine for all HTTP methods. |
| **RedirectStrategy** | Executes the HTTP redirect. | URL allowlisting/authorization. |
| **SecurityContextRepository** | Persists Authentication after login. | Saved request storage or CSRF tokens. |

Spring Security wires these automatically via its DSL; never replace one piece and assume the rest automatically obey the new assumptions.

### 2.2. Step-by-Step Servlet Flow

~~~text
1. GET /app/orders
   ├─ No authenticated principal
   └─ Access policy requires login

2. ExceptionTranslationFilter
   ├─ May call RequestCache.saveRequest(...)
   └─ AuthenticationEntryPoint returns redirect /login

3. HttpSessionRequestCache
   └─ Stores DefaultSavedRequest in session

4. POST /login
   ├─ CsrfFilter verifies CSRF token (if enabled)
   ├─ Authentication filter / AuthenticationManager
   └─ Authentication success handler runs on login success

5. SavedRequestAwareAuthenticationSuccessHandler
   ├─ Reads saved request
   ├─ Applies override/default target if configured
   └─ If selecting saved request, sends HTTP redirect to stored URL

6. Browser follows Location
   └─ Sends a new GET to the target with eligible cookies

7. Security filters + resource authorization
   └─ Checks permissions on the new request
~~~

**Exact details vary by version, matchers, filter chains, and authentication mechanisms.** For example, access denied for an already-authenticated user does not route back to login the same way as an anonymous request. APIs typically return **401/403**, not HTML login redirects like browser navigation.

### 2.3. What Does a SavedRequest Typically Contain?

Depending on implementation and version, a saved request can contain:

- Full URL or components: **scheme, host, port, request URI, query string**.
- HTTP method.
- Selected request parameters and related metadata/headers.
- Servlet path / context path info.
- Locale/cookies/headers captured by the implementation.

A **DefaultSavedRequest** is not just an immutable path string. Crucially, its fields are snapshotted **from an unauthenticated client request**, so they can be influenced by query strings, Host, Forwarded headers, routing, and cookie/header policies.

**Never treat a saved request as an object verified for identity, permissions, consent, or business integrity.**

### 2.4. Saved Requests Do Not Replay POST Bodies

Suppose a user submits a checkout form after their session expired:

~~~http
POST /checkout HTTP/1.1
Content-Type: application/json

{"orderId":123,"confirm":true}
~~~

If this triggers login, **do not expect SavedRequestAwareAuthenticationSuccessHandler to re-submit the JSON POST after login**. Standard HTTP redirects guide the browser to a URL, typically via GET following login success. The server does not automatically replay a mutation that could double-charge an order.

Safer approach:

1. Persist a **draft** through a designed workflow without storing credentials or secrets in the saved request.
2. Post-login, redirect via GET to a **review page /checkout/review**.
3. Re-verify **authorization**, pricing/cart state, fresh CSRF token, and the new session.
4. Require the **user to confirm the mutation again** with a fresh POST and valid CSRF token.
5. For payments/orders, use an **idempotency key** or duplicate-submission protection.

Even when a request wrapper restores certain parameters for a matching GET, that **never turns the request cache into a business command queue**.

### 2.5. Browser Fragments Are Not Sent in HTTP Requests

URL:

~~~text
https://accounts.example.com/app/orders#tab=history
~~~

The part after **#** is a fragment managed client-side by the browser and **is not sent in the HTTP request-target** to the server. Server-side RequestCache therefore cannot reliably capture fragments solely from incoming HTTP requests.

If an SPA must preserve route fragments, use frontend-controlled state/navigation with allowlists and anti-tampering/collision handling; never assume fragments live inside DefaultSavedRequest.

## 3. Untrusted Input Can Travel Through Multiple Hops

### 3.1. Trust Boundary of the Source URL

~~~mermaid
flowchart LR
    U["Untrusted request: Host/path/query"] --> C["SavedRequest in HttpSession"]
    C --> H["Authentication success handler"]
    H --> R["Location header"]
    R --> B["Browser navigation"]
    P["Trusted config: origin/path allowlist"] --> V{"Validate destination"}
    C --> V
    V -->|Allowed| H
    V -->|Denied| F["Fixed safe fallback"]
    F --> R
~~~

What matters is not **where the string is stored** right now, but **who could influence that value**. The session prevents another external request from mutating it directly, yet its original source was still an unauthenticated client request.

### 3.2. Classifying Common Sources

| Source of redirect target | Default trust level | Core concern |
| --- | --- | --- |
| **Fixed value from server configuration** | Trusted if config is controlled. | Wrong deployment env origin or stale route. |
| **SavedRequest.getRedirectUrl()** | **Must validate** per policy. | URL built from a pre-auth request. |
| **returnTo / next / redirect_url query param** | **Untrusted**. | Open redirect, query injection, external schemes. |
| **Success handler targetUrlParameter** | **Untrusted** if read straight from request. | May take precedence over saved request per config. |
| **Referer header** | **Untrusted**. | Can be absent, altered, or spoofed by non-browser clients. |
| **Host / X-Forwarded-Host / Forwarded** | Trusted only after proxy/host validation. | Host header poisoning, bogus absolute URLs. |
| **URL tenant slug / workspace ID** | Business input requiring verification. | Cross-tenant navigation or confusing links. |
| **OAuth2 redirect_uri / state** | Separate protocol/registration rules. | Arbitrary return URLs cannot override registered redirect URIs. |
| **Browser fragment or SPA state** | Untrusted for server security decisions. | Client-controlled navigation, XSS/URL parsing. |

### 3.3. Being "Internal" Is Not Enough

A **same-origin** URL can still be inappropriate as a post-login target:

~~~text
/app/orders               → normal user page
/admin/users              → admin page; requires separate authz
/logout                   → should not be an arbitrary redirect target
/login                    → risks a login loop
/oauth2/authorization/... → could launch a new SSO flow
/actuator/...             → not a user UI page
/api/delete?confirm=true  → dangerous action-bearing URL if GET was misused
~~~

Allowlists must check **navigation suitability**, not only hostname matching. Authorization remains an independent barrier; restricting redirects reduces confusion, loops, and attack chains.

## 4. Open Redirect Vectors and Saved-Request Manipulation

### 4.1. Redirecting to an Absolute Cross-Origin URL

~~~text
?returnTo=https://outside.test/phishing
~~~

If the backend puts this string straight into Location, the user leaves the domain right after login.

**Defense:** never pass raw input into Location. Use fixed routes or validate **scheme+host+port+path** against trusted configuration.

### 4.2. URLs Starting with Double Slashes

~~~text
?returnTo=//outside.test/signin
~~~

A string starting with **//** can be a **network-path reference**: browsers interpret the host as outside.test while inheriting the current page's scheme. Checking only "starts with /" **is not enough** to guarantee an internal redirect.

### 4.3. Backslashes, Percent Encoding, and Multi-Layer Decoding

Dangerous examples if validators and redirect libraries parse URLs differently:

~~~text
/\outside.test
/%2f%2foutside.test
/%5coutside.test
/%252f%252foutside.test
/app/%2e%2e/admin
~~~

Do not assume every specific browser/server accepts all payloads above. The point is that **URL parsers, proxies, HTTP firewalls, and browsers can normalize/interpret paths differently**. Hand-rolled substring or `startsWith` validators miss edge cases easily.

Preferred defenses:

- **Fixed route IDs/enums** instead of arbitrary URLs.
- Standard URI parsers paired with **exact allowlists**.
- Only safe paths in verified canonical form.
- Never decode multiple times or validate one representation while redirecting with another.
- Test against the real browsers, proxies, and runtimes used in production.

### 4.4. Host Header Poisoning in Saved Requests

A request with a manipulated Host header reaching a misconfigured layer:

~~~http
GET /app/orders HTTP/1.1
Host: outside.test
~~~

If the server builds an absolute saved URL from the received Host, the cached record can contain:

~~~text
http://outside.test/app/orders
~~~

After login, the success handler may put this URL into Location unless destinations and proxy boundaries are validated.

Another variant: a client spoofs **X-Forwarded-Host** or **Forwarded: host=...**. If the backend trusts forwarded headers not originating from trusted proxies, computed URLs can carry the attacker's domain.

**Never use `request.getServerName()` or unverified request Host values as an allowlist source**. Configure the **public origin from deployment settings** and enforce Host/Forwarded sanitization at the edge.

### 4.5. The targetUrlParameter Setting

Configuring a success handler like this creates risk:

~~~java
SavedRequestAwareAuthenticationSuccessHandler handler =
        new SavedRequestAwareAuthenticationSuccessHandler();
handler.setTargetUrlParameter("returnTo");
~~~

This **is not safe if `request.getParameter("returnTo")` is client-controlled**. Depending on handler logic, `targetUrlParameter` can override the saved request whenever present. Never treat a Spring Security setter as proof that URLs are allowlisted.

### 4.6. Using Referer as the Return URL

In some handlers, developers enable:

~~~java
handler.setUseReferer(true);
~~~

**Referer is not a trusted target source**. Browsers may omit Referer per Referrer-Policy, intermediate redirects alter it, and non-browser HTTP clients can set it arbitrarily. If used for UX, pass it through the **exact same destination allowlist**; for sensitive flows, avoid using Referer for post-login redirects altogether.

### 4.7. URLs/Queries Carrying Sensitive Tokens

A saved URL could contain:

~~~text
/app/activate?token=secret
/callback?code=oauth-code&state=...
/password/reset?token=secret
/app/report?apiKey=secret
~~~

If these URLs flow through login success, browser history, Location, logs, analytics, traces, or referrers may retain secrets. **Do not broadly cache/copy login callbacks, reset links, authorization codes, or credential-bearing queries.**

Keep secrets out of URLs whenever possible; for protocols requiring URL tokens, enforce short lifetimes, purpose binding, anti-replay, Referrer-Policy protection, log scrubbing, and **never copy them into unrelated redirects**.

### 4.8. Internal URLs Do Not Grant Access Rights

Suppose the saved request is **GET /admin/users**. A user logs in cleanly yet lacks the admin role. Spring Security **must still deny the admin page** after the redirect per authorization rules.

Success handlers must never treat the presence of a saved request or successful authentication as a privilege escalation.

## 5. Define Redirect Policy Before Writing Code

No single regular expression replaces defining **which destinations are genuinely permitted**. A sound policy separates **source policy**, **URL validation**, **business constraints**, and **fallback**.

### 5.1. Prefer Route IDs Over Arbitrary URLs

If an app only needs to return to three pages, never accept a raw URL string:

~~~text
postLoginTarget=home
postLoginTarget=orders
postLoginTarget=profile
~~~

The server maps them:

| Known ID | Server-controlled fixed destination |
| --- | --- |
| **home** | /app |
| **orders** | /app/orders |
| **profile** | /app/profile |
| Missing or invalid | /app |

Clients pick strictly from a finite set rather than putting URLs into Location. The post-redirect route still requires **authorization**; ID "orders" does not grant access to everyone's orders.

### 5.2. When URIs Are Needed: Validate Every Component

For absolute URLs:

1. Parse with a **standard URI parser**, never string concatenation or `contains`/`startsWith`.
2. Allow only required schemes, typically **https** in production.
3. Match **exact host against a server-configured allowlist**, never expected host from the request's Host header.
4. Validate **port**, rejecting userinfo, opaque URIs, fragments, and dangerous schemes like `javascript:`, `data:`, `file:`.
5. Allow only **canonical paths intended for navigation**.
6. Strip queries or allowlist specific keys/values with bounded length and parameter counts.
7. Never validate one URI representation and redirect with another after decoding/normalization.
8. Write **a clean URL/path reconstructed by the server** into Location.
9. If any check fails, use a **fixed fallback**.
10. When supporting multiple origins, keep allowlists in **trusted configuration** with clear usage boundaries per destination.

For relative paths, **never accept every string starting with `/`**. Account for `//host` network-path references, backslashes, control characters, encodings, context paths, and URI parser differences.

### 5.3. Trusted Origins from Deployment Configuration

~~~yaml
app:
  public-origin: https://accounts.example.com
  post-login:
    default-path: /app
    allowed-paths:
      - /app
      - /app/orders
      - /app/profile
~~~

This is **illustrative application config YAML**; Spring Security does not read these properties automatically. Bind and validate them explicitly if used.

**Never use `request.getServerName()` to construct a trusted origin allowlist.** Hosts can be influenced by requests or proxies. Keep **separate public-origin configs** for staging and production rather than switching to trust-all hosts for test convenience.

### 5.4. Query Strings Need Their Own Contract

If returning to a search page:

~~~text
/app/orders?status=pending&page=2
~~~

accept only **status** from a fixed enum and **page** as a bounded integer. Drop unknown keys, normalize, and re-encode via a URI builder. Never copy tokens, codes, session IDs, apiKeys, or redirect_uris from old queries.

For complex state, prefer a short-lived **opaque navigation-state ID** bound to the session instead of packing data into URLs. For high-security apps, allowing **paths without queries** is the cleanest rule.

### 5.5. Method and Session Are Policy Criteria

Save only **GET requests to display pages** per policy. Never save POST/PUT/PATCH/DELETE and auto-replay them after login. GET routes must obey HTTP safe-method semantics; fix any GET route that mutates business state.

Saved requests tie to session/cache lifecycles and can vanish when cookies are blocked, sessions expire, session IDs rotate, users log out, Spring Session evicts entries, or tabs overwrite each other. **A missing saved request is normal** and must hit the fallback cleanly.

### 5.6. Same Origin Is Not Always Permitted

~~~text
/app/orders               → suitable UI page
/admin/users              → separate admin privilege; avoid auto-selecting as target
/logout                   → not an arbitrary target
/login                    → risks redirect loop
/oauth2/authorization/x   → launches a new login flow
/actuator/...             → not a navigation target
~~~

A same-hostname target can still be wrong for post-login UX or cause unintended behavior. Evaluate path allowlists and authorization independently.

## 6. Servlet: Two Strategies for RequestCache and Success Handlers

**Strategy A** drops returning to pre-login URLs and always sends users to a fixed route. **Strategy B** keeps saved requests while caching only selected routes and validating URLs before redirecting.

Do not register both configurations as overlapping SecurityFilterChains; pick one strategy for the app.

### 6.1. Option A — Always Redirect to /app

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FixedSuccessServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/login", "/public/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form
                        .loginPage("/login")
                        .defaultSuccessUrl("/app", true)
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .requestCache(cache -> cache.disable())
                .build();
    }
}
~~~

- **defaultSuccessUrl("/app", true)** enforces the fixed target even if a saved request existed.
- **requestCache disable** removes storing pre-login URLs altogether.
- POST /login still requires a CSRF token with CSRF enabled; permitAll only affects authorization.
- When using **loginPage("/login")**, provide GET /login with a valid template/token.
- `/app` after redirect is still checked for permissions by SecurityFilterChain.
- This config does not eliminate open redirects in other custom controllers like `/go?next=...`.

### 6.2. Option B — Save Only GETs to Fixed Routes

~~~java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.savedrequest.HttpSessionRequestCache;
import org.springframework.security.web.savedrequest.RequestCache;

@Configuration
class RestrictedSavedRequestConfiguration {

    private static final Set<String> RETURNABLE_PATHS =
            Set.of("/app", "/app/orders", "/app/profile");

    @Bean
    RequestCache restrictedRequestCache() {
        HttpSessionRequestCache cache = new HttpSessionRequestCache();

        cache.setRequestMatcher(request -> {
            if (!"GET".equals(request.getMethod())) {
                return false;
            }

            String contextPath = request.getContextPath();
            String requestUri = request.getRequestURI();

            if (!requestUri.startsWith(contextPath)) {
                return false;
            }

            String path = requestUri.substring(contextPath.length());

            return RETURNABLE_PATHS.contains(path)
                    && request.getQueryString() == null;
        });

        return cache;
    }
}
~~~

This policy saves only three queryless GET routes. Avoid `/app/**` wildcards, which may include unsuitable targets. HTTP firewall/proxy normalization must agree. For deep links with query/order IDs, add typed/allowlisted policies and dedicated tests.

Saving requests can create an **anonymous HttpSession**. Do not disable session creation if pre-login saved requests are needed without an existing session; instead, manage session costs, TTLs, and edge abuse limits.

### 6.3. Wiring RequestCache into HttpSecurity

~~~java
// Inside SecurityFilterChain using the bean created above:
http.requestCache(cache -> cache.requestCache(restrictedRequestCache));
~~~

If using a custom success handler, pass **the exact same RequestCache instance** to the handler. Narrowing the cache alone does not fully validate the saved URL before writing Location, because host/scheme values can still be skewed by misconfigured proxies.

### 6.4. SavedRequestAwareAuthenticationSuccessHandler

~~~java
import org.springframework.security.web.authentication
        .SavedRequestAwareAuthenticationSuccessHandler;
import org.springframework.security.web.savedrequest.RequestCache;

SavedRequestAwareAuthenticationSuccessHandler handler =
        new SavedRequestAwareAuthenticationSuccessHandler();

handler.setRequestCache(restrictedRequestCache);
handler.setDefaultTargetUrl("/app");
~~~

This handler picks **saved.getRedirectUrl()** when present unless overridden by configuration. **defaultTargetUrl** is only a fallback, not "ignore saved requests."

To always go to the fixed route:

~~~java
handler.setAlwaysUseDefaultTargetUrl(true);
~~~

### 6.5. targetUrlParameter and Referer Can Be Manipulated

~~~java
// DO NOT enable these options without a validation policy.
handler.setTargetUrlParameter("next");
handler.setUseReferer(true);
~~~

A client-supplied **next** query parameter on POST /login can take precedence over saved requests depending on the success handler. Referer can be omitted via Referrer-Policy or spoofed by non-browser HTTP clients. Never treat Spring Security setters as URL sanitizers.

### 6.6. Spring Security 6 and the continue Parameter

Certain Spring Security 6 configurations/versions use a **matching-request parameter** (typically named **continue**) to avoid checking session saved requests on every request.

Distinguish clearly:

- **continue** signals RequestCacheAwareFilter to check a pending saved request; **it is not an allowlisted target URL**.
- **SavedRequest.getRedirectUrl()** is the URL the success handler may select.
- **setMatchingRequestParameterName** is not **setTargetUrlParameter**.
- When customizing redirects/matchers/caches, test save → login → redirect → cleanup against your **exact Spring Security version**. Never append `?continue` manually or mistake it for a security token.

## 7. Servlet: Success Handler Redirecting Only to Verified Saved Requests

The example below keeps return-to UX **strictly for three approved internal paths**. It reads the URL from RequestCache, validates origin and path, and **redirects using a server-controlled literal path**.

### 7.1. VerifiedSavedRequestSuccessHandler

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Set;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import org.springframework.security.core.Authentication;
import org.springframework.security.web.WebAttributes;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.security.web.savedrequest.RequestCache;
import org.springframework.security.web.savedrequest.SavedRequest;

public final class VerifiedSavedRequestSuccessHandler
        implements AuthenticationSuccessHandler {

    private static final String PUBLIC_HOST = "accounts.example.com";
    private static final String DEFAULT_PATH = "/app";
    private static final Set<String> ALLOWED_PATHS =
            Set.of("/app", "/app/orders", "/app/profile");

    private final RequestCache requestCache;

    public VerifiedSavedRequestSuccessHandler(RequestCache requestCache) {
        this.requestCache = requestCache;
    }

    @Override
    public void onAuthenticationSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication)
            throws IOException, ServletException {

        SavedRequest saved = requestCache.getRequest(request, response);

        // Never reuse an old saved request on a subsequent login.
        requestCache.removeRequest(request, response);

        HttpSession session = request.getSession(false);
        if (session != null) {
            session.removeAttribute(
                    WebAttributes.AUTHENTICATION_EXCEPTION);
        }

        String safePath = selectSafePath(saved);

        // Convert POST /login into a GET navigation to the target page.
        response.setStatus(HttpServletResponse.SC_SEE_OTHER);
        response.setHeader("Cache-Control", "no-store");

        // Literal path only; no unverified query or external URL.
        response.setHeader(
                "Location", request.getContextPath() + safePath);
    }

    private String selectSafePath(SavedRequest saved) {
        if (saved == null || saved.getRedirectUrl() == null) {
            return DEFAULT_PATH;
        }

        try {
            URI uri = new URI(saved.getRedirectUrl());

            if (!"https".equalsIgnoreCase(uri.getScheme())) {
                return DEFAULT_PATH;
            }
            if (!PUBLIC_HOST.equalsIgnoreCase(uri.getHost())
                    || uri.getPort() != -1
                    || uri.getRawUserInfo() != null
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null) {
                return DEFAULT_PATH;
            }

            String path = uri.getRawPath();

            return ALLOWED_PATHS.contains(path)
                    ? path
                    : DEFAULT_PATH;

        } catch (URISyntaxException | IllegalArgumentException ex) {
            return DEFAULT_PATH;
        }
    }
}
~~~

This example intentionally permits only **HTTPS accounts.example.com on the default port**, rejecting URLs with queries, fragments, userinfo, or unusual encodings. If staging uses localhost or another port, drive it via **per-environment trusted configuration**, never from the request's Host header.

**Note:** The response emits 303 and an allowlisted literal path rather than copying the saved URI directly into Location. This mitigates open redirects, yet **does not replace authorization** on the post-login route.

### 7.2. Wiring the Handler with the Same RequestCache

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.savedrequest.RequestCache;

@Configuration
class VerifiedReturnToServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            RequestCache restrictedRequestCache)
            throws Exception {

        VerifiedSavedRequestSuccessHandler handler =
                new VerifiedSavedRequestSuccessHandler(
                        restrictedRequestCache);

        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/login", "/public/**")
                            .permitAll()
                        .anyRequest().authenticated())
                .requestCache(cache -> cache
                        .requestCache(restrictedRequestCache))
                .formLogin(form -> form
                        .loginPage("/login")
                        .successHandler(handler)
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

Requires the RequestCache bean from section 6.2 and valid GET /login plus AuthenticationProvider. This is an **alternative** to the fixed target in section 6.1; never declare two overlapping chains in the same app.

### 7.3. 303 Differs from 307/308

**303 See Other** after POST login directs the user agent to a retrieval request, typically **GET**. **302** is formLogin's common redirect; browsers normally convert POST to GET.

**307 Temporary Redirect** and **308 Permanent Redirect** preserve method and body by specification. They are usually **inappropriate** when the post-login target is a dashboard, especially if Location could ever be influenced by untrusted data: a credential-bearing POST body might be re-sent to an unintended target.

### 7.4. Proactively Clearing Saved Requests and Old Auth Errors

The success handler above uses the cached URL solely to choose a **literal path**, so it calls `removeRequest` right after reading it. That avoids stale navigation on future logins without relying on RequestCacheAwareFilter to restore saved parameters.

With the default success handler, RequestCacheAwareFilter can continue inspecting saved requests when the browser hits a matching URL per cache mechanics. **Test cleanup behavior explicitly** rather than mixing parameter restoration with eager deletion unintentionally.

Removing a saved request **does not clear HttpSession**. The session continues managing authentication, CSRF, and business state per their own lifecycles.

### 7.5. Deep Links to /app/orders/123

If the product must return to a specific order:

- Validate the **order ID** strictly as a bounded UUID/integer format.
- Build the URI via a **server-side route builder** from normalized components.
- Never allow arbitrary paths/queries or external URLs just because a route starts with `/app`.
- The subsequent GET route must still check whether the user is authorized to view that order.
- When a user switches accounts or tenants, never infer permissions from a prior session's saved URL.
- If the order no longer exists, return 404/403 per policy or guide the user to a safe page.

If deep linking is unnecessary, do not broaden allowlists merely to save a click.

## 8. Restricting Data Already When Saving the Request

Validating Location in the success handler is essential, yet an overly broad RequestCache can still **persist sensitive URLs or metadata inside HttpSession**.

### 8.1. Requests That Should Normally Never Be Saved

- State-changing POST/PUT/PATCH/DELETE calls.
- **/login, /logout, /csrf**, and technical authentication endpoints.
- OAuth2/OIDC callbacks carrying **code/state**, or token-bearing URLs.
- Password reset, invitation, magic-link, and email verification links carrying secrets.
- API endpoints called via fetch by SPAs expecting JSON 401/403.
- Uploads, sensitive request bodies, transactions, and non-replayable operations.
- WebSocket/SSE/long-polling endpoints or URLs meaningless for browser navigation.
- Arbitrary client-supplied paths lacking a policy.

Prefer **top-level GET navigations to approved routes**. `Accept: text/html` or `Sec-Fetch-*` are helpful hints, never authentication proof against non-browser HTTP clients.

### 8.2. Anonymous Session Cost

Saving a protected GET can create an **anonymous HttpSession**, inflating Spring Session/Redis overhead under automated scanning.

Evaluate:

1. Session TTL and memory/capacity bounds.
2. A tightly scoped RequestMatcher.
3. Dedicated rate limits on protected navigation entry points if needed.
4. Never storing arbitrary numbers of saved requests or request bodies.
5. Monitoring session creation, evictions, and request-cache hits/misses.
6. Never logging raw Cookie, Authorization, or secret queries.
7. Clean fallbacks when sessions expire or vanish.

**RequestCache is not a rate limiter**; traffic abuse needs separate edge/application controls.

### 8.3. Multiple Tabs Can Overwrite Saved Requests

~~~text
Tab A: GET /app/orders     → saved request A
Tab B: GET /app/profile    → saved request B
Tab A: POST /login         → may return to B instead of A
~~~

Depending on cache implementation, a single session holds one primary saved request, so the second tab overwrites the first. This is a **UX/state collision**, not privilege escalation.

If concurrent flows are required:

- Bind a short-lived **navigation intent ID** to the session with a TTL.
- Store only allowlisted route IDs/paths, never arbitrary URLs.
- Never treat an intent ID as resource authorization.
- Provide a fallback when an intent expires or does not belong to the session.
- Test account switching, multi-tab behavior, and repeated login/logout cycles.

### 8.4. Session Fixation and Cache Lifecycle

After login, the session ID may rotate to prevent session fixation. Whether saved requests survive depends on the session strategy and storage mechanism; never assume every implementation preserves cache attributes identically.

Logout normally invalidates the session per policy. A prior session's saved request must never dictate navigation after signing into a different account.

With **Spring Session/Redis**, test multi-instance session consistency and TTLs. A **missing saved request** never means credentials were wrong; the success handler simply falls back safely.

### 8.5. Saved Requests Do Not Replace CSRF or Idempotency

If a user's session expired during POST `/checkout`, saving and replaying the mutation post-login risks duplicate transactions or stale CSRF tokens. Return to **GET /checkout/review**, re-verify data, permissions, and the new token, and let the user confirm with a fresh POST.

After auth changes, Spring Security may clear the old CSRF token; the client must fetch a valid token from the updated repository. **A saved request is not a CSRF token, not proof of transaction consent, and not an authorization grant.**

## 9. Reactive/WebFlux: ServerRequestCache and Post-Auth Redirects

In **WebFlux**, Spring Security uses **SecurityWebFilterChain**, **ServerHttpSecurity**, **ServerRequestCache**, **WebSession**, and **ServerAuthenticationSuccessHandler**. The trust boundary stays identical: saved destinations may originate from unauthenticated client requests.

### 9.1. Comparing Servlet and Reactive

| Servlet | Reactive/WebFlux | Role |
| --- | --- | --- |
| HttpSecurity / SecurityFilterChain | ServerHttpSecurity / SecurityWebFilterChain | Configures HTTP security. |
| HttpSessionRequestCache | WebSessionServerRequestCache | Stores request/URI per session. |
| RequestCache | ServerRequestCache | Manages saved requests. |
| AuthenticationSuccessHandler | ServerAuthenticationSuccessHandler | Produces post-login success response. |
| SavedRequestAwareAuthenticationSuccessHandler | RedirectServerAuthenticationSuccessHandler with matching ServerRequestCache | Redirects to saved URI or fallback. |
| HttpSession | WebSession | Stack-specific session state. |
| RedirectStrategy | ServerRedirectStrategy | Executes HTTP redirects. |
| CsrfFilter | CsrfWebFilter | Protects unsafe requests. |

Never bring HttpServletRequest, HttpSession, or OncePerRequestFilter into WebFlux. Never call `block()` or manual `subscribe()` inside a reactive authentication success handler.

### 9.2. WebFlux Configuration Without Saved Requests

~~~java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.ServerAuthenticationSuccessHandler;

@Configuration
@EnableWebFluxSecurity
class FixedRedirectReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        ServerAuthenticationSuccessHandler fixedSuccess =
                (webFilterExchange, authentication) -> {
                    var response =
                            webFilterExchange.getExchange().getResponse();

                    response.setStatusCode(HttpStatus.SEE_OTHER);
                    response.getHeaders().setLocation(URI.create("/app"));
                    return response.setComplete();
                };

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/login", "/public/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(form -> form
                        .authenticationSuccessHandler(fixedSuccess))
                .csrf(Customizer.withDefaults())
                .requestCache(cache -> cache.disable())
                .build();
    }
}
~~~

This example sets the **literal URI `/app`** in the success response with saved requests disabled. After redirect, authentication and authorization still apply to `/app`. Ensure a matching authentication manager/login page exists, and verify DSL syntax against your Spring Security version.

### 9.3. When Saving URIs in WebSession Is Needed

Spring Security Reactive provides **WebSessionServerRequestCache**, paired with **RedirectServerAuthenticationSuccessHandler**:

~~~java
import org.springframework.security.web.server.authentication
        .RedirectServerAuthenticationSuccessHandler;
import org.springframework.security.web.server.savedrequest
        .WebSessionServerRequestCache;

WebSessionServerRequestCache savedCache =
        new WebSessionServerRequestCache();

RedirectServerAuthenticationSuccessHandler success =
        new RedirectServerAuthenticationSuccessHandler();

success.setRequestCache(savedCache);

// Illustrative wiring using the same instance:
// http.requestCache(cache -> cache.requestCache(savedCache));
// http.formLogin(form -> form.authenticationSuccessHandler(success));
~~~

**This is not a complete safe allowlist example.** If RedirectServerAuthenticationSuccessHandler selects a URI from ServerRequestCache, policy must validate scheme, host, port, path, query, and fallback before placing it into Location.

A custom ServerAuthenticationSuccessHandler can call **ServerRequestCache.getRedirectUri(exchange)**, process `Mono<URI>`, and redirect to a **fresh allowlisted URI** via ServerRedirectStrategy. Manage cache cleanup/lifecycle per framework version and never let raw client URLs pass straight to Location.

### 9.4. Reactive Validation Pseudocode

~~~text
onAuthenticationSuccess(exchange):
    savedUriMono = requestCache.getRedirectUri(exchange)

    return savedUriMono
        → if present: validateUri(savedUri, publicOrigin, allowedPaths)
        → if invalid or missing: URI /app
        → use only server-reconstructed URI/path
        → manage cached request cleanup per repository mechanism
        → redirectStrategy.sendRedirect(exchange, safeUri)
        → complete Mono<Void>
~~~

This is a **flow description**, not compilable Java. Never call `subscribe()` inside the handler to fire a detached redirect outside the reactive pipeline; compose publishers properly and handle errors/cancellations per framework API.

### 9.5. Reactive Saved Requests and WebSession Lifecycle

- WebSession can expire, rotate, or be invalidated upon logout.
- One tab can overwrite another tab's navigation state.
- Cached requests are not pre-authenticated or pre-authorized.
- Never replay pre-login POST/bodies automatically.
- Apply query/path allowlists even when the saved URI lives inside WebSession.
- Spring Session Reactive or multi-instance clusters require shared session storage.
- If proxies skew scheme/host, fix trusted forwarding and public-origin config instead of opening wildcard hosts.

## 10. SPAs, REST APIs, and Browser Navigation Are Not the Same

An SPA normally calls POST /login via fetch. When the backend returns 302 to `/app`, **fetch follows the redirect at the network layer**, yet **does not navigate the browser document** like a form submission.

### 10.1. The 302 → Final 200 Trap

~~~text
fetch POST /login
    → 302 Location: /app
    → fetch follows redirect automatically
    → GET /app returns 200 HTML
    → SPA sees response.ok = true
    → Router is still stuck on /login
~~~

If redirected cross-origin, CORS may block JavaScript from reading the response even though authentication succeeded. Never conclude from a fetch error that no session was created; verify the principal at a dedicated endpoint.

### 10.2. Controllable SPA Contract

| Endpoint | Illustrative contract | Role |
| --- | --- | --- |
| GET /csrf | JSON token, no-store. | Fetches token for current session. |
| POST /login | 204/JSON on success, 401 on bad credentials. | Updates authentication without arbitrary redirects. |
| GET /api/me | Authenticated principal. | Confirms post-login identity/tenant. |
| GET /api/navigation | Allowlisted route ID, if needed. | Suggests navigation without granting permissions. |
| POST /logout | 204 or defined contract. | Session/token cleanup; frontend navigates itself. |

After login, the frontend should verify **GET /api/me**, fetch a fresh CSRF token if the pre-login one was cleared, and navigate to a known **route ID**. Never assign an unvalidated `nextUrl` string from a response straight to `window.location`.

### 10.3. Frontend Enforcing Route IDs

~~~javascript
const routeMap = Object.freeze({
  home: "/app",
  orders: "/app/orders",
  profile: "/app/profile"
});

function safeRoute(id) {
  return typeof id === "string"
      && Object.prototype.hasOwnProperty.call(routeMap, id)
    ? routeMap[id]
    : routeMap.home;
}

async function afterLogin(loginResponse) {
  if (!loginResponse.ok) {
    throw new Error("Login not confirmed");
  }

  const meResponse = await fetch("/api/me", {
    credentials: "include",
    cache: "no-store"
  });
  if (!meResponse.ok) {
    throw new Error("Unable to verify login session");
  }

  updatePrincipalState(await meResponse.json());
  await fetchNewCsrfToken();

  // targetId is generated/validated per application contract.
  navigateTo(safeRoute(getTargetId()));
}
~~~

**updatePrincipalState, fetchNewCsrfToken, getTargetId, and navigateTo** are application-implemented functions. When returning to `/app/orders/123`, validate the order ID format and rely on the **post-login GET route** for real authorization.

### 10.4. Opening a Deep Link Then Logging In on an SPA

~~~text
GET /app/orders/123
  → SPA detects login is needed
  → Saves validated route intent per tab temporarily
  → POST /login + valid CSRF token
  → GET /api/me verifies principal
  → GET /csrf fetches fresh token
  → Checks route intent is still valid and same-origin
  → SPA router navigates to /app/orders/123
  → Backend checks whether user may view order 123
~~~

Intent stored in sessionStorage is client data, **not an authorization grant**. It can grow stale after account switches, be tampered with by same-origin scripts, or disappear when closing tabs; provide clean fallbacks and never trust client state.

### 10.5. redirect: manual Is Not a CORS Workaround

On cross-origin fetches, `redirect: manual` yields an **opaqueredirect** that hides Location from JavaScript. Never "fix" that by reflecting Origin or weakening credential protections.

For SPAs, **204 or a controlled JSON route ID** is usually clearest. For traditional HTML form login, 302/303 redirects remain appropriate once targets are validated.

## 11. Proxies, Firewalls, CORS, CSP, and HSTS Around Redirects

### 11.1. Reverse Proxies Can Skew Scheme/Host

~~~text
Browser -- HTTPS accounts.example.com --> Gateway
Gateway -- internal HTTP --> Spring
~~~

If the backend only sees `http://internal:8080`, saved URLs can capture the wrong origin/scheme. If the backend trusts **Forwarded/X-Forwarded-Host** from clients outside a trusted proxy chain, attackers can forge Host and skew redirect URIs.

Both are required:

1. **Trusted proxy configuration**: gateway strips/overwrites client forwarded headers; network boundaries block direct backend bypasses.
2. **Configured public-origin allowlist**: validate saved URIs against fixed host/scheme/port rather than reading expected hosts from requests.
3. **Consistent URL normalization** across gateways, servlet containers, WebFlux, and firewalls.
4. **Testing through the real proxy**, not just localhost.
5. **Safe fallback redirect** whenever saved URLs contain internal hosts or fail validation.

### 11.2. CORS Does Not Stop Top-Level Redirects

A backend with a strict CORS allowlist can still emit:

~~~http
Location: https://outside.test/phishing
~~~

Top-level browser navigation follows different rules from fetch response reading. **Never use CORS as a Location validator**. Conversely, an SPA fetch may report a CORS error if redirected to a foreign host even after authentication already succeeded.

### 11.3. CSP Reduces Surface Area Without Replacing Validators

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; form-action 'self'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'
~~~

**form-action** restricts form destinations on that HTML document; **connect-src** restricts fetch/XHR; **frame-ancestors** mitigates clickjacking. They **are not server-side URL allowlists**, nor should they be treated as guarantees blocking every post-login redirect.

Place policies **on the HTML document** needing protection, not only on a cross-origin JSON API.

### 11.4. HSTS, Cookie Flags, and Referrer-Policy

~~~http
Strict-Transport-Security: max-age=31536000
Referrer-Policy: strict-origin-when-cross-origin
Set-Cookie: __Host-APPSESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **HSTS** tells policy-aware browsers to use HTTPS, not validate Location.
- **Secure/HttpOnly/SameSite** protect cookies in different ways without stopping navigation to outside.test.
- **Referrer-Policy** limits Referer leakage across navigations; for pages with URL secrets, consider `no-referrer` and never copy tokens into redirects.
- **Cache-Control: no-store** on sensitive login/CSRF responses prevents unwanted caching without replacing origin validation.

Never enable HSTS `includeSubDomains` before confirming HTTPS across every subdomain. Cookies for `accounts.example.com` **are not automatically sent to outside.test**, yet open redirects still enable phishing or secret leakage via URLs/queries/referrers.

### 11.5. HTTP Firewalls and URL Canonicalization

If a gateway reads `/app/orders` while a Servlet/URI parser reads an encoded request as `//outside.test` or `/admin`, validators can be bypassed. Align normalization of encoded separators, backslashes, path traversals, context paths, and HTTP methods.

**Never blindly relax StrictHttpFirewall** just to make one saved URL work. Fix route policies and proxy parsing properly, and test that dangerous requests get rejected pre-authentication.

## 12. OAuth2/OIDC and Logout Redirects Are Different Categories

### 12.1. Saved Requests Differ from OAuth2 State

~~~text
User GET /app/orders
  → RequestCache may save destination for after login

OAuth2/OIDC login initiated
  → AuthorizationRequestRepository saves authorization request/state
  → Provider authenticates user
  → Callback verifies code/state/PKCE/nonce per protocol

Authentication succeeds
  → Success redirect may return to saved request if valid
~~~

**RequestCache** restores UX to the original resource; **OAuth2 state** binds callbacks to authorization requests. They never replace each other. Nor can a session URL substitute for PKCE/nonce/issuer/audience validation.

### 12.2. OAuth2 redirect_uri Must Be Controlled Separately

**redirect_uri** is the callback registered per client registration/provider policy. Never take `returnTo`/`next`/`SavedRequest.getRedirectUrl` from a user and pass it as OAuth2 `redirect_uri` to receive authorization codes.

Callbacks carrying **code and state** in queries must never be cached as post-login UX saved requests or reflected to external URLs.

### 12.3. FormLogin Handlers Do Not Cover All SSO Success Handlers

Applications may use formLogin, oauth2Login, SAML, remember-me, or MFA completion; each flow has its own success handler/callback. Hardening only `formLogin.successHandler` **does not prove OAuth2/OIDC/SSO redirects are safe**.

Build a **shared safe-destination selector** backed by allowlist/fallback configuration and integrate it across every auth flow, while each protocol still enforces its own state/PKCE/nonce/signature/correlation checks.

### 12.4. Logout Redirects Are a Separate Contract

Local logout may redirect to a signed-out page or initiate OIDC RP-Initiated Logout via the IdP. **post_logout_redirect_uri** per provider registration must never come freely from:

~~~text
/logout?returnTo=https://outside.test
~~~

Never let `returnTo` drive an un-allowlisted IdP post-logout redirect. Local app sessions can terminate while IdP SSO sessions remain active; make that scope explicit.

### 12.5. Login CSRF and Open Redirects Can Combine

Cookie/session-based POST /login still needs CSRF protection; OAuth2 callbacks still need state/PKCE/nonce; success redirects need origin/path validation; resource APIs need authorization. **Each layer addresses a distinct risk** and cannot be replaced by a saved request.

## 13. MockMvc Testing: Saving Requests, Validating Targets, and Checking Authorization

Meaningful tests must carry **the same HttpSession across the saved request and POST login**. Simply calling POST /login with `with(csrf())` without a prior protected GET never proves saved requests work safely.

### 13.1. Expected Behavior Matrix

| Scenario | Expectation | What must be proven |
| --- | --- | --- |
| GET /app/orders pre-login on HTTPS public host. | Post-login redirects to /app/orders. | Valid route saved and chosen. |
| GET /app/profile pre-login. | Post-login redirects to /app/profile. | Cache/handler consistency. |
| No saved request. | Redirects to /app. | Fallback works. |
| Host = outside.test. | Blocked at edge or falls back to /app. | No redirect outside allowlist. |
| HTTP scheme when policy mandates HTTPS. | Falls back to /app. | No downgrade. |
| GET /app/orders?token=secret. | Falls back to /app. | Matcher excludes queries. |
| GET /admin/users. | Falls back to /app. | Route excluded from navigation allowlist. |
| Business POST pre-login. | POST is not replayed. | No auto-replay of mutations/bodies. |
| Login with `next=//outside.test`. | Does not affect Location. | targetUrlParameter untrusted. |
| `Referer: https://outside.test`. | Does not affect Location. | Header untrusted. |
| Browser logs out then logs in again. | Does not use prior session's intent. | Cache cleanup works. |
| Tabs A/B save two routes. | Never redirects outside allowlist. | Multi-tab collision cannot bypass rules. |
| Route saved yet user lacks permission. | Post-redirect GET is still denied. | Authorization stays separate from navigation. |
| Proxy/Host creates internal URL. | Falls back or fixed via trusted forwarding. | Internal hosts never appear in Location. |

### 13.2. Testing with the Same Anonymous Session

Example assuming **VerifiedReturnToServletSecurityConfig** and **RestrictedSavedRequestConfiguration** from sections 6–7, test user **learner/test-secret**, `/app/**` requiring Authentication, and the success handler returning **303**:

~~~java
import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SavedRedirectMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void approvedSavedRequestRedirectsAfterLogin()
            throws Exception {

        MvcResult first = mvc.perform(get(URI.create(
                "https://accounts.example.com/app/orders")))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session = (MockHttpSession)
                first.getRequest().getSession(false);

        mvc.perform(post("/login")
                .session(session)
                .with(csrf())
                .param("username", "learner")
                .param("password", "test-secret"))
            .andExpect(status().isSeeOther())
            .andExpect(header().string(
                    "Location", "/app/orders"));
    }

    @Test
    void loginWithoutSavedRequestFallsBack()
            throws Exception {

        mvc.perform(post("/login")
                .with(csrf())
                .param("username", "learner")
                .param("password", "test-secret"))
            .andExpect(status().isSeeOther())
            .andExpect(header().string("Location", "/app"));
    }
}
~~~

**Prerequisites:** The test project must supply matching AuthenticationProvider/fixtures. The first request must create a saved request in HttpSession; if config suppresses sessions, update assertions/harness rather than treating null as cache success. **with(csrf())** passes the CSRF layer without simulating full browser cookie lifecycles or post-login CSRF token rotation.

### 13.3. Foreign Hosts Rejected or Fallback

In a test environment where the app receives a different Host:

~~~java
MvcResult first = mvc.perform(get(URI.create(
        "https://outside.test/app/orders")))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session = (MockHttpSession)
        first.getRequest().getSession(false);

mvc.perform(post("/login")
        .session(session)
        .with(csrf())
        .param("username", "learner")
        .param("password", "test-secret"))
    .andExpect(status().isSeeOther())
    .andExpect(header().string("Location", "/app"));
~~~

This tests the **custom handler fallback**. In production, **edge Host validation** should reject `outside.test` before RequestCache even writes an entry; edge integration tests should expect **early rejection** rather than reaching form login.

### 13.4. Testing Query Stripping

Section 6.2's RequestMatcher requires `getQueryString() == null`:

~~~java
MvcResult first = mvc.perform(get(URI.create(
        "https://accounts.example.com/app/orders?token=secret")))
    .andExpect(status().is3xxRedirection())
    .andReturn();

// Continue with POST /login using a valid anonymous session from the test harness.
// Expected Location: /app, never containing token=secret.
~~~

If the request is uncached and creates no session, supply an anonymous session/CSRF token matching the app's login flow. **Do not confuse a null session with handler failure**: that is an intended fallback case.

### 13.5. POST Must Not Replay

~~~java
mvc.perform(post("/app/orders")
        .contentType("application/json")
        .content("{\"confirm\":true}"))
    .andExpect(status().isForbidden());
~~~

With CSRF active and no token, **CsrfFilter rejects before RequestCache**; this alone does not prove RequestMatcher avoids saving POSTs. Add a RequestMatcher unit test or an integration test with a valid CSRF token on POST confirming saved state triggers no auto-replay.

For transactions like checkout, redirect post-login strictly to **GET /checkout/review** and require a **fresh confirming POST with a current CSRF token** and idempotency protection.

### 13.6. Successful Redirects Do Not Grant Authorization

After redirecting to `/app/orders/{id}`, send a **new GET with the authenticated session** and assert AuthorizationFilter/controllers still check permissions. If the user cannot access order 123, the response must be 403/404 per policy even though the saved URL passed navigation validation.

Test expired sessions, logouts, account switches, and multi-tab cases to catch stale cache bugs. Never log real session IDs or CSRF tokens.

## 14. WebTestClient and Browser Testing Through Proxies

### 14.1. WebFlux Fixed Success Test

Assuming the WebFlux app uses **fixed success URI /app** from section 9.2 with a valid fixture user:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

// Requires WebTestClient bound to the application.
webTestClient
    .mutateWith(csrf())
    .post().uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
            "username", "learner")
            .with("password", "test-secret"))
    .exchange()
    .expectStatus().isSeeOther()
    .expectHeader().valueEquals("Location", "/app");
~~~

This snippet assumes the login success handler returns **303**, not default redirects; it does not prove WebSession caching, cookies, or proxy rules.

### 14.2. Testing Real WebFlux Saved Requests

~~~text
GET /app/orders unauthenticated
  → WebSessionServerRequestCache saves request/URI

POST /login with valid CSRF + credentials in same WebSession
  → Authentication succeeds
  → Custom saved-URI validator picks /app/orders

GET /app/orders with authenticated cookie
  → Authorization enforces real permissions
~~~

Also test external-host saved URIs, secret-bearing queries, stale tokens, WebSession expiration, multiple tabs, and reverse proxies. Per-request **`mockUser()`** does not replace end-to-end tests with real form login and cookie jars.

### 14.3. Browser DevTools: Inspecting the Redirect Chain

In **Network → Preserve log**:

1. Open a protected GET route in a clean test browser profile.
2. Verify redirect to login and session cookie issuance per policy.
3. Submit POST /login with a valid CSRF token.
4. Inspect status **302/303** and exact **Location**.
5. Confirm the browser follows the redirect with a **new GET**, never replaying the credential POST.
6. Confirm the final GET route still enforces authz.
7. Test `returnTo`, `Referer`, and spoofed `Host` in authorized environments.
8. Confirm no tokens, codes, or PII appear in Location or Referer.
9. Test multiple tabs to observe saved-request collisions.
10. Test session expiry, logout, and re-login to verify fallbacks/cleanup.

For SPAs, inspect fetch responses and router state separately; network-level redirects **do not navigate the document**. Blocked cookies from SameSite/Secure/Path/Domain issues can cause login loops even when URL allowlists are right.

### 14.4. OPTIONS Is Not Saved Navigation

~~~bash
curl -i -X OPTIONS "https://api.example.com/login" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

CORS preflights usually carry no session cookies and must never be saved for post-login redirection. curl does not enforce browser SOP/CORS/SameSite/CSP and can spoof Host/Origin/Forwarded headers, so use real browser tests for navigation journeys.

### 14.5. Testing Host/Forwarded Through the Edge

In an authorized staging environment:

- Hosts outside the public host allowlist are blocked at the gateway.
- Client-supplied `Forwarded`/`X-Forwarded-Host` headers never alter Location.
- The backend builds accurate HTTPS public schemes or falls back cleanly.
- Context-path/prefix rewriting never produces double-slash/network-path URLs.
- HSTS/CSP/Referrer-Policy stay intact through the proxy.
- Unusually encoded URLs are rejected by the HTTP firewall.
- No open redirects exist on login, logout, `/go?next`, or SSO callbacks.

If the edge blocks malicious requests before Spring, **that is strong defense**. Never weaken gateways in production just to "let tests hit the handler."

## 15. Troubleshooting Saved Requests and Post-Login Redirects

| Symptom | Layer to inspect | Fix |
| --- | --- | --- |
| Always lands on /app after login. | RequestCache disabled, matcher skipped saving, or session lost. | Check policy and fallback. |
| Location points to outside.test. | Unvalidated next/Referer/Host/Forwarded or saved URI. | Enforce origin/path allowlists and trusted proxies. |
| Location starts with //host. | Validated only with `startsWith("/")`. | Use literal routes and proper URI parsing. |
| Saved URL uses HTTP or internal host. | Wrong forwarded headers or proxy scheme. | Configure trusted forwarding and public origin. |
| Query in Location contains code/token. | Sensitive queries cached or raw URLs copied. | Exclude sensitive paths/queries; scrub logs. |
| /login redirect loop. | Auth path cached, session cookie blocked, or wrong chain. | Exclude login from cache; inspect cookies/sessions. |
| Old POST not replayed. | RequestCache only supports navigation. | Use GET review + fresh confirming POST. |
| Redirected to admin page then got 403. | Principal lacks permissions. | Keep authorization strict; never weaken roles. |
| 307 redirect sends POST to dashboard. | Wrong redirect status semantics. | Use 303/302 for POST/Redirect/GET. |
| Saved GET URL not remembered. | RequestMatcher expects different path or queryless URL. | Check method/path/query matcher rules. |
| Saved request vanishes after login. | Session lifecycle/fixation/TTL. | Use clean fallback and test session strategy. |
| Redirects to another tab's page. | Multi-tab saved-request collision. | Use flow-scoped intents or fallbacks. |
| Pre-login GET /csrf returns 401. | Authorization blocks CSRF endpoint. | Allow anonymous token access per policy. |
| POST /login returns 403. | Missing/wrong CSRF token. | Verify token/session; never disable CSRF. |
| Login POST 302s, yet SPA stays on route. | Fetch does not trigger top-level navigation. | Use 204/JSON route IDs. |
| SPA reports CORS error after redirect. | Actual response or redirect host lacks CORS. | Inspect Network tab and align API contract. |
| OAuth2 login lands on wrong page. | OAuth2 success handler differs from formLogin. | Apply shared URL policy across flows. |
| OAuth2 callback loses state. | Confused RequestCache with authorization request store. | Verify state/PKCE/nonce separately. |
| App logs out yet IdP keeps session. | Local logout differs from IdP logout. | Implement OIDC logout per provider policy. |
| Saving requests spawns excessive sessions. | Overbroad cache matcher or bot traffic. | Tighten routes, TTLs, and rate limits. |
| Proxy and Spring parse paths differently. | Normalization/HTTP firewall mismatch. | Align canonicalization and test encodings. |
| Valid saved request gives 404 post-login. | Resource deleted or route changed. | Handle 404/fallback UX without bypassing authz. |
| Old user's saved URL used on new account. | Stale session/intents after switching. | Clean up state; verify principal and resource. |

### 15.1. Investigation Order

1. Record the pre-login request's **method, path, query, and origin**.
2. Check whether RequestCache wrote into **the right session**.
3. Verify CSRF token and cookie accompanied POST /login.
4. Identify which handler ran: formLogin, OAuth2, SSO, or custom.
5. Trace the **destination source**: default, saved request, `next` param, or Referer.
6. Validate against a Host-independent public-origin/path allowlist.
7. Inspect status, Location, and the **HTTP method of the browser's next request**.
8. Ensure cached requests are consumed/cleared properly.
9. Send the final GET with the authenticated session to verify authorization.
10. For SPAs, separate fetch redirects from client router transitions.
11. For SSO, check callbacks/state and post-logout redirect registrations independently.
12. For proxies, inspect CORS/CSP/HSTS/firewalls and fix the exact layer without disabling CSRF.

## 16. Case Studies: Classifying Trusted Redirects and Saved Requests

### Scenario A — Sent to an External Site Right After Login

A user opens the login form with `next=https://outside.test/signin`. After valid password entry, the backend returns 302 Location pointing to that URL. What is the issue?

**Answer:** **Open redirect** risk because a client-supplied URL controls Location. Use a fixed safe route or route ID/path allowlist; never return raw `next`. While this does not automatically send the app's HttpOnly cookies to `outside.test`, it enables phishing and chained attacks.

### Scenario B — URL Starting with a Slash

A developer only checks `next.startsWith("/")`. An attacker submits `//outside.test/login`. Is that guaranteed to be an internal path?

**Answer:** Not guaranteed; **`//outside.test`** can be parsed by browsers as a network-path reference to a different hostname. Never rely solely on `startsWith("/")`. Prefer exact-route allowlists or strict URI parsing and normalization per policy.

### Scenario C — Tricked by Host Prefix

A validator permits any host matching `startsWith("accounts.example.com")`. The URL `https://accounts.example.com.outside.test/phish` slips through. Why?

**Answer:** Incorrect hostname prefix matching. Parse the URI and match the **exact host** plus scheme/port, never string prefixes against trusted hostnames.

### Scenario D — HTTP 307 After POST Login

POST /login succeeds and the server returns `307 Location: https://outside.test/continue` due to misconfiguration. Why is this worse than 303?

**Answer:** By HTTP semantics, 307 preserves **method and body** when following redirects. Credential-bearing POST bodies can be forwarded to the external target by compliant clients. For login POST → GET pages, use 303 (or 302 per contract) and always validate the destination.

### Scenario E — Is a Saved Request Trusted Because It Lives in HttpSession?

An attacker crafts an initial GET URL, Spring saves it in HttpSession, and the post-login handler redirects straight to the saved URI. A developer argues the session makes the URL trustworthy. Correct?

**Answer:** No. The session is only storage; **it does not change the data's origin**. The URL may reflect client-influenced Host/path/query values and must be validated before Location.

### Scenario F — Host Header Poisoning

A gateway forwards client Host headers unchecked to the backend. SavedRequest captures `https://outside.test/app/orders`. How to defend?

**Answer:** Validate Host at the edge, sanitize `Forwarded`/`X-Forwarded-Host` at the trusted proxy chain, and validate saved URIs against public-origin config. Never build allowlists from `request.getServerName`.

### Scenario G — Reverse Proxy Converts HTTPS to Internal HTTP

Browsers visit HTTPS `accounts.example.com`, while Spring sees `http://internal:8080`. The production validator rejects saved URIs so users always land on `/app`. Should all HTTP hosts be allowed?

**Answer:** No. Fix **trusted forwarded scheme/host configuration** and public-origin mapping. Falling back to `/app` when a saved URI fails checks is sound defense; never open arbitrary hosts to work around proxy misconfigurations.

### Scenario H — next Parameter Takes Precedence Over Saved Request

A Spring handler uses a narrow RequestCache, yet a developer enables `setTargetUrlParameter("next")` without validation. Attackers send external `next` URLs. Can the RequestCache matcher stop it?

**Answer:** No. `targetUrlParameter` introduces a separate source that handlers may prioritize. Remove arbitrary parameters or route all sources through a shared route ID/validator.

### Scenario I — Using Referer to Return to Previous Page

A handler uses Referer as the success URL. Referer is missing or spoofed by an HTTP client. Can Referer serve as proof of origin?

**Answer:** No. Referer may be stripped by policies or omitted, and non-browser clients can spoof it. If used for UX, validate it strictly; better yet, use controlled saved navigation intents.

### Scenario J — Query Carries Reset Token

A user opens `/password/reset?token=secret`, gets sent to login, and RequestCache saves the full query and redirects there post-login. What is the risk?

**Answer:** The token can be persisted or leaked into Location, browser history, logs, analytics, and referrers. Exclude secret-bearing paths/queries from RequestCache; recovery tokens have dedicated lifetimes and flows.

### Scenario K — Not Replaying POST /checkout

A user POSTs `/checkout` with an expired session, logs in, and lands on `GET /checkout/review` without executing the payment. Is RequestCache broken?

**Answer:** No. That is the safe pattern: saved requests are not transaction replay engines. The user reviews details and submits a **fresh POST** with a valid CSRF token, permissions, and idempotency.

### Scenario L — Pre-Login GET Has Side Effects

A system executes payments via `GET /api/pay?confirm=true`. SavedRequestAware handler redirects to that GET post-login. Where is the root bug?

**Answer:** Broken HTTP method semantics: **GET must be safe**. Fix the endpoint to perform mutations over POST/unsafe methods with CSRF and authorization rather than trying to patch RequestCache alone.

### Scenario M — Saved Route Is /admin/users

An unauthenticated standard user hits `/admin/users`, logs in, gets redirected to `/admin/users`, and receives 403. Is that a bug requiring admin access?

**Answer:** No. Saved URLs grant no permissions; authorization must still deny access. For cleaner UX, exclude admin paths from the navigation allowlist so fallback triggers, while **never weakening permissions**.

### Scenario N — Default Target vs Always Use Default

A handler sets `setDefaultTargetUrl("/app")`, yet post-login still returns to saved `/app/orders`. A developer expected `setDefaultTargetUrl` to force `/app` always. Correct?

**Answer:** No. Default target is normally a **fallback**. To ignore saved requests, use **`alwaysUseDefaultTargetUrl=true`** or disable request caching, and verify with your exact handler/DSL version.

### Scenario O — No Saved Request Exists

A user visits `/login` directly and signs in; no prior saved request exists. The app throws 500 dereferencing null `getRequest()`. Sound design?

**Answer:** No. **Having no saved request is normal**; always fall back safely to `/app` without dereferencing null.

### Scenario P — Two Tabs in the Same Browser

Tab A visits `/app/orders`, Tab B visits `/app/profile`, then Tab A logs in and lands on `/app/profile`. Does this prove account compromise?

**Answer:** No. It is a **saved-request collision** inside the shared session. Review UX expectations and cache policy; if per-tab flows matter, use validated short-lived intent IDs rather than confusing it with permissions.

### Scenario Q — Session Expires While Typing Password

A saved request sits in HttpSession, which times out before POST `/login`. Post-login falls back to `/app`. Should we read the old target from an arbitrary client cookie instead?

**Answer:** Not by default. Keep a safe fallback; if using client-side state, strictly allowlist values and bind TTL/session/flow lifecycles without treating cookies holding raw external URLs as trusted.

### Scenario R — Spring Security 6 continue Parameter

A developer sees `?continue` in a query and treats its value as the redirect URL. Does that match the matching-request parameter's meaning?

**Answer:** No. Certain configurations use `continue` as a **signal to check saved requests** to optimize session reads; it is neither an authorization token nor a `targetUrlParameter`. Check your version's behavior instead of letting it choose arbitrary URLs.

### Scenario S — SPA Fetch Follows 302 Yet Router Stays on Login

POST /login via fetch hits a 302 redirect to `/app` and finishes with 200 HTML, yet the SPA router never updates. Should CORS be disabled so the router switches?

**Answer:** No. **Fetch redirects do not navigate top-level documents**. Return 204/JSON from the login API and let the SPA navigate to a validated route ID after verifying the principal, rather than disabling CORS.

### Scenario T — OIDC state as Return Route?

A team puts the `returnTo` URL inside OAuth2 `state` and redirects straight to it after the callback. Is that what `state` is for?

**Answer:** No. **state** is a security correlation mechanism for authorization requests; return routes are separate UX navigation. Never replace saved-request validation with `state`, nor let OAuth2 state become an untrusted external redirect target.

### Scenario U — OAuth2 redirect_uri Taken from next Query

An app lets callers override OAuth2 `redirect_uri` using query `next`. Can this send authorization codes outside registered callbacks?

**Answer:** Serious risk. **redirect_uri** must adhere strictly to registration/provider policy; never use client-supplied `next`/SavedRequest as a code callback. OAuth2 flow validation is separate from post-login navigation allowlists.

### Scenario V — OIDC post_logout_redirect_uri

After local logout, an app grabs an arbitrary `returnTo` query param and sends it to the IdP as `post_logout_redirect_uri`. Valid?

**Answer:** No. Post-logout targets at the IdP must belong to allowlisted/registered URIs per provider policy; never accept arbitrary URLs. Local app sessions and IdP sessions remain distinct scopes.

### Scenario W — WebFlux Using HttpSessionRequestCache

A Reactive app tries to inject HttpSessionRequestCache and a Servlet AuthenticationSuccessHandler into SecurityWebFilterChain. What is wrong?

**Answer:** Wrong stack. Use **ServerRequestCache/WebSessionServerRequestCache**, ServerAuthenticationSuccessHandler, and reactive Mono pipelines. Never block the event loop or mix Servlet APIs.

### Scenario X — Fragment Missing from Saved Request

A user opens `/app/orders#details` and logs in; the server does not restore `#details`. Was the session lost?

**Answer:** Not necessarily. Browsers **do not send URL fragments in HTTP requests**. If an SPA needs fragment/route state preserved, implement validated client-side navigation intents with clean fallbacks.

### Scenario Y — URI Contains Percent-Encoded Traversal

A URL enters the saved cache as `/app/%2e%2e/admin` or with double encoding. A validator checks only `startsWith("/app")`. Secure enough?

**Answer:** No. Browsers, proxies, URI parsers, and firewalls normalize differently. Use **exact paths or typed route builders**, align decoding/canonicalization, keep the HTTP firewall enabled, and never pass raw URLs into Location.

### Scenario Z — Valid Saved GET, Yet User Lost Permissions Post-Login

A saved request passes scheme/host/path checks, and the user logs in cleanly, though their permissions were revoked before the final request arrived. What should the server do?

**Answer:** **Authorization always runs on the new request**. Return 403/404 per policy or a controlled fallback UX; never grant access merely because the saved request was captured while anonymous.

## 17. Secure Implementation Checklist

### 17.1. Classifying Redirect Sources

- [ ] Inventory every endpoint emitting **Location** after login, logout, account linking, SSO, or recovery.
- [ ] Know whether targets come from **fixed routes, saved requests, targetUrlParameter, Referer, or next/returnTo**.
- [ ] Never copy **client-supplied query params, headers, or cookies** directly into Location.
- [ ] Source public origins strictly from **trusted application configuration**.
- [ ] Never build allowlists from `request.getServerName()` or untrusted `X-Forwarded-Host`.
- [ ] Enforce the URL policy across every redirecting authentication success handler.
- [ ] Audit OAuth2/OIDC/SAML/SSO and MFA flows alongside formLogin.
- [ ] Prefer **route IDs/enums** over free-form URLs wherever UX permits.
- [ ] Keep a **fixed safe fallback** when saved requests are absent, expired, or invalid.
- [ ] Never treat navigation target selection as authorization.

### 17.2. URL Validation and Canonicalization

- [ ] Parse URIs with a standard parser, inspecting **scheme, host, port, and userinfo**.
- [ ] Require HTTPS in production per public-origin policy.
- [ ] Compare **exact** hostnames rather than string `startsWith` checks.
- [ ] Reject network-path references like **//outside.test**.
- [ ] Reject dangerous schemes, opaque URIs, and disallowed fragments.
- [ ] Permit only **exact paths** or verified typed route builders.
- [ ] Block encoded slashes/backslashes, path traversal, and double decoding.
- [ ] Align URL normalization across proxies, firewalls, servers, and redirect writers.
- [ ] If queries are needed, allowlist parameter names, values, and lengths, then re-encode cleanly.
- [ ] Never copy tokens, authorization codes, password-reset secrets, session IDs, or apiKeys into URLs.
- [ ] Never validate one URI form while redirecting with another unnormalized raw form.
- [ ] Emit only **newly server-constructed safe URIs/paths** into Location.

### 17.3. Servlet RequestCache and Success Handlers

- [ ] SecurityFilterChain properly routes protected GETs, GET /login, and POST /login.
- [ ] If return URLs are unneeded, use a fixed success path and disable request caching.
- [ ] If saved requests are needed, configure **HttpSessionRequestCache** with a tight RequestMatcher.
- [ ] Save only **GET display pages**, never POST/PUT/PATCH/DELETE for navigation.
- [ ] Exclude auth callbacks, reset links, and sensitive queries from caching.
- [ ] Ensure the SecurityFilterChain and success handler share **the exact same RequestCache instance**.
- [ ] Validate `SavedRequest.getRedirectUrl` **right before redirecting**.
- [ ] Understand `defaultTargetUrl` as fallback vs `alwaysUseDefaultTargetUrl` overriding saved requests.
- [ ] Prevent `targetUrlParameter`/`Referer` from overriding policy with client data.
- [ ] Never misuse the RequestCache matching parameter **continue** as `returnTo`.
- [ ] Consume/clear saved requests per lifecycle without wiping the entire session unnecessarily.
- [ ] Use 302/303 redirects after POST login per contract; avoid 307/308 re-sending credential bodies.
- [ ] Verify authorization still runs on the post-redirect route.

### 17.4. Reactive/WebFlux

- [ ] Use **ServerHttpSecurity/SecurityWebFilterChain**; never mix Servlet classes.
- [ ] Know which ServerRequestCache is active and where WebSession stores state.
- [ ] Default to fixed URIs whenever saved navigation is unnecessary.
- [ ] Validate saved URIs from WebSessionServerRequestCache before writing Location.
- [ ] Implement ServerAuthenticationSuccessHandler using **Mono pipelines** without `block()` or manual `subscribe()`.
- [ ] Test redirect strategy, cache cleanup, and session expiration on your target framework version.
- [ ] Enforce the allowlist across OAuth2/SSO reactive success paths too.
- [ ] Verify WebSession cookies and trusted forwarding behind gateways.
- [ ] Include WebTestClient session-continuity tests when using saved requests.

### 17.5. Sessions, CSRF, Data, and Authorization

- [ ] Never treat saved requests as Authentication, CSRF tokens, or authorization grants.
- [ ] Never auto-replay pre-login POST bodies or mutations.
- [ ] Enforce valid CSRF tokens on cookie/session-based login POSTs.
- [ ] Clients fetch fresh CSRF tokens matching the new session after auth changes.
- [ ] Test session fixation / session ID rotation alongside cache lifecycles.
- [ ] Session expiry/eviction falls back cleanly instead of throwing 500 or misdirecting.
- [ ] Logout clears session/saved state per policy so prior account targets never linger.
- [ ] Multi-tab flows cannot trigger external redirects or cross-account access.
- [ ] Post-redirect routes verify resource ownership and tenant authorization.
- [ ] Payments/orders route to GET review followed by a fresh confirming POST + idempotency.
- [ ] RequestCache does not spawn unbounded anonymous sessions; enforce timeouts and rate limits.
- [ ] Never log full saved requests, Cookies, Authorizations, or secret-bearing URLs.

### 17.6. OAuth2/OIDC, SSO, and Logout

- [ ] Keep **RequestCache** distinct from **AuthorizationRequestRepository/state**.
- [ ] Keep OAuth2 `redirect_uri` strictly tied to client registration/provider policy rather than arbitrary `next`.
- [ ] Never bypass state/PKCE/nonce/issuer/audience checks for custom redirects.
- [ ] Review OAuth2 login success handlers separately from form login.
- [ ] Audit SAML/SSO/MFA/account-linking redirects where used.
- [ ] Keep OIDC `post_logout_redirect_uri` within provider-registered/allowlisted URIs.
- [ ] Never forward client-supplied logout `returnTo` freely to the IdP.
- [ ] Exclude OAuth2 callbacks carrying code/state from return-to caching.
- [ ] Distinguish local logout from IdP logout; never overstate logout scope in UX.
- [ ] Account switches never carry over prior principal/tenant intents without permission checks.

### 17.7. Proxies, Browsers, and Headers

- [ ] Edge validates Host/SNI and admits only configured public hosts.
- [ ] `Forwarded`/`X-Forwarded-Host`/`Proto` headers are sanitized at the **trusted proxy boundary**.
- [ ] Clients cannot bypass the edge to reach the backend directly when relying on edge forwarding.
- [ ] Saved Location never downgrades to HTTP or exposes internal hosts.
- [ ] Context paths, encoded paths, and proxy rewrites preserve consistent canonicalization.
- [ ] HTTP firewalls still reject abnormal URLs and methods.
- [ ] CORS is never used as a redirect allowlist.
- [ ] CSP `form-action`/`connect-src` are set on the frontend HTML document.
- [ ] HSTS and Secure/HttpOnly/SameSite session cookies work cleanly over HTTPS.
- [ ] Referrer-Policy minimizes leakage of sensitive URL queries across navigations.
- [ ] Cache-Control appropriately covers login/CSRF/error responses.
- [ ] Browser Network DevTools confirm exact Location, redirect status, and subsequent GET.

### 17.8. Regression Testing

- [ ] Valid saved GET returns to the expected route post-login.
- [ ] Absent saved request falls back to the safe default target.
- [ ] Disallowed host/scheme/port is rejected or hits fallback.
- [ ] Network-path URLs, host prefixes, backslashes, percent encodings, and traversals are rejected.
- [ ] `targetUrlParameter` and `Referer` cannot override policy.
- [ ] Secret queries never appear in Location, referrers, or logs.
- [ ] POSTs never auto-replay after login.
- [ ] Authorization runs on the post-redirect GET.
- [ ] Missing/wrong CSRF on POST /login never yields a successful login.
- [ ] Session expiry and logout never leave stale targets for subsequent logins.
- [ ] Multi-tab and account switches cause no cross-account authorization bypasses.
- [ ] Real MockMvc tests preserve the same session across save → login → redirect.
- [ ] WebTestClient tests fixed-path redirects and WebSession continuity where needed.
- [ ] Browser tests distinguish fetch redirects from document navigation.
- [ ] Proxy integration tests cover Host/Forwarded/CORS/CSP/HSTS/firewalls.
- [ ] OAuth2/OIDC callback/redirect URIs and logout URIs are tested independently.
- [ ] Tests use authorized accounts/environments only without exposing real credentials.

## 18. Key Takeaways

1. **Saved requests are UX navigation aids**, never becoming trustworthy merely by sitting inside HttpSession/WebSession.
2. In Servlet, key components are **ExceptionTranslationFilter, AuthenticationEntryPoint, HttpSessionRequestCache, SavedRequestAwareAuthenticationSuccessHandler, and RequestCacheAwareFilter**.
3. Post-login redirects **never replay POST bodies or transactions automatically**. Route to a GET review page and require a fresh user-confirmed POST with CSRF/idempotency.
4. Sources like **next/returnTo, targetUrlParameter, Referer, Host, Forwarded, and saved URIs** require validation whenever they affect Location.
5. **Fixed routes** carry the lowest risk when deep linking is unneeded. Where deep linking is needed, use typed routes or origin-path-query allowlists with fallbacks.
6. **//outside.test, host-prefix tricks, encoded paths, and double decoding** show why `startsWith` on URL strings is insufficient.
7. **defaultTargetUrl** differs from **alwaysUseDefaultTargetUrl**; RequestCache's **continue** parameter is neither a redirect target nor a security token.
8. Servlet should cache only **eligible GET navigations**, with a custom success handler emitting a **reconstructed literal safe path** and cleaning up the cache.
9. WebFlux uses **ServerRequestCache, WebSessionServerRequestCache, and ServerAuthenticationSuccessHandler** in reactive pipelines without mixing Servlet APIs.
10. For SPAs, **fetch redirects do not navigate the document**. A 204/JSON route-ID contract paired with controlled client routing is clearer.
11. **CSRF, session fixation, OAuth2 state/PKCE/nonce, authorization, and logout** remain independent layers alongside URL allowlists.
12. **CORS, CSP, HSTS, HttpOnly, SameSite, and HTTP firewalls** do not replace redirect-target validation; Host/Forwarded require a trusted proxy chain.
13. **Core tests:** valid saved GET returns cleanly, malicious URIs are rejected, POSTs never replay, stale state clears, and final resources still enforce authorization.

## Guiding References

Consult the **Spring Security Reference/Javadoc matching your exact version**, especially RequestCache, URI matching, and success handler APIs:

- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Reactive Web Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security Reference — Reactive Form Login](https://docs.spring.io/spring-security/reference/reactive/authentication/passwords/form.html)
- [Spring Security Reference — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/core.html)
- [Spring Security Javadoc — SavedRequestAwareAuthenticationSuccessHandler](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/authentication/SavedRequestAwareAuthenticationSuccessHandler.html)
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html)
- [OWASP — OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)

**Closing principle:** Trust a navigation target only when **its origin is understood, the URI passes an independent validation policy, Location carries a server-reconstructed safe value, and the target resource still enforces authorization**.
