# Configuring Repositories and Request Handlers on Earlier Version Lines

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, integrating a Single-Page Application (SPA) with Spring Security on **version lines that do not yet have the convenience method CsrfConfigurer.spa()** requires configuring two components:

- **CsrfTokenRepository**: where is the CSRF token generated, stored, and loaded?
- **CsrfTokenRequestHandler**: how is the token placed into request attributes and how does the server read the token value sent by the frontend?

Especially starting in **Spring Security 6.0**, **deferred CSRF tokens** and **XOR masking** are enabled by default in Servlet. If the frontend reads the **raw token from the XSRF-TOKEN cookie** while the request handler treats the header value as an **XOR-masked token**, POSTs can return **403 Forbidden** even when the cookie and header look identical.

This lesson guides manual configuration on **Servlet**, compares **HttpSession vs. cookie repositories**, shows the corresponding **Reactive/WebFlux** implementation, tests missing/invalid/valid tokens, and diagnoses conflicts involving CORS, SameSite, security headers, CSP, HSTS, the HTTP firewall, XSS, and session lifecycles.

After this lesson, learners will be able to:

1. Explain the responsibilities of the repository, request handler, and CsrfFilter without conflating them.
2. Distinguish key changes when upgrading from **Spring Security 5.8 to 6.x**.
3. Configure **CookieCsrfTokenRepository.withHttpOnlyFalse()** alongside a combined handler for raw headers and masked forms.
4. Use **HttpSessionCsrfTokenRepository + GET JSON** when you do not want JavaScript reading a CSRF cookie.
5. Materialize CSRF tokens during SPA bootstrap and refresh them after login/logout.
6. Configure WebFlux via **CookieServerCsrfTokenRepository** and Reactive handlers without using Servlet classes.
7. Design tests proving requests are rejected before business logic mutates data.

## 1. Identify Your Version Line and Stack

Before copying a configuration, check the resolved **spring-security-config** version and whether your application runs on **Servlet or WebFlux**.

| Version | Servlet Configuration | WebFlux | Key Changes |
| --- | --- | --- | --- |
| **Spring Security 5.8** | Transitional CSRF repository and request handler APIs | Corresponding Server CSRF request handlers exist | Preparing for 6.x; watch Servlet namespace when on Boot 2 |
| **Spring Security 6.0–6.5** | HttpSecurity.csrf(...), CookieCsrfTokenRepository, CsrfTokenRequestHandler | ServerHttpSecurity.csrf(...), CookieServerCsrfTokenRepository, ServerCsrfTokenRequestHandler | Default deferred tokens and XOR masking create special requirements for SPAs |
| **Spring Security 7.0+ — Servlet** | Has convenience API **CsrfConfigurer.spa()** | Do not assume the same API on ServerHttpSecurity | Can use the preset when architecture fits |

**Servlet Java samples in this lesson target Spring Boot 3, Spring Security 6.x, Java 17+**, using classes from **jakarta.servlet**. For **Spring Security 5.8 / Spring Boot 2** apps, verify **javax.servlet** imports and exact APIs for your version; never copy Jakarta classes verbatim.

Inspect project dependencies with:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.security:spring-security-config

./gradlew dependencyInsight --dependency spring-security-config --configuration runtimeClasspath
~~~

**CsrfConfigurer.spa() appeared in Spring Security 7.0 (Servlet).** On 6.x, a missing-method error is normal; do not disable CSRF—configure the repository and handler manually instead.

## 2. Three Responsibilities in the CSRF Protection Flow

**CsrfFilter** in Servlet processes requests along this cycle:

1. The repository creates a **DeferredCsrfToken**, representing an expected token whose loading can be deferred.
2. The handler exposes the token in a request attribute, such as **_csrf**, for controllers or views.
3. For protected HTTP methods, CsrfFilter loads the expected token from the repository.
4. The handler resolves the actual token sent by the client via header or form parameter.
5. CsrfFilter compares expected and actual tokens; missing or wrong tokens are rejected, typically **403**.

~~~mermaid
flowchart TD
    A["Request enters Spring Security"] --> B["CsrfFilter"]
    B --> C["CsrfTokenRepository supplies expected token"]
    C --> D["CsrfTokenRequestHandler.handle"]
    D --> E{"HTTP method requires CSRF?"}
    E -->|GET/HEAD/OPTIONS/TRACE usually no| F["Request continues"]
    E -->|POST/PUT/PATCH/DELETE| G["Repository loads expected token"]
    G --> H["Handler.resolveCsrfTokenValue reads actual token"]
    H --> I{"Actual token valid?"}
    I -->|Yes| J["Proceed to authentication, authorization, and controller"]
    I -->|No| K["AccessDenied, typically 403"]
~~~

A valid CSRF token **does not grant login privileges**; requests still need authentication, authorization, and validation. A valid authentication cookie **does not exempt** CSRF if the browser can send credentials automatically.

### 2.1. Repositories and Request Handlers Have Different Jobs

| Component | Responsibility | Example |
| --- | --- | --- |
| **HttpSessionCsrfTokenRepository** | Stores raw expected token in HttpSession | Token bound to backend session |
| **CookieCsrfTokenRepository** | Stores raw expected token in a cookie | XSRF-TOKEN cookie |
| **CsrfTokenRequestAttributeHandler** | Exposes and reads plain tokens | Raw header from SPA |
| **XorCsrfTokenRequestAttributeHandler** | Masks tokens on request attributes, unmasks on receipt | SSR form with hidden _csrf |
| **CsrfFilter** | Verifies actual against expected per config | Missing/invalid token POSTs rejected |

The repository **does not know whether tokens are rendered raw or masked in HTML**. That belongs to the request handler.

### 2.2. Raw Cookies and XOR-Masked Tokens

A response may issue the cookie:

~~~http
HTTP/1.1 204 No Content
Set-Cookie: XSRF-TOKEN=raw-T; Path=/; Secure; SameSite=Lax
~~~

The frontend reads and sends:

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=session-A; XSRF-TOKEN=raw-T
X-XSRF-TOKEN: raw-T
Content-Type: application/json

{"notifications":true}
~~~

Yet the request attribute supplied to views by an XOR handler can be **masked(T, random)** rather than raw-T. The mask can change between two responses even when the raw expected token stays the same. This mitigates the **BREACH response-compression side channel**. It **is not an HMAC**, does not replace HTTPS, and does not stop same-origin XSS.

If the handler decodes a **raw header** as if it were a **masked token**, POSTs can fail with **InvalidCsrfTokenException**. The fix is choosing a handler that understands your client's token format, not disabling CSRF.

## 3. Choosing a Repository Based on Architecture

### 3.1. HttpSessionCsrfTokenRepository — Servlet Default

The token lives in the backend session, and the frontend typically fetches it via HTML forms or a JSON GET endpoint.

~~~java
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

// One Servlet HttpSecurity configuration variant:
.csrf(csrf -> csrf
    .csrfTokenRepository(new HttpSessionCsrfTokenRepository())
)
~~~

A token GET while anonymous may create an HttpSession if the repository needs storage. When the session expires, the old expected token becomes invalid. The frontend must send **the same session cookie** on the token GET and POST; JavaScript never needs to read JSESSIONID, and the session cookie should stay **HttpOnly**.

### 3.2. CookieCsrfTokenRepository — Suited for SPAs Reading XSRF Cookies

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

By convention, the cookie repository uses:

| Item | Value |
| --- | --- |
| CSRF cookie | **XSRF-TOKEN** |
| Header sent by SPA | **X-XSRF-TOKEN** |
| Form parameter | **_csrf** |
| HttpOnly=false | Only on the CSRF cookie in the JS-reading model |
| Login cookie | JSESSIONID/JWT must be configured HttpOnly separately |

Never set **JSESSIONID HttpOnly=false** just so the frontend can grab a CSRF token. Session cookies and CSRF cookies serve entirely different purposes.

### 3.3. Architecture Comparison

| Criterion | Session Repository | Cookie Repository |
| --- | --- | --- |
| Where is expected token stored? | Server HttpSession | Browser-side cookie |
| Where does SPA read token from? | JSON GET or HTML | document.cookie (when permitted) |
| Needs JS-readable CSRF cookie? | No | Yes if SPA reads directly |
| Session synchronization | GET/POST must share JSESSIONID | XSRF cookie must be sent/read properly alongside auth context |
| Main risks to consider | Session timeout, state, JSON token caching | Cookie scope, injection, raw/XOR, subdomains |
| SPA and API on different subdomains | JSON endpoint is usually easier to control | Host-only API cookie cannot be read from SPA page |
| Bearer-only API | Evaluate CSRF per threat model | Never add cookie tokens just because the frontend is an SPA |

**CookieCsrfTokenRepository is not by default a signed double-submit token HMAC-bound to a session/JWT.** For sensitive systems, assess cookie injection and signed tokens or a suitable synchronizer-token design.

## 4. Three Token Handling Styles

In Spring Security 6.x Servlet:

- **CsrfTokenRequestAttributeHandler** accepts plain tokens from headers/forms.
- **XorCsrfTokenRequestAttributeHandler** randomizes tokens placed in request attributes; accepts masked tokens from headers/forms.
- **Custom SPA handler** combines the plain path for **raw X-XSRF-TOKEN headers** and the XOR path for **masked form parameters**.

### 4.1. Request Handler Selection Matrix

| Token Source | How Client Sends It | Backend Must Resolve As |
| --- | --- | --- |
| JS-readable XSRF-TOKEN cookie | Raw header | Plain |
| Thymeleaf/JSP form reading XOR request attribute | Masked _csrf parameter | XOR |
| JSON GET reading token from XOR request attribute | Masked header | XOR |
| JSON GET reading raw token under plain handler | Raw header | Plain |
| Same app has raw-cookie SPA and masked HTML forms | Raw header or masked parameter | Combined handler |

**Never mix masked JSON with a handler that selects plain whenever a header is present.** If JSON returns a masked token and the client puts it in a header, a raw-header SPA handler treats it as raw and the CSRF filter may reject it. Never guess format from token string length.

## 5. Servlet 6.x: Configuring CookieCsrfTokenRepository and a Custom Handler

The sample below targets **Spring Boot 3 / Spring Security 6.x / Java 17+**, assuming a same-origin cookie-authenticated SPA and potentially HTML forms as well.

### 5.1. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
class SpaSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        // Use setCookieCustomizer on 6.x releases that support it.
        // Production requires HTTPS.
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
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
~~~

**Notes:**

- **withHttpOnlyFalse()** only makes the **XSRF-TOKEN cookie** JavaScript-readable; it does not affect auth cookies.
- **Secure=true** is for HTTPS production; plain-HTTP dev environments may not send the cookie. Prefer local HTTPS rather than lowering production security.
- **SameSite=Lax** mitigates some cross-site cases, yet does not replace CSRF protection and does not isolate same-site subdomains.
- **permitAll()** on the token GET does not disable CSRF for POSTs; cookie-based login/logout may still need CSRF tokens.
- With multiple **SecurityFilterChains**, the token GET and protected POSTs must use compatible repositories/handlers; avoid having one chain issue tokens another rejects.
- **formLogin** illustrates a session-cookie flow and does not create a JSON login API automatically. Integrate OAuth/OIDC/JSON login per your real flow.

### 5.2. Request Handler Combining Raw Headers and Masked Forms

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

        // Keep XOR-masked token on the request attribute for HTML.
        this.xor.handle(request, response, csrfToken);

        // Materialize deferred token so a fresh cookie is created when needed.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {

        String header = request.getHeader(csrfToken.getHeaderName());

        // SPA sends raw token via header; SSR forms send masked parameter.
        return (StringUtils.hasText(header) ? this.plain : this.xor)
            .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

**XOR inside handle()** keeps HTML forms using masked tokens, mitigating BREACH risks when tokens appear in compressed responses. **Supplier.get()** forces token loading/creation so the XSRF cookie can be issued after authentication/logout rather than waiting until the first unsafe request.

**resolveCsrfTokenValue()** picks plain when a header value is present, and XOR when the token comes from a form parameter. This policy is intentional: **it does not accept masked JSON tokens in headers via the XOR branch**. If your frontend uses both token styles, standardize the contract rather than guessing formats server-side.

### 5.3. Plain Variant for JSON-Only APIs

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

// REPLACEMENT variant, do not stack on top of the combined handler:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
)
~~~

This variant accepts raw headers; when no HTML containing CSRF tokens is rendered, it can be sufficient. However, **it does not preserve XOR masking on request attributes**. If rendering SSR/HTML with compressed responses, evaluate BREACH risks; do not treat opting out of masking as a universal default.

Not every GET automatically creates the cookie with a plain handler because of **deferred tokens**. You still need a bootstrap endpoint actively reading the token.

## 6. Token Bootstrap with Deferred Loading

In Spring Security 6.x, tokens can load lazily. A **GET /dashboard** request does not necessarily issue a fresh XSRF cookie even when the controller ran normally.

### 6.1. GET /api/csrf for Cookie Repositories

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    @GetMapping("/api/csrf")
    ResponseEntity<Void> csrf(HttpServletRequest request) {
        CsrfToken csrfToken = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (csrfToken == null) {
            throw new IllegalStateException("CSRF filter is not active");
        }

        csrfToken.getToken();
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

When a new token is created, the response may contain:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Set-Cookie: XSRF-TOKEN=...; Path=/; Secure; SameSite=Lax
~~~

**Do not expect Set-Cookie on every GET** once the token cookie already exists. The frontend must verify the cookie is actually within JavaScript-readable scope, not just look at HTTP 204.

### 6.2. JSON GET for Session Repositories

When using HttpSessionCsrfTokenRepository, tokens can be delivered via JSON without creating a separate JS-readable CSRF cookie.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionCsrfController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException("CSRF filter missing");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                token.getHeaderName(), token.getToken()));
    }
}
~~~

**This is an alternative variant—do not deploy two controllers with colliding GET /api/csrf mappings.** When JSON receives a masked token from an XOR handler, the client sends back the exact JSON value in the header and the backend must decode via XOR. Never mix masked-JSON sessions with an SPA handler that treats every header as raw.

## 7. Same-Origin Frontend: Read the Raw XSRF Cookie and Send the Header

### 7.1. Reading the Cookie by Exact Name

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const entry = document.cookie
    .split("; ")
    .find(item => item.startsWith(prefix));

  return entry
    ? decodeURIComponent(entry.slice(prefix.length))
    : null;
}
~~~

Read only **XSRF-TOKEN**. The auth cookie **JSESSIONID** should stay HttpOnly and will not appear in document.cookie; the browser still sends it automatically.

### 7.2. Bootstrapping Without Concurrent GET Races

~~~javascript
let loadingXsrf = null;

async function ensureXsrfToken() {
  const current = readCookie("XSRF-TOKEN");
  if (current) return current;

  if (!loadingXsrf) {
    loadingXsrf = (async () => {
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
        throw new Error("XSRF cookie is missing or unreadable");
      }
      return token;
    })().finally(() => {
      loadingXsrf = null;
    });
  }

  return loadingXsrf;
}

async function updatePreferences(preferences) {
  const token = await ensureXsrfToken();

  const response = await fetch("/api/preferences", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify(preferences)
  });

  if (response.status === 403) {
    throw new Error("Forbidden: check CSRF and authorization");
  }
  if (!response.ok) {
    throw new Error("Update failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

A shared Promise prevents multiple components from launching concurrent bootstrap GETs. An HTTP interceptor can attach the XSRF header on POST/PUT/PATCH/DELETE, yet **only send tokens to trusted backends**.

Never automatically retry write requests simply on 403. The failure may stem from missing permissions, and side-effecting requests require explicit retry/idempotency policies.

### 7.3. After Login/Logout

In Servlet, **CsrfAuthenticationStrategy** and **CsrfLogoutHandler** can clear old tokens. Flow to verify:

~~~text
GET /api/csrf while anonymous → token A
POST /login with token A → login succeeds
GET /api/csrf with new session cookie → token B
POST /api/preferences with token B
POST /logout with token B → logout succeeds
GET /api/csrf in new anonymous state → token C if needed
~~~

**POST login needs the pre-login token; POST logout needs the active pre-logout token.** Only after the backend confirms the event succeeded should the frontend discard old tokens and bootstrap a token matching the new state. Never infer auth success solely from a 200 response after redirects.

## 8. Reactive/WebFlux: Repositories and Handlers Have Separate APIs

WebFlux uses **ServerHttpSecurity**, **SecurityWebFilterChain**, **CsrfWebFilter**, **ServerCsrfTokenRepository**, and **ServerCsrfTokenRequestHandler**; never use Servlet's HttpSecurity/HttpServletRequest directly.

| Concept | Servlet | WebFlux |
| --- | --- | --- |
| Security chain | SecurityFilterChain | SecurityWebFilterChain |
| Cookie repository | CookieCsrfTokenRepository | CookieServerCsrfTokenRepository |
| Session repository | HttpSessionCsrfTokenRepository | WebSessionServerCsrfTokenRepository |
| Plain handler | CsrfTokenRequestAttributeHandler | ServerCsrfTokenRequestAttributeHandler |
| XOR handler | XorCsrfTokenRequestAttributeHandler | XorServerCsrfTokenRequestAttributeHandler |
| Request context | HttpServletRequest | ServerWebExchange |
| Deferred token | Supplier/CsrfToken | Mono<CsrfToken> |
| Testing | MockMvc | WebTestClient |

According to Spring Security Reactive docs, **5.8 defaults to ServerCsrfTokenRequestAttributeHandler**, whereas **6.0+** defaults to **XorServerCsrfTokenRequestAttributeHandler** to protect tokens appearing in responses. Thus WebFlux must also distinguish raw cookies from masked tokens.

### 8.1. JSON-Only WebFlux Using Raw CSRF Cookies

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

@Bean
SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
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
            .anyExchange().permitAll()
        )
        .build();
}
~~~

This is the **plain/raw variant for JSON-only SPAs**. When SSR/HTML forms also require masked tokens, build a combined handler instead of simply turning off XOR masking.

### 8.2. Combined WebFlux Handler

Reactive interfaces allow writing a handler serving both raw headers and XOR parameters:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestHandler;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class ReactiveSpaCsrfTokenRequestHandler
        implements ServerCsrfTokenRequestHandler {

    private final ServerCsrfTokenRequestHandler plain =
        new ServerCsrfTokenRequestAttributeHandler();

    private final ServerCsrfTokenRequestHandler xor =
        new XorServerCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            ServerWebExchange exchange,
            Mono<CsrfToken> csrfToken) {
        // Preserve masked token for HTML/views.
        this.xor.handle(exchange, csrfToken);
    }

    @Override
    public Mono<String> resolveCsrfTokenValue(
            ServerWebExchange exchange,
            CsrfToken csrfToken) {

        String header = exchange.getRequest().getHeaders()
            .getFirst(csrfToken.getHeaderName());

        return (StringUtils.hasText(header) ? this.plain : this.xor)
            .resolveCsrfTokenValue(exchange, csrfToken);
    }
}
~~~

Replace **new ServerCsrfTokenRequestAttributeHandler()** in section 8.1 with **new ReactiveSpaCsrfTokenRequestHandler()** if you need both branches. This pattern **does not subscribe to the Mono inside handle()**; to materialize the token, use the bootstrap endpoint below.

**Never call block() or subscribe() arbitrarily inside filters/handlers** to force token creation; that can trigger side effects outside the Reactive pipeline. Test the APIs of your exact WebFlux version before integrating.

### 8.3. GET /api/csrf in WebFlux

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
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(
                new IllegalStateException("CSRF filter missing"));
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

When the Mono is subscribed in the response pipeline, the repository gets its chance to load/create the token and issue the XSRF cookie as needed. **Never call block() in WebFlux controllers.** Cookies are not necessarily re-emitted once a valid token already exists.

In WebFlux, authentication/logout and WebSession use separate mechanics; do not assume Servlet classes like CsrfAuthenticationStrategy or CsrfLogoutHandler run identically on WebFlux. Test tokens across auth transitions on your real version and flow.

## 9. Cross-Origin SPA: CORS and Cookie Scope

Suppose the SPA is at **https://app.example.com** and the API is at **https://api.example.com**. These are different origins even though they may be same-site. A **host-only** XSRF-TOKEN cookie issued by api.example.com **cannot be read by JavaScript at app.example.com via document.cookie**.

**credentials: include** lets the browser send cookies in cross-origin fetches when policy permits, yet **grants no permission to read another host's host-only cookies**. CORS does not alter document.cookie scope either.

### 9.1. Choosing an Architecture

| Approach | Strengths | Risks to Address |
| --- | --- | --- |
| SPA and API share one origin via BFF/reverse proxy | Host-only cookies and raw headers stay simple | Protect browser–BFF boundary |
| GET /api/csrf returns JSON token via CORS | Cross-origin SPA can read response body | JSON raw/masked format and handler must match |
| Domain cookie shared across subdomains | Readable across multiple subdomains | Cookie injection, untrusted subdomains, wide scope |

When choosing JSON, use **masked JSON + XOR handler** or **raw JSON + plain handler**; never use an SPA handler that treats every header as raw if the JSON response contains a masked token.

### 9.2. Servlet CORS Allowlist for CSRF Headers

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
    cors.setAllowedMethods(List.of(
        "GET", "POST", "PUT", "PATCH", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-XSRF-TOKEN", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

Add **cors(Customizer.withDefaults())** to HttpSecurity and use Reactive CORS if your project is WebFlux. Custom cross-origin headers typically trigger **OPTIONS preflight**; allow exact origins, methods, and headers. Never reflect arbitrary Origins with credentials and never use wildcards.

### 9.3. Cross-Origin JSON Bootstrap

~~~javascript
const API = "https://api.example.com";

async function loadCsrfFromJson() {
  const response = await fetch(API + "/api/csrf", {
    credentials: "include",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("CSRF bootstrap failed");
  return response.json();
}

async function createOrder(order) {
  const csrf = await loadCsrfFromJson();

  return fetch(API + "/api/orders", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(order)
  });
}
~~~

This example requires an actual **JSON GET endpoint** and a backend request handler matching the format returned by that GET. Browsers still enforce Secure, SameSite, Domain/Path, Fetch credentials, and third-party cookie policies. Valid CORS **does not force browsers to store cookies**.

## 10. Cookie Security, XSS, and Supplementary HTTP Defenses

| Mechanism | Role | Limitations |
| --- | --- | --- |
| **HttpOnly** | Prevents scripts from reading auth cookies | Browser still auto-sends cookies; does not stop CSRF alone |
| **Secure, HTTPS/HSTS** | Protects cookie/token transport | Does not prove request intentionality |
| **SameSite** | Restricts many cross-site contexts | Cannot trust every same-site subdomain |
| **Domain/Path** | Scope where cookies are read/sent | Not an XSS defense within the same origin |
| **CORS** | Governs cross-origin responses and preflight | Does not replace CsrfFilter |
| **CSP/output encoding** | Reduces XSS | CSRF tokens do not stop same-origin malicious scripts |
| **HTTP firewall** | Blocks anomalous HTTP requests | Does not verify CSRF tokens |
| **Authentication/authorization** | Verifies identity and permissions | Valid CSRF tokens grant no extra permissions |
| **Cache-Control: no-store** | Prevents shared caching of token responses | Does not replace cookie policies |

### 10.1. XSS

When the XSRF cookie is JavaScript-readable, a same-origin XSS script can read the token and call APIs using HttpOnly session cookies auto-sent by the browser. Prevent XSS via encoding, CSP, DOM sanitization, and restricting untrusted scripts; never treat HttpOnly cookies or XOR masking as an XSS cure.

### 10.2. Cookie Injection and Double-Submit

CookieCsrfTokenRepository does not by default create a **signed double-submit** with an HMAC binding the token to the session. If cookie Domain is wide and an untrusted subdomain can set cookies, consider cookie injection and duplicate cookies.

Prefer host-only cookies, HTTPS/HSTS, subdomain governance, the **__Host-** prefix when meeting Secure/Path=/ and no-Domain rules, or a suitable signed double-submit/synchronizer-token design. XOR masking is a BREACH mitigation, not an HMAC.

### 10.3. Stateless Does Not Automatically Drop CSRF

APIs accepting JWTs from **cookies** still involve browser-managed credentials, so CSRF must be evaluated for side-effecting requests. APIs only accepting JavaScript-attached **Authorization: Bearer** with no cookie/Basic/SSO fallback have a different CSRF profile. Neither enable cookie repositories merely because the frontend is called an SPA, nor disable CSRF merely because the backend is stateless.

## 11. MockMvc: Verifying Servlet Repositories and Request Handlers

The goal of testing is not merely seeing an XSRF cookie in the browser, but **proving the CSRF filter rejects invalid requests before business logic mutates data**. Test raw headers separately from masked form parameters.

### 11.1. Cookies Do Not Replace Headers

Assuming the SecurityFilterChain and CsrfBootstrapController from sections 5–6, a **POST /api/preferences** endpoint accepting JSON and returning 2xx when valid, and the **spring-security-test** dependency:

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
class CookieCsrfIntegrationTests {

    @Autowired MockMvc mvc;

    @Test
    void rawHeaderMustMatchCookie() throws Exception {
        MvcResult result = mvc.perform(get("/api/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        Cookie xsrf = result.getResponse().getCookie("XSRF-TOKEN");
        assertNotNull(xsrf, "CSRF bootstrap should issue XSRF cookie");
        assertFalse(xsrf.isHttpOnly(), "SPA needs to read XSRF cookie");

        mvc.perform(post("/api/preferences")
                .with(user("alice"))
                .cookie(xsrf)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"notifications\":true}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/preferences")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", "invalid")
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

**Limitations:** This example runs in a Spring Boot 3 Servlet app with security filters wired into MockMvc. **user("alice")** mocks a principal and **does not verify real form login or session cookies**. The POST endpoint must exist and authorize the request; the 2xx expectation holds only in that context. The initial bootstrap GET assumes a cookie is issued; if a token already exists, maintain a cookie jar rather than demanding Set-Cookie on every GET.

Also assert **unchanged data** on both 403 requests. Checking status codes alone misses side effects occurring before rejection.

### 11.2. Testing Forms with XOR-Masked Tokens

When the app also serves Thymeleaf/JSP:

~~~http
POST /account/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...; XSRF-TOKEN=raw-T
Content-Type: application/x-www-form-urlencoded

_csrf=masked-token-from-GET&notifications=true
~~~

Take the masked token rendered in the server-generated HTML form and submit a POST keeping the same-context cookies **without attaching X-XSRF-TOKEN**. The combined handler selects XOR to recover the raw token. Sending a wrong parameter must be rejected. If an interceptor also attaches a mismatched raw header, the handler may prioritize the header and ignore a valid form parameter—test this scenario explicitly.

Do not demand identical masked strings across two GETs: randomness for BREACH mitigation can vary them even while the raw token stays unchanged.

### 11.3. Testing Session Repositories Receiving JSON Tokens

With HttpSessionCsrfTokenRepository:

~~~text
GET /api/csrf returns JSON {headerName, token}, stored with JSESSIONID
POST /api/preferences without header → 403
POST with same JSESSIONID and JSON token → passes CSRF
POST with old token yet different JSESSIONID → rejected
~~~

If JSON returns a masked token, the backend must use an XOR handler; **do not use an SPA handler that always resolves headers via plain** without changing the contract. With real login/logout, verify tokens are cleared/reissued per your active strategy.

## 12. WebTestClient and Browser Testing

### 12.1. Testing CsrfWebFilter

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; requires WebTestClient wired with Spring Security.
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

Import **java.util.Map**, provide a WebTestClient instance, and have a real POST controller. The **csrf()** helper only mocks a valid token; it does not test a real cookie repository. To test the full data flow, run GET /api/csrf with a cookie-jar client, read XSRF-TOKEN, then POST with the cookie and raw header. Test missing/invalid headers, post-login/logout, and masked forms if present.

### 12.2. Browser Test Scenarios

1. Open DevTools **Application/Storage → Cookies**; XSRF cookie is JS-readable, JSESSIONID cookie is HttpOnly.
2. Verify bootstrap GET returns 204 or JSON per contract, **Cache-Control: no-store**, and Set-Cookie when issuing a new token.
3. Verify the real POST carries both Cookie and custom header X-XSRF-TOKEN, not just cookies.
4. Omit or alter the header in a test environment: request is rejected, and no data is modified.
5. Login/logout, session timeouts, and multiple tabs: new tokens are fetched when needed; stale tokens are never auto-retried.
6. For cross-origin SPAs, inspect OPTIONS preflight, Access-Control-Allow-Origin, and browser cookie policies. Curl/Postman do not fully emulate SameSite/CORS.

## 13. Behavior and Diagnostics Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Using Spring Security 6.x without csrf.spa() | Configure repository + handler manually; never disable CSRF |
| Using Jakarta source on Boot 2/Security 5.8 | Verify javax namespace and version APIs |
| GET does not read deferred token | XSRF cookie may not yet be emitted |
| Bootstrap GET calls CsrfToken.getToken() | Token is materialized and cookie can be created |
| POST carries only session cookie and XSRF cookie | Blocked by CSRF due to missing actual header/parameter |
| POST with wrong raw header | Blocked; data unchanged |
| POST with valid raw header, cookie, and permissions | Passes CsrfFilter; controller allowed to run |
| POST with valid CSRF token but not logged in | Still blocked by authentication/authorization |
| Form with valid masked parameter, no raw header | Combined handler uses XOR |
| Masked JSON sent to handler expecting raw headers | Contract error; never accept blindly |
| Token GET and POST hit different SecurityFilterChains | Align repositories/handlers |
| Cross-subdomain SPA reading host-only API cookie | Impossible via document.cookie |
| CORS preflight fails for custom header | Needs proper origin/method/header allowlist |
| Login/logout invalidates old token | Re-bootstrap token for current session |
| Same-origin XSS | CSRF tokens do not replace XSS defense |
| Wide cookie Domain with untrusted subdomain | Assess cookie injection/signed double-submit |

### 13.1. 403 Troubleshooting Flowchart

~~~mermaid
flowchart TD
    A["POST returns 403"] --> B{"CSRF header or parameter present?"}
    B -->|No| C["Client omitted token"]
    B -->|Yes| D{"Do GET and POST share cookie/session?"}
    D -->|No| E["Check SameSite, Secure, credentials, Domain/Path"]
    D -->|Yes| F{"Does raw vs. masked match handler?"}
    F -->|No| G["Fix repository-handler-client contract"]
    F -->|Yes| H{"Stale token after login/logout?"}
    H -->|Yes| I["Fetch a new token"]
    H -->|No| J["Check authorization, chain, and error handler"]
~~~

**403 is not always a CSRF error.** Distinguish MissingCsrfTokenException, InvalidCsrfTokenException, AccessDeniedException, and auth/role errors. Never log raw tokens or session IDs while diagnosing.

### 13.2. Common Pitfalls

**Cookie exists yet POST still 403s:** Did the frontend actually attach the header? Is the default XOR handler trying to decode a raw token? Is the token stale after login/logout, or was the repository overridden in another chain?

**GET succeeds yet no XSRF cookie is created:** Deferred token was not materialized, repository is not cookie-based, or the browser blocked the cookie due to Secure/Domain/Path.

**Form token differs from cookie:** The form likely holds a masked representation; it does not have to equal the raw cookie.

**Cross-origin SPA cannot read API cookie:** Host-only cookies do not cross hostname boundaries; CORS does not alter document.cookie access. Use a JSON endpoint or same-origin BFF.

**Using Servlet classes in WebFlux causes type errors:** Use ServerHttpSecurity/ServerWebExchange/Mono and Reactive handlers.

**Token is valid yet still 403:** Check roles, authentication, security chain, and business authorization; CSRF grants no permissions.

## 14. Practice Exercises

**Exercise A — Two repositories:** Build a session-repo + JSON-token variant and a cookie-repo + raw-header variant. Compare cookies, session state, and timeout behavior.

**Exercise B — Raw vs. XOR:** Send a raw cookie token to the default 6.x XOR handler, observe the error, then switch to the combined handler and re-test.

**Exercise C — SSR form + SPA:** On the same chain, have forms submit masked parameters and the SPA send raw headers. Test both paths and invalid-token cases.

**Exercise D — Deferred token:** Compare a 204 GET that does not read the token with a bootstrap GET calling getToken(), inspecting actual cookies.

**Exercise E — Login/logout:** Fetch an anonymous token, perform real login, re-bootstrap; log out with the active token, then fetch a fresh anonymous token if needed.

**Exercise F — Cross-origin:** SPA at app.example.com, API at api.example.com; test host-only cookies, CORS, credentials include, and JSON-token contracts.

**Exercise G — Reactive:** Use CookieServerCsrfTokenRepository with a plain handler, then a combined handler if serving HTML; test bootstrap GET and real POST with WebTestClient.

**Exercise H — Cookie injection:** Inspect wide Domain setups and untrusted subdomains in a test environment; evaluate host-only cookies and signed double-submit.

## 15. Principles to Remember

1. **The repository stores the expected token; the request handler exposes and resolves the actual token; CsrfFilter compares them.**
2. **Spring Security 6.x lacks csrf.spa().** Cookie-based SPA integration requires manual repository + handler configuration.
3. **Raw XSRF cookie → raw X-XSRF-TOKEN header**; SSR forms can use masked parameters.
4. **A hybrid handler** preserves XOR for HTML and plain for raw headers, yet must never blindly accept masked JSON via the raw-header path.
5. **Deferred tokens must be materialized** during SPA bootstrap and after login/logout.
6. **Session repos and cookie repos have different frontend contracts**; never require JavaScript to read session cookies.
7. **WebFlux uses Server... APIs and Mono**; never copy HttpServletRequest handlers.
8. **CORS, SameSite, CSP, HSTS, cookie scope, and HTTP firewall** add layers of protection without replacing CsrfFilter.
9. **CSRF tokens grant no permissions**; still enforce authentication, authorization, and input validation.
10. **Test real requests and side effects**: missing/invalid/valid tokens, login/logout, raw/XOR, cross-origin cookies, and session timeouts.

**Conclusion:** On Spring Security lines prior to the SPA preset, proper configuration lies not in fewer lines of code, but in **consistency across repository, request handler, frontend token source, and CsrfFilter**. For Servlet 6.x, CookieCsrfTokenRepository paired with a combined handler is a practical pattern allowing SPAs to read raw cookies while still protecting HTML forms with XOR; WebFlux requires its corresponding Reactive classes.

## Official References

- [Spring Security 6.5 — Servlet CSRF, repositories, request handlers, and SPAs](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — CookieCsrfTokenRepository JavaDoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/csrf/CookieCsrfTokenRepository.html)
- [Spring Security 6.5 — CsrfTokenRequestHandler JavaDoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/csrf/CsrfTokenRequestHandler.html)
- [Spring Security 6.5 — Reactive/WebFlux CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — ServerCsrfTokenRequestAttributeHandler JavaDoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html)
- [Spring Security 7.0 — CsrfConfigurer JavaDoc, spa() introduced in 7.0](https://docs.spring.io/spring-security/reference/7.0/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html)


