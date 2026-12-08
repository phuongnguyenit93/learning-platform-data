# Directory Permissions and Preventing Exposure of Internal Resources

An application running on Apache Tomcat typically contains many kinds of resources: JSP pages, HTML, JavaScript, CSS, configuration files, JAR libraries, Java classes, temporary data, and user-uploaded files. Not every resource packaged inside a WAR should be reachable via a URL. The boundary between **public resources**, **server-only resources**, and **data stored outside the WAR** directly determines the application's security posture.

Tomcat provides default protections for `WEB-INF` and `META-INF`, a `DefaultServlet` for static content, a JSP engine, and mechanisms to mount extra `WebResourceSet` sources. Nevertheless, a secret file dropped in a public folder, a mispointed reverse proxy directory, or a download servlet accepting user-controlled file paths can expose sensitive data even when Tomcat's own defaults are intact.

This lesson focuses on **directory permissions and preventing exposure of internal resources** in the *JSP and Resources* chapter of the Tomcat module: classifying WAR contents, organizing JSP/views securely, controlling mappings and filesystems, handling JAR-packaged resources, securing uploads/downloads, and testing unintended access paths.

## 1. Understanding the Path from URL to Resource

### 1.1. Document Root of a Web Application

Each web application has a *context path* and a *document root* (content root directory or contents inside the WAR). For example, `orders.war` deployed under context path `/orders`:

```text
orders.war
├── index.html
├── public/
│   ├── css/site.css
│   ├── js/app.js
│   └── images/logo.svg
├── checkout.jsp
├── WEB-INF/
│   ├── web.xml
│   ├── views/
│   │   ├── checkout.jsp
│   │   └── invoice.jsp
│   ├── classes/
│   │   ├── com/example/orders/CheckoutServlet.class
│   │   └── application.properties
│   └── lib/
│       ├── orders-core.jar
│       └── ui-components.jar
└── META-INF/
    ├── MANIFEST.MF
    └── context.xml
```

Resources placed at the document root or under `public/` map to URLs such as:

```text
GET /orders/index.html
GET /orders/public/css/site.css
GET /orders/public/images/logo.svg
GET /orders/checkout.jsp
```

Depending on servlet mappings, static files are usually served by `DefaultServlet` while `*.jsp` requests are handled by Jasper/JSP servlet. That does not mean everything inside the document root is exposed: the container strictly protects special paths such as `/WEB-INF` and `/META-INF`.

### 1.2. Content Classification Table

| Location or Content Type | Direct HTTP Access? | Proper Usage |
|---|---|---|
| `/public/css/site.css` | Yes, if app allows | Public static asset |
| `/index.html` | Yes, if unrestricted | Public landing page |
| `/checkout.jsp` | Directly callable and executes JSP | Use only for intentionally public entry pages |
| `/WEB-INF/views/checkout.jsp` | Never served directly | Servlet/controller calls `forward()` to JSP |
| `/WEB-INF/web.xml` | No | Container reads deployment descriptor |
| `/WEB-INF/classes/*.class` | No | Application classloader |
| `/WEB-INF/classes/application.properties` | No via standard `DefaultServlet` | Read by frameworks or server-side code |
| `/WEB-INF/lib/*.jar` | No | Application libraries |
| WAR's `/META-INF/context.xml` | No | Context metadata/config per deployment policy |
| `JAR!/META-INF/resources/...` | **Potentially yes!** | Static assets/JSPs published by JAR per Servlet spec |
| `$CATALINA_BASE/conf/server.xml` | Must never be in document root | Server configuration outside the application |
| `$CATALINA_BASE/logs/`, `work/`, `temp/` | Must never be mapped publicly | Logs, compiled JSPs, temporary data |
| User-uploaded files | Never by default | Separate storage + authorized endpoint |

Note: **you cannot decide whether a file is public purely by filename extension**. A file named `private.json` under `/public/` can be served like any static asset; a file `report.jsp` under `/WEB-INF/views/` cannot be requested directly.

### 1.3. Request Handling Steps for Resources

```mermaid
flowchart TD
    A[HTTP request to /orders/...] --> B[Connector, Host, Context]
    B --> C{Specially protected path?}
    C -->|Direct WEB-INF / META-INF| D[Do not serve contents to client]
    C -->|Other paths| E[Servlet mapping, filters, security constraints]
    E --> F{Selected mapping}
    F -->|JSP servlet| G[Compile/execute JSP]
    F -->|DefaultServlet| H[Serve static resource if valid]
    F -->|Custom app servlet| I[Controller / download endpoint]
    I --> J{Authenticated and authorized?}
    J -->|Yes| K[Controlled data retrieval]
    J -->|No| L[Deny access]
```

This is a high-level diagram. The container also applies URL normalization, welcome-file resolution, authentication, servlet filters, and dispatcher types. Never infer exact HTTP status codes for every request from one diagram alone.

## 2. `WEB-INF` and `META-INF`: Mandatory Servlet Container Boundaries

### 2.1. Why Is `WEB-INF` Protected?

Per the Jakarta Servlet specification, `WEB-INF` holds internal components of the web application. Containers must not serve files inside this directory directly to clients. Examples:

```text
GET /orders/WEB-INF/web.xml
GET /orders/WEB-INF/classes/application.properties
GET /orders/WEB-INF/lib/orders-core.jar
GET /orders/WEB-INF/views/checkout.jsp
```

Under standard handling, these requests must never return file contents. The Servlet specification mandates `404 Not Found` for direct client requests to `WEB-INF` in normal cases.

Benefits of this boundary:

- Browsers cannot fetch deployment descriptors via direct URLs.
- Clients cannot download compiled classes or JARs containing application code.
- JSPs under `WEB-INF/views` cannot be invoked directly bypassing controllers.
- Server-side configuration files stay outside the public resource tree.

**Never treat `WEB-INF` as a sufficient secret vault for production.** Files inside a WAR are still readable by the application process, anyone with access to build artifacts, backups, or CI pipelines. Storing real passwords inside `WEB-INF/classes` only blocks default direct HTTP access—it does not solve secret management.

### 2.2. `META-INF` at Application Root

`META-INF` at the WAR root typically holds `MANIFEST.MF` and possibly `context.xml`. The Servlet specification also requires containers not to serve the WAR's `META-INF` directory directly to web clients.

For example, these URLs must not return WAR metadata files:

```text
GET /orders/META-INF/MANIFEST.MF
GET /orders/META-INF/context.xml
```

However, `META-INF/context.xml` may be processed by Tomcat during deployment per Host/Context settings. Never bundle production secrets in this file simply because clients cannot download it directly.

### 2.3. Crucial Exception: `META-INF/resources` Inside JARs

This is a critical detail of Servlet 3.0+ and modern Tomcat.

If a JAR sits in `WEB-INF/lib` and contains files under:

```text
WEB-INF/lib/ui-components.jar
└── META-INF/
    └── resources/
        ├── widget.css
        ├── js/widget.js
        └── checkout-info.html
```

resources under the JAR's `META-INF/resources` become part of the web resource namespace. They can be served at:

```text
GET /orders/widget.css
GET /orders/js/widget.js
GET /orders/checkout-info.html
```

Even though the JAR resides in `WEB-INF/lib`, **contents inside a JAR's `META-INF/resources` are intentionally designed to be publicly servable**. This is a Servlet specification feature rather than a Tomcat bug, widely used by UI libraries and web component packs.

Therefore, inspect dependency JARs too, not just files visible at the WAR root. A `debug.html`, `source.map`, `config.json`, or sample dataset accidentally shipped inside a JAR's `META-INF/resources` becomes a public asset.

If the same path exists at both the application web root and inside a JAR's `META-INF/resources`, the Servlet specification prioritizes the file at the application root. Never rely on "shadowing a JAR file with a same-named file" to hide sensitive data; remove sensitive files from public packages altogether.

### 2.4. Server Code Can Still Read Protected Resources

Blocking *direct HTTP* does not prevent server-side code from calling `ServletContext` APIs:

```java
try (InputStream stream = getServletContext()
        .getResourceAsStream("/WEB-INF/templates/invoice.txt")) {
    if (stream == null) {
        throw new FileNotFoundException("Internal template missing");
    }
    // Read internal template on the server.
}
```

Additionally, `getResource()`, `getResourcePaths()`, and `RequestDispatcher` access resources server-side. Consequently, an application can accidentally leak protected files if an endpoint takes an arbitrary path parameter and streams `getResourceAsStream()` back to the client.

**Unsafe** example:

```java
// Never do this: user controls the file path being read.
String path = request.getParameter("path");
try (InputStream input = getServletContext().getResourceAsStream(path)) {
    // Copy input directly into the HTTP response.
}
```

This creates a bypass around `WEB-INF`: the container blocks direct reads, yet the servlet reads and returns the file itself. Restrict access to an explicit allowlist of resources and enforce business authorization.

## 3. Organizing JSPs: Public Pages vs. Internal Views

### 3.1. JSPs at the Document Root Can Be Requested Directly

For example:

```text
orders.war
└── checkout.jsp
```

normally lets clients request:

```text
GET /orders/checkout.jsp
```

Jasper executes the JSP server-side and returns HTML. This suits intentionally public pages, yet is poor practice for views that should only render after a Controller authenticates the user and populates the model.

If the JSP depends on Controller-set attributes, direct requests can trigger errors, incomplete output, or bypass authorization logic meant to run in the Controller.

### 3.2. Placing Internal JSPs Under `WEB-INF/views`

Recommended MVC structure:

```text
orders.war
├── public/
│   ├── css/site.css
│   └── js/app.js
├── WEB-INF/
│   ├── web.xml
│   └── views/
│       ├── orders.jsp
│       ├── order-detail.jsp
│       └── admin-dashboard.jsp
```

The Controller handles requests, enforces authorization, loads data, and calls `RequestDispatcher.forward()` to an internal JSP:

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        // Perform authentication and authorization before rendering.
        if (request.getUserPrincipal() == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Sample data; real apps fetch from a service layer.
        request.setAttribute("pageTitle", "Order List");

        request.getRequestDispatcher("/WEB-INF/views/orders.jsp")
                .forward(request, response);
    }
}
```

This code uses Jakarta Servlet APIs for Tomcat 10+; do not apply these exact imports to Tomcat 9 using `javax.servlet`. In real applications, `getUserPrincipal() != null` only checks authentication; also verify order ownership or required roles before loading data.

### 3.3. Never Forward External URLs to Arbitrary JSP Filenames

Controllers should select views from an explicit map or route table in code, e.g.:

```java
Map<String, String> allowedViews = Map.of(
    "list", "/WEB-INF/views/orders.jsp",
    "detail", "/WEB-INF/views/order-detail.jsp"
);

String view = allowedViews.get(request.getParameter("page"));
if (view == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
request.getRequestDispatcher(view).forward(request, response);
```

This illustrates a view path allowlist, not complete authorization. Every route must still verify the caller is authorized to view that content.

Do not do this:

```java
// Dangerous: user input selects internal resources directly.
String view = request.getParameter("view");
request.getRequestDispatcher("/WEB-INF/views/" + view)
       .forward(request, response);
```

Beyond unintended resource exposure, forwarding to arbitrary views can expose admin screens or bypass pre-render business logic.

### 3.4. Forward vs. Redirect

| Action | What HTTP Client Sees | Protection Significance |
|---|---|---|
| `forward("/WEB-INF/views/orders.jsp")` | Browser URL stays on the controller route | Server renders internal JSP without allowing direct client calls |
| `sendRedirect("/orders/WEB-INF/views/orders.jsp")` | Browser sends a new request to the JSP path | Direct request is blocked; wrong way to render internal views |
| Serving public `/checkout.jsp` | Browser calls JSP directly | Needs explicit guards if JSP should not be public |
| `include()` internal JSP | Server embeds output into response | View runs server-side; still requires model and permission checks |

Putting JSPs in `WEB-INF` protects *file access paths*. It does not decide who is allowed to see what the controller renders. Enforce authentication and authorization in filters, servlets, frameworks, or security constraints.

### 3.5. Do Not Confuse JSP Protection with XSS Prevention

JSPs render on the server, yet user data can still trigger XSS unless HTML-escaped. EL syntax `${value}` does not HTML-escape by default.

With compatible Jakarta Tags (JSTL) dependencies added:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<h1><c:out value="${pageTitle}" /></h1>
```

`<c:out>` escapes XML/HTML by default. Tomcat/Jasper **does not bundle full JSTL/Jakarta Tags implementations automatically** for every WAR; applications must declare matching dependencies for their JSP/Tags versions. Beyond escaping, enforce CSP and context-aware JavaScript/template injection defenses.

## 4. DefaultServlet Settings Prone to Exposing Resources

### 4.1. What Does DefaultServlet Do?

Tomcat's `DefaultServlet` handles static resources, related welcome files, and directory listings if enabled. It is normally declared by default in `$CATALINA_BASE/conf/web.xml` mapped to `/`.

Do not confuse `DefaultServlet` with the JSP servlet: JSP files have separate mappings, typically `*.jsp` and `*.jspx`. Static files like CSS or HTML are not processed by the JSP engine merely because they reside inside a WAR.

### 4.2. Key Parameters

| DefaultServlet Parameter | Tomcat 11 Docs Default | Security Significance |
|---|---|---|
| `listings` | `false` | Suppresses directory listings when no welcome file exists |
| `readonly` | `true` | Blocks `DefaultServlet` from altering/deleting files via HTTP write methods like PUT/DELETE |
| `debug` | `0` | Avoids unnecessary debug output |
| `precompressed` | `false` | Can serve `.br`/`.gz` variants if enabled and supported by browser |
| `showServerInfo` | `true` when listings enabled | May emit server info on listing pages if directory listings are turned on |

These defaults reflect Tomcat 11 documentation; live settings in `conf/web.xml` or your app's `WEB-INF/web.xml` can differ.

### 4.3. Keeping `listings=false` Does Not Protect Every File

If `/public/reports/` contains:

```text
public/reports/
├── daily.csv
├── customers.xlsx
└── backup.zip
```

`listings=false` only hides the directory index page. If a client **knows or guesses a filename**, direct requests like `/orders/public/reports/customers.xlsx` still succeed as static resources unless separately blocked.

Therefore:

- Never put internal documents inside the public tree.
- Never rely on "hard-to-guess URLs" as authorization.
- Never use `robots.txt` to protect documents; it is merely a crawler hint.
- For restricted documents, use authenticated/authorized download endpoints or scoped, time-limited signed URLs.

### 4.4. Keep `readonly=true`

`readonly=true` prevents writes/deletions **through DefaultServlet**. It does not prevent another application Servlet from implementing file upload or write endpoints.

Never switch `readonly=false` in production without an explicit requirement, strong authentication, authorization, destination-folder restrictions, and file-type validation. For WebDAV or file-management endpoints, audit every HTTP write method separately.

### 4.5. Caution with Precompressed Files

When `precompressed` is enabled, Tomcat can serve `app.js.br` or `app.js.gz` to encoding-capable clients. Tomcat docs warn that those compressed files are also directly reachable by URL.

If a security constraint covers the original filename without matching its compressed variants, identical content may leak via `.gz`/`.br` URLs. Keep sensitive files out of `DefaultServlet`-served paths altogether, and test compressed extensions whenever writing path-blocking rules.

### 4.6. Example Ensuring Directory Listings Stay Off for an Application

If configuring `DefaultServlet` explicitly, Tomcat supports declarations in `/WEB-INF/web.xml` or Tomcat-specific `/WEB-INF/tomcat-web.xml`. Example:

```xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
```

This snippet illustrates what goes inside a valid deployment descriptor; it is not a complete `web.xml`. Normally you do not need to duplicate this if Tomcat's defaults already fit. When overriding, verify all other mappings and application behavior.

## 5. Security Constraints, Filters, and Path Authorization

### 5.1. Locking Down a URL Namespace via `web.xml`

When internal endpoints belong solely to administrators, container-level security constraints can enforce access in a valid Jakarta Servlet descriptor:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin endpoints</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<security-role>
    <role-name>admin</role-name>
</security-role>
```

This requires role `admin` for `/admin/*` and requires a confidential transport per container setup. A working authentication method, Realm, or framework integration is still required; declaring roles without authentication does not enforce security.

Avoid restricting only `GET` if other HTTP methods can access or mutate data. Here, omitting `<http-method>` applies the constraint across all HTTP methods matching the pattern.

### 5.2. Denying an Entire Non-Public Namespace

Deny-all example blocking client requests to `/internal/*`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Never public</web-resource-name>
        <url-pattern>/internal/*</url-pattern>
    </web-resource-collection>
    <auth-constraint/>
</security-constraint>
```

An empty `<auth-constraint/>` with no roles means zero principals are authorized for that resource under the Servlet security model.

Treat this as an extra guard on URL namespaces. For JSPs/views rendered by Controllers, keep them inside `WEB-INF`. Never leave secrets inside a public namespace hoping a security constraint never gets broken in a future deploy.

### 5.3. Security Filters Must Account for Dispatcher Types

Servlet Filters match both URL patterns and `dispatcherTypes`, such as `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC`.

A filter mapped only to `REQUEST` does not automatically re-run when a servlet calls `forward()` to a JSP. If authorization lives inside such a filter, confirm it runs prior to rendering, or map additional dispatcher types only when genuinely appropriate.

Do not assume forwarding to a URL-constrained target enforces the same checks as a direct client request. Controllers must verify authorization themselves before choosing JSPs and populating data.

### 5.4. Private Paths Do Not Replace Record-Level Authorization

For instance, `/orders/download?id=123` may sit behind login yet still be insecure if any logged-in user can download order `123`.

Alongside authentication, enforce **object-level authorization**: is the caller permitted to access the exact record or file requested?

Scenarios to test:

- Can user A download user B's file simply by changing an ID?
- Can a `staff` user hit an `admin` endpoint via a different HTTP method?
- Can clients fetch unapproved uploaded files directly by URL?
- Can files be reached via path aliases or URL rewrite rules?

### 5.5. Do Not Confuse CORS with Access Control

CORS governs how browsers let cross-origin JavaScript read responses; it does not block requests from `curl`, backend services, or custom clients. Internal endpoints still require authentication, authorization, and network controls.

Likewise, hiding an admin menu link in HTML does not secure the admin URL.

## 6. WebResourceSet, Resource Mounts, and Symbolic Links

### 6.1. Tomcat Can Serve Resources Outside the WAR

Tomcat provides `<Resources>` on Contexts; `StandardRoot` integrates `PreResources`, `JarResources`, and `PostResources` from directories, JARs, or WARs. While convenient for externally managed assets, it expands what is exposed through the web application.

Example mount strictly for public assets:

```xml
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot">
        <PreResources
            className="org.apache.catalina.webresources.DirResourceSet"
            base="/srv/orders-public-assets"
            webAppMount="/assets"
            internalPath="/" />
    </Resources>
</Context>
```

When configured properly, files under `/srv/orders-public-assets` become accessible at `/orders/assets/...`.

**This is a public route.** Never place private keys, backups, database exports, or config files inside a public mount's `base`. Mounting an overly broad parent directory exposes unintended files across the web resource tree.

### 6.2. `allowLinking` Is a Sensitive Setting

In Tomcat's `StandardRoot`, `allowLinking` determines whether resource sets follow symlinks outside normal resource roots. Default is `false`. Enabling it risks exposing files outside the web root via symlinks.

Tomcat security documentation highlights that on **case-insensitive filesystems**, such as many Windows setups, changing `allowLinking` from its `false` default can defeat protections—even allowing direct access to `WEB-INF`.

Therefore:

- Keep `allowLinking=false` unless explicitly reviewed and justified.
- Never create symlinks from public asset paths into secret directories.
- Never mount `$CATALINA_BASE` or a project workspace as a public resource root.
- Verify canonical real paths whenever application code reads files directly.
- Audit symlinks, junctions, and Windows reparse points when running on Windows.

### 6.3. `docBase` Must Point Strictly to Web Application Contents

`docBase` is the Context's document base. Pointing it at an overly broad folder—such as a project root holding `.git`, `.env`, backups, or internal docs—exposes files outside `WEB-INF` to the container and `DefaultServlet`.

**Poorly designed** example:

```text
/srv/projects/orders/
├── .git/
├── .env
├── backup/
├── docs-internal/
└── web-content/
```

Never set `docBase="/srv/projects/orders"` if only `web-content/` is meant to be public. Instead, build a clean WAR from vetted files or set `docBase` strictly to a dedicated deployment directory assembled by CI.

Tomcat's Context Reference also specifies rules for `docBase` inside vs. outside the Host `appBase` to avoid double deployment. Follow your exact version's rules when configuring external Context descriptors.

## 7. Operating System Permissions and Principle of Least Privilege

### 7.1. HTTP Access and Filesystem Access Are Separate Layers

A web client must be blocked from fetching `WEB-INF/web.xml` directly over HTTP, yet the Tomcat process must still read that file to configure the app. Thus:

- **Servlet container** governs what is servable over HTTP.
- **Filesystem ACLs/permissions** govern which OS users or processes can read/write files.
- **Application authorization** governs who can access business data once a servlet runs.

These three layers complement rather than replace each other.

### 7.2. Recommended Permission Matrix

| Location | Tomcat Runtime Account | Deployment/Config Account | Notes |
|---|---|---|---|
| Tomcat binaries in `CATALINA_HOME` | Read/execute | Write during upgrades | Prevent runtime edits to binaries |
| WAR and deploy directory | Read | Write on release | Avoid hot editing |
| `conf/server.xml`, Context XML | Read | Write via change process | Never place inside web root |
| Secret mounts | Read-only for needed secrets | Managed via secrets platform | Restrict ACLs, enable rotation |
| `logs` | Write/collect per policy | Ops job permissions | May contain sensitive data |
| `temp`, `work` | Write | Restricted | Compiled JSPs and temp files |
| Upload/private data volume | App-scoped read/write | Per data policy | Never map publicly |
| Backup store | Usually no access | Dedicated backup service | Encrypt and restrict ACLs |

Run Tomcat under a dedicated service account—never as `root` on Unix. The runtime account should not hold write permissions to `server.xml` or WAR deployment directories if your deployment model separates deployment privileges.

Example creating a dedicated private data folder on Linux:

```bash
sudo install -d -o tomcat -g tomcat -m 0750 /var/lib/orders/private
```

This assumes the `tomcat` account exists. Exact permissions depend on ops and deployment workflows; never run `chmod 777` to silence permission errors.

### 7.3. Privilege Boundaries Within the Same JVM

Filesystem ACLs do not isolate two WARs running inside the same Tomcat process under the same OS user. An untrusted WAR can read files accessible to the Java process.

Tomcat therefore assumes deployed web applications are trusted. For multi-tenant or differing-trust workloads, separate Tomcat processes/containers/VMs, service identities, and secret stores rather than relying on per-WAR `WEB-INF` separation.

Tomcat 11 removed support for running under Java's `SecurityManager`; do not recommend Tomcat 9's `SecurityManager` as a supported isolation layer on Tomcat 11.

### 7.4. Protecting `work`, `temp`, and Logs

Jasper compiles JSPs into Java classes inside `work`. Temporary uploads and library scratch files may use `java.io.tmpdir`, usually pointing to `$CATALINA_BASE/temp` under Tomcat startup scripts.

Never expose these directories as static locations in reverse proxies. Enforce proper backups, retention, and ACLs since dumps and logs can contain request parameters, stack traces, or application data.

## 8. Reverse Proxies/CDNs Can Break Default Protections

### 8.1. When a Proxy Serves Files Directly, Tomcat Loses Control

Suppose a browser requests:

```text
https://example.test/orders/WEB-INF/web.xml
```

If forwarded to Tomcat over a Connector in a standard setup, the Servlet container blocks direct file retrieval. However, if Nginx or Apache HTTP Server uses an `alias` or `DocumentRoot` pointing straight into the unpacked WAR directory, the proxy can read and return the file **bypassing Tomcat's `WEB-INF` protection**.

This is an architectural flaw: Tomcat cannot enforce Servlet security rules on files served directly by an upstream web server.

### 8.2. Properly Scoped Static Asset Mapping Example

A controllable pattern lets the proxy serve only a dedicated, vetted folder of public assets:

```nginx
location /orders/assets/ {
    alias /srv/orders-public-assets/;
    autoindex off;
}
```

`/srv/orders-public-assets/` must hold zero secrets or access-controlled user files. `autoindex off` only disables directory listings—it does not protect files whose names are known.

Never point `alias` at:

```text
$CATALINA_BASE/
$CATALINA_BASE/conf/
$CATALINA_BASE/work/
$CATALINA_BASE/logs/
$CATALINA_BASE/webapps/orders/
```

to serve static assets to clients. If extracting CSS/JS from the app, publish a separate public-only asset artifact or proxy requests through Tomcat's properly secured `DefaultServlet`.

### 8.3. URI Normalization Between Proxy and Tomcat

Two tiers can interpret paths differently, especially with:

- `..` or percent-encoded dot segments.
- Encoded slashes `%2F` or backslashes `%5C`.
- Path parameters such as `;name=value`.
- Repeated consecutive slashes.
- Case differences on filesystems.

If the proxy checks rules against raw URLs while Tomcat normalizes to another path, proxy rules can fail to match the final target resource.

Tomcat's Security Considerations advise defense in depth: **keep Tomcat securely configured even behind a reverse proxy**. Never relax settings like `encodedSolidusHandling`, `allowBackslash`, or URI normalization just to "make odd URLs work" without assessing security impact.

### 8.4. CDNs and Caches Also Need Governance

Never accidentally cache private documents such as invoices, reports, authorized downloads, or token-bearing responses. Set strict `Cache-Control` headers on sensitive content and verify CDN cache keys, cookies, and auth header behavior.

Public static assets can use long fingerprinted caching, yet private resources must never share the same prefix merely for deployment convenience.

## 9. Uploads Must Not Live Inside the Public Tree

### 9.1. Upload Storage Principles

User-submitted files are never safe merely because their extension is `.jpg`, `.pdf`, or `.txt`. Attackers can upload HTML/JavaScript, active-content documents, or spoofed formats.

A safe design should:

1. Store uploads in a folder or object store **outside the document root and outside the WAR**.
2. Generate server-side storage keys rather than using raw client filenames as paths.
3. Enforce size limits, part counts, allowed extensions, and content validation.
4. Inspect file signatures/types where appropriate; client-sent `Content-Type` is untrusted.
5. Scan for malware when risk and threat models warrant it.
6. Record metadata for owner, moderation status, and access rights.
7. Allow downloads solely through authenticated/authorized endpoints or scoped signed URLs.
8. Disable script execution if storage is ever web-reachable.

Never store uploads inside `webapps/orders/public/uploads`. Redeploys can wipe uploaded files, and unvetted uploads become directly downloadable.

### 9.2. Never Trust Client Filenames

Filenames such as:

```text
../../config.xml
..\..\secret.txt
webshell.jsp
invoice.html
report.pdf.exe
```

must never be concatenated onto storage paths. Sanitize display filenames safely for metadata, use random storage keys on disk/storage, and never let client input determine write locations.

In Servlet multipart uploads, `Part.getSubmittedFileName()` returns user-controlled input and must be treated as untrusted.

### 9.3. Controlled Download Model

Processing flow:

```mermaid
sequenceDiagram
    participant U as Client
    participant S as Download Servlet
    participant DB as Metadata database
    participant FS as Private file store

    U->>S: GET /orders/download?id=opaque-id
    S->>S: Authenticate user
    S->>DB: Look up metadata by opaque ID
    DB-->>S: Owner, storage key, status
    S->>S: Check authorization for exact file
    alt Unauthorized
        S-->>U: 403 or 404 per policy
    else Authorized
        S->>FS: Read file via server-managed storage key
        FS-->>S: Byte stream
        S-->>U: Response with safe headers
    end
```

Clients supply only an opaque ID. The server resolves the storage key and verifies the caller owns or is permitted to read that file. Never accept raw paths from requests.

### 9.4. Preventing Path Traversal and Symlink Escapes

When using local filesystems with a server-managed storage key, verify the final resolved path stays within the private root. Example:

```java
Path root = Path.of("/var/lib/orders/private").toRealPath();

Path candidate = root.resolve(storageKey).normalize();
Path actual = candidate.toRealPath(); // Follow symlinks to real target.

if (!actual.startsWith(root) || !Files.isRegularFile(actual)) {
    throw new SecurityException("Invalid file location");
}

// Read file only after enforcing business authorization for this record.
```

This assumes `storageKey` is server-generated/validated, never taken from `request.getParameter("path")`. `toRealPath()` throws `IOException` if the file is missing; map errors to `404` or an appropriate status without revealing directory paths.

Against attackers capable of swapping symlinks mid-request, check-then-open can face **TOCTOU races**. Keep storage write permissions tight, use race-safe/no-follow open APIs or object storage if your threat model requires it. Canonical path checks never substitute for filesystem ACLs.

### 9.5. Download Response Headers

A controlled download response can emit:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="invoice.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Depending on file type and UX needs, `inline` may replace `attachment`. Never copy raw client-supplied filenames into response headers without proper validation and encoding. Sensitive documents require strict caching policies—never expose private files at permanently cacheable public URLs.

## 10. Files Commonly Exposed by Mistake

### 10.1. Configuration Files and Secrets

Files that must not reside in public namespaces:

```text
.env
application-prod.properties
application.yml          # If holding secrets or sensitive internal endpoints
config.json              # If holding tokens or private endpoints
credentials.json
keystore.p12
server.xml
tomcat-users.xml
private-key.pem
```

Not every config file is a secret, yet any file holding credentials or environment-specific internal details must never be served directly. Supply real secrets via a secret manager or controlled runtime injection rather than committing them into WARs.

### 10.2. Backups, Logs, Sources, and Build Artifacts

Exclude from web roots:

```text
.git/
.svn/
backup/
old/
logs/
tmp/
debug/
*.bak
*.old
*.zip
*.war
*.jar
*.class
*.sql
*.dump
*.map        # If source maps reveal source code not intended for public release
```

Renaming a file to `.bak` does not make Tomcat treat it as secret. Inside a public document tree with static serving enabled, it remains downloadable.

Never rely solely on an extension blacklist for protection. A stronger strategy is an **allowlist of content approved for packaging/placement in the public tree**.

### 10.3. Debug Pages, JSP Source, and Exception Details

In production:

- Never deploy debug pages that list directories, dump `ServletContext` resources, or print environment variables.
- Never leave log viewers or stack-trace endpoints publicly open without strict access control.
- Prevent `ErrorReportValve` or JSP error pages from leaking internal technical details to clients.
- Never expose servlet source, build configs, or compiled JSP outputs from `work`.
- Write detailed errors to access-controlled internal logs; return minimal safe messages to clients.

Tomcat Security Considerations note `ErrorReportValve` settings such as `showReport=false` and `showServerInfo=false` to trim technical disclosure in error responses. Verify exact options against your running Tomcat version.

## 11. Security Checks Before and After Deployment

### 11.1. Inspecting WAR Contents

Before publishing:

```bash
unzip -l orders.war
```

Audit for:

- `.env`, `backup.zip`, `private-key.pem`, or sensitive test files?
- Internal JSPs placed under `WEB-INF/views`?
- Public assets separated cleanly from internal configs?
- Any JARs bundling `META-INF/resources` needing review?
- Dependencies carrying unintended demo pages or source maps?
- Uploaded files, logs, or runtime data swept into the WAR?

Listing archives alone cannot catch everything. Pair it with CI secret scans, SBOM checks, and public-file allowlists.

### 11.2. Testing Direct HTTP Access to Protected Paths

In staging, after deploying under `/orders`, test:

```bash
# Check status codes only, without printing resource contents to terminal.
curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/WEB-INF/web.xml"

curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/WEB-INF/views/orders.jsp"

curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/META-INF/MANIFEST.MF"

curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/public/css/site.css"
```

In a properly configured app, direct requests to `WEB-INF` and `META-INF` never return internal contents; `404` is expected per Servlet spec. Valid public assets return `200` (or auth status if protected by design).

If an expected-private URL returns `200`, inspect the actual response body in a test environment to tell whether it is a login redirect/page or an actual file leak. Never judge solely by status code while ignoring reverse proxies.

### 11.3. Testing Both Through the Proxy and Directly Against Tomcat

Run two test groups:

1. Direct requests to Tomcat on the internal staging network to verify container protections.
2. Requests via the public hostname/reverse proxy to catch misconfigured `alias` or cache/mapping rules.

Two URLs targeting the same resource:

```text
http://tomcat-staging.internal:8080/orders/WEB-INF/web.xml
https://staging.example.test/orders/WEB-INF/web.xml
```

Neither may return internal file contents. If only the proxy returns the file, suspect the proxy is serving the filesystem directly instead of forwarding to Tomcat.

### 11.4. Testing Normalization and Traversal in Authorized Environments

In organization-owned staging environments, test:

- Case variations of `WEB-INF`.
- `..` segments and percent-encoded dot segments.
- Encoded slashes/backslashes.
- Path parameters.
- Multiple consecutive slashes in URLs.
- Symlinks/junctions pointing outside the public root.
- Proxy path rewrites or aliases.

Status-only check example:

```bash
curl --path-as-is -sS -o /dev/null -w "%{http_code}\n" \
  "http://localhost:8080/orders/public/%2e%2e/WEB-INF/web.xml"
```

Expected statuses can be `400`, `403`, or `404` depending on settings; what matters is **internal files are never returned**. Run path-traversal tests only against systems you are authorized to test, and avoid printing sensitive data to logs or terminals.

### 11.5. Automated Security Test Matrix

Tests should assert:

| Category | Pass Condition |
|---|---|
| Static public assets | Expected assets are reachable |
| Internal JSPs | Unreachable directly; render only via authorized controller |
| `WEB-INF/web.xml` and `WEB-INF/classes` | Zero internal bytes returned to clients |
| WAR `META-INF` | No metadata contents returned directly |
| JAR `META-INF/resources` | Only approved assets exposed |
| `/internal/*` endpoints | Unreachable directly by anyone |
| `/admin/*` endpoints | Denied to regular users |
| File downloads A/B | User A cannot download User B's private files |
| Uploads | Filename traversal cannot escape private storage |
| Proxy aliases and URI normalization | Cannot bypass container or security constraints |
| Post-redeploy | No new backup files or unintended source maps appear in public root |

Test unauthenticated requests, low-privilege roles, admin roles, and invalid tokens. For multi-method endpoints, test every HTTP method if writes or deletions exist.

## 12. Incident Response Procedure When Resource Exposure Is Found

Suppose testing reveals `/orders/public/backup.sql` returns a database dump.

1. **Scope:** identify the URL, file, Host, Context, reverse proxy, and when the file appeared.
2. **Block access:** remove the file from public reach, fix resource mounts/aliases, and purge/block caches or CDNs.
3. **Assess data:** classify exposed data—check for passwords, tokens, personal data, or source code.
4. **Revoke secrets:** if credentials were exposed, rotate/revoke them immediately; deleting the file does not revoke leaked secrets.
5. **Investigate access:** inspect access logs, CDN logs, audit trails, and deployment artifacts with proper log access controls.
6. **Fix release source:** remove the file from build outputs and add CI checks so it cannot recur.
7. **Remediate everywhere:** check all sibling nodes/instances, public backups, caches, and old deployments.
8. **Verify:** re-run direct-path, proxy-path, alias/symlink tests, and inspect post-deploy artifacts.
9. **Report:** document impact and escalate per organizational security and data-protection policies.

If sensitive data may have been downloaded, never assume "nobody knew the URL" to skip investigation. Automated bots, scanners, and path-discovery tools routinely probe public files.

## 13. Hands-On: Deploying the `orders` Application Securely

Suppose the application has three requirements:

- Render an order list UI via JSP.
- Serve public CSS/JavaScript.
- Allow logged-in users to download private invoices.

### Step 1 — Separate Resource Trees Clearly

```text
orders.war
├── public/
│   ├── css/site.css
│   ├── js/app.js
│   └── images/logo.svg
└── WEB-INF/
    ├── web.xml
    ├── views/
    │   ├── orders.jsp
    │   └── invoice.jsp
    ├── classes/
    └── lib/

/var/lib/orders/private/
└── <generated-storage-keys>

/srv/orders-public-assets/
└── approved-static-files/
```

`/srv/orders-public-assets` is unnecessary if all public assets already live inside the WAR. Use external mounts only with a clear operational rationale.

### Step 2 — Guard Controller Entry Points

Define `/orders` and `/invoices/*` routes via Servlets or framework controllers. Verify login, roles, and per-order ownership before fetching data.

Controllers forward to `/WEB-INF/views/orders.jsp` or `/WEB-INF/views/invoice.jsp`. Browsers never request internal JSP URLs directly.

### Step 3 — Provision Private Storage and OS Permissions

Create the private folder outside the document root, granting access strictly to the Tomcat runtime account. Never create symlinks from web root to private storage, and never expose that folder via a public Nginx `alias`.

### Step 4 — Download via Opaque IDs

Clients call `GET /orders/download?id=...`. The Servlet looks up metadata, verifies user authorization for that file, and streams bytes from private storage using the server-managed key.

Never accept `GET /orders/download?path=/var/lib/orders/private/...`, and never let path tweaks read another user's files.

### Step 5 — Audit Server Configuration

Verify:

- Tomcat `DefaultServlet` retains `listings=false`, `readonly=true`.
- `WEB-INF` and `META-INF` are never directly servable.
- `allowLinking` is disabled unless explicitly required and vetted.
- `WebResourceSet` mounts only approved static folders.
- Reverse proxies have no `alias` into `webapps`, `conf`, `work`, or `logs`.
- Zero backups, `.env` files, or stray generated files reside in the public WAR.
- App runs under a least-privilege service account.

### Step 6 — Run Security Smoke Tests

Test downloads with valid cookies and cross-user cookies. Probe protected paths with `curl` to confirm no leaks. Test both internal Tomcat endpoints and public proxy domains.

### Step 7 — Monitor Post-Deployment

Log notable access denials, path-normalization errors, `WEB-INF` probe attempts, and download anomalies. Never log session cookies, secrets, or file contents in access logs.

### Step 8 — Prevent Regressions in CI/CD

In CI/CD, run secret scans, list WAR contents, and inspect dependency `META-INF/resources`. Add integration tests verifying internal JSPs are non-public and invoice downloads cannot be bypassed via path or ID tampering.

## 14. Common Mistakes

| Mistake | Why It Is Dangerous | Remedy |
|---|---|---|
| Placing internal JSPs at WAR root | Clients call them directly, bypassing Controller model setup | Place under `WEB-INF/views`; forward after authz checks |
| Assuming `WEB-INF` protects all WAR secrets | Artifacts, processes, and backups still read them | Manage secrets outside WARs |
| Assuming nothing in `WEB-INF/lib/*.jar` is public | JAR `META-INF/resources` is designed for public exposure | Audit dependency/JAR resources |
| Relying solely on `listings=false` | Known filenames remain downloadable | Never put private files in public tree |
| Setting `readonly=false` for uploads | `DefaultServlet` may allow altering/deleting web resources | Handle uploads via dedicated endpoint to private storage |
| Enabling `allowLinking=true` casually | Symlinks/case-insensitive FS can expose sensitive paths | Keep default `false`; audit if an exception is needed |
| Pointing Nginx `alias` at WAR folder | Bypasses Servlet container protections | Serve dedicated public asset folder or proxy to Tomcat |
| Mounting whole project folder as `PreResources` | Exposes `.git`, backups, and config files | Mount strictly approved asset directory |
| Using uploaded filename as storage path | Path traversal, overwrites, or executable uploads | Server-generated keys, private volume |
| Download endpoint taking raw path | Can read arbitrary files outside scope | Opaque ID, ownership check, canonical path guard |
| Treating CORS as authentication | Non-browser clients bypass CORS freely | Enforce server-side authn/authz |
| Hiding admin links in HTML | URLs remain directly callable | Enforce role-based and object-level authorization |
| Leaving backups in `public/` | Old dumps/archives are directly downloadable | Keep backups outside `appBase`/document root |
| Assuming Tomcat 404 protects proxy aliases | Proxy can serve files directly from disk | Test both proxy public routes and internal routes |
| Running Tomcat as `root` | Maximizes blast radius on compromise | Use least-privilege service account |
| Testing only HTTP 200/404 status | `200` might be a login screen—or a real file leak | Inspect bodies, authz, and URLs across every tier |

## 15. Pre-Publish WAR Checklist

### Application Structure

- [ ] Public assets reside under approved prefixes such as `/public/`.
- [ ] Internal JSPs and server-side templates live inside `WEB-INF`.
- [ ] No `.env`, keys, exports, backups, or sensitive logs packaged in web root.
- [ ] `WEB-INF/classes` and `WEB-INF/lib` hold only runtime necessities.
- [ ] Audited `META-INF/resources` across all dependency JARs.
- [ ] No unintended public JSP/debug endpoints.
- [ ] Uploaded and generated runtime data stored outside the WAR.

### Tomcat and OS Configuration

- [ ] `DefaultServlet` `listings=false` and `readonly=true` absent an approved exception.
- [ ] `allowLinking` not enabled arbitrarily.
- [ ] `docBase` and `WebResourceSet` mounts strictly scoped.
- [ ] `CATALINA_HOME`/`CATALINA_BASE/conf`/`logs`/`work`/`temp` not publicly mapped.
- [ ] Runtime account is non-`root` with least privilege.
- [ ] Secrets supplied via controlled runtime mechanisms.
- [ ] Manager/JMX and debug pages closed to the public Internet.
- [ ] Error pages omit stack traces and source fragments.

### Routing, Application, and Proxies

- [ ] Controllers verify authorization before forwarding to JSPs.
- [ ] Admin endpoints enforce authentication and role authorization.
- [ ] Download endpoints verify authorization on **the specific target file**.
- [ ] Upload endpoints never let raw client paths determine write destinations.
- [ ] Proxies/CDNs do not bypass `WEB-INF` or security constraints.
- [ ] Tested URL normalization, symlinks, and path traversal on staging.
- [ ] CORS is not substituted for authentication.
- [ ] Obscure URLs or `robots.txt` are not used for protection.

### Post-Deployment Verification

- [ ] Direct `GET` to `/WEB-INF` and `/META-INF` returns no file contents.
- [ ] JSPs under `WEB-INF/views` render only via authorized routes.
- [ ] Public CSS/JS loads properly.
- [ ] User A cannot download User B's private files.
- [ ] Uploads never become public assets without authorization.
- [ ] Tested directly against Tomcat **and** through reverse proxy/public domain.
- [ ] No new backups, source maps, or keys appear after redeploy.
- [ ] Logs and security alerts contain zero secrets.

## 16. Key Takeaways

- **URL-accessible resources** are not equivalent to **files packaged in a WAR**. Classify public/static, internal/server-side, and private data separately.
- The Servlet specification blocks direct HTTP access to a web application's `WEB-INF` and `META-INF`, yet server code can still read them via `ServletContext` and leak them through buggy servlets.
- **Critical exception:** files under `META-INF/resources` inside JARs in `WEB-INF/lib` can be exposed at the context root; audit all dependencies.
- Keep internal JSPs under `WEB-INF/views` and let Controllers `forward()` only after authentication, authorization, and model preparation.
- `DefaultServlet` `listings=false` does not block downloading known filenames. `readonly=true` does not protect application-implemented write endpoints.
- Never enable `allowLinking` or mount external folders into the web resource namespace without a security review.
- Reverse proxies can bypass Tomcat's built-in protections if configured to serve the WAR directory or mis-alias internal paths.
- Keep uploads, backups, logs, compiled JSPs, and secrets outside the document root with strict OS permissions and access policies.
- Private downloads require authentication, object-level authorization, server-managed storage keys, and path/symlink checks.
- Defense requires multiple layers: Servlet security, OS permissions, reverse proxy alignment, secret management, CI scans, and real verification tests.

## Official References

Configuration examples reference Apache Tomcat 11.0.x and Jakarta Servlet 6.1, verified **28/11/2026**. When using Tomcat 9 or 10.x, consult documentation for that exact branch and adjust `jakarta.servlet` / `javax.servlet` namespaces accordingly.

- [Jakarta Servlet 6.1 Specification — Web Applications, WEB-INF/META-INF, and JAR Resources](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet 6.1 API — ServletContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html)
- [Apache Tomcat 11 — Default Servlet Reference](https://tomcat.apache.org/tomcat-11.0-doc/default-servlet.html)
- [Apache Tomcat 11 — Resources Component](https://tomcat.apache.org/tomcat-11.0-doc/config/resources.html)
- [Apache Tomcat 11 — Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Deployment How-To](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
