# Java Configuration via `AbstractCouchbaseConfiguration`

## 1. Goals and Context

With **Spring Data Couchbase**, Spring Boot can auto-configure connections via starters and properties in `application.yml`. However, in some projects you need explicit control in Java over how the data access infrastructure is initialized: strongly typed configuration binding, entity/repository scanning scope, the default bucket, or SDK-level customizations.

The class `org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration` is the extension point provided by **Spring Data Couchbase** for these scenarios. By extending it and implementing the required methods, the application supplies connection details to Spring Data, while the base class builds the necessary infrastructure beans.

This lesson belongs to the **Connection Configuration** chapter in the `SPRING_DATA_COUCHBASE` module. After studying it, you can:

- Explain when to use Java configuration instead of standard Spring Boot auto-configuration.
- Create a subclass of `AbstractCouchbaseConfiguration` and implement its four core configuration methods accurately.
- Bind connection string, username, password, and bucket from external configuration without hardcoding secrets.
- Connect entity mapping, `CouchbaseRepository`, and `CouchbaseTemplate` to the selected bucket/scope/collection.
- Avoid duplicate bean configuration, wrong scan scopes, and conflicts between Java config and Boot auto-configuration.
- Verify the KV read path and distinguish configuration errors from SQL++ query errors.

The examples use the common structure of **Spring Boot 3.x** and the corresponding Spring Data Couchbase version managed by Spring Boot. Advanced customization APIs may differ between Spring Data/SDK versions; consult the documentation for the exact version when extending beyond the core methods.

## 2. What Does `AbstractCouchbaseConfiguration` Handle?

Responsibility diagram:

~~~mermaid
flowchart TD
    A["application.yml / env vars / secrets"] --> B["@ConfigurationProperties"]
    B --> C["CouchbaseJavaConfig<br/>extends AbstractCouchbaseConfiguration"]
    C --> D["Couchbase SDK: Cluster / connection"]
    C --> E["Spring Data: client factory,<br/>mapping, converter, template"]
    D --> E
    F["@EnableCouchbaseRepositories"] --> G["ProductRepository"]
    E --> G
    H["@Document / @Scope / @Collection"] --> E
    G --> I["Key-Value or SQL++"]
    I --> J["Bucket → Scope → Collection"]
~~~

You declare the **input settings** through methods on the subclass. Spring Data uses those inputs to set up the infrastructure, including the components required for mapping, templates, and repositories.

| Component | Responsibility |
| --- | --- |
| `AbstractCouchbaseConfiguration` | Provides the central configuration point and foundational Spring Data beans |
| `getConnectionString()` | Returns the bootstrap address for the Couchbase Cluster |
| `getUserName()` | Returns the username to authenticate with the cluster |
| `getPassword()` | Returns that user's password |
| `getBucketName()` | Returns the default bucket for Spring Data |
| `@EnableCouchbaseRepositories` | Enables scanning and registration of synchronous repositories in the selected package |
| `@Document`, `@Scope`, `@Collection` | Directs entity mapping to a document in the target scope/collection |

**Distinguish both sides:** the configuration class only creates **client-side infrastructure inside the application**; it does not provision the cluster, bucket, scope, collection, user, or indexes on Couchbase Server. Those resources must exist before the application uses them.

In a project with a single cluster, a single bucket, and no need to customize initialization mechanics, standard configuration via `spring.couchbase.*` and `spring.data.couchbase.bucket-name` is usually sufficient. Java config is useful when you need explicit control over beans, packages, or integration with the application's own settings mechanism.

## 3. Starting from the Project and Couchbase Resources

Suppose you are building a product management service with:

| Resource | Illustrative Value |
| --- | --- |
| Local cluster | `couchbase://127.0.0.1` |
| Application user | `inventory_app` |
| Bucket | `inventory` |
| Scope | `catalog` |
| Collection | `products` |

Bucket `inventory`, scope `catalog`, and collection `products` must be created on the cluster. User `inventory_app` needs read/write permissions on the target collection; if property-based repository queries are run later, the Query service, query permissions, and suitable SQL++ indexes are also required.

Add the Spring Data Couchbase starter, for example in Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
}
~~~

Or Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

Let Spring Boot manage the Spring Data Couchbase and Couchbase Java SDK versions via your project's dependency management. The Java examples below assume application classes are organized into the following packages:

~~~text
com.example.inventory
├── InventoryApplication.java
├── config
│   ├── CouchbaseSettings.java
│   └── CouchbaseJavaConfig.java
├── domain
│   └── ProductDocument.java
└── repository
    └── ProductRepository.java
~~~

The package structure above is an organizational example, not a strict requirement.

## 4. Keeping Configuration Outside Source Code

### 4.1. Creating a Dedicated Property Namespace for Java Config

To avoid confusion between settings read automatically by Spring Boot and values consumed directly by your Java config class, this example defines the **`app.couchbase`** namespace:

~~~yaml
# src/main/resources/application.yml
app:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
    bucket-name: "${COUCHBASE_BUCKET:inventory}"
~~~

These are **application-defined custom properties**. Spring Boot does not automatically interpret `app.couchbase.*` as Couchbase SDK configuration; your settings class and the `AbstractCouchbaseConfiguration` subclass read and use them.

This approach clearly illustrates the data flow:

~~~text
Environment variables → app.couchbase.* → CouchbaseSettings
                      → get...() methods of Java config
                      → Spring Data Couchbase infrastructure
~~~

Do not store real passwords in Git. Locally, provide `COUCHBASE_USERNAME` and `COUCHBASE_PASSWORD` via your runtime environment; in production, use a secret manager or your platform's secret injection mechanism.

### 4.2. Binding to a Typed Java Object

File `CouchbaseSettings.java`:

~~~java
package com.example.inventory.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.couchbase")
public record CouchbaseSettings(
        String connectionString,
        String username,
        String password,
        String bucketName
) {
}
~~~

A Java `record` is a concise way to group immutable configuration values. The `connectionString` and `bucketName` components map from kebab-case property names `connection-string` and `bucket-name` via Spring Boot relaxed binding.

Note: `@ConfigurationProperties` on a record only describes how to bind; the settings bean needs to be registered via `@EnableConfigurationProperties` or corresponding configuration-properties scanning. The next section uses `@EnableConfigurationProperties`.

You can add validation when polishing the project, though that requires an appropriate validation dependency and startup configuration checks. Never substitute string validation for checking real permissions or live connectivity.

## 5. Creating the `AbstractCouchbaseConfiguration` Subclass

File `CouchbaseJavaConfig.java`:

~~~java
package com.example.inventory.config;

import com.example.inventory.repository.ProductRepository;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableConfigurationProperties(CouchbaseSettings.class)
@EnableCouchbaseRepositories(
        basePackageClasses = ProductRepository.class
)
public class CouchbaseJavaConfig extends AbstractCouchbaseConfiguration {

    private final CouchbaseSettings settings;

    public CouchbaseJavaConfig(CouchbaseSettings settings) {
        this.settings = settings;
    }

    @Override
    public String getConnectionString() {
        return settings.connectionString();
    }

    @Override
    public String getUserName() {
        return settings.username();
    }

    @Override
    public String getPassword() {
        return settings.password();
    }

    @Override
    public String getBucketName() {
        return settings.bucketName();
    }

    @Override
    protected String getMappingBasePackage() {
        return "com.example.inventory.domain";
    }
}
~~~

The four methods `getConnectionString()`, `getUserName()`, `getPassword()`, and `getBucketName()` are the **core** of the example. Notice `getUserName()` has an **uppercase N**; do not confuse it with `getUsername()` when overriding.

In this example:

1. `@Configuration` registers the Java config class with Spring and preserves processing of `@Bean` methods provided by the base class.
2. `@EnableConfigurationProperties(CouchbaseSettings.class)` registers the bean so Spring Boot binds `app.couchbase.*`.
3. `@EnableCouchbaseRepositories(basePackageClasses = ProductRepository.class)` sets the repository scan boundary to the package of a specific interface, reducing breakage from future package renames.
4. The constructor accepts `CouchbaseSettings` instead of calling `System.getenv()` or hardcoding secrets inside each getter.
5. `getMappingBasePackage()` specifies where to look for entities for the mapping context when the domain lies outside the configuration class's default scan scope.

For a different project structure, change `basePackageClasses` and `getMappingBasePackage()` to match your actual package paths. If the config class resides in a root package encompassing the domain, overriding the mapping base package may not be necessary.

**An important point:** once you choose the `AbstractCouchbaseConfiguration` strategy, the getters above determine the values supplied by the configuration class. Do not assume changing `spring.data.couchbase.bucket-name` will automatically change the result of `getBucketName()` if your getter reads `app.couchbase.bucket-name`. Pick one clear source of truth.

## 6. Linking Documents, Buckets, and Repositories

With `getBucketName() = "inventory"`, Spring Data's default bucket is `inventory`. The entity can specify the target scope/collection:

~~~java
package com.example.inventory.domain;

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

    private String name;

    @Version
    private Long version;

    protected ProductDocument() {
    }

    public ProductDocument(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

File `ProductRepository.java`:

~~~java
package com.example.inventory.repository;

import com.example.inventory.domain.ProductDocument;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
~~~

At runtime:

~~~java
ProductDocument item =
        new ProductDocument("product::SKU-001", "Mechanical keyboard");

repository.save(item);
repository.findById("product::SKU-001");
~~~

The layers collaborate as follows:

| Component | Resulting Value | Source |
| --- | --- | --- |
| Cluster | `couchbase://127.0.0.1` | `getConnectionString()` |
| User | `inventory_app` | `getUserName()` and `getPassword()` |
| Bucket | `inventory` | `getBucketName()` |
| Scope | `catalog` | `@Scope` |
| Collection | `products` | `@Collection` |
| Document key | `product::SKU-001` | `@Id` |

`@Version` provides CAS-based optimistic locking on updates; it does not alter the cluster address or bucket. TTL and transactions also have their own mechanisms and are not "enabled" merely by extending `AbstractCouchbaseConfiguration`.

If scope/collection are not specified, Spring Data may use default areas. Do not confuse `bucket-name` with a path containing scope/collection; define the mapping explicitly when designing multi-collection data.

## 7. Using `CouchbaseTemplate` Without Creating Manual Beans

One benefit of the base class is providing the infrastructure required for Spring Data to create and use `CouchbaseTemplate` with the configured setup. Example service:

~~~java
package com.example.inventory.service;

import com.example.inventory.domain.ProductDocument;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductDocumentService {

    private final CouchbaseTemplate template;

    public ProductDocumentService(CouchbaseTemplate template) {
        this.template = template;
    }

    public ProductDocument load(String id) {
        return template.findById(ProductDocument.class).one(id);
    }
}
~~~

Template methods continue using the configured mapping, bucket, and scope/collection infrastructure. This approach is useful when you want operations more flexible than repositories. However, choosing `CouchbaseTemplate` does not automatically create SQL++ indexes; attribute-based queries still require checking the Query service, permissions, and indexes.

If you manually declare another `CouchbaseTemplate` bean for the same purpose, you can cause bean ambiguity or change the active data access path. Customize only when specifically required and when you understand the relationship among template, client factory, converter, and bucket.

## 8. How Do Java Config and Spring Boot Auto-Configuration Interact?

Here are two common setup approaches:

| Criterion | Default Boot Properties | Extending `AbstractCouchbaseConfiguration` |
| --- | --- | --- |
| Starting point | Add starter then declare `spring.couchbase.*` / `spring.data.couchbase.*` | Write a `@Configuration` class and override getters |
| Connection resolution | Boot binds properties and creates beans if conditions match | Java config supplies values directly to the base class |
| Repository scan | Boot usually enables it automatically for valid packages | Explicitly specify `@EnableCouchbaseRepositories` |
| Best suited for | Standard single-cluster/single-bucket applications | Explicit Java config, custom scan scopes, or extension hooks |
| Risks | Wrong property names or overriding sources | Duplicate beans, config pulled from two different sources, wrong scan scope |

In Spring Boot, auto-configurations are typically conditional on the classpath and existing beans. When an `AbstractCouchbaseConfiguration` subclass registers infrastructure beans itself, parts of Boot's auto-configuration may **back off** or behave differently compared to a property-only project.

Do not simultaneously create two full configuration classes extending `AbstractCouchbaseConfiguration` in an application with a single connection. If both custom Java config and Boot properties exist, clearly establish which group is the actual input source and which beans are produced; avoid relying on bean initialization order to "accidentally" select the right cluster.

### When Should You Stick with Standard Properties?

If the goal is simply pointing to a cluster, choosing a bucket, and accessing repositories, the shorter way is usually:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET}"
~~~

In that case, you may not need a `CouchbaseJavaConfig` class. If you switch to Java config, do so intentionally and verify which beans and properties are actually active.

## 9. Customizing the SDK, Timeouts, and TLS

`AbstractCouchbaseConfiguration` sits on the Spring Data infrastructure layer, yet still relies on the **Couchbase Java SDK** to connect to the cluster. Common deeper customization needs include:

- Connection strings with multiple seed nodes, or TLS connections using `couchbases://`.
- Loading trust material when using an internal CA and verifying the server hostname.
- Tuning connection, KV, or Query timeouts based on measured metrics.
- Observing bootstrap, topology, and Data/Query/Index service behavior.
- Customizing codecs, converters, or mapping beans in specialized scenarios.

Basic configuration can use a TLS connection string:

~~~yaml
app:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbases://cb.example.internal}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
    bucket-name: inventory
~~~

The `couchbases://` prefix does not fix certificate issues on its own. When TLS errors occur, check DNS, hostname, trusted CA chain, network policy, and guidance from your Couchbase Server/Capella environment. Do not disable certificate verification in production.

APIs/hooks to customize `ClusterEnvironment` depend on the SDK and Spring Data versions. When adding Java-based timeout or trust customization, use the official extension points of **your exact version** and avoid registering a second `Cluster` or `ClusterEnvironment` out of sync with Spring Data's client factory.

## 10. What About Reactive Applications?

Reactive applications use interfaces like `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`, combined with Reactor `Mono`/`Flux`. Cluster connection, username/password, and bucket retain the same meaning.

For reactive repositories, switch the repository-enabling mechanism to the appropriate annotation in the corresponding configuration:

~~~java
import org.springframework.data.couchbase.repository.config.EnableReactiveCouchbaseRepositories;

// Placed on the configuration class used for reactive:
// @EnableReactiveCouchbaseRepositories(
//     basePackageClasses = ReactiveProductRepository.class
// )
~~~

Example interface:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<ProductDocument, String> {

    Mono<ProductDocument> findByName(String name);
}
~~~

The annotation snippet above illustrates **switching the repository type to scan** when moving from synchronous to reactive; it does not require creating a second `AbstractCouchbaseConfiguration` class in the same context. Use the corresponding reactive starter and avoid calling `block()` on WebFlux request threads.

`findByName` is an attribute-based query, typically requiring SQL++ and an index on the target collection; switching to reactive does not bypass Query service and index requirements. Example:

~~~sql
CREATE INDEX ix_products_name
ON `inventory`.`catalog`.`products`(`name`);
~~~

For logic needing read-after-write consistency, understand the difference between KV reads by ID and SQL++ index scans, along with scan consistency options. That is a query and API layer decision, not part of the four basic connection methods.

## 11. Common Java Configuration Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Class fails to compile due to missing method | Required getter name/signature not implemented accurately | Compare against `AbstractCouchbaseConfiguration` API; especially `getUserName()` |
| `CouchbaseSettings` bean not found | `@ConfigurationProperties` not registered | Add `@EnableConfigurationProperties` or scan config properties in the right scope |
| Repository bean missing | Wrong package in `@EnableCouchbaseRepositories` | Check `basePackageClasses` and actual packages |
| Unexpected entity mapping | Domain outside mapping scan | Check `getMappingBasePackage()`, annotations, and entity types |
| Duplicate bean or initialization conflict | Multiple configs registering infrastructure, or conflicting custom bean | Establish one configuration strategy and inspect bean definitions |
| Changed `spring.data.couchbase.bucket-name` but app still uses old bucket | Getter reads `app.couchbase.bucket-name` | Check the source returned by `getBucketName()` |
| Bootstrap / TLS timeout | Wrong connection string, DNS, network, certificate, or topology | Test directly from the runtime environment |
| Authentication failed | Missing secret, wrong username/password, or invalid user | Check environment and RBAC permissions without printing passwords |
| KV operation fails despite beans being created | Missing bucket/scope/collection or insufficient RBAC | Check keyspace and Data service permissions |
| `findById` works, `findByName` fails | Missing Query service, index, or query permission | Check SQL++ index on `inventory.catalog.products` |

**Note on error timing:** some SDK components initialize lazily on demand. Thus "Spring context started successfully" does not prove the application can read/write the intended collection. Execute at least one KV command against the target resource.

## 12. Verifying with Real Operations

A simple local connection check is calling the repository with an ID expected not to exist. This command requires no sample data and usually goes through the **Key-Value API**, separating connection/bucket errors from SQL++/index errors.

~~~java
package com.example.inventory.config;

import com.example.inventory.repository.ProductRepository;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class LocalCouchbaseProbeConfig {

    @Bean
    ApplicationRunner verifyCouchbaseKv(ProductRepository repository) {
        return args -> {
            // Optional.empty() is the expected valid result for a non-existent ID.
            repository.findById("probe::missing");
            System.out.println("Couchbase KV probe completed");
        };
    }
}
~~~

This is an illustrative local check, not a complete production health check. If the operation throws an exception, read the message to isolate the layer: bootstrap, authentication, opening the bucket, collection permissions, or the path to the Data service.

Once KV works, continue verifying property-based repository queries (if any) after creating the appropriate SQL++ index. Do not use `findAll()` as the sole connectivity test, because it may depend on the Query service/indexes and mislead you into thinking the failure is a connection error.

### Pre-Deployment Checklist

1. **Configuration:** `app.couchbase.*` binds properly, with no conflicting property sources or local fallbacks leaking into production.
2. **Beans:** only one primary infrastructure config for the target cluster/bucket; repositories and entities are scanned properly.
3. **Couchbase:** cluster, bucket, scope, and collection already exist; the account has least-privilege permissions.
4. **Security:** secrets come from runtime, and TLS and certificates are verified when required by the environment.
5. **Execution:** KV reads/writes succeed on the right collection; SQL++ queries run with appropriate indexes.
6. **Operations:** logs do not expose passwords, timeouts and latencies are measured per operation, and monitoring and error handling for connection failures are in place.

## 13. Scenario Exercise

An order service already uses `AbstractCouchbaseConfiguration`, yet after switching to the production cluster, `save` operations write to the wrong bucket. The operations team checks the YAML and sees both:

~~~yaml
spring:
  data:
    couchbase:
      bucket-name: orders_prod

app:
  couchbase:
    bucket-name: orders_local
~~~

In the Java config, `getBucketName()` returns `settings.bucketName()`, and `settings` is bound from `app.couchbase`.

**Question:** why wasn't changing `spring.data.couchbase.bucket-name` enough? What needs to change to avoid repeating the mistake?

**Analysis:** the Java config class uses the `app.couchbase` namespace, so the default bucket returned by the getter remains `orders_local`. You need to unify the configuration source for the current environment, fix the value bound from `app.couchbase.bucket-name` or intentionally change the configuration strategy. Then verify the target cluster, target bucket, RBAC permissions, and real KV operations, while removing duplicate/misleading settings.

Another scenario: `findById` returns the entity, but `findByName` throws a SQL++ error. This is usually not a `getConnectionString()` or `getBucketName()` error if both operations target the same keyspace; inspect the Query service, indexes, permissions, and scan consistency.

## 14. Summary

`AbstractCouchbaseConfiguration` enables **explicit Java configuration** for Spring Data Couchbase. The four methods `getConnectionString()`, `getUserName()`, `getPassword()`, and `getBucketName()` determine how to connect to the cluster and the default bucket; `@EnableCouchbaseRepositories` and mapping mechanisms define the repository and entity layers.

Treat this configuration class as part of data-layer design: keep secrets out of source code, unify property sources, control scan scopes, and avoid duplicate bean definitions. Once connected, decisions about scope/collection, SQL++ indexes, TTL, CAS, transactions, and reactive APIs continue to govern system performance, consistency, and operability.
