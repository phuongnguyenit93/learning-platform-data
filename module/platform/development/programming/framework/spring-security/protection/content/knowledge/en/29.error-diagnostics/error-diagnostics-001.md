# Distinguishing 401, 403, and Firewall Request Rejection Errors

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Three Similar-Looking Responses That Can Come from Three Different Layers

A Spring Boot application has an `/admin/report` API. A user sends a request and sees:

~~~http
HTTP/1.1 401 Unauthorized
~~~

or:

~~~http
HTTP/1.1 403 Forbidden
~~~

Another request containing an unusual URL might receive:

~~~http
HTTP/1.1 400 Bad Request
~~~

These three outcomes **do not differ merely in their status numbers**:

- **401 Unauthorized** typically indicates that the client has not provided valid authentication credentials to access the resource, and includes an HTTP authentication challenge mechanism.
- **403 Forbidden** typically indicates that the server understood the request but refuses to grant access, or another control layer rejected the operation.
- **A request rejected by the HTTP firewall** usually means the shape of the request is considered invalid or unsafe **before normal authorization evaluation**. The final HTTP status can be 400, 403, or another value depending on the layer and exception handling configuration; do not identify firewall rejections by status code alone.

In practice, 403 also appears from **CSRF**, **CORS**, a reverse proxy/WAF, or business code. A web page may report a CSP or CORS error without the **backend even receiving the request**. Therefore, the key diagnostic skill is identifying **which layer rejected the request**, rather than merely interpreting the HTTP status code.

### Learning Objectives

After this lesson, you will be able to:

1. Explain 401 and 403 according to HTTP semantics and how Spring Security selects `AuthenticationEntryPoint`/`AccessDeniedHandler`.
2. Distinguish `AuthenticationException`, `AccessDeniedException`, CSRF, and HTTP firewall `RequestRejectedException` on Servlet.
3. Find HTTP/log evidence to determine whether an error comes from Spring Security, the container, reverse proxy/WAF, CORS, or the browser.
4. Safely reproduce issues using `curl`, MockMvc, and WebTestClient, including anonymous requests, insufficient user permissions, invalid tokens, and CSRF.
5. Apply corresponding reasoning in Spring Security **Servlet** and **Reactive/WebFlux** without confusing the two filter stacks.
6. Fix configuration errors with minimal changes, **without disabling the firewall, CSRF, CORS, or authorization just to make a request return 200**.

## 2. Start from the Request Path, Not the Status Code

A request can be rejected before the controller ever runs:

~~~mermaid
flowchart TD
    A[Browser or HTTP client] --> B[CDN / WAF / Reverse proxy]
    B --> C[Web server / Servlet container]
    C --> D[Spring Security FilterChainProxy]
    D --> E{HTTP firewall accepts request?}
    E -- No --> F[RequestRejectedException / rejected request handling]
    E -- Yes --> G[Security filters: CORS, CSRF, auth, authorization...]
    G --> H{Sufficiently authenticated?}
    H -- No --> I[AuthenticationEntryPoint: possibly 401 or redirect]
    H -- Yes --> J{Sufficient permissions?}
    J -- No --> K[AccessDeniedHandler: usually 403]
    J -- Yes --> L[Controller / Business logic]
    L --> M[Success response or business error]
    B --> N[Proxy/WAF can also reject directly]
    C --> O[Container can also reject directly]
~~~

This diagram illustrates **the layered concept**, not the exact ordering of every filter in every configuration. For example, CSRF or CORS may reject before a request reaches authorization; an authentication filter may invoke the entry point itself; the HTTP firewall is integrated into the Servlet `FilterChainProxy` at the request-handling point before selecting a security chain.

| Layer | Possible Rejection Mechanism | Signs to Look For |
|---|---|---|
| Browser | CSP, mixed content, CORS on the response-reading side | Console/DevTools; request may never reach the server |
| CDN/proxy/WAF | Block rules, URI/header limits, rate limits, gateway auth | Response with edge indicators, trace ID, proxy logs |
| Servlet container / HTTP server | Malformed or oversized URL or header, size limit exceeded | Container access/error logs; may never reach Spring |
| Spring HTTP firewall | `StrictHttpFirewall`, `RequestRejectedException` | Firewall/`FilterChainProxy` logs, request rejection handler |
| Spring Security authentication | Missing/invalid credentials, expired session/token | Authentication entry point, `WWW-Authenticate`/redirect |
| Spring Security authorization | Authenticated but missing authority/role | AccessDeniedHandler, security decision |
| Spring Security CSRF/CORS | Invalid CSRF token, rejected preflight/origin | CSRF/CORS logs, status usually 403 |
| Controller/service | Business rule error, `ResponseStatusException`, custom handler | Handler/controller executed, application logs |

**Ask this question first:** How far did the request get? If the request was rejected by the firewall or container, there is no reason to start looking for a `@PreAuthorize` annotation in a controller first.

## 3. 401 Unauthorized: Missing or Invalid Authentication

According to HTTP, a **401 Unauthorized** response is used for requests lacking valid authentication credentials for a protected resource. With an appropriate HTTP authentication scheme, the 401 response includes a **`WWW-Authenticate`** header indicating how the client can authenticate.

HTTP Basic example:

~~~http
GET /admin/report HTTP/1.1
Host: app.example.com
~~~

Response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Realm"
~~~

The realm and actual formatting depend on configuration. Do not use example values to assert that every Spring Security API returns the exact same challenge string.

### Common Causes of 401

- The client did not send the required `Authorization` header or cookie/session.
- HTTP Basic credentials are invalid.
- Bearer token is missing, malformed, expired, has an invalid signature, or is not accepted for the resource.
- The API requires authentication while the browser has an expired session.
- Authentication was not populated into the proper security context for the request.

With a Bearer token, the response might be:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

However, challenge parameters depend on the scenario and configuration. Do not infer from 401 alone that a token has definitely expired; inspect the actual authentication cause.

### 401 Is Not Always Equal to "User Not Logged In" in Every Interface

A web application using **form login** may redirect to the login page instead of returning 401:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

For API applications using HTTP Basic or a Bearer resource server, 401 is more common. Additionally, a custom entry point configuration or pre-auth application might return 403 for unauthenticated requests. Therefore, **status alone is not enough to confirm whether a user is anonymous or logged in**.

## 4. 403 Forbidden: Not Permitted to Execute the Request

An authenticated request that lacks sufficient permissions may receive:

~~~http
GET /admin/report HTTP/1.1
Host: app.example.com
Authorization: Basic <credentials-redacted>
~~~

~~~http
HTTP/1.1 403 Forbidden
~~~

In Spring Security, a typical situation is that the user holds certain authorities while the resource requires a different authority:

~~~text
User: alice
Authorities: ROLE_USER
Endpoint /admin/report: requires ROLE_ADMIN
=> Access denied
~~~

**However, 403 does not automatically mean "logged in but missing ROLE_ADMIN".** Other reasons include:

- POST/PUT/PATCH/DELETE without a valid CSRF token when CSRF protection applies.
- CORS preflight rejected by server configuration.
- Bearer token is valid but lacks the required scope for the API.
- WAF/proxy rejects a URL or IP based on a rule.
- Application code explicitly returns 403.
- Request is unauthenticated, but the system's entry point/custom handler chooses to respond with 403.

With an OAuth 2.0 Bearer resource server, a valid token lacking scope may return:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
~~~

Not every application enables emitting challenges like this example. Distinguish **invalid token → usually 401** from **valid token without sufficient permission/scope → usually 403**, then inspect the actual authentication information in Spring Security.

### Role and Authority Are Not Identical Strings

For example:

~~~java
.requestMatchers("/admin/**").hasRole("ADMIN")
~~~

In the default configuration, `hasRole("ADMIN")` requires the corresponding authority `ROLE_ADMIN`. Whereas:

~~~java
.requestMatchers("/reports/**").hasAuthority("SCOPE_reports.read")
~~~

checks for an authority named literally `SCOPE_reports.read`. If the JWT converter, role prefix, or claim mapping is wrong, a user may log in successfully yet still receive 403. Look at the **actual granted authorities**, not just the raw token contents or the role displayed in the UI.

## 5. AuthenticationEntryPoint, AccessDeniedHandler, and ExceptionTranslationFilter

In **Spring Security Servlet**, `ExceptionTranslationFilter` is a key component that translates security exceptions thrown later in the filter chain into HTTP responses or redirects.

| Scenario | Typical Handling Mechanism | Common Outcome |
|---|---|---|
| `AuthenticationException` | Configured `AuthenticationEntryPoint` | HTTP Basic/Bearer usually 401; form login usually 302 |
| `AccessDeniedException` with fully authenticated user | `AccessDeniedHandler` | Usually 403 |
| `AccessDeniedException` while authentication is anonymous or certain remember-me states | May commence authentication via entry point | 401/302/configured value |
| Missing/invalid CSRF token | CSRF filter may use its access-denied handling | Usually 403 |
| `RequestRejectedException` from HTTP firewall | Request rejection handling at `FilterChainProxy`/container | Usually 400 in modern configurations, but verify |

**Not all exceptions in the system pass through `ExceptionTranslationFilter`.** For instance, the firewall may reject a request before security filters run, CORS/CSRF have their own handling paths, and an error at the proxy/container occurs before Spring Security.

### Example Authentication/Authorization Flow

~~~mermaid
flowchart TD
    A[Valid request reaches protected area] --> B{Valid authentication present?}
    B -- No --> C[AuthenticationEntryPoint]
    C --> D[401 Basic/Bearer or 302 login, depending on config]
    B -- Yes --> E{Meets required permissions?}
    E -- No --> F[AccessDeniedHandler]
    F --> G[Usually 403]
    E -- Yes --> H[Controller]
~~~

This is **the commonly observed outcome model**, not an absolute rule that "every anonymous request is 401 and every authenticated request is 403". The `Authentication` state, authentication mechanism, and configured entry point can change the outcome.

## 6. HTTP Firewall: Rejecting Requests Before Checking Roles

In the **Servlet stack**, Spring Security typically uses `StrictHttpFirewall` via `FilterChainProxy` to enforce constraints on incoming requests before passing them through the security filters.

Some request characteristics that may be rejected, depending on configuration and version:

- Non-normalized URLs such as unusual path segments.
- Semicolons `;`/path parameters or URL encoding forms deemed unacceptable by firewall policy.
- Encoded slashes/backslashes or disallowed characters.
- HTTP methods not on the allowed list or written invalidly.
- Header names/values or parameters failing validation checks.
- Control characters or request shapes that the container/proxy might also reject at an earlier layer.

These are **request shape restrictions**, distinct from whether the request carries a valid user and appropriate authorities. The firewall does not need to check `ROLE_ADMIN` to reject a disallowed URL.

### RequestRejectedException Is a Key Technical Signal

An illustrative diagnostic message:

~~~text
org.springframework.security.web.firewall.RequestRejectedException:
The request was rejected because the URL was not normalized
~~~

The exact class name and message vary by error type and version. If logs contain `RequestRejectedException`, inspect the actual received path/headers/method, how the container/proxy normalizes requests, and the firewall configuration. Do not modify `authorizeHttpRequests` or add authorities if the request never even reached authorization.

### Firewall HTTP Status Is Not Always 403

In many modern Spring Security Servlet configurations, rejected requests are passed to a `RequestRejectedHandler` that returns **HTTP 400**. Application setup, Spring Security version, container, proxy, or custom handlers can produce a different status.

Some systems may log a 500 error if the exception is not handled as expected; a WAF might return 403 for a similar request before it reaches Spring.

Therefore:

> **A reliable indicator of firewall rejection is the rejection point/actor and logs or request rejection handler, not merely the number 400 or 403.**

### Do Not Disable StrictHttpFirewall Just to Fix a Failing URL

A common anti-pattern is allowing all semicolons, URL encodings, or characters blocked by the default firewall when the actual cause is a misconfigured proxy rewrite or a client sending non-normalized URLs.

Before adjusting the firewall:

1. Determine the **original request values** and the URL that Spring actually receives.
2. Find the first layer that alters or rejects the URL.
3. Check whether the path required by the application can be expressed using a canonical URL, path variable, or proper query parameter.
4. If there is a genuine need to allow a specific request shape, evaluate risks across path matching, authorization, and proxy/container, and write security regression tests before changing configuration.

An overly broad firewall exception can create **URL interpretation discrepancies** between the container, proxy, and Spring Security, weakening security rule matching.

## 7. Scenario Comparison Matrix

| Request/Condition | Typical Outcome | First Layer to Investigate |
|---|---|---|
| GET protected resource, no credentials, using HTTP Basic | 401 + Basic challenge | Authentication entry point |
| GET protected resource, invalid Bearer token | Usually 401 | Authentication/decoder/entry point |
| GET by user with `ROLE_USER`, endpoint requires `ROLE_ADMIN` | Usually 403 | Authorization + authorities |
| Same-origin POST, authorized user but missing CSRF token | Usually 403 | CSRF filter |
| Browser OPTIONS preflight sends disallowed origin | May be 403 | CORS processor |
| Request path rejected by StrictHttpFirewall | Usually 400, may vary | HTTP firewall + rejection handler |
| Malformed URL or header rejected by container | May be 400/431 or other | Container/gateway |
| WAF rule blocks a request | Usually 403 or WAF-configured code | CDN/proxy/WAF |
| Browser CSP `connect-src` blocks `fetch` | Not necessarily any response from backend | Browser Console/Network |
| Browser receives API response but CORS forbids reading | JS may fail even though server processed HTTP | CORS/browser and API response |
| Form login requires authentication | May 302 to login | Authentication entry point |
| Controller explicitly throws `ResponseStatusException(FORBIDDEN)` | 403 | Controller/service |

**A 403 line in the Network tab cannot replace pinpointing which filter or layer returned 403.** Two responses with the same status code may require completely different fixes.

## 8. CORS and Preflight: A 403 Is Not Necessarily Authorization

A browser may send a preflight request:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://frontend.example.net
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

If the backend lacks a CORS configuration for the corresponding origin, method, or headers, the CORS processor may reject it, for example returning 403 or a message like:

~~~text
Invalid CORS request
~~~

This is **not** evidence that the user lacks `ROLE_ADMIN`. Conversely, a successful preflight does not mean the actual POST request is authenticated or carries a valid CSRF token.

### One Error Leading to Two Symptoms

An application might behave as follows:

~~~text
Browser -> OPTIONS preflight -> 403 from CORS
Browser -> does not send the actual POST
~~~

A developer sees "no POST on the backend" and starts modifying JWT or authorization logic, when the root cause is the rejected preflight.

When debugging:

1. Check `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` on the preflight request.
2. Verify that CORS configuration resides on **the API receiving the request** and is properly integrated into the Spring Security chain.
3. Determine whether the preflight response comes from Spring, a gateway, or the container.
4. Do not indiscriminately grant `Access-Control-Allow-Origin: *`, especially for credentialed flows.
5. Once preflight succeeds, inspect authentication, CSRF, and authorization on the **actual request**.

Permitting all `OPTIONS` requests via an authorization rule does not automatically generate valid CORS headers. CORS and authorization are related but independent responsibilities.

## 9. CSRF: A 403 for a Logged-In and Authorized User

Consider a state-changing form:

~~~html
<form method="post" action="/admin/report">
  <button type="submit">Generate Report</button>
</form>
~~~

In an application using session cookies and CSRF protection, a POST request typically requires a valid CSRF token. A user may have `ROLE_ADMIN` and still receive 403 on POST if the token is missing.

**Common pitfall:** GET `/admin/report` succeeding while POST to the same URL returns 403 **does not automatically prove** different authorization rules. The POST may have been rejected by `CsrfFilter` before the controller ran.

When using Thymeleaf and forms, ensure the CSRF token is injected/included via the template integration supported by Spring Security and the application. For JavaScript API calls, check which header/field carries the token and how it is obtained; do not disable CSRF globally just because an AJAX request returns 403.

### Same 403 Code, Two Different Causes

~~~text
GET /admin/report + ROLE_USER
  -> 403 because of missing ROLE_ADMIN

POST /admin/report + ROLE_ADMIN + missing CSRF token
  -> 403 because of CSRF protection
~~~

The fix for the first scenario is checking permissions and role mapping. The fix for the second is attaching the CSRF token to valid requests. **Do not** fix either by changing the endpoint to `permitAll()`.

## 10. Browser CSP, Mixed Content, and CORS Can Cause "Request Rejected" Without 401/403

For example, the frontend HTML returns:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self'
~~~

JavaScript attempts:

~~~javascript
fetch("https://api.example.net/orders")
  .catch(error => console.error(error));
~~~

If the API is not allowed by the document's `connect-src`, the browser may block the connection **before the API server receives the request**. JavaScript typically sees an error like `TypeError: Failed to fetch`, while the Console shows a CSP violation. There is no reason to search API logs for 401/403 if the request never reached the backend.

Conversely, a cross-origin request may actually be processed by the server and return HTTP 200/401/403, yet the browser prevents JavaScript from reading the response due to **CORS**. The UI might still report a "network error"; the HTTP status in the Network tab and the JavaScript exception do not necessarily align.

An HTTPS page attempting to load HTTP or `ws:` WebSocket resources may also be blocked by the browser due to mixed content/TLS. This is not an outcome from `AuthorizationManager`.

| Observation | Verification Direction |
|---|---|
| Console mentions `Content Security Policy: connect-src` | Check CSP on the **HTML response**, not just the API response |
| Console mentions `CORS policy` | Check origin, preflight, and API CORS response headers |
| Console mentions `Mixed Content` | Check HTTPS/WSS schemes and TLS configuration |
| Network tab shows a real HTTP 401/403 | Correlate server/proxy logs and security filters |
| Network tab shows no actual request reaching the API | Look for blockers in the browser or pre-send step |

## 11. Reverse Proxy, Gateway, and WAF: The 403 Responder May Not Be Spring

A common architecture:

~~~mermaid
flowchart LR
    B[Browser] --> E[CDN / WAF]
    E --> P[Reverse proxy / Gateway]
    P --> S[Spring Security]
    S --> C[Controller]
~~~

For example, a WAF blocks a request due to an anti-bot rule or URL inspection, and directly returns:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: text/html
~~~

That request may **never reach the Spring container**. Spring Security logs have no `AccessDeniedException`, the controller has no trace, and loosening roles will not change the outcome.

Clues that help locate the source:

- Headers/body/error pages bearing gateway, CDN, or WAF signatures.
- Trace/request ID appears at the proxy but does not appear in the application.
- Calling the origin directly in a controlled environment yields a different result than the public path.
- Only certain edge regions, user-agents, IPs, or HTTP methods fail.
- Proxy normalizes/decodes URLs differently from the container, altering firewall or route matching behavior.

**Do not rely solely on named headers to attribute origin**, because a gateway may also add headers to responses coming from the application. Correlate access logs, traces, and the specific configuration of each layer.

### Differences in URL Normalization

A URL with repeated slashes, semicolons, or special encoding may:

1. Be rejected immediately by the proxy/WAF.
2. Be rewritten by the proxy into a different path.
3. Be rejected by the container.
4. Reach Spring Security and be rejected by `StrictHttpFirewall`.

Without recording the **actual request received at each layer**, a team might mistake this for a `@RequestMapping` routing bug or method security issue. Do not disable normalization checks in the firewall just because a proxy is forwarding non-canonical URLs.

## 12. Six-Question Diagnostic Workflow

When receiving a ticket saying "API returns 401/403", ask in order:

1. **Is there an actual HTTP response?** Does the Browser Console report CORS/CSP/mixed content, or does the Network tab show a 401/403 response from a server?
2. **Which layer generated the response?** CDN/WAF, proxy, container, firewall, security filter, or controller? Are there corresponding trace IDs/logs?
3. **Which request failed?** Method, URL, query, required headers, `Origin`, cookies, auth scheme, CSRF token? Has sensitive data been redacted?
4. **What is the authentication state?** Anonymous, valid session, Basic credentials, Bearer token, remember-me, authenticated principal? Is there a challenge/redirect?
5. **Which authorization/CSRF/CORS rules apply?** What role/authority/scope does the endpoint require, does POST include a CSRF token, and does preflight match allowed origin/method/headers?
6. **What differs across environments?** Direct origin vs. public proxy, Servlet vs. WebFlux, which security chain, which configuration version?

Do not change multiple layers at once. Pick **one hypothesis**, build a reproduction case, save evidence, apply a minimal fix, and run regression tests.

### Quick Decision Flowchart

~~~mermaid
flowchart TD
    A[Observe error on client] --> B{HTTP 401/403/400 response present?}
    B -- No --> C[Check CSP, CORS, mixed content, DNS/TLS]
    B -- Yes --> D{Did request reach Spring app?}
    D -- No --> E[Check CDN/WAF, proxy, container]
    D -- Yes --> F{RequestRejectedException or firewall log?}
    F -- Yes --> G[Investigate URI/method/header and normalization]
    F -- No --> H{CSRF or CORS rejection?}
    H -- Yes --> I[Check token or preflight]
    H -- No --> J{Valid authentication?}
    J -- No --> K[Entry point, 401 or redirect by scheme]
    J -- Yes --> L{Sufficient permissions?}
    L -- No --> M[AccessDeniedHandler, usually 403]
    L -- Yes --> N[Check controller/business handler]
~~~

This diagram is an **investigative heuristic**, not an assertion that a request can only follow one branch. For example, a custom authentication entry point might return 403, or a controller might explicitly return 401; always confirm with logs and actual responses.

## 13. Reproducing with an HTTP Client: Methodically, Without Leaking Credentials

Assume a lab application runs at `http://localhost:8080`, with `/admin/report` protected by HTTP Basic and `ROLE_ADMIN`. The commands below **are not required to be run in STEP 4**; when practicing, only call systems you are authorized to test.

### 13.1. Unauthenticated Request

~~~bash
curl -i http://localhost:8080/admin/report
~~~

With HTTP Basic enabled and the route requiring authentication, the response is typically:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Realm"
~~~

If you receive 302 to `/login` instead of 401, the application may be using a form-login entry point. If you receive 403, check for another entry point or an earlier protection layer; **do not change configuration until you know what returned the status**.

### 13.2. Authenticated Request with Insufficient Permissions

~~~bash
curl -i -u analyst http://localhost:8080/admin/report
~~~

This command uses `-u analyst` so the client prompts for the password rather than placing a password on the command line. Assuming the backend has user `analyst` with `ROLE_USER` and valid credentials, the response is typically 403 because `ROLE_ADMIN` is missing.

**Do not** paste bearer tokens, session cookies, or real passwords into tickets, documentation, or logs. If a test client must be used, store secrets in an appropriate secrets manager/environment variable and redact them when sharing output.

### 13.3. Testing CORS Preflight Separately

~~~bash
curl -i -X OPTIONS http://localhost:8080/api/orders \
  -H 'Origin: https://frontend.example.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
~~~

This simulates a preflight request. Compare the response against the **intended CORS configuration**, including origin, method, and request headers. A 403 response like `Invalid CORS request` points to a different investigation path than an admin GET returning 403 for a missing role.

On Windows PowerShell, `curl` may be an alias depending on the environment; invoke `curl.exe` directly when using command-line syntax as shown above. The examples use standard POSIX shell `curl` syntax; quoting/escaping may need adjustment when running in PowerShell.

### 13.4. Testing a URL Shape Rejected by the Firewall

~~~bash
curl --path-as-is -i 'http://localhost:8080/api//orders'
~~~

`--path-as-is` lets you test a URL with unusual path characteristics that an HTTP client might otherwise normalize. However, a proxy/container may still normalize or reject it before Spring.

If the result is 400, you need **firewall logs or request-path traces** to prove the cause. If 404, the request may have reached routing. If 403, that alone is insufficient to conclude whether it passed through the firewall or authorization.

To test a semicolon case strictly in a lab environment:

~~~bash
curl --path-as-is -i 'http://localhost:8080/api;test=1/orders'
~~~

Do not probe systems outside your control with unusual URLs. These examples only support **controlled diagnostics** and do not replace firewall unit tests or testing through the actual proxy.

### 13.5. Comparing Public Path and Origin

If staging has a reverse proxy:

~~~bash
curl -i https://staging.example.net/admin/report
~~~

and if you are authorized to call the upstream directly:

~~~bash
curl -i http://localhost:8080/admin/report
~~~

Compare status, `WWW-Authenticate`, `Location`, response body, trace ID, and corresponding logs. **Do not assume the two requests are truly identical** if `Host`, scheme, cookies, route, or auth headers differ; build a comparison table before blaming the gateway.

## 14. Spring Security Servlet: Sample Configuration to Distinguish 401 and 403

Assume a Spring MVC application uses HTTP Basic for the lab API area and role-based authorities:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        );

        // Use HTTP Basic so 401 has an easy-to-inspect challenge.
        http.httpBasic(Customizer.withDefaults());

        // Keep default CSRF protection. Do not disable just to test 403.
        return http.build();
    }
}
~~~

Example controller with both GET and POST to test the CSRF scenario:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoReportController {

    @GetMapping("/admin/report")
    public String report() {
        return "report ready";
    }

    @PostMapping("/admin/report")
    public ResponseEntity<Void> generateReport() {
        return ResponseEntity.noContent().build();
    }
}
~~~

Assuming a user with `ROLE_USER` and another with `ROLE_ADMIN` are defined in the test environment, we can predict:

| Request | Authentication | CSRF | Outcome |
|---|---|---|---|
| GET `/admin/report` | Anonymous | Not needed for standard GET | Usually 401 (HTTP Basic) |
| GET `/admin/report` | Authenticated, `ROLE_USER` | Not needed | 403 |
| GET `/admin/report` | Authenticated, `ROLE_ADMIN` | Not needed | 200 |
| POST `/admin/report` | Authenticated, `ROLE_ADMIN` | **Missing** token when CSRF applies | 403 |
| POST `/admin/report` | Authenticated, `ROLE_ADMIN` | Valid token | 204 per controller |

**Note:** the security config code above does not create users/passwords in a database; MockMvc can simulate authentication via `spring-security-test`. To make real `curl` calls with HTTP Basic, the backend must configure valid users/credentials. The 401/403 codes in the table are expected outcomes **under this example configuration**, not a universal rule for every project.

### Do Not Use permitAll Arbitrarily to Fix AccessDeniedException

An incorrect fix:

~~~java
// Wrong in principle if the endpoint must only be accessible to ADMIN.
.requestMatchers("/admin/**").permitAll()
~~~

This makes the 403 disappear by **removing the authorization boundary**, without fixing role/authority mapping issues. Check whether the user actually holds `ROLE_ADMIN`, whether the path matches the intended matcher, and whether method security such as `@PreAuthorize` imposes another requirement.

## 15. Testing Servlet with MockMvc: Isolating Three Rejection Paths

Assume tests use `spring-security-test` with Spring Security filters integrated into MockMvc.

### 15.1. Anonymous → 401

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/admin/report"))
    .andExpect(status().isUnauthorized());
~~~

When the API uses HTTP Basic and the appropriate default entry point, you can also verify the challenge header:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/admin/report"))
    .andExpect(header().string(
        "WWW-Authenticate",
        containsString("Basic")
    ));
~~~

If the project uses form login, replace this 401 test with a redirect assertion matching your configuration; **do not force form login to return 401 just to match an example**.

### 15.2. Logged In but Missing Role → 403

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/admin/report")
        .with(user("analyst").roles("USER")))
    .andExpect(status().isForbidden());
~~~

`roles("USER")` sets the authority following the default role convention, corresponding to `ROLE_USER`. This tests authorization, not password verification.

### 15.3. Correct Role but POST Missing CSRF Token → 403

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mockMvc.perform(post("/admin/report")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/admin/report")
        .with(user("admin").roles("ADMIN"))
        .with(csrf()))
    .andExpect(status().isNoContent());
~~~

Using `with(csrf())` supplies a valid CSRF token via `spring-security-test`. The two requests differ only in the token, while authentication and route remain identical; this makes the CSRF evidence much stronger than a single uncompared POST returning 403.

If the application uses a non-default CSRF repository or custom request handler, the test must be configured accordingly. Do not assume `with(csrf())` automatically tests the entire browser cookie/template token delivery pipeline.

### 15.4. Firewall Tests Differ from Response Handler Tests

You can unit-test `StrictHttpFirewall` directly:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertThrows;

class FirewallBehaviorTest {

    @Test
    void rejectsSemicolonPathByDefault() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();
        MockHttpServletRequest request = new MockHttpServletRequest(
            "GET", "/api;test=1/orders"
        );
        request.setServletPath("/api;test=1/orders");

        assertThrows(
            RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request)
        );
    }
}
~~~

This test verifies the **firewall rejection condition**. It does not prove whether the final HTTP response returns 400 or 403, because it bypasses `RequestRejectedHandler`, the servlet container, and any proxy. To verify the status code, run an integration test against your project's full configuration and Spring Security version.

**Do not modify the firewall to make this unit test pass by allowing all semicolons.** If the application legitimately requires path parameters, first evaluate business requirements and discrepancies across the container, proxy, and path matching.

## 16. Reactive/WebFlux: Same 401/403 Semantics, Different Filter Stack

Spring Security Reactive uses `SecurityWebFilterChain` instead of Servlet's `SecurityFilterChain`. Corresponding components may include `AuthenticationWebFilter`, `ExceptionTranslationWebFilter`, `AuthorizationWebFilter`, `ServerAuthenticationEntryPoint`, and `ServerAccessDeniedHandler`.

**Do not copy Servlet classes like `ExceptionTranslationFilter`, `StrictHttpFirewall`, or `HttpServletRequest` into a WebFlux configuration.** Request handling, exception handling, and the HTTP server in Reactive have different APIs and execution paths.

### 16.1. WebFlux Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveDemoSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(exchanges -> exchanges
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated()
        );

        http.httpBasic(Customizer.withDefaults());
        // CSRF is a separate responsibility; do not disable it to mask POST errors.
        return http.build();
    }
}
~~~

Example WebFlux controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveReportController {

    @GetMapping("/admin/report")
    public Mono<String> report() {
        return Mono.just("report ready");
    }

    @PostMapping("/admin/report")
    public Mono<ResponseEntity<Void>> generateReport() {
        return Mono.just(ResponseEntity.noContent().build());
    }
}
~~~

### 16.2. Testing with WebTestClient

With Spring Security integrated into the test:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

// No authentication, using HTTP Basic: usually 401.
webTestClient.get()
    .uri("/admin/report")
    .exchange()
    .expectStatus().isUnauthorized();

// Has USER but lacks ADMIN: 403.
webTestClient.mutateWith(mockUser("analyst").roles("USER"))
    .get()
    .uri("/admin/report")
    .exchange()
    .expectStatus().isForbidden();

// Has ADMIN but missing CSRF on POST: 403.
webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .post()
    .uri("/admin/report")
    .exchange()
    .expectStatus().isForbidden();

// Has ADMIN and valid CSRF token: controller returns 204.
webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
    .mutateWith(csrf())
    .post()
    .uri("/admin/report")
    .exchange()
    .expectStatus().isNoContent();
~~~

These helpers require the `spring-security-test` dependency and a WebTestClient setup configured with Spring Security. Each test assumes the route exists and authentication/CSRF components match the configuration above.

### 16.3. Firewall in Reactive: Do Not Equate with Servlet

If WebFlux receives an unusual path, the request may be rejected by the HTTP server, proxy, or WebFlux firewall/validation mechanisms depending on the version and configuration. Investigation should rely on **WebFlux security logs**, the actual received request, the actual exception, and the response, rather than always expecting Servlet's `org.springframework.security.web.firewall.RequestRejectedException`.

The `StrictHttpFirewall`/`HttpFirewall` examples in sections 6 and 15 apply to Servlet. When using Reactive, consult the firewall API appropriate for your Spring Security version and test through a real HTTP server if your focus is URL encoding/normalization. A mocked WebTestClient handler test may not traverse the same parsing path as Netty or a production reverse proxy.

## 17. Logging and Observability: What Evidence to Keep and What Never to Log

To distinguish handling layers, you can selectively enable logs **in a controlled development/staging environment**:

~~~properties
# Use only in a controlled diagnostic environment.
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.firewall=DEBUG
~~~

For deeper short-term inspection, TRACE level on a specific component may be needed, weighing overhead and sensitive data exposure. **Do not leave DEBUG/TRACE enabled system-wide in production** just to hunt down a 403.

### What to Collect

| Evidence | Diagnostic Value |
|---|---|
| Timestamp + request/correlation ID | Correlates requests across CDN, proxy, and Spring |
| HTTP method, normalized route/path, and original path if safely capturable | Finds firewall/path matching errors |
| Status, `WWW-Authenticate`, `Location` | Distinguishes entry point/redirect |
| Principal/authentication type, not secrets | Identifies anonymous vs. authenticated |
| Required authority/scope and actual granted authorities, per safe logging policy | Finds authorization 403 causes |
| `CsrfException` or CSRF validation details without the token | Identifies POST 403 due to CSRF |
| Whether CORS origin/method/headers were permitted | Identifies preflight rejection |
| `RequestRejectedException` and firewall violation type | Identifies requests rejected before authorization |
| Upstream status and edge trace | Identifies WAF/proxy/container |
| Browser Console/Network (with sensitive data redacted) | Distinguishes CSP/CORS/mixed content |

### Strictly Avoid Logging or Sharing

- HTTP Basic passwords, raw bearer tokens/JWTs, session cookies, full CSRF tokens.
- Request/response bodies containing personal information, financial data, or secrets.
- Query strings containing tokens, API keys, or sensitive data.
- Unsanitized stack traces/DEBUG output when posting to public channels.

Error messages returned to the client should expose **just enough information**; internal diagnostic details belong in access-controlled logging systems.

### If Spring Security Logs Are Missing

Absence of authentication/authorization logs may mean the request:

1. Was blocked by the browser before sending.
2. Was rejected by the CDN/WAF/proxy/container.
3. Entered a different application/service or security chain than expected.
4. Was handled by the firewall at an earlier step than the logs you are watching.
5. Produced no matching logs due to log level or correlation mismatch.

Do not conclude "Spring Security is not running" simply because a specific DEBUG message is absent.

## 18. Multiple SecurityFilterChains, Matchers, and Method Security

An application may have **two security chains**:

~~~text
SecurityFilterChain A: /api/** → OAuth2 Resource Server/Bearer
SecurityFilterChain B: everything else → Form login/Session
~~~

In Servlet, `FilterChainProxy` selects the matching chain based on matchers and order. A request entering **an unintended chain** can cause:

- An API returning 302 to a login page instead of 401 Bearer.
- An HTML route demanding a Bearer token instead of a session.
- CSRF behaving differently from the API endpoint design.
- Authorization rules in the intended chain being completely bypassed.

### Investigate in Order

1. Determine the actual received URL after all context paths, proxy rewrites, and URL normalization.
2. Check which chain was selected, `securityMatcher` conditions, and `@Order`.
3. Check `authorizeHttpRequests`/`authorizeExchange` inside that chain.
4. Check the chain's auth scheme/entry point and CSRF/CORS settings.
5. If the request passes web authorization, check method security on the service/controller.

**Do not look only for `requestMatchers("/admin/**")`** if the application defines `securityMatcher("/api/**")` on a separate chain. An `/admin/report` request may not even enter the chain you are reading.

### Method Security Can Produce Additional 403s

For example:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasAuthority('SCOPE_reports.read')")
public String readReport() {
    return "report";
}
~~~

Even if the HTTP matcher only requires `authenticated()`, this method can deny a user lacking the authority. Distinguish a 403 raised at URL authorization from a 403 caused by method security or business code.

If you change the HTTP rule to `permitAll()` while the method still requires a scope, that neither enables an unauthorized user to access it legitimately nor avoids unintentionally widening exposure before the method call.

## 19. Expired Sessions, Remember-Me, and Counterintuitive 401/403 Cases

For applications using session cookies:

~~~text
Initially:
  Browser has valid session and ROLE_ADMIN
  GET /admin/report -> 200

Later:
  Session expires
  GET /admin/report -> 302 /login or 401, depending on entry point
~~~

If JavaScript frontend code treats every error as "insufficient permissions", it may display the wrong message: an expired session actually means **re-authentication is required**, not that a role was revoked.

Another scenario: a user just logged in and holds the right authority, yet POST returns 403 because the CSRF token came from a previous session. In multi-tab setups or after session rotation, the frontend may still be holding a stale CSRF token.

### Questions to Verify

- Is the session cookie sent with the request? Are `Secure`, `HttpOnly`, `SameSite`, Path, and Domain attributes appropriate?
- Is the browser accessing HTTPS through a proxy while the backend thinks the request is HTTP? Are trusted proxy/forwarded headers configured properly?
- Which request does the authentication in the security context belong to, and was it dropped across an async/reactive pipeline?
- Is remember-me authentication considered sufficient for sensitive operations, or is full re-authentication required?
- After login/logout/session change, has the frontend updated its CSRF token accordingly?
- Does the API use a Bearer token independently of session cookies, or are the two mechanisms accidentally mixed?

**Do not fix this by extending session lifetimes indefinitely, allowing insecure cookies, or skipping re-authentication.** Define the session/token lifecycle properly and design appropriate UX for re-login flows.

## 20. Custom Handlers: Status Codes May No Longer Reflect Default Paths

Spring Security lets you customize how responses are produced:

- `AuthenticationEntryPoint` decides how to commence authentication when needed.
- `AccessDeniedHandler` handles access-denied situations.
- HTTP firewall request rejection handling processes rejected requests.
- CORS/CSRF may have separate handling paths.
- `@ControllerAdvice`, exception handlers, or gateways can generate/remap errors at another layer.

An application might deliberately convert an authentication failure into 403 or return custom standardized JSON. Therefore, an "Access denied" log alone does not prove the response is always 403; inspect **which handler was actually invoked** and the final status code.

### Designing Consistent Responses While Preserving Semantics

An API might use a common error body:

~~~json
{
  "type": "https://app.example.com/problems/access-denied",
  "title": "Forbidden",
  "status": 403,
  "requestId": "example-request-id"
}
~~~

This example only illustrates a structured error format. Not every API must use this `type` URL; in production it should be an error-type identifier owned by your system rather than a randomly copied value.

When designing error responses:

1. Preserve 401 semantics for requests requiring authentication and 403 for forbidden requests whenever those reflect the true system outcome.
2. Keep the appropriate `WWW-Authenticate` challenge for HTTP authentication schemes.
3. Do not expose passwords, tokens, internal policies, or sensitive permission details in error bodies.
4. Use a request ID to correlate server logs instead of returning stack traces to the client.
5. Do not lump CSRF, firewall, CORS, and authorization into a single vague "access denied" entry in internal logs.

### When Can a 403 Be an Intentional Design Choice?

A service may return 403 to avoid disclosing resource state details or due to a specific authentication policy. Choosing status codes should be reviewed against HTTP semantics and security requirements, rather than letting individual controllers swap codes arbitrarily.

Some APIs choose 404 for resources a user is not authorized to know exist; in that case, **404 does not by itself prove the route does not exist**. Diagnostic order must still rely on logs and where the response originated.

## 21. Three Complete Investigation Scenarios

### Scenario A — 401 from Bearer API, Not a Missing Role

**Symptom:** frontend calls `GET /api/me` and receives 401; the development team suspects the API requires the wrong authority.

**Evidence to find:**

1. Does the response have `WWW-Authenticate: Bearer` or a corresponding challenge?
2. Did the request send the token to the right origin/path?
3. Was the token expired, carrying wrong issuer/audience, or rejected by the decoder?
4. Did authentication succeed and did the security context receive a principal?

**Sample conclusion:** if the token is rejected before authentication is established, changing role mappings accomplishes nothing. Fix the token lifecycle/configuration/credentials first, then test authorization.

### Scenario B — Same User Gets GET 200, POST 403

**Symptom:** an admin can view the report, but clicking "Generate Report" returns 403.

**Checks:**

1. Does the POST hit the right route and the right security chain?
2. Is a valid CSRF token present in the configured header/field?
3. Was the POST rejected by CORS preflight before being sent?
4. When adding a valid CSRF token in a **test environment**, does the result turn into 204/200 per controller?
5. Is there separate method-level authorization on the POST handler?

**Sample conclusion:** if POST with a valid token succeeds while POST without a token returns 403, the cause is CSRF, not a missing `ROLE_ADMIN`. Keep CSRF protection and fix how the frontend obtains/sends the token.

### Scenario C — Normal URL Returns 200, Semicolon URL Returns 400

**Symptom:** `GET /api/orders` succeeds, while `GET /api;test=1/orders` returns 400.

**Checks:**

1. Did the proxy/container or Spring return the response?
2. Do logs contain `RequestRejectedException`?
3. Do the original URL and the URL reaching Spring preserve the semicolon segment?
4. Does the firewall use default `StrictHttpFirewall` or a custom one?
5. Can the client express the parameter more safely using a query string or path variable?

**Sample conclusion:** if firewall tests and logs confirm the URL was rejected before authorization, granting `ROLE_ADMIN` cannot fix the error. Switch to a canonical URL or redesign the request; any firewall change requires a security review.

## 22. Comprehensive Practice Lab

**Context:** Build a lab Spring Boot application with the following routes:

~~~text
GET  /public/ping      public
GET  /admin/report     requires ROLE_ADMIN
POST /admin/report     requires ROLE_ADMIN and a valid CSRF token
GET  /api/orders       test data
~~~

**Tasks:**

1. Configure a Servlet `SecurityFilterChain` using HTTP Basic, restrict `/admin/**` with `hasRole("ADMIN")`, and keep CSRF protection enabled.
2. Create an admin GET case **without authentication**; verify 401 and the HTTP Basic challenge.
3. Create a GET case with `ROLE_USER`; verify 403 and trace it to the authorization rule.
4. Create a GET case with `ROLE_ADMIN`; verify the controller works.
5. Try POST with `ROLE_ADMIN` but **without a CSRF token**; verify 403. Add the token in the test and verify the controller returns 204.
6. Send an unusual URL via `curl --path-as-is` in the lab environment. Check logs or unit-test `StrictHttpFirewall` to see if `RequestRejectedException` occurs; do not conclude from HTTP 400 alone.
7. Try a preflight request with a disallowed `Origin`. Observe where CORS rejects it and distinguish it from an authorization 403.
8. Create a test HTML page with CSP `connect-src 'self'`, call an API on another origin, and observe whether the browser blocks it before sending.
9. Add a simulated reverse proxy/WAF; compare direct origin responses vs. public hostname responses when a gateway rule rejects the request.
10. Port the 401, role-based 403, and CSRF-based 403 cases to **WebFlux/WebTestClient**, without using Servlet firewall classes in WebFlux.
11. If multiple security chains exist, create a case that hits the wrong chain and explain why an API might receive a 302 redirect instead of 401.
12. Build a results table listing method/path, authentication state, CSRF/CORS, rejecting layer, HTTP status, proving logs, and the minimal fix.

### Self-Assessment Questions

1. Why does HTTP 401 typically include `WWW-Authenticate`? What might a form-login app return instead of 401?
2. Does HTTP 403 always mean the user is logged in and missing a role?
3. When an authenticated user lacks `ROLE_ADMIN`, which component typically handles the authorization failure?
4. Does `ExceptionTranslationFilter` handle every HTTP firewall error occurring before the filter chain?
5. Why should you look for `RequestRejectedException` or the rejection point instead of looking only at status 400?
6. How does a 403 `Invalid CORS request` differ from a 403 produced by `AccessDeniedHandler`?
7. Why might an admin succeed with GET yet still get 403 on POST?
8. What kinds of issues is the HTTP firewall trying to mitigate by rejecting semicolons or non-canonical paths?
9. Why should you not add wildcards or disable `StrictHttpFirewall` just to make a request succeed?
10. When the browser reports a CSP error, did the Spring API necessarily receive the request?
11. Why can a proxy/WAF return 403 with no access-denied log in Spring Security?
12. What authority does `hasRole("ADMIN")` typically correspond to in the default configuration?
13. How does the difference between Servlet `SecurityFilterChain` and Reactive `SecurityWebFilterChain` affect tests?
14. Why can a request receiving a 302 login redirect indicate a mismatched entry point/chain for an API?
15. What evidence lets you distinguish a CSRF 403 from a missing-permission 403?
16. When a custom handler returns a non-default status code, what information should you rely on to determine the cause?

## 23. Quick Troubleshooting Reference Table

| What to Ask First? | Priority Signal | Remediation Direction |
|---|---|---|
| Did a real request reach the server? | Browser Console/Network | CSP, mixed content, CORS, or networking |
| Where did 401 come from? | Challenge, entry point, authentication failure | Check credentials/session/token |
| Is 403 from authorization? | Valid authentication, denied authority/scope | Check roles/authorities and rules |
| Is 403 from CSRF? | Mutating method, missing/wrong token, CSRF log | Fix token transmission mechanism |
| Is 403 from CORS? | OPTIONS preflight, `Invalid CORS request` | Fix CORS configuration on the API |
| Is 403 from proxy/WAF? | Edge response/traces, missing app logs | Check gateway rules |
| Is 400 from HTTP firewall? | `RequestRejectedException`, unusual URI/method/header | Normalize client/proxy; review firewall |
| Is there a 302 redirect? | `Location: /login`, form entry point | Verify auth scheme and chain |
| How do Servlet and Reactive differ? | Different filter/exception handlers and HTTP server | Use the right API/tests for the stack |
| Is the fix still safe? | Regression tests + logs + browser | Keep CSRF/CORS/firewall/session intact |

## 24. Key Takeaways

**401 is primarily about authentication; 403 is primarily about lack of permission; HTTP firewall rejects requests due to unacceptable request shape, potentially before authorization is ever evaluated.** In Spring Security Servlet, key components are `AuthenticationEntryPoint`, `AccessDeniedHandler`, `ExceptionTranslationFilter`, `StrictHttpFirewall`, and `RequestRejectedHandler`. A 403 can be CSRF, CORS, or proxy/WAF; a firewall-blocked request frequently surfaces as 400 in many setups, though there is no single fixed status across all layers.

Locate **the rejection point**, authentication state, authorities, CSRF token, preflight, actual received path/headers, and logs from proxy/container/Spring. Reproduce with controlled requests, MockMvc/WebTestClient, and the browser, then fix **the right layer**. This diagnostic approach preserves all HTTP defense layers in `SPRING_SECURITY_HTTP_PROTECTION`: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection must continue working together rather than being disabled to hide an error code.
