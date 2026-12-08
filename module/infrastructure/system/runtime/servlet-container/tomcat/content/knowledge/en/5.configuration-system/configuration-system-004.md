# catalina.properties and Container-Level Properties

## 1. Lesson Objectives

After this lesson, learners will be able to:

- Explain the role of the `catalina.properties` file in starting and operating Apache Tomcat.
- Recognize important property groups such as `common.loader`, `server.loader`, `shared.loader`, and JAR scanning configuration.
- Distinguish Catalina properties, Java system properties, environment variables, and attributes of Containers in `server.xml`.
- Understand how Tomcat performs placeholder replacement in configuration and how properties are passed into the JVM.
- Choose the right configuration scope for Engine, Host, Context, and Servlet, while avoiding placing a value at the wrong layer.
- Modify configuration in a controlled manner, verify results after startup, and troubleshoot common errors.

## 2. Configuration Layers in Tomcat

Tomcat has multiple configuration layers because each layer is responsible for a different part of the runtime. `catalina.properties` holds properties used by Catalina and Tomcat components. `server.xml` describes the server structure and configures components such as Service, Connector, Engine, and Host. Context configuration and deployment descriptors describe individual web applications. JVM system properties and environment variables supply values to the Java process or to configurations that support property replacement.

Do not treat every `key=value` setting as the same type of configuration. A property in `catalina.properties`, a JVM `-D` argument, an environment variable, and an XML attribute can have similar-looking names yet be read by different components and have different lifecycles.

~~~mermaid
flowchart TD
    ENV[Environment variables and startup options] --> JVM[JVM process]
    JVM --> SYS[Java system properties]
    FILE[catalina.properties] --> CAT[Tomcat bootstrap and Catalina properties]
    XML[server.xml] --> SERVER[Server / Service / Connector]
    SERVER --> ENGINE[Engine]
    ENGINE --> HOST[Host]
    HOST --> CONTEXT[Context / Web application]
    CONTEXT --> SERVLET[Servlet configuration]
    SYS --> XML
    CAT --> LOADER[Class loaders and Tomcat components]
~~~

The diagram illustrates the main configuration sources and where they are typically used. Property source details and precedence order may depend on the Tomcat version or extended configurations; when the same name appears in multiple sources, verify the actual value received by the component.

## 3. What Is catalina.properties?

`catalina.properties` is part of Tomcat's startup configuration. This file provides properties used by Bootstrap, Catalina, and certain foundational components. Important groups include:

- Paths and repositories used to construct classloaders.
- JAR scanning rules inside web applications.
- Properties controlling internal Tomcat behavior.
- Compatibility or package protection properties in environments/versions that still use related mechanisms.

Its typical location is:

~~~text
CATALINA_BASE/conf/catalina.properties
~~~

When `CATALINA_BASE` is not separated, `CATALINA_BASE` typically matches `CATALINA_HOME`. If deploying multiple instances from a single installation, each instance can have its own `catalina.properties` file inside its `CATALINA_BASE`.

Tomcat reads these properties during startup. Therefore, changes to this file usually require restarting the instance to take effect. Do not assume editing the file on disk automatically updates classloaders or components already created in a running process.

### 3.1. Properties File Syntax

The file uses Java properties syntax:

~~~properties
# Lines starting with a hash mark are comments
property.name=value

# Spaces around the equals sign are allowed
another.property = another-value
~~~

Property names are case-sensitive. Dots in names are typically used to group by package or function. When a value contains delimiters, backslashes, or line breaks, follow Java properties syntax. For properties accepting lists of repositories or patterns, preserve the exact format required by that property.

Do not place database passwords, tokens, private keys, or secrets in `catalina.properties`. This file is runtime configuration, not a secret vault; file read permissions and configuration management processes still need to be controlled.

## 4. Classloader Properties

One of the key tasks of `catalina.properties` is defining where Tomcat searches for classes and libraries. Tomcat has dedicated classloaders to separate JVM, container, and web application classes.

### 4.1. common.loader

`common.loader` defines the repositories for the Common ClassLoader. This is the shared library tier visible to both Tomcat components and web applications according to Tomcat's classloader model.

The default value typically includes the `lib` directories in `CATALINA_BASE` and `CATALINA_HOME` as well as JAR files directly inside them:

~~~properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
~~~

If you add a JAR to `CATALINA_BASE/lib`, that library can be shared across the instance. This is a suitable choice for libraries genuinely needed by multiple applications and Tomcat components. It is not the default location for installing every dependency of a WAR.

Placing an application-specific library in `common.loader` exposes it to other applications, creates version conflicts, or causes a single update to impact multiple applications. For application-specific dependencies, prefer packaging them in the WAR's `WEB-INF/lib`.

### 4.2. server.loader

`server.loader` defines repositories for the Server ClassLoader, if configured. This classloader is intended for Tomcat server-side classes and is not meant to supply shared libraries for web application code.

In the default configuration, `server.loader` is usually empty. When empty, Tomcat does not create a separate repository for this property and server classes are handled under the default loader structure. Only configure it separately when there is a specific deployment need and you understand the impact on Tomcat's class loading.

### 4.3. shared.loader

`shared.loader` defines repositories for the Shared ClassLoader. When configured, JARs placed here are visible to multiple web applications, though it is not meant for replacing Tomcat's internal libraries.

Example:

~~~properties
shared.loader="${catalina.base}/shared","${catalina.base}/shared/*.jar"
~~~

With this configuration, you can create a `shared` directory in `CATALINA_BASE` and place genuinely shared JARs there. Control library versions and test all dependent applications before updating a shared JAR.

### 4.4. Choosing the Right Place for JARs

| Location | Visibility scope | Suitable use cases |
|---|---|---|
| JDK/JVM | Core Java classes | APIs and runtime provided by Java |
| CATALINA_HOME/lib or CATALINA_BASE/lib via common.loader | Tomcat and web applications per Common ClassLoader model | Instance-wide shared libraries or libraries needed by Tomcat components |
| shared.loader repositories | Multiple web applications | Libraries shared across applications, centrally managed |
| WEB-INF/classes | Single web application | Application-specific classes and resources |
| WEB-INF/lib | Single web application | Application-specific dependencies packaged in the WAR |

A class is identified by both its fully qualified name and the classloader that loaded it. Two copies of a class with the same name loaded by two different classloaders can be incompatible when casting or passing across API boundaries. This is a common cause of baffling `ClassCastException`, `NoSuchMethodError`, and class linkage errors.

~~~mermaid
flowchart TD
    JVM[Java platform classes]
    COMMON[Tomcat Common ClassLoader]
    SHARED[Optional Shared ClassLoader]
    APP1[Webapp ClassLoader: shop]
    APP2[Webapp ClassLoader: admin]
    JVM --> COMMON
    COMMON --> SHARED
    SHARED --> APP1
    SHARED --> APP2
    APP1 --> W1[WEB-INF/classes and WEB-INF/lib]
    APP2 --> W2[WEB-INF/classes and WEB-INF/lib]
~~~

This is a high-level diagram for the case where a Shared ClassLoader is configured; the actual structure may also include a Server ClassLoader and vary by configuration. When `shared.loader` is empty, there is no separate Shared layer as depicted; web applications use Tomcat's default loader structure.

## 5. JAR Scanning Properties

During web application deployment and startup, Tomcat can scan JARs to discover metadata required for Servlets, web fragments, `ServletContainerInitializer`, annotations, or tag library descriptors (TLDs) used by JSPs.

Scanning too many JARs can prolong startup time. Tomcat provides JAR scan filters to specify patterns to skip or scan.

Two common properties in `catalina.properties` are:

~~~properties
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=...
tomcat.util.scan.StandardJarScanFilter.jarsToScan=...
~~~

- `jarsToSkip` contains JAR patterns that can be skipped in the corresponding scan group.
- `jarsToScan` contains JAR patterns that should be considered for scanning.

Default values typically have a fairly long pattern list. If you override a list property, the new value may replace the default list rather than automatically appending to it. Before editing, inspect the default contents of the exact Tomcat version running and retain necessary patterns.

Do not add a library to the skip list solely to reduce startup time. If the JAR contains a `ServletContainerInitializer`, web fragment, or TLD needed by the application, skipping it can leave the application missing listeners, configuration, or tag libraries. After adjusting, test both startup time and actual application behavior.

## 6. Package Protection and Compatibility Properties

Some `catalina.properties` files contain properties such as `package.access` and `package.definition`. They relate to restricting access to or definition of certain packages under the legacy Java Security Manager security model.

Security Manager has been deprecated and disabled in modern Java versions. Therefore, do not rely on these legacy properties as the primary security boundary for modern systems. Protect Tomcat with least-privilege OS permissions, restricted administrative ports, network configuration, patch updates, secret management, and database authorization.

If operating a legacy system that still depends on Security Manager, check the exact Java/Tomcat version and corresponding security policy before modifying package properties. Do not copy a package list from another version without understanding its effect.

## 7. Java System Properties and Property Replacement

A Java system property is a key/value pair inside the JVM, which can be passed at startup using the `-D` flag:

~~~text
-Dtomcat.http.port=8080
-Dapp.profile=production
~~~

In Java code, an application can read a system property via `System.getProperty`. Environment variables belong to a different namespace and are read via `System.getenv`; the two types of values do not automatically become one another.

Tomcat supports placeholder replacement in configuration sections where property replacement is enabled. The typical syntax is:

~~~xml
<Connector
    port="${tomcat.http.port}"
    protocol="org.apache.coyote.http11.Http11NioProtocol" />
~~~

In this example, `tomcat.http.port` must be supplied by a property source used by Tomcat, such as a system property passed via `-D`. If the property is not resolved, Tomcat may fail to start or the configuration may not achieve the desired value.

To pass system properties from startup scripts, you can use `CATALINA_OPTS` in `setenv.sh` on Linux or `setenv.bat` on Windows:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Dtomcat.http.port=8080 -Dapp.profile=production"
~~~

~~~bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Dtomcat.http.port=8080 -Dapp.profile=production"
~~~

If Tomcat runs as a Windows service or systemd service, JVM options may be configured directly in the service definition/wrapper instead of the `setenv` script. Verify that the service process actually receives the `-D` arguments.

### 7.1. How Do catalina.properties and System Properties Differ?

| Criterion | catalina.properties | Java system property |
|---|---|---|
| Source | Tomcat configuration file | JVM command line, `System.setProperty` API, or launch mechanism |
| Declaration syntax | `key=value` | `-Dkey=value` |
| Consumer | Bootstrap, Catalina, or Tomcat components that read that property | Java code and components reading `System.getProperty`/property sources |
| Lifecycle | Typically read at Tomcat startup | Present in the JVM from launch or modified inside the process |
| Scope | Tomcat instance configuration | Entire JVM process |

A property name alone does not create functionality. For example, setting `app.profile=production` in `catalina.properties` or passing `-Dapp.profile=production` does not make Tomcat automatically switch to a production mode. Only a component written to read that name will use the value.

Do not define the same key in multiple sources unnecessarily. When forced to do so, verify the precedence order of property sources in the running Tomcat version and check the actual value inside the process.

### 7.2. Placeholders Are Not Automatic Environment Variables

A placeholder like `${tomcat.http.port}` is resolved through the property sources permitted by Tomcat configuration. Do not assume any environment variable name can be used directly as `${VAR_NAME}`. If you want to obtain values from the environment, use a supported and explicitly configured property source mechanism, or convert the value into a system property during the launch step.

## 8. Catalina Container Attributes

In Tomcat, the word Container refers to components that manage requests along the Catalina tree. Common levels are Engine, Host, Context, and Wrapper. A Container-level attribute is a setting configured directly on a component in that tree, typically declared as an XML attribute in `server.xml` or a Context file.

Container attributes control how the component behaves. They are not synonymous with a Java system property, nor are they necessarily declared in `catalina.properties`.

### 8.1. Engine

Engine is the Container that receives requests from a Service and selects the appropriate Host. Important attributes:

| Attribute | Meaning |
|---|---|
| name | Engine name in Tomcat configuration |
| defaultHost | Default Host when a request does not match a declared Host |
| backgroundProcessorDelay | Controls the interval for Container background task processing |

Example:

~~~xml
<Engine
    name="Catalina"
    defaultHost="localhost"
    backgroundProcessorDelay="10">
    <!-- Hosts are declared inside the Engine -->
</Engine>
~~~

The `backgroundProcessorDelay` value should be chosen based on the version and operational needs. Background tasks can involve checking expired sessions and periodic Container tasks. Do not set an overly short interval without evaluating the resulting load.

### 8.2. Host

Host represents a virtual host, usually corresponding to a domain name. Common attributes:

| Attribute | Meaning |
|---|---|
| name | Host name, usually a DNS name |
| appBase | Directory containing applications managed by the Host |
| unpackWARs | Whether to unpack WAR files into application directories |
| autoDeploy | Whether to watch and deploy application changes while Tomcat is running |
| deployOnStartup | Whether to deploy applications during startup |
| backgroundProcessorDelay | Host-level background task interval if configured separately |

Example:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    unpackWARs="true"
    autoDeploy="false"
    deployOnStartup="true">
    <!-- Contexts and Host Valves -->
</Host>
~~~

In this example, WARs in `appBase` are unpacked upon deployment. Applications are deployed when Tomcat starts, but the Host does not watch for changes to deploy automatically while running. This is an operational choice that can reduce the risk of WAR files being replaced outside the release process; an appropriate deploy/restart workflow is needed.

### 8.3. Context

Context represents a web application. Context attributes typically control how the application is loaded and how the container manages it.

| Attribute | Meaning |
|---|---|
| path | Context path used to access the application; in many deployment methods, derived from the application or Context filename |
| docBase | Location of the application directory or WAR |
| reloadable | Whether to watch class/resource changes to automatically reload the application |
| backgroundProcessorDelay | Context-specific background task interval if configured |

Example Context configuration in a separate file:

~~~xml
<Context reloadable="false">
    <!-- Application-specific resources and configuration -->
</Context>
~~~

In production, `reloadable` is typically kept `false` and applications are redeployed through a controlled release process. Enabling `reloadable` in development can be convenient, but file watching and automatic reloading add overhead and can cause unpredictable behavior if files are updated while serving requests.

Tomcat generally recommends placing Context configuration in separate files under `conf/Catalina/localhost` or in `META-INF/context.xml` depending on the deployment model. Placing Context directly inside `server.xml` can force a server restart when configuration reloads are needed, since `server.xml` is read at startup.

### 8.4. Wrapper and Servlet Configuration

Wrapper is the Container representing a specific Servlet inside a Context. Typically, operators do not declare Wrappers directly in `server.xml`. Wrappers are created from Servlet mappings and the web application's Servlet configuration.

Servlet attributes are usually declared via annotations or `web.xml`, for example:

~~~xml
<servlet>
    <servlet-name>report</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
    <async-supported>true</async-supported>
</servlet>
~~~

`load-on-startup` instructs the container to initialize the Servlet when the application starts in the declared priority order. `async-supported` indicates that the Servlet supports asynchronous processing per the Servlet API. This is configuration at the web application/Servlet layer, even though Catalina manages the corresponding Wrapper.

## 9. Distinguishing Property Types by Example

| Value | Where declared | Component that reads or applies it |
|---|---|---|
| common.loader | catalina.properties | Tomcat's Common ClassLoader |
| jarsToSkip | catalina.properties | Tomcat's JAR scanning mechanism |
| tomcat.http.port via -D | JVM options | Property source and configurations with corresponding placeholders |
| CATALINA_BASE | Environment variable or service config | Scripts/bootstrap identifying the instance |
| defaultHost | Engine attribute in server.xml | Catalina Engine |
| autoDeploy | Host attribute in server.xml | Catalina Host/deployer |
| reloadable | Context attribute | Context managing the application |
| load-on-startup | web.xml or annotation | Servlet container when creating Wrapper/Servlet |
| Resource name | Context or GlobalNamingResources | JNDI naming and application lookups |

An easily confused example is a JNDI Resource. Declaring a Resource in Context does not create a Java system property. The application looks it up via JNDI, such as `java:comp/env/jdbc/OrdersDB`. Meanwhile, Java code reads a system property via `System.getProperty("app.profile")`. The two mechanisms serve different purposes.

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="managed-outside-the-war"
        maxTotal="30"
        maxIdle="10" />
</Context>
~~~

This is an illustrative Resource example; the driver and pool attributes depend on the configured DataSource library. In real systems, passwords must come from appropriate secret/configuration management, not stored as sample values in the repository.

## 10. Workflow for Modifying catalina.properties and Container Attributes

When modifying configuration, follow this sequence:

1. Identify the running Tomcat instance and `CATALINA_BASE`. Multiple instances may share `CATALINA_HOME` while having separate configurations.
2. Identify accurately whether the setting belongs to `catalina.properties`, the JVM, `server.xml`, Host, Context, or the web application.
3. Read the current value and understand the default value before editing.
4. Document the change, reason, impact scope, and rollback plan.
5. Check properties/XML syntax and JAR/resource paths.
6. For properties read at startup, restart the instance following the deployment procedure.
7. Check startup logs, application status, classloaders, and actual requests.
8. Compare metrics before and after the change, especially startup time, request errors, heap, threads, and connection pools.

Do not edit multiple property groups simultaneously without a baseline. When the system fails after a change, you need to know clearly which change could have caused the failure.

## 11. Common Issues

| Symptom | Possible cause | Inspection direction |
|---|---|---|
| Tomcat fails to start after editing catalina.properties | Syntax error, delimiter error, or unresolved placeholder | Read startup logs, verify the right `CATALINA_BASE`, and check each edited line |
| ClassNotFoundException | JAR is not in the expected classloader repository | Check common/shared/webapp loaders and JAR location |
| NoSuchMethodError after adding shared JAR | Library version conflicts with a WAR or another application | Check duplicate dependencies and which classloader loaded which class |
| One application works, another fails after upgrading JAR in lib | Changing common/shared libraries affects multiple applications | Roll back the JAR, identify each WAR's dependencies, and manage shared versions |
| Application missing listener or taglib after optimizing scan | Necessary JAR was added to the skip list | Check `jarsToSkip`/`jarsToScan` and JAR scan logs |
| Connector does not use expected port | Placeholder unresolved or system property not passed to service | Check JVM command line, property sources, and configuration logs |
| Application reloads unexpectedly | `reloadable` enabled or Host `autoDeploy` watching changes | Check Context/Host attributes and deploy file-writing workflow |
| Application does not auto-deploy when updating WAR | `autoDeploy`/`deployOnStartup` and restart process mismatch expectations | Check Host attributes and deployment logs |
| File edited but behavior unchanged | Edited `CATALINA_HOME` instead of `CATALINA_BASE`, or not restarted yet | Verify the running instance path and startup timestamp |

## 12. Production Configuration Checklist

- Clearly identify `CATALINA_HOME` and `CATALINA_BASE` for each instance.
- Keep `catalina.properties` aligned with the Tomcat version; when upgrading, compare the new default file against existing customizations.
- Only add JARs to `common.loader` or `shared.loader` when there is an evaluated sharing requirement.
- Place application-specific dependencies in `WEB-INF/lib` to reduce cross-application conflicts.
- Do not skip JARs from scanning without verifying which metadata the applications require.
- Use system properties for JVM/application values passed at startup and control property replacement sources.
- Place Engine, Host, and Context attributes at the right scope; avoid using global settings for a single application.
- Keep `reloadable` and `autoDeploy` aligned with the production release process.
- Do not store secrets in configuration files committed to the repository.
- Save configuration backups, document changes, and maintain a rollback plan.
- Check startup, application, classloader, JNDI, and request logs after every change.

## 13. Conclusion

`catalina.properties` controls several foundational properties used by Tomcat, especially classloader repositories and JAR scanning rules. Java system properties and environment variables supply values to the process or property sources; `server.xml` and Context configuration describe Containers and their operational attributes. Servlet configuration in `web.xml` or annotations belongs to the web application scope.

To operate Tomcat reliably, identify the exact source of each setting and the exact layer responsible for applying it. Classloader changes can affect multiple applications; Host changes can affect multiple Contexts; Context changes usually impact only one application. Understanding these boundaries helps reduce library conflicts, avoid ineffective settings, and keep deployments, upgrades, and rollbacks controllable.
