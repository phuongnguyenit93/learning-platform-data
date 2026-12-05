# Customizing Cookie Name, Header Name, and Parameter Name

In **Spring Security Servlet**, renaming a CSRF token is not merely swapping a single configuration string. The server, HTML templates, and JavaScript must agree on **the cookie holding the expected token**, **the HTTP header or form parameter carrying the client-submitted token**, and **how the request handler interprets raw/masked tokens**. Even a single component still using an old name can cause `POST` requests to return `403 Forbidden`, even when valid tokens are actually being generated.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module aims to build layered HTTP/browser defenses in Spring Security—from CSRF, CORS, security headers, CSP, HSTS, and the HTTP firewall to session protection—across both Servlet and Reactive stacks, alongside attack testing and conflict diagnosis. This lesson focuses on how to **name and synchronize the CSRF contract in Servlet**, using `CookieCsrfTokenRepository`, `HttpSessionCsrfTokenRepository`, `CsrfTokenRequestHandler`, `CsrfFilter`, forms, and SPAs. WebFlux configuration uses separate Reactive APIs.

**Learning outcomes:** you will be able to choose cookie/header/parameter names deliberately, write `SecurityFilterChain` using the right APIs, know which names must not be confused, update forms/JavaScript accordingly, preserve masked/raw token strategies, test both cookie issuance and header reading, and plan renames without creating vulnerabilities or disrupting active user sessions.

## 1. Five Easily Confused Names

Not every identifier involving `_csrf` refers to the same storage location. In a Spring Security Servlet flow you may encounter:

| Name Category | Default or Common Example | Where Used? | Who Owns It? |
| --- | --- | --- | --- |
| **CSRF token cookie** | `XSRF-TOKEN` | Response `Set-Cookie` header and request `Cookie` | `CookieCsrfTokenRepository` |
| **HTTP header carrying client token** | `X-XSRF-TOKEN` or `X-CSRF-TOKEN` | HTTP requests from JavaScript/API clients | Name provided by `CsrfToken`; read by request handler |
| **Form parameter** | `_csrf` | Form data, typically `application/x-www-form-urlencoded` | Name provided by `CsrfToken`; read by request handler |
| **Request attribute for views** | `_csrf` | `HttpServletRequest.getAttribute("_csrf")`, `${_csrf}` in templates | `CsrfTokenRequestHandler` |
| **Internal session attribute** | Internal name defined by repository | Data stored inside `HttpSession` | `HttpSessionCsrfTokenRepository` |

Outside the CSRF token itself sit **login session cookies** such as `JSESSIONID`, remember-me cookies, or credential cookies. They serve a different role. Renaming `XSRF-TOKEN` **does not rename** the session cookie and does not alter authentication.

Throughout this lesson, we use this illustrative convention:

```text
CSRF cookie:        APP-XSRF
Request header:     X-APP-CSRF
Form parameter:     csrf_value
Request attribute:  _csrf
```

That means:

```http
HTTP/1.1 200 OK
Set-Cookie: APP-XSRF=<raw-token>; Path=/; ...
```

Then the client sends a state-changing request:

```http
POST /api/profile HTTP/1.1
Host: app.example
Cookie: APP-XSRF=<raw-token>; JSESSIONID=<session-cookie-if-any>
X-APP-CSRF: <client-submitted-token-value>
Content-Type: application/json

{"displayName":"Learner"}
```

`<raw-token>` and the values in the example are placeholders, not real tokens. The value of `X-APP-CSRF` can be **raw** or **masked** depending on the request handler's contract; renaming a header does not change the token format on its own.

## 2. Reading and Comparing Flow: Which Name Is Used at Which Step?

Trace the flow from the token-issuing response to `CsrfFilter`:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as CsrfFilter
    participant Repo as CookieCsrfTokenRepository
    participant Handler as CsrfTokenRequestHandler
    participant View as MVC/Frontend
    Browser->>Filter: GET /csrf or /form
    Filter->>Repo: loadDeferredToken(request, response)
    Repo-->>Filter: DeferredCsrfToken
    Filter->>Handler: handle(..., Supplier<CsrfToken>)
    Filter->>View: GET continues
    View->>Repo: Token accessed; load or create if missing
    Repo-->>Browser: Set-Cookie: APP-XSRF=T when saving needed
    View-->>Browser: Form/JSON containing handler-exposed token
    Browser->>Filter: POST + APP-XSRF cookie + X-APP-CSRF header or csrf_value form
    Filter->>Repo: Read expected token T from APP-XSRF cookie
    Filter->>Handler: resolveCsrfTokenValue(request, expectedToken)
    Handler-->>Filter: Resolved raw token
    alt Valid and matches T
        Filter-->>Browser: Request forwarded to subsequent steps
    else Missing, wrong name, or wrong token
        Filter-->>Browser: 403 Forbidden
    end
```

The repository knows the **cookie name**. `CsrfToken` carries metadata for the **header name** and **form parameter name**. The request handler uses that metadata to extract the client-submitted value; the filter compares it against the expected token. The presence of an auto-sent browser cookie **never substitutes** for the client explicitly submitting the token via header/form.

With `HttpSessionCsrfTokenRepository`, the expected token is read from the session instead of a CSRF cookie. Still, the request handler uses the header and parameter names above to extract the client-submitted token.

## 3. Configuration API of `CookieCsrfTokenRepository`

In Servlet, the class resides in package:

```java
org.springframework.security.web.csrf.CookieCsrfTokenRepository
```

Relevant setters:

```java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieName("APP-XSRF");
repository.setHeaderName("X-APP-CSRF");
repository.setParameterName("csrf_value");
```

These three setters **do not do the same thing**:

| Setter | What It Affects | Must Align With |
| --- | --- | --- |
| `setCookieName(...)` | Cookie name issued via `Set-Cookie` and looked up on requests | JavaScript cookie parser, path/domain, and rename rollout |
| `setHeaderName(...)` | `CsrfToken.getHeaderName()` read by request handler | `fetch`, Axios/interceptors, CORS allowed headers |
| `setParameterName(...)` | `CsrfToken.getParameterName()` read by handler for forms | Hidden fields, HTML forms, template engines |

`withHttpOnlyFalse()` is an option when an SPA **must read the CSRF cookie via `document.cookie`**. It does not change the cookie name and **does not mean** you may turn off `HttpOnly` on login cookies.

In Spring Security 6.1+, several cookie attributes can be configured via `setCookieCustomizer(...)`:

```java
repository.setCookieCustomizer(cookie -> cookie
    .path("/")
    .sameSite("Lax")
    .secure(true));
```

`secure(true)` in the example requires deployment over **HTTPS**. `path("/")` scopes the cookie across APIs on the same host, yet you must never broaden `Domain` carelessly. Changing `Path`/`Domain` affects both how cookies are sent and how old cookies are deleted.

### Cookie Name and Cookie Attributes Are Two Different Decisions

`APP-XSRF` is a **name**. `HttpOnly`, `Secure`, `SameSite`, `Path`, `Domain`, and `Max-Age` are **attributes** governing how the browser stores, reads, and sends the cookie. A valid cookie name can still be unreadable to JavaScript if `HttpOnly=true`, rejected by browsers in plain HTTP if `Secure=true`, or omitted on `/api` if `Path` doesn't cover it.

Therefore always inspect **response `Set-Cookie`**, **cookies stored in the browser**, and **request `Cookie` headers**. Looking solely at the cookie name in source code is not enough.

## 4. `HttpSessionCsrfTokenRepository`: Customizing Header and Parameter, No Separate CSRF Cookie

In form-login applications using sessions, `HttpSessionCsrfTokenRepository` stores the expected token as a **server-side session attribute**. Hence it does not emit `XSRF-TOKEN` or `APP-XSRF` merely by being chosen as the repository.

```java
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

HttpSessionCsrfTokenRepository repository =
    new HttpSessionCsrfTokenRepository();

repository.setHeaderName("X-APP-CSRF");
repository.setParameterName("csrf_value");
```

Then:

- Forms can submit `csrf_value=<token>`.
- JavaScript can send `X-APP-CSRF: <token>`.
- The browser needs the right session cookie so the server finds the expected token in `HttpSession`.
- **No CSRF cookie named `APP-XSRF`** is emitted by this repository.

The class also supports configuring the **internal session attribute name** via `setSessionAttributeName(...)` when special integration genuinely calls for it. This is neither the `JSESSIONID` cookie name nor an HTTP header name. Changing the session attribute can prevent tokens stored in live sessions from being found, causing post-deployment errors; never use this setter to fix a frontend sending the wrong header name.

| Goal | Corresponding Tool |
| --- | --- |
| Rename header sent by client | `setHeaderName(...)` |
| Rename hidden form input | `setParameterName(...)` |
| Rename cookie holding CSRF token | Choose `CookieCsrfTokenRepository`, then `setCookieName(...)` |
| Rename login session cookie | Configure session cookie in Servlet/container/Spring Boot, **not** via `CsrfTokenRepository` |
| Rename request attribute for MVC token lookup | `CsrfTokenRequestAttributeHandler.setCsrfRequestAttributeName(...)` |

Not every application needs a cookie-based repository. If your application uses sessions and server-rendered forms, a session-backed repository remains appropriate; choose based on your threat model and how clients obtain tokens, not simply for a memorable cookie name.

## 5. The `_csrf` Request Attribute Does Not Change Automatically with `setParameterName(...)`

A Thymeleaf form might use:

```html
<input type="hidden"
       th:name="${_csrf.parameterName}"
       th:value="${_csrf.token}">
```

Suppose you called `repository.setParameterName("csrf_value")`. Then:

- `${_csrf}` can remain the **`_csrf` request attribute** holding a `CsrfToken` object.
- `${_csrf.parameterName}` returns `"csrf_value"`.
- `${_csrf.token}` is the token value exposed by the request handler, whether raw or masked.
- Rendered HTML becomes `<input type="hidden" name="csrf_value" value="...">`.

Avoid changing the request attribute name to match the form field name unless specifically required. `CsrfTokenRequestAttributeHandler` and `XorCsrfTokenRequestAttributeHandler` use `setCsrfRequestAttributeName(...)` to change the attribute name accessed by views/controllers:

```java
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

XorCsrfTokenRequestAttributeHandler handler =
    new XorCsrfTokenRequestAttributeHandler();

handler.setCsrfRequestAttributeName("_csrf");
```

This **keeps the request attribute name** in our example. It does not alter the repository's `setParameterName("csrf_value")`. Unless there is a specific reason, keep the default request attribute name so Spring MVC integrations work consistently.

Seeing the three name layers separated:

```text
Spring MVC: request.getAttribute("_csrf")
    -> CsrfToken object
       getParameterName() = "csrf_value"
       getHeaderName()    = "X-APP-CSRF"
       getToken()         = value client must submit per handler

HTML:
    <input name="csrf_value" value="<token>">

JavaScript:
    headers: { "X-APP-CSRF": "<token>" }
```

If a controller uses `@RequestAttribute("csrf_value") CsrfToken`, it **will not** automatically receive the token just because the parameter was renamed to `csrf_value`: those are two distinct namespaces in a Servlet request.

## 6. Complete Configuration for an SPA Reading a Custom-Named Cookie

Suppose an application has two UI styles: server-rendered HTML forms and an SPA calling JSON APIs. Our contract for this lesson is:

```text
Repository:      CookieCsrfTokenRepository
Cookie:          APP-XSRF              (raw token)
SPA Header:      X-APP-CSRF            (raw token from cookie)
Form parameter:  csrf_value            (masked token from view)
Request attr:    _csrf                 (CsrfToken object)
```

Note: in Spring Security Servlet 6.x, XOR-based request handlers usually expose **masked tokens** to curb BREACH when rendering compressed HTML. Cookie-reading SPAs typically send **raw tokens**. Renaming the cookie/header/parameter **does not solve** this raw/masked discrepancy on its own.

### Request Handler Supporting Both Token Channels

A hybrid handler for this example:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class AppCsrfTokenRequestHandler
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
        // HTML forms get masked tokens; do not force token creation on every GET.
        xor.handle(request, response, csrfToken);
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String value =
            request.getHeader(csrfToken.getHeaderName());

        CsrfTokenRequestHandler resolver =
            StringUtils.hasText(value) ? plain : xor;

        return resolver.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Each branch has a clear role:

| Client-Submitted Data | Chosen Handler | Why? |
| --- | --- | --- |
| `X-APP-CSRF` present with raw token from `APP-XSRF` | `plain` | Keeps raw token as-is for filter comparison |
| No header, form has masked `csrf_value` | `xor` | Unmasks the form token back to raw |
| Neither header nor form field | `xor`, finds no token | Filter rejects unsafe request |
| Wrong raw header present, even if form has valid masked token | `plain` because header is populated | Header format is the prioritized contract; filter rejects |

This is an **explicit convention**, not the handler auto-detecting raw vs. masked tokens by inspecting content. Because any header presence picks the raw branch, a frontend sending a masked token in the `X-APP-CSRF` header would hit the raw branch and be incompatible. Only use this pattern when you control the contract between server and clients.

### Declaring `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        repository.setCookieName("APP-XSRF");
        repository.setHeaderName("X-APP-CSRF");
        repository.setParameterName("csrf_value");

        repository.setCookieCustomizer(cookie -> cookie
            .path("/")
            .sameSite("Lax")
            .secure(true));

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/assets/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(
                    new AppCsrfTokenRequestHandler()));

        return http.build();
    }
}
```

This example uses Spring Security 6.1+ Servlet APIs; the `.secure(true)` cookie attribute **assumes an HTTPS connection**. When developing over plain HTTP, browsers may refuse to send Secure cookies and cause `403` errors; configure test environments accordingly without lowering HTTPS requirements in production.

With this config, the CSRF cookie is readable by JavaScript due to `withHttpOnlyFalse()`, while login cookies must continue to be secured independently. `.formLogin(...)` may create/use sessions; the CSRF cookie never replaces authentication cookies.

### Avoiding Forced Token Creation on Every GET

The handler above **does not call `csrfToken.get()` inside `handle(...)`**. Thus `GET /health` or a page not using tokens does not have to emit an `APP-XSRF` cookie.

If an SPA needs a token, provide an explicit bootstrap endpoint:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<Void> bootstrap(
            @RequestAttribute("_csrf") CsrfToken token) {
        token.getToken(); // Force loading token at the bootstrap point.

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

On the first `GET /csrf` request, the repository can generate a token and send `Set-Cookie: APP-XSRF=...`. Subsequently, if the browser already sends the active CSRF cookie, the repository can load it **without needing to issue a new cookie**. The controller returns `204` only because the SPA reads the raw token from the cookie; there is no need to echo the raw token in a JSON body too.

`permitAll()` on `/csrf` is merely an authorization rule. `POST /login` typically still requires a CSRF token; `permitAll()` does not disable `CsrfFilter`.

## 7. JavaScript Reading the New Cookie and Sending the New Header

With a **same-origin** frontend, `APP-XSRF` configured with `HttpOnly=false`, proper path/domain, and accepted by the browser, JavaScript can read it and attach the `X-APP-CSRF` header:

```javascript
const CSRF_COOKIE = "APP-XSRF";
const CSRF_HEADER = "X-APP-CSRF";

function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const match = document.cookie
    .split("; ")
    .find((part) => part.startsWith(prefix));
  return match
    ? decodeURIComponent(match.slice(prefix.length))
    : null;
}

async function issueCsrfCookie() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("Could not fetch CSRF token");
  }

  const token = readCookie(CSRF_COOKIE);
  if (!token) {
    throw new Error("APP-XSRF cookie has not appeared or is unreadable");
  }
  return token;
}

async function updateProfile(displayName) {
  const token = await issueCsrfCookie();

  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [CSRF_HEADER]: token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error(`Update failed: HTTP ${response.status}`);
  }
  return response;
}
```

Here you must stop reading the old cookie name `XSRF-TOKEN` and stop sending the old header name `X-XSRF-TOKEN`. If the server changed both names while the frontend updated only one, `CsrfFilter` will fail to locate either the expected token or the client-sent token.

This snippet assumes the app has `POST /api/profile` accepting JSON and an authorized caller. `credentials: "same-origin"` handles same-origin cookies; if the API is cross-origin, configure CORS and cookies explicitly rather than blindly switching to `"include"` without understanding cookie scope.

### Frontend Library Interceptors

Many frontend frameworks or HTTP libraries support default cookie/header conventions (usually `XSRF-TOKEN` and `X-XSRF-TOKEN`). When the server uses custom names, reconfigure the interceptor accordingly:

```javascript
// Pseudocode at the HTTP client configuration layer:
const xsrfConfiguration = {
  cookieName: "APP-XSRF",
  headerName: "X-APP-CSRF"
};
```

This is **not a universal API to copy-paste into every framework**. Actual syntax, same-origin behavior, cross-origin header attachment, and credentials requirements depend on the library and version. Inspect the final outgoing request in the Network panel rather than assuming "enabling the interceptor guarantees the right names."

## 8. HTML Forms: Renaming the Hidden Field Without Breaking Masking

With the handler in section 6, the request attribute remains `_csrf`, while `csrfToken.getParameterName()` returns `csrf_value`. Therefore Thymeleaf views should rely on metadata:

```html
<form action="/account/email" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save</button>
</form>
```

The rendered HTML becomes:

```html
<input type="hidden"
       name="csrf_value"
       value="<masked-token-from-request-handler>">
```

When the form submits:

```http
POST /account/email HTTP/1.1
Host: app.example
Cookie: APP-XSRF=<raw-token>
Content-Type: application/x-www-form-urlencoded

email=learner%40example.com&csrf_value=<masked-token>
```

`XorCsrfTokenRequestAttributeHandler` decodes the masked token from the `csrf_value` parameter back to raw so `CsrfFilter` can compare it against the expected cookie. There is **no need** to force forms to send raw tokens just because the cookie stores a raw token.

If a template hardcodes `name="_csrf"` after the repository changed the parameter to `csrf_value`, the handler will miss the token. Use `${_csrf.parameterName}` or update the field name precisely. Some Thymeleaf/Spring MVC integrations automatically inject the hidden CSRF field with `th:action`; avoid adding a duplicate field if automatic injection is already active.

## 9. Customizing Names Across Multiple Origins or Reverse Proxies

Cookie/header names must be evaluated in the **actual HTTP topology**. For example, a frontend at `https://app.example.com` calling a backend at `https://api.example.com`:

| Aspect | What to Verify |
| --- | --- |
| **Host-only cookies** | `APP-XSRF` issued by `api.example.com` can be sent back to the API, yet JavaScript on `app.example.com` cannot read it directly |
| **CORS** | Custom header `X-APP-CSRF` may appear in preflight; `Access-Control-Allow-Headers` must allow this exact name |
| **Credentials** | `fetch(..., {credentials: "include"})` and CORS `allowCredentials` must align if cookies cross origins |
| **`SameSite`** | Cookie policy evaluates *site*, which differs from *origin*; two subdomains can be same-site yet cross-origin |
| **`Secure` and HTTPS** | Secure cookies travel only over secure channels per browser rules; inspect TLS termination and forwarded headers |
| **`Path`** | A cookie with `Path=/app` will not be sent to `/api`, even with the right cookie name |
| **Proxy/WAF** | Some configurations strip custom headers; confirm `X-APP-CSRF` actually reaches the application |

Strict allowlist CORS configuration (snippet for a Spring MVC app):

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of(
        "GET", "POST", "PUT", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of(
        "Content-Type", "X-APP-CSRF"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", config);
    return source;
}
```

This illustrates registering the bean inside a `@Configuration` class with the remaining imports. Enable CORS handling in the security chain when needed:

```java
http.cors(Customizer.withDefaults());
```

**Important note:** even properly configured CORS **does not let JavaScript on `app.example.com` read a host-only cookie owned by `api.example.com`**. When the two origins are separate, design a JSON token-issuing endpoint for trusted frontends and pair it with a request handler accepting that token representation, rather than widening `Domain` scope recklessly.

Custom headers are compared case-insensitively per HTTP rules, yet stick consistently to `X-APP-CSRF` for readability, debugging, and WAF/CORS rules. Prefer ASCII letters and hyphens in header names; avoid underscores if proxy infrastructure has special stripping rules, and never reuse standard headers meant for other purposes like `Authorization` to carry CSRF tokens.

### Should You Use Cookie Name Prefixes?

In HTTPS applications requiring tight scope guarantees, browsers support **cookie name prefixes**:

| Prefix | Associated Cookie Rules |
| --- | --- |
| `__Secure-` | Cookie must be set with `Secure` from a valid HTTPS origin |
| `__Host-` | Cookie must have `Secure`, `Path=/`, and **no `Domain`** attribute to lock it to the host |

For instance, you can choose `__Host-APP-XSRF`, provided browser requirements are met. The prefix is not a special API on `CookieCsrfTokenRepository`; it is simply **part of the cookie name string itself**:

```java
repository.setCookieName("__Host-APP-XSRF");
repository.setCookieCustomizer(cookie -> cookie
    .path("/")
    .secure(true)
    .sameSite("Lax"));
// Do not set Domain for __Host- cookies.
```

The frontend must also read the exact string `"__Host-APP-XSRF"`. Prefixes help prevent certain cookie-scoping errors, though they **do not replace** XSS defenses, CSRF tokens, subdomain isolation, or sound authentication policies.

## 10. When Should You Rename, and When Shouldn't You?

Renaming can be necessary when integrating with a frontend that already follows a convention, standardizing headers across services, or avoiding cookie collisions across apps sharing a host. However, renaming alone neither increases token entropy nor improves `CsrfFilter` correctness.

**Valid reasons:**

- The frontend already has an interceptor with its own convention and updating the server is deliberate.
- Multiple apps share a host/path, causing default cookie names to collide; distinct names and scopes are needed.
- You want scope-enforcing cookie name prefixes (`__Host-...`) where the environment permits.
- There is an explicit, testable HTTP contract migration with a rollout plan.

**Insufficient reasons:**

- "Renaming the cookie makes the token more secret." Cookie names do not make tokens stronger.
- "Changing the header name because POST returns 403 without finding the root cause." The bug may be masking, session loss, CORS, or a missing token.
- "Setting the request attribute to match the cookie name so it's easier to remember." Those names live in different layers and do not need to match.
- "Disabling `HttpOnly` on all cookies because the SPA needs a token." Only the CSRF cookie read by JS justifies that consideration.

### Does Renaming Invalidate Active Tokens?

Distinguish three scenarios:

1. **Renaming only header/parameter:** the expected token in the repository can stay intact, yet older clients sending the old names will miss handler lookup.
2. **Renaming the cookie in `CookieCsrfTokenRepository`:** the updated repository no longer checks the old cookie name. An initial request may see the expected token as missing, emit the new cookie name, and reject old POSTs; clients must re-bootstrap before unsafe requests.
3. **Renaming the session attribute in `HttpSessionCsrfTokenRepository`:** the repository will not find tokens saved under the old attribute name; existing forms can fail until new tokens are generated/saved under the new name.

Do not equate renaming tokens with logging users out. Yet **in terms of compatibility**, it can effectively force clients to re-fetch tokens, particularly when cookie names or session attribute names change.

## 11. Rollout Plan When Changing Conventions on a Live System

Suppose the system currently uses:

```text
Old cookie:     XSRF-TOKEN
Old header:     X-XSRF-TOKEN
Old parameter:  _csrf
```

and is migrating to:

```text
New cookie:    APP-XSRF
New header:    X-APP-CSRF
New parameter: csrf_value
```

A lower-risk rollout should include these stages:

| Stage | Actions | Verification Criteria |
| --- | --- | --- |
| 1. Inventory | Identify all forms, SPAs, mobile/web clients, CORS, proxies, and multiple `SecurityFilterChain` beans | No undocumented token-sending sites remain |
| 2. Prepare frontend | Update cookie/header/parameter names in new code; remove scattered hardcoding | Unit tests and Network panel confirm right names |
| 3. Prepare backend | Configure repository/handler and cookie scope; plan compatibility for live sessions | Cookie → header/form → `CsrfFilter` tests pass |
| 4. Coordinate release | Align server and frontend assets; handle cached older JS and multi-tab sessions | Users obtain fresh tokens before unsafe requests |
| 5. Observe | Track CSRF error rates by route, client version, and exception type, **without logging real tokens** | No unexpected spike in `403` responses |
| 6. Clean up | Once safe, expire the old cookie with matching `Path`/`Domain`; remove any temporary compatibility paths | No clients remain on the old convention |

**Do not assume you can roll out by issuing both old and new cookies simultaneously and accepting any arbitrary header.** Supporting multiple names/values temporarily modifies a security barrier and requires explicit policy, threat-model review, and testing against cookie injection, cross-session tokens, and raw/masked confusion. Unless long-term dual support is essential, a clean cutover with a token re-bootstrap step is usually simpler and safer.

### Why Can Old Cookies Persist in the Browser?

Cookies are keyed by name plus scope (domain/path). Changing `setCookieName(...)` does not automatically delete cookies with the old name. A cookie-clearing `Set-Cookie` (`Max-Age=0`) must target the exact **name, Path, and Domain** used when the old cookie was issued. If an environment holds multiple cookies with varying paths, requests can carry multiple cookies and become hard to diagnose.

Never write user-facing instructions telling people to "clear all browser cookies" as a first-line fix; that destroys sessions and masks configuration bugs. Always verify `Set-Cookie`, cookie scope, and the bootstrap flow first.

### Multiple Tabs and Cached Frontend Assets

Tab A running cached older JavaScript keeps sending `X-XSRF-TOKEN`, while Tab B loaded the new build sending `X-APP-CSRF`. During transition, a backend accepting only the new name will give Tab A `403`. Handle this gracefully in UI: show an informative message, prompt reload, refresh the token, and preserve form input where appropriate. Never infinitely retry actions like money transfers, checkout orders, or state mutations.

## 12. `SecurityFilterChain`, Matchers, and Authorization Responsibilities

Renaming cookies/headers/parameters does not change which requests require CSRF checks.

```mermaid
flowchart TD
    A["POST /account/email"] --> B["FilterChainProxy selects SecurityFilterChain"]
    B --> C["CsrfFilter uses matching repository"]
    C --> D["Repository reads expected token from APP-XSRF"]
    D --> E["Request handler extracts X-APP-CSRF or csrf_value"]
    E --> F{"Resolved to valid raw token?"}
    F -- "Yes" --> G["Continue to remaining filters"]
    F -- "No" --> H["403 via AccessDeniedHandler"]
    G --> I["Authentication/Authorization"]
    I --> J["Controller if authorized"]
```

Under the default matcher, `GET`, `HEAD`, `OPTIONS`, and `TRACE` normally skip token checks; `POST`, `PUT`, `PATCH`, and `DELETE` normally require tokens. Renaming a header neither exempts a `POST` route from CSRF nor makes every `GET` require a token.

Because `permitAll()` belongs to authorization, `POST /login` can still get `403` if a CSRF token is missing. When multiple `SecurityFilterChain` beans exist, determine **the first chain matching the request**. Custom names on a web chain do not automatically apply to a separate API chain.

Never add `ignoringRequestMatchers("/api/**")` merely because an SPA sends the wrong header after a rename. Fix the contract and keep protection active for APIs relying on auto-sent browser credentials.

## 13. Unit Tests: Repository Emits the New Cookie and Metadata

Testing `CookieCsrfTokenRepository` directly confirms all three setters work **before requests reach `CsrfFilter`**. JUnit 5 + `spring-test` + `spring-security-web` example:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class CustomNamesCookieRepositoryTest {

    @Test
    void customCookieHeaderAndParameterAreConsistent() {
        var repository = CookieCsrfTokenRepository.withHttpOnlyFalse();
        repository.setCookieName("APP-XSRF");
        repository.setHeaderName("X-APP-CSRF");
        repository.setParameterName("csrf_value");

        var get = new MockHttpServletRequest("GET", "/csrf");
        var response = new MockHttpServletResponse();

        assertNull(repository.loadToken(get));

        CsrfToken generated = repository.generateToken(get);
        assertEquals("X-APP-CSRF", generated.getHeaderName());
        assertEquals("csrf_value", generated.getParameterName());
        assertNotNull(generated.getToken());

        repository.saveToken(generated, get, response);

        String cookieLine = response.getHeaders("Set-Cookie")
            .stream()
            .filter(value -> value.startsWith("APP-XSRF="))
            .findFirst()
            .orElseThrow();
        assertTrue(cookieLine.startsWith("APP-XSRF="));

        var next = new MockHttpServletRequest("POST", "/api/profile");
        next.setCookies(new Cookie("APP-XSRF", generated.getToken()));

        CsrfToken loaded = repository.loadToken(next);
        assertNotNull(loaded);
        assertEquals(generated.getToken(), loaded.getToken());
        assertEquals("X-APP-CSRF", loaded.getHeaderName());
        assertEquals("csrf_value", loaded.getParameterName());
    }

    @Test
    void oldCookieNameIsNotRecognizedAfterRename() {
        var repository = CookieCsrfTokenRepository.withHttpOnlyFalse();
        repository.setCookieName("APP-XSRF");

        var request = new MockHttpServletRequest();
        request.setCookies(new Cookie("XSRF-TOKEN", "old-token"));

        assertNull(repository.loadToken(request));
    }
}
```

In this test, the new cookie appears only in `Set-Cookie` on the **response**. To test `loadToken()` on a subsequent request, create a new `MockHttpServletRequest` and set the `APP-XSRF` cookie on it. Cookies from the response do not appear automatically in `get.getCookies()` of the original request.

`oldCookieNameIsNotRecognizedAfterRename()` illustrates why legacy frontends holding `XSRF-TOKEN` fail: the renamed repository ignores that cookie name. `"old-token"` is dummy test data, not a real token.

### Testing Deletion After Customizing the Cookie Name

On logout or token invalidation, the repository can call `saveToken(null, ...)`. Tests must verify deletion of **the new cookie name**, not the default name:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class CustomCookieDeleteTest {

    @Test
    void deleteUsesConfiguredCookieName() {
        var repository = CookieCsrfTokenRepository.withHttpOnlyFalse();
        repository.setCookieName("APP-XSRF");
        repository.setCookieCustomizer(cookie -> cookie.path("/"));

        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        repository.saveToken(null, request, response);

        String deletion = response.getHeader("Set-Cookie");
        assertNotNull(deletion);
        assertTrue(deletion.startsWith("APP-XSRF="));
        assertTrue(deletion.contains("Max-Age=0"));
        assertTrue(deletion.contains("Path=/"));
    }
}
```

Cookie deletion takes effect in **the browser after receiving the response**. It does not immediately erase cookies on the incoming request. If an old-named cookie used a different path/domain, a repository configured solely with the new name will not automatically delete the old cookie.

## 14. Unit Tests: Request Handler Reads the Custom Header/Form Parameter

Repository tests only prove **token names are generated and cookies are persisted**. To verify how the server resolves client-submitted tokens, test the request handler independently. Names must come from `CsrfToken` rather than hardcoded guesses.

### Plain Handler Reading the `X-APP-CSRF` Header

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class CustomHeaderResolveTest {

    @Test
    void readsOnlyConfiguredHeaderName() {
        CsrfToken expected = new DefaultCsrfToken(
            "X-APP-CSRF", "csrf_value", "expected-token");
        var handler = new CsrfTokenRequestAttributeHandler();

        var correct = new MockHttpServletRequest("POST", "/api/save");
        correct.addHeader("X-APP-CSRF", "client-token");
        assertEquals("client-token",
            handler.resolveCsrfTokenValue(correct, expected));

        var old = new MockHttpServletRequest("POST", "/api/save");
        old.addHeader("X-XSRF-TOKEN", "client-token");
        assertNull(handler.resolveCsrfTokenValue(old, expected));

        var wrongValue =
            new MockHttpServletRequest("POST", "/api/save");
        wrongValue.addHeader("X-APP-CSRF", "incorrect-token");
        assertEquals("incorrect-token",
            handler.resolveCsrfTokenValue(wrongValue, expected));
    }
}
```

**Key takeaway:** the handler returning `"incorrect-token"` does not mean it validated that token. `CsrfFilter` compares against the expected raw token and rejects mismatches.

### XOR Handler Reading the Renamed `csrf_value` Parameter

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

import static org.junit.jupiter.api.Assertions.*;

class CustomParameterResolveTest {

    @Test
    void maskedFormUsesConfiguredParameterName() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-APP-CSRF", "csrf_value", "raw-test-token");
        var handler = new XorCsrfTokenRequestAttributeHandler();

        var get = new MockHttpServletRequest("GET", "/form");
        handler.handle(get, new MockHttpServletResponse(), () -> stored);
        CsrfToken exposed =
            (CsrfToken) get.getAttribute("_csrf");

        assertNotNull(exposed);
        assertEquals("csrf_value", exposed.getParameterName());
        assertNotEquals(stored.getToken(), exposed.getToken());

        var correct =
            new MockHttpServletRequest("POST", "/form");
        correct.addParameter("csrf_value", exposed.getToken());
        assertEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(correct, stored));

        var oldName =
            new MockHttpServletRequest("POST", "/form");
        oldName.addParameter("_csrf", exposed.getToken());
        assertNull(handler.resolveCsrfTokenValue(oldName, stored));
    }
}
```

This test proves **the `_csrf` request attribute name can stay unchanged**, while the form parameter name becomes `csrf_value`. Simultaneously, the form value remains a **masked token** for the XOR handler to decode, not necessarily the raw token held in the cookie.

### Testing the Hybrid Handler with Custom Names

With `AppCsrfTokenRequestHandler` from section 6, you can test both branches:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class AppCsrfHandlerTest {

    @Test
    void acceptsRawCustomHeaderAndMaskedCustomForm() {
        CsrfToken expected = new DefaultCsrfToken(
            "X-APP-CSRF", "csrf_value", "raw-expected-token");
        var handler = new AppCsrfTokenRequestHandler();

        var view = new MockHttpServletRequest("GET", "/form");
        handler.handle(
            view, new MockHttpServletResponse(), () -> expected);
        CsrfToken exposed =
            (CsrfToken) view.getAttribute("_csrf");
        assertNotNull(exposed);

        var api = new MockHttpServletRequest("POST", "/api/save");
        api.addHeader("X-APP-CSRF", expected.getToken());
        assertEquals(expected.getToken(),
            handler.resolveCsrfTokenValue(api, expected));

        var form = new MockHttpServletRequest("POST", "/form");
        form.addParameter("csrf_value", exposed.getToken());
        assertEquals(expected.getToken(),
            handler.resolveCsrfTokenValue(form, expected));
    }
}
```

The test shows the repository provides one raw token, yet **two distinct valid submission paths** can work when the hybrid handler is designed to handle both properly. The new cookie name need not appear inside the request handler because the handler is not where the expected cookie is looked up.

## 15. MockMvc: Testing the `Set-Cookie` → Cookie + Header Round Trip

To test the full flow with Spring Boot 3.x, `spring-security-test`, and section 6's configuration, we need both `GET /csrf` and `POST /api/profile`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @PostMapping("/api/profile")
    ResponseEntity<Void> save() {
        return ResponseEntity.noContent().build();
    }
}
```

Assume `GET /csrf` is handled by `CsrfBootstrapController` and returns `204`. Test:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CustomCsrfNamingFlowTest {

    @Autowired
    MockMvc mvc;

    @Test
    void onlyCustomCookieAndHeaderPassCsrf() throws Exception {
        MvcResult bootstrap = mvc.perform(get("/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        String setCookie = bootstrap.getResponse()
            .getHeaders("Set-Cookie")
            .stream()
            .filter(value -> value.startsWith("APP-XSRF="))
            .findFirst()
            .orElseThrow();

        String rawToken = setCookie
            .split(";", 2)[0]
            .substring("APP-XSRF=".length());
        assertFalse(rawToken.isBlank());

        Cookie customCookie = new Cookie("APP-XSRF", rawToken);

        // Browser sends cookie yet client omits explicit token.
        mvc.perform(post("/api/profile").cookie(customCookie))
            .andExpect(status().isForbidden());

        // Frontend still uses the old header name.
        mvc.perform(post("/api/profile")
                .cookie(customCookie)
                .header("X-XSRF-TOKEN", rawToken))
            .andExpect(status().isForbidden());

        // New header name yet mismatched value.
        mvc.perform(post("/api/profile")
                .cookie(customCookie)
                .header("X-APP-CSRF", "incorrect"))
            .andExpect(status().isForbidden());

        // Same cookie and raw token sent with the right new header.
        mvc.perform(post("/api/profile")
                .cookie(customCookie)
                .header("X-APP-CSRF", rawToken))
            .andExpect(status().isNoContent());
    }
}
```

**Assumptions:** the controller and section 6's `SecurityFilterChain` are present; `POST /api/profile` returns `204` and the mock account is authorized. Projects with different statuses or permissions should update assertions accordingly. `MockMvc` simulates Servlet requests/responses and **does not reproduce all cookie policies of real browsers**. After this test, still verify `Secure`, `SameSite`, `Path`, `Domain`, and CORS using real browsers or HTTP clients in your deployment environment.

### Why Doesn't `.with(csrf())` Prove the New Names Work?

`spring-security-test` offers the helper:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

// Illustrative inside a test that already has MockMvc:
mockMvc.perform(post("/api/profile").with(csrf()));
mockMvc.perform(post("/api/profile")
    .with(csrf().useInvalidToken()));
```

The helper is useful for testing that the filter accepts valid or invalid tokens. However, it **does not prove** the browser receives a cookie named `APP-XSRF`, that the frontend reads that cookie, or that it sends `X-APP-CSRF`. When the topic is **naming conventions**, end-to-end testing with real cookie/header exchanges is essential.

## 16. Diagnosing HTTP 403 After Renaming

A `403` response can stem from a **missing token**, **wrong name**, **raw/masked mismatch**, **lost session/cookie**, or **authorization**, so diagnose systematically.

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Response sets `APP-XSRF` yet JavaScript reads `null` | Cookie has `HttpOnly`, different host/path, wrong `Secure`, or browser blocked it | DevTools → Cookies and `Set-Cookie` |
| JavaScript reads `XSRF-TOKEN` and still sees an old value | Old cookie wasn't cleared; repository already moved to `APP-XSRF` | Exact cookie name and existing cookies |
| Browser holds `APP-XSRF`, POST sends cookie yet returns `403` | Client omitted token in header/form | Network → Request Headers and form data |
| POST sends `X-XSRF-TOKEN`, server expects `X-APP-CSRF` | Old header not read by handler | `csrfToken.getHeaderName()` and actual request |
| POST sends `X-APP-CSRF` yet token fails | Client read stale cookie, expired lifecycle, or raw/masked format mismatch | Cookie name read by client and request handler |
| Form still renders `name="_csrf"` after `setParameterName("csrf_value")` | Request handler looks for the new form parameter | Rendered HTML and request payload |
| Controller using `@RequestAttribute("csrf_value")` gets `null` | Confused form parameter with `_csrf` request attribute | Handler `setCsrfRequestAttributeName(...)` |
| SPA sends raw token to default XOR handler | XOR resolver expects masked token | Inspect `csrfTokenRequestHandler(...)` |
| Cookie never reaches `/api` | Wrong `Path`, wrong `Domain`, or HTTPS/cookie policy | Request URL and cookie attributes |
| Cross-origin `OPTIONS` preflight fails | CORS doesn't allow `X-APP-CSRF` header or credentials | CORS allowed headers/origins/methods |
| Failures begin right after login/logout | CSRF token cleared while client holds old value | Auth response and bootstrap step |
| Only some nodes return errors | Session repository doesn't share the same session | Load balancer / session store |
| Valid token yet still returns `403` | Authorization or another filter | Filter chain and actual exception |

### A Practical DevTools Workflow

1. **Confirm the token-issuing response:** which request generates `APP-XSRF`? Does the response actually contain `Set-Cookie`? If not, either the token wasn't loaded or the cookie already exists.
2. **Confirm the cookie in the browser:** is it named `APP-XSRF`, with the right host/path and `Secure`/`SameSite`, and can JavaScript read it?
3. **Confirm the unsafe request:** does it carry `Cookie: APP-XSRF=...` and `X-APP-CSRF` (or `csrf_value` in the form)?
4. **Confirm token resolution:** is the header treated as raw or masked? Does the form parameter have the right name?
5. **Confirm token state:** after login/logout, session timeout, or cookie rename, does a fresh token need to be bootstrapped?
6. **Confirm the actual chain:** which chain does the URL match? Is the failure from `CsrfFilter`, authorization, CORS, or another filter?

Temporary logging can be enabled in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Look for clues regarding the chain, `MissingCsrfTokenException`, `InvalidCsrfTokenException`, and rejection point. **Never log raw tokens, `JSESSIONID`, auth cookies, or user data.** In production systems, logging error types and configured header/cookie names is sufficient in most situations; use TRACE only temporarily during controlled investigations.

### Distinguishing `MissingCsrfTokenException` and `InvalidCsrfTokenException`

Spring Security can differentiate between no expected token saved yet and an expected token saved yet mismatched by the client. Thus a **missing header** does not guarantee every version/config throws an exception named *Missing*: if the repository already holds an expected token, omitting the header can still classify as an invalid token. Inspect exception details alongside repository and request-handler state rather than guessing solely from the class name.

A `POST` with no expected token yet can also trigger a deferred repository to generate a token/cookie **while** the filter rejects and returns `403`. Seeing `Set-Cookie` on an error response does not prove the request was accepted. Clients must fetch tokens through the bootstrap flow and submit proper requests.

## 17. Security Notes When Renaming Tokens

Cookie/header/parameter names belong to **the communication protocol**; they do not inherently create stronger CSRF resistance. The module's defense layers must all stay intact:

| Defense Layer | Relation to Renaming Tokens |
| --- | --- |
| **`CsrfFilter`** | Checks the expected token; never bypass it just so clients can keep old names |
| **XOR masking** | Reduces static raw token reflection in compressed HTML; independent of field names |
| **CORS** | New custom headers must be allowed in preflight for trusted origins |
| **CSP and XSS defenses** | Malicious same-origin scripts can read/use CSRF tokens; new names do not stop XSS |
| **HTTPS, HSTS, `Secure` cookie** | Protects transport/cookies in production |
| **`SameSite` cookie** | Reduces some cross-site cookie transmissions; does not replace tokens |
| **`HttpOnly` cookie** | Must distinguish CSRF cookies JS may need to read from login cookies protected separately |
| **HTTP firewall** | May reject unusual requests/headers; inspect when custom headers fail to reach the backend |
| **Session management** | Session-backed tokens depend on active sessions, timeouts, and logout/login |

### Custom Names Do Not Make Tokens Harder to Guess

A secure CSRF token must be generated with sufficient randomness and verified against the proper source. Replacing `_csrf` with `csrf_value` **is not a secret key**. Attackers can discover or guess field names; CSRF protection never relies on hiding header/parameter names.

### Cookie Scope and Double-Submit Cookies

`CookieCsrfTokenRepository` uses the cookie–header pattern. Cookies holding the expected token are vulnerable to **cookie injection/tossing** if `Domain` is widened across untrusted subdomains. Therefore:

- Prefer host-only cookies whenever the frontend and architecture permit.
- Never share the CSRF cookie across all of `*.example.com` just to work around a frontend unable to read an API cookie.
- Consider cookie name prefixes and HTTPS where appropriate.
- If your threat model requires strict token binding to a session, evaluate a corresponding repository/CSRF design rather than assuming renaming the cookie solves it.

For a completely stateless API using bearer tokens **explicitly attached in headers by the client**, the CSRF threat model differs from cookie-authenticated flows. Yet an API carrying a JWT inside a browser-auto-sent cookie must still be assessed for CSRF risk. Never equate "REST" or "stateless" with needing no CSRF protection.

### Servlet and Reactive Have Different APIs

In WebFlux, instead of Servlet's `CsrfTokenRepository`/`CsrfTokenRequestHandler`, Spring Security uses `ServerWebExchange`-based APIs such as `ServerCsrfTokenRepository` and `ServerCsrfTokenRequestHandler`, together with `CsrfWebFilter`. Synchronizing **cookie name, header name, parameter name, and raw/masked tokens** still matters conceptually, but never copy `HttpSecurity` code from this lesson directly into `ServerHttpSecurity`.

## 18. Questions and Practice Exercises

1. Distinguish the CSRF cookie name, HTTP header, form parameter, request attribute, and session attribute. When can two `_csrf` identifiers appear together yet serve different functions?
2. When `CookieCsrfTokenRepository` renames its cookie to `APP-XSRF`, which parts of JavaScript must change?
3. When calling `setHeaderName("X-APP-CSRF")`, why must you inspect both CORS allowed headers and frontend interceptors?
4. When calling `setParameterName("csrf_value")`, why do templates using `${_csrf.parameterName}` adapt more gracefully than templates hardcoding `_csrf`?
5. Why does `HttpSessionCsrfTokenRepository` not issue a separate CSRF cookie merely because you renamed the header/parameter?
6. With masked forms and a raw-cookie SPA, how do you choose a request handler so both work without disabling CSRF?
7. A request sends the `APP-XSRF` cookie yet sends the `X-XSRF-TOKEN` header. Identify which step fails to find the client token and how to fix it.
8. A new backend issues `APP-XSRF`, yet users still see `XSRF-TOKEN` in their browser. Is that necessarily a bug in the repository? How do you expire the old cookie within the exact scope?
9. Why does the custom cookie `__Host-APP-XSRF` require `Secure`, `Path=/`, and no `Domain`?
10. Design unit tests proving `setCookieName`, `setHeaderName`, and `setParameterName` take effect independently. Which test checks `Set-Cookie`, and which checks the request handler?
11. Design a MockMvc test verifying `POST` succeeds only when both the new cookie and new header hold valid values; also test the new form parameter.
12. Plan a migration from `XSRF-TOKEN`/`X-XSRF-TOKEN`/`_csrf` to custom conventions without breaking cached older frontend tabs en masse.
13. Why does `permitAll()` still fail to let `POST /login` skip CSRF even after changing the header name?
14. An SPA on `app.example.com` cannot read a host-only cookie from `api.example.com`. Why should widening cookie `Domain` not be your default fix?

**Remember:** **The cookie name determines only where the repository stores/looks up the expected token; the header name and parameter name determine how the request handler reads the client-submitted token.** The `_csrf` request attribute, session attributes, login cookies, and raw/masked representations are separate concepts. To change CSRF conventions safely in Spring Security Servlet, configure **repository → handler → form/SPA → CORS/cookie scope in lockstep**, test real requests, and plan token refresh during transitions.
