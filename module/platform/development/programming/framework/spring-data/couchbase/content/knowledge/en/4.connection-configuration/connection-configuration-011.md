# Closing Resources Aligned with the Spring ApplicationContext Lifecycle

## 1. The Problem: The Application Runs Correctly but Shuts Down Wrongly

In **Spring Data Couchbase**, an application can start up cleanly and use `CouchbaseRepository` and `CouchbaseTemplate` reliably, yet still fail during shutdown or when rolling out a new version. Typical scenarios include:

- A service calls `cluster.disconnect()` after each request, breaking connections for other repositories.
- The application creates `ClusterEnvironment` manually without calling `shutdown()` on exit.
- A background task or reactive pipeline keeps writing to Couchbase after `ApplicationContext` has already started closing.
- The project lets Spring Boot create an SDK client while also registering its own client, obscuring which resources must be closed.
- During a rolling deployment, a pod terminates abruptly before in-flight writes finish.

This lesson in the **Connection Configuration** chapter covers **closing resources aligned with the Spring `ApplicationContext` lifecycle**. That is a prerequisite for building a Couchbase access layer with performance, consistency, and operability, from document mapping and repositories to SQL++, TTL, CAS, transactions, and reactive APIs.

**After this lesson**, you will be able to:

1. Identify the owners of `ClusterEnvironment`, `Cluster`, `Bucket/Scope/Collection` handles, and Spring Data beans.
2. Know when the container destroys beans automatically and when the application must explicitly declare `destroyMethod`.
3. Design resource shutdown order according to dependency relationships.
4. Avoid prematurely closing shared SDK clients from controllers/services/repositories.
5. Coordinate graceful shutdown with synchronous work, reactive pipelines, and background tasks.
6. Verify cleanup with small tests, logs, and rollout procedures.

Examples illustrate **Spring Boot 3.x**, matching Spring Data Couchbase, and Couchbase Java SDK 3.x. Bean destruction behavior, return methods, or API names can depend on version; verify against your actual dependencies/version before applying in production.

## 2. Distinguishing Owned Resources from Usage Handles

The diagram below shows the dependency graph of a typical application:

~~~mermaid
flowchart TD
    C["Spring ApplicationContext"] --> E["ClusterEnvironment"]
    C --> CL["Cluster"]
    E --> CL
    CL --> B["Bucket handle"]
    B --> S["Scope handle"]
    S --> K["Collection handle"]
    CL --> F["CouchbaseClientFactory"]
    B --> F
    F --> T["CouchbaseTemplate / Converter"]
    T --> R["CouchbaseRepository"]
    R --> SV["Singleton service"]
    SV --> REQ["Requests and background tasks"]
~~~

**The relationships above do not mean every object is a separate connection requiring `close()`.**

| Component | Library | Role | Closing Policy |
| --- | --- | --- | --- |
| `ClusterEnvironment` | Couchbase Java SDK | SDK configuration environment and background resources | If self-created, call `shutdown()` after clusters using it stop; if Spring-owned, let the container close it |
| `Cluster` | Couchbase Java SDK | Client representing a cluster | If self-created, call `disconnect()` when no operations remain; if Spring-owned, do not close in services |
| `Bucket` | Couchbase Java SDK | Handle pointing to a bucket | Do not close individually as a standalone client |
| `Scope` | Couchbase Java SDK | Handle pointing to a scope | Follows the underlying client |
| `Collection` | Couchbase Java SDK | KV handle inside a collection | Follows the underlying client |
| `CouchbaseClientFactory` | Spring Data Couchbase | Supplies SDK objects to the Spring Data layer | Belongs to application context infrastructure; never destroy from requests |
| `CouchbaseTemplate` and repository proxies | Spring Data Couchbase | Mapping and document/query access | Shared beans; not independent owners of the SDK client |
| `ProductDocument`, `JsonObject`, `GetResult` | Entity or operation data | Per-request payloads and results | Not network resources needing `disconnect()` |

Depending on how beans are created, **Spring Boot** may manage the SDK environment and cluster, or the project may define them explicitly. Foundational rule:

> Whichever layer creates a resource is the **owning layer** and must ensure it closes when no users remain. An object receiving a resource via dependency injection must never assume ownership permission to destroy that resource.

## 3. Why Should SDK Clients Be Long-Lived?

The Couchbase Java SDK manages connections, topology, I/O, retries, and internal resources. Creating and closing a `Cluster` per HTTP request incurs unnecessary overhead and easily breaks concurrent operations still running.

**Anti-pattern:**

~~~java
// Example not recommended in HTTP controllers/services.
public String loadSku(String id) {
    Cluster temporary = Cluster.connect(
            connectionString, username, password
    );
    try {
        return temporary.bucket("inventory")
                .scope("catalog")
                .collection("products")
                .get(id)
                .contentAsObject()
                .getString("sku");
    } finally {
        temporary.disconnect();
    }
}
~~~

The snippet has a `finally` block yet **misuses lifecycle scope**: it repeatedly bootstraps and tears down the client. Instead, controllers/services should inject container-managed repositories, templates, or SDK handles.

**Appropriate pattern:**

~~~java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<ProductDocument> getById(String id) {
        return products.findById(id);
    }
}
~~~

`ProductRepository` is an interface extending `CouchbaseRepository<ProductDocument, String>`; the entity maps to bucket/scope/collection via configuration and mapping. The business layer never calls `Cluster.connect()` and never closes `Cluster` after `findById()`.

## 4. How Does Spring `ApplicationContext` Manage Bean Lifecycles?

`ApplicationContext` instantiates, wires, and manages beans. When a context closes normally, Spring triggers its shutdown sequence so beans can release resources.

Common extension points:

| Mechanism | Role | Use When |
| --- | --- | --- |
| `@Bean(destroyMethod = "...")` | Specifies the destroy method of a bean created by a factory method | SDK `disconnect()`, `shutdown()`, or custom cleanup APIs |
| `@Bean` destroy method inference | Spring can detect common close/shutdown method names per framework rules | When the object has a matching method; verify exact behavior |
| `@PreDestroy` | Callback before a bean is destroyed | Internal cleanup owned by that bean itself |
| `DisposableBean.destroy()` | Spring-specific callback on bean destruction | When implementing an explicit Spring contract |
| `SmartLifecycle` | Phased start/stop supporting coordinated shutdown | Workers, consumers, or long-lived tasks |
| `ContextClosedEvent` | Event emitted during context close | Coordinating stop logic; does not replace framework-managed cleanup |

**Important:** not every callback runs in every kind of failure. If the process receives `SIGKILL`, loses power, suffers a JVM crash, or the container is forcibly killed, the application **is not guaranteed** to run shutdown hooks/`@PreDestroy`. Therefore, write paths must still handle retries, idempotency, CAS, and transactions properly.

### 4.1. Who Actually Owns the Bean?

Situations to distinguish:

- **Beans created and managed by Spring:** the container knows dependency relationships and invokes destroy callbacks when the context stops.
- **Objects created with `new` inside business code:** Spring does not automatically know to close them unless you transfer ownership to a properly designed managed bean.
- **Clients shared from external libraries or another context:** must not be closed if consumers outside the current context still use them.

Never treat "being able to inject `Cluster`" as permission for that service to call `disconnect()`. Dependency injection grants **usage**, not **ownership**.

## 5. Preferred Approach: Letting Spring Boot Manage SDK and Spring Data

In a typical Spring Boot application, just include the starter and corresponding properties:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:inventory}"
~~~

Given the right classpath and auto-configuration conditions, Spring Boot configures the Couchbase SDK and Spring Data beans. Services use repositories/templates; bean lifecycle management takes care of cleaning up infrastructure when `ApplicationContext` closes.

**Do not add a `@PreDestroy` inside a service just to call `cluster.disconnect()`**. Doing so can close the client while repositories, event listeners, or other beans are still being processed by Spring.

Service example **to avoid**:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Service;

@Service
public class WrongCouchbaseCleanup {

    private final Cluster sharedCluster;

    public WrongCouchbaseCleanup(Cluster sharedCluster) {
        this.sharedCluster = sharedCluster;
    }

    @PreDestroy
    public void closeSharedCluster() {
        // WRONG: the service does not own the shared cluster bean.
        sharedCluster.disconnect();
    }
}
~~~

If Spring Boot already registered the bean with proper cleanup, this service callback is both redundant and liable to make shutdown order unpredictable.

### 5.1. Do Not Re-Register a Client Just for Direct SDK Access

If a service needs lower-level SDK JSON/KV operations than repositories offer, inject `CouchbaseClientFactory`:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;
import org.springframework.stereotype.Service;

@Service
public class RawProductReader {

    private final Collection products;

    public RawProductReader(CouchbaseClientFactory factory) {
        this.products = factory.getBucket()
                .scope("catalog")
                .collection("products");
    }

    public JsonObject getRaw(String id) {
        return products.get(id).contentAsObject();
    }
}
~~~

The application is **reusing the client used by Spring Data**. There is no need for another `Cluster.connect()` or to close the factory/cluster in `getRaw()`. Using the SDK directly here does not automatically apply Spring Data converters and entity `@Version`.

## 6. When Registering SDK Beans Yourself: Specify Destroy Methods Explicitly

Some standalone SDK setups integrate into Spring while **intentionally creating** the environment and cluster manually. In such cases, declare both beans so Spring owns both.

Example **illustrating a Spring-managed manual SDK configuration**:

~~~java
package com.example.inventory.config;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.env.ClusterEnvironment;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManagedSdkConfiguration {

    @Bean(destroyMethod = "shutdown")
    public ClusterEnvironment sdkEnvironment() {
        return ClusterEnvironment.builder().build();
    }

    @Bean(destroyMethod = "disconnect")
    public Cluster sdkCluster(
            ClusterEnvironment sdkEnvironment,
            @Value("${app.cb.endpoint}") String endpoint,
            @Value("${app.cb.username}") String username,
            @Value("${app.cb.password}") String password) {

        return Cluster.connect(
                endpoint,
                ClusterOptions.clusterOptions(username, password)
                        .environment(sdkEnvironment)
        );
    }
}
~~~

The `app.cb.*` properties in the example are **application-defined custom properties** that must be supplied from proper configs/secrets. They do not replace `spring.couchbase.*` if the application is using Boot auto-configuration.

Core points:

1. `sdkEnvironment` is created by Spring, so Spring calls `shutdown()` when destroying the bean.
2. `sdkCluster` depends on `sdkEnvironment` via the factory method parameter.
3. Spring knows the dependency relationship and can destroy the dependent bean before the resource-providing bean.
4. `destroyMethod` states intent explicitly without relying on default framework inference.
5. Never call `disconnect()` in services before context shutdown.

**Conflict warning:** in an application already using the Couchbase starter and auto-configuration, registering another `Cluster`/`ClusterEnvironment` can cause auto-configuration to back off or Spring Data infrastructure to use an unintended bean. Add the configuration above only when intentionally redesigning ownership/wiring; if you only need timeout/TLS changes, prefer supported Boot properties or customizers.

### 6.1. Declare Dependencies Explicitly, Never Assume Accidental Ordering

With `sdkCluster(ClusterEnvironment sdkEnvironment, ...)`, Spring knows the cluster depends on the environment. During normal context shutdown, the dependent bean is destroyed before the bean it uses.

Never rely on:

- Declaration order of two `@Bean` methods in a Java file.
- Alphabetical bean names.
- The order in which services receive `@PreDestroy` callbacks.
- Assumptions that request duration is "usually short".

If a dependency cannot be expressed via constructor or bean method parameters, model the dependency explicitly via supported Spring mechanisms. `@DependsOn` can express ordering where appropriate, though it does not replace constructor injection where applicable.

## 7. Which Resources Should `@PreDestroy` Be Used For?

`@PreDestroy` fits when a bean **truly owns** a resource not independently managed by Spring, such as a subscription/timer created by that bean itself.

Example of a background publisher/consumer managing its own Reactor subscription:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import reactor.core.Disposable;

@Component
public class InventorySyncWorker {

    private Disposable runningSubscription;

    public void register(Disposable subscription) {
        this.runningSubscription = subscription;
    }

    @PreDestroy
    public void stopOwnedSubscription() {
        Disposable subscription = runningSubscription;
        if (subscription != null && !subscription.isDisposed()) {
            subscription.dispose();
        }
    }
}
~~~

This illustrates **subscription ownership**, not a complete production worker implementation. If multiple threads register/stop subscriptions concurrently, proper synchronization is needed; production code should coordinate lifecycle cleanly instead of overwriting a `runningSubscription` field casually.

In this example, the worker stops the resource it owns yet **never calls `Cluster.disconnect()`**. Spring continues coordinating destruction of SDK beans according to dependency order.

**Distinguish carefully:**

- Subscription cancellation signals stopping consumption of results/work under Reactor semantics.
- Cancellation **does not guarantee** an already-sent Couchbase write will be rolled back or was not processed by the server.
- For long-running work, design quiesce/drain, timeouts, and business state rather than disposing and assuming completion.

## 8. `SmartLifecycle`: When Shutdown Requires Sequencing

Some applications run consumers, schedulers, queue workers, or data sync streams that outlive a single HTTP request. Those beans must **stop accepting new work** before the Couchbase client closes.

Spring provides `SmartLifecycle` so components can participate in phased start/stop lifecycles.

Minimal example:

~~~java
import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;
import java.util.concurrent.atomic.AtomicBoolean;

@Component
public class ImportConsumerLifecycle implements SmartLifecycle {

    private final AtomicBoolean running = new AtomicBoolean(false);

    @Override
    public void start() {
        running.set(true);
        // Start accepting work once dependencies are ready.
    }

    @Override
    public void stop() {
        running.set(false);
        // Stop taking new work and coordinate draining if needed.
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public int getPhase() {
        return 100;
    }
}
~~~

The bean above only illustrates **lifecycle hooks**, without implementing a message broker or draining logic. Real workloads may need `stop(Runnable callback)` to signal asynchronous completion per the `SmartLifecycle` contract.

### 8.1. Understand `phase` Before Picking Numbers

For `SmartLifecycle` beans:

- **Startup:** beans in lower phases generally start first.
- **Shutdown:** beans in higher phases generally stop first.

This is why a worker accepting new jobs can be stopped before the infrastructure components it depends on, provided all participating components implement lifecycle properly.

However, **`Cluster` and `ClusterEnvironment` are not automatically `SmartLifecycle` beans** merely because they are SDK objects. Do not assume `getPhase() = 100` directly controls when Spring invokes the cluster's `destroyMethod = "disconnect"`. Distinguish the lifecycle stop phase from singleton bean destruction that occurs afterward.

If you need to stop asynchronous producers/consumers and await in-flight jobs, use an explicit coordination/awaiting mechanism verified by tests.

## 9. Graceful Shutdown from HTTP Server to Couchbase

A sound rolling deployment restricts new requests and finishes in-flight requests before closing backend clients.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant H as HTTP Server
    participant S as Spring Service
    participant DB as Couchbase SDK
    O->>H: Request instance stop
    H->>H: Stop accepting new requests
    Note over H,S: Allow budget for in-flight requests
    S->>DB: Finish KV/SQL++ operations
    DB-->>S: Response or handled error
    S-->>H: Complete HTTP response
    H->>O: Server stopped accepting work
    Note over S,DB: Container begins destroying beans
    S->>DB: No new requests issued
    DB->>DB: disconnect / environment shutdown
~~~

In Spring Boot you can enable graceful shutdown and configure a time budget for lifecycle phases per your version:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

The `30s` threshold is illustrative; balance it against the orchestrator's termination deadline, request durations, transactions, and drain capacity. Your Spring Boot version and embedded HTTP server determine exact graceful-shutdown mechanics.

**Important limitation:** HTTP server graceful shutdown **does not automatically ensure** all schedulers, background tasks, `CompletableFuture` work, or reactive subscriptions stop and finish. Those components need their own lifecycle handling.

### 9.1. Shutdown Has a Deadline

You cannot wait indefinitely for a SQL++ query, durable mutation, or transaction. Budget for:

1. Stopping acceptance of new work.
2. Giving in-flight work time to finish.
3. Handling overdue work per business contract.
4. Closing SDK resources once no permitted work remains.

If the orchestrator forcibly terminates the process, remaining callbacks may not run. Therefore, critical workflows must support post-restart recovery rather than relying on `@PreDestroy` like a transaction commit.

## 10. Reactive Tasks and Subscriptions Outliving Requests

Reactive APIs still rely on `ClusterEnvironment` and `Cluster`. A `Mono`/`Flux` represents an operation pipeline, while the client remains a shared resource.

Example reactive service returning a pipeline:

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveProductService {

    private final ReactiveProductRepository repository;

    public ReactiveProductService(ReactiveProductRepository repository) {
        this.repository = repository;
    }

    public Mono<ProductDocument> get(String id) {
        return repository.findById(id);
    }
}
~~~

This service **does not subscribe itself** and does not close the cluster; the controller/subscriber manages stream consumption per application flow.

### 10.1. Distinguishing Request Pipelines from Background Streams

- **Request-scoped pipelines:** the framework and subscriber can stop consuming when an HTTP request cancels, yet a write already dispatched may still execute on the server.
- **Application-created background subscriptions:** the application owns those subscriptions and needs stop and progress-tracking mechanisms.
- **In-progress transactional/reactive work:** manage commit/rollback and deadlines per the transaction contract; never assume `dispose` rolls back all side effects.

Never call `block()` on WebFlux event-loop threads just to ensure "waiting completed" during shutdown. Use proper asynchronous coordination and explicit time budgets.

### 10.2. Retries Can Spawn New Work During Shutdown

A pipeline with `retryWhen` or an automatic retry scheduler risks issuing new requests right as the application is shutting down. Once shutdown begins, signal quiescence or pause accepting/scheduling new work.

For mutations, an `AmbiguousTimeoutException` or subscription cancellation **does not prove** the document was not written. Operations such as incrementing stock, creating orders, and debiting balances require idempotency keys, CAS, `@Version`, or business reconciliation; never blindly retry merely because the client did not receive a response before shutdown.

## 11. Managing the SDK Outside Spring: Ownership Must Still Be Clear

A console program or pure Couchbase Java SDK service may not need an `ApplicationContext`. When creating resources manually:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.env.ClusterEnvironment;

ClusterEnvironment environment = ClusterEnvironment.builder().build();
Cluster cluster = null;

try {
    cluster = Cluster.connect(
            connectionString,
            ClusterOptions.clusterOptions(username, password)
                    .environment(environment)
    );

    // KV/Query operations within this program's scope.
} finally {
    try {
        if (cluster != null) {
            cluster.disconnect();
        }
    } finally {
        environment.shutdown();
    }
}
~~~

**Close the cluster first, then shut down the environment**, because the cluster uses the environment. The nested `finally` pattern ensures the environment shuts down even if disconnecting throws an exception. This is a standalone SDK example; if the client is managed by the Spring container, do not copy this teardown block into each service.

### 11.1. An Environment Shared by Multiple Clusters

In a system with multiple clusters sharing one environment, never shut down the environment when **one** cluster stops while another cluster remains active. The shared owner must coordinate order:

~~~text
ClusterEnvironment (shared)
├── Cluster A
└── Cluster B

When shutting down everything:
1. Stop producers/consumers of A and B.
2. Disconnect Cluster A and Cluster B.
3. Shut down environment last.
~~~

This differs from a default `CouchbaseClientFactory` serving one bucket. Multiple buckets in the same cluster do not require creating multiple `ClusterEnvironment` instances.

## 12. Multiple ApplicationContexts or Contexts Sharing a Client

In large applications, there may be parent/child application contexts, test contexts, or modules/plugins using external resources alongside the same SDK client.

Clarify ownership:

| Scenario | Ownership Issue | How to Handle |
| --- | --- | --- |
| Single Boot `ApplicationContext` | Container owns the beans it creates | Rely on auto-configuration/destroy methods |
| Child context injects parent context bean | Bean belongs to parent context | Do not close the client from the child context |
| Two contexts create two separate clusters | Each context owns its own client | Each context closes the beans it created |
| Two contexts share one externally created client | One resource with multiple consumers | Only the independent owner closes it; establish a clear lifecycle contract |
| Test context cached across multiple tests | Resource lives with the cached context | Never close a shared client inside a test method |

Avoid treating `@DirtiesContext` as a harmless "repository reset"; it can tear down the entire context, taking down SDK clients and dependent tasks. If tests need data-state isolation, use dedicated keyspaces/test data instead of shutting down contexts unnecessarily.

### 12.1. Do Not Let the Container Close a Client It Does Not Own

If a bean method only **returns an existing `Cluster`** owned by an external system, decide explicitly whether Spring should invoke destroy on it. You may want to prevent Spring from inferring `close()/shutdown` if ownership resides elsewhere. This design requires proper destroy settings and clear documentation; avoid registering an externally owned object as a fully owned bean when you lack authority to tear it down.

Conversely, if Spring creates the `Cluster` itself via a bean factory method, ensure a clear cleanup mechanism is configured. Avoid ambiguity based on where the bean originates.

## 13. Timeouts and Retries When a Process Is About to Stop

During shutdown, pending Couchbase requests can end in timeouts. Distinguish carefully:

- **Connect timeout:** SDK could not establish cluster communication within the deadline.
- **KV timeout:** operation by document ID did not finish in time.
- **Query timeout:** SQL++ query did not finish within budget.
- **Shutdown deadline:** time allowed by the application/orchestrator for draining.
- **Transaction deadline:** operation/commit limit specific to the transaction mechanism.

If SDK timeouts exceed the pod's termination grace period, many operations may fail to finish before the JVM is forcibly killed.

Hypothetical budget example:

~~~text
Pod termination grace:       45 seconds
├── Stop accepting new work:  5 seconds
├── Drain in-flight work:    30 seconds
└── SDK cleanup + buffer:    10 seconds
~~~

This is only a timing layout example, not a Spring Boot or Kubernetes default. Measure real behavior, understand termination signal rules, and configure deadlines accordingly.

**Never retry infinitely once shutdown begins.** A background loop continuously retrying prevents the application from reaching quiescence while SDK resources are about to close. Stop scheduling/retrying new attempts and decide explicitly where unfinished work state should be persisted.

## 14. Verifying Destroy Order with a Test Requiring No Real Couchbase

To verify lifecycle reasoning, you can write a small Spring test using dummy beans instead of the SDK. This test **opens no network connections**, only confirming that the dependent bean is destroyed before the bean it uses.

~~~java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class SpringDestroyOrderTest {

    static final List<String> EVENTS = new ArrayList<>();

    static class EnvironmentResource {
        void shutdown() {
            EVENTS.add("environment");
        }
    }

    static class ClusterResource {
        void disconnect() {
            EVENTS.add("cluster");
        }
    }

    @Configuration(proxyBeanMethods = false)
    static class Config {

        @Bean(destroyMethod = "shutdown")
        EnvironmentResource env() {
            return new EnvironmentResource();
        }

        @Bean(destroyMethod = "disconnect")
        ClusterResource cluster(EnvironmentResource env) {
            return new ClusterResource();
        }
    }

    @Test
    void dependentResourceClosesFirst() {
        EVENTS.clear();

        try (var context = new AnnotationConfigApplicationContext(Config.class)) {
            assertThat(context.containsBean("cluster")).isTrue();
        }

        assertThat(EVENTS).containsExactly("cluster", "environment");
    }
}
~~~

**The test's purpose** is to verify the dependency `ClusterResource → EnvironmentResource` and how Spring invokes destroy methods. In real projects, avoid static mutable state in parallel or large test suites; here it serves only as a minimal log to observe ordering.

This test **does not guarantee** the real Couchbase SDK closes cleanly on every version. For production configurations, add integration tests starting and closing `ApplicationContext`, inspect resource cleanup logs, and use a dedicated test environment when verifying network/cluster behavior.

## 15. Inspecting Spring Boot Applications via Runtime Metrics and Logs

During deployment, beyond checking that the app returns responses, observe:

1. After receiving a shutdown signal, does the HTTP server stop accepting new work?
2. Do `@Scheduled` tasks, queue consumers, and background subscriptions stop issuing requests?
3. Do in-flight KV/SQL++ operations have an opportunity to finish within the deadline?
4. Do any `cluster disconnected` or `environment shutdown` errors occur **before** in-flight work completes?
5. After the context closes, do any non-daemon threads or SDK resources keep the process alive?
6. During rolling deployments, do new instances pass readiness before old instances stop serving?
7. Are mutations timing out around shutdown handled via idempotency/reconciliation rather than assumed definitely failed?

### 15.1. Reading Errors at the Right Layer

| Symptom | Cause to Check | Suggested Fix |
| --- | --- | --- |
| Repositories suddenly report SDK disconnected | A service/controller closed the shared cluster | Move cleanup back to the `ApplicationContext` owner |
| JVM does not exit even after HTTP server stops | Self-created workers or unmanaged resources | Check subscriptions, executors, custom SDK environments |
| Errors appear while pod is terminating | In-flight jobs still use the SDK during destroy phase | Stop/await jobs before closing clients |
| Subsequent tests fail due to closed client | Earlier test called `disconnect()` on cached bean | Never close shared resources inside test methods |
| Two SDK beans exist and only one is cleaned up | Client created outside context or duplicate custom config | Audit ownership and dependency injection |
| KV works, SQL++ times out before shutdown | Slow query/index or mismatched deadline | Distinguish Query timeout from lifecycle issues |
| Mutation persisted despite client timeout | Ambiguous write outcome | Reconcile state, CAS/idempotency |
| Rolling restart drops background work | Worker does not drain or persist checkpoints | Design task lifecycle and recovery |

### 15.2. Observe Without Exposing Secrets

Logs can record component names, shutdown status, in-flight request counts, error types, drain duration, and client readiness. Never log passwords, private keys, tokens, or sensitive document contents. Also avoid calling `System.exit()` arbitrarily in business code to force exit; doing so undermines lifecycle control and can cut shutdown short.

## 16. Typical Scenario: An Order Processing System

An `order-service` application uses bucket `commerce`, scope `sales`, and collection `orders`. It provides three capabilities:

- A synchronous API reading orders by ID via a repository.
- A reactive API updating order status.
- A background worker syncing orders to another system.

An unsafe proposal puts `@PreDestroy` inside the repository service to call `cluster.disconnect()` as soon as a stop event arrives. However, the worker may still be processing a batch and a transaction may be committing.

Improved design:

~~~mermaid
flowchart TD
    A["Receive shutdown signal"] --> B["Stop accepting new HTTP/queue jobs"]
    B --> C["Drain in-flight API + background work"]
    C --> D{"Work completed within deadline?"}
    D -- "Yes" --> E["Finish business handlers"]
    D -- "No" --> F["Checkpoint / recovery state<br/>per business design"]
    E --> G["Spring destroys repository/template dependencies"]
    F --> G
    G --> H["SDK Cluster disconnect"]
    H --> I["ClusterEnvironment shutdown"]
~~~

The diagram depicts the **desired sequence**, not a claim that Spring supplies every drain/checkpoint step automatically. The development team must integrate lifecycles for queue consumers and background jobs.

### 16.1. Roles of TTL, CAS, Transactions, and SQL++ at Shutdown Time

- **TTL:** documents can still expire per policy while the application stops; shutdown does not "freeze" TTL.
- **CAS/`@Version`:** handles write conflicts between old/new instances during rolling deployments, separate from closing sockets.
- **Transactions:** must respect commit/rollback contracts and deadlines; never treat `@PreDestroy` as a place to blindly commit every transaction.
- **SQL++:** running queries may time out if drain time is short; indexes/Query service remain query concerns rather than destroy-order concerns.
- **Reactive:** cancellation is not proof a mutation was rolled back.

By distinguishing these layers properly, your shutdown strategy aligns with order-processing and retry policies rather than merely invoking a `disconnect()` method.

## 17. Practice Exercise: Detecting Wrong Ownership

**Scenario:** a Spring Boot application declares the Couchbase starter and connection properties. A developer adds the following snippet to `ProductService`:

~~~java
@PreDestroy
void cleanup() {
    cluster.disconnect();
    environment.shutdown();
}
~~~

This service only receives `Cluster` and `ClusterEnvironment` via Spring constructor injection and does not create them itself. The application also runs a periodic `InventoryJob`, `ReactiveOrderRepository`, and active HTTP requests.

**Tasks:**

1. Analyze the two ownership errors in the callback above.
2. Explain why calling `disconnect()` from the service can break other beans.
3. Identify who should close the beans if Boot created them.
4. Propose how to stop `InventoryJob` before SDK resources are destroyed.
5. If not using Boot and custom SDK beans are needed, write `@Bean(destroyMethod = "shutdown")` for the environment and `@Bean(destroyMethod = "disconnect")` for the cluster with dependency expressed via factory method parameters.
6. Distinguish the pod grace period from KV/SQL++ timeouts and business deadlines.
7. Design a test without connecting to real Couchbase to verify destroy order.
8. Explain how to handle mutations with ambiguous outcomes if a pod is terminated mid-write.

**Guided answers:**

- The service is merely a **consumer** of cluster/environment and must not destroy those two objects itself.
- If Boot manages the beans, the container handles destruction per lifecycle.
- Background jobs must stop generating new work, then drain within a bounded window.
- With manual SDK configuration, express ownership and dependencies clearly in `@Bean` methods.
- For mutations, never conclude "not written" solely from a timeout/request cancellation; use idempotency, CAS/reconciliation, or an appropriate transaction strategy.

**Completion criteria:** identify the owner of each resource, describe the right shutdown order, avoid closing clients from services, and propose appropriate verification before rolling deployment.

## 18. Pre-Production Checklist

- [ ] One clear Couchbase configuration strategy exists: Boot auto-configuration **or** manual configuration with transparent ownership.
- [ ] No `Cluster.connect()` or `ClusterEnvironment.builder().build()` runs inside individual requests.
- [ ] Services/repositories/templates never call `disconnect()` or `shutdown()` on shared beans.
- [ ] Self-created SDK beans declare `destroyMethod` or an appropriate cleanup mechanism.
- [ ] Bean dependency wiring ensures the cluster closes before the environment when both share the same owner.
- [ ] Producers, schedulers, and consumers stop generating new work before SDK resources are destroyed.
- [ ] Background reactive subscriptions have proper dispose/drain and recovery mechanisms.
- [ ] Graceful HTTP shutdown and termination grace periods align sensibly with business deadlines.
- [ ] Policies exist for ambiguous mutation timeouts, CAS, and transactions during instance replacement.
- [ ] Tests verify destroy order, and rolling restarts are observed in practice.
- [ ] `@PreDestroy` is never assumed to execute during hard kills/crashes.
- [ ] Secrets are never logged when diagnosing shutdown issues.

## 19. Summary

In Spring Data Couchbase, `ClusterEnvironment` and `Cluster` are SDK resources with significant cost and long lifecycles; `Bucket`, `Scope`, `Collection` handles and `CouchbaseClientFactory`, `CouchbaseTemplate`, and repository infrastructure serve many operations within the same `ApplicationContext`. Objects injected for use **do not automatically carry permission to close them**.

With Spring Boot, prefer letting the container manage connections and destroy callbacks. When registering SDK beans manually, declare destroy methods explicitly, express dependencies, and ensure **the cluster stops before the environment**. For servers, schedulers, and reactive pipelines, stop accepting new work and finish in-flight work within deadlines before destroying clients.

Proper shutdown not only releases resources cleanly; it also safeguards data consistency during rolling deployments and establishes a reliable operational foundation for repositories, `CouchbaseTemplate`, SQL++, TTL, CAS, transactions, and reactive API choices.
