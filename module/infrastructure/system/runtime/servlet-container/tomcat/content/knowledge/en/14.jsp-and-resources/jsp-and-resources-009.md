# WebResourceRoot and Application Resource Sources

A Java web application running on Apache Tomcat does not necessarily read resources solely from an unpacked WAR directory. HTML pages, JSPs, images, CSS, JavaScript, configuration files in `WEB-INF`, Java classes, JARs, and library-packaged resources can all contribute to the application's resource namespace. Tomcat also lets you mount external directories or archives outside the WAR, or prioritize external resources to override files inside the deployment package.

To unify how these sources are located and managed, Tomcat uses the internal interface **`org.apache.catalina.WebResourceRoot`**. Its standard implementation is **`org.apache.catalina.webresources.StandardRoot`**, which manages multiple `WebResourceSet` instances and presents them as a single virtual path tree for a web application. When an app calls `ServletContext.getResource()`, the JSP engine loads a JSP, `DefaultServlet` fetches a static file, or the webapp classloader loads classes/resources, those lookups can leverage the corresponding `WebResourceRoot` infrastructure.

This topic belongs to the **JSP and Resources** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module: studying Tomcat architecture and operations as a servlet container for Java web applications, from WAR deployment and classloaders to configuration, monitoring, performance, and production troubleshooting. After completing this lesson, you should be able to distinguish resource sources and precedence order, configure safe mounts, understand how classpath resources differ from web resources, and diagnose issues where a file "is in the JAR yet returns 404" or "changed on disk yet Tomcat still serves the old version."

## 1. Where Do Web Application Resources Live?

Suppose `orders.war` is deployed with context path `/orders`:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   └── logo.svg
├── views/
│   └── catalog.jsp
├── META-INF/
│   ├── MANIFEST.MF
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── views/
    │   └── order-detail.jsp
    ├── classes/
    │   └── com/example/orders/
    │       ├── OrderServlet.class
    │       └── messages.properties
    └── lib/
        ├── orders-core.jar
        └── ui-kit.jar
            └── META-INF/
                └── resources/
                    └── widgets/
                        └── widgets.css
~~~

Each location serves a distinct purpose:

| Storage Location | Data Type | Directly Accessible via HTTP URL? |
|---|---|---|
| WAR root, e.g., `/index.html` | Public web content | Yes, if mappings and security config allow |
| `/assets/app.css` | Application static resource | Normally yes |
| `/views/catalog.jsp` | JSP source compiled/executed by JSP engine | Normally dispatched via JSP servlet |
| `/WEB-INF/views/order-detail.jsp` | JSP for server-side dispatch | No direct URL access; Servlets can forward to it |
| `/WEB-INF/classes/` | Classes and webapp classpath resources | No direct URL access |
| `/WEB-INF/lib/*.jar` | Java libraries and metadata | Not directly downloadable as JAR files via URL |
| `META-INF/resources/widgets/widgets.css` inside `ui-kit.jar` | Web resources published by a library | Can appear at `/widgets/widgets.css` |
| `META-INF/context.xml` at WAR root | Tomcat Context descriptor | Must not and cannot be served as an ordinary HTTP resource |

Always distinguish **paths inside an archive**, **web application paths**, and **client-requested URLs**. For `/orders`, the web path `/assets/app.css` normally corresponds to the URL `/orders/assets/app.css`. The context path is excluded from the application-relative path expected by `ServletContext.getResource()`.

To inspect archive layout before deployment:

~~~bash
jar tf orders.war
~~~

For JARs nested inside a WAR, extract them separately or use a nested archive viewer to inspect their contents. Listing the WAR only prints `WEB-INF/lib/ui-kit.jar`, not entries inside that JAR.

## 2. What Problem Does WebResourceRoot Solve?

Instead of forcing every Tomcat subsystem to know how to open files from a directory, WAR, or JAR individually, `WebResourceRoot` provides a unified abstraction for **one Context's** resources.

~~~mermaid
flowchart TD
    APP[ServletContext / DefaultServlet / JSP Engine]
    CL[Webapp classloader]
    APP --> ROOT[WebResourceRoot - StandardRoot]
    CL --> ROOT
    ROOT --> PRE[PreResources - external overrides]
    ROOT --> MAIN[MainResources - WAR or exploded directory]
    ROOT --> CLASS[ClassResources - classpath JAR views]
    ROOT --> JAR[JarResources - META-INF/resources]
    ROOT --> POST[PostResources - external fallbacks]
~~~

The diagram simplifies Tomcat's call flow, since components do not all use the exact same lookup method and the classloader follows additional delegation rules. The key point is that one Context can aggregate multiple resource sources into a single web resource namespace.

Core responsibilities:

1. **Lookup:** resolve a resource matching a web application path according to source order.
2. **Aggregation:** allow a single logical path to draw resources from the WAR, external folders, or archives.
3. **Listing:** enumerate files and directories at a logical location.
4. **Metadata:** supply size, last-modified timestamp, URL, ETag, file/directory flags, and input streams.
5. **Caching:** accelerate static resource lookups per configuration.
6. **Lifecycle:** initialize, open, and release Context resource sets.
7. **Path safety:** validate resource paths, symlinks, and web application boundaries.

`WebResourceRoot` is a **Tomcat-internal API**, distinct from standard Servlet APIs like `ServletContext`. For business code that must stay portable across containers, prefer `ServletContext.getResourceAsStream()` or classloader resource APIs. Use `org.apache.catalina.*` directly only when building Tomcat-specific extensions or integrations and explicitly accepting version coupling.

### 2.1. WebResource vs. java.io.File

Tomcat represents individual resources via `org.apache.catalina.WebResource`. This object can describe a file in a directory, an entry inside a WAR/JAR, or a virtual resource synthesized by resource sets to preserve tree structure.

Selected internal operations:

| WebResource API | Meaning |
|---|---|
| `exists()` | Whether the resource exists |
| `isFile()` / `isDirectory()` | Distinguishes file from directory |
| `getInputStream()` | Reads contents; stream must be closed |
| `getContentLength()` | Content byte length |
| `getLastModified()` | Modification timestamp |
| `getETag()` | Metadata assisting change detection |
| `getURL()` | Source URL if supplied by implementation |
| `getWebappPath()` | Logical path within the web application |
| `isVirtual()` | Virtual resource synthesized to preserve directory structure |

Never assume a `WebResource` always corresponds to a physical file accessible via `java.io.File`. An unpacked-disabled WAR or custom resource set has no ordinary filesystem path; `ServletContext.getRealPath()` can also return `null`.

## 3. StandardRoot and WebResourceSet Groups

The default implementation `StandardRoot` manages sets of `WebResourceSet`. In typical setups, `MainResources` comes from the Context's `docBase`; additional sources come from configuration or JAR discovery.

| Group | Typical Source | Purpose |
|---|---|---|
| **PreResources** | `DirResourceSet` or `FileResourceSet` outside WAR | Mount and prioritize external resources ahead of `MainResources` |
| **MainResources** | WAR or exploded directory pointed to by `docBase` | Primary application source |
| **ClassResources** | Classloader-oriented views over JARs mapped into classpath | Provides unified classpath resource lookups |
| **JarResources** | `META-INF/resources` contents of discovered JARs | Exposes static/web resources from libraries |
| **PostResources** | External directory, file, or JAR outside WAR | Supplies fallbacks when higher-priority sets lack a resource |

For modern Tomcat `StandardRoot`, configuration documentation states the full search order as:

~~~text
PreResources
    ↓
MainResources
    ↓
ClassResources
    ↓
JarResources
    ↓
PostResources
~~~

**Interpret `ClassResources` in its proper context.** It is a specialized group tied to classloader lookups. For public web URL paths, the practical mental model is **Pre → Main → JAR resources → Post**; do not infer that `.class` files in `WEB-INF/lib` become publicly downloadable at URLs simply because `ClassResources` exists.

Per `WebResourceRoot` API docs, `getResource(path)` returns the first matching resource per search rules, while `getResources(path)` can return shadowed copies from lower-priority sets as well. Thus, a file "present in the WAR" may still not be the one actually served if a `PreResources` mount provides the same web path.

### 3.1. PreResources: Intentional Overrides

`PreResources` is searched before `MainResources`. If `/assets/theme.css` exists in `PreResources` and also in the WAR, `PreResources` wins when Tomcat resolves that path.

This is a powerful mechanism for environment-specific asset overrides or connecting externally managed sources. It can also create silent drift between staging and production if mount configs are not tracked.

### 3.2. MainResources: The Canonical Release Source

`MainResources` comes from the Context's `docBase`, whether a packed WAR or exploded directory. For standard deployments, `MainResources` is the most traceable source because it ties directly to build artifacts and release checksums.

Directly editing files inside an exploded WAR directory should not be used as a long-term release practice. Tomcat can overwrite changes on redeploy, and out-of-band edits break artifact traceability.

### 3.3. JarResources: Resources in META-INF/resources

During application startup, Tomcat scans eligible JARs and detects resources placed under `META-INF/resources`. Those resources are added to `JarResources` for lookup by web path.

For example, if `ui-kit.jar` contains:

~~~text
META-INF/resources/ui/reset.css
~~~

the published logical path is:

~~~text
/ui/reset.css
~~~

It is not `/META-INF/resources/ui/reset.css` and not `/WEB-INF/lib/ui-kit.jar/META-INF/resources/ui/reset.css`. Those internal packaging paths are not the public URLs.

### 3.4. PostResources: Fallback Additions

`PostResources` is searched after `Main` and `JarResources`. It fits cases where external files should be served only if the app itself does not ship a file at that path—such as a shared media folder mounted at `/shared-media`.

If `MainResources` contains a file at the same path, it shadows `PostResources`. Choose `Post` when external sources must never override release-packaged files.

### 3.5. Shadowing Rules

Precedence applies beyond exact filename collisions. A **file** in a higher-priority resource set can shadow an entire **directory of the same name** and everything beneath it in lower-priority sets.

For example, if `PreResources` has a file `/docs` while `MainResources` has a directory `/docs/guide.html`, web path `/docs/guide.html` may become unreachable as expected. Do not compare only basenames; check ancestor paths and file-vs-directory types.

### 3.6. Resource-Set Ordering Is Not Classloader Delegation

The order of **resolving web resources** and the order of **loading Java classes** are separate mechanisms. The webapp classloader is also governed by parent delegation rules, container-provided Servlet/Jakarta APIs, and checking `WEB-INF/classes` before `WEB-INF/lib`. Never use Pre/Main/Jar/Post ordering as a complete explanation for `ClassCastException` or `NoSuchMethodError`.

## 4. WebResourceSet Implementations

Tomcat provides these common resource set implementations:

| Implementation | `base` Points To | Use Case |
|---|---|---|
| `org.apache.catalina.webresources.DirResourceSet` | Filesystem directory | Mount an entire file/folder tree into the webapp |
| `org.apache.catalina.webresources.FileResourceSet` | A single specific file | Mount one file at a specific web path |
| `org.apache.catalina.webresources.JarResourceSet` | JAR file | Mount contents from a JAR with matching `internalPath` |
| Main resource set created by Tomcat | WAR or exploded directory | Primary application source |

Other implementations support packed WARs, nested JARs, or specialized setups; not all need explicit XML declarations. Most applications use default `StandardRoot` without custom `ResourceSet` entries.

Three key attributes when declaring additional sources:

| Attribute | Meaning |
|---|---|
| `base` | Absolute path to actual directory, file, or JAR |
| `webAppMount` | Mount point inside the web application's resource space; starts with `/` |
| `internalPath` | Root path inside `base` to expose; starts with `/`; typically `/` for directories |

Mapping example:

~~~text
Filesystem base:   /srv/orders/shared-assets
webAppMount:       /media
internalPath:      /

Physical file:     /srv/orders/shared-assets/logo.svg
Webapp path:       /media/logo.svg
Client URL:        /orders/media/logo.svg
~~~

Context path `/orders` is excluded from `webAppMount`. Never prepend the Context path inside `webAppMount`, or paths will be doubled.

## 5. Declaring Resources in the Context Descriptor

`<Resources>` is a child element of `<Context>`. If omitted, Tomcat creates a default implementation sufficient for most apps.

Example Context descriptor mounting an external public media directory:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot"
               cachingAllowed="true"
               cacheMaxSize="20480"
               cacheObjectMaxSize="512"
               cacheTtl="5000"
               allowLinking="false"
               readOnly="true">

        <PostResources
            className="org.apache.catalina.webresources.DirResourceSet"
            base="/srv/orders/shared-assets"
            webAppMount="/media"
            internalPath="/"
            readOnly="true" />
    </Resources>
</Context>
~~~

With Context path `/orders`, `/srv/orders/shared-assets/logo.svg` becomes servable at `/orders/media/logo.svg`, provided the file exists and servlet mappings/security permit access.

Values above are illustrative; verify paths and ensure the service account has read permissions. Mounted directories must contain **only content safe for public exposure**. Never mount `/srv/orders` wholesale if it contains credentials, backups, user data, or sensitive config files.

### 5.1. Switching PostResources to PreResources

To override WAR resources under a clear policy:

~~~xml
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot">
        <PreResources
            className="org.apache.catalina.webresources.DirResourceSet"
            base="/srv/orders/approved-overrides"
            webAppMount="/assets"
            internalPath="/"
            readOnly="true" />
    </Resources>
</Context>
~~~

When `/srv/orders/approved-overrides/theme.css` exists, `/assets/theme.css` serves it ahead of the file in the WAR. If missing, Tomcat continues down the search order. Overrides add flexibility yet demand strict write-access control and auditing: anyone able to write to the override directory can change browser-delivered content without rebuilding the WAR.

### 5.2. Do Not Put Resources XML in web.xml

`<Resources>` belongs in **Tomcat Context configuration**, such as an external descriptor:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

or `META-INF/context.xml` inside the WAR when permitted by the Host. It is not a standard element of `WEB-INF/web.xml`.

If an external Context descriptor exists, it may take precedence per deployment rules. Host flags such as `deployXML` and `copyXML` govern how Tomcat handles packaged descriptors. Maintain one clearly governed configuration source and verify effective runtime Context settings.

### 5.3. When Are FileResourceSet or JarResourceSet Needed?

To mount a single file, use `FileResourceSet` pointing `base` to that file at a target mount path. To expose resources from a JAR outside the WAR, use `JarResourceSet` specifying the exact `internalPath`. Attribute usage must match your Tomcat branch and implementation.

Example exposing approved static content from an external JAR:

~~~xml
<Context>
    <Resources>
        <PostResources
            className="org.apache.catalina.webresources.JarResourceSet"
            base="/srv/orders/libs/ui-assets.jar"
            webAppMount="/ui"
            internalPath="/META-INF/resources/ui" />
    </Resources>
</Context>
~~~

If the JAR holds `META-INF/resources/ui/main.css`, the webapp path becomes `/ui/main.css`. Never mount the entire JAR root (exposing classes or non-public `META-INF` files) arbitrarily into the web root.

For `JarResourceSet`, read-only is inherent to JAR files. When mounting resource sets to supply libraries onto the classpath, semantics and lookup precedence can differ from static assets; consult docs for your exact Tomcat branch.

## 6. Accessing Resources via ServletContext

Java applications should prefer standard Servlet APIs when reading files belonging to the web application. `ServletContext` understands logical Context paths regardless of whether resources reside in an expanded WAR, packed WAR, or mounted resource set.

| API | Return Value | Use When |
|---|---|---|
| `getResource("/path")` | `URL`, or `null` if not found | Need a resource `URL` |
| `getResourceAsStream("/path")` | `InputStream`, or `null` if not found | Reading content bytes, even without a real filesystem path |
| `getResourcePaths("/dir/")` | Set of child paths, or `null` if none | Listing resources inside a directory |
| `getRealPath("/path")` | Filesystem path or `null` | Only when deployment provides real filesystem paths and API supports it |
| `getMimeType("name")` | Container-determined MIME type if known | Returning appropriate `Content-Type` for a resource |

Paths passed to `getResource` and `getResourceAsStream` must begin with `/` and are relative to the **web application root**, not the OS root or a URL containing the context path.

### 6.1. Reading Templates Inside WEB-INF

For example, `WEB-INF/templates/receipt.txt` cannot be fetched directly via URL, yet server code can read it:

~~~java
import jakarta.servlet.ServletContext;
import java.io.InputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class ReceiptTemplateReader {
    private ReceiptTemplateReader() {
    }

    public static String load(ServletContext context) throws IOException {
        String path = "/WEB-INF/templates/receipt.txt";

        try (InputStream input = context.getResourceAsStream(path)) {
            if (input == null) {
                throw new IOException("Missing web resource: " + path);
            }
            return new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }
}
~~~

`readAllBytes()` fits small templates whose size is bounded and build-controlled. For large files, stream in chunks with byte limits. Never use this pattern to buffer multi-gigabyte user uploads into the JVM heap.

This snippet uses the `jakarta.servlet` namespace (for Jakarta-generation Tomcat); on Tomcat 9 or legacy Servlet APIs, import `javax.servlet.ServletContext`. Java APIs must also match your JDK version.

### 6.2. Listing a Logical Directory

~~~java
Set<String> paths =
        servletContext.getResourcePaths("/assets/");

if (paths != null) {
    for (String path : paths) {
        System.out.println(path);
    }
}
~~~

This list reflects resources visible to the Context per configuration, potentially including external mounts. Do not treat it as a general file manager or expose raw paths to unauthorized users.

### 6.3. Why Can getRealPath Return null?

A common mistake:

~~~java
String filename = servletContext.getRealPath("/WEB-INF/data/schema.json");
Files.readString(Path.of(filename)); // Fails if filename == null
~~~

With packed WARs, custom `ResourceSet` implementations, or deployments not mapping resources to standalone files, `getRealPath` can return `null`. This code also couples directly to container filesystem layout.

More portable approach:

~~~java
try (InputStream input =
        servletContext.getResourceAsStream("/WEB-INF/data/schema.json")) {
    if (input == null) {
        throw new FileNotFoundException("schema.json");
    }
    // Read/parse data from input.
}
~~~

Use `getRealPath` only when a native filesystem path is strictly required, handling `null` gracefully with a fallback. When frameworks require real paths for native libraries, externalize files to a dedicated directory with an explicit lifecycle.

### 6.4. Do Not Abuse Resource APIs for File Writes

`ServletContext` primarily offers read-only resource APIs. While `WebResourceRoot` has internal methods like `write`, `mkdir`, or `delete`, they operate only on `MainResources` under specific conditions; JAR or Pre/Post sets can be read-only or shadow `Main`.

To store uploads or business data, use a dedicated directory or object storage outside the web root with proper limits and cleanup. Never treat the WAR or exploded webapp directory as persistent writable storage.

## 7. Web Resources and Classloader Resources Are Distinct Spaces

A resource may be a static web file, a classpath resource, or both under special setups. Know which API searches which namespace:

| Need | API / Path | Notes |
|---|---|---|
| Fetch web file `/assets/app.css` | `ServletContext.getResourceAsStream("/assets/app.css")` | Path starts with `/`, relative to web root |
| Read protected file in `/WEB-INF/templates` | `ServletContext.getResourceAsStream("/WEB-INF/templates/a.txt")` | Server-readable; blocked from direct client HTTP access |
| Find resource in `WEB-INF/classes/com/example` | `ClassLoader.getResourceAsStream("com/example/messages.properties")` | Classpath names usually omit leading `/` |
| Find resource alongside a Java package | `SomeClass.getResourceAsStream("messages.properties")` | Package-relative without leading `/` |
| Find absolute classpath resource via `Class` API | `SomeClass.getResourceAsStream("/com/example/messages.properties")` | Leading `/` means classpath root |
| Direct Tomcat API lookup | `WebResourceRoot.getClassLoaderResource("/...")` | For Tomcat-internal/coupled extensions |

For example, `WEB-INF/classes/com/example/orders/messages.properties` can be read via:

~~~java
try (InputStream input = OrderServlet.class.getResourceAsStream(
        "/com/example/orders/messages.properties")) {
    if (input == null) {
        throw new FileNotFoundException("messages.properties");
    }
    // Load Properties or parse contents.
}
~~~

Meanwhile, `ServletContext.getResourceAsStream("/WEB-INF/classes/com/example/orders/messages.properties")` uses the web application path. Both may resolve the same underlying bytes, yet lookup paths and classloader mechanics differ.

### 7.1. WEB-INF/classes and WEB-INF/lib

Tomcat's webapp classloader loads classes and Java classpath resources. Per `WebResourceRoot` API contract, `getClassLoaderResource` searches `WEB-INF/classes` ahead of JARs in `WEB-INF/lib`. Ordering among JARs should remain consistent within a webapp lifecycle, yet must not be assumed to follow disk or alphabetical JAR names unless guaranteed by spec.

If two JARs both ship `application.properties` or a service provider file, which resource wins depends on the loader, JAR ordering, and API called. To select resources reliably, use distinct paths/namespacing and avoid naming collisions.

### 7.2. ClassResources in StandardRoot

In modern Tomcat versions, when JARs are mounted at `/WEB-INF/lib`, Tomcat can create `ClassResources` to look up classpath content from those JARs. Consequently, **the order of resource sets declared in XML is not always the classloading order**.

For instance, mounting an extra classes folder into `/WEB-INF/classes` via `PostResources` while mounting a JAR at `/WEB-INF/lib` may let `ClassResources` resolve ahead of `PostResources`, contradicting naive expectations from XML order. Tomcat docs distinguish mounting JARs via `FileResourceSet` into `/WEB-INF/lib` versus mounting `JarResourceSet` directly at `/WEB-INF/classes` for specialized classpath needs.

Prefer standard WAR structure and build-tool dependency management. Extend classpaths via `ResourceSet` only when genuinely required and backed by classloader/resource ordering tests.

### 7.3. Do Not Let Classloader Boundaries Hide Packaging Bugs

If a library in `$CATALINA_BASE/lib` carries a resource matching one in `WEB-INF/lib`, classloader delegation also affects which version loads. A webapp's `WebResourceRoot` **does not replace all** of Tomcat's classloader hierarchy. When hitting same-name `ClassCastException`, `NoSuchMethodError`, or missing SPI providers, inspect defining loaders, dependency scopes, and resource origins together.

## 8. Role of WebResourceRoot in JSP

JSPs belong to web application resources and are processed by Tomcat via the JSP engine (Jasper) and the JSP Servlet mapping. When a client requests an allowed JSP, the container locates the resource, Jasper compiles the JSP into a Java Servlet if needed, and executes the generated Servlet to return HTML or other content.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat
    participant R as WebResourceRoot
    participant J as Jasper / JSP Servlet
    B->>T: GET /orders/views/catalog.jsp
    T->>J: Route to JSP servlet
    J->>R: Locate JSP resource
    R-->>J: JSP source / resource metadata
    J->>J: Translate, compile if required
    J-->>T: Generated servlet executes
    T-->>B: HTML response
~~~

This diagram outlines the flow. Jasper can cache compilation results, check JSP modifications, and load compiled JSP classes. The underlying source can be a WAR, exploded directory, or mounted resource set; thus, a JSP need not map to a simple local file path.

### 8.1. JSPs Inside WEB-INF and Server-Side Forward

A common convention stores JSP templates at:

~~~text
WEB-INF/views/order-detail.jsp
~~~

A Servlet Controller forwards the request:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class OrderController extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        request.setAttribute("orderId", "O-100");
        request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
               .forward(request, response);
    }
}
~~~

Clients cannot directly fetch `/orders/WEB-INF/views/order-detail.jsp`. However, the application's dispatcher can process it because the container accesses resources inside the Context. This protects server-rendered views from unintended direct access.

Never forward after the response is committed. Data passed into JSPs must be contextually HTML-escaped during rendering to prevent XSS.

### 8.2. JSP Includes and Resource Lookup

JSPs can include files to reuse view fragments:

~~~jsp
<%@ include file="/WEB-INF/views/fragments/header.jspf" %>
<main>
    <h1>Orders</h1>
</main>
~~~

The `include` directive executes during JSP translation into a Servlet, unlike runtime `<jsp:include>` during request handling. When an included file changes, Jasper must recognize the dependency and recompile per JSP check policies. If applying external overrides to JSP fragments, verify change detection works properly in that setup.

### 8.3. JSP Tag Libraries Inside JARs

A JAR in `WEB-INF/lib` can package TLDs under `META-INF` and tag files under `META-INF/tags`. This is metadata for the JSP engine, distinct from `META-INF/resources` used for publishing static web assets. Do not expose all of `META-INF` as public resources to "fix" missing taglibs.

When JSP reports a missing tag library, inspect the JAR, TLD, URI, compatible Jakarta/JSP namespace, and scanning config. Receiving `200 OK` for a CSS file does not prove taglibs in the same JAR were discovered properly.

## 9. META-INF/resources and Static Assets in Libraries

The Servlet specification allows JAR libraries in `WEB-INF/lib` to carry web resources under:

~~~text
ui-kit.jar
└── META-INF/
    └── resources/
        ├── ui/
        │   ├── theme.css
        │   └── widget.js
        └── images/
            └── icon.svg
~~~

URLs under Context `/orders` become:

~~~text
/orders/ui/theme.css
/orders/ui/widget.js
/orders/images/icon.svg
~~~

Tomcat discovers `META-INF/resources` at Context startup and adds them to `JarResources`. If `MainResources` contains a file at the same path, `MainResources` takes precedence over `JarResources`.

### 9.1. Precedence When Multiple JARs Share a Path

Suppose both `ui-kit-a.jar` and `ui-kit-b.jar` contain `META-INF/resources/ui/theme.css`. Ordering among JAR resources follows `WebResourceRoot` registration rules; do not rely on disk layout or JAR filenames to select a winner.

The clean solution is scoping paths by library or version, e.g.:

~~~text
/ui-kit-a/v1/theme.css
/ui-kit-b/v2/theme.css
~~~

This prevents silent overrides when upgrading dependencies. If an app needs to override a library asset, put the override explicitly in `MainResources` or `PreResources` rather than hoping one JAR loads after another.

### 9.2. WEB-INF/classes/META-INF/resources Does Not Behave Like JARs by Default

Resources placed in `WEB-INF/classes/META-INF/resources` are not treated like JAR resources by default per standard rules. Tomcat offers a Context extension `addWebinfClassesResources` for certain extra mappings; this feature is off by default on supporting versions.

To serve public assets from your own app source, place them cleanly at the WAR root (e.g., `src/main/webapp/assets` in Maven WAR projects) or use your framework's frontend bundling mechanism. Avoid relying on Tomcat-specific extensions when portability matters.

### 9.3. Do Not Confuse WAR Root META-INF with JAR META-INF

`META-INF/resources` inside **a JAR in `WEB-INF/lib`** has special Servlet semantics for web resources. Putting library JARs in the **WAR's** `META-INF` or creating `META-INF/resources` at the WAR root does not trigger the same discovery as JARs in `WEB-INF/lib`.

Always verify **archive level** before diagnosing 404s: WAR, JAR inside WAR, and exploded directory are distinct layers.

## 10. DefaultServlet and Serving Static Files

Tomcat uses `org.apache.catalina.servlets.DefaultServlet` to serve static resources and, when enabled, directory listings. Its mapping is normally in `$CATALINA_BASE/conf/web.xml` and can be overridden in the application's deployment descriptor.

`DefaultServlet` uses the web resources subsystem to locate files, read metadata, send responses with `Content-Type`, `Content-Length`/`ETag`/`Last-Modified`, and handle conditional requests. When a static file at the web root fails to serve, inspect both mappings and resource root settings.

### 10.1. Directory Listings

Directory listing is normally disabled by default. Do not enable it in public environments just to debug resource roots: directories can hold many entries, consume resources, and leak filenames. Use administrative tools with access control if internal browsing is needed.

### 10.2. DefaultServlet read-only State

`DefaultServlet`'s `readonly` `init-param` controls whether write HTTP methods like `PUT` or `DELETE` are accepted. That setting **differs** from `readOnly` on `WebResourceRoot` or individual `ResourceSet` entries:

| Setting | Scope |
|---|---|
| `DefaultServlet readonly` | HTTP method policy for the static-resource-serving Servlet |
| `Resources readOnly` | Writability of `MainResources` through resource management APIs |
| `ResourceSet readOnly` | Mutability of that specific resource set |

Never set `DefaultServlet` `readonly=false` merely because your app supports file uploads. Implement dedicated upload endpoints with authentication, validation, quotas, and storage outside the web root.

### 10.3. Sendfile and Large Files

With supporting Connectors and file sources, Tomcat can use `sendfile` for more efficient file transfers. This differs from JSPs or APIs reading files into a `byte[]`. If a resource comes from a JAR archive, custom `ResourceSet`, or source without a direct filesystem path, `sendfile` applicability may differ.

Do not assume every file served via `WebResourceRoot` uses zero-copy `sendfile`. Monitor throughput, CPU, I/O, and Connector docs when tuning large-file delivery; for high-volume downloads, consider CDNs or object storage.

## 11. StandardRoot Resource Cache

Tomcat maintains a cache for **static web resources** to avoid repeated file or archive lookups. Common `<Resources>` attributes:

| Attribute | Unit | Meaning |
|---|---|---|
| `cachingAllowed` | Boolean | Enables/disables resource caching |
| `cacheMaxSize` | KiB | Maximum total cache capacity |
| `cacheObjectMaxSize` | KiB | Maximum size of a single cacheable resource |
| `cacheTtl` | Milliseconds | Revalidation interval for cached entries |
| `archiveIndexStrategy` | Enum/string | Indexing strategy for JAR archive lookups |
| `trackLockedFiles` | Boolean | Tracks unclosed streams/handles for leak diagnostics |

Per Tomcat 11 docs (verify against your exact branch):

- `cachingAllowed` defaults to `true`.
- `cacheMaxSize` defaults to 10240 KiB (10 MiB).
- `cacheObjectMaxSize` defaults to 512 KiB and may be capped so it does not exceed `cacheMaxSize / 20`.
- `cacheTtl` defaults to 5000 ms (5 seconds).
- `trackLockedFiles` defaults to `false`.

Example:

~~~xml
<Context>
    <Resources
        className="org.apache.catalina.webresources.StandardRoot"
        cachingAllowed="true"
        cacheMaxSize="20480"
        cacheObjectMaxSize="512"
        cacheTtl="5000" />
</Context>
~~~

This illustrates a 20 MiB resource cache, not a universal recommendation for every application. When many Contexts share one JVM, every resource cache consumes heap memory.

### 11.1. cacheTtl Is Not Browser Cache-Control

`cacheTtl` governs when Tomcat revalidates entries in its **server-side resource cache**. It does not instruct browsers to cache resources for 5 seconds, nor does it replace HTTP `Cache-Control`, `Expires`, or CDN policies.

If users still see stale CSS, multiple cache layers may be involved:

~~~mermaid
flowchart LR
    B[Browser cache] --> C[CDN / reverse proxy cache]
    C --> D[Tomcat DefaultServlet]
    D --> T[WebResourceRoot cache]
    T --> F[WAR / JAR / external directory]
~~~

Inspect each layer via response headers, cache keys, file versions, and logs before adjusting `cacheTtl`.

### 11.2. When Should You Increase the Cache?

Caching helps apps with frequent repeated resource lookups or JARs packed with assets. However, sizing it too large expands heap footprint and GC pressure. If the cache is undersized, Tomcat may log warnings about insufficient cache space; measure hit/miss rates, entry counts, and heap before tuning.

For numerous large assets, prefer fingerprinted filenames and proper HTTP/CDN caching over trying to fit every file inside Tomcat's internal memory cache.

### 11.3. archiveIndexStrategy and JAR-Heavy Applications

On supporting Tomcat versions, `archiveIndexStrategy` offers modes such as `simple`, `bloom`, or `purged` to optimize archive lookups. These primarily affect lookup or startup time when many JARs are present; gains depend on workload.

Never tweak index strategies just because a `404` appeared. First prove the file is in the right place and mapped; benchmark index tuning only when profiling confirms lookup overhead.

## 12. Resource Root Lifecycle During Deploy and Redeploy

`WebResourceRoot` is bound to a Context and follows the web application lifecycle. On deploy, Tomcat initializes `MainResources`, additional configured sets, and JAR resources before lookups occur. When stopping the app, container-managed resource sets, caches, and handles must be released.

~~~mermaid
flowchart TD
    A[Deploy WAR or expanded directory] --> B[Create Context and resources]
    B --> C[Initialize StandardRoot and resource sets]
    C --> D[Discover JARs and metadata]
    D --> E[Make resources available for app start]
    E --> F[Requests: static, JSP, Servlet]
    F --> G[Stop / reload / undeploy]
    G --> H[Release caches, streams and archive handles]
    H --> I[Next deployment gets new resource state]
~~~

Exact internal callback order depends on Tomcat version and configuration; the diagram illustrates responsibilities and lifecycle transitions. Editing a file on disk **does not always mean** the resource root rebuilt or caches invalidated immediately.

### 12.1. Packed WAR vs. Exploded WAR

| Deployment Mode | Characteristics | Consequence for Resource Lookup |
|---|---|---|
| Packed WAR | Uses compressed archive as source | Never assume every resource has a local filesystem path |
| Exploded WAR | Contents unpacked into directory | Files exist on disk yet still pass through resource/cache layers |
| External directory/JAR set | Declared inside `<Resources>` | Can reside outside artifact; permissions and lifecycle depend on config |
| Custom non-filesystem implementation | Backed by database or remote store | Code relying on `getRealPath()` breaks; use `ServletContext` resource API |

Tomcat also includes `ExtractingRoot` for specific needs: when using packed WARs, it can extract `WEB-INF/lib` JARs into the application's work directory to cut archive-scanning/access overhead in certain scenarios. This is a container optimization and does not alter Servlet WAR packaging rules.

### 12.2. Do Not Edit Running Artifacts as an Update Strategy

With Tomcat `autoDeploy`, replacing a WAR or descriptor can trigger reload/redeploy per Host policy. However, partial file copies, manual edits inside exploded folders, or swapping open JARs can produce unpredictable states, especially on Windows due to file locks.

Production pipelines should deploy immutable artifacts, verify checksums, and execute controlled rollouts. For independently updated assets, use versioned external sources and explicit cache invalidation instead of overwriting files underneath a live webapp.

### 12.3. trackLockedFiles for Diagnosing Leaks

Enabling `trackLockedFiles="true"` lets Tomcat track unclosed resource streams/handles and report them on Context shutdown. Example:

~~~xml
<Context>
    <Resources
        className="org.apache.catalina.webresources.StandardRoot"
        trackLockedFiles="true" />
</Context>
~~~

This adds overhead because it records open handles and stack traces. Use it as a targeted diagnostic tool, not as a substitute for `try-with-resources` or closing application-owned streams, readers, and JAR handles.

If repeated redeploys leave files undeletable or grow memory, also check for classloader leaks, schedulers/`ThreadLocal` leaks, and unclosed resource streams. `trackLockedFiles` catches certain handles yet does not guarantee catching every memory or resource leak.

## 13. Security When Mapping Resource Sources

`WebResourceRoot` determines which resources are visible inside the application namespace; the HTTP layer adds Servlet mappings and security constraints. Adding an external directory via `PreResources` or `PostResources` can expose files inside that directory over URLs.

### 13.1. allowLinking and Symbolic Links

`allowLinking` determines whether resource sets follow symbolic links. Default is typically `false`. On **case-insensitive filesystems**, especially Windows, Tomcat documentation warns **never to set `allowLinking=true`** because it can bypass case-sensitivity checks and expose JSP source or protected files.

Safe configuration example:

~~~xml
<Context>
    <Resources allowLinking="false" />
</Context>
~~~

Never enable symlinks merely to work around a `404`. Verify real paths, read permissions, case sensitivity, mount roots, and operational requirements. If symlinks must be used in an approved environment, conduct a security review and map only directories containing public assets.

### 13.2. WEB-INF and META-INF Are Protected Areas

The Servlet container blocks direct HTTP requests to paths under the application's `WEB-INF` and `META-INF` per standard rules. However, that **does not make arbitrary mounted filesystem directories safe**.

Example:

~~~text
/srv/orders/config/secret.properties
~~~

If `/srv/orders/config` is mounted at `/public-config`, `secret.properties` becomes visible as a resource at `/public-config/secret.properties`. It is not protected simply because it happens to be a "server config file." Never mount secrets, private keys, backups, logs, or personal data into the web root.

Server code reading files inside `WEB-INF` is normal and valid. What is blocked is direct HTTP access from clients; do not conflate the two scopes.

### 13.3. Prevent PreResources from Overriding Code or Security-Critical Assets Arbitrarily

`PreResources` carries high precedence. Anyone with write permissions to an override directory could inject modified `index.html`, JavaScript, or JSPs and alter what the application serves. Therefore:

- Mount only explicit, clearly named paths.
- Restrict filesystem write permissions and mount read-only where appropriate.
- Check for path overlaps with authentication/session-sensitive resources.
- Review external sources as part of release/configuration management.
- Audit which files are overridden, along with version/checksum and ownership.

Never mount a client-writable directory at a path that can execute JSPs or load classpath resources.

### 13.4. Configure readOnly at the Appropriate Level

`readOnly=true` on `<Resources>` blocks writes to `MainResources` through Tomcat resource APIs; individual `ResourceSet` elements also accept `readOnly`. This mitigates runtime tampering with application resources, yet does not replace NTFS/POSIX permissions, OS process privileges, security constraints, and `DefaultServlet` settings.

To limit blast radius, grant the Tomcat service account permissions only to directories it legitimately needs to read/write. Store operational configuration containing secrets where no URL mount exposes it.

## 14. Troubleshooting Missing or Wrong Resource Content

When a URL returns `404`, causes include wrong paths, Context failing to deploy, unmounted resource sets, JARs lacking `META-INF/resources`, altered `DefaultServlet` mappings, or resources shadowed by higher-priority files/directories.

| Symptom | Common Possibility | Evidence to Inspect |
|---|---|---|
| `/orders/media/logo.svg` returns 404 | Wrong `PostResources` base, missing file, read permissions, or wrong Context path | External descriptor, real filesystem, startup logs |
| File exists inside JAR yet URL 404s | Wrong path instead of `META-INF/resources`, or JAR not in `WEB-INF/lib` | List JAR contents, inspect `JarResources` and scanning |
| CSS returns 200 yet serves old version | `MainResources`/`PreResources` shadowing or caching at some tier | Source path, checksums, HTTP headers, CDN, resource cache |
| Direct access to JSP in `WEB-INF` returns 404 | Intentional URL protection behavior | Use server-side `forward` |
| JSP `forward` still fails | Wrong `RequestDispatcher` path, JSP compile error, missing class/taglib | Jasper logs, JSP presence in artifact |
| `getRealPath()` returns `null` | Packed WAR or resource lacking real filesystem path | Switch to `getResourceAsStream()` |
| Uploaded files vanish after redeploy | App writes inside exploded WAR | Move data to independent persistent storage |
| Asset differs across nodes | Out-of-sync external resource sets/configs | Compare checksums and Context descriptors per node |
| Windows deploy hits symlink/case bugs | Inappropriate path normalization or `allowLinking` | Inspect real paths, symlinks, filesystem case |
| Slow JAR lookups/startup | Numerous JAR/resource entries, scanning/index, or cache settings | Startup profile, JAR inventory, archive index |
| Cannot delete old WAR | Unclosed streams/archive handles holding resources | Lock logs, `trackLockedFiles`, undeploy lifecycle |

### 14.1. Ordered Investigation Procedure

1. Confirm Context path, Host, deploy status, and running artifact version.
2. Check URL and servlet mappings: confirm whether `DefaultServlet`, JSP Servlet, or the expected endpoint handles the request.
3. Inspect resources at the right layer: WAR root, `WEB-INF/classes`, JAR `META-INF/resources`, or external `base`.
4. Identify which `<Resources>` config is actually active and whether Pre/Post mounts exist.
5. Compare colliding paths across precedence order.
6. Check read permissions, symlinks, case sensitivity, and path normalization.
7. If the file exists yet wrong content is served, check server cache, reverse proxy, CDN, and browser caches.
8. Inspect Tomcat logs (Context/JAR scanning/Jasper) and enable deeper diagnostics only when needed.
9. Fix config or artifact and redeploy via controlled workflow.
10. Verify URL, checksum, and response headers afterward.

### 14.2. Comparing Server Responses with curl

Check the resource over HTTP:

~~~bash
curl -i http://127.0.0.1:8080/orders/media/logo.svg
~~~

Inspect headers alone:

~~~bash
curl -I http://127.0.0.1:8080/orders/assets/app.css
~~~

Download the response to compare checksums against the expected file:

~~~bash
curl -fsS -o observed.css \
    http://127.0.0.1:8080/orders/assets/app.css
sha256sum observed.css
~~~

When behind a reverse proxy/CDN, test both the public URL and the backend endpoint in permitted test environments. If the two hops differ, inspect `Cache-Control`, `ETag`, `Last-Modified`, `Age`, and proxy cache indicators. Note that those headers depend on each tier's HTTP policies, not `WebResourceRoot` alone.

### 14.3. Inspecting Archive Contents at the Right Level

List WAR contents:

~~~bash
jar tf orders.war | grep -E '^(assets/|WEB-INF/lib/|META-INF/)'
~~~

Inspect a library extracted into a separate staging/test folder:

~~~bash
jar tf ui-kit.jar | grep '^META-INF/resources/'
~~~

Paths inside the JAR must match exactly. For example, `META-INF/resource/ui.css` missing the "s" will not be discovered like `META-INF/resources/ui.css`. Likewise, a JAR holding assets placed under `WEB-INF/classes` instead of `WEB-INF/lib` may not undergo `JarResources` discovery.

### 14.4. Diagnostics via ServletContext

In a **test environment only**, you can expose an endpoint checking whether the container resolves a logical resource:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.net.URL;

@WebServlet("/internal-resource-check")
public class ResourceCheckServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        String path = "/media/logo.svg"; // Fixed path, never taken from user input.
        URL url = getServletContext().getResource(path);

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                url == null ? "Resource missing" : "Resource available");
    }
}
~~~

This intentionally avoids printing physical URLs to clients. In production, never open endpoints accepting arbitrary user paths or revealing file locations, especially for resources under `WEB-INF` or external mounts.

If `ServletContext` finds the file yet HTTP returns `404`, focus on routing, security mappings, or serving handlers. If `ServletContext` itself returns `null`, inspect the resource root and file sources.

### 14.5. Distinguishing Shadowed Files from Missing Files

`WebResourceRoot.getResource(path)` returns the winning prioritized source; `getResources(path)` can list all matching copies including shadowed ones from lower-priority sets. This API aids Tomcat extensions or diagnostic tools; portable apps should rely on mount logs and artifact inspection rather than coupling to Tomcat-internal APIs.

Simulated example:

~~~text
PreResources:   /assets/app.css => v2 (override)
MainResources:  /assets/app.css => v1 (WAR)
JarResources:   /assets/app.css => v0 (library)
PostResources:  /assets/app.css => fallback

Visible at /assets/app.css: PreResources v2
~~~

Removing v2 from `PreResources` makes `Main` v1 visible. Keep in mind resource caches have revalidation windows and live Context edits may require reloads depending on the change. In production, verify lifecycle/configuration after updates.

## 15. Designing Resource Sources for Production

### 15.1. Keep Application Artifacts Immutable

Package most HTML, JSP, CSS, and JavaScript inside the built WAR; attach build versions or content hashes to assets requiring long-term caching. Environment-specific settings such as hostnames, secrets, certificates, storage paths, and backend endpoints belong outside the artifact via secure configuration mechanisms.

Never treat `PreResources` as a casual way to hotfix JSPs on production servers. Urgent UI changes should go through versioned builds and releases; external overrides should be reserved for governed policies with rollback and auditing.

### 15.2. Mount External Sources Only for Clear Use Cases

Appropriate scenarios include:

- Public image sets managed by a content team and mounted read-only.
- Fallback resource bundles shared across multiple apps.
- Static assets produced by a separate versioned pipeline.
- Tested virtual filesystems or custom resource providers.

When content changes frequently, spans multiple nodes needing synchronization, and handles heavy public traffic, object storage or a CDN is far easier to manage than per-node directory mounts on Tomcat.

### 15.3. Pick the Right Cache Layer

| Content Type | Appropriate Cache |
|---|---|
| CSS/JS with content-hashed names | Long-term browser/CDN cache per version |
| Dynamic HTML/JSP containing user data | Authenticated/authorized caching or no caching per policy |
| Small static files read frequently from WAR/JAR | `WebResourceRoot` cache can reduce lookup cost |
| Uploads or mutable user content | Separate storage, explicit invalidation, and access control |
| Server-side templates/config files | Read/parse once in a controlled manner with lifecycle/invalidation management |

Never enlarge server resource caches to "fix" an HTTP response mis-cached by browsers. Identify which cache actually retains the stale copy.

## 16. Verified Hands-On Exercises

### Exercise 1: Predict Precedence Order

Given four sources all providing `/assets/logo.svg`: Pre has A, Main has B, Jar has C, Post has D. Predict which file gets selected. Then delete A and B sequentially in a test environment, explaining why the chosen source shifts and what happens if a file in Pre shares the name of a directory in Main.

### Exercise 2: Mount a Directory with PostResources

Create a test directory:

~~~text
/srv/orders/shared-assets/
└── logo.svg
~~~

Declare a `DirResourceSet` with `base` pointing to that directory, `webAppMount="/media"`, and `internalPath="/"`. Deploy the WAR at `/orders` and check:

~~~bash
curl -I http://127.0.0.1:8080/orders/media/logo.svg
~~~

Add `media/logo.svg` into `MainResources` in a test WAR to verify `Main` takes precedence over `Post`. Record HTTP status, contents, and expected resource source.

### Exercise 3: Package Static Assets into a JAR

Build a JAR containing `META-INF/resources/widgets/widget.css` and place it in `WEB-INF/lib`. Once started, request:

~~~text
/orders/widgets/widget.css
~~~

Then intentionally move the file to `META-INF/widget.css` inside the JAR and observe the failure. Explain why directory name and depth govern whether Tomcat registers the resource in `JarResources`.

### Exercise 4: Compare Resource APIs

Place:

~~~text
/WEB-INF/templates/receipt.txt
/WEB-INF/classes/com/example/orders/messages.properties
~~~

Read the first via `ServletContext.getResourceAsStream()` and the second via `Class.getResourceAsStream()`. Then test `getRealPath()` under both packed WAR and exploded WAR deployments, noting when paths can be `null`.

### Exercise 5: Distinguish Server Cache from Browser Cache

Deploy a fingerprinted file `app.123.css`, measure HTTP response headers via `curl`, and configure browser/CDN caching. Next, change content and filename to `app.124.css`. Compare this against keeping the URL unchanged while editing contents on disk; identify which cache tier retains stale data.

### Exercise 6: Inspect JSP and WEB-INF

Place `order-detail.jsp` under `WEB-INF/views`; confirm direct `GET` requests to that URL do not return JSP content. Write a Servlet forwarding to the JSP and inspect the response. Compare behavior when the JSP is placed at a wrong path or contains a Jasper compile error.

## 17. Pre-Release Checklist

- Identified the application's Context path and `docBase`.
- Verified WAR layout and locations of `WEB-INF`, `META-INF`, and `WEB-INF/lib`.
- Distinguished web root, classpath resources, and JAR-packaged resources.
- Used `ServletContext` for webapp resources to stay portable and support packed WARs.
- Avoided assuming `getRealPath()` always returns a filesystem path.
- If using Pre/Post mounts, documented `base`, `webAppMount`, `internalPath`, and rationale.
- Checked for collisions across sources; prevented duplicate public paths across JARs.
- Kept `allowLinking=false`, especially on Windows and case-insensitive filesystems.
- Avoided mounting secrets, internal configs, or upload directories into the public web root.
- Applied `readOnly`, filesystem permissions, and `DefaultServlet` settings at proper levels.
- Closed all streams and resource handles; monitored leaks across reloads/redeploys.
- Distinguished Tomcat's `cacheTtl` from HTTP `Cache-Control`, CDN, and browser caches.
- Measured cache memory and JAR scanning before tuning performance.
- Smoke-tested static assets, JSPs, classpath resources, and external mounts across environments.
- Recorded artifact checksums alongside external config versions to track served resources.

## 18. Key Takeaways

`WebResourceRoot` is Tomcat's internal abstraction managing **a web application's resource collection**. `StandardRoot` combines `MainResources` from the WAR or deployment directory with `PreResources`, `JarResources`, `PostResources`, and classloader-facing `ClassResources`. Precedence explains why two files sharing a web path can coexist while only one is returned.

**Do not conflate three distinct concepts:** physical files inside a WAR/JAR, Context-relative resource paths, and HTTP URLs including the context path. `ServletContext.getResourceAsStream` searches webapp resources; Java classloader resource APIs search classpath resources; Jasper/JSP Servlet and `DefaultServlet` use appropriate mechanisms to compile JSPs or serve static files.

When troubleshooting, trace from Context path and request mappings through archive structure, Pre/Main/Jar/Post settings, access permissions, and each cache layer. When extending sources via resource sets, mount only approved public directories, govern overrides strictly, and keep artifact/redeploy lifecycles traceable.

## References

- [Apache Tomcat – The Resources Component](https://tomcat.apache.org/tomcat-11.0-doc/config/resources.html): `StandardRoot` attributes, resource sets, lookup order, caching, and `allowLinking`.
- [Apache Tomcat – WebResourceRoot API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/WebResourceRoot.html): contract for web resource and classloader resource lookups.
- [Apache Tomcat – WebResourceSet API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/WebResourceSet.html): operations over resource sources, static/classloader scopes, and read-only mode.
- [Apache Tomcat – Default Servlet Reference](https://tomcat.apache.org/tomcat-11.0-doc/default-servlet.html): serving static files, `listings`, `readonly`, and `sendfile`.
- [Apache Tomcat – Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-11.0-doc/appdev/deployment.html): WAR layout, `WEB-INF/classes`, and `WEB-INF/lib`.

These links reference the Tomcat 11 branch at the time of writing; verify API details, defaults, and XML configuration against the exact Tomcat and Servlet/Jakarta Servlet version your application runs on.
