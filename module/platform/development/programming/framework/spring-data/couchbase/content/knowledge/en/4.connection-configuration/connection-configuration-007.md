# Entity Scanning Scope and Repository Activation

## 1. Why Is Correct Connection Configuration Still Not Enough?

A Spring Boot application can connect to Couchbase yet still fail to create the `ProductRepository` bean, fail to recognize the `ProductDocument` entity, or access the wrong collection. The root cause is not necessarily the connection string or bucket: **Spring needs to know which classes to look for, in which packages, and by which mechanism to register them**.

In the **SPRING_DATA_COUCHBASE** module, APIs such as `CouchbaseRepository`, `ReactiveCouchbaseRepository`, and `CouchbaseTemplate` rely on document mapping and infrastructure configuration. Scanning scope is therefore the bridge between how Java code is organized and reading/writing into buckets, scopes, and collections on the server.

This lesson belongs to the **Connection Configuration** chapter and focuses on two tasks:

1. **Entity scanning:** identifying classes representing documents and their mapping metadata.
2. **Repository activation:** discovering repository interfaces, creating proxies/beans, and wiring them to the Spring Data Couchbase infrastructure.

After this lesson, you can distinguish three commonly confused scanning mechanisms, use default package structures or explicit scan configurations, choose synchronous or reactive repositories, resolve missing-bean errors, and verify real collection access.

The examples are based on **Spring Boot 3.x** and compatible Boot-managed Spring Data Couchbase. For other versions, verify the APIs and auto-configuration conditions for your project's version.

## 2. Three Scanning Scopes Are Three Distinct Concerns

In a Spring application, there are at least three mechanisms often mistaken for one:

| Mechanism | What Does It Find? | Commonly Involved Classes/Annotations | Outcome |
| --- | --- | --- | --- |
| Component scan | Application beans like services, controllers, configurations | `@SpringBootApplication`, `@ComponentScan`, `@Service` | Regular beans in `ApplicationContext` |
| Entity scan / mapping context | Document classes along with mapping metadata | `@Document`, `@Id`, `@Scope`, `@Collection`, `@EntityScan`, or mapping config hooks | Metadata for converting between Java objects and Couchbase documents |
| Repository scan | Spring Data repository interfaces | `CouchbaseRepository`, `@EnableCouchbaseRepositories`, `@EnableReactiveCouchbaseRepositories` | Repository proxies/beans for DI |

**Example:** a `@Document` class does not need `@Service` to become an entity, and a `CouchbaseRepository` interface does not need `@Repository` just for Spring Data to recognize it via repository scanning. Conversely, component scan finding a `@Service` does not guarantee the repository interface injected by that service has been registered.

~~~mermaid
flowchart TD
    A["@SpringBootApplication"] --> B["Component scan"]
    A --> C["Auto-configuration packages"]
    B --> D["@Service / @Controller / @Configuration"]
    C --> E["Repository discovery"]
    C --> F["Entity mapping"]
    E --> G["ProductRepository bean"]
    F --> H["ProductDocument metadata"]
    D --> I["ProductService bean"]
    G --> I
    H --> J["CouchbaseTemplate + Converter"]
    G --> J
    J --> K["Cluster / Bucket / Scope / Collection"]
~~~

The diagram illustrates the default Boot auto-configuration case; if you explicitly declare scan annotations or Java config, source packages can be overridden. `@ComponentScan(scanBasePackages = ...)` is **not** an equivalent way to replace all entity/repository scanning scopes.

## 3. Package Structure Automatically Recognized by Spring Boot

The simplest setup is placing the main class in the **parent package** of entities, repositories, and services.

~~~text
src/main/java/
└── com/example/catalog/
    ├── CatalogApplication.java
    ├── domain/
    │   └── ProductDocument.java
    ├── repository/
    │   └── ProductRepository.java
    └── service/
        └── ProductService.java
~~~

Main class:

~~~java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
~~~

With the right starter and connection configuration, Spring Boot typically uses the main class's package as the auto-configuration root. Subpackages `domain`, `repository`, and `service` therefore fall naturally within the search scope.

### 3.1. Document Entity

~~~java
package com.example.catalog.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;

    private String sku;
    private String name;

    protected ProductDocument() {
    }

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
~~~

The annotations serve distinct roles:

- `@Document`: identifies the class as a document mapped by Spring Data Couchbase.
- `@Id`: marks the document key; not a SQL primary key column.
- `@Scope("commerce")` and `@Collection("products")`: specify the scope/collection the entity uses **inside the default bucket**.

Annotations do not automatically create buckets, scopes, or collections on Couchbase. Those resources must exist before the application performs I/O.

### 3.2. Repository Interface

~~~java
package com.example.catalog.repository;

import com.example.catalog.domain.ProductDocument;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
~~~

From the interface, Spring Data creates a repository proxy backed by the Couchbase infrastructure when the interface lies within the repository scan scope. You do not need to write a `ProductRepositoryImpl` class manually for standard CRUD methods.

### 3.3. Service Consuming the Repository

~~~java
package com.example.catalog.service;

import com.example.catalog.domain.ProductDocument;
import com.example.catalog.repository.ProductRepository;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<ProductDocument> findById(String id) {
        return products.findById(id);
    }
}
~~~

`ProductService` is registered by component scan. `ProductRepository` is a repository proxy. `ProductDocument` provides mapping metadata; it is **not an application singleton bean** injected like a service.

## 4. Conditions for Spring Boot to Activate Couchbase Repositories

When using Spring Boot, the Spring Data Couchbase starter and appropriate auto-configuration conditions must be met:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

Example connection configuration:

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

The application uses `spring.couchbase.*` properties to configure the SDK connection and `spring.data.couchbase.bucket-name` to select the default bucket for Spring Data.

**In typical cases, you do not have to add `@EnableCouchbaseRepositories`**. Boot can enable repository scanning automatically for packages recognized by auto-configuration, provided the related classpath and bean conditions are satisfied.

However, do not assume "having the starter" guarantees the proxy will be created. A repository can still be missed if it falls outside the scan area, is disabled by configuration, uses the wrong repository type, or is affected by custom Java configuration.

## 5. Distinguishing Scan Scope from Couchbase Data Scope

Suppose:

~~~text
Couchbase Cluster
└── Bucket: inventory
    ├── Scope: commerce
    │   ├── Collection: products
    │   └── Collection: orders
    └── Scope: _default
        └── Collection: _default
~~~

Two completely different decisions are involved:

- **Package scan:** are `com.example.catalog.domain.ProductDocument` and `com.example.catalog.repository.ProductRepository` discovered?
- **Data keyspace:** does `ProductDocument` use bucket `inventory`, scope `commerce`, collection `products`, or another keyspace?

Comparison table:

| Configuration | What It Resolves | What It Does Not Resolve |
| --- | --- | --- |
| `@EnableCouchbaseRepositories(basePackageClasses = ...)` | Which repository interfaces are registered | Which bucket or collection holds the data |
| `@EntityScan(basePackageClasses = ...)` in Boot | Which packages are searched for entity mapping | Which repository interfaces are created |
| `getMappingBasePackage()` in Java config | Package searched for document entities | Repository scan scope |
| `spring.data.couchbase.bucket-name` | Default bucket | Java packages of entities/repositories |
| `@Scope` / `@Collection` | Scope/collection of the entity | Creating Spring beans or expanding package scan |

Do not try to fix a repository `NoSuchBeanDefinitionException` by renaming a collection or creating an index. Conversely, when a repository bean exists yet writes to the wrong keyspace, inspect bucket/mapping settings instead of expanding package scans arbitrarily.

## 6. When Repositories Live Outside the Main Application Package

Suppose a large project uses separate Java modules:

~~~text
com.example.app
└── InventoryApplication.java

com.acme.shared.catalog
├── model/
│   └── ProductDocument.java
└── persistence/
    └── ProductRepository.java
~~~

Because `com.acme.shared.catalog` is not a subpackage of `com.example.app`, Boot's default scan **may not find** the repository/entity. One solution is explicit configuration.

### 6.1. Scanning Synchronous Repositories with a Marker Class

~~~java
package com.example.app.config;

import com.acme.shared.catalog.persistence.ProductRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(
        basePackageClasses = ProductRepository.class
)
public class CouchbaseRepositoryScanConfiguration {
}
~~~

`basePackageClasses` uses the package containing `ProductRepository` as the scan starting point. This style lets the compiler catch errors during package renames, making it safer than a hardcoded string.

The same annotation also supports specifying packages by string name, for example:

~~~java
@EnableCouchbaseRepositories(
        basePackages = "com.acme.shared.catalog.persistence"
)
~~~

Simply choose **one appropriate declaration style**. A marker class is usually easier to refactor; strings are helpful when the target package does not yet have a marker interface/class.

### 6.2. Separating Entity Scanning

With Spring Boot auto-configuration, you can explicitly specify the package containing document classes:

~~~java
package com.example.app.config;

import com.acme.shared.catalog.model.ProductDocument;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@EntityScan(basePackageClasses = ProductDocument.class)
public class CouchbaseEntityScanConfiguration {
}
~~~

`@EntityScan` provides entity packages to Spring Boot's auto-configuration and Boot-supported Spring Data stores. **It does not create repository proxies**; proper repository scanning is still needed. In projects using multiple Spring Data stores (such as JPA and Couchbase), choose entity scan ranges holistically rather than scanning all packages indiscriminately.

With manual Spring Data Couchbase configuration via `AbstractCouchbaseConfiguration`, you can control mapping scope directly using the `getMappingBasePackage()` hook, as shown next.

### 6.3. Do Not Replace Everything with Component Scan

Example:

~~~java
@SpringBootApplication(
        scanBasePackages = {
                "com.example.app",
                "com.acme.shared.catalog"
        }
)
~~~

It can expand **component scan**, but should not be relied on as a guarantee to replace both repository scan and entity scan. Auto-configuration packages, mapping contexts, and repository-enabling annotations each have their own contracts. When intentionally placing repositories/entities outside the root package, declaring the relevant scopes explicitly is clearer and easier to verify.

## 7. Java Config via `AbstractCouchbaseConfiguration`

Some applications forego full auto-configuration and extend `AbstractCouchbaseConfiguration` to declare Spring Data Couchbase infrastructure. In that case, entity and repository scopes should be set explicitly.

Condensed example:

~~~java
package com.example.app.config;

import com.acme.shared.catalog.persistence.ProductRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(
        basePackageClasses = ProductRepository.class
)
public class ManualCouchbaseConfiguration
        extends AbstractCouchbaseConfiguration {

    @Override
    public String getConnectionString() {
        return System.getenv("COUCHBASE_CONNECTION_STRING");
    }

    @Override
    public String getUserName() {
        return System.getenv("COUCHBASE_USERNAME");
    }

    @Override
    public String getPassword() {
        return System.getenv("COUCHBASE_PASSWORD");
    }

    @Override
    public String getBucketName() {
        return "inventory";
    }

    @Override
    protected String getMappingBasePackage() {
        return "com.acme.shared.catalog.model";
    }
}
~~~

Meaning:

1. The four methods `getConnectionString()`, `getUserName()`, `getPassword()`, and `getBucketName()` supply cluster, user, and default bucket to Spring Data.
2. `getMappingBasePackage()` specifies where to search for document class mapping metadata.
3. `@EnableCouchbaseRepositories` specifies where to scan for repository interfaces.

The snippet illustrates the base class's connection API and scanning paths. In real applications, bind connection settings via `@ConfigurationProperties` or a settings bean instead of calling `System.getenv()` directly in each getter; manage secrets per environment and validate missing variables proactively.

**Do not simultaneously create multiple full configuration classes just to expand scan scope.** Infrastructure beans may collide or cause Spring Boot auto-configuration to back off due to bean conditions. It is better to declare scan scopes consistently within your chosen configuration strategy.

## 8. Synchronous and Reactive Repositories Must Match Their Type

Spring Data Couchbase supports both synchronous and reactive APIs. The two repository types use different interfaces and scanning annotations.

### 8.1. Synchronous (Imperative) Repository

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
~~~

Explicitly enable scanning when needed:

~~~java
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@EnableCouchbaseRepositories(
        basePackageClasses = ProductRepository.class
)
~~~

`findById` returns `Optional<ProductDocument>`; `save` returns the entity. This suits synchronous application models.

### 8.2. Reactive Repository

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<ProductDocument, String> {

    Mono<ProductDocument> findBySku(String sku);
}
~~~

Explicitly enable reactive scanning when needed:

~~~java
import org.springframework.data.couchbase.repository.config.EnableReactiveCouchbaseRepositories;

@EnableReactiveCouchbaseRepositories(
        basePackageClasses = ReactiveProductRepository.class
)
~~~

Use the `spring-boot-starter-data-couchbase-reactive` starter and configure APIs according to the application design. A `Mono` or `Flux` is a reactive pipeline, unlike calling a synchronous repository and wrapping the result with `Mono.just(...)`.

### 8.3. Do Not Use the Wrong Repository Annotation

| Goal | Typical Interface | Explicit Enable Annotation |
| --- | --- | --- |
| Synchronous | `CouchbaseRepository` | `@EnableCouchbaseRepositories` |
| Reactive | `ReactiveCouchbaseRepository` | `@EnableReactiveCouchbaseRepositories` |

When both types exist, avoid placing every interface in one shared scan region without controlling repository types. Splitting packages by access mode is a clean strategy:

~~~text
com.example.catalog
├── repository/
│   └── blocking/
│       └── ProductRepository.java
└── reactive/
    └── ReactiveProductRepository.java
~~~

Example of an intentional scan configuration:

~~~java
@Configuration
@EnableCouchbaseRepositories(
        basePackageClasses = ProductRepository.class
)
@EnableReactiveCouchbaseRepositories(
        basePackageClasses = ReactiveProductRepository.class
)
class CouchbaseRepositoryModesConfiguration {
}
~~~

The example assumes the two interfaces reside in different packages and the project genuinely needs both types. **Do not enable both just because the starter allows it**; if adopting WebFlux end-to-end, consider using reactive only. Likewise, never create two `Cluster` instances for the same cluster merely to separate repository styles.

## 9. Shared Base Interfaces and `@NoRepositoryBean`

Projects may define a shared base interface containing conventions for all repositories. If that interface lies inside the scan area without binding to a concrete entity, Spring Data may try to instantiate a bean for the base interface itself.

Example:

~~~java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

@NoRepositoryBean
public interface BaseCouchbaseRepository<T, ID>
        extends CouchbaseRepository<T, ID> {
}
~~~

Concrete repository:

~~~java
public interface ProductRepository
        extends BaseCouchbaseRepository<ProductDocument, String> {
}
~~~

`@NoRepositoryBean` tells Spring Data **not to create a bean for the base interface**. It is not an annotation to disable child repositories, nor is it directly tied to bucket names or SQL++ indexes.

If you implement custom base repository methods, configure the repository factory/base class per Spring Data's API; using `@NoRepositoryBean` alone does not automatically wire a custom implementation you wrote.

## 10. Scan Scope Is Not a Multi-Bucket Routing Mechanism

A common scenario: `ProductDocument` and `OrderDocument` live in two different packages, while a single default `CouchbaseClientFactory` points to bucket `inventory`.

Expanding `@EnableCouchbaseRepositories` to the package containing `OrderRepository` **does not make that repository use bucket `orders` automatically**. Scan scope determines **which repository beans exist**, whereas factories/templates and mapping determine **where data goes**.

~~~mermaid
flowchart LR
    A["Package repository.products"] --> C["Repository proxy"]
    B["Package repository.orders"] --> C
    C --> D["Default CouchbaseClientFactory"]
    D --> E["Bucket: inventory"]
    E --> F["Scope + Collection per mapping"]
~~~

If multiple buckets are genuinely required, design factories/templates/repositories tied to the target buckets and distinguish beans properly according to your Spring Data version's API. Do not change `@Collection("orders")` expecting to switch from bucket `inventory` to bucket `orders`.

Similarly, placing two repositories in the same package does not force them to use the same entity class or collection; each repository declares its own entity type parameter, and each entity holds its own mapping metadata.

## 11. Connecting Mapping to SQL++ Queries and Indexes

Even after scanning entities/repositories properly, you still must verify data access.

Operations by document ID such as:

~~~java
repository.findById("product::SKU-001");
~~~

usually use Couchbase's Key-Value API and do not require a SQL++ secondary index. In contrast, an attribute-based query method:

~~~java
// Placed in ProductRepository:
java.util.List<ProductDocument> findBySku(String sku);
~~~

is typically translated by Spring Data into a SQL++ query against the mapped keyspace. The Query service and an appropriate index must exist, for example:

~~~sql
CREATE INDEX ix_products_sku
ON `inventory`.`commerce`.`products`(`sku`);
~~~

A repository bean being created successfully **does not mean** this index exists or queries are ready. To avoid confusing scanning errors with SQL++ errors, verify in order:

1. Is the repository bean created in the Spring context?
2. Does the entity map to the right bucket/scope/collection?
3. Does KV access by ID work?
4. Do SQL++ queries have the required index and permissions?

ID reads, attribute queries, TTL, CAS, transactions, and reactive API choices are independent of which packages Spring scans. Nevertheless, accurate scanning configuration is a prerequisite for Spring Data APIs to participate in the data flow.

## 12. Troubleshooting When Spring Does Not Create the Repository Bean

A common symptom when injecting a repository is an error like:

~~~text
No qualifying bean of type
'com.example.catalog.repository.ProductRepository'
available
~~~

Diagnostic table:

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Spring lacks `ProductRepository` bean | Repository is outside the scan scope | Check main class location, `@EnableCouchbaseRepositories`, and marker package |
| Service is not created | Component scan misses `@Service` package | Check component scan and `@SpringBootApplication` |
| Repository bean exists, entity mapping is wrong | Entity lacks proper metadata or mapping scan misses it | Check `@Document`, `@Id`, `@EntityScan`/`getMappingBasePackage()` |
| Reactive repository does not appear | Wrong starter/enable annotation or wrong interface | Check `ReactiveCouchbaseRepository` and `@EnableReactiveCouchbaseRepositories` |
| Duplicate repository beans created | Overlapping scan scopes or repeated enable configs | Narrow scan scopes and keep one responsible configuration |
| Boot auto-configuration behavior changed | Custom `AbstractCouchbaseConfiguration`/bean interferes | Inspect Spring Data infrastructure and bean definitions |
| Repository bean exists, `findById` fails | Wrong cluster/bucket/collection or RBAC | Verify connection, mapping, and permissions |
| `findById` works, `findBySku` fails | Missing Query service/index or SQL++ permissions | Check index on the right collection |
| Tests pass, main app fails | Test slice and app have different packages/auto-configs | Compare test configuration against the real app |
| Repo accesses wrong bucket | Wrong factory/bucket config, not scan | Check factory/template and bucket properties |

### Effective Troubleshooting Order

~~~mermaid
flowchart TD
    A["Repository usage failure"] --> B{"Repository bean in context?"}
    B -- "No" --> C["Classpath, package scan, enable annotation,<br/>imperative/reactive"]
    B -- "Yes" --> D{"Valid entity metadata?"}
    D -- "No" --> E["@Document, @Id, entity mapping scan"]
    D -- "Yes" --> F{"KV by ID reachable?"}
    F -- "No" --> G["Cluster, bucket, scope, collection, RBAC"]
    F -- "Yes" --> H{"Attribute query works?"}
    H -- "No" --> I["Query service, index, SQL++ permissions"]
    H -- "Yes" --> J["Verification complete"]
~~~

Do not increase timeouts or tweak query indexes when the cause is an unscanned repository interface. Also do not widen scanning to the entire classpath just to test, as that can activate unintended interfaces and increase the risk of bean conflicts.

## 13. Testing Scanning Scope and Access Behavior

### 13.1. Confirming the Proxy Exists in the Context

A lightweight check to confirm the repository bean was created (without executing Couchbase I/O yet) can be written using a local `ApplicationRunner`:

~~~java
import com.example.catalog.repository.ProductRepository;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
class RepositoryScanProbe {

    @Bean
    ApplicationRunner verifyRepositoryBean(ProductRepository repository) {
        return args -> {
            if (repository == null) {
                throw new IllegalStateException("Repository bean missing");
            }
            System.out.println("ProductRepository bean registered");
        };
    }
}
~~~

This method receives the repository via bean factory method dependency injection. If the repository is missing, Spring fails to construct the runner and start the context. This check only shows the proxy is present; it **does not prove** the cluster can read the bucket or that the entity maps properly during I/O.

### 13.2. Testing Real KV After the Bean Exists

Next, test entity access in the local environment:

~~~java
@Bean
@Profile("local")
ApplicationRunner verifyMappedKv(ProductRepository repository) {
    return args -> {
        // No need to create a document; Optional.empty() is valid.
        var result = repository.findById("probe::missing");
        System.out.println("KV read completed; present=" + result.isPresent());
    };
}
~~~

The example assumes bucket `inventory`, scope `commerce`, and collection `products` exist and the user has KV permissions. If reading a non-existent ID returns `Optional.empty()` without throwing an exception, the KV read path works. Only after this step should you test attribute-based SQL++ queries with the proper index.

Depending on the system, use an integration test instead of an `ApplicationRunner`. Avoid running probes like this unconditionally in production, and never print credentials into logs for debugging.

### 13.3. Checking Both Package and Infrastructure Sides

Before declaring the scanning issue solved, verify both sets of conditions:

- **Java side:** main class is positioned properly; repository interface has the right type; entity has `@Document` and `@Id`; scan configurations do not overlap; no custom bean unintentionally replaces infrastructure.
- **Couchbase side:** cluster is reachable; bucket exists; scope/collection match; account has suitable RBAC; Query service and indexes exist for attribute-based queries.

An application can satisfy the Java side and fail completely on the Couchbase side, or vice versa. Separating both sides makes diagnosis accurate.

## 14. Practice Scenario: Moving the Domain to a Shared Module

A team moves `ProductDocument` and `ProductRepository` from `com.example.catalog` into a shared library `com.acme.shared.catalog` used by multiple services. Afterward, `CatalogApplication` still starts, yet the service cannot inject `ProductRepository`.

Recommended steps:

1. Compare the main class's package against the moved repository and entity packages.
2. Declare `@EnableCouchbaseRepositories(basePackageClasses = ProductRepository.class)` on a `@Configuration` class inside the component scan scope.
3. Add the appropriate entity scan scope, such as `@EntityScan(basePackageClasses = ProductDocument.class)` for Boot config or `getMappingBasePackage()` if using `AbstractCouchbaseConfiguration`.
4. Confirm the Couchbase starter is present and there are no duplicate repository scans.
5. Start the context to verify the `ProductRepository` bean is created.
6. Use `findById` in a local environment to verify mapping to `inventory.commerce.products`.
7. Only then verify `findBySku` and the appropriate SQL++ index.

**Do not** resolve this by turning all shared code into `@Service`, declaring `@ComponentScan("com")`, or adding extra `CouchbaseTemplate` beans everywhere. Those changes miss the repository/entity scanning boundary and can introduce new problems.

**Self-check questions:**

1. Which scan mechanism does `@SpringBootApplication(scanBasePackages = ...)` directly affect?
2. Why does `@EntityScan` not replace `@EnableCouchbaseRepositories`?
3. When you only rename a collection on an entity, does the repository need to be re-scanned under a new package?
4. How does "no `ProductRepository` bean" differ from "`ProductRepository.findById` accesses the wrong bucket"?
5. Why is `@NoRepositoryBean` appropriate for a generic base repository interface but not on the concrete `ProductRepository` interface?

**Guided answers:** component scan, mapping scan, and repository scan each have distinct purposes. Entity metadata does not create repository proxies; collection addresses belong to mapping/data infrastructure rather than package scanning. `@NoRepositoryBean` prevents creating a bean instance for a base interface lacking concrete entity type information.

## 15. Summary

**Entity scanning scope** determines which Java classes Spring Data Couchbase treats as mapped documents; **repository activation** determines which interfaces become data-access proxy beans. They are distinct from Spring component scanning and from bucket/scope/collection design on Couchbase Server.

In a simple Spring Boot application, placing packages beneath the main class together with the appropriate starter is usually enough for auto-configuration to activate repositories. When code lives outside the root package or uses custom Java config, use `@EntityScan`/`getMappingBasePackage()` and `@EnableCouchbaseRepositories` or `@EnableReactiveCouchbaseRepositories` to express the exact scan scope.

Only once repository beans, entity mapping, and the data path are all verified do you have a solid foundation to implement `CouchbaseTemplate`, SQL++ queries, indexes, TTL, CAS, transactions, or reactive APIs without mistaking class-discovery errors for connectivity or data consistency issues.
