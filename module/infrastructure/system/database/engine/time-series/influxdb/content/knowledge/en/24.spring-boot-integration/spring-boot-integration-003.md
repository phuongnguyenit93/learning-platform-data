# Managing Client Lifecycle with Beans and Resource Cleanup

> **Chapter:** Spring Boot Integration  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Creating, sharing, and closing InfluxDB Java clients according to the Spring ApplicationContext lifecycle. This lesson focuses on singleton beans, dependency injection, destruction callbacks, handling asynchronous writers, query streams, and resource cleanup differences across InfluxDB 1.x, 2.x, and 3.x Java clients.

## 1. Why Must a Client Have a Single Lifecycle Owner?

A Spring Boot application often has multiple services writing or querying metrics concurrently. If every service creates a client in its constructor or every request creates a new client, the application will spawn numerous HTTP/gRPC connection pools, background threads, and buffers. When a request finishes, the client might not be closed; when the application stops, data remaining in buffers might not be flushed completely.

An InfluxDB client is a lifecycle-managed resource. Depending on the version, it can own:

- An HTTP client, connection pool, and interceptors.
- Background threads for batched writes and retries.
- Buffers holding points awaiting transmission.
- A gRPC/Arrow Flight client for InfluxDB 3 queries.
- UDP sockets and batch threads in older Java clients.
- Active query streams reading results from the server.

The Spring IoC container is well suited to manage this resource: create the client once, inject it into services that need it, and invoke the destruction callback when the ApplicationContext closes.

The goal is a clear ownership chain:

1. Configuration creates the client.
2. Spring retains the client as a singleton bean.
3. Services receive the client via constructor injection.
4. Services use the client without closing the shared client themselves.
5. When the application stops, producers stop sending data.
6. Asynchronous writers flush pending data.
7. The client and child resources are closed exactly once.

## 2. Bean Lifecycle Model in Spring

### 2.1. Singleton Is the Appropriate Scope for a Shared Client

A bean declared with `@Bean` defaults to singleton scope: one instance per Spring ApplicationContext. This is usually the right choice for an InfluxDB client because clients are designed to be reused across calls and shared across threads per each library's thread-safety contract.

~~~mermaid
flowchart TD
    A["SpringApplication starts"] --> B["Read connection configuration"]
    B --> C["Create InfluxDBClient bean"]
    C --> D["Inject into services"]
    D --> E["Services write / query"]
    E --> F["ApplicationContext closes"]
    F --> G["Stop producers and background tasks"]
    G --> H["Flush pending writers"]
    H --> I["Close client and transport"]
~~~

Do not create a client inside individual methods:

~~~java
// Anti-pattern: creating a client on every call
public void writeTemperature(Point point) {
    InfluxDBClient client = InfluxDBClientFactory.create(
        url, token.toCharArray(), org, bucket);

    client.getWriteApiBlocking().writePoint(point);
    client.close();
}
~~~

This approach repeatedly creates and closes transports, increasing initialization overhead and making retry/batch settings ineffective. Create the client in the configuration layer and inject it into services.

### 2.2. Spring Automatically Infers the close() Method

For beans created with Java configuration, Spring can automatically detect a public no-arg `close()` or `shutdown()` method and register a destruction callback. This applies to implementations of `AutoCloseable`/`Closeable`.

You can declare it explicitly to make the intent obvious to readers:

~~~java
@Bean(destroyMethod = "close")
public InfluxDBClient influxDBClient(InfluxProperties properties) {
    return InfluxDBClientFactory.create(
        properties.url(),
        properties.token().toCharArray(),
        properties.org(),
        properties.bucket()
    );
}
~~~

In this case, when the ApplicationContext closes, Spring invokes `close()` on the client bean. Declaring `destroyMethod = "close"` does not create a new client; it explicitly states the cleanup action when the bean is destroyed.

If you want to rely on default inference, you can write:

~~~java
@Bean
public InfluxDBClient influxDBClient(InfluxProperties properties) {
    return InfluxDBClientFactory.create(
        properties.url(),
        properties.token().toCharArray(),
        properties.org(),
        properties.bucket()
    );
}
~~~

Both approaches are valid when the bean returns a client with a public `close()` method.

### 2.3. @PreDestroy for Custom Cleanup Work

When work needs to run before the client closes, use `@PreDestroy` on a bean that owns that work:

~~~java
public final class InfluxShutdownHook {

    @PreDestroy
    public void beforeClose() {
        // Stop producers or flush data according to application policy.
    }
}
~~~

Spring recommends `@PreDestroy` or `destroyMethod` over forcing business classes to implement `DisposableBean`. This keeps code less coupled to Spring-specific lifecycle APIs.

Avoid configuring the same close operation in multiple places. For example, if `@Bean(destroyMethod = "close")` already closes the client, do not also call `client.close()` in `@PreDestroy` of individual services.

With Spring Boot 3 and Spring Framework 6+, import `jakarta.annotation.PreDestroy`. Legacy Spring Boot 2 projects may use `javax.annotation.PreDestroy` depending on JDK and dependencies.

### 2.4. Prototype Beans Do Not Get Full Destruction Management Like Singletons

Spring fully manages destruction callbacks for singleton beans. For prototype beans, the container creates and hands off the instance without tracking its full post-handover lifecycle; a prototype client may not be closed automatically.

Do not use `@Scope("prototype")` to create a new InfluxDB client per service or per request. If dynamic multiple clients are genuinely required, build a registry/factory with explicit ownership policies, size bounds, closing on eviction, and closing all clients on shutdown.

## 3. Keeping Connection Configuration Outside Source Code

Connection details should be bound from application configuration and deployment environment secrets. Never write real tokens into Java source, Git, or logs.

Example `application.yml`:

~~~yaml
influx:
  url: `ENV`{INFLUX_URL:http://localhost:8086}
  token: `ENV`{INFLUX_TOKEN}
  org: `ENV`{INFLUX_ORG}
  bucket: `ENV`{INFLUX_BUCKET}
~~~

Configuration record for Spring Boot 3:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "influx")
public record InfluxProperties(
    String url,
    String token,
    String org,
    String bucket
) {}
~~~

Registering properties:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {
    // Declare client beans here.
}
~~~

In production, `INFLUX_TOKEN` should be provided via a secret manager, Kubernetes Secret, or platform secret management mechanism. Avoid logging the entire `InfluxProperties` object because it contains the token.

## 4. InfluxDB 2.x: Creating the Client Bean and Using WriteApiBlocking

The 2.x Java client uses the artifact `com.influxdb:influxdb-client-java`; the examples below are based on API 8.0.0 (Java 17+). The primary client is `com.influxdb.client.InfluxDBClient`, created with `InfluxDBClientFactory`.

### 4.1. Declaring the Singleton Client

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxV2Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }
}
~~~

InfluxDB 2.x `InfluxDBClient` implements `AutoCloseable` and is designed to be thread-safe. A single client bean can be injected into multiple services.

### 4.2. Using the Synchronous Write API

`WriteApiBlocking` sends requests synchronously: the calling thread waits for the write operation to complete and receives an exception if the write fails. This API fits when the application wants to handle errors immediately on the calling thread and does not need a background batch writer.

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.write.Point;
import org.springframework.stereotype.Service;

@Service
public class TemperatureWriter {

    private final WriteApiBlocking writeApi;

    public TemperatureWriter(InfluxDBClient client) {
        this.writeApi = client.getWriteApiBlocking();
    }

    public void write(Point point) {
        writeApi.writePoint(point);
    }
}
~~~

`WriteApiBlocking` is not an asynchronous writer with background buffers/threads. The service does not need to close this API itself; the client bean owns the shared transport and Spring will call `InfluxDBClient.close()` when the context closes.

You can declare `WriteApiBlocking` as a separate bean if multiple services share it:

~~~java
@Bean
public WriteApiBlocking influxWriteApiBlocking(InfluxDBClient client) {
    return client.getWriteApiBlocking();
}
~~~

Do not attach a `close()` destruction callback to `WriteApiBlocking` if the API type in use has no close contract. Close the underlying resource at `InfluxDBClient`.

## 5. InfluxDB 2.x: Managing Asynchronous WriteApi

### 5.1. Why Must WriteApi Be a Singleton?

`WriteApi` is a non-blocking write API that uses background threads and buffers to batch points. The client documentation requires using it as a singleton and not creating an instance per write.

Creating a `WriteApi` per request spawns multiple writers/buffers/threads, losing batching benefits and increasing the risk of data remaining in buffers when the request ends.

Declaring the writer bean:

~~~java
@Bean(destroyMethod = "")
public WriteApi influxAsyncWriteApi(InfluxDBClient client) {
    return client.makeWriteApi();
}
~~~

In the current 2.x client, `makeWriteApi()` is the recommended API replacing the deprecated `getWriteApi()`. `WriteApi` implements `AutoCloseable`; `flush()` forces sending pending writes, while `close()` shuts down the asynchronous write threads.

### 5.2. Flushing Before the Client Closes

`WriteApi.close()` is described by the API documentation as closing batch write threads. The `flush()` method is separately described as sending all buffered writes. If the application needs to proactively push pending data before shutting down, invoke `flush()` in a destruction callback before the client closes.

Example flush coordinator bean:

~~~java
import com.influxdb.client.WriteApi;
import jakarta.annotation.PreDestroy;

public final class InfluxWriteFlushOnShutdown {

    private final WriteApi writeApi;

    public InfluxWriteFlushOnShutdown(WriteApi writeApi) {
        this.writeApi = writeApi;
    }

    @PreDestroy
    public void flushPendingWrites() {
        writeApi.flush();
    }
}
~~~

Registering the bean:

~~~java
@Bean
public InfluxWriteFlushOnShutdown influxWriteFlushOnShutdown(
        WriteApi influxAsyncWriteApi) {
    return new InfluxWriteFlushOnShutdown(influxAsyncWriteApi);
}
~~~

The dependency order matters:

1. `InfluxWriteFlushOnShutdown` depends on `WriteApi` because it receives the writer via constructor.
2. Spring destroys dependent beans before the beans they depend on.
3. The flush helper's `@PreDestroy` runs before `WriteApi` is closed.
4. The `WriteApi` bean does not close itself again via Spring because `destroyMethod = ""` is declared.
5. `InfluxDBClient` is the parent bean and is closed last.

The 2.x Java client manages child resources created by the client, and `client.close()` closes registered resources. Using `destroyMethod = ""` on the `WriteApi` bean in this example prevents Spring and the client from registering two close paths for the same writer. If using a custom client build that does not manage child writers, create a single owner bean responsible for flushing/closing the writer before closing the client.

### 5.3. Listening for Asynchronous Write Errors

Calling `writeApi.writePoint(point)` does not mean the server has confirmed the write. The writer may hold points in a buffer and send them in a later batch. If listeners are needed, use the factory method below instead of the `influxAsyncWriteApi` method in section 5.1; do not declare both methods with the same bean name in one ApplicationContext.

Registering listeners to receive write events:

~~~java
import com.influxdb.client.WriteApi;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import org.springframework.context.annotation.Bean;

@Bean(destroyMethod = "")
public WriteApi influxAsyncWriteApi(
        InfluxDBClient client,
        InfluxWriteEventLogger eventLogger) {

    WriteApi writeApi = client.makeWriteApi();

    writeApi.listenEvents(WriteErrorEvent.class, eventLogger::onWriteError);
    writeApi.listenEvents(
        WriteRetriableErrorEvent.class,
        eventLogger::onRetriableError
    );

    return writeApi;
}
~~~

Listeners should log measurement/batch metadata and error causes at appropriate log levels. Do not log tokens or payloads containing sensitive data. If the application needs business confirmation after server write success, observe `WriteSuccessEvent`, terminal errors, and output metrics rather than relying solely on the write method returning.

### 5.4. Flush Does Not Replace Retry/Error Handling

`flush()` pushes pending data out of the buffer, but it does not turn a rejected write into a successful one. If flush throws an error or listeners record a non-retriable failure, handle it according to application policy: alert, dead-letter, persist the batch for later processing, or terminate shutdown with a clear error status.

Do not silently swallow errors in `@PreDestroy`. If flush fails, log the cause and the batch count at risk while allowing the client to complete its lifecycle shutdown.

## 6. InfluxDB 3.x: Client Bean and Query Stream

The InfluxDB 3 Java client uses the artifact `com.influxdb:influxdb3-java`; the examples below are based on client 1.11.0 (Java 17+), package `com.influxdb.v3.client`. The current client is `com.influxdb.v3.client.InfluxDBClient`, which implements `AutoCloseable`.

### 6.1. Creating the Client Bean

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxV3Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDB3Client(Influx3Properties properties) {
        return InfluxDBClient.getInstance(
            properties.host(),
            properties.token().toCharArray(),
            properties.database()
        );
    }
}
~~~

The 3.x Java client uses `InfluxDBClient.getInstance(...)` to create the client. When Spring closes the context, the destruction callback invokes `close()` to release client/transport resources. Do not create a new Flight SQL client per query.

### 6.2. Closing the Query Result Stream After Use

Unlike simply injecting a singleton client, each query in the 3.x Java client can return a `Stream`. The API documentation requires closing the stream after processing finishes; use try-with-resources to guarantee closure even if processing code throws an exception.

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

@Repository
public class TemperatureRepository {

    private final InfluxDBClient client;

    public TemperatureRepository(InfluxDBClient client) {
        this.client = client;
    }

    public List<Map<String, Object>> latestReadings() {
        String sql = """
            SELECT time, device, temp_c
            FROM temperature
            ORDER BY time DESC
            LIMIT 100
            """;

        try (Stream<Map<String, Object>> rows = client.queryRows(sql)) {
            return rows.toList();
        }
    }
}
~~~

Do not return an open `Stream` from a repository/controller without an explicit closing contract in the caller. When the stream is materialized into a `List`, query resources are closed before the method returns.

If streaming large datasets is necessary, consume the entire stream within the try-with-resources scope instead of keeping the stream open across application layers.

### 6.3. Distinguishing Client Lifecycle and Query Stream Lifecycle

| Resource | Lifetime Scope | How to Close |
|---|---|---|
| InfluxDB 3 `InfluxDBClient` | Entire ApplicationContext | Spring `@Bean(destroyMethod = "close")` |
| `Stream<Object[]>` from `query()` | Single query | try-with-resources |
| `Stream<Map<String,Object>>` from `queryRows()` | Single query | try-with-resources |
| `Stream<PointValues>` from `queryPoints()` | Single query | try-with-resources |

Closing the client when the context stops is not a reason to skip closing streams after each query. Every stream must be released as soon as reading finishes.

## 7. InfluxDB 1.x: Legacy Java Client

The Java client `org.influxdb:influxdb-java` targets InfluxDB 1.x and compatible APIs. The legacy client also provides a `close()` method to shut down asynchronous batch write threads and UDP sockets. When batching is enabled, `flush()` can be called to send pending points before closing.

Example bean:

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxV1Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDB influxDB(InfluxV1Properties properties) {
        return InfluxDBFactory.connect(
            properties.url(),
            properties.username(),
            properties.password()
        );
    }
}
~~~

If the client is configured with batching, create a bean that depends on the client to flush before the client is destroyed:

~~~java
import jakarta.annotation.PreDestroy;
import org.influxdb.InfluxDB;

public final class InfluxV1FlushOnShutdown {

    private final InfluxDB influxDB;

    public InfluxV1FlushOnShutdown(InfluxDB influxDB) {
        this.influxDB = influxDB;
    }

    @PreDestroy
    public void flush() {
        influxDB.flush();
    }
}
~~~

Register the helper as a bean so Spring calls `@PreDestroy`; because the helper depends on `InfluxDB`, Spring runs flush before destroying the client:

~~~java
@Bean
public InfluxV1FlushOnShutdown influxV1FlushOnShutdown(InfluxDB influxDB) {
    return new InfluxV1FlushOnShutdown(influxDB);
}
~~~

The flush helper is only needed if batching is enabled and the application wants to proactively push pending points. With synchronous writes and batching disabled, do not add unnecessary speculative flush mechanisms.

Do not use the 1.x client for InfluxDB 3 merely because both bear the name `InfluxDB`. Choose artifacts, packages, and APIs matching the server generation.

## 8. Shutdown Order in Applications with Background Writers

Closing the client at the right time is still insufficient if producers continue sending points. During shutdown, stop data sources first, then flush writers, and only then close the client.

Consider an application with:

- A REST controller receiving telemetry.
- A `@Scheduled` job generating aggregates.
- A consumer reading messages from Kafka.
- An InfluxDB `WriteApi` writing in batches.

The shutdown sequence should be:

1. Stop accepting new work or put the web server into graceful shutdown.
2. Stop schedulers/consumers so no new producers run.
3. Wait for in-flight tasks to finish within a timeout.
4. Flush pending batches.
5. Close the writer and client.
6. Terminate the ApplicationContext.

If producers are managed with `SmartLifecycle`, phases can be used to stop producers before client destruction callbacks run. Spring invokes `stop()` by lifecycle phase before destroying singleton beans. For background tasks managing their own threads, provide explicit stop/join mechanisms; never let threads keep using a client after it has closed.

For Spring Boot running in containers, configure the application shutdown timeout and the platform's termination grace period long enough for producers to stop and writers to flush. If the process is forcibly killed before callbacks finish, there is no guarantee in-memory batches will be sent.

## 9. Multiple InfluxDB Clients in One ApplicationContext

An application may connect to multiple clusters, such as production telemetry and a test database. Each client must have a distinct bean name, and services must inject the intended bean using `@Qualifier`.

~~~java
@Bean(name = "productionInfluxClient", destroyMethod = "close")
InfluxDBClient productionInfluxClient(ProductionInfluxProperties p) {
    return InfluxDBClientFactory.create(
        p.url(), p.token().toCharArray(), p.org(), p.bucket());
}

@Bean(name = "stagingInfluxClient", destroyMethod = "close")
InfluxDBClient stagingInfluxClient(StagingInfluxProperties p) {
    return InfluxDBClientFactory.create(
        p.url(), p.token().toCharArray(), p.org(), p.bucket());
}
~~~

Service selecting the appropriate client:

~~~java
@Service
public class ProductionMetricsWriter {

    private final WriteApiBlocking writeApi;

    public ProductionMetricsWriter(
            @Qualifier("productionInfluxClient") InfluxDBClient client) {
        this.writeApi = client.getWriteApiBlocking();
    }
}
~~~

Do not use a shared static client across multiple contexts or multiple environments. Each bean belongs to one ApplicationContext and is closed according to its owning context's lifecycle.

If clusters/tenants change dynamically per request, do not create unbounded clients and store them in a `Map` without eviction. You need a bounded registry with synchronized access, an expiration policy, and explicit close calls upon client removal.

## 10. Common Lifecycle Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a client per request | Wastes connections/threads and risks resource leaks | Use a singleton bean |
| Service calls `client.close()` itself | Other services sharing the client fail | Only the owner bean/context closes the client |
| Wrapping an injected client in try-with-resources | Client closes after a single call | Only use try-with-resources on method-local resources |
| Creating multiple `WriteApi` instances | Extra threads/buffers, poor batching | One singleton writer per write configuration |
| Closing 2.x client with no flush plan | Final batch may not be sent per app requirements | Flush intentionally before shutdown |
| Calling `flush()` without closing writer/client | Threads or transports stay alive | Complete the full destruction lifecycle |
| Registering two destroy callbacks for the same writer | Duplicate close or out-of-order flush | Establish a single owner |
| Returning a v3 query Stream without closing | Holds Flight/Arrow resources longer than needed | try-with-resources and materialize results |
| Using prototype client | Spring does not fully manage destruction | Use singleton or a factory with explicit close |
| Stopping client before producers | Producers continue writing to a closed client | Stop producers first, flush later |
| Swallowing errors during shutdown | Unknown whether final batch was sent | Log flush errors and monitor outcomes |
| Closing client in `@PreDestroy` of every service | Multiple services close one resource | Let Spring manage the client bean |
| Using 2.x client for InfluxDB 3 | Wrong package/protocol/query API | Choose `influxdb3-java` for InfluxDB 3 |

## 11. Testing Lifecycle Behavior

### 11.1. Spring Boot Tests

In `@SpringBootTest`, Spring Test manages the ApplicationContext and may cache contexts across tests. Do not call `close()` on an autowired client just to clean up after one test; doing so can break other tests sharing the cached context.

~~~java
@SpringBootTest
class TemperatureWriterTest {

    @Autowired
    private TemperatureWriter writer;

    @Test
    void writesTemperature() {
        // Call service; do not close the singleton client here.
    }
}
~~~

When the context actually closes, Spring runs the client bean's destruction callback. If a test needs an isolated context closed immediately, manage a separate test context explicitly.

### 11.2. Testing Resource Ownership with ApplicationContext

You can create and close a context explicitly to verify destruction callbacks:

~~~java
try (AnnotationConfigApplicationContext context =
         new AnnotationConfigApplicationContext(InfluxTestConfiguration.class)) {

    TemperatureWriter writer = context.getBean(TemperatureWriter.class);
    writer.write(testPoint);
}
// ApplicationContext.close() runs destruction callbacks of singleton beans.
~~~

There is no need to test by directly invoking private close methods of InfluxDB implementations. Verify behavior through the `AutoCloseable` contract and Spring lifecycle callbacks.

### 11.3. Verifying Flush in Integration Tests

For asynchronous writers, verify that:

- Points are written before the context closes.
- The flush helper is invoked before the client closes.
- Write errors are recorded.
- After shutdown completes, an independent query observes the test data.
- No background producer attempts to use the closed client.

This is an integration check; unit tests mocking `WriteApi.flush()` can verify call order but do not prove the server stored the points.

## 12. Hands-On Exercise: Configuring the 2.x Client and Closing in Order

### 12.1. Scenario

A Spring Boot service writes temperature metrics to InfluxDB 2.x. Multiple controllers/services share the client. The application uses asynchronous `WriteApi` for batching and must send pending points before shutting down.

### 12.2. Creating the Client Bean

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxV2Configuration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties p) {
        return InfluxDBClientFactory.create(
            p.url(), p.token().toCharArray(), p.org(), p.bucket());
    }

    @Bean(destroyMethod = "")
    WriteApi influxWriteApi(InfluxDBClient client) {
        return client.makeWriteApi();
    }

    @Bean
    InfluxWriteFlushOnShutdown influxWriteFlushOnShutdown(
            WriteApi influxWriteApi) {
        return new InfluxWriteFlushOnShutdown(influxWriteApi);
    }
}
~~~

### 12.3. Writing Data via Service

~~~java
@Service
public class TemperatureService {

    private final WriteApi writeApi;

    public TemperatureService(WriteApi writeApi) {
        this.writeApi = writeApi;
    }

    public void record(String device, double temperature) {
        Point point = Point.measurement("temperature")
            .addTag("device", device)
            .addField("temp_c", temperature);

        writeApi.writePoint(point);
    }
}
~~~

The service does not create new clients, does not close the writer, and does not call flush after every point. Buffering/batching is managed by the singleton writer.

### 12.4. Closing the Application

When the ApplicationContext stops:

1. Producers stop accepting new work.
2. The `InfluxWriteFlushOnShutdown` bean executes `flush()`.
3. The `WriteApi` bean is handled under 2.x client ownership; destroy inference is disabled on the bean so close is not registered twice.
4. `InfluxDBClient.close()` closes registered child resources and transport.
5. The context completes shutdown.

After the test run, query the `temperature` measurement to verify the final batch appeared. If flush fails, inspect write event logs and shutdown logs rather than assuming data was sent.

## 13. Exercises and Solutions

### Exercise 1 — Should You Create a Client Inside a Service?

Every call to `TemperatureService.record()` creates a new `InfluxDBClient` and closes it immediately. What is the problem?

**Answer:** Repeatedly creating transports and resources increases overhead and prevents sharing the client across services. Create a singleton client bean and inject it via constructor.

### Exercise 2 — Who Closes an Injected Client?

Two services A and B inject the same client bean. Service A completes a request. Should A call `client.close()`?

**Answer:** No. The client belongs to the ApplicationContext; Spring closes it when the context stops. If A closes it directly, B and other services will end up using a closed client.

### Exercise 3 — Does Spring Automatically Call close?

A `@Bean` method returns an `AutoCloseable` implementation with a public `close()`. Do you always need to write `@PreDestroy` to close it?

**Answer:** No. Spring Java configuration can infer public no-arg `close()`/`shutdown()` as a destruction callback by default. You can declare `@Bean(destroyMethod = "close")` to express intent explicitly.

### Exercise 4 — Why Must WriteApi Be a Singleton?

An application calls `makeWriteApi()` for every HTTP request. What risks arise?

**Answer:** Each writer has its own thread and buffer; resources grow per request and data cannot be batched effectively. Create one singleton writer per client/write configuration.

### Exercise 5 — How Do Flush and Close Differ?

Before shutting down InfluxDB 2.x, why call `WriteApi.flush()`?

**Answer:** `flush()` forces buffered writes to be sent. `close()` shuts down batch write threads. The two methods serve distinct purposes; flushing explicitly before closing handles the final batch deliberately.

### Exercise 6 — Why Not Let Spring Close WriteApi Twice?

`WriteApi` is both a bean with a close destroy method and a child resource closed by the client. What issues can arise?

**Answer:** Two owners closing the same resource and hard-to-control flush/close ordering. Pick one owner. With the current 2.x client managing child resources, let the client close the writer and use a dependent bean only to flush beforehand.

### Exercise 7 — InfluxDB 3 Query Returning a Stream

A repository returns `client.queryRows(sql)` to a controller and the controller does not close the stream. Consequence?

**Answer:** The query stream may hold Flight/Arrow resources after reading logic finishes. Use try-with-resources at the consumption site or design an abstraction with explicit closure.

### Exercise 8 — Prototype Client

A client is declared `@Scope("prototype")`. Can you rely on Spring to automatically close every instance after a service uses it?

**Answer:** No. Prototype beans do not receive full container destruction management after handover. Use a singleton or a factory/registry with explicit close.

### Exercise 9 — Producer Still Running When Client Closes

A `@Scheduled` job keeps writing while the client has already been closed. How should the shutdown order be fixed?

**Answer:** Stop schedulers/consumers first, wait for running work to finish, flush the writer, and only then close the client. Lifecycle phases can coordinate this.

### Exercise 10 — Test Closing an Autowired Client

A test calls `client.close()` in `@AfterEach` while Spring Test caches the context. The next test fails when using the client. Why?

**Answer:** The client is a shared singleton in the cached context. The test closed the resource before the context was destroyed. Let Spring close the context/client or use a dedicated context for tests requiring an independent lifecycle.

### Self-Check Questions

1. **What is the default scope of `@Bean`?** Singleton within an ApplicationContext.
2. **Why is an InfluxDB client suitable as a singleton?** It can be shared across services and manages a shared set of transports/resources.
3. **Which destroy methods does Spring infer?** Public no-arg `close()` or `shutdown()` on eligible beans.
4. **What is `@PreDestroy` used for?** Running custom cleanup work before a bean is destroyed.
5. **Do prototype beans get full Spring destruction management?** No.
6. **Does InfluxDB 2 `InfluxDBClient` implement AutoCloseable?** Yes.
7. **Is 2.x `WriteApi` synchronous or asynchronous?** Asynchronous, with background threads and buffers.
8. **What does `WriteApi.flush()` do?** Forces buffered writes to be sent.
9. **What does `WriteApi.close()` do?** Shuts down asynchronous batch write threads.
10. **Why should WriteApi be a singleton?** Client documentation requires not creating a new instance per write.
11. **Does `WriteApiBlocking` have background batching like WriteApi?** No; it sends synchronously and blocks the calling thread.
12. **Is InfluxDB 3 `InfluxDBClient` AutoCloseable?** Yes.
13. **How must a Stream from a v3 query be closed?** Using try-with-resources.
14. **Should a service close an injected client?** No; the client belongs to the owner bean/ApplicationContext.
15. **Why must flush run before close?** To send buffered data before the writer/client stops.
16. **Should producers or the client be stopped first?** Stop producers first.
17. **Should an open v3 Stream be returned across multiple layers?** Only with an explicit close contract; normally consume and close inside the repository.
18. **Does the v1.x client have flush?** Yes; when batching is enabled, flush sends pending points.
19. **Why is Qualifier needed when there are multiple clients?** To inject the right cluster/connection and keep ownership clear.
20. **What does `@Bean(destroyMethod = "")` mean?** Disables destroy method inference for that bean; use only when another owner genuinely takes responsibility for closing the resource.

## 14. Official Reference Documentation

- [Spring Framework — Customizing the Nature of a Bean](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html).
- [Spring Framework — Using the @Bean Annotation](https://docs.spring.io/spring/reference/7.0/core/beans/java/bean-annotation.html).
- [Spring Framework — @Bean API and destroyMethod](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/annotation/Bean.html).
- [InfluxDB 2.x Java client — InfluxDBClient API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClient.html).
- [InfluxDB 2.x Java client — WriteApi API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html).
- [InfluxDB 2.x Java client — WriteApiBlocking API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html).
- [InfluxDB 2.x Java client — Changelog](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md).
- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
- [InfluxDB 3 Java client — InfluxDBClient API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html).
- [InfluxDB 1.x Java client — Repository and manual](https://github.com/influxdata/influxdb-java).
- [InfluxDB 1.x Java client — InfluxDB interface](https://github.com/influxdata/influxdb-java/blob/master/src/main/java/org/influxdb/InfluxDB.java).

**Remember:** Spring should own the InfluxDB client via a singleton bean. Services only use the injected client; the ApplicationContext is responsible for closing it. With InfluxDB 2.x, asynchronous writers must be used as singletons and flushed deliberately before shutdown; with InfluxDB 3.x, close each query Stream immediately after consumption; with the 1.x client, flush when batching is enabled and then close the client. Establish one owner per resource and stop producers before closing transports.
