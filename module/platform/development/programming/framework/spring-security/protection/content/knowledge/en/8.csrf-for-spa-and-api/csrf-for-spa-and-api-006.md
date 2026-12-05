# JavaScript Read Access for CSRF Cookies vs. Session Cookies

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, two cookies often appear side by side while having opposite rules for JavaScript access:

- **Login or session cookies** (e.g., **JSESSIONID**): sent automatically by the browser so the server identifies the user; should be protected with **HttpOnly** so JavaScript cannot read their values directly.
- **CSRF token cookies** (e.g., **XSRF-TOKEN**): in an SPA-oriented design, JavaScript **needs to read the token value** and explicitly echo it back in **X-XSRF-TOKEN**. Therefore, the CSRF cookie can be configured with **HttpOnly=false**, while still enforcing Secure, SameSite, and appropriate cookie scoping.

These two choices serve two distinct purposes. **Allowing JavaScript to read the CSRF cookie does not mean allowing JavaScript to read the session cookie**. This lesson clarifies browser cookie policies, CSRF protection flows, options when the SPA and API are cross-origin, **Servlet** and **WebFlux (Reactive)** Spring Security configurations, plus testing and troubleshooting.

After this lesson, learners will be able to:

1. Distinguish a cookie **readable by JavaScript** from a cookie **automatically sent by the browser** in HTTP requests.
2. Explain the effects of **HttpOnly, Secure, SameSite, Domain, Path**, and origin/site boundaries when reading and sending cookies.
3. Configure **CookieCsrfTokenRepository.withHttpOnlyFalse()** while keeping authentication cookies **HttpOnly**.
4. Implement the **XSRF-TOKEN → X-XSRF-TOKEN** flow for same-origin SPAs; choose a JSON endpoint across subdomains.
5. Identify risks around XSS, cookie injection, raw/XOR tokens, and missing tokens caused by deferred loading.
6. Test both Servlet and Reactive stacks, confirming requests with missing/invalid CSRF headers are blocked even when the browser sends cookies automatically.

## 1. Two Independent Questions: Can JavaScript Read It, and Does the Browser Send It?

Cookies are issued by the server via **Set-Cookie**, stored by the browser according to policy, and automatically attached in the **Cookie** header of requests matching their scope. JavaScript can read a subset of cookies via **document.cookie**, yet this read access is not the same as the browser's sending rules.

Suppose the server issues two cookies:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=s%3Aopaque-session; Path=/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: XSRF-TOKEN=csrf-random-value; Path=/; Secure; SameSite=Lax
Cache-Control: no-store
~~~

On an HTTPS page at the same hostname, JavaScript can observe:

~~~javascript
console.log(document.cookie);
// Example: "XSRF-TOKEN=csrf-random-value"
// JSESSIONID does not appear because it is HttpOnly.
~~~

However, when the frontend sends a request to the same hostname and the cookies match sending rules, **the browser can still send both cookies**:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=s%3Aopaque-session; XSRF-TOKEN=csrf-random-value
Content-Type: application/json

{"displayName":"Alice"}
~~~

This is the crucial insight: **HttpOnly** preventing JavaScript from reading **JSESSIONID** does not prevent the browser from sending that cookie automatically. Thus, HttpOnly **does not directly stop CSRF**. To prove a write request originated from a trusted UI flow, the SPA must explicitly place the CSRF token somewhere a regular malicious HTML form cannot add on its own, such as the **X-XSRF-TOKEN** header.

### 1.1. Exact Comparison Between Session Cookies and CSRF Cookies

| Criterion | Session / Auth Cookie | CSRF Cookie for SPA JavaScript Reading |
| --- | --- | --- |
| Example names | **JSESSIONID**, **SESSION**, **AUTH_TOKEN** | **XSRF-TOKEN** |
| Purpose | Identifies a session or carries auth credentials | Holds a token used to verify request intentionality |
| Does JavaScript need to read it? | **No** in standard session-cookie design | **Yes**, if the SPA reads the cookie to put into a header |
| Appropriate HttpOnly | **true** | **false** in the cookie-reading model; can be true in the JSON token-issuance model |
| Does the browser send it automatically? | Yes, when the cookie matches policy | Yes; sending the CSRF cookie alone **is not enough** to pass validation |
| Does the frontend attach it to Authorization? | No; the browser manages the Cookie header | No; the frontend typically sets **X-XSRF-TOKEN** |
| Server uses it to verify | Authentication and session/user state | CSRF token matching per repository/request handler |
| If exposed | Can lead to session hijacking depending on architecture | Can weaken CSRF defense; does not inherently grant login access |
| Needs Secure/SameSite/scope limits? | Yes | Yes |

**A JWT in a cookie is also an authentication cookie.** Not storing a server-side session does not turn a JWT cookie into a CSRF cookie. If the browser automatically attaches a JWT cookie and the backend accepts it as a credential, the stateless API can still suffer CSRF.

### 1.2. A CSRF Token Is Not a “Secondary Password”

A CSRF token is an anti-forgery signal, typically based on a random secret that cross-origin attackers cannot obtain. It **does not replace** session cookies, Bearer access tokens, login, roles, or authorization checks.

If a request carries a valid CSRF token but the user is unauthenticated or lacks permissions, the API must still reject it. Conversely, if the auth cookie is valid yet a dangerous request lacks a CSRF token, the server should still reject it.

## 2. Why Does the X-XSRF-TOKEN Header Matter?

A form on an untrusted site can trigger a POST without needing to read the API response. In contexts where the browser permits sending cookies, that form can carry the victim's session cookie:

~~~html
<!-- Illustrative example in an authorized testing environment -->
<form method="post" action="https://app.example.com/api/preferences">
  <input type="hidden" name="publicProfile" value="true">
  <button type="submit">Submit</button>
</form>
~~~

A regular HTML form cannot add a custom **X-XSRF-TOKEN** header, and cross-origin JavaScript normally cannot read CSRF cookies belonging to the app's hostname under cookie/origin policies. Therefore, the legitimate frontend takes an extra step:

~~~mermaid
sequenceDiagram
    autonumber
    participant UI as Same-origin SPA
    participant B as Browser cookie jar
    participant SEC as Spring Security
    UI->>B: document.cookie lookup for XSRF-TOKEN
    B-->>UI: Returns token if not HttpOnly and scope matches
    UI->>SEC: POST + auto-sent Cookies + JS-attached X-XSRF-TOKEN
    SEC->>SEC: Compare header token against repository
    alt Valid CSRF
        SEC-->>UI: Proceed to authentication, authorization, and handling
    else Missing or invalid token
        SEC-->>UI: Typically 403 Forbidden
    end
~~~

A valid request might look like:

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=s%3Aopaque-session; XSRF-TOKEN=csrf-random-value
X-XSRF-TOKEN: csrf-random-value
Content-Type: application/json

{"publicProfile":true}
~~~

**Never treat the value present in the Cookie header as sufficient CSRF proof.** The browser automatically sending the CSRF cookie does not prove the application's script actively retrieved and sent the token. The repository and CSRF filter must verify the value received via the header/parameter per the designed mechanism.

A request containing a custom header from cross-origin JavaScript typically requires a **CORS preflight**. Disallowing preflight can stop browsers from sending the actual request over that path, yet **CORS does not replace CSRF protection** for simple request paths like HTML forms or unexpected configurations.

## 3. Understanding Cookie Attributes Across Two Dimensions: Reading and Sending

### 3.1. HttpOnly: JavaScript's Read Boundary

**HttpOnly=true** prevents the cookie from appearing in **document.cookie** and hides it from JavaScript cookie-reading APIs. The browser can still send that cookie over the network when a request matches.

~~~http
Set-Cookie: JSESSIONID=secret; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: XSRF-TOKEN=token123; Path=/; Secure; SameSite=Lax
~~~

~~~javascript
// On a page with the same hostname, HTTPS, and path /:
console.log(document.cookie.includes("JSESSIONID=")); // false
console.log(document.cookie.includes("XSRF-TOKEN=")); // true if cookie exists
~~~

**Never remove HttpOnly from an authentication cookie** to fix an "SPA cannot see the token" error. Use a separate CSRF cookie or a JSON token endpoint instead.

An XSS script running inside the origin can still **trigger fetch calls where the browser automatically attaches HttpOnly cookies**, even without reading the cookie value. Thus, HttpOnly reduces **direct value theft**, but does not replace XSS prevention and does not stop CSRF on its own.

### 3.2. Secure: Controls Transport Context

**Secure** makes the browser send cookies only over secure channels, with certain browser exceptions/differences around localhost. For HTTPS production, both authentication and CSRF cookies should have **Secure=true**. In plain-HTTP development environments, Secure cookies may not be sent and can break bootstrap; use local HTTPS whenever possible.

**HSTS** helps browsers enforce HTTPS for hostnames with a valid policy. HSTS strengthens transport security but does not replace HttpOnly, CSRF tokens, or origin checks.

### 3.3. Domain: Host-Only vs. Subdomain-Shared Cookies

If **api.example.com** issues:

~~~http
Set-Cookie: XSRF-TOKEN=abc; Path=/; Secure; SameSite=Lax
~~~

with **no Domain** attribute, the cookie is normally **host-only**, scoped to **api.example.com**. JavaScript on **app.example.com** cannot read this host-only cookie via **document.cookie**.

If it sets:

~~~http
Set-Cookie: XSRF-TOKEN=abc; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

the cookie has a broader scope and becomes visible to JavaScript on matching subdomains when HttpOnly is false and Path matches. That allows an SPA on another subdomain to read the token, while expanding exposure/cookie-injection risks via **untrusted subdomains**.

**Do not widen Domain merely to fix a frontend unable to read the XSRF cookie.** A **GET /api/csrf** endpoint returning JSON over a trusted CORS allowlist is usually cleaner (see section 7).

### 3.4. Path: Impact on document.cookie and Requests

A cookie with **Path=/api** can be sent by the browser to **/api/orders**, yet an SPA page running at **/** might not see it in **document.cookie** under Path matching rules. Therefore, if the frontend reads the XSRF cookie across different SPA routes, Path scope must cover them.

For example:

| Cookie | JS page at / | JS page at /api/view | Request to /api/orders |
| --- | --- | --- | --- |
| XSRF-TOKEN; Path=/ | Readable | Readable | Browser can send |
| XSRF-TOKEN; Path=/api | Usually unreadable | Readable | Browser can send |
| JSESSIONID; Path=/; HttpOnly | Unreadable | Unreadable | Browser can send |

**Path is not a strong security boundary against scripts already executing on the same origin.** It mainly governs cookie applicability. Never rely on Path to shield sessions from XSS.

### 3.5. SameSite Differs from Same-Origin

**Origin** comprises scheme, hostname, and port. **Site** in modern SameSite cookies is based on scheme and registrable domain. Two URLs **https://app.example.com** and **https://api.example.com** are typically **cross-origin yet same-site**.

| Scenario | Meaning |
| --- | --- |
| Script at app.example.com calls app.example.com | Same origin; Fetch default credentials=same-origin can send matching cookies |
| Script at app.example.com calls api.example.com | Cross-origin; Fetch needs credentials=include to send cookies; requires appropriate CORS |
| Script at evil.example.com calls api.example.com | Cross-origin yet potentially same-site; SameSite is not a trust boundary across all subdomains |
| Script at attacker.test calls api.example.com | Cross-site; SameSite=Lax/Strict restricts many requests, though not every navigation or app model |

**SameSite=Lax** helps curb many unsafe cross-site requests. Yet it does not allow JavaScript to read all same-site cookies, nor does it remove risks from untrusted subdomains or state-changing GETs.

### 3.6. Quick Decision Table

| Attribute / Mechanism | JS reads cookie? | Browser auto-sends cookie? | Impact on CSRF |
| --- | --- | --- | --- |
| **HttpOnly=true** | No | Possibly yes | Reduces cookie theft, does not directly stop CSRF |
| **HttpOnly=false** | Yes if scope matches | Possibly yes | Needed for JS-readable XSRF cookie designs, but lets XSS read the token |
| **Secure=true** | Readable in matching context | Only over allowed channels | Protects transport, does not prove intent |
| **SameSite=Lax/Strict** | Does not directly control reading | Restricted by site context | Supplementary mitigation layer |
| **Domain/Path** | Only when scope matches | Only when scope matches | Determines SPA bootstrap/readability and cookie injection risk |
| **CORS** | Grants no access to another host's document.cookie | Does not force browser to send cookies | Governs cross-origin JS requests/responses, does not replace CSRF |
| **CSP** | Defines no cookie attributes | Does not directly alter cookie sending | Helps lower XSS risk, does not replace tokens |

**Set-Cookie** is a special response header that JavaScript cannot read directly via **fetch(...).headers.get("Set-Cookie")**. To verify a JS-readable cookie was saved, inspect **document.cookie** on the matching hostname/path or DevTools; to deliver tokens in the response body, build a dedicated JSON endpoint.

## 4. Spring Security Servlet: Grant Read Access Only to the CSRF Cookie

In Servlet, **CookieCsrfTokenRepository** is the standard repository for SPAs reading an XSRF cookie. By default, the repository may issue an **HttpOnly** cookie; use **withHttpOnlyFalse()** only when JavaScript needs to read the value directly from the cookie.

Example for a **Spring Boot 3, Spring Security 6.1+, and Java 17+** application running over HTTPS:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

@Configuration
class SpaSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository csrfRepository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        csrfRepository.setCookieCustomizer(cookie -> cookie
            .secure(true)
            .sameSite("Lax")
            .path("/")
        );

        return http
            .csrf(csrf -> csrf
                .csrfTokenRepository(csrfRepository)
                // SPA sends the raw token from the cookie in the X-XSRF-TOKEN header.
                .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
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

**Explanation of choices:**

1. **withHttpOnlyFalse()** affects only the repository's **XSRF-TOKEN** cookie; it does not disable HttpOnly on **JSESSIONID**.
2. **csrfRepository.setCookieCustomizer(...)** configures the CSRF cookie. This API is available in newer Spring Security 6 releases; check the corresponding API on older versions.
3. **Secure=true** suits HTTPS production; plain HTTP local dev may not send cookies. Never weaken production security just to fit local dev.
4. **SameSite=Lax** and **Path=/** are conditional choices; evaluate SSO, topology, and actual cookie scope.
5. **CsrfTokenRequestAttributeHandler** accepts the **raw token** read from the cookie and sent in the header; apps also embedding tokens into HTML may need a handler integrated with XOR/BREACH instead of replacing the default as in this JSON-only example.
6. **formLogin** illustrates a session-cookie application; systems using OAuth/OIDC, JSON login, or a BFF should integrate per their real mechanism.

### 4.1. Keeping Session Cookies HttpOnly Independently

In **Spring Boot Servlet**, you can set session cookie policy in application configuration:

~~~properties
# Example for HTTPS production using servlet sessions:
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
~~~

These properties govern server/framework-managed session cookies. They do **not** override **CookieCsrfTokenRepository.withHttpOnlyFalse()**, because XSRF-TOKEN is a separate cookie.

If the backend uses a JWT cookie issued by a custom authentication handler, set **HttpOnly, Secure, SameSite, Domain, and Path** on that JWT cookie directly. Never rely on JSESSIONID settings to assume custom cookies are protected.

### 4.2. Bootstrapping the XSRF Cookie When the SPA Opens

Spring Security can defer loading/generating the CSRF token (*deferred token*). A GET merely passing through the filter may not emit the XSRF cookie. The endpoint below **calls getToken()** to materialize the value:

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
        token.getToken();

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

The initial response may look like:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Set-Cookie: XSRF-TOKEN=...; Path=/; Secure; SameSite=Lax
~~~

If the token/cookie already exists, the server does not have to resend **Set-Cookie** on every GET. During bootstrap, the frontend should verify that the cookie actually exists and is readable **on the active page**, rather than relying solely on a 204 status code.

### 4.3. Raw Tokens and XOR Masking in Spring Security 6

A common cause of **403** errors is mixing two representations:

- **Raw token**: the value stored in the **XSRF-TOKEN** cookie; SPAs typically place that exact value into **X-XSRF-TOKEN**.
- **XOR-masked token**: the value Spring Security can put into request attributes/HTML to mitigate **BREACH**-style exploits when tokens appear in compressed responses.

With the default **XorCsrfTokenRequestAttributeHandler**, headers are decoded according to that handler's format. If the SPA sends the **raw cookie token** while the backend expects a **masked token**, the request can be rejected. In the JSON-only setup above, **CsrfTokenRequestAttributeHandler** was intentionally chosen to accept raw tokens.

If the application is both an SPA and renders HTML forms containing tokens, you may need a handler combining **XOR for request attributes/forms** and **plain for raw headers**. The compact sample below illustrates that pattern in Servlet:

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
        xor.handle(request, response, csrfToken);
        // Materialize the deferred token so the cookie can be created when needed.
        csrfToken.get().getToken();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String value = request.getHeader(csrfToken.getHeaderName());
        return (StringUtils.hasText(value) ? plain : xor)
            .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

This pattern is an **alternative variant** to section 4's plain handler when the app needs both raw headers and masked forms. Use one consistent handler per SecurityFilterChain, tested against your Spring Security version. Never Base64-decode the cookie token yourself and send a different format than the backend expects.

## 5. JavaScript Reads the XSRF Cookie While Session Cookies Stay Hidden

### 5.1. Safe Cookie Reader by Name

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const pair = document.cookie
    .split("; ")
    .find(item => item.startsWith(prefix));

  return pair ? decodeURIComponent(pair.slice(prefix.length)) : null;
}
~~~

For example, when page and cookie share the same scope:

~~~javascript
const xsrfToken = readCookie("XSRF-TOKEN");

console.log(Boolean(xsrfToken));      // true if token has been issued.
console.log(readCookie("JSESSIONID")); // null if JSESSIONID is HttpOnly.
~~~

Never log **xsrfToken** to the console, monitoring logs, or analytics in production. The example only checks a boolean for existence rather than printing the value. Do not attempt to decode HttpOnly session cookies; JavaScript has no direct read access to them.

### 5.2. Bootstrap and Sending Write Requests

~~~javascript
let bootstrapPromise = null;

async function ensureXsrfToken() {
  const existing = readCookie("XSRF-TOKEN");
  if (existing) return existing;

  if (!bootstrapPromise) {
    bootstrapPromise = (async () => {
      const response = await fetch("/api/csrf", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store"
      });

      if (!response.ok) {
        throw new Error("CSRF bootstrap failed: " + response.status);
      }

      const token = readCookie("XSRF-TOKEN");
      if (!token) {
        throw new Error("CSRF cookie missing or not readable");
      }
      return token;
    })().finally(() => {
      bootstrapPromise = null;
    });
  }

  return bootstrapPromise;
}

async function updateProfile(profile) {
  const token = await ensureXsrfToken();

  const response = await fetch("/api/profile", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify(profile)
  });

  if (!response.ok) {
    throw new Error("Update failed: HTTP " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

**credentials: "same-origin"** for same-origin requests lets the browser attach matching cookies. JavaScript only reads **XSRF-TOKEN**; **JSESSIONID** continues to be sent automatically by the browser where eligible. Write actions wait for the token before firing, preventing races when multiple SPA components initialize.

### 5.3. Headers Should Only Be Sent to Trusted Backends

An interceptor can attach the header for all unsafe methods on the same-origin API:

~~~javascript
const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);

async function apiFetch(path, options = {}) {
  // Only accept relative paths targeting the same-origin API.
  if (typeof path !== "string" || !path.startsWith("/api/") ||
      path.startsWith("//")) {
    throw new Error("Unsupported API path");
  }

  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  if (UNSAFE.has(method)) {
    headers.set("X-XSRF-TOKEN", await ensureXsrfToken());
  }

  return fetch(path, {
    ...options,
    method,
    credentials: "same-origin",
    headers
  });
}
~~~

Never attach the XSRF token to requests targeting arbitrary user-entered URLs or origins outside your trusted API list. If using a framework with a built-in interceptor (Angular/Axios), check how your version handles **relative URLs, absolute URLs, and cross-origin calls**; many clients only auto-attach the XSRF header to qualifying same-origin requests.

### 5.4. When XSS Exists, HttpOnly Alone Is Not Enough

If an attacker runs JavaScript inside the SPA origin, that script can call **readCookie("XSRF-TOKEN")**, attach the header, and let the browser automatically include **HttpOnly JSESSIONID**. Therefore:

- **HttpOnly** session cookies reduce direct session-ID theft.
- **HttpOnly=false** on the XSRF cookie is an SPA trade-off, not an XSS defense.
- A CSRF token **cannot protect** when malicious script executes with the privileges of the same-origin frontend.
- Prevent XSS via context-aware encoding, avoiding HTML/DOM injection, script governance, and an appropriate **Content Security Policy (CSP)**, alongside security headers and HTTPS/HSTS.

XSS remains a severe vulnerability even when session cookies are always hidden from document.cookie.

## 6. WebFlux/Reactive: Two Cookies, Two Similar Roles

In **Spring Security WebFlux**, the equivalent repository is **CookieServerCsrfTokenRepository**, configured on **ServerHttpSecurity**. The example below targets a same-origin JSON SPA reading the raw XSRF cookie:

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

**CookieServerCsrfTokenRepository.withHttpOnlyFalse()** controls the CSRF cookie, not the WebSession auth cookie. If the app uses WebSession, the session cookie and CSRF cookie may both travel on requests while remaining two independent objects.

### 6.1. Reactive Token Bootstrap

The CSRF filter places **Mono<CsrfToken>** in **ServerWebExchange**. For the repository to issue the cookie, the endpoint must **subscribe** to the Mono and access the token:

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
                new IllegalStateException("Reactive CSRF is not configured"));
        }

        return csrfMono.map(csrf -> {
            csrf.getToken();
            return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore())
                .build();
        });
    }
}
~~~

Never call **block()** inside a Reactive controller. In versions defaulting to **XorServerCsrfTokenRequestAttributeHandler**, handle raw cookie tokens and masked formats carefully just as in Servlet; the raw handler in this example is chosen deliberately for a JSON-only SPA.

If configuring Reactive session cookies separately, keep **HttpOnly** on the session cookie. Do not copy Servlet **server.servlet.session.cookie...** properties assuming they apply to WebFlux. Base WebSession/cookie configuration on your actual stack and implementation.

## 7. When the SPA and API Are Cross-Origin

This is where learners frequently get tripped up: **JavaScript cannot read a host-only cookie belonging to another hostname, even if both hostnames are same-site**.

Suppose:

| Component | Origin |
| --- | --- |
| SPA | **https://app.example.com** |
| API | **https://api.example.com** |

The API issues:

~~~http
Set-Cookie: XSRF-TOKEN=...; Path=/; Secure; SameSite=Lax
~~~

with **no Domain**, making it a host-only cookie for **api.example.com**.

On **app.example.com**, calling **document.cookie** in JavaScript will not see that host-only cookie. Adding **credentials: "include"** in fetch **does not grant read access to document.cookie**. CORS likewise **does not allow JS at app.example.com to read api.example.com's host-only cookie**.

### 7.1. Practical Choice: Fetch the CSRF Token via JSON

The API can expose **GET /api/csrf**, returning the **token in the response body** over CORS restricted to the trusted SPA origin. The SPA reads the JSON response and sends the token in a header, while session and CSRF cookies (if a cookie repository is used) remain managed by the browser within API scope.

If no JavaScript-readable CSRF cookie is needed, the backend can use **HttpSessionCsrfTokenRepository** with an **HttpOnly** session cookie, or another suitable repository, and return the token via JSON. When using JSON exclusively, **an HttpOnly=false XSRF cookie is not required**.

Servlet example using the default session repository:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class JsonCsrfController {

    record TokenPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<TokenPayload> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException("CSRF filter not configured");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenPayload(token.getHeaderName(), token.getToken()));
    }
}
~~~

In Spring Security 6's default Servlet CSRF configuration, the JSON token may be XOR-masked in the request attribute. The client should send back **the exact JSON value** using the server-provided **headerName**; do not substitute a raw cookie value yourself. If using **CookieCsrfTokenRepository** with a raw handler, align the token format between JSON and headers and test accordingly.

Cross-origin client:

~~~javascript
const API = "https://api.example.com";

const bootstrap = await fetch(API + "/api/csrf", {
  credentials: "include",
  cache: "no-store"
});

if (!bootstrap.ok) throw new Error("Cannot fetch CSRF token");
const { headerName, token } = await bootstrap.json();

const response = await fetch(API + "/api/profile", {
  method: "PATCH",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    [headerName]: token
  },
  body: JSON.stringify({ displayName: "Alice" })
});
~~~

### 7.2. CORS Must Allow the Exact Origin and Credentials

With Servlet:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

Add **.cors(Customizer.withDefaults())** to Servlet **HttpSecurity**; in WebFlux use **CorsWebFilter** or the corresponding Reactive CORS setup rather than Servlet's UrlBasedCorsConfigurationSource.

**Never reflect every Origin** combined with credentials. The API must only allow trusted origins to read the JSON CSRF token. Also, browsers may refuse to send/store cookies due to SameSite, Secure, Domain, Path, or third-party cookie policies even when CORS is valid.

### 7.3. Should You Widen Cookie Domain So the SPA Can Read It?

Setting **Domain=example.com** on the XSRF cookie allows JavaScript on **app.example.com** to read a cookie issued by the API, but also exposes it to other subdomains. If any subdomain hosts untrusted content or is compromised, token leakage or **cookie injection** risk increases.

Prefer **host-only cookies** with a CORS-restricted JSON endpoint, or place SPA and API under a single origin via a **BFF/reverse proxy**. Do not treat Domain cookies as a default fix purely for frontend convenience.

## 8. Cookie Injection, Double-Submit, and Defense Limits

In a double-submit design, the server compares the X-XSRF-TOKEN header against the token loaded from the XSRF-TOKEN cookie. A cross-origin attacker normally cannot read the cookie to construct a valid header; that is why the pattern helps.

However, a multi-subdomain system must consider **cookie injection**: an untrusted subdomain, response splitting, or another cookie-setting path may let an attacker influence cookie values or plant duplicate-named cookies. When the frontend reads and echoes an injected value, the security properties of the CSRF token can be undermined.

Mitigation approaches:

1. **Prefer host-only cookies**, avoiding broad Domain attributes unless necessary.
2. Use **Secure** cookies over HTTPS with appropriate HSTS to prevent cookie injection over unprotected channels.
3. Consider the **__Host-** prefix when meeting **Secure**, **Path=/**, and **no Domain** requirements. When renaming the cookie, update the frontend to read the new name.
4. Govern untrusted subdomains, dangling DNS records, and services capable of emitting **Set-Cookie**.
5. For high-assurance systems, consider a **signed double-submit cookie** with an HMAC bound to the authentication/session context. **CookieCsrfTokenRepository does not by default provide a signed double-submit cryptographically bound to the session**.
6. Use Origin/Referer or Fetch Metadata checks as an auxiliary layer when suitable; account for missing headers and legitimate clients.
7. Always test actual browser behavior and data side effects, not just string equality of two tokens.

Tokens in JavaScript-readable cookies can also be read by XSS scripts. XSS must be solved independently; merely turning the XSRF cookie HttpOnly neither fixes XSS nor proves request intentionality.

## 9. Lifecycle: After Login/Logout, Session Expiration, and Multiple Tabs

Spring Security may clear the old CSRF token upon successful authentication (**CsrfAuthenticationStrategy**) or logout (**CsrfLogoutHandler**). The XSRF cookie may be expired/deleted then; the SPA must ensure a fresh token is created before the next write request.

Example:

~~~text
Open SPA → GET /api/csrf → XSRF-TOKEN=A
POST /login with session cookie and X-XSRF-TOKEN=A
Login succeeds → Spring Security may clear A
GET /api/csrf in the new session → XSRF-TOKEN=B
POST /api/profile with X-XSRF-TOKEN=B
POST /logout using current token
After logout if SPA stays open → bootstrap XSRF token again
~~~

**Do not assume tokens always rotate or always stay fixed**; rotation depends on repository, authentication strategy, and Spring Security setup. What matters is that the frontend **resyncs** whenever authentication/session state changes.

If the session expires, the backend may return **401** or **403** depending on filters/entry points. **403** does not guarantee a CSRF error: it can also mean missing permissions. Never automatically replay side-effecting POSTs just because a 403 occurred; classify the cause and handle it safely.

When multiple tabs are open, shared cookies may change via login/logout in another tab while each tab's JavaScript memory does not synchronize automatically. Test stale tokens across tabs and provide clean reload/re-login flows.

## 10. Testing Servlet: Proving Both Cookie Roles

Suppose the app provides GET **/api/csrf** as in section 4 and POST **/api/profile** to update data. With **spring-security-test** and **MockMvc**, you can test that the XSRF cookie is created, sending the cookie **without the header** is rejected, and only a valid raw token in the header passes CsrfFilter.

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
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
class CsrfCookieVisibilityTests {

    @Autowired MockMvc mvc;

    @Test
    void csrfCookieCanBeReadButCookieAloneDoesNotAuthorizePost()
            throws Exception {
        MvcResult bootstrap = mvc.perform(get("/api/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        Cookie xsrf = bootstrap.getResponse().getCookie("XSRF-TOKEN");
        assertNotNull(xsrf, "Expected CSRF cookie after bootstrap");
        assertFalse(xsrf.isHttpOnly(), "Frontend must read XSRF cookie");

        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .cookie(xsrf)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", "invalid")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", xsrf.getValue())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Limitations to understand:** **user("alice")** mocks an authenticated user to focus on the CSRF filter; it **does not verify the JSESSIONID cookie** or real login. Add integration tests with a browser or cookie-jar HTTP client to verify the session cookie is HttpOnly, the CSRF cookie is not HttpOnly, and POSTs with valid tokens remain subject to permission checks.

The test assumes POST /api/profile exists and returns 2xx when valid. Add assertions that **data remains unchanged** on requests with missing/wrong tokens. With other repositories/handlers or pre-existing cookies, **Set-Cookie** will not necessarily appear on every GET.

### 10.1. Testing HttpOnly in the Browser

1. Log in and open DevTools **Application/Storage → Cookies**: the authentication cookie should be marked **HttpOnly**, while the XSRF cookie may omit it if JS needs read access.
2. In the SPA console, verify **document.cookie** shows the XSRF cookie and not JSESSIONID. Never print or paste secret values into reports; only confirm names and flags.
3. In **Network → POST /api/profile**, confirm the browser sends the auth cookie and the frontend explicitly attaches **X-XSRF-TOKEN**.
4. Omit the header in a test request: it must be rejected and data must remain unchanged, even though the Cookie header still carries both cookies.
5. Change session/login/logout and test the old token: the frontend must be able to resync the token.

### 10.2. WebFlux Tests with WebTestClient

To test Reactive filter behavior, use **spring-security-test**:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// webTestClient wired with Spring Security, POST /api/profile exists:
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/profile")
    .bodyValue(Map.of("displayName", "Alice"))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/profile")
    .bodyValue(Map.of("displayName", "Alice"))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

These are test body snippets; provide **java.util.Map**, WebTestClient, and the real handler. **csrf()** mocks a valid token at the test layer and does not itself verify that the real XSRF cookie has HttpOnly=false. Add an integration test calling GET bootstrap, extracting **XSRF-TOKEN** from the response, and POSTing with the cookie and raw header to verify your Reactive request handler.

### 10.3. Behavior Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Session cookie **HttpOnly**, JavaScript reads document.cookie | Session cookie value is not visible |
| XSRF cookie **HttpOnly=false**, matching scope | JavaScript can read the token |
| XSRF cookie set **HttpOnly=true** yet frontend reads cookies | document.cookie returns no token; change design or use JSON token issuance |
| POST with auth cookie and XSRF cookie but missing header | Rejected, typically 403; data unchanged |
| POST with invalid header token | Rejected; data unchanged |
| POST with valid raw token and valid cookie/session | Passes CSRF; still subject to authentication, authorization, and validation |
| POST with valid CSRF token but unauthenticated | Operation not authorized |
| SPA on app.example.com reading api.example.com's host-only XSRF cookie | Unreadable via document.cookie |
| JSON token returned to an untrusted origin via CORS | **Misconfiguration**; must restrict origins and credentials |
| XSRF cookie Path=/api, SPA running at / | JavaScript may not see the cookie due to Path |
| Old token reused after login/logout | May be rejected; refresh per lifecycle |
| Malicious script running on SPA's same origin | Can use XSRF token and send requests with HttpOnly cookies; must prevent XSS independently |

## 11. Diagnosing Common Errors

### “JSESSIONID does not appear in document.cookie: is the session lost?”

No. If JSESSIONID is **HttpOnly**, being invisible to JavaScript is **expected behavior**. Check cookies in DevTools Application/Storage and the Cookie request header in Network. Verify whether the server authenticates requests rather than trying to remove HttpOnly.

### “XSRF-TOKEN does not appear in document.cookie”

Verify whether the cookie was actually issued after bootstrap GET; check **HttpOnly**, **Domain**, **Path**, **Secure**, hostname, and browser cookie state. If the SPA is on a different subdomain from the API, a host-only API cookie cannot be read by SPA JavaScript.

### “XSRF-TOKEN is present, yet POST still returns 403”

Check whether the frontend sends **X-XSRF-TOKEN**; whether the header token is raw or masked; whether repository and request handler match; and whether the cookie was rotated/cleared after login/logout. Also distinguish **InvalidCsrfTokenException** and **MissingCsrfTokenException** from authorization errors.

### “CORS allows the origin, yet JS still cannot read the API cookie”

CORS allows the frontend to read an authorized **response**; it **does not change document.cookie scope**. Use a JSON endpoint returning the token to trusted origins or place both on the same origin via a BFF/reverse proxy.

### “Does HttpOnly=false on XSRF leak the session cookie?”

Not directly; the two cookies are independent. Setting HttpOnly=false on the CSRF cookie does not alter JSESSIONID attributes. However, XSS can still read the CSRF token and call APIs using the HttpOnly cookie, so XSS must be prevented.

### “Stateless backend uses JWT cookies, so no CSRF is needed?”

Incorrect. If the backend accepts browser-auto-sent JWT cookies for authentication, CSRF must still be evaluated for side-effecting operations. Only a genuinely Bearer-only API (client actively sends Authorization with no cookie fallback) can conclude traditional CSRF generally does not apply under verified conditions.

### “With SameSite, CSP, HSTS, CORS, and HTTP firewall in place, do we still need tokens?”

These are supplementary defense layers with distinct goals. **SameSite** limits contexts where cookies are sent; **CSP** lowers XSS risk; **HSTS** protects HTTPS upgrades; **CORS** governs cross-origin JavaScript; **HTTP firewall** rejects malformed requests. None of them replaces CSRF validation for all cookie-authenticated operations.

## 12. Exercises and Self-Check Questions

**Scenario A:** An SPA at **https://app.example.com** has HttpOnly JSESSIONID and non-HttpOnly XSRF-TOKEN, both with Path=/. The browser sends both cookies on POST. The frontend forgets the X-XSRF-TOKEN header.

**Assessment:** POST must be blocked by the CSRF filter even though the browser sent both cookies. The XSRF cookie is merely the source for JavaScript to read the token, not sufficient proof when sent automatically.

**Scenario B:** The API at **https://api.example.com** issues a host-only XSRF cookie. The SPA runs at **https://app.example.com**, and fetch uses credentials=include. JavaScript checks document.cookie and does not see XSRF-TOKEN.

**Assessment:** This is a boundary of host-only cookies and origin/hostname rules, not solved by credentials=include or CORS. Use a JSON endpoint delivering the token to the SPA over a trusted CORS allowlist.

**Scenario C:** A developer removes HttpOnly from JSESSIONID so Angular can read the XSRF cookie.

**Assessment:** Wrong separation of roles. Keep HttpOnly on JSESSIONID, and only issue a separate JS-readable XSRF cookie if needed, or fetch the token via JSON.

**Scenario D:** The app uses CookieCsrfTokenRepository.withHttpOnlyFalse(), but Spring Security 6 defaults to XOR-mask handling while the SPA sends the raw cookie token.

**Assessment:** 403 errors can occur even when cookie and header strings match. Choose a request handler consistent with raw headers while considering masking/BREACH if rendering HTML.

**Scenario E:** A third-party subdomain can set Domain=example.com cookies, while the app uses an unsigned double-submit cookie.

**Assessment:** Evaluate cookie injection, switch to host-only or the __Host- prefix where suitable, and consider signed double-submit plus subdomain governance.

## 13. Principles to Remember

1. **Session cookies protect identity; CSRF cookies support verifying intentionality.** Different roles require different HttpOnly policies.
2. **Browsers can automatically send HttpOnly cookies**, even though JavaScript cannot read their values directly. Hence HttpOnly does not stop CSRF.
3. **JavaScript-readable XSRF-TOKEN** is only needed when the SPA reads from cookies; a JSON endpoint can replace it without exposing a cookie to JS.
4. **Sending the XSRF cookie alone is insufficient.** The frontend must explicitly attach **X-XSRF-TOKEN**, and the backend must verify it per repository/handler.
5. **Domain and Path determine which cookies JS sees.** Host-only API cookies on another subdomain cannot be read from the SPA origin; CORS does not change this.
6. **Keep login cookies HttpOnly, Secure, and properly SameSite-scoped**; set HttpOnly=false only on the CSRF token cookie when the architecture calls for it.
7. **Raw tokens and XOR-masked tokens must stay aligned** across Spring Security Servlet/Reactive; bootstrap must materialize deferred tokens.
8. **Prevent XSS, cookie injection, subdomain takeover, and enforce HTTPS/HSTS** alongside CSRF; HttpOnly cookies do not neutralize malicious scripts running on the same origin.
9. **Test with real requests and verify data state**: missing/wrong/valid headers, cookie scope, login/logout, CORS, Servlet/WebFlux, and authorization.

When designing an SPA on Spring Security, maintain a clear boundary: **session cookies are browser-managed and should stay hidden from JavaScript; CSRF cookies can be readable by JavaScript to construct headers proving a legitimate frontend flow; both remain subject to cookie policies and independent security checks**.
