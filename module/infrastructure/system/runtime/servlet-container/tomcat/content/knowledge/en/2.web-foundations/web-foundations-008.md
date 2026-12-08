# Context Path, Servlet Path, and Resource Paths

When a request enters Apache Tomcat, the container must determine which web application the request belongs to, which servlet will handle it, and what the remaining path portion means to the application. Three concepts commonly confused are **context path**, **servlet path**, and **path info**.

Understanding these components clearly helps configure servlet mappings accurately, build URLs inside applications, organize web resources, and diagnose `404` or misrouting errors. This knowledge is also essential when deploying multiple WARs on a single Tomcat instance or placing Tomcat behind a reverse proxy.

## 1. Paths in an HTTP URL

A complete URL may look like this:

~~~text
https://example.com:8443/shop/catalog/items/42?sort=price&page=2#details
~~~

Key components:

| Component | Example value | Meaning |
|---|---|---|
| Scheme | https | Protocol the client uses to connect |
| Host | example.com | Destination server name |
| Port | 8443 | Connection port; may be omitted if it is the default port |
| Path | /shop/catalog/items/42 | Resource or endpoint path |
| Query string | sort=price&page=2 | Additional parameters after the `?` |
| Fragment | details | Client-side document position after the `#` |

The fragment is not sent in the HTTP request to the server. The browser uses it to navigate within the document or handle client-side state.

When Tomcat receives a request, it works with the path portion. The query string is parsed as a separate parameter set. Servlet mapping does not use the query string to select a servlet: two URLs with the same path but different query strings can still map to the same servlet.

For example:

~~~text
/shop/catalog/items/42?sort=price
/shop/catalog/items/42?sort=name
~~~

Both requests have the path `/shop/catalog/items/42`. The servlet is selected based on the context and path mapping; the application reads the `sort` value using the request parameter API.

## 2. Context path: the path associated with a web application

### 2.1. What is a Context?

In Tomcat, each web application is deployed within a **Web Application Context**. A Context establishes boundaries for configuration, resources, classloader, and application lifecycle. The context path is the URL prefix used to identify that application within a virtual host.

Suppose a Tomcat instance has three applications:

| Deployed application | Context path | Example URL |
|---|---|---|
| shop.war | /shop | https://example.com/shop/... |
| admin.war | /admin | https://example.com/admin/... |
| ROOT.war | empty string | https://example.com/... |

A request to `/shop/catalog` is routed to the application with context path `/shop`. A request to `/admin/users` belongs to the `/admin` application.

The context path is the boundary for selecting the application. It is not a servlet mapping, nor does it necessarily correspond to a physical directory on disk.

### 2.2. How does Tomcat determine the context path?

With standard WAR deployment in a Host's appBase directory, the WAR filename typically determines the context path:

- `shop.war` is typically deployed at `/shop`.
- `admin-console.war` is typically deployed at `/admin-console`.
- `ROOT.war` is deployed as the root application, with an empty string as its context path.

When deploying an unpacked application directory, the directory name is also typically used following the same convention. Tomcat also supports configuring contexts via custom deployment mechanisms; when using advanced configurations, examine how Host and Context are declared rather than inferring solely from directory names.

The root application has a context path of `""`, not `/`. Therefore, for the root context, calling `request.getContextPath()` returns an empty string. When building URLs, handle this case properly to avoid producing paths with extra or missing slashes.

### 2.3. Retrieving the context path in code

You can read the context path from the request:

~~~java
String contextPath = request.getContextPath();
~~~

Or from `ServletContext`:

~~~java
String contextPath = getServletContext().getContextPath();
~~~

Example building an internal URL:

~~~java
String loginUrl = request.getContextPath() + "/login";
response.sendRedirect(loginUrl);
~~~

If the application is deployed at `/shop`, the redirect URL will be `/shop/login`. If the application runs at the root context, the URL will be `/login`.

Do not hard-code `/shop` in source code. The context path may change across environments or WAR names. Using `getContextPath()` allows the same artifact to be deployed under different context paths.

### 2.4. Context path is not the root directory on the filesystem

A WAR can be deployed directly from an archive or from a location the application does not see as a regular directory. Therefore, never append the context path to a disk path to read files.

A URL path such as `/shop/images/logo.svg` and a filesystem path such as `C:\tomcat\webapps\shop\images\logo.svg` belong to two separate namespaces. To read resources inside the application, use `ServletContext`'s resource API; to read external configuration files or data outside the application, use an explicitly configured system location.

## 3. Servlet mapping: choosing the servlet to handle a request

After identifying the web application, Tomcat must identify the target servlet. A servlet mapping describes the relationship between a URL pattern and a servlet.

Mappings can be declared using annotations or inside `WEB-INF/web.xml`.

### 3.1. Types of URL patterns

The Servlet specification defines the following common mapping types:

| Mapping type | Example | Matching behavior |
|---|---|---|
| Exact mapping | /login | Matches only the exact path `/login` |
| Path mapping | /catalog/* | Matches `/catalog` and paths under the `/catalog/` prefix |
| Extension mapping | *.do | Matches paths ending with the `.do` extension |
| Default mapping | / | Used when no other specific mapping matches |
| Context-root mapping | empty string "" | Matches requests to the context root |

A URL pattern is a path relative to the application's context. Do not include the context path in the annotation or `url-pattern`.

For example, if an application is deployed at `/shop` and needs to handle `/shop/catalog/*`, the pattern in the servlet remains `/catalog/*`, not `/shop/catalog/*`.

### 3.2. Declaring mappings with annotations

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(
    name = "CatalogServlet",
    urlPatterns = {"/catalog/*"}
)
public class CatalogServlet extends HttpServlet {
    // Handle requests under /catalog/*
}
~~~

Tomcat scans annotations when deploying an application if annotation scanning is enabled by the corresponding configuration. A servlet can declare multiple URL patterns as long as those patterns do not conflict with other mappings.

### 3.3. Declaring mappings in web.xml

Another approach is declaring the servlet and mapping in `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <servlet>
        <servlet-name>CatalogServlet</servlet-name>
        <servlet-class>com.example.web.CatalogServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>CatalogServlet</servlet-name>
        <url-pattern>/catalog/*</url-pattern>
    </servlet-mapping>

</web-app>
~~~

The example above uses the Jakarta Servlet 6.0 namespace and version. When deploying on Tomcat 11, use a descriptor version compatible with the target platform. For legacy applications using `javax.servlet`, both the descriptor and dependencies must match the Tomcat 9 branch.

Annotations or descriptors may be used depending on application design. When both appear together, check the Servlet specification's metadata merging rules and the `metadata-complete` setting; never create duplicate mappings intending to rely on declaration order.

### 3.4. Mapping selection rules

When multiple patterns could match a request, the container applies this precedence order:

1. **Exact match:** exact patterns are prioritized first.
2. **Longest path-prefix match:** the path mapping with the longest matching prefix is chosen.
3. **Extension match:** extension-based mappings are evaluated.
4. **Default mapping:** `/` is used if no more specific mapping matches.

Suppose these mappings exist:

~~~text
/login
/catalog/*
/catalog/admin/*
*.do
/
~~~

For the request `/catalog/admin/users`, `/catalog/admin/*` is selected because it is the longest path-prefix match. For `/catalog/items`, `/catalog/*` is selected. For `/login`, exact mapping takes precedence. For `/orders/submit.do`, the `*.do` extension mapping may be selected if no better exact or path mapping matches. The `/` mapping is the final fallback.

A common point of confusion is that `/` and `/*` are not equivalent:

- `/` is the default mapping, selected only when no other specific mapping matches.
- `/*` is a path mapping that matches nearly every path in the context and carries path-mapping priority. It can intercept requests ahead of extension mappings.

Therefore, if you want extension mappings or the default servlet to keep handling other requests, avoid casually mapping a servlet to `/*`.

### 3.5. Multiple servlets example

~~~java
@WebServlet("/login")
public class LoginServlet extends HttpServlet {
}

@WebServlet("/catalog/*")
public class CatalogServlet extends HttpServlet {
}

@WebServlet("*.do")
public class ActionServlet extends HttpServlet {
}
~~~

With these mappings:

| Request path within context | Selected servlet |
|---|---|
| /login | LoginServlet |
| /catalog | CatalogServlet |
| /catalog/items/42 | CatalogServlet |
| /orders/submit.do | ActionServlet |
| /images/logo.png | Default servlet if no other specific mapping exists |

If you add a servlet mapped to `/catalog/admin/*`, requests to `/catalog/admin/users` will go to that servlet instead of `CatalogServlet`.

## 4. Distinguishing contextPath, servletPath, and pathInfo

This is the most important part when debugging routing or building controllers based on the Servlet API.

The following methods return different portions of the request:

| API | Content |
|---|---|
| getContextPath() | Prefix identifying the web application |
| getServletPath() | Path portion associated with the servlet mapping |
| getPathInfo() | Additional path portion after the servlet mapping, if any |
| getRequestURI() | Request URI path, including the context path, excluding the query string |
| getRequestURL() | URL reconstructed from scheme, host, port, and request URI, excluding the query string |
| getQueryString() | Request query string |
| getParameter(name) | Request parameter value per Servlet parameter parsing rules |

### 4.1. Example with path mapping

Suppose:

- The application is deployed with context path `/shop`.
- The servlet is mapped with pattern `/catalog/*`.
- The client sends `https://example.com/shop/catalog/items/42?sort=price&page=2`.

Then typical values are:

| Method | Value |
|---|---|
| getContextPath() | /shop |
| getServletPath() | /catalog |
| getPathInfo() | /items/42 |
| getRequestURI() | /shop/catalog/items/42 |
| getRequestURL() | https://example.com/shop/catalog/items/42 |
| getQueryString() | sort=price&page=2 |
| getParameter("sort") | price |
| getParameter("page") | 2 |

This can be visualized as:

~~~text
URL path:       /shop/catalog/items/42
                 |---|--------|--------|
                 context servlet   path
                  path    path    info

Context path:   /shop
Servlet path:        /catalog
Path info:                    /items/42
~~~

The context path selects the application. The servlet path indicates the URL portion mapped to the servlet. Path info contains the remaining portion that the servlet can use to identify a specific resource or action.

### 4.2. Example with exact mapping

Suppose the application is still at `/shop`, but the servlet has mapping `/catalog/items`.

Request:

~~~text
/shop/catalog/items
~~~

Values:

| Method | Value |
|---|---|
| getContextPath() | /shop |
| getServletPath() | /catalog/items |
| getPathInfo() | null |

With exact mapping, the entire path matching the mapping belongs to `servletPath`. There is no extra path portion, so `pathInfo` is `null`.

### 4.3. Example with extension mapping

Suppose a servlet has mapping `*.do` and receives the request:

~~~text
/shop/orders/submit.do
~~~

Typical values:

| Method | Value |
|---|---|
| getContextPath() | /shop |
| getServletPath() | /orders/submit.do |
| getPathInfo() | null |

With extension mapping, the path is matched by extension. `servletPath` contains the mapped path; `pathInfo` does not contain a trailing remainder as in path mapping.

### 4.4. Example with default mapping

If a request goes to `/shop/images/logo.png` and no specific mapping matches, the application's default servlet can serve that resource.

With the default mapping `/`, `servletPath` typically holds the entire path within the context (`/images/logo.png`) and `pathInfo` is `null`.

### 4.5. Root context

If the application is deployed as the root context, `getContextPath()` returns an empty string:

~~~java
String path = request.getContextPath(); // ""
~~~

Do not check for root context with `contextPath.equals("/")`. Use `isEmpty()` or construct URLs by concatenating the context path with an internal path starting with `/`.

### 4.6. Inspecting the actual match via HttpServletMapping

Starting with Servlet 4.0, `HttpServletRequest` provides `getHttpServletMapping()` to query the matched mapping:

~~~java
import jakarta.servlet.http.HttpServletMapping;

HttpServletMapping mapping = request.getHttpServletMapping();

String pattern = mapping.getPattern();
String servletName = mapping.getServletName();
String matchValue = mapping.getMatchValue();
String mappingType = mapping.getMappingMatch().name();
~~~

This API is useful when one servlet handles multiple URL patterns. The application can tell whether the current request matched an exact, path, extension, default, or context-root mapping.

If you need to support Tomcat 9, 10.1, and 11, check your application's Servlet API version before using this API. Tomcat 9 supports Servlet 4.0; Tomcat 10.1 supports Servlet 6.0; Tomcat 11 supports Servlet 6.1.

## 5. Resource paths inside a web application

Not every URL path is a file path. A URL may be handled by a servlet as a logical endpoint, served by the default servlet as a static resource, or routed by a framework to a controller.

### 5.1. Web resource structure

A web application packaged as a WAR might have the structure:

~~~text
shop.war
├── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   └── logo.svg
├── images/
│   └── banner.png
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/...
    └── lib/
        ├── application-library.jar
        └── framework-library.jar
~~~

Files such as `index.html`, `assets/app.css`, and `images/banner.png` reside in the application's public web resource area. They can be accessed over URLs unless protected by security constraints or intercepted by other mappings.

The `WEB-INF` directory holds application configuration, classes, and libraries. Clients are not allowed to access resources inside `WEB-INF` directly over HTTP. For example, `/shop/WEB-INF/web.xml` is not a valid URL to download the configuration file.

Placing sensitive files, configuration files containing secrets, or internal data in the public area of a web application is a serious design flaw.

### 5.2. Default servlet serving static resources

Tomcat provides a default servlet to serve an application's static resources. When a request matches no specific servlet mapping, the default servlet can locate the corresponding resource in the web application and return its contents to the client.

For example:

~~~text
/shop/assets/app.css
/shop/images/banner.png
/shop/index.html
~~~

If the application has an overly broad servlet mapping like `/*`, that servlet may intercept requests intended for static files. The browser may then receive `404` or an incorrect content type even though the file exists in the WAR.

When configuring routing, ensure static resource URLs remain properly served. You can use a dedicated prefix for APIs such as `/api/*`, leaving static resources for the default servlet.

### 5.3. Accessing resources via ServletContext

When code needs to read resources inside the web application, use the `ServletContext` API:

~~~java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.net.URL;
import java.util.Properties;
import jakarta.servlet.ServletContext;

public Properties loadConfig() throws IOException {
    ServletContext context = getServletContext();
    URL resource = context.getResource("/WEB-INF/config/app.properties");
    if (resource == null) {
        throw new FileNotFoundException("Resource not found");
    }

    try (InputStream input = context.getResourceAsStream(
            "/WEB-INF/config/app.properties")) {
        if (input == null) {
            throw new FileNotFoundException("Resource not found");
        }
        Properties properties = new Properties();
        properties.load(input);
        return properties;
    }
}
~~~

Paths passed to `ServletContext.getResource()` and `getResourceAsStream()` start from the application root, begin with `/`, and do not contain the context path.

For example, with context `/shop`, the resource path is `/WEB-INF/config/app.properties`, not `/shop/WEB-INF/config/app.properties`. The context path only appears in HTTP URLs, not in resource paths relative to `ServletContext`.

### 5.4. Why you should not rely on getRealPath()

Some legacy applications use:

~~~java
String realPath = getServletContext().getRealPath("/assets/app.css");
~~~

This method can return `null` if the container cannot map the resource to an actual filesystem path, such as when running directly from a WAR file or when resources do not reside on the filesystem in a container-supported manner.

If you only need to read contents, use `getResourceAsStream()`. If you need to store uploaded files or runtime data, use an explicitly configured data directory outside the web application, avoiding writes into the deployment directory which may be replaced on redeploy.

## 6. RequestDispatcher and internal paths

A Servlet can dispatch a request to another servlet or resource in the same application using `RequestDispatcher`.

### 6.1. Forward

Forward transfers request handling internally on the server side to another resource:

~~~java
request.setAttribute("message", "Welcome");
request.getRequestDispatcher("/WEB-INF/views/home.jsp")
       .forward(request, response);
~~~

A path beginning with `/` in `ServletRequest.getRequestDispatcher()` is interpreted relative to the current context. In this example, the JSP resides in the same web application and does not need the context path in its path.

Forward is commonly used when a servlet/controller prepares data and hands off to a JSP to render the view. The browser does not send a new HTTP request and the URL in the address bar does not change.

The container provides request attributes such as `jakarta.servlet.forward.request_uri`, `jakarta.servlet.forward.context_path`, `jakarta.servlet.forward.servlet_path`, and `jakarta.servlet.forward.path_info` so the application can inspect original path information prior to forwarding.

### 6.2. Include

Include inserts the output of another resource into the current response:

~~~java
request.getRequestDispatcher("/WEB-INF/views/header.jsp")
       .include(request, response);
~~~

Include is commonly used to compose UI fragments. The container provides the `jakarta.servlet.include.*` group of request attributes describing the included resource.

### 6.3. ServletContext.getRequestDispatcher()

When obtaining a dispatcher from `ServletContext`, the path must start with `/` and is resolved from the context root:

~~~java
RequestDispatcher dispatcher =
        getServletContext().getRequestDispatcher("/health");

dispatcher.forward(request, response);
~~~

Do not prepend the context path to the path. If the context is `/shop`, `/health` still points to the internal resource `/shop/health`.

### 6.4. Forward is not the same as redirect

| Criterion | Forward | Redirect |
|---|---|---|
| Mechanism | Container transfers processing internally | Server returns a redirect response so the client sends a new request |
| Browser URL | Keeps the original URL | Changes to the target URL |
| Request attributes | Preserved within the same request | New request; previous attributes do not persist automatically |
| Scope | Typically within the same web application | Can target another application or host |
| Request data | Can continue using the current request | Client must re-send data appropriate for the redirect |

When you need to move the client to a new URL after processing a `POST`, redirect is commonly used following the Post/Redirect/Get pattern. When you need to render an internal JSP with attributes attached to the request, forward is usually more appropriate.

## 7. Context path and servlet mapping behind a reverse proxy

In production, Tomcat often sits behind Nginx, Apache HTTP Server, an ingress controller, or a load balancer. The proxy may receive a public URL and forward the request to Tomcat.

For example, a user visits:

~~~text
https://example.com/portal/shop/catalog/items/42
~~~

The proxy may strip the `/portal` prefix before forwarding the request to Tomcat:

~~~text
/shop/catalog/items/42
~~~

In that case, if the WAR is deployed at `/shop`, Tomcat sees context path `/shop`; the servlet mapping remains `/catalog/*`. The `/portal` prefix belongs to the proxy's public routing rules and does not automatically become the application's context path.

If the proxy preserves the full path, Tomcat processes the path according to the actual context and mapping configuration it receives. Therefore, when designing URLs, clearly establish whether the proxy preserves or rewrites prefixes.

Headers such as `X-Forwarded-Proto`, `X-Forwarded-Host`, or `X-Forwarded-For` can help the application recognize original connection details when Tomcat is configured to process forwarded headers. The `X-Forwarded-Prefix` header does not automatically change servlet mappings; to honor this prefix, the proxy and application require matching configuration or framework integration.

Questions to verify when deploying behind a proxy:

- Does the public URL have any prefix added or stripped by the proxy?
- What request path does Tomcat actually receive?
- Does the WAR's context path match the path segment preserved by the proxy?
- Does the application generate redirect URLs using the context path or hard-code domains/prefixes?
- Are forwarded headers trusted strictly from the proper proxy, or could clients spoof them?

Never use arbitrary client-sent headers to make access control decisions or construct filesystem paths.

## 8. Common errors and how to diagnose them

### 8.1. Application returns 404 after WAR deployment

Possible causes include:

- The context path derived from the WAR filename differs from the URL being accessed.
- The application did not deploy successfully.
- The request matches no servlet mapping and no static resource exists either.
- The reverse proxy rewrites paths differently from what the application expects.

How to check:

1. Determine the WAR name and actual context path.
2. Check deployment logs to confirm the context started.
3. Log `getRequestURI()`, `getContextPath()`, `getServletPath()`, and `getPathInfo()`.
4. Call Tomcat directly or bypass the proxy in a test environment to compare paths.

### 8.2. getPathInfo() is always null

This can be completely normal if the servlet uses exact mapping or extension mapping. `getPathInfo()` only contains the extra path portion after the segment consumed by the servlet mapping.

If you expect to receive the remainder of the URL such as `/items/42`, check whether the servlet is mapped with `/catalog/*`. Mapping `/catalog` is an exact mapping and does not behave like `/catalog/*`.

### 8.3. Servlet handles requests instead of CSS or JavaScript files

A servlet mapped to `/*` or a broad path mapping can intercept requests before the default servlet. Then `/assets/app.css` enters the servlet instead of being served as a static file.

Review the breadth of your mappings, isolate APIs under a dedicated prefix like `/api/*`, and verify the default servlet can still serve static resources.

### 8.4. Duplicated context path in URLs

For example, the application has context path `/shop`, yet code builds:

~~~java
String url = request.getContextPath() + "/shop/login";
~~~

The result becomes `/shop/shop/login`.

Correct approach:

~~~java
String url = request.getContextPath() + "/login";
~~~

Prepend the context path only once. Paths passed to `RequestDispatcher` are typically context-internal paths without prepending the context path.

### 8.5. Redirects work locally but break behind a reverse proxy

Local environments may run at the root context or without a proxy prefix, whereas production introduces a context path and rewrite rules. Hard-coding absolute URLs or assuming the scheme is always HTTP easily breaks redirects.

Inspect the context path, forwarded headers, scheme, and proxy configuration. Build internal URLs using request/context APIs suited to your deployment architecture.

### 8.6. URLs with special characters or encoded slashes

Paths may contain percent-encoded characters, dots, semicolons, or encoded slashes. Containers enforce decoding and path normalization rules prior to routing; certain encoded forms may be rejected by security policies.

Do not repeatedly decode paths multiple times. Never concatenate unvalidated `pathInfo` directly onto filesystem paths. When mapping URLs to files, canonicalize the path, verify it remains inside the allowed base directory, and reject traversal sequences like `../`.

## 9. Logging to observe routing

When debugging, log path fields right at the first servlet or filter in the chain:

~~~java
String requestUri = request.getRequestURI();
String contextPath = request.getContextPath();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
String queryString = request.getQueryString();

logger.info(
    "uri={}, context={}, servlet={}, pathInfo={}, query={}",
    requestUri,
    contextPath,
    servletPath,
    pathInfo,
    queryString
);
~~~

Example log:

~~~text
uri=/shop/catalog/items/42
context=/shop
servlet=/catalog
pathInfo=/items/42
query=sort=price&page=2
~~~

When a request is forwarded or included, `jakarta.servlet.forward.*` and `jakarta.servlet.include.*` attributes help trace the original path or the dispatched resource's path. Avoid logging query strings that contain tokens, passwords, or sensitive data in production logs.

## 10. Complete example: Servlet handling a URL group

Suppose `shop.war` is deployed at `/shop` with the following servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/catalog/*")
public class CatalogServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String contextPath = request.getContextPath();
        String servletPath = request.getServletPath();
        String pathInfo = request.getPathInfo();

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Context: " + contextPath);
        response.getWriter().println("Servlet: " + servletPath);
        response.getWriter().println("Path info: " + pathInfo);
    }
}
~~~

Request:

~~~text
GET https://example.com/shop/catalog/items/42?view=full
~~~

The servlet receives the request and outputs:

~~~text
Context: /shop
Servlet: /catalog
Path info: /items/42
~~~

The application can parse `pathInfo` to select the resource:

~~~java
String pathInfo = request.getPathInfo();

if (pathInfo == null || pathInfo.equals("/")) {
    // Display catalog listing.
} else if (pathInfo.startsWith("/items/")) {
    String itemId = pathInfo.substring("/items/".length());
    // Validate itemId and load the product.
} else {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
}
~~~

This snippet illustrates route splitting, though production applications must validate the format and access permissions of `itemId`, handle URL encoding properly, and never treat unvalidated path strings as file paths.

For complex APIs, frameworks such as Spring MVC or JAX-RS provide clearer routers and parameter binding. Nevertheless, those frameworks still typically run atop a Servlet container and remain governed by the underlying context path and servlet mapping.

## 11. Path configuration checklist

Before deploying an application, verify:

1. Does the WAR filename or deployment configuration produce the intended context path?
2. Is the root context handled as an empty string?
3. Are URL patterns relative to the context, without including the context path?
4. Do exact, path, extension, and default mappings conflict or intercept requests unexpectedly?
5. Does the application interpret `getServletPath()` and `getPathInfo()` accurately per mapping type?
6. Are static resources still served by the default servlet?
7. Are sensitive files kept inside `WEB-INF` or a separate storage area?
8. Does code use `ServletContext.getResource*()` instead of assuming every resource is a filesystem file?
9. Does the proxy rewrite paths or add prefixes?
10. Are redirects and internal URLs built using the actual context path?
11. Are input paths canonicalized and checked against traversal?
12. Do logs capture enough routing details to investigate `404` errors without exposing sensitive data?

## 12. Conclusion

The context path identifies the web application within Tomcat. The servlet mapping selects the servlet inside the application. The servlet path describes the path portion mapped to the servlet, while path info holds the additional path portion when the mapping has a remainder. APIs like `getRequestURI()`, `getRequestURL()`, and `getQueryString()` provide different perspectives on the URL sent by the client.

URL paths, internal `ServletContext` paths, and filesystem paths are three distinct concepts. Using the right API for each path type keeps applications reliable across WAR renames, context path changes, reverse proxies, and WAR packaging.

When routing behaves unexpectedly, check in sequence the path Tomcat received, the context selected, the mapping matched, and the remaining path. This systematic approach resolves `404` errors, broken mappings, and unreachable static resources.

## References

- [Apache Tomcat 11 Documentation – Application Developer's Guide](https://tomcat.apache.org/tomcat-11.0-doc/appdev/): web application layout, deployment, and development for Tomcat.
- [Apache Tomcat 11 Documentation – Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): configuring Host, Context, Default Servlet, and related components.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): standard definitions for servlet mapping, request paths, contexts, and dispatching.
- [Jakarta Servlet API – HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletrequest): API for reading URLs, context paths, servlet paths, path info, and servlet mappings.
