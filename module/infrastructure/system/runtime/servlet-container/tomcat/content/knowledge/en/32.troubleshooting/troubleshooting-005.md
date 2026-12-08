# Diagnosing HTTP 404 Caused by Context Path, Servlet Mapping, or Missing Resources on Apache Tomcat

## 1. Objective and Real-World Scenario

A Java application deployed to **Apache Tomcat** can start up successfully while users still hit **HTTP 404 Not Found** when calling an API, opening a JSP page, or loading CSS, JavaScript, or image files. Common causes are that the requested URL does not match the **context path**, lacks a matching **servlet mapping**, or points to a **resource missing from the deployed artifact**. Systems using a reverse proxy, virtual hosts, or Spring MVC introduce additional routing layers that must be checked.

This lesson belongs to the **Troubleshooting** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. The material is framed in the context of operating Tomcat as a servlet container for Java applications, from WAR deployment, servlets, and connectors to production troubleshooting.

After studying this lesson, readers will be able to:

- Break down a URL into Host, context path, and path within the web application.
- Understand servlet selection precedence: exact, path-prefix, extension, and default mappings.
- Distinguish 404s caused by failed/missing deployment, wrong context, wrong mapping, missing static resources, or business logic.
- Use `curl`, Catalina logs, Tomcat access logs, and application logs to identify which layer returned 404.
- Handle differences between public URLs and backend URLs when behind a reverse proxy.
- Deliver verifiable fixes validated by both valid-URL tests and genuinely missing-URL tests.

**Example version:** Tomcat 10.1 and `jakarta.servlet`. Tomcat 9 uses the `javax.servlet` namespace; do not assume an older WAR using `javax.*` will run on Tomcat 10.1 without migration or compatibility measures.

## 2. How Tomcat Resolves a URL

Suppose an application is deployed as `inventory.war` with context path `/inventory`, and a Servlet handles `/api/products/42`. A complete URL looks like:

```text
https://shop.example.test/inventory/api/products/42?detail=true
│       │                 │          │
│       │                 │          └── Path within context: /api/products/42
│       │                 └───────────── Context path: /inventory
│       └─────────────────────────────── Host (may include port)
└─────────────────────────────────────── Scheme

Query string: detail=true (not part of servlet mapping).
```

Tomcat first receives the request on a connector, selects the matching Host, and then identifies the web application/context. Inside the context, the container selects a servlet or `DefaultServlet`; afterward, a framework or servlet may perform further routing and generate the response. Not every 404 originates from the same layer.

```mermaid
flowchart TD
    A["Client sees HTTP 404"] --> B{"Did the request reach Tomcat?"}
    B -- "No / unclear" --> P["Check proxy, LB, CDN, upstream"]
    B -- "Yes" --> C{"Right Host and context?"}
    C -- "No" --> D["Check context deployment and virtual host"]
    C -- "Yes" --> E{"Servlet or resource mapping exists?"}
    E -- "No" --> F["Check @WebServlet, web.xml, and DefaultServlet"]
    E -- "Yes" --> G{"Who generated the 404?"}
    G -- "Framework / business logic" --> H["Check controller, route, data"]
    G -- "Static / JSP" --> I["Check WAR, path, and access permissions"]
    P --> J["Fix the right layer, run regression tests"]
    D --> J
    F --> J
    H --> J
    I --> J
```

For instance, `/inventory/api/health` and `/api/health` are usually **not** the same endpoint: the second URL is looked up in the root context, if one exists. Context names are case-sensitive, so `/Inventory` differs from `/inventory`. Trailing slashes, redirects, and URL-encoded characters should also be recorded during investigation.

## 3. Cause 1: Wrong Context Path or Webapp Not Deployed

### 3.1. WAR Filename and Context Path

When Tomcat auto-deploys a WAR from a Host's `appBase=webapps` under standard conventions, the basename usually determines the context path:

| WAR | Context path | Example access URL |
|---|---|---|
| `inventory.war` | `/inventory` | `http://localhost:8080/inventory/` |
| `ROOT.war` | Root context, `getContextPath()` returns empty string | `http://localhost:8080/` |
| `customer-portal.war` | `/customer-portal` | `http://localhost:8080/customer-portal/` |
| `inventory##v2.war` | `/inventory` with parallel version `v2` | `http://localhost:8080/inventory/` |

Tomcat also supports context descriptors and other deployment methods; therefore **the WAR filename is only a hint**, not a substitute for verifying the running context. With Spring Boot embedding Tomcat, application configuration determines the context path rather than a WAR filename dropped into `webapps`.

A quick check:

```bash
curl -i http://127.0.0.1:8080/inventory/api/health
curl -i http://127.0.0.1:8080/api/health
curl -i http://127.0.0.1:8080/Inventory/api/health
```

If only the first URL returns 200, the API is likely published under context `/inventory`. If all three return 404, **you cannot yet conclude** it is a wrong context: mapping, failed startup, or controller logic could all be responsible.

### 3.2. Presence of a WAR File Does Not Mean Deployment Succeeded

A WAR can sit in `webapps` while the webapp is not running due to `web.xml` errors, missing classes/dependencies, `ServletContextListener` failures, startup errors, or conflicting servlet mappings. Clients may then see 404 or other errors depending on state and configuration.

Check in order:

1. Confirm the WAR/context is recognized by the deployment manager and is in `running` state; use Tomcat Manager only if it is already enabled and the operator has appropriate permissions.
2. Read deployment messages in `catalina.*.log`, `localhost.*.log`, or console/systemd/container logs for your environment. Look for the **root exception**, not just the last line of a stack trace.
3. Check the context name, `conf/Catalina/<host>/<context>.xml` if using a context descriptor, and the relevant Host configuration.
4. Compare the deployed artifact against the expected release; local code may differ from the production WAR.
5. After fixing startup errors, retest an endpoint **known to exist** and inspect the access log.

With virtual hosts, the `Host` header also controls where Tomcat looks for contexts. The same IP:port can serve multiple Hosts:

```bash
curl -i --http1.1 \
  -H "Host: inventory.example.test" \
  http://127.0.0.1:8080/inventory/api/health
```

This works for plain HTTP. For HTTPS with TLS/SNI, keep the hostname in the URL and use `curl --resolve` to target the IP; changing only the `Host` header may not faithfully reproduce the full path.

## 4. Cause 2: Servlet Mapping Does Not Match the Request Path

Once the webapp is selected, Tomcat looks up a matching servlet using standard mapping rules:

| Type | Mapping | Example match | Notes |
|---|---|---|---|
| Exact | `/api/health` | `/api/health` | Exact segment match |
| Path-prefix | `/api/*` | `/api/products` | Longest matching prefix wins |
| Extension | `*.jsp` | `/pages/home.jsp` | Matches file extension |
| Default | `/` | Path not matched by higher-priority mappings | Usually serves static resources |
| Context-root | Empty string `""` | Context root URL | Dedicated mapping for root |

Precedence order: **exact → longest path-prefix → extension → default**. Mapping `/*` and `/` are not equivalent: `/*` is a catch-all path-prefix mapping and can intercept static/JSP URLs meant for the default servlet, whereas `/` is the default mapping.

### 4.1. Servlet Example Using the Right Context

Suppose `inventory.war` contains:

```java
package example;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(name = "HealthServlet", urlPatterns = "/api/health")
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().write("OK");
    }
}
```

Valid URL when the context is `/inventory`:

```bash
curl -i http://127.0.0.1:8080/inventory/api/health
```

If the client requests `/inventory/health`, it will not match `/api/health`. If it requests `/api/health`, the context prefix is missing. Fix the client URL, configure the intended context, or add an **intentional** mapping; do not add global catch-all mappings just to mask a wrong endpoint.

### 4.2. Distinguishing requestURI, contextPath, servletPath, and pathInfo

When a servlet mapped to `/api/*` receives `/inventory/api/products/42`, typical values are:

```text
request.getRequestURI()   = /inventory/api/products/42
request.getContextPath()  = /inventory
request.getServletPath()  = /api
request.getPathInfo()     = /products/42
```

You can use a concise diagnostic Servlet **in a lab environment**:

```java
@WebServlet("/debug-path/*")
public class DebugPathServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().printf(
            "uri=%s%ncontext=%s%nservlet=%s%npathInfo=%s%n",
            req.getRequestURI(),
            req.getContextPath(),
            req.getServletPath(),
            req.getPathInfo());
    }
}
```

The snippet requires the same Jakarta Servlet/Java imports as the example above. Remove or restrict access to any debug endpoint after testing. `requestURI` is the URL path seen by the container, which can differ from the external URL if a proxy rewrites it.

### 4.3. Mapping Declared but Not Taking Effect

- Servlet class is not packaged in `WEB-INF/classes` or a JAR in `WEB-INF/lib`.
- `@WebServlet` annotation is ignored due to deployment descriptor settings, such as `metadata-complete="true"` in `web.xml`.
- `web.xml` has a wrong `<servlet-name>`, `<url-pattern>`, or duplicate/conflicting mappings causing deployment failure.
- Application was built against `javax.servlet` but deployed on an incompatible Jakarta Servlet container.
- Dispatcher servlet matched, but the framework's **controller route** does not match.
- A filter, forward, error handler, or business logic intentionally returns 404 even though the servlet matched.

Diagnosis must rely on the **runtime mappings of the deployed artifact**. Editing an annotation in source code without redeploying does not change server behavior.

## 5. Cause 3: Static Resource or JSP Missing at the Public URL

Tomcat normally serves static resources via **DefaultServlet**. Public paths are determined by the **built and deployed webapp structure**, not necessarily the IDE source layout.

Suppose the WAR has this layout:

```text
inventory.war
├── index.html
├── assets/
│   ├── app.css
│   └── logo.svg
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   ├── lib/
│   └── views/
│       └── invoice.jsp
└── META-INF/
```

With context path `/inventory`:

| Request URL | Expected | Explanation |
|---|---|---|
| `/inventory/index.html` | Likely 200 | File at the WAR root |
| `/inventory/assets/app.css` | Likely 200 | Public file in expected location |
| `/inventory/assets/App.css` | Usually 404 | Case mismatch |
| `/inventory/static/app.css` | 404 unless mapped separately | No such path in the WAR |
| `/inventory/WEB-INF/views/invoice.jsp` | Not directly accessible | `WEB-INF` holds protected resources |
| `/inventory/WEB-INF/web.xml` | Not directly accessible | Configuration must not be exposed |

Resources under `WEB-INF` and `META-INF` are protected from direct client access by specification. JSPs inside `WEB-INF/views` can still be rendered via `RequestDispatcher.forward(...)` or a framework view resolver.

### 5.1. Diagnosing CSS/JS Path Errors

When opening `https://example.com/inventory/orders/42`, the HTML contains:

```html
<!-- Relative path may resolve against the current page URL -->
<link rel="stylesheet" href="assets/app.css">

<!-- Absolute path matching the public URL in use -->
<link rel="stylesheet" href="/inventory/assets/app.css">
```

Open the browser's **Network** tab, inspect the **actual Request URL** for the CSS/JS file, and compare it against paths inside the WAR. If the browser requests `/inventory/orders/assets/app.css` while the file is at `/inventory/assets/app.css`, the issue lies in how the HTML constructs URLs.

In JSP, URLs can be built with the context path:

```jsp
<link rel="stylesheet"
      href="${pageContext.request.contextPath}/assets/app.css">
```

In the root context, `request.getContextPath()` returns an empty string. If a proxy publishes the app under a prefix different from the backend context path, additional public/forwarded prefix configuration is needed; string-concatenating the context in JSP alone does not cover all proxy rewrite patterns.

Other points to verify:

1. The file actually exists in the running WAR at the exact path and case.
2. `src/main/webapp/assets/app.css` typically becomes `/assets/app.css` in a traditional WAR, though build configuration can alter this.
3. A `/*` mapping or filter may intercept requests before DefaultServlet can serve the file.
4. Browser caches or CDNs may hold old URLs after a release or request newly hashed assets not yet deployed.
5. For `/inventory/`, check `welcome-file-list`, `index.html`, or a root handler. A context with working APIs but no welcome page can still 404 at its root.

**Note on redirects:** `/inventory` and `/inventory/` may be handled differently by the container and proxy. Inspect intermediate statuses and `Location` headers during diagnosis; `curl -L` follows redirects automatically and can hide the hop that produces the wrong URL.

## 6. Distinguishing Servlet 404 from Framework/Business 404

With Spring MVC, a request may reach `DispatcherServlet` yet find no matching handler. Conversely, a matched controller may intentionally return `404` when a record is not found.

Example:

```java
@RestController
@RequestMapping("/api/products")
public class ProductController {
    @GetMapping("/{id}")
    public ResponseEntity<String> get(@PathVariable long id) {
        return id == 42
            ? ResponseEntity.ok("Product 42")
            : ResponseEntity.notFound().build();
    }
}
```

With context `/inventory`:

- `GET /inventory/api/products/42`: matches route, e.g. returns 200.
- `GET /inventory/api/product/42`: likely 404 because the **route does not exist**.
- `GET /inventory/api/products/99`: matches route, e.g. **intentionally returns 404** because product 99 does not exist.

Do not alter servlet mappings when the issue is actually a missing entity in the database.

Spring Boot with embedded Tomcat may declare:

```properties
server.port=8080
server.servlet.context-path=/inventory
```

If `spring.mvc.servlet.path` is configured, it adds an extra prefix for `DispatcherServlet`. For instance, with context `/inventory`, servlet path `/api`, and controller mapping `/products`, the URL is typically `/inventory/api/products`. Always read the active values rather than guessing prefixes.

In Spring Boot with default Spring MVC settings, `src/main/resources/static/app.css` is usually exposed at `/inventory/app.css`, **not** `/inventory/static/app.css`. Static file serving depends on framework resource handler configuration and packaging style.

## 7. Reverse Proxy Path Rewriting Causing Backend 404

This is a frequent reason **direct requests to Tomcat succeed while requests through the public domain return 404**.

Nginx example when Tomcat deploys the app at context `/inventory`:

```nginx
# Preserves the /inventory/ prefix when forwarding.
location /inventory/ {
    proxy_pass http://127.0.0.1:8080;
}
```

In this form, an external URL `/inventory/api/health` is normally forwarded to the backend as `/inventory/api/health`.

If written instead as:

```nginx
# Trailing "/" in proxy_pass URI replaces the location prefix.
location /inventory/ {
    proxy_pass http://127.0.0.1:8080/;
}
```

In typical Nginx behavior, an external request `/inventory/api/health` is forwarded as `/api/health`; Tomcat looks in the root context and may return 404. Final behavior also depends on `rewrite` rules, other `location` blocks, and actual topology.

Stripping the prefix can also **be intentional** if the backend webapp is deployed at the root context. Therefore you must trace **public URL → upstream URI → actual context**.

| Layer | What to check? | Evidence |
|---|---|---|
| Browser/client | Public URL, method, redirects | DevTools Network, `curl -v` |
| CDN/load balancer | Route, selected upstream | Access/error logs, upstream status |
| Nginx/Ingress | `location`, `rewrite`, `proxy_pass` | Config and observed upstream URI |
| Tomcat | Host, `requestURI`, context path | Access log, server diagnostics |
| Framework | Controller mapping and business state | Handler mappings, application logs |

Headers like `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Prefix` can be used by trusted frameworks to build public URLs, **but they do not change** how Tomcat selects a deployed context. If using `RemoteIpValve` or forwarded-header handling, explicitly define trusted proxies; never trust headers supplied directly by arbitrary Internet clients.

## 8. Collecting Evidence with curl and Tomcat Logs

### 8.1. Three Requests to Isolate the Failing Layer

```bash
# A: direct to Tomcat, with context.
curl --http1.1 -v --include \
  http://127.0.0.1:8080/inventory/api/health

# B: direct to Tomcat, without context.
curl --http1.1 -v --include \
  http://127.0.0.1:8080/api/health

# C: via public domain.
curl --http1.1 -v --include \
  https://inventory.example.test/inventory/api/health
```

| Result A | B | C | First investigation direction |
|---|---|---|---|
| 200 | 404 | 200 | Context/path likely aligned |
| 200 | 404 | 404 | Proxy, virtual host, public URL |
| 404 | 404 | 404 | Deployment, context, mapping, or business route |
| 200 | 200 | 404 | Still check proxy; root context may have its own route |

These are narrowing clues, **not a replacement for log verification**. Use GET to test GET endpoints; `curl -I` sends HEAD and may behave differently. Record full responses and timestamps rather than glancing at a single error line.

### 8.2. AccessLogValve and Catalina Logs

Example `AccessLogValve` configuration in the appropriate Host scope:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %t &quot;%r&quot; %s %b %D" />
```

`%r` logs the request line, `%s` is status, `%b` is response size, and `%D` is processing duration in milliseconds in modern Tomcat. If access logging is already enabled, use or carefully update the existing configuration to avoid duplicate logs.

Check deployment and lifecycle errors in `catalina.*.log`, `localhost.*.log`, or console/service/container logs depending on how Tomcat is run. An exception during Servlet/Listener initialization can leave the context down, after which clients only see 404s.

If a proxy returns 404 **before forwarding**, Tomcat will have no matching entry in its access log. Still, an absent log entry can also occur because the Valve is disabled or logging goes to another Host. Confirm the path using proxy logs, request IDs, and timestamps.

### 8.3. Clues for Distinguishing Which Layer Produced the 404

- **Proxy/CDN:** no evidence of the request reaching Tomcat; upstream routing or path rewrite is at fault.
- **Tomcat/context:** the selected Host or context does not contain the expected application.
- **Servlet/DefaultServlet:** no matching priority mapping or the public resource does not exist.
- **Framework:** DispatcherServlet/JAX-RS received the request but found no matching handler.
- **Business logic:** a handler matched and intentionally called `sendError(404)` or returned `ResponseEntity.notFound()`.

Error page styling, the `Server` header, or the 404 body are only **clues**, since any layer can customize them. Stronger proof comes from correlating request IDs, timestamps, and URIs across layers.

## 9. Step-by-Step Troubleshooting Workflow

Suppose after releasing `inventory.war`, `https://inventory.example.test/inventory/api/health` returns 404.

**Step 1 — Capture the actual request.** Record scheme, Host, port, path, method, query, status, redirects, response body, timestamp, and release version. Especially inspect the URL actually generated by the frontend, not just what documentation claims.

**Step 2 — Separate proxy from backend.** Call the public URL and call Tomcat directly with the proper Host and path. If backend is 200 and public is 404, narrow down to LB, ingress, proxy, or Host routing. If both are 404, inspect context and mappings.

**Step 3 — Confirm deployment.** Verify WAR name, context descriptor, webapp status, and startup logs. If the application failed to start, fix deployment before investigating servlet routes.

**Step 4 — Verify runtime mappings.** Inspect `contextPath`, `servletPath`, `pathInfo`, and framework routes in a test environment. Check `web.xml`, `@WebServlet`, or handler configuration inside the running WAR.

**Step 5 — If only static/JSP fails.** Compare Browser Network URLs with files inside the WAR; verify public files, welcome files, relative paths, and protected resources under `WEB-INF`.

**Step 6 — Fix at the layer causing the error.** This may mean updating frontend URLs, context deployment, servlet mappings, resource packaging, or `proxy_pass`. Avoid catch-all handlers returning 200 for all URLs, as that masks API errors.

**Step 7 — Regression test.** Test valid APIs, nonexistent APIs, existing/missing static files, JSP rendered via routes, public URLs, direct URLs, and secondary Hosts if any. Monitor 404 logs/metrics after the fix rather than stopping at a single 200.

Example expected outcomes:

```text
GET /inventory/api/health       → 200 OK
GET /inventory/assets/app.css   → 200 OK
GET /inventory/assets/no.css    → 404 expected due to missing file
GET /inventory/api/unknown      → 404 expected due to missing route
GET /api/health                 → 404 if root context has no route
GET /inventory/WEB-INF/web.xml  → must not return file contents
```

**404 on a nonexistent URL is correct behavior.** The goal is not to drive every 404 to zero, but to restore valid URLs while keeping non-public resources protected.

## 10. Common Remediation Mistakes

**Renaming the WAR without updating external paths.** For example, `order.war` runs at `/order` while the frontend calls `/orders`. Standardize the published context or configure explicit routing.

**Using an overly broad `/*` mapping.** A servlet intercepts JSP/static URLs that `DefaultServlet` or the JSP servlet should handle. Verify URL patterns and design filters/dispatchers appropriately.

**Fixing only source code without checking the running WAR.** The deploy pipeline may still be serving an older artifact. Verify artifact hash/version and deployment timestamp before concluding a fix had no effect.

**Testing only with `curl -I`.** HEAD can behave differently from GET across servlets, controllers, or proxies. Always reproduce using the exact HTTP method.

**Testing only localhost.** Direct URLs returning 200 while production domains return 404 point to Nginx rewrites or virtual host mismatches. Test the real client path too.

**Misreading framework static paths.** In traditional WARs, public files sit at webapp root; in Spring Boot, classpath `static` files are normally mapped directly under the root URL path without `/static`.

**Assuming every 404 is a routing bug.** A controller may intentionally hide unauthorized resources or return 404 for missing records. Read business logs before adding routes.

**Enabling an overly broad SPA fallback.** Redirecting every unmatched request to `index.html` can cause mistyped API URLs to return HTTP 200 with HTML. Restrict fallbacks to intended UI routes.

**Hot-patching unpacked deployment folders without updating source.** Tomcat or CI/CD may overwrite manual edits. Put fixes into canonical configuration, source, or artifacts and deploy through a rollback-capable process.

## 11. Quick Diagnostic Table

| Symptom | Likely cause | How to verify | Remediation direction |
|---|---|---|---|
| All `/inventory/*` return 404 | Wrong context, wrong Host, failed deploy | Manager/startup logs, test with right Host | Fix deployment/context/virtual host |
| API 404, static 200 | Wrong servlet mapping or controller route | `@WebServlet`, `web.xml`, handler mappings | Fix path/mapping |
| API 200, CSS/JS 404 | Missing file or wrong static URL | Browser Network + WAR contents | Fix resource build/URL |
| 404 only via proxy | Prefix rewrite, upstream, Host | Compare direct vs. public | Fix proxy/ingress |
| Route matches but ID 404 | Business logic | Controller logs and data | Verify ID and 404 semantics |
| `/inventory/` 404, API 200 | Missing welcome page | `welcome-file-list`, root handler | Add intended root route/page |
| All URLs fail after deploy | Context startup failed / bad artifact | Catalina logs, deploy status | Fix startup/rollback |
| `/WEB-INF/*` URL inaccessible | Protected resource | Check WAR layout | Render via forward/handler |

## 12. Hands-On 404 Investigation

**Setup:** Tomcat 10.1 on port 8080, WAR `inventory.war` with Servlet `/api/health`, static CSS `/assets/app.css`, fronted by Nginx exposing `/inventory/`.

1. Call `GET /inventory/api/health` and `GET /api/health` directly against Tomcat; record status and body, explaining the difference based on context path.
2. Test `/inventory/assets/app.css` and `/inventory/assets/missing.css`; inspect file placement inside the WAR to explain the results.
3. In a lab environment, switch `proxy_pass` between the two configurations in Section 7, compare the backend-received paths and public statuses; restore the correct configuration.
4. Simulate changing the mapping from `/api/health` to `/api/status`, perform a controlled redeploy, and demonstrate why the old URL returns 404.
5. Re-verify both direct and public paths, recording logs/traces proving the fix. Mark PASS only after observing actual results.

Report template:

| Field | Information to record |
|---|---|
| Artifact | WAR name, version, or build ID |
| Context | Actual context path and Host |
| Endpoint | Method, public URL, backend URI |
| Servlet | Selected mapping and path |
| Source of 404 | Proxy / container / framework / business logic / static |
| Root cause | Evidence from config, logs, or WAR |
| Fix | Modified files/config/code and release |
| Verification | Valid test + missing-resource test + post-fix logs |

## 13. Completion Criteria

A 404 troubleshooting case is considered resolved when:

- The **Connector, Host, context path, and running application build** have been verified.
- The path within the context and the handling servlet or resource handler have been identified.
- The **layer generating the 404** is proven with correlatable requests and logs/traces.
- The exact root cause in URL, context, mapping, WAR, resource, or proxy has been fixed.
- Both the direct Tomcat path and the user-facing path (if behind a reverse proxy) have been tested.
- Proper 404 behavior is preserved for nonexistent URLs and protected resources remain unexposed.
- Configuration, versions, test cases, and evidence are documented so others can reproduce them.

An effective approach follows the chain **actual URL → Connector/Host → context → servlet/resource → framework/business logic**, checking each step against configuration and logs. Once you know which URI Tomcat receives and which component creates the response, 404s can be isolated systematically instead of guessed.
