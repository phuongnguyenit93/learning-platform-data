# Mapper and the Routing Process to the Application

When an HTTP request arrives at Apache Tomcat, the container must determine which virtual host, which web application, and which Servlet will handle it. The **Mapper** component maps host information and request paths to the corresponding container objects. The routing result typically traverses three tiers: `Host` → `Context` → `Wrapper`.

Understanding Mapper explains why a request reaches the right server yet receives `404`, why a URL hits a different Servlet than expected, or why static requests are served by `DefaultServlet`. Distinguish Tomcat's Mapper from routing mechanisms inside frameworks like Spring MVC: Tomcat selects the application and Servlet first; the framework then selects the controller or handler inside that Servlet.

## 1. Where Does Mapper Sit in Tomcat's Architecture?

Tomcat accepts requests through a Connector. Coyote's protocol-handling layer passes the parsed request into Catalina. During processing, Mapper looks up the container structure to find the matching Host, Context, and Wrapper. Afterward, the request traverses the associated Pipelines/Valves and Filter chain before reaching the Servlet's processing method.

```mermaid
flowchart TD
    C[Client / Reverse proxy] --> CN[Connector - Coyote]
    CN --> R[Parsed request]
    R --> M[Mapper]
    M --> H[Matching Host]
    H --> CT[Matching Context]
    CT --> W[Matching Wrapper / Servlet]
    W --> VP[Engine, Host, Context, Wrapper Valve]
    VP --> F[Web application Filter chain]
    F --> S[Servlet service / doGet / doPost]
    S --> RS[Response]
```

Mapper neither executes the application's HTTP business logic nor invokes controllers. It answers the question: **Which Host, Context, and Wrapper does this request belong to?** Once a target is chosen, the container processes the applicable Valves and Filters and then invokes the Servlet.

In Tomcat, `MapperListener` listens to lifecycle events from Engine, Host, Context, and Wrapper to update the mapping structure. Consequently, when deploying or undeploying an application, the corresponding paths are added to or removed from Tomcat's mapping tables.

## 2. Three Routing Tiers: Host, Context, and Wrapper

### 2.1. Selecting Host

An Engine can manage multiple virtual Hosts. Mapper uses the request's server name to locate the matching Host. With HTTP/1.1, this information usually comes from the `Host` header; with HTTP/2, the request's authority fulfills the corresponding role. A Host can declare its primary name via `name` and additional names via `Alias`.

Abbreviated configuration example:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com" appBase="shop-apps">
        <Alias>www.shop.example.com</Alias>
    </Host>

    <Host name="admin.example.com" appBase="admin-apps" />
</Engine>
```

A request with Host `www.shop.example.com` can be routed to Host `shop.example.com` thanks to the Alias. A request whose name matches no Host can be routed to the Engine's `defaultHost`. Configure `defaultHost` intentionally; do not allow an unintended default Host to accidentally serve content for arbitrary domain names.

TLS SNI and HTTP Host/authority are related yet serve distinct purposes. SNI is sent during the TLS handshake so the server can select the matching certificate before HTTP exchange begins. After the TLS connection is established, `Host` or `:authority` is used to route the HTTP request. If a proxy forwards the wrong host or SNI/Host settings are inconsistent, the client may see the right certificate while the request lands on a different website, or vice versa.

### 2.2. Selecting Context

`Context` represents a web application deployed inside a Host. Each Context has a context path, for example:

| Application | Context path | Example URL |
|---|---|---|
| ROOT | empty string | `/` or `/products` |
| Shop | `/shop` | `/shop/cart` |
| Admin | `/admin` | `/admin/users` |
| API | `/api` | `/api/orders/42` |

When multiple Contexts exist, Tomcat selects the context path with the longest match against the request path. Matching respects segment boundaries, avoiding treating `/shopper` as belonging to Context `/shop`. For example, with Context `/shop` and `/shop/internal`, request `/shop/internal/report` routes to Context `/shop/internal`; request `/shop/cart` belongs to Context `/shop`.

The ROOT Context has an empty context path, serving as the fallback application for paths that do not match a specifically named Context within that Host. WAR names or Context configuration typically determine the context path in automatic deployment: WAR `shop.war` usually creates Context `/shop`, while `ROOT.war` creates the ROOT Context. If a Context is configured with a separate descriptor, check the actual context path instead of inferring solely from the WAR filename.

The context path is the leading segment of the URL path used to identify the application. It is not the servlet mapping. For example, `/shop` identifies the Shop application; the remaining `/api/orders` portion is then evaluated to select a Servlet inside that application.

### 2.3. Selecting Wrapper and Servlet

In Catalina, `Wrapper` is the container object representing a specific Servlet. A Context usually contains multiple Wrappers. Servlet mappings are declared via `web.xml`, the `@WebServlet` annotation, or programmatic API registration during application initialization.

Example `web.xml`:

```xml
<servlet>
    <servlet-name>OrderServlet</servlet-name>
    <servlet-class>com.example.web.OrderServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>OrderServlet</servlet-name>
    <url-pattern>/api/orders/*</url-pattern>
</servlet-mapping>
```

Or declared via annotation:

```java
@WebServlet("/api/orders/*")
public class OrderServlet extends HttpServlet {
    // Handle requests for URLs matching the mapping
}
```

Within a single Context, the Servlet specification defines the precedence order when matching URL patterns:

1. **Exact match:** an exact pattern such as `/health`.
2. **Longest path-prefix match:** a pattern like `/api/*`; the longest matching prefix wins.
3. **Extension match:** a pattern like `*.jsp` or `*.do`.
4. **Default mapping:** the `/` pattern, handling requests not matched by any more specific mapping.

In addition to those groups, the empty string pattern `""` maps requests directly to the context root. Distinguish `""` from `/`: `""` is the special mapping for the root of the Context; `/` is the default mapping for remaining unmatched paths.

Suppose the following mappings exist:

| URL pattern | Servlet | Example Request | Result |
|---|---|---|---|
| `/health` | HealthServlet | `/shop/health` | Exact match |
| `/api/*` | ApiServlet | `/shop/api/orders/42` | Path-prefix match |
| `*.jsp` | JspServlet | `/shop/views/order.jsp` | Extension match |
| `/` | DefaultServlet | `/shop/assets/logo.png` | Default mapping |

If multiple path mappings match, the more specific prefix wins. For instance, if `/api/*` and `/api/admin/*` coexist, `/api/admin/users` hits the `/api/admin/*` mapping. Exact match has higher precedence than path mapping; path mapping has higher precedence than extension mapping; extension mapping has higher precedence than default mapping.

Tomcat normally uses `DefaultServlet` to serve static resources inside a web application and uses the JSP servlet for JSP paths when configured. If a custom `/` mapping is declared in the application, it can override default request handling; evaluate carefully so you do not inadvertently lose static resource serving.

## 3. End-to-End Request Routing Example

Suppose Tomcat has Host `shop.example.com`, Context `/shop`, and the application declares:

- `/health` → `HealthServlet`
- `/api/*` → `ApiServlet`
- `*.jsp` → `JspServlet`
- `/` → `DefaultServlet`

The client sends:

```http
GET /shop/api/orders/42?expand=items HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Mapper proceeds in this general sequence:

1. Extracts hostname `shop.example.com` from the request and finds the matching Host.
2. Inside that Host, finds the Context with the longest matching context path; `/shop` is chosen.
3. Strips the context path from the path used for servlet mapping. The remaining path is `/api/orders/42`.
4. Matches against the Context's URL patterns; `/api/*` matches and maps to the Wrapper for `ApiServlet`.
5. The container executes Valves and Filters applicable to the request, then calls the Servlet.
6. The Servlet executes business logic and produces a response; Tomcat passes the response back to the Connector to send to the client.

The query string `expand=items` does not participate in selecting the Context or Servlet URL pattern. The Servlet can read it via `request.getQueryString()` or `request.getParameter("expand")` when parameters are parsed accordingly.

```mermaid
flowchart LR
    A[shop.example.com] --> B[Host shop.example.com]
    B --> C[Context /shop]
    C --> D[Remaining path /api/orders/42]
    D --> E[Pattern /api/*]
    E --> F[Wrapper ApiServlet]
```

## 4. Relationship Between URL, Context Path, and Servlet Path

The Servlet API provides several methods to inspect routing results. Do not treat them as interchangeable ways of writing the same URL.

For the request:

```text
GET /shop/api/orders/42?expand=items
```

with mapping `/api/*` inside Context `/shop`, typical values are:

| Method | Value | Meaning |
|---|---|---|
| `getRequestURI()` | `/shop/api/orders/42` | Request URI, excluding query string |
| `getContextPath()` | `/shop` | Path of the application |
| `getServletPath()` | `/api` | Portion matching the servlet path mapping |
| `getPathInfo()` | `/orders/42` | Remaining portion after the path mapping |
| `getQueryString()` | `expand=items` | Raw query string |
| `mapping.getServletName()` | `ApiServlet` | Selected Servlet name from `HttpServletMapping` |

With an exact mapping like `/health`, `getServletPath()` is typically `/health` and `getPathInfo()` is `null`. With extension mapping, `servletPath` usually contains the requested path and `pathInfo` is `null`. Verify exact values against your mapping and Servlet API version.

From Servlet 4.0 onward, `HttpServletRequest.getHttpServletMapping()` exposes details about the chosen mapping such as pattern, match value, Servlet name, and match type (`EXACT`, `PATH`, `EXTENSION`, `DEFAULT`, `CONTEXT_ROOT`). This is a valuable tool when confirming which rule a request matched. Note that `getServletName()` is a method on `HttpServletMapping`, not directly on `HttpServletRequest`.

Example logging mapping info in a Servlet:

```java
var mapping = request.getHttpServletMapping();

log.info("uri={}, context={}, servletPath={}, pathInfo={}, servlet={}, pattern={}, match={}",
        request.getRequestURI(),
        request.getContextPath(),
        request.getServletPath(),
        request.getPathInfo(),
        mapping.getServletName(),
        mapping.getPattern(),
        mapping.getMappingMatch());
```

This API is available in Servlet 4.0 and later. On Tomcat versions using older Servlet APIs, you can log URI, context path, servlet path, and path info for investigation, though `HttpServletMapping` is unavailable.

## 5. Mapper, Valve, and Filter Perform Different Jobs

Three components frequently appear near one another in the request flow, yet they do not replace each other:

| Component | Scope | Role |
|---|---|---|
| Mapper | Tomcat Container | Selects Host, Context, and Wrapper from request info |
| Valve | Engine, Host, Context, or Wrapper Pipeline | Intercepts, observes, or augments container-level processing |
| Filter | Inside web application | Wraps request/response before or after Servlet by URL/Servlet name and dispatcher type |

Mapper answers which Servlet a request will reach. Valve can write access logs, check IPs, perform container-level auth, or enforce shared policies. Filter usually handles application auth, CORS, encoding, logging, tracing, or response compression. The Filter chain is built from filter mapping declarations and dispatcher types; Filter is not a tier in the Host → Context → Wrapper tree.

Dispatcher type also dictates which Filters run. `REQUEST` applies to the initial request; `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC` apply to the respective dispatch types. When securing resources, verify whether forward, error, and async flows are protected according to policy rather than testing only direct browser requests.

## 6. Tomcat Mapper vs. Framework HandlerMapping

The word "mapping" also appears in web frameworks. The following two routing levels have distinct scopes:

```mermaid
flowchart TD
    R[HTTP request] --> TM[Tomcat Mapper]
    TM --> W[Wrapper for DispatcherServlet]
    W --> SM[Spring MVC HandlerMapping]
    SM --> H[Controller method / Handler]
    H --> OUT[Response]
```

For example, a Spring MVC application may have only one `DispatcherServlet` mapped to `/`. Tomcat Mapper selects the application's Context and the Wrapper for `DispatcherServlet`. Then Spring MVC reads routes like `/api/orders/{id}` and chooses the matching controller method. If Tomcat fails to find the Context or Wrapper, the request can fail before Spring MVC is ever invoked.

Therefore, pinpoint the right layer when investigating:

- Tomcat returns `404` before the request enters the application: check Host, Context path, deployment, and servlet mapping.
- `DispatcherServlet` received the request yet Spring returns `404`: check `@RequestMapping`, HTTP method, path, active profiles, or component scan config.
- Spring selected the controller yet business logic returns an error: inspect application logic and dependencies.

Do not use the term "Tomcat Mapper" to refer to Spring's controller lookup mechanism, or vice versa.

## 7. Factors That Alter Routing Outcomes

### 7.1. Reverse proxy and path rewriting

A reverse proxy can modify the host, scheme, or path before the request reaches Tomcat. For example, a client calls `/store/api/orders`, and the proxy strips `/store` and forwards `/shop/api/orders`. Mapper only sees the request received by the backend Connector. When diagnosing, compare the client-facing URL, proxy rewrite rules, and the actual request URI arriving at Tomcat.

If the proxy forwards an internal Host instead of the public Host, Tomcat may select the wrong virtual Host or the application may generate incorrect redirects. Proxy configurations must be consistent regarding Host/authority and forwarded headers; trust these headers only from controlled proxies.

### 7.2. Path normalization and encoding

Paths may contain percent-encoding, dots, slashes, or Unicode characters. The proxy, Connector, and application must interpret them consistently. Unusual paths such as `..` segments, encoded slashes `%2F`, backslashes, or invalid encodings can be rejected or handled according to Connector settings. Avoid decoding URIs multiple times inside Filters or applications, as doing so can create discrepancies between the path checked for security and the final resource accessed.

Do not build access controls based on custom URL string comparisons when containers and frameworks provide standard path/mapping APIs. In particular, authorization checks must operate on normalized resources and remain consistent with routing rules.

### 7.3. Deploy, undeploy, and multiple Context versions

When an application is deployed, Tomcat registers the Context and its Wrappers along with their URL patterns. On undeploy, the corresponding mappings are removed. If the Context has not started cleanly, the Host or Context path may exist in configuration yet requests will not be processed as expected; inspect deployment logs and Context status.

Tomcat supports parallel deployment for application versions sharing a context path, typically distinguished by version suffixes in the WAR filename. Selecting the Context version follows specific rules involving sessions and deployment versions. When using this feature, monitor version and session policies rather than assuming two Contexts with the same context path are independent apps picked at random.

## 8. Configuration and Routing Verification Example

Suppose the deployment layout is:

```text
CATALINA_BASE/
└── webapps/
    ├── ROOT.war       -> ROOT Context
    ├── shop.war       -> Context /shop
    └── admin.war      -> Context /admin

Inside the shop application:
    /health            -> HealthServlet
    /api/*             -> ApiServlet
    *.jsp              -> JspServlet
    /                  -> DefaultServlet
```

Sample requests and expected targets:

| Request | Host | Context | Wrapper |
|---|---|---|---|
| `GET /` | Host selected by Host header | ROOT | `DefaultServlet` or matching root mapping |
| `GET /shop/health` | shop Host | `/shop` | `HealthServlet` |
| `GET /shop/api/orders/42` | shop Host | `/shop` | `ApiServlet` |
| `GET /shop/views/report.jsp` | shop Host | `/shop` | `JspServlet` |
| `GET /admin/users` | admin Host | `/admin` | Mapped servlet in admin application |

Check Host and response status with curl:

```bash
curl -i https://shop.example.com/shop/health
```

If DNS does not yet point to the Tomcat machine and you need to test a specific IP, use `--resolve` to preserve Host and SNI according to the hostname:

```bash
curl -i --resolve shop.example.com:443:192.0.2.25 \
  https://shop.example.com/shop/api/orders/42
```

Do not use an IP address directly in the URL when testing hostname-based virtual hosting, because doing so alters Host/authority and SNI compared to production requests.

## 9. Troubleshooting Routing Errors

| Symptom | Points to Check | Resolution Path |
|---|---|---|
| Request hits wrong website | Host header, Alias, Engine `defaultHost`, proxy host rewrite | Inspect Host/authority from client to Connector and Host config |
| `404` for the entire application | Context not deployed, wrong Context path, app startup failure | Inspect deployment logs, Context status, and actual URL |
| Only one endpoint returns `404` | Wrong servlet mapping, wrong path, case mismatch, or framework route mismatch | Log `getRequestURI`, context path, servlet path, path info, and mapping |
| Request hits wrong Servlet | Exact/path/extension/default mappings have different precedence | Cross-check all URL patterns in Context against precedence rules |
| Static assets fail to load | `DefaultServlet` mapping overridden, wrong resource path, or file permissions | Check `/` mapping, resource placement, and application config |
| `405 Method Not Allowed` | Servlet or framework does not support HTTP method | Check `doGet`, `doPost`, `Allow`, and framework routes |
| Fails only through proxy | Path rewrite, Host, forwarded headers, or encoding | Compare request URI and Host before and after proxy |
| Errors on paths with `%2F` or special characters | Normalization/decoding mismatch between proxy and Connector | Check encoded path policy; reject ambiguous paths |
| Old mapping still active after deploy | Context version, proxy caching, or request hitting another node | Check deployment status and which backend actually received the request |

When investigating, record at a minimum:

- Host/authority received by Tomcat.
- Request URI, context path, servlet path, path info.
- Servlet name and mapping info if supported by the Servlet API.
- Selected Context and Host, plus deployment status.
- HTTP method, status, request ID, and backend node handling the request.

Never log tokens, Cookies, or personal data. When access logs are enabled, fields such as virtual host, request line, URI, query string, status, processing time, and node name can be included to compare across backends. Proxy and Tomcat logs should share a correlation ID to trace a single request end-to-end.

## 10. Checklist When a URL Does Not Reach the Right Servlet

1. Confirm the client invokes the right scheme, hostname, port, path, and method.
2. Confirm DNS/TLS/SNI and `Host` or `:authority` match the intended virtual Host.
3. Check whether a reverse proxy rewrites Host or path; verify the actual request URI Tomcat receives.
4. Confirm the Host exists or the request is handled by the expected `defaultHost`.
5. Confirm the Context is deployed, the context path is accurate, and the application started cleanly.
6. List servlet mappings and apply the precedence order: exact → longest path-prefix → extension → default.
7. Check whether Filters, Valves, security constraints, or dispatcher types block or redirect the request.
8. If the application uses a framework, inspect framework routes/controllers after confirming the request reached the right Servlet.
9. Correlate access logs, application logs, and proxy logs using a request ID.

## Conclusion

Mapper is Tomcat's routing layer, mapping requests to Host, Context, and Wrapper based on hostname, context path, and servlet URL patterns. That lookup determines the application and Servlet receiving the request; Valves and Filters apply processing within their respective scopes, while a framework may perform further routing to controllers inside the Servlet. When debugging, verify Host, Context, Wrapper, and finally framework routes in order to pinpoint the exact failing layer.
