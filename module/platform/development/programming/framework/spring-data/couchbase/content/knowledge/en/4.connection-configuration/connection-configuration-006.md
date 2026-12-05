# Lifecycle and Reusability of Connection Objects

## 1. Why Does Connection Lifecycle Affect the Entire Data Layer?

In **Spring Data Couchbase** (module **SPRING_DATA_COUCHBASE**), `save()`, `findById()`, and SQL++ queries via repositories or `CouchbaseTemplate` all rely on the underlying Couchbase infrastructure. If every HTTP request creates its own cluster connection and closes it right after querying, the system must repeatedly allocate network resources, authenticate, discover topology, and tear down. If one service mistakenly closes a shared connection, other services may start failing even though their code has not changed.

This lesson belongs to the **Connection Configuration** chapter and focuses on **who owns resources, which objects should be shared, how far sharing is safe, and when to close them**. The examples assume Spring Boot 3.x, compatible Spring Data Couchbase, and Couchbase Java SDK 3.x; advanced APIs and specific configuration must be verified against your project's version.

After this lesson, you can:

- Distinguish the lifecycles of `ClusterEnvironment`, `Cluster`, `Bucket`, `Scope`, `Collection`, and `CouchbaseClientFactory`.
- Decide whether to use one shared client for the application or multiple separate clusters/factories.
- Let Spring Boot manage initialization and resource shutdown at the right boundaries.
- Differentiate between **handle sharing thread safety** and **consistency when multiple requests modify the same document**.
- Design readiness checks, graceful shutdown, and operational error handling suitable for both synchronous and reactive APIs.

> **Core principle:** create long-lived connection objects at application scope, reuse them across many operations, and close them at the ownership boundary. Each operation only creates its own request data, results, and per-call context.

## 2. Ownership Tree and Scope of Each Object

The Couchbase Java SDK provides connection objects at multiple layers; Spring Data builds repositories/templates on top of them:

~~~mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["ClusterEnvironment<br/>Settings + SDK resources"]
    B --> C["Cluster<br/>Topology + cluster services"]
    C --> D["Bucket handle"]
    D --> E["Scope handle"]
    E --> F["Collection handle"]
    C --> G["CouchbaseClientFactory<br/>Spring Data"]
    D --> G
    G --> H["CouchbaseTemplate / Converter"]
    H --> I["CouchbaseRepository"]
    I --> J["Services and concurrent requests"]
~~~

The diagram depicts **usage relationships**, not that every handle directly owns or automatically closes the underlying object. In particular, calling `cluster.bucket("inventory")` or `bucket.scope("catalog")` primarily retrieves a handle; that action alone does not prove the server-side resource is ready for reads/writes.

| Object | Library Layer | Recommended Scope | When to Close? |
| --- | --- | --- | --- |
| `ClusterEnvironment` | Couchbase Java SDK | Shared across clusters with compatible SDK policies | After all clusters using it have stopped; shut down yourself if created manually |
| `Cluster` | Couchbase Java SDK | One long-lived client per target cluster, credentials, and config | When the owner stops using it; call `disconnect()` if created manually |
| `Bucket` | Couchbase Java SDK | Handle that can be retained and reused across operations in the bucket | Do not close individually as an independent connection |
| `Scope` | Couchbase Java SDK | Handle for a scope inside a bucket | Follows the underlying cluster/bucket lifecycle |
| `Collection` | Couchbase Java SDK | Handle for the set of documents to read/write | Follows the underlying client lifecycle |
| `CouchbaseClientFactory` | Spring Data Couchbase | Infrastructure shared by templates/repositories within a bucket context | Follows the Spring-managed context/bean lifecycle |
| `CouchbaseTemplate` / repository | Spring Data Couchbase | Shared beans, typically injected into services | Must never close the SDK client during request handling |
| `GetResult`, `JsonObject`, entity/DTO | Per-operation data | Local variables or per-request payloads | Reclaimed per operation lifecycle; never used as global connections |

**Shared** in the table means the handles and clients are suitable for many operations, including concurrent calls from multiple threads, per the SDK contract. That **does not guarantee** that associated mutable data objects or concurrent updates to the same document are automatically safe from business conflicts.

## 3. `ClusterEnvironment`: One Place to Manage SDK Resources

`com.couchbase.client.java.env.ClusterEnvironment` groups the Java SDK's policies and background resources, such as timeouts, TLS, I/O settings, and version-specific observability. Creating a new environment per query call forces the application to allocate extra resources that must be managed.

With the direct SDK, illustrative creation:

~~~java
import java.time.Duration;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.env.TimeoutConfig;

ClusterEnvironment environment = ClusterEnvironment.builder()
        .timeoutConfig(
                TimeoutConfig.kvTimeout(Duration.ofSeconds(3))
        )
        .build();
~~~

The environment is configured **before** being passed to the client that uses it. Avoid mutating a shared configuration while requests are running expecting every in-flight operation to adopt a new policy.

One environment can serve different clusters when SDK requirements are compatible, though not every system should force all clusters onto one environment. For example, two clusters with different trust policies or resource-isolation needs may require separate configurations. Decide based on real requirements and how the SDK manages resources, not on the number of collections.

### Who Is Responsible for Calling `shutdown()`?

- If **the application itself** creates `ClusterEnvironment` via a builder outside Spring, the application must shut it down after stopping all clusters using it.
- If **Spring Boot or Spring configuration** creates and owns the environment bean, let the container run bean destruction when `ApplicationContext` closes.
- Never call `environment.shutdown()` inside a repository/service still used by other requests; doing so can break clients sharing those environment resources.

## 4. `Cluster`: A Long-Lived Client for Many Operations

`com.couchbase.client.java.Cluster` is the SDK client providing access to a Couchbase cluster and its services such as KV and Query. You normally want to **reuse** one instance for the same endpoint, login identity, and connection policy throughout the application's lifetime.

Example combining with an existing environment:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
        connectionString,
        ClusterOptions.clusterOptions(username, password)
                .environment(environment)
);
~~~

`connectionString`, `username`, and `password` should come from environment configuration/secrets. If an application handles hundreds of concurrent requests, it does not need hundreds of `Cluster.connect()` calls. Requests share the client, and the SDK coordinates I/O internally.

### Anti-Pattern: Opening a Cluster on Every Request

~~~java
// EXAMPLE TO AVOID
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

Even though the snippet cleans up the cluster after each operation, initialization and teardown overhead repeats for every request. In a Spring application, inject the container-managed client/factory/template and operate only on existing handles.

### When Are Multiple `Cluster` Instances Needed?

One `Cluster` instance can open multiple buckets in **the same cluster**:

~~~java
var inventoryBucket = cluster.bucket("inventory");
var ordersBucket = cluster.bucket("orders");
~~~

A cluster handle does not represent a specific bucket. However, endpoints belonging to **two different clusters**, or two identities with distinct permissions, may require separate clients. When creating multiple clusters, explicitly manage each cluster's relationship to its environment, credentials, resource quotas, and shutdown lifecycle.

Do not create a new cluster simply because an entity uses a different collection; multiple collections in the same bucket share the same cluster and underlying infrastructure.

## 5. `Bucket`, `Scope`, `Collection`: Reusable Handles

Path down to the data:

~~~java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.Collection;

Bucket bucket = cluster.bucket("inventory");
Scope scope = bucket.scope("catalog");
Collection products = scope.collection("products");
~~~

These handles tie back to the same underlying client. They are suitable to store in `final` fields of a singleton/shared service or retrieve as needed. Obtaining a new handle does not open a new cluster connection; however, do not mistake obtaining a handle for verifying that the bucket/scope/collection actually exists.

Example service holding a collection handle:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;
import org.springframework.stereotype.Service;

@Service
public class ProductRawReader {

    private final Collection products;

    public ProductRawReader(CouchbaseClientFactory clientFactory) {
        this.products = clientFactory.getBucket()
                .scope("catalog")
                .collection("products");
    }

    public JsonObject findRaw(String id) {
        return products.get(id).contentAsObject();
    }
}
~~~

In the code above:

1. Spring injects the configured `CouchbaseClientFactory`; the service never calls `Cluster.connect()`.
2. The constructor acquires the collection handle once, while concurrent requests can invoke `findRaw` on the same handle.
3. The returned `JsonObject` is per-call data returned to each request; do not store it in a global mutable field.
4. This is **direct SDK** access. It does not automatically apply Spring Data entity mapping rules or `@Version`.

If you only need entity operations, `CouchbaseRepository` or `CouchbaseTemplate` usually expresses business intent more cleanly.

### Cached Handles and Server Structure Changes

A `Collection` handle targets the selected keyspace name. If operators drop and recreate a collection, change permissions, alter topology, or rotate secrets, an old handle **does not automatically transform into a valid mapping to a new configuration**. Subsequent operations may fail and require coordinated infrastructure/config updates or restarts per application policy.

Do not build an unbounded cache of handles keyed by arbitrary user-supplied collection names. Bucket/scope/collection names must be controlled at the data and access-control boundaries.

## 6. `CouchbaseClientFactory` and Long-Lived Spring Data Beans

`org.springframework.data.couchbase.core.CouchbaseClientFactory` lets Spring Data access the SDK according to the application's bucket/configuration. `CouchbaseTemplate` and repositories are typically constructed from the same mapping, converter, and client factory infrastructure.

A typical dependency flow:

~~~mermaid
flowchart LR
    A["CouchbaseClientFactory bean"] --> B["CouchbaseTemplate bean"]
    A --> C["Mapping / Converter"]
    C --> B
    B --> D["Repository proxy"]
    D --> E["Singleton ProductService"]
    E --> F["Request A"]
    E --> G["Request B"]
    E --> H["Request C"]
~~~

Do not recreate factories/templates per HTTP request. Business services usually receive repositories via **constructor injection**:

~~~java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<ProductDocument> find(String id) {
        return products.findById(id);
    }
}
~~~

`ProductRepository` is an interface extending `CouchbaseRepository<ProductDocument, String>`. An entity can map via `@Document`, `@Id`, `@Scope("catalog")`, and `@Collection("products")`. The default bucket is supplied via Spring Data configuration.

**Important for multiple buckets:** the default factory is bound to a single bucket context. To use multiple buckets, explicitly design separate factories/templates and corresponding repository bindings. Changing `@Collection` only switches collections inside the selected bucket, not to a different bucket.

## 7. Letting Spring Boot Own the Connection: Preferred Approach

In a typical application, add the Spring Data Couchbase starter and declare:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:inventory}"
~~~

Spring Boot, given matching classpath and auto-configuration conditions, sets up the required SDK/Spring Data beans. The lifecycle flow should be:

1. When `ApplicationContext` starts, the container creates and wires the beans needed for Couchbase access.
2. Services receive repositories/templates/factories via dependency injection.
3. Many requests share the same client infrastructure; each request keeps its own parameters, payloads, and results.
4. When the application stops, Spring closes the beans it manages via their respective destruction hooks.

This also applies when you use `AbstractCouchbaseConfiguration` to provide Spring Data configuration explicitly: know precisely which beans Spring manages and never tear them down again inside business services.

### Do Not Call `disconnect()` in Services

Wrong example when injecting a shared `Cluster` bean:

~~~java
// DO NOT DO THIS INSIDE A BUSINESS METHOD
public void afterQuery(Cluster sharedCluster) {
    sharedCluster.disconnect();
}
~~~

`disconnect()` shuts down the client that other beans or requests may still be using. Only the owner that creates/registers the resource should be responsible for cleanup at the appropriate lifecycle boundary.

You do not need `@PreDestroy` in every service. When auto-configuration registers a bean with a destroy method, closing it manually in a service can cause premature shutdown or duplicate close calls.

## 8. When Creating Beans Manually: The Owner Closes in Dependency Order

Some programs use the raw SDK or special Spring configurations that require full control over `ClusterEnvironment` and `Cluster`. When creating them manually, maintain a single clear ownership point.

**Standalone SDK application example**, without Spring Boot:

~~~java
import java.time.Duration;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.env.ClusterEnvironment;

public final class ClientLifecycleExample {

    public static void main(String[] args) {
        String endpoint = requireEnv("COUCHBASE_CONNECTION_STRING");
        String username = requireEnv("COUCHBASE_USERNAME");
        String password = requireEnv("COUCHBASE_PASSWORD");

        ClusterEnvironment env = ClusterEnvironment.builder().build();
        Cluster cluster = null;

        try {
            cluster = Cluster.connect(
                    endpoint,
                    ClusterOptions.clusterOptions(username, password)
                            .environment(env)
            );

            Bucket bucket = cluster.bucket("inventory");
            bucket.waitUntilReady(Duration.ofSeconds(10));

            boolean found = bucket.scope("catalog")
                    .collection("products")
                    .exists("probe::nonexistent")
                    .exists();

            System.out.println("KV probe completed; found=" + found);
        } finally {
            try {
                if (cluster != null) {
                    cluster.disconnect();
                }
            } finally {
                env.shutdown();
            }
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing: " + key);
        }
        return value;
    }
}
~~~

Here the application **creates both the environment and the cluster itself**. On exit, it disconnects the cluster first, then shuts down the environment even if closing the cluster throws an error. `Bucket`/`Collection` are handles and do not have separate disconnect steps in this example.

`exists("probe::nonexistent")` is a non-mutating KV check; `found=false` is still a valid result if the collection is reachable and the document does not exist. The ID value is only illustrative; the environment requires proper permissions on the target collection.

### Manual Bean Declarations in Spring

If you intentionally manage **all** SDK client beans in Spring, you can register:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.env.ClusterEnvironment;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DirectSdkConfiguration {

    @Bean(destroyMethod = "shutdown")
    ClusterEnvironment sdkEnvironment() {
        return ClusterEnvironment.builder().build();
    }

    @Bean(destroyMethod = "disconnect")
    Cluster sdkCluster(
            ClusterEnvironment sdkEnvironment,
            @Value("${app.couchbase.connection-string}") String endpoint,
            @Value("${app.couchbase.username}") String user,
            @Value("${app.couchbase.password}") String secret) {

        return Cluster.connect(endpoint,
                ClusterOptions.clusterOptions(user, secret)
                        .environment(sdkEnvironment));
    }
}
~~~

In this case, the `sdkCluster` bean **depends on** the `sdkEnvironment` bean. During normal context shutdown, Spring destroys the dependent bean before destroying the shared dependency. `destroyMethod` explicitly declares each resource's cleanup responsibility.

This snippet illustrates **a manual SDK configuration approach**. Do not drop it into an application where Spring Boot auto-configuration already manages `Cluster`/`ClusterEnvironment` without redesigning the infrastructure, because new beans can alter auto-configuration conditions, duplicate beans, or cause the client factory to use an unintended instance.

If a manual configuration creates a `ClusterEnvironment` while the actual `Cluster` comes from a different bean, determine true ownership and dependencies before deciding who calls `shutdown()`.

## 9. Multi-Threaded Sharing Safety: Two Distinct Concerns

**Concern 1 — client thread safety:** a `Cluster`, `Bucket`, or `Collection` handle is designed for concurrent operations per the SDK contract. Sharing handles avoids repeated resource allocation. Repositories/templates are likewise managed as shared beans, provided you do not add per-request mutable state to them.

**Concern 2 — write data conflicts:** two requests can read the same document concurrently and both update it. Thread-safe client sharing **does not** prevent "last write wins" or lost-update overwrites.

Example timeline:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant CB as Collection
    A->>CB: Read product::SKU-1 (price = 100)
    B->>CB: Read product::SKU-1 (price = 100)
    A->>CB: Write price = 110
    B->>CB: Write price = 105
    Note over A,CB: Without write concurrency control: results may overwrite earlier changes
~~~

In Spring Data Couchbase, `@Version` enables CAS-based optimistic locking in Spring Data-supported operations:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class StockDocument {
    @Id
    private String id;

    private int available;

    @Version
    private Long version;

    // Constructors and accessors per project mapping.
}
~~~

When the version/CAS no longer matches, an update can be rejected by optimistic locking; the business layer must decide whether to re-read, recompute, and retry when appropriate. **Never** try to fix data conflicts by creating a separate `Cluster` per request.

Similarly, mutable `JsonObject` instances and mutable entities should not be stored as global variables and mutated concurrently. Keep them scoped to the operation/request, or protect state using appropriate concurrency strategies.

## 10. Lifecycle in Reactive Applications

Spring Data Couchbase provides APIs such as `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`. The Couchbase Java SDK also provides reactive APIs. They share the same underlying connection concepts; switching to Reactor does not mean creating a new cluster for each `Mono`.

Example using a retained `Collection` handle in a service:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import reactor.core.publisher.Mono;

public class ReactiveRawProductReader {

    private final Collection products;

    public ReactiveRawProductReader(Collection products) {
        this.products = products;
    }

    public Mono<GetResult> find(String id) {
        return products.reactive().get(id);
    }
}
~~~

`Mono` allows calls to be composed into a reactive pipeline. In WebFlux, avoid calling `block()` on asynchronous processing threads. When a request cancels a subscription, do not treat that as a command to close `Cluster`; the client continues serving other operations.

On shutdown, stop accepting new work and let in-flight operations finish according to the application's shutdown procedure before the container closes SDK resources. If background reactive tasks outlive request lifecycles, the application itself must manage their subscriptions and shutdown policies.

## 11. Initialization and Readiness Checks: Avoiding Premature Confirmation

Distinguish clearly:

- **Bean exists:** Spring has created a `Cluster`, client factory, or repository.
- **Cluster is reachable:** bootstrap, DNS, TLS, authentication, and topology succeed.
- **Bucket/collection is readable:** the server has the keyspace and the account has KV permissions.
- **SQL++ queries run:** Query service, Query permissions, and suitable indexes exist.
- **Business requirements met:** data has appropriate consistency, latency, and update rules.

Calling `cluster.bucket("inventory")` or creating a repository bean does not automatically prove all conditions above.

### A Non-Mutating KV Read Probe

In a local environment, an `ApplicationRunner` can verify that the collection is accessible:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class LocalCouchbaseProbeConfiguration {

    @Bean
    ApplicationRunner verifyKv(CouchbaseClientFactory clientFactory) {
        return args -> {
            boolean present = clientFactory.getBucket()
                    .scope("catalog")
                    .collection("products")
                    .exists("probe::absent")
                    .exists();
            System.out.println("Couchbase KV reachable; found=" + present);
        };
    }
}
~~~

The example is scoped with `@Profile("local")` to avoid making every production deployment depend on a synchronous startup probe. In production, readiness checks should use controlled timeouts, bounded frequency, and reflect the actual access paths the service relies on.

**Do not use `findAll()` as the first cluster check.** With Couchbase repositories, it can involve SQL++/indexes and cause you to mistake a query error for a connection error. Verify KV by key first, then test attribute-based queries.

## 12. Lifecycle During Deployment, Shutdown, and Secret Rotation

A sound operational workflow treats the shared client as a process-wide resource:

~~~mermaid
flowchart LR
    A["Application startup"] --> B["Create client/factory once"]
    B --> C["Controlled readiness"]
    C --> D["Serve many requests"]
    D --> E["Begin shutdown"]
    E --> F["Stop new work<br/>drain in-flight operations"]
    F --> G["Spring closes beans / SDK resources"]
~~~

During a rolling update, new instances should start and pass readiness before old instances terminate. Old instances should stop accepting new requests and allow in-flight requests sufficient time to complete before closing clients. If a long-running background task keeps using a repository after the context has closed, connection errors will occur; bind such tasks to the application lifecycle.

### Rotating Credentials or Changing Endpoints

Credentials and connection strings are normally consumed when creating the client. Changing an external environment variable **does not mean** a running `Cluster` automatically picks up the new username/password. Check the connection-update mechanisms of your SDK version and your actual deployment strategy; typically, instances are replaced in a controlled manner with the updated configuration.

If switching to a different cluster, verify the bucket/scope/collection, RBAC permissions, and SQL++ indexes on the new cluster. Do not leave a repository bound to a factory for the old cluster while changing endpoint info in an unrelated place.

### Timeouts and Retries Do Not Replace Lifecycle Management

Timeouts that are too short cause false failures under load spikes; timeouts that are too long hold tasks open excessively. Indiscriminate retries amplify cluster load and can repeat non-idempotent writes. Evaluate by KV/Query operation type, idempotency, CAS, and observed metrics; even a well-shared cluster still needs sound timeout and retry policies.

## 13. Common Anti-Patterns and Symptoms

| Symptom | Cause to Investigate | Direction to Fix |
| --- | --- | --- |
| CPU, connection count, and response time grow with request count | Creating `Cluster`/`ClusterEnvironment` per request | Create resources at application scope and inject them for operations |
| Repositories fail across the board after one service call | Code calls `disconnect()`/`shutdown()` on shared resources | Return resource closing to the application-level owner |
| Startup completes, then the first KV operation times out | Beans created before the data path is ready | Check DNS, TLS, RBAC, bucket, Data service, and readiness |
| Reads from wrong collection or wrong bucket | Factory/mapping or profile picks the wrong keyspace | Verify default bucket and `@Scope`/`@Collection` |
| Multiple factories/templates cause injection errors | Beans not disambiguated per bucket/cluster | Name beans, add qualifiers, and bind repositories to the right factory |
| KV works, attribute-based search fails | Missing Query service, permissions, or index | Check SQL++ and index on the right collection |
| Same document overwritten across concurrent requests | Missing write concurrency control | Consider CAS, `@Version`, transactions, or business rules |
| Background tasks fail during application shutdown | Tasks keep running after client shutdown | Stop background tasks before SDK shutdown phase |
| New deployment uses old secret | Instance has not re-initialized client with new config | Design rotation/deployment with readiness and rollback |
| Unbounded per-tenant cluster creation | Missing management of client count and resources | Design lifecycle/resource bounds per tenant, cluster, and permissions |

To investigate systematically, follow the order: **where is the client created → who owns it → is it closed prematurely → is the keyspace right → does KV work → does Query/index work**. This avoids tweaking timeouts, indexes, or TLS configs when the root cause is premature client teardown.

## 14. Practice Exercise: From Source Code to Operations

A retail application uses bucket `commerce`, scope `catalog`, and collection `products`. The team has three features: reading a product by ID, updating inventory, and finding a product by SKU. The service currently calls `Cluster.connect(...)` in each controller action and `disconnect()` at the end of the action; the system handles many concurrent requests.

**Design requirements:**

1. Add the Spring Data Couchbase starter and configure connection string/credentials and bucket per environment.
2. Inject a repository/template or shared `CouchbaseClientFactory` into services, accessing `catalog.products`.
3. Remove client creation/closing from controllers. Let Spring own the resources and close them when the application shuts down.
4. Use KV by ID to verify connectivity. Only then test querying by SKU and the appropriate index.
5. For concurrent inventory updates, add a CAS/optimistic locking strategy and conflict handling.
6. During rolling updates, ensure terminating instances stop accepting work before their Couchbase infrastructure closes.

**Self-check questions:**

- Why can one `Cluster` serve all three features without creating three cluster connections?
- When should you use a separate `CouchbaseClientFactory`?
- Why is `@Version` unrelated to whether a `Collection` handle can be shared across threads?
- Who shuts down `ClusterEnvironment` if created with the raw SDK? Who manages it when Boot creates it?
- Why does a successful `findById` result not guarantee `findBySku` will work?

**Guided answers:** the client infrastructure is built for reuse; a new factory is needed when bucket/cluster/config contexts are intentionally separated. CAS protects data update correctness, while thread safety protects handle usage. Self-created resources must be closed manually; Spring-managed beans follow the context lifecycle. Searching by SKU typically requires SQL++ and a suitable index, unlike KV by ID.

**Completion criteria:** accurately explain the relationship among the objects, identify the keyspace `commerce.catalog.products`, write a KV read via repository or SDK, and pinpoint the cause when KV succeeds while a SQL++ query fails.

## 15. Principles to Remember

`ClusterEnvironment` and `Cluster` are long-lived SDK resources that must have a clear owner. `Bucket`, `Scope`, and `Collection` are shareable handles to access the corresponding keyspace; `CouchbaseClientFactory`, templates, and repositories allow Spring Data to share that infrastructure across services and requests.

Good connection design pairs with good data design: use the right bucket/scope/collection, SQL++ indexes for attribute queries, CAS/`@Version` for concurrent updates, TTL/transactions per business needs, and non-blocking reactive pipelines where applicable. Clearly distinguishing **client lifecycle**, **concurrency safety**, and **data consistency** makes Couchbase applications easier to scale, monitor, and shut down safely.
