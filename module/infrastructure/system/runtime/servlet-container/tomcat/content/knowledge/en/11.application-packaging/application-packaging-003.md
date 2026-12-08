# WEB-INF/web.xml and web-fragment.xml

In a Java web application, `WEB-INF/web.xml` is the primary deployment descriptor: the place where application-level configurations such as servlets, URL mappings, filters, listeners, sessions, error pages, and security constraints are declared. JAR libraries located in `WEB-INF/lib` can contribute configuration via `META-INF/web-fragment.xml`. When Tomcat deploys a WAR, the container reads the primary descriptor, discovers fragments and related metadata, and then merges them according to the rules of the Servlet specification to produce the effective configuration for the web application.

These two files address two different scopes. `web.xml` gives the development team control over application-wide configuration in one place; `web-fragment.xml` allows a library to package required configuration alongside the library itself. Understanding how they are discovered, merged, and ordered helps you avoid filters running in the wrong order, listeners not being invoked, conflicting servlet mappings, or libraries failing to activate when deployed on Apache Tomcat.

## Learning Objectives

After this lesson, you will be able to:

- Identify the exact locations and roles of `WEB-INF/web.xml` and `META-INF/web-fragment.xml`.
- Read a deployment descriptor to understand servlet, filter, listener, session, error page, and security configurations.
- Explain how fragments inside JARs are discovered and merged into the application by Tomcat.
- Distinguish relative ordering in fragments from absolute ordering in `web.xml`.
- Understand the impact of `metadata-complete`, annotation scanning, and ServletContainerInitializer.
- Select the correct namespace/schema version matching the Tomcat and Jakarta Servlet versions.
- Inspect a WAR, diagnose descriptor errors, and verify the effective configuration after deployment.

## 1. Where Are the Two Descriptors Located in a WAR?

A WAR is an archive structured according to Servlet conventions. `web.xml` resides directly in the `WEB-INF` directory; `web-fragment.xml` resides inside the `META-INF` directory of a JAR library packaged in `WEB-INF/lib`.

```text
catalog.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml                     # primary application descriptor
    ├── classes/
    │   └── com/example/catalog/...
    └── lib/
        ├── security-library.jar
        │   └── META-INF/
        │       └── web-fragment.xml
        └── metrics-library.jar
            └── META-INF/
                └── web-fragment.xml
```

The diagram above illustrates the locations. Inside each JAR, `META-INF/web-fragment.xml` is an archive entry, not a file sitting alongside the JAR in the WAR. A file placed at `WEB-INF/web-fragment.xml` is not a standard location for Tomcat to discover a fragment.

| Component | Location | Scope |
|---|---|---|
| `web.xml` | `WEB-INF/web.xml` | Primary deployment descriptor configuration of a web application |
| `web-fragment.xml` | `META-INF/web-fragment.xml` inside a JAR in `WEB-INF/lib` | Metadata portion contributed by a library to the web application |
| Tomcat's `context.xml` | Typically `META-INF/context.xml` in the application or a Context descriptor managed by Tomcat | Tomcat-specific configuration such as Resource/JNDI, Realm, or Context attributes |
| `conf/web.xml` | In the Tomcat instance configuration | Container-level defaults applied to web applications per Tomcat rules |

`context.xml` is Tomcat-specific configuration, not a Servlet deployment descriptor. `conf/web.xml` also does not replace `WEB-INF/web.xml`; it provides server-level default configuration.

## 2. `WEB-INF/web.xml`: Primary Deployment Descriptor

`web.xml` describes how the container deploys and serves a web application. This file may be omitted if the application uses annotations, fragments, or programmatic registration according to Servlet rules. When the file exists, Tomcat validates the XML against the corresponding schema, reads the metadata, and combines it with annotations or fragments depending on configuration.

Common configuration groups:

| Element | Purpose |
|---|---|
| `display-name`, `description` | Application name and description |
| `context-param` | Initialization parameters at the `ServletContext` level |
| `filter`, `filter-mapping` | Declares filters and the requests/dispatchers to which they apply |
| `listener` | Registers Servlet API listeners |
| `servlet`, `servlet-mapping` | Declares servlets, init parameters, load-on-startup, and URL mappings |
| `session-config` | Timeout, cookie/session tracking, and session configuration |
| `mime-mapping`, `welcome-file-list` | MIME types and welcome files |
| `error-page` | Maps status codes or exceptions to error resources |
| `security-constraint`, `login-config`, `security-role` | Declares application-level security constraints and roles |
| `resource-ref`, `env-entry` | Declares resource references and environment entries |
| `absolute-ordering` | Selects and orders web fragments |

### 2.1. Example `web.xml`

The following example uses Servlet 6.0, suitable for Tomcat 10.1. It declares a context parameter, filter, listener, servlet, and session timeout:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0"
         metadata-complete="false">

    <display-name>Catalog Application</display-name>

    <context-param>
        <param-name>catalog.mode</param-name>
        <param-value>production</param-value>
    </context-param>

    <filter>
        <filter-name>RequestIdFilter</filter-name>
        <filter-class>com.example.catalog.web.RequestIdFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>RequestIdFilter</filter-name>
        <url-pattern>/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
        <dispatcher>ASYNC</dispatcher>
    </filter-mapping>

    <listener>
        <listener-class>com.example.catalog.web.ApplicationListener</listener-class>
    </listener>

    <servlet>
        <servlet-name>CatalogServlet</servlet-name>
        <servlet-class>com.example.catalog.web.CatalogServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>
    <servlet-mapping>
        <servlet-name>CatalogServlet</servlet-name>
        <url-pattern>/catalog/*</url-pattern>
    </servlet-mapping>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
    </session-config>

    <error-page>
        <error-code>404</error-code>
        <location>/errors/not-found.jsp</location>
    </error-page>
</web-app>
```

This example only illustrates structure. Class paths must exist in `WEB-INF/classes` or an appropriate library; cookie `secure=true` should only be used when the application is accessed over HTTPS according to the proper proxy/TLS architecture. The XML must obey the element order of the schema; you cannot arbitrarily move `filter-mapping` after `servlet-mapping` if the schema does not allow it.

### 2.2. Declaring Servlets and Mappings

The `servlet` element gives a logical name to a servlet, specifies the implementation class, and can declare init parameters, load-on-startup, async-supported, or multipart configuration. `servlet-mapping` binds the servlet name to a URL pattern.

```xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.catalog.ReportServlet</servlet-class>
    <init-param>
        <param-name>format</param-name>
        <param-value>csv</param-value>
    </init-param>
    <load-on-startup>2</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>ReportServlet</servlet-name>
    <url-pattern>/reports/*</url-pattern>
</servlet-mapping>
```

The container creates the servlet instance according to the Wrapper lifecycle. A servlet with a non-negative `load-on-startup` is typically initialized when the application starts; smaller values are initialized first. A lazy-load servlet may only be created when the first request arrives at its mapping.

### 2.3. Declaring Filters and Listeners

Filters are declared with `filter` and attached to requests with `filter-mapping`. They can be mapped by URL pattern or servlet-name; the dispatcher type determines whether the filter runs for REQUEST, FORWARD, INCLUDE, ERROR, or ASYNC.

Listeners register callbacks for the application or request/session lifecycle. For example, `ServletContextListener` can prepare resources when the application starts and release them when the Context stops. Do not use a listener to spawn background threads without a shutdown and cleanup mechanism.

The order of `filter-mapping` entries in the descriptor affects the order in which filters are applied. When filters depend on each other, declare the order explicitly and test normal requests as well as error/forward/async dispatches.

### 2.4. Sessions, Error Pages, and Security Constraints

`session-config` can set timeout duration in minutes, cookie name, cookie path, HttpOnly, Secure, and permitted session tracking modes. `error-page` maps status codes or exception types to error-handling pages. `security-constraint` describes resource collections, transport guarantees, and allowed roles.

Declarations in `web.xml` describe application policy; they do not replace TLS configuration on the Connector or Tomcat-specific Resource/JNDI configuration. For example, `transport-guarantee` may require CONFIDENTIAL, but the Connector/proxy must still be configured for HTTPS to function properly.

## 3. Namespaces and Schema Versions by Tomcat Release

The Servlet package name changed from `javax.servlet` to `jakarta.servlet` starting with Jakarta EE 9. Therefore, the XML namespace, schema version, and API libraries must match the target Tomcat version.

| Tomcat | Servlet API | Java Namespace | Commonly Used XML Namespace |
|---|---|---|---|
| Tomcat 8.5 | Servlet 3.1 | `javax.servlet` | `http://xmlns.jcp.org/xml/ns/javaee` |
| Tomcat 9.0 | Servlet 4.0 | `javax.servlet` | `http://xmlns.jcp.org/xml/ns/javaee` |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet` | `https://jakarta.ee/xml/ns/jakartaee` |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet` | `https://jakarta.ee/xml/ns/jakartaee` |
| Tomcat 11.0 | Servlet 6.1 | `jakarta.servlet` | `https://jakarta.ee/xml/ns/jakartaee` |

For example, a Servlet 4.0 descriptor uses the Java EE namespace and schema `web-app_4_0.xsd`; a Servlet 6.0 descriptor uses the Jakarta EE namespace and schema `web-app_6_0.xsd`. When migrating from Tomcat 9 to Tomcat 10+, in addition to changing the XML namespace, you must migrate dependencies, imports, and frameworks from `javax.*` to `jakarta.*` accordingly. Changing only the schema URL does not make `javax.servlet` bytecode compatible with a Jakarta runtime.

Do not declare a schema version newer than the Servlet version supported by Tomcat. An incompatible descriptor can cause deployment to fail or prevent certain metadata from being interpreted as expected. Choose the right schema for the target container version and inspect logs during deployment.

## 4. `metadata-complete` and Annotation Scanning

Servlet supports declaring metadata via descriptors and annotations. For example, annotations can register servlets, filters, listeners, multipart config, or security-related metadata. `metadata-complete` tells the container whether the descriptor is considered complete.

- `metadata-complete="false"` or omitted: the container may process annotations and web fragments according to the rules of the Servlet specification.
- `metadata-complete="true"` on `web-app`: the container treats the primary descriptor as the complete metadata source and skips annotation scanning and web-fragment metadata per the specification's rules.

For example:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0"
         metadata-complete="true">
    <!-- Declare required metadata directly in the descriptor -->
</web-app>
```

Enable `metadata-complete="true"` only when the application has declared all required components in the descriptor and does not depend on web fragments or annotation scanning. If a framework relies on ServletContainerInitializer or registers components programmatically, verify that initialization mechanism separately; do not assume one metadata attribute disables all container startup extensions.

### 4.1. Annotations Do Not Replace All Descriptor Configuration

`@WebServlet`, `@WebFilter`, and `@WebListener` keep component configuration close to the code. However, `web.xml` remains useful for centralized management, explicit filter ordering, security/session configuration, or overriding metadata under Servlet rules. An application can combine annotations and descriptors provided `metadata-complete` is not enabled to turn off processing of the corresponding metadata.

When the same component is declared in multiple places, do not assume "the file read last always wins." The Servlet specification defines how metadata is merged and how conflicts are resolved for each metadata type. Duplicate servlet/filter names, conflicting mappings, or incompatible metadata can prevent the application from deploying.

## 5. `web-fragment.xml`: Metadata Contributed by Libraries

A JAR library in `WEB-INF/lib` may need to register filters, listeners, servlets, context parameters, or other metadata to work. Instead of requiring the application to add every declaration into `web.xml`, the library can package `META-INF/web-fragment.xml`.

Example library structure:

```text
security-library.jar
├── com/example/security/AuthenticationFilter.class
├── com/example/security/SecurityContextListener.class
└── META-INF/
    └── web-fragment.xml
```

A fragment is not an independent web application. It only contributes metadata to the web application containing that JAR. If the JAR is not placed in `WEB-INF/lib` or the container does not scan that JAR, the fragment may not be discovered.

### 5.1. Example `web-fragment.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-fragment xmlns="https://jakarta.ee/xml/ns/jakartaee"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-fragment_6_0.xsd"
              version="6.0">

    <name>security-library</name>

    <filter>
        <filter-name>LibraryAuthenticationFilter</filter-name>
        <filter-class>com.example.security.AuthenticationFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>LibraryAuthenticationFilter</filter-name>
        <url-pattern>/api/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
    </filter-mapping>

    <listener>
        <listener-class>com.example.security.SecurityContextListener</listener-class>
    </listener>
</web-fragment>
```

`name` identifies the fragment and is used when declaring ordering. If a fragment declares a name, that name must be unique within the web application; a fragment that needs to be referenced directly in ordering must have a name. A fragment can declare multiple types of Servlet metadata; package only configurations that genuinely belong to the library's responsibility to avoid surprises for consuming applications.

### 5.2. Why Should Libraries Use Web Fragments?

Fragments allow libraries to self-describe the components they need to register. When adding a JAR to `WEB-INF/lib`, the application can receive the library's filters/listeners or default configuration without copying every declaration into `web.xml`.

For example, a security library can register an authentication filter; an observability library can register a tracing listener or filter. However, the application needs to know these filters exist, which paths they apply to, and the order in which they run. Library documentation should clearly state what the fragment contributes and how it can be configured or disabled.

## 6. Merging web.xml, Web Fragments, and Annotations

During deployment, the container builds effective metadata from multiple sources:

```text
WAR
 |
 +--> WEB-INF/web.xml
 |
 +--> WEB-INF/classes (annotations on classes)
 |
 +--> WEB-INF/lib/*.jar
         |
         +--> META-INF/web-fragment.xml
         +--> annotations on classes in libraries
         +--> ServletContainerInitializer (if present)
 |
 v
Process metadata and ordering per Servlet specification
 |
 v
Register servlets / filters / listeners / mappings
 |
 v
Initialize Context and application
```

The diagram depicts metadata sources conceptually. ServletContainerInitializer is a separate pluggability mechanism, typically registered by libraries/frameworks via `META-INF/services/jakarta.servlet.ServletContainerInitializer`; it is not identical to `web-fragment.xml`, though both may reside in the same JAR.

### 6.1. There Is No General "Last Wins" Rule

Merging is not arbitrary XML concatenation or taking all values from the last file read. The container applies the Servlet specification's rules per declaration type. Some metadata can be additive; some names must be unique; mappings can be combined; invalid conflicts can cause deployment to fail.

Practical principles:

- Use unique servlet and filter names, prefixed by library name when needed.
- Avoid having multiple JARs register the exact same URL mapping without a clear design.
- Do not rely on default JAR scan order if listener/filter order affects behavior.
- When duplicate or conflict errors occur, read the deploy logs to see which metadata conflicts; fix the declaration source instead of adding another mapping to mask the error.

### 6.2. When Is a Fragment Not Processed?

A fragment may not be applied if:

- The JAR is not located in the application's `WEB-INF/lib`.
- `META-INF/web-fragment.xml` is missing from the JAR or placed at the wrong path.
- `metadata-complete="true"` in the primary descriptor causes the container to skip web-fragment metadata per Servlet rules.
- The JAR is excluded from the container's pluggability scan scope.
- The fragment or schema is incompatible with the Servlet version supported by Tomcat.
- `absolute-ordering` omits the fragment from the processing list.

In Tomcat, fragment/annotation/initializer discovery relates to JarScanner and JarScanFilter. JAR scanning configuration can be tuned to reduce startup time, but accidentally skipping a library can drop filters, listeners, or initializers needed by a framework. Only optimize the JAR list after knowing clearly which libraries contribute metadata.

## 7. Relative Ordering in web-fragment.xml

Fragments can declare relative ordering relationships using the `ordering` element. This element resides in `web-fragment.xml` and uses other fragment names to specify running before or after.

Example where fragment `metrics-library` wants to run after `security-library`:

```xml
<web-fragment xmlns="https://jakarta.ee/xml/ns/jakartaee"
              version="6.0">
    <name>metrics-library</name>

    <ordering>
        <after>
            <name>security-library</name>
        </after>
    </ordering>

    <filter>
        <filter-name>MetricsFilter</filter-name>
        <filter-class>com.example.metrics.MetricsFilter</filter-class>
    </filter>
    <filter-mapping>
        <filter-name>MetricsFilter</filter-name>
        <url-pattern>/*</url-pattern>
    </filter-mapping>
</web-fragment>
```

Another fragment can declare:

```xml
<ordering>
    <before>
        <name>metrics-library</name>
    </before>
</ordering>
```

`before` and `after` describe relative relationships between fragments. `<others/>` can be used to refer to the remaining group of fragments in relative ordering. Constraints must form a valid order; circular relationships or inconsistent references can prevent the container from determining a valid order.

Without explicit ordering, an application should not depend on arbitrary JAR scan order. When filter or listener order matters, declare relationships explicitly and test on the target Tomcat version.

## 8. Absolute Ordering in web.xml

An application can control fragment ordering globally using `absolute-ordering` in `WEB-INF/web.xml`. This is a stronger mechanism than relative ordering: the application lists fragments in the desired order and can decide whether to include the remaining fragments in processing.

Example ordering element:

```xml
<absolute-ordering>
    <name>security-library</name>
    <name>metrics-library</name>
    <others/>
</absolute-ordering>
```

Place this element at the position specified for `absolute-ordering` in the element order of the corresponding `web-app` schema. When `absolute-ordering` is present, relative ordering inside fragments is no longer the basis for determining overall order.

Two cases to remember:

- If specific fragments are listed and `<others/>` is present, the remaining fragments are also included at the wildcard position per Servlet rules.
- If `<others/>` is absent, fragments not listed will not be included in fragment processing.

This can cause a library to disappear from the effective configuration if the application adds `absolute-ordering` but forgets a fragment that a library needs. Verify framework filters, listeners, servlets, and initializers after changing ordering.

## 9. What Does Ordering Affect?

Fragment ordering is not merely XML reading order. It can affect the merging and registration order of components such as listeners, filters, and servlets. In particular, filter order can alter authentication, tracing, CORS, encoding, or response writing behavior.

For instance, if `CompressionFilter` runs before a filter that writes the body, the body-writing filter might not produce the data the compression filter expects. If an authentication filter runs after a business filter, requests could enter business code before the principal is established. Good design identifies dependencies and sets explicit ordering.

For filters declared in `web.xml`, the order of `filter-mapping` elements also matters. Fragment ordering determines how metadata from fragments is merged; do not substitute guessing from JAR filenames for checking the final effective mappings.

## 10. Distinguishing web-fragment and ServletContainerInitializer

Two mechanisms often appear together in Servlet libraries but serve different roles:

| Mechanism | Location / Registration | Role |
|---|---|---|
| `web-fragment.xml` | `META-INF/web-fragment.xml` inside JAR | Declares deployment-descriptor-style metadata for the container to merge |
| `ServletContainerInitializer` | Class declared via `META-INF/services/jakarta.servlet.ServletContainerInitializer` (or `javax.servlet.ServletContainerInitializer` on Servlet 4.0 and earlier) | Runs initialization callback and can register servlets/filters/listeners via API |
| Servlet Annotations | On classes such as `@WebServlet`, `@WebFilter`, `@WebListener` | Declares metadata directly in Java code for the container to scan |

A framework may use one or more of the above mechanisms. For instance, a framework may use ServletContainerInitializer to discover components and register servlets/filters via `ServletContext.addServlet()` or `addFilter()`. If the application enables `metadata-complete`, check SCI and framework mechanisms separately rather than assuming all startup extensions are disabled.

## 11. Tomcat JAR Scanning and Fragment Discovery

During deployment, Tomcat uses its JarScanner mechanism to find metadata in the application's JARs. Scanning serves multiple purposes such as discovering web fragments, annotation pluggability, and TLDs for JSP. JarScanFilter allows skipping or restricting certain JARs to reduce startup time.

When a fragment is not discovered, check in order:

1. Is the JAR actually located in `WEB-INF/lib` of the deployed WAR?
2. Does `jar tf library.jar` show `META-INF/web-fragment.xml`?
3. Does the fragment XML have the correct namespace and schema version?
4. Is `metadata-complete` on the web application disabling fragment processing?
5. Is JarScanner/JarScanFilter configuration skipping that JAR?
6. Does `absolute-ordering` include the fragment for processing?
7. Do deploy logs report duplicate names, descriptor parse errors, or class loading errors?

Do not add all JARs to the scan list indiscriminately. Scanning all large libraries can increase deploy time; skipping too many JARs deprives frameworks of required metadata. Tune based on the actual dependency list and measured startup results.

## 12. Building and Inspecting the WAR

Before deployment, verify archive structure and descriptor contents. You can use the `jar tf` command:

```bash
jar tf build/libs/catalog.war
```

In the output, check:

```text
WEB-INF/web.xml
WEB-INF/classes/com/example/catalog/...
WEB-INF/lib/security-library.jar
WEB-INF/lib/metrics-library.jar
```

Then inspect the fragment contents inside the library JAR:

```bash
jar tf build/libs/security-library.jar
```

The output should include:

```text
META-INF/web-fragment.xml
com/example/security/AuthenticationFilter.class
```

If you need to read the descriptor from the JAR:

```bash
jar xf build/libs/security-library.jar META-INF/web-fragment.xml
```

Perform this in a temporary build environment directory so as not to alter the source tree. Do not edit the contents of a built archive directly; update the configuration source or dependencies and rebuild so the artifact remains reproducible.

## 13. Deploying on Tomcat and Verifying Effective Configuration

Place the WAR into the Host's `appBase` or use an organization-approved pipeline/Manager. When Tomcat deploys, it reads descriptors, scans libraries, merges metadata, and initializes the Context.

After deployment, verify:

- Catalina/Host/Context logs contain no XML parse errors or class loading errors.
- Filters and listeners are initialized properly and not skipped due to ordering or scanning.
- Servlet mappings do not conflict and endpoints work.
- Filters run in the right order for REQUEST, FORWARD, ERROR, and ASYNC as configured.
- Session timeout/cookie settings are applied.
- Error pages, security constraints, and role mappings work as required.
- Framework SCIs or programmatic registrations executed if the application relies on them.

Tomcat may deploy successfully while the application still behaves wrongly if a fragment was not discovered or filter mappings are incorrect. Therefore, test actual requests rather than checking only that the Context state is STARTED.

## 14. Common Errors and Troubleshooting

**Application reports servlet/filter not found:** check the classpath, class name in the descriptor, API namespace, `metadata-complete`, annotation scanning, and the JAR containing the fragment.

**Fragment is not discovered:** check the `META-INF/web-fragment.xml` location inside the JAR, the JAR's location in `WEB-INF/lib`, JarScanner/JarScanFilter, and `absolute-ordering`.

**Duplicate fragment name error:** two JARs use the same `<name>`. Rename the fragment to ensure uniqueness and update any ordering relationships referencing that name.

**Filters run in the wrong order:** check `filter-mapping` in `web.xml`, relative ordering in fragments, and absolute ordering of the application. Log at the start/end of `doFilter()` to confirm runtime order.

**Listener is not invoked:** check the listener declaration, whether the fragment was processed, whether the class can be loaded, and whether the Context completed startup. Distinguish Tomcat's internal `LifecycleListener` from the application's `ServletContextListener`.

**Tomcat reports schema or XML parse errors:** verify namespace, `version`, XSD, element order, and file encoding. Do not use a Servlet 6.1 descriptor on a Tomcat version that only supports Servlet 6.0.

**Upgrading Tomcat 9 to 10 causes class errors:** check for remaining `javax.servlet` packages in bytecode/dependencies; migrate the application and libraries to compatible `jakarta.servlet`.

**Framework fails to initialize:** check SCI in `META-INF/services`, whether the JAR was skipped by JarScanFilter, and whether the framework version supports Tomcat's Servlet/Jakarta version.

**Application deploys but filter does not run for error/async:** the filter mapping may only declare REQUEST. Add the needed dispatcher types and enable async support consistently across servlet/filter.

## 15. Workflow for Designing Application and Library Descriptors

When developing Tomcat applications:

1. Use `web.xml` for centralized configuration requiring explicit control at the application level.
2. Use annotations for components tightly coupled to code when you want configuration near the class.
3. Use `web-fragment.xml` when developing a library that needs to self-register Servlet metadata.
4. Give servlets, filters, and fragments unique names, prefixed by library name to avoid conflicts.
5. Declare ordering only when there is a real dependency; do not create circular ordering.
6. Use `absolute-ordering` when the application needs to control the list of processed fragments; remember `<others/>` if you want to keep remaining fragments.
7. Enable `metadata-complete` only after understanding its impact on annotations and fragments.
8. Package the WAR, inspect the archive and dependency JARs before deployment.
9. Test on the exact target Tomcat/Jakarta Servlet version.
10. Read deploy logs and verify runtime behavior after Context startup.

## 16. Practice Lab: An Application Using Two Web Fragments

Create a `catalog.war` with two libraries:

- `security-library.jar` registering `AuthenticationFilter` for `/api/*`.
- `metrics-library.jar` registering `MetricsFilter` for `/*`.

Steps:

1. Package `META-INF/web-fragment.xml` into each JAR and assign distinct `<name>` values.
2. Declare `security-library` before `metrics-library` using relative ordering or absolute ordering.
3. Package both JARs into `WEB-INF/lib` and `web.xml` into `WEB-INF`.
4. Use `jar tf` to verify the exact locations of descriptors.
5. Deploy onto a Tomcat version matching the schema version.
6. Send a request to `/api/orders` and check logs for filter order.
7. Send a request to a URL outside `/api/*` to confirm AuthenticationFilter does not run if mapping is restricted to API.
8. Try setting `metadata-complete="true"` in a lab environment to observe the effect on fragments; then restore configuration.
9. Try removing `<others/>` from absolute ordering and observe unlisted fragments being excluded from processing.
10. Record deploy logs, filter order, and final configuration.

The expected outcome is that you can explain which fragments were processed, which were excluded, where the filter order comes from, and why a JAR can exist in the WAR yet its metadata does not appear in the application.

## 17. Pre-Release WAR Checklist

- [ ] `WEB-INF/web.xml` is in the right location and uses a Tomcat-compatible schema version.
- [ ] XML namespace matches the Servlet API (`javax` or `jakarta`).
- [ ] Servlet/filter/listener classes exist in `WEB-INF/classes` or dependency JARs.
- [ ] Every fragment is located at `META-INF/web-fragment.xml` inside a JAR in `WEB-INF/lib`.
- [ ] Fragment, servlet, and filter names do not conflict.
- [ ] Filter mappings and dispatcher types match requirements.
- [ ] Relative/absolute ordering has no contradictions; `<others/>` is used as intended.
- [ ] `metadata-complete` does not unintentionally disable metadata required by frameworks.
- [ ] JarScanner does not skip libraries with needed fragments/initializers.
- [ ] Tomcat Context descriptor and `web.xml` are not confused.
- [ ] The WAR has been inspected with `jar tf` and test-deployed on the target Tomcat version.
- [ ] Startup logs and test requests confirm filters, listeners, servlets, sessions, and error pages work.

## 18. Key Takeaways

- `WEB-INF/web.xml` is the primary deployment descriptor of a web application.
- `META-INF/web-fragment.xml` resides inside a JAR in `WEB-INF/lib` and contributes metadata to the application containing that JAR.
- The container merges descriptors, fragments, and other metadata per Servlet specification rules; there is no general "last wins" rule.
- `ordering` in a fragment describes relative order; `absolute-ordering` in `web.xml` controls overall order and can exclude unlisted fragments.
- `metadata-complete` affects annotation and fragment processing; SCI is a separate pluggability mechanism that must be checked per framework/container.
- Namespaces and schema versions must match Tomcat/Jakarta Servlet; Tomcat 10+ uses `jakarta.servlet`, Tomcat 9 uses `javax.servlet`.
- When deploying on Tomcat, verify JarScanner, Context logs, and actual runtime filter/listener behavior.

By understanding these two deployment descriptors, you can organize application configuration centrally in `web.xml`, package library configuration with `web-fragment.xml`, control integration order, and accurately diagnose why metadata is not being applied on Tomcat.
