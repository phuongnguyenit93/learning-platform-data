# Relative Paths, Context Path, and Reverse Proxies

> **Chapter:** URLs and Navigation  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys using states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate with Spring MVC; and test and recover flows when errors occur. When deploying an application, a flow might work locally on a development machine yet generate broken links when placed under a context path, given a different servlet mapping, or routed behind a reverse proxy. This lesson helps you understand how browsers resolve paths, how Spring builds URLs from request context, and how to configure the application so public URLs match what the server sees.

## Objectives

After this lesson, you will be able to:

- Distinguish absolute URLs, relative paths, host-root-relative paths, and context-path-relative paths.
- Explain how context path, servlet mapping, and flow mapping are distinct parts of a URL.
- Build links and redirects that account for the context path in Spring MVC.
- Use URLs provided by Spring Web Flow to continue a flow execution.
- Describe how a reverse proxy modifies the scheme, host, port, or prefix of a public URL.
- Configure and verify forwarded headers under a trusted deployment model.
- Diagnose missing prefixes, wrong schemes, redirect loops, and static assets failing to load.

## 1. A URL Has Multiple Parts

The URL a user sees can be shaped by multiple layers: browser, reverse proxy, servlet container, Spring MVC, and Spring Web Flow. Before fixing a broken link, break the URL down into its parts.

Example public URL:

~~~text
https://booking.example.com/portal/booking/flow/start
~~~

Its components can be read as:

| Component | Example value | Meaning |
|---|---|---|
| Scheme | https | Protocol used by the browser. |
| Host | booking.example.com | Public domain name. |
| Port | HTTPS default | Public connection port; may be forwarded by proxy to a different internal port. |
| Context path | /portal | Application prefix in the servlet container if actually deployed under this context. |
| Servlet mapping | /booking/* or / | Path pattern matched by the servlet, depending on configuration. |
| Flow mapping | /flow/* or a specific mapping | Path portion used by the application to launch or continue flows. |
| Flow execution | execution info in URL or request | Identifier of the flow run that Spring Web Flow resumes. |

This is an illustrative breakdown. Exact structure depends on how the application maps `DispatcherServlet`, flow handlers, and how the reverse proxy forwards requests.

Three commonly confused concepts:

- **Context path** identifies the web application within the servlet container. In the Servlet API, the request provides this value via `getContextPath()`.
- **Servlet mapping** defines the URL pattern handled by a servlet, such as `/app/*` or `/`.
- **Flow mapping** defines the URL Spring Web Flow uses to receive flow launch or continuation requests. This mapping depends on the application's handler configuration.

The context path may be an empty string when deployed at the root context. Never assume the application always runs at `/` or always has a fixed prefix.

## 2. Absolute Paths and Relative Paths in the Browser

Browsers resolve paths based on the current URL and any `<base>` tag declared on the page. A single leading slash changes how the browser combines URLs.

Suppose the current page URL is:

~~~text
https://booking.example.com/portal/booking/step
~~~

Different values produce different results:

| Value in `href`/`src` | URL constructed by browser | Notes |
|---|---|---|
| `next` | https://booking.example.com/portal/booking/next | Relative to the current URL's directory. |
| `../summary` | https://booking.example.com/portal/summary | Moves up one path segment. |
| `/booking/next` | https://booking.example.com/booking/next | Starts from host root, dropping `/portal`. |
| `/portal/booking/next` | https://booking.example.com/portal/booking/next | Works in this example, but hardcodes the prefix. |
| `?tab=history` | https://booking.example.com/portal/booking/step?tab=history | Keeps path, replaces or adds query string. |
| `https://docs.example.net/help` | URL on another host | Absolute URL including scheme and host. |

A frequent pitfall is a path starting with `/`. That means the root of the host, not the root of the Spring application. When the application sits under `/portal`, a link `/booking/next` drops that prefix.

Relative paths also depend on a trailing `/` in the current URL. For example:

- On `/portal/booking/step`, a relative path `next` resolves to `/portal/booking/next`.
- On `/portal/booking/step/`, a relative path `next` resolves to `/portal/booking/step/next`.

An HTML `<base href="...">` tag can also change the base used for resolving relative URLs. When a link behaves differently across two pages, check both the current URL and any `<base>` tag in the rendered HTML.

### Avoid hardcoding the context path

Suppose local development runs at the root context while staging runs under `/portal`. A hardcoded link:

~~~html
<a href="/orders">Orders</a>
~~~

works at the root context yet points to the wrong location in staging. Paths should be generated relative to the application context.

With Thymeleaf, you can use URL expression syntax:

~~~html
<a th:href="@{/orders}">Orders</a>
<img th:src="@{/assets/logo.svg}" alt="Logo"/>
<form th:action="@{/orders/search}" method="get">
    <input name="keyword"/>
    <button type="submit">Search</button>
</form>
~~~

Thymeleaf's Spring MVC integration handles the context path when building URLs. You do not need to concatenate prefixes manually in each template.

With JSP, use JSTL URL tags or Spring URL tags to build context-aware paths. Avoid manually concatenating the context path into URLs in many places, as that easily creates duplicate or missing prefixes.

## 3. Context Path in Spring MVC

The servlet request provides the application's context path. In a controller, you can inspect these values when genuinely needed:

~~~java
@GetMapping("/debug/path")
@ResponseBody
public Map<String, String> inspectPath(HttpServletRequest request) {
    Map<String, String> result = new LinkedHashMap<>();
    result.put("contextPath", request.getContextPath());
    result.put("servletPath", request.getServletPath());
    result.put("requestURI", request.getRequestURI());
    return result;
}
~~~

For example, when deployed under context path `/portal`, a request to `/portal/debug/path` might yield:

~~~text
contextPath = /portal
servletPath = /debug/path
requestURI = /portal/debug/path
~~~

Exact results also depend on servlet mapping and container. Use these values to observe real requests rather than relying on a fixed value copied from another environment.

### Building URLs in controllers

When you need to construct a URL from the current context path, you can use `ServletUriComponentsBuilder`:

~~~java
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

String ordersUrl = ServletUriComponentsBuilder
    .fromCurrentContextPath()
    .path("/orders")
    .build()
    .toUriString();
~~~

This derives the base from the current request. If the request has been processed with trusted forwarded headers, the base can reflect the public scheme, host, and port. That depends on proxy configuration and the application's forwarded-header handling.

For internal redirects from Spring MVC, prefer view names like:

~~~java
@PostMapping("/orders")
public String createOrder() {
    // Call service to save order here.
    return "redirect:/orders";
}
~~~

Spring MVC resolves redirects relative to the application context. If a reverse proxy exposes a separate public prefix, configure forwarded request handling properly so generated redirect URLs reflect the external address.

Never concatenate host or scheme directly from an arbitrary header into a redirect URL. Untrusted host data can lead to open redirects or links pointing to attacker-controlled domains.

## 4. Spring Web Flow URLs

Spring Web Flow manages a flow run through a flow execution. After the flow begins, subsequent requests must continue the exact current execution. The flow continuation URL may contain an execution key or corresponding orchestration info per configuration.

In Spring Web Flow views, use the flow execution URL placed into the model by the framework—typically exposed as **`flowExecutionUrl`**—for form actions. Do not concatenate context path, flow mapping, and execution key as raw strings.

Example JSP form structure:

~~~jsp
<form method="post" action="FLOW_EXECUTION_URL_PROVIDED_BY_SPRING_WEB_FLOW">
    <input name="bookingDate" type="date"/>
    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="cancel">
        Cancel
    </button>
</form>
~~~

In an actual template, replace the illustrative placeholder in `action` with the **`flowExecutionUrl`** variable provided to the view by Spring Web Flow. Output syntax depends on JSP, Thymeleaf, or your view technology. Button event IDs must match transitions on the `view-state`.

Navigation links inside a flow should be built using Spring Web Flow's event and flow execution mechanism. Never construct a URL to an internal state as if that state were a standalone endpoint. The flow must receive the request alongside the active execution to preserve scopes, history, and navigation rules.

### Distinguishing flow launch URLs and continuation URLs

- **Launch URLs** are used to start a new flow. The application can map them via Spring MVC or `FlowHandlerMapping`.
- **Continuation URLs** are used once a flow already has an execution. The framework generates this URL so the next request attaches to the exact execution.
- **Termination or external redirect URLs** navigate after the flow completes. Targets can be controllers or other public addresses.

Never reuse a continuation URL of an ended or expired flow as a new launch URL. If a user opens an old bookmark, the application should handle the invalid execution according to the flow's recovery policy.

## 5. How Does a Reverse Proxy Alter Public URLs?

A reverse proxy sits in front of the application, receives requests from browsers, and forwards them to the application server. The proxy may terminate TLS, change the host, change the port, or add/strip a prefix.

Example:

~~~text
Browser
  https://example.com/portal/booking/flow
           |
           v
Reverse proxy
  receives /portal/booking/flow
  forwards to http://spring-app:8080/booking/flow
           |
           v
Spring application
  sees internal request /booking/flow
~~~

In this topology, the user accesses HTTPS and the `/portal` prefix, yet the backend application may only see HTTP and path `/booking/flow`. If the application builds redirects from internal request details without knowing the external address, it might return:

~~~text
http://spring-app:8080/booking/flow
~~~

or:

~~~text
https://example.com/booking/flow
~~~

Both can break in the browser, because public URLs must retain HTTPS and the `/portal` prefix.

Proxies commonly send forwarding metadata through headers:

| Header | Typical information conveyed |
|---|---|
| `Forwarded` | RFC-standardized header conveying host, proto, and forwarding attributes. |
| `X-Forwarded-Proto` | Scheme used by client to connect to proxy, e.g. `https`. |
| `X-Forwarded-Host` | Public host accessed by the client. |
| `X-Forwarded-Port` | Public port. |
| `X-Forwarded-Prefix` | Public prefix added or retained by proxy; common convention, not standardized in the RFC `Forwarded` header. |

Not every proxy sends all of these headers. Some setups keep the prefix in the path sent to the backend; others strip the prefix before forwarding. The application and proxy must agree on this representation.

### Two prefix-handling models

**Model A: proxy keeps the prefix when forwarding**

The browser sends `/portal/orders`; the proxy forwards the request still carrying `/portal/orders`. The application can be deployed under context path `/portal` or mapped accordingly.

**Model B: proxy strips the prefix before forwarding**

The browser sends `/portal/orders`; the proxy forwards `/orders` to an application running at the root context. The application needs to know the public prefix `/portal` to build accurate redirects and public URLs. Depending on Spring version and platform, prefix metadata may be handled via forwarded-header support or dedicated configuration. Do not assume every Servlet container and framework version automatically applies `X-Forwarded-Prefix`.

If the proxy adds a prefix without forwarding that metadata and the application is not configured to know it, server-generated URLs often lose `/portal`. If both the proxy and the application prepend the prefix, URLs can turn into `/portal/portal/orders`.

## 6. Configuring Forwarded Headers Safely

Spring supports forwarded headers so the application recognizes the client-facing address behind a proxy. Depending on the Spring Boot version, you can configure the forwarded-header strategy via:

~~~properties
server.forward-headers-strategy=framework
~~~

Exact values and detailed behavior depend on the Spring Boot version and deployment environment. Some platforms require the `native` strategy; traditional Servlet applications may configure `ForwardedHeaderFilter` or `ForwardedHeaderTransformer` per the framework version in use.

Before enabling it, clarify:

1. Which proxy is the trusted entry point.
2. Whether the proxy strips client-supplied forwarded headers and overwrites them with accurate values.
3. Whether the proxy preserves or strips prefixes before forwarding to the backend.
4. Which Spring Boot / Spring Framework version is running.
5. Which context path the application is deployed under.
6. What public URLs are expected for redirects, assets, links, and flow executions.

### Only trust forwarded headers from trusted proxies

Headers like `X-Forwarded-Host` and `X-Forwarded-Proto` can be spoofed by clients if requests reach the application directly or the proxy fails to sanitize headers. If the application trusts forged values, it can issue redirects to unwanted hosts, build broken URLs, or break security logic.

Proxy configuration should:

- Strip any forwarded headers sent externally by clients.
- Rewrite those headers using values determined by the proxy from the real connection.
- Restrict the backend so it only accepts requests through the proxy or a trusted internal network.
- Never allow clients to dictate the host, scheme, or prefix trusted by the application.

Never blindly enable forwarded-header processing if the backend remains directly reachable from untrusted networks.

## 7. Combining Context Path and Proxy Across Environments

Suppose there are three environments:

| Environment | URL accessed by user | What the application may see |
|---|---|---|
| Local | http://localhost:8080/ | Root context, no proxy. |
| Staging | https://staging.example.com/portal/ | Proxy may strip prefix before forwarding. |
| Production | https://app.example.com/customer/ | Proxy may keep prefix or map to application context path. |

Never maintain three sets of templates just to swap prefixes. Use your view technology's URL expressions, Spring's URL builders, and the flow execution URL provided by Spring Web Flow.

In application configuration, verify both sides:

- **Proxy side:** public path, rewrite rules, upstream path, forwarded headers, TLS termination, and host.
- **Application side:** context path, servlet mapping, flow mapping, forwarded-header strategy, session cookie path, and redirects.

If the application sets context path `/portal` while the proxy also prepends `/portal` in front of an app already configured for that prefix, paths may double up. If the app runs at root context and the proxy strips the prefix, `getContextPath()` returns an empty string; preserving the public prefix requires properly handling the forwarded prefix.

### Cookies and session path

Reverse proxies and context paths also affect cookie scope. If a session cookie has a `Path` that does not match the public prefix, the browser may fail to send the cookie on subsequent requests or send it to an unintended scope.

When deploying under a prefix, check:

- Does the session cookie set `Secure` when accessed over HTTPS?
- Does the cookie have `HttpOnly` and `SameSite` compatible with the login flow?
- Does the cookie `Path` match the public application path?
- Does the proxy rewrite cookie paths or domains?
- Does the flow execution continue across redirects and subsequent requests?

Do not tweak cookie paths to work around URL bugs before identifying the root cause. Session cookies and flow executions are related yet distinct mechanisms; both must work properly for multi-step flows to survive.

## 8. Static Assets and URLs in JavaScript

URLs for CSS, JavaScript, images, and `fetch` requests are also affected by context paths and reverse proxies.

Error-prone example:

~~~html
<link rel="stylesheet" href="/css/app.css"/>
<script src="/js/booking.js"></script>
<img src="/images/logo.svg" alt="Logo"/>
~~~

URLs beginning with `/` are resolved by the browser from the host root. When the application sits under `/portal`, they point outside the context path.

With Thymeleaf, generate context-aware URLs:

~~~html
<link rel="stylesheet" th:href="@{/css/app.css}"/>
<script th:src="@{/js/booking.js}"></script>
<img th:src="@{/images/logo.svg}" alt="Logo"/>
~~~

For JavaScript, render a base URL from a template or provide server-generated public config. Example:

~~~html
<div id="booking-config"
     data-api-base="/portal/api"></div>
~~~

JavaScript reads this attribute to call the API:

~~~javascript
const config = document.getElementById("booking-config");
const apiBase = config.dataset.apiBase;

fetch(apiBase + "/availability");
~~~

This illustrates the server supplying a base path. In a real application, `/portal/api` must be generated from the configured context path or public prefix rather than hardcoded identically for every environment. For requests using relative URLs, check the page URL and `<base>` tag to avoid malformed paths.

## 9. Diagnosing URL and Navigation Errors

When a URL breaks, compare four values: the URL requested by the browser, the path received by the proxy, the path forwarded by the proxy, and the URL generated in the application's response.

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Link works locally but drops prefix in staging | Used path starting with `/` or hardcoded root path | Inspect rendered HTML and switch to context-aware URL expressions. |
| URL has prefix duplicated twice | Proxy prepends prefix while app also adds prefix | Check rewrite rules, context path, and forwarded prefix. |
| Redirect returns HTTP even though client uses HTTPS | App does not receive `Forwarded` or `X-Forwarded-Proto` | Check TLS termination and forwarded-header strategy. |
| Redirect points to internal hostname | App uses upstream request's host | Check `Forwarded`/`X-Forwarded-Host` and trusted proxy config. |
| Static asset returns 404 | Asset URL starts from host root or wrong prefix | Inspect rendered `src`/`href` and proxy-forwarded path. |
| Flow loses execution after navigation | Form action skips `flowExecutionUrl` or session cookie not sent | Check form `action`, event id, cookies, and flow execution key. |
| Refresh or Back produces stale URL | Browser holds old execution URL or flow expired | Check execution lifecycle and recovery policy. |
| Only fails when accessed through proxy | Inconsistent proxy path rewriting or forwarded headers | Compare external requests against backend requests. |

### Step-by-step investigation procedure

1. Copy the public URL from the browser's address bar.
2. In Network, select the failing request and note Request URL, status, redirect `Location`, and relevant cookies.
3. Inspect the rendered HTML to verify whether `href`, `src`, and `action` include the context path or public prefix.
4. Record the path forwarded by the reverse proxy to the backend.
5. In the application, temporarily log `getContextPath()`, `getServletPath()`, and `getRequestURI()` in a test environment.
6. Inspect forwarded headers after proxy normalization.
7. Verify redirect URLs and flow execution URLs use the expected host, scheme, prefix, and session.

Never write raw session cookie values or full flow execution keys into shared logs. Log only what is needed for diagnostics while masking or omitting session identifiers.

## 10. Pre-Deployment Checklist

- [ ] Internal links are generated relative to the context path.
- [ ] Environment prefixes are never hardcoded in templates or JavaScript.
- [ ] Context path, servlet mapping, and flow mapping are clearly distinguished.
- [ ] Spring Web Flow forms use the flow execution URL provided by the framework.
- [ ] Form event IDs match transitions in the flow definition.
- [ ] Internal redirects are built through Spring MVC mechanisms.
- [ ] Proxy and application agree on keeping or stripping the public prefix.
- [ ] Forwarded headers are rewritten by a trusted proxy and processed appropriately for the framework version.
- [ ] Backend rejects/ignores arbitrary client-supplied forwarded headers.
- [ ] Scheme, host, and port in redirects reflect the public URL.
- [ ] CSS, JavaScript, images, and fetch APIs work under the context path.
- [ ] Session cookies have appropriate `Path` and security attributes.
- [ ] Flow executions are tested across multiple requests, redirects, Refresh, and Back.
- [ ] Tested under both root context and a prefixed context if multiple deployment modes are supported.

## Conclusion

Relative paths are resolved by the browser against the current URL; context paths locate the application within the servlet container; reverse proxies can alter the scheme, host, port, or prefix seen by the application. Generate URLs through Spring MVC and Spring Web Flow mechanisms, align rewrite rules with the proxy, process forwarded headers only from trusted sources, and verify URLs on both the browser and backend. When these layers stay aligned, flow executions, redirects, and static assets behave consistently across local, staging, and production.
