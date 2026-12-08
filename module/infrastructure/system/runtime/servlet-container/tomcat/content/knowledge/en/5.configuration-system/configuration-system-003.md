# Default web.xml and Per-Application web.xml

Apache Tomcat uses deployment descriptors to determine how web applications are configured and deployed. Two files that must be distinguished are **Tomcat's default web.xml** at **$CATALINA_BASE/conf/web.xml** and the **application-specific web.xml** at **WEB-INF/web.xml** inside a WAR or application directory.

The default file provides baseline configuration for web applications within a Tomcat instance. The file inside `WEB-INF` describes servlets, Filters, Listeners, and policies specific to a single application. Tomcat combines these declarations with other metadata according to the rules of the Servlet specification and the running Tomcat version.

Understanding the scope of both files helps avoid altering the configuration of many applications when only one application needs a change. It also helps diagnose issues such as unmapped servlets, Filters not executing, JSPs not being processed, or applications failing to deploy due to invalid descriptors.

## 1. What Is a Deployment Descriptor?

A deployment descriptor is an XML document describing a web application's metadata for the servlet container. In the Servlet model, the main descriptor is named **web.xml** and resides in the application's **WEB-INF** directory.

A descriptor can declare:

- Display name and application-scoped initialization parameters.
- Servlets, implementation classes, initialization parameters, and servlet mappings.
- Filters, Filter classes, ordering, and applicable URL patterns.
- Listeners receiving application, session, or request lifecycle events.
- Session timeout and session cookie configuration.
- Welcome files, MIME types, and error pages.
- Security constraints, login configuration, and roles.
- Metadata handling rules such as annotations and web fragments.

Tomcat reads and validates the descriptor during startup or application deployment. If the XML is malformed, uses an incompatible namespace/version, or contains declarations incompatible with the Servlet API supported by Tomcat, the application may fail to start.

## 2. Where Are the Two web.xml Files Located?

### 2.1. Tomcat's Default File

The default file is typically located at:

~~~text
$CATALINA_BASE/conf/web.xml
~~~

If `CATALINA_BASE` is not separated, this path usually resides under `CATALINA_HOME`. This is the default descriptor shared by web applications deployed in the Tomcat instance. This file belongs to server configuration, does not live inside a WAR, and does not represent a specific context path.

### 2.2. Per-Application File

The application-specific descriptor is located at:

~~~text
orders.war
└── WEB-INF
    ├── web.xml
    ├── classes/
    └── lib/
~~~

If the application is unpacked in the `webapps` directory, the corresponding path may be:

~~~text
$CATALINA_BASE/webapps/orders/WEB-INF/web.xml
~~~

This file belongs to the Orders application. The Admin application can have its own descriptor at **webapps/admin/WEB-INF/web.xml**.

A WAR is a deployment package. When packaged, `WEB-INF/web.xml` must reside at the exact path and filename. Contents inside `WEB-INF` are not served directly as public resources to browsers.

### 2.3. Scope Comparison

| Criterion | Default web.xml | Application web.xml |
|---|---|---|
| Location | $CATALINA_BASE/conf/web.xml | WEB-INF/web.xml inside the application |
| Scope | Web applications in the Tomcat instance | A single web application |
| Managed by | Tomcat operator | Application development/packaging team |
| Purpose | Provides container baseline settings | Declares servlets, Filters, Listeners, and custom policies |
| Examples | DefaultServlet, JspServlet, default MIME mappings and welcome files | OrderServlet, AuthenticationFilter, Orders session timeout |
| Blast radius when edited | Can affect multiple applications | Primarily affects the application containing the file |

The filenames are identical, but their scopes of application differ. Verify the exact path before editing.

`web.xml` is also neither **server.xml** nor a Context descriptor. `server.xml` configures server-level components such as Server, Service, Connector, and Engine; a Context descriptor configures Tomcat-specific properties of a web application. `web.xml` focuses on Servlet-model metadata such as servlets, Filters, Listeners, and URL mappings.

## 3. What Does the Default web.xml Provide?

Tomcat ships a prebuilt `conf/web.xml`. Its exact contents vary by Tomcat branch and version because this descriptor accompanies the servlet container's default configuration.

### 3.1. DefaultServlet and Static Resources

Tomcat's `DefaultServlet` is typically declared with servlet name **default** and mapping **/**. It serves static resources in the application such as HTML, CSS, JavaScript, images, and permitted downloadable files.

An illustrative configuration snippet:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>
        org.apache.catalina.servlets.DefaultServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
~~~

This excerpt explains the meaning and is not the entire default file. The descriptor distributed with Tomcat may include additional `init-param` entries and resource protection settings.

When an application does not declare a specific servlet mapping for a path, the default mapping lets Tomcat handle static resource requests. If an application declares its own **/** servlet mapping, be aware that its servlet will take over handling the application's default path.

### 3.2. JspServlet and JSP Processing

Tomcat embeds Jasper to process JSPs. The default file typically declares the JSP handling servlet with the class:

~~~text
org.apache.jasper.servlet.JspServlet
~~~

and mappings for JSP extensions such as **\*.jsp** or **\*.jspx**.

Illustrative configuration snippet:

~~~xml
<servlet>
    <servlet-name>jsp</servlet-name>
    <servlet-class>
        org.apache.jasper.servlet.JspServlet
    </servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>jsp</servlet-name>
    <url-pattern>*.jsp</url-pattern>
    <url-pattern>*.jspx</url-pattern>
</servlet-mapping>
~~~

When a request maps to `JspServlet`, Jasper translates and compiles the JSP into a Java servlet as needed. The generated servlet still runs inside Catalina.

### 3.3. MIME Mappings and Welcome Files

The default file typically includes MIME mappings to determine the appropriate `Content-Type` for file extensions such as CSS, JavaScript, PNG, or PDF.

It may also provide a welcome file list such as **index.html** or **index.jsp**. When a request targets an application directory, the container searches for welcome files in the configured order.

If an application needs custom MIME types or custom welcome files, they can be declared in the application's own `WEB-INF/web.xml`.

### 3.4. Other Baseline Settings

Depending on the version and distribution configuration, the default file may also contain:

- Default session timeout.
- Standard Tomcat servlet and mapping declarations.
- Default init parameters for built-in servlets.
- Additional MIME mappings.
- Default welcome files.

Do not copy `conf/web.xml` from another Tomcat version into a running instance. When upgrading, inspect the default file shipped with the exact version to see what values and mappings the container provides.

## 4. What Does the Application's web.xml Declare?

`WEB-INF/web.xml` describes how a specific web application behaves. For example, the Orders application might need an authentication Filter, a resource-initializing Listener, an API-handling Servlet, a custom session timeout, and custom error pages.

### 4.1. Application Information and Parameters

Example:

~~~xml
<display-name>Orders Application</display-name>

<context-param>
    <param-name>orders.mode</param-name>
    <param-value>production</param-value>
</context-param>
~~~

**display-name** is the application's display name in compatible administration tools.

**context-param** declares a parameter at the `ServletContext` scope. The application can read the value via:

~~~java
String mode = getServletContext()
        .getInitParameter("orders.mode");
~~~

Context parameters are suitable for application-wide configuration values. Parameters specific to a single servlet should be declared in that servlet's `init-param` section.

### 4.2. Listener

Listeners receive events in the application, session, or request lifecycle according to the interface they implement.

Example:

~~~xml
<listener>
    <listener-class>
        com.example.orders.ApplicationLifecycleListener
    </listener-class>
</listener>
~~~

A listener implementing **ServletContextListener** can receive events when the application is initialized or destroyed:

~~~java
public class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(
            ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.log("Orders application initialized");
    }

    @Override
    public void contextDestroyed(
            ServletContextEvent event) {
        event.getServletContext()
                .log("Orders application stopped");
    }
}
~~~

Listeners are suitable for necessary lifecycle tasks, such as validating configuration or initializing application components. Do not use listeners to spawn unmanaged threads or hold resources that are not released when the application stops.

### 4.3. Filter and Filter Mapping

Filters perform cross-cutting processing before or after a servlet. For example, an application has an authentication Filter:

~~~xml
<filter>
    <filter-name>authenticationFilter</filter-name>
    <filter-class>
        com.example.orders.security.AuthenticationFilter
    </filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>authenticationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
</filter-mapping>
~~~

Filter mapping determines which requests pass through the Filter. It can use a URL pattern or a servlet name. Dispatcher types such as **REQUEST**, **FORWARD**, **INCLUDE**, **ERROR**, and **ASYNC** determine which dispatch types trigger the Filter.

The order of `filter-mapping` declarations in the descriptor matters for the Filter order in the chain when multiple Filters match a request. Therefore, arrange them according to processing logic—such as correlation/logging, authentication, then authorization—if that is the application's desired order.

### 4.4. Servlet and Servlet Mapping

Example declaration of an API-handling servlet:

~~~xml
<servlet>
    <servlet-name>orderServlet</servlet-name>
    <servlet-class>
        com.example.orders.web.OrderServlet
    </servlet-class>
    <init-param>
        <param-name>page-size-limit</param-name>
        <param-value>100</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
    <async-supported>true</async-supported>
</servlet>

<servlet-mapping>
    <servlet-name>orderServlet</servlet-name>
    <url-pattern>/api/orders/*</url-pattern>
</servlet-mapping>
~~~

Elements to understand:

- **servlet-name** is the identifier used to link the servlet with `servlet-mapping`.
- **servlet-class** is the servlet implementation class.
- **init-param** is an initialization parameter specific to the servlet.
- **load-on-startup** instructs the container to initialize the servlet at application startup; the numeric value determines relative order among early-initialized servlets.
- **async-supported** indicates whether the servlet supports asynchronous processing per the Servlet API.
- **servlet-mapping** binds a URL pattern to the servlet.

Declaring a servlet in `web.xml` does not mean every request goes to that servlet. The URL must match the mapping according to the rules of the Servlet specification.

### 4.5. Session, Cookies, and Timeout

An application can configure its own session timeout:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

**session-timeout** is measured in minutes. A value of **30** specifies the maximum inactivity period before the session expires under the container's mechanism.

**http-only** restricts browser-side JavaScript from reading the session cookie. **secure** requires the cookie to be sent only over a secure connection. When enabling `secure`, ensure the application is actually accessed over HTTPS or Tomcat properly recognizes the scheme/secure state behind a reverse proxy.

Session timeout is not the maximum duration of a single request. It relates to session inactivity duration.

### 4.6. Error Pages and Welcome Files

An application can declare custom error pages:

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/errors/not-found.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Exception</exception-type>
    <location>/errors/internal-error.jsp</location>
</error-page>
~~~

Error pages can be selected by HTTP status code or exception type. Error pages should avoid exposing stack traces, system details, or sensitive data to clients.

Welcome files can also be configured as needed:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
~~~

Tomcat uses the welcome file list when a request targets a directory instead of a specific resource.

## 5. How Tomcat Merges the Default Descriptor and Application Descriptor

When deploying an application, Tomcat reads the container's default configuration and the application's descriptor, then combines them with other metadata permitted by the Servlet specification.

This can be visualized conceptually in the following order:

~~~mermaid
flowchart TB
    Default["$CATALINA_BASE/conf/web.xml<br/>Default descriptor"]
    App["WEB-INF/web.xml<br/>Application descriptor"]
    Fragments["web-fragment.xml<br/>inside libraries"]
    Annotations["Servlet annotations<br/>if processing is enabled"]
    Merge["Metadata merging process<br/>per Servlet specification"]
    Effective["Effective deployment configuration"]
    Runtime["Tomcat creates Context, Servlets,<br/>Filters, Listeners, and mappings"]

    Default --> Merge
    App --> Merge
    Fragments --> Merge
    Annotations --> Merge
    Merge --> Effective
    Effective --> Runtime
~~~

This is a conceptual diagram, not a guarantee that all metadata sources are always processed identically across all versions. Processing of fragments and annotations depends on the Servlet version, descriptor, fragment ordering, and container scanning configuration.

Key principles to remember:

1. The default descriptor provides baseline configuration for applications.
2. The descriptor in `WEB-INF` describes application-specific configuration and can alter default settings within the bounds permitted by merging rules.
3. Declarations sharing the same identifier, URL pattern, or metadata type have specific merging and conflict rules. Do not assume every XML element is overridden in the same way.
4. **web-fragment.xml** in JAR libraries and annotations can contribute metadata if the application/descriptor allows the container to process them.
5. If conflicting or invalid declarations exist, deployment may fail rather than arbitrarily picking one value.

When determining the effective configuration, check the default descriptor of the exact Tomcat version, `WEB-INF/web.xml`, fragments inside libraries, and deployment logs. Do not inspect just one file and assume the entire final configuration.

## 6. How Do web-fragment.xml and Annotations Relate?

Since Servlet 3.0, applications have additional ways to declare metadata alongside `web.xml`.

### 6.1. Annotations

A servlet can be declared with an annotation:

~~~java
@WebServlet(
    name = "healthServlet",
    urlPatterns = "/health"
)
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.setContentType("text/plain");
        response.getWriter().println("OK");
    }
}
~~~

Filters and Listeners also have corresponding annotations such as **@WebFilter** and **@WebListener**.

Annotations help reduce XML for small applications or simple setups. For applications requiring strict control over Filter order, complex mappings, or centralized configuration, `web.xml` remains useful.

### 6.2. web-fragment.xml

A web library can package a descriptor at:

~~~text
some-library.jar
└── META-INF
    └── web-fragment.xml
~~~

Fragments allow a library to declare servlets, Filters, Listeners, or required metadata without forcing the application to duplicate all configuration in `web.xml`.

If multiple libraries provide fragments, processing order can affect the merged result. Applications can control ordering via Servlet specification ordering mechanisms, such as the **absolute-ordering** element in `web.xml`.

### 6.3. metadata-complete

The **metadata-complete** attribute on the root `web-app` element indicates that the descriptor provides complete metadata as defined by the Servlet specification. When set to **true**, the container skips metadata sources mandated by the specification, including scanning corresponding annotations and web fragments.

Example:

~~~xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0"
    metadata-complete="true">
    <!-- Declarations are described directly in the descriptor -->
</web-app>
~~~

Do not enable **metadata-complete="true"** just to "optimize startup" if the application still relies on **@WebServlet**, **@WebFilter**, **@WebListener**, or web fragments. Components declared through those skipped mechanisms may not appear in the effective configuration.

## 7. Choosing the Right Namespace and Version for Tomcat

The descriptor must be compatible with the Servlet API supported by the Tomcat version.

Illustrative examples:

| Tomcat branch | Servlet API | Java namespace |
|---|---|---|
| Tomcat 9 | Servlet 4.0 | javax.servlet |
| Tomcat 10.1 | Servlet 6.0 | jakarta.servlet |
| Tomcat 11 | Servlet 6.1 | jakarta.servlet |

Example `web.xml` for an application on Tomcat 10.1 using the Jakarta EE namespace:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Orders Application</display-name>

</web-app>
~~~

Applications targeting Tomcat 9 use descriptors and APIs from the corresponding Java EE generation, such as Servlet 4.0 with XML namespace **http://xmlns.jcp.org/xml/ns/javaee** and Java classes **javax.servlet.***.

When migrating from Tomcat 9 to Tomcat 10+, do not just change the namespace in `web.xml`. Source code, dependencies, Filters, Listeners, Servlets, and integrated libraries must also be compatible with **jakarta.servlet.***. Do not mix **javax.servlet** and **jakarta.servlet** APIs within the same application as if they were directly interchangeable.

## 8. Complete web.xml Example for the Orders Application

The following example uses Servlet 6.0 and the Jakarta EE namespace, suitable as a template for applications targeting Tomcat 10.1. Java classes must exist in the application or packaged libraries and implement the corresponding interfaces.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Orders Application</display-name>

    <context-param>
        <param-name>orders.mode</param-name>
        <param-value>production</param-value>
    </context-param>

    <listener>
        <listener-class>
            com.example.orders.ApplicationLifecycleListener
        </listener-class>
    </listener>

    <filter>
        <filter-name>authenticationFilter</filter-name>
        <filter-class>
            com.example.orders.security.AuthenticationFilter
        </filter-class>
        <async-supported>true</async-supported>
    </filter>

    <filter-mapping>
        <filter-name>authenticationFilter</filter-name>
        <url-pattern>/api/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
    </filter-mapping>

    <servlet>
        <servlet-name>orderServlet</servlet-name>
        <servlet-class>
            com.example.orders.web.OrderServlet
        </servlet-class>
        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>

    <servlet-mapping>
        <servlet-name>orderServlet</servlet-name>
        <url-pattern>/api/orders/*</url-pattern>
    </servlet-mapping>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
    </session-config>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

    <error-page>
        <error-code>404</error-code>
        <location>/errors/not-found.jsp</location>
    </error-page>

</web-app>
~~~

This example shows typical declarations in an application. Before going to production, add security, CORS, error handling, and resource declarations matching real requirements. Specifically, enable the `secure` cookie flag when the application is accessed over HTTPS and Tomcat properly detects the secure connection.

## 9. Procedure for Reading and Verifying web.xml Configuration

When an application fails to deploy properly, inspect in order:

1. Identify which `CATALINA_BASE` Tomcat is running with.
2. Read `conf/web.xml` belonging to the right `CATALINA_BASE` and Tomcat version.
3. Open the WAR or application directory and confirm the file is located at `WEB-INF/web.xml`.
4. Check namespace, version, schema, and XML structure.
5. Verify declared `servlet-name`, `filter-name`, and class names match the packaged artifact.
6. Check URL patterns and Filter mapping order.
7. Check `metadata-complete`, web fragments, and annotations if declared components do not appear.
8. Read deployment logs for parse errors, class loading issues, duplicate mappings, or missing dependencies.
9. Send test requests to the right Host, context path, and URL pattern.
10. Verify the response, access log, and application log match the expected path.

Do not edit `conf/web.xml` to fix an issue specific to one application without assessing its impact on other applications. If a setting is only for Orders, put it in Orders' descriptor.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | Verification step |
|---|---|---|
| Application fails to deploy | Malformed XML, incompatible schema/version | Read `ContextConfig` logs and validate descriptor |
| Servlet is not invoked | Missing or incorrect servlet mapping | Check `servlet-name`, URL pattern, and request URI |
| Static files return 404 | `DefaultServlet` mapping changed or wrong resource path | Check default mapping, app mapping, and file location |
| JSPs are not processed | `JspServlet` mapping or JSP support not working | Check default `web.xml`, Jasper, and JSP compilation logs |
| Filter does not run | Filter mapping does not match URL or dispatcher type | Check `filter-name`, URL pattern, dispatcher, and ordering |
| Annotations have no effect | `metadata-complete` or metadata scanning configuration | Check `web.xml` and `web-fragment` |
| Session timeout differs from expected | Effective `session-config` differs from expectation | Check descriptor and whether app calls `setMaxInactiveInterval` |
| Wrong MIME type | Missing or altered MIME mapping | Check default and application MIME mappings |
| Welcome page does not appear | Welcome file missing or misconfigured | Check `welcome-file-list` and actual resources |
| ClassNotFoundException error | Class name in descriptor is wrong or dependency not packaged | Check `WEB-INF/classes`, `WEB-INF/lib`, and class loading logs |
| Filter/Servlet fails initialization | Constructor, `init`, or dependency fails | Check stack trace and `init-param` |
| Errors using javax/jakarta | Application and Tomcat do not share the same Servlet API generation | Check imports, dependencies, and descriptor namespace/version |

Some errors only surface during deployment because Tomcat must parse descriptors and initialize components before serving requests. Therefore, check startup/deploy logs even when the symptom observed in the browser is only a 404 or 500.

## 11. Practice: Configuring a Single Application Separately

Suppose Tomcat has two applications:

- Orders runs at context path **/orders**.
- Admin runs at context path **/admin**.

Both use Tomcat's default file, but each application has its own descriptor.

Requirements:

- Orders needs `AuthenticationFilter` applied to **/api/***, a 30-minute session timeout, and welcome file **index.html**.
- Admin needs a 10-minute session timeout and a custom 403 error page.
- Both applications continue using Tomcat's default static resource and JSP handling unless overridden.

You can organize them as:

~~~text
$CATALINA_BASE/
└── conf/
    └── web.xml

webapps/
├── orders/
│   └── WEB-INF/
│       └── web.xml
└── admin/
    └── WEB-INF/
        └── web.xml
~~~

In **orders/WEB-INF/web.xml**, declare Orders' Filter, session timeout, and welcome file.

In **admin/WEB-INF/web.xml**, declare Admin's session timeout and error page.

There is no need to duplicate the entire default file into each application. Each descriptor should contain only the declarations that the application actually needs to manage.

After deployment, verify:

- Requests to **/orders/** and **/admin/** select the right Context.
- Requests to **/orders/api/...** pass through `AuthenticationFilter`.
- Requests to **/admin/...** do not accidentally have Orders' Filter applied.
- Sessions of the two applications have the required timeouts.
- Static resources and JSPs are still handled per default configuration if mappings were not altered by the applications.
- Admin's error page applies only to Admin.

## 12. Safe Operational Principles

When managing the two descriptor levels, maintain these principles:

- Keep the original **conf/web.xml** matching the Tomcat version and document any custom modifications.
- Use **WEB-INF/web.xml** for configuration belonging strictly to a single application.
- Manage `web.xml` in source control alongside application source code or artifacts.
- Validate descriptors in the build pipeline before producing the WAR.
- Inspect the actual artifact to ensure `WEB-INF/web.xml` is packaged.
- Do not declare duplicate `servlet-name`, `filter-name`, or conflicting mappings.
- Choose the schema/version matching the target Tomcat's Servlet API.
- Do not enable `metadata-complete` if the application still relies on annotations or web fragments.
- Do not put sensitive information like database passwords in descriptors when JNDI or a proper secret/configuration mechanism can be used instead.
- After editing a descriptor, redeploy or reload the application using a controlled procedure and read logs to confirm the configuration was loaded.

The default `web.xml` is Tomcat's shared configuration baseline; `web.xml` inside `WEB-INF` describes the specific behavior of each application. By understanding the scopes and how the two metadata sources merge, operators can manage servlets, Filters, Listeners, mappings, sessions, and error handling without unintentionally altering other applications on the same server.
