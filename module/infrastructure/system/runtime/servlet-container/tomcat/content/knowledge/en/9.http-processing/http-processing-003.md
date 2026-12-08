# Selecting Host, Context, and Wrapper via Mapper

When an HTTP request arrives at Apache Tomcat, the container must determine which website, which web application, and which Servlet should handle that URL. Tomcat performs this routing through the **Mapper**: selecting the Host from the hostname, selecting the Context from the application path, and then selecting the Wrapper from the servlet mapping.

These three steps happen in order. Understanding how the Mapper selects each component lets you explain why two domains using the same URL path hit different applications, why a request returns 404 even though the WAR is deployed, or why a URL goes to `DefaultServlet` instead of a business Servlet.

## 1. Host, Context, and Wrapper Are the Three Routing Levels

In Catalina, the container hierarchy involved in routing looks like this:

```text
Engine
├── Host: shop.example.com
│   ├── Context: (ROOT, empty path)
│   │   ├── Wrapper: DefaultServlet
│   │   └── Wrapper: HealthServlet
│   └── Context: /store
│       ├── Wrapper: ProductServlet
│       └── Wrapper: OrderServlet
└── Host: admin.example.com
    └── Context: (ROOT, empty path)
        ├── Wrapper: AdminServlet
        └── Wrapper: DefaultServlet
```

| Component | Represents | Question the Mapper answers |
|---|---|---|
| Engine | Group of virtual hosts for a Service | Which Host does the request belong to? |
| Host | A website or virtual host name | Which host name matches the request? |
| Context | A web application within a Host | Which application does the URL path belong to? |
| Wrapper | A Servlet within a Context | Which servlet mapping matches the remaining path? |

A Host can contain multiple Contexts. A Context can contain multiple Wrappers. Thus, the same Host can serve `/`, `/store`, and `/reports`, and each Context can have many Servlet mappings.

A Wrapper is the container component wrapping a Servlet, managing the Servlet's configuration and lifecycle. The Mapper selects the matching Wrapper; afterwards, the pipeline and filter chain run their processing steps to invoke the Servlet.

## 2. Where Does Mapper Sit in the HTTP Processing Flow?

In Tomcat, the Mapper belongs to Catalina and cooperates with Coyote through `CoyoteAdapter`. Once the Connector accepts and parses the request, the Adapter uses the hostname and path information to ask the Mapper to resolve the Host, Context, and Wrapper.

High-level flow:

```mermaid
flowchart TD
    A[Client sends HTTP request] --> B[Connector / Coyote parses request]
    B --> C[CoyoteAdapter prepares mapping]
    C --> D[Mapper selects Host by hostname]
    D --> E[Mapper selects Context by URL path]
    E --> F[Mapper selects Wrapper by servlet mapping]
    F --> G[Container pipeline and Valves]
    G --> H[Filter chain]
    H --> I[Wrapper invokes Servlet]
    I --> J[Servlet generates response]
```

In real deployments, steps such as welcome-file processing, redirects, async dispatches, forwards, or error dispatches can cause the container to continue processing or re-map the request. The diagram shows the basic path of an initial request.

The Mapper does not execute business logic. It determines the target inside the container tree so Catalina can continue processing the request.

## 3. Step 1: Selecting the Host from the Hostname

In HTTP/1.1, the hostname usually comes from the `Host` header. In HTTP/2, the equivalent information is in the `:authority` pseudo-header. Tomcat uses the parsed server name from the request to locate a matching Host inside the Engine.

For example, suppose two domain names point to the same Tomcat IP:

- `shop.example.com`
- `admin.example.com`

The Engine can declare two Hosts:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com" appBase="webapps/shop">
        <Alias>www.shop.example.com</Alias>
    </Host>

    <Host name="admin.example.com" appBase="webapps/admin">
    </Host>
</Engine>
```

When a request carries hostname `www.shop.example.com`, Tomcat matches the alias and selects Host `shop.example.com`. A request with hostname `admin.example.com` is routed to the admin Host.

### Alias and defaultHost

- `name` is the primary name of the Host.
- `Alias` is an additional hostname pointing to the same Host.
- `defaultHost` on the Engine specifies the fallback Host when no matching hostname is found.

An Alias does not create a new Host or Context. If two hostnames are aliases of the same Host, they share the Contexts deployed under that Host.

If the hostname matches no Host or Alias, the Engine may select `defaultHost`. Therefore, `defaultHost` should be configured intentionally. Do not make a sensitive admin application the default destination for unknown hostnames.

Hostnames are case-insensitive per DNS naming rules. Host matching therefore differs from servlet URL patterns, which are case-sensitive.

### Host Header and TLS SNI Are Separate

With HTTPS, the client can send SNI during the TLS handshake so the server selects the matching certificate before any HTTP request is transmitted. Once TLS is established, the HTTP `Host` header or `:authority` is used to route the request to a Host inside Tomcat.

SNI does not replace the `Host` header. A valid TLS certificate does not guarantee the request will route to the expected Context. If TLS terminates at a reverse proxy, Tomcat only sees the hostname forwarded by the proxy in the HTTP request; the proxy must preserve or set `Host` according to your design.

## 4. Step 2: Selecting the Context by URL Path

After selecting the Host, the Mapper identifies the matching Context based on the request path. The context path is the prefix identifying a web application's location within the Host.

For example, Host `shop.example.com` has:

| Deployed artifact | Context path | Example URL |
|---|---|---|
| `ROOT.war` | `/` (empty context path in the API) | `https://shop.example.com/` |
| `store.war` | `/store` | `https://shop.example.com/store/products` |
| `reports.war` | `/reports` | `https://shop.example.com/reports/monthly` |

If multiple context paths could match, Tomcat selects the Context with the longest matching path along path boundaries. For example:

- `/store` matches `/store/products`.
- `/store/admin` matches `/store/admin/users` and is more specific than `/store`.
- Context `/store` must not match `/storefront`; path boundaries must be respected.

The ROOT Context has an empty context path and serves as the Host's root application. If no specific context path matches, the ROOT Context receives the request.

Example Host with multiple applications:

```text
Host: shop.example.com
├── ROOT.war       -> /
├── store.war      -> /store
└── reports.war    -> /reports
```

The request `/store/products/42` first selects Context `/store`. The remaining path portion is used in the Wrapper selection step inside that Context.

### Context Path Is Not Servlet Path

Servlet API methods reflect different parts of the URL:

- `getRequestURI()`: the request URI path, excluding the query string.
- `getContextPath()`: the path identifying the web application; ROOT Context returns an empty string.
- `getServletPath()`: the portion of the path mapped to the Servlet.
- `getPathInfo()`: extra path information after the servlet path for applicable mappings; may be `null`.

Suppose Context `/store` has a Servlet mapped to `/products/*`. For the request:

```text
GET /store/products/42?view=full
```

Typical values are:

| API | Value |
|---|---|
| `getRequestURI()` | `/store/products/42` |
| `getContextPath()` | `/store` |
| `getServletPath()` | `/products` |
| `getPathInfo()` | `/42` |
| `getQueryString()` | `view=full` |

The query string does not participate in selecting the Context or Wrapper. It carries application parameters after the `?`.

## 5. Step 3: Selecting the Wrapper by Servlet Mapping

After selecting the Context, the Mapper locates the Servlet based on URL patterns declared via `web.xml`, annotations, or programmatic registration.

Example:

```xml
<servlet>
    <servlet-name>ProductServlet</servlet-name>
    <servlet-class>com.example.store.ProductServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>ProductServlet</servlet-name>
    <url-pattern>/products/*</url-pattern>
</servlet-mapping>
```

Equivalent annotation declaration:

```java
@WebServlet(urlPatterns = "/products/*")
public class ProductServlet extends HttpServlet {
    // Handle product requests
}
```

Tomcat creates or manages a Wrapper for the Servlet and registers its mappings in the Context. When a request arrives, the Mapper picks the Wrapper with the matching pattern.

### Servlet Mapping Precedence Order

According to Servlet mapping rules, Servlet selection follows this precedence order:

1. **Exact match:** exact URL pattern match.
2. **Longest path-prefix match:** `/path/*` pattern with the longest matching prefix.
3. **Extension match:** `*.jsp` or `*.do` pattern matching the file extension.
4. **Default servlet:** `/` pattern handles requests when no more specific mapping matches.

Suppose Context `/store` has these mappings:

| Servlet | Pattern |
|---|---|
| `ProductDetailServlet` | `/products/detail` |
| `ProductServlet` | `/products/*` |
| `JspServlet` | `*.jsp` |
| `DefaultServlet` | `/` |

For corresponding requests:

| Request path within Context | Selected Wrapper |
|---|---|
| `/products/detail` | `ProductDetailServlet` (exact match) |
| `/products/42` | `ProductServlet` (path-prefix match) |
| `/pages/help.jsp` | `JspServlet` (extension match) |
| `/assets/site.css` | `DefaultServlet` if no more specific mapping exists |

If multiple path-prefix patterns match, the more specific pattern wins. For example, `/products/admin/*` is more specific than `/products/*`.

Mapping `/` is the default servlet mapping, distinct from `/*`. Pattern `/*` is a broad path mapping that captures nearly every path in the Context, preventing extension mappings or default static resource behavior from being selected as expected. Use `/*` cautiously for custom Servlets.

## 6. Walking Through All Three Mapping Steps

Suppose Tomcat's Engine has:

- Host `shop.example.com`
- Host `admin.example.com`

Under the shop Host is Context `/store`, containing `ProductServlet` mapped to `/products/*`.

A client sends:

```http
GET /store/products/42 HTTP/1.1
Host: shop.example.com
```

The Mapper performs:

1. Reads hostname `shop.example.com`, selects the shop Host.
2. Reads path `/store/products/42`, selects Context `/store`.
3. Strips the Context path from the path used for Servlet mapping, leaving `/products/42`.
4. Matches servlet mappings and selects the Wrapper for `ProductServlet`.
5. Catalina runs the pipeline and Filter chain, and the Wrapper invokes the Servlet.

If the same path is sent to `admin.example.com`, the Mapper selects the admin Host first. Context and Wrapper lookup then occur within the admin Host's container tree, so the outcome can be completely different.

## 7. Welcome Files and DefaultServlet

Not every request matches an explicit Servlet mapping. Tomcat must also handle directory requests, welcome files, and static content.

Suppose an application has:

```text
webapps/store/
├── index.html
├── assets/
│   └── site.css
└── WEB-INF/
    └── web.xml
```

If a client requests `/store/`, the container checks the configured welcome file list, such as `index.html` or `index.jsp`. A welcome file may map further to `DefaultServlet` or the JSP Servlet depending on file type and application configuration.

`DefaultServlet` typically serves static resources in a web application. Do not disable or replace it without understanding the impact on static assets, welcome files, and unmapped URLs.

To change welcome file ordering, declare it in `web.xml`:

```xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
```

Welcome file handling is an additional step around mapping. Therefore, when a directory URL does not invoke the expected Servlet, check both the welcome-file list and servlet mappings.

## 8. Parallel Deployment and Context Versions

Tomcat supports parallel deployment of multiple versions of the same Context application by encoding a version in the artifact name using the `##` convention.

Example:

```text
webapps/
├── shop##2026-10.war
└── shop##2026-11.war
```

Both artifacts share context path `/shop` but carry different versions. Tomcat can keep multiple versions active concurrently during rollout. Version selection interacts with sessions: existing sessions continue being served by the version they belong to, while new sessions are routed to the latest version per parallel deployment rules.

This helps with low-disruption rollouts, though you must consider session compatibility, shared data structures, and when to undeploy old versions. If sessions are incompatible across versions, keeping the old version active for existing sessions prevents user errors.

Parallel deployment does not mean Context versions receive requests randomly. Manage artifact names, sessions, and undeployment according to the documentation for your Tomcat version.

## 9. Mapper Updates When Hosts or Contexts Change

The list of Hosts, Contexts, and Wrappers is not a static structure read only at Tomcat startup. When applications are deployed, reloaded, or undeployed, Catalina updates container metadata and the Mapper must reflect those changes.

In Tomcat's architecture, `MapperListener` listens to container lifecycle events and updates the routing tables accordingly. When a Host or Context is added or removed, the mapping tables are updated so new requests route to the active structure.

This explains several operational behaviors:

- A WAR copied into `appBase` that has not yet deployed will not appear in mappings.
- Once a Context is undeployed, new requests are no longer routed to that Context.
- Reloading an application can change Wrappers or Servlet mapping configurations.
- If `autoDeploy` is disabled, file changes in `appBase` are not automatically deployed immediately.

When troubleshooting, verify deployment status and Host/Context logs rather than just checking whether a WAR file exists on disk.

## 10. Distinguishing Mapping from Filters, Valves, and Security Constraints

The Mapper selects the Host, Context, and Wrapper. Subsequent components process the request within their own scopes:

- **Valve:** runs inside the Engine, Host, or Context pipeline; can write access logs, check client IPs, authenticate, or enforce container policies.
- **Filter:** runs in the application's filter chain matching its declared URL patterns and `DispatcherType`s.
- **Servlet:** processes the request after the Wrapper is selected.
- **Security constraint:** enforces URL and HTTP method protection rules at the application level; the container runs corresponding authentication/authorization steps.

Filter mapping is not Wrapper selection. A request may be mapped to Servlet A yet pass through multiple Filters before the Servlet executes. Similarly, a Valve can reject a request before any Servlet logic is invoked.

When a URL returns 403, do not inspect only servlet mappings; check security constraints, authenticators, Valves, and Filters. When it returns 404, verify whether the Host, Context, and Wrapper were selected correctly.

## 11. URL Normalization and Routing Security

Path-based routing is directly tied to security. Path variations such as encoded slashes, backslashes, dot segments, repeated slashes, or percent-encoded characters can cause a proxy, container, and application to interpret a URL differently if each layer normalizes differently.

Key principles:

- Let Tomcat perform parsing and normalization according to its version policy; do not double-decode URIs in Filters.
- Never concatenate client-supplied paths directly into filesystem paths without normalizing and validating directory boundaries.
- Align URL rules across reverse proxies, WAFs, and Tomcat.
- Verify settings related to encoded solidus, backslash, and URI character encoding for your version.
- Do not allow arbitrary `Host` headers to reach sensitive applications; restrict hostnames at the proxy and/or application tier.
- Avoid overly broad mappings such as `/*` when unnecessary.

If a proxy decodes `%2F` while Tomcat treats it as encoded—or if the application decodes it a second time—different tiers may choose different routes. That discrepancy can cause path confusion, bypass access controls, or expose unintended resources. Whenever changing normalization policies, test both valid paths and abnormal paths in staging.

## 12. Diagnosing Common Mapping Failures

| Symptom | Possible cause | Where to check |
|---|---|---|
| Domain hits wrong website | Wrong `Host` header, missing `Alias`, or proxy overwrites `Host` | Request `Host`/`:authority`, Host name, Alias, proxy |
| Unknown domain still serves default site | Request falls back to `defaultHost` | Engine `defaultHost`, proxy config, and hostname policy |
| WAR exists but returns 404 | Context not deployed, wrong `appBase`, or different Context path | Deploy logs, Host `appBase`, WAR name, Context descriptor |
| URL enters wrong application | Overlapping context paths or unexpected path after proxy | Context list and actual URI after proxy |
| Right Context but Servlet not invoked | No matching servlet mapping or higher-precedence mapping matched | `web.xml`, `@WebServlet`, URL patterns |
| Static files return 404 | `DefaultServlet` altered, file missing, or broad mapping captures request | `DefaultServlet`, `/*`, application directory |
| Directory URL fails to open default page | Welcome file not declared or file missing | `welcome-file-list`, `DefaultServlet` |
| Fails only on URLs with special characters | Proxy/Tomcat/application normalize or decode differently | URI encoding, encoded slash, backslash, and rewrite rules |
| Old version still runs after deploy | Parallel deployment or existing session pinned to older version | Context version, session, and deployment logs |

### Step-by-Step Investigation Order

1. Record the full URL, hostname, method, and request path Tomcat actually received.
2. Check the `Host` header or `:authority`; if behind a proxy, verify the proxy forwards the right hostname.
3. Check whether the Engine defines a matching Host and Alias, and check `defaultHost`.
4. Confirm the Context is deployed under that Host with the expected context path.
5. Compute the remaining path after removing the Context path.
6. Match that remaining path against servlet mapping precedence rules.
7. Check Filters, Valves, security constraints, and welcome-file processing.
8. Inspect Catalina logs and access logs to confirm which Context received the request.

You can use `curl` to test hostnames without changing DNS:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/store/products/42
curl -i -H "Host: admin.example.com" http://127.0.0.1:8080/
```

For HTTPS, use `--resolve` to preserve the URL hostname while forcing connection to a test IP; this tests both SNI and `Host` for the target hostname:

```bash
curl -i --resolve shop.example.com:8443:127.0.0.1 \
  https://shop.example.com:8443/store/products/42
```

## 13. Host, Context, and Wrapper Verification Checklist

Before promoting a configuration or new application to production, verify:

- [ ] Engine's `defaultHost` points to an existing Host.
- [ ] Host `name` and `Alias` match hostnames sent by proxies/clients.
- [ ] Host has the right `appBase` and the application deployed cleanly.
- [ ] Context paths do not conflict and match published URLs.
- [ ] ROOT Context is understood to have an empty context path.
- [ ] Servlet mappings use accurate patterns and are not shadowed by broad mappings.
- [ ] Precedence of exact, path-prefix, extension, and default mappings is verified.
- [ ] Welcome files and `DefaultServlet` behave as intended.
- [ ] Filters, Valves, and security constraints are audited separately from mappings.
- [ ] Parallel deployment and session version compatibility are planned.
- [ ] Reverse proxy, `Host` header, SNI, and URL normalization are consistent.
- [ ] Valid domains, unknown domains, valid URLs, and missing URLs have been tested.

The Mapper performs three-tier routing: Host identifies the website, Context identifies the web application, and Wrapper identifies the Servlet. When inspecting a request, verify hostname, context path, and servlet mapping path in sequence. This method isolates 404/403 issues, avoids virtual host misconfigurations, and makes clear why a given URL is handled by a specific Servlet in Apache Tomcat.
