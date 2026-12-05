# Selecting the Default Scope in Spring Data Couchbase Configuration

In **Spring Data Couchbase**, an application can use Couchbase's `_default` scope or choose a domain scope, such as `commerce`, as the **default scope at the application configuration level**. This decision directly affects where repositories and `CouchbaseTemplate` read and write documents when an operation does not explicitly specify a separate scope.

A key distinction to make right from the start: **Couchbase Server's `_default` scope** is a specifically named resource inside a bucket; whereas the **default scope in Spring Data configuration** is the value chosen by the application to use whenever an operation has not declared another scope. The application's configured value can be `_default` or a custom scope.

This lesson explains how to configure, override, and verify that selection, as part of the *Scopes and Collections* chapter of the `SPRING_DATA_COUCHBASE` module. This knowledge also helps prevent errors when using repositories, `CouchbaseTemplate`, SQL++, reactive APIs, indexes, and access permissions.

## 1. Understanding the Two Meanings of "Default"

Suppose the `shop` bucket has the following structure:

```text
shop
├── _default                  # default scope pre-created by Couchbase
│   ├── _default              # default collection inside the _default scope
│   └── audit                 # custom collection added inside the _default scope
└── commerce                  # application/administrator-created scope
    ├── orders                # application/administrator-created collection
    └── customers             # application/administrator-created collection
```

A document always belongs to **one bucket, one scope, and one collection**. For example, `shop.commerce.orders` and `shop._default._default` are two different storage locations. The key `order::1001` can appear in both without representing the same document.

| Concept | Meaning | Example |
| --- | --- | --- |
| Default scope of **Couchbase Server** | The system scope named `_default` in every bucket. | `shop._default` |
| Default scope of the **Spring Data application** | The scope configured as the baseline choice when no higher-precedence specification exists. | `commerce` |
| Default collection of **Couchbase Server** | The `_default` collection, existing only inside the `_default` scope. | `shop._default._default` |
| Domain collection | A collection created specifically to store a particular type of data. | `shop.commerce.orders` |

**Crucial rule:** A custom scope such as `commerce` **does not have a `_default` collection**, and you cannot create that reserved collection inside a custom scope. Under the model supported by Spring Data Couchbase, there are three valid pairs:

1. `_default` scope + `_default` collection.
2. `_default` scope + custom collection, e.g., `audit`.
3. Custom scope + custom collection, e.g., `commerce.orders`.

Therefore, when switching the application's default scope from `_default` to `commerce`, **you must specify the target collection** for the documents to be saved. Setting `scope-name: commerce` without an appropriate collection mapping can cause operations to target a nonexistent scope/collection combination.

## 2. Selecting the Default Scope via Spring Boot's application.yml

In a Spring Boot project using Spring Data Couchbase, a typical configuration includes cluster connection details, bucket, and scope:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}

  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce
```

Meaning of each setting:

- `spring.couchbase.connection-string`: connection address to the Couchbase cluster.
- `spring.couchbase.username` and `spring.couchbase.password`: authentication credentials; for example, provided via environment variables—never store real passwords in source code.
- `spring.data.couchbase.bucket-name`: the bucket used by Spring Data, `shop` in this case.
- `spring.data.couchbase.scope-name`: **Spring Data's default** scope, `commerce` in this case.

In Spring Boot versions supporting these properties, the equivalent configuration in `application.properties` is:

```properties
spring.couchbase.connection-string=couchbase://localhost
spring.couchbase.username=${COUCHBASE_USERNAME}
spring.couchbase.password=${COUCHBASE_PASSWORD}
spring.data.couchbase.bucket-name=shop
spring.data.couchbase.scope-name=commerce
```

### When You Want to Use the `_default` Scope

Usually, you simply **omit** `spring.data.couchbase.scope-name`:

```yaml
spring:
  data:
    couchbase:
      bucket-name: shop
      # scope-name omitted -> uses the _default scope
```

There is no need to set the value to an empty string or assume a default collection name inside a domain scope. The default implementation of `AbstractCouchbaseConfiguration.getScopeName()` returns `null`, indicating that the default scope is used.

**Note:** The syntax examples are based on modern Spring Boot 3.x/Spring Data Couchbase configuration mechanisms. When using a specific version, check the property list for that exact version and verify whether any custom Java configuration overrides auto-configuration.

## 3. Selecting the Default Scope via Java Configuration

A project that does not use Spring Boot auto-configuration, or actively manages Spring Data Couchbase via Java, can extend `AbstractCouchbaseConfiguration` and override `getScopeName()`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;

@Configuration
public class CouchbaseDataConfig extends AbstractCouchbaseConfiguration {

    @Override
    public String getConnectionString() {
        return "couchbase://localhost";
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
        return "shop";
    }

    @Override
    protected String getScopeName() {
        return "commerce";
    }
}
```

The `getScopeName()` method can read its value from environment configuration rather than hardcoding `commerce`. If you want to use the `_default` scope, you can omit overriding this method or have it return `null` per Spring Data's contract.

Choose **one primary configuration management approach** for the application: if the project declares Couchbase beans and configuration in Java, verify that this mechanism is the active configuration source. Do not assume that values in `application.yml` will override every custom Java bean created by the application.

## 4. Combining the Default Scope with Collection Mapping

Selecting the default scope is **not equivalent** to selecting the default collection. With `bucket-name: shop` and `scope-name: commerce` configured, the entity needs to know its target domain collection.

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;

    // Constructors and getters/setters omitted.
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Assuming no other overrides exist:

- Bucket comes from configuration: `shop`.
- Scope comes from configuration: `commerce`.
- Collection comes from `@Collection("orders")`: `orders`.
- Data storage path for the entity: **`shop.commerce.orders`**.

Calls to `orderRepository.save(order)` and `orderRepository.findById(id)` will operate on that collection, provided the schema/entity and repository configuration are valid.

### Declaring Both Scope and Collection Directly on the Entity

If you want the entity to fully express its storage target on its own, you can use:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;

    // Constructors and getters/setters omitted.
}
```

Here, when no higher-precedence override is present, the entity's `@Scope("commerce")` annotation is used instead of the baseline scope from configuration.

Explicit declarations are often helpful when an application works with multiple scopes, though you should also consider entity reusability across different environments. Avoid placing multiple conflicting declarations simultaneously without clear intent.

### Setting Scope/Collection on the Repository

Spring Data Couchbase also supports specifying the scope and collection at the repository interface level:

```java
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

When repository and entity annotations differ, repository annotations take higher precedence for operations invoked through that repository. This rule supports selecting scope per access path, though it should be applied consistently to minimize surprises during maintenance.

## 5. Precedence Rules When Scope Is Declared in Multiple Places

An application can declare a scope in baseline configuration, on an entity, on a repository, or directly on a `CouchbaseTemplate` operation. Spring Data Couchbase documentation defines the precedence order from **highest to lowest**:

| Order | Scope/Collection Selection Mechanism | When It Is Useful |
| --- | --- | --- |
| 1 | Fluent API `inScope()` / `inCollection()` on a template operation. | One-off read/write to an explicitly chosen location. |
| 2 | `withScope()` / `withCollection()` on objects supporting scope switching, such as repositories via `DynamicProxyable`. | Selecting scope dynamically by processing context. |
| 3 | Annotation on a repository method. | Adjusting a specific method. |
| 4 | Annotation on a repository interface. | Using the same target for a repository. |
| 5 | Annotation on an entity. | Centralizing mapping on the document type. |
| 6 | Scope from global configuration. | Baseline value for operations that do not specify another scope. |

For example, if global configuration sets `commerce` but an entity declares `@Scope("_default")` and `@Collection("audit")`, operations matching that entity mapping will select `shop._default.audit` when no other override exists.

With a template, you can specify the query target inline:

```java
List<OrderDocument> orders = couchbaseTemplate
        .findByQuery(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .all();
```

In the example above, `inScope("commerce")` and `inCollection("orders")` are direct choices for that operation, not a change to the application-wide default configuration.

**The right way to reason about it:** Determine the **final scope and collection of each operation** by checking the baseline configuration first and then evaluating higher-precedence mechanisms in order; do not look at a single YAML property and conclude that every repository uses the same scope.

## 6. Combining with Development, Test, and Production Environments

You can use the same build artifact while configuring different scopes across environments.

```yaml
# application-dev.yml
spring:
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce_dev
```

```yaml
# application-prod.yml
spring:
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce
```

When using this approach, the collections mapped on entities/repositories (such as `orders` and `customers`) must exist in **both scopes**. Likewise, indexes and permissions must be prepared separately for each keyspace.

Illustrative table:

| Profile | Configured Scope | `@Collection("orders")` Annotation | Actual Target |
| --- | --- | --- | --- |
| `dev` | `commerce_dev` | `orders` | `shop.commerce_dev.orders` |
| `prod` | `commerce` | `orders` | `shop.commerce.orders` |

If an entity hardcodes `@Scope("commerce")`, the `commerce_dev` setting in the dev profile may **not be used** for that entity because the annotation takes precedence over baseline configuration. This is why you need a clear strategy:

- **Environment-based scope:** Set the scope in YAML/profiles; place only `@Collection` on the entity where appropriate.
- **Domain-fixed scope:** Declare `@Scope` alongside `@Collection` on the entity or repository; override the scope purposefully via configuration or API when needed.

Do not commit real production passwords or accounts into profiles. Use environment variables or a secrets manager according to your team's deployment workflow.

## 7. How Does the Default Scope Affect SQL++ and the SDK?

### SQL++ Must Point to the Right Keyspace

When querying the domain collection `shop.commerce.orders`, an explicit SQL++ statement looks like:

```sql
SELECT META(o).id AS documentId,
       o.customerId,
       o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

The statement above uses the full `bucket.scope.collection` path; it is easy to verify in Query Workbench, logs, and incident troubleshooting.

If the query relies on a secondary index, the index must exist **on the exact collection**:

```sql
CREATE INDEX ix_orders_status
ON `shop`.`commerce`.`orders`(status);
```

An index on `shop._default._default` does not automatically serve queries on `shop.commerce.orders`.

### Do Not Confuse Spring Data Configuration with the Java SDK Query Context

Example of direct SDK calls:

```java
Bucket bucket = cluster.bucket("shop");
Scope commerce = bucket.scope("commerce");
Collection orders = commerce.collection("orders");

// KV: directly specifies the collection.
JsonObject document = orders.get("order::1001").contentAsObject();

// SQL++ via Scope.query: uses the commerce scope as the query context.
QueryResult result = commerce.query(
    "SELECT o.* FROM `orders` AS o WHERE o.status = 'CONFIRMED'"
);
```

In this example, `Bucket`, `Scope`, `Collection`, `JsonObject`, and `QueryResult` are Couchbase Java SDK types (requiring the corresponding imports). Calling `commerce.query(...)` allows using the relative keyspace `orders` based on the scope's query context.

Conversely, a SQL++ statement executed directly via `cluster.query(...)` should usually specify the full `bucket.scope.collection` or pass an appropriate query context. **`spring.data.couchbase.scope-name` does not automatically alter custom SDK calls written outside Spring Data.**

### Repositories, Templates, and Reactive APIs

- `CouchbaseRepository` uses Spring Data's mapping and scope/collection selection mechanisms.
- `CouchbaseTemplate` can use the baseline values or override them via its fluent API when a task needs a specific scope.
- `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate` use the same data-targeting concepts; choosing reactive mainly affects the asynchronous processing model and does not create scopes/collections automatically.

Choosing a scope also does not automatically alter TTL, CAS, or atomicity rules. Those properties still depend on the operation, collection, server configuration, and API used; changing the scope can cause the application to operate on a different document even with the same key.

## 8. Preparing Resources Before Running the Application

Declaring `scope-name: commerce` or `@Collection("orders")` **does not automatically create** the corresponding resources in Couchbase Server. You must prepare beforehand:

1. Bucket `shop` exists.
2. Scope `commerce` exists.
3. Collection `orders` exists inside `commerce`.
4. The application account has appropriate read/write permissions on the target collection; accounts running SQL++ have query permissions according to specific policies.
5. Indexes for the required SQL++ queries have been created on the exact collection.

An administrator can create resources using the Couchbase UI or the corresponding DDL statements, for example:

```sql
CREATE SCOPE `shop`.`commerce`;

CREATE COLLECTION `shop`.`commerce`.`orders`;
```

Run resource-creation statements **once when needed**, after verifying existence and permissions; these are not statements for the application to execute on every startup. DDL support and required permissions depend on the Couchbase Server version.

When using separate scopes across multiple environments, resources must be created for each environment according to the team's deployment and change-management process.

## 9. Diagnosing Wrong-Scope Errors

| Symptom | Common Cause | How to Resolve |
| --- | --- | --- |
| `findById(id)` returns empty, yet a document with the same key is visible in the Console. | The document resides in a different scope/collection than the target Spring Data is using. | Compare the full `bucket.scope.collection` on both sides. |
| Changing `scope-name` to `commerce` causes a collection-not-found error. | The entity is missing a domain collection mapping, or the collection has not been created in the new scope. | Check `@Collection` mapping and the existence of the scope and collection. |
| Switching profile from `dev` to `prod` still reads data from the old scope. | `@Scope` on the entity/repository or Java configuration has higher precedence than the profile. | Review the precedence order and the actual configuration values loaded. |
| Template queries work, but custom `cluster.query(...)` calls fail. | The two APIs do not share the same query context or keyspace. | Use the full keyspace, or set the SDK query context. |
| KV `get` succeeds, but SQL++ queries report index or permission errors. | Indexes or query permissions on the target collection are incomplete. | Check indexes and permissions on the exact keyspace. |
| New writes succeed, but old documents are not visible. | The storage target was changed without migrating data. | Inventory old data and plan a migration/synchronization process. |

### Quick Check on a Running Application

1. Identify the active Spring Boot profile and the loaded `bucket-name` and `scope-name` values.
2. Check `@Scope` and `@Collection` annotations on entities, repositories, and methods.
3. Verify whether template or repository operations override the scope/collection.
4. Record the expected target, e.g., `shop.commerce.orders`, and compare it with the document location observed in Couchbase.
5. Test a KV operation with a known key and a SQL++ query with the full keyspace; check indexes, permissions, and errors independently.

Do not log passwords, tokens, or sensitive content while diagnosing. Only log the bucket, scope, and collection names along with permitted error details.

## 10. Design Decision Example

**Problem:** An e-commerce service uses a single bucket `shop`. The dev environment uses scope `commerce_dev`, and production uses scope `commerce`. Both environments have `orders` and `customers` collections.

**Appropriate design:**

- Set `spring.data.couchbase.scope-name` per profile.
- Place `@Collection("orders")` on the order entity and `@Collection("customers")` on the customer entity.
- Do not hardcode `@Scope("commerce")` on entities that need to follow the profile.
- Create the corresponding collections, indexes, and permissions in each environment.

With this design, the same order repository operations will target `shop.commerce_dev.orders` in dev and `shop.commerce.orders` in production, **provided no other overrides exist**.

If a repository for reporting on the `reporting` scope is needed later, declare a dedicated scope/collection on that repository or use template operations with explicit scope selection. Avoid changing the baseline scope of the entire application just to serve a special query.

## 11. Self-Check Questions

**Question 1.** Does configuring `spring.data.couchbase.scope-name: commerce` turn `commerce` into Couchbase Server's `_default` scope?

**Answer:** No. `commerce` remains a custom scope; it simply becomes the baseline value used by Spring Data.

**Question 2.** Scope `commerce` is configured, and an entity has only `@Document` with no collection specified. Can we assume data is stored in `commerce._default`?

**Answer:** No. A custom scope does not have a `_default` collection; you must select a valid domain collection or intentionally use the `_default` scope with its corresponding collection.

**Question 3.** The dev profile sets `scope-name: commerce_dev`, while the entity has `@Scope("commerce")` and `@Collection("orders")`. Where does the repository read from by default?

**Answer:** `shop.commerce.orders` (assuming bucket `shop`), because the scope annotation on the entity takes precedence over the baseline configuration, unless overridden elsewhere.

**Question 4.** Does changing `scope-name` migrate existing documents or move indexes to the new scope?

**Answer:** No. You must perform data migration and create separate indexes as needed, while verifying read/write paths and access permissions.

**Question 5.** Does configuring `scope-name` automatically make direct SDK `cluster.query(...)` calls use that scope?

**Answer:** No. Custom SDK queries must specify the keyspace or query context using the SDK's own mechanisms.

## Key Takeaways

**Selecting the default scope in configuration** means choosing the baseline scope for Spring Data Couchbase operations. Spring Boot configuration typically uses `spring.data.couchbase.scope-name`; Java configuration can override `getScopeName()`. Always pair a custom scope with a valid collection and understand the precedence order of annotations and APIs. Changing the scope can cause the same key to be read from an entirely different location, so verify data, indexes, permissions, and environment configuration together.

### References

- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection selection mechanisms, valid pairs, and precedence order.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): Couchbase configuration properties.
- [Spring Data Couchbase — AbstractCouchbaseConfiguration API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/config/AbstractCouchbaseConfiguration.html): contract of the `getScopeName()` method.
