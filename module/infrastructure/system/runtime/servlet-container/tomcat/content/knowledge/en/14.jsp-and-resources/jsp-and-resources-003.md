# JSP, EL, Tag Libraries, and Dependency Compatibility

## 1. Where Does JSP Fit in Apache Tomcat?

JavaServer Pages (JSP), now standardized under **Jakarta Server Pages**, is a server-side dynamic content generation technology written using HTML-like syntax. On Tomcat, JSP is not an external browser template engine outside the JVM: the container uses **Jasper** to parse the JSP, generate Java source code for a Servlet, compile it, and execute that Servlet to return the response.

A traditional application may use a Servlet/Controller to handle requests and JSP to render HTML. **Expression Language (EL)** makes it easy to read request, session, and application data without embedding long Java blocks in the page. **Tag libraries** such as JSTL/Jakarta Tags encapsulate common presentation constructs: iteration, branching, URL building, and data formatting.

Simplified processing flow:

~~~text
Browser: GET /shop/products
           |
           v
Tomcat HTTP Connector
           |
           v
Servlet / Controller
  - call service
  - set request attributes
           |
           | forward("/WEB-INF/views/products.jsp")
           v
Jasper / JSP Servlet
  - JSP -> generated Java Servlet (if compilation needed)
  - EL resolves data by scope
  - Tag handlers process c:forEach, c:out, fmt:...
           |
           v
HTML response
~~~

Tomcat provides the Servlet container and a JSP/EL engine matching the installed Tomcat branch. However, standard tag libraries such as JSTL/Jakarta Tags **must not be assumed to be pre-bundled in every Tomcat installation**: applications typically need to package compatible taglib API/implementations or provide them through a clearly managed mechanism.

This lesson focuses on how JSP, EL, and tag libraries operate on Tomcat, how to package dependencies, and how to avoid issues when migrating between the `javax.*` and `jakarta.*` generations.

## 2. Separation of Responsibilities Between Servlet and JSP

A maintainable architecture keeps JSP in the **view** role, avoiding database queries, business rules, or authentication. Servlets/Controllers should handle those steps and pass the display values via request scope.

| Component | Should Handle | Avoid |
|---|---|---|
| Servlet / Controller | Receiving parameters, validation, calling services, selecting views | Building HTML via complex string concatenation |
| Service | Business logic, transactions, repository access through abstractions | Direct dependency on JSP |
| JSP | HTML presentation, displaying data with escaping, building URLs | JDBC, file writes, complex authorization |
| EL | Reading properties, Maps, collections, scoped values | Long expressions replacing business logic |
| JSTL/Jakarta Tags | Conditionals, loops, formatting, URL building | Hiding side effects inside hard-to-test custom tags |

JSP can access request/session/application objects, yet a view page should not create sessions or mutate user state merely for rendering. Doing so makes rendering dependent on side effects and difficult to test.

If an application returns JSON, binary streams, WebSockets, or is an API without server-side HTML, JSP is not needed. Do not add JSP/taglibs to a WAR merely because Tomcat supports them.

## 3. JSP Placement in the WAR and Access Control

Example WAR layout:

~~~text
shop.war
├── META-INF/
│   └── MANIFEST.MF
├── assets/
│   ├── css/site.css
│   └── js/site.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/web/ProductsServlet.class
│   ├── lib/
│   │   ├── jakarta.servlet.jsp.jstl-api-*.jar
│   │   └── jakarta.servlet.jsp.jstl-*.jar
│   └── views/
│       ├── products.jsp
│       └── error.jsp
└── index.html
~~~

Resources inside `WEB-INF` cannot be downloaded directly by clients using normal URLs. For instance, users cannot directly `GET /shop/WEB-INF/views/products.jsp` over HTTP, but a Servlet can forward internally to this page. This layout is useful for forcing requests through Controllers, Filters, and authentication logic before rendering views.

If a JSP is placed at the web application root such as `/products.jsp`, clients can call the corresponding URL directly unless other security constraints apply. Placing JSPs in `WEB-INF/views` is a view-management convention, not a complete security control: authorization checks must still be enforced in Controllers/Filters and APIs.

Static resource paths such as `/assets/css/site.css` do not fall under the JSP engine unless specially mapped. Tomcat normally uses `DefaultServlet` for static resources, while Jasper handles JSPs. Do not store user-uploaded files in locations where they could be executed as JSPs.

## 4. JSP Lifecycle and Jasper

In Tomcat, Jasper is the JSP processor. When a JSP is requested, the container checks for a compiled version, parses the JSP and required dependencies if recompilation is needed, generates Servlet Java source, compiles it into classes, loads, and executes it.

High-level stages:

1. Tomcat receives the request and maps it to a JSP or a Servlet that forwards to a JSP.
2. Jasper identifies the JSP page and related metadata/directives.
3. If no valid compiled class exists yet, Jasper parses the page, resolves tag libraries and includes, and generates a Java Servlet.
4. Jasper compiles the generated Java and loads the class via the appropriate classloader.
5. The JSP Servlet executes its request-handling method to produce the response.
6. When the page or its dependencies change, Jasper may check and recompile depending on configuration and deployment mode.

The generated code typically has a class such as `org.apache.jsp...` and a service method such as `_jspService(...)`. This is an implementation detail of the JSP engine, not an API for applications to call directly.

JSP-specific lifecycle methods can be expressed via `jspInit()` and `jspDestroy()`, though the JSP engine still runs on top of the Servlet lifecycle. Do not place long-lived business resources or thread pools inside JSP declaration variables.

The first response time may be longer than subsequent requests because the JSP must be compiled. When releasing many new JSPs, startup and cold requests can be affected by view count, tag libraries, and I/O/CPU speed.

## 5. Page Directive and Encoding

JSP uses directives to declare page configuration. Example:

~~~jsp
<%@ page
    language="java"
    contentType="text/html; charset=UTF-8"
    pageEncoding="UTF-8"
    session="false" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Product List</title>
</head>
<body>
    <h1>Products</h1>
</body>
</html>
~~~

Key attributes:

- `contentType`: media type and charset of the response, e.g., `text/html; charset=UTF-8`.
- `pageEncoding`: encoding of the JSP source file so the parser reads characters accurately.
- `session`: whether the page may use the session object; `false` keeps pure views from accidentally creating sessions.
- `errorPage` and `isErrorPage`: specifies or marks an error page per the JSP mechanism.
- `import`: allows importing Java classes into the page, though it is not an invitation to write entire business workflows in scriptlets.

JSP files should be saved as UTF-8 in source control. If `pageEncoding`, actual file encoding, and response charset are inconsistent, Vietnamese characters can become corrupted. Text generated from other sources also needs matching encoding handling.

In applications using JSP tag libraries and EL, declaring Java imports is unnecessary for normal reading of request attributes.

## 6. Scriptlets, JSP Expressions, and EL Are Different

Traditional JSP allows Java code directly inside the page:

~~~jsp
<% int count = 3; %>
<p>Count: <%= count %></p>
~~~

This syntax includes **scriptlets** (`<% ... %>`), **JSP expressions** (`<%= ... %>`), and **declarations** (`<%! ... %>`). They mix Java code with HTML, making testing, maintenance, and escaping control difficult.

EL uses expression syntax such as `${product.name}` and is designed for simpler presentation data access:

~~~jsp
<p>Name: <c:out value="${product.name}" /></p>
~~~

In this example, `product` was placed into a request attribute by the Servlet before forwarding; `c:out` is an output tag that escapes HTML/XML by default. EL **does not automatically HTML-escape simply because it appears in a JSP**: outputting `${param.q}` directly into HTML lets client-controlled values trigger XSS depending on context.

A good convention is to keep scriptlets out of new JSPs, rely on tags and simple EL for views, and move complex logic to Controllers or helpers/services. You can use `<scripting-invalid>true</scripting-invalid>` in a JSP property group to explicitly forbid scripting on matching pages after verifying compatibility with legacy code.

## 7. Expression Language: How Data Is Read

EL supports accessing JavaBeans, Maps, Lists/arrays, and implicit objects provided by JSP. Examples:

| EL | Meaning |
|---|---|
| `${product.name}` | Reads property `name` of an object or matching Map |
| `${product["name"]}` | Property access by key syntax |
| `${products[0].name}` | Reads the first list element and then its property |
| `${requestScope.products}` | Reads request attribute `products` |
| `${sessionScope.user}` | Reads session attribute `user` |
| `${applicationScope.settings}` | Reads shared `ServletContext` attribute |
| `${param.q}` | Reads request parameter `q` |
| `${paramValues.tag}` | Reads multiple values of parameter `tag` |
| `${header["User-Agent"]}` | Reads request header |
| `${cookie.JSESSIONID.value}` | Reads session cookie value if present |
| `${pageContext.request.contextPath}` | Reads context path via `pageContext` |
| `${empty products}` | Checks null/empty per EL rules |

EL supports comparison, logical, and arithmetic operators depending on version, such as `eq`, `ne`, `lt`, `and`, `or`, `not`. Example expression:

~~~jsp
<c:if test="${not empty products and showCatalog}">
    <p>There are products to display.</p>
</c:if>
~~~

Distinguish JavaBean getter access from accessing ordinary Java fields. For example, `${user.displayName}` generally requires a corresponding `getDisplayName()` getter unless the object or an `ELResolver` supports another mechanism. A `private` field does not automatically become an EL property just by sharing the name.

EL applies type coercion and null rules depending on operator and version. Do not rely on ambiguous implicit conversions for financial logic or authorization checks; perform type checks and calculations in Java, then pass normalized values to the view.

## 8. Scopes and Lookup Order When Unqualified

An unqualified EL name, such as `${message}`, is searched across standard scopes:

1. `pageScope`.
2. `requestScope`.
3. `sessionScope`.
4. `applicationScope`.

If multiple scopes hold an attribute named `message`, the short expression may retrieve an unexpected value. To prevent bugs, specify the scope explicitly for sensitive data or when multiple Controllers share views:

~~~jsp
<c:out value="${requestScope.notice}" />
<c:out value="${sessionScope.user.displayName}" />
~~~

Do not store user-specific data in `applicationScope`. Application attributes are shared across every request in the web application and carry data leakage risks. For data used within a single request, use `request.setAttribute` and `forward`. For user session data, use session with proper concurrency and security management.

When using Spring MVC or another framework, understand the naming and scope of model attributes provided by that framework. EL can access those attributes, yet how a framework exposes a model does not mean every bean in the container is a request attribute.

## 9. What Are JSTL and Jakarta Tags?

**JSTL (JavaServer Pages Standard Tag Library)** is the standard tag suite common to JSP in the Java EE/`javax` era. In the newer Jakarta ecosystem, the corresponding specification name is **Jakarta Standard Tag Library / Jakarta Tags**, with updated artifacts and some changed URIs.

Common tag groups:

| Group | Common Prefix | Purpose |
|---|---|---|
| Core | `c` | Conditionals, loops, output, URL creation |
| Formatting | `fmt` | Formatting numbers, dates/times, locales, resource bundles |
| Functions | `fn` | String, collection, and helper functions |
| SQL | `sql` | Specification tags for querying data |
| XML | `x` | XML operations provided by the corresponding tag set |

In production applications, avoid using the SQL tag group directly inside JSPs. Database access belongs in repositories/services where transactions, timeouts, connection pools, and security can be managed.

Tag libraries work via **tag handlers** or tag files. The JSP parser must resolve the taglib URI and locate the matching Tag Library Descriptor (TLD). Hence, declaring the right URI is not enough: the tag library's classes and TLDs must also be on the appropriate classpath.

## 10. Declaring Taglibs by Generation

With **Jakarta Tags 3.x** on a compatible Jakarta base, the modern URIs commonly used are:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="fmt" uri="jakarta.tags.fmt" %>
<%@ taglib prefix="fn" uri="jakarta.tags.functions" %>
~~~

With **JSTL 1.2** in the `javax` generation, the familiar URIs are:

~~~jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="fmt" uri="http://java.sun.com/jsp/jstl/fmt" %>
<%@ taglib prefix="fn" uri="http://java.sun.com/jsp/jstl/functions" %>
~~~

**The URI in a taglib directive is a logical identifier**, not necessarily a URL that Tomcat downloads over HTTP at request time. Jasper looks up the URI across TLDs discovered in `WEB-INF` or libraries in the WAR. Therefore, updating the URI for the Jakarta generation must go hand-in-hand with the right dependency; editing text in the directive alone does not supply missing tag handler classes.

Some transitional Jakarta Tags packages may retain legacy compatibility URIs depending on version. However, do not rely on that when upgrading: check the TLDs and documentation for the exact artifact in use, and standardize URIs matching the target version.

## 11. Complete Example: Servlet -> JSP -> EL/Jakarta Tags

Suppose the application runs on a Tomcat branch using `jakarta.servlet` with Jakarta Tags 3.x. The Controller retrieves data (using static data here so the exercise is self-contained), sets request attributes, and forwards to a JSP under `WEB-INF`:

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import java.util.Map;

@WebServlet("/products")
public class ProductsServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        List<Map<String, Object>> products = List.of(
            Map.of("name", "Desk", "price", 249000),
            Map.of("name", "Desk Lamp", "price", 89000)
        );

        request.setAttribute("products", products);
        request.setAttribute("title", "Products");
        request.getRequestDispatcher("/WEB-INF/views/products.jsp")
               .forward(request, response);
    }
}
~~~

Page `WEB-INF/views/products.jsp`:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8"
         pageEncoding="UTF-8" session="false" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title><c:out value="${requestScope.title}" /></title>
</head>
<body>
    <h1><c:out value="${requestScope.title}" /></h1>

    <c:choose>
        <c:when test="${empty requestScope.products}">
            <p>No products yet.</p>
        </c:when>
        <c:otherwise>
            <ul>
                <c:forEach items="${requestScope.products}"
                           var="p" varStatus="loop">
                    <li>
                        ${loop.count}.
                        <c:out value="${p.name}" />
                        — <c:out value="${p.price}" /> VND
                    </li>
                </c:forEach>
            </ul>
        </c:otherwise>
    </c:choose>

    <c:url var="homeUrl" value="/" />
    <a href="<c:out value='${homeUrl}' />">Home</a>
</body>
</html>
~~~

In this example:

- The Controller decides which data to display and uses `request.setAttribute`.
- `forward` uses the same request, so the JSP can read `requestScope.products`.
- `c:forEach` iterates over the list; `p.name` works with the Map key `name`.
- `c:out` escapes HTML/XML characters in text output by default.
- `c:url` helps construct URLs accounting for context path when the URI begins with `/`.

The example uses `List.of` and `Map.of`, which require Java 9+. The target Tomcat/Java versions must match the Java syntax and corresponding Servlet dependencies. In applications with real data models, pass DTOs/JavaBeans from services to the Controller rather than passing large persistence entities directly for JSP access.

## 12. Using JSTL for URLs, Conditionals, and Formatting

Some common tag constructs:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="fmt" uri="jakarta.tags.fmt" %>

<c:if test="${not empty requestScope.flashMessage}">
    <p><c:out value="${requestScope.flashMessage}" /></p>
</c:if>

<c:url var="detailUrl" value="/products/detail">
    <c:param name="id" value="${product.id}" />
</c:url>
<a href="<c:out value='${detailUrl}' />">Details</a>

<fmt:formatNumber value="${product.price}"
                  type="number"
                  minFractionDigits="0" />
~~~

`c:param` encodes URL parameters using the taglib mechanism, avoiding manual query-string concatenation from untrusted data. `fmt:formatNumber` is useful for displaying numbers, but monetary amounts and business rounding rules should be determined in Java before reaching the view.

Locale can be selected per user or request; never let locale formatting in a JSP silently dictate stored values. A formatted string is for display, not canonical data to write back into the database.

Check data types when rendering; `null` or missing attributes may produce empty output without always throwing a clear exception. If missing data represents a business error, handle it in the Controller rather than letting the page silently render incorrectly.

## 13. HTML Escaping, XSS, and EL Safety

EL is for retrieving values; **it does not automatically protect every output context**. Unsafe example when displaying input directly:

~~~jsp
<p>Keyword: ${param.q}</p>
~~~

If the client sends data containing unwanted markup or script, the HTML output can create an XSS vulnerability. For regular text content, prefer:

~~~jsp
<p>Keyword: <c:out value="${param.q}" /></p>
~~~

However, HTML/XML escaping from `c:out` **does not mean** safe encoding for every context. Different contexts require tailored handling:

| Output Position | Risk | Solution |
|---|---|---|
| HTML text node | Markup/script injection | Escape HTML, e.g., `c:out` |
| HTML attribute | Breaking quotes or injecting attributes | Quoting and attribute-context encoding |
| JavaScript string | Breaking out of string, injecting JS code | Avoid embedding raw data in JS; output safe JSON from server or use DOM APIs |
| URL/query | Malicious redirect or malformed URL | Build URLs with encoding APIs/tags; validate scheme/host |
| CSS/style | CSS syntax injection | Avoid arbitrary data; use allowlisted values |
| Intentional raw HTML | Content may include dangerous elements | Sanitize by policy before rendering; do not simply disable escaping |

Do not set `escapeXml="false"` on client-controlled data without a reliable sanitization policy. For user input forms or rich text, define clearly whether HTML is allowed or plain text only.

JSP alone does not replace server-side security controls: authentication, authorization, CSRF protection, input validation, and Content Security Policy remain essential.

## 14. Include Directive, jsp:include, and jsp:forward

JSP offers several page composition mechanisms:

| Mechanism | Timing | Characteristics |
|---|---|---|
| `<%@ include file="..." %>` | JSP translation/compilation | Merges source content at translation level; depends on included content |
| `<jsp:include page="..." />` | Runtime request | Invokes another resource and inserts output via include dispatch |
| `<jsp:forward page="..." />` | Runtime request | Transfers handling to another resource; requires noting whether response is committed |
| Servlet `RequestDispatcher.forward(...)` | Runtime request | Controller forwards internally to a JSP/view |

Static include example:

~~~jsp
<%@ include file="/WEB-INF/views/fragments/header.jspf" %>
~~~

Runtime include example:

~~~jsp
<jsp:include page="/WEB-INF/views/fragments/navigation.jsp" />
~~~

Static includes fit structurally stable fragments, whereas runtime includes fit cases where processing/rendering should remain separated at request time. Each mechanism has its own rules for scope, parameters, and responses; do not treat them as one-to-one substitutes in all situations.

In MVC designs, let the Controller choose the view and forward, rather than chaining multiple forwards from JSP to other Controllers.

## 15. Custom Tags, Tag Files, and TLDs

Beyond standard tags, applications can write custom tags to reuse presentation components. Two common approaches are:

- **Tag file** in `WEB-INF/tags`, written with JSP tag syntax.
- **Java tag handler** packaged in the WAR or a JAR, described via a TLD.

Example tag file structure:

~~~text
WEB-INF/
├── tags/
│   └── badge.tag
└── views/
    └── products.jsp
~~~

Contents of `WEB-INF/tags/badge.tag`:

~~~jsp
<%@ tag pageEncoding="UTF-8" %>
<%@ attribute name="text" required="true" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<span class="badge"><c:out value="${text}" /></span>
~~~

Usage from JSP:

~~~jsp
<%@ taglib prefix="ui" tagdir="/WEB-INF/tags" %>
<ui:badge text="In Stock" />
~~~

Tag files help group UI fragments. However, custom tags should not run database queries, open connections, or hold unmanaged mutable state. For Java tag handlers, manage thread safety, lifecycle, and object scope carefully.

TLDs can live under `WEB-INF` or `META-INF/*.tld` inside a JAR. Jasper uses TLDs to map URIs, tag names, attributes, and tag handlers. When Tomcat cannot find a TLD, re-adding the taglib directive in the JSP is not enough: verify the libraries and JAR scanning configuration.

## 16. Dependency Architecture: What Tomcat Provides vs. What the WAR Carries

For a WAR deployed on standalone Tomcat, there are three dependency groups:

1. **Servlet API**: provided by Tomcat; the application needs the API at compile time, yet generally must not bundle it into `WEB-INF/lib`.
2. **JSP/EL API and Jasper implementation**: provided by Tomcat for its JSP environment; avoid bundling another Jasper/EL implementation inside the WAR without special classloading design.
3. **JSTL/Jakarta Tags API and implementation**: the application usually needs to declare the compatible tag suite and ensure its presence at runtime, unless the platform already provides it in a managed way.

A simplified model:

~~~text
Tomcat common/container libraries
  ├── Servlet API / implementation
  ├── JSP / Pages API + Jasper
  └── EL API + EL implementation

WEB-INF/lib
  ├── Application dependencies
  ├── Jakarta Tags API
  └── Jakarta Tags implementation + TLD
~~~

Do not place `servlet-api.jar`, `jsp-api.jar`, or an arbitrary EL implementation in `WEB-INF/lib` if the container owns those APIs. Classloader conflicts can cause `ClassCastException`, `NoSuchMethodError`, `NoClassDefFoundError`, or JSP compilation errors.

Conversely, if the JSTL implementation or the JAR containing TLDs is missing, Jasper may fail to resolve taglib URIs even when the Servlet/JSP engine itself works normally.

## 17. Compatibility Matrix by Tomcat Branch

These are key version boundaries for selecting dependencies:

| Tomcat Branch | Servlet API | JSP/Pages | EL | Application Namespace |
|---|---|---|---|---|
| Tomcat 9.x | Servlet 4.0 | JSP 2.3 | EL 3.0 | `javax.servlet.*`, `javax.servlet.jsp.*` |
| Tomcat 10.0.x | Jakarta Servlet 5.0 | Jakarta Pages 3.0 | Jakarta EL 4.0 | `jakarta.servlet.*`, `jakarta.servlet.jsp.*` |
| Tomcat 10.1.x | Jakarta Servlet 6.0 | Jakarta Pages 3.1 | Jakarta EL 5.0 | `jakarta.servlet.*`, `jakarta.servlet.jsp.*` |
| Tomcat 11.x | Jakarta Servlet 6.1 | Jakarta Pages 4.0 | Jakarta EL 6.0 | `jakarta.servlet.*`, `jakarta.servlet.jsp.*` |

Each branch also has minimum Java runtime requirements, security support status, and default changes. Check documentation for the **exact Tomcat version in operation**, especially for legacy applications or major upgrades.

Moving from Java EE to Jakarta EE is more than renaming libraries:

- Imports in Servlets, Filters, Listeners, and tag handlers must match `javax` or `jakarta`.
- Service provider files, descriptors, TLDs, and implementation classes must use the corresponding API.
- JSP taglib URIs and JSTL/Jakarta Tags artifacts must belong to the same generation.
- Frameworks and libraries depending directly on Servlet/JSP must be compatible with the container branch.
- An application with precompiled code referencing `javax.servlet.jsp.tagext.*` cannot simply run unmodified against `jakarta.servlet.jsp.tagext.*` APIs.

Do not conclude a WAR is compatible simply because main Servlet code was switched from `javax` to `jakarta`. Tag handlers, custom JSP functions, and integrated libraries must all be verified.

## 18. Maven Example for Tomcat 10.1 and Jakarta Tags 3.x

Example `pom.xml` for a WAR running on Tomcat 10.1. Dependency versions below merely illustrate a generation-compatible API set; for actual deployments, choose organization-approved patch versions and verify in your artifact repository.

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shop-web</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Servlet API provided by Tomcat 10.1. -->
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>

        <!-- JSP API provided by Tomcat/Jasper if code needs to compile
             directly against JSP interfaces or tag handlers. -->
        <dependency>
            <groupId>jakarta.servlet.jsp</groupId>
            <artifactId>jakarta.servlet.jsp-api</artifactId>
            <version>3.1.1</version>
            <scope>provided</scope>
        </dependency>

        <!-- Jakarta Standard Tag Library: API + implementation. -->
        <dependency>
            <groupId>jakarta.servlet.jsp.jstl</groupId>
            <artifactId>jakarta.servlet.jsp.jstl-api</artifactId>
            <version>3.0.2</version>
        </dependency>
        <dependency>
            <groupId>org.glassfish.web</groupId>
            <artifactId>jakarta.servlet.jsp.jstl</artifactId>
            <version>3.0.1</version>
        </dependency>
    </dependencies>
</project>
~~~

`provided` dependencies are used during compilation but are excluded from the WAR by the Maven WAR plugin per scope rules. The two Jakarta Tags artifacts must be present in the runtime environment; when not provided by another platform layer, they are normally packaged in `WEB-INF/lib`.

Artifact groups can vary between Java EE, Jakarta Tags 2.x, and Jakarta Tags 3.x. Do not mix legacy `javax.servlet.jsp.jstl`/taglibs into an application using `jakarta.servlet.jsp` based on similar class names.

Inspect packaged artifact contents:

~~~bash
mvn clean package
jar tf target/shop-web-1.0.0.war | grep -E 'WEB-INF/lib|WEB-INF/classes'
~~~

The final WAR must not contain duplicate copies of container-provided Servlet/JSP/EL APIs. If the artifact is produced by another framework or plugin, inspect dependencies and the WAR to confirm the actual classpath.

## 19. Gradle Example and Dependency Scopes

With the Gradle WAR plugin, you can use `providedCompile` for Tomcat-provided APIs while placing Jakarta Tags on the runtime classpath:

~~~groovy
plugins {
    id 'java'
    id 'war'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    providedCompile 'jakarta.servlet.jsp:jakarta.servlet.jsp-api:3.1.1'

    implementation 'jakarta.servlet.jsp.jstl:jakarta.servlet.jsp.jstl-api:3.0.2'
    runtimeOnly 'org.glassfish.web:jakarta.servlet.jsp.jstl:3.0.1'
}
~~~

This is an example for a Gradle Java and WAR plugin setup, not a copy-paste build script for every project. If the application builds an executable JAR with embedded Tomcat, dependency management may differ from a WAR deployed to standalone Tomcat.

Diagnostic commands:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.servlet.jsp.jstl \
    --configuration runtimeClasspath
./gradlew war
~~~

Check transitive dependencies as well. Sometimes a library pulls in a different version of an EL implementation or JSP API, triggering classloader conflicts even when direct dependencies look right.

## 20. Legacy Tomcat 9 Applications Need a Different Library Set

Legacy Java EE applications using `javax.servlet`/`javax.servlet.jsp` typically have JSPs such as:

~~~jsp
<%@ taglib prefix="c"
    uri="http://java.sun.com/jsp/jstl/core" %>
<c:forEach items="${requestScope.items}" var="item">
    <c:out value="${item.name}" />
</c:forEach>
~~~

For Tomcat 9, select **JSTL 1.2 / standard taglibs for the `javax` generation**. Some distributions use `javax.servlet:jstl` or the compatible `org.apache.taglibs:taglibs-standard-spec` and `taglibs-standard-impl` pair. Verify that the chosen artifacts include full TLDs and tag handlers, and avoid bundling multiple duplicate implementations.

For Tomcat 10.0 (first-generation Jakarta EE 9), choose a Jakarta Tags/JSTL version compatible with Jakarta Pages 3.0; do not assume Jakarta Tags 3.x intended for newer environments will always run on Tomcat 10.0.

An upgrade path should include: choosing the Tomcat branch, checking Java requirements, updating frameworks, migrating namespaces, updating JSTL/taglibs and URIs, rebuilding the full WAR, and testing actual JSPs/TLDs. Test infrequently visited views, not just the home page or health endpoint.

## 21. Tomcat JSP Annotation Scanning and TLD Scanning

Jasper must find taglib descriptors before it can translate tags. TLDs typically live in `WEB-INF` or `META-INF/*.tld` inside JARs under `WEB-INF/lib`. Tomcat uses `JarScanner`/`JarScanFilter` to find resources for TLD scanning; separately, pluggability scanning serves mechanisms such as `ServletContainerInitializer` or `web-fragment.xml`.

The two scans are not identical:

| Scan | What It Finds | If Skipped by Mistake |
|---|---|---|
| TLD scan | Tag library descriptors | JSP reports URI/taglib not found |
| Pluggability/annotation scan | SCIs, web fragments, and annotated components | Servlets/Filters/Listeners or frameworks fail to initialize properly |

Example Context configuration with `JarScanFilter`:

~~~xml
<Context>
    <JarScanner>
        <JarScanFilter
            defaultTldScan="true"
            defaultPluggabilityScan="true"
            tldSkip="library-known-without-tld-*.jar" />
    </JarScanner>
</Context>
~~~

Skip a JAR only after confirming it carries no needed TLDs. Overly broad wildcards or skip lists carried over from older Tomcat versions can accidentally omit new Jakarta Tags libraries. If JSP reports `The absolute uri ... cannot be resolved`, check JAR and TLD scanning before bulk-editing directives across JSPs.

`metadata-complete` in `web.xml` must not be mistaken for a switch that disables all taglib discovery. Deployment metadata, annotations, and TLDs follow separate rules; verify against your actual Tomcat version.

## 22. JSP Configuration in web.xml and Restricting Scriptlets

Applications can use JSP property groups to apply settings across a set of JSPs:

~~~xml
<jsp-config>
    <jsp-property-group>
        <url-pattern>*.jsp</url-pattern>
        <page-encoding>UTF-8</page-encoding>
        <scripting-invalid>true</scripting-invalid>
        <trim-directive-whitespaces>true</trim-directive-whitespaces>
    </jsp-property-group>
</jsp-config>
~~~

This snippet is a fragment inside `WEB-INF/web.xml`, not a standalone descriptor. The schema and `web.xml` version must match the container's Servlet/Jakarta Servlet version.

A few notes:

- `page-encoding` standardizes encoding for matching pages, yet does not replace actually saving source files as UTF-8.
- `scripting-invalid=true` forbids scriptlets/declarations in matching pages, which can break legacy apps at compile time; test on staging first.
- `trim-directive-whitespaces` can affect whitespace in output; test if response formatting is sensitive.

Do not alter the global `conf/web.xml` to solve a single application's needs when it can be configured inside the WAR. Instance-level settings can impact all Contexts.

## 23. Optimizing JSP Compilation and Startup Time

Factors affecting JSP latency:

1. JSPs not yet translated/compiled by Jasper on first access.
2. Large numbers of pages, static includes, tag files, and TLDs.
3. Slow Java compiler/JVM, class loading, and filesystem I/O.
4. Tag handlers or view logic executing blocking code.
5. Multiple WARs initializing simultaneously or heavy framework bootstrap.
6. File modification checks in development mode.

To optimize:

- Measure **Tomcat startup**, **Context deployment**, **first JSP request**, and **warm requests** separately.
- Use JSP/Jasper precompilation (e.g., `JspC`) in the build pipeline if needed and compatible with the Tomcat branch.
- Limit dependencies and TLD scanning only after verifying required metadata.
- Keep views lightweight; pass prepared data from Controllers in request attributes.
- Pick `development`/JSP recompile settings suitable for the environment; avoid expensive change-polling unnecessarily.
- Monitor CPU, filesystem I/O, GC, compile error counts, and rendering time.

Several Jasper settings are configured via `init-param` on the JSP Servlet (such as `development`, `checkInterval`, `modificationTestInterval`, `keepgenerated`) depending on branch and Tomcat version. They control page checking/compilation or retaining generated source; consult the exact version documentation before changing them.

Do not optimize by blindly wiping TLD scans, disabling all annotation processing, or dumping container APIs into the WAR. Saving a few seconds at startup is not worth broken pages when users visit infrequently used features.

## 24. The work Directory, Classloaders, and Post-Redeploy Errors

Java classes generated by Jasper typically live under `CATALINA_BASE`'s `work` directory tree, organized by Engine/Host/Context. General example:

~~~text
$CATALINA_BASE/work/
└── Catalina/
    └── localhost/
        └── shop/
            └── org/apache/jsp/
                ├── products_jsp.java
                └── products_jsp.class
~~~

Actual names and paths vary with Jasper settings. Java source files may not be retained unless `keepgenerated` is enabled; classes and cached state follow lifecycle rules.

After deploying a new WAR, if JSP errors occur on only one node, check:

- Whether artifact checksums across nodes match the expected release.
- Whether Tomcat redeployed the Context and created a fresh classloader.
- Whether `WEB-INF` read permissions and `work`/`temp` write permissions are appropriate.
- Whether taglib/JSP API dependencies in `WEB-INF/lib` are duplicated or missing.
- Whether compiler errors, missing Java runtime/toolchain, or incompatible generated classes exist.

Do not delete the entire `work` directory of a live instance serving requests as a first resort. It holds container-managed cache and artifacts; cleanup requires targeting the exact Context at the right time, with a restart plan and rollback capability. Find the root cause in Jasper logs before clearing caches.

One instance with multiple Contexts maintains separate classloaders and application caches. Placing JARs in `$CATALINA_BASE/lib` or `$CATALINA_HOME/lib` has a broader scope than `WEB-INF/lib` and affects multiple apps; avoid turning a single-app taglib problem into an instance-wide change without good reason.

## 25. Diagnosing Common JSP/EL/Taglib Errors

| Symptom / Log | Likely Cause | Diagnostic Step |
|---|---|---|
| `The absolute uri ... cannot be resolved` | Missing TLD/JSTL implementation, wrong generation URI, JAR skipped by scan | Inspect WAR `WEB-INF/lib`, TLDs, and `tldSkip` |
| `ClassNotFoundException: javax.servlet.jsp...` | Legacy taglib/handler running on Jakarta container | Select corresponding Jakarta version and rebuild |
| `ClassNotFoundException: jakarta.servlet.jsp...` | Jakarta artifact running on `javax` Tomcat or missing JSP API | Check Tomcat branch, Java runtime, and dependencies |
| `NoSuchMethodError` or `ClassCastException` | Duplicate or incompatible API/JAR versions | Inspect dependency tree, `WEB-INF/lib`, and classloader |
| `Unable to compile class for JSP` | Bad JSP syntax, generated Java error, missing dependency | Read root cause and line in `JasperException` |
| EL renders empty despite object having data | Wrong scope, missing getter, or wrong Map key | Check request attributes and property names |
| JSP directly accessible when it should go through Controller | JSP placed outside `WEB-INF` or overly broad mapping | Move view into `WEB-INF` and verify authorization |
| Vietnamese encoding garbled | Inconsistent file encoding, `pageEncoding`, charset | Verify UTF-8 in source and response |
| First JSP hit very slow | Jasper translating/compiling or scanning taglibs | Measure cold/warm requests and compile logs |
| Stale page after redeploy | Request hitting old node, Context not reloaded, or `work` cache issue | Check build ID, proxy routing, deploy logs |
| XSS when printing EL | Printing raw EL or escaping in wrong context | Use contextual encoding and audit templates |
| JSP taglib fails on one node | WAR/dependency or `JarScanner` config skewed across nodes | Compare checksums and configs per instance |

Investigation should follow **URL/Context → Servlet/forward → JSP path → Jasper compile log → EL scope → TLD/tag handler → classloader/dependency**. Do not rush to upgrade JSTL versions when the real issue is the Controller omitting a request attribute, and do not modify EL when the WAR is simply missing the taglib implementation.

## 26. Hands-On Exercise: Verifying JSP and Taglibs on Tomcat

A controlled exercise on staging:

1. Select the Tomcat branch and Java runtime; verify whether the application uses the `jakarta` or `javax` namespace.
2. Build a WAR with Servlet `/products`, JSP `/WEB-INF/views/products.jsp`, and generation-matched Tags dependencies.
3. Build and run `jar tf` to confirm the WAR contains the Servlet class, JSP, and proper taglib JARs.
4. Deploy the WAR as Context `/shop`; check Catalina/Jasper logs for compilation or TLD errors.
5. Request `/shop/products`; verify the Servlet forwards and the JSP renders the list correctly.
6. Supply input containing `<`, `>`, `&`, or quotes in parameters/request attributes to verify HTML escaping in text output.
7. Time the first request and subsequent requests to compare JSP compilation cost.
8. Temporarily change/remove the taglib JAR **only in the test environment** to observe URI/TLD errors, then restore the valid artifact.
9. Try opening `/shop/WEB-INF/views/products.jsp` directly and verify the resource is not served publicly.
10. Observe results on the target node without ignoring cache/proxy effects.

Illustrative artifact and HTTP verification commands:

~~~bash
jar tf target/shop-web-1.0.0.war \
    | grep -E '(WEB-INF/views|WEB-INF/lib|ProductsServlet.class)'

curl -i http://127.0.0.1:8080/shop/products
curl -i http://127.0.0.1:8080/shop/WEB-INF/views/products.jsp
~~~

The HTTP commands are valid only when the context path is indeed `/shop` and the Connector listens on port 8080. When accessing through a reverse proxy, use the appropriate URL/Host and compare with direct backend access.

## 27. Production Release Checklist for JSP Applications

**Packaging and Compatibility**

- Select matching Tomcat, Java, Servlet API, Pages/JSP API, and EL API versions.
- Confirm all tag handlers/custom functions consistently use `javax` or `jakarta`.
- Package matching-generation Jakarta Tags/JSTL API and implementation when needed at runtime.
- Do not bundle duplicate JSP/EL APIs/implementations already supplied by Tomcat.
- Inspect the final WAR, transitive dependencies, TLDs, and taglib URIs.

**View Design and Security**

- Keep JSP primarily for rendering data; keep business logic in Servlets/Controllers.
- Store internal-only JSPs under `WEB-INF`.
- Prefer EL and taglibs over scriptlets.
- Escape output according to context; do not treat EL as automatically XSS-safe.
- Never allow users to upload JSPs into executable directories.
- Never display stack traces, cookies, session IDs, or secrets in error JSPs.

**Operations and Performance**

- Audit `JarScanner`/TLD scanning before adding skip lists.
- Measure cold/warm JSP timings, Jasper logs, and translation/compile errors.
- Ensure `CATALINA_BASE/work`, `temp`, and deployment directories have appropriate permissions.
- Test all critical JSPs, especially rarely accessed screens.
- Use health/readiness checks, build identifiers, and rolling deployments on multi-node setups.
- Monitor JSP errors after every dependency change or Tomcat upgrade.

## 28. Conclusion

A JSP is a Servlet generated and executed by Jasper to produce responses; EL accesses data across scopes, while tag libraries package reusable presentation components. These layers are tightly coupled to classloaders, metadata/TLD scanning, and dependencies packaged inside the WAR.

The two most important principles are **proper separation of roles** (Servlets handle logic, JSP renders with escaping) and **matching dependency generations** (Tomcat, Servlet/JSP/EL, JSTL/Jakarta Tags, and `javax`/`jakarta` all aligned). Controlling the WAR, TLDs, taglib URIs, and Jasper compilation process will minimize post-deploy JSP errors, lower security risk, and provide more predictable response times for Java web applications running on Tomcat.
