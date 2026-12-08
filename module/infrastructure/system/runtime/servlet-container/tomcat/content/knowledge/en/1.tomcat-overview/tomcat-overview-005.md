# What Tomcat provides and how it does not cover all of Jakarta EE

Apache Tomcat is an open-source **servlet container** used to run Java web applications. Tomcat accepts HTTP connections, manages web application lifecycles, creates and dispatches servlets, handles sessions, serves JSP pages, and supports WebSocket. As a result, an application using the Servlet API, JSP, or Servlet-based web frameworks can be deployed as a WAR on Tomcat.

However, Tomcat implements **only a subset of the technologies in the Jakarta EE ecosystem**. It is not a full implementation of the Jakarta EE Platform or the Jakarta EE Web Profile. Enterprise services such as CDI, JPA, EJB, JTA, JMS, or Jakarta Batch must be provided by libraries, external services, or another application server.

Understanding this boundary properly helps you choose the right runtime, declare dependencies accurately, and avoid situations where an application compiles successfully but lacks required services when running in production.

## 1. Placing Tomcat in the right position

### Jakarta EE is a set of specifications

Jakarta EE defines standard APIs and behavioral rules for server-side Java applications. A specification describes a contract an application can use; a compatible runtime must supply the corresponding implementation for the application to actually run.

Jakarta EE is organized into profiles with different scopes:

| Profile | Primary scope | Example technologies |
|---|---|---|
| **Core Profile** | Minimal foundation for service applications | Dependency Injection Lite, Interceptors, JSON Processing, JSON Binding, RESTful Web Services |
| **Web Profile** | Core Profile plus services commonly used in web applications | Servlet, Pages, WebSocket, CDI, Persistence, Transactions, Validation, Security, Faces, Concurrency |
| **Platform** | All Web Profile services plus extended enterprise services | Enterprise Beans, Messaging, Mail, Batch, Connectors, XML Web Services |

These profiles are nested sets of specifications. They are not three different names for the same server. A runtime can support certain specifications without implementing an entire profile.

Tomcat sits at the web container layer. Apache describes Tomcat as an open-source implementation of **a portion** of Jakarta EE technologies. Its focus is Servlet and related web technologies. Therefore, an application running Servlets on Tomcat does not imply the application has every Jakarta EE service available out of the box.

### Distinguishing HTTP server, servlet container, and application server

These three concepts have overlapping functional areas but are not synonymous:

- **HTTP server** accepts HTTP connections, handles the protocol, and can return static resources such as HTML, CSS, JavaScript, or images.
- **Servlet container** adds the Java web application runtime environment: loading applications, creating servlets, invoking lifecycle methods, managing requests/responses, filters, listeners, sessions, and certain standard web services.
- **Application server** typically provides a servlet container alongside many other enterprise services such as CDI, JPA, EJB, JTA, JMS, resource management, and system integration.

Tomcat has connectors to accept HTTP and can serve static resources, but its core is a servlet container. It provides more functionality than a pure HTTP server, while having a narrower scope than a full Jakarta EE application server.

## 2. What Tomcat provides

### 2.1. Servlet execution environment

Servlets are the foundation of the traditional Java web application model. Tomcat implements the Servlet API and manages the lifecycle of web components within an application.

When a web application is deployed, Tomcat reads the configuration, creates the web application context, loads required classes, and initializes declared components. When a matching request arrives, the container finds the target servlet, applies the filter chain, and invokes the servlet to process the request and produce a response.

Typical capabilities include:

- `HttpServlet`, `HttpServletRequest`, and `HttpServletResponse` to process HTTP requests/responses.
- `Filter` to inspect, augment, or transform requests/responses before and after the servlet—for example logging, header inspection, or applying security filters.
- `ServletContextListener` and other listeners to receive lifecycle events for the application, sessions, or requests.
- URL mapping via annotations such as `@WebServlet`, `@WebFilter`, `@WebListener`, or via `web.xml`.
- Request dispatching, multipart uploads, asynchronous processing, and session management within the scope defined by the corresponding Servlet version.
- Basic container-managed security through configured constraints, roles, and container-supported authentication mechanisms.

Example of a minimal servlet:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Hello from Tomcat");
    }
}
```

The application does not build its own HTTP server. Tomcat creates and manages the servlet, then invokes `doGet` when a request matches the `/hello` path. The servlet focuses solely on handling request logic.

### 2.2. JSP, Expression Language, and Jasper

Tomcat supports Jakarta Server Pages (JSP, previously commonly called JavaServer Pages) and Expression Language (EL). JSP enables building server-side HTML content with application data; EL helps access values in scopes and evaluate expressions without writing extensive raw Java code in pages.

Tomcat uses **Jasper** as its JSP engine. Jasper translates JSP into Java code, compiles it into classes, and lets the container execute them. This process is usually triggered automatically when a page is processed for the first time or when JSP content changes.

Points to distinguish:

- JSP/Pages and EL are technologies Tomcat supports.
- JSTL (Jakarta Standard Tag Library) is a separate tag library. If an application needs JSTL, declare a compatible implementation in the application's dependencies; do not assume every Tomcat distribution bundles this library.
- JSP is a server-side view technology. Tomcat supporting JSP does not mean it provides other view frameworks such as Jakarta Faces.

### 2.3. WebSocket

Tomcat supports Jakarta WebSocket so applications can establish bidirectional connections between client and server. After the HTTP handshake step, both sides can exchange messages over the open WebSocket connection.

WebSocket suits features such as live notifications, progress updates, continuously updating dashboards, or chat. Tomcat provides the endpoint runtime and manages connections according to the WebSocket specification for its version. Business logic, message persistence, event distribution across multiple instances, and message broker mechanisms remain the responsibility of the application or integrated systems.

### 2.4. Connectors and connection handling

Tomcat can listen for client connections through connectors. The **Coyote** layer handles connections and protocols; the connector passes parsed requests into Tomcat's application processing system.

Depending on version and configuration, Tomcat supports capabilities such as:

- HTTP/1.1 and HTTP/2.
- TLS to encrypt HTTPS connections.
- AJP to integrate with certain web servers or proxies through the corresponding connector.
- Multiple connectors, listening ports, and virtual host configurations.
- Request size limits, timeouts, connection counts, and I/O handling parameters.

Having connectors does not mean Tomcat automatically becomes a complete edge system. Load balancing, CDN, WAF, centralized certificate management, edge rate limiting, and routing across multiple services are typically handled by reverse proxies, load balancers, or infrastructure platforms.

### 2.5. Sessions and web application state

Tomcat implements the `HttpSession` mechanism so applications can store state associated with a user session. The container can bind sessions to clients via cookies; URL rewriting is a fallback mechanism in cases allowed by configuration.

Tomcat offers session management and storage options, including certain persistence and clustering mechanisms. However, sessions in one instance's memory are not automatically shared across all other instances. When deploying multiple nodes, operations teams must pick a suitable strategy: sticky sessions, configured replication, an external session store, or application design that reduces dependence on server-side sessions.

Do not treat `HttpSession` as durable data storage. Critical business data should be stored in a database or appropriate storage system.

### 2.6. Authentication, authorization, and security boundaries

Tomcat supports web-container-layer security mechanisms. Applications can declare security constraints, roles, and authentication methods; Tomcat uses components such as Realms and Authenticators to check identities, credentials, and access permissions as configured.

Tomcat also supports the Jakarta Authentication specification (previously associated with the name JASPIC) for its corresponding version. This is a low-level SPI for integrating authentication mechanisms. It does not mean Tomcat implements all of Jakarta Security or provides every enterprise security policy out of the box.

In practice, applications often need multiple combined layers:

- HTTPS/TLS to protect data in transit.
- User authentication via an identity system, such as LDAP or an Identity Provider.
- Business-layer authorization to decide whether a user is allowed to perform a specific action.
- CSRF protection, input validation, secret management, auditing, and other security policies at the application or infrastructure layer.

Tomcat provides a container foundation to integrate and enforce part of those policies; it does not replace an entire IAM system or application authorization logic.

### 2.7. JNDI, resources, and connection pools

Tomcat includes a naming/JNDI service so applications can look up configured resources. A common case is registering a JDBC `DataSource` under a JNDI name, which the application then looks up to obtain connections.

Example of looking up a `DataSource`:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;
import java.sql.Connection;

InitialContext context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup(
        "java:comp/env/jdbc/AppDB");

try (Connection connection = dataSource.getConnection()) {
    // Execute JDBC query.
}
```

The name `jdbc/AppDB` must be properly configured and mapped to the application's resource in Tomcat. The example above only acquires a JDBC connection. It does not create an `EntityManager`, provide a JPA provider, or provide a JTA transaction manager.

`javax.naming` and `javax.sql` belong to Java SE, so they retain the `javax` prefix in applications running on Tomcat 10/11. The transition from Java EE to Jakarta EE changed the namespaces of Jakarta APIs, not all packages starting with `javax`.

Tomcat can manage a connection pool for a configured `DataSource`. Connection pooling reuses connections and caps concurrent connections; the database driver, database server, schema, and data-access logic still must be provided separately.

### 2.8. Deployment, classloaders, and operations

Tomcat supports deploying web applications as WAR files or unpacked application directories. Each application has its own context and classloader according to Tomcat's rules. Classloader isolation helps multiple applications use different library versions within certain limits, though it does not eliminate all resource or library conflicts.

Tomcat also provides operational capabilities such as:

- Configuration for server, service, engine, host, connectors, and contexts.
- Access logs and container logging system.
- JMX to observe and manage exposed components.
- Administrative tools such as the Manager App when installed and configured.
- TLS configuration, resource limits, thread pools, timeouts, and performance parameters.
- Lifecycle mechanisms to start, stop, redeploy, or undeploy applications.

These are Tomcat runtime capabilities. They do not turn Tomcat into a platform providing full business services such as message queues, distributed transactions, or batch schedulers.

### 2.9. Quick map of built-in capabilities

| Capability | Provided by Tomcat | Notes |
|---|---|---|
| HTTP connector and TLS | Yes | Requires connector, certificate, and deployment policy configuration |
| Servlet, Filter, Listener | Yes | Core foundation of Tomcat |
| JSP/Pages and EL | Yes | Jasper processes JSPs |
| WebSocket | Yes | According to the corresponding WebSocket version |
| `HttpSession` | Yes | Session management; sharing across nodes requires extra configuration |
| Container-managed web security | Yes, within container scope | Realms, roles, security constraints, and supported authentication mechanisms |
| JNDI and JDBC `DataSource` | Yes | Requires resource declaration; does not imply JPA/JTA |
| Logging, JMX, access log | Yes | Must be enabled and configured per environment |
| CDI, JPA, EJB, JMS, JTA | Not built into Tomcat core | Requires implementations or another runtime |
| JAX-RS, JAX-WS, Faces, Batch | Not built into Tomcat core | Compatible libraries can be integrated for each technology |

## 3. Jakarta EE services Tomcat does not fully provide

An essential distinction is between **APIs that can be added to the classpath** and **implemented runtime services**. A JAR file containing interfaces and annotations only enables source code to compile. For the application to run, there must be an implementation fulfilling that contract and providing the container services required by the specification.

### 3.1. CDI and Dependency Injection

CDI (Contexts and Dependency Injection) manages beans, scopes, injection, events, interceptors, and application-lifecycle-bound contexts. Tomcat does not bundle a CDI container inside Tomcat core.

Therefore, declaring `@Inject` in a plain Servlet application does not automatically cause Tomcat to discover and instantiate CDI beans. If an application needs CDI, you must integrate an implementation such as Weld and configure it according to compatibility guides for your Tomcat/Jakarta EE version. Another option is using a framework with its own dependency injection mechanism, such as Spring.

### 3.2. Jakarta Persistence (JPA)

JPA defines how Java objects map to relational data and manages entities, persistence contexts, queries, and `EntityManager`. Tomcat does not provide a default JPA provider.

An application wishing to use JPA must pick an implementation—such as Hibernate ORM or EclipseLink—declare compatible APIs and providers, and configure the persistence unit, JDBC driver, and database. The application must also decide how transactions are managed. Tomcat being able to supply a JDBC `DataSource` via JNDI does not mean Tomcat provides JPA.

### 3.3. Enterprise Beans (EJB)

EJB provides an enterprise component model with container services such as session beans, message-driven beans, timers, and specification-defined transaction or concurrency behaviors.

Tomcat has no EJB container. An application using `@Stateless`, `@Stateful`, or relying on EJB timers cannot expect Tomcat to process those annotations as a Jakarta EE application server would. If EJB is required, choose a runtime with an EJB container or redesign using suitable frameworks and services.

### 3.4. Jakarta Transactions (JTA)

JTA defines APIs and contracts for transaction management, including coordinating transactions across multiple resources in supporting environments. Tomcat does not provide a full JTA transaction manager.

JDBC can still use local transactions via `Connection.setAutoCommit(false)`, `commit()`, and `rollback()`. That is a single-connection/single-database transaction and should not be confused with JTA-coordinated transactions across multiple resources. If an application needs JTA, a compatible transaction manager or an application server providing that service is needed.

### 3.5. Jakarta Messaging (JMS)

JMS defines an API for sending and receiving messages through destinations such as queues or topics. Tomcat is not a message broker and does not include a built-in JMS provider.

Applications needing messaging must connect to an external broker or messaging service, such as Apache ActiveMQ Artemis or another message broker platform. Adding the JMS API to dependencies only provides data types and interfaces for compilation; a provider, connection factory, destinations, and connection configuration are still required.

### 3.6. REST, SOAP, and higher-level web frameworks

Tomcat handles requests via the Servlet API, but does not automatically provide full implementations for the following:

- **Jakarta RESTful Web Services (JAX-RS):** requires a framework such as Jersey or RESTEasy to expose resources using JAX-RS standards.
- **Jakarta XML Web Services (JAX-WS):** requires an appropriate implementation if the application needs SOAP web services.
- **Jakarta Faces:** requires a Faces implementation such as Mojarra or MyFaces.
- **Jakarta Validation:** requires a Bean Validation implementation, such as Hibernate Validator, along with appropriate integration configuration.

This does not mean Tomcat cannot run REST APIs. Applications can write endpoints using Servlets, use Spring MVC/Spring Web, or deploy JAX-RS via additional libraries. The difference is which framework or library supplies that capability and who owns configuration, lifecycle, injection, and supporting services.

### 3.7. Other enterprise services

Tomcat core is also not a default implementation for many other Jakarta EE services, for example:

- **Jakarta Batch:** model and runtime for managing batch jobs.
- **Jakarta Concurrency:** managed concurrency services in Jakarta EE environments.
- **Jakarta Mail:** API and implementation for sending/receiving email.
- **Jakarta Connectors:** architecture for connecting to enterprise information systems.
- **Jakarta JSON Processing and JSON Binding:** APIs for processing and binding JSON per the respective specifications.
- **Jakarta Security:** higher-level security APIs; Servlet container authentication features do not equate to a full Jakarta Security implementation.

External libraries or services can supply many of these capabilities. When integrating, verify API versions, implementations, the `jakarta.*` namespace, initialization, and how resources are closed when the application stops.

## 4. Why adding dependencies does not turn Tomcat into a Jakarta EE server

Maven or Gradle can download an API JAR so the compiler recognizes classes, interfaces, and annotations. That only proves the dependency is present at compile time; it does not prove an implementation exists at runtime.

For example, a project might compile successfully when declaring `jakarta.persistence-api`. Without a JPA provider, however, the application will lack an implementation to create `EntityManagerFactory`, manage persistence contexts, or execute queries. Failures can appear at startup or when code first invokes the API.

Similarly, declaring `jakarta.enterprise.cdi-api` does not automatically create a CDI container. A JAX-RS API will not automatically register resource endpoints without an implementation and integration with the Servlet container.

For APIs Tomcat already provides, such as the Servlet API, the dependency is typically declared with `provided` scope so the application compiles without packaging container-managed APIs inside the WAR:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.1.0</version>
    <scope>provided</scope>
</dependency>
```

This example fits Tomcat 11. For Tomcat 10.1, use the corresponding Servlet API 6.0; for Tomcat 9, applications use the `javax.servlet` namespace and Servlet API 4.0. Always match the API version to the target container version.

Do not add the entire `jakarta.jakartaee-api` umbrella dependency and assume Tomcat implements every API inside it. An umbrella API lets source code reference many types, yet Tomcat still provides only the implementations within its scope. APIs without implementations will still be missing at runtime.

## 5. Tomcat versions and `javax`/`jakarta` namespaces

Specification coverage depends on the Tomcat version. Currently supported Apache release branches can be summarized as follows:

| Tomcat branch | Servlet | Pages/JSP | EL | WebSocket | Minimum Java | Primary namespace |
|---|---:|---:|---:|---:|---:|---|
| 9.0.x | 4.0 | 2.3 | 3.0 | 1.1 | 8 | `javax.*` |
| 10.1.x | 6.0 | 3.1 | 5.0 | 2.1 | 11 | `jakarta.*` |
| 11.0.x | 6.1 | 4.0 | 6.0 | 2.2 | 17 | `jakarta.*` |

Tomcat 10 is a major transition milestone from Java EE to Jakarta EE: many API packages changed prefixes from `javax.*` to `jakarta.*`. Therefore, an application compiled for Tomcat 9 cannot simply have its deployment config tweaked to run as-is on Tomcat 10/11; dependencies, imports, descriptors, and related libraries usually must be migrated. The reverse is also true: applications using `jakarta.servlet.*` do not run directly on Tomcat 9.

When choosing a version, check all of the following together:

1. The Java version required by the runtime.
2. The Servlet, Pages, EL, and WebSocket versions used by the application.
3. Whether source code and libraries use the `javax.*` or `jakarta.*` namespace.
4. Versions of frameworks, JDBC drivers, and additional implementations.
5. Support policy and lifecycle of the Tomcat branch being deployed.

Do not choose a version just because the application runs on a developer's machine. The production runtime must satisfy the same compatibility requirements.

## 6. Adding missing services when you still want to use Tomcat

Tomcat can be a fitting platform even when an application needs more functionality than Servlet alone. What matters is clearly identifying which component provides each service and verifying integration.

| Need | Common addition | What to check |
|---|---|---|
| Dependency injection and bean lifecycle | Spring or a CDI implementation such as Weld | Container startup, scopes, and shutdown |
| ORM/JPA | Hibernate ORM or EclipseLink | Jakarta Persistence version, JDBC driver, persistence unit |
| REST API | Spring MVC, Jersey, or RESTEasy | Servlet integration, JSON provider, and exception mapping |
| Bean Validation | Hibernate Validator | Jakarta Validation version and EL provider if needed |
| Distributed transactions | Compatible JTA transaction manager | Resource enlistment, recovery, and datasource configuration |
| Messaging | External JMS provider and broker | Connection factory, destinations, credentials, and retries |
| SOAP web services | JAX-WS implementation such as Apache CXF | Runtime dependencies, endpoint publishing, and TLS |
| Email | Jakarta Mail implementation and SMTP server | TLS, authentication, secrets, and sending limits |

Not every application needs all the services above. For a Spring MVC application using JDBC, Tomcat plus a JDBC pool and database may be enough. If an application relies heavily on deeply integrated CDI, JPA, JTA, and JMS, assembling multiple implementations manually can raise configuration and operational costs; a Jakarta EE application server may be a simpler choice.

When integrating libraries into Tomcat, clearly establish:

- Which APIs and implementations belong in `WEB-INF/lib`, and which APIs are provided by the container.
- Whether implementation versions are compatible with Tomcat's Jakarta namespace and Servlet version.
- Who creates, manages, and closes resources such as thread pools, schedulers, connection pools, entity manager factories, and message consumers.
- Which services must be configured at the application, Tomcat, or infrastructure level.
- How multiple instances are deployed, sessions are stored, secrets are managed, and monitoring and failure recovery work.

In particular, avoid bundling a duplicate of a container-managed API at a different version inside the WAR. Classloader conflicts can cause `ClassCastException`, `NoSuchMethodError`, `LinkageError`, or hard-to-reproduce deployment errors.

## 7. Choosing Tomcat or a Jakarta EE application server?

Tomcat is usually appropriate when:

- The application primarily uses Servlet, JSP, WebSocket, or a web framework running on Servlet.
- Remaining services are already provided by frameworks or external systems.
- The development team wants a lean runtime with clear configuration and explicit management of each needed component.
- The application is designed to be stateless, integrating with databases and services over clear protocols.

A Jakarta EE application server is usually a better fit when:

- The application depends heavily on CDI, EJB, JPA, JTA, JMS, or other platform services.
- A standardized environment providing multiple services under a cohesive profile is needed.
- Legacy applications were developed and tested for a specific application server.
- The cost of integrating, versioning, and operating each implementation on Tomcat outweighs the benefit of a lean runtime.

No single option is best for every system. Start from the APIs the source code actually uses, the services needed at runtime, and how the system is operated. If an application needs only Servlet and JDBC, picking a full application server may increase the number of components you must manage. Conversely, if an application expects EJB, CDI, and JTA yet is deployed onto plain Tomcat, the operations team will have to fill in many missing pieces manually.

## 8. Pre-deployment verification checklist

Before deploying a WAR onto Tomcat, you can use the following checklist:

1. **List the APIs the application uses.** Inspect `jakarta.*` or `javax.*` packages and major frameworks in the dependency tree.
2. **Cross-check against Tomcat's capabilities.** Identify which APIs are container-provided and which need separate implementations.
3. **Verify versions.** Match Java, Tomcat, Servlet, Pages, EL, WebSocket, and framework versions.
4. **Check dependency scopes.** Container-managed APIs typically use `provided`; application-bundled implementations must be packaged or placed in configured locations.
5. **Check resources.** Verify JNDI resources, datasources, credentials, TLS, external services, and connection limits.
6. **Verify startup and shutdown behavior.** Ensure frameworks initialize, threads and connections are released, and no classloader errors occur.
7. **Test on the exact production runtime.** Run the WAR against the same Tomcat branch, Java version, and key configurations before release.

A common sign of scope confusion is an application running in an IDE or on a full server, then failing when moved to Tomcat. The usual reason is that the first environment provided CDI/JPA/JTA or a library that Tomcat does not have. Therefore, testing on the exact target runtime is mandatory.

## 9. Conclusion

Tomcat provides a Java web environment focused on Servlet: connectors, application lifecycles, Servlets, JSP/EL, WebSocket, sessions, web-container-layer security, JNDI resources, and operational tooling. These capabilities suffice for many web applications, especially when combined with frameworks like Spring and external infrastructure services.

Tomcat is not a full implementation of Jakarta EE. Services such as CDI, JPA, EJB, JTA, JMS, JAX-RS, JAX-WS, Faces, Batch, or Mail require separate implementations and configurations, or an application server that supplies them. Distinguish between APIs used for compilation and implementations actually present at runtime, and match the Tomcat version with the application's `javax.*`/`jakarta.*` namespace.

## References

- [Apache Tomcat – Which Version Do I Want?](https://tomcat.apache.org/whichversion): mapping table of Tomcat versions to supported specifications and minimum Java versions.
- [Apache Tomcat 11 Documentation](https://tomcat.apache.org/tomcat-11.0-doc/): documentation on configuration, connectors, web applications, monitoring, logging, and Tomcat 11 features.
- [Jakarta EE Tutorial – Overview](https://jakarta.ee/learn/docs/jakartaee-tutorial/current/intro/overview/overview.html): overview of Jakarta EE services and profiles.
- [Jakarta EE Platform Guide](https://jakarta.ee/learn/specification-guides/jakarta-ee-platform/): scope of Core Profile, Web Profile, and Platform.
