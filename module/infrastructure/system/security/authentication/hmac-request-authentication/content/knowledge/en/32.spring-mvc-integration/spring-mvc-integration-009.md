# Interceptors and Filters in Spring MVC: Placing HMAC Authentication at the Right Layer

## 1. The Problem: Two Request Interception Points with Different Lifecycles

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, clients sign HTTP requests using **HMAC with a shared secret** under a **canonical request** contract: method, URI, headers, and/or body covered by the signature must be represented identically on client and server. The server verifies the signature, checks timestamp/nonce to prevent replay, manages key rotation, handles proxy/gateway discrepancies, and separates authentication from authorization.

When integrating with Spring MVC, developers often encounter two seemingly similar mechanisms:

- **Servlet filters**, implementing `jakarta.servlet.Filter` or `OncePerRequestFilter`, which execute in the servlet filter chain before the request reaches `DispatcherServlet`.
- **Spring MVC `HandlerInterceptor`**, which runs **inside** Spring MVC's dispatch process around controller/handler invocation.

Both can read `HttpServletRequest`, halt processing, and return an HTTP response, yet they **are not interchangeable across all security policies**. For APIs requiring mandatory HMAC authentication before Spring Security evaluates permissions, the right place is an **authentication filter inside Spring Security's `SecurityFilterChain`**. `HandlerInterceptor` is better suited for handler-aware tasks such as recording metadata, timing execution, or supplementary post-authentication auditing.

After this lesson, learners will be able to:

1. Diagram the exact positions of servlet filters, Spring Security filters, and MVC interceptors in the request lifecycle.
2. Distinguish `Filter#doFilter` and `OncePerRequestFilter#doFilterInternal` from `HandlerInterceptor#preHandle`, `postHandle`, and `afterCompletion`.
3. Place HMAC verification early enough so Spring Security can use `Authentication` and `GrantedAuthority`.
4. Identify requests that never reach an interceptor, including requests rejected by filters, lacking MVC handlers, or handled by other servlets.
5. Avoid exhausting the request body, double-registering filters, inconsistent matchers, and losing context during async/error dispatches.
6. Design tests covering valid/invalid signatures, replay, authorization, proxy rewrites, and callback lifecycles.

> Examples use the **Servlet stack**, Jakarta Servlet, Spring MVC, Spring Security 6.x, and Spring Boot 3.x. In Spring WebFlux, the corresponding extension points are `WebFilter` and reactive mechanisms rather than Servlet `HttpServletRequest` or `HandlerInterceptor`.

## 2. Actual Processing Order of an HTTP Request

Suppose endpoint `POST /internal/invoices` requires an HMAC signature and authority `INVOICE_CREATE`. The basic path is:

```mermaid
flowchart TD
    A["Client sends HTTP request + HMAC headers"] --> B["Gateway / reverse proxy if present"]
    B --> C["Servlet container"]
    C --> D["Servlet filter chain"]
    D --> E["Spring Security FilterChainProxy"]
    E --> F["Select matching SecurityFilterChain"]
    F --> G["Custom HMAC authentication filter"]
    G --> H{"HMAC, key, timestamp, and nonce valid?"}
    H -- "No" --> I["401; terminate before Spring MVC"]
    H -- "Yes" --> J["Store Authentication in SecurityContext"]
    J --> K["AuthorizationFilter"]
    K --> L{"Client has INVOICE_CREATE?"}
    L -- "No" --> M["403; terminate before Spring MVC"]
    L -- "Yes" --> N["DispatcherServlet"]
    N --> O["HandlerMapping resolves handler"]
    O --> P["HandlerInterceptor.preHandle"]
    P --> Q["Controller / HandlerAdapter"]
    Q --> R["HandlerInterceptor.postHandle when applicable"]
    R --> S["HandlerInterceptor.afterCompletion on synchronous completion"]
    S --> T["Return through filter chain and finish request"]
```

This is the **successful synchronous request** flow. With exceptions, response streaming, async requests, or error redispatches, some callbacks may behave differently from the diagram; section 8 covers those differences.

Crucially, `AuthorizationFilter` may evaluate permissions **before** Spring MVC selects a handler and calls `preHandle(...)`. Waiting until an MVC interceptor to populate `Authentication` from HMAC means the upstream authorization check may already have rejected the request for lacking permissions. Therefore, do not use an interceptor as the primary HMAC mechanism when protecting endpoints with Spring Security.

### 2.1. Selecting a `SecurityFilterChain` is not selecting an MVC handler

`FilterChainProxy` selects **the first `SecurityFilterChain`** whose `RequestMatcher` matches. That chain's filters execute for matching requests regardless of whether MVC later resolves a controller.

`DispatcherServlet` runs afterward and uses `HandlerMapping` to locate an MVC handler. `HandlerInterceptor` is registered with MVC and executes only when the dispatch routes through the handler execution chain containing that interceptor.

With additional servlets, requests blocked by earlier filters, requests not reaching MVC, or missing handlers, never assume an MVC interceptor will inspect and verify the request.

## 3. Comparing Filters and Interceptors

| Criterion | Servlet filter / Spring Security filter | Spring MVC `HandlerInterceptor` |
| --- | --- | --- |
| Operating layer | Servlet container / Spring Security | Inside Spring MVC `DispatcherServlet` |
| Timing | Before handler mapping and controller | After MVC identifies handler, around handler execution |
| Primary inputs | `ServletRequest`, `ServletResponse`, `FilterChain` | `HttpServletRequest`, `HttpServletResponse`, `handler` |
| Allowing request to proceed | `chain.doFilter(request, response)` | `preHandle(...)` returns `true` |
| Blocking request | Omit `chain.doFilter(...)`, write response | `preHandle(...)` returns `false`, handle response manually |
| Can pass a request wrapper down to MVC? | Yes: call `chain.doFilter(wrapper, response)` | Cannot retroactively replace `HttpServletRequest` for the entire filter chain already traversed |
| Knows controller/`HandlerMethod` ahead of time? | Typically no | Can inspect `handler`, if it is an MVC handler |
| Protection scope | Controlled by servlet filter registration and `SecurityFilterChain` | Only requests passing through the matching MVC handler chain |
| Suitable for HMAC auth before authorization? | **Yes**, when wired properly in `SecurityFilterChain` | **Unsuitable as the primary authentication boundary** |
| Suitable for per-handler timing/auditing? | Yes, measures the entire HTTP lifecycle | **Yes**, also knows handler and mapping details |
| Async/error dispatches | Depends on dispatcher types, filter registration, and `OncePerRequestFilter` | Depends on `DispatcherServlet` lifecycle and async callbacks |

From this comparison, choose by goal:

- Need **mandatory signature authentication on endpoints** before authorization: Spring Security authentication filter.
- Need to **read and replay the raw body** for `@RequestBody`: servlet filter with an appropriate request wrapper.
- Need to **measure controller duration**, attach request IDs, or audit handler names: MVC interceptor or appropriate observability mechanism.
- Need to enforce **authorities and resource permissions**: Spring Security authorization and service/domain-level authorization; never treat a valid HMAC signature as sufficient permission.

## 4. Filter and Interceptor Callbacks

### 4.1. Filter: wraps the entire downstream pipeline

A simple servlet filter:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public final class TimingServletFilter implements Filter {
    @Override
    public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain
    ) throws IOException, ServletException {
        long start = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - start;
            // Record metric per the application's observability policy.
        }
    }
}
```

Everything **before** `chain.doFilter(...)` runs ahead of downstream components; the `finally` block runs after downstream returns or throws an exception. A filter can swap the request/response using wrappers. However, if a filter drains the body before forwarding, Spring MVC may have no data left to bind `@RequestBody`.

In Spring Security, HMAC filters commonly extend `OncePerRequestFilter` to receive `HttpServletRequest` and `HttpServletResponse` directly in `doFilterInternal(...)`. The name "OncePerRequest" does not guarantee single authentication under async/error redispatches or duplicate registration; understand dispatch and registration semantics.

### 4.2. Interceptor: before and after the MVC handler

`HandlerInterceptor` declares three main callbacks:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.ModelAndView;

public final class ExampleMvcInterceptor implements HandlerInterceptor {
    @Override
    public boolean preHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler
    ) throws Exception {
        return true;
    }

    @Override
    public void postHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        ModelAndView modelAndView
    ) throws Exception {
        // Runs when the handler completes normally.
    }

    @Override
    public void afterCompletion(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        Exception exception
    ) throws Exception {
        // Clean up metadata / record completion status after processing.
    }
}
```

- `preHandle(...)` runs before the handler. Returning `false` indicates the interceptor handled the request and **will not invoke the handler**. If returning a response, explicitly set status/body before returning `false`.
- `postHandle(...)` runs after normal handler completion and before rendering completes in the MVC flow. With `@ResponseBody`, the response may already have been written by `HttpMessageConverter`, so `postHandle` is not a reliable point to modify JSON.
- `afterCompletion(...)` supports cleanup/observability for synchronous processing when that interceptor's `preHandle` succeeded. It is not guaranteed to run on every failure or when an interceptor returns `false`.

When multiple interceptors are configured, `preHandle` runs in registration order, while post-processing callbacks typically run in reverse order. Exception and async flows introduce nuances that must be tested.

## 5. Why Should HMAC Authenticate Inside a Spring Security Filter?

### 5.1. Signatures must be verified before granting permissions

When a request arrives at `POST /internal/invoices`, the server must:

1. Read the fields specified by the HMAC protocol, such as `X-Key-Id`, `X-Request-Timestamp`, `X-Request-Nonce`, and `X-Signature`.
2. Look up the key by `keyId`, checking key validity, revocation status, and acceptance policies for old/new keys during rotation.
3. Build **canonical bytes** per the signing contract, covering method, URI/query, signed headers, and body digest if applicable.
4. Compute HMAC and compare signatures safely to minimize timing leaks; reject canonicalization differences, bad signatures, or invalid formats.
5. Verify the timestamp is within the allowed window and the nonce is unused; check-and-record nonce must be **atomic on a shared store** when running multiple instances.
6. Construct `Authentication` from **server-side** client/key records and store it in `SecurityContext` for `AuthorizationFilter` to evaluate.

Authentication and authorization are distinct concerns. A client with a valid secret might hold only `INVOICE_READ`, and must still be blocked from creating invoices without `INVOICE_CREATE`. When resources belong to specific tenants, the service layer also verifies the client is permitted to act on that tenant.

### 5.2. Problems when authenticating inside `HandlerInterceptor`

Suppose the configuration has:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/internal/invoices")
        .hasAuthority("INVOICE_CREATE")
);
```

`AuthorizationFilter` needs `Authentication` **before** `DispatcherServlet` runs. If an interceptor attempts to call `SecurityContextHolder.getContext().setAuthentication(...)` inside `preHandle`, that code may never run because authorization already denied the request. Switching the route to `permitAll()` to "reach the interceptor first" leaves the security boundary fragile whenever new routes or servlet handlers are introduced.

Moreover, an MVC interceptor never sees requests blocked earlier by security filters, firewalls, or other servlet filters; you cannot protect the entire HTTP surface solely via MVC `/internal/**` patterns. Therefore, with Spring Security, use **`SecurityFilterChain` for authentication and authorization**, and MVC interceptors for handler-aware tasks.

## 6. Example `SecurityFilterChain` Using a Custom HMAC Filter

The sample app has `POST /internal/invoices`, requiring `INVOICE_CREATE`. The signing protocol may include method, path/query, signed headers, and raw body digest. To keep the focus on integration, we define the verifier as an interface:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public interface HmacRequestAuthenticator {
    Authentication authenticate(
        HttpServletRequest request,
        byte[] rawBody
    ) throws AuthenticationException;
}
```

**Critical contract:** `authenticate(...)` returns an authenticated `Authentication` only after **all** checks—key, signature, canonical request, timestamp, and nonce—succeed. On rejection, it throws `AuthenticationException`; the authenticated identity's authorities must come from trusted server-side registry/policy records. Never treat `X-Client-Id` or `X-Role` as proof of permission simply because they appear in the request.

### 6.1. Reading the body before MVC: re-supplying the exact bytes

The filter may need to hash the raw body to compute the signature. Yet `request.getInputStream()` is normally single-read. If the verifier exhausts the stream, controllers using `@RequestBody` may receive an empty body. `ContentCachingRequestWrapper` caches bytes **as they are read**, but it **does not automatically turn an exhausted stream into a fresh stream for the controller**.

For small JSON endpoints, a bounded wrapper can be used:

```java
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public final class BufferedJsonRequest extends HttpServletRequestWrapper {
    private final byte[] body;

    public BufferedJsonRequest(HttpServletRequest source, byte[] body) {
        super(source);
        this.body = body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream input = new ByteArrayInputStream(body);

        return new ServletInputStream() {
            @Override
            public int read() {
                return input.read();
            }

            @Override
            public int read(byte[] bytes, int off, int len) {
                return input.read(bytes, off, len);
            }

            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener readListener) {
                throw new UnsupportedOperationException(
                    "Demo wrapper is for synchronous requests only"
                );
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String name = getCharacterEncoding();
        Charset charset = name == null
            ? StandardCharsets.UTF_8 : Charset.forName(name);
        return new BufferedReader(
            new InputStreamReader(getInputStream(), charset)
        );
    }

    @Override
    public int getContentLength() {
        return body.length;
    }

    @Override
    public long getContentLengthLong() {
        return body.length;
    }
}
```

This wrapper creates a new input stream from the byte array on each read, working for synchronous JSON examples. **Do not use this prototype as-is** for `multipart/form-data`, form-urlencoded requests needing `getParameter*()`, streaming requests, or nonblocking/async Servlets. For those protocols, design and test byte preservation, size bounds, re-reading, and Servlet API compliance separately. Unbounded `readAllBytes()` is also unsuitable for client-controlled payloads.

### 6.2. Authentication filter: verify, set `SecurityContext`, proceed

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacJsonAuthenticationFilter
    extends OncePerRequestFilter {

    private static final int MAX_BODY_BYTES = 1024 * 1024; // 1 MiB
    private final HmacRequestAuthenticator authenticator;

    public HmacJsonAuthenticationFilter(
        HmacRequestAuthenticator authenticator
    ) {
        this.authenticator = authenticator;
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws IOException, ServletException {
        byte[] rawBody =
            request.getInputStream().readNBytes(MAX_BODY_BYTES + 1);

        if (rawBody.length > MAX_BODY_BYTES) {
            response.sendError(
                HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE
            );
            return;
        }

        var replayable = new BufferedJsonRequest(request, rawBody);
        Authentication authentication;

        try {
            authentication =
                authenticator.authenticate(replayable, rawBody);
            if (authentication == null ||
                !authentication.isAuthenticated()) {
                throw new BadCredentialsException(
                    "HMAC authentication required"
                );
            }
        } catch (AuthenticationException failure) {
            SecurityContextHolder.clearContext();
            response.sendError(
                HttpServletResponse.SC_UNAUTHORIZED,
                "Invalid HMAC request"
            );
            return;
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(replayable, response);
        } finally {
            // Stateless machine-to-machine HMAC: clear context per request.
            SecurityContextHolder.clearContext();
        }
    }
}
```

The filter calls `chain.doFilter(...)` **only after authentication succeeds**, passing down the wrapper containing the full body to Spring MVC. A fresh `SecurityContext` is populated before authorization so controllers/services can read the verified principal. Once downstream finishes or throws, `finally` clears the context from the thread holder. Spring Security also cleans up at the filter chain boundary; here the explicit cleanup fits a dedicated stateless HMAC chain example.

This code illustrates **the integration point**, not the HMAC cryptographic implementation. If the verifier fails to check the signature over exact canonical bytes, timestamp, nonce, or key status, the filter remains insecure. Large/streaming payloads require a different body-handling approach. Configure header, read-timeout, and body limits at the gateway/container to match application limits.

### 6.3. Registering the filter properly in Spring Security, avoiding double execution

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

@Configuration
class InternalInvoiceSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain hmacInvoiceChain(
        HttpSecurity http,
        HandlerMappingIntrospector introspector,
        HmacRequestAuthenticator authenticator
    ) throws Exception {
        var matcher = new MvcRequestMatcher.Builder(introspector)
            .pattern(HttpMethod.POST, "/internal/invoices");

        http
            .securityMatcher(matcher)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasAuthority("INVOICE_CREATE"))
            .addFilterBefore(
                new HmacJsonAuthenticationFilter(authenticator),
                UsernamePasswordAuthenticationFilter.class
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
        throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

In this example:

- `@Order(1)` selects the chain matching **both POST and the exact path**. A request missing `X-Signature` still enters this chain and is rejected by the filter. Never select an HMAC chain solely based on whether a signature header is present.
- `@Order(2)` acts as a fallback for requests not matching the first chain. No route is accidentally exposed merely because the HMAC matcher did not match.
- `hasAuthority("INVOICE_CREATE")` checks **permissions** after the filter verifies **identity**. A client with a valid HMAC lacking the authority is denied by access control (typically 403).
- `SessionCreationPolicy.STATELESS` prevents caching HMAC authentication results in an HTTP session across subsequent requests. Every request must carry a valid signature/timestamp/nonce.
- Disable CSRF only on a chain dedicated to stateless machine-to-machine APIs; cookie/session-based endpoints require tailored CSRF protection.

The example instantiates `new HmacJsonAuthenticationFilter(...)` inside chain configuration rather than declaring the filter as a servlet `@Component`. In Spring Boot, if a filter is a Spring bean, the container may auto-register it outside `SecurityFilterChain` **while** it is also added via `addFilterBefore(...)`, causing duplicate execution or execution on unintended routes. When a dedicated filter bean is needed, disable servlet auto-registration using `FilterRegistrationBean`/`setEnabled(false)` and register it once in `SecurityFilterChain`.

Matchers based on Spring MVC depend on servlet mappings. When an app uses a non-default servlet path, align matchers with that mapping and test thoroughly. Newer/other Spring Security versions may offer matchers like `PathPatternRequestMatcher` with their own rules; never mix arbitrarily.

## 7. Using an MVC Interceptor for Per-Handler Auditing

Once `SecurityFilterChain` has verified the HMAC and enforced permissions, an interceptor can enrich records with information about the invoked controller. Example measuring handler elapsed time without touching signatures:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;

public final class InvoiceAuditInterceptor implements HandlerInterceptor {
    private static final String START_NANOS =
        InvoiceAuditInterceptor.class.getName() + ".startNanos";

    @Override
    public boolean preHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler
    ) {
        request.setAttribute(START_NANOS, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        Exception exception
    ) {
        Long start = (Long) request.getAttribute(START_NANOS);
        if (start == null) {
            return;
        }

        long elapsedNanos = System.nanoTime() - start;
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        String clientId = authentication != null
            ? authentication.getName() : "unknown";
        String handlerName = handler instanceof HandlerMethod hm
            ? hm.getMethod().getName() : "other";

        // Emit metric/audit with clientId, handlerName, status, and duration.
        // Never log shared secrets, canonical bodies, or expected signatures.
    }
}
```

Register the interceptor via Spring MVC configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class InvoiceMvcConfiguration implements WebMvcConfigurer {
    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(new InvoiceAuditInterceptor())
            .addPathPatterns("/internal/**");
    }
}
```

This interceptor observes only requests that reach an MVC handler. **It cannot directly log `401` HMAC failures already blocked by the filter**, so full authentication auditing must live in the filter/verifier or an appropriate observability layer. This interceptor pattern serves auditing only; it does not replace `SecurityFilterChain` policies.

To prevent data leaks, never log raw bodies, shared secrets, or full signatures. If `clientId` is sensitive or requires pseudonymization, log a masked reference/identifier. When multiple handlers share method names, include safe class/route identifiers to disambiguate.

## 8. Lifecycle Pitfalls: Exceptions, Async, Error Dispatches, and CORS

### 8.1. Exceptions do not occur at the same layer

If the HMAC filter returns `401` before `DispatcherServlet`, MVC's `@ControllerAdvice` will generally **not handle** that response. Use `AuthenticationEntryPoint` or a unified authentication error handler inside `SecurityFilterChain`, accounting for the relative positions of the custom filter and `ExceptionTranslationFilter`.

Conversely, `@RequestBody` validation failures or controller exceptions happen **after** authentication succeeds and can be handled by MVC exception resolvers. An interceptor is not the right place to convert MVC errors into HMAC errors.

### 8.2. Async: `afterCompletion` may not fire immediately

With MVC async return types such as `Callable` or `DeferredResult`, `DispatcherServlet` may release the initial request thread before the task finishes. `HandlerInterceptor.postHandle` and `afterCompletion` do not execute in the same synchronous sequence at async start; on async redispatch, some callbacks may be invoked again.

For async cleanup/timing, inspect `AsyncHandlerInterceptor.afterConcurrentHandlingStarted(...)` or Spring MVC async lifecycle callbacks. `ThreadLocal`-based contexts do not automatically propagate to worker threads: use `SecurityContext` propagation tools designed for the executor if identity is truly needed, without passing shared secrets or raw request bodies merely to preserve authentication.

### 8.3. Error dispatches and the meaning of `OncePerRequestFilter`

Filters can be invoked on `DispatcherType.REQUEST`, `ERROR`, or `ASYNC` depending on servlet registration and configuration. `OncePerRequestFilter` exposes `shouldNotFilterAsyncDispatch()` and `shouldNotFilterErrorDispatch()` to control redispatch participation; by default, neither type re-runs authentication automatically.

A request authenticated during `REQUEST` dispatch may enter error handling after the context has been cleared; error-handling code must not assume the context is still populated. If configuration covers `ERROR` dispatches with matchers/authorization, test whether error endpoints work properly or get unintentionally blocked. Never open a bypass around protections during error dispatches.

### 8.4. `OPTIONS`/CORS preflight

Browser `OPTIONS` preflights normally do not carry the business request's HMAC signing headers. If an API enables CORS, configure CORS/`OPTIONS` explicitly at the right layer so preflights are handled before signature requirements meant for real requests. Allowing a preflight never implies `POST` or `PUT` requests are exempt from HMAC.

For strictly machine-to-machine APIs not called by browsers, CORS may not apply; never add `permitAll("/internal/**")` just to resolve an unspecified preflight scenario.

### 8.5. Do not confuse `permitAll` with skipping the filter

Within the same `SecurityFilterChain`, `authorizeHttpRequests(...).permitAll()` lets requests pass **authorization**, yet a custom authentication filter may still run beforehand and reject the request. If an endpoint is public, clearly define which chain handles it and which filters run. Scope the chain with `securityMatcher(...)` or use `shouldNotFilter(...)` for explicitly defined public routes, testing both alongside authorization.

## 9. HMAC-Specific Issues Across a Proxy/Gateway

Both filters and interceptors read `HttpServletRequest` **after** upstream layers have processed it. When signing requests, specify which bytes/representation are protected.

| Situation | Impact | What to verify |
| --- | --- | --- |
| Gateway rewrites `/api/v1/invoices` to `/internal/invoices` | Method/path seen by app differs from URI signed by client | Define whether external or internal URI is signed; verify at a consistent point |
| `%2F`, double slashes, semicolons, or `..` in path | Servlet firewall, MVC mapping, and verifier may disagree | Reject ambiguous forms or canonicalize under one strict contract |
| Gateway adds or coalesces headers | Signed headers at app differ from what client sent | Specify which headers are signed and the duplicate policy |
| `X-Forwarded-*` or `Forwarded` | Host/scheme/prefix values can be spoofed across weak trust boundaries | Trust metadata only from controlled proxies |
| Body compressed/decompressed or re-serialized | Raw body digest can change | Verify the exact body representation defined by the protocol |
| HMAC verified across multiple instances | Local nonce store fails to block replay on another instance | Nonce store with atomic unique insert and matching TTL |
| Key rotation | Old and new keys may coexist temporarily | Key ID, state, acceptance window, and revocation must be explicit |

Never use the presence of `X-Signature` as a chain matcher. If unsigned requests still reach controllers through another chain, the system can be bypassed. Protected routes must be identified by contracted method/path, missing signatures must return `401`, and undeclared routes must hit a secure fallback.

The verifier should not rely on `request.getParameterMap()` to reconstruct raw queries or re-serialize parsed JSON objects to hash bodies if the protocol signs raw bytes. Differences in query ordering, percent-encoding, Unicode, header whitespace, JSON whitespace, or field order produce different canonical requests. Maintain test vectors across client languages.

## 10. Filter and Interceptor Test Matrix

Do not test the verifier in isolation alone. Include `MockMvc` integration tests with the real Spring Security filter chain, plus reverse-proxy tests if production uses rewrites.

| Test case | HMAC filter | MVC interceptor | Expected outcome |
| --- | --- | --- | --- |
| Validly signed `POST /internal/invoices`, client has `INVOICE_CREATE` | Verifies and sets context | Runs for successful handler | Controller receives intact body/`Authentication` |
| Missing `X-Signature` | Rejects | Does not run | `401` |
| Wrong signature or tampered body | Rejects | Does not run | `401` |
| Expired timestamp or repeated nonce | Rejects | Does not run | `401` |
| Expired/revoked key | Rejects | Does not run | `401` |
| Valid signature, client lacks `INVOICE_CREATE` | Authenticates successfully | Does not run | `403` when authorization denies |
| Out-of-contract `GET /internal/invoices` | Does not enter POST-only chain | Does not run | Rejected by fallback |
| Validly signed JSON with syntax errors | Valid HMAC | May enter MVC where binding fails | `400` from MVC |
| JSON body pre-read by filter | Authenticates and forwards wrapper | Runs | `@RequestBody` still receives full bytes |
| Oversized body | Returns `413` before verifier | Does not run | No unbounded memory consumption |
| Duplicate/altered-encoding headers | Handled per verifier policy | Does not run when rejected | Ambiguous representations rejected |
| Gateway rewrites path | Verifies exact signed representation | Matches post-rewrite handler | No false HMAC failure or bypass |
| Controller throws exception | Filter clears context | Appropriate MVC/error callbacks | No authentication leaked to subsequent requests |
| Servlet async or error redispatch | Checked per dispatch policy | Checked for async/error callbacks | No unintended identity loss or confusion |
| Filter registered in both servlet container and `SecurityFilterChain` | Risk of double execution | Unrelated | Test detects and fixes registration |

Example checking missing signature:

```java
@Test
void missingSignatureIsRejectedBeforeMvc() throws Exception {
    mockMvc.perform(post("/internal/invoices")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"invoiceId\":\"INV-001\",\"amount\":100}"))
        .andExpect(status().isUnauthorized());
}
```

For this test to be trustworthy, load the **real `SecurityFilterChain` and HMAC filter** (or an explicitly controlled fake verifier), and assert neither the controller nor the interceptor was invoked. `@WithMockUser` only sets up a synthetic test authentication and does not prove the verifier checked an HMAC signature.

Add two test layers:

1. **Verifier unit tests:** valid/invalid signatures, differing canonical bytes, out-of-window timestamps, key revocation/rotation, and atomic check-and-record nonces.
2. **HTTP integration tests:** filter executes before authorization, body reaches `@RequestBody`, controller executes only when authorized, interceptor sees the authenticated principal, context clears afterward, and proxy rewrites stay consistent.

When tracing request execution, use Spring Security debug logging sparingly and bounded metrics. Never log secrets, expected signatures, sensitive raw bodies, or full signed contents to audit systems.

## 11. Selection and Implementation Workflow

1. **Create an endpoint matrix** listing HTTP method, path, HMAC requirement, authority, and tenant/resource rules. Avoid overly broad wildcards or permissive fallbacks.
2. **Lock down the canonical request protocol** between client and server: method, URI/query, signed headers, body digest, encoding, signature format, timestamp/nonce, and version.
3. **Place the HMAC authentication filter in the right `SecurityFilterChain`**, ahead of authorization. Verify the filter is not registered a second time in the servlet container.
4. **Separate the HMAC verifier from Servlet plumbing**, validating key lifecycle, signature, freshness, and replay before creating an authenticated `Authentication`.
5. **Preserve raw body bytes for Spring MVC** when the verifier reads the body, using a bounded wrapper matching the app's content types and async requirements.
6. **Populate `SecurityContext` for valid requests**, then let authorization check authorities and domain services check resource/tenant permissions.
7. **Use an MVC interceptor for per-handler auditing/metrics** where helpful, never placing mandatory HMAC enforcement in `preHandle`.
8. **Test the filter → MVC pipeline** across proxy variations, encodings, duplicate headers, async/error dispatches, `401`/`403`, and distributed nonces.

**Takeaway:** Servlet filters decide whether a request proceeds past the HTTP layer; Spring Security authentication filters turn HMAC verification into `Authentication`; `AuthorizationFilter` enforces permissions ahead of the controller; MVC interceptors run only once MVC reaches handler execution. Placing each responsibility in its proper layer prevents bypasses, preserves signed payloads, and makes `401`/`403` behavior verifiable.
