# Closing a session with the Spring ApplicationContext lifecycle

In a **Spring Data Cassandra** application, `CqlSession` is the central object connecting to Apache Cassandra. `CassandraRepository`, `CassandraTemplate`, and underlying CQL queries use this session to send requests to the cluster. When the application starts, the session must be created **before** data operations begin; when the application stops, the session must be closed **after** components using it have finished their work.

This lesson belongs to the **Connection Configuration** chapter and explains how to align `CqlSession`'s lifecycle with **Spring's `ApplicationContext`**: letting Spring instantiate the bean, manage ownership, invoke the right close operation, and prevent connection/thread leaks. The examples target Spring Boot 3.x, modern Spring Data Cassandra, and Java driver 4.x; if your project uses another version, verify the corresponding APIs and property names.

## 1. Why must `CqlSession` be managed by the application lifecycle?

The Java driver's `CqlSession` is not merely a TCP socket. It manages long-lived resources such as CQL connections to eligible nodes, topology/schema metadata, load balancing, request handling, and internal driver execution threads.

- Creating a session incurs connection and initialization overhead; **never create a new session per HTTP request or per query**.
- A session is designed for concurrent multi-threaded use, so one shared managed session normally serves an entire application targeting one cluster/default keyspace.
- When shutting down the application, session resources must be explicitly released rather than dropping the Java reference and waiting for garbage collection.
- Even though connection pools are managed by the driver, **session lifecycle is owned by the application/Spring**, not by individual repositories.

Usage flow example:

```mermaid
flowchart TB
    C["Spring ApplicationContext"]
    C -->|"Creates and owns"| S["CqlSession bean"]
    S --> D["Java driver: connections, metadata, I/O"]
    C --> T["CassandraTemplate bean"]
    C --> R["CassandraRepository bean"]
    T -->|"Shares"| S
    R -->|"Shares"| S
    D --> CL["Cassandra cluster"]
    C -.->|"Context closes: calls close()"| S
```

The "Shares" arrows illustrate the logical relationship; in practice, repositories go through intermediate Spring Data components. The key point is that **closing a session impacts every object still using that session**.

## 2. Lifecycle states of a session

When Spring coordinates normal startup and shutdown:

| Phase | Spring / ApplicationContext | `CqlSession` | What the app must do |
| --- | --- | --- | --- |
| Initialization | Registers and creates beans by dependency order | Driver opens session and discovers connections/topology | Configure contact points, local DC, authentication, and TLS properly. |
| Active | Service/repository beans serve requests | Session stays open, shared across many operations | Never close it inside business methods. |
| Shutdown starts | Context receives close request | Session must still serve finishing work | Stop accepting new work; wait for in-flight tasks within shutdown limits. |
| Bean destruction | Spring destroys managed singletons | Calls the session's destroy/`close()` method | Ensure the session has a single clear owner. |
| Terminated | Context is closed | Connections and driver resources released by close process | Do not keep using repositories/templates from the old context. |

Overall sequence:

```mermaid
sequenceDiagram
    participant OS as JVM / orchestrator
    participant CTX as Spring ApplicationContext
    participant JOB as Request handlers / background jobs
    participant DB as CqlSession bean
    participant CL as Cassandra cluster
    OS->>CTX: Application shutdown signal
    CTX->>JOB: Stop accepting new work
    JOB-->>CTX: Finish or cancel in-flight work
    CTX->>DB: Destroy bean / close()
    DB->>CL: Close CQL connections
    DB-->>CTX: Session close complete
    CTX-->>OS: Exit
```

This diagram represents the operational goal, not a guarantee that Spring automatically understands every thread spawned manually by the application. For background jobs, custom threads, schedulers, or async callbacks, developers must ensure they stop cleanly before the session is destroyed.

## 3. Recommended approach: let Spring Boot manage `CqlSession`

If a project uses Spring Boot with a Spring Data Cassandra starter and defines no custom session, **auto-configuration** creates connection beans matching your Cassandra settings. Spring owns the session bean inside `ApplicationContext` and handles destroying it when the context closes.

Example `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: cassandra-1.internal:9042,cassandra-2.internal:9042
    local-datacenter: dc1
    keyspace-name: commerce
    username: ${CASSANDRA_APP_USERNAME}
    password: ${CASSANDRA_APP_PASSWORD}
```

Addresses, DC name, keyspace, and environment variables are illustrative only. The cluster must have networking, authentication, and TLS configured for your deployment environment. Credentials are supplied securely at runtime; **never commit real passwords** to repositories.

In a standard setup:

1. Spring Boot reads `spring.cassandra.*` properties.
2. Auto-configuration initializes `CqlSession`.
3. Spring Data Cassandra infrastructure creates templates/repositories backed by that session.
4. When closing the context, Spring runs lifecycle teardown on its managed beans, including closing the session.
5. Individual queries never need to—and must never—call `session.close()`.

Example service using only a repository:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerQueryService {
    private final CustomerRepository customers;

    public CustomerQueryService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer findById(UUID customerId) {
        return customers.findById(customerId).orElse(null);
    }
}
```

This assumes `CustomerRepository` is a valid repository and `Customer` is mapped to the schema. The service **neither creates nor closes the session**; Spring Data uses the context-managed session.

### Why not put `close()` inside a service?

Consider this code with **broken ownership**:

```java
// Anti-pattern: DO NOT do this inside every request.
public Customer load(UUID id) {
    try {
        return repository.findById(id).orElse(null);
    } finally {
        cqlSession.close(); // Closes the shared resource for the entire application!
    }
}
```

Closing the session at the end of one request leaves concurrent and subsequent requests without a working connection for CQL execution. Queries executed after the session closes will fail; the exact exception depends on the driver and code path.

Rule: **the component that creates/owns the session is responsible for closing it**. Repositories, services, and controllers merely "borrow" Spring's session to do work.

## 4. When creating a session manually: explicitly declare the bean destroy method

Some projects need specialized driver settings or do not use auto-configuration. When creating `CqlSession` yourself, register it as a **Spring bean with an explicit lifecycle**.

Java configuration example:

```java
import java.net.InetSocketAddress;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CassandraSessionConfiguration {

    @Bean(destroyMethod = "close")
    public CqlSession cqlSession() {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
            .withLocalDatacenter("dc1")
            .withKeyspace(CqlIdentifier.fromCql("commerce"))
            .build();
    }
}
```

**Reading the example:**

- `CqlSession.builder().build()` constructs a shared session usable across multiple repositories/templates.
- `@Bean` places the session under `ApplicationContext` management.
- `destroyMethod = "close"` instructs Spring to invoke `close()` when destroying this singleton bean.
- Contact point `127.0.0.1` and `dc1` are local examples; real projects must supply valid topology settings.
- If authentication/TLS is enabled, configure credentials and trust material on the builder (or load the corresponding driver configuration).

Spring can infer destroy methods for suitable resource types (such as `close`), yet declaring `destroyMethod = "close"` makes **ownership and shutdown behavior explicit** in manual configuration.

If Spring Boot is already creating the session, **do not add a second `@Bean CqlSession` just to close it**. Replacing auto-configuration with a custom session must be an intentional decision; depending on initialization details, adding a custom bean causes Boot auto-configuration to *back off*.

### When using `AbstractCassandraConfiguration` or `CqlSessionFactoryBean`

Spring Data Cassandra also supports configurations based on `AbstractCassandraConfiguration` and session factory beans. When using these approaches, verify which bean/factory **owns the session** and how destruction is registered in your Spring Data version. Never create a session in a custom factory and also close it again across multiple `@PreDestroy` methods.

Avoid mixing session creation strategies unnecessarily:

| Initialization method | Session owner | Closing |
| --- | --- | --- |
| Spring Boot auto-configuration | Context via Boot-created bean | Handled by Boot/Spring lifecycle. |
| `@Bean(destroyMethod = "close")` returning self-built session | Context via user-defined bean | Spring calls `close()` when destroying the bean. |
| Spring Data factory bean managing the session | Spring Data factory/bean lifecycle | Handled by factory-integrated teardown; never close manually from services. |
| `CqlSession.builder().build()` outside Spring | Code that created the session | That same code must call `close()` when finished; never leak open resources. |

## 5. How do `close()` and `closeAsync()` differ?

The Java driver provides both a synchronous close method and an asynchronous close mechanism:

- `session.close()`: requests session closure and blocks until closing completes per the driver's contract. Easy to integrate as Spring's synchronous destroy method.
- `session.closeAsync()`: initiates closing asynchronously, returning an observable handle (such as `CompletionStage` in Java driver 4.x). Lifecycle code must wait on or track completion before declaring shutdown finished.

Example when **your own code owns the session outside Spring**:

```java
CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .build();

try {
    // Use session to execute CQL in a short-lived tool.
    session.execute("SELECT keyspace_name FROM system_schema.keyspaces");
} finally {
    session.close();
}
```

This snippet scopes `session` to a short-lived tool/batch and closes it in that exact scope. It is **not** a pattern to apply per request in a web application using a singleton session.

If you use `closeAsync()` to orchestrate complex shutdowns, handle completion and timeouts intentionally. **Never call `closeAsync()` and exit the JVM immediately assuming everything finished closing.**

## 6. Shutdown ordering: stop tasks first, close session last

An application handling HTTP requests alongside scheduled jobs or queue consumers writing to Cassandra typically needs this shutdown sequence:

1. **Stop accepting new work:** close HTTP listeners/queue consumers or flip flags to reject new tasks.
2. **Wait for in-flight work:** allow critical CQL writes/reads to complete within allowed deadlines; decide retry/recovery if deadlines expire.
3. **Stop producers/workers and release their resources:** schedulers, executors, listeners, queue consumers.
4. **Close `CqlSession`:** Spring destroys the session bean after dependent components finish their lifecycles.
5. **Terminate the process:** observability/logs confirm shutdown completed.

Spring publishes `ContextClosedEvent` when context shutdown begins, stops `Lifecycle`/`SmartLifecycle` beans in phase order, and destroys singletons afterward. **`ContextClosedEvent` does not mean the session is already closed**: dependent beans may still need the session during their stop phase.

### Using `SmartLifecycle` for background tasks

If an application runs polling workers, custom schedulers, or consumers writing to Cassandra, you can implement `SmartLifecycle`:

- `start()` begins accepting and processing data once the application is ready.
- `stop(Runnable callback)` stops accepting new messages, waits for active tasks to reach a safe point, and calls `callback.run()` to signal completion.
- `getPhase()` coordinates stop ordering across component groups (higher phases generally stop first).
- Avoid holding the callback indefinitely; enforce bounded shutdown, cancellation/retry policies, and tracking of unprocessed work.

Condensed **logic** sketch, not a complete consumer implementation:

```text
stop(callback):
    stopTakingNewMessages()
    requestCurrentTasksToFinish()
    whenTasksDrainedOrDeadlineReached():
        releaseConsumerResources()
        callback.run()

Spring proceeds to destroy beans:
    ... -> cqlSession.close()
```

In projects using `TaskScheduler`, `Executor`, Kafka listeners, or messaging listener frameworks, prefer the framework's built-in lifecycle/shutdown hooks instead of reinventing shutdown logic.

### Configuring Spring Boot graceful shutdown

Example for an HTTP service:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

This configuration gives Spring Boot time for graceful shutdown phases, such as draining active HTTP requests. **It does not guarantee all scheduled tasks or async queries automatically finish**, nor does it extend external orchestrator deadlines (Docker/Kubernetes/systemd). Total timeout must fit inside `terminationGracePeriodSeconds` or your deployment system's stop budget.

### Dependency relationships enforce sensible destruction order

Spring normally destroys singletons in reverse dependency order: a bean depending on the session is destroyed **before** the session bean. Express dependencies via constructor injection where needed:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.stereotype.Component;

@Component
public class CassandraHealthProbe {
    private final CqlSession session;

    public CassandraHealthProbe(CqlSession session) {
        this.session = session;
    }

    public boolean isSessionAvailable() {
        return !session.isClosed();
    }
}
```

`isClosed()` only reports the session's closed state—**it does not prove the cluster is healthy or queries will succeed**. Full readiness checks require a safe connectivity/query signal with bounded timeout and cost.

Constructor injection makes the dependency between `CassandraHealthProbe` and the session explicit. To guarantee stop ordering for complex background tasks, still use proper lifecycle hooks rather than relying solely on bean references.

## 7. What happens when the context closes?

### Case A — Normal Spring Boot web application

1. The JVM receives a clean stop signal, such as `SIGTERM` from the orchestrator.
2. Spring's shutdown hook closes `ApplicationContext` according to configuration.
3. Spring performs graceful shutdown on active servers, stops lifecycle beans, and destroys singletons.
4. The `CqlSession` bean is closed; the driver releases connections and session-managed resources.

If the process is killed abruptly (such as `SIGKILL`, hard crash, or power loss), shutdown hooks **are not guaranteed to run**. The OS reclaims process resources while Cassandra handles severed connections via server mechanisms. Never base business correctness solely on shutdown callbacks running.

### Case B — Batch/CLI application creating a context and exiting

When a short-lived command-line application controls when it exits:

```java
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;

public class BatchMain {

    public static void main(String[] args) {
        try (ConfigurableApplicationContext context =
                 new SpringApplicationBuilder(BatchApplication.class)
                     .web(WebApplicationType.NONE)
                     .run(args)) {

            context.getBean(OrderImportService.class).importOrders();
        } // context.close() runs automatically when exiting try-with-resources.
    }
}
```

This assumes `BatchApplication` and `OrderImportService` are defined; `importOrders()` must be synchronous or await all async work before returning. When the `try` scope exits, the context closes and destroys its owned session bean.

**Do not wrap `SpringApplication.run(...)` in `try-with-resources` inside a normal HTTP server's `main` method**, because `main` will immediately close the context right after startup completes.

### Case C — Tests using Spring TestContext

With `@SpringBootTest` or integration tests using Spring TestContext:

- Contexts may be **cached and reused** across tests for speed.
- Tests must never call `CqlSession.close()` on an injected bean, as doing so breaks subsequent tests sharing that context.
- The framework closes the context upon cache eviction or test suite completion; `@DirtiesContext` marks a context for recreation, though it should not be overused merely to "clean up sessions" after every test method.
- If a test manually builds its own context, the test must close that context itself (for example via `try-with-resources`).

In a test specifically verifying post-shutdown behavior by closing the session, use a **dedicated isolated context** instead of closing a bean in a shared context.

## 8. Multiple contexts or multiple clusters: who is the owner?

There is not always a single `CqlSession` in a JVM. One process may connect to two distinct clusters or deploy parent/child `ApplicationContext`s. In such setups, clearly determine:

- Which bean/context owns each session?
- Which beans use which session? Are `@Qualifier` and bean names unambiguous?
- Was any session created **outside Spring** and exposed into multiple contexts?
- Which context is permitted to close the session? Could external code still use the session after that context closes?

For instance, a bean whose lifecycle is owned by an external system and registered into Spring for consumption may need **bean adapter destroy-method inference disabled**, but only when external lifecycle management genuinely handles `close()`. For Spring-owned sessions, keeping the destroy method is standard practice.

Regardless of session count, **avoid double ownership**: two contexts or two components both believing they own closing an instance can break active work. Calling `close()` twice may be idempotent in some driver cases, yet design must never rely on duplicate closing.

## 9. Common errors and verification

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| After the first request, all subsequent Cassandra queries fail | Controller/service calls `session.close()` after each request | Find where the session is created/closed; restore ownership to the Spring bean. |
| App stopped, yet driver resources remain alive | Session built via `new`/`builder` outside Spring and never closed | Register as a managed bean or close within the true owner's scope. |
| During shutdown, final jobs fail with session closed | Producer/scheduler still sends CQL after session destruction | Stop incoming work first, await in-flight tasks, and use ordered lifecycle phases. |
| Test A passes, Test B fails with "session closed" | Test A closed a bean from a TestContext-cached context | Do not close injected beans; use a separate context for shutdown tests. |
| Slow startup or unusual connection growth | Creating multiple `CqlSession` instances per repository/request | Share a Spring singleton session at the appropriate app/cluster scope. |
| Application exits immediately after startup | Wrapping web server `ApplicationContext` in `try-with-resources` inside `main` | Let Boot manage server lifecycle. |
| Shutdown times out | Unfinished async tasks, slow driver close, or grace period too short | Measure component stop times; bound in-flight work and adjust deadlines reasonably. |
| After restart, some tasks are lost | Background work interrupted mid-flight during shutdown | Implement idempotency, checkpoints/acks, retries, and application-level error handling. |

### Pre-production operational verification checklist

1. **Bean ownership:** only necessary `CqlSession` beans exist, each with one clear owner.
2. **Bean creation:** use Spring Boot auto-configuration or managed `@Bean`/factory definitions; never build sessions inside repository methods.
3. **Bean closing:** appropriate destroy method is configured; controllers/services never call `close()`.
4. **Stop order:** HTTP handlers, message consumers, schedulers, and async tasks finish before the session closes.
5. **Environment:** contact points, local datacenter, authentication, TLS, and keyspace are accurately configured.
6. **Shutdown bounds:** Spring timeouts fit within orchestrator deadlines and in-flight request budgets.
7. **End-to-end test:** start the service, execute sample queries, send a graceful stop signal, inspect logs/resources, and confirm clean exit within deadline.
8. **Business durability:** background jobs implement retry/ack/checkpoint policies for unexpected process termination.

These checks require operational and integration testing; they cannot be inferred merely from having the right bean annotations. Cassandra has its own replication, consistency, and paging semantics: a stable session enables operations to run, yet **does not replace** proper partition key design or retryable job handling.

## 10. Scenario exercises

**Scenario 1:** A REST API uses `CassandraRepository` to look up data. The dev team calls `session.close()` in a controller method's `finally` block to "release the connection after responding."

- What can happen to concurrent and subsequent requests?
- Who actually owns the session when Spring Boot auto-configures it?
- Where should the fix be made?

**Scenario 2:** A service consumes messages from a queue, writes asynchronously to Cassandra, and just received `SIGTERM` from Kubernetes. The system closes `ApplicationContext` while write callbacks may still be running.

- Which component must stop accepting messages first?
- Why must in-flight work finish before closing `CqlSession`?
- Why must `spring.lifecycle.timeout-per-shutdown-phase` fit within the external process stop deadline?

**Scenario 3:** A team writes a batch app creating a `ConfigurableApplicationContext` to run once and exit. They want to guarantee the session closes even if processing throws an exception.

- Which Java construct closes the context automatically in a `finally` equivalent?
- Why does that pattern fit a batch app yet fail if wrapped around a web server's `SpringApplication.run(...)`?

**Suggested answers:**

1. Repositories sharing the session fail once it is closed prematurely; Boot/Spring owns the session; remove `close()` from the controller and let the Spring lifecycle handle it.
2. The consumer stops taking new work, then safely awaits/cancels active writes; the session only closes once they no longer need connections. External shutdown limits must accommodate those stop phases, or the process may be force-killed.
3. `try (ConfigurableApplicationContext context = ...) { ... }` guarantees `close()` runs whether exiting normally or via exception. A batch job exits when done, whereas a web server must keep its context alive to serve requests.

**Remember:** In a Spring Data Cassandra application, create and use **`CqlSession` as a long-lived resource owned by the Spring `ApplicationContext`**. Let Spring invoke `close()` at shutdown, proactively drain HTTP/background work beforehand, and never close the session at the per-query, repository, or request level.
