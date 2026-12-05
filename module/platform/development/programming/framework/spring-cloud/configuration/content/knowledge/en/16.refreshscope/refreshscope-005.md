# Closing Old Resources When a Bean Is Recreated

A bean in **@RefreshScope** can be recreated after configuration changes. If the bean owns a connection pool, HTTP client, file handle, scheduler, or any resource with its own lifecycle, creating a new target must be accompanied by releasing the old target. Without closing resources, the application can accumulate connections, threads, sockets, or file handles across multiple refreshes.

Spring Cloud RefreshScope manages the target cache and invokes registered destruction callbacks when a target is evicted from the scope. Therefore, the bean must explicitly declare how to close the resources it owns—such as **@PreDestroy**, **DisposableBean.destroy()**, or a bean destroy method. RefreshScope cannot guess how to close every resource created inside an object.

This lesson explains the target lifecycle in RefreshScope, how to declare resource-closing callbacks, how to avoid accidental or double closing, and the limitations to account for when refreshing while the application is handling requests.

After this lesson, you will be able to:

- Describe what happens to the old target when RefreshScope is refreshed.
- Declare resource-release callbacks using **@PreDestroy**, **DisposableBean**, or **@Bean(destroyMethod=...)**.
- Design refresh-scoped beans that own connection pools or HTTP clients capable of closing properly.
- Distinguish the persistent proxy from the destroyed old target and the newly created target.
- Safely handle requests currently using resources during a refresh.
- Test creation, closing, and recreation counts to detect leaks.

## 1. Target Lifecycle in RefreshScope

A bean with **@RefreshScope** is accessed through a scoped proxy. The proxy is the object injected by other components; the actual target is created and stored in the scope's cache when needed.

When Config Client receives a refresh event, RefreshScope evicts the cached target from the scope. During eviction, the scope invokes the destruction callback registered for the target. The next call through the proxy creates a new target and stores it in the cache.

~~~mermaid
sequenceDiagram
    participant Caller as Consuming bean
    participant Proxy as Refresh-scope proxy
    participant Scope as RefreshScope
    participant Old as Old target
    participant New as New target

    Caller->>Proxy: Invoke method
    Proxy->>Scope: Get current target
    Scope-->>Proxy: Old target
    Proxy->>Old: Execute
    Note over Scope,Old: Old target is in cache

    Note over Scope,Old: RefreshScope is refreshed
    Scope->>Scope: Evict old target wrapper from cache
    Scope->>Old: Invoke destruction callback
    Old->>Old: Close owned resources

    Caller->>Proxy: Invoke method next time
    Proxy->>Scope: Get current target
    Scope->>New: Create new target
    New->>New: Initialize new resources
    Scope-->>Proxy: New target
    Proxy->>New: Execute
~~~

There are three objects to distinguish:

- **Scoped proxy:** typically remains the same object held by other beans via dependency injection.
- **Old target:** the object created before refresh; when evicted from cache, its destruction callback is invoked.
- **New target:** created on the next call through the proxy; the constructor and configuration injection run again.

RefreshScope does not necessarily create the new target immediately upon receiving a refresh event. Recreation typically occurs lazily on the next access. Consequently, configuration errors or resource-opening failures may only appear when the application calls the bean after refresh.

## 2. How Does RefreshScope Invoke Destruction Callbacks?

Spring manages bean lifecycles through destruction callbacks. When a bean is created by Spring and the scope evicts that bean from cache, the registered callback is executed.

Common declaration mechanisms:

| Mechanism | Usage | When Appropriate |
|---|---|---|
| **@PreDestroy** | Annotate a resource-closing method on the bean | Bean needs to group multiple cleanup steps |
| **DisposableBean** | Implement the **destroy()** method | Bean needs to participate explicitly in Spring's lifecycle contract |
| **@Bean(destroyMethod="close")** | Specify the close method on the object produced by a factory method | Bean returns a resource with a close/shutdown method |
| **AutoCloseable / Closeable** | Used alongside a destroy callback or configured destroy method | Resource has a standard Java closing API |

Spring invokes the registered callback when the scope destroys the target. There is no need to manually call the close method from a controller or consuming bean.

### Using @PreDestroy

With Spring Boot 3 and Spring Framework 6, use **jakarta.annotation.PreDestroy**. Example of a bean owning a closeable HTTP client:

~~~java
import java.io.IOException;
import java.net.URI;

import jakarta.annotation.PreDestroy;

import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class PartnerApiClient {

    private final URI baseUri;
    private final CloseableHttpClient httpClient;

    public PartnerApiClient(
            @Value("\${partner.api.base-url}") URI baseUri) {
        this.baseUri = baseUri;
        this.httpClient = HttpClients.createDefault();
    }

    public URI baseUri() {
        return baseUri;
    }

    @PreDestroy
    public void closeResources() {
        try {
            httpClient.close();
        } catch (IOException ex) {
            throw new IllegalStateException("Cannot close partner HTTP client", ex);
        }
    }
}
~~~

When the old target is evicted from RefreshScope, Spring calls **closeResources()**. The method closes the HTTP client owned by the target. When the new target is created, the constructor opens a new HTTP client with the current configuration.

This simplified example illustrates ownership and lifecycle. In real applications, keep the HTTP client scoped inside the bean, expose only the required business methods, and avoid returning internal resources if callers could retain references across a refresh.

With Spring Boot 2.x, older projects may use **javax.annotation.PreDestroy** depending on dependency versions. Do not mix javax and jakarta namespaces in the same application; use the annotation matching your Spring Framework version.

### Implementing DisposableBean

You can declare the callback using Spring's interface:

~~~java
import org.springframework.beans.factory.DisposableBean;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class ManagedWorker implements DisposableBean {

    private final WorkerResources resources = WorkerResources.open();

    public void execute() {
        resources.execute();
    }

    @Override
    public void destroy() {
        resources.close();
    }
}
~~~

Spring calls **destroy()** when the target is destroyed. This approach is explicit, though it couples the class directly to the Spring API. If you want business classes to depend less on Spring, use **@PreDestroy** or declare a destroy method in bean configuration.

### Using @Bean(destroyMethod="close")

For resources created in a **@Bean** method, explicitly declare the destroy method:

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReportingDataSourceConfiguration {

    @Bean(destroyMethod = "close")
    @RefreshScope
    public HikariDataSource reportingDataSource(
            @Value("\${reporting.datasource.jdbc-url}") String jdbcUrl,
            @Value("\${reporting.datasource.username}") String username,
            @Value("\${reporting.datasource.password}") String password) {

        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(jdbcUrl);
        config.setUsername(username);
        config.setPassword(password);
        return new HikariDataSource(config);
    }
}
~~~

When the old DataSource target is destroyed, Spring invokes **close()** on HikariDataSource to shut down the pool. The new target is created on the next access and opens a new pool with the new configuration details.

Use only one appropriate destroy mechanism per resource. If you both close manually in **@PreDestroy** and configure a destroy method that performs the same action, ensure duplicate closes do not occur or design the close method to be idempotent.

## 3. A Bean Must Own the Resources It Closes

A critical principle is closing only the resources owned by the target. Do not close a resource merely because the bean holds a reference to it.

Examples:

- A bean that creates an HTTP client in its constructor is responsible for closing that client.
- A bean that receives a shared client from another singleton generally must not close the shared client itself.
- A bean that receives a pool managed by the container or another bean must clearly establish ownership before declaring a destroy callback.
- Resources created with **new** outside Spring and not registered with a lifecycle do not automatically receive RefreshScope callbacks.

If multiple beans share a resource, establish a single owner or a lifecycle-managed sharing mechanism. If every bean calls close on the same object, a single refresh can break a resource that other beans are still using.

One way to define ownership:

| Resource | Appropriate Owner | Action When Target Is Destroyed |
|---|---|---|
| HTTP client created inside target | That target | Close the client |
| Hikari connection pool created by target | That target | Close the pool |
| Executor service created by target | That target | Stop accepting new tasks and shut down per policy |
| File handle opened by target | That target | Flush required data then close file |
| Shared Redis connection managed by singleton | Singleton owning the connection | Consuming target does not close it |
| Client injected from another bean | Bean creating and managing the client | Release only if explicitly defined by the ownership contract |

Do not rely on garbage collection as a mechanism to release connections, sockets, files, or threads. Garbage collection does not replace resource-closing callbacks and its timing is not guaranteed.

## 4. Destroying the Old Target and Creating the New Target

For a refresh-scoped target, the typical sequence is:

1. Client receives a refresh event.
2. RefreshScope locates the cached target.
3. Scope evicts the old target's wrapper from cache.
4. Scope invokes the old target's destruction callback.
5. Old target releases its resources.
6. When the proxy is called next, the scope creates a new target.
7. Constructor and dependency injection of the new target run with the current Environment.
8. New target opens new resources and is stored in cache.

This means refresh is not an operation that mutates fields inside the old object. The old target is destroyed according to lifecycle; the next access through the proxy creates a new target. In a sequential flow, closing the old target happens while the scope destroys the target. Under concurrent requests, do not assume closing old resources and initializing new ones are completely separated in time; design and test drain/synchronization policies per resource type.

If the new target's constructor fails—such as invalid URL, bad credentials, or an unreachable pool—the error surfaces when the new target is requested. Do not assume that a successful refresh endpoint response means new resources opened successfully. Implement health checks or proactive post-refresh verification to confirm the new target works.

## 5. Handling Requests Currently Using the Old Target

RefreshScope manages evicting targets from cache and invoking destruction callbacks. It does not replace a general request-draining protocol for every resource type.

If a request is actively using an HTTP client, connection, or stream when the target is destroyed, closing the resource can cause that operation to fail. The impact depends on the resource, library, and how the application synchronizes usage.

For short operations, a brief disruption window may be acceptable if the system has safe retries. For long-running tasks, transactions, or streams, additional design is needed:

- Stop accepting new tasks before closing resources if business rules require it.
- Wait for running tasks to complete via draining or bounded time limits.
- Use shutdown timeouts to avoid hanging indefinitely.
- Ensure close can be called repeatedly without corrupting state.
- Distinguish refresh-induced errors from business errors and retry only safe operations.
- Test refresh concurrently with real requests, transactions, and high load.

Do not hold a global lock around every request just to avoid refresh. Choose synchronization appropriate for the resource and availability requirements. If a connection pool library already supports graceful shutdown or waiting for active connections, use that feature and check its timeouts.

## 6. Designing Safe Close Methods

A resource-closing method should have the following characteristics:

1. **Idempotent (safe to call repeatedly):** if the callback or shutdown runs multiple times, subsequent calls do not break the application.
2. **Time-bounded:** never let shutdown wait indefinitely when a resource stops responding.
3. **Close in dependency order:** close components using the resource first, then close the underlying resource.
4. **Preserve necessary errors:** log closing errors for operational investigation, without logging credentials or sensitive payloads.
5. **Do not create new resources:** destruction callbacks only clean up old resources; they do not reinitialize targets.
6. **Do not close unowned resources:** avoid closing shared dependencies managed by another bean.

Example with a bean managing multiple resources:

~~~java
import jakarta.annotation.PreDestroy;

import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class ReportEngine {

    private final ReportExecutor executor;
    private final ReportFileStore fileStore;

    public ReportEngine() {
        this.fileStore = ReportFileStore.open();
        this.executor = ReportExecutor.create(fileStore);
    }

    public void generate() {
        executor.generate();
    }

    // This getter is solely for the unsafe resource access example below.
    public ReportFileStore fileStore() {
        return fileStore;
    }

    @PreDestroy
    public void close() {
        try {
            executor.shutdownAndAwait();
        } finally {
            fileStore.close();
        }
    }
}
~~~

This example assumes **ReportExecutor** uses **ReportFileStore**, so the executor is stopped first and then the file store is closed. In production code, handle exceptions per step so an error in the first step does not prevent cleaning up subsequent steps. If the executor might not stop within the time limit, establish an appropriate timeout and error-reporting policy.

## 7. Avoid Holding Old Resources Outside the Proxy

A singleton bean can inject a scoped proxy and call it whenever a resource is needed. However, if it extracts an internal resource from the target and saves it into a field, that reference can point to a closed resource after a refresh.

The unsafe example below intentionally exposes an internal resource to show how callers can retain a closed reference. Do not design such a getter in production APIs:

~~~java
@Component
public class ReportService {

    private final ReportFileStore fileStore;

    public ReportService(ReportEngine engine) {
        this.fileStore = engine.fileStore();
    }

    public void generate() {
        fileStore.writeReport();
    }
}
~~~

If **ReportEngine** is refresh-scoped and **fileStore** is a resource created by the target, **ReportService** directly captured the old target's resource. When the scope destroys the target, the file store is closed while ReportService still holds the old reference.

A better design is keeping the proxy and invoking business methods through the proxy:

~~~java
@Component
public class ReportService {

    private final ReportEngine engine;

    public ReportService(ReportEngine engine) {
        this.engine = engine;
    }

    public void generate() {
        engine.generate();
    }
}
~~~

This way, each call goes through the proxy to reach the current target. Do not expose internal resources unless callers need ownership or permission to close them.

## 8. Refresh via Actuator and Spring Cloud Bus

When **POST /actuator/refresh** is called on a Config Client, the client reloads configuration and refreshes RefreshScope beans. Destruction callbacks for each evicted target are invoked on that instance.

With multiple instances, Spring Cloud Bus can distribute refresh events to clients. Each instance receiving the event refreshes its local scope and closes old targets it manages. Because events may reach instances at different times, resource closing also occurs in a distributed manner, not as a cluster-wide atomic operation.

Recommended operational sequence:

1. Confirm Config Server serves the new configuration revision.
2. Send the refresh event to the client or via Bus.
3. Monitor each instance receiving the event and completing close callbacks.
4. Send a probe request to force creation of the new target if needed.
5. Confirm the new target opens resources successfully and health checks pass.
6. Monitor connection counts, threads, file handles, and request errors after refresh.

Refresh and bus-refresh endpoints should be selectively exposed, authenticated, and authorized. Never open management endpoints publicly.

## 9. Testing Resource Closing and Recreation

Do not check only configuration values after refresh. You must prove the old resource was closed and the new resource was created.

You can use a fake resource in unit or integration tests to count opens and closes:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class TrackedResource implements AutoCloseable {

    private final AtomicInteger closeCount;
    private final AtomicBoolean closed = new AtomicBoolean();

    public TrackedResource(AtomicInteger closeCount) {
        this.closeCount = closeCount;
    }

    public boolean isOpen() {
        return !closed.get();
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            closeCount.incrementAndGet();
        }
    }
}
~~~

In tests, create a refresh-scoped bean owning **TrackedResource** and register a close callback. Test scenario:

| Step | What to Verify |
|---|---|
| First call through proxy | First target is created, first resource opens |
| Trigger refresh scope | First target's callback runs, first resource closes exactly once |
| Next call to proxy | Second target is created, second resource opens |
| Refresh again | Second resource closes exactly once |
| Close ApplicationContext | Active target is cleaned up on context shutdown |

Ensure tests distinguish how many times targets are created from how many times resources are closed. If a test only checks that the constructor re-runs without checking close, it will miss resource leaks.

For real connection pools or HTTP clients, write integration tests verifying connection metrics, threads, and that requests continue working after refresh. Also test cases where the new target fails to initialize and where refresh occurs during active requests.

## 10. Common Pitfalls

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| Connections or threads grow across refreshes | Old target lacks a destruction callback to close resources | Add **@PreDestroy**, **destroy()**, or a destroy method |
| Callback is not invoked | Resource is not in a Spring-managed bean or target was not created in scope | Check bean definition and resource creation |
| Resource is closed twice | Multiple callbacks call close on the same resource | Pick one destroy mechanism or make close idempotent |
| In-flight requests fail immediately on refresh | Old target is closed while requests are still using the resource | Design drain, timeouts, and safe retries |
| New target is created, but requests fail | Constructor or resource opening failed | Check new configuration, credentials, endpoint, and health |
| Singleton still uses old resource | Caller held the resource directly instead of calling via scoped proxy | Keep the proxy and do not copy internal resources outward |
| Closing shared resource breaks another bean | Ownership is unclear | Only the owner closes the resource; align on a lifecycle contract |
| Refresh endpoint succeeds, yet new resource is not open | Target is lazily created on next access | Perform a smoke test through the proxy after refresh |

## 11. Checklist Before Using RefreshScope in Production

- Identify which resources are owned by the target and which are shared.
- Every resource created by the target has a clear closing path.
- Close callbacks are invoked when the target is evicted from RefreshScope.
- Close methods are idempotent and have appropriate timeouts.
- Do not allow other beans to hold direct references to old target resources.
- Have a policy for requests, transactions, or streams active during refresh.
- Verify the new target is created and opens resources successfully after refresh.
- Monitor connections, threads, sockets, and file handles across multiple refreshes.
- Test rollback when new configuration prevents the new target from initializing.
- Secure the refresh endpoint and Bus refresh.

## 12. Self-Check

1. When RefreshScope evicts a target from cache, what happens to that target's destruction callback?
2. How does **@PreDestroy** differ from **DisposableBean.destroy()** and **@Bean(destroyMethod="close")**?
3. Why doesn't RefreshScope automatically know how to close every connection, socket, or executor created inside a bean?
4. Why should a consuming bean hold the scoped proxy instead of directly holding the target's internal resource?
5. What can happen if a refresh closes a connection pool while a request is actively using a connection?
6. Why should close be idempotent and bounded by a timeout?
7. How can tests prove each old resource was closed exactly once?
8. Why does a refresh event via Bus not make cluster-wide resource closing atomic?

Create a **@RefreshScope** bean owning a resource with a close method. Track resource creation and closing counts. Start the client, invoke the bean to create a target, then refresh configuration and call the proxy again. Verify the old target's callback ran before the new target's resource was used. Repeat multiple times and monitor open resource counts. Finally, simulate a long-running request during refresh to test the application's drain or retry policy.

## References

- [Spring Cloud Commons — Refresh Scope and Refreshing the Configuration](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Framework — Bean Lifecycle and Destruction Callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Framework — Using @Bean and Destroy Methods](https://docs.spring.io/spring-framework/reference/core/beans/java/bean-annotation.html)
