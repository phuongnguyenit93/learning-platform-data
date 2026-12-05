# ClusterEnvironment, Cluster, Bucket, and CouchbaseClientFactory

## 1. The Four Object Layers in a Spring Data Couchbase Connection

When building a Couchbase access layer with **Spring Data Couchbase** (module **SPRING_DATA_COUCHBASE**), you need more than a URL and password. Beneath repositories, `CouchbaseTemplate`, and document mapping lie infrastructure objects with distinct scopes of responsibility:

- **`ClusterEnvironment`** — shared settings and background resources for the Couchbase Java SDK.
- **`Cluster`** — entry point to a Couchbase cluster and its services.
- **`Bucket`** — handle to access a bucket in the cluster; from here you reach scopes and collections.
- **`CouchbaseClientFactory`** — the **Spring Data Couchbase** abstraction that provides configured client/bucket handles and underpins templates and repositories.

Key point to grasp: `ClusterEnvironment`, `Cluster`, and `Bucket` belong to the **Couchbase Java SDK**; `CouchbaseClientFactory` belongs to **Spring Data Couchbase**. SDK objects do not replace Spring Data's entity mapping, repository abstraction, or transaction support.

This lesson helps you answer: where each object type is created, which ones should be reused, who manages their lifecycle, how to reach the right bucket/scope/collection, and when to use the SDK directly instead of repositories/templates.

The examples apply to the common architecture of **Spring Boot 3.x**, compatible Spring Data Couchbase, and **Couchbase Java SDK 3.x**. Detailed configuration APIs can change across versions; if extending the framework, check the API of the exact version in use.

## 2. Architectural Picture

~~~mermaid
flowchart TD
    P["application.yml / secrets"] --> E["ClusterEnvironment<br/>Timeout, TLS, I/O, telemetry"]
    P --> C["Cluster<br/>Bootstrap, authentication, topology"]
    E --> C
    C --> B["Bucket: inventory"]
    B --> S["Scope: catalog"]
    S --> K["Collection: products"]
    C --> F["CouchbaseClientFactory<br/>Spring Data"]
    B --> F
    F --> M["Mapping & Converter"]
    M --> T["CouchbaseTemplate"]
    M --> R["CouchbaseRepository"]
    T --> K
    R --> K
~~~

The diagram shows **responsibility relationships**, not a chronological initialization sequence. The SDK may open some connections lazily when needed; obtaining a `Bucket` handle does not prove the bucket or collection is accessible.

Distinguish two ways of using the same SDK:

| Approach | Path | Use When |
| --- | --- | --- |
| Direct SDK | `Cluster → Bucket → Scope → Collection` | Low-level KV/Query operations, specialized SDK features |
| Spring Data | `CouchbaseClientFactory → Template/Repository → Mapping → Collection` | Entity CRUD, document mapping, repositories, Spring Data queries |

The direct SDK gives lower-level control. Spring Data adds object–document conversion, mapping, optimistic locking via `@Version`, and integration with Spring applications.

## 3. `ClusterEnvironment`: Shared Policies and Resources

`com.couchbase.client.java.env.ClusterEnvironment` represents the runtime environment of the Couchbase Java SDK. You can configure concerns such as timeouts, TLS, connection/I/O behavior, and observability using the API of your SDK version.

Important points to understand:

1. **The environment does not represent a bucket.** Do not place bucket or collection names in `ClusterEnvironment`.
2. **The environment is not a login account.** Credentials are normally passed when creating `Cluster`; security policies in the environment can include TLS/trust configuration.
3. **A shared environment carries resource overhead.** It manages or participates in managing SDK background resources. Avoid creating a new environment per HTTP request.
4. **Ownership of the lifecycle must be clear.** If the **application creates** the environment itself, the application must shut it down after stopping cluster usage. If Spring Boot manages this bean, let Spring handle shutdown.

Example configuring a KV timeout via the SDK:

~~~java
import java.time.Duration;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.env.TimeoutConfig;

ClusterEnvironment environment = ClusterEnvironment.builder()
        .timeoutConfig(TimeoutConfig.kvTimeout(Duration.ofSeconds(3)))
        .build();
~~~

`kvTimeout` only sets a limit for one category of KV operations; services such as Query have separate timeouts. The 3-second threshold only illustrates syntax. In production, base timeouts on latency targets, load, and observed metrics rather than raising limits to hide network or index problems.

**With Spring Boot**, you do not necessarily have to construct a `ClusterEnvironment` in a new bean manually. When the starter and auto-configuration meet your needs, prefer Boot-supported properties for your version, for example:

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        connect: 10s
        kv: 3s
        query: 20s
~~~

Advanced property names are part of your Spring Boot version's contract; check configuration metadata if using a different line. Avoid creating both a custom SDK environment and a Boot-managed environment without verifying which bean Spring Data actually uses.

## 4. `Cluster`: Gateway to Couchbase Services

`com.couchbase.client.java.Cluster` is the SDK object representing a Couchbase cluster. It uses the connection string and credentials to bootstrap, authenticate, and route operations to the appropriate services.

An example creating a cluster directly via the SDK:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
        "couchbase://127.0.0.1",
        ClusterOptions.clusterOptions("inventory_app", password)
                .environment(environment)
);
~~~

In the code above:

- `couchbase://127.0.0.1` is the bootstrap address of a local cluster; for TLS-required environments, use an appropriate `couchbases://...` connection string.
- `inventory_app` is the Couchbase user, and `password` comes from a runtime secret source.
- `environment` is the instance created in the previous step.

Do not hardcode real passwords in code, test cases, or committed config files. Connection strings should be supplied per environment. For Couchbase Capella, use the provided endpoint, network setup, and trusted certificates for the cluster.

**`Cluster` is a shared object.** Calling `Cluster.connect(...)` on every query creates unnecessary connections and resource churn. In Spring Boot, prefer the container-managed `Cluster`/client factory and inject it into dependent services.

### Bootstrap and Readiness Are Not Identical

Some operations initialize on demand. Having a `cluster` variable does not automatically prove every service or bucket is ready. When writing a standalone SDK program or an explicit probe, you can wait for the bucket to become ready before performing KV operations:

~~~java
import java.time.Duration;
import com.couchbase.client.java.Bucket;

Bucket bucket = cluster.bucket("inventory");
bucket.waitUntilReady(Duration.ofSeconds(10));
~~~

`waitUntilReady` helps verify readiness within a given deadline, but it does not replace verifying scope/collection permissions or SQL++ query indexes.

## 5. `Bucket`: A Handle to a Bucket, Not a Document

`com.couchbase.client.java.Bucket` is a handle obtained from the cluster:

~~~java
Bucket bucket = cluster.bucket("inventory");
~~~

From this handle, the SDK lets you access scopes and collections:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Scope;

Scope scope = bucket.scope("catalog");
Collection products = scope.collection("products");
~~~

Corresponding structure on Couchbase:

~~~text
Cluster
└── Bucket: inventory
    └── Scope: catalog
        └── Collection: products
            ├── product::SKU-001
            └── product::SKU-002
~~~

**Bucket, scope, and collection are three distinct levels.** If an application only opens `bucket("inventory")`, the SDK has not yet selected a specific business collection for operations. With some APIs, the default collection may be used when calling `bucket.defaultCollection()`; that differs from `catalog.products`.

Therefore, when reviewing a "document not found" error, check the **keyspace** (cluster, bucket, scope, collection) before concluding the ID is wrong. Two collections can hold documents with the same ID and different contents.

### How Does KV Work?

Example using the SDK directly on collection `catalog.products`:

~~~java
import com.couchbase.client.java.json.JsonObject;

products.upsert(
        "product::SKU-001",
        JsonObject.create()
                .put("sku", "SKU-001")
                .put("name", "Mechanical keyboard")
);

JsonObject saved = products.get("product::SKU-001")
                           .contentAsObject();
System.out.println(saved.getString("name"));
~~~

`upsert` writes by document key, and `get` reads by key. These are **Key-Value** operations and normally do not require a SQL++ secondary index.

Because this is raw SDK code, the JSON object does not pass through Spring Data's `MappingCouchbaseConverter`. If your system needs entity mapping, annotations, `@Version` management, or repository abstractions, use templates/repositories for that logic.

## 6. Complete SDK Example and Resource Lifecycle

Below is a standalone Java SDK program clearly illustrating who creates and closes the environment and cluster:

~~~java
import java.time.Duration;

import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.env.TimeoutConfig;
import com.couchbase.client.java.json.JsonObject;

public final class CouchbaseSdkExample {

    public static void main(String[] args) {
        String connectionString = requireEnv("COUCHBASE_CONNECTION_STRING");
        String username = requireEnv("COUCHBASE_USERNAME");
        String password = requireEnv("COUCHBASE_PASSWORD");

        ClusterEnvironment environment = ClusterEnvironment.builder()
                .timeoutConfig(TimeoutConfig.kvTimeout(Duration.ofSeconds(3)))
                .build();

        Cluster cluster = null;
        try {
            cluster = Cluster.connect(
                    connectionString,
                    ClusterOptions.clusterOptions(username, password)
                            .environment(environment)
            );

            Bucket bucket = cluster.bucket("inventory");
            bucket.waitUntilReady(Duration.ofSeconds(10));

            Collection products = bucket.scope("catalog")
                                        .collection("products");

            products.upsert(
                    "product::SKU-001",
                    JsonObject.create().put("sku", "SKU-001")
                                       .put("name", "Mechanical keyboard")
            );

            JsonObject result = products.get("product::SKU-001")
                                        .contentAsObject();

            System.out.println(result.getString("sku"));
        } finally {
            if (cluster != null) {
                cluster.disconnect();
            }
            environment.shutdown();
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }
}
~~~

The example assumes the bucket/scope/collection already exist and the user has permissions. It also **overwrites** any existing document with key `product::SKU-001`: run it only in a practice environment or use a dedicated test key. A standalone SDK program does not create a Spring context or Spring Data repositories.

Key lifecycle rules:

| Object | Who Creates It? | When Does It End? |
| --- | --- | --- |
| `ClusterEnvironment` | Created by the program via builder | After all clusters using the environment have stopped |
| `Cluster` | Created by the program via `Cluster.connect(...)` | When no more operations remain, call `disconnect()` |
| `Bucket` | Obtained from the cluster | Handle owned by cluster resources; do not create a new cluster per bucket |
| `Collection` | Obtained from bucket/scope | Handle to access a keyspace; do not create a new SDK environment |

If an application uses **Spring Boot + Spring Data**, do not copy this initialization and shutdown block into each service. Let the container manage the beans instead; calling `disconnect()` mid-lifecycle will break connections for other repositories.

## 7. `CouchbaseClientFactory`: Bridge Between SDK and Spring Data

`org.springframework.data.couchbase.core.CouchbaseClientFactory` is the Spring Data interface providing access to the SDK objects needed by the data layer, within the application's configuration context.

Understand the distinction:

- `Cluster` is created by the SDK from connection string/credentials and manages communication with the cluster.
- `Bucket` is an SDK handle to a bucket.
- `CouchbaseClientFactory` places **Cluster/Bucket inside the Spring Data context**, so converters, templates, and repositories share the same infrastructure.

A Spring Boot application with the Couchbase starter and suitable properties normally receives a client factory via auto-configuration. A Java config extending `AbstractCouchbaseConfiguration` can also provide the corresponding Spring Data infrastructure. You do not need to instantiate a factory with `new` in standard setups.

### How Do Properties Flow into the Factory?

Example `application.yml`:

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

Boundary table:

| Setting | Logical Target | Example |
| --- | --- | --- |
| `spring.couchbase.connection-string` | SDK/Cluster | `couchbase://127.0.0.1` |
| `spring.couchbase.username` / `password` | SDK/Cluster authentication | Application user and secret |
| `spring.couchbase.env.*` | SDK environment if Boot supports the corresponding property | Timeouts |
| `spring.data.couchbase.bucket-name` | Default bucket of Spring Data infrastructure | `inventory` |
| `@Scope`, `@Collection` | Entity mapping to a specific keyspace | `catalog.products` |

Thus, do not put the bucket in the connection string path and do not use `spring.couchbase.bucket-name` in place of `spring.data.couchbase.bucket-name`.

### Injecting Client Factory for Controlled SDK Usage

In a service that needs SDK access below the repository level, you can inject the Spring-managed factory:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;
import org.springframework.stereotype.Service;

@Service
public class ProductSdkReader {

    private final CouchbaseClientFactory clientFactory;

    public ProductSdkReader(CouchbaseClientFactory clientFactory) {
        this.clientFactory = clientFactory;
    }

    public JsonObject getProduct(String id) {
        Collection products = clientFactory.getBucket()
                .scope("catalog")
                .collection("products");

        return products.get(id).contentAsObject();
    }
}
~~~

Notable point: the service **does not call `Cluster.connect()`**, does not create a new environment, and does not close the cluster. It uses Spring Data's current bucket. Reading a `JsonObject` directly via the SDK bypasses repository entity mapping.

This example assumes a single default `CouchbaseClientFactory` bean. If the application defines multiple factories for multiple buckets, specify the exact bean/qualifier rather than picking one arbitrarily by initialization order.

## 8. Where Do Repositories and `CouchbaseTemplate` Fit?

`CouchbaseClientFactory` is the infrastructure beneath Spring Data APIs. Given an entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {
    @Id
    private String id;

    private String sku;
    private String name;

    @Version
    private Long version;

    protected ProductDocument() {}

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    // Declare appropriate accessors if using this class directly.
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
~~~

Service using the template:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductTemplateReader {

    private final CouchbaseTemplate template;

    public ProductTemplateReader(CouchbaseTemplate template) {
        this.template = template;
    }

    public ProductDocument get(String id) {
        return template.findById(ProductDocument.class).one(id);
    }
}
~~~

These two APIs use the configured mapping, converter, and client factory. The higher abstraction level helps:

1. Map JSON documents to Java classes.
2. Determine scope/collection from annotations.
3. Use `@Version` for CAS-based optimistic locking on applicable operations.
4. Keep data access consistent across multiple services.

If you directly use `clientFactory.getBucket().scope(...).collection(...)` and modify data outside Spring Data, entity mapping annotations and versioning mechanisms **do not apply automatically**. When mixing direct SDK calls with repositories on the same document, account for CAS, TTL, schema, and converters to prevent unintended mutations.

## 9. One Cluster, Multiple Buckets: Do Not Confuse Reuse Scope

One `Cluster` can open multiple `Bucket` handles:

~~~java
Bucket inventory = cluster.bucket("inventory");
Bucket orders = cluster.bucket("orders");
~~~

This **does not mean** every Spring Data repository automatically picks a bucket from the entity name. The default `CouchbaseClientFactory` normally binds to the configured bucket; when working with multiple buckets, explicitly design factory/template creation and repository partitioning in accordance with your Spring Data version's API.

| Requirement | Typical Appropriate Design |
| --- | --- |
| Single app, single bucket, multiple collections | One default factory; differentiate via `@Scope` and `@Collection` |
| Single cluster, multiple buckets | Separate factories/templates per bucket, select the right bean |
| Multiple clusters | Separate cluster/environment configs and factories, manage lifecycles independently |
| Multiple repositories sharing a bucket | Share the Spring-managed infrastructure |

**Common mistake:** changing `@Collection("orders")` to `@Collection("inventory")` hoping to switch from bucket `orders` to bucket `inventory`. The collection annotation only switches the **collection** inside the already selected bucket; the bucket sits one level above.

With multiple client factories, beans can be missing or ambiguous without clear naming/qualifiers and repository configuration. Do not re-register the default `CouchbaseClientFactory` when you only need to add another repository in the same bucket.

## 10. Does Reactive Change These Four Concepts?

**Not fundamentally.** The Couchbase SDK supports multiple API styles; Spring Data provides `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate` for working with Reactor. You still need a suitable SDK environment, cluster, bucket, and Spring Data factory.

Direct reactive SDK example:

~~~java
import reactor.core.publisher.Mono;
import com.couchbase.client.java.kv.GetResult;

Mono<GetResult> resultMono =
        products.reactive().get("product::SKU-001");
~~~

Declaring a `Mono` only builds a reactive pipeline; the operation executes when subscribed to. In WebFlux applications, avoid calling `block()` on event-loop threads. If the system is built with reactive repositories, keep the reactive chain intact across services and controllers.

Note: "reactive" does not alter buckets/collections, does not bypass RBAC, and does not solve SQL++ indexing issues by itself. SDK timeouts, backpressure/load, and consistency still need evaluation against actual operations.

## 11. How Do SQL++ Queries, TTL, CAS, and Transactions Relate?

This lesson covers the connection foundation, yet infrastructure design affects advanced features:

| Feature | Relation to the Four Objects |
| --- | --- |
| SQL++ | `Cluster` exposes the Query API; attribute-based queries need the Query service, permissions, and indexes on the exact keyspace |
| Indexes | Created in Couchbase, not generated automatically by opening a `Bucket` or creating a factory |
| TTL | An expiration property on documents/operations or appropriate config rules; not the lifetime of a `Bucket` handle |
| CAS | SDK provides CAS for KV operations; Spring Data can integrate optimistic locking via `@Version` |
| Transactions | Have their own operation scope/requirements; not every `Cluster` or `CouchbaseClientFactory` creates transactions automatically |
| Scan consistency | Relates to SQL++ queries and index update visibility, unlike direct reads by ID |
| Bucket/scope/collection | Determines the exact keyspace, permissions, and indexes targeted by APIs |

For example, `repository.findById("product::SKU-001")` typically performs a KV read; a method `findBySku("SKU-001")` usually runs as SQL++ and requires an appropriate index:

~~~sql
CREATE INDEX ix_products_sku
ON `inventory`.`catalog`.`products`(`sku`);
~~~

The index must exist on the right collection and be ready before running the query. A missing-index error cannot be fixed by creating a new `ClusterEnvironment`, raising the connection timeout, or switching accounts if the real cause is that the index does not exist.

## 12. Layered Error Diagnosis

~~~mermaid
flowchart TD
    A["App startup / I/O operation"] --> B{"Config & cluster bootstrap?"}
    B -- "No" --> C["Connection string, DNS, TLS,<br/>ClusterEnvironment, topology"]
    B -- "Yes" --> D{"Authentication succeeded?"}
    D -- "No" --> E["Credentials and RBAC"]
    D -- "Yes" --> F{"Open bucket & KV read?"}
    F -- "No" --> G["Bucket name, Data service,<br/>scope/collection, permissions"]
    F -- "Yes" --> H{"Mapping/repository valid?"}
    H -- "No" --> I["Active factory, converter,<br/>annotations, package scanning"]
    H -- "Yes" --> J{"SQL++ query succeeds?"}
    J -- "No" --> K["Query service, secondary index,<br/>permissions and consistency"]
    J -- "Yes" --> L["Verification complete"]
~~~

| Symptom | Layer to Check | First Question |
| --- | --- | --- |
| Bootstrap timeout | `ClusterEnvironment` / `Cluster` | Are hostname, topology, and nodes/services reachable? |
| TLS/certificate error | SDK environment | Are protocol, certificate, hostname, and trust chain valid? |
| Authentication failure | `Cluster` / credentials | Are username/password injected accurately and still valid? |
| Bucket not found | `Bucket` / factory | Does the bucket exist on the connected cluster? |
| Access denied reading document | Bucket/scope/collection and RBAC | Does the user have KV permissions on the target collection? |
| Repository reads wrong collection | Mapping | What are `@Scope`, `@Collection`, and the selected factory pointing to? |
| Ambiguous factory/template beans | Spring Data context | Are there multiple factories/beans without a qualifier? |
| `findById` works, `findBySku` fails | SQL++/Index | Are the Query service and an index on the right keyspace available? |
| Error after closing cluster | SDK lifecycle | Did a service call `disconnect()` while beans are still in use? |
| Latency spikes under load | SDK/Query and operations | Is a cluster created per request, are queries missing indexes, or are timeouts misconfigured? |

**Separate readiness from the data path:** an application starting without bean errors is not guaranteed to read/write successfully. Run a KV smoke test using `findById` on a mapped entity before testing attribute-based queries; that makes it easy to distinguish connection errors from Query service and index errors.

## 13. Lifecycle Design Rules in Spring Boot Applications

A clean operational model should follow these rules:

1. **One clear source of connection config** for connection string, credentials, TLS, and timeouts; secrets stay outside source code.
2. **Use Spring-managed SDK/factory beans** once you choose Spring Boot auto-configuration or `AbstractCouchbaseConfiguration`. Do not create extra clients just to run a single query.
3. **Reuse cluster and environment** instead of instantiating them per request or per repository.
4. **Target the right keyspace** via bucket, scope, and collection; entity mapping must align with the data design.
5. **Close resources at the proper lifecycle boundary**: standalone SDK programs must close cluster/environment; Spring-managed apps let the container coordinate shutdown.
6. **Observe real operations**: verify KV, SQL++, latency, timeouts, and per-service permission errors; never treat successful bean creation as sufficient verification.

Avoid using a generic health endpoint as sole proof. A health indicator may check a different availability level than your business flow's collection, index, or transaction access.

## 14. Practice Exercise: Tracing a Product Write Operation

A team builds `inventory-service` with Spring Boot. Configuration:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: inventory
~~~

The entity has `@Scope("catalog")` and `@Collection("products")`. The repository receives a `ProductDocument` with ID `product::SKU-123`.

**Self-check questions:**

1. Which SDK objects are created and managed using the cluster configuration?
2. Which component acts as the bridge enabling Spring Data repositories to use the cluster/bucket?
3. Why can changing `@Collection("products")` to `@Collection("orders")` never move the document to a different bucket?
4. If `repository.save(...)` works but `findBySku(...)` reports a missing index, which layer should you fix?
5. If a service calls `Cluster.connect(...)` on every request, what are the operational risks?
6. Who must shut down `ClusterEnvironment` if you build an SDK client manually outside Spring?

**Guided answers:** `ClusterEnvironment` describes the client environment; `Cluster` represents the cluster; `Bucket` is a handle to a bucket; `CouchbaseClientFactory` exposes those handles to Spring Data. Collections live inside a bucket, Query needs its own index, cluster/environment should be reused, and SDK resource lifecycles are managed by whoever creates them.

**Completion criteria:** accurately explain the relationship among the four objects, identify the keyspace `inventory.catalog.products`, write a KV read via repository or SDK, and pinpoint the cause when KV succeeds but a SQL++ query fails.

## 15. Summary

`ClusterEnvironment` manages SDK background settings/resources; `Cluster` provides connections and APIs to the cluster; `Bucket` identifies a data region inside the cluster; and `CouchbaseClientFactory` is the bridge used by Spring Data Couchbase to supply SDK handles to mapping, templates, and repositories.

Designing these four layers properly avoids duplicate client creation, confusing buckets with collections, and shutting down resources at the wrong lifecycle point. From that foundation, you can use `CouchbaseTemplate` or repositories for document mapping, plan SQL++ indexes, handle TTL/CAS, build transactions, and select reactive APIs according to performance, consistency, and operational requirements.
