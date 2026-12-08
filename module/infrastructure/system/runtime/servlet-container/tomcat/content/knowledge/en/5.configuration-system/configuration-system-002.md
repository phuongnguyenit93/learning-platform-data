# context.xml and Web Application Configuration

In Apache Tomcat, web application configuration is divided into multiple layers. Some settings belong to the entire server or Host, some belong to individual applications, and some are declared in the Servlet specification to describe servlets, filters, listeners, and the application's own web components.

Two files that are often confused are **context.xml** and **WEB-INF/web.xml**:

- **context.xml** is a Tomcat-specific descriptor. It configures how Tomcat deploys and provides resources to a web application, such as JNDI DataSources, Environment Entries, session managers, or Context settings.
- **WEB-INF/web.xml** is the deployment descriptor according to the Servlet/Jakarta Servlet specification. It describes web components and processing rules of the application, such as servlet mappings, filters, listeners, context parameters, sessions, and security constraints.

An application can use both. Tomcat reads the Context configuration to build the deployment environment while combining `web.xml` with annotations and web fragments to build the effective web configuration. Placing the right configuration in the right layer makes applications easier to package, deploy, and operate across environments.

## 1. Overview of Configuration Layers

A Tomcat instance typically has multiple configuration sources:

| Location | Scope | Typical contents |
|---|---|---|
| CATALINA_BASE/conf/server.xml | Server, Service, Engine, Host, and Connector | Ports, bind addresses, TLS Connectors, Host, GlobalNamingResources |
| CATALINA_BASE/conf/context.xml | Default for Contexts | Shared Context settings, default resources or watched resources |
| CATALINA_BASE/conf/[engine]/[host]/[app].xml | A specific application on a Host | External Context descriptor, JNDI resources, and custom deployment settings |
| META-INF/context.xml inside the application | Packaged application | Context descriptor bundled with a WAR or app directory, if Host allows deployment |
| WEB-INF/web.xml | A single web application | Servlets, filters, listeners, mappings, context parameters, sessions, and security constraints |
| META-INF/web-fragment.xml inside a JAR in WEB-INF/lib | Web configuration provided by a library | Servlets/filters/listeners and metadata declared by the library |

The paths above use CATALINA_BASE, which is the configuration and data directory of the running instance. If CATALINA_HOME and CATALINA_BASE are the same in a simple setup, the corresponding paths reside under the same directory. When separating multiple instances, each CATALINA_BASE can have its own Context configuration while sharing the same binary distribution.

~~~mermaid
flowchart TD
    S[Tomcat instance] --> G[server.xml]
    S --> D[conf/context.xml]
    S --> H[Host configuration]
    H --> X[External app Context descriptor]
    H --> M[META-INF/context.xml]
    A[Web application] --> W[WEB-INF/web.xml]
    A --> F[web-fragment.xml]
    A --> N[Servlet annotations]
    G --> C[Connector / Engine / Host]
    D --> C
    X --> C
    M --> C
    W --> R[Effective Servlet configuration]
    F --> R
    N --> R
    C --> R
~~~

The diagram illustrates the configuration sources and where they take effect. The sources do not share the same purpose, and not every file overrides another. Tomcat applies Context deployment rules; the Servlet container constructs the effective web configuration from deployment descriptors, web fragments, and annotations as defined by the Servlet version.

## 2. What Is a Context?

In Tomcat, a **Context** represents a web application deployed inside a Host. The Context manages the application's path, application resources, classloader, session manager, naming environment, and deployment lifecycle.

For example, a Host can contain these applications:

| Context path | Application |
|---|---|
| / | ROOT application |
| /orders | Order management system |
| /admin | Administration interface |
| /reports | Reporting service |

When a request arrives at a Host, Tomcat selects the Context matching the context path and then continues mapping the URL to a servlet. The context path is part of the external application URL; it is not a Java package name or a servlet name.

A Context typically has its own descriptor. The root element of the descriptor is the `Context` element, inside which Tomcat-supported attributes and child elements can be declared. Not every element inside Context is part of the Jakarta Servlet standard; many settings are Tomcat-specific.

## 3. Where to Place context.xml

Tomcat supports several locations for Context descriptors. Choose the location based on the desired scope and packaging approach.

### 3.1. Default Configuration for All Applications

File:

~~~text
$CATALINA_BASE/conf/context.xml
~~~

This is the default Context configuration applied to web applications in the instance, unless overridden by more specific settings. It is suited for common settings genuinely needed by every application, such as a default watched resource or a uniform Context policy.

Do not place application-specific DataSources or secrets in this default file. Every application can inherit the shared configuration, making resource scope and access control difficult to manage.

### 3.2. External Descriptor for Each Application

Tomcat supports Context descriptors in the Host's configuration directory:

~~~text
$CATALINA_BASE/conf/<engine>/<host>/<app>.xml
~~~

For example, with Engine named `Catalina` and Host `localhost`:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

The filename usually determines the context path. For example, `orders.xml` corresponds to `/orders`, while `ROOT.xml` corresponds to the root context `/`. Special filename rules and parallel deployment should be checked against the documentation for your exact version.

This location is useful when separating operational configuration from the application artifact. The WAR can remain unchanged across environments while the external descriptor supplies the JDBC URL, JNDI name, or data paths suitable for each environment.

### 3.3. Descriptor Packaged Inside the Application

An application can contain:

~~~text
myapp/
  META-INF/
    context.xml
  WEB-INF/
    web.xml
    classes/
    lib/
~~~

When packaged as a WAR, `META-INF/context.xml` sits at the root level of the archive. A Tomcat Host has deployment attributes such as `deployXML` that determine whether packaged Context descriptors are read. This policy should be checked in the environment's Host configuration.

A descriptor bundled with the application helps the development team describe required Tomcat settings alongside the artifact. However, if you want to keep environment information and secrets outside the WAR, use an external descriptor in `CATALINA_BASE/conf` and manage its access permissions separately.

If a corresponding external descriptor exists in the Host configuration directory, Tomcat prioritizes the external descriptor over the packaged descriptor according to its deployment rules. Behavior around copying or saving the packaged descriptor into the configuration directory also depends on deployment attributes such as `copyXML` and the Tomcat version.

### 3.4. Declaring Context in server.xml

Tomcat allows declaring a `Context` element inside a `Host` in `server.xml`, but this approach is generally discouraged for normal application deployments. `server.xml` is the core server configuration; an XML or Context error can cause startup issues, and deploying/undeploying applications becomes less flexible.

Prefer external descriptors in `CATALINA_BASE/conf/[engine]/[host]/` or `META-INF/context.xml` when Host policy permits. Only place Context inside `server.xml` when there is a clear operational reason and you understand the deployment impact.

### 3.5. Do Not Set path Arbitrarily in Descriptors

For standalone Context descriptor files or `META-INF/context.xml`, the context path is usually derived from the filename or deployed application name. Do not add a `path` attribute to these descriptors out of habit. The `path` attribute primarily relates to declaring Context directly in `server.xml`; improper use can cause conflicts or be ignored by Tomcat.

`docBase` should also only be declared when pointing to an application location different from what Tomcat automatically infers inside `appBase`. If the application is already deployed from a WAR or directory inside `appBase`, avoid declaring redundant `docBase` attributes.

## 4. Basic Structure of a Context Descriptor

A descriptor can be very minimal:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
~~~

The root element is `Context`. Attributes and child elements are interpreted by Tomcat when creating the web application. Common examples:

| Setting | Purpose |
|---|---|
| docBase | Specifies application location when different from default |
| reloadable | Watches class/library changes to reload the application in certain environments |
| crossContext | Allows a Context to access another Context via the ServletContext API as configured |
| WatchedResource | Declares files Tomcat watches to detect changes and reload |
| Resource | Declares JNDI resources such as a DataSource |
| Environment | Declares an Environment Entry in the naming context |
| ResourceLink | Links a global resource into the application's naming context |
| Manager | Configures the session management component |
| CookieProcessor | Configures how Tomcat handles cookies |

Attributes can vary by version and may impact performance or security. Enable features only when the application has a specific requirement.

### 4.1. reloadable and WatchedResource

`reloadable="true"` allows Tomcat to monitor changes in certain application class and library directories and automatically reload the Context. This feature is convenient during development, but scanning and reloading can introduce overhead, disrupt requests, and expose lifecycle bugs if libraries hold resources outside the container.

In production, it is generally best to package immutable artifact versions and perform controlled redeployments instead of enabling `reloadable`. `WatchedResource` can specify configuration files Tomcat should monitor; a common example is `WEB-INF/web.xml`.

### 4.2. crossContext

By default, web applications are isolated at the `ServletContext` level. `crossContext` can allow one application to obtain the `ServletContext` of another application on the same Host via the corresponding API. This is a specialized integration mechanism and should not be enabled broadly without a clear requirement.

If two applications need to exchange data, usually consider explicit APIs or messaging instead of creating direct dependencies on each other's internal Contexts. This makes deployment, scaling, and version changes more independent.

### 4.3. CookieProcessor and SameSite

Tomcat can configure the SameSite policy through `CookieProcessor` at the Context level on versions supporting this attribute:

~~~xml
<Context>
    <CookieProcessor sameSiteCookies="lax" />
</Context>
~~~

Commonly supported values include `unset`, `none`, `lax`, and `strict`; check the documentation for your exact Tomcat version. `SameSite=None` typically must be paired with `Secure` for browsers to accept cookies in cross-site contexts. Choose the policy based on the application's login, SSO, iframe, and navigation flows; setting `Strict` prematurely can break valid authentication flows.

## 5. Configuring WEB-INF/web.xml

`WEB-INF/web.xml` is the deployment descriptor belonging to the web application. It describes components according to the Servlet specification and is packaged with the WAR. This file can declare servlets, filters, listeners, URL mappings, context parameters, session timeouts, welcome files, error pages, and security constraints.

The example below uses the Jakarta Servlet 6.0 namespace and version. Use this descriptor only when the target Tomcat and application support Servlet 6.0; for other Tomcat/Servlet versions, use the corresponding schema and namespace.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Orders Application</display-name>

    <context-param>
        <param-name>feature.readOnly</param-name>
        <param-value>false</param-value>
    </context-param>

    <filter>
        <filter-name>requestIdFilter</filter-name>
        <filter-class>com.example.web.RequestIdFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>requestIdFilter</filter-name>
        <url-pattern>/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
        <dispatcher>ASYNC</dispatcher>
    </filter-mapping>

    <servlet>
        <servlet-name>healthServlet</servlet-name>
        <servlet-class>com.example.web.HealthServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>
    <servlet-mapping>
        <servlet-name>healthServlet</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
        <tracking-mode>COOKIE</tracking-mode>
    </session-config>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
~~~

This is an illustrative descriptor structure; the Java classes must exist in the application. The `secure` cookie attribute is only appropriate when the application is accessed over HTTPS according to the architecture. If TLS terminates at a reverse proxy, configure Tomcat to recognize the request's scheme/secure state via the appropriate proxy mechanism so the application generates redirects and cookies correctly.

### 5.1. Servlet and servlet-mapping

The `servlet` element declares the logical name and Servlet implementation class. `servlet-mapping` maps a URL pattern to that servlet. A servlet can have multiple URL patterns, and an application can have multiple servlets.

`load-on-startup` instructs the container to initialize the servlet at application startup rather than waiting for the first request. Numeric values determine the relative initialization order among servlets declaring this attribute. Use it only for servlets that need early initialization; heavy initialization can prolong deployment time.

### 5.2. Filter and filter-mapping

Filters run before or after a servlet to handle cross-cutting concerns such as authentication, logging, CORS, encoding, or correlation IDs. `filter-mapping` defines the URL patterns and dispatcher types to which the filter applies, such as `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, or `ASYNC`.

The declaration order of `filter-mapping` entries matters for the filter chain. When changing the order, check the impact on authentication, authorization, request wrapping, and error handling.

### 5.3. Listener

Listeners receive lifecycle events for `ServletContext`, sessions, or requests. Listeners can be declared using the `listener` element in `web.xml` or appropriate annotations. Listeners are often used to initialize and clean up application-owned resources; do not create unmanaged background threads or leave resources unreleased after the Context is undeployed.

### 5.4. context-param and init-param

`context-param` declares parameters shared across the entire web application; code can read them via `ServletContext.getInitParameter(...)`.

`init-param` resides inside a `servlet` declaration and applies only to that servlet; code reads it via `ServletConfig.getInitParameter(...)`.

Do not confuse these parameters with Tomcat Context attributes or operating system environment variables. They have different scopes and access mechanisms.

### 5.5. Session, Welcome Files, and Error Pages

`session-config` can declare session timeout and tracking modes. `cookie-config` in `web.xml` supports attributes like `HttpOnly`, `Secure`, and `max-age`. `SameSite` is not a standard attribute of `cookie-config` in `web.xml` 6.0; in Tomcat it can be configured via `CookieProcessor` depending on the version, or via application/proxy mechanisms. Do not enable `Secure` if clients actually access the application over plain HTTP; in production, use HTTPS and verify the proxy scheme.

`welcome-file-list` specifies default resources when a request targets the context root or a directory. `error-page` maps HTTP status codes or exception types to error-handling pages. Production error pages should avoid exposing stack traces, connection details, or internal data.

## 6. Relationship Between web.xml, Annotations, and web-fragment.xml

Modern applications can declare Servlet components in multiple places:

- The application's `WEB-INF/web.xml`.
- Annotations such as `@WebServlet`, `@WebFilter`, `@WebListener`.
- `META-INF/web-fragment.xml` at the root of each JAR library packaged in `WEB-INF/lib`.

The Servlet container merges these sources according to the rules of the Servlet version. When multiple fragments exist, ordering can affect configuration and mapping order. `absolute-ordering` in `web.xml` lets the application specify the order or limit which fragments are considered.

The `metadata-complete` attribute on `web-app` instructs the container to skip certain metadata discovery steps via annotations or web fragments as specified by the Servlet specification. Enabling this attribute can reduce scanning time, but it also prevents annotations or fragments from being applied as expected.

Do not use `web.xml` to duplicate every annotation unnecessarily. Choose a consistent configuration management approach and verify the order of filters, servlet mappings, listeners, and fragments when the application integrates multiple libraries.

## 7. Declaring JNDI Resources in context.xml

A common use case for a Context descriptor is declaring a `DataSource` so the application obtains database connections via JNDI. Tomcat creates the resource as configured and publishes it in the application's naming context.

The following example uses Tomcat JDBC Pool:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="com.mysql.cj.jdbc.Driver"
        url="jdbc:mysql://db.internal:3306/orders"
        username="orders_app"
        password="CHANGE_ME"
        maxActive="40"
        maxIdle="10"
        maxWait="10000"
        validationQuery="SELECT 1"
        testOnBorrow="true" />
</Context>
~~~

The values in the example are illustrative. The driver class, JDBC URL, pool factory, and pool attributes must match the database, JDBC driver, and Tomcat version in use. Do not place real passwords in the WAR or repository; in production, supply secrets via an appropriate secret management mechanism and restrict read permissions on configuration files.

### 7.1. Declaring resource-ref in web.xml

The application can describe the JNDI dependency in `web.xml`:

~~~xml
<resource-ref>
    <description>Orders database connection pool</description>
    <res-ref-name>jdbc/Orders</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

`res-ref-name` must match the resource name declared in Context. `resource-ref` describes the resource the application needs; the Context descriptor provides how Tomcat creates or links that resource.

### 7.2. Obtaining DataSource in Java

With Jakarta Servlet, the application can inject the resource using an annotation:

~~~java
import jakarta.annotation.Resource;
import javax.sql.DataSource;

public class OrderRepository {
    @Resource(lookup = "java:comp/env/jdbc/Orders")
    private DataSource dataSource;
}
~~~

Or look it up directly:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext context = new InitialContext();
DataSource dataSource =
    (DataSource) context.lookup("java:comp/env/jdbc/Orders");
~~~

`javax.sql.DataSource` remains part of the Java SE JDBC API; it did not change packages alongside the Servlet API. When using annotations, ensure the Jakarta Annotations dependency is compatible with the runtime and application build.

The JDBC driver must reside in a classloader visible to the pool factory. For container-created resources, the driver is usually placed in the `lib` directory of `CATALINA_BASE` or `CATALINA_HOME` depending on the installation model, followed by a Tomcat restart to load the library. Do not package conflicting driver versions in both the common loader and `WEB-INF/lib` without understanding classloading consequences.

### 7.3. GlobalNamingResources and ResourceLink

If multiple applications need to use a single container-managed resource, the resource can be declared at the Server level in `GlobalNamingResources` of `server.xml`, and then a `ResourceLink` is created in Context to expose the resource into each application's naming context.

Example Context descriptor:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/SharedOrders"
        global="jdbc/SharedOrders"
        type="javax.sql.DataSource" />
</Context>
~~~

`ResourceLink` only creates a link to an existing, properly configured global resource. It does not create a database pool on its own. Consider sharing scope, access permissions, lifecycle, and the impact when one application is undeployed.

## 8. Environment Entry and Tomcat Context Parameters

### 8.1. Environment Entry

The `Environment` element creates a value in the application's naming context:

~~~xml
<Context>
    <Environment
        name="feature/maintenance"
        type="java.lang.Boolean"
        value="false"
        override="false" />
</Context>
~~~

The application can look up the value via:

~~~java
Object value = new javax.naming.InitialContext()
    .lookup("java:comp/env/feature/maintenance");
Boolean maintenance = (Boolean) value;
~~~

Environment Entry is suited for scalar configuration values accessed via JNDI. Do not use it to store large configuration structures or sensitive secrets if the system has a dedicated configuration/secret management mechanism.

### 8.2. Tomcat Context Parameter

Tomcat supports the `Parameter` element in Context to inject parameters into `ServletContext`:

~~~xml
<Context>
    <Parameter
        name="feature.readOnly"
        value="false"
        override="false" />
</Context>
~~~

Application code reads it using `ServletContext.getInitParameter("feature.readOnly")`. This is a Tomcat-specific mechanism. If portability across servlet containers is required, consider declaring `context-param` in `web.xml` or using a framework-managed configuration mechanism.

## 9. Choosing Where to Place Configuration

| Requirement | Common suitable location | Reason |
|---|---|---|
| Bind address, port, and TLS Connector | server.xml | Belongs to server and network communication configuration |
| Default Context values for multiple apps | conf/context.xml | Applies at the instance level |
| Per-application JNDI DataSource | External Context descriptor in conf/[engine]/[host]/ | Separates environment configuration from WAR |
| Shared JNDI Resource | GlobalNamingResources and ResourceLink | Container manages shared resource; apps link explicitly |
| Servlet, Filter, Listener, and URL mapping | WEB-INF/web.xml or annotations | Belongs to web application config per Servlet spec |
| Shared parameters for ServletContext | context-param in web.xml or Tomcat Parameter | Choose based on portability requirements |
| Session timeout and cookie config | session-config in web.xml | Belongs to web behavior per Servlet spec |
| Application-bundled Tomcat settings | META-INF/context.xml | Travels with the artifact if deployment policy allows |

The practical rule is to place configuration in the layer that owns that responsibility. Do not put Connector configuration into `web.xml`; do not declare servlet mappings in `context.xml`; do not put database passwords into files committed to source control.

## 10. Deployment and Configuration Verification Workflow

When deploying a new application or modifying a Context descriptor, check step by step:

1. Identify the context path, Host name, and WAR/application directory artifact.
2. Choose the right Context descriptor location: external descriptor or `META-INF/context.xml`.
3. Verify well-formed XML, valid element names, and attributes supported by the Tomcat version.
4. Check JNDI resources, drivers, database URLs, accounts, and secret access permissions.
5. Check `WEB-INF/web.xml` along with annotations and web fragments to ensure servlets/filters/listeners are discovered properly.
6. Deploy the application and review Catalina/Host/Context logs for initialization, naming resource, or classloading errors.
7. Test the actual URLs, servlet mappings, health endpoint, sessions, and database connectivity.
8. Test undeploy/redeploy or restart according to procedure to ensure resources are properly closed and reopened.

### 10.1. Validating XML Before Deployment

You can use an XML parser or configuration validation tools in the CI pipeline to catch syntax errors. However, valid XML does not guarantee all attributes are supported by Tomcat or that resources can initialize successfully.

For `web.xml`, use the schema matching the Servlet/Jakarta Servlet version targeted by the application. For `context.xml`, check the Context documentation for the exact Tomcat branch because this is a container-specific descriptor.

### 10.2. Logs When a Context Fails to Start

Errors commonly appear in the Catalina log or Host log:

- Context descriptor has invalid XML or unsupported attributes.
- `docBase` does not exist or lacks read permissions.
- JNDI Resource fails to create due to missing JDBC driver or wrong factory.
- `web.xml` or web fragment is incompatible with the Servlet version.
- Servlet/filter/listener fails to load due to missing classes or conflicting dependencies.
- Application fails to release resources on reload or undeploy.

When a Context fails to start, find the first exception in the log chain rather than addressing only subsequent cascading errors. The first error usually reveals the root cause such as malformed XML, a missing class, or inability to connect to the database.

## 11. Common Configuration Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Context path is not as expected | Context descriptor name or WAR name does not match deployment rules | Check filename, Host, and context path |
| Modified META-INF/context.xml but Tomcat still uses old config | An external descriptor takes precedence or `copyXML`/`deployXML` affects deployment | Check descriptors in `CATALINA_BASE/conf` and Host attributes |
| Application cannot see JNDI DataSource | Resource name, ResourceLink, or naming scope mismatch | Compare Resource name, `resource-ref`, and `java:comp/env` lookup |
| NameNotFoundException | Resource not declared or Context has not created the naming entry | Check Context descriptor and resource initialization logs |
| ClassNotFoundException for JDBC driver | Driver is not in a classloader visible to the pool factory | Place driver in the right location and restart Tomcat |
| Servlet or Filter is not invoked | Wrong mapping, annotations not scanned, or fragment excluded by ordering | Check `web.xml`, `metadata-complete`, fragment ordering, and URL patterns |
| Application reloads continuously | `reloadable` or watched resource detects continuous changes | Check updated files, deployment pipeline, and disable `reloadable` in production if unneeded |
| Context starts but returns 500 | Servlet init or runtime dependency fails | Inspect first stack trace, resources, classloading, and application logs |

## 12. Configuration Security and Operations

Context descriptors and `web.xml` can contain important application information. Principles to follow:

- Restrict read permissions on configuration files containing usernames, passwords, or internal endpoints.
- Do not commit real secrets to repositories or package them inside WARs.
- Use a secret manager, environment variables, or the deployment platform's secret injection mechanism; pass secrets into runtime configuration only as needed.
- Declare only resources the application genuinely needs; do not share a DataSource across applications without evaluating permission boundaries and lifecycle.
- Do not enable `crossContext` or `reloadable` broadly in production without justification.
- Keep environment-specific configuration in external descriptors or deployment configuration systems so the same artifact can be promoted through dev, staging, and production.
- Manage configuration changes with version control and review workflows; protect files containing secrets via separate mechanisms.
- Verify cookie `Secure`, `HttpOnly`, `SameSite`, TLS, and proxy scheme according to the actual access path.

A broken Context descriptor can prevent one application from deploying; an error in the default configuration or `server.xml` can affect multiple applications or the entire instance. Blast radius is why changes should be confined to the appropriate configuration layer.

## 13. Key Takeaways

**context.xml** describes how Tomcat creates and operates a Context: where the application is deployed, JNDI resources, Environment Entries, session managers, and container-specific settings. **WEB-INF/web.xml** describes web components according to the Servlet specification: servlets, filters, listeners, mappings, parameters, sessions, and security.

Place Connectors and server settings in `server.xml`; instance-wide Context defaults in `conf/context.xml`; application-specific Tomcat settings in external Context descriptors or `META-INF/context.xml`; and Servlet components in `WEB-INF/web.xml` or annotations. During deployment, inspect descriptors, naming resources, classloading, and startup logs to confirm the effective configuration matches the environment.
