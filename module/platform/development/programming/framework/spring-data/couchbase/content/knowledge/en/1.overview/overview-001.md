# What is Spring Data Couchbase and What Data Access Problems Does It Solve?

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how Couchbase stores data as JSON documents and where Spring Data Couchbase fits in a Spring application architecture.
- Distinguish between document ID access (Key–Value/KV), SQL++ queries via indexes, and the roles of Repository, CouchbaseTemplate, and the Reactive API.
- Design an initial bucket, scope, collection, ID, document structure, and indexes for a specific business domain.
- Identify decisions that affect consistency, concurrent update handling, TTL, transactions, and performance.
- Determine when Spring Data Couchbase is a good fit, and when to consider other solutions or use the Couchbase Java SDK directly.

## 2. The Problem: Applications Need Flexible Document Reads and Writes at Scale

Suppose an e-commerce platform needs to handle the following operations concurrently:

1. Open a customer profile by customer ID.
2. Find customers by email or membership tier.
3. Save a shopping cart whose item list changes frequently.
4. Automatically expire a session after a given duration.
5. Prevent two concurrent requests updating the same cart from overwriting each other's data.

With relational databases, we usually start with tables, foreign keys, and JOIN operations. With Couchbase, one approach is to store **each suitable business object as a JSON document**, with its own ID and potentially nested fields:

~~~json
{
  "id": "customer::c123",
  "fullName": "Nguyen An",
  "email": "an@example.com",
  "preferences": {
    "language": "vi",
    "notifications": true
  },
  "addresses": [
    { "type": "home", "city": "Da Nang" }
  ]
}
~~~

In the example above, the `id` field is only for illustration to the reader; the **actual document key** in Couchbase is metadata ID, and does not have to be duplicated inside the JSON body. When mapping with Spring Data, the Java field annotated with `@Id` corresponds to that document key.

When the application needs to retrieve the exact document `customer::c123`, Couchbase can read it by key via the **Data Service/KV**. When searching for a customer by email, queries typically use **SQL++** (formerly commonly called N1QL) and **indexes**. These two access paths differ in latency, resource usage, and operational requirements.

**Spring Data Couchbase** is a module in the Spring Data ecosystem that helps Java/Spring applications work with Couchbase using familiar abstractions: object–document mapping, repositories, templates, and reactive integration. It sits **on top of the Couchbase Java SDK**; Spring Data itself does not replace Couchbase Server, does not automatically design indexes, and does not automatically solve every consistency problem.

## 3. Where Does Spring Data Couchbase Fit in the Architecture?

~~~mermaid
flowchart TD
    A["Controller / Application Service"] --> B["CouchbaseRepository"]
    A --> C["CouchbaseTemplate"]
    A --> D["Reactive Repository / ReactiveCouchbaseTemplate"]
    B --> E["Spring Data: Mapping, conversion, query"]
    C --> E
    D --> E
    E --> F["Couchbase Java SDK"]
    F --> G[("Couchbase Cluster")]
    G --> H["Data Service: KV by ID"]
    G --> I["Query Service: SQL++"]
    I --> J["Index Service: indexes"]
~~~

There are three groups of responsibilities to distinguish:

| Layer | Main Responsibilities | What Not to Assume by Default |
| --- | --- | --- |
| Application and Spring Data Couchbase | Java model, mapping, CRUD, queries, bean lifecycle integration, and synchronous/reactive APIs | Repositories do not automatically produce an optimal document design |
| Couchbase Java SDK | Cluster connection management, KV and query communication, timeouts, retries, and low-level capabilities | The SDK does not replace application-level business controls |
| Couchbase Server | Document storage, data distribution, index management, SQL++ execution, durability configuration, and cluster services | Having a database does not mean every query is fast or immediately reads the latest write through an index |

A typical access flow starts from a service, calls a repository or template, is translated by Spring Data into SDK operations, and then reaches the corresponding Couchbase service. The diagram is high-level; depending on cluster configuration, services may run on the same node or on separate nodes.

## 4. Data Concepts to Understand Before Writing a Repository

| Concept | Meaning | Example |
| --- | --- | --- |
| **Bucket** | High-level data container with associated resource/policy configurations | `shop` |
| **Scope** | Logical grouping of collections within a bucket | `crm`, `sales` |
| **Collection** | Set of documents with the same business purpose within a scope | `customers`, `orders` |
| **Document** | JSON value stored under a unique key within a collection | Profile of customer C123 |
| **Document ID** | Key used to directly read/write a document | `customer::c123` |
| **Secondary index** | Structure supporting filtering/sorting by document fields | Index on `email` |
| **CAS** | Server-managed version value for a document, used to detect conflicting updates | Write only if the document has not changed |
| **TTL/expiry** | Timestamp when a document automatically expires | Session expires after 30 minutes |

In buckets with default settings, the `_default` scope and collection can be used to get started quickly. When an application spans multiple business domains, you should clearly decide how to separate collections by access control, data type, query patterns, and operations—rather than choosing them solely based on Java entity names.

**Document ID is a critical design decision.** With ID `customer::c123`, reading a specific customer can go directly via KV. For a requirement like "find all Gold tier customers", the ID is not enough; the application needs appropriate queries and indexes. The `customer::` prefix is an application convention for identifying key types, not mandatory Couchbase syntax.

### Embed or Reference?

- **Embed** data that is frequently read together and has bounded size, such as a few display preferences in a profile. This can reduce the number of round trips.
- **Reference by ID** when data grows without bound, has an independent lifecycle, or is updated concurrently by multiple objects, such as a customer's entire list of orders.
- Avoid bloated documents or **update hotspots** where many concurrent requests modify the same document. JSON documents have flexible structure, but you still need to manage schema versioning and migrations as the application evolves.

## 5. Repositories Solve the Repetitive Parts of the Data Access Layer

In a compatible Spring Boot project, the dependency is typically declared as:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

Example connection configuration (illustrated for Spring Boot 3.x; verify against your project's actual Spring Boot/Spring Data version):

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

This example uses the `shop` bucket and its default collection; the cluster, bucket, and account must exist, and the account must have the required permissions. Never put real passwords into source code. When using custom scopes/collections, configure mapping and access permissions according to the Spring Data version in use.

### 5.1. Mapping a Java Object to a Document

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

- `@Document`: marks a Java type as mapped to a document.
- `@Id`: identifies the document key in Couchbase.
- `@Field`: field mapped into JSON; converter rules determine serialization details.
- `@Version`: supports **optimistic locking** based on Couchbase's CAS mechanism; when the read copy becomes stale, the write can be rejected instead of silently overwriting.

Spring Data may also store metadata about the entity type (typically a type discriminator field) to support mapping. Therefore, the actual JSON written by the framework may include additional metadata compared to the illustrative JSON example in Section 2.

### 5.2. Defining a Repository and Service

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {
    List<Customer> findByEmail(String email);
}
~~~

~~~java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer create(String fullName, String email) {
        String id = "customer::" + UUID.randomUUID();
        return customers.save(new Customer(id, fullName, email));
    }

    public Optional<Customer> getById(String id) {
        return customers.findById(id);
    }

    public List<Customer> searchByEmail(String email) {
        return customers.findByEmail(email);
    }
}
~~~

In the example:

1. `save(...)` persists the entity to the database without manually writing SDK code to serialize the object to JSON and invoke a write operation.
2. `findById(...)` looks up by document key, which is typically the KV path suited for single-document lookups.
3. `findByEmail(...)` is a **derived query**: Spring Data derives the query condition from the method name. Searching by a non-ID field typically relies on SQL++ and requires an appropriate index.

A repository method name does not guarantee that the query is optimal. You must understand the generated query, the selected index, and the number of documents scanned. In a production system, you must also add input validation, email uniqueness rules, error handling, timeouts, and query observability.

### 5.3. Why Does Searching by Email Require an Index?

With data in the default scope/collection, here is a conceptually equivalent SQL++ query:

~~~sql
SELECT META(c).id AS documentId, c.fullName, c.email
FROM `shop`.`_default`.`_default` AS c
WHERE c.email = "an@example.com";
~~~

An illustrative index for this condition:

~~~sql
CREATE INDEX ix_customer_email
ON `shop`.`_default`.`_default`(email);
~~~

This is a standalone SQL++ query to illustrate index selection, **not the verbatim SQL++ that Spring Data will necessarily generate**. Queries generated by Spring Data may add entity-type predicates and mapping metadata. When using the `crm.customers` collection, you must update the keyspace and design indexes for that specific collection; do not blindly copy indexes from the default collection.

Indexes increase storage and write overhead, but generally reduce the cost of queries with matching predicates. Filtering, JOIN, ORDER BY, pagination, and projection queries may each require different index designs. Use `EXPLAIN` and monitor execution times to verify rather than assuming every SQL++ query is fast.

## 6. Choosing the Right API for Each Job

| Need | Typically Suitable API | Things to Watch Out For |
| --- | --- | --- |
| CRUD by ID, simple queries | `CouchbaseRepository` | Easy to use, integrates with Spring Data; derived queries still need indexes |
| Custom queries, more flexible operations | `CouchbaseTemplate` | More control over queries/mapping and operation options |
| High-concurrency I/O requests with reactive streams | `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate` | Returns `Mono`/`Flux`; keep the entire pipeline non-blocking |
| Specialized SDK features or very deep tuning | `Couchbase Java SDK` | More control, at the cost of extra mapping and integration effort |

**Repository** fits when most operations are entity CRUD and a few simple queries. **Template** fits when a service needs finer control over query predicates, mapping, or more complex data operations. Both sit on top of the SDK. You do not need to rewrite the entire application to use the SDK directly just for one specialized operation: you can combine them, provided timeouts, retries, and data conventions remain consistent.

### Minimal Reactive Example

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {
    Mono<Customer> findByEmail(String email);
}
~~~

When emails may not be unique, the `Mono<Customer>` signature above is only appropriate if **business rules and data guarantee at most one result**; otherwise, use `Flux<Customer>` and handle a stream/list of results. Reactive programming helps use thread resources efficiently under high concurrent I/O; it **does not automatically** make individual queries faster or fix a missing index. Do not call `block()` inside a WebFlux processing chain just to extract a synchronous result.

## 7. Consistency, CAS, TTL, and Transactions: Unavoidable Boundaries

### 7.1. Reading by ID Differs from Querying via an Index

Reading a newly written document **by ID via KV** and searching for a newly written document **using SQL++ via an index** should not be assumed to share the same consistency behavior. Index updates can lag behind writes; SQL++ results with the default scan consistency may temporarily not reflect the newest data. When a business case requires read-your-writes in queries, explore options such as `request_plus` or mutation-token consistency (`consistent_with`) and accept the corresponding latency cost.

**Example:** A user changes their email, and the screen immediately searches by the new email. Reading by ID returns the new data, while the index-backed search screen does not show it yet. This is a consistency requirement that must be explicitly designed at the service layer, query API, and user experience level.

### 7.2. CAS and Optimistic Locking

Suppose two requests concurrently read cart version V1. Request A adds product X, while request B changes the quantity of product Y. If both overwrite the entire document without checking the version, one side's change can be lost.

~~~text
Time 1: A reads cart (CAS=V1); B reads cart (CAS=V1)
Time 2: A writes successfully -> CAS=V2
Time 3: B writes with CAS=V1 -> conflict, must be handled
~~~

Couchbase provides CAS for document operations; for entities with `@Version`, Spring Data can apply optimistic locking. When a conflict occurs, the application should return an appropriate error or **re-read, reapply the business change, and retry with a bounded limit**. Never retry infinitely or force-overwrite blindly, especially for payment or inventory operations.

CAS solves a class of concurrent update problems **on a single document**. It does not automatically provide atomic transactions across multiple documents.

### 7.3. TTL/Expiry

TTL allows Couchbase to automatically mark documents as expired, which is useful for sessions, temporary codes, one-time tokens, or inactive shopping carts. TTL is **document metadata**, not merely a JSON field that the application compares manually. How expiry is configured on entities, templates, or the SDK—and its behavior during updates—depends on the API/version and should be verified during implementation.

Do not rely on TTL as the sole mechanism to guarantee that a job executes at an exact expiration timestamp (such as issuing a refund at exactly 00:00): document expiry manages data lifecycle, not a real-time guaranteed job scheduler.

### 7.4. Multi-Document Transactions

When a business operation updates multiple documents together, such as deducting inventory and creating an order, you must determine requirements for atomicity, isolation, retryability, and cost. Couchbase provides multi-document transactions and corresponding API-level integrations, but **you cannot assume from a single `repository.save()` call that an entire business flow is transactional**. Explicitly verify transaction support and configuration for the Spring Data/SDK versions in use.

Multi-document transactions generally carry higher overhead and more complex error handling than single-document updates. For distributed flows spanning multiple services, architectural patterns such as idempotency, outbox, or saga are sometimes necessary; choose based on business invariants rather than API convenience alone.

## 8. Three Practical Design Scenarios

### Scenario A — Viewing Product Details

The request already has a product ID, such as `product::sku-123`. The service can call `findById` to read a single document. Optimize the key and product payload for the detail screen; there is no need for SQL++ just to fetch a document whose ID is already known.

If a catalog screen requires "in-stock products in group X, sorted by ascending price", then SQL++, indexes, and a pagination strategy are needed. An API well suited for reading product details does not mean it is well suited for search.

### Scenario B — Shopping Cart and Concurrent Updates

A shopping cart can be represented as a document:

~~~json
{
  "customerId": "c123",
  "items": [
    { "sku": "sku-123", "quantity": 2 },
    { "sku": "sku-456", "quantity": 1 }
  ],
  "currency": "VND"
}
~~~

Set the metadata ID to `cart::c123` for fast lookup of a user's cart. Items are embedded because they are typically read together and, in standard scenarios, remain bounded in size. Use CAS/optimistic locking to prevent lost updates when multiple browser tabs edit the cart concurrently. TTL can work well for guest carts; for logged-in carts, retention duration must follow product rules.

### Scenario C — Searching Customers by Multiple Criteria

Filtering by email, membership tier, and registration date cannot rely solely on document keys. Design SQL++ queries and indexes around actual query patterns—for example, an exact email match differs from date range filtering plus sorting. With large datasets, avoid loading all documents into Java memory before filtering. Inspect execution plans, result counts, and limits/pagination.

## 9. Common Pitfalls When Getting Started

| Symptom | Possible Cause | How to Address |
| --- | --- | --- |
| `findById` is fast, but `findByEmail` is slow or fails with a query error | Missing/incorrect index, query going through SQL++ | Check the index on the exact keyspace and run `EXPLAIN` |
| Newly written data does not appear in search immediately | Index-backed query using a consistency level that does not satisfy read-your-writes | Define consistency requirements and choose the appropriate query option |
| One user's update overwrites another's | Document overwritten without checking CAS | Use `@Version`, handle conflicts, and apply bounded retries |
| A single document keeps growing larger | Embedding an unbounded list | Separate objects with independent lifecycles and reference them by ID |
| "Enabling reactive" does not increase throughput | Blocking segments in the pipeline, or query/index remains the bottleneck | Audit for blocking calls, pool settings, query plans, and cluster resources |
| Works locally, fails when deployed to another environment | Wrong bucket/scope/collection, account permissions, or version mismatch | Manage config, roles, index migrations, and dependencies per environment |
| Entity saves successfully, but data fails to deserialize properly | Field mapping, data type, or entity metadata changed | Review converters, schema evolution, and data compatibility |

Beyond indexes, plan for timeouts, write durability, controlled retries, metrics, and tracing; translate Couchbase exceptions into appropriate business/API errors. Never blindly retry non-idempotent operations. Run load tests with representative document shapes and traffic distributions before concluding the solution meets load requirements.

## 10. When Should You Choose Spring Data Couchbase?

**A good fit when** a Spring application handles JSON document data, frequently reads by key, needs SQL++ queries on attributes, wants to reduce CRUD/mapping boilerplate, and can leverage Couchbase's scale-out strengths. Common examples include user profiles, multi-attribute product catalogs, shopping carts, sessions, and business data whose structure evolves over time.

**Requires careful evaluation when** the system relies heavily on tightly coupled multi-table relational transactions, complex JOINs, database-level foreign-key constraints, or analytical reporting workloads that differ significantly from document-oriented access. Couchbase does support SQL++ and transactions, but data/architecture choices must account for workload, consistency model, operational skills, and actual costs. Spring Data makes code more convenient; it does not replace data modeling and performance testing.

### Checklist Before Building the Repository Layer

1. List common read/write paths: by **ID**, by **attribute**, or bulk updates?
2. Choose bucket/scope/collection and ID conventions; define embed vs. reference boundaries.
3. Define entities, mappings, and schema lifecycle; decide whether optimistic locking, TTL, or transactions are needed.
4. Choose Repository, Template, Reactive API, or SDK based on actual needs; standardize error/timeout handling.
5. Design indexes from query patterns; verify with `EXPLAIN` rather than creating indexes ad hoc.
6. Document consistency requirements and race-condition handling, especially for queries immediately following writes.
7. Validate with representative data and load while monitoring KV, query, index, retry, and contention metrics.

## 11. Self-Check

**Question 1.** Why does `findById("customer::c123")` typically not require a secondary index, whereas `findByEmail("an@example.com")` does?

**Hint:** One operation knows the document key and goes via KV; the other must locate documents based on a JSON field value, typically via SQL++/index.

**Question 2.** If two tabs edit the same cart, is using `repository.save()` alone sufficient to guarantee no data is lost?

**Hint:** Not guaranteed without a conflict-control mechanism. Consider `@Version`/CAS and a sound retry policy.

**Question 3.** After creating a customer, searching by email does not return it immediately even though reading by ID succeeds. What should you investigate?

**Hint:** Check the index-backed query, index update status, scan consistency, and read-your-writes requirements.

**Question 4.** Why might switching all repositories to reactive not improve the latency of an unindexed SQL++ query?

**Hint:** Reactive reduces I/O waiting overhead in the application, but does not change the execution plan or the work done by the Query/Index Service.

## 12. Conclusion

Spring Data Couchbase is an integration layer that helps Spring applications use Couchbase via **document mapping, repositories, templates, and reactive APIs**. Its primary value is clarifying the boundary between domain objects and storage operations, reducing boilerplate while still providing access to KV and SQL++ when needed.

To use it properly, always distinguish **access by ID** from **queries by attribute**, align **documents/collections/indexes** with real usage patterns, and explicitly design **CAS, TTL, consistency, and transactions**. When these decisions are made carefully, the data access layer is both easy to develop in Spring and well positioned for performance, reliability, and operability on Couchbase.
