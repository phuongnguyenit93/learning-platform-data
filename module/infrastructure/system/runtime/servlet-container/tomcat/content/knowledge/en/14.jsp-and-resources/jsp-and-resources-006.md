# Welcome Files, MIME Types, and Error Page Mappings

## 1. Lesson Objectives

Apache Tomcat does more than invoke Servlets to process requests. When running Java web applications, Tomcat also resolves landing pages for directory URLs, serves CSS/JavaScript/images with proper content types, and dispatches internally to error pages when requests fail. These three mechanisms connect directly to `DefaultServlet`, JSP Servlet, Servlet mappings, and per-application configuration.

After this lesson, you will be able to:

- Explain how Tomcat locates a welcome file when a client visits the context root or a subdirectory.
- Configure `welcome-file-list` in `WEB-INF/web.xml`, distinguishing static HTML/JSP pages from mapped Servlets.
- Understand how `DefaultServlet`, JSP Servlet, Context path, and mapping precedence affect static resources.
- Specify MIME types for file extensions and distinguish MIME type from charset.
- Set `Content-Type` properly on responses produced by Servlets/JSPs, avoiding mislabeling HTML, JSON, or binary files.
- Use `error-page` to handle HTTP failures by status code or by exception type.
- Distinguish `sendError`, `setStatus`, `sendRedirect`, and `RequestDispatcher.forward` in error handling lifecycles.
- Read standard `ERROR` dispatch request attributes without exposing sensitive information.
- Verify welcome-file, MIME, and error-page behavior using `curl`, logs, and a sample web application.
- Diagnose 404, 500, wrong-charset, browser MIME-blocking, and post-commit response error scenarios.

In the main examples, the application is packaged as `catalog.war`, deployed at context path `/catalog` on Tomcat 10.1 using Jakarta Servlet 6.0. Tomcat 9 uses the `javax.servlet` namespace instead of `jakarta.servlet`, and the `web.xml` schema must match the corresponding Servlet Specification.

## 2. Three Mechanisms in the HTTP Request Path

Tomcat selects the Host and Context before applying resource-handling rules inside a web application. Once the Context is chosen, requests for directories, static files, JSPs, or Servlets take different processing branches.

~~~mermaid
flowchart TD
    A[Client sends HTTP request] --> B[Connector parses HTTP]
    B --> C[Catalina selects Host and Context]
    C --> D{Where does request go?}
    D -->|Directory or context root| E[Check welcome file]
    D -->|Static file| F[DefaultServlet or matching mapping]
    D -->|JSP or Servlet route| G[Servlet / JSP Servlet]
    E --> H[Select resource or Servlet mapping]
    H --> F
    H --> G
    F --> I{Processing outcome}
    G --> I
    I -->|Success| J[Response + Content-Type]
    I -->|Error status or exception| K[Error dispatch / error page]
    K --> L[Error response with appropriate status]
~~~

The diagram is a high-level model and does not replace the Servlet mapping algorithm. A Servlet or Filter may intercept a request before `DefaultServlet` is reached; an API endpoint may generate responses directly without JSPs or static files.

| Mechanism | Question It Solves | Common Configuration Location |
|---|---|---|
| Welcome file | When a client requests `/catalog/`, which page or route opens? | `WEB-INF/web.xml` or inherited `web.xml` configuration |
| MIME mapping | Which `Content-Type` is advertised for `.css`, `.svg`, `.webp`, or `.json` files? | `WEB-INF/web.xml` or Tomcat's `conf/web.xml` |
| Error page | If a request fails with 404, 500, or an exception, which error page renders? | `WEB-INF/web.xml`; Host/Connector-level errors may be handled by other container configs |

## 3. Sample Application Structure

~~~text
catalog.war
├── index.html
├── assets/
│   ├── css/site.css
│   ├── js/app.js
│   ├── images/logo.svg
│   └── images/banner.webp
├── docs/
│   └── index.html
├── public/
│   └── sample.csv
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/catalog/StatusServlet.class
    └── views/
        ├── catalog.jsp
        └── errors/
            ├── not-found.jsp
            ├── server-error.jsp
            └── unexpected.jsp
~~~

`index.html` and `assets` sit in the web document root, so clients can request them directly unless blocked by security rules or another Servlet mapping. JSPs under `WEB-INF/views` are strictly for internal access, such as forwards from controllers or error dispatches.

For public resource files, `DefaultServlet` is usually the component reading the file and writing the response. When a request requires JSP execution, the JSP Servlet compiles or executes the JSP as a Servlet and writes the corresponding response.

## 4. What Is a Welcome File?

A welcome file is a resource name that the Servlet container tries when a URL targets a directory or context root without specifying a filename.

Suppose we have:

~~~text
catalog/
├── index.html
├── welcome.jsp
└── docs/
    └── index.html
~~~

With an appropriate `welcome-file-list`:

- `GET /catalog/` can be served by `/catalog/index.html`.
- `GET /catalog/docs/` can be served by `/catalog/docs/index.html`.
- `GET /catalog/missing/` does not automatically generate a welcome page if no matching resource or mapping exists under that folder.

Welcome files are not a general-purpose routing system for all URLs. They are a mechanism to pick a default resource at a directory path according to Servlet container rules.

### 4.1. Configuring welcome-file-list

In `WEB-INF/web.xml`:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
    <welcome-file>home</welcome-file>
</welcome-file-list>
~~~

Tomcat evaluates names in declared order according to resource/mapping matching rules. If `index.html` exists, it can be picked before `index.jsp`. When `index.html` is absent, the container considers the next entry. An entry like `home` can match an appropriate Servlet mapping rather than having to be a physical file.

Welcome-file entries are relative to the directory being requested:

- Write `index.html` instead of `/index.html`.
- Write `docs/start.html` if targeting a fixed subpath from the location where it applies; note it is resolved relative to each directory URL being processed.
- Ensure letter case matches exact filenames, especially when moving from Windows to Linux.
- Do not put an absolute URL with scheme or hostname inside `welcome-file-list`.

The list is declared at the web application level, not per individual page. Tomcat's global `web.xml` defines defaults, yet an application's `web.xml` can declare its own list to avoid relying on Tomcat installation defaults.

### 4.2. A Welcome File Can Be a Servlet

Suppose the application has a Servlet controlling the landing page:

~~~java
package com.example.catalog;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/home")
public class HomeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        request.setAttribute("title", "Product Catalog");
        request.getRequestDispatcher("/WEB-INF/views/catalog.jsp")
               .forward(request, response);
    }
}
~~~

`WEB-INF/web.xml` can specify:

~~~xml
<welcome-file-list>
    <welcome-file>home</welcome-file>
</welcome-file-list>
~~~

When a user visits `/catalog/`, the container can match `/home` as the welcome target. The controller runs first, prepares data, and forwards to a JSP inside `WEB-INF`. This pattern is useful when the landing page must check sessions, enforce permissions, or load service data.

Do not try to make `/WEB-INF/views/catalog.jsp` a public welcome-file URL. JSPs inside `WEB-INF` are protected from direct client requests; route through a controller and forward internally to render that view.

### 4.3. Trailing Slash on URLs

Directories are normally accessed via URLs ending in `/`. Examples:

~~~text
http://localhost:8080/catalog/
http://localhost:8080/catalog/docs/
~~~

A request to `/catalog` may be redirected by Tomcat to `/catalog/` to normalize the path. Likewise, adding a trailing `/` to subdirectory URLs depends on mappings and how the server handles the resource.

This matters because relative URLs in HTML are resolved by browsers against the current URL. With a trailing `/`, a reference like `css/site.css` resolves differently than at `/catalog` without a trailing `/`.

When generating links in JSPs, prefer building paths from the context path instead of relying on fragile relative URLs:

~~~jsp
<link rel="stylesheet"
      href="${pageContext.request.contextPath}/assets/css/site.css">
~~~

### 4.4. No Welcome File Found

If no welcome-file entry matches a file or Servlet mapping, Tomcat may return `404` or perform directory handling per `DefaultServlet` and application settings.

Tomcat's `DefaultServlet` has a `listings` parameter, typically `false` by default, preventing automatic directory file listings. Never enable directory listings in production just to avoid a `404` on a folder missing a welcome file. Provide an explicit page or route instead.

## 5. Servlet Mapping Precedence and DefaultServlet

The mere presence of a file in the WAR does not guarantee `DefaultServlet` will serve it. The Servlet container prioritizes matching Servlet mappings first.

General Servlet mapping precedence rules:

1. Exact match: e.g., `/health`.
2. Longest path-prefix match: e.g., `/api/*`.
3. Extension mapping: e.g., `*.jsp`.
4. Default mapping: e.g., `/`, typically handled by `DefaultServlet`.

Example `web.xml`:

~~~xml
<servlet-mapping>
    <servlet-name>api</servlet-name>
    <url-pattern>/assets/*</url-pattern>
</servlet-mapping>
~~~

If Servlet `api` is actually declared and mapped as above, `GET /catalog/assets/css/site.css` routes to `api` rather than `DefaultServlet`. The CSS file still exists inside the WAR, yet is not served as a static file as expected.

When a welcome file fails to work, inspect resource paths, exact/prefix/extension mappings, Filters, and security constraints—not just whether `index.html` exists.

### 5.1. JSP Servlet and JSP Files

Tomcat uses Jasper as its JSP engine, typically with a JSP Servlet handling JSP URLs via mappings such as `*.jsp` and `*.jspx`. JSPs are translated into Servlets, compiled, and executed. That differs from serving raw bytes of an HTML file.

With `/index.jsp` in the web root, `/catalog/index.jsp` can be accessed directly. With `/WEB-INF/views/catalog.jsp`, clients cannot call that URL directly; the application uses `RequestDispatcher.forward` to render internally.

If the JSP Servlet definition is removed or misconfigured, JSP requests may return `404`, `500`, or behave incorrectly. Never let `DefaultServlet` serve `.jsp` files as plain static files, as that risks exposing JSP source code.

## 6. MIME Type: Telling the Client What the Body Contains

A MIME type, also called a media type, normally appears in the HTTP `Content-Type` response header:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css

body { color: #333; }
~~~

Browsers and HTTP clients rely on `Content-Type` to decide how to interpret the response. Examples:

| Resource Type | Typical Media Type |
|---|---|
| HTML page | `text/html` |
| CSS | `text/css` |
| JavaScript | `text/javascript` |
| JSON | `application/json` |
| SVG | `image/svg+xml` |
| WEBP | `image/webp` |
| PNG | `image/png` |
| CSV | `text/csv` |
| PDF | `application/pdf` |
| Unknown byte stream | `application/octet-stream` |

A media type is not a data conversion. If a file actually contains HTML yet is served as `application/json`, Tomcat will not automatically convert HTML into JSON. Browsers may reject or misrender a response even when the HTTP status is `200`.

### 6.1. Configuring mime-mapping in web.xml

In `web.xml`, an application can map extensions to media types:

~~~xml
<mime-mapping>
    <extension>webp</extension>
    <mime-type>image/webp</mime-type>
</mime-mapping>
<mime-mapping>
    <extension>csv</extension>
    <mime-type>text/csv</mime-type>
</mime-mapping>
<mime-mapping>
    <extension>avif</extension>
    <mime-type>image/avif</mime-type>
</mime-mapping>
~~~

Extensions are declared without a leading dot—for example `csv` rather than `.csv`. Mapping rules inspect the resource filename extension; they do not inspect magic bytes inside the file to prove the contents match the declared type.

Tomcat includes many common mappings in `conf/web.xml`. Application-level mappings add or override needed content types. For unmapped extensions, default `Content-Type` behavior depends on the container and execution path; do not rely on unverified container fallbacks in your application.

### 6.2. ServletContext.getMimeType

An application can query the configured media type for a filename:

~~~java
String mime = getServletContext().getMimeType("report.csv");
if (mime == null) {
    mime = "application/octet-stream";
}
~~~

`getMimeType` relies on the filename/path and MIME mappings, not real file-content inspection. It can return `null` when unknown. Do not use its result to trust that a user-uploaded file is safe.

### 6.3. Setting Content-Type on Servlet Responses

A Servlet generating JSON must set an appropriate `Content-Type`:

~~~java
response.setCharacterEncoding("UTF-8");
response.setContentType("application/json");
response.getWriter().write("{\"status\":\"ok\"}");
~~~

Or:

~~~java
response.setContentType("application/json;charset=UTF-8");
response.getWriter().write("{\"status\":\"ok\"}");
~~~

Configuring a MIME mapping for `.json` does not automatically make a Servlet's response `application/json`; the Servlet must set the header itself when generating a body.

Binary responses such as PDF or ZIP normally use `getOutputStream`, whereas text/JSON/HTML normally use `getWriter`. Never mix `getWriter` and `getOutputStream` on the same response.

### 6.4. MIME Type Differs from Charset

MIME type describes the data format; charset describes how bytes decode into characters for text-based content types:

~~~http
Content-Type: text/html; charset=UTF-8
~~~

Example with JSP:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head><meta charset="UTF-8"><title>Catalog</title></head>
<body><h1>Welcome to the store</h1></body>
</html>
~~~

Here `pageEncoding` controls how Jasper reads the JSP source; the `charset` inside `contentType` controls the response encoding sent to the client. Both should align with the source file and response, especially when Vietnamese text is present.

In a Servlet, set character encoding before calling `getWriter` or before the response is committed. After that point, changing the charset may no longer take effect as expected.

Do not confuse response charset with Connector `URIEncoding` or `request.setCharacterEncoding`. Those are distinct settings applying to request URIs, request bodies/parameters, and response output respectively.

### 6.5. Preventing MIME Sniffing When Serving User Content

Some clients try to guess media types from content bytes. This is dangerous if an uploaded file contains HTML/JavaScript yet the server declares an ambiguous type.

For application-controlled responses, you can include:

~~~http
X-Content-Type-Options: nosniff
~~~

This header helps prevent browsers from reinterpreting content inconsistently with `Content-Type`. However, it does not replace validating uploaded files, checking access permissions, and picking an appropriate `Content-Disposition` for downloads.

Store user-uploaded files outside the document root, stream them via a protected endpoint, and set `Content-Type` based on verified metadata. If the file must not open inline in the browser, you can send:

~~~http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.bin"
X-Content-Type-Options: nosniff
~~~

When filenames come from users, sanitize special characters and validate input before constructing `Content-Disposition`; never concatenate untrusted strings directly into HTTP headers.

## 7. Mapping Error Pages in web.xml

A web application can declare error-handling targets via `<error-page>`. Two matching conditions exist:

- `error-code`: selects a page by HTTP status code, such as `404` or `500`.
- `exception-type`: selects a page when an unhandled exception propagates to the servlet container.

Example:

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/WEB-INF/views/errors/not-found.jsp</location>
</error-page>

<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/views/errors/server-error.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Exception</exception-type>
    <location>/WEB-INF/views/errors/unexpected.jsp</location>
</error-page>
~~~

`location` is a virtual path inside the same web application starting with `/`. It is not a filesystem path like `CATALINA_BASE/webapps/catalog/WEB-INF/...` and not an absolute URL to another site.

Placing error JSPs under `WEB-INF` is advantageous because clients cannot access them directly, yet the container can still dispatch internally when errors occur.

### 7.1. Error Dispatch Is Not an HTTP Redirect

When an error matches an `error-page` and the response is still modifiable, Tomcat performs an internal request dispatch to the configured `location`.

~~~mermaid
flowchart TD
    A[GET /catalog/item/999] --> B[Servlet handles request]
    B --> C{Result}
    C -->|200| D[Normal response]
    C -->|sendError 404| E[Container looks up 404 error-page]
    C -->|Unhandled exception| F[Container looks up exception mapping]
    E --> G[Internal ERROR dispatch]
    F --> G
    G --> H[Render JSP under WEB-INF]
    H --> I[Return error response to client]
~~~

The browser continues to see the original URL, e.g., `/catalog/item/999`, rather than changing to `/catalog/WEB-INF/views/errors/not-found.jsp`. The error HTTP status must remain accurate; rendering a friendly HTML page must not turn a `404` into `200`.

This differs from `sendRedirect`, which instructs the browser to make a new HTTP request and normally uses a `3xx` status code.

### 7.2. Precedence and Scope

When an unhandled exception occurs, the container finds the matching error page according to Servlet Specification rules, including matching superclasses where appropriate. `error-code` mappings handle status-based errors. Exact behavior when both exception and status mappings exist should be tested on your running Servlet/Tomcat version.

For example, an uncaught `IllegalArgumentException` can match an `exception-type` mapping for `java.lang.Exception`. A request calling `sendError(404)` looks for the `404` `error-code` mapping. If no mapping is configured by the app, Tomcat uses the container's default error response.

`error-page` entries in `WEB-INF/web.xml` are scoped to that Context. They do not necessarily handle errors at the reverse proxy, Connector, or Host level—such as requests failing to match a Host/Context, malformed HTTP request lines rejected before selecting an app, or failed TLS handshakes.

### 7.3. sendError vs. setStatus

To signal an HTTP error and allow `error-page` handling, Servlets normally call `sendError`:

~~~java
response.sendError(
        HttpServletResponse.SC_NOT_FOUND,
        "Resource not found");
return;
~~~

`sendError` sets the error status and triggers container error handling if conditions allow. Do not continue writing response output after calling `sendError`.

Conversely:

~~~java
response.setStatus(HttpServletResponse.SC_NOT_FOUND);
response.setContentType("application/json;charset=UTF-8");
response.getWriter().write("{\"error\":\"not_found\"}");
~~~

`setStatus` only sets the status code; it does not automatically invoke `error-page` like `sendError`. This is valid when an API intentionally builds a custom JSON response with status `404`.

| Action | Meaning | Automatically Triggers error-page? |
|---|---|---|
| `sendError(404)` | Reports HTTP error to container | Can trigger `error-page` 404 if response is not committed |
| `setStatus(404)` | Sets status on current response | Does not automatically trigger `error-page` |
| `sendRedirect("/path")` | Instructs client to navigate to another URL | No; produces redirect response |
| `RequestDispatcher.forward` | Internal dispatch to another resource | Not inherently an error dispatch |
| Unhandled exception | Propagates error to container | Container can match `exception-type` or generic error page |

Never call `sendError` after writing a body and committing the response. Once committed, the container cannot cleanly swap headers/status for an error page as it can before output is sent.

### 7.4. Example Servlet Producing a Controlled Error

~~~java
package com.example.catalog;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/demo/missing")
public class MissingItemServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
~~~

With a `404` `error-page` declared, `GET /catalog/demo/missing` can render `/WEB-INF/views/errors/not-found.jsp`. Without a custom error page, Tomcat falls back to its default error behavior.

Simple error JSP example that avoids reflecting untrusted request data:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Page Not Found</title>
</head>
<body>
    <h1>404 - Content Not Found</h1>
    <p>The requested address does not exist or has moved.</p>
    <a href="${pageContext.request.contextPath}/">Back to Home</a>
</body>
</html>
~~~

The JSP produces HTML content, yet the final HTTP status remains `404` because of the error dispatch mechanism. Verify this by checking actual response headers with `curl`.

## 8. Request Attributes During ERROR Dispatch

The Servlet Specification provides request attributes allowing error targets to inspect the cause, status, and original request. In Jakarta Servlet, attribute names start with `jakarta.servlet.error.*`.

| Attribute | Content |
|---|---|
| `jakarta.servlet.error.status_code` | HTTP status code, typically an `Integer` |
| `jakarta.servlet.error.request_uri` | URI of the original request that triggered the error |
| `jakarta.servlet.error.exception` | `Throwable` object if present |
| `jakarta.servlet.error.exception_type` | Associated exception class if present |
| `jakarta.servlet.error.message` | Error message if present |
| `jakarta.servlet.error.servlet_name` | Name of the Servlet associated with the error if determined |

Not every attribute is populated in all scenarios. With `sendError(404)`, there may be no exception object. For runtime exceptions during request processing, exception, status, and message can be populated per error-handling rules.

### 8.1. Reading Error Info via RequestDispatcher Constants

Use Servlet API constants instead of hard-coding attribute names:

~~~java
import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.http.HttpServletRequest;

Object status = request.getAttribute(
        RequestDispatcher.ERROR_STATUS_CODE);
Object originalUri = request.getAttribute(
        RequestDispatcher.ERROR_REQUEST_URI);
Throwable cause = (Throwable) request.getAttribute(
        RequestDispatcher.ERROR_EXCEPTION);
~~~

On Tomcat 9, standard APIs and attribute names use `javax.servlet` instead of `jakarta.servlet`. On Tomcat 10.1/11, use matching Jakarta dependencies and namespaces.

### 8.2. Distinguishing ERROR Dispatch from REQUEST Dispatch

A Filter mapped solely to `DispatcherType.REQUEST` does not necessarily run again when the container performs an error dispatch with `DispatcherType.ERROR`.

If a Filter truly needs to run on error dispatches, configure `<dispatcher>`:

~~~xml
<filter-mapping>
    <filter-name>securityHeaders</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

This snippet only shows `filter-mapping`; the application must also declare the `securityHeaders` filter in its `<filter>` section. Ordering and dispatcher types must be carefully designed if Filters modify authentication, tracing, charsets, or HTTP headers.

Do not assume an ordinary Filter automatically runs on `FORWARD`, `INCLUDE`, `ASYNC`, and `ERROR` dispatches. Each dispatcher type has distinct semantics; configure exactly the types required.

### 8.3. Avoiding Stack Trace and Request Data Leaks

Production error pages must not display:

- Exception stack traces, internal class names, or package names.
- Server filesystem paths, library versions, or system layout.
- SQL queries, database credentials, or configuration values.
- Session IDs, access tokens, cookies, or personal data.
- Raw URIs or error messages unescaped directly into HTML.

Error pages should display a brief, safe message, instructions on how to proceed, and a correlation ID if tracing is implemented. Log full details server-side for operations to investigate. If displaying the request URI, HTML-escape it to prevent reflected XSS.

## 9. Complete web.xml Example

Suppose `catalog.war` runs on Tomcat 10.1. Below is a deployment descriptor combining welcome files, MIME mappings, and error pages:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Catalog Web Application</display-name>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
        <welcome-file>index.jsp</welcome-file>
        <welcome-file>home</welcome-file>
    </welcome-file-list>

    <mime-mapping>
        <extension>webp</extension>
        <mime-type>image/webp</mime-type>
    </mime-mapping>

    <mime-mapping>
        <extension>csv</extension>
        <mime-type>text/csv</mime-type>
    </mime-mapping>

    <error-page>
        <error-code>404</error-code>
        <location>/WEB-INF/views/errors/not-found.jsp</location>
    </error-page>

    <error-page>
        <error-code>500</error-code>
        <location>/WEB-INF/views/errors/server-error.jsp</location>
    </error-page>

    <error-page>
        <exception-type>java.lang.Exception</exception-type>
        <location>/WEB-INF/views/errors/unexpected.jsp</location>
    </error-page>
</web-app>
~~~

The referenced files must exist inside the WAR. If an error JSP is omitted from packaging, error dispatch can fail again or fall back to the container default. When declaring Servlets via annotations, adding `<servlet-mapping>` in this XML is not strictly necessary, yet ensure annotation scanning has not been unintentionally disabled.

### 9.1. Scenario A: Opening a Directory URL

Assuming `index.html` at the WAR root and `docs/index.html`:

~~~text
GET /catalog/        -> /index.html
GET /catalog/docs/   -> /docs/index.html
~~~

Exact behavior depends on mappings, access controls, and file presence. This is the expected result when `DefaultServlet` and `welcome-file-list` work properly.

### 9.2. Scenario B: Fetching a Resource with a MIME Mapping

Assuming `assets/images/banner.webp`, a valid response looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: image/webp
~~~

If the same file is returned as `text/html`, browsers may fail to display the image. Check the filename, MIME mappings, and any proxy layer that could overwrite headers.

### 9.3. Scenario C: Requesting a Missing Path

~~~text
GET /catalog/item/non-existent
    -> Servlet/DefaultServlet generates 404
    -> Error dispatch to /WEB-INF/views/errors/not-found.jsp
    -> Client receives HTTP 404 with friendly HTML message
~~~

Note: if an application or framework writes its own HTML/JSON response using `setStatus(404)` instead of `sendError`, Tomcat's `error-page` dispatch will not necessarily run.

### 9.4. Scenario D: Unhandled Exception

When a Servlet throws an uncaught exception while the response is still uncommitted, Tomcat searches for a matching `exception-type` mapping. In the example above, `java.lang.Exception` renders `unexpected.jsp`. Unlike a Servlet that catches exceptions itself and writes JSON 500, once a response is written, the container does not automatically re-dispatch to an error JSP.

## 10. Limitations When Using error-page

### 10.1. Committed Responses

In Servlets, headers and status can only be modified before the response is committed. A response commits when the buffer fills, `flushBuffer` is called, or output begins streaming per container rules.

Example of what not to do:

~~~java
response.setContentType("text/plain;charset=UTF-8");
response.getWriter().write("Partial output...");
response.flushBuffer();
response.sendError(500);
~~~

After `flushBuffer`, the response is committed; `sendError` cannot cleanly replace headers/status and may throw `IllegalStateException`. Therefore, check critical error conditions before streaming large bodies, or design an error-signaling protocol appropriate for streaming responses.

### 10.2. Errors Inside the Error Page Itself

If `not-found.jsp` references missing CSS/JS, the error page still renders though styling/scripts break. Worse, if the error JSP itself throws an exception querying a database or accessing an invalid session, the application can loop on errors or fall back to container error output.

Keep error pages simple:

- Do not depend on databases, sessions, or external services to render basic content.
- Use minimal HTML/JSP, inlining small CSS snippets if helpful.
- Avoid EL traversing complex objects that might throw exceptions.
- Compute public asset paths relative to the context path.
- Test error pages even when the application has lost database connectivity.

### 10.3. Errors at Proxies, Connectors, and Outside the Context

If Nginx or a load balancer returns `502`/`503` before reaching Tomcat, `error-page` inside the WAR cannot handle that response. Likewise, if Tomcat cannot identify a matching Context or rejects a request prior to dispatching to the application, `web.xml` error rules do not apply.

Tomcat offers `ErrorReportValve` to control error reporting at the container/Host level. That is separate from per-webapp `error-page` mappings. Do not assume adding `404.jsp` inside `catalog.war` changes error pages server-wide.

### 10.4. REST API Errors Should Not Default to HTML

JSP error pages suit browser-facing pages. REST API clients usually expect `application/json` or `application/problem+json` even on `404` or `500` responses.

In those cases, design exception handling at the API/framework layer to return the right error representation. For example, controllers can use `setStatus(404)`, `Content-Type: application/json`, and a consistent JSON body instead of falling into a global HTML error JSP.

If a single app serves both HTML UI and REST APIs, define clear behavior per route, `Accept` header, and error type. Avoid letting a default HTML `error-page` break JSON clients.

## 11. Smoke Test Procedure with curl

Assume Tomcat listens on `localhost:8080`, `catalog.war` is deployed at `/catalog`, and the WAR contains the example files.

### 11.1. Welcome File

~~~sh
curl -i http://localhost:8080/catalog/
curl -i http://localhost:8080/catalog/docs/
~~~

Expected result: `200` response with `index.html` or the configured welcome resource. If redirected to add a trailing slash, use `curl -i -L` to follow redirects.

~~~sh
curl -i -L http://localhost:8080/catalog
~~~

Check not only the status code, but also that the returned body is actually the expected page.

### 11.2. MIME Type

~~~sh
curl -I http://localhost:8080/catalog/assets/css/site.css
curl -I http://localhost:8080/catalog/assets/js/app.js
curl -I http://localhost:8080/catalog/assets/images/banner.webp
curl -I http://localhost:8080/catalog/public/sample.csv
~~~

Inspect `Content-Type`. CSS should be `text/css`; WEBP should be `image/webp`; CSV per the sample mapping is `text/csv`. Dynamic Servlet responses must also be checked individually since they do not automatically follow extension-based `mime-mapping`.

To inspect both headers and body:

~~~sh
curl -i http://localhost:8080/catalog/assets/css/site.css
~~~

### 11.3. Error-Page 404

~~~sh
curl -i http://localhost:8080/catalog/non-existent-page
curl -i http://localhost:8080/catalog/demo/missing
~~~

Expected result: HTTP `404` status with the custom error page body when the request reaches Context `catalog` and the `404` mapping applies.

### 11.4. Error-Page 500

Create a test endpoint in staging that deliberately throws an unhandled exception or calls `sendError(500)`, then test:

~~~sh
curl -i http://localhost:8080/catalog/demo/fail
~~~

Expected result: status `500`, error page rendered, zero stack traces or secrets in HTML. Never expose an intentional failure endpoint in production.

### 11.5. Checking Protected WEB-INF Files

~~~sh
curl -i http://localhost:8080/catalog/WEB-INF/web.xml
curl -i http://localhost:8080/catalog/WEB-INF/views/errors/not-found.jsp
~~~

Clients must never receive `WEB-INF` file contents. Normally Tomcat returns `404`; if the app uses a custom `404` page, the response may show that error UI, yet must never leak XML or JSP source.

## 12. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `/catalog/` returns 404 | Missing welcome file, mismatched mapping, or Context failed to deploy | Check WAR/context path, deploy logs, `welcome-file-list`, and WAR contents |
| `/catalog/index.html` works yet `/catalog/` fails | Missing/misnamed welcome file or custom servlet mapping | Verify `web.xml` loaded without schema errors and check welcome list |
| `/docs/` works on Windows yet 404s on Linux | Filename/path letter-case mismatch | Compare exact case in WAR against `welcome-file` |
| Visiting folder shows file list | `DefaultServlet` directory `listings` enabled | Disable `listings` in production and provide welcome page or explicit route |
| CSS URL returns 200 yet styles do not apply | `Content-Type` is not `text/css` or body contains HTML | Check MIME mapping, Servlet mapping, and HTML error pages |
| Browser blocks JS due to MIME error | JS file served as `text/html` or wrong type | Inspect status/body, `Content-Type`, and `X-Content-Type-Options` |
| JSP garbles Vietnamese diacritics | `pageEncoding`, source file encoding, or response charset mismatch | Configure `pageEncoding` and `contentType` as UTF-8; verify source encoding |
| WEBP image fails to display | Missing/wrong MIME mapping or invalid image file | Check `Content-Type`, extension, and actual file content |
| `getMimeType` returns null | Extension not mapped | Add `mime-mapping` or pick an explicit application fallback |
| 404 still renders container default page | `error-page` not loaded or failure happened outside Context | Inspect `WEB-INF/web.xml`, deploy logs, and proxy/Host |
| Servlet sets 404 yet error JSP does not appear | Called `setStatus` instead of `sendError` | Decide whether the app writes its own body or uses `sendError` |
| Exception skips `unexpected.jsp` | Mismatched exception type, caught exception, or committed response | Inspect cause chain, logs, `error-page`, and when body was written |
| 500 error triggers secondary JSP failure | Error page depends on DB/session, missing taglib, or bad EL | Use minimal error page free of failing dependencies |
| JSON client receives HTML 404 | HTML `error-page` applied to API routes | Implement dedicated JSON error handling for APIs |
| Files under `WEB-INF` downloadable directly | Insecure static serving setup or custom file-reading endpoint | Audit `DefaultServlet`, mappings, path traversal, and permissions |
| Error page returns HTTP 200 | Servlet wrote error HTML without setting status, or bad redirect | Set proper status and verify with `curl -i` |

During incidents, record request URL, Host, context path, HTTP method, status, `Content-Type`, deployed `web.xml`, Servlet mappings, and Catalina logs. Do not log raw bodies containing sensitive data merely to debug a simple routing mistake.

## 13. Production Deployment Considerations

### 13.1. Container-Level vs. Application-Level Configuration

Tomcat uses `conf/web.xml` as its default web configuration, defining `DefaultServlet`, JSP Servlet, and common MIME/welcome mappings. Each WAR can define its own `WEB-INF/web.xml` for application-specific behavior.

Modifying `conf/web.xml` affects every application running on that instance. Therefore, business-specific welcome, MIME, and error-page rules belong in the WAR. Adjust global defaults only under a shared operational policy after evaluating impact across all Contexts.

### 13.2. MIME Types and Caching

Static resources can usually be cached, whereas error pages or responses containing private data need tailored caching rules. MIME mappings do not automatically set `Cache-Control`, `ETag`, or cache lifetimes.

When using a CDN or reverse proxy, verify headers from the outermost client vantage point, not only direct Tomcat responses. Proxies can alter `Content-Type`, `Cache-Control`, error pages, or HTTP status codes.

### 13.3. Do Not Turn error-page into a Vulnerability Channel

Error pages can be triggered by arbitrary client input. Never dump raw exception messages or stack traces into HTML assuming they are harmless. Any dynamic strings containing special HTML characters must be escaped if shown at all.

Moreover, `error-page` is not an authorization layer. Unauthorized requests must receive appropriate statuses such as `401`/`403` with generic messages; do not leak the existence of private resources or other accounts' details.

### 13.4. Aligning URL Conventions with Proxies

If a reverse proxy adds or strips a path prefix before forwarding to Tomcat, the external URL path can differ from the Servlet's context path. When building links to CSS, JS, and home pages in error JSPs, verify real external URLs and trusted forwarded headers.

Never blindly trust `X-Forwarded-*` headers coming from the public Internet unless the proxy strips and re-populates them reliably. Align proxy path rewriting with Tomcat's `RemoteIpValve` or framework forwarded-header handling when used.

## 14. Pre-Release Checklist

1. WAR includes a valid `WEB-INF/web.xml` matching Tomcat's Servlet version.
2. `welcome-file-list` lists entries in desired order; target files or Servlet mappings actually exist.
3. `welcome-file` paths have no leading slash or absolute URLs.
4. Landing page works for `/context/` and subdirectories where applicable.
5. `DefaultServlet` is not shadowed for static assets by overly broad API mappings.
6. MIME mappings cover all extensions used by the app, such as `webp`, `svg`, `csv`, or fonts.
7. Servlets emitting JSON/HTML/binary set proper `Content-Type`; text responses set the right charset.
8. JSPs consistently use UTF-8 for both `pageEncoding` and response charset.
9. `error-page` mappings cover critical browser errors; status codes are not converted to `200`.
10. Error JSPs live under `WEB-INF` and do not depend on databases or external services.
11. REST APIs return client-compatible error representations rather than HTML error pages.
12. Responses are not committed prior to calling `sendError` or propagating exceptions.
13. Verified status, `Content-Type`, and body with `curl`; checked final headers through proxies if present.
14. Direct access to `WEB-INF` is blocked; unnecessary directory listings are disabled.
15. Error pages expose no stack traces, file paths, tokens, or personal data.
16. Server logs and correlation IDs allow operators to trace failures without leaking details to clients.

## 15. Conclusion

Welcome files, MIME types, and `error-page` mappings sit right at the boundary between Servlet configuration and Tomcat's HTTP behavior. `welcome-file-list` determines which resource is tried for directory URLs; `DefaultServlet` and JSP Servlet process resources by mapping; MIME mappings inform clients how to interpret response bodies; and `error-page` dispatches failures internally when responses can still be handled.

The crucial distinctions are **file existence** vs. **mapped routing**, **MIME type** vs. **character encoding**, and **sendError** vs. **setStatus**. When designing error handling, preserve accurate status codes, use controlled `ERROR` dispatches, minimize dependencies on subsystems that may themselves be failing, and never expose internal data.

A well-packaged WAR should provide clear welcome pages, proper media types for static resources, UTF-8 JSPs, and consistent error handling across browsers, APIs, Tomcat, and reverse proxies. Always verify behavior with real HTTP requests before going to production.

## 16. Official References

- Apache Tomcat 10.1 - Default Servlet Reference: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 - Application Developer's Guide, Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - The Host Container: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 - Error Report Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Jakarta Servlet 6.0 - RequestDispatcher API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/RequestDispatcher.html
- Jakarta Servlet 6.0 - HttpServletResponse API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletResponse.html
- Jakarta Server Pages 3.1 Specification: https://jakarta.ee/specifications/pages/3.1/
- RFC 9110 - HTTP Semantics: https://www.rfc-editor.org/rfc/rfc9110
- RFC 9239 - Updates to ECMAScript Media Types: https://www.rfc-editor.org/rfc/rfc9239
