# Public Resources and Resources Under WEB-INF

## 1. Lesson Objectives

After this lesson, the learner will be able to:

- Explain the standard directory structure of a Java web application and WAR.
- Distinguish the document root from the WEB-INF directory reserved for configuration, classes, and libraries.
- Identify which files can be directly accessed by clients via URL.
- Understand the role of DefaultServlet when serving HTML, CSS, JavaScript, images, fonts, and static files.
- Explain why files under WEB-INF are not served directly, yet Servlets can still read or forward to those resources.
- Distinguish resources in WEB-INF/classes, WEB-INF/lib, and META-INF/resources of library JARs.
- Use ServletContext to locate, read, and list resources regardless of whether the WAR has been unpacked.
- Package resources in the proper locations, avoiding exposure of configuration, source code, and sensitive data.
- Investigate 404 errors, static resources shadowed by Servlet mappings, case sensitivity issues, and path errors when running from a WAR.

## 2. Structure of a Web Application

A web application on Tomcat is a directory tree following a convention. This tree can exist as an exploded directory or as a WAR file. The root directory of the application is called the document root: this is where public UI assets such as HTML, CSS, JavaScript, images, and other static files reside.

Example application structure:

~~~text
shop/
├── index.html
├── favicon.ico
├── assets/
│   ├── css/
│   │   └── app.css
│   ├── js/
│   │   └── app.js
│   └── images/
│       └── logo.svg
├── documents/
│   └── terms.html
├── META-INF/
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/shop/OrderServlet.class
    │   └── messages.properties
    ├── lib/
    │   ├── application-service.jar
    │   └── json-library.jar
    └── views/
        ├── home.jsp
        └── order-detail.jsp
~~~

Meaning of each location:

| Location | Purpose | Can Clients Access Directly? |
|---|---|---|
| /index.html, /assets/..., /documents/... | Web resources located in the document root | Yes, unless blocked by another mapping or security rule |
| /WEB-INF/web.xml | Deployment descriptor of the application | No |
| /WEB-INF/classes | Classes and resources on the application classpath | No |
| /WEB-INF/lib | JAR dependencies of the application | No |
| /WEB-INF/views | JSPs or internal views | No |
| /META-INF/context.xml | Tomcat-specific Context configuration when deployed accordingly | Not used for storing UI assets |

The key rule is that files in the document root can become HTTP resources. WEB-INF is a special directory holding internal components of the web application; the container must not directly serve the contents of this directory in response to client requests. Servlet code can still read those resources through the Servlet API.

## 3. What Is a Public Resource?

A public resource is a resource placed in the document root that the application intentionally serves to clients. Examples:

- HTML forming the UI or informational pages.
- CSS styling the interface.
- JavaScript running in the browser.
- Images, icons, fonts, and public downloadable files.
- Documentation or non-secret frontend configuration files.

If the application is deployed at context path /shop, the file:

~~~text
shop/assets/css/app.css
~~~

has the corresponding URL:

~~~text
https://example.com/shop/assets/css/app.css
~~~

The URL path starts from the application's context root, excluding the webapps directory name or the source code directory name on the server.

Example HTML referencing resources:

~~~html
<link rel="stylesheet" href="/shop/assets/css/app.css">
<script src="/shop/assets/js/app.js" defer></script>
<img src="/shop/assets/images/logo.svg" alt="Shop">
~~~

In JSP, build URLs using the context path instead of hardcoding /shop, because the context path can vary across environments:

~~~jsp
<link rel="stylesheet"
      href="${pageContext.request.contextPath}/assets/css/app.css">
<img src="${pageContext.request.contextPath}/assets/images/logo.svg"
     alt="Shop">
~~~

If the context path is /shop, the expression produces /shop/assets/.... If the application is deployed at the root context, the path will not contain /shop.

Public does not mean data needs no control. Files placed in the document root can be downloaded by any client permitted to access the corresponding URL. Do not put private keys, passwords, access tokens, backup files, sensitive source maps, or personal data here unless intended to be public.

## 4. DefaultServlet Serving Static Resources

Tomcat includes DefaultServlet to serve web resources not handled by another Servlet. In the default configuration, DefaultServlet is declared globally in CATALINA_BASE/conf/web.xml and is typically mapped to the URL pattern /.

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>
        org.apache.catalina.servlets.DefaultServlet
    </servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
~~~

When the browser requests /shop/assets/images/logo.svg, Tomcat maps the request to the /shop web application, and DefaultServlet locates the corresponding resource in the application's web resource root. For standard static files, the Servlet returns the content with the appropriate MIME type.

### 4.1. Static Resources and Servlet Mapping

DefaultServlet only handles requests after Servlet mapping rules have been applied. If the application has a more specific Servlet mapping, the request may be handled by that Servlet instead of DefaultServlet.

For example:

~~~xml
<servlet>
    <servlet-name>api</servlet-name>
    <servlet-class>com.example.ApiServlet</servlet-class>
</servlet>
<servlet-mapping>
    <servlet-name>api</servlet-name>
    <url-pattern>/assets/*</url-pattern>
</servlet-mapping>
~~~

The mapping above claims all of /assets/*. Consequently, requests to /assets/css/app.css go to ApiServlet; DefaultServlet never gets a chance to serve the CSS file under the default mapping. Therefore, design URL patterns for APIs and static resources separately, such as /api/* for APIs and /assets/* for static files.

The Servlet mapping priority order consists of exact mapping, longest path mapping, extension mapping, and default mapping. When a static file returns 404 despite existing on disk, check Servlet mappings, Filters, security constraints, and the context path—not just the filesystem.

### 4.2. Welcome Files

Welcome files determine which resource is used when a client requests a directory without specifying a filename. For example:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
~~~

When a client requests /shop/, the container looks for a welcome file according to the list and deployment rules. A welcome file can be a static resource or a mapped Servlet/JSP.

### 4.3. Directory Listing

Tomcat's DefaultServlet disables directory listing by default (listings=false). If enabled, clients can view the list of files inside a directory that lacks a welcome file. This can reveal filenames, deployment structure, and generate high load when a directory holds many entries.

Do not enable directory listing in production without a clear requirement. If file sharing is needed, build an endpoint with access control that displays only permitted listings.

## 5. How Is WEB-INF Protected?

WEB-INF is a special directory of a web application. According to the Servlet Specification, the container must not directly serve files inside this directory to client requests, including files in subdirectories. An exception is static web resources and JSPs packaged under META-INF/resources of a JAR located in WEB-INF/lib; those resources are exposed under the application's web resource path, not via a URL directly accessing the JAR file inside WEB-INF.

For example:

~~~text
WEB-INF/web.xml
WEB-INF/classes/com/example/shop/OrderServlet.class
WEB-INF/classes/application.properties
WEB-INF/lib/database-driver.jar
WEB-INF/views/order-detail.jsp
~~~

Direct URLs such as:

~~~text
/shop/WEB-INF/web.xml
/shop/WEB-INF/classes/application.properties
/shop/WEB-INF/views/order-detail.jsp
~~~

are not allowed to return file contents to the client. Tomcat typically returns 404 for direct requests to WEB-INF. The goal is to prevent users from downloading deployment descriptors, classes, libraries, and internal views.

### 5.1. WEB-INF Is Not an Absolute Vault

WEB-INF only prevents direct access via the container's resource-serving mechanism. Servlets, Filters, JSPs, or other code within the application can still read contents there. If the application creates an endpoint allowing users to input a filename and returns arbitrary file contents, that endpoint can inadvertently expose WEB-INF.

Do not place long-lived secrets in source code or WARs if they can be managed externally. WEB-INF is appropriate for application configuration that needs to be packaged without being public; passwords, private keys, and production tokens should be supplied from a secret manager or secure environment configuration mechanism.

### 5.2. Internal JSPs Under WEB-INF

Placing JSPs under WEB-INF prevents clients from calling JSPs directly. The application can navigate internally to a JSP using RequestDispatcher:

~~~java
request.setAttribute("order", order);
request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
       .forward(request, response);
~~~

The request is forwarded internally within the same web application; the browser does not receive a new URL for the JSP file. Thus, the Servlet/controller can prepare data, enforce authorization, and then forward to the view.

Do not use redirect to /WEB-INF/views/order-detail.jsp: a redirect creates a new HTTP request from the browser, and direct requests are still blocked by the container. Use forward when rendering internal views.

## 6. Resources in WEB-INF/classes and WEB-INF/lib

### 6.1. WEB-INF/classes

WEB-INF/classes contains compiled classes and accompanying resources of the application. Java package structure is reflected by the directory structure:

~~~text
WEB-INF/classes/
├── com/
│   └── example/
│       └── shop/
│           └── OrderServlet.class
└── messages.properties
~~~

Class com.example.shop.OrderServlet is loaded from:

~~~text
WEB-INF/classes/com/example/shop/OrderServlet.class
~~~

The messages.properties file can be read as a classpath resource:

~~~java
try (var input = Thread.currentThread()
        .getContextClassLoader()
        .getResourceAsStream("messages.properties")) {
    if (input == null) {
        throw new IllegalStateException("messages.properties not found");
    }
    // Read properties from input stream.
}
~~~

When using a classloader, resource names usually do not start with /. Distinguish classloader APIs from ServletContext: ServletContext.getResource("/WEB-INF/classes/messages.properties") uses the web application's virtual path and must start with /.

### 6.2. WEB-INF/lib

WEB-INF/lib contains JAR dependencies dedicated to the web application, such as JSON, ORM, JDBC driver, or business libraries. Tomcat adds these JARs to the Webapp ClassLoader's classpath according to classloader rules.

Do not place JARs arbitrarily in the document root because clients could download the JAR files. Do not place application dependencies in WEB-INF/classes; that location is for loose class files and resources. Packaging dependencies as JARs in WEB-INF/lib makes version management and deployment more consistent.

## 7. META-INF/resources in Library JARs

The Servlet Specification allows a JAR located in WEB-INF/lib to provide web resources via the special directory META-INF/resources.

Example component JAR:

~~~text
ui-components.jar
└── META-INF/
    └── resources/
        ├── component.css
        └── component.js
~~~

If the JAR is placed in WEB-INF/lib/ui-components.jar, the resources can be exposed as web resources of the application, for example:

~~~text
/shop/component.css
/shop/component.js
~~~

This enables libraries to bundle CSS, JavaScript, images, or UI assets accompanying components without requiring applications to copy them manually into the document root.

### 7.1. Resource Lookup Order

With Tomcat 10.1's default resource mechanism, resources are searched across resource set groups: PreResources, main application resources, ClassResources, JarResources, and PostResources. In the ServletContext API, getResource() searches the document root first, and then searches inside META-INF/resources of JARs in WEB-INF/lib.

Ordering among JARs in WEB-INF/lib is not guaranteed. Therefore, do not package the same resource path in multiple JARs and rely on lookup order. Giving each library a dedicated namespace path, such as /ui-components/component.css, helps avoid conflicts.

### 7.2. WEB-INF/classes/META-INF/resources

Tomcat has a proprietary extension attribute addWebinfClassesResources to allow serving resources inside WEB-INF/classes/META-INF/resources. This is a Tomcat-specific extension and is disabled by default. Do not rely on this location if you want the application to be portable across Servlet containers.

If you need Servlet-standard public resources, prefer placing them directly in the document root or in META-INF/resources of a JAR under WEB-INF/lib.

## 8. Reading Resources Using ServletContext

ServletContext provides APIs to access resources by the web application's virtual path. These APIs work better than manually concatenating filesystem paths because the application may run from an unpacked directory, a packed WAR, or another resource implementation.

### 8.1. getResourceAsStream

Reading an internal configuration file:

~~~java
import jakarta.servlet.ServletContext;
import java.io.InputStream;
import java.util.Properties;

public class AppSettings {
    public static Properties load(ServletContext context) throws Exception {
        Properties properties = new Properties();

        try (InputStream input =
                context.getResourceAsStream("/WEB-INF/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "Missing /WEB-INF/app.properties");
            }
            properties.load(input);
        }

        return properties;
    }
}
~~~

The supplied path starts with / and is interpreted relative to the context root. getResourceAsStream() returns null if the resource is not found. Always close the InputStream using try-with-resources to release resources.

Properties.load(InputStream) reads the properties format in ISO-8859-1 with Unicode escapes per traditional Java properties rules. If the file is saved as UTF-8 and contains Vietnamese, use InputStreamReader with StandardCharsets.UTF_8:

~~~java
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties properties = new Properties();
try (var input = context.getResourceAsStream("/WEB-INF/messages.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    properties.load(new InputStreamReader(input, StandardCharsets.UTF_8));
}
~~~

### 8.2. getResource

If you need a URL for the resource, use getResource():

~~~java
var url = context.getResource("/WEB-INF/templates/email.html");
if (url == null) {
    throw new IllegalStateException("Template not found");
}

try (var input = url.openStream()) {
    // Read template content.
}
~~~

The returned URL may be a container-provided internal URL, not necessarily a file: URL. Do not assume you can call new File(url.toURI()) for all deployments.

### 8.3. getResourcePaths

getResourcePaths() returns the set of direct child paths of a resource directory:

~~~java
Set<String> paths = context.getResourcePaths("/assets/");
if (paths != null) {
    for (String path : paths) {
        // Record or process each resource path.
    }
}
~~~

The directory path ends with /. Results may contain both file paths and subdirectory paths. The method returns null if the path does not point to a listable resource directory.

Do not use this result to automatically expose all files if the directory might contain internal content. Enforce permission checks and return only permitted resources.

### 8.4. getRealPath

getRealPath() attempts to translate a virtual path into a filesystem path:

~~~java
String realPath = context.getRealPath("/assets/logo.svg");
if (realPath == null) {
    // Container cannot provide a real filesystem path.
}
~~~

The return value may be null, such as when the application runs from an unpacked-disabled WAR or the container does not expose a filesystem path. Do not use getRealPath() as the sole way to read packaged resources. Use getResourceAsStream() or getResource() if you only need the content.

## 9. Organizing Source Code and Creating a WAR

In a Maven project using the standard web layout:

~~~text
shop-app/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/shop/OrderServlet.java
        ├── resources/
        │   └── messages.properties
        └── webapp/
            ├── index.html
            ├── assets/
            │   ├── css/app.css
            │   └── js/app.js
            └── WEB-INF/
                ├── web.xml
                └── views/order-detail.jsp
~~~

The Maven Web Application plugin packages the contents into a WAR. Example packaging configuration:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>shop-app</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <build>
        <finalName>shop</finalName>
    </build>
</project>
~~~

When building:

~~~sh
mvn clean package
~~~

The WAR is typically generated at:

~~~text
target/shop.war
~~~

Classes from src/main/java are compiled into WEB-INF/classes; resources from src/main/resources are also placed on the application classpath. Runtime dependencies are packaged in WEB-INF/lib according to Maven configuration. The contents of src/main/webapp are placed at the WAR's document root.

Inspect the WAR structure:

~~~sh
jar tf target/shop.war
~~~

Verify that:

- index.html and assets/** are at the root of the WAR.
- WEB-INF/web.xml is in the right location.
- Application classes are under WEB-INF/classes.
- Runtime dependencies are under WEB-INF/lib.
- No secret files, backup files, or unintended production environment configs are in the document root.

## 10. URL Mapping and Context Path

The WAR filename usually determines the context path when Tomcat auto-deploys:

| Deployment File | Common Context Path |
|---|---|
| shop.war | /shop |
| ROOT.war | / |
| admin.war | /admin |

Public resource paths are calculated from the context root. With shop.war, assets/app.css has URL /shop/assets/app.css. With ROOT.war, the same file has URL /assets/app.css.

Do not hardcode the context path in CSS, JavaScript, or Java when context-aware URLs can be used. In JSP, use pageContext.request.contextPath; in Servlets, use request.getContextPath().

Example in a Servlet:

~~~java
String contextPath = request.getContextPath();
String logoUrl = contextPath + "/assets/images/logo.svg";
~~~

If the application is deployed using a Context descriptor with a custom path, the context path may not match the WAR filename. Check the actual deployment rather than inferring URLs solely from the source directory name.

## 11. Protecting Resources and Preventing Data Exposure

### 11.1. Choosing Locations by Exposure Level

| Data Type | Appropriate Location |
|---|---|
| CSS, JavaScript, logos, icons, public images | Document root or JAR META-INF/resources |
| JSPs used to render after controller processing | WEB-INF/views |
| Servlet classes and classpath resources | WEB-INF/classes |
| Application dependencies | WEB-INF/lib |
| Application configuration that must not be directly accessed | WEB-INF |
| Production secrets, private keys, tokens | Secret manager or external configuration outside WAR with minimal permissions |
| User-uploaded files | Dedicated storage directory outside document root, accessed via authorization-checked endpoint |

### 11.2. Do Not Store Uploaded Files in the Public Document Root

If the application saves user-uploaded files into the document root, the files may be directly accessible if the URL is known. This can lead to active content execution, hosting of malicious files, or cross-user data leakage.

Prefer storing uploaded files outside the web root, using server-generated filenames, validating content type and size, and providing a download endpoint with authentication and authorization. If business requirements demand public files, create an explicit publishing mechanism and move only verified files into the public area.

### 11.3. Do Not Enable File Writing on DefaultServlet

Tomcat's DefaultServlet is read-only by default. The readonly=false parameter can allow clients to modify, delete, or upload files to the server via supported methods. Do not enable this option unless there is a WebDAV/file-writing requirement properly designed and protected with authentication and authorization.

### 11.4. Do Not Use Symlinks to Expand the Public Root Without Control

Tomcat has resource configurations allowing links to directories outside the web application. If symlinks or external resource sets are enabled without control, files outside the document root can be served as web resources. Especially on case-insensitive filesystems, allowLinking configuration can risk exposing JSP/source contents.

Only configure PreResources, PostResources, or symlinks when there is a specific need, clearly specifying allowed directories, filesystem permissions, and accessible file types. Never map directories containing Tomcat configuration, logs, backups, or secrets into the public resource root.

### 11.5. WEB-INF Does Not Replace Authorization

WEB-INF protects files from direct requests, but it does not replace authentication and authorization for business data. If a Servlet reads a file by a user-supplied ID without checking ownership, users can still retrieve other people's data even though the file resides outside the document root.

Always enforce authorization on data-reading endpoints. Never assume a resource is secure merely because it lacks a direct URL.

## 12. Common Errors

| Symptom | Possible Cause | Investigation Approach |
|---|---|---|
| CSS or JavaScript returns 404 | Wrong context path, wrong position in WAR, or Servlet mapping shadows URL | Check WAR, request URL, context path, and servlet-mapping |
| File exists in WEB-INF but URL returns 404 | Container blocks direct access per Servlet Specification | Use ServletContext or RequestDispatcher when internal access is needed |
| JSP under WEB-INF does not display | Browser is requesting directly or application uses redirect | Use RequestDispatcher.forward from Servlet/controller |
| getResourceAsStream returns null | Wrong virtual path, missing leading /, or resource not in web app | Check path inside WAR and API call |
| getRealPath returns null | WAR not unpacked or container does not provide filesystem path | Use getResource/getResourceAsStream |
| File inside JAR cannot be accessed by URL | JAR not in WEB-INF/lib or resource not in META-INF/resources | Check JAR structure and packaging location |
| Same-named resource in two JARs yields unpredictable result | Lookup order among JARs is not guaranteed | Use distinct namespace/path per library |
| Works on Windows but 404 on Linux | Case sensitivity mismatch in filename/path | Match exact filename casing in WAR and URL |
| JSP page downloads as file or exposes source | Wrong JSP Servlet mapping or altered container configuration | Check *.jsp mapping, DefaultServlet, and deployment config |
| Users can download unintended files | Sensitive file in document root or custom endpoint lacks validation | Move file, audit mappings and authorization |
| WAR works from directory but fails when packed | Code relies on filesystem path or getRealPath | Switch to ServletContext resource API |

## 13. Pre-Deployment WAR Inspection Workflow

1. Open the file listing in the WAR and identify the document root.
2. Check that HTML/CSS/JS/image files are in the proper public locations.
3. Check WEB-INF/web.xml, classes in WEB-INF/classes, and dependencies in WEB-INF/lib.
4. Verify internal JSPs are under WEB-INF if direct access is not required.
5. Check that JARs with UI resources place them under META-INF/resources.
6. Search for files that should not be public such as .env, private keys, backups, logs, dumps, production config files, and source maps containing internal info.
7. Inspect Servlet mappings to avoid APIs shadowing static resource paths.
8. Verify directory listing is disabled and DefaultServlet is in read-only mode.
9. Check context path and URLs rendered in JSP/HTML.
10. Test requests to public resources, WEB-INF, and internal endpoints; confirm responses match policy.

## 14. Post-Deployment Testing Example

Suppose the shop.war application is deployed with context path /shop.

Check public resources:

~~~sh
curl -I http://localhost:8080/shop/assets/css/app.css
curl -I http://localhost:8080/shop/assets/images/logo.svg
~~~

The expected result is a successful response with the appropriate Content-Type, such as text/css or image/svg+xml.

Check WEB-INF:

~~~sh
curl -i http://localhost:8080/shop/WEB-INF/web.xml
curl -i http://localhost:8080/shop/WEB-INF/classes/application.properties
~~~

The expected result is that the client does not receive the contents of internal files; Tomcat typically returns 404 for these requests.

Check internal JSP via a controller endpoint:

~~~java
request.setAttribute("message", "Order loaded");
request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
       .forward(request, response);
~~~

Verify that the page renders through the controller and cannot be accessed directly as a JSP from the browser.

## 15. Conclusion

The document root is the web resource area that can be exposed over HTTP. DefaultServlet typically serves static files from this area, while WEB-INF holds deployment descriptors, classes, dependencies, and internal views. The Servlet container blocks direct requests to WEB-INF, yet application code can still read resources using ServletContext or forward internally to JSPs.

JARs in WEB-INF/lib can provide public web resources via META-INF/resources. When reading resources, use ServletContext.getResource(), getResourceAsStream(), or getResourcePaths() to remain independent of whether the WAR is unpacked. getRealPath() can return null.

Packaging in the right locations keeps UI asset serving stable and limits internal content leakage. Keep public files in the document root, keep JSPs and internal configs under WEB-INF, manage secrets outside the WAR, and verify mappings, DefaultServlet, and permissions before production deployment.

## 16. Official References

- Apache Tomcat 10.1 - Application Developer's Guide: Source Organization: https://tomcat.apache.org/tomcat-10.1-doc/appdev/source.html
- Apache Tomcat 10.1 - Application Developer's Guide: Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - Default Servlet Reference: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 - The Resources Component: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Jakarta Servlet 6.1 Specification: https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html
- Jakarta Servlet 6.1 - ServletContext API: https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html
