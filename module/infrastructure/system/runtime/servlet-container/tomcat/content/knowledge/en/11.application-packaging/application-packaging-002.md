# WEB-INF/classes and WEB-INF/lib

## 1. Lesson Objectives

In Apache Tomcat, the two directories WEB-INF/classes and WEB-INF/lib form the dedicated classpath of a web application packaged as a WAR. Understanding these two locations properly enables repeatable Java application deployments, prevents missing libraries, reduces version conflicts, and helps troubleshoot classloading issues in production.

After this lesson, the learner will be able to:

- Describe WAR structure and distinguish public resources from resources under WEB-INF.
- Identify where compiled classes, classpath resources, and JAR dependencies must be placed.
- Explain the Webapp ClassLoader and the library boundary of each application on the same Tomcat instance.
- Distinguish class lookup order across WEB-INF/classes, WEB-INF/lib, and container-level classloaders; recognize important exceptions.
- Package a WAR with Maven and reconcile dependency scopes against WAR contents.
- Read resources from the classpath, from ServletContext, and from public resources using the appropriate APIs.
- Identify cases where a JDBC driver or shared library needs to be visible to Tomcat at the container level.
- Diagnose ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError, and classloader conflicts.
- Verify WAR contents, HTTP access permissions, and artifact reproducibility before release.

## 2. Location of the Two Directories in a WAR

A WAR is an archive based on the ZIP format containing the components needed to deploy a web application. With standalone Tomcat, a WAR can be placed under a Host's appBase, such as the webapps directory in CATALINA_BASE. Upon deployment, Tomcat creates a Context and loads the application's classes, resources, and libraries from the WAR or unpacked directory.

Example WAR named catalog.war:

~~~text
catalog.war
├── index.html
├── assets/
│   ├── css/app.css
│   └── js/app.js
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/catalog/
    │   │   ├── CatalogServlet.class
    │   │   └── CatalogService.class
    │   ├── config/application.properties
    │   └── messages_vi.properties
    ├── lib/
    │   ├── commons-lang3-3.17.0.jar
    │   └── catalog-common-1.0.0.jar
    └── views/
        └── catalog.jsp
~~~

| Location | Typical Contents | Usage |
|---|---|---|
| Root of WAR | HTML, CSS, JavaScript, images, public files | Can be served over HTTP if allowed by mappings and access policies |
| WEB-INF/web.xml | Deployment descriptor | Read by the Servlet container during deployment |
| WEB-INF/classes | Unpackaged classes and accompanying resources | Webapp ClassLoader searches for classes and resources |
| WEB-INF/lib | JAR files of application dependencies | Webapp ClassLoader loads classes and resources inside JARs |
| WEB-INF/views | JSPs, templates, or internal files | Accessed internally by application code, e.g., RequestDispatcher.forward |

WEB-INF is a special directory according to the Servlet Specification: clients are not allowed to directly access files inside it via a URL such as /catalog/WEB-INF/classes/config/application.properties. However, code inside the application can still read resources via the classloader or ServletContext.

WEB-INF protection only applies to the container's direct resource-serving mechanism. A Servlet that reads and returns file contents itself can still leak data if it does not enforce access checks. Do not treat WEB-INF as an absolute safe store for production secrets.

## 3. WEB-INF/classes: Classes and Resources Not Packaged into JARs

WEB-INF/classes is the application classpath root for standalone class files and loose resources. The paths underneath reflect Java package names:

~~~text
Class name: com.example.catalog.CatalogServlet
Path: WEB-INF/classes/com/example/catalog/CatalogServlet.class
~~~

Do not place classes into WEB-INF/classes/com.example.catalog/CatalogServlet.class, because dots in package names map to hierarchical directories. Besides Servlet classes, this directory may contain:

- Business logic classes, DTOs, repositories, utilities, and listeners of the application.
- Resource bundles, properties files, XML mappings, or templates read by code via the classpath.
- The META-INF/services directory for Java Service Provider Interface.
- Metadata that libraries on the classpath need to access.

For example:

~~~text
WEB-INF/classes/
├── com/example/catalog/CatalogServlet.class
├── com/example/catalog/CatalogService.class
├── config/app.properties
├── templates/mail-confirmation.txt
└── META-INF/services/com.example.catalog.spi.PriceRule
~~~

With this structure, the classpath resource name for app.properties is config/app.properties; the classpath resource name does not include the WEB-INF/classes prefix. Code does not need to know whether Tomcat has unpacked the WAR into a physical directory or not.

Do not place .java source code, test files, or temporary build files in WEB-INF/classes of a release artifact. Include only compiled classes and resources actually needed at runtime.

### 3.1. Reading Resources with ClassLoader

The example below reads properties packaged at WEB-INF/classes/config/app.properties. The code uses a Reader to handle UTF-8 with Vietnamese diacritics:

~~~java
package com.example.catalog;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class CatalogSettings {
    private CatalogSettings() {
    }

    public static Properties load() throws IOException {
        Properties settings = new Properties();

        try (InputStream input = CatalogSettings.class
                .getClassLoader()
                .getResourceAsStream("config/app.properties")) {
            if (input == null) {
                throw new IOException("Missing config/app.properties");
            }
            settings.load(new InputStreamReader(
                    input, StandardCharsets.UTF_8));
        }

        return settings;
    }
}
~~~

Commonly confused resource naming rules:

| API | Example Path | Rule |
|---|---|---|
| ClassLoader.getResourceAsStream | config/app.properties | Name relative to classpath root; typically does not start with / |
| CatalogSettings.class.getResourceAsStream | /config/app.properties | Leading / indicates absolute position from classpath root |
| CatalogSettings.class.getResourceAsStream | settings.properties | Without /, looks up relative to the package of CatalogSettings |
| ServletContext.getResourceAsStream | /WEB-INF/classes/config/app.properties | Virtual path from the web application's document root, must start with / |

If using Properties.load(InputStream), traditional properties syntax decodes characters as ISO-8859-1. For UTF-8 files containing Vietnamese, pass a Reader as shown in the example above.

### 3.2. Do Not Depend on Physical Paths

You should not construct paths like:

~~~java
String path = "webapps/catalog/WEB-INF/classes/config/app.properties";
~~~

The application might run with a different context path, a different CATALINA_BASE, an unpacked-disabled WAR, or a container environment with only an ephemeral filesystem. Use the classpath resource API when reading data packaged on the classpath.

A resource under WEB-INF/classes belongs to the scope of the build; modifying its content on disk after deployment is not a sustainable way to manage production configuration. Environment-varying configuration and secrets should be provided from outside the artifact through an appropriate configuration management mechanism.

## 4. WEB-INF/lib: Application JAR Libraries

WEB-INF/lib contains JAR dependencies required for an application to run, such as JSON libraries, appropriate logging APIs/bindings, validation, string utilities, or shared project business modules.

~~~text
WEB-INF/lib/
├── commons-lang3-3.17.0.jar
├── catalog-domain-1.0.0.jar
└── catalog-client-1.0.0.jar
~~~

Each JAR file has its own structure:

~~~text
catalog-domain-1.0.0.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── services/
│       └── com.example.catalog.spi.PriceRule
├── com/example/catalog/domain/Product.class
├── com/example/catalog/domain/Price.class
└── config/catalog-defaults.properties
~~~

Tomcat builds the web application's classpath from classes in WEB-INF/classes and JARs directly inside WEB-INF/lib. There is no need to add individual application JARs to the OS CLASSPATH or Tomcat startup environment variables.

A JAR containing nested JARs inside it, such as WEB-INF/lib/outer.jar having lib/inner.jar, does not automatically put inner.jar on the classpath of a standard WAR. Special loader mechanisms for framework executable JARs are a different packaging model; do not assume they apply to a WAR running on standalone Tomcat.

### 4.1. Each Application Has Its Own Dependency Scope

Suppose the same Tomcat instance deploys two applications:

~~~text
webapps/
├── catalog.war
│   └── WEB-INF/lib/json-library-vA.jar
└── admin.war
    └── WEB-INF/lib/json-library-vB.jar
~~~

With the default classloader configuration, each application has its own Webapp ClassLoader; catalog's own classes and resources do not automatically become part of admin's classpath. This allows two applications to use different library versions in many cases.

Isolation is not absolute if both depend on a JAR installed in a Tomcat-level classloader or if objects from two classloaders are passed through a shared API. When updating a library, determine which classloader actually loads that library.

### 4.2. Public Resources in JARs

A JAR located in WEB-INF/lib can contain the special directory META-INF/resources. Resources under that path can be served by the Servlet container as web resources of the application:

~~~text
WEB-INF/lib/ui-kit.jar
└── META-INF/resources/ui-kit/theme.css
~~~

For example, an application running at /catalog can serve this file via:

~~~text
https://example.com/catalog/ui-kit/theme.css
~~~

This is an intentional exception for public library resources; it does not mean clients can download the entire JAR file from the URL /catalog/WEB-INF/lib/ui-kit.jar. When packaging a UI library, check what is placed under META-INF/resources because it can become public HTTP content.

## 5. Webapp ClassLoader and Class Lookup Order

Tomcat uses multiple classloaders to separate the JVM, container, and web applications. High-level diagram in the default configuration:

~~~mermaid
flowchart TD
    BOOT[Bootstrap / Java platform]
    SYS[System ClassLoader]
    COMMON[Tomcat Common ClassLoader]
    APP1[Webapp ClassLoader: catalog]
    APP2[Webapp ClassLoader: admin]
    C1[WEB-INF/classes + WEB-INF/lib of catalog]
    C2[WEB-INF/classes + WEB-INF/lib of admin]
    BOOT --> SYS --> COMMON
    COMMON --> APP1
    COMMON --> APP2
    APP1 --> C1
    APP2 --> C2
~~~

Server and Shared classloaders can be additionally configured via catalina.properties, though they are typically not created separately in the default configuration. Tomcat has a Common ClassLoader using JARs in CATALINA_BASE/lib and CATALINA_HOME/lib.

### 5.1. Local-First Is the Common Rule of Webapp ClassLoader

Unlike standard Java parent-first delegation, Tomcat's default Webapp ClassLoader searches for application classes in its own area before delegating to the parent loader. For ordinary classes, the general order is:

1. Java platform classes that the application is not permitted to override.
2. WEB-INF/classes of the application.
3. JARs under WEB-INF/lib of the application.
4. System classpath.
5. Tomcat's Common classloader.

There is an important exception: Jakarta EE APIs implemented by Tomcat, such as Servlet, JSP, EL, and WebSocket, are loaded preferentially from the container side. Do not use a JAR in WEB-INF/lib to attempt to override APIs provided by Tomcat.

If an ordinary class exists in WEB-INF/classes and also exists in a JAR in WEB-INF/lib, the class in WEB-INF/classes usually takes precedence under the default loading model. Even so, this is a broken packaging state: do not rely on this precedence to maintain two different copies of the same class.

### 5.2. Order Between JARs Is Not a Version Contract

Tomcat may search WEB-INF/classes before JARs in WEB-INF/lib, but it does not guarantee an order among JARs that an application should rely on. If two JARs both contain com.example.PriceCalculator or the same resource name, which copy gets selected may differ after a rebuild/redeploy.

Keep the dependency tree consistent, exclude duplicate dependencies, and keep only a single copy of each class/library in the WAR. Do not use filenames like a-library.jar or z-library.jar to try to control classloading order.

### 5.3. When to Use delegate=true?

Tomcat allows configuring Loader with delegate=true to try loading classes from the parent before the web application's classpath area:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

The default value of delegate is false. Do not enable delegate=true just as a quick fix for NoSuchMethodError; this can cause all applications to pull classes from the Common ClassLoader first, causing library versions packaged in the WAR to be ignored.

Prefer resolving duplicate dependencies at build time or removing inappropriate JARs from the Tomcat-level classloader. Only change Loader delegation when you fully understand all applications sharing the runtime and have compatibility tests.

## 6. Boundary Between Application Libraries and Container Libraries

A dependency can be placed in WEB-INF/lib or in Tomcat's lib, depending on who needs to use it:

| JAR Location | Typical Scope | When Appropriate |
|---|---|---|
| WEB-INF/lib | Dedicated to one web application | Most business, framework, and utility dependencies of the application |
| WEB-INF/classes | Dedicated to one web application | Compiled classes and unpackaged resources |
| CATALINA_BASE/lib | Tomcat instance level, visible to container and multiple apps | Shared container components, e.g., JDBC driver for JNDI resource factory |
| CATALINA_HOME/lib | Tomcat installation level | Core or shared libraries shipped with the installation; depends on instance management policy |
| Custom shared.loader | Shared across web applications per configuration | Intentional sharing with upgrade risk evaluated |

Do not place all application dependencies into CATALINA_HOME/lib to reduce WAR size. That approach easily causes conflicts between applications, forces upgrades to be coordinated across multiple teams, and makes rollbacks difficult.

### 6.1. Servlet API Is a Container-Provided Dependency

When writing Servlets for Tomcat 10.1, code uses the jakarta.servlet.* namespace. Tomcat 10.1 already provides the Servlet 6.0 API and implementation at runtime, so in Maven you should declare jakarta.servlet-api with scope provided.

Tomcat 9 uses the javax.servlet.* namespace; Tomcat 10.0/10.1/11 use the jakarta.servlet.* namespace with corresponding API levels. Changing major Tomcat versions may require recompiling or migrating namespaces in the application and dependencies.

Do not package an extra servlet-api.jar or jakarta.servlet-api.jar of another version into WEB-INF/lib to replace the container's API. Doing so does not make Tomcat upgrade its Servlet Specification version and can cause linkage errors.

### 6.2. Special Case: JDBC Driver Used via JNDI

If the application creates its own DataSource and connection pool within the Webapp ClassLoader, the JDBC driver can be a dependency in WEB-INF/lib; the application must manage registration, pool closure, and resource cleanup on undeploy.

If Tomcat creates a JNDI DataSource through a container resource factory, the JDBC driver typically needs to be placed in CATALINA_BASE/lib or a classloader visible to Tomcat internal classes. Placing the driver only in WEB-INF/lib may prevent Tomcat's factory from loading that driver.

This is an example of choosing the location based on resource ownership. Determine whether the pool is created by the application or by Tomcat, then place the driver according to the corresponding classloader model. Avoid keeping two versions of a JDBC driver in both Common ClassLoader and WEB-INF/lib without a clear, controlled reason.

## 7. Maven Project Organization and Mapping into a WAR

For a Maven project packaged as a WAR, the source structure is typically:

~~~text
catalog-app/
├── pom.xml
└── src/main/
    ├── java/
    │   └── com/example/catalog/CatalogServlet.java
    ├── resources/
    │   ├── config/app.properties
    │   └── messages_vi.properties
    └── webapp/
        ├── index.html
        ├── assets/css/app.css
        └── WEB-INF/web.xml
~~~

After Maven compiles and packages:

| Project Source | Location in WAR |
|---|---|
| src/main/java/**/*.java | Compiled classes in WEB-INF/classes by package |
| src/main/resources/** | Resource files copied into WEB-INF/classes |
| Compile/runtime dependencies packaged by WAR plugin | JARs in WEB-INF/lib |
| src/main/webapp/** | Root of WAR, including WEB-INF/web.xml |
| Provided or test dependencies | Not packaged into WEB-INF/lib under standard Maven WAR configuration |

Minimal pom.xml example for Tomcat 10.1 and Java 17:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>catalog</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>

    <build>
        <finalName>catalog</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The version numbers in the example illustrate packaging setup; before production deployment, choose supported Java, plugin, and dependency patch versions and check relevant security advisories.

When running:

~~~sh
mvn clean package
~~~

Maven produces the WAR at target/catalog.war. The WAR is expected to contain Servlet classes and resources in WEB-INF/classes, the commons-lang3 JAR in WEB-INF/lib, while jakarta.servlet-api is not packaged thanks to the provided scope.

### 7.1. Dependency Scopes and Deployment Consequences

| Maven Scope | Purpose | In WEB-INF/lib under standard WAR plugin |
|---|---|---|
| compile (default) | Present at compile and runtime | Yes, if it is a resolved JAR dependency |
| runtime | Needed only at runtime | Yes |
| provided | Compile against an API or library supplied by the environment | No |
| test | Used only for unit/integration tests | No |

Wrong scopes are a common cause of ClassNotFoundException. For example, marking a JSON library as provided even though Tomcat does not supply it will leave the WAR missing the JAR and may cause the application to fail on startup.

Conversely, leaving the Servlet API as compile can put the API JAR into WEB-INF/lib. Declare provided for libraries actually supplied by Tomcat, but do not use provided for arbitrary JARs that happen to exist on a developer machine.

### 7.2. Gradle WAR Plugin

With Gradle, the war plugin similarly packages classes/resources and runtime dependencies into an equivalent structure. Abbreviated example:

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
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

Dependencies declared in providedCompile are used for compilation but do not go into the WAR as runtime JARs. Inspect the actual WAR file instead of inferring everything from the build script, as other plugins can adjust dependency configurations.

## 8. Three Paths for Accessing Resources: Classpath, Web Resource, and Filesystem

A Tomcat application can read resources through several mechanisms. Choosing the API based on the nature of the resource allows the application to run when the WAR is packed, when deployed exploded, and when the context path changes.

| Need | Appropriate API | Example |
|---|---|---|
| Read a resource from WEB-INF/classes or a JAR | ClassLoader.getResourceAsStream | config/app.properties |
| Read a resource relative to a class/package | Class.getResourceAsStream | /templates/welcome.txt |
| Read a file by virtual path in the web application | ServletContext.getResourceAsStream | /WEB-INF/templates/email.html |
| List resources by web path | ServletContext.getResourcePaths | /assets/ |
| Read a configuration file outside the WAR | Files.newInputStream on configured Path | /etc/catalog/app.properties |

### 8.1. Classpath Resources Are Not Public URLs

For example, a file under WEB-INF/classes/config/app.properties is read via:

~~~java
InputStream input = getClass()
        .getClassLoader()
        .getResourceAsStream("config/app.properties");
~~~

This does not create an HTTP URL /catalog/config/app.properties. Classpath resources and public resources are two different namespaces. A resource can only be public via URL if it is placed in a servable web resource area or if the application explicitly provides an endpoint returning that content.

### 8.2. Same Resource Name Across Multiple JARs

Some libraries use Java ServiceLoader, META-INF/services files, resource bundles, or XML configurations. If two JARs both contain META-INF/services/com.example.Plugin, ServiceLoader can read multiple resource providers; if code calls getResource() instead of getResources(), it may see only one copy.

Do not merge JARs into a fat JAR using an arbitrary ZIP tool when multiple identically named resources exist. Merging can lose META-INF/services files or overwrite library configurations. For traditional WARs, prefer keeping each dependency as a separate JAR in WEB-INF/lib and verify SPI data at build time.

### 8.3. Why Can getRealPath Cause Errors?

ServletContext.getRealPath("/WEB-INF/classes/config/app.properties") attempts to obtain a filesystem path for the resource. The result can be null if the container has no way to represent the resource as a regular file, such as when the WAR is not unpacked.

If you only need the content, use getResourceAsStream instead of assuming the WAR sits on disk at a fixed path. If you need to write files, save them in a writable data area outside the WAR with explicitly managed permissions, not inside WEB-INF/classes.

## 9. Automatic Discovery of Components in WEB-INF/lib

In addition to loading classes when called directly by the application, Tomcat can scan JARs in WEB-INF/lib during startup to locate web application metadata.

Types of metadata to note:

- Annotations such as WebServlet, WebFilter, and WebListener per the Servlet Specification.
- META-INF/web-fragment.xml inside a JAR, used to contribute web application configuration.
- META-INF/services/jakarta.servlet.ServletContainerInitializer for the ServletContainerInitializer mechanism.
- META-INF/*.tld or TLDs in JSP/JSTL libraries to provide tag libraries.
- META-INF/resources to provide static library resources under the web resource root.

Example JAR:

~~~text
WEB-INF/lib/catalog-ui.jar
├── META-INF/web-fragment.xml
├── META-INF/services/jakarta.servlet.ServletContainerInitializer
├── META-INF/resources/catalog-ui/theme.css
└── com/example/catalog/ui/UiInitializer.class
~~~

Not every JAR has these metadata files. However, a change to the list of JARs to scan can drop Servlet mappings, Listeners, or tag libraries even though the classes still exist on the classpath.

### 9.1. JarScanner, JarScanFilter, and Startup Optimization

Tomcat uses JarScanner along with JarScanFilter to determine which JARs to inspect for each kind of metadata. The catalina.properties file contains filter properties such as:

~~~properties
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=...
tomcat.util.scan.StandardJarScanFilter.jarsToScan=...
~~~

These are illustrative values, not complete configurations to copy into production. The default list depends on the Tomcat version; overriding it can replace the entire list rather than appending to it.

If you want to reduce startup time, measure scan duration and check specifically which JARs contain necessary metadata before tuning. Do not skip all JARs of a framework simply because they are large. One change can prevent a ServletContainerInitializer or web fragment from being applied without raising an obvious missing-class error.

### 9.2. web.xml and Annotation Declarations

WEB-INF/web.xml can contain the application descriptor, while JARs in WEB-INF/lib can contribute web-fragment.xml. Descriptor merging, metadata-complete, and fragment ordering are defined by the Servlet Specification.

When a Servlet or Filter does not register as expected even though the JAR is in the right directory, check:

1. Jakarta or Javax package namespace of the classes and metadata.
2. Whether the web fragment is located at META-INF/web-fragment.xml.
3. The metadata-complete and absolute-ordering settings in web.xml.
4. JarScanFilter rules and scan logs.
5. The Servlet Specification version implemented by Tomcat.

## 10. Dependencies and Versions Must Be Controlled at Build Time

A WAR should be the output of a reproducible build process. If each server copies different JARs into WEB-INF/lib manually, the same application release can behave differently between staging and production.

Example of duplicate dependencies:

~~~text
WEB-INF/lib/
├── jackson-core-2.16.x.jar
├── jackson-databind-2.17.x.jar
├── jackson-annotations-2.15.x.jar
└── jackson-core-2.18.x.jar
~~~

This illustrates an error structure: modules may be incompatible across versions, and the two jackson-core JARs contain many duplicate classes. In practice, versions should be centrally managed via Maven dependencyManagement, BOM, or Gradle version catalog/platform, along with dependency locking per project policy.

Do not rely on one JAR appearing earlier or later in directory listing order. Fix the dependency tree, exclude unwanted versions, and rebuild the WAR.

### 10.1. Distinguishing Common Classloading Errors

| Error | Common Meaning | What to Investigate |
|---|---|---|
| ClassNotFoundException | The loader was asked to look up a class by name and could not find it | Whether the JAR is packaged, package name, scope, classloader |
| NoClassDefFoundError | The JVM could not define or load a referenced class; may be due to a missing dependency or earlier initialization failure | Cause chain, static initializer, transitive JARs |
| NoSuchMethodError | Code was compiled against one API version but runtime loaded a different class lacking the matching method | JAR version, binary compatibility, actual loaded class |
| NoSuchFieldError | Runtime class lacks a field required by bytecode | Compile/runtime JAR version mismatch |
| ClassCastException | Object incompatible with cast target type, possibly because different classloaders defined the same class name | Code source, classloader identity, and shared API |
| ServiceConfigurationError | ServiceLoader read an invalid provider or could not load/instantiate the provider | META-INF/services, constructor, module/provider classpath |
| UnsupportedClassVersionError | Bytecode compiled for a newer Java version than the running JVM | Java compile target and Tomcat's Java runtime |

A NoClassDefFoundError does not necessarily mean the class file was deleted. If the class's static initializer failed during the first load attempt, subsequent uses can also trigger related errors. Read the root cause and the entire stack trace.

### 10.2. Two Classes with the Same Name Are Not Necessarily the Same Type

In the JVM, class identity depends on both the fully qualified name and the classloader that defined it. If catalog and admin both contain com.example.shared.Token loaded by two different Webapp ClassLoaders, those two classes do not share the same type identity.

Passing objects across classloader boundaries via a shared library, JMX, a container-level static cache, or reflection can cause ClassCastException even when the printed class names look identical. A safer design is to pass DTOs/interfaces owned by the same loader or communicate via well-defined APIs.

Do not move JARs into the Common ClassLoader arbitrarily just to avoid cast errors; doing so can create version conflicts across multiple applications.

### 10.3. Dependencies Providing Tomcat APIs

Do not mistakenly package APIs or implementations owned by Tomcat—such as Jakarta Servlet and JSP, or Catalina internal libraries—into WEB-INF/lib. APIs shifted namespace from javax to jakarta starting in Tomcat 10; an old JAR using javax.servlet will not run on Tomcat 10.1 merely by renaming the file.

Tomcat is a servlet container; it does not automatically provide all Jakarta EE APIs and implementations. If the application needs other technologies like JPA, Jakarta REST, or validation that Tomcat does not supply in your deployment model, manage those dependencies explicitly.

## 11. Classloader and Reload/Redeploy Lifecycle

When a web application reloads or redeploys, Tomcat may create a new Webapp ClassLoader to load the code and resources of the deployed version. However, an old classloader can remain retained in memory if live references still point to classes or objects it created.

Common sources retaining references:

- Threads created by the application that are not stopped when the Context stops.
- ThreadLocals still holding application objects on reused worker threads.
- JDBC drivers, Timers, schedulers, or executors not deregistered/shut down.
- Static singletons or caches in libraries loaded at the Common ClassLoader level holding application objects.
- MBeans, listeners, or callbacks registered without being unregistered.

As a result, the old classloader and part of the application heap cannot be reclaimed by the garbage collector, causing memory usage to grow across redeployments.

### 11.1. reloadable Is Not a Production Release Method

Tomcat has a Context attribute called reloadable. When enabled, Tomcat monitors changes in WEB-INF/classes and WEB-INF/lib and reloads the application when changes are detected.

~~~xml
<Context reloadable="false" />
~~~

The default value is false. Enabling reloadable incurs file-checking overhead and can cause unwanted disruptions in production. In real operations, build a new WAR, deploy via pipeline, and use a controlled restart/redeploy mechanism.

Do not edit classes or JARs directly in an exploded WAR directory and assume all threads will immediately use the new code. Already-loaded classes can persist until the context is reloaded or replaced.

### 11.2. Cleaning Up Application-Owned Resources

Applications must close resources they create in lifecycle callbacks, such as ServletContextListener.contextDestroyed. For ExecutorService, shut down properly; for JDBC pools, close the connection pool; for MBeans or callbacks, unregister them.

Tomcat includes warnings and attempts to mitigate certain kinds of memory leaks, but these should not be treated as a substitute for explicit cleanup in the application.

## 12. Inspecting the WAR Before Deployment

After building, use the JDK jar tool to inspect contents:

~~~sh
jar tf target/catalog.war
~~~

Look for the key path groups:

~~~text
WEB-INF/web.xml
WEB-INF/classes/com/example/catalog/CatalogServlet.class
WEB-INF/classes/config/app.properties
WEB-INF/lib/commons-lang3-3.17.0.jar
~~~

On Linux, you can filter the listing:

~~~sh
jar tf target/catalog.war | grep '^WEB-INF/classes/'
jar tf target/catalog.war | grep '^WEB-INF/lib/'
~~~

On PowerShell:

~~~powershell
jar tf .\target\catalog.war |
    Select-String '^WEB-INF/(classes|lib)/'
~~~

These commands only list archive contents without extracting or modifying built data.

### 12.1. Inspecting the Dependency Tree

With Maven:

~~~sh
mvn dependency:tree
~~~

Inspect direct and transitive dependency groups; focus on versions pulled in from multiple branches and misplaced provided scopes.

With Gradle:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
~~~

On Windows, gradlew.bat can be used. This command illustrates a Gradle-based project and is not a mandatory Tomcat step.

### 12.2. Determining Where a Class Is Actually Loaded From

When diagnosing JAR conflicts in a test environment, you can inspect a class's origin:

~~~java
import java.net.URL;
import java.security.CodeSource;
import org.apache.commons.lang3.StringUtils;

CodeSource source = StringUtils.class
        .getProtectionDomain()
        .getCodeSource();

URL location = source == null ? null : source.getLocation();
System.out.println("StringUtils loaded from: " + location);
~~~

The returned path helps determine whether the class is loaded from WEB-INF/lib or from a shared Tomcat location. Do not expose raw installation paths, internal configurations, or sensitive system information in public HTTP responses.

For deeper investigation, use JVM classloading analysis tools appropriate for the JVM version. Do not leave verbose class-loading logging enabled permanently in production because log volume and overhead can be very high.

### 12.3. Checking HTTP Access Permissions

With an application deployed at /catalog, run smoke tests:

~~~sh
curl -I http://localhost:8080/catalog/
curl -i http://localhost:8080/catalog/WEB-INF/web.xml
curl -i http://localhost:8080/catalog/WEB-INF/classes/config/app.properties
curl -i http://localhost:8080/catalog/WEB-INF/lib/commons-lang3-3.17.0.jar
~~~

Requests to WEB-INF must not receive internal file contents; Tomcat typically returns 404. For the root page /catalog/, the result depends on whether the application declares a welcome file or suitable Servlet mapping.

Do not treat a single 404 response as proof that the application deployed successfully. Check deploy logs and add an appropriate business endpoint or health endpoint to confirm classes and dependencies actually work.

## 13. Two Typical Scenarios

### 13.1. Missing Dependency When Moving from Developer Machine to Production Tomcat

A developer writes a Servlet using commons-lang3. In the IDE, the dependency is declared in the project and code runs. But when deployed, Tomcat reports:

~~~text
java.lang.NoClassDefFoundError:
    org/apache/commons/lang3/StringUtils
~~~

Investigation procedure:

1. Check whether WEB-INF/lib/commons-lang3-*.jar exists inside the WAR.
2. Check the Maven or Gradle dependency scope; was the dependency marked provided?
3. Verify that the deployed artifact is indeed the newly built WAR.
4. Check if multiple contexts or parallel versions are running and routing requests to an older build.
5. Rebuild the artifact with the proper runtime/compile scope and redeploy following the process.

Do not copy JARs into CATALINA_HOME/lib if the dependency serves only a single web application. Fixing the build configuration keeps the WAR reproducible and independently rollbackable.

### 13.2. JAR Conflict After Adding a Shared Library

Two applications use different versions of a JSON library. Initially, each WAR packaged its own JAR and ran normally. During an operational change, one copy of the JSON library was copied into CATALINA_BASE/lib to be shared; afterwards, one application threw NoSuchMethodError.

Analysis approach:

1. Identify the failing class and method signature in the stack trace.
2. Determine where the class was loaded from using CodeSource or JVM tools.
3. Check for JARs with duplicate names/classes in WEB-INF/lib and CATALINA_BASE/lib.
4. Check the delegate setting and APIs that might be prioritized by the parent loader.
5. Remove unnecessary global dependencies or standardize versions if sharing is mandatory.

This illustrates how a classloading error can stem from placing a valid JAR file in the wrong scope even when the WAR itself is validly packaged.

## 14. Security and Dependency Hygiene

Classes/JARs in WEB-INF are not served directly over HTTP, yet a vulnerable JAR can still affect the application when its classes execute. Therefore, security must be managed at both build time and runtime:

- Inventory direct and transitive dependencies, including patches and distribution licenses.
- Pin or manage versions in a controlled manner; do not download arbitrary JARs from unverified sources.
- Eliminate JARs with duplicate classes and remove unused dependencies.
- Inspect META-INF/resources inside JARs to avoid accidentally exposing unnecessary frontend files or metadata.
- Do not include .env files, private keys, tokens, or database passwords in WEB-INF/classes or WEB-INF/lib of release artifacts.
- Ensure the Tomcat service account only has the filesystem permissions needed to read the WAR and resources.
- Avoid swapping JARs directly in a running application directory; build a new artifact and deploy through a verified process.
- Keep checksums and build metadata to trace production artifacts back to source.

Packaging resources into WEB-INF reduces the risk of direct access, but does not replace API authorization checks or centralized secret management.

## 15. Pre-Release and Post-Release Checklist

Before deployment:

1. Packaging is declared as war and Java/Servlet API compatibility with target Tomcat is verified.
2. Application classes appear under WEB-INF/classes with the correct package structure.
3. Resources read via the classpath appear at the proper path and encoding.
4. All required runtime dependencies are in WEB-INF/lib or in a clearly designed container-level location.
5. Tomcat's Servlet API/JSP API are declared provided, not packaged erroneously in the WAR.
6. No multiple JAR versions define duplicate classes.
7. JARs containing web-fragment, SCI, TLD, or META-INF/resources have been checked against actual needs.
8. No secrets or personal data that should not be released are in the WAR.
9. The WAR file has been inspected with jar tf and the dependency tree reviewed.
10. Checksum, version, and artifact rollback procedure are established.

After deployment:

1. Verify the Context started successfully with no classloading errors in the logs.
2. Test an endpoint that relies on libraries in WEB-INF/lib.
3. Test an endpoint that relies on classes and properties in WEB-INF/classes.
4. Verify direct URLs into WEB-INF do not return file contents.
5. Verify JNDI DataSources, resource factories, and JDBC drivers if used by the application.
6. Monitor classloader/memory behavior on reload or redeploy to detect threads, pools, or static caches retaining references.

## 16. Conclusion

WEB-INF/classes is the classpath root for an application's compiled classes and loose resources; WEB-INF/lib holds the application's dedicated JAR dependencies. Tomcat includes both locations in the Webapp ClassLoader, allowing WARs to carry most of their own dependencies and giving multiple applications on the same Tomcat instance a degree of classpath isolation.

In the default configuration, Tomcat generally searches for application classes in WEB-INF/classes and then WEB-INF/lib before looking at typical container-level classes; container-managed Java/Jakarta APIs have special delegation exceptions. Shared libraries or JDBC drivers serving JNDI resource factories may need to reside at the Tomcat level, but this should be a deliberate architectural choice.

Stable packaging begins at build time: set proper Maven/Gradle scopes, choose compatible versions, inspect WAR contents, avoid relying on JAR ordering, and clean up resources when the Context stops. These principles reduce runtime errors and make WAR deployment, upgrades, and rollbacks predictable.

## 17. Official References

- Apache Tomcat 10.1 - Web Application Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 - The Loader Component: https://tomcat.apache.org/tomcat-10.1-doc/config/loader.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - The Resources Component: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 - JNDI DataSource How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Apache Tomcat 10.1 - JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 - Manager App How-To: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Jakarta Servlet 6.0 specification: https://jakarta.ee/specifications/servlet/6.0/
