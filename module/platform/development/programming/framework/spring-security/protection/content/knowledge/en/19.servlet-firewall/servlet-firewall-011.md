# RequestRejectedException and RequestRejectedHandler

## 1. Context: requests rejected before application processing

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we have covered Spring Security's HTTP and browser defense layers: HTTP firewall, CSRF, CORS, security headers, CSP, HSTS, and session protection. On the Servlet stack, `StrictHttpFirewall` helps reject requests failing policies on URLs, HTTP methods, hostnames, or other request components before the application proceeds.

Suppose there is an HTTP request:

```http
GET /admin;debug=1/reports HTTP/1.1
Host: app.example.test
Accept: application/json
```

The semicolon in the path can create discrepancies in how the Servlet container, reverse proxy, Spring Security matcher, and Spring MVC interpret the path. Under standard `StrictHttpFirewall` configuration, this request can be rejected **before selecting `SecurityFilterChain`**.

What learners need to know is not merely "the request was blocked", but:

1. Which exception does Spring Security use to represent the cause?
2. Which component catches the exception and decides the response?
3. What status does the client receive by default, and which layer produces that status?
4. How do you return a safe message, record the event, and test **without loosening the firewall**?
5. How do you distinguish a firewall rejection from authentication, authorization, CSRF, CORS, or pre-Java HTTP parser errors?

The two central APIs are:

- `org.springframework.security.web.firewall.RequestRejectedException`: exception indicating the request was rejected by the firewall.
- `org.springframework.security.web.firewall.RequestRejectedHandler`: contract used by `FilterChainProxy` to handle rejection situations.

**Key message:** prettier error handling does not mean **letting the request pass**. A `RequestRejectedHandler` must terminate the rejected request safely; never treat the request as sanitized and re-run business handlers.

### Learning Outcomes

Upon completing this lesson, you can:

1. Explain the position of `HttpFirewall` and the lifecycle of `RequestRejectedException` inside `FilterChainProxy`.
2. Distinguish `RequestRejectedHandler`, `AuthenticationEntryPoint`, `AccessDeniedHandler`, `ExceptionTranslationFilter`, and `@ControllerAdvice`.
3. Understand the behavior of `HttpStatusRequestRejectedHandler`, `DefaultRequestRejectedHandler`, and `CompositeRequestRejectedHandler`.
4. Configure handlers via `WebSecurityCustomizer`/`WebSecurity.requestRejectedHandler(...)`, avoiding misplaced filters inside a chain.
5. Build `400` responses or minimal JSON errors without leaking raw URIs, parameters, tokens, or exception messages.
6. Record metrics/logs safely, accounting for observability while avoiding high cardinality from client-controlled data.
7. Write unit tests, `FilterChainProxy` tests, MockMvc tests, and HTTP integration tests across container/proxy.
8. Diagnose `400`/`401`/`403`/`404`/`405` responses and committed-response scenarios.
9. Compare with Reactive/WebFlux and the `ServerExchangeRejectedHandler` API.

## 2. Two concepts: exception and handler

### 2.1. What is `RequestRejectedException`?

`RequestRejectedException` is a Spring Security Web **`RuntimeException`** thrown when `HttpFirewall` rejects a request. It is neither an `AuthenticationException` nor an `AccessDeniedException`.

Illustrative meaning:

```java
throw new RequestRejectedException(
    "The request was rejected by a firewall rule");
```

This snippet illustrates the mechanism, **not advice to throw this exception from every controller when business validation fails**. For invalid business data, use validation/type conversion and HTTP `400` at the MVC layer; for unauthorized access, let authorization handle it.

A `RequestRejectedException` may carry a message containing details about the rejected request. **Never display `exception.getMessage()` verbatim to clients** if the message could contain raw URLs, parameters, control characters, or client-supplied strings.

### 2.2. What is `RequestRejectedHandler`?

This is the interface `FilterChainProxy` uses to handle the exception above:

```java
public interface RequestRejectedHandler {

    void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        RequestRejectedException exception
    ) throws IOException, ServletException;
}
```

This signature uses `jakarta.servlet.http.*` and `jakarta.servlet.ServletException` in Spring Security 6.x/7.x. Older Spring Security 5.x typically used `javax.servlet.*`; do not mix imports between the two ecosystems.

The handler receives:

- the original **request** involved in the rejection;
- the **response** it can use to report the error;
- the **exception** containing cause details.

The handler can call `response.sendError(...)`, write a safe response, record metrics, or rethrow the exception. It is **not** an API to disable URL, method, or hostname rejection rules.

### 2.3. Why use a dedicated handler?

A request rejected before authentication/authorization should not necessarily be treated as "user not logged in" (`401`) or "user lacks permission" (`403`). The event describes **a request failing the HTTP firewall's input contract**.

Having a dedicated handling point ensures:

- Clients receive a deterministic response.
- Abnormal requests never reach controllers.
- Telemetry distinguishes the cause without leaking details.
- Statuses can align with gateway and error page policies.
- Other defense mechanisms stay focused on their own responsibilities.

## 3. Execution flow of `FilterChainProxy`

```mermaid
flowchart TD
    A["HTTP client"] --> B["CDN / WAF / reverse proxy"]
    B --> C["Servlet HTTP parser / container"]
    C --> D["DelegatingFilterProxy"]
    D --> E["FilterChainProxy"]
    E --> F["HttpFirewall.getFirewalledRequest"]
    F --> G{"RequestRejectedException thrown?"}
    G -->|Yes| H["RequestRejectedHandler"]
    H --> I["HTTP error response / telemetry"]
    G -->|No| J["FirewalledRequest"]
    J --> K["Select SecurityFilterChain"]
    K --> L["CSRF / auth / authorization / header writers"]
    L --> M["Spring MVC handler and service"]
    M --> N["Normal response"]
    C --> O["Parser may reject before Java"]
    O --> I
```

In current `FilterChainProxy` source, the core logic is:

1. Receive `ServletRequest` and `ServletResponse`.
2. Invoke `HttpFirewall.getFirewalledRequest(...)` and `getFirewalledResponse(...)`.
3. Use the wrapped request to find the matching `SecurityFilterChain`.
4. Execute security filters and forward down the Servlet chain.
5. When an exception occurs, inspect the cause chain for `RequestRejectedException`.
6. If found, invoke `requestRejectedHandler.handle(originalRequest, originalResponse, exception)`.
7. Clean up security context and filter-applied state per the filter lifecycle.

This detail explains why **an error detected during header/parameter access can happen after the wrapper was created** yet still be handled by `FilterChainProxy` if the exception propagates back through the range caught by the proxy.

### 3.1. Rejection does not always happen at the exact same moment

There are at least three moments:

- **Before wrapper creation:** `StrictHttpFirewall` checks method/path/host and rejects immediately.
- **During chain selection:** a `RequestMatcher` reads the request via the wrapper and hits disallowed data.
- **When filters/handlers read data:** a `FirewalledRequest` getter detects a header/parameter failing a predicate while the request is still traversing `FilterChainProxy`.

Never assume every `RequestRejectedException` is thrown inside `getFirewalledRequest(...)`. Several header and parameter rules are checked **when the data is accessed**, depending on implementation/version.

### 3.2. What if the HTTP parser rejects before `FilterChainProxy`?

A request with a malformed HTTP request line, invalid Host header, or ambiguous framing can be rejected by NGINX, Tomcat, Jetty, or Undertow **before a valid `HttpServletRequest` exists**.

In that case:

- The application's `RequestRejectedHandler` **is not called**.
- The backend may have no access log for that request.
- Status/body/headers are produced by the **proxy or container**.
- The response may lack CSP/HSTS added by Spring Security.

**Never conclude** that seeing a public HTTP `400` means `StrictHttpFirewall` definitely ran.

## 4. Which situations can produce `RequestRejectedException`?

`StrictHttpFirewall` performs multiple checks. Exact rules and options must be verified against the Spring Security version in use.

| Check group | Illustrative input | What to understand |
| --- | --- | --- |
| Semicolon in path | `/admin;v=1/reports` | Rejected by default to reduce path-parameter ambiguity. |
| Encoded slash | `/files/a%2Fb` | Can alter path segment boundaries after decoding. |
| Encoded backslash | `/files/a%5Cb` | Can cause divergence between HTTP path and filesystem path. |
| Raw backslash | `/files/a\b` | Handled inconsistently across parsers/stacks. |
| Double slash/dot segments | `/a//b`, `/a/../b` | Path normalization can differ across layers. |
| Encoded percent | `/files/a%252Fb` | Can lead to double decoding. |
| HTTP method outside allowlist | `TRACE`, unconfigured lowercase method | `StrictHttpFirewall` uses a case-sensitive method allowlist. |
| Disallowed hostname | `attacker.example` with host allowlist | `setAllowedHostnames` predicate inspects `getServerName()`. |
| Header name/value fails predicate | Control characters/unassigned Unicode | May reject when code reads headers. |
| Parameter name fails predicate | Name containing control characters | May reject when calling `getParameter*`. |
| Parameter value fails custom predicate | Oversized/non-conforming string per app rule | Default value predicate allows all values; custom predicates tighten. |
| Request fails other URL rules | Invalid normalization/encoding per policy | Container may reject before firewall sees it. |

**Important:** the examples above are **cause groups to investigate**, not a guarantee every URL produces the same exception across all gateways/containers. Also, a `RequestRejectedException` thrown manually elsewhere in the app may be caught by `FilterChainProxy` if it bubbles through the catch block; avoid doing that to replace business validation.

### 4.1. Firewall rules differ from business errors

`GET /api/orders?page=abc` may pass the firewall yet MVC cannot convert `abc` to `int`. That error belongs to **binding/validation**, not necessarily `RequestRejectedException`.

`GET /api/orders/42` may have a completely valid URL yet the user lacks permission to view the order. That error belongs to **authorization**, not the firewall.

`POST /account` may pass the firewall yet be blocked by `CsrfFilter` for a missing token. That is **CSRF**, not URL normalization.

## 5. Built-in handlers in Spring Security

Spring Security provides several `RequestRejectedHandler` implementations.

| Handler | Primary behavior | When to use |
| --- | --- | --- |
| `HttpStatusRequestRejectedHandler` | Sends a configured HTTP error status, `400` by default. | Most applications wanting to reject with a deterministic status. |
| `DefaultRequestRejectedHandler` | **Rethrows the exception** instead of writing a normal response. | When an outer error-handling layer is designed and tested to handle it. |
| `CompositeRequestRejectedHandler` | Invokes multiple handlers in sequence. | Combine metrics/logging with a final response-emitting handler. |
| `ObservationMarkingRequestRejectedHandler` | Supports Micrometer Observation/tracing. | When the system has a registry and wants to mark rejections in telemetry. |
| Custom `RequestRejectedHandler` | Explicitly produces JSON/status/telemetry with a custom contract. | APIs needing a stable error response backed by a security review. |

### 5.1. `HttpStatusRequestRejectedHandler`

The straightforward option:

```java
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;

var handler = new HttpStatusRequestRejectedHandler();
```

The no-arg constructor uses **HTTP 400** per Javadoc. You can pass a status explicitly:

```java
var handler = new HttpStatusRequestRejectedHandler(400);
```

It uses the HTTP error-sending mechanism rather than turning a rejected request into a valid one. The Servlet container may invoke an error page/ERROR dispatch for `sendError`; therefore the final response body can differ between test and production environments.

### 5.2. `DefaultRequestRejectedHandler`

The name `DefaultRequestRejectedHandler` easily misleads. Javadoc specifies this implementation **rethrows `RequestRejectedException`**.

```java
import org.springframework.security.web.firewall.DefaultRequestRejectedHandler;

var handler = new DefaultRequestRejectedHandler();
```

**Do not misunderstand:** the word "Default" in the class name **does not mean** modern `FilterChainProxy` picks this class by default. Current `FilterChainProxy` source initializes `new HttpStatusRequestRejectedHandler()` to produce a `400` response.

If you switch to `DefaultRequestRejectedHandler` to "reduce logs", the exception can propagate to the container/error pipeline and become another response, even `500` depending on setup. Do not use it unless a reliable outer handling layer exists and is thoroughly tested.

### 5.3. `CompositeRequestRejectedHandler`

One handler can record telemetry while another emits the response:

```java
import org.springframework.security.web.firewall.CompositeRequestRejectedHandler;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedHandler;

RequestRejectedHandler recordEvent = (request, response, rejection) -> {
    // Do not record raw URIs, headers, cookies, or exception messages.
    // Example: increment a counter with fixed labels.
};

RequestRejectedHandler composite = new CompositeRequestRejectedHandler(
    recordEvent,
    new HttpStatusRequestRejectedHandler(400)
);
```

**Rule:** place recording-only components first and the response-emitting component last. If an earlier handler throws an exception, the chain can stop before subsequent handlers; verify implementation behavior and test in your project.

### 5.4. `ObservationMarkingRequestRejectedHandler`

Some modern versions include this class taking an `ObservationRegistry` to mark rejections on the current observation. It can be paired with a status handler:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.security.web.firewall.CompositeRequestRejectedHandler;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.ObservationMarkingRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedHandler;

RequestRejectedHandler observedHandler(ObservationRegistry registry) {
    return new CompositeRequestRejectedHandler(
        new ObservationMarkingRequestRejectedHandler(registry),
        new HttpStatusRequestRejectedHandler(400)
    );
}
```

This is an illustrative **factory method**; integrate the handler into `WebSecurity` as shown below. Never treat an observation-only handler as a complete solution for sending status codes; you need a suitable terminal handler so clients receive `400`. Verify Micrometer Observation dependencies and APIs for your exact Spring Security version.

## 6. Default `FilterChainProxy` produces HTTP 400

Current `FilterChainProxy` source follows this structure:

```java
private HttpFirewall firewall = new StrictHttpFirewall();

private RequestRejectedHandler requestRejectedHandler =
    new HttpStatusRequestRejectedHandler();
```

Therefore, when `FilterChainProxy` itself uses defaults and a request reaches the firewall, a `RequestRejectedException` normally produces **HTTP 400 Bad Request**.

### 6.1. Why not say "every rejection always returns 400"?

There are several operational exceptions:

1. Reverse proxies or HTTP servers can reject **before Java** with their own status.
2. The application may have configured a different `RequestRejectedHandler`.
3. Error dispatch or container error pages can determine the final **body/headers**.
4. Clients may receive responses generated by CDN/cache/gateway without calling the backend.
5. If the response already committed before an exception occurred, it may be **impossible to change the status**.
6. A different Spring Security version or a manually configured `FilterChainProxy` may alter defaults.

When documentation says "defaults to `400`", understand that within the scope of **`FilterChainProxy` and `HttpStatusRequestRejectedHandler`**, not as a guarantee across every component on the Internet path.

### 6.2. `sendError(400)` vs. `setStatus(400)`

`HttpStatusRequestRejectedHandler` uses the error-sending mechanism. A custom handler might only set the status and write the body directly.

- `response.sendError(400)`: triggers Servlet container error handling; may invoke error pages or ERROR dispatch.
- `response.setStatus(400)`: sets status yet **does not trigger Servlet error dispatch**.
- Writing JSON after `sendError` may not take effect or may be overwritten by the container.

Do not mix both approaches haphazardly inside one handler. Choose an explicit HTTP contract and test status, content type, body, and headers through a real Servlet container.

### 6.3. Do not use `403` to mask `400`

`403 Forbidden` typically signals authorization/CSRF failures. For malformed or firewall-rejected requests, `400 Bad Request` is a sensible built-in choice. An organization may pick another status by policy, yet should avoid misleading monitoring/clients into thinking a request lacked permissions rather than failing input format checks.

**Never turn it into `200`** or redirect to login on every firewall rejection. That hides security signals and creates unpredictable behavior.

## 7. Distinguishing `RequestRejectedHandler` from other handlers

The table below is especially valuable when debugging security errors:

| Mechanism | Exception/condition | Processing location | Typical outcome |
| --- | --- | --- | --- |
| `RequestRejectedHandler` | `RequestRejectedException` from firewall | `FilterChainProxy` | Typically `400`. |
| `AuthenticationEntryPoint` | Unauthenticated/`AuthenticationException` | `ExceptionTranslationFilter` or auth mechanism | `401` or login redirect. |
| `AccessDeniedHandler` | `AccessDeniedException` when authenticated yet lacking rights | `ExceptionTranslationFilter` | Typically `403`. |
| `CsrfFilter` | Missing/invalid CSRF token on CSRF-protected request | Security filter chain | Typically `403`. |
| CORS processor | Disallowed origin/method/headers | CORS filter/integration | Preflight/actual response rejected per policy. |
| MVC `@ControllerAdvice` | Exceptions handled by MVC exception resolvers | Inside `DispatcherServlet` | `400`/`404`/`422`/etc. |
| Servlet HTTP parser | Invalid request line/header/size/framing | Before Servlet filters | Container-chosen status. |
| Reverse proxy/WAF | Request blocked by network/HTTP policy | Before backend | Edge-generated status/body. |

### 7.1. `ExceptionTranslationFilter` does not catch firewall rejections

`ExceptionTranslationFilter` specifically handles `AuthenticationException` and `AccessDeniedException`. It resides **inside the selected security filter chain**. When `StrictHttpFirewall` rejects before chain selection, `ExceptionTranslationFilter` has not run.

Thus configuring:

```java
http.exceptionHandling(ex -> ex
    // authenticationEntryPoint(...)
    // accessDeniedHandler(...)
);
```

is not the right way to customize the response for `RequestRejectedException`. Configure `RequestRejectedHandler` on `WebSecurity`/`FilterChainProxy`.

### 7.2. `@RestControllerAdvice` is unreliable for pre-MVC rejections

Example:

```java
@RestControllerAdvice
class ApiExceptionAdvice {

    @ExceptionHandler(Exception.class)
    // ...
}
```

This only handles exceptions that reach MVC exception resolving. A request rejected by the firewall **before `DispatcherServlet`** will not be processed by `@ControllerAdvice` like an ordinary controller exception.

If an API needs consistent JSON error responses for firewall rejections, configuring `RequestRejectedHandler` directly is cleaner. Never write `@ExceptionHandler(RequestRejectedException.class)` expecting it to catch all `StrictHttpFirewall` rejections.

### 7.3. `OncePerRequestFilter` does not replace the rejection handler

A filter added with `HttpSecurity.addFilterBefore(...)` sits **inside an already selected chain**, whereas `HttpFirewall` inspects before chain selection.

If a custom filter tries to catch firewall exceptions, it may not wrap the right scope. Do not "fix" errors by wrapping the entire pipeline in a custom filter when your goal is merely customizing the `RequestRejectedException` response.

## 8. Configuring `RequestRejectedHandler` via `WebSecurityCustomizer`

Spring Security Servlet lets you customize `WebSecurity`, for example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;

@Configuration
class RejectionResponseConfiguration {

    @Bean
    WebSecurityCustomizer rejectedRequestCustomizer() {
        return web -> web.requestRejectedHandler(
            new HttpStatusRequestRejectedHandler(400));
    }
}
```

`WebSecurity.requestRejectedHandler(...)` is available in modern Spring Security versions (since 5.7 per Javadoc). This configures the handler on the `FilterChainProxy` built by Spring Security, rather than adding a standalone filter after chain selection.

**Things to note:**

- Setting just status 400 here is usually **unnecessary** if defaults already match.
- Include it in the project when you need an explicit policy declaration or plan to attach telemetry/custom responses.
- Do not register multiple `WebSecurityCustomizer` beans customizing the same handler with conflicting decisions.
- Verify the runtime `FilterChainProxy` actually receives the handler, especially in projects with multiple application contexts.
- If your Spring Security version lacks this API, check Javadoc for your version rather than copying blindly.

### 8.1. Avoid declaring `@Bean RequestRejectedHandler` assuming auto-wiring

Do not automatically assume declaring:

```java
@Bean
RequestRejectedHandler requestRejectedHandler() { ... }
```

automatically swaps the handler inside `FilterChainProxy`. A bean can exist in the context yet never be wired into `WebSecurity`/`FilterChainProxy` unless configuration connects it.

Wire it explicitly via `WebSecurityCustomizer` or a project-supported integration API, then **test the response end-to-end**.

### 8.2. Modifying `FilterChainProxy#setRequestRejectedHandler` directly

This API exists:

```java
filterChainProxy.setRequestRejectedHandler(handler);
```

Yet in a typical Spring Boot/Spring Security application, **do not manually instantiate a new `FilterChainProxy`** just to call the setter, as you can break security chains, filter ordering, and existing integrations.

Using `WebSecurityCustomizer` is usually far easier to manage. Configure the proxy directly only when your framework/integration architecture **explicitly manages the `FilterChainProxy` lifecycle** and has strict tests.

## 9. Custom handler returning minimal JSON

An API may want a consistent JSON error response:

```json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "The request was rejected."
}
```

The payload excludes raw URLs, methods, headers, tokens, or exception messages. It informs the client the request was rejected **without exposing internal firewall policies**.

### 9.1. Servlet implementation

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.RequestRejectedHandler;

public final class SafeJsonRequestRejectedHandler
        implements RequestRejectedHandler {

    private static final String BODY = """
        {
          "type": "about:blank",
          "title": "Bad Request",
          "status": 400,
          "detail": "The request was rejected."
        }
        """;

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            RequestRejectedException exception) throws IOException {

        if (response.isCommitted()) {
            // Cannot guarantee changing status/body after commit.
            // Record sanitized telemetry at the operations layer if needed.
            return;
        }

        response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType("application/problem+json");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(BODY);
    }
}
```

Assumes Java 17+ (text blocks) and Jakarta Servlet/Spring Security 6.x+. `application/problem+json` is the media type for Problem Details; the sample uses basic fields for illustration without depending on a Spring MVC controller.

### 9.2. Registering the custom handler

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;

@Configuration
class SafeRejectionHandlerConfiguration {

    @Bean
    WebSecurityCustomizer customRejectedRequestHandler() {
        return web -> web.requestRejectedHandler(
            new SafeJsonRequestRejectedHandler());
    }
}
```

This example is an **alternative to the config in section 8**; do not register both to compete.

### 9.3. Why check `response.isCommitted()`?

Normally the firewall rejects before any response is written. Yet if a header/parameter getter triggers a rejection while downstream code has already started writing the response, the status/body may **already be committed**.

A handler attempting `sendError` or `setStatus` after commit can trigger secondary exceptions or fail to modify the response. Good practice:

- Avoid writing responses before validating critical inputs.
- Perform validation/authorization before streaming data.
- In the handler, check commit state before modifying the response.
- Record a sanitized event, without claiming the client received `400` if the response was already committed.
- Design streaming/SSE/WebSocket upgrades with clear boundaries.

### 9.4. Why not return stack traces and exception messages?

Anti-pattern:

```java
// DO NOT send raw details to clients.
response.getWriter().write(exception.getMessage());
```

Some exception messages can include client-controlled paths or input values. Reflecting them risks injection, information disclosure, or coupling clients to internal implementation details.

Use a fixed message in the response; keep useful diagnostic info in internal logs **after data minimization and escaping**.

## 10. Status-only handling: often simpler than JSON

For internal APIs or applications not requiring a body, a minimal `400` response has advantages:

- No complex serialization logic.
- No reflection of untrusted data.
- Easy to test and monitor.
- Lower risk of leaking sensitive information in responses.
- Keeps behavior close to Spring Security defaults.

```java
RequestRejectedHandler handler =
    new HttpStatusRequestRejectedHandler(400);
```

With `sendError`, the body may be generated by the Servlet container. If production requires a uniform body/error page, test across the container and gateway rather than assuming JUnit mock bodies match real bodies.

### 10.1. Does JSON automatically make responses safer?

Not inherently. A buggy custom JSON handler can:

- Print exception details.
- Emit wrong CORS headers and reflect `Origin`.
- Log raw URIs/queries.
- Return `200` by mistake.
- Omit `Cache-Control: no-store` on errors containing data.
- Add duplicate/conflicting CSP/HSTS with the gateway.
- Cause secondary failures when the response is already committed.

**Prefer the default** unless there is a well-justified error response contract.

## 11. Combining telemetry and status via composite handler

In production, you may need to count rejected requests to detect when a new rule causes false positives or when traffic spikes abnormally.

Conceptual metrics recording example:

```java
import org.springframework.security.web.firewall.CompositeRequestRejectedHandler;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedHandler;

RequestRejectedHandler telemetry = (request, response, exception) -> {
    // Increment counter with fixed labels:
    // event="firewall_rejected", service="http-protection"
    // NEVER attach raw URI/query/header/token as metric tags.
};

RequestRejectedHandler handler =
    new CompositeRequestRejectedHandler(
        telemetry,
        new HttpStatusRequestRejectedHandler(400));
```

### 11.1. Handler order matters

Put recording components first and the response-emitting component last. If a telemetry handler throws an exception, the status handler may never run. Therefore telemetry code must be:

- Short, fast, and reliable.
- Free of synchronous external network calls per request.
- Safe against missing request attributes.
- Using bounded labels, avoiding high cardinality.
- Never logging body/header/parameter secrets.

If the metric exporter fails, the request must still be handled under the **security response policy**. You can catch specific telemetry errors in that snippet so processing is not interrupted; never catch and swallow `RequestRejectedException` in a way that lets the request proceed into business logic.

### 11.2. Using observations when the app has Micrometer

`ObservationMarkingRequestRejectedHandler` is a built-in option. It does not replace logging/auditing and **must not be assumed to emit an HTTP error response itself**.

When composing:

```java
new CompositeRequestRejectedHandler(
    new ObservationMarkingRequestRejectedHandler(registry),
    new HttpStatusRequestRejectedHandler(400));
```

verify an `ObservationRegistry` is wired, whether an active observation exists, and that the metrics/tracing pipeline emits expected signals in integration tests.

## 12. Logging firewall-rejected requests without creating new vulnerabilities

### 12.1. Why not log the entire URI?

Request-targets, queries, and headers are **client-controlled**. Strings containing CRLF, Unicode control chars, abnormal percent-encoding, or secrets can cause:

- Log injection / forged log lines.
- Credential/session token leaks.
- Rapid log growth from scanners/bots.
- Personal data exposure in queries.
- Cardinality explosions if raw URLs become metric tags.

Anti-pattern example:

```java
// DO NOT use in a production handler.
logger.warn("Rejected " + request.getRequestURI()
    + ": " + exception.getMessage());
```

**Never log raw `Authorization`, `Cookie`, CSRF tokens, OAuth codes, or the entire parameter map** when debugging firewall rejections.

### 12.2. Minimal logging

A simple approach may log only:

```java
// Conceptual example:
logger.debug("HTTP request rejected by servlet firewall");
```

If a correlation ID is needed, read one **generated by edge/server** or generate a server-side UUID; never echo an unvalidated client-controlled value. If logging the method, constrain length and escape unusual characters.

### 12.3. Do not log every bot request at WARN severity

On public-facing apps, scanners and broken clients can generate high volumes of `RequestRejectedException`. Printing stack traces per request at WARN/ERROR can flood logs and obscure real incidents.

Practical recommendations:

- Aggregate counters with low-cardinality labels.
- Sampled request debug logs.
- Alert on meaningful anomalies/rejection ratios or sustained contextual spikes.
- Separate client-input 4xx from 5xx server failures.
- Never log sensitive payloads merely to improve traceability.
- Correlate with ingress/WAF telemetry when requests do not reach Java.

Do not enforce one arbitrary threshold across every service; baselines depend on traffic, clients, and release cycles.

### 12.4. Classification must be conservative

Some teams want labels like `reason=encoded_slash` or `reason=semicolon`. Classifying by string-matching `exception.getMessage()` is brittle across framework message changes and risks embedding raw input.

Prefer:

- A fixed label `reason=firewall_rejected` lacking a reliable structured reason API.
- Or classification in a validation layer you actually own and test separately.
- Constraining label values to a **server-side enum**.
- Never using raw URLs/headers as tags.

## 13. How do rejections interact with response security headers?

Response headers such as `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`, and `X-Content-Type-Options` are normally configured in Spring Security or the reverse proxy. Yet requests can be rejected by the firewall **before `HeaderWriterFilter` runs**.

Consequences:

- A `400` created by `HttpStatusRequestRejectedHandler` may lack chain-added security headers.
- A `400` created by NGINX/Servlet parser certainly bypasses backend header writers.
- A custom handler can set minimal headers while avoiding duplication/conflict.
- HSTS applies only over HTTPS and needs clear ownership at the TLS termination layer.
- CSP on HTML error pages must match the error body; never slap on arbitrary CSP to mask request-handling flaws.

### 13.1. Choosing an owner for error response headers

| Error-emitting layer | Who should own headers? |
| --- | --- |
| CDN/WAF/ingress `400` | Edge/ingress policy. |
| Servlet HTTP parser `400` before Spring Security | Container or external edge. |
| `RequestRejectedHandler` producing `400` | Handler or a response policy outside the security chain. |
| Controller/MVC producing `400` | Spring Security header writer and app response policy. |
| Auth/authorization producing `401`/`403` inside chain | Security chain and relevant handler. |

If a proxy adds baseline headers to all responses, **avoid adding the same headers redundantly in multiple places**; verify final responses through the public endpoint.

### 13.2. CORS on rejected requests

A cross-origin browser may display a "CORS error" instead of letting JavaScript read a `400` body if the response lacks a matching `Access-Control-Allow-Origin`.

That **does not** mean the firewall should reflect arbitrary `Origin` headers into responses. `RequestRejectedHandler` does not replace CORS policy. For malformed requests, returning a generic `400` whose error details JavaScript cannot read is often appropriate security design.

## 14. Lazy header/parameter checks and late exceptions

In many versions of `StrictHttpFirewall`, checks for certain HTTP headers and request parameters reside in `FirewalledRequest` methods.

Example:

```java
FirewalledRequest safe =
    firewall.getFirewalledRequest(request);

// Headers were not necessarily all scanned at the line above.
String value = safe.getHeader("X-Request-Id");

// This getter can throw RequestRejectedException
// if the name/value fails a rejection predicate.
```

### 14.1. What if the exception occurs when a security matcher reads a header?

`FilterChainProxy` is still within chain-selection scope; the handler can receive the rejection via the proxy's exception-handling path.

### 14.2. What if the exception occurs inside a Servlet filter?

If the filter is invoked **through `FilterChainProxy`**, exceptions bubbling back out to the proxy can be recognized and delegated to `RequestRejectedHandler`. Current source inspects the exception's cause chain for `RequestRejectedException`.

Never claim every exception in every filter is handled as a firewall rejection. `ExceptionTranslationFilter` handles only specific exception types; `FilterChainProxy` does not turn all runtime exceptions into `400`.

### 14.3. What if the exception occurs after the response is committed?

The response may already have sent partial bytes to the client. `RequestRejectedHandler` cannot guarantee switching the entire response to `400`. This is why validating before streaming is crucial on large-output endpoints.

### 14.4. What if code writes a response and then continues the chain?

Never invoke `chain.doFilter` from a rejection handler wanting a "fallback". The request was rejected for a security reason; continuing the chain can bypass the firewall decision and corrupt security context.

## 15. Unit tests: direct `StrictHttpFirewall` and `RequestRejectedException`

The first unit test verifies the **firewall** contract. It does not need MVC or a real HTTP server.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RequestRejectedExceptionUnitTest {

    private MockHttpServletRequest request(String method, String path) {
        var request = new MockHttpServletRequest(method, path);
        request.setServletPath(path);
        return request;
    }

    @Test
    void strictFirewallRejectsTraceMethod() {
        var firewall = new StrictHttpFirewall();

        assertThrows(RequestRejectedException.class, () ->
            firewall.getFirewalledRequest(
                request("TRACE", "/health")));
    }

    @Test
    void strictFirewallAcceptsNormalGetRequest() {
        var firewall = new StrictHttpFirewall();

        var safe = assertDoesNotThrow(() ->
            firewall.getFirewalledRequest(
                request("GET", "/health")));

        safe.reset();
    }
}
```

Using `TRACE` tests the **method allowlist** in a mock without sending a real HTTP TRACE request through a proxy. `StrictHttpFirewall` disallows TRACE by default; containers may block it even earlier in on-wire tests.

### 15.1. Distinguishing direct exceptions from HTTP responses

`getFirewalledRequest(...)` is a request-checking/wrapping API. It has no `HttpServletResponse` to send statuses itself. Thus:

- Direct firewall unit tests: `assertThrows(RequestRejectedException.class, ...)`.
- Handler unit tests: verify what it does to `MockHttpServletResponse`.
- FilterChainProxy/MockMvc: verify the handler is wired properly.
- HTTP integration: verify status/body/headers through parser + proxy.

Do not convert a direct firewall unit test into `andExpect(status().isBadRequest())` without an HTTP pipeline/handler.

## 16. Unit testing `HttpStatusRequestRejectedHandler` and `DefaultRequestRejectedHandler`

### 16.1. Status handler returning `400`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedException;

import static org.junit.jupiter.api.Assertions.assertEquals;

class HttpStatusRejectedHandlerTest {

    @Test
    void usesBadRequestByDefault() throws Exception {
        var handler = new HttpStatusRequestRejectedHandler();
        var request = new MockHttpServletRequest("GET", "/health");
        var response = new MockHttpServletResponse();

        handler.handle(
            request,
            response,
            new RequestRejectedException("synthetic rejection"));

        assertEquals(400, response.getStatus());
    }
}
```

This test uses a synthetic exception without constructing abnormal URIs. It proves **the handler is invoked directly with mock request/response** and sets status `400` per Javadoc. Body/error pages can differ on real Servlet containers.

### 16.2. Rethrowing handler

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.firewall.DefaultRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedException;

import static org.junit.jupiter.api.Assertions.assertThrows;

class RethrowingRejectedHandlerTest {

    @Test
    void rethrowsInsteadOfSendingStatus() {
        var handler = new DefaultRequestRejectedHandler();
        var request = new MockHttpServletRequest("GET", "/health");
        var response = new MockHttpServletResponse();
        var rejection =
            new RequestRejectedException("synthetic rejection");

        assertThrows(RequestRejectedException.class, () ->
            handler.handle(request, response, rejection));
    }
}
```

This is why you should not choose `DefaultRequestRejectedHandler` just because its name says "Default": the final response depends on whatever outer layer catches the exception.

## 17. Testing `FilterChainProxy`: firewall and handler actually working together

The following test uses `FilterChainProxy` directly to prove:

1. TRACE is rejected by `StrictHttpFirewall`.
2. `HttpStatusRequestRejectedHandler` produces status `400`.
3. The downstream Servlet chain is never invoked.

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.DefaultSecurityFilterChain;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.util.matcher.AnyRequestMatcher;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class FilterChainProxyRejectionTest {

    @Test
    void rejectedTraceDoesNotReachServletChain() throws Exception {
        // An empty security chain used solely to isolate
        // FilterChainProxy/firewall behavior in this test.
        var securityChain =
            new DefaultSecurityFilterChain(AnyRequestMatcher.INSTANCE);

        var proxy = new FilterChainProxy(securityChain);
        proxy.setRequestRejectedHandler(
            new HttpStatusRequestRejectedHandler(400));

        var request =
            new MockHttpServletRequest("TRACE", "/health");
        request.setServletPath("/health");

        var response = new MockHttpServletResponse();
        var downstreamReached = new AtomicBoolean(false);

        proxy.doFilter(request, response, (req, res) ->
            downstreamReached.set(true));

        assertEquals(400, response.getStatus());
        assertFalse(downstreamReached.get());
    }
}
```

**Limitation:** this is a unit-style test using `MockHttpServletRequest`, not running MVC controllers, CORS, CSRF, or an HTTP parser. `DefaultSecurityFilterChain`'s constructor takes a matcher and filter varargs; the filter list is empty here **deliberately to isolate the rejection path**. Never use an empty security chain as production configuration.

### 17.1. Testing that valid requests still proceed

In the same test class, you can verify `GET /health`:

```java
@Test
void normalGetCanReachServletChain() throws Exception {
    var proxy = new FilterChainProxy(
        new DefaultSecurityFilterChain(AnyRequestMatcher.INSTANCE));

    var request = new MockHttpServletRequest("GET", "/health");
    request.setServletPath("/health");

    var response = new MockHttpServletResponse();
    var downstreamReached = new AtomicBoolean(false);

    proxy.doFilter(request, response, (req, res) ->
        downstreamReached.set(true));

    assertEquals(200, response.getStatus());
    assertTrue(downstreamReached.get());
}
```

Add the `assertTrue` import when placing inside the class. Positive tests catch custom handlers/filters accidentally blocking all requests.

## 18. MockMvc: verifying responses in a Spring Boot Servlet app

A demo app with a controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class HealthController {

    @GetMapping("/health")
    String health() {
        return "ok";
    }
}
```

And a security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class RejectionDemoSecurityConfig {

    @Bean
    SecurityFilterChain securityChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated());

        return http.build();
    }
}
```

### 18.1. Testing HTTP 400 from `RequestRejectedHandler`

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class RequestRejectedMockMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void traceRejectedByDefaultFirewall() throws Exception {
        mvc.perform(request(HttpMethod.TRACE, "/health"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void normalGetStillWorks() throws Exception {
        mvc.perform(get("/health"))
            .andExpect(status().isOk())
            .andExpect(content().string("ok"));
    }
}
```

The test assumes `FilterChainProxy` uses the **default `StrictHttpFirewall` and `400` handler**, or an equivalent configuration. If your project configures a custom handler returning another status or catching/rethrowing at another layer, assertions must match your actual contract.

With Spring Boot 4.x or newer test versions, `@AutoConfigureMockMvc`'s package location may differ. Check current dependencies rather than copying Boot 3.x imports assuming all versions are identical.

### 18.2. Testing custom handler JSON error responses

If `SafeJsonRequestRejectedHandler` from section 9 is configured, you can verify:

```java
mvc.perform(request(HttpMethod.TRACE, "/health"))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
        "application/problem+json"))
    .andExpect(jsonPath("$.status").value(400))
    .andExpect(jsonPath("$.title").value("Bad Request"));
```

This snippet is **added to a test class with `MockMvc mvc`**, requiring static imports for `jsonPath` and `content`, and passes only if the custom handler is wired properly. Never enable both a status-only handler and a JSON handler competing in the same context.

### 18.3. Do not confuse auth tests with firewall rejections

`GET /admin` from an anonymous user may return `401`/login redirect per the authentication mechanism. That is a valid HTTP request that is simply **unauthenticated**.

Do not try to catch every `401` or `403` with `RequestRejectedHandler`, and do not use this handler to "bypass" CSRF failures. Write separate tests for authentication entry points, access denied, and CSRF.

## 19. Testing through a Servlet container and reverse proxy

An HTTP request can be rejected at multiple layers:

```text
Browser / curl
   |
   v
CDN / WAF / Reverse proxy
   |
   v
Tomcat / Jetty / Undertow parser
   |
   v
FilterChainProxy -> StrictHttpFirewall -> RequestRejectedHandler
   |
   v
SecurityFilterChain -> DispatcherServlet -> Controller
```

### 19.1. Valid baseline request

```bash
# Use only staging or systems you are authorized to test.
curl -sS -D - -o /dev/null \
  'https://staging.example.test/health'
```

Verify service health, response headers, and proper routing **before** testing abnormal requests.

### 19.2. A semicolon request on staging

```bash
curl -sS -D - -o /dev/null \
  'https://staging.example.test/health;debug=1'
```

In common strict configurations, requests with semicolons in the path may be rejected. However, a `400` response may come from ingress/HTTP parser or Spring Security; inspect logs/correlation IDs to confirm.

### 19.3. HTTP TRACE testing should stay within authorized scope

To verify the method allowlist, a **single** TRACE request on staging you are authorized to test can use:

```bash
curl --http1.1 -sS -D - -o /dev/null \
  -X TRACE 'https://staging.example.test/health'
```

Do not send large batches of malformed requests or payloads to production or unauthorized third-party systems. Many HTTP servers already block TRACE before the app; do not treat it as a broken test if the backend never sees the request.

### 19.4. Comparing gateway and backend

If internal backend access is permitted, compare status and logs between the public URL and direct backend **after aligning host/context path/forwarded scheme to be equivalent**.

For example, if public returns `400` while backend has no request log, inspect ingress/parser first. If backend has `RequestRejectedException`, check firewall rules and configured handler. If clients see a different JSON body on public, the CDN/gateway may have altered the response or cached an error.

### 19.5. Using `--path-as-is` when observing dot segments

Some clients normalize dot segments before sending. On authorized staging, `curl --path-as-is` tests a request-target closer to what was typed; it does not guarantee the gateway/container preserves it.

```bash
curl --path-as-is -sS -D - -o /dev/null \
  'https://staging.example.test/public/../admin'
```

If the HTTP parser or ingress normalizes/rejects it, `RequestRejectedHandler` may never run. **Never conclude from a CLI command that Java definitely saw the verbatim string**.

## 20. Diagnosing `400`, `401`, `403`, `404`, `405`, and `500`

| Symptom | Causes to distinguish | Inspection step |
| --- | --- | --- |
| `400`, log records `RequestRejectedException` | `HttpFirewall`/`FirewalledRequest` | Inspect rules, handler, and sanitized path/method. |
| `400`, no backend logs | Edge/HTTP parser | Inspect ingress, request line, and connector. |
| `400`, MVC validation exception | Invalid data binding/parameters | Inspect controller/DTO/Bean Validation. |
| `401`, `WWW-Authenticate` or login redirect | Authentication | Check auth entry point; do not edit firewall. |
| `403`, authenticated yet lacking role | Authorization | Check `AccessDeniedHandler` and resource-level permissions. |
| `403` on cookie-session POST | Missing/invalid CSRF token | Check `CsrfFilter`/token repository. |
| `403` on CORS preflight | CORS policy or auth ordering | Check OPTIONS/Origin/method/headers. |
| `404` | No handler or wrong proxy rewrite | Check routing before blaming firewall. |
| `405` | Handler does not support HTTP method | Check MVC method mapping/`Allow` header. |
| `500` after setting rethrow handler | Exception propagated to outer error handling | Check `DefaultRequestRejectedHandler` and container error pipeline. |
| `502`/`503` | Gateway/upstream | Check whether backend received the request. |
| `400` lacking CSP/HSTS | Response emitted before header writers | Check edge/container/error handler ownership. |
| JSON error leaks raw URI/token | Faulty custom handler/logging | Return fixed body; scrub sensitive data. |
| Error differs between MockMvc and real HTTP | Mocks skip HTTP parser/proxy | Test with a real container on staging. |
| Response already committed, handler cannot change status | Late rejection | Review streaming/validation ordering. |

### 20.1. Seven-step verification process

1. Confirm HTTP request-target, method, headers, and an **authorized test environment**.
2. Determine whether the gateway forwarded the request and the Servlet container parsed it into an `HttpServletRequest`.
3. Identify which `StrictHttpFirewall`/handler the runtime `FilterChainProxy` uses.
4. Distinguish whether the exception occurred **before chain selection** or inside a downstream getter/filter.
5. Determine whether the request passed authentication/CSRF/authorization/MVC.
6. Identify which layer generated the status, body, response headers, and logs.
7. Apply the narrowest fix: fix client/proxy URLs, update reviewed policies, or fix the error handler — **never relax the firewall just to make HTTP 400 disappear**.

## 21. Operational scenarios to consider

### 21.1. Scanners generating many rejections

Web-facing services often get probed by bots trying `TRACE`, encoded slashes, semicolons, and non-standard URLs. That is why metrics are valuable, yet you should not turn every rejected request into an ERROR stack trace.

Alert on meaningful anomalies and coordinate with WAF/rate limits. A steady baseline of rejections can signal the **firewall is working properly**, not a service outage.

### 21.2. False positives after upgrading Spring Security

An old client sends URLs with path parameters or HTTP methods outside the allowlist, and the new deployment returns `400`. Proper process:

- Confirm old behavior and client contract.
- Find a safe alternative URL if possible.
- Evaluate individual `StrictHttpFirewall#setAllow...` options against the threat model.
- Do not enable encoded slash/backslash/semicolon/unsafe methods in bulk.
- Add regression tests for both public routes and sensitive routes.
- Change the response handler only if **the goal is response format**, not changing accept/reject decisions.

### 21.3. Multiple `SecurityFilterChain`s

The firewall runs at `FilterChainProxy` **before chain selection**. If `/api/**` and `/admin/**` routes have separate security chains, a request rejected by the strict firewall must never be "rerouted to a less restrictive chain".

A `RequestRejectedHandler` is also not a chain matcher. It must never route a rejected request to a controller based on a raw URI that security matching already deemed suspicious.

### 21.4. Security-ignored paths

Paths configured as ignored via `WebSecurity.ignoring()` may skip security filters like authorization/header writers. Depending on how `FilterChainProxy` builds chains, the firewall may still inspect requests traversing the proxy. However, **if a path bypasses `DelegatingFilterProxy`/`FilterChainProxy` completely** due to filter registration or infrastructure, Spring Security's firewall does not protect it.

When designing static assets/health endpoints, understand filter mappings thoroughly rather than assuming "ignored" means every firewall layer disappears.

### 21.5. ERROR dispatch and request recursion

`response.sendError(400)` can trigger a Servlet ERROR dispatch or `/error` depending on container/framework. Error dispatches may pass through certain filters again according to configured dispatcher types.

Never build a custom error controller that re-reads raw malformed paths and accidentally triggers a recursive exception loop. Check:

- Servlet filter dispatcher types.
- Spring Boot error pages/`BasicErrorController` if present.
- `OncePerRequestFilter` behavior on ERROR dispatches.
- Response commit state and forwarded/error attributes.
- Baseline response headers on layers capable of generating errors.

## 22. Reactive/WebFlux: corresponding exception and handler, different APIs

The **SPRING_SECURITY_HTTP_PROTECTION** module includes both Servlet and Reactive. This lesson focuses on Servlet, yet WebFlux has its own firewall/rejection mechanisms.

| Concept | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange`/`ServerHttpRequest` |
| Security dispatcher | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Rejection exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Rejection handler | `RequestRejectedHandler` | `ServerExchangeRejectedHandler` |
| HTTP status handler | `HttpStatusRequestRejectedHandler` | `HttpStatusExchangeRejectedHandler` |
| Handler integration | `WebSecurity.requestRejectedHandler(...)` | `WebFilterChainProxy.setExchangeRejectedHandler(...)` per API/version |
| Tests | MockMvc, `MockHttpServletRequest` | WebTestClient, Reactor Netty/Reactive server |

### 22.1. Do not copy Servlet handlers to WebFlux

A Servlet handler has the signature:

```java
void handle(
    HttpServletRequest request,
    HttpServletResponse response,
    RequestRejectedException exception);
```

WebFlux does not process requests with Servlet `HttpServletRequest`; its handler receives a `ServerWebExchange` and the corresponding exception, returning a reactive publisher per API.

Never register a Servlet `@Bean RequestRejectedHandler` in a Reactive app expecting it to catch `ServerExchangeRejectedException`. Use the exact API and integration supported by your Spring Security Reactive version.

### 22.2. Reactive also has a parser before Spring Security

Reactor Netty or the Reactive HTTP server can reject malformed requests before `WebFilterChainProxy`. Mock `WebTestClient` does not simulate all HTTP framing/parser rules. Therefore, keep firewall tests, reactive chain tests, and real HTTP connection tests distinct.

## 23. Practice scenarios with guided answers

### Scenario A — TRACE rejected yet controller has no log

A client sends `TRACE /health`; Spring Security rejects it and `HealthController` is never invoked.

**Guidance:** `StrictHttpFirewall` blocks methods outside the default allowlist before controllers; `RequestRejectedHandler` may return `400`. Do not add a TRACE controller to fix it.

### Scenario B — A `400` with no `RequestRejectedException`

The public gateway returns `400`, and backend application logs show no corresponding request.

**Guidance:** inspect proxy/Servlet HTTP parser. The request may never have reached `FilterChainProxy`.

### Scenario C — `@RestControllerAdvice` misses firewall rejections

A developer writes `@ExceptionHandler(RequestRejectedException.class)` yet the handler never runs.

**Guidance:** the request was rejected before MVC. Configure `WebSecurity.requestRejectedHandler(...)` or the error pipeline at the proper layer.

### Scenario D — `DefaultRequestRejectedHandler` produces `500`

After replacing the status handler with the default rethrowing handler, public responses return `500`.

**Guidance:** `DefaultRequestRejectedHandler` rethrows exceptions, unlike current `FilterChainProxy`'s default `HttpStatusRequestRejectedHandler(400)`. Check error dispatch and config.

### Scenario E — JSON body leaks raw URL

A custom rejection handler writes `exception.getMessage()` into JSON.

**Guidance:** return a fixed error message without reflecting raw URLs/headers/parameters. Sanitize logs as well.

### Scenario F — OPTIONS preflight gets `400`

A browser sends a preflight to the API and is blocked by the firewall due to an invalid URL/path.

**Guidance:** distinguish the OPTIONS method allowlist from URI rules and CORS policy. Never open CORS wildcards to bypass the firewall; fix the request or rule after a security review.

### Scenario G — POST returns `403`, not firewall

A user logged in via cookie session sends a POST without a CSRF token.

**Guidance:** `CsrfFilter`, not `RequestRejectedHandler`. Check the token and session.

### Scenario H — `401` and login redirect

A valid GET request to a protected route redirects to login.

**Guidance:** handled by `AuthenticationEntryPoint`/`ExceptionTranslationFilter`; do not replace with a rejection handler.

### Scenario I — Response already committed

The app begins streaming a file, then a late getter discovers a parameter rejected by a custom firewall predicate.

**Guidance:** the handler cannot guarantee switching the response to `400`; validate early and check `response.isCommitted()`. Never claim a status was sent if already committed.

### Scenario J — Metric cardinality explodes

A custom handler attaches the raw URI path as a `path` label for every rejection.

**Guidance:** clients can generate infinitely many distinct URIs. Use fixed low-cardinality labels and sampled logs.

### Scenario K — CSP/HSTS missing on `400`

`GET /health;v=1` receives 400 without headers added by Spring Security.

**Guidance:** the error likely happened before `HeaderWriterFilter` or at the edge. Assign response header ownership per layer.

### Scenario L — MockMvc normal GET passes, TRACE gets `400`

The test reports `400` for `TRACE`, while browsers still load `/health`.

**Guidance:** that is proper behavior. The firewall blocks invalid requests without impacting valid ones.

### Scenario M — New handler returns `200` to avoid reporting errors

A developer wants a "friendly" response and returns `200` on every rejection.

**Guidance:** do not do this. Clients must see rejected requests via an error status; `400` with a safe generic body is appropriate.

### Scenario N — Custom handler is never invoked

The project only declares `@Bean RequestRejectedHandler`, without wiring it into `WebSecurity`.

**Guidance:** declare `WebSecurityCustomizer`, call `web.requestRejectedHandler(...)`, and test `FilterChainProxy` at runtime.

### Scenario O — Servlet code copied to WebFlux

A team registers a Servlet `RequestRejectedHandler` for a Reactive service.

**Guidance:** use `ServerExchangeRejectedHandler`/`ServerExchangeRejectedException` per Reactive API. Test with WebTestClient and a real HTTP server.

## 24. Production checklist

1. **Distinguish firewall-rejected requests from auth/authorization/CSRF/MVC errors**.
2. **Understand `RequestRejectedException` is a RuntimeException**, not `AccessDeniedException`.
3. **Understand `RequestRejectedHandler` is used by `FilterChainProxy`** for matching rejections.
4. **Know current `FilterChainProxy`'s default handler emits HTTP `400`** via `HttpStatusRequestRejectedHandler`.
5. **Do not misunderstand `DefaultRequestRejectedHandler`** — this class rethrows exceptions.
6. **Do not use `@ControllerAdvice` as the sole solution** for pre-MVC rejections.
7. **Do not edit `AuthenticationEntryPoint`/`AccessDeniedHandler` to fix firewall rejections**.
8. **Keep `StrictHttpFirewall` strict** unless backed by a security review and regression tests.
9. **Customize handlers via `WebSecurityCustomizer`/corresponding API**, avoiding constructing new proxies.
10. **Do not assume `@Bean RequestRejectedHandler` auto-wires at runtime**.
11. **Never let requests continue down the chain after rejection**.
12. **Return errors with an appropriate status**; avoid `200` or unconditional login redirects.
13. **Never reflect raw request URIs/queries/headers/exception messages** in responses.
14. **Set cache policies on error bodies** when needed; never leak sensitive data.
15. **Never log raw credentials/Cookies/CSRF tokens** in exception logging.
16. **Use bounded metric labels and sampling**, never attaching raw URIs to tags.
17. **Check `response.isCommitted()`** before a custom handler writes status/body.
18. **Test the firewall directly and the handler directly in isolation**.
19. **Test `FilterChainProxy`/MockMvc** to prove the handler is actually connected.
20. **Test the HTTP parser/proxy on authorized staging**, not just mock requests.
21. **Distinguish `400` from edge/container vs. `400` from Spring Security**.
22. **Verify ERROR dispatch and baseline response security headers** per error-emitting layer.
23. **Keep CORS, CSRF, CSP, HSTS, sessions, and authorization** in their proper roles.
24. **Never treat exception messages as a stable classification API** for telemetry.
25. **Use stack-appropriate Servlet/Reactive APIs**; never copy handlers across stacks.
26. **Record Spring Security version, Servlet container, proxy, and filter registrations** for regressions.
27. **Maintain an owner, runbook, alert thresholds, and rollback plan** when changing rejection handlers.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security API — RequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedHandler.html)
- [Spring Security API — HttpStatusRequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpStatusRequestRejectedHandler.html)
- [Spring Security API — DefaultRequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/DefaultRequestRejectedHandler.html)
- [Spring Security API — CompositeRequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/CompositeRequestRejectedHandler.html)
- [Spring Security API — ObservationMarkingRequestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/ObservationMarkingRequestRejectedHandler.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security API — WebSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/builders/WebSecurity.html)
- [Spring Security Source — FilterChainProxy.java](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/FilterChainProxy.java)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security API — WebFilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html)
- [Spring Security API — ServerExchangeRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedHandler.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
