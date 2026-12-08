# Order of Applying Configuration Across Server and Application Scopes

## 1. Why Must Configuration Scopes Be Understood?

Tomcat has multiple configuration layers because a single process can serve multiple Connectors, virtual hosts, and web applications. Some settings apply to the entire JVM or server; some apply only to a Connector, Host, or Context; others belong exclusively to the Java application. When the same setting is placed in multiple locations, the outcome depends on the configuration type and the merging rules of that component.

For example, `maxThreads` is the processing thread limit of a Connector or Executor, whereas `session-timeout` in `WEB-INF/web.xml` is the session configuration of a single web application. Putting `session-timeout` in `server.xml` does not turn it into a session configuration for all applications; the two settings belong to different layers.

The goal when designing configuration is to know clearly:

- Who owns the setting: JVM, Tomcat Server, Connector, Host, Context, or application?
- Is the setting read at JVM startup, Tomcat startup, application deployment, or per request?
- When multiple sources exist, are they inherited, merged, overridden, or is only one source selected?
- Does changing it require restarting the JVM, reloading the Context, or only updating application configuration?

There is no single override order applying to all configuration files. Distinguish Tomcat's configuration layers from the separate configuration mechanisms used by the Java application.

## 2. Tomcat's Configuration Scope Tree

Scopes can be visualized from broadest to narrowest as follows:

```text
JVM / process environment
└── Tomcat Server (CATALINA_BASE/conf)
    └── Service
        ├── Connector (HTTP, HTTPS, AJP...)
        └── Engine
            └── Host
                └── Context (one web application)
                    ├── Servlet / Filter / Listener
                    └── Application-specific configuration
```

| Scope | Typical configuration sources | Example settings |
|---|---|---|
| JVM and process | Environment, `setenv.sh`/`setenv.bat`, Java flags, system properties | Heap, GC, encoding, truststore, JVM logging, system properties |
| Tomcat Server | `conf/server.xml`, `conf/catalina.properties`, `conf/logging.properties` | Server, Service, GlobalNamingResources, shared classloaders, Tomcat logging |
| Connector | `Connector` element in `server.xml` | Port, bind address, TLS, timeouts, maxConnections, protocol |
| Engine | `Engine` element in `server.xml` | defaultHost, Engine-level Realm/Valve |
| Host | `Host` element, HostConfig, and Host configuration directory | Domain name, Alias, appBase, deploy policy, per-Host access log |
| Context | Context descriptor and Context configuration | docBase, Resource, session manager, Loader, Valve, context cookie/session |
| Web application | `WEB-INF/web.xml`, `web-fragment.xml`, annotations, and startup code | Servlet, Filter, Listener, security constraints, session timeout |
| Application logic | Properties/YAML files, environment, secret store, or app-integrated config service | Service URLs, feature flags, business configuration |

This is a scope map for finding the right configuration location. It does not mean every upper-layer value automatically cascades downward and can be overridden by lower layers. For instance, an application cannot use `web.xml` to change a Connector's listening port; a Context cannot resize the JVM heap on its own.

## 3. JVM and Process Configuration

Before Tomcat reads `server.xml`, the JVM has already been launched with a specific environment and set of flags. Common values include:

- `CATALINA_HOME`: Tomcat installation directory.
- `CATALINA_BASE`: instance configuration and data directory.
- `JAVA_HOME` or `JRE_HOME`: Java runtime location used by scripts.
- `CATALINA_OPTS` and `JAVA_OPTS`: JVM flags accepted by Tomcat scripts.
- System properties passed via `-Dname=value`, such as `-Duser.timezone=UTC`.

Example `setenv.sh` in `CATALINA_BASE/bin`:

```bash
#!/bin/sh
CATALINA_OPTS="${CATALINA_OPTS} -Xms512m -Xmx2g -Duser.timezone=UTC"
export CATALINA_OPTS
```

On Windows, `setenv.bat` in the base `bin` directory can be used:

```bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx2g -Duser.timezone=UTC"
```

`CATALINA_OPTS` is specifically for the JVM running Tomcat; `JAVA_OPTS` is used by scripts for more Java commands, including administrative commands. Pick the variable fitting the purpose and avoid duplicating the same flags across the service manager, `setenv`, and shell environment.

A system property can be read by Tomcat or an application, but not every system property is a Tomcat setting. For instance, `-Dapp.mode=production` is only meaningful if the application or a library actually reads that property. Tomcat does not automatically interpret an arbitrary property and turn it into business configuration.

JVM values are fixed when the process starts. Changing heap or system properties usually requires restarting the JVM; reloading a Context cannot resize the heap of a running process. With multiple Tomcat instances, each process can receive its own JVM options via its service or corresponding `CATALINA_BASE/bin/setenv`.

## 4. server.xml and Server Scope

`$CATALINA_BASE/conf/server.xml` is the primary configuration for building Catalina's component tree. This file declares `Server`, `Service`, `Connector`, `Engine`, `Host`, and several server-level resources.

Abbreviated example:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <GlobalNamingResources>
        <Resource
            name="shared/Directory"
            auth="Container"
            type="javax.sql.DataSource"
            factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://db.internal:5432/shared"
            username="tomcat_app"
            password="${db.password}" />
    </GlobalNamingResources>

    <Service name="Catalina">
        <Connector port="8080"
                   protocol="org.apache.coyote.http11.Http11NioProtocol" />
        <Engine name="Catalina" defaultHost="app.example.com">
            <Host name="app.example.com" appBase="webapps" />
        </Engine>
    </Service>
</Server>
```

This is a structural example illustrating scope, not a complete configuration to copy verbatim. The `${db.password}` placeholder only works when property replacement is properly configured and the property is supplied securely; real passwords should not be written into `server.xml` in a repository.

Server/Service/Connector-level settings affect multiple applications passing through the same component. For example, changing a Connector port impacts every Host and Context receiving requests on that Connector. Changing `defaultHost` affects how the Engine routes requests not matching any Host name. That is why shared settings must be centrally managed and modified in a controlled manner.

Do not stuff all application configuration into `server.xml`. Although Tomcat permits declaring Context inside Host in some setups, managing Context via separate descriptors is usually clearer and aligns better with automatic deploy/redeploy mechanisms. `server.xml` should retain server-level components and settings genuinely needed at that scope.

## 5. Default Configuration and Per-Context Configuration

Context is the configuration boundary of a single web application. Tomcat supports layered Context descriptors for setting defaults across all applications, defaults for a Host, and settings specific to one application.

Common locations:

| Location | Scope |
|---|---|
| `$CATALINA_BASE/conf/context.xml` | Default Context configuration applied to applications in the instance. |
| `$CATALINA_BASE/conf/<engine>/<host>/context.xml.default` | Default Context configuration for applications belonging to the corresponding Host. |
| `$CATALINA_BASE/conf/<engine>/<host>/<context>.xml` | External Context descriptor for a specific application. |
| `META-INF/context.xml` inside the application | Context descriptor packaged with the application; acceptance depends on deployment settings like `deployXML`. |

For example, if Engine is `Catalina`, Host is `app.example.com`, and Context is `/orders`, the external descriptor typically sits at:

```text
$CATALINA_BASE/conf/Catalina/app.example.com/orders.xml
```

Tomcat applies the instance-wide default configuration, the Host default configuration, and Context-specific configuration according to its Context loading mechanism. Per-application configuration tunes a specific app relative to defaults. When an external Context descriptor exists for an application, it takes precedence over the `META-INF/context.xml` descriptor packaged inside the application. Deployment details also depend on the version and `deployXML` policy; consult the documentation for the exact version running.

For example, default configuration in `conf/context.xml` might set a shared Valve or resource policy. A special application might have its own descriptor configuring `docBase`, `Resources`, or `Manager`. Place shared values in the default layer only when every application can genuinely adhere to the same policy.

Do not copy an entire full Context descriptor into multiple places without understanding how Tomcat merges them. Some components are lists, some are single attributes, and some child elements have specific replacement rules. Treat the default descriptor as the baseline layer and the specific descriptor as the customization layer per Tomcat documentation, then verify the effective configuration after deployment.

## 6. web.xml, web-fragment.xml, and Annotations

Once the Context is created, Tomcat constructs the web deployment configuration from the application's descriptors and metadata. Common sources include:

- `$CATALINA_BASE/conf/web.xml`: Tomcat's default descriptor, providing baseline configuration for applications.
- `WEB-INF/web.xml`: the application's own deployment descriptor.
- `META-INF/web-fragment.xml`: descriptors of libraries inside `WEB-INF/lib`.
- Annotations such as `@WebServlet`, `@WebFilter`, `@WebListener` if annotation scanning is enabled.
- Programmatic registration via APIs in `ServletContainerInitializer`, `ServletContextListener`, or `ServletContext` during application initialization.

`conf/web.xml` provides Tomcat's default declarations. `WEB-INF/web.xml` declares the application's configuration and is merged with default settings per Servlet deployment rules. Where default values can be overridden by the application, the application descriptor expresses the custom choice. However, not every element is a simple overridable key-value pair; some declarations are merged while conflicts can prevent the application from deploying.

Example `WEB-INF/web.xml`:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <session-config>
        <session-timeout>30</session-timeout>
    </session-config>

    <servlet>
        <servlet-name>health</servlet-name>
        <servlet-class>com.example.HealthServlet</servlet-class>
    </servlet>
    <servlet-mapping>
        <servlet-name>health</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>
</web-app>
```

The example uses the Jakarta Servlet 6.0 namespace; applications running on Tomcat 9 or older Servlet APIs require the corresponding `javax` namespace/schema. Do not mix `javax.servlet` and `jakarta.servlet` in the same application because they are two distinct API namespaces.

`web-fragment.xml` files can be merged into the application's configuration. Merging order can be controlled via `<absolute-ordering>` in `web.xml` or `<ordering>` inside a fragment. Annotation scanning and fragment processing can also be affected by `metadata-complete` and deployment settings. Therefore, ordering should not be inferred merely from file locations or the order libraries appear on the classpath.

When the same servlet/filter is declared via multiple mechanisms, verify merging rules, identifiers, URL mappings, and filter ordering. Conflicting configurations can cause Tomcat to reject deployment or behave unexpectedly. Pick one primary declaration source per component for maintainability.

## 7. Global and Application-Level JNDI Resource Configuration

JNDI is a clear example of scoped configuration. Tomcat can declare shared resources in `<GlobalNamingResources>` inside `server.xml`, and let each Context reference them via `ResourceLink`. The application declares its need for the resource in `web.xml` via `resource-ref`.

Global resource declaration (simplified):

```xml
<GlobalNamingResources>
    <Resource
        name="jdbc/MainDatabase"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/main"
        username="app_user"
        password="${db.password}" />
</GlobalNamingResources>
```

Linking the resource into a Context in the Context descriptor:

```xml
<Context>
    <ResourceLink
        name="jdbc/MainDatabase"
        global="jdbc/MainDatabase"
        type="javax.sql.DataSource" />
</Context>
```

Declaring the reference in `WEB-INF/web.xml`:

```xml
<resource-ref>
    <description>Main application database</description>
    <res-ref-name>jdbc/MainDatabase</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

`GlobalNamingResources` defines the resource at the Server scope. `ResourceLink` brings that resource into the Context's JNDI namespace; `resource-ref` describes the dependency required by the application. The three parts have distinct roles, not three duplicate declarations. If each application needs different datasources, credentials, or pools, define separate Resources per Context instead of using one global resource.

Do not share a global datasource across applications if they require separate database privileges or pool policies. Shared resources reduce duplication but also widen the blast radius when changing credentials, pool sizes, or database endpoints.

## 8. Java Application Configuration Outside Tomcat Configuration

Tomcat manages the container and Servlet execution environment. Business values such as payment service endpoints, feature flags, order limits, or integration keys are usually managed by the application or framework itself.

A Spring Boot application running on embedded Tomcat may use Spring Boot's property source rules. A WAR application running on external Tomcat may read environment variables, system properties, dedicated config files, or a secret store through a framework. Precedence among those sources follows the framework/application rules, not Tomcat's Context configuration order.

For example, an application can read an endpoint from an environment variable:

```java
String paymentUrl = System.getenv("PAYMENT_SERVICE_URL");
if (paymentUrl == null || paymentUrl.isBlank()) {
    throw new IllegalStateException("PAYMENT_SERVICE_URL is required");
}
```

In this example, Tomcat merely passes the process environment to the JVM. Application code itself decides to read the variable, validate the value, and handle missing values. If multiple applications run inside the same Tomcat process, JVM-level environment variables and system properties are generally shared across Contexts; do not use them to hold different secrets per application without an appropriate isolation mechanism.

If per-application values are needed, place them in a secret/config store with service-identity access control or use the application's own configuration mechanism. Avoid writing passwords, tokens, and private keys directly into Git, configuration files readable by multiple applications, or command lines exposed via process listings.

## 9. Determining Whether a Change Needs a Reload or Restart

Not all configuration changes have the same blast radius. The following table provides a general operational guide; exact behavior depends on the component and Tomcat version:

| Change | Typical blast radius | Usually required action |
|---|---|---|
| Heap, GC, JVM system properties, Java runtime | Entire JVM | Restart the Tomcat process. |
| `server.xml` such as Connector port, protocol, Engine/Host | Server or related Service | Usually requires restarting Tomcat to rebuild component tree and sockets. |
| `catalina.properties`, shared classloaders, bootstrap logging | JVM/Tomcat process | Usually requires a restart to reload bootstrap configuration. |
| Context descriptor | Single web application | Reload/redeploy Context per deployment mechanism and relevant attributes. |
| `WEB-INF/web.xml`, libraries, or WAR | Single web application | Redeploy/reload application; check active sessions and in-flight requests. |
| Business config file read dynamically by application | Application | May not need reload if application supports refresh; otherwise restart/reload per app design. |

Reloading a Context is not the same as restarting the JVM. Reloading typically destroys and recreates application state, the classloader, and certain Context resources; in-memory sessions may be lost depending on configuration and persistence mechanisms. Restarting the JVM impacts every Host and Context in the instance. Choose the smallest action satisfying the change, while still verifying the application picked up the new value.

Do not edit `server.xml` and assume Tomcat automatically applies the configuration immediately. For many Server-level components, schedule a restart and verify the Connector bound the new port. Similarly, updating a WAR does not guarantee the application redeployed if `autoDeploy` is disabled or the deployment process did not trigger a reload.

## 10. Example: Setting Session Timeouts at Each Scope

Suppose Tomcat hosts two applications, `/shop` and `/admin`. Default session configuration can live in `conf/web.xml`, while specific values are declared per application in `WEB-INF/web.xml`:

```xml
<!-- WEB-INF/web.xml of the shop application -->
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
```

```xml
<!-- WEB-INF/web.xml of the admin application -->
<session-config>
    <session-timeout>15</session-timeout>
</session-config>
```

The timeout value in the descriptor is measured in minutes. The two applications can have different session policies even while running under the same Host and Connector. If omitted by the application, the container's default configuration may be used per descriptor rules. When dynamic configuration is needed, the application can use appropriate Servlet APIs during initialization, while avoiding multiple places modifying the same setting unpredictably.

This example also illustrates configuration scope: the Connector controls HTTP connections; the Context holds the application's session manager/session config; `web.xml` declares the session timeout per application. Do not use Connector `keepAliveTimeout` as a substitute for `session-timeout`.

## 11. Workflow for Tracing the Source of a Configuration Value

When a value differs from expectations, trace backward from the component consuming it:

1. Identify the exact property name and the component reading it. For instance, `maxThreads`, `session-timeout`, and `spring.datasource.url` belong to three distinct mechanisms.
2. Identify the scope: JVM, Server, Connector, Engine, Host, Context, or application.
3. List all valid sources of that property in the exact Tomcat/framework version.
4. Inspect default values, inherited settings, and application-specific settings; pay attention to each source's merge or override semantics.
5. Inspect environment variables and system properties of the actual Java process, not just the currently open terminal.
6. Check startup/deploy logs, JMX, or diagnostic endpoints to confirm the live runtime value.
7. Execute reload/redeploy/restart at the right scope and re-verify behavior.

For instance, if `/orders`'s datasource still connects to an old database, check that application's Context descriptor and `ResourceLink`, the global resource, property replacement, and credentials supplied to the process. Editing an unrelated attribute in `server.xml` or reloading a different application will not solve the root cause.

Useful sources during investigation:

- `catalina` and deployment logs to see which descriptors were loaded and which Contexts failed to deploy.
- JMX to inspect runtime attributes of Connectors, ThreadPools, Managers, or DataSource pools if supported by the component.
- Access logs and application logs to confirm which Host/Context actually handled the request.
- Process manager and process details to verify the Java executable, JVM arguments, and environment provided.

## 12. Common Errors When Organizing Multi-Layered Configuration

| Symptom | Possible cause | Resolution |
|---|---|---|
| Changed `server.xml` but port stays the same | Tomcat not restarted yet or running under a different `CATALINA_BASE`. | Confirm the process base, restart the right instance, and check sockets. |
| One application has a different session timeout than another | `WEB-INF/web.xml` or app startup code declares a custom value. | Check the descriptor and startup code of that exact Context. |
| Context ignores `ResourceLink` | Global JNDI name and local name mismatch, Resource not created, or descriptor not loaded. | Cross-check `GlobalNamingResources`, `ResourceLink`, `resource-ref`, and deploy logs. |
| Application cannot read system property | Property not passed to the right JVM or code reads wrong key. | Check the process JVM arguments and where the app accesses the property. |
| Changing `WEB-INF/web.xml` has no effect | Application not redeployed yet or file packaged in WAR differs from edited file. | Inspect the actual artifact and reload/deploy logs. |
| One change affects every application | Setting was placed at JVM, Server, Connector, or instance-wide default config. | Re-evaluate scope and move configuration down to Context/app if app-specific. |
| Two files declare the same setting with confusing results | Merge mechanics differ by descriptor type or a dynamic config source exists. | Check specific rules, remove redundant declarations, and inspect runtime values. |

Do not resolve conflicts by adding a third declaration in yet another file. First find the component actually reading the value, understand its merging rules, and remove obsolete configuration sources.

## 13. Production Configuration Management Checklist

- Document the scope of every setting: JVM, Server, Connector, Host, Context, or application.
- Maintain separate `CATALINA_BASE` per Tomcat instance and store configuration by environment.
- Put server-level settings in `server.xml` and corresponding Tomcat files; keep business configuration out of them.
- Use Context descriptors for application-scoped resources and policies.
- Use `WEB-INF/web.xml`, fragments, and annotations for Servlet components per Servlet deployment rules.
- Clearly distinguish defaults from overrides; avoid unintended duplicate declarations.
- Manage secrets using a secret store or proper protection mechanism; never commit real credentials.
- Verify `javax`/`jakarta` compatibility and descriptor schemas against the Tomcat version.
- Document which changes require Context reload, application redeploy, or JVM restart.
- After changes, verify runtime values via logs, JMX, process arguments, and real requests.
- Save version, owner, environment, and change history for configuration to enable rollback.

The order in which configuration applies in Tomcat is governed by the scope and mechanics of each component type. By cleanly separating JVM, Server, Connector, Host, Context, and Servlet/application configuration, you can place each value in the right layer, predict blast radius, and verify accurately which source is in effect.
