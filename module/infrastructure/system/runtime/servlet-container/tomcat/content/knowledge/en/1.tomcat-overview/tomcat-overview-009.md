# When to choose Tomcat and constraints to consider

Apache Tomcat is often a strong choice when a Java application needs a Servlet-standard deployment environment with HTTP connectors, servlet lifecycles, classloaders, sessions, and WAR deployment. However, the fact that Tomcat can run an application does not mean it satisfies every requirement of a Java application platform. Before choosing it, cross-check the programming model, Java version, Jakarta Servlet standard, packaging approach, integration needs, and operational capabilities.

In module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, Tomcat is studied as a servlet container for Java web applications: from connectors and servlet lifecycles to classloaders, WARs, sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. This lesson turns those topics into decision criteria. The goal is to select an appropriate Tomcat model, spot limitations early, and know when a different platform is needed.

## 1. Identify Tomcat's exact role

Tomcat is a servlet container and HTTP server. It accepts connections, forwards requests to web applications, manages web component lifecycles, and sends responses back to clients. Core capabilities commonly used by applications include:

- Jakarta Servlet: servlets, filters, listeners, URL mappings, and request/response processing.
- Jakarta Server Pages (JSP) and Expression Language (EL): building server-side web views.
- Jakarta WebSocket: bidirectional communication over WebSocket.
- Sessions and container-scoped web state management.
- JNDI naming and resource configuration such as `DataSource` entries needed by applications.
- Operational components such as connectors, TLS, access logs, JMX, and classloaders.

Tomcat **is not a full Jakarta EE application server**. By itself, it does not provide a complete suite of platform services such as an EJB container, a JMS provider, or a full JTA transaction manager. Capabilities such as CDI or JPA typically come from frameworks and libraries integrated by the application. If a system relies on those platform services, account for the costs of adding, configuring, testing, and supporting them when using Tomcat.

This distinction prevents two common mistakes. First, choosing Tomcat simply because an application is written in Java when the application actually needs many application-server services. Second, choosing a full application server when the application only needs Servlets and common libraries, making the deployment platform needlessly complex.

## 2. Check Java and Jakarta compatibility first

The Tomcat version must be simultaneously compatible with the JDK, the Servlet/Jakarta standard the application compiles against, frameworks, and third-party libraries. This is often the technical constraint with the largest impact on upgrade costs.

### 2.1. JDK and Servlet standard compatibility

Each Tomcat branch supports a specific range of Java versions and a specific Servlet/Jakarta specification version. Before locking in a version, consult the official compatibility matrix for the target Tomcat branch, then cross-check against:

1. The JDK version used at compile time and the actual JDK on the runtime host.
2. The Servlet API version declared by the application.
3. The Spring Framework, Spring Boot, or other web framework version.
4. Security, logging, JSON, ORM, and database connectivity libraries.
5. Build tools, test plugins, and packaging pipelines.

Do not check only `java -version` on a developer laptop. CI environments, container images, staging, and production hosts must use compatible JDKs consistently, or any intentional differences must be explicitly accounted for.

### 2.2. The `javax.*` and `jakarta.*` boundary

A major generational platform shift is the namespace migration from `javax.*` to `jakarta.*` for Jakarta EE APIs, including Servlet. Tomcat 9 belongs to the Servlet generation using `javax.servlet`; Tomcat 10 onward uses `jakarta.servlet`.

For example, an older servlet might declare:

```java
import javax.servlet.http.HttpServlet;
```

In an application migrated to the Jakarta namespace, the corresponding import is:

```java
import jakarta.servlet.http.HttpServlet;
```

This is an API- and bytecode-level change, not just renaming a package in one import line. All dependencies, filters, listeners, integration libraries, test code, and related configurations must be compatible. A WAR compiled for the old namespace cannot simply run as-is on a container using the new namespace.

When upgrading, list all dependencies still referencing `javax.servlet`, verify whether Jakarta-compatible releases exist for each library, and run integration tests on the exact target Tomcat version. Migration tools can assist in some cases, but they do not replace testing application behavior.

### 2.3. Read compatibility matrices rather than chasing the latest version number

A newer version may require a newer JDK and a newer specification. If the application or its libraries are not ready, upgrading directly can turn into a major migration project. Conversely, staying on an end-of-life branch increases security and operational risk.

Record at least the following details in your technical decision:

| Component | Questions to answer |
|---|---|
| Tomcat | Which branch is still supported and receiving security patches? |
| JDK | What is the minimum version, actual runtime version, and update policy? |
| Servlet/Jakarta | Which specification version and namespace does the application use? |
| Framework | Does the framework version support the chosen container? |
| Dependencies | Are any libraries incompatible or unmaintained? |
| Build and CI | Can builds, tests, and packaging align consistently with the runtime? |

## 3. Match application requirements against platform capabilities

Tomcat fits when most of an application's needs fall within the standard Servlet web model. A Spring MVC application, a JSP/Servlet application, or a WAR-packaged Java web service can usually run well on Tomcat if dependencies are compatible.

Conversely, reconsider the choice if the application needs the following services:

- An EJB container to manage enterprise beans and related mechanisms.
- A platform-managed JMS provider.
- A JTA transaction manager for distributed transactions.
- Other Jakarta EE services uniformly provided and managed by an application server.
- Enterprise administration, clustering, or integration mechanisms standardized by the organization on a specific application server.

Libraries can be added to provide similar capabilities when running on Tomcat, but you must factor in ownership of version selection, configuration, security, monitoring, and upgrades for each piece. If many services must be stitched together manually, an application server such as WildFly, Payara, or a commercial platform already used by the organization may fit better.

A useful evaluation technique is writing requirements in terms of behavior rather than technology names alone. For instance, instead of writing "needs transactions," specify whether transactions span a single database connection or coordinate across multiple resources; instead of writing "needs messaging," specify whether the application needs a client library to connect to an external broker or a platform-managed JMS provider.

## 4. Choose the deployment model: standalone, embedded, or container

Tomcat can be operated in multiple models. Each model changes packaging, updates, fault isolation, and the division of responsibilities between development and operations teams.

### 4.1. Standalone Tomcat with WAR

In the standalone model, operations installs Tomcat as a separate runtime. Applications are packaged as WARs and deployed into the container, usually via `webapps`, deployment mechanisms, or standardized release workflows.

This model fits when an organization wants centralized runtime management, runs multiple web applications on a Tomcat cluster, or preserves a WAR deployment contract between development and operations.

Points to consider:

- Tomcat and JDK versions must be managed consistently across nodes.
- Environment configuration must be separated from WAR contents so the same artifact can run across staging and production.
- Context paths, startup ordering, deployment procedures, and rollback procedures must be clearly defined.
- Multiple applications sharing one process share resources and can impact one another if one consumes excessive CPU, memory, or threads.
- Reloading an application can leave behind threads, JDBC drivers, or objects in memory if the application does not release resources cleanly.

Do not treat copying a WAR into `webapps` as the entire release process. Production requires artifact verification, controlled rollout, health checks, log monitoring, and rollback capability.

### 4.2. Embedded Tomcat

In the embedded model, Tomcat is packaged with the application, commonly seen in Spring Boot applications. The application can run as an independent process instead of requiring an external shared Tomcat installation.

Common benefits:

- Runtime and application are released as a single unit.
- Tomcat version can be managed alongside application dependencies.
- Each service can have its own deployment lifecycle and configuration.
- Fits microservices or container-image deployment models.

Constraints to account for include artifact size, runtime dependency updates, port and TLS configuration, per-process resource management, logging, health checks, and shutdown signal handling. With embedded Tomcat, the application must still obey servlet container limits and security requirements.

### 4.3. Tomcat in containers or Kubernetes

Containerization changes packaging and operations, but does not remove the responsibility for configuring Tomcat. Images should be built from trusted base images, pin JDK/Tomcat versions, be patched regularly, and never bake in secrets.

In container orchestration environments, verify:

- Whether the Tomcat process receives shutdown signals and completes in-flight requests within the grace period.
- That readiness probes report ready only after the application has truly finished initializing.
- That liveness probes detect hung states without triggering continuous restarts during temporary overload.
- That logs go to stdout/stderr or the platform's centralized collector per standards.
- That CPU and memory limits account for heap, threads, direct buffers, and off-heap memory regions.
- That configuration is injected via environment variables, secret stores, or volumes rather than hardcoded per environment.

Containers do not automatically make an application stateless, ensure sessions are shared, or replace JDK/Tomcat compatibility verification.

## 5. Consider connectors, reverse proxies, and TLS

Connectors are the entry points accepting connections from clients or reverse proxies. Connector selection and network topology directly impact security, performance, and how Tomcat sees requests.

### 5.1. Direct traffic to Tomcat or behind a proxy?

In production, Tomcat usually sits behind a reverse proxy or load balancer. The front layer can handle TLS termination, load balancing, rate limiting, traffic filtering, and network policies. Clearly specify:

- Do clients connect via HTTPS to the proxy or directly to Tomcat?
- Does the proxy forward to Tomcat over HTTP or HTTPS?
- Which headers pass the original client IP and scheme?
- Which proxies or network ranges should Tomcat trust for those headers?
- Do health checks traverse the proxy or hit the node directly?

If Tomcat needs to recognize that the original request was HTTPS after proxy TLS termination, the proxy configuration and `RemoteIpValve` must align. Trust forwarded headers only from trusted proxies; accepting client-supplied headers allows spoofing of source IP, scheme, or security metadata.

### 5.2. TLS and certificates

If TLS terminates at Tomcat, manage certificates, private keys, renewal cycles, allowed protocols, and cipher suites. If TLS terminates at the load balancer, define the protection level between the load balancer and Tomcat and lock down the internal network path.

Session cookies must be configured appropriately for HTTPS, especially `Secure`, `HttpOnly`, and `SameSite` policies matching application needs. Avoid conflicts between security headers injected at the proxy and headers emitted by the application.

### 5.3. HTTP connectors and AJP

An HTTP/1.1 connector is usually the most direct and observable choice. HTTP/2 can fit when multiplexing is needed and TLS, client, proxy, and runtime conditions have been verified.

Enable AJP only when the architecture genuinely requires it, such as legacy proxy setups standardized on AJP integration with Tomcat. Restrict the AJP port to trusted networks, configure a secret per version requirements, and never expose it to the Internet. Do not enable connectors just because they appear in sample configurations.

## 6. Evaluate sessions and multi-node scaling

Tomcat can manage HTTP sessions, but sessions in one node's memory do not automatically become shared cluster state. This must be solved before scaling horizontally.

Three common directions:

1. **Sticky sessions:** the load balancer attempts to route a user's requests to the same node. Simple, but node failures or redeployments can still lose sessions without fallback storage.
2. **Replication or clustering:** synchronize sessions across nodes via a configured mechanism. Assess network transfer cost, serialization compatibility, and rolling deployment behavior.
3. **External session store:** store sessions in an external service. Decouples state from Tomcat lifecycles, while adding an external dependency to secure, monitor, and scale.

None of these options are free. Large sessions increase memory, storage, and transfer overhead. Sessions holding non-serializable or version-sensitive objects can fail during replication or application upgrades. Where possible, stateless design or keeping business state in dedicated data stores makes scaling and deployment far more predictable.

When using session cookies, define lifetimes, expiration, invalidation on logout, and session handling after privilege changes. Do not store passwords, long-lived tokens, or unnecessary sensitive data in sessions.

## 7. JNDI, DataSources, and resource management

JNDI allows applications to look up named resources, such as a container-configured DataSource. This can separate connection config from source code and support shared deployment environments.

Before choosing JNDI, clarify:

- Is the DataSource created and managed in Tomcat or inside the application?
- Which library manages the connection pool, and how many pooling layers exist?
- Who manages usernames, passwords, certificates, and secret rotation?
- Do pool limits match database connection limits?
- How does the application close and release resources on stop or reload?

Do not stack multiple connection-pooling layers without understanding each layer's role. If Tomcat supplies a DataSource via JNDI, the application should use that configured resource. If the application manages its own pool such as HikariCP, avoid creating an unnecessary second pool in the container.

Calculate pool limits across all instances. For example, if each instance allows up to 30 connections and the system runs 8 instances, total potential connections reach 240, excluding other applications. That total must fit within the database connection budget and match real workload patterns.

## 8. Classloaders, application isolation, and reload risks

Tomcat uses a classloader model to load shared classes and per-application classes. This enables multiple applications to run inside one container, while introducing dependency and resource-lifecycle constraints.

When deploying multiple applications on one instance, decide which libraries live in shared runtime locations and which are packaged inside each WAR. Placing libraries in shared locations reduces duplication, but raises version-conflict risk and causes a single upgrade to impact multiple applications.

An application that does not release all resources on reload can retain references to its old classloader. Common causes include:

- Application-spawned threads still running after the context stops.
- JDBC drivers registered but not properly deregistered.
- `ThreadLocal` variables, timers, executors, or callbacks holding references to application classes.
- Libraries registering global listeners or hooks without unregistering on application stop.
- Static caches holding objects belonging to the web application's classloader.

If deployments are frequent, applications do not trust one another, or strong fault isolation is required, separating into distinct processes or containers is safer than relying solely on classloaders inside a shared Tomcat.

## 9. Security, support lifecycles, and operational ownership

Choosing Tomcat also means committing to a maintenance cycle for the JDK, Tomcat, frameworks, and bundled libraries. A person or team must own monitoring security advisories, assessing impact, testing patches, and rolling out updates.

Minimum controls to include in operational standards:

- Run a supported Tomcat branch and plan upgrades before end-of-support.
- Patch the JDK and dependencies on schedule, addressing critical vulnerabilities by risk priority.
- Run Tomcat under a least-privilege OS account; restrict write permissions on installation and config directories.
- Remove or disable sample applications and unnecessary management components.
- Restrict access to Manager, Host Manager, JMX, and administrative ports to controlled networks.
- Enable only connectors and protocols actually needed; restrict listening ports via firewalls or network policies.
- Protect secrets, private keys, and configuration files; never put credentials in source code or logs.
- Maintain backup, rollback, certificate verification, and incident-response procedures.

Applications must still protect their own endpoints, authentication, authorization, CSRF protection where appropriate, input validation, and sensitive data handling. A hardened Tomcat configuration cannot replace application-layer security.

Regarding support, Apache Tomcat is open-source software under the Apache License 2.0. Using the software does not automatically come with a vendor production SLA. Organizations must decide whether to rely on internal teams, service providers, or commercial support contracts, and define response times and incident ownership.

## 10. Performance, resource limits, and observability

Tomcat can serve high concurrency, but actual capacity depends on the entire request path: connectors, threads, application code, databases, external services, CPU, memory, and network. Increasing `maxThreads` does not automatically speed up a system. If the database pool is exhausted, adding threads may simply lengthen queues and increase database pressure.

When designing configurations, evaluate these settings together:

| Configuration group | Impact to evaluate |
|---|---|
| `maxThreads` | Concurrent request-processing threads per connector model; raising too high can cause CPU and resource contention. |
| `acceptCount` | Queued connections waiting when processing threads are busy; oversized queues increase latency instead of throughput. |
| `maxConnections` | Limit on connections held by the connector; must match OS resources and topology. |
| Timeouts | Connection or processing wait limits; must align with proxies, clients, and downstream service timeouts. |
| Heap and GC | Affects object capacity, garbage collection pause times, and latency. |
| DataSource pool | Limits concurrent database connections; must be summed across all instances. |

Never copy values verbatim from a sample `server.xml` into production. Measure baseline load, define latency and throughput targets, test under expected load, and adjust one configuration group at a time to observe impact.

A production system should collect at least:

- Access logs with processing duration, status codes, and necessary request metadata without exposing sensitive data.
- Startup logs, application logs, and container error logs, with rotation and centralized storage.
- CPU, heap, non-heap, garbage collection, thread counts, and connector status.
- Open connection counts, wait times, timeout errors, and DataSource pool status.
- HTTP error rates, latency percentiles, and throughput per endpoint or request group.
- JMX or equivalent metrics, plus procedures to capture thread dumps and heap dumps when needed.

Logs require retention policies, access controls, and masking for personal data or secrets. Thread dumps, heap dumps, and access logs can contain sensitive information, so control how they are generated, stored, and shared.

## 11. Quick comparison of options

The table below gives initial guidance. Final choices must still be grounded in application requirements, framework versions, and organizational operational capabilities.

| Criterion | Standalone Tomcat | Embedded Tomcat | Jakarta EE application server |
|---|---|---|---|
| Common packaging | WAR deployed onto a separate runtime | Application packaged with runtime | WAR/EAR or platform-specific format |
| Runtime management | Operations centrally manages the container | Runtime follows the application lifecycle | Managed via the application server platform |
| Platform scope | Primarily web/Servlet container | Primarily web/Servlet container | Can provide broader Jakarta EE services |
| Application isolation | May share a process when hosting multiple WARs | Usually one process/container per application | Depends on server and deployment |
| Fits when | Organization standardizes WARs and runs Tomcat separately | Self-contained services, independent deployment | Application needs server-provided enterprise services |
| Operational overhead | Shared config, classloaders, resource contention | Runtime dependencies, images, per-instance resources | Platform complexity, operations, and support cost |

Do not choose solely by "lightweight" or "full-featured." Balance technical requirements against team skills, system scale, support policies, and lifecycle operational costs.

## 12. Typical selection scenarios

### Scenario A: Spring Boot REST API application

The application uses Spring MVC without EJB or specialized Jakarta EE services, packaged as an executable JAR and deployed independently. Embedded Tomcat is usually a sensible choice. Development manages Tomcat dependencies with the application, while operations manages images, JDK, resources, and health checks.

### Scenario B: WAR-packaged Servlet/JSP application

The application deploys to a centrally managed runtime and uses Servlet, JSP, and a JNDI DataSource. Standalone Tomcat can fit if Servlet, JDK, and library versions are compatible. Standardize JNDI configuration, context paths, access controls, and rollback workflows.

### Scenario C: Application depending on EJB, JMS, and distributed transactions

If these services are mandatory platform requirements, standalone Tomcat alone does not fully meet them. Evaluate a Jakarta EE application server or another architecture that clearly supplies the required services. If Tomcat is still chosen, the organization must proactively add and operate each component.

### Scenario D: Many independent applications needing frequent releases

If applications have different release cadences, resource demands, or trust levels, placing them all inside one Tomcat creates operational coupling. Separating into distinct instances or containers limits blast radius and enables independent upgrades, at the cost of managing more runtimes.

## 13. Pre-production evaluation workflow

Use the following workflow during a design session or proof of concept:

1. **List requirements:** record web APIs, JSP, WebSocket, JNDI, sessions, transactions, messaging, and platform services the application actually needs.
2. **Lock the compatibility matrix:** verify JDK, Tomcat, Servlet/Jakarta, frameworks, and dependencies; flag libraries lacking compatible releases.
3. **Select the deployment model:** decide standalone, embedded, or container; define process boundaries, configuration approach, and each team's responsibilities.
4. **Design networking and security:** define proxies, TLS termination, connectors, forwarded headers, admin ports, secrets, and OS privileges.
5. **Design state handling:** choose local sessions, sticky sessions, replication, or external store; test behavior when a node stops.
6. **Load-test and size limits:** test threads, connection pools, heap, timeouts, latency, and resilience when databases or external services slow down.
7. **Verify operations:** confirm logs, metrics, health checks, alerts, backups, rollbacks, security patching, and incident runbooks.
8. **Document the decision:** state why Tomcat was selected, assumptions, accepted limitations, operational owners, and conditions for revisiting the choice.

A good decision has verifiable criteria. For example, instead of writing "Tomcat handles high load," state targets for requests/second, latency percentiles, error rate, startup time, CPU/memory limits, and test results on the planned configuration.

## 14. Decision checklist

Before approving Tomcat for an application, ensure you can answer these questions:

- [ ] Does the application truly need a Servlet container, or does it require a full Jakarta EE application server?
- [ ] Is the Tomcat version still supported and compatible with the JDK in use?
- [ ] Is the `javax.*` or `jakarta.*` namespace consistent across the application and dependencies?
- [ ] Are frameworks, libraries, builds, and pipelines compatible with the target runtime?
- [ ] Have we chosen standalone, embedded, or container and identified operational ownership?
- [ ] Have proxies, connectors, TLS, forwarded headers, and admin port access scopes been defined?
- [ ] Does the session strategy handle scale-out, restarts, and failover?
- [ ] Are JNDI, DataSources, connection pools, and secrets clearly managed?
- [ ] Do classloader configurations and application isolation boundaries match trust levels?
- [ ] Are logs, metrics, alerts, health checks, backups, rollbacks, and security patch schedules in place?
- [ ] Have load tests, dependency failure tests, and deployment procedures been verified in a production-like environment?

Tomcat is an effective choice when application requirements align with the servlet container role and the organization has clear runtime management practices. Sound decisions weigh compatibility, deployment model, networking, sessions, resources, and maintenance ownership together. When enterprise needs exceed the web container scope, evaluate an application server or alternative architecture before assembling too many extra services onto Tomcat manually.
