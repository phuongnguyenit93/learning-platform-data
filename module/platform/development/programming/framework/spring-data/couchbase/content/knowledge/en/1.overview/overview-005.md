# Repository, Template, and Java SDK: Roles and Relationships

## 1. Learning Objectives

In the **Spring Data Couchbase** ecosystem, the same JSON document can be read or written via `CouchbaseRepository`, `CouchbaseTemplate`, or the **Couchbase Java SDK**. These APIs complement one another by offering different levels of abstraction and control while operating against the same Couchbase cluster.

This lesson belongs to the **Overview** chapter and helps you:

- Explain the access flow from a Spring Service through Repository/Template/SDK to Couchbase.
- Choose APIs for CRUD by document ID, SQL++ queries, advanced KV operations, and reactive handling.
- Write an entity, Repository, service, Template DAO, and SDK gateway for a concrete business scenario.
- Understand the boundaries of document mapping, bucket/scope/collection management, indexes, TTL, CAS, consistency, and transactions.
- Combine multiple APIs in one system without breaking data invariants or adding unnecessary complexity.

## 2. Scenario: A Customer Service with Multiple Access Requirements

Suppose an e-commerce application has a user profile document with metadata key `customer::c-1001` and body:

~~~json
{
  "fullName": "Nguyen An",
  "email": "an@example.com",
  "status": "ACTIVE",
  "tier": "GOLD",
  "settings": {
    "language": "vi",
    "notifications": true
  }
}
~~~

The service layer needs to fulfill these requirements:

1. Read the profile by customer ID `c-1001`.
2. Find customers with `status = ACTIVE` and `tier = GOLD`.
3. Update `tier` without losing concurrent updates written by another request.
4. Partially update JSON using specialized KV capabilities.
5. Set expiry on temporary sessions and monitor database timeouts and errors.
6. Support both a traditional Spring MVC application and a reactive WebFlux API.

If every operation is forced through a single API layer, two problems arise: either the Repository has to express overly specialized operations, or the service writes far more low-level mapping and handling code than necessary. To design sensibly, first understand the layers.

## 3. Relationships Among Repository, Template, and Java SDK

~~~mermaid
flowchart TD
    C["Controller / Application Service"] --> R["CouchbaseRepository"]
    C --> T["CouchbaseTemplate"]
    C --> D["Direct Java SDK"]
    R --> I["Spring Data Repository Infrastructure"]
    I --> M["Spring Data mapping / query operations"]
    T --> M
    M --> SDK["Couchbase Java SDK"]
    D --> SDK
    SDK --> CB[("Couchbase Cluster")]
    CB --> KV["Data Service / KV"]
    CB --> Q["Query Service / SQL++"]
    Q --> IX["Index Service"]
    CB --> S["Search Service"]
~~~

This is a **logical relationship diagram**, not a claim that every call shares the exact same call stack. Spring Data provides Repository and Template abstractions, backed by object–document mappers, converters, and data execution infrastructure. Beneath them, the Couchbase Java SDK manages cluster communication and executes supported operations.

Specifically:

- **Repository:** Developers declare an interface; Spring Data generates the implementation at runtime. Well suited for common entity operations.
- **Template:** Developers explicitly invoke Spring Data-level operations/queries. Preserves Java ↔ JSON mapping and framework integration.
- **SDK:** Developers interact closer to Couchbase, explicitly selecting collections, KV operations, SQL++ queries, Search, CAS/expiry/durability options, and raw result handling.
- **Server:** Actually stores documents, runs Data/Query/Index/Search Services, and enforces permissions, consistency, and durability.

One helpful mental model: **Repository describes "what data you want"**, **Template helps organize "how to execute it via Spring Data"**, and **SDK lets you specify "which exact Couchbase operation and options to use"**.

### 3.1. ID-Based Read Flow

~~~mermaid
sequenceDiagram
    participant S as CustomerService
    participant R as CustomerRepository
    participant M as Spring Data Mapping
    participant SDK as Couchbase Java SDK
    participant DB as Couchbase Data Service
    S->>R: findById("customer::c-1001")
    R->>M: Execute entity operation
    M->>SDK: KV get(collection, key)
    SDK->>DB: Read document by key
    DB-->>SDK: JSON body and metadata
    SDK-->>M: KV result
    M-->>R: Customer entity
    R-->>S: Optional<Customer>
~~~

When the document ID is known, `findById` typically goes through **KV**. If you call `findByEmail`, Spring Data typically needs to generate SQL++ to filter by field and requires a matching index. Both methods living in the same Repository **does not** mean both access paths execute the same way.

## 4. Quick Comparison and Selection Rules

| Feature | Repository | CouchbaseTemplate | Couchbase Java SDK |
| --- | --- | --- | --- |
| Form | Declarative interface | Programmatic operations API | Direct client API |
| Abstraction level | High | Medium, still within Spring Data | Lower, close to Couchbase |
| Java entity mapping | Spring Data | Spring Data | SDK serializers/codecs; does not automatically apply all Spring Data converters |
| CRUD by ID | Very convenient | Supports entity operations | `get`, `insert`, `upsert`, `replace`, `remove` |
| Query by JSON fields | Derived queries, `@Query` | Custom queries/operations | `Cluster.query` / corresponding query APIs |
| Advanced options | Depends on repository API | Depends on Template API | Directly supported by SDK scope |
| Reactive | `ReactiveCouchbaseRepository` | `ReactiveCouchbaseTemplate` | SDK async/reactive APIs |
| Code effort | Low for simple CRUD | Moderate | Typically higher |
| Error handling | Includes Spring Data translation/semantics | Includes Spring Data semantics | Direct SDK exceptions and results |

There is no universal rule that "the SDK is always fastest" or "Template is always faster than Repository." For the same document ID, Repository and SDK can both use KV; for the same status query, all three can produce SQL++ and a similar query plan. Bottlenecks usually lie in **indexes, document size, connections, round trips, contention, and cluster load**.

| Business Need | Typically Reasonable Choice |
| --- | --- |
| Fetch customer by ID, save entity | Repository |
| Search by email/status/tier with a few predicates | Repository derived query or `@Query` |
| Build dynamic queries across multiple filters | Template or custom repository |
| Mutate part of JSON, use specialized KV options | SDK if Template/Repository does not suffice |
| Full-text search, Search indexes, Search hits | SDK Search API or dedicated Search integration layer |
| WebFlux pipeline with high concurrent I/O | Reactive Repository/Template or reactive SDK |

## 5. Document Mapping Is a Critical Shared Concern

Suppose the application uses bucket `shop`, scope `crm`, and collection `customers`. The document has key `customer::c-1001`, which is **metadata**; there is no requirement to store a duplicate `id` field inside the JSON body.

Sample entity:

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

    @Field
    private String status;

    @Field
    private String tier;

    @Version
    private Long version;

    public Customer() {}

    public Customer(String id, String fullName, String email,
                    String status, String tier) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
        this.status = status;
        this.tier = tier;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getTier() { return tier; }
    public void setTier(String tier) { this.tier = tier; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
~~~

Meaning:

- `@Document`: entity mapped by Spring Data Couchbase to a document.
- `@Id`: represents the document key, e.g., `customer::c-1001`.
- `@Field`: represents a JSON property inside the document body.
- `@Version`: supports CAS-based optimistic locking when using appropriate Spring Data operations.

**CAS is not an integer `version` field that the application manually increments in JSON.** CAS is a metadata value managed by Couchbase Server. Spring Data can leverage it via `@Version`.

Spring Data may add metadata distinguishing Java types—commonly a field like `_class`—depending on converter configuration. This is an important detail when the SDK directly reads/writes documents previously managed by a Repository.

### 5.1. Same Document Means Same Bucket, Scope, Collection, and ID

Do not compare only the string `customer::c-1001`. Two different collections can hold the same key and still represent **two completely different documents**. If a Repository is configured for `shop._default._default` while the SDK targets `shop.crm.customers`, results differ even with the exact same ID.

When using custom collections, configure mapping using the annotations/configuration supported by your Spring Data version. With the SDK, select the collection explicitly via bucket → scope → collection. In the examples below, assume all components are configured to point to `shop.crm.customers`.

## 6. Repository: Solving CRUD and Common Queries

### 6.1. Declaring Dependencies and Connection Config

With a compatible Spring Boot version, you can use the starter:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

Simple bucket configuration (exact property syntax depends on Spring Boot version):

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: PLACEHOLDER_USERNAME
    password: PLACEHOLDER_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

The placeholders above are sample configuration values; in real deployments, replace them with your application's environment/secret management mechanism. The cluster, bucket, and account must be provisioned in advance. `bucket-name` alone does not select scope/collection `crm.customers`; configure collection mapping accordingly. Never put real credentials in source code.

### 6.2. Repository Interface

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByStatusAndTier(
            String status, String tier);
}
~~~

Methods such as `findById`, `save`, `deleteById`, and `existsById` are inherited; developers do not have to write implementations for standard CRUD.

In the service:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Optional<Customer> get(String customerId) {
        return repository.findById("customer::" + customerId);
    }

    public List<Customer> activeGoldCustomers() {
        return repository.findByStatusAndTier("ACTIVE", "GOLD");
    }

    public Customer save(Customer customer) {
        return repository.save(customer);
    }
}
~~~

The `get(...)` path knows the key upfront and thus typically accesses **KV**; `findByStatusAndTier(...)` must filter on JSON attributes and typically uses **SQL++**.

### 6.3. Repositories Do Not Automatically Create Optimal Indexes

If the entity lives in `shop.crm.customers`, a conceptually equivalent SQL++ query is:

~~~sql
SELECT META(c).id AS documentId,
       c.fullName, c.email, c.status, c.tier
FROM `shop`.`crm`.`customers` AS c
WHERE c.status = "ACTIVE"
  AND c.tier = "GOLD";
~~~

Illustrative index:

~~~sql
CREATE INDEX ix_customer_status_tier
ON `shop`.`crm`.`customers`(status, tier);
~~~

This query is **not necessarily identical to the SQL++ generated by Spring Data**. Derived queries may add type/metadata predicates to map the right entity. Real index design must also consider selectivity, sorting, projections, `_class` predicates, data volume, and `EXPLAIN` plans.

Never create a secondary index just to make `findById` work: ID lookups already use the KV path. Repositories keep code concise, but do not replace index design and query-plan inspection.

### 6.4. When Is a Repository Not Convenient Enough?

Repositories do support `@Query` and query customization, yet an interface filled with overly long method names, dynamic filter combinations, or specialized operations can quickly become hard to maintain. Instead of forcing every case into derived queries, place flexible access logic into a DAO backed by Template or the SDK. This choice improves **code readability and maintainability**, without necessarily changing the database execution engine.

## 7. CouchbaseTemplate: Explicit Operations While Keeping Spring Data Mapping

`CouchbaseTemplate` is the programmatic data-access API in Spring Data Couchbase. It lets you express operations explicitly at the call site while reusing Spring Data's mapping/conversion and configuration infrastructure instead of rewriting serializers per use case.

An example of an ID-based lookup using fluent operations (for versions providing this API):

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerLookupDao {
    private final CouchbaseTemplate template;

    public CustomerLookupDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public Customer findOne(String customerId) {
        return template.findById(Customer.class)
                .one("customer::" + customerId);
    }
}
~~~

Here `Customer.class` tells the mapper which entity type to convert JSON into. Whether a missing document returns `null` or throws depends on the operation and Spring Data version, so service code should handle missing cases according to the actual API contract.

### 7.1. Which Cases Can Template Solve?

1. Building queries whose filter conditions vary dynamically.
2. Grouping a sequence of operations in a persistence class when explicit control over execution flow is needed.
3. Working with entities while still relying on Spring Data converters, field mapping, or metadata.
4. Implementing a custom repository extension when a standard repository interface cannot express the query.

Template **still requires secondary indexes** when running SQL++ queries against JSON fields. Moving a derived query to Template does not magically fix a query plan. When writing custom queries, make sure projections and mapping predicates reconstruct full entities properly.

### 7.2. Distinguishing Template from Raw SQL++

Using Template does not mean writing raw SQL++ strings everywhere. It provides Spring Data-level operations for composing and executing data access, while the Query Service still processes SQL++ predicates whenever querying is involved. In some cases, SDK `cluster.query` fits better if you need lower-level query options or want to process results without entity mapping; in those cases, you manage parameters and results explicitly.

If a class only has `findById` and a couple of derived queries, adding a Template DAO may simply add extra layers without clear benefit.

## 8. Java SDK: Direct Control Over Couchbase

The SDK understands **Cluster → Bucket → Scope → Collection** and exposes KV, SQL++, Search, and related operational options.

Example reading raw JSON via the SDK:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import org.springframework.stereotype.Component;

@Component
public class CustomerSdkGateway {
    private final Collection collection;

    public CustomerSdkGateway(Cluster cluster) {
        this.collection = cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
    }

    public JsonObject load(String customerId) {
        String documentId = "customer::" + customerId;
        GetResult result = collection.get(documentId);
        return result.contentAsObject();
    }
}
~~~

In this example, `Cluster` is assumed to be an already-configured Spring-managed bean. **Never open and close a cluster per request**; doing so adds network overhead and risks exhausting resources.

The SDK's `contentAsObject()` reads the raw JSON body; it does not automatically apply Spring Data's `@Id`, `@Version`, custom converters, or type discriminators. When mixing the SDK with Repositories, both sides must agree on the JSON structure.

### 8.1. Comparing Common KV Operations

| SDK KV Operation | Behavior | Things to Watch Out For |
| --- | --- | --- |
| `get` | Read by key | Missing document typically throws a specific SDK exception |
| `insert` | Create only if key does not exist | Conflicts if key already exists |
| `upsert` | Create or replace document by key | Can overwrite fields if body is incomplete |
| `replace` | Replace an existing document | Can use CAS to prevent lost updates |
| `remove` | Delete document | Requires permissions and business checks |
| Sub-document operations | Read/modify parts of JSON | Must control paths, conditions, and concurrency |

At the entity level, `repository.save` should not be treated as a one-to-one mirror of `collection.upsert`: Spring Data chooses operations based on mapping, entity state, and configured versioning.

### 8.2. Updating with CAS in the SDK

Suppose two requests concurrently read a profile and one writes its update first. Using CAS prevents the second request from overwriting the document based on stale state:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

public class CustomerTierUpdater {
    private final Collection collection;

    public CustomerTierUpdater(Collection collection) {
        this.collection = collection;
    }

    public void changeTier(String documentId, String newTier) {
        GetResult current = collection.get(documentId);
        JsonObject body = current.contentAsObject();

        body.put("tier", newTier);

        collection.replace(
                documentId,
                body,
                ReplaceOptions.replaceOptions().cas(current.cas())
        );
    }
}
~~~

`current.cas()` is the CAS read alongside the document. If the document has changed in the meantime, the conditional `replace` will be rejected. On conflict, the service must decide whether to **return an error**, **re-read**, or **perform a bounded retry after reapplying the business change**. Never retry infinitely or repeat external side effects.

This example intentionally modifies the fetched JSON object rather than building a new body containing only `tier`. If the SDK writes a partial document with only a few fields, it can wipe out remaining fields or `_class` metadata used by Spring Data. Regardless of body construction, verify expiry and versioning behavior when the same document is updated across multiple APIs.

### 8.3. When Does the SDK Fit Best?

- You need low-level options and operations not conveniently exposed by the Spring Data layer in use.
- You need sub-document mutations, advanced KV operations, or specialized query/search options.
- You need raw JSON or a generic gateway independent of Spring Data entity mapping.
- You want explicit visibility and control over individual round trips and SDK-level error handling.

Before dropping down to the SDK purely for performance, check whether Repository/Template methods already use the same KV or SQL++ path. If the bottleneck is a missing index, switching APIs will not solve the root cause.

## 9. Combining All Three APIs in One Application: Where Should Boundaries Sit?

A clean architecture might look like:

~~~mermaid
flowchart TB
    API["CustomerController"] --> S["CustomerService: business logic, authorization"]
    S --> R["CustomerRepository: CRUD, simple queries"]
    S --> T["CustomerQueryDao: Template, dynamic filters"]
    S --> G["CustomerMutationGateway: SDK, specialized operations"]
    R --> DB[("Couchbase")]
    T --> DB
    G --> DB
~~~

The service layer owns domain rules; persistence classes own only data access. **Never let a controller call the SDK directly on one route while relying on a service for authorization on another route** if both mutate the same business data.

Safe coexistence requires at least four conditions:

1. **Same keyspace:** bucket, scope, collection, and document IDs match.
2. **Mapping compatibility:** field names, data types, type metadata, custom converters, and schema evolution stay consistent.
3. **Shared write rules:** optimistic locking/CAS, retries, TTL, and durability do not conflict across write paths.
4. **Shared business invariants:** validation, tenant authorization, edit/delete policies, and transactions are enforced at the service or domain layer.

### Contrasting Example

**Risky approach:**

~~~text
API A: repository.findById("customer::c-1001")
       -> modify fullName -> repository.save(entity with @Version)

Task B: SDK upsert("customer::c-1001", {"tier": "GOLD"})

Possible consequences:
  - Lose fullName, email, status, and other fields
  - Lose metadata used by Spring Data mapping
  - No longer guarantee expected write behavior with CAS/expiry
~~~

**Controlled approach:** Keep `tier` updates inside a service with an explicit contract; choose entity `save` with `@Version` or an appropriate sub-document/CAS mutation; always validate schema and permissions before writing. If an SDK gateway touches the same business entity as a Repository, document clearly which API is the authoritative writer for each change.

## 10. Reactive Repository, Reactive Template, and Reactive SDK

Spring Data Couchbase provides both synchronous and reactive APIs. Choose based on your application's execution model, not merely syntax preference.

| Synchronous Access | Reactive Access | Typical Return Types |
| --- | --- | --- |
| `CouchbaseRepository` | `ReactiveCouchbaseRepository` | `Optional<T>` / `List<T>` vs. `Mono<T>` / `Flux<T>` |
| `CouchbaseTemplate` | `ReactiveCouchbaseTemplate` | Object/list vs. Publisher |
| Java SDK sync | Java SDK async/reactive | Direct values vs. futures/publishers per API |

Reactive repository example:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByStatus(String status);
}
~~~

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveCustomerReadService {
    private final ReactiveCustomerRepository repository;

    public ReactiveCustomerReadService(
            ReactiveCustomerRepository repository) {
        this.repository = repository;
    }

    public Mono<Customer> get(String id) {
        return repository.findById("customer::" + id);
    }
}
~~~

`Mono` represents 0..1 result and `Flux` represents 0..n results. Because searching by `status` can match multiple customers, `Flux<Customer>` is the right choice.

Reactive fits well when maintaining a non-blocking I/O chain, especially in Spring WebFlux. However:

- Never call `block()` inside a WebFlux pipeline to extract synchronous values.
- Never assume switching to reactive makes an unindexed SQL++ query faster.
- When fetching multiple documents, control concurrency, backpressure, and timeouts.
- Do not wrap a blocking SDK call in `Mono.just(...)` and treat it as non-blocking access.

The SDK also has its own async/reactive APIs, whose syntax and resource models vary by version. Pick a consistent abstraction and mix only with a clear reason.

## 11. Data Requirements That Belong to No Single API

### 11.1. CAS and Concurrent Updates

Server-managed CAS detects **whether a document changed since the last read**. In Spring Data, `@Version` enables optimistic locking on supported operations; in the SDK, CAS options can be passed directly.

~~~text
Request A reads document (CAS = X)
Request B reads document (CAS = X)
A writes successfully -> CAS changes
B writes with CAS = X -> rejected if CAS no longer matches
~~~

CAS primarily guards a single document; it does not automatically turn operations across multiple documents into a transaction.

### 11.2. TTL and Expiry

TTL is metadata allowing a document to expire automatically. Adding an `"expiresAt"` JSON field from the application does not cause Couchbase to delete the document unless actual expiry is configured.

When Repository, Template, and SDK all write to the same document, align on:
- Should a TTL be set?
- On update, is expiry preserved or refreshed?
- Should carts/sessions have different lifetimes from customer profiles?

Exact expiry annotations/options and mutation behavior depend on SDK and Spring Data versions, so verify them before implementation.

### 11.3. SQL++ and Index Freshness

Reading by ID via KV differs from searching by field via SQL++ and a secondary index. Immediately after writing a document with `save`, reading by key can find it, whereas an index-backed query under default consistency may temporarily miss the mutation.

When read-your-writes is required for queries, consider scan consistency options like `request_plus` or mutation-token consistency where supported by your API/version, accepting the added latency. Calling a query from Template instead of Repository—or from the SDK—does not make index updates synchronous.

### 11.4. Transactions and Durability

Calling `save` and `replace` separately does not by default create an atomic transaction across multiple documents. If you must update inventory while creating an order, define transaction semantics and use the transaction capabilities supported by your Spring Data/SDK/Server version stack.

Durability governs how thoroughly a write must be acknowledged/persisted before succeeding; it is distinct from CAS and from SQL++ index consistency. These choices must come from business requirements, not from whether you use a "simple" Repository or "advanced" SDK.

## 12. When Should You Replace Repository with Template or SDK?

| Situation | What to Do | What Not to Assume |
| --- | --- | --- |
| Repository has a few readable derived queries | Keep the Repository | Adding Template just to shave unmeasured overhead |
| Many dynamic filter criteria | Build a DAO using Template or custom repository | Creating dozens of excessively long method names |
| Frequent updates to a deep JSON field | Evaluate SDK sub-document operations | Upserting a JSON fragment with only the changed field |
| Fine-grained CAS control on a single KV command | Use appropriate Spring Data support or SDK CAS | Blindly overwriting on conflict |
| Need Search Service and relevance scoring | Use the Search API/dedicated integration | Using `findById` or `LIKE` as a full FTS replacement |
| Query is slow due to missing index | Inspect query plan, indexes, and keyspace | Switching to SDK and expecting the slowness to vanish |
| Multiple commands must succeed together | Use a supported transaction API | Treating a sequence of `save` calls as a transaction |
| High-I/O WebFlux API | Prefer a consistent reactive pipeline | Mixing blocking calls onto the event loop |

### 12.1. Anti-Pattern: Check Existence Then Create

~~~text
if (!repository.existsById(id)) {
    repository.save(entity);
}
~~~

Two requests can both observe "does not exist" before either writes. If business rules forbid duplicate IDs, use a **conditional creation operation** or equivalent mechanism and handle conflicts directly. SDK `insert` means "create only if key does not exist"; in Spring Data, make sure you understand how new entities are detected and enforced at write time rather than relying on a prior existence check.

### 12.2. Anti-Pattern: Opening a Cluster on Every Request

~~~text
GET /customer/123
  -> Cluster.connect(...)
  -> bucket(...)
  -> collection(...)
  -> get(...)
  -> cluster.disconnect(...)
~~~

Doing this adds connection setup overhead, makes retry/timeout control harder, and wastes resources. In a Spring application, configure and manage the client/cluster lifecycle centrally, inject it into gateways, and reuse it.

## 13. Practical Exercise: Shopping Cart and Order History

A retail application exposes these APIs:

- `GET /carts/{customerId}`: get the current shopping cart.
- `POST /carts/{customerId}/items`: update items, possibly from multiple tabs concurrently.
- `GET /orders?status=PAID&from=...`: filter paid orders by time range.
- `GET /orders/{orderId}`: get order details.
- A background job needs to update a nested field inside the cart JSON.
- Guest sessions must automatically expire after 30 minutes.

### 13.1. Classifying Access Paths

| Feature | Access Path | Suggested API | Risks to Address |
| --- | --- | --- | --- |
| Read cart by ID derived from customerId | KV | Repository `findById` | Not found, authorization |
| Update items in cart | KV + concurrency | Repository `@Version` or SDK CAS | Lost updates |
| Filter orders by status/date | SQL++ + index | Repository `@Query` or Template | Indexes, pagination, consistency |
| Order detail by orderId | KV | Repository | Correct collection and key |
| Update nested JSON part | Sub-document KV | SDK if specialized features needed | Mapping, CAS, side effects |
| Expiring sessions | KV + expiry | API with appropriate TTL support | Avoid unintentionally resetting TTL |

### 13.2. Service Design

~~~mermaid
flowchart TD
    API["CartController"] --> S["CartService"]
    S --> R["CartRepository"]
    S --> M["CartMutationGateway (SDK when needed)"]
    API2["OrderController"] --> OS["OrderService"]
    OS --> OR["OrderRepository"]
    OS --> OQ["OrderQueryDao (Template)"]
    R --> DB[("Couchbase")]
    M --> DB
    OR --> DB
    OQ --> DB
~~~

A service should only use gateways that honor business contracts. For instance, `CartService` decides how conflicts are resolved; `CartMutationGateway` never arbitrarily overwrites the entire cart. `OrderQueryDao` needs indexes to filter orders; it has no business altering order amount validity based on a stale Search hit.

### 13.3. Self-Check Questions

1. **Does Repository use the Couchbase Java SDK underneath?** Yes, via Spring Data infrastructure.
2. **Does `CouchbaseTemplate` turn field-based lookups into KV gets?** No. When the ID is unknown and filtering by fields is required, SQL++/indexes are typically needed.
3. **Does writing JSON directly via the SDK automatically run Spring Data custom converters?** Do not assume so.
4. **Does `@Version` turn a multi-document update flow into a transaction?** No.
5. **Can a Reactive Repository fix a query that lacks an index?** No.
6. **Does fetching a document by key require a secondary index?** No, when the exact key is known.
7. **If the SDK upserts JSON containing only `tier`, what can be lost?** Remaining fields, mapping metadata, and prior write semantics.
8. **When the ID is known and you immediately need the newly saved document, which path should you prefer?** KV by ID, rather than re-querying by attribute unnecessarily.

## 14. Pre-Production Checklist

1. **Data addressing:** bucket, scope, collection, and document IDs are explicit and consistent across APIs.
2. **Mapping:** JSON format, type discriminators, custom converters, and schema versions remain compatible.
3. **API boundaries:** Repository for standard CRUD/queries; Template for flexible programmatic access; SDK for specialized features.
4. **Indexes:** every field-based SQL++ query has an index verified with `EXPLAIN` and representative data.
5. **Concurrency:** CAS/versioning and conflict resolution strategy are in place with bounded retries.
6. **Storage policies:** TTL, durability, and transactions match business requirements.
7. **Consistency:** query consistency requirements are defined where users write and immediately search.
8. **Runtime:** reused client connections, timeouts, metrics, logging/tracing, and clean exception mapping.
9. **Reactive:** non-blocking pipeline, bounded concurrency, no `block()` on event loops.
10. **Testing:** integration tests against real/equivalent Couchbase for mapping, queries, CAS conflicts, and expiry behavior.

## 15. Conclusion

**Repository**, **CouchbaseTemplate**, and the **Couchbase Java SDK** all connect to the same Couchbase platform at different levels of abstraction. Repositories keep entity operations concise, Templates provide flexible programmatic flows while preserving Spring Data mapping, and the SDK grants direct control over Couchbase operations and options.

The key when building a **Spring Data Couchbase** access layer is choosing APIs based on **read/write patterns and business requirements**: document IDs lead to KV; field filters lead to SQL++ and indexes; concurrent updates require CAS; ephemeral data requires TTL; multi-document invariants may require transactions; and reactive systems require non-blocking pipelines. Effective coexistence across all three APIs depends on keeping keyspace, metadata/mapping, and consistency rules aligned system-wide.
