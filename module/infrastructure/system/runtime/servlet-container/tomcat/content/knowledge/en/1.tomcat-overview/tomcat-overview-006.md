# Standalone Tomcat vs. embedded Tomcat

Apache Tomcat can be operated as a separate Servlet server or packaged alongside a Java application. Both approaches rely on the same Tomcat foundation, yet they produce significant differences in how systems are started, deployed, configured, upgraded, and scaled.

Standalone Tomcat typically receives applications packaged as WARs on an independently installed and managed Tomcat server. Embedded Tomcat brings Tomcat libraries into the application's dependencies; the application starts the server inside its own JVM process. Spring Boot uses embedded Tomcat as its default choice when creating web applications under standard configurations.

## 1. What is standalone Tomcat?

Standalone Tomcat is an Apache Tomcat distribution installed and run as a separate server. An administrator or deployment system starts Tomcat via scripts, an OS service, or a process manager. Tomcat spawns a JVM, opens connectors to accept connections, and manages the lifecycle of web applications deployed onto it.

A Tomcat installation typically involves two important directory concepts:

- `CATALINA_HOME` contains the Tomcat installation: startup binaries, core libraries, and default files.
- `CATALINA_BASE` contains the configuration and data for an instance: `conf`, `logs`, `webapps`, `work`, `temp`, and related directories.

`CATALINA_HOME` and `CATALINA_BASE` can point to the same directory in simple setups. When running multiple instances from a single installation, each instance can use its own `CATALINA_BASE`, with independent ports, configurations, logs, and deployment directories. Each such instance is typically a separate JVM process.

Applications are deployed as WAR files or unpacked directories. For example, placing `orders.war` into `webapps` allows Tomcat to deploy the application under the `/orders` context path according to default naming rules. Administrators can also configure context paths and application locations using Tomcat's deployment mechanisms.

```text
CATALINA_BASE/
├── conf/       # server.xml, context.xml, and instance configuration
├── logs/       # Tomcat logs and access logs if enabled
├── webapps/    # WAR applications or application directories
├── work/       # working data generated during runtime
└── temp/       # temporary files
```

Standalone Tomcat fits environments where an operations team centrally manages application servers, multiple WAR applications share a common Tomcat platform, or server deployment and configuration workflows are already standardized.

## 2. What is embedded Tomcat?

Embedded Tomcat is Tomcat used as a library inside a Java application. The application's dependencies include the required Tomcat components; application startup code creates and launches the web server. The web server and application code typically run in the same JVM, sharing the same process lifecycle.

With Spring Boot, the `spring-boot-starter-web` dependency typically pulls embedded Tomcat into the application. When `SpringApplication.run(...)` is called, Spring Boot creates the application context, configures the embedded web server, and starts the connector. Deployers can run the application via `java -jar` without installing an external Tomcat.

Example Spring Boot application using embedded Tomcat:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Typical web dependency in Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

When packaged as an executable JAR, the application and its runtime libraries, including embedded Tomcat, are distributed together. Starting the JAR starts Tomcat as well.

"Embedded" describes how the application uses and manages Tomcat; it does not mean Tomcat disappears or stops being a web server. Components such as connectors, engine, host, context, servlets, and filters still participate in request processing. Embedded Tomcat also does not have to run in Docker or Kubernetes; those are merely common deployment environments.

## 3. The two models in deployment architecture

In the standalone model, the OS or service manager manages the Tomcat process. Tomcat accepts requests, selects the application by host and context, and routes requests to the corresponding web component.

```mermaid
flowchart TB
    OS[Operating System / Service Manager] --> JVM[Tomcat JVM]
    JVM --> BOOT[Tomcat Bootstrap and Catalina]
    BOOT --> SERVER[Server / Service]
    SERVER --> CONNECTOR[Coyote Connector]
    CONNECTOR --> ENGINE[Engine / Host / Context]
    ENGINE --> WAR[WAR Application]
    WAR --> SERVLET[Servlets, Filters, and application code]
```

In the embedded model, the application process is the starting point. The framework or startup code creates Tomcat, which then accepts requests and invokes the application's web components.

```mermaid
flowchart TB
    OS[Operating System / Container Runtime] --> JVM[Application JVM]
    JVM --> MAIN[Application main()]
    MAIN --> FRAMEWORK[Spring Boot or bootstrap code]
    FRAMEWORK --> EMBEDDED[Embedded Tomcat]
    EMBEDDED --> CONNECTOR[Coyote Connector]
    CONNECTOR --> CONTEXT[Engine / Host / Context]
    CONTEXT --> APP[Servlets and application code]
```

The core difference lies in who owns the server lifecycle. With standalone Tomcat, the operations team manages the Tomcat process and deploys applications onto it. With embedded Tomcat, the application process manages the web server as well; starting or stopping the application starts or stops Tomcat accordingly.

## 4. Comparing the two deployment approaches

| Criterion | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| Process | Tomcat typically runs in its own JVM, managed as a service | Tomcat runs inside the application's JVM |
| Common deployment unit | WAR deployed onto a Tomcat instance | Executable JAR containing application and Tomcat libraries |
| Startup | Start Tomcat, then Tomcat deploys or loads applications | Start application, and the application creates and starts Tomcat |
| Server configuration | Primarily via `CATALINA_BASE/conf`, `server.xml`, and context configs | Primarily via application configuration, environment variables, and server customization APIs |
| Tomcat version management | Upgrade Tomcat installation or instance | Upgrade Tomcat dependency managed by the application or framework |
| Multiple applications | One instance can serve multiple web applications | Typically one application per process; multiple contexts can be configured if specifically needed |
| Scaling | Add Tomcat instances and distribute requests via a load balancer | Typically replicate application processes, containers, or pods |
| Shared configuration | Can share some server-level configurations and libraries | Each application usually carries its own runtime configuration and dependencies |
| Operations | Focused on server lifecycle and deployed applications | Focused on lifecycle, configuration, and health of each application |

Do not conclude that embedded Tomcat is always faster or standalone Tomcat is always more stable. Both use Tomcat's same request-processing foundation. Actual performance depends on versions, connector configuration, thread pools, heap, garbage collector, application logic, database, and network infrastructure.

## 5. Packaging and deploying WARs

### Deploying to standalone Tomcat

The common workflow consists of these steps:

1. Build the application into a WAR file.
2. Configure context path, environment variables, datasources, and required resources.
3. Place the WAR into `webapps` or the configured deployment location.
4. Let Tomcat deploy the application, then inspect logs, health endpoints, and access logs.
5. When releasing a new version, perform a controlled WAR replacement or deployment process, then verify the application started properly.

For example, `orders.war` deployed into a Tomcat instance can serve at `https://example.com/orders`, depending on reverse proxy, connector, and context path configuration.

With Spring Boot, if you need to deploy a WAR to an external Tomcat, the project must be configured to produce a WAR and mark the Tomcat runtime as a container-provided dependency. The startup class needs to support initialization from a Servlet container:

```java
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
```

Example dependencies with Gradle and the Spring Boot plugin:

```groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '<spring-boot-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
}
```

Spring Boot and the external Tomcat version must be compatible with the Jakarta Servlet API used by the application. Exact build configuration should follow the documentation for the Spring Boot version in the project.

### Running applications with embedded Tomcat

For a Spring Boot application using embedded Tomcat, the common workflow is to build an executable JAR and start it:

```bash
./gradlew clean bootJar
java -jar build/libs/orders.jar
```

The application can configure the port and several Tomcat properties in `application.yml`:

```yaml
server:
  port: 8080
  shutdown: graceful
  tomcat:
    threads:
      max: 200
```

The example above illustrates Spring Boot configuration; property names and scopes should be checked against the framework version in use. When packaging the application in a container, the application's listening port must match the container platform's exposed or target port configuration.

A Spring Boot executable WAR can also be designed to run via `java -jar` and deploy onto an external Servlet container. Dependencies and packaging must be configured properly per Spring Boot guides; do not assume every WAR file works both ways.

## 6. Server configuration and application configuration

### With standalone Tomcat

Server-level configurations typically live in `CATALINA_BASE/conf`:

- `server.xml` defines the server, services, connectors, engine, hosts, and several infrastructure components.
- `context.xml` provides default context configuration or context configuration at the chosen scope.
- `web.xml` holds default deployment configuration for web applications.
- `logging.properties` and related logging configurations control Tomcat logs.
- JNDI resources such as datasources can be declared at the server or context scope depending on management practices.

Example of a basic HTTP connector in `server.xml`:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           redirectPort="8443" />
```

Do not edit `server.xml` by copying a configuration from another environment without understanding the impact on connectors, ports, TLS, proxies, and thread pools. A server-level misconfiguration can affect every application running on that instance.

### With embedded Tomcat

Configurations usually live alongside application settings, such as `application.yml`, `application.properties`, environment variables, or Java configuration. In Spring Boot, you can use `server.*` properties or `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` to customize embedded Tomcat.

Example enabling TLS at the application level:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: ${TLS_KEYSTORE}
    key-store-password: ${TLS_KEYSTORE_PASSWORD}
```

Keystore paths and passwords should be supplied from the deployment environment's secure configuration. Never commit private keys or real passwords to source control. In environments with a reverse proxy or ingress, clearly decide whether TLS terminates at the proxy or at Tomcat and configure forwarded headers in a trusted manner.

## 7. Multiple applications, classloaders, and isolation level

A single standalone Tomcat instance can serve multiple web applications. Each application gets its own context and its own classloader under Tomcat's mechanism. Libraries placed in `WEB-INF/lib` are scoped to the application; server-level libraries can be shared according to classloader configuration.

Running multiple applications in one instance centralizes operations and can reduce the number of processes to manage. However, applications still share the JVM, heap, garbage collector, CPU, threads, and OS resources. One application consuming too much memory or spawning too many threads can affect the others. Leaked threads, timers, JDBC drivers, or resources on undeployment can also degrade an instance over repeated deployments.

Embedded Tomcat is usually deployed under a one-application-per-process model. Each application can carry its own Tomcat version, configuration, and release schedule. This works well when services need independent scaling or deployment. In return, each process incurs its own memory and resource overhead, and the operations team has more instances to manage.

Embedded Tomcat is not technically limited to a single application; multiple contexts can be configured in one embedded server. However, the common Spring Boot deployment pattern is one web application per process, because it clarifies ownership, release, and scaling boundaries.

Neither model establishes a strong security boundary through classloaders alone. If applications do not trust each other, use OS-level process boundaries, service accounts, containers, or virtual machines with appropriate permission policies.

## 8. Lifecycle, scaling, and session management

With standalone Tomcat, a service manager can start or stop the Tomcat instance. Tomcat manages loading, initializing, serving, and stopping each web application. When upgrading Tomcat or changing server-level configurations, you usually need to schedule an instance restart; every application on that instance is affected.

With embedded Tomcat, the server lifecycle is tied to the application context and application process. When the application finishes starting, the connector begins accepting requests. When the application stops, the embedded server stops as well. Configure graceful shutdown and readiness so load balancers stop sending new requests before the process exits while giving in-flight requests enough time to finish.

When scaling across multiple instances, both models must account for HTTP sessions. Sessions stored in one JVM's memory are not automatically shared with other instances. You can use sticky sessions at the load balancer or store session state in a shared system such as Redis or a suitable session store. If an application relies on local sessions, restarting or routing requests to another instance can cause users to lose login state or shopping carts.

In container orchestration environments, embedded Tomcat commonly aligns with one replica per application process. Standalone Tomcat can also run in containers and be replicated across multiple pods. Container boundaries do not depend on whether Tomcat is standalone or embedded.

## 9. Logging, monitoring, and troubleshooting

With standalone Tomcat, distinguish server logs from application logs. Depending on the OS and startup method, process output may be redirected to `catalina.out`, the system journal, or a log collector. Tomcat can also produce access logs to record requests. Monitor application deployment logs as well as connector and JVM logs.

With embedded Tomcat, logs typically flow through the application's logging framework to stdout/stderr or the deployment platform's centralized logging system. Embedded Tomcat access logs can be enabled when investigating requests. Standardize a request ID or trace ID to correlate logs across reverse proxies, applications, and downstream services.

Metrics to monitor in both models include heap and garbage collection, active thread counts, connectors and connection pools, request counts, latency, error rates, CPU, open file descriptors, and health status. When an application slows down, do not just raise `maxThreads`; determine whether requests are waiting at the connector, thread pool, database, HTTP client, or another synchronous bottleneck.

Initial troubleshooting directions:

| Symptom | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| Cannot bind port | Check connector in `server.xml`, port conflicts, and bind permissions | Check `server.port`, customizer config, and port conflicts |
| Application fails to deploy | Check WAR filename/location, context, deploy logs, and Servlet compatibility | Check application context startup errors, dependencies, and embedded server logs |
| `ClassNotFoundException` or `NoClassDefFoundError` | Check `WEB-INF/lib`, server-level libraries, and classloader conflicts | Check dependency tree, missing libraries, or version conflicts |
| Errors involving `javax.servlet` vs. `jakarta.servlet` | Check Tomcat version and the API the WAR was compiled against | Check Spring Boot version, embedded Tomcat version, and application APIs |
| Request timeouts or slowness | Inspect connectors, thread pools, JVM, and shared resources across apps | Inspect thread pool, JVM, and process resources of the application |
| Lost sessions when scaling | Check sticky sessions, replication, or shared session store | Check the same session mechanisms at application and platform levels |

When troubleshooting, correlate error timestamps with startup logs, configuration changes, recent deployments, and resource metrics. A "Tomcat started" log message only confirms the server came up; it does not prove all endpoints, datasources, or business flows work properly.

## 10. Upgrades and security

Standalone Tomcat is patched by updating the Tomcat installation or instance, verifying configuration and custom libraries, and deploying or restarting under change control. When sharing one instance across multiple applications, verify compatibility for all applications before upgrading the server.

Embedded Tomcat is upgraded via dependencies managed by the application or framework. With Spring Boot, use a supported Spring Boot version and let dependency management select the compatible Tomcat version; override Tomcat separately only with good reason and thorough testing. After upgrading, rebuild, inspect the dependency tree, run integration tests, and release a new artifact.

In both models, restrict exposed network connectors, configure TLS properly, apply security patches, protect credentials, disable or lock down unnecessary management endpoints, and run under a least-privilege account. If TLS terminates at a reverse proxy, trust forwarded headers only from controlled proxies; never accept these headers blindly from external clients.

Pay close attention to the Servlet namespace change: Tomcat 9 belongs to the Java EE generation with the `javax.servlet` API; Tomcat 10 onward uses Jakarta Servlet with the `jakarta.servlet` namespace. Applications compiled for the old namespace generally need conversion or must stay on a compatible container before running on newer Tomcat generations. Do not place an incompatible Servlet API inside `WEB-INF/lib` to try to override the container-provided API.

## 11. JNDI and datasource connections

Standalone Tomcat is frequently integrated with container-managed resources, such as JNDI datasources. Administrators can declare resources at global or context scope, supply connection details from the deployment environment, and let applications look them up by JNDI name. This separates connection configuration from the WAR artifact, though permissions, pools, timeouts, and resource lifecycles must be managed at the right scope.

With embedded Tomcat, Spring Boot applications typically configure datasources directly via `spring.datasource.*` or create datasource beans from secrets and environment variables. Embedded Tomcat can still be customized to use JNDI, but it must be configured explicitly; do not assume JNDI resources from a standalone Tomcat will automatically exist in an embedded server.

## 12. When should you choose each model?

| Need | Usually appropriate choice | Reason |
|---|---|---|
| Centralized Tomcat platform and established WAR operations | Standalone Tomcat | Leverages existing configuration, monitoring, and operational workflows |
| One instance needs to serve multiple web applications | Standalone Tomcat | Conveniently manages multiple contexts within one server |
| Spring Boot application needs standalone packaging and execution | Embedded Tomcat | Artifact carries its own web server and manages its lifecycle |
| Each service needs independent release and scaling | Embedded Tomcat | Each process or replica can be deployed independently |
| Application relies heavily on JNDI or existing container-level config | Standalone Tomcat is often more convenient | Leverages container-managed resources and configuration |
| Want to containerize applications as one-service-per-process | Embedded Tomcat is often convenient | Server starts alongside the application inside the same image or artifact |

Before deciding, answer these questions:

1. Who is responsible for starting, stopping, patching, and configuring Tomcat: a platform team or the application team?
2. Is the application released as a WAR onto a shared server or as a self-contained runnable artifact?
3. Do multiple applications need to share a JVM, datasources, or JNDI resources?
4. When upgrading Tomcat, can individual applications be re-released, or must a shared instance restart be coordinated?
5. What level of resource isolation and per-application scaling does the system need?
6. Are Java, Tomcat, and Jakarta Servlet API versions compatible with the current application?

If an organization already has a well-managed Tomcat platform, standalone Tomcat can reduce architectural churn. If applications are designed as self-operated services requiring independent releases and scaling, embedded Tomcat usually simplifies packaging and deployment.

## 13. Common misconceptions

- **Embedded Tomcat is not a different web server.** It is still Tomcat; the difference is how dependencies are bundled into the application and how the server is started.
- **Standalone Tomcat does not mean running only one application.** One instance can serve multiple web applications; multiple instances can also share `CATALINA_HOME` with separate `CATALINA_BASE` directories.
- **Embedded Tomcat does not automatically create security isolation.** Multiple applications in the same JVM still share resources and affect one another.
- **Packaging embedded Tomcat does not eliminate operational work.** Ports, TLS, logging, monitoring, health checks, graceful shutdown, and patching still must be configured.
- **Neither model automatically shares HTTP sessions.** Sessions in one JVM's memory are not automatically synchronized to other instances.
- **You cannot freely swap Tomcat versions while ignoring the Servlet API.** Specifically check the change from `javax.servlet` to `jakarta.servlet`.

## 14. Conclusion

Standalone Tomcat fits when the server is a centrally operated platform and applications are deployed onto it, usually as WARs. Embedded Tomcat fits when an application carries its own web server and manages its lifecycle, usually as an executable JAR or executable WAR. The choice should be based on operational ownership boundaries, release practices, isolation needs, scalability requirements, and version compatibility. Both models require configuring and monitoring Tomcat as a genuine production component.
