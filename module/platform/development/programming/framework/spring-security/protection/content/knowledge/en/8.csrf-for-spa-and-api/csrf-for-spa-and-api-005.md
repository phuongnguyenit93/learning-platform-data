# XSRF Cookies and Frontend-Sent Headers

## Lesson Objectives

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we explore a very common SPA pattern: the server issues an **XSRF-TOKEN** cookie, the frontend reads that cookie with JavaScript and sends its value in the **X-XSRF-TOKEN** header on state-changing operations, and the server validates the token on the request before allowing the controller to run.

This is one way to integrate **Spring Security's CSRF protection** with frontends using Fetch, Axios, Angular, React, or Vue. This lesson walks from HTTP mechanics to **Servlet** and **Reactive** configurations, from raw/XOR tokens in Spring Security to cookie scope, CORS, SameSite, login/logout, testing, and diagnosing deployment errors.

After this lesson, learners will be able to:

- Explain why both the **XSRF cookie** and **the header actively sent by JavaScript** are needed, and how they differ from login cookies.
- Implement **CookieCsrfTokenRepository**, materialize tokens at the right moment, and read the token from cookies in the browser.
- Understand the difference between the **raw token** in the cookie and the **XOR-masked token** in the request attribute in modern Spring Security.
- Configure the proper SPA request handler in Servlet and identify the corresponding approach in WebFlux.
- Evaluate cookie scope, cross-origin/same-site, CORS, SameSite, XSS, and cookie injection risks.
- Test missing/invalid/valid tokens, post-authentication lifecycles, and distinguish CSRF 403 errors from authorization errors.

## 1. What Is XSRF? Why Must the Frontend Send a Header?

**Cross-Site Request Forgery (CSRF)** is the act of tricking an already logged-in browser into sending an unintended request to an application. The browser can automatically attach **JSESSIONID**, JWT cookies, or other automatically managed credentials. Consequently, the server sees an authenticated request, yet cannot tell whether it came from a trusted UI or a malicious page.

Example of a write request relying solely on cookies:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=abc123
Content-Type: application/x-www-form-urlencoded

displayName=Changed
~~~

If the endpoint accepts cookies for authentication without verifying intentionality, another site can trigger a similar request in contexts where the browser permits sending cookies. **JSON APIs** and **stateless backends** do not automatically eliminate CSRF if credentials are still automatically sent by the browser.

A legitimate SPA using the XSRF pattern typically sends:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=abc123; XSRF-TOKEN=csrf-raw-value
X-XSRF-TOKEN: csrf-raw-value
Content-Type: application/json

{"displayName":"New Name"}
~~~

Three components must be distinguished:

| Component | Who creates/sends it? | Role |
| --- | --- | --- |
| **JSESSIONID** or other auth cookie | Issued by server; browser sends automatically when eligible | Identifies identity/session; does not prove intent |
| **XSRF-TOKEN** | Issued by CSRF repository; browser automatically sends eligible cookies | Lets the frontend access the token; the cookie itself is still auto-sent browser data |
| **X-XSRF-TOKEN** | Legitimate JavaScript reads the token and explicitly adds the header | Shows the request passed through frontend logic able to read the token cookie; server validates it |

If the browser sends **both JSESSIONID and XSRF-TOKEN** but **no X-XSRF-TOKEN**, the write request must still be rejected. A cross-origin page normally cannot read cookies via JavaScript under the Same-Origin Policy. Meanwhile, standard HTML forms cannot arbitrarily set custom headers.

**Cookie/header names are merely conventions.** Spring Security can use **XSRF-TOKEN** and **X-XSRF-TOKEN** when choosing CookieCsrfTokenRepository; if you customize the names, frontend and backend must match.

### 1.1. Do Not Confuse the XSRF Token with an Access Token

Login cookies should typically be **HttpOnly** to reduce the risk of JavaScript reading them directly. The XSRF cookie in this pattern needs to be **read** by JavaScript, so it is intentionally set to **HttpOnly=false**. Never use that as a reason to make **JSESSIONID** or refresh token cookies JavaScript-readable.

A CSRF token does not replace login, authorization, validation, HTTPS, or XSS prevention. If malicious code executes inside the trusted origin (XSS), it can read the XSRF cookie and send the header just like the real application.

### 1.2. The Double-Submit Cookie Pattern

The **cookie → JavaScript → header → server** flow is commonly called *double-submit cookie*. With Spring Security, CookieCsrfTokenRepository stores the token via a cookie and compares the value submitted with the request against the token loaded from the repository.

This is a useful defense layer, yet **merely comparing cookie and header values does not prove the entire system is secure**. If an untrusted subdomain can set or overwrite cookies on a broad Domain, a **cookie injection** variant can occur. For sensitive applications, consider a **signed double-submit token** with HMAC cryptographically bound to the session/identity, host-only cookies, and subdomain governance. CookieCsrfTokenRepository does not automatically turn tokens into session-bound signed double-submit tokens.

## 2. Request Flow When the SPA Starts and Sends a POST

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as Frontend SPA
    participant SEC as Spring Security
    participant API as Controller
    SPA->>SEC: GET /api/csrf (bootstrap)
    SEC->>SEC: Load or generate token in CookieCsrfTokenRepository
    SEC-->>SPA: Set-Cookie: XSRF-TOKEN=raw; 204 or 200
    Note over SPA: JavaScript reads XSRF-TOKEN from document.cookie
    SPA->>SEC: POST /api/orders + JSESSIONID + XSRF-TOKEN
    Note over SPA,SEC: Header X-XSRF-TOKEN: raw
    SEC->>SEC: Compare raw header against repository token
    alt Valid token, authenticated, and authorized
        SEC->>API: Forward request to controller
        API-->>SPA: Business result
    else Missing or invalid CSRF token
        SEC-->>SPA: Typically 403 Forbidden
    end
~~~

A normal GET request **does not necessarily create the XSRF cookie automatically** because Spring Security can defer token creation/loading (*deferred token*). The application should have an explicit bootstrap endpoint, or configure a request handler that forces token materialization. After login/logout and session transitions, the frontend must fetch a fresh token when the old repository/token is invalidated.

In the default flow, Spring Security normally does **not** require a CSRF token for **GET, HEAD, OPTIONS, TRACE**, whereas state-changing methods normally require a token. Never use GET for write operations; SameSite=Lax cookies can still accompany certain top-level GET navigations.

## 3. Configuring Spring Security Servlet for an SPA Reading the XSRF Cookie

This section assumes **Spring Boot 3, Spring Security 6.1+, and Java 17+**, with the backend authenticating via session cookies and the SPA on the same origin. Pay special attention to the **request handler** when combining raw cookie tokens with Spring Security's XOR/masking mechanism.

### 3.1. Configuring CookieCsrfTokenRepository

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        // Apply when the application is deployed over HTTPS in production.
        repository.setCookieCustomizer(cookie -> cookie
            .secure(true)
            .sameSite("Lax")
            .path("/")
        );

        return http
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler())
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

The snippet above uses **setCookieCustomizer** on Spring Security versions supporting that API. On other versions, check the corresponding cookie options. In an HTTP development environment, a **Secure** cookie will not be sent over plain HTTP; use local HTTPS or environment-specific configuration without dropping Secure in production.

**Security decisions in this example:**

- **withHttpOnlyFalse()** applies strictly to the **XSRF-TOKEN** cookie the frontend must read. The session cookie remains HttpOnly via its own session configuration.
- **Secure=true** ensures the XSRF cookie is sent only over HTTPS in standard deployments.
- **SameSite=Lax** mitigates some cross-site scenarios, though different origins on the same site still require evaluation.
- Omitting **Domain** typically keeps the cookie **host-only**, avoiding automatic sharing across all subdomains.
- **Path=/** lets JavaScript across paths on the same hostname read the cookie; if narrowing the path, verify bootstrap and write APIs still work.
- **formLogin** illustrates a session-cookie flow. Real projects may use JSON login, OAuth/OIDC, or a BFF instead; keep CSRF enabled for cookie-authenticated endpoints.

### 3.2. Why Is SpaCsrfTokenRequestHandler Needed?

In Spring Security 6, the default handler exposes an **XOR-masked token** on the request attribute to mitigate **BREACH**-style risks when tokens appear in compressed HTML. However, the **XSRF-TOKEN** cookie holds the **raw token**, and the frontend reads and sends back that exact raw token in **X-XSRF-TOKEN**.

If the backend treats the header as an XOR-masked token, the request can be rejected with **403 InvalidCsrfTokenException** even though the cookie and header display identical values.

An SPA handler for Servlet can use **XOR** when exposing the token as a request attribute (preserving masking for HTML rendering), while using the **plain** handler when the token arrives in a header:

~~~java
import java.util.function.Supplier;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {

        // Keep masking on the request attribute for HTML/SSR when needed.
        this.xor.handle(request, response, csrfToken);

        // Force deferred token loading/generation so the XSRF cookie can be issued.
        csrfToken.get().getToken();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {

        String headerValue = request.getHeader(csrfToken.getHeaderName());

        // SPA header carries the raw token from the XSRF cookie.
        // Form parameters (if any) use the corresponding XOR handler.
        return (StringUtils.hasText(headerValue) ? this.plain : this.xor)
            .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

**Mechanism to understand:**

1. **XorCsrfTokenRequestAttributeHandler** places the token in the request attribute in a masked format.
2. **csrfToken.get().getToken()** triggers the deferred token, allowing the repository to emit the cookie when needed (at the cost of eager token loading/creation).
3. If the request carries the **X-XSRF-TOKEN** header, **CsrfTokenRequestAttributeHandler** reads the raw token; Spring Security compares it against the repository.
4. If the token arrives via a server-side form parameter, the XOR handler resolves the masked format.

This setup serves both raw-cookie SPA flows and masked HTML forms. If the application has only JSON APIs and never renders tokens into HTML, you can simplify the setup with **new CsrfTokenRequestAttributeHandler()** for raw tokens everywhere, provided you understand the masking/BREACH trade-off. Do not copy both handler variants together expecting them to behave identically.

### 3.3. Bootstrap Endpoint Creating the XSRF Cookie

You can expose a lightweight endpoint for the client to initialize the token before sending POSTs:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    @GetMapping("/api/csrf")
    ResponseEntity<Void> csrf(CsrfToken token) {
        // Access token to ensure the deferred token is materialized.
        token.getToken();

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

With the handler setup above, cookie creation may already be triggered in the filter; the endpoint still gives the SPA an explicit bootstrap point instead of relying on an arbitrary request. **204 No Content** is valid because the client reads the token from the **cookie**, requiring no JSON body.

Typical response (illustrative only):

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Set-Cookie: XSRF-TOKEN=...; Path=/; Secure; SameSite=Lax
~~~

In practice, the cookie might be issued on another request if a token already exists, and Set-Cookie may be absent when the existing value is already stored. When delivering tokens directly to a **cross-origin** SPA, a **GET /api/csrf endpoint returning JSON** can be more convenient and safer regarding cookie scope (see section 7).

## 4. Frontend: Read the Cookie Then Attach X-XSRF-TOKEN

On the same origin, the frontend can read cookies via **document.cookie**. The code below is framework-agnostic; the same idea applies to React, Vue, Angular, or a shared Fetch service.

### 4.1. Cookie Reader and Bootstrap Function

~~~javascript
const API_BASE = "";

function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const part = document.cookie
    .split("; ")
    .find(item => item.startsWith(prefix));

  return part ? decodeURIComponent(part.slice(prefix.length)) : null;
}

let bootstrapPromise = null;

async function ensureXsrfReady() {
  // Reuse existing cookie if present; e.g., call bootstrap when SPA opens.
  const current = readCookie("XSRF-TOKEN");
  if (current) return current;

  if (!bootstrapPromise) {
    bootstrapPromise = fetch(API_BASE + "/api/csrf", {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store"
    }).then(response => {
      if (!response.ok) {
        throw new Error("XSRF bootstrap failed: " + response.status);
      }

      const token = readCookie("XSRF-TOKEN");
      if (!token) {
        throw new Error("XSRF cookie was not created");
      }
      return token;
    }).finally(() => {
      bootstrapPromise = null;
    });
  }

  return bootstrapPromise;
}
~~~

**Purpose of the shared Promise:** Multiple components may call APIs concurrently as soon as the SPA boots. This pattern makes them await the same bootstrap request and prevents sending POSTs before the token is ready.

The example requires HTTPS and matching cookie scope. If testing on **http://localhost**, a production **Secure** cookie may not behave as expected; inspect DevTools/Application and **Set-Cookie** responses.

### 4.2. Attaching the Header to Unsafe Requests

~~~javascript
async function createOrder(order) {
  const csrf = await ensureXsrfReady();

  const response = await fetch(API_BASE + "/api/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": csrf
    },
    body: JSON.stringify(order)
  });

  if (response.status === 403) {
    throw new Error("Forbidden: check CSRF token and permissions");
  }
  if (!response.ok) {
    throw new Error("Failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

The **X-XSRF-TOKEN** header should be attached whenever a write request requires CSRF. An HTTP interceptor can centralize this so **POST/PUT/PATCH/DELETE** operations never forget the header.

Never fabricate a custom header with a frontend-generated dummy string: **the server issues the token and decides validity**. Never put CSRF tokens in query strings or logs either.

### 4.3. Using a Simple Fetch Interceptor

~~~javascript
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

async function apiFetch(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  if (UNSAFE_METHODS.has(method)) {
    const token = await ensureXsrfReady();
    headers.set("X-XSRF-TOKEN", token);
  }

  return fetch(API_BASE + path, {
    ...options,
    method,
    credentials: "same-origin",
    headers
  });
}
~~~

In a real application, strictly constrain **API_BASE/path** so tokens are never sent to untrusted URLs. Never accept an arbitrary user-supplied URL and attach CSRF headers and cookies to it. The helper above is meant for **same-origin API paths**.

### 4.4. Angular, Axios, and Other Clients

Some HTTP clients include built-in support for reading **XSRF-TOKEN** and attaching **X-XSRF-TOKEN**. For example, Angular HttpClient has built-in XSRF protection; modern Angular versions let you configure cookie/header names when registering HttpClient. However, **relative paths, same-origin URLs, and cross-origin URLs** may be treated differently, especially when a client only attaches the XSRF header to qualifying URLs.

With Axios, depending on version, check **xsrfCookieName**, **xsrfHeaderName**, and whether XSRF headers are added automatically on cross-origin requests. Do not assume Axios or Angular sent the header just because the cookie/header names match; verify actual POST requests in the **Network** tab and test write endpoints.

If a client calls both a same-origin API and third-party services, configure the interceptor **to send the XSRF token only to your trusted backend**.

## 5. Cookie Security: Essential Rules

The **XSRF-TOKEN** cookie must be readable by JavaScript in this mechanism. That does not mean you can ignore the remaining security attributes.

| Attribute | Recommended Setting | Key Consideration |
| --- | --- | --- |
| **HttpOnly** | **false** only for the XSRF cookie if JS reads it | Authentication cookies should be **HttpOnly=true** |
| **Secure** | **true** on production HTTPS | Plain HTTP does not send Secure cookies |
| **SameSite** | **Lax** or **Strict** when compatible with login flows | Does not isolate different origins on the same site |
| **Domain** | Prefer omitting (host-only) | A broad Domain like .example.com exposes scope to subdomains |
| **Path** | Matches SPA and API, usually / | JS and the browser must both see the cookie on required paths |
| **Max-Age/Expires** | Matches token lifecycle | Overly long lifetimes may clash with login policies |
| **Cookie name** | May use __Host- prefix if eligible | __Host- requires Secure, Path=/, and no Domain; frontend must read the exact new name |

**HttpOnly=false does not turn the token into full authentication credentials.** An attacker able to read the XSRF cookie via XSS can usually call the API under the user's authority anyway. Therefore, prevent XSS via context-aware encoding, strong CSP, and third-party script governance.

**SameSite=Lax/Strict** is a supplementary defense layer. Lax cookies can still accompany some top-level GET navigations; never allow GET to trigger business side effects. Same-site origins on different subdomains still require assessing subdomain trustworthiness.

### 5.1. Cookie Injection and Double-Submit Risks

If the CSRF cookie sets **Domain=.example.com**, an untrusted subdomain might attempt to set cookies on the parent domain or create multiple cookies sharing the same name/path. Browsers and frameworks may pick a different cookie than intended in such setups.

**Do not treat matching cookie and header strings as a strong cryptographic guarantee** if an attacker can influence cookies. Combine:

- Host-only cookies and narrow scope, preferring the **__Host-** prefix when architecture allows.
- HTTPS with HSTS and protecting subdomains against takeover.
- Avoiding sharing CSRF cookies with untrusted third-party subdomains.
- For high-assurance requirements, a **signed double-submit token** cryptographically bound to the session/login, or an appropriate synchronizer token architecture.
- **Origin/Referer** or Fetch Metadata checks as an auxiliary layer with clear policies for missing headers.

**CookieCsrfTokenRepository** implements the standard cookie-header pattern; by default, it does not generate an HMAC signature binding the CSRF token to a JWT or login session.

## 6. Token Lifecycle After Login/Logout and Session Rotation

Spring Security can clear tokens upon successful authentication (**CsrfAuthenticationStrategy**) or logout (**CsrfLogoutHandler**). With CookieCsrfTokenRepository, clearing the token can emit a Set-Cookie that expires the XSRF cookie. An SPA should not cache one token indefinitely and keep reusing it across authentication state changes.

Recommended flow:

~~~text
Open SPA → GET /api/csrf → receive XSRF-TOKEN=A
POST /login with session cookie and X-XSRF-TOKEN=A
Login succeeds → server may clear token A
GET /api/csrf again in current session context → receive token B
POST /api/orders with X-XSRF-TOKEN=B
POST /logout with current valid token → token/cookie may be cleared
If SPA continues running anonymously → GET /api/csrf to re-initialize
~~~

Depending on the handler, a new token may be generated on the next request; the frontend should **proactively resync the token whenever authentication state changes**, rather than waiting for a POST to fail.

~~~javascript
async function afterLoginOrLogout() {
  // If the SPA stays active after an authentication event:
  await fetch("/api/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });

  const token = readCookie("XSRF-TOKEN");
  if (!token) throw new Error("Cannot refresh XSRF token");
  return token;
}
~~~

In a real SPA, maintain state flags and prevent races between login/logout and in-flight requests. If login occurs in tab A while tab B stays open, tab B's token/cookie may change; test multi-tab scenarios and session timeouts.

**Never automatically retry the raw POST** immediately on 403: a 403 can also mean insufficient permissions. When the error clearly stems from a stale token, fetch a fresh token and only re-execute the operation after verifying safety and idempotency/duplication impact.

## 7. Cross-Origin SPA: When Can't the Frontend Read the Cookie?

Suppose the SPA is at **https://app.example.com** and the API is at **https://api.example.com**. These are **two different origins**, even though they are usually same-site.

If the API server issues a host-only **XSRF-TOKEN** cookie for **api.example.com**, JavaScript at **app.example.com** **cannot read that cookie via document.cookie**. CORS allowing response reads does not change DOM cookie-reading scope. Adding **credentials: "include"** alone does not allow JavaScript to read another origin's host-only cookie either.

### 7.1. A Solid Option: JSON Endpoint Returning the Token

In cross-origin topologies, you can use a **GET /api/csrf** endpoint returning the token in JSON, allowed via CORS only for the trusted SPA origin. The frontend sends that token in a header on POST. The XSRF cookie can still exist on the API side for repository matching, without JS needing to read the cookie directly.

Corresponding Servlet controller example:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CrossOriginCsrfController {

    record TokenResponse(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<TokenResponse> csrf(CsrfToken token) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenResponse(token.getHeaderName(), token.getToken()));
    }
}
~~~

**Important raw/XOR note:** With **SpaCsrfTokenRequestHandler** in section 3.2, the token read from the request attribute may be a **masked token**. The handler in that example expects **the SPA header to carry the raw token from the cookie**, so **do not arbitrarily mix a masked JSON token with a raw header flow**. If choosing the JSON option for a cross-origin SPA, align the request handler configuration: for instance, use **CsrfTokenRequestAttributeHandler** for raw tokens in both JSON and headers (with appropriate BREACH evaluation), or design a handler that clearly and testably supports the chosen format.

For APIs that **only return JSON** and never embed tokens in HTML, a simpler configuration when raw tokens are needed in both the JSON endpoint and headers is:

~~~java
// Separate variant: replaces the section 3 SPA handler when using raw JSON tokens.
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
)
~~~

If the application also renders tokens into HTML requiring masking, separate the token-issuing/formatting paths or implement a request handler supporting both according to your Spring Security version and BREACH tests. Never apply two conflicting configurations at once.

### 7.2. Cross-Origin Fetch Requires Credentials and CORS

~~~javascript
const API = "https://api.example.com";

const bootstrap = await fetch(API + "/api/csrf", {
  credentials: "include",
  cache: "no-store"
});
if (!bootstrap.ok) throw new Error("Cannot bootstrap CSRF");
const { headerName, token } = await bootstrap.json();

const response = await fetch(API + "/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    [headerName]: token
  },
  body: JSON.stringify({ sku: "P100", quantity: 1 })
});
~~~

Servlet CORS configured for the specific SPA origin:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of(
        "Content-Type", "X-XSRF-TOKEN", "X-CSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

Connect CORS to HttpSecurity via **.cors(Customizer.withDefaults())**. The browser must send cookies on both the bootstrap GET and the POST via **credentials: "include"**, and cookies must satisfy SameSite, Secure, Domain, Path, and third-party cookie policies.

Never reflect every **Origin** while enabling **Access-Control-Allow-Credentials**. If the SPA and API are genuinely **cross-site**, **SameSite=None; Secure** may be needed, yet browser acceptance of third-party cookies is still not guaranteed. Consider a BFF/same-site topology instead of broadening cookie scope uncontrollably.

### 7.3. Comparing Cookie-Header vs. JSON-Header

| Criterion | Reading XSRF Cookie Directly | Fetching Token via JSON |
| --- | --- | --- |
| SPA and API on same host | Suitable | Suitable |
| SPA and API on different subdomains, host-only cookies | Unreadable from SPA origin | Usable if CORS is trusted |
| Token sent in header | Raw cookie token | Server-issued JSON value, raw/masked per handler |
| Bootstrap | GET creates XSRF cookie or filter forces token load | GET returns JSON token |
| CORS | Cross-origin still needs CORS for POST | CORS needed for both token GET and POST |
| Risks to control | Cookie injection, XSS, cookie scope | Token exposure via cache/logs/open Origin, handler format |
| Auth cookie | Still requires valid auth cookie/session | Still requires valid auth cookie/session |

## 8. Spring Security WebFlux/Reactive

WebFlux uses **SecurityWebFilterChain**, **ServerHttpSecurity**, and **CsrfWebFilter**, with Reactive's own token repository and request handler abstractions.

For a same-origin SPA wanting to read the raw **XSRF-TOKEN** cookie, configure **CookieServerCsrfTokenRepository** and a raw-token handler instead of the default XOR handler, keeping the same masking caveats if rendering HTML:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .csrf(csrf -> csrf
            .csrfTokenRepository(
                CookieServerCsrfTokenRepository.withHttpOnlyFalse())
            .csrfTokenRequestHandler(
                new ServerCsrfTokenRequestAttributeHandler())
        )
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().authenticated()
        )
        .build();
}
~~~

In WebFlux, the bootstrap endpoint can retrieve **Mono<CsrfToken>** from the exchange attribute and subscribe when returning the response:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Void>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> csrfMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (csrfMono == null) {
            return Mono.error(
                new IllegalStateException("Reactive CSRF filter is missing"));
        }

        return csrfMono.map(token -> {
            token.getToken(); // Force materialization so the cookie can be written.
            return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore())
                .build();
        });
    }
}
~~~

Never call **block()** in a WebFlux controller. With the default Reactive repository backed by WebSession, the token delivery strategy differs from the cookie repository; the code above specifically illustrates the **CookieServerCsrfTokenRepository** approach.

If a cross-origin SPA needs CORS, use **CorsWebFilter** or Reactive CORS configuration classes from **org.springframework.web.cors.reactive**, avoiding Servlet classes by mistake. When your Spring Security version defaults to **XorServerCsrfTokenRequestAttributeHandler**, raw cookie tokens and masked response/request formats must be aligned consistently, just as in Servlet.

### 8.1. Do Not Confuse WebSession with the CSRF Cookie

The **XSRF-TOKEN** cookie in the configuration above is not a **SESSION** cookie or authentication credential. You may have a WebSession or JWT cookie for login while the CSRF token lives in its own cookie. Authentication, CSRF validation, and authorization are independent steps.

## 9. Testing Servlet: Cookie and Header Must Match

Good tests must verify that the browser can receive the XSRF cookie, requests missing the header are blocked, wrong headers are blocked, valid headers pass the CSRF filter, and authentication/authorization still apply.

The **MockMvc** example below assumes the Servlet setup from section 3, a **POST /api/orders** handler returning 2xx for valid data, and the **spring-security-test** dependency.

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class XsrfCookieHeaderTests {

    @Autowired MockMvc mvc;

    @Test
    void cookieWithoutHeaderFailsButMatchingHeaderPasses() throws Exception {
        MvcResult boot = mvc.perform(get("/api/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        Cookie xsrf = boot.getResponse().getCookie("XSRF-TOKEN");
        assertNotNull(xsrf, "Bootstrap should set XSRF-TOKEN cookie");

        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .cookie(xsrf)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", "invalid-token")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", xsrf.getValue())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Testing notes:** In real tests, also assert that **data remains unchanged** on the two blocked requests. The **user("alice")** helper simulates an authenticated principal and does **not** replace testing real login/session cookies.

If the token is absent from a Set-Cookie header because the repository already holds a token or MockMvc handles responses differently, maintain a cookie jar like a browser and inspect headers/cookies across the entire flow. Never assume **GET /api/csrf always re-emits Set-Cookie** on every request.

### 9.1. WebFlux Tests

You can use **WebTestClient** with **spring-security-test** to verify basic filtering behavior:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

// webTestClient wired with Spring Security and a POST /api/orders handler.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

These are test body snippets; declare **WebTestClient**, **java.util.Map**, and a handler. **csrf()** mocks the token at the security test layer; an integration test must run a real bootstrap GET, extract the **XSRF-TOKEN** cookie, and POST with the cookie and raw header to test the configured Reactive request handler.

### 9.2. Behavior Verification Matrix

| Scenario | Outcome to Verify |
| --- | --- |
| SPA opens for the first time, GET /api/csrf | XSRF cookie is created when needed by repository and readable by same-origin JS |
| POST with auth cookie and XSRF cookie, missing header | Rejected, typically 403; data unchanged |
| POST with XSRF cookie but wrong header | Rejected and data unchanged |
| POST with valid raw token in header | Passes CSRF check; still requires valid permissions and input |
| POST with valid header but missing XSRF cookie | Rejected according to configured repository |
| Valid token but unauthenticated/insufficient permissions | Rejected by authentication/authorization |
| Old token after login/logout/session rotation | Never assumed valid; SPA re-fetches token when needed |
| Cross-subdomain SPA reading API's host-only cookie | document.cookie cannot read it; requires JSON token or another architecture |
| Preflight from a disallowed origin | Browser blocks preflight-required requests, yet backend must still enforce CSRF |
| X-XSRF-TOKEN header stripped by proxy/gateway | Write requests may 403; inspect actual incoming requests |
| Untrusted subdomain can set a same-named cookie | Assess cookie injection, host-only/signed tokens |
| XSS running on SPA's same origin | Can read XSRF cookie/send header; CSRF token does not replace XSS defense |

## 10. Diagnosing Common Conflicts

### “XSRF-TOKEN cookie is present, yet POST still fails with InvalidCsrfTokenException”

Check whether **X-XSRF-TOKEN** actually appears on the request, whether the token value matches the cookie, and whether the request handler expects an **XOR-masked token** while the frontend sends a **raw token**. This is a common issue when upgrading from older Spring Security versions to masking defaults. Verify that all security chains use compatible repositories/handlers.

### “The app only makes GET calls, why isn't XSRF-TOKEN appearing yet?”

The deferred token may not have been materialized yet. Implement **GET /api/csrf** and access the token, or use an SPA handler that forces token materialization. Inspect **Set-Cookie** in Network and cookie scope in Application/Storage.

### “Does using withHttpOnlyFalse() expose the session?”

**Not directly.** This method only makes the **XSRF-TOKEN** cookie JavaScript-readable. Authentication cookies like **JSESSIONID** or JWT cookies must be configured independently and remain **HttpOnly**. Note that XSS can use the XSRF token to make requests, so XSS must be prevented separately.

### “Angular/Axios can read the cookie, yet the header never appears”

Check interceptor configuration, HTTP method, whether the URL is relative/same-origin or cross-origin, and the client version's rules for auto-attaching the header. Use DevTools Network to inspect the actual POST request. For cross-origin URLs, the client may intentionally withhold the XSRF header.

### “SPA is at app.example.com and API is at api.example.com: document.cookie lacks XSRF-TOKEN”

This is likely the expected behavior of a **host-only** cookie. CORS does not grant JavaScript read access to another host's cookies. Prefer a JSON endpoint returning the token to trusted origins with a unified request handler, rather than sharing cookies across all subdomains purely for frontend convenience.

### “OPTIONS preflight returns 401/403”

**X-XSRF-TOKEN** is a custom header, so cross-origin requests usually trigger a preflight. Configure CORS before the authentication layer and allow the proper origin, methods, and headers. Never require cookies or CSRF tokens on the OPTIONS preflight itself; the actual request must still enforce CSRF.

### “After login/logout, the first POST fails with 403”

CsrfAuthenticationStrategy or CsrfLogoutHandler may clear the previous token. The SPA must re-run bootstrap and read the fresh cookie, checking whether the cookie is blocked by SameSite/Secure. Never blindly resend an unsafe POST without knowing the root cause.

### “The header is correct, yet the server still returns 403”

403 can be **access denied** due to missing permissions rather than CSRF. Inspect authentication, roles/scopes, filter chain, HTTP method, and safe exception/log details without logging raw tokens. Distinguish **MissingCsrfTokenException**, **InvalidCsrfTokenException**, and authorization failures.

### “We have SameSite, CSP, HSTS, and HTTP firewall—do we still need tokens?”

Each layer serves a distinct goal: SameSite limits certain browser cookie-sending contexts; **CSP** reduces XSS risk; **HSTS** helps protect HTTPS; **HTTP firewall** drops anomalous requests; **CORS** governs cross-origin JavaScript. They support defense in depth, yet do not replace verifying intentionality on cookie-authenticated requests.

## 11. Practice Exercises

**Exercise 1 — Same-origin Servlet:** Enable CookieCsrfTokenRepository, create GET /api/csrf, write fetch code to bootstrap the cookie and send X-XSRF-TOKEN on POST. Verify missing, invalid, and valid token cases; inspect persisted data rather than checking status alone.

**Exercise 2 — Raw vs. XOR:** Use the default XOR handler with raw cookies and attempt a POST. Observe any failure, then apply SpaCsrfTokenRequestHandler and confirm the request succeeds. Explain why HTML masking and raw cookies are separate paths.

**Exercise 3 — Login/logout:** Initialize the XSRF cookie before login and submit the login POST with the header. After login, fetch the new token and POST a write action; then log out and try reusing the old token to observe its lifecycle.

**Exercise 4 — React/Vue/Angular or Axios:** Build an interceptor that attaches the header only for same-origin write endpoints. Call a third-party API and verify the token is not leaked; test whether your client auto-attaches headers on absolute URLs.

**Exercise 5 — Different subdomains:** Serve SPA on app.example.com and API on api.example.com with host-only cookies. Prove JS cannot read the API's XSRF cookie, then use a JSON endpoint and exact CORS allowlist to pass the token in a header.

**Exercise 6 — Untrusted subdomain:** Examine Cookie Domain/Path and potential duplicate cookie names in a test environment. Propose host-only cookies, subdomain controls, and signed double-submit or an equivalent approach for sensitive systems.

## 12. Principles to Remember

1. **The XSRF cookie** lets the frontend read the token; **the JavaScript-attached header** is what the server must validate. An auto-sent XSRF cookie alone is never enough.
2. **XSRF-TOKEN differs from login cookies**. Only the CSRF cookie needs HttpOnly=false in this model; authentication cookies should remain HttpOnly.
3. **Spring Security 6 includes XOR/masking**: raw headers read from cookies need a compatible request handler; never mix masked JSON tokens with unverified raw handlers.
4. **Deferred tokens** may not be created on ordinary GETs; explicit bootstrap and checking Set-Cookie ensure reliable client initialization.
5. **Origin, site, SameSite, CORS, and Domain/Path** dictate whether JS can read cookies and whether the browser sends credentials.
6. **Session changes/login/logout require token resync**. Never reuse old tokens indefinitely or retry POSTs automatically without controls.
7. **Double-submit cookies have limits** against cookie injection and XSS; combine host-only cookies, HTTPS/HSTS, CSP, and sound token design.
8. **Test thoroughly** from bootstrap through missing/invalid/valid token POSTs, authentication, authorization, Servlet/Reactive stacks, cross-origin behavior, and data integrity.

When building an SPA with Spring Security, the safe pipeline is **server issues XSRF token → frontend reads token within allowed scope → frontend sends header on writes → server validates against the right repository and format**. Cookie attributes, request handlers, CORS, and authentication lifecycles must stay aligned for this flow to work reliably and securely.
