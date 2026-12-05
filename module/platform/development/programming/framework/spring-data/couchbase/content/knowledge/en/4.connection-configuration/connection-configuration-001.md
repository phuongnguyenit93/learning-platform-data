# Auto-configuration with Spring Boot Couchbase Starters

## 1. Context and Goals

In **Spring Data Couchbase**, a Java application needs to connect to a Couchbase Cluster, select a bucket containing data, map documents to objects, and provide access APIs via repositories or `CouchbaseTemplate`. Spring Boot automatically configures most of this infrastructure when it detects the appropriate starter and connection properties.

After this lesson, you can:

- Choose a Couchbase starter for synchronous or reactive applications.
- Configure the cluster, credentials, and bucket using `application.yml` and environment variables.
- Understand which components Spring Boot creates automatically and the conditions required for auto-configuration to work.
- Access a scope/collection through entities and repositories, and know when SQL++ indexes are required.
- Distinguish between bootstrap, authorization, data routing, and query errors to troubleshoot deployment issues.

**Scope:** This lesson focuses on the connection configuration mechanism and verifying that an application can access Couchbase. Advanced index design, TTL, CAS, transactions, and reactive tuning are follow-up topics. The examples use the common configuration style of **Spring Boot 3.x** and the Spring Data Couchbase version managed by Spring Boot; when using another version, verify the property names in the documentation for that exact version.

## 2. Starters and Auto-Configured Components

| Need | Starter | Typical Application API |
| --- | --- | --- |
| Synchronous processing, Spring MVC, or background tasks | `spring-boot-starter-data-couchbase` | `CouchbaseRepository`, `CouchbaseTemplate` |
| Asynchronous data streams with Reactor/WebFlux | `spring-boot-starter-data-couchbase-reactive` | `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate` |
| Observing application status (optional) | `spring-boot-starter-actuator` | Health indicator and `/actuator/health` endpoint |

A starter pulls in Spring Data Couchbase and a compatible Couchbase Java SDK within Spring Boot's dependency ecosystem. You should use Spring Boot's BOM/dependency management instead of manually overriding SDK and Spring Data versions unless there is a clear reason to do so.

High-level initialization flow:

~~~mermaid
flowchart TD
    A["Add Couchbase starter"] --> B["Spring Boot detects classes on classpath"]
    C["spring.couchbase.* and spring.data.couchbase.*"] --> D["Auto-configuration"]
    B --> D
    D --> E["Couchbase SDK: Cluster and connection environment"]
    D --> F["Couchbase client factory / converter / mapping"]
    F --> G["CouchbaseTemplate and repositories"]
    E --> F
    G --> H["Application services"]
    H --> I["Bucket → Scope → Collection"]
~~~

Spring Boot relies on the **classpath**, **configuration properties**, **component/repository scanning**, and beans already defined by the application. When proper configuration is present, Boot creates beans for connections, mapping, templates, and repositories; you usually **do not have to write `@Configuration` yourself to create a `Cluster` or `CouchbaseTemplate`**.

Auto-configuration **does not** mean Boot creates the cluster, bucket, scope, collection, user, or indexes on the server side. Those resources must already exist, and the connection account must be granted the required permissions.

## 3. Preparing Couchbase Before Running the Application

Suppose a retail system has:

| Component | Example Value | Role |
| --- | --- | --- |
| Cluster | `couchbase://127.0.0.1` | Bootstrap address to the local Couchbase server |
| Bucket | `catalog` | Container for application data |
| Scope | `commerce` | Business grouping within the bucket |
| Collection | `products` | Set of product documents |
| User | `app_catalog` | Application account with appropriate permissions |

First, you need to create the cluster, bucket, scope, and collection in Couchbase Server/Capella. Grant read/write permissions on the target data, plus query permissions if the application runs SQL++. For clusters on another network, verify DNS, networking, TLS, and the Couchbase services/ports required by the SDK; being able to access the admin UI over HTTP **does not guarantee** the SDK can connect to the data services.

**Distinguishing the two configuration groups:**

- `spring.couchbase.*`: how the client connects to the **cluster** (connection string, authentication, and environment options).
- `spring.data.couchbase.*`: selection and configuration of the **Spring Data** layer, primarily the default bucket.

The bucket is selected at the Spring Data level; the scope and collection can be declared per entity. One cluster connection can serve multiple collections; there is no need to create a separate network connection for each collection.

## 4. Adding Dependencies

### Maven — Synchronous Access

Add to your Spring Boot project's `pom.xml`:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

### Gradle Kotlin DSL — Synchronous Access

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
}
~~~

For reactive applications, choose the corresponding starter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase-reactive")
    implementation("org.springframework.boot:spring-boot-starter-webflux")
}
~~~

`spring-boot-starter-webflux` is only needed when you are building a reactive HTTP layer with WebFlux; reactive Couchbase access itself is provided by the reactive Couchbase starter. Avoid adding both starters unless the application genuinely requires both models.

## 5. Configuring the Connection with `application.yml`

Example for a local environment, using environment variables to keep credentials out of source code:

~~~yaml
spring:
  application:
    name: catalog-service
  couchbase:
    connection-string: ${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: ${COUCHBASE_BUCKET:catalog}
~~~

Key properties:

| Property | Meaning | Common Errors |
| --- | --- | --- |
| `spring.couchbase.connection-string` | List of seed nodes or bootstrap address; use `couchbase://` on internal networks and `couchbases://` for TLS connections | Wrong hostname, DNS, protocol, or network policy |
| `spring.couchbase.username` | Username for cluster authentication | User does not exist or lacks access permission |
| `spring.couchbase.password` | Cluster account password | Incorrect password or environment variable not passed |
| `spring.data.couchbase.bucket-name` | Default bucket for Spring Data mapping/repositories | Wrong bucket name or account lacks permissions |

Do not hardcode real passwords in `application.yml`, illustrative examples, or Git history. In deployment environments, pass values from the platform's secret management mechanism or secure configuration system.

A minimal configuration file is usually enough for Boot to connect. You **do not need** to write `@EnableCouchbaseRepositories` when repositories are within the package scope scanned by default by `@SpringBootApplication`. If repositories are placed outside that scope, adjust the package structure or declare the scan scope deliberately.

### Environment-Specific Configuration

You can put different addresses and buckets in `application-local.yml` and `application-prod.yml`, then select the profile at runtime. Passwords should still come from secrets/environment variables. For environments using TLS, the connection string looks like:

~~~yaml
spring:
  couchbase:
    connection-string: ${COUCHBASE_CONNECTION_STRING:couchbases://cb.example.internal}
~~~

The hostname is only an example. For managed/Capella clusters, configure DNS, allowed IP lists, and the trusted certificate chain according to that environment's documentation; do not disable certificate verification to work around TLS errors.

### Purposeful Timeout Tuning

When metrics show that an environment needs thresholds other than the defaults, you can configure certain timeouts at the Couchbase SDK level:

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        connect: 10s
        query: 20s
~~~

The values above only illustrate how to declare a `Duration`, not optimal thresholds for every system. Distinguish connection timeouts from KV or SQL++ command timeouts; increasing timeouts will not fix missing indexes, broken DNS, or congested connection pools. Timeout group names can change across Spring Boot generations, so check the configuration metadata of the exact version in use.

## 6. Connecting from an Entity to a Scope/Collection

Spring Data maps a JSON document to a Java class. With bucket `catalog`, scope `commerce`, and collection `products`, you can declare:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    private String sku;
    private String name;

    @Version
    private Long version;

    protected Product() {}

    public Product(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    // Add getters/setters or mapping conventions appropriate for the project.
}
~~~

In this example:

- `@Document` marks the type as mapped to a document by Spring Data Couchbase.
- `@Id` is the **document key**, used for KV operations by ID.
- `@Scope` and `@Collection` specify where to store the entity inside the configured bucket.
- `@Version` supports optimistic locking via CAS, which is useful when multiple requests modify the same document concurrently.

If a specific scope/collection is not specified, Couchbase has a default area `_default`. Avoid accidentally writing documents into `_default._default` when business data has been designed for a specific collection.

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    List<Product> findBySku(String sku);
}
~~~

Spring Boot creates the repository bean to inject into the service:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(String sku, String name) {
        Product item = new Product("product::" + sku, sku, name);
        return products.save(item);
    }

    public Product load(String id) {
        return products.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));
    }
}
~~~

The Java snippets illustrate the configuration and API essentials; the entity class needs appropriate accessors if used directly. A key like `product::SKU-001` is an application convention, not a format required by Couchbase.

### Why Does `findById` Work While `findBySku` Might Fail?

`findById` uses a **key-value** operation by document ID; `findBySku` is a property-based query, typically translated by Spring Data into **SQL++**, so it requires the Query service and a suitable index. Example index on the created collection:

~~~sql
CREATE INDEX ix_products_sku
ON `catalog`.`commerce`.`products`(`sku`);
~~~

The index must be created and ready to serve queries before calling `findBySku`. An index on another collection or the default bucket does not substitute for an index on `catalog.commerce.products`. In production environments, design indexes based on actual queries, predicates, sorting, and operational policies; a primary index should only be used for controlled testing.

Index-based SQL++ queries may observe updates later than KV operations; requirements for read-your-own-writes consistency must choose an appropriate read mechanism and scan consistency level, rather than assuming every query immediately sees newly written data.

## 7. When to Use `CouchbaseTemplate`?

Repositories fit CRUD operations, derived query methods, and certain declarative queries. When you need more flexible mapping operations or complex queries, inject the `CouchbaseTemplate` auto-configured by Spring Boot. There is no need to build the template manually for typical needs.

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductDocumentService {
    private final CouchbaseTemplate template;

    public ProductDocumentService(CouchbaseTemplate template) {
        this.template = template;
    }

    public Product getById(String id) {
        return template.findById(Product.class).one(id);
    }
}
~~~

The template still uses the established cluster, bucket, and mapping configuration. If an application needs multiple buckets or different connection customizations, design separate beans/configurations in a controlled way; manually declaring a core bean can alter auto-configuration conditions and the behavior of default beans.

## 8. Reactive Variant

Applications using Reactor choose `spring-boot-starter-data-couchbase-reactive`, keep the basic connection properties unchanged, and declare a reactive repository:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    Mono<Product> findBySku(String sku);
}
~~~

In the service layer:

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveProductService {
    private final ReactiveProductRepository products;

    public ReactiveProductService(ReactiveProductRepository products) {
        this.products = products;
    }

    public Mono<Product> load(String id) {
        return products.findById(id);
    }
}
~~~

Instead of immediately receiving a `Product` object, the call returns a `Mono<Product>` to be subscribed to within a reactive chain. Avoid calling `block()` on WebFlux HTTP request-handling threads. The reactive starter changes how the application **consumes the API**, but does not replace the requirements to grant bucket permissions, prepare collections, or create indexes for SQL++ queries.

## 9. Verifying That the Configuration Works

Proceed step by step from infrastructure to the application layer:

1. **Cluster:** the bootstrap address resolves; the required Couchbase services are ready; TLS/network configuration is valid.
2. **Credentials:** username/password are actually passed into the process; the account has permissions on `catalog` and the relevant collections.
3. **Metadata:** bucket `catalog`, scope `commerce`, and collection `products` exist before the application accesses them.
4. **Application startup:** logs show no auto-configuration, authentication, or SDK initialization errors. If repository beans do not appear, check the starter and package scanning.
5. **KV smoke test:** run `save` and `findById` with a test document using a dedicated ID, then delete the test data if required by the environment.
6. **Query smoke test:** run `findBySku` after creating the index on the right collection; verify Query permissions and index status.

If using Actuator, add the dependency:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
~~~

Check `/actuator/health` for a signal of operational readiness. The level of health detail depends on Actuator configuration and access permissions; an "UP" status **does not replace** a smoke test against the actual collection and queries.

## 10. Common Issues and How to Isolate Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot start connection or bootstrap timeout | Wrong connection string, DNS, routing, TLS, or blocked port | Check bootstrap address, service reachability, and certificates |
| Authentication error | Empty environment variable, wrong username/password | Check how secrets are provided and the user on the cluster |
| Sees cluster but cannot access bucket | Wrong bucket name or missing permissions | Match `bucket-name` against permissions granted on bucket/scope/collection |
| `save/findById` work, `findBySku` fails | Missing Query service or secondary index on keyspace | Check the Query service and the index matching the field and collection |
| Repository bean not found | Missing starter, mismatched repository type configuration, or package not scanned | Check dependencies, package of `@SpringBootApplication`, and repository interface |
| Document lands in wrong collection | Missing or wrong `@Scope` / `@Collection` | Check annotations and the actual keyspace name |
| Concurrent update error | CAS changed when using `@Version` | Handle optimistic locking, re-read the latest version before deciding to retry |
| Timeout under increased load | Query latency, unoptimized index, or resource limits | Observe per-service latency, query plan, and capacity before increasing timeouts |

**Distinguishing connection errors from query errors:** a successful cluster connect only proves the client can bootstrap; KV/Query commands also depend on permissions, the corresponding services, keyspace, and indexes. Diagnosing based on the failing operation is more accurate than changing connection parameters wholesale.

## 11. Short Practice: Adding Couchbase to a Catalog Service

Suppose a team is moving product management functionality to a document store:

1. Create bucket `catalog`, scope `commerce`, collection `products`, and an application user with least-privilege permissions.
2. Add `spring-boot-starter-data-couchbase` to the Boot project, and declare the connection string, credentials, and bucket in `application.yml`.
3. Map `Product` to `commerce.products` using `@Document`, `@Scope`, and `@Collection`.
4. Create `ProductRepository`, then test `save` and `findById` with key `product::SKU-001`.
5. Create index `ix_products_sku`, then test `findBySku("SKU-001")`.
6. Verify the corresponding configuration in the deployment environment: credentials via secrets, proper connection string/TLS, and permissions scoped only to needed resources.

**Completion criteria:** the application starts without manually creating connection beans; reads/writes by ID target the right bucket/scope/collection; querying by SKU works once the index is ready; secrets are not stored in the Git repository.

## 12. Key Takeaways

Spring Boot auto-configures the SDK, Spring Data mapping, templates, and repositories based on the starter and properties. The two groups of settings typically configured separately are the **cluster** (`spring.couchbase.*`) and the **default bucket** (`spring.data.couchbase.bucket-name`); the **scope/collection** is selected via entity mapping or specialized access configuration.

Once connected successfully, performance and correctness also depend on IDs, SQL++ indexes, query consistency, TTL, CAS, transactions, and the synchronous/reactive choice. Therefore, verifying both KV operations and real queries is a necessary step before considering the configuration production-ready.
