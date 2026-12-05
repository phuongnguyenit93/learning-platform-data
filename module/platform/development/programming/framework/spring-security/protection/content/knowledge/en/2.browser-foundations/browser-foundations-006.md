# Safe HTTP Methods and State-Changing Actions

## Lesson Objectives

Browsers can automatically generate HTTP requests when a user clicks a link, loads an image, previews a page, or navigates from another website. Some requests can automatically carry session cookies and stored credentials. Therefore, **HTTP methods carry security significance**, especially for applications using sessions and **Cross-Site Request Forgery (CSRF)** protection.

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module: applying HTTP and browser defense layers with Spring Security, from CSRF, CORS, security headers, CSP, HSTS, and the HTTP firewall to session protection, while implementing and diagnosing on both **Servlet** and **Reactive (WebFlux)**.

After this lesson, you can:

1. Distinguish **safe methods**, **unsafe methods**, **idempotent methods**, and whether a request is **cacheable**.
2. Explain why **GET, HEAD, OPTIONS, and TRACE** are defined by HTTP as safe, yet that does not mean a server should allow TRACE or skip authentication.
3. Design URLs so operations such as **placing an order, transferring money, changing a password, canceling an order, and logging out** use semantically appropriate methods.
4. Identify risks from GET links, image loads, crawlers, prefetching, and **SameSite=Lax** cookies.
5. Explain Spring Security's default method-based CSRF mechanism and apply it on **HttpSecurity** (Servlet) and **ServerHttpSecurity** (WebFlux).
6. Test an endpoint using DevTools, curl, and Spring Security testing utilities, distinguishing **CSRF, CORS, authentication, and authorization** errors.

## 1. What Does "Safe" Mean in HTTP?

In HTTP semantics, a method is considered **safe** if **the action requested by the client is not intended to alter application state on the server**. In other words, the client invokes that method to retrieve information or inspect a resource's capabilities, not to ask the server to execute a business operation with side effects.

Example of expected API behavior:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.com
~~~

The server returns order information; it does not create a new order, collect payment, delete the order, or confirm delivery simply because GET was called.

Conversely:

~~~http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"productId":42,"quantity":1}
~~~

This request **actively creates an order**, so it does not belong to the safe group.

### 1.1. Safe Does Not Mean the Server Writes Absolutely Nothing

Processing a GET request may produce auxiliary side effects, such as:

- Writing access logs, traces, or operational metrics.
- Incrementing technical counters for monitoring.
- Populating caches or creating temporary copies for retrieval optimization.

These auxiliary changes do not necessarily violate safe semantics, provided **the action requested by the client** is not a state-changing operation with business meaning.

However, if GET **marks an invoice as paid**, **records legal consent**, **deducts a paid usage credit**, or **changes account state**, that endpoint is violating safe semantics. It cannot be called a safe GET just because the server returns HTTP 200.

**Key design question:** If a crawler, browser, or link previewer automatically opens the URL, what business action will occur? For a genuine GET URL, no business-intended state change must happen.

### 1.2. Safe Does Not Mean Public

A GET request to view a personal profile must still be **authenticated and authorized**. Safe only describes action semantics; it does not say the caller is authorized.

Example:

~~~text
GET /api/users/me             → reads data, but requires login
GET /api/admin/audit-events   → reads data, but only administrators have permission
GET /api/public/catalog      → reads public data
~~~

All three may be safe. Their authentication/authorization policies can be completely different.

## 2. Classification of Common HTTP Methods

The table below describes **HTTP method semantics**, not a guarantee that every real-world application implements them correctly.

| Method | Safe? | Idempotent? | Typical purpose |
| --- | --- | --- | --- |
| **GET** | Yes | Yes | Retrieve a representation of a resource. |
| **HEAD** | Yes | Yes | Retrieve resource metadata like GET without receiving a response body. |
| **OPTIONS** | Yes | Yes | Query communication options or capabilities of a resource; also used in CORS preflight. |
| **TRACE** | Yes per HTTP semantics | Yes | Test the request path by echoing back the received message; typically disabled for security reasons. |
| **POST** | No | Not guaranteed | Submit data for server processing, create resources, or perform actions. |
| **PUT** | No | Yes per HTTP semantics | Create or replace the state of the resource at the target URI. |
| **PATCH** | No | Not guaranteed | Partially update a resource. |
| **DELETE** | No | Yes per HTTP semantics | Request deletion of the association between the URI and the resource's current functionality/state. |

Notes:

- An application may design **POST or PATCH to be idempotent**, though HTTP does not guarantee it by default.
- **Idempotent PUT/DELETE are still unsafe**: they request state changes. This is an easy point of confusion when assessing CSRF.
- **TRACE is specified as semantically safe and idempotent**, yet that is no reason to enable TRACE in an application. Many systems block TRACE to limit request echoing, sensitive data exposure, or information leakage via diagnostic tools.
- **Cacheable** is a separate property and cannot be inferred solely from safe or idempotent. GET/HEAD are commonly cached under HTTP conditions; some POST responses can be cached when specification and deployment requirements are met, though it is uncommon.

### 2.1. Decision Flowchart for Designing Endpoints

~~~mermaid
flowchart TD
    A["What action does the user/client want to perform?"] --> B{"Does the action intentionally change business state?"}
    B -->|No| C["Use read semantics: GET or HEAD where appropriate"]
    B -->|Yes| D{"What is the resource and update model?"}
    D -->|Create or task| E["POST"]
    D -->|Replace resource state| F["PUT"]
    D -->|Partial update| G["PATCH"]
    D -->|Delete resource| H["DELETE"]
    C --> I["Still authenticate/authorize and protect response data"]
    E --> J["Authenticate, authorize, and defend against CSRF when automatic credentials exist"]
    F --> J
    G --> J
    H --> J
~~~

This flowchart guides method selection at the initial design level. Real APIs must also consider business contracts, request retryability, transactions, and how clients consume the endpoint.

## 3. How Does Safe Differ from Idempotent?

The two terms often appear together yet are **not equivalent**.

- **Safe:** the requested action is not intended to alter application state on the server.
- **Idempotent:** the intended server effect of **multiple identical requests** equals the intended effect of **a single request**. The server may still write logs or generate different metadata.

Every standard safe method is idempotent under HTTP semantics. The converse is **not true**.

### 3.1. GET: Safe and Idempotent

~~~http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
~~~

Calling it repeatedly only requests reading the product. Product data might change because another user updated it between calls; that **does not make GET lose its safe property**.

### 3.2. PUT: Idempotent Yet Unsafe

~~~http
PUT /api/profile/preferences HTTP/1.1
Host: app.example.com
Content-Type: application/json

{"theme":"dark"}
~~~

If two PUT requests both set theme=dark, the intended effect of executing twice is the same as once: the final state is dark. Still, the client **requested a state change**, so PUT is unsafe.

### 3.3. DELETE: Idempotent Yet Unsafe

~~~http
DELETE /api/saved-items/42 HTTP/1.1
Host: app.example.com
~~~

Calling once makes the saved item no longer exist; calling again has the same **intended effect** that the item does not exist. The server may return **204** the first time and **404** afterward; **HTTP status codes can differ while the action remains idempotent**.

If a DELETE implementation performs a new action on every call—for example, charging an additional fee on every deletion—then the application breaks DELETE's expected idempotency.

### 3.4. POST: Usually Not Idempotent

~~~http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"productId":42,"quantity":1}
~~~

If a client sends two identical POSTs, the server may create **two orders**. For operations with financial impact, design duplicate-handling protection for retries or double clicks, such as a server-validated and properly scoped **idempotency key**.

~~~http
POST /api/payments HTTP/1.1
Host: pay.example.com
Idempotency-Key: 8fb169c0-2e45-4aa5-b419-demo-example
Content-Type: application/json

{"orderId":"o-42","amount":100000}
~~~

This is an example of a custom API contract: the Idempotency-Key header **does not take effect merely because the client sent it**; the server must define duplicate detection, scope, expiration, and proper result storage.

**Duplicate prevention is not CSRF protection.** A POST with an idempotency key is still unsafe and must undergo authentication, authorization, and CSRF checks when using a session/cookie model.

### 3.5. PATCH: Whether Repeatable Depends on the Operation

Two different PATCH requests:

~~~http
PATCH /api/counters/42 HTTP/1.1
Content-Type: application/json

{"incrementBy":1}
~~~

The request above means increment by 1 each time, so it is not idempotent.

~~~http
PATCH /api/profiles/42 HTTP/1.1
Content-Type: application/json

{"displayName":"An"}
~~~

If the endpoint simply sets displayName to An, the operation can be designed as idempotent. Even so, **PATCH remains unsafe** because it requests a state change. Never alter CSRF policy just because one specific PATCH is idempotent.

## 4. Why Is State-Changing GET Especially Dangerous?

Browsers, crawlers, and infrastructure systems normally assume GET can be called simply to **view** data, so they may proactively fetch a GET URL without intending to confirm a business action.

### 4.1. Links, Images, and Previews

Several contexts can trigger GET:

~~~html
<a href="https://app.example.com/api/orders/42/cancel">
  View order
</a>

<img src="https://app.example.com/api/orders/42/cancel" alt="Preview">
~~~

If GET to **/cancel** actually cancels the order, clicking a link, embedding an image, or a crawler visiting the URL can **trigger unintended order cancellation**. This is an HTTP semantics design error.

Browsers or services can also:

- Generate **link previews** when users share URLs.
- **Prefetch/prerender** resources or pages, depending on browser and settings.
- Automatically follow links for indexing or status checking.
- Retry read requests in certain network situations.
- Use GET to probe paths or warm caches.

Not every browser performs all of the above, yet **servers must never rely on the assumption that GET is only sent after an intentional click**.

### 4.2. SameSite=Lax Cookies and GET Navigation

Suppose a user is logged into **https://bank.example**; the browser holds a session cookie:

~~~http
Set-Cookie: session=opaque; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

An attacker places a link on **https://outside.test** pointing to:

~~~text
https://bank.example/transfer?to=someone&amount=100
~~~

When the user clicks the link, the browser performs a **top-level GET navigation**. A **SameSite=Lax cookie is typically sent** in this kind of cross-site navigation when other cookie conditions match.

If that GET endpoint executes a money transfer, **SameSite=Lax cannot protect that flawed design**. Furthermore, the GET request can reach the server even though the cross-origin source page is not permitted to read the response body.

Lesson: **Never perform money transfers, business-effect email confirmations, password changes, deletions, or logouts over GET merely because you have session cookies and SameSite.**

### 4.3. Subresource GET and Navigation GET Are Not Identical

SameSite=Lax normally distinguishes **top-level navigation** from subresource requests such as images, iframes, or cross-site fetch. A cross-site image request may **not carry a Lax cookie**, whereas a user clicking a GET link to the target page may **carry the Lax cookie**.

Therefore, avoid absolute claims like "every GET carries cookies" or "Lax cookies block every cross-site GET". Evaluate **site, request type, method, credentials, and cookie attributes**.

Regardless of whether cookies are sent, GET must preserve safe semantics. An API that is only safe when the browser happens not to send cookies is a risky design.

### 4.4. Do Not Use GET for Logout

Logging out typically invalidates a session, refreshes authentication state, or clears credentials. This is a **state-changing action**, not a read operation.

A GET link such as:

~~~html
<a href="/logout">Log out</a>
~~~

can create unwanted behavior if the application lets GET /logout invalidate the session. In Spring Security with CSRF enabled, the default logout mechanism uses **POST with a CSRF token** for logging out, rather than turning GET into a state-changing endpoint just for link convenience.

Example server-rendered logout form with a validly issued token:

~~~html
<form method="post" action="/logout">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Log out</button>
</form>
~~~

The token value here is an **illustrative placeholder**; the server must issue and verify a real token. With template engines integrated with Spring Security, inserting the CSRF field can be handled automatically depending on configuration.

## 5. How Does CSRF Connect to State-Changing Actions?

**Cross-Site Request Forgery (CSRF)** is a situation where an external party causes an authenticated user's browser to perform an unwanted action. Typical risk arises when cookies/sessions or other credentials are **automatically attached by the browser**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as External website
    participant S as Spring Security / Application
    U->>B: Log into application
    B->>S: Login request
    S-->>B: Session cookie
    U->>A: Visit external website
    A->>B: Trigger request to state-changing endpoint
    B->>S: Request (may carry cookie if policy permits)
    S->>S: Check authentication, CSRF token, and permissions
    alt Invalid token/conditions
        S-->>B: 403 or appropriate rejection response
    else Valid
        S->>S: Execute permitted operation
        S-->>B: Business response
    end
~~~

Key points:

- **Having a valid cookie** shows the browser may be using the user's session; it **does not prove the user intentionally initiated the request**.
- **SOP/CORS** mainly governs browser code's permission to read cross-origin responses; some form or navigation requests can still reach the server.
- **SameSite** reduces risk when cookies are used in many cross-site contexts, yet an untrusted **same-site, cross-origin** subdomain can still initiate requests.
- **CSRF tokens** provide an application defense layer for state-changing operations. The server must issue and validate tokens per the chosen security model.
- **Authentication and authorization** remain necessary even when the CSRF token is valid. A CSRF token does not grant admin privileges or permission to access another user's resources.

### 5.1. Which Methods Does Spring Security Normally Check for CSRF?

In default Spring Security Servlet and WebFlux configurations, CSRF protection is enabled; the default matcher typically treats **GET, HEAD, TRACE, OPTIONS** as methods not requiring a CSRF token and requires a CSRF token for **all other methods**, such as POST, PUT, PATCH, DELETE.

Think of it as:

~~~text
GET     /api/orders/42       → no CSRF token required by default matcher
HEAD    /api/orders/42       → no CSRF token required by default matcher
OPTIONS /api/orders          → no CSRF token required by default matcher
TRACE   /diagnostics        → no CSRF token required by default matcher

POST    /api/orders          → CSRF token required
PUT     /api/orders/42       → CSRF token required
PATCH   /api/orders/42       → CSRF token required
DELETE  /api/orders/42       → CSRF token required
~~~

The example above assumes requests pass through a **security filter chain** with default CSRF, customizations have not disabled CSRF, and a compatible token handler is configured. This is a **matcher rule**, not proof that a GET endpoint cannot be abused or that a POST endpoint needs only CSRF without authentication.

**If a developer accidentally creates GET /api/orders/42/cancel that cancels an order, default Spring Security will not block that GET with a CSRF token**. What needs fixing is **endpoint semantics and design**.

### 5.2. Idempotent Methods Still Need CSRF

Some people argue PUT or DELETE are idempotent and thus do not need CSRF protection. That is false.

- PUT alters profile content and can overwrite/lose user data.
- DELETE deletes resources, even if repeating it yields the same final state.
- PATCH can update sensitive data.
- POST typically initiates tasks or creates new objects.

All of them are **unsafe**. If authentication relies on automatically sent cookies, they are targets that must be evaluated and protected against CSRF per the application model.

### 5.3. Do Not Disable CSRF to Fix Every 403

When an SPA sends POST and Spring Security returns 403, the cause may be a missing/invalid CSRF token, or it may be authorization. Turning off CSRF wholesale just because you see 403 can remove a vital defense layer.

If an API is truly **stateless** and accepts only a Bearer token in Authorization actively provided by client code (with no automatically sent credentials usable for actions), the CSRF threat model may differ. Still, before deciding to customize or disable CSRF, inspect the **actual authentication mechanism**—for instance, whether cookies are still used for token refresh or whether login endpoints still rely on sessions.

**Do not assume every REST API is immune to CSRF by default.** How the browser sends credentials matters more than the label "REST".

## 6. HEAD, OPTIONS, and TRACE: Safe, Yet Security Design Cannot Be Ignored

### 6.1. HEAD Must Be Consistent with GET Semantics

**HEAD** requests metadata identical to GET, yet **the response has no body**. It is useful for checking existence, headers, size, or resource status without downloading content.

~~~http
HEAD /api/reports/42 HTTP/1.1
Host: app.example.com
~~~

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Cache-Control: private, no-store
~~~

HEAD must not alter business state. An endpoint that "marks a report as read" whenever HEAD is called violates safe semantics.

Since many frameworks may route HEAD through GET handling where appropriate, it is even more important to keep GET logic strictly read-only. If GET has side effects, HEAD can trigger side effects along that code path.

### 6.2. OPTIONS Is Typically Used by Browsers for CORS Preflight

An SPA at **https://app.example.com** wants to call an API at **https://api.example.com** using a JSON POST with a CSRF header:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

This is a **preflight** where the browser asks the server whether a type of cross-origin request is permitted. It is **not** an order-placement request and not a user authentication step.

Example response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

In session-based environments, preflight **usually carries no cookies**, so ensure **CORS is processed before steps that could block preflight due to missing authentication**. The browser sends the actual POST under CORS rules only after preflight is accepted. **The actual POST must still pass CSRF token and permission checks**.

Never alter business state when receiving OPTIONS. If OPTIONS /api/orders creates an order, that is a design bug even though OPTIONS belongs to the safe group.

### 6.3. TRACE: Safe per Specification, Yet Should Be Restricted or Disabled

TRACE is a diagnostic method that echoes back the received message. Although specified as safe and idempotent, enabling TRACE can increase information leakage surface in specific architectures (e.g., reflecting sensitive headers). It is generally unnecessary for business applications.

A system can **block TRACE** at the web server, reverse proxy, container, or appropriate security layer. **The fact that Spring Security's default CSRF matcher does not require a CSRF token for TRACE is not a recommendation to enable TRACE**.

When diagnosing, distinguish:

- **CSRF matcher**: whether the method requires a CSRF token per configuration.
- **HTTP firewall / web server / proxy**: whether that method is allowed through at all.
- **Authorization**: whether the caller is permitted to access the corresponding functionality.

These three decisions can be independent of one another.

## 7. Designing Business Endpoints with the Right Methods

Consider an order management API. Clean design helps the frontend, browser, crawlers, caches, and Spring Security understand request intent properly.

| Task | Suggested endpoint | Semantics |
| --- | --- | --- |
| View order list | GET /api/orders | Safe: query only. |
| View order details | GET /api/orders/{id} | Safe: read only. |
| Check order metadata | HEAD /api/orders/{id} | Safe: returns no body. |
| Create order | POST /api/orders | Unsafe: creates a resource. |
| Replace editable info | PUT /api/orders/{id} | Unsafe, idempotent by contract. |
| Update certain fields | PATCH /api/orders/{id} | Unsafe, may or may not be idempotent. |
| Cancel order | POST /api/orders/{id}/cancel | Unsafe: executes a business action. |
| Delete draft item | DELETE /api/draft-orders/{id} | Unsafe, semantically idempotent. |
| Log out | POST /logout | Unsafe: alters authentication state. |

A business action like **canceling an order** can be represented by a POST to an action endpoint. In architectures treating cancellation state as its own resource, PUT/PATCH may be chosen per contract. What is mandatory is **never using GET just because it makes creating a link convenient**.

### 7.1. Servlet Controller Example with Spring MVC

Below is a controller illustrating how to separate read and write operations. **OrderService, Order, and CreateOrderRequest** are application-defined business types:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Order find(@PathVariable long id) {
        // Read only; never auto-cancel, pay, or mark completed.
        return orders.findById(id);
    }

    @PostMapping
    ResponseEntity<Order> create(@RequestBody CreateOrderRequest request) {
        Order created = orders.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable long id) {
        orders.cancel(id);
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/drafts/{id}")
    ResponseEntity<Void> deleteDraft(@PathVariable long id) {
        orders.deleteDraft(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

The mappings above **do not automatically provide complete authentication, authorization, and CSRF protection**. The Spring Security filter chain enforces those checks per configuration; the service must also verify order ownership, valid state transitions, and business rules.

**Especially:** GET methods **must not call orders.cancel(id)** or update sensitive data just to satisfy a frontend convenience.

### 7.2. Reactive Controller Example with Spring WebFlux

In WebFlux, annotations like GetMapping, PostMapping, and DeleteMapping still express method semantics. The service can return reactive types:

~~~java
import reactor.core.publisher.Mono;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class ReactiveOrderController {
    private final ReactiveOrderService orders;

    ReactiveOrderController(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Mono<Order> find(@PathVariable long id) {
        return orders.findById(id);
    }

    @PostMapping("/{id}/cancel")
    Mono<ResponseEntity<Void>> cancel(@PathVariable long id) {
        return orders.cancel(id)
                .thenReturn(ResponseEntity.noContent().build());
    }
}
~~~

Here **ReactiveOrderService** and **Order** are illustrative business components; **orders.cancel(id)** is assumed to return a Publisher that completes when the operation finishes. Using Mono does not change safe/unsafe rules or make CSRF vanish.

**Both Servlet and Reactive must respect HTTP semantics**: GET/HEAD/OPTIONS must not intentionally alter state; POST/PUT/PATCH/DELETE must have access control and CSRF defense when required by the authentication mechanism.

## 8. Spring Security Servlet: Preserving Method-Based CSRF

In Spring Security with Servlet, CSRF protection is enabled by default unless configuration changes it. Example security filter configuration for an API using session cookies and CORS restricted to the valid frontend:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .cors(Customizer.withDefaults())
                // Do not disable csrf(): default CSRF protection remains active.
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        config.setAllowedHeaders(List.of(
                "Content-Type", "X-CSRF-TOKEN", "Authorization"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

Explanation:

1. **GET** to a protected endpoint still requires authentication, though the default CSRF matcher does not require a CSRF token for GET.
2. **POST/PUT/PATCH/DELETE** sent to endpoints covered by default CSRF require a valid token, even when idempotent.
3. CORS permits frontend **https://app.example.com** to call APIs under **/api/** from the browser. Do not include paths like **/dashboard** in allowed origins.
4. OPTIONS preflight must be processed before authentication steps that might reject unauthenticated requests lacking cookies.
5. **CORS only controls cross-origin response read access**; it does not replace CSRF tokens or authorization.
6. Endpoints outside **/api/** must have their own appropriate CORS policy if they truly need cross-origin access.

This example focuses on CORS and CSRF. Real authentication may use form login, OAuth2 login, or another mechanism, and the application must design **how CSRF tokens are issued**. This snippet does not automatically provide a token-retrieval endpoint for an SPA.

### 8.1. When Using Session Cookies, Provide a Valid CSRF Token Issuance Path

For an SPA operating on a different origin, one option is providing a **protected JSON endpoint** so the frontend obtains a token for state-changing requests. The token must be generated by the server-side CSRF mechanism and bound to the session or corresponding repository.

Illustrative flow:

~~~text
1. User logs in → browser holds a matching session cookie
2. SPA calls the application-implemented CSRF token endpoint
3. Browser is allowed to read the token response via proper CORS
4. SPA sends POST/PUT/PATCH/DELETE with session cookie and token
5. Spring Security checks CSRF token, session, and permissions
6. Business action runs only after checks pass
~~~

Depending on Spring Security version and token storage, you may need to handle **deferred tokens**, token representation, and request token resolution strategies. **Do not hard-code a fixed token**, and do not generate a random value on the frontend assuming the server will accept it.

### 8.2. Do Not Use Overly Broad ignoreRequestMatchers

A common mistake is disabling CSRF for all of **/api/** just to clear 403 errors on POST requests while that very API uses **session cookies**.

If there is a case where CSRF should be skipped for a specific endpoint because its authentication mechanism uses no automatic credentials, evaluate the boundary carefully, isolate the path, and verify the actual authentication method. Such exceptions must never be inferred merely because an endpoint returns JSON.

Never configure "disable CSRF for all POST/PUT/DELETE" in an application using session cookies.

## 9. Spring Security Reactive: ServerHttpSecurity and CSRF

On **WebFlux**, Spring Security uses **SecurityWebFilterChain** and **ServerHttpSecurity**. The default CSRF mechanism also protects unsafe methods according to its configuration.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                // Default CSRF protection remains active.
                .authorizeExchange(auth ->
                        auth.anyExchange().authenticated())
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        config.setAllowedHeaders(List.of(
                "Content-Type", "X-CSRF-TOKEN", "Authorization"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

**Similarities:** Spring Security should not require a CSRF token for GET/HEAD/OPTIONS under the default matcher, yet still requires one for unsafe methods when CSRF is active. Browsers enforce SOP/CORS, cookies, and SameSite identically whether the backend uses Servlet or WebFlux.

**Differences:** WebFlux has WebSession, a reactive chain, and dedicated **CorsConfigurationSource** classes. Do not mix the Servlet package **org.springframework.web.cors.UrlBasedCorsConfigurationSource** with the WebFlux package **org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource**.

As with Servlet, session-based WebFlux applications must have a token issuance/reading mechanism compatible with the CSRF repository and frontend. CSRF handling may involve asynchronous publishers; test on the actual stack.

## 10. Frontend: Sending the Right Method with Appropriate Credentials/CSRF

Suppose an SPA at **https://app.example.com** calls an API at **https://api.example.com**. The two origins differ, yet are typically same-site if sharing scheme and registrable domain.

### 10.1. GET: Retrieving Information

~~~javascript
const response = await fetch("https://api.example.com/api/orders/42", {
  credentials: "include"
});
if (!response.ok) throw new Error("GET failed: " + response.status);
const order = await response.json();
~~~

GET does not need a CSRF token under the default matcher, yet may still need cookies/sessions for authentication. **credentials: "include"** instructs the browser to handle credentials for a cross-origin request; cookies are sent only when Domain/Path/Secure/SameSite and other conditions match.

For JavaScript to read a credentialed response from another origin, the server must return proper CORS headers, such as:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use wildcard **Access-Control-Allow-Origin: *** for credentialed CORS responses.

### 10.2. POST: Creating or Changing State

~~~javascript
// csrfToken must be retrieved from the application's valid token-issuance mechanism.
const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
if (!response.ok) throw new Error("POST failed: " + response.status);
~~~

A JSON request with custom headers typically requires an **OPTIONS preflight**. The browser checks CORS first, then sends the actual POST if allowed. Next, Spring Security validates the **CSRF token, authentication, and authorization**.

JavaScript is not allowed to set the **Cookie** header manually to bypass cookie policy. The browser manages the Cookie header; **HttpOnly** prevents JavaScript from reading the cookie without blocking the browser from sending valid cookies.

### 10.3. How Is an API Using Authorization: Bearer Different?

If application code obtains an access token and explicitly attaches it:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

then the token does not appear automatically simply because the browser stored it in localStorage or memory. The CSRF threat model can differ from a cookie/session system. Even so:

- The Authorization header typically causes cross-origin requests to require a preflight.
- XSS or access token leakage remains a distinct risk.
- If the application still uses automatically sent cookies for token refresh, logout, or other features, those endpoints must still be evaluated for CSRF.
- Authentication and authorization never disappear merely by using Bearer tokens.

**Never change CSRF policy based solely on the HTTP method name or the word "REST"; evaluate how credentials are actually attached to requests.**

## 11. Caching, Retries, Redirects, and Their Impact on Method Semantics

### 11.1. GET Can Be Cached, Yet Data Still Needs Protection

GET responses can be cached by browsers/proxies according to HTTP headers and status. For private data like profiles or statements, servers must consider an appropriate **Cache-Control** header:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accountBalance":100000}
~~~

**Safe does not mean cacheable**, nor does it mean the data may be shared publicly. Protecting cached data, CORS, and authorization remain distinct system responsibilities.

### 11.2. Retries and Idempotency

Networks can drop responses even after the server processed a request. Clients can often retry idempotent requests under their own policies, whereas for transaction-creating POSTs, unconditional retries can cause duplicate creation.

If sensitive business operations need retries, design **idempotency keys**, transactions, and server-side deduplication. In parallel, still enforce **CSRF protection** if requests carry automatically sent credentials.

### 11.3. 303, 307, and 308 Redirects

Redirects can affect the method of the follow-up request:

- **303 See Other** directs the client to request the new URL using **GET** (except for HEAD), commonly used in the **POST → Redirect → GET** pattern after form handling.
- **307 Temporary Redirect** and **308 Permanent Redirect** require preserving **method and body** per redirect semantics.
- For **301/302**, legacy compatibility behavior allows converting POST to GET; verify actual redirect behavior rather than assuming all redirects preserve the method.

Example of the **POST → 303 → GET** pattern:

~~~http
POST /checkout HTTP/1.1
Content-Type: application/x-www-form-urlencoded

cartId=42
~~~

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/confirmation
~~~

~~~http
GET /orders/123/confirmation HTTP/1.1
~~~

POST executes the transaction; GET after the redirect **only displays the result**, without repeating the transaction. This design helps prevent refreshing the confirmation page from accidentally re-submitting POST, yet **does not replace duplicate-request prevention or CSRF protection**.

### 11.4. HEAD and Conditional Reads

An endpoint may support GET/HEAD with headers such as **ETag**, **Last-Modified**, and **If-None-Match**, yet those HTTP conditionals do not alter the requirement that GET must be safe. A **304 Not Modified** response to a conditional GET does not mean the server may alter business state.

## 12. Testing State-Changing Actions

To test properly, use an environment and data you control, avoiding real actions on sensitive data when demonstrating repeated requests.

### 12.1. Verifying GET Does Not Alter Data

A test scenario:

1. Record the state of order **42** in the test environment.
2. Call **GET /api/orders/42** multiple times and optionally call **HEAD /api/orders/42**.
3. Verify business state (status, amount, payment status, confirmation timestamp) **was not altered by reading**.
4. Run a simulated crawler/link checker against GET URLs in the test environment; confirm no business side effects occur.

If GET changes order state, fix the endpoint to follow HTTP semantics before considering CSRF configuration.

### 12.2. Testing POST Missing or Wrong CSRF Token

In a test environment using sessions/cookies, call a state-changing endpoint **without a valid CSRF token**. With Spring Security CSRF protection enabled, the request is typically rejected with **403** before the service performs changes.

Illustrative request:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Cookie: session=valid-session
Content-Type: application/json

{"productId":42,"quantity":1}
~~~

Expected result in a standard CSRF-configured environment:

~~~http
HTTP/1.1 403 Forbidden
~~~

However, **403 has multiple causes**: missing CSRF token, mismatched token, insufficient permissions, or another check layer. Inspect logs, security traces, and test conditions to pinpoint the exact cause.

### 12.3. Servlet Testing Example with MockMvc

With **spring-security-test** and Spring Security test integration, you can compare POST requests with and without a CSRF token. The example below assumes **POST /api/orders** exists and the mock user has permission to perform the operation:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCsrfMvcTest {
    @Autowired
    MockMvc mvc;

    @Test
    void postWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("tester"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void postWithCsrfPassesCsrfValidation() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("tester"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":1}"))
            .andExpect(status().isCreated());
    }
}
~~~

The **201 Created** expectation in the second test holds when the controller and test data match the example; real applications may return another status. Using **.with(csrf())** supplies test data for the security filter; **it does not mean production clients can invent arbitrary tokens**.

Do not assert only that a request with a token passes. Tests must also verify invalid tokens are blocked, unauthorized users are rejected, and business data stays unchanged after failed requests.

### 12.4. Reactive with WebTestClient

In WebFlux, you can use **WebTestClient** and **spring-security-test** helpers, as in this snippet illustrating a POST operation once a security-integrated test client is configured:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

// webTestClient is already fully configured by the test application.
webTestClient
    .mutateWith(mockUser("tester"))
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isForbidden(); // Missing CSRF token.

webTestClient
    .mutateWith(mockUser("tester"))
    .mutateWith(csrf())
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isNoContent(); // Per test endpoint contract.
~~~

This snippet shows assertions inside a test method, not a complete test class. It assumes the cancel endpoint and test user permissions are valid. Once CSRF passes, authorization or business rules can still return a different status.

### 12.5. Using curl to Observe Methods and Preflight

In a test environment with matching endpoints:

~~~bash
curl -i "https://api.example.com/api/orders/42"
~~~

Check preflight:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

**curl does not enforce SOP/CORS or SameSite rules like a browser.** When verifying cookie and browser behavior, also use **DevTools → Network, Application/Storage, and Console**. In PowerShell, use **curl.exe** if needed to avoid the curl alias.

## 13. Diagnosing Conflicts in Implementation

An SPA calls an API with POST and receives 403 or is blocked by the browser. Separate the causes clearly:

| Symptom | Hypothesis to check | Resolution |
| --- | --- | --- |
| GET succeeds, POST returns 403. | POST is missing CSRF token, wrong token, or insufficient permissions. | Check CSRF repository, session, permissions, and security logs. |
| OPTIONS returns 401/403 before POST. | CORS preflight handled after authentication filter or policy disallows method/header. | Check CORS ordering and allowed methods/headers configuration. |
| OPTIONS passes, yet POST gets 403. | CORS allowed preflight; actual request rejected by CSRF/authorization. | Inspect actual POST and Spring Security logs. |
| Browser reports CORS, yet server logs show POST executed. | Response missing appropriate CORS headers; operation may already have run. | Do not retry blindly; inspect business state, CORS, and idempotency. |
| GET /cancel cancels an order. | GET designed with business side effects. | Move action to an unsafe method and protect with CSRF/permissions. |
| DELETE gets 403 even though it can be repeated identically. | Idempotent mistaken for safe. | Keep CSRF protection when cookies/sessions are sent automatically. |
| Cookie not sent for cross-origin POST. | Default credentials, Domain/Path/Secure/SameSite, or browser policy. | Check request Cookie, credentials, and site context. |
| Browser shows Mixed Content warning calling HTTP from HTTPS. | Insecure connection or blocked by browser policy. | Use HTTPS and check HSTS, proxy, redirects. |
| TRACE responds even though app does not use it. | Web server/proxy/container enables TRACE. | Evaluate and block the method at the appropriate layer. |
| Test suite passes with CSRF, yet production still gets 403. | Differences in token issuance, session, CORS, or token handler between test and browser. | Inspect the live flow via DevTools, cookies, and actual CSRF tokens. |

### 13.1. Investigation Order for SPA POST Requests

1. **Identify the actual URL and method**, including any redirects.
2. **Check whether OPTIONS occurred**; if so, was it allowed or blocked?
3. **Check whether the actual POST reached the server**; did the request carry Cookie or Authorization as expected?
4. **Verify the CSRF token** was issued by the app and sent under the expected field/header name.
5. **Check authentication and authorization**; do not assume every 403 is caused by CSRF.
6. **Inspect CORS policy on the actual response**, including error responses; if headers are missing, the frontend may see only a CORS error and miss the real reason.
7. **Check business state** to avoid accidentally retrying a POST that already succeeded on the server while its response was blocked in the browser.

In systems behind a reverse proxy or gateway, verify the forwarded method, URL, scheme, and headers. Only trust **Forwarded/X-Forwarded-*** from a proxy configured as trusted. Security headers/CSP can influence browser behavior, yet do not replace CSRF or proper method design.

## 14. Scenario Exercises

### Scenario A — GET Confirming an Order

An API has **GET /api/orders/42/confirm**. Opening the URL moves the order from PENDING to CONFIRMED. Is this endpoint safe?

**Answer:** No. The server is executing a business state change on a GET request. Move it to an appropriate POST/PATCH, enforcing permissions and CSRF when using cookies/sessions.

### Scenario B — GET Writing a Log

**GET /api/products/42** only returns product info while writing a line to the access log. Can this GET be considered safe?

**Answer:** Yes. Operational side effects like logging do not necessarily violate safe when the client did not request a business state change. Distinguish auxiliary logging from billing or expected endpoint state changes.

### Scenario C — Idempotent DELETE

**DELETE /api/draft-orders/42** deletes a draft. The first call returns 204; a subsequent call returns 404. Is the method idempotent, and is CSRF needed when using session cookies?

**Answer:** It can still be idempotent because the intended state outcome is the same across repetitions. DELETE is still unsafe, so evaluate and enforce CSRF protection if the request uses cookies/sessions.

### Scenario D — Lax Cookie and Money Transfer Link

A user is logged into a bank with a SameSite=Lax cookie. Another website navigates the user to **GET /transfer?amount=100** via a top-level link. Can the cookie be sent?

**Answer:** Yes, because SameSite=Lax typically permits cookies on cross-site top-level GET navigations. The endpoint must never perform money transfers over GET.

### Scenario E — OPTIONS Preflight Prompted for Login

A frontend sends a JSON POST to a cross-origin Spring Security API. The browser sends OPTIONS first and receives 401 because it has no cookie. Should OPTIONS be required to have a session?

**Answer:** No. CORS preflight normally carries no session cookie. Handle CORS before steps that block preflight; the actual POST must undergo authentication, authorization, and CSRF.

### Scenario F — Idempotent PUT

An API uses PUT to set an order's status to CANCELLED. A developer claims PUT is idempotent and turns off CSRF for PUT. Right or wrong?

**Answer:** Wrong. PUT is unsafe because it modifies state. Idempotency only describes repeated effect; it does not confirm the user intentionally triggered the request.

### Scenario G — POST with CSRF Token Yet Missing Permission

A logged-in user sends a POST with a valid CSRF token to cancel someone else's order. Should the server process it?

**Answer:** No. A CSRF token does not grant permission to act on a resource. The server must check authorization and ownership/business rules.

### Scenario H — Refreshing the Confirmation Page

After a POST to place an order, the server returns an HTML confirmation page directly. When the user refreshes, the browser may prompt to resubmit the form. Which pattern should be considered?

**Answer:** Consider **POST → 303 See Other → GET** for a read-only confirmation page, along with idempotency/deduplication mechanisms where needed to prevent duplicates on retry.

### Scenario I — Is TRACE Safe?

A colleague says "TRACE is safe, so we can enable it publicly in production." Is that right?

**Answer:** No. TRACE is defined by HTTP as semantically safe, yet can pose request-information disclosure risks; it should generally be restricted or disabled across appropriate layers.

### Scenario J — API Not Using Session Cookies

An API only accepts Bearer tokens actively sent by the client app in Authorization; no other automatic credentials exist. Can CSRF be adjusted?

**Answer:** A different CSRF policy may be evaluated based on the actual threat model. However, confirm no endpoints still use cookies/sessions or automatic credentials, and keep XSS defenses, authentication, authorization, token security, and API access controls. Never decide solely because an API is called REST.

### Scenario K — HEAD Updating Read Status

An application marks a document "viewed" whenever a HEAD request hits the document URL. Is this an appropriate design?

**Answer:** No, if that represents a meaningful business state change. HEAD must carry safe metadata-query semantics, never serving as a read-receipt command.

### Scenario L — CORS Error After Transaction Succeeded

Frontend sends a POST to create an order and receives a CORS error; server logs show the order was created. Should it automatically resend the POST immediately?

**Answer:** No. Check the transaction status and the CORS root cause first to avoid duplicate orders. Design proper idempotency for transaction-creating APIs and ensure accurate CORS responses; handle HTTP/browser errors per layer.

## 15. Takeaways

- **Safe** means a request is not **intended** to change business state. **GET, HEAD, OPTIONS, and TRACE** are specified by HTTP as safe, though TRACE usually should be restricted for security.
- **Idempotent differs from safe**: GET/HEAD/OPTIONS/TRACE are safe and idempotent; PUT/DELETE are idempotent yet **unsafe**; POST/PATCH can be designed as idempotent in specific cases.
- **GET must never be used to transfer money, cancel orders, change passwords, log out, or perform other state-changing tasks**. Browsers, crawlers, link previews, prefetching, and navigations can trigger GET without implying transaction confirmation.
- **SameSite=Lax can send cookies on top-level GET navigations from other websites**; never rely on SameSite to justify GET endpoints with side effects.
- **SOP/CORS restricts JavaScript's ability to read cross-origin responses**; dangerous requests can still reach the server. **CSRF tokens** and authorization protect actions using automatic credentials.
- In **Spring Security Servlet and Reactive**, CSRF ignores safe methods by default and requires tokens on **POST, PUT, PATCH, DELETE** when CSRF is active. **Never disable CSRF wholesale just to avoid 403 errors**.
- **CORS preflight OPTIONS** must be processed before authentication steps that could block unauthenticated requests; the actual POST still passes through CSRF, authentication, and authorization.
- When testing, observe **actual method, cookies/credentials, OPTIONS, CSRF token, HTTP status, CORS headers, and business state** to identify the true cause and prevent duplicate processing.
