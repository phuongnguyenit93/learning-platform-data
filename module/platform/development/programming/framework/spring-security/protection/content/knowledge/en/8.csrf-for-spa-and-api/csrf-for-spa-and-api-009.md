# CsrfConfigurer.spa() on Supported Version Lines

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, integrating a Single-Page Application (SPA) with Spring Security easily hits three issues at once: JavaScript reads the **raw CSRF token from a cookie**, the default request handler may use **XOR masking** to mitigate BREACH risks, and old tokens may be cleared upon **login or logout**.

Starting in **Spring Security 7.0**, **Servlet** configuration provides the convenience method **CsrfConfigurer.spa()**, invoked via **HttpSecurity.csrf(...)**, to set up defaults better suited for SPAs. This is **not an API available across every Spring Security version**, nor is it a shared method with the same signature on WebFlux's **ServerHttpSecurity**.

This lesson explains the purpose and limits of this preset, how to write valid configuration on supported versions, how to implement the equivalent on Spring Security 6.x, how to keep the frontend synchronized, and how to design tests for both **Servlet** and **Reactive**. Related topics include CORS, SameSite, security headers, CSP, HSTS, the HTTP firewall, CSRF token rotation, and session protection.

After this lesson, learners will be able to:

1. Identify which versions include **CsrfConfigurer.spa()** and avoid attempting to call it on 6.x.
2. Understand that the preset configures the cookie repository and request handler for SPAs, yet **does not automatically configure authentication, CORS, or authorization**.
3. Distinguish the **raw XSRF-TOKEN** value from the **XOR-masked** representation exposed via request attributes.
4. Configure Spring Security 7.x Servlet with **csrf.spa()** and configure the manual equivalent for 6.x.
5. Build the frontend flow **bootstrap GET → read cookie → X-XSRF-TOKEN header** and resync tokens after login/logout.
6. Know when **not** to use the preset: Bearer-only APIs, custom JSON-masked CSRF schemes, unreadable cross-origin cookies, and WebFlux applications.
7. Write tests proving POSTs with missing/invalid tokens are blocked, valid raw headers succeed, and session/roles remain verified independently.

## 1. Version Matrix: Where Is spa() Available?

**CsrfConfigurer.spa() is an addition in Spring Security 7.0.** The method's own JavaDoc marks **Since: 7.0**. In Spring Security 6.5, the equivalent configuration must be written using **CookieCsrfTokenRepository** and an appropriate **CsrfTokenRequestHandler** instead of calling a method absent from the API.

| Stack / Version Line | Can you call csrf.spa()? | Implementation Approach |
| --- | --- | --- |
| **Spring Security 7.0+ — Servlet HttpSecurity** | **Yes**, per CsrfConfigurer.spa() API | Use **.csrf(csrf -> csrf.spa())** |
| **Spring Security 6.5 / 6.x — Servlet HttpSecurity** | **Method does not exist** | Configure cookie repository + SPA request handler manually |
| **Spring Security 7.x — Reactive ServerHttpSecurity** | **Does not use Servlet's CsrfConfigurer.spa() API** | Configure WebFlux CSRF with dedicated **Server...** classes |
| **API with no browser-managed credentials, Bearer header only** | API may compile, yet the preset is not the right default | Evaluate CSRF by auth path; do not enable the preset merely because the app is an SPA |

**Do not confuse Spring Boot versions with Spring Security versions.** Projects may manage dependencies via the Spring Boot BOM or custom overrides. When following an example, check **the actual resolved version of spring-security-config**, rather than relying on IDE guesses or online articles.

How to check the dependency in a project (commands for learners to run optionally, not a mandatory step of the lesson):

~~~bash
# Maven (some projects use Maven Wrapper):
./mvnw dependency:tree -Dincludes=org.springframework.security:spring-security-config

# Gradle:
./gradlew dependencyInsight --dependency spring-security-config --configuration runtimeClasspath
~~~

In your IDE, inspect the JavaDoc of **org.springframework.security.config.annotation.web.configurers.CsrfConfigurer**. If **spa()** is absent on 6.x, that is a version API boundary, not a Kotlin/Java import mistake or missing feature flag.

### 1.1. Quick Conclusion When Seeing a Compile Error

~~~text
Cannot resolve method 'spa' in 'CsrfConfigurer'
~~~

Check the dependency version. Do not fix it by disabling CSRF, adding an unverified extension method, or mixing Spring Security 6 and 7 jars. The two right paths are **using a version that truly supports it** when your project is ready and compatible to upgrade, or **staying on the current version and writing the manual equivalent**.

## 2. Why Does an SPA Need Dedicated Configuration?

For APIs authenticating via session cookies or JWT cookies, the browser can automatically attach cookies to authenticated requests. CSRF exploits the gap between requests **carrying valid credentials** and requests **intentionally initiated by the user**.

Spring Security can require a token on unsafe methods. Frontends commonly send:

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...; XSRF-TOKEN=raw-value
X-XSRF-TOKEN: raw-value
Content-Type: application/json

{"notifications":true}
~~~

In this model:

- **JSESSIONID** or another auth cookie establishes identity/session and is sent automatically by the browser; auth cookies should remain **HttpOnly**.
- **XSRF-TOKEN** is the server-issued CSRF cookie. When the SPA needs to read it directly, this cookie must be **JavaScript-readable**, typically via **HttpOnly=false**.
- **X-XSRF-TOKEN** is the header actively added by JavaScript with the raw value read from the cookie.
- **CsrfFilter** compares the client-submitted value against the repository token before letting business logic proceed when valid.

An attack page can trigger a form POST carrying browser-attached cookies, yet cannot arbitrarily read the app's host-only CSRF cookie or attach a custom header containing the token. Thus, **having the CSRF cookie alone** on a request is never sufficient proof. Spring Security requires a valid **header or form parameter**.

### 2.1. The XOR Masking and BREACH Issue

Starting in Spring Security 6, the default Servlet request handler normally uses **XorCsrfTokenRequestAttributeHandler**. When exposing the CSRF token on a request attribute for HTML embedding, the handler can **mask** the value randomly to mitigate a response-compression leak class (BREACH).

There are two value paths:

| Location | Expected Format |
| --- | --- |
| **XSRF-TOKEN** cookie | **Raw token** stored by repository |
| JavaScript reading **document.cookie** | **Raw token** |
| SPA's **X-XSRF-TOKEN** header | **Raw token** if frontend reads from cookie |
| Token in request attribute / template | Can be an **XOR-masked token** |
| Form parameter rendered by template | Can be a **masked token** requiring the XOR handler to decode |

If the request handler attempts to decode a **raw header** as an XOR-masked token, POST requests can fail with **403 InvalidCsrfTokenException**, even though cookie and header strings look identical.

Spring Security 7's SPA preset aims to combine both paths: **raw headers from the SPA** and **masked tokens rendered into HTML**.

### 2.2. Tokens May Be Cleared After Login/Logout

In Servlet, **CsrfAuthenticationStrategy** and **CsrfLogoutHandler** can clear the active token upon successful login or logout. The old XSRF cookie may be deleted/expired, and a fresh token does not necessarily appear in the authentication response itself.

The SPA should run a **fresh token GET/bootstrap flow after authentication events** before sending the next POST. The **spa()** preset sets up token handling suited for SPAs, yet **does not manage login/logout state on the client**, implement UI retries, or synchronize tabs.

## 3. What Does CsrfConfigurer.spa() Actually Do?

According to the **CsrfConfigurer.spa()** JavaDoc on the 7.x line, this method configures:

- **CookieCsrfTokenRepository.withHttpOnlyFalse()** — stores the token in a cookie readable by JavaScript;
- an **SPA-specific CsrfTokenRequestHandler** — accepts the actual token value from headers instead of always assuming an encoded/masked representation;
- returns the **CsrfConfigurer** itself so configuration can continue chaining if needed.

The implementation in Spring Security 7 coordinates **CsrfTokenRequestAttributeHandler** (plain) and **XorCsrfTokenRequestAttributeHandler** (XOR). Values from headers resolve through the plain path; non-header tokens can pass through the XOR path. The built-in SPA handler also adjusts deferred token loading so the cookie is supplied properly for SPA flows.

Crucially: **CsrfConfigurer.spa() is not a public class named SpaCsrfTokenRequestHandler that learners can import across every version.** In the referenced 7.x implementation, the handler is used internally by CsrfConfigurer. On 6.x, write your own custom class; do not attempt to import a package-private 7.x class.

### 3.1. What spa() Does Not Do

| Task | Handled by spa()? | Who Must Handle It? |
| --- | --- | --- |
| Select cookie CSRF repo and request handler for Servlet SPA | **Yes** | Spring Security 7 preset |
| Keep CsrfFilter verifying POST/PATCH/DELETE | **Yes**, in standard CSRF configuration | Spring Security filter chain |
| Account creation, login, and logout | **No** | Authentication and logout configuration |
| Endpoint access permissions or roles | **No** | Authorization rules |
| Automatic CORS allowlist configuration | **No** | Servlet CORS and browser policies |
| Turning a host-only API cookie into one readable from an SPA subdomain | **No** | Origin design, cookie scope, or JSON endpoint |
| Resyncing tokens after login/logout in JavaScript | **No** | SPA state/service and bootstrap |
| Preventing XSS, cookie injection, and all BREACH variants | **No** | Defense in depth, CSP, HTTPS, cookie policies |
| Changing a Bearer-only auth path into cookie sessions | **No** | Authentication design |
| Applying directly to WebFlux | **No** | Dedicated ServerHttpSecurity/Reactive handlers |

**Enabling the preset does not remove the need for threat modeling.** If the backend accepts auth cookies, CSRF must be protected; if the backend only accepts JS-attached Bearer headers, the assessment differs.

## 4. Minimal Spring Security 7.x Servlet Configuration

On **Spring Security 7.0+**, HttpSecurity supports:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf.spa())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
~~~

**How to read this example:**

1. **csrf.spa()** is a member of **CsrfConfigurer** received by the **HttpSecurity.csrf(...)** lambda.
2. **/api/csrf** is **permitAll** so the SPA can fetch a token before login and after logout, yet **permitAll does not disable CsrfFilter**.
3. **formLogin** and **logout** merely illustrate a cookie/session web app. For JSON login APIs or OAuth/OIDC, configure your actual authentication mechanism.
4. Endpoints under **/api/** require authentication and still need business-level authorization; this example does not replace granular authorization rules.
5. In systems with multiple SecurityFilterChains, verify GET /api/csrf and protected POSTs share compatible CSRF configurations.

**Do not run this snippet on Spring Security 6.x.** On 6.x, the missing spa() method error is expected per API; see the manual fallback configuration below.

### 4.1. When Customizing the CSRF Cookie

If the app needs **Secure, SameSite, Path** tailored for HTTPS production, create a custom repository and pass it to CsrfConfigurer. Understand the **call order**: **spa() sets default repository/handler**, so calling **csrfTokenRepository(...) after spa()** replaces the repository while keeping the SPA request handler.

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieCustomizer(cookie -> cookie
    .secure(true)
    .sameSite("Lax")
    .path("/")
);

// Inside HttpSecurity; Spring Security 7.x:
http.csrf(csrf -> csrf
    .spa()
    .csrfTokenRepository(repository)
);
~~~

This is an **alternative variant** replacing section 4's `.csrf(csrf -> csrf.spa())` line—do not stack both. When replacing the repository, preserve the **XSRF-TOKEN cookie → X-XSRF-TOKEN raw header** contract. If switching to a session repository or a different header name, update the frontend and tests accordingly.

**Never set HttpOnly=true** on the XSRF cookie itself if JavaScript is required to read it. Authentication cookies JSESSIONID/JWT must still be configured **HttpOnly** independently. Secure cookies only work over secure connections per browser policy; prefer local HTTPS over weakening production security.

### 4.2. Protecting Session Cookies Separately

In session-based Servlet applications, Spring Boot offers session cookie configuration properties depending on your Boot version:

~~~properties
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
~~~

These properties configure the **session cookie** and do not replace CookieCsrfTokenRepository's **XSRF-TOKEN** cookie setup. If the application issues its own JWT cookie, configure HttpOnly/Secure/SameSite directly on that JWT cookie.

**A CSRF token grants no permissions:** a browser sending a valid CSRF token while missing a session or write permission must still be rejected.

## 5. Same-Origin Frontend Flow Using the Preset

Suppose the SPA is served at **https://app.example.com** and the API lives under the same origin. The browser receives **XSRF-TOKEN** issued by Spring Security, JavaScript reads it, and attaches the header on unsafe requests.

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as JavaScript SPA
    participant B as Browser cookie jar
    participant S as Spring Security Servlet
    participant API as API Controller
    SPA->>S: GET /api/csrf
    S->>S: spa() uses cookie CSRF repo + SPA handler
    S-->>B: Set-Cookie XSRF-TOKEN=raw
    B-->>SPA: document.cookie has raw XSRF token
    SPA->>S: POST /api/profile + Cookie + X-XSRF-TOKEN=raw
    S->>S: Handler reads raw header and CsrfFilter matches
    alt Valid CSRF, user authorized
        S->>API: Allow controller execution
        API-->>SPA: Business response
    else Missing or invalid token
        S-->>SPA: Typically 403
    end
~~~

### 5.1. Controlled Bootstrap GET Endpoint

Even when the preset loads tokens for SPAs, a **GET /api/csrf** endpoint lets the UI proactively initialize or refresh the token, especially after login/logout.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SpaCsrfBootstrapController {

    @GetMapping("/api/csrf")
    ResponseEntity<Void> bootstrap(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException("CSRF filter not configured");
        }

        token.getToken(); // Ensure the token is accessed.
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

The endpoint returns **204 No Content** because the SPA reads the raw token from the cookie rather than a masked token from JSON. Do not check only for 204; the browser must also receive **Set-Cookie**, and the frontend page must sit within the matching **Domain/Path** scope to read it.

**Why not return the request attribute token via JSON here?** The SPA preset handles cookie-sourced headers as **raw tokens**, whereas the token exposed in the request attribute may be **XOR-masked**. If the frontend grabs a masked token from JSON and sends it in a header that the backend treats as raw, **InvalidCsrfTokenException** occurs. Pick one clear contract without mixing sources.

### 5.2. JavaScript Reading the Cookie

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const match = document.cookie
    .split("; ")
    .find(value => value.startsWith(prefix));

  return match ? decodeURIComponent(match.slice(prefix.length)) : null;
}

async function bootstrapXsrf() {
  const response = await fetch("/api/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("CSRF bootstrap failed: " + response.status);
  }

  const value = readCookie("XSRF-TOKEN");
  if (!value) {
    throw new Error("XSRF cookie was not created or is not readable");
  }
  return value;
}
~~~

**Never log token values** or put them in URLs. Cookie reading is performed by JS; **HttpOnly JSESSIONID** will not show up in document.cookie, yet the browser still sends it automatically on matching requests.

### 5.3. Sending POST Requests with the Raw Token

~~~javascript
async function saveProfile(profile) {
  const token = readCookie("XSRF-TOKEN") || await bootstrapXsrf();

  const response = await fetch("/api/profile", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify(profile)
  });

  if (response.status === 403) {
    // 403 may stem from CSRF or permissions; do not auto-replay PATCH.
    throw new Error("Forbidden; inspect CSRF and authorization");
  }
  if (!response.ok) {
    throw new Error("Update failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

With React, Vue, Angular, or Axios, you can centralize this logic into an HTTP service/interceptor. Only attach this header when calling **trusted backends**; never send tokens to origins outside your API allowlist. Some automatic clients only add the XSRF header on relative/same-origin URLs; inspect actual requests in DevTools rather than guessing from config.

## 6. Refreshing the XSRF Token After Login and Logout

### 6.1. After Successful Login

With Spring Security Servlet, **CsrfAuthenticationStrategy** may clear the pre-login token. A new token is created/loaded according to the request handler and repository; do not assume the login response always pre-issues a fresh cookie.

Correct flow:

~~~text
Open SPA → GET /api/csrf → XSRF token A
POST /login with session cookie and X-XSRF-TOKEN: A
Backend authenticates successfully → session/cookie may change, A may be cleared
GET /api/csrf with active session cookie → XSRF token B
POST /api/profile with X-XSRF-TOKEN: B
~~~

The frontend must **wait for the backend to confirm login truly succeeded**. With default formLogin redirects, a final 200 Fetch status might just be an HTML page after redirect rather than proof of login success. Custom JSON logins need explicit response/error contracts.

### 6.2. After Successful Logout

~~~text
POST /logout using currently valid XSRF token B and session cookie
Backend logs out successfully → old token/cookie may be cleared
SPA clears tokens/cache belonging to the authenticated session
GET /api/csrf in new anonymous state → XSRF token C if needed
~~~

**Do not clear the XSRF token before sending POST logout** if logout is also protected by CsrfFilter. Never use GET for side-effecting logout merely for SPA convenience.

### 6.3. An Anonymous Session Can Still Have a CSRF Cookie

After logout, Spring Security can issue a fresh anonymous CSRF token to protect login forms or unsafe public endpoints. Therefore, seeing **XSRF-TOKEN** after logout **does not prove the user is still logged in**. Verify SecurityContext/principal and permissions.

### 6.4. Multiple Tabs and Late-Arriving Requests

Browser cookies can be shared across tabs, while JavaScript variables in each tab do not synchronize automatically. An older token GET started before login can return **after** a newer token GET.

To avoid stale tokens overwriting fresh ones:

- Clear cached CSRF tokens once the backend confirms an auth transition.
- Use a **generation/epoch** or AbortController paired with state checks for in-flight bootstrap requests.
- Block new POSTs while login/logout transitions are in progress.
- Across multiple tabs, broadcast an **auth changed** signal over a same-origin channel if needed, without sharing raw token values for notification purposes.
- The server must always verify cookies, CSRF tokens, and permissions rather than trusting client flags.

## 7. Spring Security 6.x Equivalent: Configuring Both Components Manually

**Spring Security 6.5 does not have CsrfConfigurer.spa().** To maintain equivalent protection for a Servlet SPA, configure **CookieCsrfTokenRepository** alongside a **CsrfTokenRequestHandler** that accepts raw tokens in headers and XOR-masked tokens in forms.

### 7.1. Servlet 6.x SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
class LegacySpaSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        return http
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(
                    new LegacySpaCsrfTokenRequestHandler())
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

**LegacySpaCsrfTokenRequestHandler** is an application-written class, not a public framework class present across all versions:

~~~java
import java.util.function.Supplier;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class LegacySpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {

        // Keep XOR masking for request attributes / HTML forms.
        this.xor.handle(request, response, csrfToken);

        // Materialize deferred token so the XSRF cookie is issued when needed.
        csrfToken.get().getToken();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {

        String header = request.getHeader(csrfToken.getHeaderName());

        // Header carries the raw token from JS; form parameters use masked tokens.
        return (StringUtils.hasText(header) ? this.plain : this.xor)
            .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

If you only have JSON APIs, a simpler plain handler is possible, though when embedding tokens into compressed HTML, you must assess BREACH/masking. The combined class above avoids sacrificing masking across the whole application just so the frontend can send raw headers.

### 7.2. Similarities and Differences with the Spring Security 7 Preset

| Aspect | Manual Spring Security 6.x | CsrfConfigurer.spa() in 7.x |
| --- | --- | --- |
| Storing CSRF tokens | CookieCsrfTokenRepository.withHttpOnlyFalse() | JavaScript-readable cookie repository selected by preset |
| Reading SPA raw headers | Plain CsrfTokenRequestAttributeHandler | Handled by built-in SPA handler |
| Handling masked form tokens | XorCsrfTokenRequestAttributeHandler | Handled by built-in SPA handler |
| Deferred loading | Pattern explicitly invoking token supplier | Token loading handled by built-in handler |
| Code to maintain | One custom handler class | No custom class needed for standard cases |
| Authorization, login, and CORS | Still configured separately | Still configured separately |

In the referenced 7.x source, the built-in handler adjusts the XOR handler's request attribute handling to ensure proper token loading; in the 6.x example here, we call **csrfToken.get().getToken()** explicitly. Never treat one version's private implementation details as an immutable public API. Always run regression tests when upgrading.

### 7.3. Do Not Upgrade an Entire Project Just for One Convenience Method

Upgrading from Spring Security 6 to 7 can pull in changes across Spring Framework, Spring Boot, APIs, and test dependencies. Do not force an upgrade if the project is not ready, and never mix 6.x and 7.x jars to make spa() appear. A well-tested manual configuration on your current version remains a sound choice.

## 8. WebFlux: ServerHttpSecurity Does Not Use the Servlet spa() DSL

**CsrfConfigurer.spa() belongs to Servlet HttpSecurity.** Reactive uses dedicated **ServerHttpSecurity**, **SecurityWebFilterChain**, **ServerCsrfTokenRepository**, and **ServerCsrfTokenRequestHandler**. Never copy the Servlet call directly into WebFlux configuration:

~~~java
// DO NOT use this snippet as a ServerHttpSecurity example:
http.csrf(csrf -> csrf.spa());
~~~

For a same-origin WebFlux JSON API where the SPA reads the raw XSRF cookie, reference configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

@Bean
SecurityWebFilterChain reactiveApiSecurity(ServerHttpSecurity http) {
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

This is the **raw token variant**, not a full copy of every behavior of Servlet 7's SPA handler. If the same app also has HTML forms needing XOR masking, build and test a matching Reactive request handler rather than bringing HttpServletRequest into WebFlux.

### 8.1. Reactive Bootstrap with Mono<CsrfToken>

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveXsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Void>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(
                new IllegalStateException("CSRF filter not configured"));
        }

        return tokenMono.map(token -> {
            token.getToken();
            return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore())
                .build();
        });
    }
}
~~~

Never call **block()** in a WebFlux controller. The pipeline must subscribe to the Mono for the token to be loaded/created. Reactive authentication, logout, WebSession, and cookies must be verified with real Reactive flows; do not assume Servlet strategies/logout handlers run on this stack.

## 9. When SPA and API Are Cross-Origin: The Preset Does Not Widen Cookie Scope

For example, SPA at **https://app.example.com** and API at **https://api.example.com**. A host-only **XSRF-TOKEN** cookie issued by the API for api.example.com will **not be readable by JavaScript at app.example.com via document.cookie**. Even though both subdomains are usually same-site, they are cross-origin, and cross-origin Fetch requires **credentials: "include"** to send cookies.

~~~javascript
const response = await fetch("https://api.example.com/api/csrf", {
  credentials: "include",
  cache: "no-store"
});
// credentials=include does not grant JavaScript read access to host-only cookies
// belonging to api.example.com via document.cookie on app.example.com.
~~~

**spa() does not alter browser cookie rules.** Evaluate three options:

| Solution | Benefit | What Must Be Controlled |
| --- | --- | --- |
| Reverse proxy/BFF so SPA and API share one origin | Keeps host-only cookies, avoids complex CORS | Protect browser → BFF boundary and permissions |
| GET /api/csrf returns JSON token to trusted origin | Cross-origin SPA reads response via CORS | Handler must accept **the exact JSON token format** (raw or XOR-masked) |
| Set Domain=example.com on XSRF cookie | JS on another subdomain can read the cookie | Cookie injection and leakage risks on untrusted subdomains |

**Avoid mixing contracts:** If GET JSON returns an XOR-masked token from the request attribute while the SPA handler parses header tokens as raw, POSTs can fail with **InvalidCsrfTokenException**. When choosing JSON, align repository and request handler with the returned format; do not assume spa() accepts every representation automatically.

### 9.1. Servlet CORS Allowlist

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
        "Content-Type", "X-XSRF-TOKEN", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

In HttpSecurity, add **.cors(Customizer.withDefaults())** so preflight executes in proper order. WebFlux needs Reactive CORS from its corresponding packages.

Never combine wildcard Origin with credentials. Custom headers like **X-XSRF-TOKEN** usually cause browsers to send cross-origin OPTIONS preflight requests. CORS prevents unauthorized JavaScript from reading responses, yet **does not replace CsrfFilter** for cookie-bearing forged requests.

**SameSite, Secure, Domain/Path, third-party cookies, and Fetch credentials** still determine whether cookies are sent/stored. Setting HttpOnly=false on XSRF does not alter read restrictions on HttpOnly session cookies.

## 10. Security Limits and Supplementary Defenses

### 10.1. XSS

In the cookie-reading SPA CSRF model, **XSRF-TOKEN lacks HttpOnly** so legitimate JavaScript can retrieve it. XSS scripts running on the same origin can also read it or invoke APIs using browser-sent HttpOnly login cookies.

Therefore, prevent XSS independently: context-aware output encoding, avoiding DOM injection, restricting third-party scripts, and configuring a strong **CSP**. spa() does not make XSS disappear.

### 10.2. Cookie Injection and Double-Submit

CookieCsrfTokenRepository uses cookies as the token source. An untrusted subdomain can create cookie injection risks if the cookie sets an overly broad Domain or the system allows duplicate-named cookies across scopes.

Mitigations:

- Prefer **host-only** cookies, avoiding shared Domains.
- Use **Secure** and production HTTPS/HSTS.
- Consider the **__Host-** prefix when cookies meet Secure, Path=/, and no-Domain requirements; keep frontend/repository names aligned.
- Govern subdomains and any endpoints capable of setting Set-Cookie.
- For high-assurance needs, consider a **signed double-submit token** cryptographically bound to the session or a stateful synchronizer token.
- Use Origin/Referer or Fetch Metadata as an auxiliary layer under a clear policy.

**XOR masking mitigates BREACH, not HMAC signing.** Nor should spa() be treated as a cure for every cookie-injection variant.

### 10.3. Stateless and Bearer-Only

If an API only accepts **Authorization: Bearer** actively sent by the frontend, with no cookie/Basic/SSO browser-managed credential fallback, traditional browser CSRF is generally not the main threat on those routes. Do not enable the cookie preset simply because the frontend uses React or Angular.

If a stateless API authenticates via a **JWT cookie**, a cookie-based gateway/BFF, or cookie-based refresh/logout endpoints, you must still assess CSRF along the actual authentication path.

## 11. Testing Servlet on 7.x with MockMvc

Good tests verify not only that the app emits a cookie, but prove that **an auto-sent cookie alone is insufficient** to bypass CSRF, while a **valid raw header** is resolved and matched by the request handler. Meanwhile, the server must still check user identity and permissions.

### 11.1. Testing Bootstrap GET and Missing/Invalid/Valid Header POSTs

Assuming the app uses **csrf.spa()**, implements **GET /api/csrf** returning 204 as in section 5, exposes **POST /api/preferences** accepting JSON and returning 2xx for valid payloads, and includes **spring-security-test**.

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
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

class SpaCsrfFilterTests {

    // Project must configure MockMvc wired with Spring Security filters via test config.
    @Autowired MockMvc mvc;

    @Test
    void rawHeaderIsRequiredInAdditionToCsrfCookie() throws Exception {
        MvcResult start = mvc.perform(get("/api/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        Cookie xsrf = start.getResponse().getCookie("XSRF-TOKEN");
        assertNotNull(xsrf, "Expected XSRF cookie after bootstrap");
        assertFalse(xsrf.isHttpOnly(), "SPA must read this CSRF cookie");

        // Browser has XSRF cookie yet client did not actively send the header.
        mvc.perform(post("/api/preferences")
                .with(user("alice"))
                .cookie(xsrf)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"notifications\":true}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/preferences")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", "incorrect")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"notifications\":true}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/preferences")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", xsrf.getValue())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"notifications\":true}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

This is an **illustrative integration test snippet**, requiring your project's Boot/Framework test configuration to create and inject a **MockMvc** wired with SecurityFilterChain. It also assumes the POST endpoint exists and permits valid operations. **user("alice")** mocks a principal and does not validate real authentication/session cookies.

Also assert that **data remains unchanged** on 403; checking status codes alone is insufficient if side effects occurred before rejection.

### 11.2. Testing Masked-Token HTML Forms

If the app also uses Thymeleaf/JSP:

1. GET the form page containing the hidden **_csrf** input using the request attribute token.
2. Keep the same browser's XSRF cookie.
3. POST the form with the masked token in the **_csrf** parameter and no X-XSRF-TOKEN header.
4. Expect the CSRF filter to decode the token via the XOR branch and let valid requests proceed.
5. POST the form with a wrong token: must be rejected.
6. Try attaching a mismatched raw header to the form request: the handler may pick the header branch and reject even when the masked parameter is valid.

The last step proves **header/parameter precedence is part of the contract**. Never let an interceptor attach a broken XSRF header to every HTML form.

### 11.3. Testing Login/Logout with Real Cookies

Test using an HTTP client or browser maintaining a cookie jar:

~~~text
GET /api/csrf anonymous → XSRF cookie token A
POST /login + A → real authentication succeeds
GET /api/csrf authenticated → XSRF cookie token B
POST /api/preferences + B → processed when authorized
POST /logout + B → real logout
GET /api/csrf anonymous → XSRF cookie token C if needed
POST /api/preferences anonymous + C → still unauthorized
~~~

With standard authentication/logout strategies, old tokens may be cleared and need re-bootstrapping. Never assert strings A, B, C are **always distinct** across every implementation; verify repository state, request success/failure, and the active principal.

### 11.4. WebFlux Needs Dedicated Tests, Not MockMvc

Reactive uses WebTestClient and **spring-security-test** helpers:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; webTestClient wired with SecurityWebFilterChain.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/preferences")
    .bodyValue(Map.of("notifications", true))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/preferences")
    .bodyValue(Map.of("notifications", true))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Declare **java.util.Map**, WebTestClient, and the corresponding handler. **mockUser()** and **csrf()** only test the filter at the test-helper level; to prove **CookieServerCsrfTokenRepository** works, run integration tests doing bootstrap GET and POST with real cookies and raw headers.

## 12. Pre-Deployment Acceptance and Regression Matrix

| Case | Expected Result |
| --- | --- |
| Spring Security 7.0+ Servlet using csrf.spa() | Code compiles with the right spring-security-config version |
| Spring Security 6.5 Servlet using csrf.spa() | Error because method does not exist yet; use manual configuration |
| WebFlux calling Servlet's CsrfConfigurer.spa() | Switch to ServerHttpSecurity and Reactive request handlers |
| Bootstrap GET when XSRF cookie does not yet exist | Cookie is issued once token is materialized |
| Same-origin SPA reads XSRF-TOKEN | JavaScript reads token cookie intentionally configured with HttpOnly=false |
| JSESSIONID has HttpOnly | JavaScript cannot directly read login cookie value |
| POST carries only session and XSRF cookies, missing header | CSRF filter blocks, data unchanged |
| POST with mismatched raw header | Rejected |
| POST with matching raw header and valid session/permissions | Passes CSRF and business logic can run |
| POST with matching raw header yet insufficient permissions | Rejected by authorization |
| HTML form sends masked _csrf parameter | XOR handler resolves when configured properly |
| SPA sends masked JSON to handler expecting raw header | Must not be accepted by default; fix contract |
| Successful login invalidates old token | SPA bootstraps new token before POST |
| Successful logout then continuing anonymously | Fresh CSRF token if needed, old user privileges gone |
| Cross-origin request with custom header | Preflight must be allowed by CORS for exact origin/method/header |
| SPA on another subdomain reading host-only API cookie | Unreadable; design BFF/JSON contract |
| Session timeout or multi-tab auth change | Never auto-replay unsafe write requests; synchronize state |
| Untrusted subdomain can inject cookies | Assess cookie scope, signed double-submit, and subdomains |

**Do not treat a successful curl command as proof that browsers will always succeed.** Browsers enforce cookie policies, SameSite, and CORS; command-line HTTP clients do not simulate all of those mechanisms automatically.

## 13. Common Errors and How to Diagnose Them

### “Cannot resolve method spa()”

Check which jar the IDE resolves **CsrfConfigurer** from. Official JavaDoc states **Since: 7.0**, so it does not exist in Spring Security 6.5. Never disable CSRF to fix a compile error; use manual configuration or plan a full-stack upgrade.

### “Compiles on 7.x yet throws NoSuchMethodError at runtime”

Inspect **spring-security-config** dependencies at **runtime**, especially if the project overrides the BOM or leaves old 6.x jars on the classpath. Align all Spring Security modules instead of mixing versions just to call spa().

### “Used spa(), yet POST still returns 403”

Check in sequence: whether bootstrap GET issued a token, whether the XSRF cookie is in scope, whether the frontend attaches raw **X-XSRF-TOKEN**, whether cookies/tokens were cleared after login/logout, and which SecurityFilterChain actually handles the POST. 403 can also indicate missing permissions, not just CSRF.

### “Called spa() then customized csrfTokenRequestHandler, and raw tokens stopped working”

Setter calls **after the preset** can overwrite the built-in request handler. Verify whether the final handler expects raw cookie tokens or masked JSON. Keep one consistent contract and re-run tests.

### “GET /api/csrf succeeds, yet document.cookie lacks XSRF-TOKEN”

Check hostname, Path, Domain, Secure, HttpOnly, and whether **Set-Cookie** issued the cookie. If SPA and API are on two subdomains, the API's host-only cookie is hidden from document.cookie on the SPA. Adding credentials include does not cross that boundary.

### “After login/logout, the first POST fails, then F5 fixes it”

The old token may have been cleared and the SPA did not bootstrap a fresh token, or the POST ran before the browser applied the new cookie. Call token GET after the backend confirms the auth transition, wait for completion, and only then allow writes.

### “Angular/Axios has the cookie on production, yet no XSRF header”

Check cookie/header names, whether request URLs are relative or absolute, whether they are cross-origin, your HTTP client version's interceptor rules, and CORS preflight. Never widen Domain or reflect Origins arbitrarily just to work around HTTP client behavior.

### “With CSP/HSTS/SameSite/HTTP firewall in place, is CSRF still needed?”

These mechanisms address different concerns: **CSP** lowers malicious script risk, **HSTS** improves HTTPS transport enforcement, **SameSite** restricts many auto-sent cookie scenarios, **HTTP firewall** drops anomalous requests, and **CORS** governs cross-origin scripts. They **do not** replace proving a valid CSRF token when an API accepts auth cookies.

## 14. Process for Migrating from 6.x Configuration to 7.x spa()

A project with a custom 6.x SPA request handler should upgrade methodically rather than just deleting a class and swapping in one line:

1. **Pin dependency versions** for Spring Security, Framework, Boot, and spring-security-test.
2. **Document current cookies and headers**: XSRF-TOKEN, X-XSRF-TOKEN, HttpOnly, Secure, SameSite, Domain, Path, and token lifecycle.
3. **Verify the threat model**: browser cookie-auth vs. Bearer-only; same-origin vs. cross-origin SPA.
4. **Update configuration** to **csrf.spa()** on 7.x; customize the repository only with good reason and verify method call order.
5. **Verify bootstrap GET** initially, after login, and after logout.
6. **Verify the raw-header contract** with real Fetch/Angular/Axios calls.
7. **Test HTML forms if present** to ensure masked parameters are still accepted.
8. **Run the regression matrix** covering CSRF, authentication, authorization, CORS, cookie policies, and unchanged data when requests are rejected.
9. **Monitor deployment safely** via exception types/statuses/correlation IDs, never logging CSRF tokens or session IDs.

Across version upgrades, masked token representations may differ; do not diagnose solely by comparing strings. Focus on **repository, request handler, cookies, and the actual token value sent by the client**.

## 15. Practice Scenarios and Conclusion

**Scenario A — A Spring Security 6.5 project uses the csrf.spa() example.** IDE reports a missing method.  
**Conclusion:** Expected for the 6.5 API. Use manual repository + custom handler configuration or plan an upgrade.

**Scenario B — Spring Security 7.x Servlet, same-origin SPA.** XSRF cookie is issued, yet POST lacks the header.  
**Conclusion:** Browser-auto-sent cookies are insufficient. The SPA must read the raw token and add **X-XSRF-TOKEN**.

**Scenario C — SPA at app.example.com, API at api.example.com.** API issues a host-only cookie that SPA JavaScript cannot read.  
**Conclusion:** spa() does not break cookie boundaries. Prefer a same-origin BFF or JSON GET with CORS and a matching request handler.

**Scenario D — HTML forms and SPA in the same app.** Forms submit a masked parameter; the SPA sends a raw header.  
**Conclusion:** The SPA handler resolves both paths; test both and avoid letting interceptors attach out-of-sync headers.

**Scenario E — System overrides the CSRF repository after spa().** Frontend still expects the XSRF cookie, yet the new repository stores tokens in the session.  
**Conclusion:** The contract changed; redesign the token source and handler rather than assuming the preset stays intact after overriding.

### Principles to Remember

1. **CsrfConfigurer.spa() is available starting in Spring Security 7.0 on Servlet HttpSecurity.**
2. **The preset selects a JavaScript-readable CSRF cookie and SPA request handler**, without adding JS interceptors or replacing authentication/CORS.
3. **Raw XSRF cookie → raw X-XSRF-TOKEN header**, while HTML forms can continue using XOR-masked tokens.
4. **The 6.x line needs a manual custom handler** or another suitable CSRF design—never disable protection just because a method is absent.
5. **WebFlux uses dedicated Server... APIs**; never copy Servlet csrf.spa().
6. **Login/logout and deferred tokens require bootstrapping/refreshing tokens** against the active cookie/session.
7. **CORS, SameSite, Secure, Domain/Path, and CSP/HSTS** add defense layers without replacing CsrfFilter.
8. **Test real requests and side effects**, not just cookies, status codes, or compilation.

**Conclusion:** Use **csrf.spa()** when your project actually runs on a supported version line **and** your auth/cookie model matches. The benefit of the preset is reducing boilerplate, not replacing an understanding of how tokens are stored, read by JavaScript, resolved by the request handler, and verified by CsrfFilter.

## Official References

- [Spring Security 7.0 — CsrfConfigurer JavaDoc, spa() method marked Since: 7.0](https://docs.spring.io/spring-security/reference/7.0/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html)
- [Spring Security 7.0 — CSRF for Servlet and Single-Page Applications](https://docs.spring.io/spring-security/reference/7.0/servlet/exploits/csrf.html)
- [Spring Security 6.5 — CsrfConfigurer JavaDoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html)
- [Spring Security 6.5 — CSRF and custom request handlers for SPAs](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 7.0 — CSRF in Reactive/WebFlux](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/csrf.html)


