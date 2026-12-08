# WAR Structure and Exploded Application Directory

Apache Tomcat deploys Java web applications according to the Web Application model. An application can be packaged into a `WAR` (Web Application Archive) file or placed as an **exploded directory** (*exploded web application*). Both forms share the same content structure; they differ in how they are stored and how the artifact is delivered to the runtime environment.

Understanding WAR structure helps identify where Java classes, libraries, static resources, descriptors, and metadata reside. Understanding the exploded directory helps handle deployment, permissions, updates, and troubleshooting properly. This is foundational knowledge for building repeatable artifacts and deploying safely on Tomcat.

## 1. What is a WAR?

A WAR is an archive file in ZIP format that contains the contents of a web application following Java/Jakarta Servlet conventions. Tomcat reads the internal structure of the WAR to create a Web Application Context and load Java classes, libraries, resources, and deployment metadata.

Example filenames:

- `orders.war`: ordering application.
- `inventory.war`: inventory management application.
- `ROOT.war`: root application of a Host.

A WAR is a deployment artifact. It is not a standalone runnable Java file like an executable JAR; Tomcat provides the Servlet container, class loading, and HTTP runtime to run the application inside the WAR.

A properly structured WAR has the application directories directly at the root of the archive. You should not package an extra outer project directory that nests `WEB-INF` at the wrong level.

## 2. Standard Structure Inside a WAR

A web application can have a general structure like this:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── images/
│   └── logo.svg
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/
│   │       └── example/
│   │           └── orders/
│   │               └── OrderServlet.class
│   ├── lib/
│   │   ├── orders-service.jar
│   │   └── json-library.jar
│   ├── views/
│   │   └── order-detail.jsp
│   └── tags/
└── META-INF/
    ├── MANIFEST.MF
    └── context.xml
~~~

Not every application needs all of the files and directories above. For example, an application using annotations may not need `WEB-INF/web.xml`; an application that does not use JSP may not have `WEB-INF/views`. Key components:

| Component | Purpose |
|---|---|
| Root-level files | Resources accessible over HTTP such as HTML, CSS, JavaScript, and images |
| `WEB-INF/` | Contains internal application components, not directly accessible via URL |
| `WEB-INF/web.xml` | Deployment descriptor of the application |
| `WEB-INF/classes/` | Compiled Java classes and resources on the application classpath |
| `WEB-INF/lib/` | JAR dependencies of the application |
| `WEB-INF/views/` | May contain JSPs or internal views, typically accessed via forward |
| `META-INF/` | Archive metadata and platform/container integration metadata |

The standard directory names are `WEB-INF` and `META-INF`. On Linux, filesystems are typically case-sensitive, so `web-inf` or `Web-Inf` is not equivalent to `WEB-INF`.

## 3. WEB-INF and the Public Resource Boundary

`WEB-INF` is a special directory of a Web Application. The container does not allow clients to directly access its contents via URL.

For example:

- `https://example.com/orders/index.html` can serve the `index.html` file at the root level.
- `https://example.com/orders/WEB-INF/web.xml` is not allowed to return the file contents directly.
- `https://example.com/orders/WEB-INF/views/order-detail.jsp` cannot be requested directly from the browser.

If a JSP is placed in `WEB-INF/views`, a Servlet or controller can forward the request to the JSP using `RequestDispatcher.forward()`. This prevents users from calling the view page directly and bypassing business validation steps.

`WEB-INF` is not a filesystem permission mechanism. It is a web application HTTP resource access rule. The OS account running Tomcat still needs appropriate file permissions, and the application must still enforce business authorization checks.

## 4. WEB-INF/web.xml: Deployment Descriptor

`web.xml` describes the deployment components of the application, for example:

- Servlets and servlet mappings.
- Filters and filter mappings.
- Listeners.
- Context parameters.
- Session configuration.
- Welcome files.
- Security constraints and login configuration.
- References to resources such as JNDI.

Example Jakarta Servlet 6.0 descriptor:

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

    <servlet>
        <servlet-name>OrderServlet</servlet-name>
        <servlet-class>
            com.example.orders.OrderServlet
        </servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>OrderServlet</servlet-name>
        <url-pattern>/orders/*</url-pattern>
    </servlet-mapping>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
~~~

The descriptor must be compatible with the Servlet API supported by the Tomcat version. The example above uses Jakarta Servlet 6.0, suitable for Tomcat 10.1. Applications on Tomcat 9 use the `javax.servlet` namespace and a Servlet 4.0 descriptor.

An application can declare Servlets using annotations and omit `web.xml` if no additional descriptor configuration is needed. However, when `web.xml` exists, you must understand the rules for merging metadata with annotations and web fragments; the `metadata-complete` attribute can also affect metadata scanning.

## 5. WEB-INF/classes: Java Classes and Classpath Resources

Compiled Java classes are placed under `WEB-INF/classes`. The directory structure must reflect the class package.

Example class:

~~~java
package com.example.orders;

public class OrderService {
    // Business logic
}
~~~

The compiled file needs to be located at:

~~~text
WEB-INF/classes/com/example/orders/OrderService.class
~~~

If the application needs configuration files or resources read by the classloader, those files can reside in `WEB-INF/classes` following the corresponding package structure.

For example:

~~~text
WEB-INF/classes/
├── com/example/orders/OrderService.class
└── com/example/orders/messages.properties
~~~

The application can read the resource using the classloader:

~~~java
try (InputStream input =
         getClass().getClassLoader()
             .getResourceAsStream(
                 "com/example/orders/messages.properties")) {

    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }

    // Read resource content
}
~~~

Do not place secret files, private keys, or sensitive operational data in `WEB-INF/classes` if the WAR is stored in a repository, artifact registry, or shared across multiple environments. Environment-specific configuration should be externalized outside the artifact with read permissions granted to the service account.

## 6. WEB-INF/lib: Dependency Libraries

JARs required by the application at runtime are typically placed in `WEB-INF/lib`. Tomcat puts these libraries within the scope of the Web Application classloader.

For example:

~~~text
WEB-INF/lib/
├── orders-domain.jar
├── database-access.jar
├── jackson-databind.jar
└── logging-adapter.jar
~~~

Note the following:

- Package only dependencies needed at runtime.
- Do not package Servlet API or JSP API provided by Tomcat.
- Avoid packaging multiple versions of the same library.
- Inspect transitive dependencies brought into the WAR.
- Avoid putting Tomcat internal libraries into `WEB-INF/lib`.
- Verify the licenses and provenance of third-party libraries.

If `jakarta.servlet-api` or `javax.servlet-api` is packaged into the WAR as a normal runtime dependency, the application may encounter class loading conflicts or type errors between the application's API and the container-provided API. With Maven, the Servlet API dependency is typically declared with scope `provided`.

Example for an application targeting Tomcat 10.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

`provided` means the dependency is used for compilation and testing but is not packaged as an application runtime library. Choose an API version appropriate for the target Tomcat version.

## 7. META-INF and Metadata in Web Applications

`META-INF` at the WAR root contains archive metadata. Some common files:

| Path | Purpose |
|---|---|
| `META-INF/MANIFEST.MF` | Archive metadata, such as build or version information |
| `META-INF/context.xml` | Tomcat-specific Context descriptor, if the deployment mechanism is configured to use it |
| `META-INF/services/` | Java Service Provider declarations for APIs supporting the SPI mechanism |

`META-INF/context.xml` is Tomcat-specific configuration, not a portable deployment descriptor replacing `WEB-INF/web.xml`. It can contain Context configuration such as Resource or Valve as needed. In production environments, an external Context descriptor placed outside the WAR under `CATALINA_BASE/conf/<Engine>/<Host>/` is generally easier to manage and change independently from the artifact.

Example external descriptor for the `orders` application:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── orders.xml
~~~

The content can reference a WAR located outside `appBase`:

~~~xml
<Context docBase="/srv/apps/orders/releases/orders.war" />
~~~

When using an external Context descriptor, the descriptor filename determines the context path according to Tomcat's deployment rules. Do not arbitrarily add a `path` attribute in this descriptor. Ensure `docBase` points to an existing artifact or directory and that the Tomcat account has read permission.

## 8. META-INF/resources in JAR Libraries

The Servlet specification supports web resources inside JAR libraries at:

~~~text
META-INF/resources/
~~~

Example of a UI component JAR:

~~~text
ui-components.jar
└── META-INF/
    └── resources/
        ├── ui/
        │   ├── widget.css
        │   └── widget.js
        └── images/
            └── icon.svg
~~~

These resources can be served as Web Application resources under Servlet rules. This mechanism is useful for libraries packaging CSS, JavaScript, images, or UI assets used by the application.

Do not confuse `META-INF/resources` with `WEB-INF`: the former is how libraries contribute web resources, whereas `WEB-INF` holds internal components that cannot be accessed directly.

## 9. Exploded Web Application Structure

An exploded web application is the WAR contents unpacked into a directory. For example:

~~~text
$CATALINA_BASE/webapps/
└── orders/
    ├── index.html
    ├── assets/
    │   ├── app.css
    │   └── app.js
    ├── WEB-INF/
    │   ├── web.xml
    │   ├── classes/
    │   │   └── com/example/orders/OrderServlet.class
    │   └── lib/
    │       ├── orders-service.jar
    │       └── json-library.jar
    └── META-INF/
        └── MANIFEST.MF
~~~

If the directory resides in the Host's `appBase`, the directory name typically determines the context path. For example:

| Directory Name | Context Path |
|---|---|
| `orders/` | `/orders` |
| `inventory/` | `/inventory` |
| `ROOT/` | Root context `/` (empty string in the Servlet API) |

An exploded directory has the same content structure as a WAR. The difference is that the filesystem exposes individual files, which is convenient for inspection, setting permissions, or serving resources directly.

Do not add an extra outer wrapper directory level. Incorrect example:

~~~text
orders/
└── orders/
    ├── index.html
    └── WEB-INF/
~~~

In the incorrect example, Tomcat sees the `orders` directory at the first level but does not find `WEB-INF` at the application root. Place `WEB-INF`, `META-INF`, and public resources directly under the application directory.

## 10. How Does Tomcat Unpack a WAR?

The `unpackWARs` attribute on Host determines whether Tomcat unpacks a WAR into an exploded directory upon deployment.

For example:

~~~xml
<Host
    name="shop.example.com"
    appBase="webapps"
    unpackWARs="true"
    autoDeploy="true"
    deployOnStartup="true">
</Host>
~~~

With `unpackWARs="true"`, Tomcat typically unpacks the WAR into a directory of the same name inside `appBase`. This creates an exploded application so the container can access files via the filesystem.

With `unpackWARs="false"`, Tomcat can deploy directly from the WAR without creating a full unpacked copy in `appBase`. However, the application may still need `work`, `temp`, log areas, and other runtime data. This option should not be interpreted as Tomcat writing no files to disk at all.

Related attributes:

| Attribute | Role |
|---|---|
| `appBase` | Directory containing WARs and exploded applications of the Host |
| `unpackWARs` | Whether to unpack WARs upon deployment |
| `autoDeploy` | Whether to watch for changes and deploy while Tomcat is running |
| `deployOnStartup` | Whether to deploy applications found when the Host starts |

These options must be considered together with the release process. If a pipeline deploys immutable artifacts and performs explicit restarts/redeploys, auto-deploy can be disabled to prevent Tomcat from observing a partially copied file.

## 11. WAR Naming and How Tomcat Determines the Context Path

When deploying a WAR in `appBase`, Tomcat typically derives the context path from the artifact filename:

| Artifact Name | Context Path |
|---|---|
| `ROOT.war` | `/` (empty context path) |
| `orders.war` | `/orders` |
| `inventory.war` | `/inventory` |
| `reports.war` | `/reports` |

For example:

~~~text
webapps/
├── ROOT.war
├── orders.war
└── inventory.war
~~~

The corresponding URLs can be:

- `https://shop.example.com/`
- `https://shop.example.com/orders/`
- `https://shop.example.com/inventory/`

The filename carries deployment semantics, not just a display name. If you rename `orders.war` to `order-api.war`, the default context path also changes to `/order-api`. Clients, reverse proxies, callback URLs, and health checks must be updated accordingly.

Tomcat supports parallel deployment by attaching a version to the artifact name, for example `orders##v2.war`. The context path remains `/orders`, while `v2` is the version identifier for the parallel deployment mechanism. Sessions and the timing for removing old versions must be managed according to parallel deployment rules.

## 12. WAR vs. Exploded Directory: Which Form Should You Use?

| Criterion | WAR | Exploded Directory |
|---|---|---|
| Distribution | A single artifact file | A directory tree |
| Content inspection | Requires listing or extracting the archive | Can be browsed directly |
| Immutability | Easy to checksum and store by version | Requires managing the entire file tree |
| Deployment | Copy or publish a single artifact | Synchronize multiple files/directories |
| Access permissions | Read permission on the WAR file and runtime areas | Read permission across the entire directory tree |
| Updates | Replace the artifact following a deploy process | Requires replacing the directory tree consistently |
| Best suited for | CI/CD, artifact repositories, versioned releases | Certain internal deployment models or controlled debugging |

A WAR is usually convenient for CI/CD because it produces a single artifact that can be checksummed, stored in a registry, and deployed identically across environments. An exploded directory is useful when inspecting file layout or deploying via directory synchronization mechanisms.

Whichever form you choose, do not modify files directly in an application serving live traffic. Updating files piecemeal can cause requests to read a half-old, half-new state. Create a complete new release and switch over through a controlled process.

## 13. Building a WAR with Maven

With Maven, a web project typically has packaging `war`. Common source layout:

~~~text
orders/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/orders/OrderServlet.java
        ├── resources/
        │   └── application.properties
        └── webapp/
            ├── index.html
            └── WEB-INF/
                └── web.xml
~~~

Example packaging and Servlet API declaration:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
</project>
~~~

Build:

~~~bash
mvn clean package
~~~

The artifact is typically generated at:

~~~text
target/orders-1.0.0.war
~~~

The Maven WAR Plugin takes web content from `src/main/webapp`, compiled classes from `target/classes`, and runtime dependencies to assemble the archive structure. Dependencies with scope `provided` are not packaged as runtime libraries in `WEB-INF/lib`.

The WAR filename can be adjusted in the build configuration. If you change the artifact name upon release, confirm the context path Tomcat will create from the new name.

## 14. Inspecting WAR Contents Before Deployment

You can use `jar` to list contents:

~~~bash
jar tf target/orders-1.0.0.war
~~~

Or use the corresponding ZIP tool:

~~~bash
unzip -l target/orders-1.0.0.war
~~~

Check the following points:

- `WEB-INF/` is at the archive root level.
- Java classes are present in `WEB-INF/classes`.
- Runtime dependencies are present in `WEB-INF/lib`.
- The Servlet API is not packaged with the wrong scope.
- `web.xml` and descriptors have the right namespace/version.
- No secret files, keystores, or production environment data are included.
- No temporary files, logs, build directories, or unnecessary source files are included.
- No two conflicting versions of the same dependency exist.
- Static resources are in their expected locations.

You can generate a checksum to verify the artifact across environments:

~~~bash
sha256sum target/orders-1.0.0.war
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\target\orders-1.0.0.war -Algorithm SHA256
~~~

A checksum confirms the deployed file matches the built artifact. It does not replace artifact provenance verification, digital signatures, or access control processes for the artifact repository.

## 15. Deploying a WAR into appBase

With a Host using `appBase="webapps"`, you can deploy the WAR into:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

Tomcat can detect and deploy the application at startup or when `autoDeploy` is enabled. Upon successful deployment, the logs record that the Context has been deployed.

A basic deployment process:

1. Build the WAR from reviewed source.
2. Inspect the WAR structure and dependencies.
3. Generate a checksum and store the artifact in the release location.
4. Transfer the artifact to the server following an approved process.
5. Place the WAR in appBase in a way that avoids having Tomcat read a partially copied file.
6. Monitor deploy logs and confirm Context startup.
7. Run smoke tests for critical endpoints.
8. Monitor error rates and logs after release.

If `autoDeploy` is enabled, copying a large WAR file directly into appBase can cause Tomcat to detect the file before the copy finishes, depending on the deployment method and scan timing. You can upload to a staging directory outside appBase, verify the file, and then move/rename it into the deployment location using an operation appropriate for the OS and release workflow.

If deploying an exploded directory, construct the entire file tree in a staging location and then switch the whole tree using a controlled process. Do not synchronize files individually into a directory actively serving traffic.

## 16. Distinguishing appBase, docBase, and Context Descriptor

Three concepts that are often confused:

- `appBase` is the root directory the Host uses to locate deployed applications.
- `docBase` is the specific WAR or directory serving as the content source for a Context.
- A Context descriptor is a Context-specific configuration file that can be placed in `CATALINA_BASE/conf/<Engine>/<Host>/`.

For example:

~~~text
CATALINA_BASE/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── orders.xml
└── webapps/
    └── ROOT.war
~~~

Content of `orders.xml`:

~~~xml
<Context docBase="/srv/apps/orders/releases/orders-1.0.0.war" />
~~~

In this case, the Context descriptor is named `orders.xml`, so the application is bound to the `/orders` context path. `docBase` references the WAR at a location outside appBase.

Do not declare the same application simultaneously in multiple ways that cause Tomcat to deploy duplicate Contexts. In particular, if an external Context descriptor references `docBase`, place the artifact in a location compliant with deployment rules and avoid creating a duplicate copy inside appBase.

## 17. Runtime Directories Not Belonging to the WAR

Tomcat and the application can create files in runtime areas:

| Directory | Role |
|---|---|
| `CATALINA_BASE/logs` | Tomcat and application logs per configuration |
| `CATALINA_BASE/temp` | Temporary files |
| `CATALINA_BASE/work` | Working data, such as compiled JSPs |
| `CATALINA_BASE/webapps` | WARs or exploded applications when used as appBase |
| Dedicated data directory | Uploads, exports, or business files requiring long-term retention |

Files generated in `work` or `temp` are not source components of the WAR. For instance, JSPs can be compiled by Tomcat into servlet classes and stored in the work directory. Do not edit these generated files to change application logic; modify the source and rebuild the WAR.

Do not store business data requiring long-term retention in `temp` or `work`. During redeployment or runtime cleanup, these directories may be deleted and recreated.

## 18. Access Permissions and Artifact Protection

The Tomcat account typically needs read access to the WAR or exploded application tree. Write permissions depend on the deployment approach:

- If Tomcat unpacks the WAR itself, it needs write access to the extraction target.
- If the pipeline prepares the exploded directory ahead of time, Tomcat usually only needs read access to the application contents.
- Tomcat needs write access to runtime directories such as `logs`, `temp`, and `work`.
- The deployment account may be a different account from the one running Tomcat.

Do not grant write permissions across the entire installation tree to the Tomcat process if unnecessary. If the application is compromised, broad write permissions could allow code running in the JVM to modify artifacts or configurations.

Protection principles:

- Do not package passwords, API tokens, private keys, or production keystores into the WAR.
- Do not place user-uploaded files in a directory that could be executed as a new application.
- Restrict write permissions to appBase and Context descriptors.
- Verify artifact provenance and checksums.
- Scan dependencies and check library licenses.
- Do not allow end users to upload WARs or JARs into deployment locations.
- Separate runtime data from immutable artifacts.

## 19. Common Packaging and Deployment Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Tomcat reports `WEB-INF/web.xml` or classes not found | Archive has an extra outer wrapper directory, wrong level structure | Use `jar tf` and check the position of `WEB-INF` |
| Context fails to deploy | Corrupted WAR, invalid filename, or descriptor error | Check ZIP integrity, startup/deploy logs, and `web.xml` |
| `ClassNotFoundException` | Missing JAR or class in wrong package path | Inspect `WEB-INF/classes` and `WEB-INF/lib` |
| `NoClassDefFoundError` or linkage error | Missing dependency, duplicate versions, or incompatible namespace | Inspect dependency tree and WAR contents |
| `ClassCastException` related to Servlet API | Container API packaged or `javax` and `jakarta` mixed | Check dependency scope and API version |
| 404 after renaming WAR | Context path changed with artifact name | Check URL, proxy routes, and health checks |
| Application still runs old code | Stale exploded directory, version-pinned session, or incomplete deploy | Check artifact, Context version, and deploy logs |
| Tomcat does not unpack WAR | `unpackWARs` or appBase permissions inappropriate | Check Host config and service account permissions |
| Static resource fails to load | File inside `WEB-INF`, wrong casing, or altered static mapping | Check archive path, DefaultServlet, and URL |
| JSP compilation error | Issue with JSP, dependency, or work directory permissions | Check Jasper logs and `CATALINA_BASE/work` |

When troubleshooting, verify that the artifact was built properly before changing Tomcat configuration. A WAR missing classes or having wrong dependencies cannot be fixed by increasing threads or changing the Connector.

## 20. Acceptance Checklist for WAR and Exploded Applications

Before release, verify:

- [ ] The WAR has the correct structure and `WEB-INF` is at the root level.
- [ ] `web.xml` uses the right Servlet namespace and version if present.
- [ ] Java classes are in the correct package paths under `WEB-INF/classes`.
- [ ] Runtime dependencies are in `WEB-INF/lib`.
- [ ] Container-provided Servlet/JSP APIs are not packaged redundantly.
- [ ] No secrets, private keys, logs, or environment data are inside the WAR.
- [ ] Public resources and internal resources are placed in the right locations.
- [ ] The context path derived from the WAR/directory name matches the expected URL.
- [ ] `appBase`, `docBase`, `unpackWARs`, and `autoDeploy` fit the deployment workflow.
- [ ] The Tomcat account has read permission on the artifact and write permission only on the proper runtime directories.
- [ ] The artifact has a checksum and is stored by version.
- [ ] Deployed on staging and smoke tests passed.
- [ ] A rollback plan exists to revert to a previously accepted artifact.

A WAR is a convenient packaging unit for distributing and deploying web applications; an exploded directory is its unpacked representation with the same content structure. By understanding `WEB-INF`, `META-INF`, `classes`, `lib`, context paths, and runtime directories, you can produce consistent artifacts, assign proper permissions, and deploy Tomcat through a repeatable process.
