# Configuring Base Directory and Application Resources

When running **embedded Apache Tomcat**, the Java application creates and controls Tomcat via API instead of necessarily installing a standalone Tomcat server and copying a WAR into the `webapps` directory. This deployment model is common in applications with a `main()` method, services packaged as executable JARs, integration tests, and frameworks like Spring Boot. Although the startup mechanism changes, Tomcat still needs a place to store working data and a **web application Context** capable of locating Servlets, static resources, configurations, and libraries.

Two concepts are confused most frequently:

- **Base directory (Tomcat instance base):** where Tomcat derives defaults for several operational container paths, especially working directories. In the embedded API it is typically chosen with `Tomcat.setBaseDir(...)`.
- **Context document base (docBase):** the resource root for a web application, typically an exploded webapp directory or WAR. It is **not** the entire Tomcat base directory.

Confusing these two paths commonly leads to 404s for CSS/JavaScript, failure to load `WEB-INF/web.xml` or Servlet classes, temporary files written to directories lacking permissions, library mix-ups across webapps, or accidental exposure of configuration files. These issues may only surface after changing the working directory, packaging a JAR, running inside a container, or deploying to production.

This lesson belongs to the **Embedded Tomcat** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. The goal is to understand and practice configuring the base directory, Context/docBase, web resource roots, classpath, working directories, OS permissions, and resource lifecycles in Apache Tomcat. Examples target **Tomcat 10.1 / Jakarta Servlet namespace** and require checking APIs for your exact version; Tomcat 9 uses `javax.servlet`, while newer branches use `jakarta.servlet`. No additional special notes (`SPECIAL_NOTE`) apply, so content stays within the lesson scope and Tomcat architecture.

## 1. Why Does Embedded Tomcat Still Need a Directory Structure?

Embedded does not mean every resource lives on a simple flat classpath. Tomcat has its familiar components: **Server → Service → Engine → Host → Context**, Connectors accepting HTTP, and web applications with Servlet mappings, classloaders, and resource roots.

~~~mermaid
flowchart TD
    M["Java application main()"] --> T["new Tomcat()"]
    T --> B["setBaseDir: instance base / work / temp"]
    T --> H["Host: appBase and Context"]
    H --> C["Context: contextPath + docBase"]
    C --> R["WebResourceRoot: WAR, directory, resource JARs, overlays"]
    C --> S["Servlets / Filters / Listeners"]
    S --> L["WEB-INF/classes and WEB-INF/lib"]
    C --> W["Context workDir and tempdir"]
    T --> P["Connector: HTTP/TLS/threads"]
    P --> C
~~~

Tomcat may not need `server.xml` or a full `CATALINA_HOME` layout to run embedded, yet **the concepts of Host, Context, WebResourceRoot, and work directories still exist**. A valid configuration must separate packaged code/resources from writable runtime data.

### Four Important Path Types

| Type | Example | Role | Should they be combined? |
|---|---|---|---|
| Tomcat base directory | `/var/lib/orders/tomcat` | Instance runtime/data space | Separate per instance |
| Host appBase | `/opt/orders/webapps` | Application deployment location under Host when needed | Not necessarily equal to `baseDir` |
| Context docBase | `/opt/orders/app-web` | Resource root of a web application | Never point to a folder containing secrets |
| Context work/temp | `/var/lib/orders/tomcat/work`, Context temp directory | Temp files, runtime-generated content, JSP work files if used | Separate from public resources and durable data |

**Do not infer a URL from a physical path.** Context path `/orders` defines the HTTP prefix, while `docBase` `/opt/orders/app-web` is the file source inside the webapp. There is no rule that these two strings must share the same name.

## 2. What Does Tomcat.setBaseDir Mean?

The API `org.apache.catalina.startup.Tomcat.setBaseDir(String)` selects the **base directory for embedded Tomcat**. Tomcat uses this value to determine default locations for other directories, such as `work`. According to the API documentation, this should be **one of the very first calls**, before initializing and deeply configuring path-dependent components.

~~~java
import org.apache.catalina.startup.Tomcat;

Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/var/lib/orders/tomcat");
tomcat.setPort(8080);
~~~

Do not interpret `setBaseDir` as a command to "specify the WAR location". The WAR/webapp directory path is provided separately when calling `addWebapp` or `addContext`.

If `setBaseDir` is not called, embedded Tomcat has fallback logic based on properties such as `catalina.base`, `catalina.home`, and version-dependent defaults. Consequently, running from an IDE, Maven test, systemd, or a container may generate `work`/`temp` in different places. **Declaring `baseDir` explicitly yields consistent behavior and simpler operations.**

### CATALINA_HOME, CATALINA_BASE, and Environment Variables

In traditional Tomcat:

- **`CATALINA_HOME`** usually points to the shared binary/library installation.
- **`CATALINA_BASE`** usually points to the configuration, webapps, and data of a single instance.

When using the embedded API, these concepts can be implemented via Java configuration and runtime paths rather than relying entirely on shell scripts. **Passing a value to `setBaseDir` does not install a Tomcat distribution, replace all environment variables, or build a WAR.**

An application/framework may choose paths via its own properties; verify whether it actually invokes the Tomcat API at the right time. Do not change system properties, environment variables, and framework configs simultaneously without knowing which source takes precedence.

## 3. Choosing Absolute Paths and Writability

Example layout for an application running under service account `orders`:

~~~text
/opt/orders/
  app-web/                 # webapp static/docBase, read-only
    index.html
    assets/
    WEB-INF/
      web.xml
      classes/
      lib/
  app.jar                  # code starting embedded Tomcat
/var/lib/orders/
  tomcat/                  # writable runtime base
    work/
    temp/
  uploads-private/         # private data, not mounted as public webroot
/etc/orders/
  app-config.yml           # protected by file permissions
~~~

This is an **illustrative layout**, not a directory tree that Tomcat guarantees to create intact by itself. The application or provisioning process must prepare the required paths.

Principles:

1. Choose stable absolute paths, independent of `user.dir` or an arbitrary working directory.
2. Separate **writable runtime directories** from **partially publicly readable `docBase`**.
3. Keep secrets, private uploads, database files, and persistent storage outside the webroot.
4. Grant the service account only least-privilege read/write permissions per directory.
5. Avoid uncontrolled shared directories across multiple Tomcat instances or tenants.
6. Inside containers, understand clearly whether a path lives in a read-only image layer, writable layer, `emptyDir`, or persistent volume.
7. Do not wipe `work`/`temp` while an instance is still running unless permitted by that exact application's runbook.

### Preparing Directories in Java

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path baseDir = Path.of("/var/lib/orders/tomcat").toAbsolutePath().normalize();
Path webRoot = Path.of("/opt/orders/app-web").toAbsolutePath().normalize();

Files.createDirectories(baseDir);
if (!Files.isDirectory(webRoot)) {
    throw new IllegalStateException("Web root does not exist: " + webRoot);
}
~~~

For `baseDir`, calling `Files.createDirectories` does not automatically guarantee safe file permissions. Provisioning must assign proper owner/group/ACLs and verify actual writable locations. For `webRoot`, checking existence before calling `addWebapp` prevents hard-to-diagnose failures. **Never accept a `webRoot` path supplied by an HTTP client**; paths must originate from trusted configuration.

### Why Not Use System.getProperty("user.dir") as a Constant?

`user.dir` can differ when:

- Running from an IDE vs. terminal.
- Running via a service manager/systemd.
- Packaged as an executable JAR and launched from another directory.
- Running in Docker/Kubernetes with a custom `WORKDIR`.
- Executing tests inside a temporary directory.

A relative path like `./webapp` may exist in the IDE yet fail to exist on the server. **Choose absolute paths or resolve relative to a trusted application home**, then normalize and verify existence/ownership/permissions.

## 4. Context Path, docBase, and Host appBase

Three properties describe different layers:

~~~text
Tomcat instance:
  baseDir = /var/lib/orders/tomcat

Host:
  appBase = /opt/orders/webapps

Web application Context:
  contextPath = /orders
  docBase     = /opt/orders/app-web

Request:
  GET http://localhost:8080/orders/assets/main.css
                                  |
                                  v
                          app-web/assets/main.css
~~~

**`contextPath`** is the application's URL path. The root context normally uses an empty string `""` in the API. **`docBase`** is where Tomcat finds a Context's content, usually a webapp directory or WAR; it is not a path appended directly to `contextPath`. **`Host appBase`** is the Host's default deployment directory, meaningful when auto-deployment or certain Host-based APIs are used.

When calling `addWebapp(String contextPath, String docBase)`, Tomcat 10.1 documentation requires `docBase` to be an **existing absolute path** for that application. In XML Context descriptors or other APIs, some relative paths follow resolution rules against Host `appBase`, but do not assume every API overload follows the same rule. In embedded code, prefer absolute normalized paths.

| Goal | API/concept | Do not confuse with |
|---|---|---|
| Set runtime instance base | `Tomcat.setBaseDir(...)` | Selecting the WAR |
| Set HTTP port | `Tomcat.setPort(...)` or specific Connector | Selecting the webroot |
| Register WAR/webapp with standard Servlet config | `Tomcat.addWebapp(...)` | Creating the base directory |
| Create minimal Context then register Servlets manually | `Tomcat.addContext(...)` | Full webapp configuration processing |
| Set Host auto-deploy directory | `Host.setAppBase(...)` | Context path |
| Configure extra resource sources | `Context.setResources(WebResourceRoot)` | JVM-wide classpath |
| Set Context-specific work area | `Context.setWorkDir(...)` | Folder holding durable business data |

**Note on auto-deployment:** if you both register a webapp programmatically in Java and leave Host scanning the same resource in `appBase`, duplicate or unexpected Context configurations can occur. Separate deployment management modes and configure Host according to a clear workflow.

## 5. addWebapp and addContext Are Not Equivalent

Embedded Tomcat offers two common methods:

**`Tomcat.addWebapp(...)`**

- Targets deploying a web application following standard Servlet/Jakarta EE layout.
- Processes the app's `web.xml`, web fragments, `ServletContainerInitializer`, and deployment components per API/version.
- Per Tomcat documentation, applies configuration equivalent to the default `web.xml` for the application unless altered by corresponding settings.
- Suitable for WARs or exploded webapps with static assets, Servlet annotations, filters, listeners, or JSPs when needed dependencies are added.

**`Tomcat.addContext(...)`**

- Creates a minimal Context for attaching Servlets/Mappings programmatically.
- Does not implicitly include full `web.xml`/default webapp configuration processing like `addWebapp`.
- Suitable for embedded demos, tests, or small services controlling every mapping explicitly.
- If static file serving is required, **verify whether `DefaultServlet` is registered/mapped**; do not assume it exists merely because `docBase` was provided.

This difference explains a frequent bug: copying code from an `addWebapp` example to `addContext`, keeping `/WEB-INF/...` and `/assets/...`, yet requests return 404 because no default servlet mapping exists.

### When to Use Which?

| Scenario | Reasonable starting point |
|---|---|
| Have WAR/exploded webapp and `web.xml` or Servlet annotations | `addWebapp` |
| Need WAR deployment closely matching traditional Tomcat | `addWebapp` |
| Only one Servlet, configured purely in code | `addContext` + `addServlet`/mapping |
| Need exact control over external resource overlays | Either works; requires explicit `WebResourceRoot` config |
| Uses JSP | `addWebapp` is usually convenient, but requires matching JSP engine/dependencies |
| Executable JAR with framework managing embedded Tomcat | Use framework APIs/configs; avoid creating a duplicate Tomcat instance |

## 6. Complete Example: Running a Static Web Application via addWebapp

Suppose a small application has files on disk:

~~~text
/opt/orders/app-web/
  index.html
  assets/
    main.css
  WEB-INF/
    web.xml
~~~

The Java program below boots embedded Tomcat 10.1, sets a dedicated base directory, and loads the web application at Context path `/orders`.

~~~java
package com.example.orders;

import java.nio.file.Files;
import java.nio.file.Path;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

public final class EmbeddedOrdersServer {
    public static void main(String[] args) throws Exception {
        Path base = Path.of("/var/lib/orders/tomcat")
                        .toAbsolutePath().normalize();
        Path docBase = Path.of("/opt/orders/app-web")
                           .toAbsolutePath().normalize();

        Files.createDirectories(base);
        if (!Files.isDirectory(docBase)) {
            throw new IllegalStateException("Missing webapp: " + docBase);
        }

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());  // Set early.
        tomcat.setPort(8080);
        Context context = tomcat.addWebapp("/orders", docBase.toString());

        // Force initialization of default Connector in embedded configurations
        // relying on the Tomcat helper API.
        tomcat.getConnector();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
                tomcat.destroy();
            } catch (Exception ex) {
                System.err.println("Unable to stop embedded Tomcat cleanly");
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Serving /orders on port 8080");
        tomcat.getServer().await();
    }
}
~~~

Here the `context` variable allows configuring additional resource roots, servlets/filters, or logging as needed. In this demo it is not yet used to customize settings; you can omit the variable and simply call `tomcat.addWebapp(...)` if no customization is needed. Calling `getConnector()` ensures the default Connector is created per helper API behavior; creating a custom Connector requires configuring and attaching it to the Service properly. Verify the lifecycle stop path if the application or framework already manages shutdown to avoid duplicate `stop`/`destroy` calls.

**This is a local operational example, not a production template with full TLS, auth, thread/connection limits, monitoring, and graceful drain.** Do not open public port 8080 on a production machine just because the demo is reachable. Bind only loopback/private interfaces and place a TLS proxy in front per approved architecture.

### Maven Configuration Hint

When writing your own embedded Java server on Tomcat 10.1, you can use the core dependency with exact matching versions across all Tomcat modules:

~~~xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>10.1.61</version>
</dependency>
~~~

The version above **illustrates a release in the 10.1 branch**, not necessarily the latest or recommended version to pin in production. Use an appropriate patched release and align versions if adding `tomcat-embed-jasper`, `tomcat-embed-websocket`, or other Tomcat components. The Java platform/Jakarta Servlet namespace must match the branch in use.

In an application that **actually embeds Tomcat and boots it itself**, Tomcat runtime dependencies must be present on the runtime classpath. Do not take the `provided` scope rule from WARs deployed to external Tomcat and apply it mechanically to a standalone executable JAR.

### Testing the Result

~~~bash
curl -i http://127.0.0.1:8080/orders/index.html
curl -i http://127.0.0.1:8080/orders/assets/main.css
curl -i http://127.0.0.1:8080/orders/no-such-file.css
~~~

The first two URLs are expected to return 200 when files exist and `DefaultServlet`/routing work; the last URL should return 404 under normal configuration. If requests never reach the process, check Connector/network; if they reach it and return 404, check Context path, default servlet mapping, `docBase`, and Host routing. Do not use HTTP 200 from a health endpoint to conclude all static resources are ready.

## 7. Another Example: addContext with Manually Registered Servlet

When you only want a small API/Servlet and **do not need `web.xml` or web fragments processing**, `addContext` is the simpler option. Example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

public final class EmbeddedHealthServer {
    public static void main(String[] args) throws Exception {
        Path base = Files.createTempDirectory("tomcat-health-base-");
        Path emptyDocBase = Files.createTempDirectory("tomcat-health-docbase-");

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toAbsolutePath().toString());
        tomcat.setPort(8080);

        Context context =
            tomcat.addContext("", emptyDocBase.toAbsolutePath().toString());
        Tomcat.addServlet(context, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().println("ok");
            }
        });
        context.addServletMappingDecoded("/health", "health");

        tomcat.getConnector();
        try {
            tomcat.start();
            tomcat.getServer().await();
        } finally {
            tomcat.stop();
            tomcat.destroy();
        }
    }
}
~~~

Result:

~~~text
GET http://localhost:8080/health  -> 200, body "ok"
~~~

This snippet mainly demonstrates **`addContext` + `addServlet` + mapping**. Two temporary directories are created via `createTempDirectory`, yet the example **does not delete them automatically** on stop; that is why you should not use this test snippet verbatim as a long-running service. In integration tests, use safe teardown and delete only the exact paths created by the test **after** Tomcat stops completely. Never recursively delete a shared base directory.

**Why might `/assets/logo.svg` return 404 in the same Context?** `addContext` does not include all `DefaultServlet`/default `web.xml` behavior by default. When static resources must be served from `emptyDocBase` or another webroot, explicitly register `DefaultServlet`/mapping or switch to `addWebapp`.

### Explicitly Declaring DefaultServlet if Choosing addContext

~~~java
import org.apache.catalina.Wrapper;
import org.apache.catalina.servlets.DefaultServlet;

Wrapper defaultServlet =
    Tomcat.addServlet(context, "default", new DefaultServlet());
defaultServlet.setLoadOnStartup(1);
context.addServletMappingDecoded("/", "default");
~~~

Perform this **before `tomcat.start()`** and only when the Context does not already have an equivalent default mapping. `DefaultServlet` serves static resources through the Context's `WebResourceRoot`; that does not mean every path on the filesystem becomes public. Verify resource paths, MIME types, directory listings, filtering, and security policies against real requests.

## 8. Web Application Structure and Special Locations

In an exploded webapp following the Servlet specification:

~~~text
/opt/orders/app-web/
  index.html
  public/
    app.css
    app.js
    logo.svg
  WEB-INF/
    web.xml
    classes/
      com/example/orders/OrderServlet.class
      application.properties
    lib/
      helper-library.jar
  META-INF/
    context.xml
~~~

| Path in webapp | Role | Served directly over URL? |
|---|---|---|
| `/index.html`, `/public/app.css` | Public content if `DefaultServlet` and security mappings allow | Possibly |
| `/WEB-INF/web.xml` | Deployment descriptor configuration | **Not** a public file |
| `/WEB-INF/classes/...` | Compiled application classes and classpath resources | **Not** a public URL |
| `/WEB-INF/lib/*.jar` | Webapp libraries and resource JARs | **Not** a direct JAR download URL |
| `/META-INF/context.xml` | Context configuration if processed | **Not** a public file |

In a standard web application, the container protects `WEB-INF` and `META-INF` from direct serving per resource serving rules, yet **that does not mean everything outside those two areas is safe to publish**. Backup files, `.env`, source maps, or configs containing secrets inside `public/` remain at risk of exposure.

### Resources Inside Library JARs

The Servlet specification supports static resources packaged under **`META-INF/resources/`** of a JAR placed inside the webapp's `WEB-INF/lib`. For example:

~~~text
WEB-INF/lib/widget-ui.jar
  META-INF/resources/widgets/app.css
~~~

In a Context with proper resource processing, the resource can appear as **`/widgets/app.css`**. This differs from an arbitrary JAR sitting on the executable launcher's classpath: Tomcat must be able to recognize the JAR as part of webapp resources or have it mapped by the framework.

When resources share the same path between an exploded webroot and a resource JAR, resource set lookup priority determines which content is selected. Do not expect caches or classloaders to resolve naming conflicts automatically.

## 9. WebResourceRoot: Resource Model of a Context

Tomcat uses **`org.apache.catalina.WebResourceRoot`** to represent a web application's resource set. A common implementation is **`org.apache.catalina.webresources.StandardRoot`**. It combines multiple `WebResourceSet`s in priority order:

1. **Pre resources:** resources attached to take priority before main.
2. **Main resources:** the webapp's `docBase` (WAR or exploded directory).
3. **Resource JARs:** resource JARs per Servlet specification.
4. **Post resources:** additional resources searched after the above sources.

~~~mermaid
flowchart TD
    Q["Resource lookup: /assets/app.css"] --> PRE{"Does Pre resources have file?"}
    PRE -->|Yes| RP["Return resource from Pre"]
    PRE -->|No| MAIN{"Does Main docBase have file?"}
    MAIN -->|Yes| RM["Return resource from Main"]
    MAIN -->|No| JAR{"Does Resource JAR have file?"}
    JAR -->|Yes| RJ["Return resource from JAR"]
    JAR -->|No| POST{"Does Post resources have file?"}
    POST -->|Yes| RPOST["Return resource from Post"]
    POST -->|No| NOTFOUND["404 / no resource"]
~~~

This diagram simplifies **resource lookup**; it does not replace classloading, Servlet mapping, or access control rules. A Servlet mapped to `/assets/*` can handle the URL with its own logic, so you cannot deduce which route serves a file solely from `WebResourceSet` order.

### Why Must Overlays Be Controlled?

A `PreResource` can **shadow** a resource at the same path inside the WAR. This is handy for test overrides or externally configured static assets, yet can cause two nodes to serve different content despite running the same WAR. A `PostResource` is usually safer when merely supplementing missing files, as it does not override main resources first.

Never mount a directory containing secrets, private uploads, or operational configurations onto a public URL path. **Being able to mount a filesystem path does not mean it should be published over HTTP.**

## 10. Example: Mounting an External Public Assets Directory Outside the WAR

Suppose frontend build output is stored at:

~~~text
/srv/orders/public-assets/
  app.73cd.js
  styles.42ab.css
~~~

While the base webapp lives at `/opt/orders/app-web`. We want to reach:

~~~text
http://localhost:8080/orders/assets/app.73cd.js
~~~

You can create a **`DirResourceSet`** mounting only `public-assets` onto **`/assets/`** of the Context:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import org.apache.catalina.Context;
import org.apache.catalina.webresources.DirResourceSet;
import org.apache.catalina.webresources.StandardRoot;

Path assets = Path.of("/srv/orders/public-assets")
                  .toAbsolutePath().normalize();
if (!Files.isDirectory(assets)) {
    throw new IllegalStateException("Missing public assets: " + assets);
}

// context obtained from tomcat.addWebapp("/orders", docBase)
// before Tomcat starts.
StandardRoot resources = new StandardRoot(context);
resources.addPreResources(
    new DirResourceSet(resources, "/assets", assets.toString(), "/")
);
context.setResources(resources);
~~~

This uses Tomcat's `DirResourceSet(WebResourceRoot root, String webAppMount, String base, String internalPath)` constructor. **`webAppMount` is a relative path inside the web application**, starting with `/`; it does not include `contextPath` `/orders`. Once mounted at `/orders`, URLs become `/orders/assets/...`.

Because **`PreResource`** is used, files in the external directory can take priority over files at the same path in Main resources. If you want fallback resources instead of overrides, evaluate `addPostResources` or `ResourceSetType.POST` accordingly.

Conditions for files to be visible over HTTP:

1. The Context has its `WebResourceRoot` configured **before start**.
2. The filesystem directory exists and the process has read permissions.
3. Context path `/orders` and `DefaultServlet` (or another mapping) serve the URL.
4. Proxy/security layers do not block the URL.
5. No higher-priority conflicting resource shadows the content.

A path inside a web resource root **is not automatically protected by authentication**; clearly distinguish public files from files requiring authorization.

### Using StandardRoot.createWebResourceSet

If you prefer the `WebResourceRoot`-level API, you can create a resource set by type:

~~~java
import org.apache.catalina.WebResourceRoot;
import org.apache.catalina.webresources.StandardRoot;

StandardRoot root = new StandardRoot(context);
root.createWebResourceSet(
    WebResourceRoot.ResourceSetType.PRE,
    "/assets",
    assets.toUri().toURL(),
    "/"
);
context.setResources(root);
~~~

Here the URL must point to a valid supported directory/file/JAR and `internalPath` must follow API syntax starting with `/`. Depending on version, security, and deployment target, the `DirResourceSet` constructor can be clearer. **Do not use both examples simultaneously to mount the same directory twice**.

### Never Use Overlays for Secrets

Paths such as `/etc/orders`, `/var/lib/orders/uploads-private`, `/home/service/.ssh`, or keystore folders must never be mounted as public web resources. If a private file needs to be served, implement a Servlet/controller with **per-request authorization**, path-traversal prevention, and never allow callers to specify filesystem paths directly.

## 11. Classpath Resources Differ from ServletContext Resources

A frequent issue: code works in the IDE yet fails to find templates or configuration files when packaged as a JAR/WAR. The root cause is that **webapp resources and classpath resources use different lookup mechanisms**.

| Data source | Reference API | Example path | Scope |
|---|---|---|---|
| Web application resource | `ServletContext.getResourceAsStream` | `/assets/app.css` | Resources per `WebResourceRoot` and context |
| Web application resource URL | `ServletContext.getResource` | `/WEB-INF/config.yml` | Webapp resource; may not be a physical file |
| Webapp classpath resource | `ClassLoader.getResourceAsStream` | `config/application.yml` | `WEB-INF/classes` or JARs on webapp classloader |
| Java class resource | `SomeClass.getResourceAsStream` | `/config/application.yml` | Java resource lookup by class/package |
| External config file | `Files.newInputStream` | `/etc/orders/app-config.yml` | OS filesystem, no public webroot needed |

Example reading a static web resource:

~~~java
import jakarta.servlet.ServletContext;
import java.io.IOException;
import java.io.InputStream;

public byte[] readWebResource(ServletContext context) throws IOException {
    try (InputStream in = context.getResourceAsStream("/assets/app.css")) {
        if (in == null) {
            throw new IOException("Web resource not found");
        }
        return in.readAllBytes(); // Demo: only use with bounded small files.
    }
}
~~~

`ServletContext` resource paths usually **start with `/`** relative to the web application root—do not write `/orders/assets/...` because `/orders` is the external HTTP `contextPath`.

Example reading a classpath resource from the webapp classloader:

~~~java
import java.io.IOException;
import java.io.InputStream;

public byte[] readClasspathConfig() throws IOException {
    ClassLoader loader = getClass().getClassLoader();
    try (InputStream in = loader.getResourceAsStream("config/example.yml")) {
        if (in == null) {
            throw new IOException("Classpath resource not found");
        }
        return in.readAllBytes(); // Demo: only use with bounded files.
    }
}
~~~

When Maven packages a build, `src/main/resources` is normally placed into classpath output or inside the JAR, though the final layout depends on packaging plugins/frameworks. **Resources inside an executable JAR are not automatically a `File` on disk**, and you cannot take a `jar:...` URI and call `Path.of(...)` as you would for `file:`.

### Do Not Rely on getRealPath Always Returning a Value

`ServletContext.getRealPath(...)` can return `null` when running directly from a WAR or when a resource does not exist as a physical file on disk. If code strictly requires a real filesystem path, extract/copy it to a lifecycle-controlled location, or refactor the API to work with `InputStream`/`URL` instead of `File`.

Any file-reading API should enforce **size limits** and close streams via try-with-resources; never call `readAllBytes` on untrusted input or large files. For config files containing secrets, prefer external config paths with ACLs and secret management over public resources.

## 12. Resource Sources in Executable JARs and Nested JARs

Two very different packaging layouts:

**Exploded webapp / WAR on filesystem:**

~~~text
/opt/orders/app-web/WEB-INF/classes/...
/opt/orders/app-web/WEB-INF/lib/...
/opt/orders/app-web/assets/...
~~~

**Application/framework-style executable JAR:**

~~~text
orders-service.jar
  ... launcher/app classes and resources ...
  ... dependency JARs inside archive per plugin layout ...
~~~

In the second case, Spring Boot or another launcher layout may use nested JARs and custom URL protocols/classloaders. **Do not pass the path to an executable JAR as though it were guaranteed to be a WAR with `WEB-INF`** and expect `addWebapp` to understand all launcher resources automatically.

There are clear options:

1. **Use the framework's embedded Tomcat integration**, which knows its packaging/classpath rules.
2. **Package a standard WAR/exploded webapp** and call `addWebapp` with a valid path.
3. **Extract a verified set of static public assets** to a managed/temp directory, then mount via `WebResourceSet`.
4. **Build a resource handler** reading classpath `InputStream`s to serve HTTP responses if compatible with framework and security rules.

Pick an option with repeatable builds, proper permissions, pre-/post-packaging tests, and cleanup. Avoid writing code assuming classes live at `/target/classes` in production.

### Do Not Copy Files to Temp on Every Request

If a resource resides inside a JAR, extracting/copying to disk should occur **once in a controlled lifecycle step** or via an efficient stream handler. Copying on every HTTP request increases I/O, file descriptor churn, temp usage, concurrency risks, and makes cleanup harder. For large files, consider an immutable external asset store/CDN.

## 13. BaseDir, workDir, and Temporary Directory

Tomcat may need a writable work directory for components like JSP compilation or implementation runtime data; the Servlet API also defines a **per-web-application temporary directory**. These should never be mixed with storage for long-lived business documents.

Illustrative layout:

~~~text
/var/lib/orders/tomcat/          # instance base
  work/                          # container-managed work files
  temp/                          # runtime/configured temp area
/var/lib/orders/uploads-private/ # separately managed upload data
~~~

The `work`/`temp` subdirectory names are illustrative; not every embedded Tomcat branch creates this exact structure unconditionally.

### Retrieving the Temporary Directory via Servlet API

~~~java
import jakarta.servlet.ServletContext;
import java.io.File;
import java.nio.file.Path;

File temp = (File) servletContext.getAttribute(ServletContext.TEMPDIR);
if (temp == null) {
    throw new IllegalStateException("ServletContext tempdir unavailable");
}
Path tempPath = temp.toPath();
~~~

`ServletContext.TEMPDIR` represents the standard attribute for the web application's temporary directory, yet **does not mean the app can rely on files surviving across restarts or redeploys**. Nor does it replace a dedicated upload directory with quotas, backups, and access controls.

### Context workDir

A Tomcat `Context` has a `workDir` attribute to specify where the web application's work files live when needed:

~~~java
context.setWorkDir("/var/lib/orders/tomcat/work/orders");
~~~

Adjust before `start()` and verify directory rules, permissions, and version defaults. **Do not share the same writable work directory across two unrelated Contexts/instances**, especially when running different WAR versions.

### Which Data Needs Durable Storage?

| Data | Appropriate location | Avoid |
|---|---|---|
| Compiled JSP/work artifacts | Tomcat-managed work/temp | Treating as long-term backup data |
| Multipart temp | Temp directory with quotas and cleanup | Uncontrolled permanent storage |
| Valid user uploads | Object storage/PV outside webroot with auth | Placing inside public `docBase` |
| Secrets/keystores | Secret store or dedicated ACL-protected directory | Placing in web assets/public JAR |
| Environment config files | Managed config path/secret provider | Editing inside an immutable WAR |
| Static hashed assets | Read-only WAR/image/CDN | Overwriting contents at immutable cached URLs |
| Logs | Console/central collector or managed log directory | Unbounded writes into exploded WAR |

## 14. Ownership Permissions and Symlink Handling

Resource roots can access the filesystem, so evaluate **symlinks, filesystem mounts, untrusted paths, and service account permissions**.

Dangerous scenario example:

~~~text
/srv/orders/public-assets/config
    -> symlink to /etc/orders/
~~~

If uncontrolled symlink following is enabled, static serving can inadvertently publish configuration files or private data. Tomcat provides protection/`allowLinking` options on `WebResources` depending on version; never enable `allowLinking=true` simply to "fix a 404" without assessing consequences.

### Security Principles

- Pick fixed root directories with trusted owners, never world-writable.
- Mount only directories **designed to be public**; never mount `/`, `/etc`, or the service account's home directory.
- Audit symlinks and mounts during provisioning, not just string normalization.
- Never concatenate a path from an HTTP request directly into `Files.newInputStream` without authorization and traversal protection.
- Enforce OS file permissions so the service only reads static assets and writes only to required temp/work areas.
- When allowing external resource writes (if used), understand resource set order and override capabilities.
- Protect `WEB-INF`/`META-INF` and avoid mounting pre-resources across the entire Context without review.
- Disable directory listings unless needed; do not expose stack traces or local paths in error responses.

### Do Not Treat Path.normalize as a Complete Security Boundary

`Path.normalize` resolves `.` and `..` syntactically; it **does not verify** that a symlink along the path points outside the root. If an application opens files from user-supplied paths, apply path validation rules, canonical/real path resolution, OS-appropriate symlink/race protections, and account access checks.

Public asset directories should be deployed via a trusted pipeline instead of letting end users upload files and having Tomcat serve them directly from the same path without content validation.

## 15. Static Assets Do Not Equal Classloader Libraries

**Adding a folder to `WebResourceRoot` does not automatically add its Java JARs to the classpath.** Conversely, adding a dependency to the Java classpath does not automatically expose all resources inside it at `/assets/...` via `DefaultServlet`.

Several cases:

| Situation | Expected outcome |
|---|---|
| `DirResourceSet` mounts `/assets` from public directory | `DefaultServlet` can see `/assets/*.css` |
| JAR sits in `WEB-INF/lib` inside a valid WAR | Webapp classloader can load classes per config |
| JAR has `META-INF/resources` and is processed per Servlet spec | `WebResourceRoot` can expose matching public resources |
| JAR sits only on a separate launcher classpath | Does not automatically become a webapp resource JAR in all embedded deployments |
| External folder mounted as `PostResource` | Files appear in resource lookup if not shadowed by higher-priority sources |

If you see `ClassNotFoundException` while CSS works, that usually points to **classloader/dependency packaging** rather than static resource mapping. If Java classes work yet CSS returns 404, check the web resource root and `DefaultServlet`/routing. Avoid changing the entire Java classpath to fix a broken static URL.

## 16. Configuring at the Right Moment in Tomcat's Lifecycle

Embedded Tomcat is orchestrated by the Java program, so **configuration order** is part of correctness:

~~~mermaid
sequenceDiagram
    participant M as Application main()
    participant F as Filesystem
    participant T as Tomcat
    M->>F: Verify and create needed base/work dirs
    M->>F: Verify docBase and external public assets
    M->>T: new Tomcat()
    M->>T: setBaseDir(), setPort(), configure Host
    M->>T: addWebapp() or addContext()
    M->>T: setResources(), Servlet mappings, listeners
    M->>T: getConnector() / configure Connector
    M->>T: start()
    T->>F: Read WAR/resources, create work files
    M->>T: await() or use framework lifecycle
    M->>T: stop() and destroy() on shutdown
    T->>F: Release runtime resources
~~~

Some settings must be applied **before init/start**; mutating Context resources or `docBase` after already serving traffic does not equal a redeploy and can cause inconsistent state. If hot-reloading static assets is desired, understand caching, resource watching, and deployment strategies for your Tomcat branch.

### Minimal Lifecycle

| Phase | Requirements |
|---|---|
| Provision | Writable `baseDir`, read-only `docBase`/external assets and ACLs |
| Configure | Attach Host/Context, resources, Servlet/default mappings, Connector |
| Initialize/start | Container loads classes, `web.xml`, listeners/SCIs depending on `addWebapp` |
| Ready | Health endpoint **and static resource smoke test** pass |
| Running | Metrics, logging, size/connection limits, cache policy |
| Draining | Stop accepting new traffic, complete/cancel in-flight requests |
| Stop/destroy | Close Servlets/resources, thread pools, sockets, handles |
| Cleanup | Clean instance-managed temp files, **never delete user data** |

Do not merely register a shutdown hook and consider graceful shutdown complete. Orchestrators have termination grace periods, proxies must drain, WebSocket sessions need reconnect policies, and application workers must shut down in order.

### Does the Instance Directory Need to Persist After Stop?

There is no universal rule to "delete `baseDir` after every shutdown". In integration tests, `baseDir` is typically a per-test temporary directory and can be deleted after `stop`/`destroy` once all handles close. In production, the instance base may hold configs or work data retained by policy, and regenerable runtime data must be distinguished from data requiring retention/auditing.

## 17. Host appBase and Auto-Deployment Mode

A Tomcat **Host** owns one or more Contexts. It has an `appBase` used for Host-driven application deployment. Embedded code can register Contexts in Java, so auto-deploying/scanning WARs in `appBase` is not strictly necessary.

Example configuring a custom `appBase`, if required by the system:

~~~java
import org.apache.catalina.Host;

Host host = tomcat.getHost();
host.setAppBase("/opt/orders/webapps");
host.setAutoDeploy(false);
host.setDeployOnStartup(false);
~~~

These methods belong to Host configuration and must run before `start()`. Do not blindly copy these lines into a framework-managed deployment app, as the app may require its own initialization/Context detection. **The goal is preventing two mechanisms from deploying the same resource.**

### Why Can the Same WAR Be Deployed Twice?

One scenario:

1. Code calls `tomcat.addWebapp("/orders", "/opt/orders/webapps/orders.war")`.
2. Host has auto-discovery/deploy from `appBase` enabled.
3. The WAR is picked up by both programmatic registration and default scanning.

Depending on lifecycle/version, Context name/path conflicts, duplicated Contexts, or abnormal deployment logs can appear. Pick one single mechanism as the source of truth for deployment, and verify the actual Context list after startup.

### addWebapp with a URL

Some `Tomcat.addWebapp` overloads accept a WAR URL and **copy the WAR into `appBase`** before deploying. According to Tomcat 10.1 API docs, this copy **is not automatically deleted** when Tomcat stops. For services restarting repeatedly, monitor assets and retention; otherwise `appBase` can accumulate stale WAR copies.

Do not treat copied WARs in `appBase` as storage for user uploads or databases. Separate **deployment artifacts** from **runtime state**.

## 18. Frameworks Managing Embedded Tomcat: The Spring Boot Case

In a Spring Boot application using embedded Tomcat, the framework typically creates and configures the container itself; developers **do not manually call `new Tomcat()`** inside `Application main`. Use framework-supported properties and customizers to set the base directory or context path.

Example properties available in corresponding Spring Boot branches:

~~~properties
# Location embedded Tomcat uses for base/work per framework config.
server.tomcat.basedir=/var/lib/orders/tomcat

# URL prefix of the web application, NOT a file path.
server.servlet.context-path=/orders
~~~

Values and configurability must be **checked against your exact Spring Boot version**. Actual static asset locations may be mapped by the framework from classpath locations like `/static` or `/public`; **do not assume those represent a Tomcat `WebResourceRoot` `docBase` in standard `addWebapp` style**.

### Common Spring Boot Confusions

| Desired action | What to distinguish |
|---|---|
| Set embedded Tomcat base directory | `server.tomcat.basedir` if supported by framework version |
| Change HTTP prefix for all servlets | `server.servlet.context-path` |
| Change static resource directory | Framework `static-locations`/resource handler config |
| Use WAR with embedded or external container | Framework packaging and startup mode |
| Configure temp directory for uploads | Multipart/temp config and storage policy |
| Mount external non-WAR resources into Tomcat | Framework customizer/`WebResourceRoot` when truly needed; check lifecycle |

Do not mutate `StandardRoot` directly after Spring Boot has started and is serving traffic. If low-level customization is needed, use framework hook/callback APIs **before start**, per exact version documentation.

### Warning About Executable JARs

An executable JAR has a nested dependency layout rather than a WAR on disk; using `File` pointing to `/target/classes/static` may work in an IDE yet fail once packaged into a JAR. Prefer framework resource handlers or classpath streams. **Never unpack the entire executable JAR into a public folder** to "fix 404 errors", as that can expose classes, dependencies, or internal resources.

## 19. Configuring JNDI and Environment Data

In embedded Tomcat, several features common in standalone containers are disabled by default. For instance, the `Tomcat` helper has **`enableNaming()`** for JNDI; per API docs, JNDI naming is disabled by default on the helper until enabled. If a WAR relies on `java:comp/env` and moves from external Tomcat to embedded, verify naming resource configuration and lifecycle.

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/var/lib/orders/tomcat");
tomcat.enableNaming();
// Configure Context/JNDI resources per specific requirements.
~~~

This snippet only illustrates **enabling JNDI naming**, not provisioning an actual datasource. A JNDI Resource also needs proper Resource, factory, driver, credentials, and pooling setup; never hardcode passwords in Java source or public WAR files.

Also note:

- **External config paths** like `/etc/orders/app-config.yml` are app data, not public `WebResourceRoot`.
- **Temporary upload paths** have their own lifecycle and quotas.
- **JNDI resources** belong to Context naming/config and classloaders, not static files copied into `docBase`.
- **Logging configs and secrets** must never be placed in public asset folders for "deployment convenience".

Do not merge all these concerns under one generic path variable named `APP_HOME` when each resource type has distinct security boundaries and lifecycles.

## 20. WebResource Cache and Changing Resources

Tomcat's `WebResourceRoot` can cache data/metadata entries to avoid frequent filesystem or archive lookups. This **does not mean browser/CDN caching**, nor does it mean external file edits immediately appear to every worker.

`StandardRoot`/`WebResourceRoot` properties may include `cachingAllowed`, `cacheMaxSize`, `cacheObjectMaxSize`, and `cacheTtl` depending on version.

~~~java
import org.apache.catalina.webresources.StandardRoot;

StandardRoot root = new StandardRoot(context);
root.setCachingAllowed(true);
root.setCacheMaxSize(10 * 1024);
root.setCacheTtl(5000);
context.setResources(root);
~~~

Values are illustrative; check **units and defaults** for your Tomcat version (`cacheMaxSize` is typically configured in KiB and `cacheTtl` in milliseconds in corresponding API docs). Do not treat `cacheMaxSize=10240` as bytes if the API specifies KiB.

### When Updating a Static File

Suppose `public-assets/app.js` is replaced:

- Browsers/CDNs may keep serving the old copy due to `Cache-Control`/`max-age`, even after Tomcat sees the new file.
- `WebResourceRoot` has its own TTL/invalidation.
- If using hashed filenames, the release process must generate new URLs and update referencing HTML.
- With multiple instances serving traffic, each node has its own filesystem/resource cache if deployments are unsynchronized.

Do not push content changes at the exact same URL expecting all caches (browser, CDN, `WebResourceRoot`) to synchronize instantly. For immutable assets, use content-hashed versions and keep older assets available long enough for active clients.

### Performance Is No Excuse to Enable allowLinking

If static resource lookups are slow, optimize caching, package assets cleanly, or serve assets from a CDN before considering filesystem linking. Enabling symlink following or mounting broad filesystem paths to shorten paths generally increases disclosure risks rather than fixing a proven bottleneck.

## 21. Testing Resource Deployment from IDE to Production

A good test proves the application still locates resources **when the working directory changes**, not only when launched from an IDE.

### Path and HTTP Checks

| Test case | How to execute | Expected outcome |
|---|---|---|
| Deterministic base directory | Run from two different working directories | Runtime uses the exact configured `baseDir` |
| Missing `docBase` | Pass a nonexistent directory path before start | Fails fast with a clear message |
| Context path | `GET /orders/index.html` then `GET /index.html` | Only the route with proper `contextPath` serves |
| Servlet mapping | `GET` mapped endpoint | Calls the right Servlet, unshadowed by default servlet |
| Static assets | `GET /orders/assets/app.js` | Serves expected asset from declared resource root |
| Resource overlap | Same filename in Pre and Main | Understand and verify priority order |
| Classpath resource | Read file from `WEB-INF/classes` or JAR resource | Works after packaging without source folder |
| Resource JAR | Package `META-INF/resources` in `WEB-INF/lib` | Public resources served per Servlet spec rules |
| Webroot protection | `GET /orders/WEB-INF/web.xml` | Internal file is never returned |
| External secret | Try URL targeting `/etc/orders/app-config.yml` | Inaccessible over public HTTP |
| Read-only filesystem | Run with read-only `docBase` and writable `baseDir` | Starts and serves files cleanly |
| Stop/restart | Stop then restart with same config | No stale locks/FDs/Contexts retained |

### Curl Smoke Test Example

~~~bash
BASE_URL="http://127.0.0.1:8080/orders"

curl --fail-with-body -i "$BASE_URL/index.html"
curl --fail-with-body -i "$BASE_URL/assets/app.73cd.js"

# WEB-INF protection rules must continue to hold.
curl -i "$BASE_URL/WEB-INF/web.xml"

# Nonexistent path must not return an arbitrary resource.
curl -i "$BASE_URL/assets/unknown-file-000.js"
~~~

Commands assume test files exist in the test environment; not every application must have `index.html`. For older `curl` versions lacking `--fail-with-body`, use `--fail`/`--show-error` and inspect HTTP status. **Do not treat a 403 on `WEB-INF` as a bug**; the goal is ensuring internal files are never exposed (commonly 404 or appropriate denial).

### Automated Integration Tests

Create **separate `baseDir` and `docBase` per test**, choose random ports or test-framework-managed ports, call `stop`/`destroy` Tomcat in `finally`/teardown, and verify sockets/file descriptors are actually released. Parallel tests sharing a port or `baseDir` will fail intermittently due to port/lock conflicts or overwriting work directories.

Resource structure tests should run in at least two forms:

1. Exploded webapp in the test environment.
2. Packaged artifact as actually run in production, including WAR or executable JAR/framework launcher.

Testing only against `target/classes` inside an IDE **does not prove** nested JAR layouts and production deployment manifests work.

## 22. Tomcat Logging and Observing Resources in Use

When a static resource returns 404, gather evidence from three sources:

- **Startup/lifecycle logs:** did the Context initialize cleanly, does `docBase` exist, were there JAR/`web.xml`/SCI scanning errors?
- **Access logs and proxy:** what URL/path/Host actually reached Tomcat, was the status 404/403/500 or an upstream error?
- **Application/config logs:** what path was resolved (with secrets redacted), and which artifact/version is running?

With embedded Tomcat, stdout/stderr may go to the systemd journal or Docker/Kubernetes logs rather than `catalina.out`. Do not infer from the absence of `CATALINA_BASE/logs/catalina.out` that Tomcat isn't logging. JULI or application logging frameworks may route logs separately depending on the launcher.

### Useful Indicators

| Metric or evidence | Purpose |
|---|---|
| Context name/path and startup state | Confirm webapp initialized |
| HTTP access status and request URI | Distinguish wrong route from missing file |
| Asset build ID and checksum | Confirm multiple nodes serve identical content |
| File descriptor count and work dir usage | Detect cleanup/cache/temp leaks |
| JVM heap/RSS and WebResource cache size | Observe memory footprint of resource cache |
| Container restart/OOM events | Spot writable runtime path or memory limit issues |
| 404 rate by asset/version | Detect out-of-order asset/HTML releases |
| `Cache-Control`, `ETag`, `Content-Type` | Verify assets are served and cached properly |

Logging absolute paths can expose server directory layouts or customer names. Log only fields needed for diagnostics, mask secrets, and enforce access control on logging systems.

## 23. Diagnostic Table: App Runs Yet Resources Fail

| Symptom | Likely cause | Check first |
|---|---|---|
| Startup throws `NoSuchFileException` for `docBase` | Relative path used or directory missing | Absolute path, working directory, and provisioning |
| Cannot create `work`/`temp` directory | `baseDir` lacks write permissions or filesystem read-only | ACL, owner, mounts, disk/inodes |
| `/health` returns 200 but `/assets/app.css` returns 404 | `addContext` lacks `DefaultServlet` mapping, assets unmounted | Servlet mapping, `WebResourceRoot`, `docBase` |
| `/orders/index.html` 404s while `/index.html` works | Context path configured differently than expected | `Context.getPath()`, proxy rewrite, Host |
| Works in IDE, executable JAR returns 404 | Assumes resources exist as disk file paths | JAR layout, classloader, and resource handler |
| Static resource serves stale copy | Browser/CDN/WebResource cache or old resource overlay | Cache headers, `ETag`, per-node checksums |
| CSS works yet Servlet fails to load | Wrong `WEB-INF/classes/lib`, `addContext` lacks processing | Packaging, servlet registration, classloader |
| JAR library has classes yet `META-INF/resources` missing | JAR not treated as webapp resource JAR | JAR placement, resource processing, `DefaultServlet` |
| Two nodes serve different CSS | External assets on local disk or skewed deployment | Asset SHA-256, version manifest, mounts |
| 403/404 behind proxy while backend works | Path rewrite, Host/security policy at proxy | Proxy access log, upstream path/headers |
| Private files downloadable | Wrong folder mounted, symlink/`allowLinking`, overly broad static map | `ResourceSet` mounts, ACLs, negative URL tests |
| Embedded app cannot find datasource | JNDI/naming disabled or Resource misconfigured | `enableNaming()`, Context resource, driver |
| FD/RSS grows after redeploy | Classloader leak, unclosed appender/threads/resources | Lifecycle cleanup, thread dump, FD count |
| Port listening yet app not ready | Connector initialized before Context ready | Health checks, startup state, app logs |

Do not change `baseDir`, `docBase`, Host `appBase`, Java classpath, and proxy rewrites all at once. Fix one layer at a time based on evidence; if a URL is wrong, raising heap or replacing the entire Tomcat distribution will not help.

## 24. Scenario A: Works in IDE, 404 After Building Executable JAR

**Context:** A developer stores the webroot at `src/main/webapp`, then runs:

~~~java
tomcat.addWebapp("/orders", "src/main/webapp");
~~~

In the IDE, the working directory is the project root, so the code appears to work. When running the JAR from `/opt/orders` or container `WORKDIR=/app`, that relative path is no longer valid. Tomcat may fail startup or miss static resources.

### Analysis

1. `docBase` is resolved relative to the process working directory, not automatically relative to source location.
2. The `src/main/webapp` source tree may not exist inside an executable JAR package.
3. `addWebapp` expects a valid web application layout and real path; it does not read source folders directly out of an executable JAR.

### Remediation

- In WAR/exploded deployments, supply an existing absolute `docBase`.
- In framework-managed executable JARs, use framework-supported classpath static locations/resource handlers.
- If `Tomcat.addWebapp` is genuinely required, prepare a proper WAR/exploded webapp and know where it is provisioned.
- Write integration tests running from an arbitrary working directory against the final artifact, not only the IDE.
- Log resolved paths and artifact versions without exposing secrets.

**Do not "fix" by calling `System.setProperty("user.dir", ...)`** hoping every library resolves relative paths reliably. Define application home explicitly and resolve each path cleanly.

## 25. Scenario B: Mounting a Configuration Directory as Public Assets

**Context:** To change templates without rebuilding the WAR, operations mounts a shared configuration directory via `DirResourceSet` at path `"/"`. It contains public images, but also `.properties` with JDBC credentials and backup files.

### Risk

`WebResourceRoot` searches resources across resource sets. If the static servlet or another mapping serves files at URLs without protection, non-public content can be downloaded. Moreover, `PreResource` can shadow files in Main resources.

### Resolution

1. Block public access to unintended paths and assess the scope of exposed files.
2. If credentials may have leaked, rotate secrets and respond per organizational incident policy.
3. Separate a directory containing **only public assets** and mount it at a narrow prefix like `/assets`, never `/`.
4. Keep configs/secrets in an external config/secret store with dedicated ACLs.
5. Never let untrusted processes/users write into public directories.
6. Add negative tests for config files, backups, `WEB-INF`/`META-INF`, and symlink traversal.

**Lesson:** `WebResourceRoot` is a resource mapping mechanism, **not a data-protection boundary replacing authorization**.

## 26. Scenario C: Multiple Embedded Tomcat Instances Writing to a Shared Work Directory

**Context:** Two Java processes run the same binary and both use:

~~~text
baseDir = /var/lib/tomcat/shared
contextPath = /orders
~~~

They may collide on the exact same `work`/`temp` locations for the same Host/Context name. In some situations, JSP work files, temp resources, or cleanup from one process disrupts the other; it also becomes harder to separate logs and per-instance state.

### Remediation

- Assign a dedicated base directory per instance or pod/replica.
- Separate `work`/`temp` from persistent user data and read-only configs.
- Never share a writable directory just because instances run the same WAR.
- When data sharing is needed, use external storage/services built for concurrent access.
- Attach instance identity to logging/monitoring and check file permissions.
- Test rollouts, pod restarts, and disk cleanup to ensure one replica never deletes another's data.

A shared volume can fit **read-only immutable assets** if consistency is guaranteed, though that is no reason to share a Tomcat work directory.

## 27. Scenario D: Read-Only Container Filesystem Causes Embedded Tomcat Startup Failure

**Context:** A container image runs fine on a developer laptop, yet enabling `readOnlyRootFilesystem` in Kubernetes prevents Tomcat from starting or causes permission denied during JSP compilation.

**Analysis:** The app placed `baseDir` inside an unwritable image layer, or failed to provision `temp`/`work` paths under a writable mount. In some setups, default paths are derived from `catalina.base`, `catalina.home`, or `java.io.tmpdir` and do not point to a writable volume.

### Remediation

1. Identify the exact paths Tomcat uses for `work`/`temp` and `ServletContext.TEMPDIR`.
2. Provision a writable `emptyDir` or appropriate volume at **only the required instance base/temp paths** rather than making the whole image writable.
3. Keep WARs/static assets read-only wherever possible.
4. Set `runAsUser`/`fsGroup` or mount permissions compatible with the service account.
5. Set quotas/monitoring on writable volumes and clean temp files per lifecycle.
6. With multiple replicas, give each replica independent `temp`/`work` areas so write paths do not contend.
7. Re-test startup, static GETs, Servlets/JSPs (if used), multipart uploads, and graceful shutdown.

Do not mount the entire host filesystem into the container or run as root just to bypass permission errors. **Separating read-only resources from writable runtime state** preserves the security boundary.

## 28. Scenario E: Static Assets Updated Yet Users Still See Old Versions

**Context:** Developers replace `/srv/orders/public-assets/app.js`. On node A, `curl` against backend sees the new content, yet some clients and node B still serve the old content.

Multiple layers may be involved:

~~~text
build artifact / external directory
   -> per-Context Tomcat WebResourceRoot cache
   -> reverse proxy/CDN HTTP cache
   -> browser cache or Service Worker
~~~

### Procedure

1. Check checksums and file timestamps of the **deployed asset** on each node.
2. Send a GET directly to the backend/context path and inspect `Content-Type`, `ETag`, `Last-Modified`, and `Cache-Control`.
3. Check Pre/Main/Post resource priority; a `PreResource` may be shadowing a new Main file.
4. Confirm referencing HTML URLs use a new content hash/version; never overwrite content at an immutable URL expecting caches to detect it automatically.
5. If using a CDN, check cache variants/keys and invalidation policies.
6. Test uncached reloads and clients holding open tabs/lazy chunks.
7. Do not delete old assets immediately if active clients still load chunks from the previous version.

**Increasing `cacheTtl`** to fix this is usually the wrong direction. Design proper asset versioning and deployment consistency first, then tune cache policies accordingly.

## 29. Layered Runbook for Path Misconfigurations

When 404s, missing resources, or permission errors appear, follow these steps in order:

### Step 1: Capture exact request and instance details

Record Host, port, context path, request URI, HTTP status, timestamp, artifact version, and instance ID. Distinguish responses originating from Tomcat vs. an upstream proxy/cache.

### Step 2: Inspect runtime paths

Read the **configured values** of:

~~~text
Tomcat baseDir
Host appBase
Context contextPath
Context docBase
Context workDir
WebResourceRoot resource sets
Servlet mappings
~~~

Do not read logs/configs from the wrong instance. If values are framework-managed, identify which property, environment variable, or customizer set them.

### Step 3: Verify resource existence, permissions, and placement

~~~bash
# Example read-only commands on Linux with appropriate permissions.
ls -ld /opt/orders/app-web /srv/orders/public-assets
ls -l /opt/orders/app-web/index.html
ls -l /srv/orders/public-assets/app.73cd.js

# Do not print raw secrets; inspect only permitted paths.
stat /opt/orders/app-web/index.html
~~~

With executable JARs, do not assume `ls` on disk finds classpath resources; verify archive contents with appropriate tooling and resource lookup APIs.

### Step 4: Inspect mappings

| Observation | Suspected layer |
|---|---|
| No listener/Connector | Tomcat startup, bind/port, networking |
| HTTP 404 at Context root | Context path/Host/docs |
| Only static assets 404 | `DefaultServlet`, `WebResourceRoot`, or resource path |
| Servlet class fails to load | `WEB-INF/classes/lib`, classloader/dependencies, `addWebapp` vs. `addContext` |
| Stale asset served | `PreResource`, resource cache, CDN/browser, skewed deploy |
| Permission denied | ACL/owner, writable mount, filesystem policies |
| Public file has wrong access controls | Overly broad static mapping, symlink, security filters |

### Step 5: Change one variable, re-test end to end

Prefer fixing provisioning/paths and build artifacts over rewriting the entire Connector or deleting the work directory. When updating resource mappings, apply changes during configuration before startup and restart/redeploy per runbook; do not mutate `WebResourceRoot` on a live Context serving traffic without explicit support.

### Step 6: Verify after fixing

Test existing/nonexistent requests, `WEB-INF`/`META-INF` and secret negative tests, behavior after packaging, after restarts, from another working directory, and across all replicas. Monitor logs, FD/work/temp growth, and 404 rates to confirm the root cause is fixed rather than masked.

## 30. Production Checklist for Base Directory and Application Resources

1. Verify the exact Tomcat API/framework and version (`9`, `10.1`, `11`; `javax` vs. `jakarta`).
2. Choose a **separate, explicit, writable `baseDir`** per embedded instance.
3. Call `setBaseDir` before directory-dependent configs and before init/start.
4. Distinguish Host `appBase`, Context `docBase`, `contextPath`, and `workDir`.
5. Supply an existing absolute/normalized `docBase` when calling `addWebapp` per API.
6. Choose `addWebapp` if `web.xml`, annotations/SCIs, and standard webapp behavior are needed.
7. If using `addContext`, register Servlets/default mappings **explicitly**.
8. Check `WebResourceRoot` and Pre/Main/JAR/Post ordering when mounting external assets.
9. Mount only **public read-only assets** at a narrow prefix; never mount secret or private upload folders.
10. Do not enable `allowLinking` or directory listings without justification and security testing.
11. Separate classpath resources from webapp resources; do not assume `File` paths for resources inside JARs.
12. Ensure `WEB-INF` and `META-INF` are never served directly.
13. Keep build artifacts immutable, using hashed filenames and matching cache policies.
14. Use writable `work`/`temp` with quotas and proper ownership; never store durable business data there.
15. Keep private upload folders, keystores, and configs outside the webroot with least-privilege permissions.
16. In read-only containers, mount writable volumes only where needed instead of running as root.
17. Never share writable base/`workDir` across multiple replicas or unrelated Contexts.
18. Manage cleanup on stop/redeploy, avoiding orphan threads, file descriptors, and stale temp folders.
19. Do not unintentionally enable both auto-deploy and programmatic deployment of the same artifact.
20. If the WAR needs JNDI, enable and configure naming resources per lifecycle, keeping credentials separate.
21. Verify HTTP static GETs, Servlet mappings, negative paths, and response headers.
22. Test after packaging and from different working directories, not only in an IDE.
23. Verify across multiple nodes, restarts, and rollbacks to confirm consistent asset versions/checksums.
24. Monitor/log Context startup, resource 404s, caches, `work`/`temp` usage, and disk limits.
25. Document release/rollback procedures and ownership of `baseDir`, `docBase`, mounts, and resource caches.

## 31. References

- Apache Tomcat 10.1 — Tomcat embedded helper API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Tomcat.html
- Apache Tomcat 10.1 — Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 — WebResourceRoot API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/WebResourceRoot.html
- Apache Tomcat 10.1 — StandardRoot API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/webresources/StandardRoot.html
- Apache Tomcat 10.1 — DirResourceSet API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/webresources/DirResourceSet.html
- Apache Tomcat 10.1 — Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 — Web Application Class Loader: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Spring Boot Reference Documentation (for your actual version): https://docs.spring.io/spring-boot/reference/

These links are for referencing **upstream APIs and configurations** and do not imply every Tomcat/Boot branch shares identical defaults or helper behavior. When using Tomcat 9, verify `javax.servlet`, API signatures/names, and JDK compatibility. For Tomcat 10.1/11 or other Spring Boot versions, verify Jakarta APIs, packaging, and actual resource lookup before finalizing configuration.

## Conclusion

**Embedded Tomcat's base directory is the container's operational workspace; `docBase` is a Context's resource source; Host `appBase` manages deployment locations; `WebResourceRoot` unifies multiple resource sources.** These four concepts are related yet not interchangeable. An application running fine in an IDE can still fail after packaging if code relies on relative paths, mistakes an executable JAR for a standard WAR, or uses `addContext` without registering `DefaultServlet`.

A resilient design declares paths explicitly, **separates read-only public resources from private data and writable work/temp**, handles classpath/webapp layers with the proper APIs, mounts external resources under narrow prefixes, locks down symlinks/permissions, and tests from a client through the right Context path after packaging and restarts. When tuning performance or updating assets, inspect resource lookup and HTTP caches layer by layer instead of changing every path at once. This enables an embedded Tomcat deployment to be repeatable, secure, observable, and recoverable in production.
