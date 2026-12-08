# Traditional WAR Packaging vs. Executable JAR

Java web applications can be packaged in multiple ways. For standalone Apache Tomcat installations, the standard deployment format is **WAR (Web Application Archive)**. Another option is an **executable JAR** bundling the application together with an embedded servlet container, commonly seen in Spring Boot. While both artifacts can serve HTTP traffic, they differ in startup models, configuration management, classloaders, and operations.

Before building, you must decide who is responsible for starting Tomcat:

- With a traditional WAR, an external Tomcat instance is already running and loads the application into a Context.
- With an executable JAR, the application itself starts an embedded Tomcat inside the Java process.
- With a Spring Boot executable WAR, the same artifact can run via `java -jar` or be deployed to an external servlet container if configured compatibly.

Not every JAR with a `Main-Class` is a web server. A JAR only becomes an executable web application when it includes or can access a servlet container and has bootstrap code to start that container. Standard standalone Tomcat expects a WAR; you cannot drop a Spring Boot executable JAR into `webapps` and expect Tomcat to deploy it as a WAR.

## 1. Two Deployment Models

### 1.1. Traditional WAR on Standalone Tomcat

Tomcat is installed and started separately. The application is built into a WAR and deployed to a Tomcat Host. The container manages Connectors, classloaders, Contexts, Servlets, Filters, Listeners, sessions, and server-level configured resources.

~~~mermaid
flowchart TD
    O[Operator / deployment pipeline] --> W[orders.war]
    W --> D[Tomcat appBase /webapps]
    T[Tomcat process] --> C[Connector]
    T --> H[Host]
    H --> X[Application Context]
    D --> X
    C --> X
    X --> S[Servlet / Filter / application]
    U[Client] --> C
~~~

In this model, the WAR does not carry its own Tomcat runtime. The host or deployment platform provides Tomcat and the Java runtime. Multiple WARs can run within the same Tomcat instance, each with its own Context and webapp classloader.

### 1.2. Executable JAR with Embedded Tomcat

With an executable JAR, the application packages its classes, application libraries, Spring Boot libraries, and embedded servlet container into one artifact. Running `java -jar` invokes a bootstrap class; the application initializes embedded Tomcat and opens an HTTP port as configured.

~~~mermaid
flowchart TD
    O[Operator / deployment pipeline] --> J[orders-app.jar]
    J --> JVM[Java process]
    JVM --> B[Application bootstrap]
    B --> E[Embedded Tomcat]
    E --> C[Connector]
    C --> S[Servlet / Filter / application]
    U[Client] --> C
~~~

In this model, each application normally runs in its own Java process with its own embedded container. The application manages the embedded container lifecycle itself; the OS or orchestrator supervises the JAR process.

### 1.3. Executable WAR

Spring Boot supports building executable WARs. The artifact still carries a `.war` extension, can be launched with `java -jar`, and can also be deployed into an external servlet container if the application and dependencies are configured properly. Embedded container dependencies can be placed in `WEB-INF/lib-provided` so Spring Boot's bootstrap can use them when running standalone while an external servlet container does not load them as ordinary application libraries.

This is a Spring Boot-specific capability. A traditional WAR cannot automatically run via `java -jar`; conversely, an executable WAR is not guaranteed to be compatible with every external Tomcat version.

## 2. Traditional WAR Structure

A WAR is a ZIP archive structured per the Servlet specification. Example:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/orders/
    │       ├── OrderServlet.class
    │       └── OrderService.class
    └── lib/
        ├── orders-domain.jar
        ├── json-library.jar
        └── logging-library.jar
~~~

Role of each component:

| Component | Meaning |
|---|---|
| Resources at WAR root | Content servable as static resources unless blocked by protection rules |
| `META-INF/` | Archive metadata and Context descriptor if the app packages `META-INF/context.xml` |
| `WEB-INF/web.xml` | Application deployment descriptor |
| `WEB-INF/classes/` | Application classes and resources |
| `WEB-INF/lib/` | Dedicated JAR dependencies of the web application |
| `WEB-INF/tags/` | JSP tag files if used by the application |

Contents inside `WEB-INF` cannot be directly accessed by clients via URL. Tomcat uses this directory to load classes, libraries, and web configuration.

`web.xml` can be omitted if the application uses annotations or an appropriate component registration mechanism. However, dependencies and the Servlet namespace must still match the target Tomcat version.

## 3. Building a Traditional WAR

### 3.1. Choosing the Right Servlet API for Tomcat

The application must compile against the Servlet API provided by Tomcat. For example, Tomcat 9 belongs to the `javax.servlet` generation, whereas Tomcat 10+ uses the `jakarta.servlet` namespace. Do not package the Servlet API into the WAR as a normal runtime library; declare the dependency with `provided` scope so the compiler has the API while the container supplies it at runtime.

Example Maven dependency for a Jakarta Servlet application:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Version 6.0.0 is an example for a runtime supporting Jakarta Servlet 6.0. Consult the compatibility matrix for your exact Tomcat branch and Java version before selecting dependencies. Applications targeting Tomcat 9 must use the matching `javax` Servlet API—simply renaming imports without updating dependencies will not work.

### 3.2. Maven Configuration

For a standard Servlet/Jakarta Servlet application, Maven can use packaging `war`:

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

    <build>
        <finalName>orders</finalName>
        <plugins>
            <plugin>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Plugin and API versions in the example should be adjusted to match your project toolchain. Run:

~~~bash
mvn clean package
~~~

The artifact is typically generated at:

~~~text
target/orders.war
~~~

If the project uses a framework such as Spring MVC, add the framework dependencies and corresponding build plugins. Do not include embedded Tomcat in a traditional WAR if the goal is for standalone Tomcat to provide the servlet container, unless intentionally packaging an executable WAR.

### 3.3. Gradle Configuration

With Gradle Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'war'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
~~~

Build:

~~~bash
./gradlew clean war
~~~

The artifact typically lands in `build/libs/`. In Gradle, `providedCompile`/`providedRuntime` usage depends on the dependencies and plugins in use; verify the War plugin configuration for your current Gradle version. The Servlet API must appear on the compile classpath without being packaged as an application runtime dependency.

## 4. Deploying a WAR to Tomcat

### 4.1. Identifying appBase and Context Path

A Host in Tomcat has an `appBase` attribute, typically `webapps` in CATALINA_BASE. Placing `orders.war` into appBase lets Tomcat deploy the application at context path `/orders` per deployment rules.

Common names:

| Artifact Name | Typical Corresponding Context Path |
|---|---|
| `orders.war` | `/orders` |
| `ROOT.war` | `/` |
| `admin.war` | `/admin` |

The context path also depends on Host configuration and external Context descriptors. Do not infer URLs solely from the WAR filename if the Host uses custom deployment settings.

### 4.2. Deploying by Copying the WAR

Common workflow:

1. Build the WAR and verify the artifact.
2. Back up or retain the running version for rollback.
3. Transfer the WAR into the proper Host's appBase.
4. Let the Host deploy automatically if `autoDeploy`/`deployOnStartup` is enabled, or use the configured management process.
5. Monitor deploy logs and Context status.
6. Call the health endpoint and verify business functionality after deploy.

Linux example:

~~~bash
cp target/orders.war /opt/tomcat/webapps/orders.war
~~~

The path above is illustrative only. Use your actual CATALINA_BASE/appBase, a deployment account with appropriate permissions, and a release workflow that avoids Tomcat reading an incomplete artifact during copying. In pipelines, copy to a temporary name and perform an atomic rename on the same filesystem if supported by the platform.

### 4.3. Unpacking the WAR

When `unpackWARs` is enabled, Tomcat unpacks the WAR into an application directory alongside the archive. This enables accessing resources and classes via directory structure, though disk space and write permissions must be accounted for.

When Tomcat deploys from a WAR, do not edit the unpacked directory directly as a long-term update practice. On redeploy, contents may be regenerated from the WAR. Treat the WAR artifact as an immutable release source.

### 4.4. Using Tomcat Manager

Tomcat Manager can deploy, reload, undeploy, and inspect application state via web UI or text API if installed and enabled. It is a sensitive administrative tool:

- Enable only when operationally required.
- Restrict user privileges to required roles only.
- Restrict access by network/IP or place behind a secure management channel.
- Use HTTPS and properly managed secrets.
- Never expose Manager to the public Internet.

Do not embed Manager credentials in scripts or public repositories. For production environments, prefer authenticated, audited deployment pipelines rather than granting broad administrative access.

## 5. Executable JAR with Spring Boot and Embedded Tomcat

### 5.1. Executable JAR Structure

A Spring Boot executable JAR has a different layout from a standard Java JAR:

~~~text
orders-app.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/
│   └── ...
└── BOOT-INF/
    ├── classes/
    │   ├── com/example/orders/OrdersApplication.class
    │   └── application.yml
    └── lib/
        ├── spring-boot-*.jar
        ├── spring-webmvc-*.jar
        ├── tomcat-embed-core-*.jar
        └── other-dependencies.jar
~~~

Application classes reside in `BOOT-INF/classes`; dependencies reside in `BOOT-INF/lib`. The Boot loader reads the manifest and launches the application with the appropriate classloader. Exact loader and manifest layout may vary across Spring Boot generations.

### 5.2. Declaring the Application

Spring Boot example:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

With the `spring-boot-starter-web` dependency, Spring Boot includes embedded Tomcat as the default runtime unless excluded or replaced by the project. When `SpringApplication.run()` executes, the application creates the embedded web server and starts the Connector as configured.

### 5.3. Maven Creating an Executable JAR

Example core sections of pom.xml:

~~~xml
<packaging>jar</packaging>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

When using the Spring Boot parent or configuring the plugin properly, the `repackage` goal binds to the package lifecycle to build an executable archive. Run:

~~~bash
mvn clean package
java -jar target/orders-1.0.0.jar
~~~

Actual filenames depend on `artifactId`, `version`, and `finalName`. If the project does not inherit from the Spring Boot parent, configure plugin executions to run the `repackage` goal; declaring the plugin without executing repackage can produce a regular JAR lacking the Boot loader.

### 5.4. Gradle Creating an Executable JAR

With the Spring Boot Gradle plugin, the `bootJar` task produces an executable JAR:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~

Build and run:

~~~bash
./gradlew clean bootJar
java -jar build/libs/orders-1.0.0.jar
~~~

Replace placeholders with plugin versions compatible with your Java version and project dependencies. The `bootJar` task differs from the regular `jar` task: it packages dependencies and the Boot loader in executable format.

## 6. Building a WAR for a Spring Boot Application

Spring Boot can run inside embedded Tomcat or deploy to standalone Tomcat. To build a WAR for external deployment, the application needs a bootstrap compatible with servlet containers.

### 6.1. Extending SpringBootServletInitializer

Example:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

`main()` serves standalone execution. `configure()` supplies the configuration source when an external servlet container initializes the application. Package and class names must match your project; older Spring Boot versions used a different bootstrap package, so verify documentation for your exact version.

### 6.2. Maven Packaging a WAR

Example:

~~~xml
<packaging>war</packaging>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

`provided` scope indicates the external servlet container supplies Tomcat when the WAR is deployed. The Spring Boot Maven plugin can produce an executable WAR; embedded container dependencies are placed into `WEB-INF/lib-provided` for use when launched via `java -jar`.

Build:

~~~bash
mvn clean package
~~~

If the project intentionally supports both modes, the `.war` artifact should be verified in both:

~~~bash
java -jar target/orders-1.0.0.war
~~~

and deployed into a compatible Tomcat instance. A successfully built WAR does not guarantee both modes run; test both embedded bootstrap and external servlet container bootstrap.

### 6.3. Gradle Packaging a WAR

With the Spring Boot Gradle plugin:

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
}
~~~

Build using:

~~~bash
./gradlew clean bootWar
~~~

`providedRuntime` marks embedded Tomcat as provided by the container on external deployment. The Spring Boot plugin can place this dependency into `WEB-INF/lib-provided` so the executable WAR still runs standalone. Verify the task, dependency configuration, and output for your exact Gradle/Spring Boot version.

## 7. Comparing Traditional WAR and Executable JAR

| Criterion | WAR on Standalone Tomcat | Executable JAR with Embedded Tomcat |
|---|---|---|
| Artifact | `.war` | Executable `.jar` |
| Who starts Tomcat | Administrator/service manager starts external Tomcat | Application starts embedded Tomcat |
| Deployment unit | A Context inside a Tomcat instance | A Java process for the application |
| Container runtime | Installed and managed outside the artifact | Packaged alongside application dependencies |
| Multiple apps per process | Can deploy multiple WARs into one instance | Typically one process per JAR |
| Port configuration | Connector in server.xml or container mechanism | application properties/env and embedded server config |
| Logging/lifecycle | Integrated with Tomcat service and CATALINA_BASE | Integrated with application process lifecycle |
| Container upgrades | Shared Tomcat can be upgraded, requiring testing of all apps | Upgrade embedded Tomcat dependency and rebuild each app |
| Fault isolation | A Tomcat process failure can affect multiple WARs in the instance | Application processes are normally isolated |
| Best suited for | Centralized Tomcat environments, WAR deployment workflows | Container platforms, microservices, independent deployment |

Neither option is universally best for every organization. WAR fits when operations manages Tomcat as a shared platform or adheres to the traditional servlet container model. Executable JAR fits when each application must bundle its own runtime and deploy as an independent service.

## 8. Configuration and Resource Differences Between the Two Models

### 8.1. WAR on Standalone Tomcat

Several configurations can live outside the WAR:

- Connector, TLS, port, and bind address in server configuration.
- JNDI DataSources in Context descriptors or GlobalNamingResources.
- Logging configuration at the Tomcat level or centralized logging system.
- Host, context path, deployment, and resource mapping configs.
- Java options and memory flags of the Tomcat process.

The benefit is separating the application artifact from infrastructure configuration. However, external descriptors and environment variables must be kept in sync with the WAR to prevent configuration drift across nodes.

### 8.2. Executable JAR

Applications typically receive configuration through:

- `application.properties` or `application.yml` for non-sensitive defaults.
- Environment variables or command-line arguments for environment settings.
- A secret manager or platform secret injection for credentials.
- Service-level logging configuration and JVM options.
- Embedded Tomcat settings via Spring Boot properties or customizers.

For example:

~~~properties
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

These properties belong to Spring Boot and take effect only when the application uses the corresponding configuration. When running a WAR inside external Tomcat, network ports belong to Tomcat's Connector; `server.port` does not change the external container's port.

### 8.3. JNDI and DataSource

Traditional WARs often use JNDI resources managed by Tomcat. With an executable JAR, the application can configure its DataSource directly via Spring Boot with a connection pool bundled in the app. Spring Boot can also use JNDI if explicitly configured, though an embedded container does not automatically have GlobalNamingResources like an independently administered Tomcat server.

Choose one clear datasource management model. Avoid accidentally creating two pools for the same application—for example, both declaring a JNDI DataSource and letting the framework auto-create a pool from a JDBC URL.

## 9. Classloaders and Dependencies

### 9.1. Traditional WAR

Tomcat creates a webapp classloader per Context. Application classes live in `WEB-INF/classes` and dependencies live in `WEB-INF/lib`. The Servlet API and container-provided libraries belong to Tomcat's classloaders.

Do not package an extra copy of the Servlet API or Tomcat implementation into a WAR when the container already supplies that API. Two identically named classes loaded from different classloaders can cause cast errors, `ClassCastException`, `LinkageError`, or `NoSuchMethodError`.

### 9.2. Executable JAR

A Spring Boot executable JAR uses its Boot loader to load classes from `BOOT-INF/classes` and `BOOT-INF/lib`. Embedded Tomcat and runtime dependencies normally reside in the same artifact. Do not apply WAR `WEB-INF/lib` rules directly to an executable JAR.

### 9.3. Provided Dependencies

`provided` or `providedRuntime` means a dependency is expected to exist in the external runtime environment. If marked improperly:

- Missing dependencies in a WAR can prevent the application from running on Tomcat.
- Redundantly packaging container APIs can create classloader conflicts.
- An executable WAR may fail to run standalone if the embedded container is not placed in `lib-provided` per plugin rules.

After building, inspect the actual archive contents rather than merely reading the POM or build script.

## 10. Java, Tomcat, and Servlet Version Compatibility

Before choosing a packaging model, verify:

1. The Java runtime provided on the server.
2. The standalone Tomcat or embedded Tomcat version.
3. The Servlet/Jakarta Servlet version compiled against.
4. Namespace `javax.servlet` vs. `jakarta.servlet`.
5. Spring Boot and integrated framework versions.
6. JDBC drivers, logging providers, monitoring agents, and native libraries.

Tomcat 9 belongs to the `javax` Servlet generation; Tomcat 10+ uses the Jakarta namespace. Spring Boot 3+ uses Jakarta EE APIs; Spring Boot 2 applications generally belong to the `javax` generation. You cannot deploy a WAR using `jakarta.servlet` onto Tomcat 9 merely by adjusting Context config.

Executable JARs also carry Java and embedded Tomcat compatibility requirements. Running a JAR on the build machine does not prove the production runtime has the right Java version or port-binding permissions. Verify Java version, architecture, filesystem, timezone, truststore, and environment variables on the target platform.

## 11. Inspecting Artifacts Before Release

### 11.1. Inspecting a WAR

List archive entries:

~~~bash
jar tf target/orders.war
~~~

Minimum checks:

- `WEB-INF/classes` or application classes in appropriate dependency JARs are present.
- Application dependencies reside in `WEB-INF/lib`.
- No Servlet API or Tomcat implementation is packaged by mistake.
- `WEB-INF/web.xml`, `META-INF/context.xml`, and web fragments are in the right locations if used.
- For executable WARs, verify `WEB-INF/lib-provided` contains embedded container dependencies as expected.

### 11.2. Inspecting an Executable JAR

List entries:

~~~bash
jar tf target/orders-1.0.0.jar
~~~

Verify:

- `META-INF/MANIFEST.MF` and Main-Class/Start-Class per Boot loader are present.
- Application classes exist in `BOOT-INF/classes`.
- Runtime libraries exist in `BOOT-INF/lib`.
- Embedded Tomcat is present if Tomcat is expected.
- Required config resources or certificates are not missing.

### 11.3. Verifying Checksums and Saving Release Metadata

Compute SHA-256 or SHA-512 for the release artifact:

~~~bash
sha256sum target/orders.war
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\target\orders.war -Algorithm SHA256
~~~

Record checksum, version, commit/build identifier, and build timestamp in the release record. This identifies the exact deployed artifact and enables comparing nodes in production.

## 12. Post-Deployment Smoke Tests

### 12.1. WAR on Standalone Tomcat

After deployment:

1. Check Host and Context startup/deploy logs.
2. Confirm the Context started successfully.
3. Test the URL with its context path, e.g., `/orders/health`.
4. Verify JNDI resources and database connectivity if needed by the app.
5. Verify sessions, static resources, filters, and authentication.
6. Perform a redeploy/restart in a test environment to verify cleanup.

For example:

~~~bash
curl -i http://127.0.0.1:8080/orders/health
~~~

### 12.2. Executable JAR

Run the artifact:

~~~bash
java -jar target/orders-1.0.0.jar
~~~

After startup:

~~~bash
curl -i http://127.0.0.1:8080/health
~~~

URLs normally have no `/orders` context path unless `server.servlet.context-path` is configured. Check startup logs, port, health endpoint, datasource, graceful shutdown, and clean exit upon receiving signals from the service manager/orchestrator.

### 12.3. Testing Both Modes for Executable WARs

If an executable WAR is designed to run both standalone and externally deployed:

- Run `java -jar app.war` and verify the embedded container.
- Deploy the exact same WAR to the target external Tomcat version.
- Verify servlet namespace, bootstrap initializer, dependency scope, JNDI, and context configuration.
- Compare endpoints, sessions, security filters, and logging across both modes.

The two modes may use different environment configurations. Ensure the application does not implicitly depend on a JNDI resource available only on standalone Tomcat when running embedded.

## 13. Upgrades and Rollbacks

### 13.1. With Traditional WARs

WAR artifacts can be versioned and deployed to Tomcat nodes. When upgrading a shared Tomcat instance, test every WAR running on that instance because changes to Servlet API, Java, or classloaders can affect multiple applications.

Rollback typically means redeploying the previous WAR version and restoring the matching external configuration. If a release includes database schema changes, use backward-compatible migrations; reverting to an older WAR does not automatically revert the schema.

### 13.2. With Executable JARs

Each service normally has its own artifact bundling embedded Tomcat. Runtime upgrades can be done by rebuilding the JAR with a newer dependency version, testing, and deploying the new process. This allows upgrading services independently, though different services in the system may run different embedded Tomcat versions.

Rollback typically means restarting the previous JAR version with compatible configuration. Account for JVM flags, secret versions, database schemas, and inter-service API changes.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Copied executable JAR into `webapps` but Tomcat does not deploy | Standalone Tomcat expects a WAR or web application directory | Build a WAR or run the JAR as a standalone process |
| WAR misses classes when running on Tomcat | Dependency wrongly marked provided or unpackaged | Inspect `WEB-INF/lib` and dependency scopes |
| `ClassNotFoundException: jakarta.servlet...` | WAR uses Jakarta API on an incompatible container or wrong scope | Verify Tomcat/Servlet version and namespace |
| `NoSuchMethodError` after deploy | Framework/API version conflict or duplicate dependencies | Inspect dependency tree and JARs inside archive |
| Executable JAR cannot find main class | Repackage/bootJar not run or invalid manifest | Check plugin execution and manifest |
| JAR starts but cannot open port | Port already in use, wrong bind address, or insufficient permissions | Inspect logs, sockets, and server.port configuration |
| Spring Boot WAR fails on external Tomcat | Missing initializer or mispackaged embedded dependencies | Check SpringBootServletInitializer and WEB-INF/lib-provided |
| JNDI lookup fails when running executable JAR | Embedded container lacks JNDI resources of external Tomcat | Configure DataSource or naming resources explicitly for that mode |
| App works locally but fails in production | Java, environment, filesystem, secrets, or network differences | Compare runtime/config and verify health/dependencies |
| Multiple apps break after upgrading Tomcat | WARs share the container/API | Test compatibility across all apps before upgrading |

## 15. Choosing a Packaging Model

| Scenario | Usually Suitable Choice |
|---|---|
| Organization operates a centrally managed Tomcat farm | Traditional WAR |
| Application must use JNDI resources and ops-managed config | WAR on standalone Tomcat |
| Each service deploys and scales independently in a container platform | Executable JAR with embedded Tomcat |
| Want one Spring Boot artifact runnable standalone and deployable to a servlet container | Executable WAR, after testing both modes |
| Java web app not using Spring Boot, deployed to Tomcat | Traditional WAR |
| Need to upgrade embedded Tomcat independently per service | Executable JAR |

Decisions should rest on runtime ownership, deployment model, operational needs, compatibility, and security workflows. Do not pick executable JAR merely because it involves fewer file-copy steps; account for Java process management, logging, health checks, graceful shutdown, patching embedded Tomcat, and monitoring each service.

## 16. Release Checklist

- Choose explicitly whether the artifact is a traditional WAR, executable JAR, or executable WAR.
- Identify whether Tomcat is externally managed or embedded in the application.
- Verify Java, Tomcat, Servlet API, and `javax`/`jakarta` namespace compatibility.
- Mark Servlet API and container dependencies with appropriate scopes.
- Inspect actual archive structure and dependencies after building.
- Never package credentials or secrets inside the WAR/JAR.
- Separate environment configuration from the artifact when appropriate.
- Test on the exact production Tomcat/Java version.
- Verify startup logs, health endpoints, database access, and sessions.
- Record checksum, version, and release metadata.
- Prepare a rollback plan compatible with database migrations.
- For executable WARs, test both `java -jar` and external Tomcat deployment.

## 17. Takeaways

A **traditional WAR** is a web application deployed by standalone Tomcat into a Context. The external container supplies the Servlet API, classloaders, Connectors, and lifecycle. An **executable JAR** packages the application with embedded Tomcat and runs as an independent Java process. A Spring Boot **executable WAR** can support both modes when the initializer and dependency scopes are properly configured.

At build time, inspect the actual artifact: a WAR needs the `WEB-INF` layout, an executable JAR needs the Boot loader with `BOOT-INF`, and an executable WAR may include `WEB-INF/lib-provided`. At deployment time, verify the startup model, Java/Servlet compatibility, environment configuration, and health checks. Choosing the right artifact upfront keeps Tomcat cleanly managed, upgrades controlled, and rollbacks reliable.
