# Safe Methods Are Strictly for Read Actions

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Distinguish **safe HTTP methods** from **unsafe methods** and from **idempotency**.
- Explain why `GET`, `HEAD`, `OPTIONS`, and `TRACE` are considered safe under HTTP semantics, while recognizing `TRACE`'s distinct security limitations.
- State the rule that **`GET` and `HEAD` must not perform client-intended business state changes**, even if an endpoint is named "logout", "delete", or "confirm".
- Analyze the consequences of using `GET` to mutate state: browsers can load links, images, embedded resources, crawlers, or prefetch mechanisms **without a CSRF token**.
- Understand Spring Security's default rule: `CsrfFilter` on **Servlet** and `CsrfWebFilter` on **Reactive/WebFlux** normally do not require a CSRF token for safe methods, whereas `POST`, `PUT`, `PATCH`, and `DELETE` normally require a token.
- Design Spring MVC/WebFlux endpoints for **read** and **write** operations using proper HTTP methods, using token-protected POST forms when modifying data.
- Write tests verifying that `GET` causes no business mutations and write requests missing or carrying wrong CSRF tokens are rejected; distinguish CSRF, authentication, CORS, and authorization errors.

## 1. Why Does CSRF Protection Rely on HTTP Semantics?

Suppose an application allows disabling multi-factor authentication via a URL:

~~~http
GET /security/disable-mfa HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_OF_ALICE
~~~

If a `GET` request **immediately disables MFA**, the application faces a severe risk. The user did not necessarily click a "Disable MFA" button in a legitimate UI; the browser may visit the URL via a link on another website, an automated preloader, or a link scanner. Depending on cookie policy, the request may carry the login session.

Meanwhile, Spring Security **does not require a CSRF token on `GET` by default** because `GET`'s standard semantics are **retrieving a resource representation**, not requesting a state change.

This establishes a **critical contract** between HTTP design and CSRF defense:

> **Safe methods are reserved for reading/observing resources. If an application wants a client to perform a business mutation, it must use an appropriate unsafe method and apply necessary security checks, including CSRF protection when browser credentials are sent automatically.**

The bug lies in **the endpoint using the wrong HTTP method**, not in Spring Security "forgetting" to check CSRF on `GET`.

This lesson belongs to the **SPRING_SECURITY_HTTP_PROTECTION** module, where HTTP and browser defense layers—CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management—combine to protect both **Servlet** and **Reactive** applications.

## 2. What Does "Safe" Mean?

Under HTTP semantics, a request method is **safe** if the client **neither requests nor expects** a state change on the server as the intended result of that request. This is sometimes phrased simply as **"for read actions only"**.

However, be precise:

- **A read-only `GET`** may generate **access logs, metrics, traces, technical counters, or cache computations** as server-managed side effects. Such incidental/unrequested side effects **do not alter the definition of safe**.
- Conversely, **`GET /transfer?amount=1000`**, **`GET /delete?id=5`**, **`GET /approve?order=123`**, or **`GET /logout`** that actually mutates user state **violates the safe contract** if those endpoints execute the action immediately.
- Endpoint names or paths do not decide safety: **actual code behavior** is what must be inspected.
- "Safe" describes **request semantics**, **not** automatic immunity to all attacks. A `GET` reading private data still requires authentication/authorization and data-leakage protections.

### 2.1. The Four Methods Considered Safe

| Method | Standard Purpose | Expected Application Behavior | Security Notes |
|---|---|---|---|
| **`GET`** | Request a representation of a resource | Read a page, fetch a list, or view details | Must not perform deletion, purchases, permission changes, logout, or writes |
| **`HEAD`** | Same as `GET` without sending a response body | Check metadata, resource existence, ETag, or modification time | Handlers sharing logic with `GET` must likewise **cause no business mutations** |
| **`OPTIONS`** | Query communication options for a resource/server | Return supported methods/capabilities, support CORS preflight | Preflight **must not execute business actions** |
| **`TRACE`** | Request loop-back diagnostics | If supported, echoes the request message per standard semantics | Usually should be **disabled in production** to reduce sensitive-info reflection risks; being listed as safe **does not mean enabling it** |

`TRACE` appears in the safe-methods list and the list Spring Security skips by default for CSRF, yet it carries its own risks. Never enable `TRACE` merely because it is labeled safe; restrict it at the web server, proxy, firewall, or container configuration level as appropriate.

### 2.2. Methods That Typically Mutate State

| Method | Typical Semantics | Safe? | Idempotent per HTTP Semantics? | CSRF Under Default Config? |
|---|---|---|---|---|
| `GET` | Read resource | **Yes** | Yes | Normally does not require token |
| `HEAD` | Read metadata/headers | **Yes** | Yes | Normally does not require token |
| `OPTIONS` | Inspect communication options | **Yes** | Yes | Normally does not require token |
| `TRACE` | Request diagnostics | **Yes** | Yes | Normally does not require token |
| `POST` | Request processing that may create/modify state | No | Not guaranteed | **Normally requires token** |
| `PUT` | Create or replace target resource state | No | **Yes** | **Normally requires token** |
| `PATCH` | Partially update a resource | No | Not guaranteed | **Normally requires token** |
| `DELETE` | Delete target resource/association | No | **Yes** | **Normally requires token** |

The table describes **standard semantics** and typical default CSRF behavior; applications can customize matchers or support extension methods.

**Common confusion:** **Idempotent differs from Safe.**

- **Idempotent:** Sending the same request once or multiple times has the same **intended effect on server state**. For example, `DELETE /cart/items/7` deletes an item the first time, and subsequent calls do not delete it again.
- **Safe:** The client does not request any intentional state change. `DELETE` can be idempotent yet is **not safe** because it requests deleting data.
- Therefore, **never skip CSRF for `PUT`/`DELETE` merely because they are idempotent**.

A `GET` request may return different data across two calls because external data changed; that does not make it an unsafe method.

## 3. Why Is `GET` Especially Dangerous If Used to Mutate Data?

### 3.1. Browsers and Automated Systems Access `GET` Without Confirmation

`GET` requests can originate from many sources:

- Users opening a link with a single click or pasting a URL into the address bar.
- External websites embedding links, iframes, images, or external resources pointing to the target application.
- Browsers, proxies, extensions, or clients configured for **prefetch/prerender**.
- Search engine crawlers, link-checking bots, and URL previewers.
- Caches or automated resource-fetching systems.

These actors issue `GET` requests because they **assume `GET` is read-only**. It is not their job to detect that a backend accidentally uses `GET` to delete data or modify permissions.

A flawed design example:

~~~html
<a href="/cart/checkout?confirm=true">Pay now</a>
~~~

If `GET /cart/checkout?confirm=true` actually charges money or places an order, a link prefetcher can cause unintended consequences. Renaming the URL to `/confirmCheckout` does not fix the issue; the **state-changing action** must move to an appropriate HTTP method and security flow.

### 3.2. `SameSite=Lax` Cookies Do Not Guarantee Blocking Cross-Site `GET`s

Some browsers can send `SameSite=Lax` cookies in **cross-site top-level navigations using safe methods**, such as opening a `GET` link targeting the application.

~~~html
<!-- Illustration of a badly designed side-effecting URL -->
<a href="https://app.example.com/security/disable-mfa">
  View security policy
</a>
~~~

If the application handles this `GET` by disabling MFA and the browser sends the session cookie, a navigation meant to be "read-only" becomes CSRF.

Whether a specific attack path succeeds depends on cookie `Domain`/`Path`/`Secure`/`SameSite`, browser behavior, whether the URL is followed, and other authentication conditions. Never claim cookies are always sent on every cross-site `GET`. What is certain is that **`SameSite` cannot fix a semantically broken `GET` endpoint**.

### 3.3. CORS Is Not a Firewall for Side-Effecting `GET`s

CORS primarily governs whether cross-origin JavaScript can read responses and controls certain requests requiring preflight. A `GET` navigation or cross-site image load can be sent by the browser **even when the source site's JavaScript cannot read the response**.

If the server performs the action **upon receiving the `GET`**, preventing the external page from reading the response does not undo that impact.

Conclusion: **never use CORS or unreadable responses to justify state-changing `GET` endpoints**.

### 3.4. Consequence Diagram

~~~mermaid
sequenceDiagram
    actor U as User
    participant X as External Website / Link Fetcher
    participant B as Browser
    participant S as Spring Application

    U->>B: Holds active login session
    X-->>B: GET link to sensitive endpoint
    B->>S: GET /security/disable-mfa + cookie if permitted
    S->>S: Misimplemented endpoint: mutates state
    S-->>B: HTTP response
    Note over S: Default CSRF does not check GET
    Note over U,S: Impact occurs without POST + CSRF token
~~~

The diagram illustrates an **endpoint design flaw**; it does not imply Spring Security exposes `/security/disable-mfa` by default.

## 4. Proper Design: `GET` Reads; `POST`/`PUT`/`PATCH`/`DELETE` Write

Suppose a user wants to switch their account theme from `light` to `dark`.

**Flawed design:**

~~~http
GET /settings/theme?value=dark HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
~~~

If this request **immediately changes the setting**, it is no longer a safe `GET`. Query strings are merely a way to pass parameters in a URL—they **do not turn a write operation into a read operation**.

**Appropriate design:**

~~~http
GET /settings/theme HTTP/1.1
Host: app.example.com
~~~

Returns the form or current theme info.

~~~http
POST /settings/theme HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=VALID_CSRF_TOKEN
~~~

The server verifies permissions and the token before saving the value.

For APIs:

~~~http
GET /api/preferences HTTP/1.1
Host: app.example.com
~~~

Returns the current resource without modifying data.

~~~http
PUT /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json
X-CSRF-TOKEN: VALID_CSRF_TOKEN

{"theme":"dark"}
~~~

`PUT` is an unsafe method—even though typically idempotent—so it falls under default CSRF validation. The client must also send authentication credentials and hold proper authorization.

### 4.1. What If `GET` Only Displays a Confirmation Page?

A `GET` can **render a form asking the user to confirm an action**, provided it has not executed the action yet. For example:

- `GET /account/delete/confirm`: only displays consequence details and a confirmation button.
- `POST /account/delete`: accepts the confirmation request, checks CSRF and extra authentication if business rules require it, and only then deletes data.
- `GET /logout` in default Spring Security setups: can serve a **confirmation page**.
- `POST /logout`: performs logout when the request is valid.

Rendering a confirmation form via `GET` does not itself mutate state. However, if a `GET` handler "displays a form while pre-deleting part of the data", it still violates safe semantics.

### 4.2. What If the Action Is Very Small—Can `GET` Be Used?

No. Marking something "read", toggling a feature, clicking like, deleting a row, applying a promo code, confirming an email, or changing permissions are all **impactful business operations** when intentionally requested by the client.

The distinct exception to analyze is passive technical side effects like logging, caching, or metrics automatically performed by the server while reading. **They do not create an exception allowing `GET` to be used for business data updates.**

### 4.3. Is a Link Triggering a `POST` via JavaScript Enough?

One option is a `button` calling `fetch("/account/delete", {method:"POST",...})` with a valid CSRF token. However, **do not depend exclusively on JavaScript** when a plain HTML `POST` form can meet the requirement.

Example of a safe logout button that works without JavaScript:

~~~html
<form method="post" action="/logout">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Log out</button>
</form>
~~~

In a real system, `SERVER_ISSUED_TOKEN` must be rendered with the request/session's actual CSRF token, never hardcoded.

## 5. How Does Spring Security Apply CSRF by HTTP Method by Default?

### 5.1. Defaults on Servlet

In Spring Security Servlet, `CsrfFilter` uses a matcher to determine which requests require a CSRF token. The default rule normally **does not require a token for**:

- `GET`;
- `HEAD`;
- `TRACE`;
- `OPTIONS`.

Other methods—typically `POST`, `PUT`, `PATCH`, and `DELETE`—normally **require a CSRF token**. For endpoints using cookies or browser-auto-sent authentication, this assumption must be preserved.

~~~mermaid
flowchart TD
    A[HTTP Request] --> B{Safe method per default matcher?}
    B -- GET/HEAD/OPTIONS/TRACE --> C[No CSRF token required]
    B -- POST/PUT/PATCH/DELETE --> D[CSRF token required per config]
    C --> E[Proceed to other security steps]
    D --> F{Valid token?}
    F -- No --> G[Reject, usually 403]
    F -- Yes --> E
    E --> H[Authentication, authorization, and business logic]
~~~

Notice that **"does not require a CSRF token" does not mean "needs no other protection"**. A `GET` reading account data must still pass authentication/authorization if the data is not public.

Illustrative Servlet configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults()) // Keep the default CSRF policy.
            .build();
    }
}
~~~

There is no need to write a custom matcher just to repeat the default safe methods. Unnecessary customization can inadvertently omit new endpoints or less common HTTP methods.

### 5.2. Defaults on Reactive/WebFlux

On Reactive, `CsrfWebFilter` and `ServerHttpSecurity` provide matching method-classification behavior:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(authorize -> authorize
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

A `GET` through WebFlux can still be blocked by **authentication/authorization**, even without needing a CSRF token. A `POST` lacking a valid token is typically blocked at CSRF, depending on the active security chain and entry point.

### 5.3. Custom Matchers Can Alter Behavior

Developers can customize matchers to ignore certain endpoints or redefine CSRF scope. Therefore, if you observe `POST /settings` working without a token, never conclude Spring Security ignores `POST` by default; verify:

1. Did the request actually traverse the intended `SecurityFilterChain`/`SecurityWebFilterChain`?
2. Is CSRF disabled in that chain?
3. Does `ignoringRequestMatchers` or equivalent exclude that URL?
4. Does another security chain with narrower `securityMatcher` match first?
5. With what method/path does the reverse proxy forward the request?

**Do not infer how filters apply solely from `@GetMapping` or `@PostMapping` annotations on controllers.** Filters inspect the incoming HTTP request before controllers run.

### 5.4. Why Not "Fix" a Side-Effecting `GET` by Requiring CSRF Tokens on `GET`?

Technically, a CSRF matcher can be configured to require tokens on `GET`. Yet this is **not the preferred solution** for a semantically broken `GET` endpoint:

- Browsers, crawlers, prefetchers, and caches still inherently treat `GET` as a read action.
- Ordinary `GET` links will lack tokens, breaking compatibility and usability.
- Placing tokens into URLs so `GET` "carries a token" risks leaking values via history, logs, and `Referer`.
- Other HTTP-compliant layers (caching, retries, navigation) remain broken by side-effecting `GET`s.

The right fix is **moving the operation to an appropriate `POST`/`PUT`/`PATCH`/`DELETE` method** while retaining CSRF protection for requests with automatically sent credentials.

## 6. Spring MVC Example: Reading with `GET`, Updating with `POST`

The minimal example below uses an in-memory map to illustrate HTTP semantics. This is **not a production storage pattern**; production needs services, databases, permission checks, and proper safeguards.

~~~java
import java.security.Principal;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/preferences")
class PreferencesController {

    private final Map<String, String> themeByUser =
            new ConcurrentHashMap<>();

    record ThemeInput(String theme) {}

    @GetMapping
    Map<String, String> read(Principal principal) {
        // Read-only: do not write themeByUser or update preferences.
        String theme = themeByUser.getOrDefault(
                principal.getName(), "light");
        return Map.of("theme", theme);
    }

    @PostMapping
    ResponseEntity<Void> change(
            Principal principal,
            @RequestBody ThemeInput input) {
        String requested = input.theme();
        if (!Set.of("light", "dark").contains(requested)) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid theme");
        }

        // Write operation lives in POST.
        themeByUser.put(principal.getName(), requested);
        return ResponseEntity.noContent().build();
    }
}
~~~

Assuming this controller is protected by the `SecurityFilterChain` in Section 5:

- `GET /api/preferences` only reads the authenticated user's theme; **requires no CSRF token** yet still requires authorization.
- `POST /api/preferences` changes the theme; **requires a CSRF token** when the chain has default CSRF enabled.
- With a JSON body, legitimate clients typically send the token in an **HTTP header**, as CSRF handlers do not automatically look for tokens inside arbitrary JSON properties.

Valid request:

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json
X-CSRF-TOKEN: VALID_TOKEN

{"theme":"dark"}
~~~

`VALID_TOKEN` stands for an actual token issued by Spring Security and accepted by the request handler. If the user lacks permissions, a valid token **still does not replace** authentication/authorization.

### 6.1. Server-Rendered Form Case

For a settings screen:

~~~html
<!-- GET /settings: returns form page reading current settings -->
<form action="/settings/theme" method="post">
  <label for="theme">Display mode</label>
  <select id="theme" name="theme">
    <option value="light">Light</option>
    <option value="dark">Dark</option>
  </select>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save settings</button>
</form>
~~~

Thymeleaf replaces `th:name` and `th:value` with the framework-supplied CSRF token name/value. With `th:action` integrations, the CSRF field may be added automatically; when writing manually, inspect final HTML to avoid duplicate fields.

`GET /settings` only renders the UI; **`POST /settings/theme`** applies changes after the CSRF step. Never use `GET /settings/theme?value=dark` in place of `POST`.

### 6.2. Distinguishing `GET` with Query Parameters from Side-Effecting `GET`

Query parameters are completely normal in read requests:

~~~http
GET /products?category=book&sort=price HTTP/1.1
~~~

This remains a safe `GET` as long as the server only returns filtered/sorted data.

Conversely:

~~~http
GET /orders/42?status=paid HTTP/1.1
~~~

cannot be considered safe if the server actually flips the order status to `paid` because of the query parameter. **URL structure does not determine safety; business code does.**

## 7. Spring WebFlux Example: Keeping Safe Semantics in Reactive Flows

In WebFlux too, `GET` methods must only read. Returning `Mono` or `Flux` from a handler does not alter HTTP semantics.

~~~java
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/preferences")
class ReactivePreferencesController {

    private final Map<String, String> themeByUser =
            new ConcurrentHashMap<>();

    record ThemeInput(String theme) {}

    @GetMapping
    Mono<Map<String, String>> read(ServerWebExchange exchange) {
        return exchange.getPrincipal().map(principal ->
            Map.of("theme",
                themeByUser.getOrDefault(principal.getName(), "light")));
    }

    @PostMapping
    Mono<ResponseEntity<Void>> change(
            ServerWebExchange exchange,
            @RequestBody Mono<ThemeInput> input) {

        return Mono.zip(exchange.getPrincipal(), input)
            .map(tuple -> {
                String requested = tuple.getT2().theme();
                if (!Set.of("light", "dark").contains(requested)) {
                    throw new ResponseStatusException(
                            HttpStatus.BAD_REQUEST, "Invalid theme");
                }

                themeByUser.put(tuple.getT1().getName(), requested);
                return ResponseEntity.<Void>noContent().build();
            });
    }
}
~~~

In this example:

- The `GET` handler only reads a data structure.
- The `POST` handler validates input and applies the update inside the subscribed pipeline.
- WebFlux's security `WebFilterChain` handles authentication/authorization and CSRF outside the handler.
- The demo uses an in-memory map and **does not replace** production persistence or fine-grained authorization checks.

If a reactive `GET` handler calls a service with side effects, such as `Mono.fromRunnable(() -> updateDatabase())`, **returning `Mono` does not make that side effect safe**. Evaluate actual behavior when the publisher is subscribed.

## 8. `HEAD`, `OPTIONS`, and `TRACE`: Details Not to Overlook

### 8.1. `HEAD` Must Preserve Read Semantics

A `HEAD` request asks for metadata such as status, content type, ETag, and length without fetching a response body. Spring MVC typically supports `HEAD` automatically for matching `GET` handlers; this makes side-effecting `GET`s doubly dangerous because a mere resource check can trigger unintended logic.

Example:

~~~http
HEAD /documents/123 HTTP/1.1
Host: app.example.com
~~~

The application can verify the document exists and return metadata **without transitioning the document to "approved"**, marking a payment complete, or deleting the resource.

A read action may produce access logs or metrics, yet must not inadvertently **execute impactful business operations**.

### 8.2. `OPTIONS` and CORS Preflight

Browsers may send a preflight request:

~~~http
OPTIONS /api/preferences HTTP/1.1
Host: api.example.com
Origin: https://ui.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Here `OPTIONS` asks the server whether JavaScript from the source origin may perform a cross-origin request with the desired method/headers. **Preflight is not a business `POST`**, so never use it to update data.

Key points:

- The server handles `OPTIONS`/preflight according to CORS configuration.
- Only after preflight succeeds (when required) does the browser send the **actual `POST`**.
- The `POST` still requires authentication/authorization and a CSRF token if the app relies on browser-auto-sent credentials.
- Preflight not requiring a CSRF token **does not mean the corresponding `POST` omits a token**.

When troubleshooting, distinguish **blocked CORS preflights** from **`POST`s reaching the server and failing CSRF**. Each has a different fix.

### 8.3. `TRACE` Is Semantically Safe Yet Carries Distinct Risks

`TRACE` was designed for HTTP loopback diagnostics by echoing the request. When enabled, it can enable **reflecting parts of requests**, including sensitive headers or credentials in misconfigured setups. Production systems therefore typically disable `TRACE` at the web server/proxy/container layer.

**Never enable `TRACE` to "complete the list of safe methods".** Spring Security's default omission of CSRF checks on `TRACE` does not remove the need to disable or restrict that method.

## 9. Method Override and Easily Missed Spots

### 9.1. HTML Forms Directly Support Only `GET` and `POST`

Standard HTML forms support `method="get"` or `method="post"`. To perform `PUT`/`PATCH`/`DELETE` from a form, apps sometimes use a **method override** mechanism or issue requests via JavaScript.

For example, frameworks can let a `POST` form include a hidden parameter specifying the target method, depending on configured filters:

~~~html
<form method="post" action="/documents/123">
  <input type="hidden" name="_method" value="DELETE">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Delete document</button>
</form>
~~~

When method override is enabled, ensure **filter ordering and how the framework resolves the effective method** do not open a CSRF bypass. `_method` itself is not a CSRF token. The request must still carry a valid token and the user must have deletion privileges.

Never implement a dangerous variant allowing `GET /documents/123?_method=DELETE` to delete resources; that remains a `GET` request reachable by browsers and crawlers.

### 9.2. Endpoints with Hidden Side Effects Inside `GET`

During code review, look for patterns like:

- `GET /logout` immediately logging out;
- `GET /account/disable-mfa`, `GET /roles/grant`, or `GET /admin/ban?id=...`;
- `GET /payment/confirm` charging funds or completing an order merely when the URL is visited;
- `GET /notifications/mark-all-read` marking items read per user intent;
- `GET /subscriptions/unsubscribe` unsubscribing immediately when a preview bot fetches the link.

For links sent via email (email verification, unsubscribe, transaction confirmation), **link scanners/bots may `GET` the URL before the user**. A cautious design uses `GET` to display a descriptive confirmation page and then requires `POST` or an appropriately bound confirmation flow. Putting a secret in the URL does not fix `GET` side-effect semantics and risks leaking that secret via URLs.

### 9.3. Is "Logging In via `GET`" an Exception?

**Rendering the login form via `GET`** is semantically safe because it only displays UI. **Submitting username/password to establish a login session** is a state-changing authentication action, normally executed via `POST`.

Similarly, in certain OAuth/OIDC flows, the `GET` callback receives an authorization code to complete protocol authentication and is protected by `state`, PKCE/nonce, and protocol-specific checks. This is a **protocol flow with dedicated semantics**, not permission to design arbitrary business state mutations with `GET`. Distinguish OAuth callback endpoints from your own application's `GET` endpoints.

## 10. Testing: Ensuring `GET` Does Not Mutate Data

Checking merely that **`GET` returns HTTP 200** is insufficient. An endpoint can return `200` while still writing to the database. You must test **before-and-after state**.

### 10.1. Test Matrix

| Scenario | Method | CSRF Token | Expected Outcome |
|---|---|---|---|
| Read info | `GET` | None | Processed if authorized; **no state change** |
| Read headers | `HEAD` | None | No business state change |
| CORS preflight | `OPTIONS` | None | Returns CORS policy; performs no business `POST` |
| Create | `POST` | Missing | Normally blocked by CSRF under default config |
| Update | `PUT`/`PATCH` | Missing/wrong | Normally blocked by CSRF under default config |
| Delete | `DELETE` | Missing/wrong | Normally blocked by CSRF under default config |
| Valid update | `POST`/`PUT`/`PATCH` | Valid token | Clears CSRF step; still needs authorization/validation |
| `GET` with query `?theme=dark` | `GET` | None | Returns data only; **must not change theme** |
| `GET` "logout" path | `GET` | None | Must not log out directly in a safe design |

Exact status codes depend on authentication entry points and security chains. `403` can stem from CSRF or authorization; `401` usually relates to authentication; browser CORS errors can occur before the actual `POST` is ever sent.

### 10.2. Testing Servlet with MockMvc

Assuming the app includes `PreferencesController` from Section 6, Spring Security enabled, and `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SafeMethodsServletTests {

    @Autowired MockMvc mvc;

    @Test
    void getDoesNotUpdatePreferences() throws Exception {
        mvc.perform(get("/api/preferences")
                .with(user("reader-1"))
                .param("theme", "dark"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.theme").value("light"));

        mvc.perform(get("/api/preferences")
                .with(user("reader-1")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.theme").value("light"));
    }

    @Test
    void postWithoutCsrfTokenIsRejected() throws Exception {
        mvc.perform(post("/api/preferences")
                .with(user("writer-1"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"theme\":\"dark\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void postWithCsrfTokenPassesCsrfCheck() throws Exception {
        mvc.perform(post("/api/preferences")
                .with(user("writer-2"))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"theme\":\"dark\"}"))
            .andExpect(status().isNoContent());
    }
}
~~~

Tests use distinct users to avoid collisions in the shared demo map. In real systems, use test databases/snapshots or fake services to assert **no write operation occurred**. `with(csrf().asHeader())` simulates a valid token and does not replace real browser tests obtaining tokens via forms/cookies.

If a flawed `GET` silently increments a counter or calls another service, a JSON response check alone may miss it. Add assertions on data stores, business events, meaningful audit records, queues, or write methods invoked.

### 10.3. Testing Reactive with WebTestClient

Example for the WebFlux application with Section 7's controller and `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class SafeMethodsReactiveTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void getReadsWithoutChangingTheme() {
        client().mutateWith(mockUser("reader-2"))
            .get().uri("/api/preferences?theme=dark")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.theme").isEqualTo("light");
    }

    @Test
    void postWithoutCsrfTokenIsRejected() {
        client().mutateWith(mockUser("writer-3"))
            .post().uri("/api/preferences")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"theme\":\"dark\"}")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void postWithCsrfTokenIsAllowedPastCsrfLayer() {
        client().mutateWith(mockUser("writer-4"))
            .mutateWith(csrf())
            .post().uri("/api/preferences")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"theme\":\"dark\"}")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

Assumes the reactive endpoint returns `200` for `GET` and `204` for `POST`. Adjust assertions if using different services or validation. `mutateWith(csrf())` is a test helper for the security web filter and does not itself prove a browser received/attached CSRF tokens via real UI flows.

### 10.4. Browser, Crawler, and Prefetch Testing

In an authorized environment:

1. Log into a test account and record baseline state (theme, MFA, roles, order count, etc.).
2. Send direct `GET` requests to all URLs considered read-only, including suspicious query parameters like `action=delete` or `status=approved`.
3. Inspect **server-side data state before and after**; `GET` must not perform writes.
4. Check whether UI links inadvertently trigger data mutations.
5. Test headless crawlers, link previewers, or prefetching in a test environment if the app supports such features.
6. For browser `POST`/`PUT`/`PATCH`/`DELETE`, test missing and invalid CSRF tokens; they must be blocked if within protection scope.
7. Test valid tokens with proper permissions and confirm the operation executes as designed.
8. Verify cookie `SameSite` policies and real cross-site requests in DevTools; never infer from an HTTP client that can inject arbitrary `Cookie` headers.

Run potentially mutating tests only in authorized test environments. If a side-effecting `GET` is discovered in a live system, avoid repeating state-altering requests; prioritize code review and isolated regression tests.

## 11. Diagnosing Common Security Conflicts

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `GET` mutates state yet is not blocked by CSRF | `GET` is in the default safe-methods list | **Refactor endpoint to a write method**; do not merely expand matchers to block `GET` |
| Email link accessed by a bot pre-scans and "confirms" action | `GET` immediately executes action | Separate page-rendering `GET` from confirming `POST` or a properly bound flow |
| `POST` returns `403` after refactoring from `GET` | Client not yet sending CSRF token | Render token into form or send via appropriate header |
| API `GET` returns `401`/login redirect | `GET` needs no CSRF yet still requires authentication | Supply valid credentials; do not disable auth |
| `PUT`/`DELETE` do not require CSRF | Chain/matcher excluding them or CSRF disabled | Inspect chain scope, matchers, and browser-auto-sent credentials |
| `OPTIONS` preflight gets `401`/`403` | CORS mishandled or blocked by auth | Fix CORS/security filter ordering; keep CSRF on `POST` |
| Browser cross-site `GET` omits cookies | `SameSite`/cookie policy, host/path/protocol | Analyze cookies; still keep `GET` strictly read-only |
| `HEAD` updates data | Shares side-effecting logic with `GET` | Fix read logic; test `HEAD` and post-request state |
| `TRACE` accessible and echoes request data | Diagnostic method unintentionally enabled | Disable/restrict `TRACE` at appropriate layers |
| Client sends `POST` body, yet backend sees `GET` | HTML form missing `method="post"` or client misconfigured | Inspect actual request and fix method |
| Errors after enabling method override | Inconsistent filter ordering or method parsing config | Verify effective method seen by security chain and handler |
| Unit tests with `csrf()` pass while real browser fails | Tests do not simulate cookies, forms/headers, or session lifecycles | Add browser/integration tests fetching real tokens |

**Do not treat skipping CSRF checks as proof an API is safe.** An unauthenticated `GET` can still be rejected; a `POST` skipping CSRF may reflect a custom matcher or a verified bearer-only API. Consider **HTTP semantics, authentication mechanisms, and active filters** together.

## 12. Common Misconceptions

### "`GET` is safe so we can put delete actions in `GET`"

**False.** `GET` is safe only when the application honors read-only semantics. Putting deletion into `GET` breaks a fundamental assumption shared by browsers, crawlers, caches, and CSRF filters.

### "`PUT` and `DELETE` are idempotent so they don't need CSRF tokens"

**False.** Idempotency concerns the intended effect of repeating requests; both `PUT` and `DELETE` are still **client-requested state changes**, hence unsafe and typically needing CSRF tokens with browser-auto-sent credentials.

### "`SameSite=Lax` cookies block all `GET` requests from other sites"

**False.** `Lax` can still permit cookies on certain top-level `GET` navigations. Also, **same-site** differs from **same-origin**.

### "`OPTIONS` needs no CSRF token, meaning CORS already protects `POST`"

**False.** `OPTIONS` preflight only queries cross-origin policy. The actual `POST` still needs token and permission checks where applicable.

### "Just add a CSRF token to sensitive `GET` links"

**Not a proper default solution.** Tokens in URLs leak easily; side-effecting `GET`s still violate semantics and are prone to being treated as reads by browsers and intermediaries.

### "Safe means zero side effects of any kind on the server"

**Not quite.** Logging/metrics/caching can be unrequested server-side effects. What must be prevented are **intentional business mutations** such as deletions, updates, privilege grants, or transactions.

### "Reactively returning `Mono` makes `GET` safe"

**False.** A reactive publisher executing a write upon subscription is still a write operation. Safe/unsafe semantics depend on endpoint behavior, not the stack.

## 13. Self-Assessment Questions

**Scenario A.** An app has `GET /orders/42/approve`; visiting the URL transitions the order to "Approved". The default CSRF filter does not block it. What is the primary issue?

**Answer:** The endpoint uses `GET` to mutate state. Move it to an appropriate `POST`/`PATCH`, protect with CSRF when browser-auto-sent credentials apply, and enforce approver authorization.

**Scenario B.** `DELETE /api/items/7` is idempotent; another user triggers deletion via a browser. Can CSRF be skipped because it is idempotent?

**Answer:** No. `DELETE` is still unsafe; idempotency does not change its state-mutating nature. Assess CSRF based on how credentials are transmitted.

**Scenario C.** An SPA calls `OPTIONS /api/preferences` before `POST`. Must the server require a CSRF token on `OPTIONS`?

**Answer:** Normally no. `OPTIONS` is a preflight/safe method; however, the actual `POST` still requires a CSRF token if the endpoint uses browser-auto-sent credentials and a CSRF-protected chain.

**Scenario D.** An API exclusively uses JWTs in `Authorization` explicitly added by the client, with no auto-sent cookies/sessions/Basic auth. Must API `POST`s require CSRF tokens?

**Answer:** Under the auto-sent-credential CSRF model, endpoints verified as **bearer-only** may not require CSRF tokens; yet that differs from classifying `POST` as unsafe. Authentication/authorization, XSS/token-leakage prevention, and confirming no alternate cookie auth path exists remain necessary.

**Scenario E.** A system increments a metric counter whenever it receives a `GET`. Does that violate safe semantics?

**Answer:** Not automatically. Technical metrics/logs can be unrequested side effects. However, if `GET` intentionally increments a balance, updates learning progress, sends emails, marks items read, or mutates business data, revisit the design.

**Scenario F.** A page places a `GET /logout` link and browsers use `SameSite=Lax`. Why is this design still concerning?

**Answer:** Top-level `GET` navigations can carry `Lax` cookies; if `GET` executes logout, an external link can log the user out. Standard flow should use `POST` logout with a token, while `GET` may render a confirmation page.

## Conclusion

**Safe HTTP methods are strictly for read/observation requests**, never for requesting business state changes. Under HTTP semantics, `GET`, `HEAD`, `OPTIONS`, and `TRACE` are safe methods, though `TRACE` should ordinarily be disabled due to data-reflection risks. Conversely, `POST`, `PUT`, `PATCH`, and `DELETE` are unsafe methods even when some are **idempotent**.

Spring Security **Servlet** (`CsrfFilter`) and **Reactive/WebFlux** (`CsrfWebFilter`) **do not require CSRF tokens for safe methods** by default. This is not a framework flaw but an architectural contract: `GET`/`HEAD`/`OPTIONS`/`TRACE` must not perform client-requested state-changing actions. Whenever a `GET` endpoint is used to delete data, charge payments, alter permissions, or log out, the proper fix is **moving the action to an appropriate write method**, preserving CSRF tokens for protected requests, and testing before-and-after state.

These constraints coordinate with CORS, `SameSite` cookies, security headers, CSP, HSTS, HTTP firewall, session management, and authorization to form a reliable HTTP defense system in **SPRING_SECURITY_HTTP_PROTECTION**.

## References

- [RFC 9110 — HTTP Semantics, Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): definition of safe methods, unrequested side effects, and resource owner expectations.
- [RFC 9110 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): distinction between idempotent and safe.
- [Spring Security — CSRF Protection, Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): default checks for unsafe methods, token repositories, and request handling.
- [Spring Security — CSRF Protection, WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF protection in the Reactive stack.
