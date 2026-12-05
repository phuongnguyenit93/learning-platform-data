# Distinguishing `spring.couchbase` and `spring.data.couchbase` Property Groups

## 1. Why Distinguish the Two Property Groups?

When using **Spring Data Couchbase** in a Spring Boot application, developers often encounter two configuration branches with similar names:

- `spring.couchbase.*`
- `spring.data.couchbase.*`

Both serve Couchbase access, yet they answer **two different kinds of questions**. Putting a property in the wrong place can make the application use the wrong cluster or bucket, or prevent the configuration value from binding as expected.

In the **SPRING_DATA_COUCHBASE** module, the data access layer consists of the Couchbase SDK, document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. Splitting the configuration properly is foundational before studying buckets/scopes/collections, indexes, TTL, CAS, transactions, or reactive APIs.

After this lesson, you can identify which group a property belongs to, explain how configuration flows to beans, read mixed YAML files, detect misplaced properties, and diagnose errors at the right layer.

> **Key point:** `spring.couchbase.*` describes **connecting to the cluster via the Couchbase SDK**; `spring.data.couchbase.*` describes **how the Spring Data Couchbase layer uses that connection**, most notably the default bucket.

The examples focus on Spring Boot **3.x**, with Spring Data Couchbase / Couchbase Java SDK versions managed by Spring Boot. Advanced properties may differ across major versions; always consult the configuration metadata of the exact version in use.

## 2. The SDK and Spring Data Boundary

Couchbase organizes resources hierarchically:

~~~text
Couchbase Cluster
├── Node / Service (Data, Query, Index, ...)
├── Bucket: inventory
│   ├── Scope: sales
│   │   └── Collection: products
│   └── Scope: _default
│       └── Collection: _default
└── Bucket: analytics
    └── ...
~~~

An application has two distinct responsibilities:

1. **Cluster connection.** The SDK needs the bootstrap address, username/password, protocol/TLS, and network/timeout options. This is the responsibility of `spring.couchbase.*`.
2. **Document mapping and access.** Spring Data needs the default bucket to build the data access layer; repositories and templates use mapping to target scopes/collections. This is primarily the responsibility of `spring.data.couchbase.*` combined with Spring Data annotations or configuration.

~~~mermaid
flowchart TD
    C["spring.couchbase.*"] --> SDK["Couchbase SDK<br/>Cluster / connection environment"]
    D["spring.data.couchbase.*"] --> DATA["Spring Data Couchbase<br/>Default bucket / mapping"]
    SDK --> DATA
    E["@Document, @Scope, @Collection"] --> DATA
    DATA --> API["CouchbaseRepository<br/>CouchbaseTemplate"]
    API --> KEYSPACE["Bucket → Scope → Collection"]
~~~

**Note:** Spring Boot provides auto-configuration for these components when the appropriate starter is on the classpath and no manual configuration overrides it. Declaring properties **does not create** clusters, buckets, scopes, collections, indexes, or users on Couchbase Server.

## 3. Side-by-Side Comparison Table

| Criterion | `spring.couchbase.*` | `spring.data.couchbase.*` |
| --- | --- | --- |
| Primary layer | Couchbase Java SDK connection/setup | Spring Data Couchbase infrastructure |
| Question | "Which **cluster** to connect to, with which identity?" | "Which **bucket** does Spring Data use and how does it manage data access?" |
| Typical properties | `connection-string`, `username`, `password` | `bucket-name` |
| Main impact | Bootstrap, authentication, TLS, timeouts, and client environment | Bucket selected by the default client factory/template/repository |
| Relationship to entities | Does not yet decide which collection a document belongs to | Default bucket combined with entity mapping |
| Common error types | DNS, connectivity, TLS, authentication, timeouts | Wrong bucket, missing bucket permissions, or wrong keyspace selected |
| When the app moves clusters | Usually must be updated | Only updated if the bucket name on the new cluster changes |
| When only changing buckets on the same cluster | Can remain unchanged | Change `bucket-name` and verify permissions |

Do not assume everything containing "Couchbase" belongs under the same prefix. **The full property name is part of the configuration contract**; for example, `spring.couchbase.bucket-name` and `spring.data.couchbase.connection-string` are not valid equivalent ways to write those properties.

## 4. The `spring.couchbase.*` Group: Configuring the SDK Cluster Connection

### 4.1. Core Properties

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
~~~

| Property | Meaning | Examples / Notes |
| --- | --- | --- |
| `spring.couchbase.connection-string` | Seed addresses for the Couchbase SDK to bootstrap the cluster | `couchbase://127.0.0.1`, `couchbases://cb.example.internal` |
| `spring.couchbase.username` | Username for authenticating with Couchbase | Application account granted RBAC permissions |
| `spring.couchbase.password` | Password accompanying the username | Retrieved from environment variables or a secret manager |
| `spring.couchbase.env.*` | SDK environment options supported by Spring Boot | Timeouts and connection adjustments depending on version |

In the example, `CB_CONNECTION_STRING`, `CB_USERNAME`, and `CB_PASSWORD` are **application-defined environment variables**, substituted via Spring placeholder syntax. They are not predefined Spring Boot property names.

**The connection string does not contain the bucket name as a path.** The bucket name belongs to the Spring Data layer and must be declared separately.

### 4.2. Connection Protocol and TLS

~~~text
# Local development cluster, without TLS
couchbase://127.0.0.1

# Multiple seed nodes in a private network
couchbase://cb-1.internal,cb-2.internal

# TLS
couchbases://cb.example.internal
~~~

`couchbase://` and `couchbases://` represent two bootstrap modes with different security requirements. When connecting to a TLS-enabled cluster, besides the right prefix, ensure the hostname, trusted certificates, and network policies allow the connection. For managed clusters such as Couchbase Capella, use the connection string and the networking/certificate guidance provided for that specific cluster.

The SDK fetches topology after connecting to a seed node; one reachable seed **does not guarantee** all nodes/services needed by the SDK are reachable. Errors such as bootstrap timeouts, DNS failures, or TLS errors should be investigated at the connection layer before modifying entities, repositories, or SQL++ indexes.

### 4.3. Timeout Properties Are Connection Configuration, Not Mapping Configuration

In supporting Boot 3.x versions, client timeouts can be configured under the environment group, for example:

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        connect: 10s
        query: 20s
~~~

The `10s` and `20s` syntax represents duration values bound to `Duration`. This only illustrates **the property group**; verify exact property names and defaults in the Boot version actually used. Do not unconditionally raise timeouts to mask network errors, missing secondary indexes, or unoptimized queries.

### 4.4. What This Group Does Not Determine

Even when connection and authentication succeed, properties under `spring.couchbase.*` by themselves **do not determine**:

- The default bucket for Spring Data repositories.
- The scope/collection used for each entity.
- Primary/secondary indexes for SQL++.
- Per-document TTL or CAS policies.
- Synchronous or reactive choices at the service layer.

Those concerns are addressed by the other configuration group, annotations, APIs, and appropriate data design.

## 5. The `spring.data.couchbase.*` Group: Data Layer Configuration

### 5.1. Selecting the Default Bucket

The most common and important property:

~~~yaml
spring:
  data:
    couchbase:
      bucket-name: inventory
~~~

`spring.data.couchbase.bucket-name` tells the Spring Data infrastructure that default operations will use the `inventory` bucket on the cluster to which the SDK has connected.

It **does not auto-create the bucket**; Couchbase Server must already have a bucket with that name, and the account needs appropriate permissions. A bucket name can be identical across different clusters while still referring to two distinct datasets. Therefore, when switching environments, check both the **cluster address** and the **bucket**.

### 5.2. Scope and Collection Are Not in `bucket-name`

Suppose bucket `inventory` has scope `catalog` and collection `products`. An entity can be mapped as:

~~~java
import org.springframework.data.annotation.Id;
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

    protected ProductDocument() {}

    public ProductDocument(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() { return id; }
    public String getName() { return name; }
}
~~~

When a `CouchbaseRepository<ProductDocument, String>` saves an object, three layers determine the write destination:

| Layer | Configuration Source | Result |
| --- | --- | --- |
| Cluster | `spring.couchbase.connection-string` | Connected cluster |
| Bucket | `spring.data.couchbase.bucket-name` | `inventory` |
| Scope + Collection | `@Scope` + `@Collection` | `catalog.products` |

Thus the full keyspace is `inventory.catalog.products`. If scope/collection are omitted, understand Spring Data's default mechanism and the corresponding `_default` collections in Couchbase.

**Do not invent hypothetical properties** like `spring.data.couchbase.collection-name` expecting all entities to route to that collection automatically. Collections are usually selected via mapping annotations or specialized APIs/configs; check official property metadata before adding new names to YAML.

### 5.3. Two Property Groups Do Not Replace Data Logic

With a repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
~~~

Operations by ID such as `findById` generally use the Key-Value API. When adding property-based queries that use SQL++, the application needs the Query service, permissions, and suitable indexes on the collection. Setting `bucket-name` does not create indexes.

For example, if you design a query based on the `name` field, the sample index must be placed on the **exact keyspace**:

~~~sql
CREATE INDEX ix_products_name
ON `inventory`.`catalog`.`products`(`name`);
~~~

Requirements for TTL, CAS/optimistic locking, transactions, and scan consistency belong to API choices, annotations, Spring Data/SDK configuration, or business implementation; they cannot be solved by changing the prefix group of connection properties.

## 6. Combining Both Groups in a Complete Configuration File

An example `application.yml` for a product management application:

~~~yaml
spring:
  application:
    name: inventory-service

  # Branch A: connect to the cluster using the Couchbase SDK
  couchbase:
    connection-string: "${CB_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"

  # Branch B: default bucket at the Spring Data layer
  data:
    couchbase:
      bucket-name: "${CB_BUCKET:inventory}"
~~~

Startup and access flow:

~~~mermaid
sequenceDiagram
    participant APP as Spring Boot
    participant SDK as Couchbase SDK
    participant DATA as Spring Data Couchbase
    participant DB as Couchbase Cluster

    APP->>SDK: Bind spring.couchbase.*
    SDK->>DB: Bootstrap / authentication
    APP->>DATA: Bind spring.data.couchbase.*
    DATA->>DATA: Configure bucket and entity mapping
    APP->>DATA: Repository / CouchbaseTemplate
    DATA->>DB: KV or SQL++ to target keyspace
~~~

The diagram shows the logical sequence of responsibilities; it does not imply the application always opens full connections or validates every bucket during bean initialization. Some errors only appear during actual I/O operations.

### Related Gradle/Maven Patterns

For auto-configuration to provide the required beans, synchronous Spring Boot applications usually use the dependency:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
}
~~~

The reactive model can use `spring-boot-starter-data-couchbase-reactive`. **The choice of starter determines the API/repository type the application uses**; the core connection property groups still split as shown above. Avoid manually configuring core beans unless specifically needed, since custom beans can alter auto-configuration conditions.

## 7. Prefix Misplacement Mistakes and How to Fix Them

The YAML snippets below illustrate common mistakes.

### Mistake A: Placing `bucket-name` Under the Cluster Connection Group

~~~yaml
# WRONG
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
    username: app
    password: "${CB_PASSWORD}"
    bucket-name: inventory
~~~

**Fix:**

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
    username: app
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: inventory
~~~

If the misplaced setting is ignored by the binder, the application might not clearly report "unknown property" and instead fail later due to missing the right bucket. Do not treat successful YAML parsing as proof that a property took effect.

### Mistake B: Placing `connection-string` Under the Spring Data Branch

~~~yaml
# WRONG
spring:
  data:
    couchbase:
      connection-string: couchbase://cb.example.internal
      bucket-name: inventory
~~~

`connection-string` belongs at `spring.couchbase.connection-string`. When the cluster property is missing or misplaced, the application may fall back to another default configuration or fail initialization, depending on the version and remaining configuration sources. Therefore, always verify **effective values** rather than inferring from the placement of a single YAML line.

### Mistake C: Treating the Bucket as a Database in the URL

~~~text
# Not used to select a bucket in Spring Data Couchbase
couchbase://cb.example.internal/inventory
~~~

Use:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://cb.example.internal
  data:
    couchbase:
      bucket-name: inventory
~~~

### Mistake D: Switching Clusters but Forgetting to Check the Bucket

A local application points to `couchbase://127.0.0.1` with bucket `inventory`. When moving to a production cluster, a developer updates only the connection string without verifying that the bucket exists on the new cluster. As a result, cluster bootstrap may succeed, yet KV commands fail because the bucket is missing, permissions are wrong, or the scope/collection has not been provisioned.

These errors are not fixed by adding `@Document`, changing indexes, or increasing timeouts. Check each layer in order.

## 8. Environment Variables and Spring Profiles: The Same Property Contract

Often local, staging, and production share the same codebase but use different clusters/buckets. The two-group property structure remains unchanged.

`application.yml` stores shared settings:

~~~yaml
spring:
  couchbase:
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
~~~

`application-local.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
  data:
    couchbase:
      bucket-name: inventory_local
~~~

`application-prod.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_PROD_CONNECTION_STRING}"
  data:
    couchbase:
      bucket-name: "${CB_PROD_BUCKET}"
~~~

With the `prod` profile, Spring Boot uses the cluster branch to connect to the production cluster and the data branch for the production bucket. Username/password come from secrets/environment variables per deployment policy.

**The two configuration layers are independent yet must be compatible:** you can use the same connection string while choosing two different buckets if the account has permissions; you can also keep the same bucket name while moving to a different cluster. You cannot infer the right bucket solely from the cluster address, nor the right cluster solely from the bucket name.

### Precedence Order and Relaxed Binding

Spring Boot has multiple property sources (YAML files, environment variables, command-line args, etc.) with a defined precedence order. Hence the final value can differ from the example in the file, especially when production supplies overriding environment variables.

When using environment variables **via placeholders** like `"${CB_BUCKET}"`, Spring reads the exact variable name specified. If using **environment variables to bind properties directly**, follow Spring Boot's name-mapping rules (replace dots with underscores, remove hyphens, uppercase). Direct normalized example:

~~~text
SPRING_COUCHBASE_CONNECTIONSTRING=couchbases://cb.example.internal
SPRING_COUCHBASE_USERNAME=app_reader
SPRING_COUCHBASE_PASSWORD=<secret from runtime>
SPRING_DATA_COUCHBASE_BUCKETNAME=inventory
~~~

Do not automatically assume `SPRING_DATA_COUCHBASE_BUCKET_NAME` is equivalent to `SPRING_DATA_COUCHBASE_BUCKETNAME` across every binding mechanism/version; if you want an arbitrary variable name, reference it explicitly via a placeholder. Inspect effective configuration **without printing passwords** to logs.

## 9. Layered Diagnostic Approach

When troubleshooting, start from the symptom and tie it to the relevant property group:

| Symptom | Group to Check First | Specific Checks |
| --- | --- | --- |
| Cannot resolve hostname | `spring.couchbase.*` | Connection string, DNS in runtime |
| Bootstrap/connect timeout | `spring.couchbase.*` | Seed nodes, topology, network, TLS, timeouts |
| Authentication failed | `spring.couchbase.*` | Username/password and injected secrets |
| Cluster connects, cannot open bucket | `spring.data.couchbase.*` then RBAC | `bucket-name`, bucket existence, account permissions |
| ID read succeeds, data in wrong collection | Entity mapping | `@Scope`, `@Collection`, and selected bucket |
| `findById` works, search query fails | Query/Index and permissions | SQL++, index on right collection, Query service |
| Repository not created | Starter/auto-configuration/scan | Dependencies, package scan, custom bean overrides |
| Staging points to local data | Both groups and configuration sources | Active profile, env overrides, effective values |
| SQL++ read-after-write misses new data | Query consistency | Choose appropriate scan consistency, distinguish KV and Query |

An effective smoke test sequence:

1. **Verify effective properties:** environment/profile, connection string (with sensitive details masked), username, and bucket name.
2. **Verify the cluster:** DNS, networking, TLS, and authentication using the right account.
3. **Verify the keyspace:** bucket/scope/collection exist; the account has required read/write permissions.
4. **Test a KV operation by ID:** use repository `findById` on an entity mapped to the target collection. If it returns `Optional.empty()` without an exception, the KV read path to the collection is working.
5. **Test SQL++ queries:** only after the KV step, verify the Query service, indexes, and query permissions on the right keyspace.
6. **Check operational aspects:** latency, timeouts, error metrics, least-privilege permissions, and ensure secrets are not exposed.

One layer's auto-configuration succeeding does not guarantee the underlying layer works completely. Depending on initialization behavior, some connection or bucket permission errors only surface on the first I/O.

## 10. Practice Exercise: Two Services on the Same Cluster

An organization has a cluster `couchbases://cb.example.internal` containing two buckets:

- `inventory` for product management.
- `orders` for orders.

Both applications use the same cluster address, though their accounts may differ to restrict permissions.

**Inventory service:**

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${INVENTORY_USERNAME}"
    password: "${INVENTORY_PASSWORD}"
  data:
    couchbase:
      bucket-name: inventory
~~~

**Order service:**

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${ORDERS_USERNAME}"
    password: "${ORDERS_PASSWORD}"
  data:
    couchbase:
      bucket-name: orders
~~~

Answer for yourself:

1. Why can two applications share the same `spring.couchbase.connection-string` while having different `spring.data.couchbase.bucket-name` values?
2. If the `orders` bucket moves to a different cluster, which values must be re-checked?
3. Why is an index error in `orders.commerce.order_items` not necessarily a cluster connection error?
4. What happens if a developer mistakenly treats `spring.couchbase.bucket-name: orders` as a valid bucket configuration?

**Guided answer:** the two configuration groups belong to two layers; the connection string identifies the cluster, while the bucket name identifies the default bucket inside that cluster. When moving a bucket, you must verify the new cluster, bucket name, permissions, scope/collection, indexes, and security configuration. Query service/index errors belong to the query stage, whereas a bucket property placed under the wrong prefix may not be bound by Spring Boot as intended.

## 11. Takeaways for Correct Implementation

When reading a Spring Boot YAML integrating Couchbase, read it in order:

- **`spring.couchbase.*`:** where is the cluster, who is logging in, how does it connect over network/TLS?
- **`spring.data.couchbase.*`:** what is the default bucket?
- **Mapping and API:** which scope/collection does the entity belong to, does the repository/`CouchbaseTemplate` access via KV or SQL++, and what indexes/consistency are needed?

Clearly distinguishing these two property groups keeps the Spring Data Couchbase layer predictable and prevents confusing configuration issues with document mapping, TTL, CAS, transactions, or reactive API issues. From there, you can verify and optimize each layer without changing the wrong component.
