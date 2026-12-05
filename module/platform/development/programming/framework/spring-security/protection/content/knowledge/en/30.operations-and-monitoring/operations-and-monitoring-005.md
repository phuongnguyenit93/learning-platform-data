# Monitoring Requests Rejected by the Firewall

## Objectives and Operational Context

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** service, multiple HTTP defense layers work together: **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**. When anomalous requests are rejected, operations' job is not merely reading an HTTP status code, but determining **which layer rejected them, why, whether legitimate users are impacted, and whether protective policies weakened after deployment**.

On the Servlet stack, Spring Security uses an **`HttpFirewall`** inside **`FilterChainProxy`**, typically **`StrictHttpFirewall`**, to validate and normalize how requests are perceived before selecting a security filter chain and request matchers. A request carrying an unacceptable path or method can trigger **`RequestRejectedException`** before ever reaching a controller. In practice, an **API gateway, WAF, reverse proxy, Servlet container, or CDN** may reject requests *even before Spring Security*. On **Reactive/WebFlux**, Servlet's `StrictHttpFirewall` is not used directly: request inspection lives in the HTTP server, gateway, framework routing, and appropriate `WebFilter`s.

The goal of this lesson is to build observability that is **safe, accurately categorized by root cause, and actionable**. You will practice with both Spring Security Servlet and WebFlux, metrics, structured auditing, URL normalization testing, deployment gates, and investigation runbooks.

After completing this lesson, you will be able to:

1. Explain the role, boundaries, and processing order of **`StrictHttpFirewall`**, **`FilterChainProxy`**, **`RequestRejectedException`**, and **`RequestRejectedHandler`** on Servlet.
2. Distinguish **Spring firewall rejections** from WAF/proxy rejections, authentication 401s, authorization/CSRF 403s, CORS failures, and validation 400s.
3. Identify anomalous request categories such as encoded separators, semicolons, path normalization edge cases, disallowed HTTP methods, and invalid headers/hosts without reflexively relaxing the firewall.
4. Design **safe logs, metrics, and trace correlation**, avoiding recording raw URLs/queries, Cookies, Authorization headers, JWTs, CSRF tokens, or HTTP request bodies.
5. Write **`StrictHttpFirewall`**, **`MockMvc`**, browser/public-edge, and **`WebTestClient`** tests matched to each stack's responsibilities.
6. Distinguish **client/gateway compatibility bugs** from **scanning/probing traffic** without inferring intent from a single request.
7. Establish **canary gates, alerts, runbooks, and rollbacks** that fix legitimate failures while preventing security matcher bypasses.

## 1. What Is an HTTP Firewall, and What Is It Not?

### 1.1. Security Boundary Before Security Chain Selection

A URL can have multiple equivalent or near-equivalent representations depending on how the **HTTP server, proxy, servlet container, framework, and request matcher** decode and normalize it. For example, layers can diverge when encountering:

- URL-encoded path separators.
- Dot and double-dot segments, path traversal, semicolons (matrix parameters).
- Backslashes, repeated slashes, or multi-layered encoding.
- Control characters, line breaks, or malformed header values.
- HTTP methods outside the allowlist.
- Hosts, headers, or parameters with values violating policy.

If an authorization matcher reads **path A** while an application handler executes **path B**, an authorization bypass risk arises. `HttpFirewall` helps Spring Security validate and standardize request handling at the Servlet security boundary.

~~~mermaid
flowchart TD
    A["Internet client / Browser"] --> B["CDN / WAF / Reverse Proxy"]
    B --> C["Servlet container"]
    C --> D["Spring Security FilterChainProxy"]
    D --> E["HttpFirewall validation"]
    E --> F{"Request valid?"}
    F -->|No| G["RequestRejectedException"]
    F -->|Yes| H["Select SecurityFilterChain"]
    H --> I["CSRF / Authentication / Authorization"]
    I --> J["Spring MVC / Application"]
    G --> K["RequestRejectedHandler / error handling"]
~~~

This is a **logical flow**; not every gateway, container, or framework version returns the exact same HTTP status. An anomalous request may be blocked at the WAF/container ahead of `FilterChainProxy`, so Spring never sees it.

### 1.2. How Does StrictHttpFirewall Differ from a WAF?

| Tool | Primary Objective | Operational Evidence |
| --- | --- | --- |
| **Spring Security `StrictHttpFirewall` (Servlet)** | Enforces validity of the request as seen by Servlet and safe request matching | `RequestRejectedException` through `FilterChainProxy` |
| **Spring Security CSRF filter** | Protects browser cookie-authenticated unsafe requests from forged requests | Missing/Invalid CSRF per request handler/filter |
| **Spring Security Authorization** | Verifies identity, roles, scopes, ownership | Authorization denied / 403 |
| **CORS processing** | Controls which browser origins can read cross-origin responses | `OPTIONS` preflight and `Allow-Origin`/`Headers`/`Credentials` |
| **Edge WAF** | Blocks by rules/traffic signatures, bot behavior, and edge policy | WAF decision/rule category |
| **Reverse proxy / ingress** | HTTP parsing, routing, normalization, TLS termination | Status/route rewrite/forwarded request logs |
| **Servlet container** | HTTP grammar/parser, limits, and connector behavior | Connector 400/414/431 or connection close |
| **Reactive server/gateway** | HTTP parsing and route matching on WebFlux/Netty/gateway stacks | Reactive HTTP status/exception, gateway reason |

**`StrictHttpFirewall` is not a general-purpose WAF.** It does not automatically detect all HTTP exploits, nor does it replace input validation, SQL injection defenses, rate limiting, authorization, or browser-side CSP/CSRF. A request accepted by the firewall can still violate business rules and must be checked by downstream layers.

### 1.3. A Firewall Rejection Does Not Automatically Mean "Attack Stopped"

When the firewall blocks a request, the defense **is rejecting an unacceptable request representation**. It does not prove malicious intent; a mobile client, bookmark, proxy rewrite, or legacy application can also emit malformed URLs.

Conversely, a request **not** rejected by the firewall is not guaranteed safe; it can still lack a CSRF token, lack authorization to access a resource, or carry dangerous data in its business payload.

Dashboards should therefore reflect **`decision`** and **`control`**, rather than turning every `RequestRejectedException` into a high-confidence "attack blocked" claim.

## 2. Understanding RequestRejectedException, RequestRejectedHandler, and HTTP Statuses

### 2.1. Where Servlet Firewall Rejections Originate

In the Servlet stack, Spring Security's **`FilterChainProxy`** invokes **`HttpFirewall`** to inspect each request before dispatching it to the selected `SecurityFilterChain`. When a request violates configured rules, the firewall may throw **`RequestRejectedException`**.

Important details:

- Requests can be rejected **before controllers and before MVC handler mapping**, so a **route template** may not exist yet.
- Requests can be blocked **before `CsrfFilter` or `AuthorizationFilter`**, so never label these rejections as CSRF or authorization.
- **`RequestRejectedHandler`** is the extension point determining how rejections are answered or recorded on properly wired paths.
- The HTTP result is **typically `400 Bad Request`** with common handler/status policies, yet never assume every Spring Security version, custom handler, server, or proxy returns 400 verbatim.
- An HTTP 400 can also come from JSON parsers, bean validation, reverse proxies, the Servlet container, or business contracts — **it is not always `RequestRejectedException`**.
- A WAF may return **403** for similar URLs without Spring ever seeing the request.

### 2.2. Never Infer Which Handler Ran from 400/403 Alone

| Observed Response | Possible Causes | Confirmation Point |
| --- | --- | --- |
| **400** | `StrictHttpFirewall`, container parser, invalid request, JSON/body validation | Exception category and response-emitting layer |
| **401** | Missing or invalid authentication | `AuthenticationEntryPoint`, cookies/JWT |
| **403** | WAF denial, CSRF, authorization, a custom firewall handler | WAF decision or security exception |
| **404** | No route, proxy rewrite, security path mismatch | Gateway route and MVC/WebFlux matching |
| **405** | Method has no handler | HTTP method mapping/allowed methods |
| **414** | Request target too long at proxy/container | Upstream limits, not default `StrictHttpFirewall` |
| **431** | HTTP request headers too large at proxy/container | Header size limit |
| **Connection reset/close** | HTTP grammar/parser or network rejection ahead of app | Proxy/server telemetry and controlled staging network test |

An **HTTP status monitor** should count statuses with generic labels. Emit **`control=spring_http_firewall`** only once confirmed that `HttpFirewall`/`RequestRejectedHandler` handled the request, rather than guessing from status codes.

### 2.3. Rejection Event Schema Without Sensitive Data

~~~json
{
  "event": "http.security.request_rejected",
  "control": "spring_http_firewall",
  "decision": "rejected",
  "reason": "unclassified_request_rejected",
  "httpMethodClass": "OTHER",
  "pathGroup": "unmatched",
  "status": 400,
  "environment": "prod",
  "release": "r63",
  "requestId": "req-c27d"
}
~~~

This is a **project-defined schema**, not a built-in log or metric. Notably, **`reason`** should start with a bounded category like **`unclassified_request_rejected`**. Never parse raw exception messages into unbounded metric labels.

### 2.4. Why Never Log Raw Exception Messages?

A **`RequestRejectedException`** can embed request/path/character details that triggered the failure. That content **comes from untrusted input** and may carry sensitive data or control/log-injection characters.

Avoid logging patterns like:

~~~java
// Do not use this in uncontrolled production telemetry.
logger.warn("Rejected: {}", exception.getMessage());

// Do not collect full URL, query, or all request headers.
logger.warn("Rejected {} {}", request.getMethod(),
    request.getRequestURI());
~~~

When debugging a tough failure, use a **test environment, synthetic inputs, short-lived scoped debugging, and strict access controls**; never make full request dumps the default logging policy.

## 3. Request Categories Commonly Rejected by StrictHttpFirewall

### 3.1. Technical Classification Table

| Category | Example Representation | Risk to Consider | Safe Remediation |
| --- | --- | --- | --- |
| **Encoded path separator** | URL-encoded slash/backslash characters | Different layers decode differently, causing matcher confusion | Redesign API path; move data into query/body per contract |
| **Semicolon / matrix params** | Path containing `;` and parameters | One layer strips parameters while another keeps them | Review routes/matchers; prefer unambiguous paths |
| **Dot segments / traversal** | Paths with anomalous `.` / `..` segments | Path normalization and resource traversal | Block inconsistent canonicalization; never broadly relax firewall |
| **Repeated slashes** | Paths with consecutive separators | Proxy and app normalize differently | Normalize URL contract at client/proxy |
| **Backslash** | OS-style separator | Containers/frameworks may interpret differently | Reject and fix client |
| **Encoded percent / double encoding** | Multiple layers of percent-encoding | Single vs multiple decodes yield different results | Align decode boundaries and test through edge |
| **Control characters** | NUL, CR/LF, invalid chars | Header/log injection, parser confusion | Reject before app where possible; never log payload |
| **Unsupported HTTP method** | `TRACE` or disallowed methods | Abuse / cross-tier method inconsistencies | Keep method allowlist aligned with business needs |
| **Anomalous header names/values** | Illegal chars, names/values failing predicates | Header parser/matcher confusion | Validate/reject; review legitimate clients |
| **Unapproved Host** | Unknown hostname when allowlisted | Host spoofing, routing confusion | Protect `Host` at proxy and firewall where appropriate |

Examples represent **classification groups**, not a claim that every Spring Security version has a distinct exception subclass per group. Exact `StrictHttpFirewall` and Servlet container defaults **depend on version/connector**; pin your BOM and write negative tests for critical categories.

### 3.2. URIs Seen Across Layers Can Differ

Suppose a client builds a URL containing an encoded separator:

~~~text
Client original request-target
    /api/items/<encoded-separator>/detail

CDN / gateway path rewrite
    /api/items/.../detail

Servlet request URI and servletPath
    may differ depending on connector and decoding

Spring Security matcher
    must enforce authorization on a path with consistent semantics
~~~

If a proxy decodes and rewrites the request before Spring receives it, **`StrictHttpFirewall` may no longer see the original encoded form**. Therefore testing `MockMvc` directly is insufficient; run **public-edge → proxy → container → Spring MVC** in staging using the exact routing rules.

Never relax the firewall to "accept any URL" without knowing exactly how each layer handles it. The goal of remediation is **aligning the contract**, not letting two layers interpret two different paths.

### 3.3. HTTP Methods and the Application Contract

Spring Security `StrictHttpFirewall` maintains an allowlist of **permitted HTTP methods**. Unusual or non-policy methods can be rejected before reaching controllers. Still:

- An endpoint that does not support `DELETE` may return **405** from MVC rather than being blocked by the firewall if `DELETE` is in the firewall's method allowlist.
- `TRACE` may be rejected by the firewall or earlier by the HTTP server, depending on configuration.
- CORS preflight uses **`OPTIONS`** and usually carries no session cookie; never block `OPTIONS` blindly and label requests suspicious.
- Enabling an HTTP method in the firewall **grants no business authorization**. Authentication, authorization, CSRF, and route mapping still enforce rules.
- Request methods can be altered by proxies or HTTP method override layers; inspect override headers and method tunneling if used.

Never alter a method allowlist purely because of a scanner alert without checking whether the application requires that method.

### 3.4. RequestRejectedException Is Not the Answer to All Path Traversal

`StrictHttpFirewall` protects the Servlet request-matching boundary. File serving, filesystem path resolution, archive extraction, static resource mapping, and downstream services must still perform their own path-traversal checks. A URL passing the firewall does not make filesystem operations automatically safe.

## 4. Designing Structured Auditing for Firewall Rejections

### 4.1. Classifying Events by Source

A monitoring pipeline should clearly separate **final HTTP status** from **confirmed security decisions**:

~~~text
HTTP status observed
    -> aggregate 4xx/5xx at public edge/app

Spring HTTP firewall rejected
    -> only when RequestRejectedException is seen via the right handler

WAF rejected
    -> only when a WAF/gateway decision exists

CSRF rejected
    -> only when confirmed by CsrfFilter/CsrfWebFilter

Authorization denied
    -> only when confirmed by the authorization flow
~~~

Never count **a generic HTTP 400** as **a Spring firewall rejection** just because a request looks "weird". Likewise, never treat every WAF 403 as a CSRF 403. When logs are sampled or pipelines drop events, **absence of a log is not definitive proof a request never reached that layer**.

### 4.2. Minimal-Field Event Schema

~~~json
{
  "event": "http.security.request_rejected",
  "layer": "spring-servlet-firewall",
  "decision": "rejected",
  "reasonCategory": "unclassified",
  "methodClass": "UNSAFE",
  "pathGroup": "unmatched",
  "responseStatus": 400,
  "releaseRevision": "r63",
  "policyRevision": "firewall-v4",
  "environment": "prod",
  "requestId": "req-c27d",
  "source": "security-filter-chain"
}
~~~

This is an **operations-defined telemetry contract**, not a built-in Spring Security event. Fields use only normalized, **bounded-cardinality** values:

- **`layer`**: `edge-waf`, `ingress`, `servlet-container`, `spring-servlet-firewall`, `reactive-server`, `app-validation`, etc.
- **`reasonCategory`**: start with **`unclassified`**; assign finer categories only when backed by a verified reason code without needing raw payloads.
- **`methodClass`**: `SAFE`/`UNSAFE`/`OTHER`, or a normalized method from a bounded allowlist. Request method strings are also untrusted input.
- **`pathGroup`**: `unmapped`, `login`, `api-orders`, `static`, `health`, `other`. When the firewall rejects before MVC mapping, **do not try to emit an unresolved MVC route template**.
- **`responseStatus`**: actual status returned by the handler; handlers may customize per contract.
- **`requestId`**: independent ID generated by a trusted edge/gateway, unrelated to tokens/cookies.
- **`policyRevision`**: approved rules version; never log full environment configs containing secrets.

### 4.3. Data You Must Never Put in Default Audits

| Data | Why It Is Dangerous |
| --- | --- |
| Full request URI/query/fragment | May contain tokens, user IDs, PII, or line-injection characters |
| Raw `Host`/`Origin`/`Referer` | Client-controlled, may hold sensitive data, high cardinality |
| `Cookie`/`JSESSIONID` | Session credentials |
| `Authorization` header/JWT/refresh token | Directly usable credentials |
| `X-CSRF-TOKEN`/`X-XSRF-TOKEN` | Session protection tokens |
| Arbitrary raw header names/values | Injection / high cardinality; header names are also untrusted input |
| Raw `RequestRejectedException` message | May contain raw path/values and control characters |
| Request body | Passwords, CSRF tokens, business data |
| Full IP in metric labels | Tracking, high cardinality; insufficient to attribute attackers |
| Full User-Agent | Easily spoofed, high cardinality |

**Never use `exception.getMessage()` as a Prometheus label** and never ship raw request paths to third parties just for classification. If an incident requires inspecting a real URL, follow restricted access procedures, scrub queries, and minimize retention.

### 4.4. Classifying Reasons Without Fragile String Slicing

When a taxonomy is needed:

| Approved Reason Category | Required Evidence Source |
| --- | --- |
| **`method_not_allowed`** | Explicit method allowlist policy and test-verified case |
| **`invalid_path_representation`** | Trustworthy reason code or test-bound classifier |
| **`invalid_header`** | Security exception or verified edge parser reason |
| **`invalid_host`** | Explicit host allowlist and verified reason code |
| **`unclassified`** | Any rejection not safely classified |
| **`upstream_rejected`** | Gateway/container confirmed rejection ahead of Spring |

**Never regex-match arbitrary exception messages** into categories as a long-term triage rule. Message formats change across versions, and running regexes over untrusted content corrupts data. If finer grouping is needed, use logic **tested on your pinned version** or safe source-specific telemetry.

## 5. Servlet: Configuring StrictHttpFirewall Fail-Closed

### 5.1. Keep Default StrictHttpFirewall Unless Explicitly Required

Spring Security Servlet provides **`StrictHttpFirewall`**, enforcing constraints on URLs/paths, HTTP methods, and request components. Never replace it with a permissive firewall merely to silence alerts.

Illustrative declaration and registration on **`WebSecurity`**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.HttpFirewall;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class FirewallConfiguration {

    @Bean
    HttpFirewall httpFirewall() {
        // Keep default StrictHttpFirewall checks.
        return new StrictHttpFirewall();
    }

    @Bean
    WebSecurityCustomizer firewallCustomizer(HttpFirewall firewall) {
        return web -> web.httpFirewall(firewall);
    }
}
~~~

**Meaning:** the app still uses the HTTP firewall and centralizes policy review. This snippet adds no telemetry on its own. To log `RequestRejectedException` accurately, a **`RequestRejectedHandler`** must be wired into the **`FilterChainProxy`** actually handling requests.

Systems with multiple Servlet contexts, multiple Spring Security chains, or custom `FilterChainProxy` beans must test routing and bean wiring in realistic deployments. Never stack multiple filter proxies just to "re-measure requests".

### 5.2. Host Allowlisting Is a Deployment Decision

When hostname restrictions are needed, **`StrictHttpFirewall`** accepts a predicate:

~~~java
import org.springframework.security.web.firewall.StrictHttpFirewall;

// Replacement snippet in the HttpFirewall bean, only when host policy is approved.
StrictHttpFirewall firewall = new StrictHttpFirewall();

firewall.setAllowedHostnames(host ->
    "api.example.com".equalsIgnoreCase(host)
    || "app.example.com".equalsIgnoreCase(host));

return firewall;
~~~

**Use real host lists only** after checking proxies, ports, virtual hosts, and request routing. If ingress rewrites `Host` to an internal service name, this example could block all legitimate traffic; adjust topology or safe gateway forwarding policies accordingly.

**`Host` and `X-Forwarded-Host` from the internet are not trustworthy.** Ingress must strip/overwrite untrusted forwarded headers. Firewall host allowlists do not replace host-spoofing validation at the public edge.

### 5.3. Do Not Open Escape Hatches Broadly

Methods on `StrictHttpFirewall` such as **`setAllowSemicolon`**, **`setAllowUrlEncodedSlash`**, **`setAllowBackSlash`**, **`setAllowUrlEncodedPercent`**, or modifying **allowed HTTP methods** alter URL acceptance.

Anti-pattern to avoid:

~~~java
// ANTI-PATTERN: do not use as a production "quick fix".
StrictHttpFirewall firewall = new StrictHttpFirewall();

firewall.setAllowSemicolon(true);
firewall.setAllowUrlEncodedSlash(true);
firewall.setAllowBackSlash(true);
firewall.setAllowUrlEncodedPercent(true);
~~~

Check exact syntax against your pinned version, as methods and default protections evolve. **Just because setters exist does not mean you should enable them.**

If a legacy client truly requires semicolons or encoded slashes, complete these steps before considering an exception:

1. Define **exact URL semantics** across client, gateway, Servlet container, Spring Security matcher, and MVC.
2. Identify which layer is rejecting; never loosen the firewall when the fault lies in a proxy/parser.
3. Prove no path-based authorization bypass exists once that URL representation is accepted.
4. Consider changing the API design: move ambiguous path data into query/body per contract or encode into separator-free identifiers.
5. Write **negative tests** for potential bypass representations, including multi-layer encodings.
6. File a security review with **scope, owner, expiry, and rollback triggers**.
7. Canary for a specific client/route group after confirming policy fit; never relax across the entire app without bounds.

### 5.4. Firewall and Multiple SecurityFilterChains

An application might have:

~~~text
/api/web/**     -> session cookie + CSRF + browser authorization
/api/mobile/**  -> OAuth2 resource server Bearer-only
/internal/**    -> mTLS/private network + authorization
/actuator/**    -> management controls
~~~

**`HttpFirewall` in `FilterChainProxy` affects how paths are validated and matched across chains.** A normalization change could cause an odd URL to match the **mobile chain** instead of the **web chain**, or bypass a path-based rule.

Verify:

- Each chain selects the intended routes after rewrites.
- Browser cookies cannot authenticate Bearer-only endpoints.
- Unsafe browser POSTs missing CSRF remain blocked.
- Role/scope authorization still applies to canonical paths.
- HTTP method matchers receive accurate methods after the gateway.
- Host/scheme behind trusted proxies cannot be spoofed by clients.
- Rejected URLs **produce no side effects**.

**Never apply `web.ignoring()` across entire APIs** to sidestep the firewall: bypassing Spring Security's chain strips essential protection layers. Even when ignoring static assets, verify filter-chain semantics and applied headers.

## 6. Observing Rejections Cleanly via RequestRejectedHandler

### 6.1. Handler Recording Only Permitted Metadata

Spring Security Servlet provides the **`RequestRejectedHandler`** interface to handle firewall-rejected requests when properly wired. Below is an example handler that **never logs request URIs or exception messages** and returns status 400 per policy:

~~~java
import java.io.IOException;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.RequestRejectedHandler;

public final class SafeRequestRejectedHandler
        implements RequestRejectedHandler {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeRequestRejectedHandler.class);

    private final RequestRejectedHandler delegate =
        new HttpStatusRequestRejectedHandler(400);

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            RequestRejectedException exception)
            throws IOException, ServletException {

        // Do not log exception.getMessage() or raw URI.
        // Method must be normalized against an allowlist.
        String method = normalizeMethod(request.getMethod());

        LOG.warn(
            "control=spring_http_firewall decision=rejected " +
            "reason=unclassified method={} status=400",
            method);

        delegate.handle(request, response, exception);
    }

    private static String normalizeMethod(String method) {
        if (method == null) return "OTHER";
        return switch (method) {
            case "GET", "HEAD", "OPTIONS", "POST", "PUT",
                 "PATCH", "DELETE" -> method;
            default -> "OTHER";
        };
    }
}
~~~

**Important:** Defining a `RequestRejectedHandler` class/bean **does not guarantee `FilterChainProxy` uses it**. Wire it into the active `FilterChainProxy` using the extension/configuration mechanism supported by your Spring Security/Spring Boot version, and **test that the handler actually receives `RequestRejectedException`**. Never spin up a second `FilterChainProxy` or accidentally replace an existing `SecurityFilterChain` just to insert telemetry.

If relying on your version's default handler, verify its **default response status and logging** beforehand. Some default configurations can emit request URIs in error messages; avoid leaving broad `TRACE`/debug logging enabled in production.

### 6.2. Responses Must Be Diagnostic Enough Without Reflecting Input

A safe response usually needs only:

~~~http
HTTP/1.1 400 Bad Request
Cache-Control: no-store
Content-Type: application/json

{"error":"INVALID_HTTP_REQUEST"}
~~~

This is an **illustrative JSON contract**; `HttpStatusRequestRejectedHandler` does not necessarily emit a JSON body on its own. A simple handler may return status only without a body. If explicitly returning JSON to API clients, use a **stable error code** and independent request ID, never printing URLs, bad headers, or exception messages.

Adding a JSON body to the handler does not make browser CORS preflights valid or prove a request harmless. When a request fails the firewall, it **never reached CSRF/authz**, so never use this response to leak security-chain details.

### 6.3. Response Lifecycle and Logging Responsibility

`RequestRejectedHandler` can be invoked before MVC controllers, `HandlerInterceptor`s, or `@ControllerAdvice`. Therefore:

- Do not expect **`@ExceptionHandler(RequestRejectedException.class)`** in `ControllerAdvice` to always catch exceptions thrown by `FilterChainProxy`.
- A filter wrapping only MVC handlers may **not see** responses emitted by `FilterChainProxy`.
- An early filter may see only an **aggregate HTTP 400**, without knowing the exception class.
- WAF/container rejections occurring **outside the JVM** never generate a Spring `RequestRejectedException`.
- If the default handler rethrows instead of writing a status in a specific setup, verify behavior and catch locations.
- Across multiple dispatches, one request can trigger multiple events; guard against double-counting.
- Separate **rejection events** from **final HTTP status observations** so request counts are never doubled.

### 6.4. Never Create a Debug Endpoint That Becomes a Bypass

Never expose a public "debug rejected URL" endpoint reflecting raw paths/headers for telemetry. What you actually need are **counters by category, release, and route group** plus independent synthetic tests.

When a request is rejected for CR/LF or dangerous percent-encoding, logging the raw URL can also cause **log injection**, causing investigators to misread events or tokens in dashboards.

## 7. Reactive/WebFlux: Same Monitoring Goal, Without Servlet StrictHttpFirewall

Spring Security Reactive uses **`ServerHttpSecurity`**, **`SecurityWebFilterChain`**, **`ServerWebExchange`**, and **`WebFilter`s**. The HTTP runtime is typically Reactor Netty or another Reactive adapter. **`StrictHttpFirewall`, `HttpServletRequest`, and `RequestRejectedHandler` from previous sections belong to Servlet**; registering a `StrictHttpFirewall` bean in a WebFlux context will not protect requests equivalently.

### 7.1. Rejection Layers in WebFlux

~~~mermaid
flowchart TD
    A["Client"] --> B["CDN / WAF / Gateway"]
    B --> C["Reactive HTTP server parser"]
    C --> D["WebFlux WebFilter chain"]
    D --> E["Spring Security SecurityWebFilterChain"]
    E --> F["CSRF / Authn / Authz"]
    F --> G["Handler routing / validation"]
    B --> H["Edge deny event"]
    C --> I["Server parser error / close"]
    D --> J["Reactive status / exception"]
    E --> J
~~~

Malformed URIs can be rejected by the **Reactor Netty HTTP parser** before a `ServerWebExchange` is even created. A URL accepted by Netty may still fail to match a router or be blocked by gateway security policies. Thus Reactive monitoring must separate:

- **Gateway/WAF rejections.**
- **HTTP server/parser 4xx or connection failures.**
- **`WebFilter`/security rejections.**
- **WebFlux routing/argument-validation errors.**
- **CSRF/authentication/authorization denials** from dedicated filters.

Never label every Reactive HTTP 400 as **`RequestRejectedException`**; that exception belongs to Servlet `HttpFirewall` on relevant paths.

### 7.2. Example WebFilter Observing Aggregate HTTP 400s

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
final class ReactiveBadRequestObserver implements WebFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(ReactiveBadRequestObserver.class);

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        return chain.filter(exchange).doFinally(signal -> {
            HttpStatusCode status =
                exchange.getResponse().getStatusCode();

            if (status != null && status.value() == 400) {
                LOG.info(
                    "layer=reactive_webfilter status=400 " +
                    "reason=unclassified method={}",
                    safeMethod(exchange.getRequest().getMethod().name()));
            }
        });
    }

    private static String safeMethod(String method) {
        if (method == null) return "OTHER";
        return switch (method) {
            case "GET", "HEAD", "OPTIONS", "POST",
                 "PUT", "PATCH", "DELETE" -> method;
            default -> "OTHER";
        };
    }
}
~~~

This is a **status observer example**, not a WebFlux equivalent of `StrictHttpFirewall`. Keep in mind:

1. Requests rejected by the server parser or WAF **before entering `WebFilter`** are invisible here.
2. Application-validation 400s also increment this counter; **never label it firewall-confirmed**.
3. `doFinally` can run on cancel/error signals when status is unset or mutated by another handler. Integration tests must confirm measurement timing.
4. Never block the event loop or log raw URLs/request bodies inside callbacks.
5. If HTTP server/Micrometer observations already exist, avoid double-counting when adding a custom `WebFilter`.

For Reactive apps encountering URL-normalization issues, inspect **Netty/gateway settings, WebFlux path parsing, and authorization matchers**; never attempt to install a servlet filter into Netty.

### 7.3. How Browser SecurityWebFilterChain Differs from a Firewall

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserChain(ServerHttpSecurity http) {
    return http
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .build();
}
~~~

This example **does not handle invalid HTTP grammar** and omits CORS sources or authentication providers. It demonstrates that CSRF and authorization carry **independent responsibilities** in the Reactive chain.

When a WebFlux gateway sits in front of a Servlet backend, the two layers form **two policy boundaries**. Test the canonical path at the gateway, what the Servlet container receives, and the backend `SecurityFilterChain`; never assume a request passed by the gateway must also pass the backend firewall.

## 8. Reconciling Proxies, Containers, and the HTTP Firewall at the Public Edge

### 8.1. Picking the Right Inspection Point

| Measurement Point | What It Can Tell You | What It Cannot Prove Alone |
| --- | --- | --- |
| Client/browser DevTools | Final status, redirects, CORS/CSP behavior | Whether the request reached Spring `FilterChainProxy` |
| CDN/WAF | WAF decision, cache/routing, and edge parsing | `RequestRejectedException` inside the JVM |
| Ingress/gateway | Rewrites, forwarded `Host`/`Proto`, upstream status | Which path the MVC matcher sees after the container |
| Servlet connector | HTTP syntax/limits, conversion into `HttpServletRequest` | Exact `SecurityFilterChain` if bypassing the proxy |
| Spring `FilterChainProxy` | Firewall rejection and chain matching | Requests already blocked earlier by the WAF |
| MVC/controller | Handler mapping, business validation | Requests blocked by the firewall before controllers |
| Reactive HTTP server/`WebFilter` | Parser vs `WebFilter` outcome | Servlet `StrictHttpFirewall` |

When investigating a blocked request, attribute **which layer** rejected it only with status/trace evidence from that layer. A returned HTTP 403 may originate from the CDN, not Spring Security.

### 8.2. Comparing Paths Before and After Rewrites Without Logging Raw Data

In staging, use fixed synthetic requests such as:

~~~text
synthetic_test_id = url-encoding-case-02
expected gateway route = api-service
expected servlet path group = items
expected result = rejected
reason category = invalid_path_representation
~~~

In production long-term monitoring, retain only **synthetic test ID, route group, release/policy revision, and result**. Never capture raw request-targets for all users. When an incident requires inspecting a real URL, follow restricted access procedures, scrub queries, and minimize retention.

### 8.3. Distinguishing Normalization Mismatches from Application Bugs

A common failure pattern:

1. A legacy client sends a request URI with an encoded slash.
2. Ingress preserves the encoded character, while the Servlet connector decodes or rejects it.
3. If the request reaches Spring, `StrictHttpFirewall` may reject it ahead of MVC matchers.
4. The app team sees only "HTTP 400" and asks to enable `setAllowUrlEncodedSlash(true)`.
5. Once enabled, the proxy matcher and backend authorization interpret the path differently.

**Right approach:** Inspect raw request handling with **synthetic tests** across each layer, clarify the intended URL contract, and fix client/path encoding or proxy rewrites first. Relax the firewall only after **a security review and negative matcher tests**.

### 8.4. X-Forwarded-* and Host Spoofing

A reverse proxy may pass:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
Forwarded: proto=https;host=api.example.com
~~~

These headers may be trusted only when the **trusted edge strips/overwrites untrusted client-supplied values**. Never assume a request bearing `X-Forwarded-Proto: https` actually traversed TLS. Unchecked `Host` spoofing lets attackers manipulate application redirects and generated URLs.

A `StrictHttpFirewall` host allowlist is a supporting layer; the **public edge needs host routing validation** and the app needs policies for canonical hosts and forwarded headers.

### 8.5. CORS and Browser Errors Can Mask Firewall Statuses

A cross-origin SPA may log a "CORS error" in the console when **`OPTIONS` preflight** is rejected by a WAF/firewall before the actual POST is ever sent. Diagnose as follows:

1. Check browser Network to see whether `OPTIONS` fired.
2. Verify `OPTIONS` is in the allowed methods list and check CORS filter ordering.
3. Inspect status/`Allow-Origin`/`Allow-Headers`/`Allow-Methods` at the public edge.
4. Compare gateway, container, and app events to pinpoint the rejecting layer.
5. Test the POST only after preflight succeeds; never infer POST CSRF behavior from `OPTIONS`.
6. Never open credentialed wildcard CORS or disable CSRF to make the console error vanish.

A successful GET in curl does not prove browser CORS, cookies, or CSP work properly.

## 9. Testing StrictHttpFirewall Directly on Servlet

### 9.1. Unit Test for Disallowed HTTP Methods

With Spring Security Test / Spring Test on the classpath, you can test the **firewall itself** without running a full server:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

class StrictHttpFirewallUnitTests {

    private final StrictHttpFirewall firewall =
        new StrictHttpFirewall();

    @Test
    void traceMethodIsRejectedByDefaultPolicy() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("TRACE", "/api/orders");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }
}
~~~

This test **verifies the firewall rule at the unit level**; it does not prove the Servlet connector or gateway behaves identically. If modifying allowed methods in production, assert against an **explicit approved policy** rather than vague defaults.

### 9.2. Unit Test for Semicolons / Matrix Parameters

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Test
void semicolonInServletPathIsRejectedByStrictDefault() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();

    MockHttpServletRequest request =
        new MockHttpServletRequest(
            "GET", "/api/items;revision=2");

    request.setServletPath("/api/items;revision=2");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
~~~

This is a **test method body** in a JUnit class using default `StrictHttpFirewall` and Spring Test. Some containers process semicolons in request targets before Spring, so `MockHttpServletRequest` tests only the **firewall unit**, not the public edge.

### 9.3. Unit Test for Valid Requests

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Test
void ordinaryGetPassesFirewall() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();

    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/items");

    assertDoesNotThrow(
        () -> firewall.getFirewalledRequest(request));
}
~~~

**Passing a firewall unit test does not authorize a request.** Downstream of the firewall sit `SecurityFilterChain`, authentication, authorization, CSRF, and handler validation.

### 9.4. Testing RequestRejectedHandler Emits Safe Events

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.firewall.RequestRejectedException;

@Test
void rejectionHandlerReturns400WithoutEchoingInput()
        throws Exception {

    SafeRequestRejectedHandler handler =
        new SafeRequestRejectedHandler();

    MockHttpServletRequest req =
        new MockHttpServletRequest("GET", "/api/items");

    MockHttpServletResponse res =
        new MockHttpServletResponse();

    handler.handle(req, res,
        new RequestRejectedException("synthetic malformed URI"));

    assertEquals(400, res.getStatus());
    // In practice, also verify the audit sink contains no raw URI,
    // exception message, Cookie, Authorization, or token.
}
~~~

This only confirms the **standalone handler** works. A follow-up integration test must prove the **actual `FilterChainProxy`** has that handler wired and only firewall-rejected requests increment the confirmed firewall counter.

### 9.5. MockMvc Integration Tests Require Real HTTP Security Configuration

When `MockMvc` runs with Spring Security filters registered:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;

// Test in @SpringBootTest + @AutoConfigureMockMvc,
// with HttpStatusRequestRejectedHandler returning 400 actually wired.
@Test
void badMethodRejectedBeforeController() throws Exception {
    mvc.perform(request(HttpMethod.TRACE, "/api/orders"))
        .andExpect(status().isBadRequest());
}
~~~

**Results depend on exact configuration and version.** If the handler lets the exception propagate instead of converting to 400, align assertions with the approved contract and tested execution path. Also assert **metrics/audits** confirm a `spring_firewall_rejected` event rather than checking HTTP status alone.

For encoded paths, **`MockMvc` may not accurately reproduce Servlet container/proxy decoding**. Use real server integration tests through a staging gateway to verify cross-tier path normalization.

### 9.6. Positive + Negative Testing After Any Firewall Change

Every firewall change requires testing at least:

| Test | Mandatory Verification |
| --- | --- |
| Normal URLs, valid GETs | Not falsely blocked |
| Cookie-auth POST without CSRF | Rejected with zero side effects |
| POST with valid token, insufficient role | Blocked by authorization |
| Approved encoded separator/semicolon case | Matches contract across proxy and container |
| Path traversal or double-decoding cases | No `securityMatcher`/authorization bypass |
| `TRACE`/unsupported methods | Rejected per policy |
| Valid CORS `OPTIONS` preflight | Not falsely blocked by firewall |
| Unknown `Host` if policy enforces | No host-spoofing bypass |
| Oversized URLs/headers | Rejecting layer accurately identified |
| Rejected request telemetry | Zero raw URIs/headers/tokens logged |
| Multiple `SecurityFilterChain`s | Never misroutes into a weaker chain |

Never delete negative tests to "get rid of 400s" when launching a new API.

## 10. WebTestClient, Reactive HTTP Parsers, and Gateway Boundaries

### 10.1. WebFlux Has No Servlet StrictHttpFirewall

WebFlux uses **`ServerHttpSecurity`, `SecurityWebFilterChain`, `ServerWebExchange`**, and a Reactive HTTP server like Reactor Netty. Requests with malformed HTTP grammar or URIs can be rejected **before a `ServerWebExchange` is even created**; others reach `WebFilter`s and get rejected by routers or Spring Security.

Hence **in-memory `WebTestClient` does not test Servlet `StrictHttpFirewall`**. It is suited for reactive routing, CORS, CSRF, and authorization. To test HTTP parsers, run against a **real embedded Reactive server** and a production-like gateway/ingress.

### 10.2. Testing WebFlux CSRF Independently of the Firewall

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import java.util.Map;

// Test snippet when the app has POST /api/orders.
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

**A 403 from `CsrfWebFilter` is not Servlet's `RequestRejectedException`.** Assert zero side effects on rejected requests and test authorization separately when CSRF is valid. `mockUser`/`csrf` helpers do not cover the full browser cookie/`WebSession` lifecycle.

### 10.3. Real Reactive Server Testing Across Layers

To locate where an anomalous request is rejected:

1. Use an approved synthetic request-target in staging.
2. Test through the public HTTPS edge, then directly against the embedded Reactive server on a controlled network.
3. Inspect WAF/proxy decisions, Reactor Netty/server parser outcomes, and `WebFilter` statuses if reached.
4. Confirm valid URLs on the same route still succeed.
5. Check whether path normalization introduces any `securityMatcher`/authorization bypass.
6. Never use Servlet `RequestRejectedHandler` to explain a Reactive server 400.

When **`WebFilter` emits no event**, the parser may have rejected the request earlier, or telemetry sampling dropped it. **Absence of logs is not absolute proof** of which layer rejected.

### 10.4. WebFlux Gateway Ahead of a Servlet Backend

~~~mermaid
flowchart LR
    A["Client"] --> B["WebFlux API Gateway"]
    B --> C["Servlet Spring backend"]
    B --> D["Gateway HTTP/parser metrics"]
    C --> E["StrictHttpFirewall + Servlet chains"]
    E --> F["RequestRejectedHandler metrics"]
~~~

A URL accepted by the gateway may be rejected by the Servlet backend. Compare **request-target semantics before and after rewrites**, not just HTTP statuses. When the gateway rejects ahead of the backend, no Spring Servlet `RequestRejectedException` occurs.

## 11. Synthetic Probes at the Public Edge

### 11.1. Measure the Right Point Without Logging Sensitive Data

| Probe | Result Source | Limitation |
| --- | --- | --- |
| `StrictHttpFirewall` unit test | Java firewall object | Blind to HTTP parsers and proxies |
| `MockMvc` | Servlet `FilterChainProxy` if wired properly | Does not fully reproduce container decoding |
| Real Servlet server | Connector + Spring | Excludes CDN/WAF |
| `WebTestClient` | Reactive `WebFilter`/security | Does not test Servlet `HttpFirewall` |
| Public HTTPS probe | Final HTTP status/headers | Does not reveal internal exception class |
| WAF/ingress metrics | Edge decision and URL rewrite class | Does not replace app authz tests |
| Browser DevTools | CORS/cookie/CSP/HSTS behavior | Does not show backend stack traces |

### 11.2. Fixed Semicolon Probe in Staging

~~~bash
#!/usr/bin/env bash
set -euo pipefail

test_case="semicolon-path"
target="https://staging.example.com/api/items;revision=2"

status="$(curl --silent --show-error \
  --path-as-is --globoff --max-time 10 \
  --output /dev/null --write-out '%{http_code}' "$target")"

printf 'case=%s status=%s\n' "$test_case" "$status"
~~~

Use only **test routes in authorized environments**. Never fuzz arbitrary URLs against production. `--path-as-is` avoids some client normalization yet does not force every proxy/connector to preserve bytes verbatim. **Expectations are not always HTTP 400**: servers/gateways reject differently; contract on **security outcome and layer**.

This command never prints bodies, Cookies, or Authorization headers. Never pass `--insecure` to skip TLS verification, never use real tokens, and never dump raw headers into CI logs.

### 11.3. Positive Probes Must Run Alongside Negative Probes

~~~bash
#!/usr/bin/env bash
set -euo pipefail

target="https://staging.example.com/public/ping"
status="$(curl --silent --show-error --max-time 10 \
  --output /dev/null --write-out '%{http_code}' "$target")"

if [ "$status" != "200" ]; then
  printf 'FAIL legitimate endpoint status=%s\n' "$status"
  exit 1
fi
printf 'PASS legitimate endpoint\n'
~~~

This is an **illustrative endpoint**; never create a public diagnostic endpoint leaking secrets just for smoke tests. Pair normal URL tests with anomalous URL tests to catch both **opened bypasses** and **false blocks on valid users**.

### 11.4. One HTTP 400 Does Not Prove StrictHttpFirewall Works Properly

A 400 could come from `StrictHttpFirewall`, the Servlet connector, a WAF, or business validation. Confirming the firewall requires the **right `RequestRejectedHandler` event** or unit/integration tests. Proving no bypass exists requires **authorization matcher and database side-effect tests**.

## 12. Layer-Classified Dashboards and Metrics

### 12.1. Metric Names Are Suggestions, Not Built-In Spring Security Defaults

~~~text
http_security_rejections_total{
  environment="prod",
  layer="spring-servlet-firewall",
  reason="unclassified",
  path_group="unmapped",
  method_class="OTHER",
  release="r63"
}

http_security_rejections_total{
  environment="prod",
  layer="edge-waf",
  reason="invalid-request",
  path_group="public-api",
  method_class="UNSAFE",
  release="edge-v4"
}

http_security_contract_probes_total{
  environment="prod",
  probe_group="url-normalization",
  outcome="pass",
  policy_revision="firewall-v4"
}

security_policy_revision_match{
  environment="prod",
  workload="http-protection-api",
  outcome="pass"
}
~~~

**Attach `layer="spring-servlet-firewall"` only when `RequestRejectedException` is genuinely confirmed**, never merely from status 400. These metrics must be instrumented by the project or mapped from your observability stack.

### 12.2. Low-Cardinality and Safe Labels

| Recommended Labels | Never Use as Labels |
| --- | --- |
| `environment`, `workload`, `release`/policy revision | Raw URL/query or path containing `userId` |
| `layer`: edge/connector/spring/reactive | Exception messages |
| Bounded `reason` category | Raw `Host`/`Origin`/`Referer` |
| Method class or allowlisted HTTP methods | Uncontrolled request method strings |
| Predefined `path_group` | Unnormalized request URIs |
| Outcome/status class | Cookies, CSRF tokens, JWTs, `Authorization` |
| Static synthetic probe ID | Request ID, trace ID, raw IP |

Correlation IDs belong in **access-controlled logs/traces**, not Prometheus labels. If investigating by IP/network address, apply strict access control and retention policies instead of high-cardinality labels.

### 12.3. Defining Rates with the Right Denominator

\[
\text{Spring firewall reject rate} =
\frac{\text{Confirmed RequestRejectedException}}
{\text{Requests actually reaching FilterChainProxy}}
\]

Do not use total CDN requests as the denominator if most were already blocked by the WAF ahead of Spring. If metrics derive from sampled logs, account for the sampling rate and never sum them directly with unsampled request counts.

Dashboards should plot **confirmed rejections**, **aggregate 4xx**, **edge parser/WAF denials**, **normal user-flow success**, **canary vs control**, **config drift**, and **negative security probe pass/fail** along the same release timeline.

### 12.4. Distinguishing Healthy Defense Rejections from Functional Breakage

A bot scan raises rejections while legitimate flows hold steady. A gateway normalization bug may raise rejections only slightly while breaking **checkout/login in one browser**. Alerts must therefore weigh **route criticality, baseline, sample size, release timing, business SLOs, and negative security tests**, not raw HTTP 400 counts alone.

## 13. Regression vs Anomalous Traffic: Classification Matrix

### 13.1. Signals Leaning Toward an Integration Bug

- Rejections spike immediately after deploying a **frontend, gateway, Servlet container, or Spring Security version**.
- Errors cluster on one route and one valid client version.
- OAuth/login callbacks or static asset URLs fail due to proxy rewrites.
- Pod A accepts while Pod B rejects due to differing policy revisions.
- A new host allowlist clashes with the canonical host forwarded by ingress.
- A legacy system emits semicolon/matrix-style URLs outside contract.
- Valid business-flow success drops alongside firewall denials.

### 13.2. Signals Leaning Toward Scanning/Probing Requiring Investigation

- Numerous malformed URIs, encoded separators, traversals, invalid methods, and invalid headers across many routes.
- Both WAF and Spring rejections climb while legitimate user flows remain steady.
- Repeated follow-up attempts after server denials.
- Request paths/methods unlike any approved client.
- Unusual rates, route spread, or automation signatures.

**Never conclude solely from IP, country, `User-Agent`, or a single request.** NAT/proxies, internal security scanners, and client bugs can all resemble scanning.

### 13.3. Action Table

| Observation | Priority Hypothesis | Verification |
| --- | --- | --- |
| Rejects spike after ingress change | URL rewrite regression | Synthetic path cases across both revisions |
| 400 on only one SPA route | Client URL contract | Client release and browser test |
| WAF 403 with no Spring event | Edge denial | WAF decision, sampling |
| Connector 400 ahead of app | HTTP grammar/limit | Connector metrics and controlled reproducer |
| Only one pod rejects | Runtime policy drift | Artifact/config revision |
| `OPTIONS` blocked | CORS/method/proxy policy | Cookie-free `OPTIONS`, `Allow-Headers` |
| POST CSRF 403 | CSRF rather than firewall | `CsrfFilter`/handler |
| Anomalous path hits weaker chain | Potential matcher bypass | Authz/CSRF negative tests |
| Rejects across random routes | Possible scanning | WAF trends and business health |

### 13.4. Do Not "Fix" Bugs by Allowing Every URL

Preferred remediation sequence: confirm layer → synthetic reproducer → clarify URL semantics → fix client/proxy → check authorization matchers → security review if an exception is needed → canary + negative tests → roll back on gate violations.

**Never reflexively set `setAllowSemicolon(true)`, `setAllowUrlEncodedSlash(true)`, or swap `StrictHttpFirewall` for a lax config** just to lower 400 counts. The consequences can be far worse than blocked malformed requests.

## 14. Deployment Gates and Alerting: Measuring Both Security and Functionality

### 14.1. Pre-Rollout Gate for Firewall or Gateway Changes

~~~mermaid
flowchart LR
    A["Code/config change"] --> B["Security review + URL contract"]
    B --> C["Unit + integration tests"]
    C --> D["Staging real server/gateway"]
    D --> E["Canary with positive/negative probes"]
    E --> F{"Policy and user-flow gates PASS?"}
    F -->|Yes| G["Broad rollout"]
    F -->|No| H["Stop and triage"]
    H --> I["Rollback artifact + config + edge policy"]
    I --> D
    G --> J["Periodic drift monitoring"]
~~~

A deployment gate should verify:

1. **Policy revision** reviewed; URL/HTTP method exceptions have owners, expiries, and tight scope.
2. **`StrictHttpFirewall` unit tests** reject disallowed inputs and accept normal requests.
3. **`MockMvc` + real Servlet server** tests verify `FilterChainProxy` and `RequestRejectedHandler` are wired for real.
4. **Reactive `WebFilter`/Netty/gateway tests** for WebFlux apps, never fake Servlet firewalls.
5. **Cross-tier path normalization tests** across client/gateway/container/security matchers.
6. **Negative security tests** confirming encoded/traversal variants cannot bypass authorization or CSRF.
7. **Positive user flows** like login, checkout, uploads, and callbacks are not falsely blocked.
8. **CORS `OPTIONS` preflight** works when needed without bypassing authentication/CSRF on actual requests.
9. **Audit redaction**: zero raw URLs/headers, Cookies, JWTs, CSRF tokens, or request bodies logged.
10. **Canary/control metrics** can detect regressions, with an assigned owner authorized to halt/rollback.

### 14.2. Conditions Requiring Immediate Rollout Halt

- An anomalous request URI **bypasses `SecurityFilterChain`/Authorization** or lets a browser route mutate data without CSRF.
- `HttpFirewall` is disabled entirely or URL/method allowlists are widened beyond approved scope.
- One pod/region runs a weaker policy than peer instances due to config drift.
- New logging/tracing begins capturing tokens, sessions, `Authorization`, or raw secret-bearing URLs.
- A critical legitimate user flow fails post-canary, such as login callbacks or checkout.
- A WAF/gateway path rewrite causes proxy and application to evaluate authorization on **two different canonical paths**.
- Previously rejected negative probes now reach unintended business handlers.

You do not always need to roll back just because confirmed rejections rise. If invalid requests are being blocked while security and business gates stay green, defenses may be working as designed. Alerts need **baselines, release correlation, traffic classes, and business SLOs**.

### 14.3. Risk-Based Alert Severity

| Condition | Suggested Triage Priority |
| --- | --- |
| Authz/CSRF bypass via URL normalization | Critical; halt rollout and investigate immediately |
| Unapproved `Host` accepted, dangerous redirects | High/Critical based on blast radius |
| `JSESSIONID`/JWT/CSRF token leaked in firewall logs | High; assess incident scope |
| Widespread legitimate login/checkout rejections | High; halt canary / restore flow |
| One region loses firewall policy | High; isolate drift |
| WAF/parser rejections climb from scanning, user flows normal | Investigate/tune bot controls; do not hastily relax firewall |
| Single legacy client hits semicolon rejection | Triage compatibility; plan URL contract fix |
| Metrics handler misses events while HTTP status is right | Investigate observability wiring; do not assume bypass |

Exact severities depend on your threat model and real SLOs; no single threshold fits every organization.

### 14.4. Rollback Is More Than Re-Running an Old JAR

A release can simultaneously change:

- Spring Security/BOM and Servlet container.
- `StrictHttpFirewall` configuration / `RequestRejectedHandler`.
- Gateway rewrite rules, WAF allowlists, CDN behavior, and TLS termination.
- Frontend URL generation / API path contracts.
- `SecurityFilterChain` matchers and CSRF/CORS policies.
- Session cookie domains and session store routing.

Rollback must therefore restore a compatible **artifact + app config + proxy/WAF policy + frontend contract**. CDN caches or browser sessions may still hold old state. After rolling back, run **normal-route positive probes, encoded-path negative probes, CSRF/authz side-effect tests, and header/cookie checks**; healthy pods alone are not enough.

## 15. Runbooks for Investigating Firewall-Rejected Requests

### 15.1. Runbook A — HTTP 400s Spike After Upgrading Spring Security or Servlet Container

**Symptoms:** Post-upgrade, 400s appear on previously working routes.

1. Record **release timestamp**, dependency versions, container/runtime revision, and config revision.
2. Count **confirmed `RequestRejectedException`** separately from container/parser/gateway 400s.
3. Group by **path group, method class, and client release** without storing raw request-targets.
4. Reproduce using a **synthetic request URL** in staging with the same connector/proxy topology.
5. Compare old vs new version behavior and check for relevant default validation changes.
6. For valid requests, fix the URL contract or proxy normalization; evaluate narrow exceptions carefully.
7. Re-run negative security tests after any allowlist change.
8. If critical flows break, halt rollout or execute an approved rollback.
9. Never claim a newer framework version is "broken" merely because it rejects more; examine root cause and semantics.

### 15.2. Runbook B — URLs Containing Semicolons / Encoded Slashes Rejected

**Symptoms:** An older client sends a non-standard URI and receives 400.

1. Determine whether the URL contract **genuinely requires** semicolons or encoded slashes.
2. Test through CDN/WAF, ingress, real Servlet container, and `FilterChainProxy` in staging.
3. Separate **pre-Spring parser rejections** from **`StrictHttpFirewall` rejections**.
4. Verify Spring `securityMatcher` and MVC handler mappings see the same canonical path.
5. Prefer updating the client to use unambiguous paths/identifiers or moving data to query/body per API contract.
6. If temporary acceptance is unavoidable, mandate a security review, negative authorization tests, and an expiry.
7. Never flip multiple global `setAllow*` flags on at once; each exception expands the required test matrix.
8. Verify sensitive routes remain protected by CSRF/authz under path variants.

### 15.3. Runbook C — WAF 403s Rise While Spring Logs Zero RequestRejectedException

**Symptoms:** Public edge reports 403s while the backend sees zero confirmed firewall events.

1. Inspect **WAF rule categories, edge request counts, and correlation IDs**.
2. Check whether requests ever reached upstream; account for log sampling/drops.
3. If rejected at the WAF, do not edit `StrictHttpFirewall` to "fix" the 403.
4. Compare WAF policy revision with frontend releases and traffic baselines.
5. For false positives on legitimate clients, evaluate tuning a **narrow WAF rule** via review and canary.
6. Verify untrusted requests stay blocked and legitimate flows continue working.
7. Escalate as an abuse incident only with sufficient evidence; never attribute attackers from IP alone.

### 15.4. Runbook D — CORS Preflight OPTIONS Rejected

**Symptoms:** Browsers report CORS/preflight failures while API routes work via Postman/curl GET.

1. Send a synthetic **cookie-free `OPTIONS`** with the expected `Origin`, `Access-Control-Request-Method`, and `Allow-Headers`.
2. Check whether `OPTIONS` is blocked by **`StrictHttpFirewall`/method policy**, WAF, authentication, or `CorsFilter`.
3. Verify the CORS source defines exact trusted origins, methods, and custom headers.
4. Confirm Spring CORS runs before auth and the gateway does not redirect preflights to login.
5. Once `OPTIONS` passes, test actual POSTs with CSRF/authorization; the two checks do not substitute for each other.
6. Never fix with credentialed wildcard `Allow-Origin` or by disabling CSRF.
7. Verify origins outside the allowlist remain blocked from reading credentialed responses.

### 15.5. Runbook E — One Pod/Region Rejects Differently from Peers

**Symptoms:** Same flow and client intermittently pass or 400 depending on instance/region.

1. Compare artifact digests, Spring BOM, Java/container versions, and config revisions.
2. Inspect `HttpFirewall` host/method/path settings, gateway routes, and regional WAF rules.
3. Check for partial rollouts, environment overrides, manual hotfixes, or stale caches.
4. Run fixed synthetic probes against **each instance group** without capturing raw customer URLs.
5. If an instance runs weaker protection, drain traffic from it per runbook.
6. Redeploy immutable config through the pipeline; never hotfix production manually and leave it out of sync.
7. Re-verify request success, negative authorization cases, session/CSRF, and public edge.
8. Add a policy-revision drift alert.

### 15.6. Runbook F — Rejections Surge from Anomalous URL Scanning

**Symptoms:** Burst of malformed URIs and unsupported methods, while business SLOs stay steady.

1. Identify event sources: WAF, container, or Spring firewall.
2. Classify by method class, path group, reason category, and release without storing raw payloads.
3. Check for concurrent authn/authz denials, rate-limit hits, and targeted sensitive routes.
4. Confirm firewall/authz negative probes still PASS with zero side effects.
5. Evaluate rate limiting, edge bot defenses, limits, and overload risk.
6. Never open the firewall just to reduce rejection numbers; that strips necessary protection.
7. Watch for false positives affecting NAT/proxy users and internal security scanners.
8. Escalate to an incident if bypass signs, credential leaks, availability impact, or unauthorized successes appear.

### 15.7. Runbook G — HTTP 400 Before Controller, Uncaught by ControllerAdvice

1. Confirm whether the request entered `FilterChainProxy`.
2. If `RequestRejectedException`, inspect the **actually wired `RequestRejectedHandler`**.
3. If the Servlet container parser returned 400 before filters, inspect connector telemetry and HTTP grammar.
4. If the gateway returned the error, fix via the gateway owner; editing `ControllerAdvice` will not help.
5. Never add a second custom filter just to catch an exception outside its visibility scope.
6. Test one malformed request and one valid request to confirm no false blocking.
7. Add **source-aware** alerts instead of aggregate status counts.

### 15.8. Runbook H — Raw URLs or Tokens Leaked in Firewall Logs

1. Pause the logger/trace/body capture holding **raw request-targets or secrets**.
2. Restrict access to logs/APM and never paste sensitive content into chat/tickets.
3. Identify exposed data types, authorized readers, timeline, and retention.
4. If session/JWT/refresh credentials leaked, execute session invalidation/credential rotation per incident policy.
5. If URLs contained user data/CSRF tokens, scrub them and assess risk/obligations within scope.
6. Fix logging with a low-cardinality field allowlist; never dump `exception.getMessage()`.
7. Run a **staging synthetic canary** verifying log redaction across edge, Spring, and APM.
8. Monitor remediation to ensure useful request IDs and rejection reason categories remain intact.

### 15.9. Quick Investigation Decision Tree

~~~mermaid
flowchart TD
    A["Anomalous request rejected"] --> B{"Confirmed Spring RequestRejectedException?"}
    B -->|Yes| C["StrictHttpFirewall/Servlet integration"]
    B -->|No| D{"Edge or container reported reject?"}
    D -->|Yes| E["WAF/Ingress/Parser telemetry"]
    D -->|Unclear| F["Check correlation and sampling"]
    C --> G{"Valid user flow impacted?"}
    G -->|Yes| H["Reproduce URL contract, rollback if needed"]
    G -->|No| I["Compare scanning, baseline, SLOs"]
    E --> J["Fix at true layer, do not misconfigure firewall"]
    F --> J
    H --> K["Negative matcher/CSRF/authz tests"]
    I --> K
    J --> K
~~~

An incident can have **two concurrent causes**: a proxy rewrite breaking a valid client alongside bot scanning driving up rejections. Use layered evidence rather than forcing one hypothesis onto every request.

## 16. Hands-On Exercises

**Exercise A — `StrictHttpFirewall` Unit Tests:** Write tests for `TRACE`, semicolons, and normal URLs. Prove invalid requests raise `RequestRejectedException` while normal requests proceed.

**Exercise B — `RequestRejectedHandler`:** Write a handler returning 400 while logging non-sensitive method class/reason. Test that it never emits raw URLs, exception messages, Cookies, or CSRF tokens.

**Exercise C — Wiring Audit:** Wire the handler into the actual `FilterChainProxy` of a test app. Prove unit-testing the handler alone **is insufficient** if the real proxy does not invoke it.

**Exercise D — Multiple `SecurityFilterChain`s:** An app has `/api/web/**` cookie sessions and `/api/mobile/**` Bearer-only. Test that encoded paths cannot route cookie traffic into the CSRF-free mobile chain.

**Exercise E — Proxy Normalization:** Send a synthetic encoded-path case through ingress and directly to the Servlet server. Compare statuses and rejection points without logging real raw payloads.

**Exercise F — Legacy Semicolon:** A client uses matrix parameters. Draft an API contract migration and an exception plan with security review, negative tests, and a sunset date.

**Exercise G — CORS/OPTIONS:** A cross-origin frontend gets preflight rejections. Diagnose WAF/method/`CorsFilter` before inspecting POST CSRF.

**Exercise H — Reactive:** Use `WebTestClient` to test WebFlux routing and CSRF; use a real Reactor Netty server/gateway to test malformed request-targets. Explain why that cannot be called `StrictHttpFirewall`.

**Exercise I — HTTP Log Privacy:** Send a synthetic URL with a query containing a canary string in staging. Verify Spring/WAF/APM events never record that raw query/string.

**Exercise J — Alerting:** Emit metrics by layer/reason/release/route group. Design thresholds detecting scanning vs integration bugs without raw IPs/tokens as Prometheus labels.

**Exercise K — Canary:** A new release causes normal login callbacks to return 400 while encoded traversal requests remain rejected. Define stop gates and a rollback without opening the firewall globally.

**Exercise L — Drift:** Give Pod A and Pod B different firewall policy revisions. Use synthetic probes to prove drift, then redeploy the right artifact/config through the pipeline.

**Exercise M — Incident Tabletop:** WAF 403s surge from scanning at the same time a Spring Security upgrade causes 400s on a valid checkout route. Establish triage order by evidence and user-flow impact.

**Exercise N — Defense in Depth:** Prove requests passing the firewall still go through CSRF/authentication/authorization, while rejected URLs create zero business side effects.

## 17. Deployment Checklist and Operational Principles

### 17.1. Checklist Before Marking PASS

| Category | PASS Criteria |
| --- | --- |
| **Right stack** | `StrictHttpFirewall` treated strictly as Servlet; Reactive has separate server/gateway policies |
| **`FilterChainProxy`** | Firewall policy actively used and `RequestRejectedHandler` wired and tested |
| **HTTP methods** | Allowed methods match business contract; `TRACE`/disallowed methods have negative tests |
| **Path validation** | Encoded separators, semicolons, traversals, and double-encoding cannot bypass matchers |
| **Security chains** | Cookie-auth/CSRF, Bearer-only, and management routes never cross-match |
| **Host/proxy** | Host routing and `X-Forwarded-*` through trusted edge cannot be spoofed |
| **CORS** | Valid `OPTIONS` preflight; no credentialed wildcards |
| **CSRF/authorization** | Unsafe POSTs missing CSRF or privilege produce zero side effects |
| **Telemetry** | Aggregate HTTP 400 separated from confirmed firewall rejections; WAF/connector sourced separately |
| **Privacy** | Zero raw URIs/headers/queries/bodies, Cookies, CSRF tokens, or JWTs logged |
| **Metrics** | Low-cardinality labels: layer/reason/path group/release/method class |
| **Servlet tests** | `StrictHttpFirewall` unit, handler, `MockMvc`, and real container checks |
| **Reactive tests** | `WebTestClient` + real HTTP server/gateway parser tests |
| **Browser/edge tests** | Public HTTPS, CORS, HSTS, session cookies, and CSP remain unaffected |
| **Canary** | Positive + negative probes, business SLOs, and stop/rollback gates |
| **Drift** | Artifact/BOM/config/edge policy revisions aligned |
| **Rollback** | Known-good app/config/gateway/frontend tuple recoverable |
| **Runbooks** | Assigned owners for WAF, Servlet, gateway, Reactive, and privacy incidents |

### 17.2. Twelve Core Principles

1. **`StrictHttpFirewall` on Servlet protects the request-matching boundary**, not as a general-purpose WAF.
2. **`RequestRejectedException` differs from aggregate HTTP 400/403**; label confirmed only with handler evidence.
3. **Firewall rejections typically occur before controllers**, so MVC route mapping or `ControllerAdvice` may never see the request.
4. **Browsers, gateways, containers, and Spring can interpret URLs differently**, so negative tests must traverse real layers.
5. **Never casually enable `setAllow*` flags or swap in a lax firewall** to quiet alerts; require a threat model and security review.
6. **Requests passing the firewall still require CSRF, authentication, authorization, and input validation.**
7. **CORS preflight is a separate layer**; failing `OPTIONS` does not prove POST was rejected by CSRF.
8. **WebFlux has no Servlet `StrictHttpFirewall`**; monitor Reactor Netty/gateways/`WebFilter`s at the right layer.
9. **Safe logs record only normalized categories**, never exception messages, raw URIs, Cookies, JWTs, or CSRF tokens.
10. **Metrics use bounded route groups, method classes, reasons, and releases**, never request IDs or raw IPs as labels.
11. **Canaries evaluate both negative security probes and user-flow success**, not rejection counts alone.
12. **Rollbacks must synchronize app, firewall policy, proxy/WAF, and client URL contracts**, then re-verify security matchers/CSRF/authz.

**Conclusion:** Monitoring firewall-rejected requests is a cycle of **pinpointing the rejecting layer → classifying reliable evidence → monitoring without leaking data → comparing against baselines and user flows → remediating without weakening defenses**. With `StrictHttpFirewall` on Servlet, parser/gateway layers on Reactive, and multi-tier tests, operations teams can catch path-normalization bypasses, curb false positives, and fix integration bugs while preserving CSRF, CORS, security headers, HSTS, and session protection.

## Official References and Supplementary Material

- [Spring Security 6.5 — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — RequestRejectedHandler](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/RequestRejectedHandler.html)
- [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
- [MDN — HTTP Overview](https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview)
