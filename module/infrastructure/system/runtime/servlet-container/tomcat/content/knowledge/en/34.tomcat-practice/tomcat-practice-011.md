# Deploying Spring Boot Applications as JAR and WAR on Apache Tomcat

Spring Boot supports two common ways to run web applications: an executable JAR with an embedded servlet container, or a WAR deployed to a standalone Apache Tomcat installation. Both serve HTTP requests, yet they differ in how Tomcat starts, who manages the runtime, where connectors are configured, and how application lifecycles work.

This lab builds a small Spring Boot MVC application, runs it as a JAR, and then converts it to a WAR deployed on an external Tomcat instance. You will configure Maven or Gradle, inspect artifacts, deploy, verify endpoints, and troubleshoot common issues.

## 1. Understanding the Two Execution Models

### 1.1. Executable JAR with Embedded Tomcat

When a project includes `spring-boot-starter-web`, Spring Boot normally pulls in embedded Tomcat as its default servlet container. The Spring Boot build plugin packages the application, dependencies, and Boot loader into a directly runnable JAR:

~~~text
java -jar application.jar
        |
        v
Spring Boot launcher
        |
        v
Spring Application
        |
        +---- Spring MVC / DispatcherServlet
        |
        +---- Embedded Tomcat
                    |
                    +---- Connector
                    +---- Servlet engine
                    +---- HTTP request
~~~

Tomcat is created and managed inside the application process. Running `java -jar` boots the Spring context, starts the embedded server, and opens the configured HTTP port. When the Java process stops, embedded Tomcat stops with it.

This model suits self-contained services, container deployments, or environments where each service owns its runtime lifecycle. The application team controls the embedded Tomcat version via Spring Boot dependencies.

### 1.2. WAR on External Tomcat

With a WAR, the application is packaged in standard web application archive format. An independently installed and running Tomcat process loads the WAR:

~~~text
Tomcat service
      |
      v
External Tomcat
      |
      +---- Connector / HTTP port
      |
      +---- Host
              |
              +---- Web application context
                       |
                       +---- SpringBootServletInitializer
                       +---- Spring Application Context
                       +---- Spring MVC / DispatcherServlet
~~~

External Tomcat owns the connectors, HTTP/HTTPS ports, thread pools, web application classloader, and WAR deployment/undeployment. Spring Boot initializes its Spring context inside the servlet context provided by Tomcat.

This model fits organizations that standardize on shared Tomcat operations, deploy via WAR pipelines, or rely on container-managed resources such as JNDI. The external Tomcat version must be compatible with your Java, Servlet API, and Spring Boot versions.

### 1.3. Comparing JAR and WAR

| Criterion | Executable JAR | WAR on External Tomcat |
|---|---|---|
| Servlet container | Embedded Tomcat inside app | Standalone Tomcat installation |
| Startup | `java -jar app.jar` | Start Tomcat service |
| HTTP port | Configured in Spring Boot | Configured on Tomcat connectors |
| Packaging | JAR with Boot loader and dependencies | WAR with `WEB-INF`, classes, and libraries |
| Tomcat upgrades | Update dependency and rebuild app | Manage external Tomcat installation |
| Lifecycle | App owns server process | Tomcat manages web application lifecycle |
| Deployment | Copy artifact and restart service/container | Deploy WAR into Host/context |
| Isolation | Usually one process/container per app | Multiple apps can share one Tomcat |
| Resources | Primarily via app config/env | Can combine Tomcat context and JNDI |

Neither option is universally best. Choose based on operational practices, isolation needs, runtime governance, and existing deployment infrastructure.

## 2. Preparing the Spring Boot Project

Assume a project named `tomcat-practice` using Spring MVC with two health/version endpoints. You can generate it from Spring Initializr or adapt an existing project. This lab uses Maven as the primary example and provides equivalent Gradle configuration.

Minimal source layout:

~~~text
tomcat-practice/
  pom.xml
  src/
    main/
      java/
        com/example/tomcatpractice/
          TomcatPracticeApplication.java
          HealthController.java
      resources/
        application.properties
~~~

Main application class:

~~~java
package com.example.tomcatpractice;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class TomcatPracticeApplication {

    public static void main(String[] args) {
        SpringApplication.run(TomcatPracticeApplication.class, args);
    }
}
~~~

Controller:

~~~java
package com.example.tomcatpractice;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HealthController {

    @GetMapping("/api/health")
    public Map<String, String> health() {
        return Map.of("status", "UP", "application", "tomcat-practice");
    }

    @GetMapping("/api/version")
    public Map<String, String> version() {
        return Map.of("application", "tomcat-practice", "version", "1.0.0");
    }
}
~~~

These endpoints are illustrative only. In production, readiness should reflect critical dependencies per application design, while liveness should avoid failing on transient external dependency outages.

### 2.1. Choosing Compatible Java, Spring Boot, and Tomcat Versions

Before building, check your project's Java and Spring Boot versions. Each Spring Boot release line defines minimum Java versions and supported servlet containers. Consult the system requirements documentation for your exact Spring Boot branch.

For WARs deployed to external Tomcat, pay close attention to the Servlet namespace:

- Tomcat 9 uses the Java EE Servlet API under `javax.servlet`.
- Tomcat 10 and later use the Jakarta Servlet API under `jakarta.servlet`.
- Spring Boot 2.x and 3.x differ significantly in namespaces and baseline requirements. Spring Boot 3 uses Jakarta EE APIs; you cannot simply rename a WAR to run it on a container supporting only `javax.servlet`.

The embedded Tomcat version managed by Spring Boot does not guarantee compatibility with any arbitrary external Tomcat version. Verify external container compatibility against Spring Boot and Servlet API matrices.

## 3. Packaging and Running as a JAR

### 3.1. Maven Configuration for Executable JAR

For a JAR, the project uses default `jar` packaging. Example core sections of `pom.xml`:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.x.y</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>tomcat-practice</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
    </properties>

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
</project>
~~~

`3.x.y` is a placeholder; substitute the supported Spring Boot version selected for your project. `spring-boot-starter-web` pulls in Spring MVC and the default embedded servlet container. The Spring Boot Maven Plugin repackages the artifact into a JAR runnable via `java -jar`.

### 3.2. Building and Running

On Linux or macOS:

~~~bash
./mvnw clean package
java -jar target/tomcat-practice-1.0.0.jar
~~~

On Windows:

~~~powershell
.\mvnw.cmd clean package
java -jar .\target\tomcat-practice-1.0.0.jar
~~~

If the project lacks the Maven Wrapper, run your installed Maven using `mvn clean package`.

Verify endpoints:

~~~bash
curl -i http://localhost:8080/api/health
curl -i http://localhost:8080/api/version
~~~

Spring Boot web applications default to port 8080 unless configured otherwise. You can override the port at launch:

~~~bash
java -jar target/tomcat-practice-1.0.0.jar --server.port=9090
~~~

Or via environment variable:

~~~bash
SERVER_PORT=9090 java -jar target/tomcat-practice-1.0.0.jar
~~~

In PowerShell:

~~~powershell
$env:SERVER_PORT = "9090"
java -jar .\target\tomcat-practice-1.0.0.jar
~~~

When running as a JAR, `server.port`, `server.ssl.*`, and `server.tomcat.*` properties configure the embedded server according to your Spring Boot version. Review documentation for your version before applying settings.

### 3.3. Observing Embedded Tomcat

On startup, Spring Boot logs confirm embedded Tomcat started and which port is listening. If the port is occupied, binding fails and startup aborts.

Monitor Spring context initialization logs, active port, request successes/errors, CPU, heap, GC, threads, and response latency. JARs can be managed via systemd, Windows Service wrappers, Docker, or container orchestrators. In production, configure restart policies, logging, health checks, CPU/memory limits, and graceful shutdown per platform.

## 4. Converting the Project to a WAR for External Tomcat

To run Spring Boot inside an external servlet container, adjust both packaging configuration and the servlet initializer class.

### 4.1. Updating Maven Packaging and Dependencies

Switch packaging to `war` and mark the Tomcat starter as `provided`:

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
~~~

Keep remaining application dependencies as required. When using the Spring Boot parent, `spring-boot-maven-plugin` still repackages the WAR so it can optionally run standalone when appropriate.

`provided` signifies that the deployment environment supplies the servlet container. External Tomcat already includes container APIs and implementations. Bundling another regular copy of Tomcat inside `WEB-INF/lib` causes class conflicts with the running container.

Spring Boot supports executable WARs: `provided` dependencies can be placed under `WEB-INF/lib-provided` for the Boot loader when launched standalone, whereas external servlet containers ignore that folder as normal app libraries.

### 4.2. Extending SpringBootServletInitializer

The main class must support servlet container initialization:

~~~java
package com.example.tomcatpractice;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class TomcatPracticeApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(TomcatPracticeApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(TomcatPracticeApplication.class, args);
    }
}
~~~

`SpringBootServletInitializer` enables the servlet container to bootstrap the Spring Application Context when deploying the WAR. `configure` declares the primary application configuration source. Retaining `main` allows the WAR to also run standalone via Boot loader if packaged as an executable WAR.

Without a proper initializer, Tomcat may recognize the WAR while failing to start the Spring context as expected. Check deployment logs to verify the application actually initialized.

### 4.3. Building the WAR with Maven

Run:

~~~bash
./mvnw clean package
~~~

The artifact is normally output at:

~~~text
target/tomcat-practice-1.0.0.war
~~~

Inspect WAR contents:

~~~bash
jar tf target/tomcat-practice-1.0.0.war
~~~

A Spring Boot web application WAR typically shows a structure like:

~~~text
WEB-INF/
  classes/
    com/example/tomcatpractice/
  lib/
    spring-*.jar
    ...
  lib-provided/
    spring-boot-loader-*.jar
    tomcat-*.jar
  web.xml (may be absent)
~~~

Actual contents depend on plugins, versions, and dependencies. Confirm application classes sit in `WEB-INF/classes`, required runtime libraries sit in the proper library folder, and no unintended servlet container implementations appear as regular app libraries.

### 4.4. Equivalent Gradle Configuration

If using Gradle, apply the `war` plugin and mark Tomcat as `providedRuntime`:

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '3.x.y'
    id 'io.spring.dependency-management' version '1.x.y'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
}
~~~

Versions in the snippet are placeholders requiring compatible releases. With the Spring Boot Gradle Plugin, `bootWar` creates an executable WAR while `war` builds a plain WAR; pick the task matching your deployment target and inspect the generated artifact.

Build with:

~~~bash
./gradlew clean bootWar
~~~

Artifacts are normally output under `build/libs`. Inspect with:

~~~bash
jar tf build/libs/tomcat-practice-1.0.0.war
~~~

When switching from JAR to WAR, confirm the build retains `SpringBootServletInitializer`, avoids duplicate Tomcat implementations, and produces the expected module WAR.

## 5. Installing and Configuring External Tomcat

### 5.1. Preparing the Runtime

Install a JDK compatible with both Tomcat and Spring Boot. Under the binary/instance split model:

- `CATALINA_HOME` points to Tomcat binaries.
- `CATALINA_BASE` points to the instance's configuration and data directory.

Linux example:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/app-instance
~~~

Windows PowerShell example:

~~~powershell
$env:CATALINA_HOME = "C:\Tomcat"
$env:CATALINA_BASE = "D:\TomcatInstances\App"
~~~

Each instance needs distinct ports and separate `logs`, `temp`, `work`, and `webapps` directories.

### 5.2. Checking Connectors and Ports

External Tomcat manages HTTP connectors in `conf/server.xml` under `CATALINA_BASE`. Basic HTTP connector example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

This is a minimal config only. Before production use, review TLS, proxy settings, request limits, thread pools, timeouts, and attributes for your Tomcat version. Never expose administrative or application ports wider than required.

When deploying a WAR onto external Tomcat, Tomcat's connector controls the HTTP port. Spring Boot's `server.port` primarily configures the embedded server and does not override external container connectors.

### 5.3. Logging and Access Permissions

The account running Tomcat needs read access to the WAR and configuration, and write access to `logs`, `temp`, `work`, and directories the app genuinely writes to. Avoid running Tomcat under full machine administrator privileges unnecessarily.

Review logs in `CATALINA_BASE/logs`, write permissions on `temp`/`work`, rotation/retention policies, disk space, and secret protection. Never log passwords, tokens, or personal data.

## 6. Deploying the WAR to Tomcat

### 6.1. Copying the Artifact into webapps

With default settings and auto-deploy enabled, a WAR placed in `CATALINA_BASE/webapps` is deployed automatically by Tomcat.

Linux example:

~~~bash
cp target/tomcat-practice-1.0.0.war \
  "$CATALINA_BASE/webapps/tomcat-practice.war"
~~~

Windows example:

~~~powershell
Copy-Item -LiteralPath .\target\tomcat-practice-1.0.0.war -Destination "$env:CATALINA_BASE\webapps\tomcat-practice.war"
~~~

The WAR filename typically sets the default context path. With `tomcat-practice.war`, the path is `/tomcat-practice`. A WAR named `ROOT.war` deploys at the root context `/`. Actual context paths also depend on Host settings and Context descriptors.

Never assume the app lives at `/` when the WAR is named differently. That assumption is a frequent cause of calling the wrong URL and getting 404.

### 6.2. Starting or Verifying Tomcat

In a lab, you can run in the foreground to watch logs directly:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Or start via script:

~~~bash
"$CATALINA_HOME/bin/startup.sh"
~~~

On Windows:

~~~powershell
& "$env:CATALINA_HOME\bin\startup.bat"
~~~

If Tomcat runs as an OS service, use the service manager to start/stop and inspect status. Never launch another process if an instance is already running on the same port.

Watch logs to confirm Tomcat picked up the WAR, created the web application context, and booted Spring Boot cleanly. Merely seeing an unpacked WAR does not guarantee the application finished initializing.

### 6.3. Testing Endpoints After Deployment

For `tomcat-practice.war`, test:

~~~bash
curl -i http://localhost:8080/tomcat-practice/api/health
curl -i http://localhost:8080/tomcat-practice/api/version
~~~

If using `ROOT.war`, omit the `/tomcat-practice` prefix. Inspect HTTP statuses, JSON bodies, Spring startup logs, database/dependency health, sessions/cookies, TLS, and JVM/Tomcat metrics.

## 7. Application Configuration Across Both Environments

### 7.1. Properties Dependent on Embedded Server

In JAR mode, `server.port`, `server.address`, `server.ssl.*`, and `server.tomcat.*` configure embedded Tomcat per your Spring Boot release.

In WAR mode on external Tomcat:

- HTTP/HTTPS ports and connectors are configured in Tomcat.
- TLS certificates are normally managed by Tomcat or a reverse proxy.
- Thread pools and connection limits belong to container configuration.
- Default context path derives from WAR filename or Context descriptor.
- JVM options are configured at Tomcat process startup.

Therefore, do not copy all server properties from JAR mode to WAR mode expecting identical effects.

### 7.2. Managing Profiles and Secrets

Use Spring profiles to separate environment settings:

~~~properties
spring.application.name=tomcat-practice
management.endpoints.web.exposure.include=health,info
~~~

Keep `application-prod.properties` free of secrets, referencing environment variables instead:

~~~properties
spring.datasource.url=${DB_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
~~~

Select the profile via environment variable:

~~~bash
SPRING_PROFILES_ACTIVE=prod
~~~

Or on the JAR command line:

~~~bash
java -jar app.jar --spring.profiles.active=prod
~~~

With external Tomcat, environment variables must exist inside the Tomcat process environment. If Tomcat runs as a service, variables exported in your interactive shell will not be inherited by the service. Set them in the service environment or `setenv.sh`/`setenv.bat` per deployment method.

Never store database passwords in source control, WARs, or command-line arguments visible in process lists. Use a secret manager or secure platform secret injection.

### 7.3. Using a JNDI DataSource in WAR Deployments

Apps on external Tomcat can use container-managed JNDI resources. Example in a Context descriptor:

~~~xml
<Context>
    <Resource
        name="jdbc/AppDS"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="com.example.jdbc.Driver"
        url="jdbc:vendor://db-host:5432/app"
        username="APP_DB_USER"
        password="INJECTED_SECRET"
        maxActive="30"
        maxIdle="10"
        maxWait="10000" />
</Context>
~~~

This snippet is illustrative; substitute the driver, URL, factory, and pool parameters matching your database and Tomcat release. Never store real passwords in committed or publicly distributed files.

In Spring Boot, reference the JNDI resource with:

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/AppDS
~~~

Ensure the resource exists before the Spring context starts and the JNDI name matches exactly. Avoid configuring both a JNDI datasource and conflicting direct datasource URLs unintentionally.

## 8. Lifecycle, Sessions, and Multiple Apps on One Tomcat

When deploying a WAR, Tomcat creates a web application context and dedicated classloader. On undeploy, Tomcat stops the context and cleans up container-level resources. Applications must shut down resources they create themselves.

For Spring Boot WARs:

- Shut down application-created executors and schedulers on context stop.
- Close application-managed connection pools; do not manually close Tomcat-managed JNDI DataSources outside container lifecycle rules.
- Unregister application-registered listeners, MBeans, or JDBC drivers.
- Clear `ThreadLocal` values on reused threads.
- Ensure background threads do not retain the context classloader after undeploy.
- Verify session and cache compatibility during rolling deployments.

When multiple apps share one Tomcat JVM, an app consuming excessive heap, CPU, or threads impacts sibling apps. Consider splitting into separate Tomcat instances when isolation or independent upgrades are needed. Never share `work`, `temp`, or `logs` across instances.

For uploaded files or persistent assets, store them outside the deployment directory because Tomcat may delete unpacked WAR directories during redeploys.

## 9. Deployment Verification and Common Troubleshooting

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| WAR deploys but endpoints return 404 | Wrong context path, controller mapping mismatch, or Spring context failed to start | Check WAR name, Host/Context, and Spring startup logs |
| `NoClassDefFoundError` or `ClassNotFoundException` | Missing dependency in WAR or classloader cannot find class | Inspect `WEB-INF/lib`, dependency scopes, and deployment logs |
| `NoSuchMethodError` or `LinkageError` | Library version conflict or incompatible API | Check dependency tree, `CATALINA_HOME/lib`, and WAR jars |
| `javax.servlet`/`jakarta.servlet` errors | Servlet namespace mismatch between app and Tomcat | Align Spring Boot and Tomcat versions and rebuild |
| WAR fails to bootstrap Spring | Missing or misconfigured `SpringBootServletInitializer` | Verify main class, `configure` override, and Context startup logs |
| Port already in use | Another Tomcat or process holds the port | Inspect PID, connectors, and ports before starting |
| JAR works but WAR fails | Embedded vs. external container differences, scopes, or external config | Inspect WAR layout, `provided` dependencies, and externalized config |
| Cannot connect to database | Wrong env vars, JNDI name, driver, or network path | Check service environment, resource bindings, and datasource logs |
| TLS works in JAR but fails in WAR | TLS configured at a different layer | Check Tomcat connector, reverse proxy, certificate chain, and hostname |
| Metaspace grows on redeploy | Threads, `ThreadLocal`, or listeners retaining old classloader | Inspect undeploy warnings, stop background tasks, and unregister hooks |

### 9.1. Inspecting the WAR When Deployment Fails

List WAR contents:

~~~bash
jar tf target/tomcat-practice-1.0.0.war
~~~

Confirm startup and controller classes sit in `WEB-INF/classes`, app dependencies sit in `WEB-INF/lib`, Tomcat server implementations are not packed inside regular libraries, and `SpringBootServletInitializer` is included.

Inspect Maven dependencies:

~~~bash
./mvnw dependency:tree
~~~

Or Gradle dependencies:

~~~bash
./gradlew dependencies
~~~

These commands reveal transitive dependencies and scopes. Do not exclude libraries purely by guesswork; verify which class needs them and which environment supplies them.

### 9.2. Analyzing Tomcat Logs

Inspect logs in `CATALINA_BASE/logs`, especially Catalina and application logs. Look for the first exception in the chain, because subsequent errors are often cascading consequences of the initial startup failure.

When debugging startup failures:

1. Verify the exact Java executable and JDK version used by the running service.
2. Verify `CATALINA_HOME`, `CATALINA_BASE`, and file permissions.
3. Check ports, connectors, and XML syntax.
4. Check WAR contents and dependency scopes.
5. Check profiles, environment variables, JNDI bindings, and database connectivity.
6. Read stack traces around the first exception.

In labs, run Tomcat in the foreground to watch logs directly. In production, rely on centralized logs and service managers rather than interactive terminals.

## 10. Rollback and Re-Release

### 10.1. Rolling Back a WAR

Retain stable artifacts and their checksums. When a new release fails:

1. Remove the instance from the load balancer or enable maintenance mode.
2. Drain in-flight requests within defined timeouts.
3. Stop or undeploy the app per Tomcat procedure.
4. Restore the previous WAR and application config.
5. Verify file permissions and context path.
6. Redeploy and confirm Spring context startup and readiness.
7. Run smoke tests and monitor metrics before restoring traffic.

Never overwrite a WAR while Tomcat actively serves from it unless your deployment mechanism guarantees consistency. Where downtime must be minimized, bringing up new instances and shifting traffic is safer than hot-swapping files on live nodes.

### 10.2. Rolling Back Configuration and Schemas

If changes touched connectors, TLS, JNDI, or JVM options, restore those configurations and restart Tomcat when required. Never roll back only the WAR if the root failure lies in container settings.

When a release includes database migrations, ensure schema changes remain compatible with the previous app version. Prefer expand-and-contract migrations so both versions coexist during transition windows. Never run destructive down-migrations blindly when new data may already be written.

### 10.3. Post-Rollback Verification

Rollback finishes only once the service stabilizes:

- Tomcat and application match target versions.
- Health and business endpoints return expected results.
- Error rates and latencies return within baseline bounds.
- Database pools, sessions, and dependencies operate normally.
- No faulty instances continue receiving traffic.
- Incident logs and metrics are preserved for root-cause analysis.

## 11. Lab Exercises and Completion Criteria

Run these exercises locally or in staging.

### Exercise A: Running the Executable JAR

1. Create a Spring Boot project with `spring-boot-starter-web`.
2. Add `TomcatPracticeApplication` and `HealthController`.
3. Build the JAR using Maven or Gradle.
4. Launch with `java -jar`.
5. Call `/api/health` and `/api/version`.
6. Change the port to 9090 and verify again.
7. Record embedded Tomcat logs and process PID.

### Exercise B: Converting to a WAR

1. Switch Maven packaging to `war` or enable Gradle `war`.
2. Mark the Tomcat starter `provided` or `providedRuntime`.
3. Extend `SpringBootServletInitializer` and override `configure`.
4. Build the WAR and inspect `WEB-INF` structure.
5. Prepare external Tomcat compatible with your JDK and Servlet API.
6. Deploy the WAR to `CATALINA_BASE/webapps`.
7. Call endpoints using the WAR's context path and inspect logs.

### Exercise C: Comparing the Two Models

Record each item for both execution modes:

| Item | JAR | WAR |
|---|---|---|
| Startup process |  |  |
| Source of HTTP port |  |  |
| Where Tomcat version is managed |  |  |
| How profiles and secrets are supplied |  |  |
| Context path |  |  |
| Where startup logs appear |  |  |
| How the application is stopped |  |  |

### Exercise D: Failure and Recovery Drills

- Trigger a port conflict in JAR mode by changing ports.
- Call the wrong URL to observe 404 handling in WAR mode.
- Build a WAR with an incorrect dependency scope on a practice branch and inspect class-loading errors.
- Restore valid config and artifact.
- Verify health, logs, version, and Tomcat status after recovery.

## 12. Operations Checklist

Before shipping a Spring Boot JAR or WAR, confirm:

- [ ] Chosen JAR vs. WAR model aligns with operational architecture.
- [ ] Java, Spring Boot, Servlet API, and Tomcat versions are compatible.
- [ ] For WAR deployments, `SpringBootServletInitializer` is configured.
- [ ] Tomcat starter uses `provided`/`providedRuntime` scope for external containers.
- [ ] Artifact is built, inspected, and checksummed.
- [ ] Context path, connectors, TLS, profiles, and environment variables are defined.
- [ ] JNDI/DataSources and secrets are configured per environment.
- [ ] Logs, health checks, metrics, and filesystem permissions are verified.
- [ ] Sessions, schedulers, background threads, and resources clean up cleanly on lifecycle stop.
- [ ] Previous artifacts and configs are staged for rollback.
- [ ] Smoke tests pass after deployment or rollback.

Understanding both packaging models enables operators to select the right runtime management approach. The key shift when moving from JAR to WAR is clear division of responsibility: Spring Boot provides the application and Spring context, while external Tomcat provides the servlet container, connectors, and deployment lifecycle. Checking compatibility, dependency scopes, context paths, and container settings keeps deployments reliable and recoverable.
