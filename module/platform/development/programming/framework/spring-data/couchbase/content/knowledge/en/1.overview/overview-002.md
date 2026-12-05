# Where Spring Data Couchbase Sits Between Spring Data, Spring Boot, and the Java SDK

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of **Spring Data**, **Spring Data Couchbase**, **Spring Boot**, and the **Couchbase Java SDK**.
- Describe the path of a call from a controller/service, through a repository or template, to Couchbase Server.
- Understand how Spring Boot sets up dependencies, configuration, and bean lifecycles, as well as what it does not do automatically.
- Recognize the difference between **Spring Data entity-based APIs** and **SDK document/key-based APIs**, and choose the right layer for each task.
- Explain why KV access, SQL++ queries, indexes, consistency levels, CAS, TTL, transactions, and reactive flows still must be explicitly designed even when using Spring Data.

> Scope: This lesson explains **the boundaries between technology layers** and how they work together in a Java/Spring application. The examples focus on modern Spring Boot and Spring Data Couchbase; specific method names or configuration properties may vary between versions and should be verified against your project's version set.

## 2. At a Glance: Four Names, Four Roles

Suppose an application has a `CustomerService` class that needs to fetch a profile by ID `customer::c123`. One option is calling `customerRepository.findById(id)`. That simple call actually travels through multiple layers:

~~~mermaid
flowchart TB
    A["Spring Application: Controller / Service"] --> B["Spring Data Couchbase: Repository / Template / Mapping"]
    B --> C["Couchbase Java SDK: Cluster, KV, Query, timeout, retry"]
    C --> D["Couchbase Server: bucket / scope / collection"]
    D --> E["Data Service: read/write by document ID"]
    D --> F["Query Service: execute SQL++"]
    F --> G["Index Service: support attribute-based search"]
    H["Spring Data Commons: interfaces, metadata, mapping conventions"] -.-> B
    I["Spring Boot: starter, auto-configuration, bean lifecycle"] -.-> A
    I -.-> B
    I -.-> C
~~~

Solid lines represent the high-level data call path; dashed lines represent **inherited/configured capabilities**, not network hops. In practice, several steps run within the same JVM process; only communication with Couchbase Server crosses the network.

| Component | Core Role | What Developers Usually See |
| --- | --- | --- |
| **Spring Data** (ecosystem, including Spring Data Commons) | Defines the repository model, abstractions, and shared conventions across database types | `CrudRepository`, `Pageable`, `@Id`, `@Version` |
| **Spring Data Couchbase** | Implements those conventions for Couchbase: JSON mapping, repositories, queries, templates, reactive APIs | `CouchbaseRepository`, `CouchbaseTemplate`, `@Document` |
| **Spring Boot** | Bundles compatible dependencies and auto-configures beans from application properties when conditions match | Starter, `application.yml`, auto-configuration |
| **Couchbase Java SDK** | Native client for talking directly to Couchbase: KV, SQL++, service APIs, and lower-level options | `Cluster`, `Bucket`, `Scope`, `Collection`, `get()`, `query()` |

Couchbase Server sits outside all four layers above. **Without a running server and valid data, a successfully injected repository is not enough for the application to work.**

## 3. Spring Data: Shared Conventions for the Data Access Layer

**Spring Data** is a family of projects that integrate data stores with Spring. Instead of each application redesigning CRUD interfaces, mapping, and query extension mechanisms from scratch, Spring Data provides consistent principles.

### 3.1. What Does Spring Data Commons Define?

Common concepts include:

- **Repository abstraction:** Interfaces representing operations for an aggregate/entity type, such as `CrudRepository<T, ID>`. Each database-specific module supplies its implementation.
- **Entity metadata:** Concepts of ID, version, entity state, and mapping metadata; annotations like `@Id` and `@Version` belong to this shared layer.
- **Query methods:** Conventions for deriving queries from method names like `findByEmail(...)`. Translating that name into database-specific syntax is handled by the respective module.
- **Pagination/sorting and repository utilities:** Familiar API patterns to reduce boilerplate, even though actual execution and limitations depend on the underlying database.

Spring Data **does not mean Spring Data JPA**. JPA targets relational persistence models. Spring Data Couchbase is a separate module applying a similar repository philosophy while working with **JSON documents** and Couchbase capabilities.

For example, the same `findById(id)` call may exist on repositories for multiple databases. The **business intent** is quite similar, but the underlying SQL, JSON, network protocol, transactions, consistency, and indexes are **not the same**.

### 3.2. What Is Not Decided by Spring Data Commons?

Spring Data Commons does not know what your Couchbase bucket is named, which collection a document resides in, whether a SQL++ index exists, or whether the server can serve the query. Nor does it dictate that `save()` will share identical transactional and locking semantics across Couchbase, JPA, MongoDB, or Redis.

**Rule of thumb:** Keep the benefits of a unified API, but when analyzing correctness or performance, always return to **Couchbase's semantics**.

## 4. Spring Data Couchbase: The Couchbase-Specific Implementation

The **Spring Data Couchbase** module connects the abstractions above to the Couchbase Java SDK and document-database characteristics.

Typical capability groups:

1. **Object–document mapping:** Maps Java objects to JSON document contents, handling fields, entity types, converters, and document IDs.
2. **Repository implementation:** Automatically generates implementations for interfaces extending `CouchbaseRepository` or `ReactiveCouchbaseRepository`.
3. **Derived/declared queries:** Translates repository criteria into appropriate queries (typically SQL++ for non-ID predicates).
4. **Template API:** `CouchbaseTemplate` and `ReactiveCouchbaseTemplate` for more programmatic operations when repository methods are not suitable.
5. **Spring integration:** Beans, exception translation, mapping context, callbacks/events, and version management mechanisms depending on supported capabilities.

Crucially, Spring Data Couchbase **does not create a new database on its own**. It uses the SDK to send requests to Couchbase. Accounts, access permissions, server configuration, indexes, buckets/scopes/collections, and operational strategies still must be managed separately.

### 4.1. Entity Mapping Differs from Raw JSON

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Customer {

    @Id
    private String id;

    @Field
    private String fullName;

    @Field
    private String email;

    @Version
    private Long version;

    public Customer() {}

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
~~~

The annotations in this example come from **two different layers**:

| Annotation | Belongs To | Role |
| --- | --- | --- |
| `@Id` | Spring Data Commons | Designates the Java property holding the document key |
| `@Version` | Spring Data Commons | Declares the version property; Spring Data Couchbase uses it to support optimistic locking/CAS |
| `@Document` | Spring Data Couchbase | Marks the class as stored as a Couchbase document |
| `@Field` | Spring Data Couchbase | Customizes/declares property mapping to JSON |

In Couchbase, the **document key lives in metadata**, independent of the JSON body. Spring Data binds `@Id` to that key; you should not assume the body also stores an `id` property. Conversely, `email` and `fullName` are data fields inside the body. The framework may also add type-discriminator metadata when writing entities, so JSON produced by the framework does not necessarily match JSON written manually with the SDK.

`@Version` helps detect cases where two writers modify the same document concurrently; it does not mean the whole application is automatically protected against all conflicts or has multi-document transactions.

### 4.2. What Work Does a Repository Solve?

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
~~~

At the service layer:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Optional<Customer> get(String documentId) {
        return customers.findById(documentId);
    }

    public List<Customer> searchByEmail(String email) {
        return customers.findByEmail(email);
    }
}
~~~

Most service authors only see Java methods:

- `findById("customer::c123")` typically accesses **KV directly by document key**, without needing a secondary index.
- `findByEmail("an@example.com")` does not know the key; Spring Data typically builds a **SQL++ query** from the method name and mapping. The query requires a matching index.
- `save(customer)` combines entity lifecycle handling with a write operation through the SDK. You need to understand insert/update/CAS semantics when preventing overwrites is required.

A very short repository interface **does not mean Couchbase has less work to do**. Performance and consistency still depend on access patterns, indexes, topology, and query options.

### 4.3. Where Does the Template Sit?

`CouchbaseTemplate` also belongs to **Spring Data Couchbase**. It lets code explicitly select operations, mappings, queries, and various options through the module's fluent API.

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerTemplateReader {

    private final CouchbaseTemplate template;

    public CustomerTemplateReader(CouchbaseTemplate template) {
        this.template = template;
    }

    public Customer get(String documentId) {
        return template.findById(Customer.class).one(documentId);
    }
}
~~~

This call goes **through Spring Data mapping**, not directly to the SDK. Repositories define concise domain-level contracts; templates let service code assemble operations programmatically when extra flexibility is needed. Specific overloads and fluent methods must match the Spring Data Couchbase version in use.

## 5. Spring Boot: The Assembler and Configuration Manager

**Spring Boot** streamlines application startup. Given the right dependencies and conditions, auto-configuration can create beans for Couchbase connections, mapping, templates, and repositories so the application layer can use dependency injection.

### 5.1. What Does the Starter Bring Into the Application?

In a Spring Boot project with compatible dependency management:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

The starter pulls in the relevant dependencies, including Spring Data Couchbase and the Couchbase Java SDK. **The starter is not a separate driver**, nor is it the module containing all repository logic. It is a way to aggregate dependencies and activate the corresponding auto-configuration path.

For applications primarily using reactive access, Spring Boot provides a corresponding reactive starter in supported version lines. Your choice of starter and API must align with your Spring Boot/Spring Data versions and web framework.

**Version management:** When using Spring Boot dependency management/BOM, prefer the set of Spring Data, Couchbase SDK, and Reactor libraries tested for compatibility by Boot. Arbitrarily overriding individual versions can trigger runtime class/method errors even if business code compiles cleanly.

### 5.2. Connection Configuration in `application.yml`

Common example with Spring Boot 3.x:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: shop
~~~

Explanation:

- `spring.couchbase.*`: cluster connection details and client authentication credentials.
- `spring.data.couchbase.bucket-name`: default bucket used by Spring Data Couchbase as configured.
- Environment variables avoid embedding real usernames/passwords in a Git repository.
- The `shop` bucket must be created, proper permissions must be granted to the account, and Couchbase services must be reachable from the application.

This example assumes the default scope/collection. If you need to separate `crm.customers` and `sales.orders`, design scope/collection mappings and corresponding access permissions; **do not assume** that every distinct Java entity class automatically lives in its own collection.

### 5.3. How Does Spring Boot Auto-Configuration Work?

Conceptually, the process looks like this:

1. Spring Boot detects the Couchbase/Spring Data Couchbase libraries on the classpath and checks relevant configuration conditions.
2. Boot binds connection properties from `application.yml`/environment variables.
3. The framework prepares beans for the SDK connection and for Spring Data mapping, templates, and repositories.
4. Spring creates an implementation for `CustomerRepository` and injects it into `CustomerService`.
5. When the service executes a call, Spring Data uses the corresponding SDK client to communicate with Couchbase Server.

Exact bean ordering depends on configuration and version; the diagram above illustrates **responsibility relationships**, not an exact execution timeline.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot startup
    participant Config as Auto-configuration
    participant SD as Spring Data Couchbase
    participant SDK as Couchbase Java SDK
    participant DB as Couchbase Server
    App->>Config: Read dependencies and application.yml
    Config->>SDK: Initialize/manage required client
    Config->>SD: Initialize mapping, template, repository
    App->>SD: CustomerRepository.findById(key)
    SD->>SDK: KV operation by ID
    SDK->>DB: Network request
    DB-->>SDK: JSON + metadata
    SDK-->>SD: SDK result
    SD-->>App: Customer entity
~~~

Spring Boot **does not** automatically create data, all required secondary indexes, an optimal document model, or a conflict-handling strategy. A successfully initialized `ApplicationContext` does not prove that SQL++ queries will run fast or that transactions will satisfy business invariants.

When a repository is not detected because it sits outside default package scanning or the application has multiple data sources, explicit repository/bean scanning configuration may be required. Avoid adding configuration annotations arbitrarily before confirming whether the issue is actually auto-configuration or package scanning.

## 6. Couchbase Java SDK: The Direct Server Communication Layer

The **Couchbase Java SDK** is the native client provided by Couchbase for Java applications. When bypassing Spring Data mapping, code can interact directly with the cluster, bucket, collection, documents, or the Query Service.

Typical concepts:

| Java SDK API | Purpose |
| --- | --- |
| `Cluster` | Entry point to Couchbase cluster services |
| `Bucket` | Bucket namespace and related access configuration |
| `Scope` | Group of collections within a bucket |
| `Collection` | KV operations on a set of documents |
| `collection.get(id)` | Read a document by ID |
| `collection.upsert(id, content)` | Write content to an ID; consider overwrite semantics |
| `cluster.query(sql, options)` | Execute SQL++ and pass query options |

Example of **reading JSON directly via the SDK**, reusing the `Cluster` managed by Spring Boot:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.stereotype.Service;

@Service
public class RawCustomerReader {

    private final Cluster cluster;

    public RawCustomerReader(Cluster cluster) {
        this.cluster = cluster;
    }

    public JsonObject getRaw(String documentId) {
        return cluster
                .bucket("shop")
                .defaultCollection()
                .get(documentId)
                .contentAsObject();
    }
}
~~~

This example assumes the document resides in the default collection of the `shop` bucket; if it resides in another scope/collection, use `bucket.scope("crm").collection("customers")`. Injecting `Cluster` shares the Boot-managed connection configuration and lifecycle in a standard setup. Do not call `Cluster.connect(...)` per request, because SDK connections and resources must be reused.

**Difference in return values:** The SDK API returns a `JsonObject` containing JSON content. It does not automatically apply Spring Data's `@Document`, `@Id`, `@Field`, or converter rules. If you want to map JSON into `Customer`, code using the SDK directly must handle mapping itself or delegate to an appropriate mapping layer.

### 6.1. When Do You Need to Drop Down to the SDK?

Consider the SDK when:

- You need specialized KV operations or fine-grained options that the Spring Data abstraction in use does not conveniently expose.
- You need to work with raw JSON/metadata, administrative tooling, or specialized service APIs.
- You need to build a dedicated gateway for documents outside the current entity model.
- You need explicit control over SDK mechanisms such as mutation options, request consistency, or special service APIs after evaluating template/repository APIs.

When using the SDK directly, you take on extra responsibility for mapping, exceptions, timeouts, resources, idempotency, and observability. You can mix repositories and the SDK in one application, but make sure they share **the same collection, ID conventions, version policies, and consistency expectations** to prevent data discrepancies.

## 7. Comparing Three Ways to Read the Same Document

Suppose a document has key `customer::c123` in bucket `shop`, default collection.

~~~mermaid
flowchart LR
    A["Service"] --> B["Repository: findById"]
    A --> C["Template: findById(...).one(...)"]
    A --> D["SDK: collection.get"]
    B --> E["Spring Data mapping"]
    C --> E
    E --> F["SDK KV client"]
    D --> F
    F --> G["Couchbase Data Service"]
~~~

| Criterion | Repository | CouchbaseTemplate | Direct Java SDK |
| --- | --- | --- | --- |
| Typical return type | Java entity | Java entity via mapping | SDK result, JSON, and metadata |
| Business code verbosity | Most concise for CRUD/derived queries | More explicit control over operations/queries | Lowest abstraction, most detail |
| `@Document`, `@Id` mapping | Yes | Yes | Not automatic |
| Specialized option customization | Via supported methods/annotations/APIs | Via supported template APIs | Via direct SDK capabilities |
| Best suited for | CRUD and clear domain queries | Flexible queries or operations needing extra control | Low-level features, raw JSON access, or targeted tuning |

**All three can use the same KV path to read by ID**; do not assume "using the SDK is always faster than a repository" merely because it has less abstraction. Usually factors like network round trips, document size, indexes, consistency, retries, and cluster layout dominate latency. Measure with an appropriate benchmark before switching APIs.

## 8. Why Are SQL++ and Indexes Still the Designer's Responsibility?

`findById` already knows the document ID, so it can execute directly over KV. By contrast, `findByEmail` must search by a JSON field value; Spring Data Couchbase typically turns it into a SQL++ query.

Illustrative SQL++ example:

~~~sql
SELECT META(c).id AS documentId, c.email, c.fullName
FROM `shop`.`_default`.`_default` AS c
WHERE c.email = "an@example.com";
~~~

An example index:

~~~sql
CREATE INDEX ix_customer_email
ON `shop`.`_default`.`_default`(email);
~~~

This SQL++ snippet **illustrates the keyspace and index**, not a guarantee of the exact query Spring Data generates. Actual queries may include entity-type discriminator predicates, projection fields, and other criteria; inspect the real statement/plan when designing indexes.

Distinguish two separate questions:

- **"Who constructs the statement?"** Spring Data Couchbase can build SQL++ from repository methods/templates.
- **"Who executes it quickly and consistently?"** Couchbase's Query/Index Service, depending on indexes, query predicates, data, scan consistency, and cluster resources.

Spring Boot does not magically turn a query scanning 10 million documents into an optimal query just by adding a starter. Spring Data does not make secondary indexes unnecessary.

## 9. Which Layer Does Reactive Belong To?

Reactive appears in **both Spring Data Couchbase and the SDK**, with different meanings.

| Layer | Related APIs | Role |
| --- | --- | --- |
| Spring Data Couchbase | `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate` | Entity/repository APIs returning `Mono` and `Flux` |
| Couchbase Java SDK | Reactive client API | Performs non-blocking I/O at the SDK layer |
| Spring Boot | Dependency, bean, and stack integration config when using reactive | Reduces initialization boilerplate; does not automatically turn blocking code into non-blocking |

Reactive repository example:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {
}
~~~

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveCustomerService {

    private final ReactiveCustomerRepository customers;

    public ReactiveCustomerService(ReactiveCustomerRepository customers) {
        this.customers = customers;
    }

    public Mono<Customer> get(String documentId) {
        return customers.findById(documentId);
    }
}
~~~

A `Mono<Customer>` represents an asynchronous result of at most one entity. Keeping the I/O pipeline non-blocking across all participating layers is essential. Calling `block()` on an event loop defeats reactive benefits and can cause thread starvation or deadlocks.

**Reactive is not a promise to speed up individual queries.** If SQL++ lacks an index, the cluster is overloaded, or the query demands expensive scan consistency, a reactive repository will not fix it. Choose reactive when the application and full I/O path genuinely benefit from it, and when you have the tooling to operate, observe, and handle errors properly.

## 10. Which Layer Owns Which Key Capabilities?

This is a common source of confusion when moving from repository abstractions to production operations.

| Concern | Primary Locus of Responsibility | What Spring Data/Boot Helps With |
| --- | --- | --- |
| **Document ID, bucket, scope, collection** | Data model design and Couchbase organization | Mapping and default configuration |
| **SQL++/secondary indexes** | Query and Index Service, access pattern design | Repository methods/query APIs can invoke SQL++ |
| **CAS/optimistic locking** | Server/SDK-supported CAS; application conflict handling | `@Version` and appropriate exception/mapping logic |
| **TTL/expiry** | Expiry metadata, document retention policy | Annotations/configuration APIs per version |
| **Scan consistency** | Query options and index catch-up | Some APIs expose options; must be configured per use case |
| **Multi-document transactions** | Couchbase transaction mechanism and business invariants | Integration APIs if supported by version, but must be used correctly |
| **TLS, permissions, timeouts** | Infrastructure, SDK client, security and reliability policies | Boot configures beans/properties; Spring Data forwards operations |
| **Logging/metrics/tracing** | Full application–SDK–server path | Boot/Actuator and monitoring integrations support observability |

### Example 1: Newly Written Record Not Found by Email Search

The following flow can occur:

~~~text
service.save(customer)
    -> Spring Data Couchbase
    -> SDK KV writes successfully to Couchbase
service.findByEmail(customer.email)
    -> SQL++ queries via index
    -> index has not caught up with the new mutation yet
    -> search results temporarily miss the document
~~~

This is a question of **consistency between KV and index-backed queries**. Solutions include changing the read path (reading by ID when the key is known) or configuring appropriate scan consistency—such as waiting for the index to catch up as needed. Choosing a solution requires balancing correctness and latency, not merely switching from repository to template.

### Example 2: Two Requests Writing the Same Document Concurrently

~~~text
A reads document with CAS=v1
B reads document with CAS=v1
A modifies and writes successfully -> CAS=v2
B attempts to write with CAS=v1 -> conflict detected
~~~

CAS is a Couchbase mechanism. Spring Data Couchbase can use `@Version` to expose optimistic locking on entities; the application must still decide whether to return an error, ask the user to retry, or perform a bounded retry after reading fresh data. Unconditional overwrites via the SDK can break this policy if other flows rely on versioning.

### Example 3: Updating Two Documents Atomically

Calling `save(order)` and `save(stock)` in two separate repository calls **does not automatically** create an atomic transaction. If business rules require both to succeed or neither to apply, you must design around multi-document transactions supported by Couchbase and your API/version stack, along with retry, error, and idempotency handling. Do not infer transaction semantics from Spring Data JPA experience.

## 11. Layer-by-Layer Troubleshooting

When something stops working, pinpointing **which boundary the failure occurs at** shortens investigation time.

| Symptom | First Layer to Check | Specific Questions |
| --- | --- | --- |
| Cannot inject `CustomerRepository` at startup | Spring Boot / Spring Data | Is the starter right? Is the repository in package scan? Are there bean/config conflicts? |
| Cannot connect to cluster | Boot config / Java SDK / Network | Are connection string, TLS, credentials, DNS/routing, services, and timeouts correct? |
| `findById` reports document not found | Mapping / KV / model | Is the key right? Are bucket/scope/collection correct? |
| `findByEmail` fails or is very slow | SQL++ / Index Service | Is the index on the right collection? Which index does `EXPLAIN` pick? |
| Reading by ID works, field search lags behind | Query consistency | Does the scan consistency level satisfy read-your-writes? |
| Updates occasionally disappear | Entity version / CAS / business logic | Is optimistic locking used, or are writes overwriting unconditionally? |
| SDK reads JSON, but Spring Data entity fails | Mapping layer | Are field types, entity type metadata, converters, and schema compatible? |
| Reactive pipeline stalls | Reactor pipeline / SDK / Server | Is there a `block()` or blocking call? Is the query/index slow? |

**Systematic investigation:** gather context from requests/logs, identify the failing step, inspect effective configuration and SDK/Couchbase metrics, and examine statements/plans for SQL++ issues. Avoid blaming every timeout on the repository, as timeouts can originate at multiple layers.

## 12. Rules for Choosing an API Within a Project

You do not need to pick one API exclusively for the whole system. You can choose per use case behind a service/gateway interface so the rest of the application stays less coupled to storage technology.

~~~mermaid
flowchart TD
    A{"What kind of data operation is needed?"} -->|Entity CRUD, common domain queries| B["CouchbaseRepository"]
    A -->|More flexible queries/mapping| C["CouchbaseTemplate"]
    A -->|End-to-end non-blocking I/O| D["Reactive repository/template"]
    A -->|Specialized SDK APIs/raw JSON| E["Couchbase Java SDK"]
    B --> F["Couchbase Java SDK"]
    C --> F
    D --> F
    E --> F
    F --> G["Couchbase Server"]
~~~

Practical rules:

1. **Start from access patterns:** Is the document ID known, or must you search by attributes? From there, choose KV or SQL++ and identify indexes before picking an API style.
2. **Prefer repositories** when services mostly do entity CRUD and straightforward queries; explicit entity types keep code readable and maintainable.
3. **Use templates** when you need to express more complex operations while preserving Spring Data mapping.
4. **Use the SDK directly** for specialized features or raw JSON, isolated inside a clear gateway layer with consistent mapping, timeout, and exception handling.
5. **Adopt reactive end-to-end**: from HTTP/API through services down to I/O. Do not convert only a repository to reactive and sprinkle `block()` calls everywhere.
6. **Let Boot manage dependencies and client lifecycles** whenever possible; customize beans only for real requirements, and test carefully when overriding auto-configuration.
7. **Never ignore server semantics:** design buckets/scopes/collections, indexes, TTL, CAS, consistency, and transactions around data invariants.

### A Combined Design Scenario

A customer management application needs:

- **Reading customer details:** use `CustomerRepository.findById`, an appropriate KV path because the key is known.
- **Searching by email:** use a derived query or template; ensure SQL++ has a matching index.
- **Reading raw documents to investigate a mapping error:** use Java SDK `Collection.get` to inspect actual JSON in an authorized internal tool.
- **Concurrent updates from multiple screens:** add `@Version` and handle conflicts in the service layer.
- **Handling high concurrent I/O in a reactive web stack:** use reactive repositories/templates and avoid blocking on the event loop.
- **Operations:** configure and manage the client via Boot; monitor errors across application, SDK, and cluster.

All of these can coexist in one system. Boundaries should follow data requirements and observability needs, not merely whichever API has shorter syntax.

## 13. Self-Check Questions

**Question 1.** Is Spring Boot the component that translates `findByEmail` into a SQL++ statement?

**Hint:** Boot sets up beans and dependencies; Spring Data Couchbase is the module that interprets repository methods into Couchbase operations.

**Question 2.** What changes when switching from `CouchbaseRepository.findById` to `Collection.get`?

**Hint:** Both can use KV to read the same ID. The lower-level SDK returns JSON/metadata; the repository adds mapping, converters, lifecycle handling, and Spring Data abstractions.

**Question 3.** Why do you still have to create an index for searching customers by email right after adding the Spring Boot starter?

**Hint:** The starter does not execute or optimize queries on the cluster; SQL++ requires an appropriate index matching the filter predicate.

**Question 4.** One request uses a repository with `@Version`, while another uses the SDK with an unconditional overwrite. What is the risk?

**Hint:** The two write paths apply conflicting update rules. An unconditional overwrite can violate business invariants if it ignores CAS or bypasses a unified update policy.

**Question 5.** When a SQL++ query is slow, does switching from blocking to reactive address the root cause?

**Hint:** Reactive reduces thread-waiting overhead in the application; you still need to inspect the query plan, indexes, consistency, and server resources.

## 14. Summary

Four components sit at distinct layers and complement one another: **Spring Data** defines repository conventions; **Spring Data Couchbase** implements repositories, document mapping, and templates for Couchbase; **Spring Boot** assembles dependencies, configuration, and bean lifecycles; and the **Couchbase Java SDK** executes direct calls to **Couchbase Server**.

Understanding the boundaries helps you ask the right questions during design and troubleshooting. For key-based reads, inspect mapping and KV; for attribute queries, inspect SQL++ and indexes; for concurrent updates, inspect CAS/transactions; and for throughput, inspect both the application pipeline and cluster resources. The framework helps keep code clean and consistent, while performance and correctness must still be verified against real data and workloads.
