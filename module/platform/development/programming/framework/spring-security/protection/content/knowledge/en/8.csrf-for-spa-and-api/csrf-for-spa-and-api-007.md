# Handling Raw Cookie Tokens Alongside Masked Request Handler Tokens

## Lesson Objectives

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a very common cause of **403 Forbidden** errors is this: the frontend correctly reads the **XSRF-TOKEN** cookie and sends that exact value in **X-XSRF-TOKEN**, yet Spring Security processes the request using the **XOR-masked CSRF token** mechanism. The cookie and header appear identical, while the request handler expects a different representation.

This lesson explains how the **raw token** is stored in a cookie or repository, how **XorCsrfTokenRequestAttributeHandler** exposes a *masked token* on the request attribute, why Spring Security uses masking to mitigate **BREACH**, and how to design the frontend-backend contract across both **Servlet** and **Reactive (WebFlux)**. We also examine interactions with sessions, cookies, CORS, CSP, HTTPS/HSTS, the HTTP firewall, and web attack tests.

After this lesson, you will be able to:

- Distinguish the **raw CSRF token stored in the repository** from its **XOR-masked representation** intended for HTML/request attributes.
- Explain why masked tokens can **change between responses** even when the cookie holding the raw token does not change.
- Know when to pick **CsrfTokenRequestAttributeHandler**, **XorCsrfTokenRequestAttributeHandler**, or a combined SPA handler.
- Configure **CookieCsrfTokenRepository.withHttpOnlyFalse()** so JavaScript can read the raw token without disabling masking for server-rendered forms.
- Avoid mixing up **cookie-read token** flows with **JSON/HTML-fetched token** flows that trigger InvalidCsrfTokenException.
- Write tests proving raw header tokens, masked form tokens, and invalid tokens are handled properly.
- Apply the corresponding design to **Spring Security WebFlux** and check framework version differences.

## 1. The Issue Emerges at the Repository / Request Handler Boundary

When CSRF is enabled, Spring Security performs two distinct tasks:

1. **CsrfTokenRepository** loads, generates, and persists the accepted CSRF token value; with a cookie repository, the raw token normally resides in the **XSRF-TOKEN** cookie.
2. **CsrfTokenRequestHandler** exposes the CSRF token on the request attribute for rendering components and **resolves the token value submitted by the client** from a header or form parameter.

These two components are **not identical**. A value stored by the server can be presented as a different string in HTML.

The following example shows the simple same-origin SPA model using cookies:

~~~http
HTTP/1.1 204 No Content
Set-Cookie: XSRF-TOKEN=raw-token-A; Path=/; Secure; SameSite=Lax
~~~

On a write request:

~~~http
POST /api/orders HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=session-1; XSRF-TOKEN=raw-token-A
X-XSRF-TOKEN: raw-token-A
Content-Type: application/json

{"sku":"P100","quantity":2}
~~~

**Both the cookie and header carry the raw token** because the frontend reads **XSRF-TOKEN** with JavaScript and attaches **X-XSRF-TOKEN**. Spring Security needs a request handler that knows **this header value is a raw token**, not a masked token.

Meanwhile, in a server-rendered HTML page, an attribute like **_csrf.token** may hold a **masked token** instead of the raw token. Form submission sends that masked string via the **_csrf** parameter, and the request handler must decode it before comparing against the repository.

### 1.1. Why Not Simply Compare Two Strings?

Distinguish three data locations:

| Location | Typical Value | Who Creates / Reads It? |
| --- | --- | --- |
| **XSRF-TOKEN cookie** | Raw token | Issued by repository, stored by browser, readable by SPA if not HttpOnly |
| **CSRF request attribute in Servlet** | Masked token when using XOR handler | Provided by Spring Security to controllers/templates |
| **X-XSRF-TOKEN header** | Raw **or** masked, depending on chosen contract | Actively sent by frontend, read and interpreted by handler |
| **_csrf form parameter** | Usually masked if template reads from XOR request attribute | Sent by server-rendered forms |
| **CsrfTokenRepository** | Raw token to compare against | Used by CSRF filter for verification |

**Having the right header name does not guarantee the value has the expected representation.** The frontend/backend contract must clearly specify whether the header carries a raw or masked token.

## 2. What Is XOR Masking and How Does It Help Mitigate BREACH?

### 2.1. Not Two Separate Authentication Keys

Suppose the raw token is represented by string **T**. When supplying the token to a response that may be compressed, Spring Security can generate a **random mask M**, then emit a value conceptually shaped like:

~~~text
Raw token in repository:        T
Random mask for response:       M
Transmitted representation:     encode(M || (T XOR M))
~~~

This is a conceptual model; exact byte layout, encoding, and lengths are managed by the framework. When the client returns the masked token, the handler decodes it, separates the mask, recovers **T**, and the CSRF filter compares **T** against the repository value.

Key facts:

- **T remains the same underlying raw token** until the repository or authentication lifecycle changes it.
- **M can differ every time the token is presented**, producing different masked strings even though T is unchanged.
- XOR here serves to **randomize the representation in responses**, not as cryptographic encryption replacing HTTPS.
- The frontend **does not need to and should not perform XOR**, Base64-decode, or slice off the mask; send the exact representation supplied by the server per contract.

### 2.2. BREACH Risk and Response Compression

**BREACH** is a class of side-channel attacks exploiting compressed response lengths when an attacker can inject controlled content into responses containing a static secret. If a fixed CSRF token appears inside compressed HTML, information about the token can leak incrementally under certain attack conditions.

Spring Security uses **XorCsrfTokenRequestAttributeHandler** so the token representation appearing in responses does not stay identical across requests. That **mitigates risk** at one layer, yet does not replace:

- HTTPS and HSTS;
- XSS prevention, template output encoding, and CSP;
- keeping tokens out of logs, URLs, analytics, or shared caches;
- restricting responses containing tokens to trusted origins;
- appropriate compression configuration and response architecture.

**XOR masking is not meant to prevent legitimate JavaScript from reading the raw token from a cookie in the SPA model.** These are two representations serving different goals.

### 2.3. Two GETs, One Raw Token, Two Masked Tokens

A confusing case:

~~~text
Attempt 1:
  XSRF-TOKEN cookie = T
  _csrf.token in request attribute = masked(T, M1)

Attempt 2:
  XSRF-TOKEN cookie = T
  _csrf.token in request attribute = masked(T, M2)

Where:
  masked(T, M1) != masked(T, M2) (normally)
  raw token in cookie remains T
~~~

Do not conclude the session changed or CSRF broke merely because masked tokens in two responses differ. Conversely, do not assume the raw token always stays constant across login/logout or token rotation.

## 3. Two Frontend Contracts: Cookie-Raw vs. Response-Masked

A system should adopt one consistent contract rather than letting some components send raw tokens and others send masked tokens in the same header.

### 3.1. Contract A: SPA Reads the Raw Token from the Cookie

~~~mermaid
sequenceDiagram
    autonumber
    participant UI as JavaScript SPA
    participant B as Browser
    participant SS as Spring Security
    UI->>SS: GET /api/csrf
    SS->>B: Set-Cookie XSRF-TOKEN = raw T
    B-->>UI: document.cookie contains raw T
    UI->>SS: POST /api/orders + X-XSRF-TOKEN = raw T
    SS->>SS: Plain handler reads raw header
    SS->>SS: Repository yields raw T; compare
    SS-->>UI: Proceed if auth, permissions, and payload are valid
~~~

In this model:

- The **XSRF-TOKEN** cookie must be readable by JavaScript on the SPA page (typically **HttpOnly=false**, matching Domain/Path).
- Session cookies **JSESSIONID** or JWT auth cookies should remain **HttpOnly=true**.
- The frontend sends the raw token in the **X-XSRF-TOKEN** header.
- The server handler must **read raw headers**; if the same app also serves HTML forms using masked tokens, use a combined handler.

This is the central model of this lesson.

### 3.2. Contract B: Frontend Receives a Masked Token from the Response

Suppose the server returns JSON:

~~~json
{
  "headerName": "X-CSRF-TOKEN",
  "token": "masked-representation-from-handler"
}
~~~

If the endpoint obtains **CsrfToken** from a request attribute managed by **XorCsrfTokenRequestAttributeHandler**, the **token** field can be a **masked token**. Then the frontend must send that exact issued string, and the backend must use a handler that **unmasks the token** from the header.

Contract B fits SPAs fetching tokens via JSON from a cross-origin API or server-side rendered apps; it **differs** from "reading a raw token from a cookie." CORS on the JSON endpoint must be restricted to trusted origins, and responses must not be placed in shared caches.

**Major pitfall:** If you use an SPA handler configured as "if a header is present, parse as plain," yet fetch a **masked token from JSON** and put it in that header, the handler treats the masked token as raw and rejects requests with **403**. You cannot swap the frontend token source without aligning header resolution logic.

### 3.3. Contract Selection Table

| Architecture | Frontend Token Source | Format Sent | Required Handler |
| --- | --- | --- | --- |
| Same-hostname SPA, JS-readable XSRF cookie | **document.cookie** | Raw via **X-XSRF-TOKEN** | Plain for raw header; optional XOR for forms |
| SSR/Thymeleaf form | **_csrf.token** from request attribute | Masked via form parameter | XOR to unmask |
| SPA fetching JSON token from XOR request attribute | JSON response | Masked via appropriate header | XOR when reading header |
| SPA fetching raw JSON token under plain handler | JSON response | Raw via header | Plain |
| Cross-subdomain SPA/BFF with host-only cookies | JSON response over trusted CORS | Raw or masked per API contract | Choose handler matching the JSON value |

Do not mix rows in this table by guessing based on whether a token looks Base64-encoded or has a specific length. Format is a contract the server must define explicitly.

## 4. Spring Security 6 Servlet: Cookie Repository + Hybrid Handler

This lesson illustrates **Spring Boot 3, Spring Security 6, Java 17+** for an app where an SPA calls a same-origin JSON API and may also serve server-rendered HTML/forms.

### 4.1. CookieCsrfTokenRepository Holds the Raw Token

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
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        // Production HTTPS configuration; this API exists in supported 6.x releases.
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

Explanation:

1. **withHttpOnlyFalse()** changes only the read policy of the **XSRF-TOKEN CSRF cookie**; it does not make **JSESSIONID** JavaScript-readable.
2. **setCookieCustomizer** configures CSRF cookie attributes. If your project uses another Spring Security version, check the matching API in that release.
3. **Secure=true** fits HTTPS production. Plain-HTTP environments may not send Secure cookies; prefer local HTTPS rather than lowering production security.
4. **SameSite=Lax** reduces some cross-site scenarios without replacing full CSRF protection, especially when untrusted subdomains share the same site.
5. **Path=/** lets the SPA read the cookie across routes on the same hostname; narrow Path if architecture permits and you test it.
6. **formLogin** is merely an example of a session-cookie web flow. Real apps may use OAuth/OIDC, JSON login, or a BFF, and must still protect cookie-authenticated endpoints.
7. **SpaCsrfTokenRequestHandler** below handles exposing masked tokens while accepting raw headers.

### 4.2. Implementing SpaCsrfTokenRequestHandler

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

    // Used to accept the raw token read by JS from the XSRF-TOKEN cookie.
    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    // Used to provide/decode masked tokens in HTML/forms.
    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {

        // Keep XOR representation on the request attribute to mitigate BREACH.
        this.xor.handle(request, response, csrfToken);

        // Force deferred token loading/generation so the XSRF cookie is issued when needed.
        csrfToken.get().getToken();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {

        String headerValue = request.getHeader(csrfToken.getHeaderName());

        // SPA places the raw token in the X-XSRF-TOKEN header.
        // If no header is present, form parameters use the XOR path.
        return (StringUtils.hasText(headerValue) ? this.plain : this.xor)
            .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

How to read the code:

- **handle** invokes **xor.handle(...)** so the value placed on the request attribute is properly masked.
- **csrfToken.get().getToken()** materializes the deferred token. This can create the CSRF cookie eagerly on protected requests; if you do not want cookies materialized on every request, pick an explicit bootstrap strategy and adjust accordingly.
- **resolveCsrfTokenValue** checks whether the matching header is present. With a header, **plain** resolves the **raw token**; without a header, **xor** resolves the masked token submitted as a form parameter.
- Spring Security then compares the resolved raw value against the repository's raw token.

**Boundary of this pattern:** This is a **raw header + masked form parameter** contract. If you send a masked token from JSON inside the header, the rule "header present → plain" breaks. To support both formats over the same header, design an explicit protocol distinguishing source/representation and test thoroughly; never guess based on string length.

### 4.3. Bootstrap Endpoints for Cookie-Reading SPAs

A GET endpoint to trigger token issuance:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CookieCsrfBootstrapController {

    @GetMapping("/api/csrf")
    ResponseEntity<Void> csrf(CsrfToken csrfToken) {
        // If the token is still deferred, call getToken() to materialize it.
        csrfToken.getToken();

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

When a new cookie is issued, the browser may receive:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Set-Cookie: XSRF-TOKEN=raw-T; Path=/; Secure; SameSite=Lax
~~~

The endpoint returns **204** without exposing a masked token in JSON, forcing the frontend to **read the raw token from the cookie**, matching the configured hybrid handler. If the token cookie already exists, the server does not have to resend Set-Cookie on every request.

**Note:** A token might not be generated merely because a GET passes through Spring Security. Deferred loading requires accessing the token or subscribing to the pipeline. The SPA handler in section 4.2 loads the token eagerly; this GET endpoint also gives the application an explicit initialization point.

### 4.4. JSON-Only Variant Accepting Raw Tokens

If the application has **only** JSON APIs, never renders masked tokens into HTML, and the frontend wants to fetch a raw token via JSON instead of a cookie, you can consider a simpler plain handler:

~~~java
// Replace only the csrf(...) block when choosing the raw JSON contract.
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
)
~~~

Then the endpoint can return CsrfToken from the request attribute as JSON, and the frontend echoes that exact token in the header. This pattern **does not mask tokens appearing in responses**; assess BREACH risks if responses are compressed and mix tokens with attacker-controlled content. When the SPA reads JSON instead of cookies, keeping the CSRF cookie JavaScript-readable is also optional; you may use **HttpSessionCsrfTokenRepository** or another repository per architecture.

**Do not arbitrarily combine** this raw JSON handler with section 4.2's SpaCsrfTokenRequestHandler in the same chain.

## 5. Frontend: Read the Exact Raw Cookie, Send the Exact Header

### 5.1. Reading the Cookie by Exact Name

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const item = document.cookie
    .split("; ")
    .find(cookie => cookie.startsWith(prefix));

  return item ? decodeURIComponent(item.slice(prefix.length)) : null;
}
~~~

Read only **XSRF-TOKEN**:

~~~javascript
const rawXsrf = readCookie("XSRF-TOKEN");

if (!rawXsrf) {
  // Not yet issued, cookie blocked, or mismatched scope.
  throw new Error("XSRF cookie not available");
}

// Never read or log JSESSIONID; session cookies should be HttpOnly.
~~~

**HttpOnly=false** applies only to the CSRF cookie in this setup. Authentication cookies should stay **HttpOnly=true**, **Secure**, and appropriately **SameSite**.

### 5.2. Bootstrapping Without Races Between Components

~~~javascript
let bootstrapPromise = null;

async function getRawCsrfToken() {
  const current = readCookie("XSRF-TOKEN");
  if (current) return current;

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

      const cookie = readCookie("XSRF-TOKEN");
      if (!cookie) {
        throw new Error("Missing or unreadable XSRF cookie");
      }

      return cookie;
    })().finally(() => {
      bootstrapPromise = null;
    });
  }

  return bootstrapPromise;
}
~~~

When an SPA has multiple components, sharing a single Promise avoids firing POSTs before the token is ready. Cookies can change after login/logout; never persist raw tokens long-term in localStorage and keep resending them without checking current state.

### 5.3. Sending POST Requests with the Raw Header

~~~javascript
async function createOrder(order) {
  const rawToken = await getRawCsrfToken();

  const response = await fetch("/api/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": rawToken
    },
    body: JSON.stringify(order)
  });

  if (response.status === 403) {
    throw new Error(
      "Forbidden: CSRF mismatch or authorization failure");
  }
  if (!response.ok) {
    throw new Error("API failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

The client does not need to know mask **M**, does not perform XOR itself, and does not read HTML masked tokens to put into headers. **X-XSRF-TOKEN** holds the raw cookie value matching the hybrid handler's contract.

You can write an HTTP interceptor that attaches the header only for **POST, PUT, PATCH, DELETE** calls to your trusted backend. Never send tokens or cookies to arbitrary user-supplied URLs.

### 5.4. Angular and Axios May Behave Differently Depending on URLs

Many HTTP clients offer automatic XSRF cookie/header handling, yet impose conditions around **same-origin, relative URLs, or cross-origin URLs**. Check your client version and inspect the actual write request in DevTools **Network**:

- Is the **XSRF-TOKEN** cookie present?
- Is the **X-XSRF-TOKEN** header present?
- Is the header value the raw cookie token?
- Did the request pass through a proxy/gateway that stripped the header?
- If cross-origin, did preflight allow the header?

**Never treat seeing a cookie in the Application tab as proof that the header was sent.** Those are two separate steps.

## 6. Serving Both an SPA and Server-Rendered HTML Forms Together

An application may serve both a JSON SPA and traditional SSR/Thymeleaf pages:

~~~mermaid
flowchart TD
    R["Raw CSRF token T in repository/cookie"] --> A["Cookie XSRF-TOKEN = T"]
    R --> B["XorCsrfTokenRequestAttributeHandler"]
    A --> C["JavaScript reads cookie"]
    C --> D["X-XSRF-TOKEN = raw T"]
    B --> E["Request attribute: masked(T, M)"]
    E --> F["HTML Form: _csrf = masked(T, M)"]
    D --> G["SpaCsrfTokenRequestHandler: plain branch"]
    F --> H["SpaCsrfTokenRequestHandler: XOR branch"]
    G --> I["Recover/read raw T"]
    H --> I
    I --> J["CSRF filter compares against repository"]
~~~

The strength of the hybrid handler is preserving both properties simultaneously:

1. **Easy SPA integration** using raw cookie headers.
2. **HTML forms carry masked tokens**, mitigating risks when compressed HTML responses contain repeated token secrets.

### 6.1. HTML Forms Must Use the Exact Masked Value

For example, a template engine places the CSRF token from the request attribute into a hidden input named **_csrf**. When the form submits, the parameter carries the masked value rendered by Spring Security. The hybrid handler selects XOR when no CSRF header is present.

~~~http
POST /account/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...; XSRF-TOKEN=raw-T
Content-Type: application/x-www-form-urlencoded

_csrf=masked-value&emailAlerts=true
~~~

If the same request also includes an **X-XSRF-TOKEN** header with a different value, the hybrid handler **prioritizes the plain header** over the form parameter. Avoid letting an interceptor attach an out-of-sync XSRF header onto form submissions or HTML requests.

### 6.2. Why Can Masked Tokens Change While the Cookie Stays Unchanged?

The XOR handler can generate a fresh mask whenever the token is rendered. Similarly:

~~~text
GET /settings:
  Cookie:  XSRF-TOKEN = raw-T
  Form:    _csrf = mask(raw-T, random-1)

GET /settings again:
  Cookie:  XSRF-TOKEN = raw-T
  Form:    _csrf = mask(raw-T, random-2)
~~~

Do not "normalize" masked tokens by comparing form strings across requests. Comparison must happen **after the handler resolves the request value back to the raw token**.

## 7. Reactive/WebFlux: Same Rules, Different APIs from Servlet

In Spring Security WebFlux, the corresponding types are **SecurityWebFilterChain**, **ServerHttpSecurity**, **ServerCsrfTokenRepository**, and **ServerCsrfTokenRequestHandler**. For a cookie repository, use **CookieServerCsrfTokenRepository**.

### 7.1. Raw Token Configuration for a JSON-Only Reactive API

Example for a JSON-only app with a same-origin SPA reading the raw cookie and sending **X-XSRF-TOKEN**:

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
            // Plain handler for raw tokens from the XSRF cookie.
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

This is the **JSON-only raw-token variant**. If the same app also renders HTML with masked tokens and request parameters, you need a Reactive request handler combining **XorServerCsrfTokenRequestAttributeHandler** for masked paths with **ServerCsrfTokenRequestAttributeHandler** for raw headers, mirroring the Servlet concept. **Never copy Servlet classes or method signatures directly into WebFlux**, because Reactive APIs use **Mono**, **ServerWebExchange**, and distinct interfaces.

Check the exact API of your Spring Security version when designing a Reactive hybrid handler; do not assume a Servlet snippet runs verbatim on WebFlux.

### 7.2. Deferred Tokens in WebFlux

WebFlux normally places a **Mono<CsrfToken>** in **ServerWebExchange**. The bootstrap endpoint must subscribe to the Mono so the repository loads/creates the token when needed:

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
                new IllegalStateException("Reactive CSRF is not configured"));
        }

        return tokenMono.map(csrf -> {
            csrf.getToken();
            return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore())
                .build();
        });
    }
}
~~~

**Never call block()** in a Reactive controller. With CookieServerCsrfTokenRepository, verify that the **XSRF-TOKEN** cookie is emitted when the Mono actually executes, not merely when configuring the repository.

### 7.3. Differences to Distinguish from Servlet

| Concept | Servlet | WebFlux |
| --- | --- | --- |
| Security chain | SecurityFilterChain | SecurityWebFilterChain |
| Cookie CSRF repository | CookieCsrfTokenRepository | CookieServerCsrfTokenRepository |
| Raw handler | CsrfTokenRequestAttributeHandler | ServerCsrfTokenRequestAttributeHandler |
| XOR handler | XorCsrfTokenRequestAttributeHandler | XorServerCsrfTokenRequestAttributeHandler |
| Request context | HttpServletRequest | ServerWebExchange |
| Deferred value | Supplier<CsrfToken> in filter flow | Mono<CsrfToken> |
| Bootstrap | Controller accesses getToken() | Subscribe to Mono then access getToken() |
| Testing | MockMvc, spring-security-test | WebTestClient, spring-security-test |

**Check framework version** before customizing handlers and cookie options; the goal is understanding the data flow rather than treating a custom class as a permanent stable API.

## 8. CORS and Cookies When the SPA Is Cross-Origin

Suppose:

- SPA: **https://app.example.com**.
- API: **https://api.example.com**.

These two addresses are **cross-origin** even though they may be **same-site**. If the API issues a host-only XSRF cookie for **api.example.com**, JavaScript at **app.example.com** **cannot read that cookie** via **document.cookie**.

A safer and clearer approach is:

1. The API issues the CSRF token in **GET /api/csrf JSON** strictly to the trusted SPA origin.
2. The frontend calls GET with **credentials: "include"** if the API uses cookie authentication.
3. The server allows exact CORS origin, methods, headers, and credentials; never wildcard origins.
4. The frontend sends the JSON token in a header on POST.
5. **The backend uses a request handler matching the JSON token format**: if the JSON token is masked, use an XOR handler to decode the header; if the JSON token is raw, use the matching plain handler.

If choosing a JSON-masked contract, do not use section 4's **SpaCsrfTokenRequestHandler** which assumes headers are raw.

### 8.1. Servlet CORS Example

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsSource() {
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

In **HttpSecurity**, add **.cors(Customizer.withDefaults())** so preflight is processed cleanly before authentication. WebFlux requires **Reactive** CORS configuration; do not accidentally use Servlet's UrlBasedCorsConfigurationSource.

**Never widen the XSRF cookie Domain across all subdomains just so JavaScript can read it** when a JSON endpoint or same-origin BFF works. Broad Domains increase cookie injection risk and do not solve CORS, SameSite, or third-party cookie policies.

### 8.2. Cookie Policies Do Not Fix Handler Mismatches

Attributes:

- **HttpOnly=false**: lets JavaScript read the XSRF cookie.
- **Secure=true**: restricts sending cookies to secure connections.
- **SameSite=Lax/Strict/None**: restricts cookie sending by site context.
- **Domain/Path**: restricts cookie send/read scope.

They **do not turn a raw token into an XOR-masked token**. If a request gets 403 because the handler decodes the wrong format, changing SameSite or opening CORS will not fix the root cause. Check the actual header value and active request handler.

## 9. Security Implications: Masking Does Not Cure XSS or Cookie Injection

### 9.1. XSS Can Read Raw XSRF Cookies

If an attacker executes script inside the SPA's origin, that JavaScript can read **XSRF-TOKEN** when HttpOnly=false and attach the valid header. HttpOnly session cookies are still auto-sent by the browser on matching fetches.

Therefore:

- **Masking** mitigates a side-channel when tokens appear in compressed responses; it **does not** stop XSS scripts already running on the same origin.
- **HttpOnly** on session cookies reduces direct session-ID theft, yet does not stop malicious scripts from performing actions via fetch.
- **CSP**, output encoding, HTML/DOM controls, and third-party script governance remain essential.
- **HTTPS/HSTS** protects transport; **HTTP firewall** filters a class of malformed requests; neither replaces CSRF tokens.

### 9.2. Cookie Injection and Double-Submit

If an XSRF cookie has a wide Domain, an untrusted subdomain may be able to tamper with cookies in certain architectures. Comparing cookie and header tokens alone **does not guarantee** strong protection against every cookie-injection variant.

Mitigations:

- Prefer **host-only** cookies over shared Domains when untrusted subdomains exist.
- Consider the **__Host-** prefix when meeting Secure, Path=/, and no-Domain criteria, keeping frontend and repository names synchronized.
- Restrict cookie-setting capabilities of untrusted components or inputs.
- For sensitive operations, consider a **signed double-submit token** cryptographically bound to the auth context, or a session-bound synchronizer token where appropriate.
- Optionally add **Origin/Referer** and **Fetch Metadata** checks with well-defined policies.

**CookieCsrfTokenRepository does not by default generate an HMAC-signed double-submit token bound to the session.** XOR masking is an entirely different mechanism; never confuse a random mask with an authentication signature.

## 10. Testing Servlet: Raw Headers and Masked Forms

Tests should isolate three aspects: the cookie/repository issues the right token, the request handler parses the right representation, and the filter prevents data mutation when tokens are invalid.

### 10.1. Testing Raw Cookie Values in Headers with MockMvc

Assuming the section 4 cookie + hybrid handler setup, a **POST /api/orders** controller accepting JSON and returning 2xx on valid input, and the **spring-security-test** dependency:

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
class RawXsrfHeaderTests {

    @Autowired MockMvc mvc;

    @Test
    void rawCookieValueInHeaderIsAccepted() throws Exception {
        MvcResult boot = mvc.perform(get("/api/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        Cookie xsrf = boot.getResponse().getCookie("XSRF-TOKEN");
        assertNotNull(xsrf);

        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .cookie(xsrf)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/orders")
                .with(user("alice"))
                .cookie(xsrf)
                .header("X-XSRF-TOKEN", "wrong")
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

**Limitations:** **user("alice")** mocks a principal to focus on CsrfFilter; this test does not replace real login and session cookies. If the XSRF cookie already exists or the repository/response differs, GET might not re-emit Set-Cookie; maintain a client cookie jar and obtain tokens through the real lifecycle.

To prove system safety, add assertions that **no order is created** on the two blocked requests. A 403 status alone is insufficient if business logic caused side effects before rejection.

### 10.2. Testing Masked Form Parameters

Create a test endpoint/authorized HTML page rendering **_csrf.token** from the XOR handler's request attribute. The client (or test) performs:

~~~text
GET /form
  → receives masked token in hidden field
  → keeps raw XSRF-TOKEN cookie

POST /form
  Cookie: XSRF-TOKEN=raw-T
  Content-Type: application/x-www-form-urlencoded

  _csrf=masked-token-from-GET&value=1
~~~

When the request carries no **X-XSRF-TOKEN** header, the hybrid handler picks the **XOR branch** to resolve the masked parameter, and a valid request proceeds. Submitting **raw-T** instead of the masked value in the parameter can be rejected by the XOR handler.

Also test **intentionally adding a mismatched raw header to a form POST**: the handler selects the plain header branch and may reject the request even if the masked parameter is valid. This proves header/parameter precedence is part of the contract.

### 10.3. Testing Differences Between Cookies and Request Attributes

Assert via **boolean/state** checks without logging secrets:

- The raw token in the cookie stays unchanged across two normal GETs while the repository keeps one value.
- Masked tokens rendered in HTML can differ between two calls due to random masks.
- Both masked tokens (while valid) can be decoded by the XOR handler and match the same raw token.
- After login/logout, the raw token may be cleared or rotated; re-initialize tokens for the new session.

Never compare raw cookie strings directly against masked request attribute strings to conclude a bug.

## 11. Reactive and Browser Testing

### 11.1. WebTestClient

With WebFlux and **spring-security-test**, test general CsrfWebFilter behavior:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; requires WebTestClient and a real /api/orders handler.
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

**csrf()** mocks a valid token at the test layer, yet does not prove the client read a raw cookie or that the Reactive handler processes raw/XOR properly. Add an integration test:

1. **GET /api/csrf** with the same client and cookie jar.
2. Extract the **XSRF-TOKEN** issued by the API.
3. **POST /api/orders** with the cookie and raw **X-XSRF-TOKEN**; verify success when authorized.
4. Send missing/wrong headers; verify rejection and unchanged data.
5. If the app serves masked forms, separately test decoding masked parameters with your chosen Reactive request handler.

### 11.2. Cross-Layer Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| GET /api/csrf when no XSRF cookie exists yet | Token is materialized and cookie issued when needed |
| POST with XSRF cookie but missing header | Blocked, typically 403 |
| POST with wrong raw header | Blocked, data unchanged |
| POST with valid raw header, hybrid handler uses plain | Passes CSRF, still subject to authentication and authorization |
| Form POST with masked parameter and no header | Hybrid handler uses XOR, valid request is processed |
| Form submits raw token into parameter expecting XOR | Rejected or fails to match |
| JSON endpoint returns masked token, hybrid handler parses header as plain | Rejected: **frontend/server contract mismatch** |
| JSON endpoint returns masked token, XOR handler parses header | Passes CSRF if token is valid for same repository/session |
| Two HTML responses have different masked tokens | Completely normal due to random masks |
| Old token reused after login/logout/session rotation | Never assume valid; re-bootstrap |
| Cross-subdomain SPA reading host-only API cookie | JavaScript cannot read via document.cookie |
| CORS preflight from disallowed origin | Browser blocks preflight-required requests; server must still enforce CSRF |
| XSS script in SPA origin | Can read XSRF cookie and send headers; CSRF does not replace XSS prevention |

### 11.3. What to Inspect in DevTools

In an authorized test environment:

1. **Application/Storage → Cookies:** confirm XSRF-TOKEN exists, HttpOnly is off solely for this cookie, JSESSIONID stays HttpOnly, and Domain/Path/SameSite are correct.
2. **Network → GET /api/csrf:** check 204 or JSON status, Set-Cookie on new tokens, and Cache-Control no-store.
3. **Network → POST /api/orders:** verify the client attached **X-XSRF-TOKEN**, the browser sent cookies, and CORS preflight succeeded if cross-origin.
4. **Backend security logs** in a controlled test mode: distinguish **MissingCsrfTokenException**, **InvalidCsrfTokenException**, AuthenticationException, and AccessDeniedException without logging token values.
5. **Post-request data check:** confirm orders/settings remain unchanged when requests are rejected.

## 12. Diagnosing Common Errors

### “XSRF-TOKEN cookie and X-XSRF-TOKEN header match, yet still getting 403”

Check the request handler. If **XorCsrfTokenRequestAttributeHandler** is resolving the header, it expects a masked token while the frontend sent the raw cookie token. Use a plain handler for raw headers or an appropriate SpaCsrfTokenRequestHandler, then test real requests.

### “HTML form token differs from the cookie value—is it forged?”

Not necessarily. The form may carry a **masked token** derived from the raw token and a random mask. The XOR handler decodes the form parameter before comparing against the repository; do not expect the two strings to be identical.

### “Two GETs to the form keep changing the token”

Check which value changes: the **masked representation** can change even when the raw cookie stays constant. If the raw cookie itself gets cleared/recreated on every request, inspect login/logout, filters, repositories, Domain/Path, browser cookie blocking, or multiple chains generating different tokens.

### “GET /api/csrf succeeds, yet no XSRF-TOKEN appears”

The deferred token may not have been accessed, the repository may not be CookieCsrfTokenRepository, the cookie may be blocked by Secure/Domain/Path, or the endpoint hit a different SecurityFilterChain. Check Set-Cookie, whether the handler invokes the token supplier, and browser cookie policies.

### “SPA fetches token via JSON and sends it in the header, yet the hybrid handler rejects it”

Check whether the JSON token is a masked token from an XOR request attribute. The hybrid handler here **chooses plain when a header is present**. Stay consistent: use raw JSON + plain handler, or masked JSON + XOR handler, or cleanly separate protocols.

### “Angular/Axios sends the header on localhost but not on production URLs”

Many HTTP clients auto-attach XSRF headers only on same-origin requests or qualifying URLs. Check your client version's rules, whether request URLs are absolute/cross-origin, interceptors, and preflight; never over-broaden cookie Domain or CORS to mask a configuration mistake.

### “CSRF token is valid, yet requests still return 401/403”

CSRF tokens do not grant identity. Check session/JWT cookies, authorization rules, scopes, login state, and the matched SecurityFilterChain. **403** can indicate missing permissions rather than InvalidCsrfTokenException.

### “With CSP/HSTS/SameSite/HTTP firewall in place, can we drop CSRF?”

Do not draw that conclusion. **CSP** reduces XSS risk, **HSTS** strengthens HTTPS enforcement, **SameSite** restricts certain cookie-sending paths, **HTTP firewall** blocks anomalous requests, and **CORS** governs cross-origin JavaScript. They complement but do not replace CSRF checks on cookie-authenticated endpoints.

## 13. Practice Exercises

**Exercise A — Identify token formats.** Enable CookieCsrfTokenRepository and the XOR request handler; open a form page twice and compare the form representation with the cookie (without logging secrets). Explain why the masked token changes while the raw token stays unchanged.

**Exercise B — Reproduce 403.** Keep the default XOR handler while the frontend reads the raw XSRF cookie and sends X-XSRF-TOKEN. Observe the failure. Switch to SpaCsrfTokenRequestHandler and verify raw headers succeed on valid requests.

**Exercise C — Two paths sharing one chain.** Combine SPA JSON POSTs using raw headers with HTML form POSTs using masked parameters. Test both branches in the handler; verify missing/wrong tokens are still blocked.

**Exercise D — Switch to JSON tokens.** Build a GET /api/csrf endpoint returning JSON and check whether the returned token is raw or masked under your setup. Align the handler or frontend contract so formats are never mixed.

**Exercise E — Sessions and login/logout.** Bootstrap a token while unauthenticated, log in, then submit POSTs with both old and new tokens. Observe CSRF and session cookies to understand token clearing in authentication strategies.

**Exercise F — Cross-subdomain.** Host the SPA on app.example.com and API on api.example.com with host-only cookies. Demonstrate JavaScript cannot read the API cookie, then build a JSON endpoint with a strict CORS allowlist and consistent token contract.

**Exercise G — Reactive.** Implement raw cookies + ServerCsrfTokenRequestAttributeHandler and WebTestClient. Test bootstrap GETs and POSTs with missing/invalid/valid tokens; compare repository and request handler types against Servlet.

## 14. Principles to Remember

1. **Raw tokens and XOR-masked tokens are two representations of the same CSRF secret**, not two separate authentication credentials.
2. **CookieCsrfTokenRepository** stores raw tokens; **XorCsrfTokenRequestAttributeHandler** can expose masked tokens on request attributes/HTML to mitigate BREACH risks.
3. **SPAs reading the XSRF-TOKEN cookie usually send the raw token in X-XSRF-TOKEN**. The handler must understand this raw header.
4. **HTML forms using masked tokens** must be decoded by an XOR handler before matching the repository.
5. **The hybrid SpaCsrfTokenRequestHandler** keeps XOR for forms and plain for raw headers; it **does not** accept masked JSON tokens sent in headers.
6. **Deferred tokens** must be materialized during SPA initialization; a plain GET does not automatically guarantee a cookie is issued.
7. **Servlet and Reactive use different handler classes** under the same principles. Test your exact version and never copy code verbatim across stacks.
8. **CORS, SameSite, Domain/Path, HttpOnly, and Secure** affect cookie transmission and readability, yet never fix raw/XOR format mismatches.
9. **CSRF does not replace XSS prevention, token validation, or authorization.** XOR masking is not HMAC and does not solve cookie injection on its own.
10. **Test both data paths and real outcomes:** raw cookies, raw headers, masked parameters, 403 on missing/invalid tokens, login/logout, CORS, and zero unintended data mutations.

When handling CSRF for SPAs in Spring Security, clearly define **what is stored in the repository**, **what is exposed to the client**, **what the client sends back**, and **how the request handler resolves that value**. Only when all four align will raw cookies and masked tokens integrate smoothly with the frontend while maintaining proper browser defenses.
