# ReactiveCouchbaseRepository and ReactiveCouchbaseTemplate

In **SPRING_DATA_COUCHBASE**, an application can access Couchbase using either a synchronous model or a **reactive** model. With reactive access, data access operations are represented by Project Reactor publishers, primarily `Mono<T>` and `Flux<T>`. Two key entry points in Spring Data Couchbase are **`ReactiveCouchbaseRepository`**, which fits queries with a relatively stable contract, and **`ReactiveCouchbaseTemplate`**, which fits cases where you want more flexible control over Couchbase access operations.

This lesson belongs to the **Reactive Access** chapter and focuses on how to use, choose between, and combine these two APIs. The goal is not merely changing `Customer` to `Mono<Customer>` or `List<Customer>` to `Flux<Customer>`: you need to understand **when a query actually executes**, distinguish document ID access from SQL++ queries, handle empty results/errors, limit data, and account for indexes, TTL, CAS, transactions, and consistency. Bucket/scope/collection and document mapping remain foundational factors that determine whether a query reads the right data.

> **Key takeaway:** Reactive is a model for organizing and consuming I/O operations; it is **not a guarantee** that every query is faster, every request runs in parallel, or every consistency issue is automatically resolved.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish between `Mono` and `Flux`, and describe the `onNext`, `onComplete`, and `onError` signals according to Reactive Streams.
2. Declare `ReactiveCouchbaseRepository<Customer, String>` with CRUD operations and simple derived queries.
3. Identify scenarios where `ReactiveCouchbaseTemplate` or the `ReactiveCouchbaseOperations` interface should be used instead of expanding repository method names.
4. Write non-blocking pipelines with `map`, `flatMap`, `switchIfEmpty`, and `then`, with intentional error handling.
5. Understand why calling `subscribe()` arbitrarily or `block()` inside WebFlux request processing violates the model.
6. Distinguish key-value access by ID from SQL++ queries by field, along with secondary index requirements.
7. Handle cases properly when `findById` finds no document, when a query returns multiple documents, or when a JSON value is `NULL`/`MISSING`.
8. Control result counts, concurrency, backpressure, and execution time without assuming `Flux.take(n)` is equivalent to SQL++ `LIMIT n`.
9. Evaluate the impact of scan consistency, TTL, CAS/optimistic locking, and transactions in reactive flows.
10. Test flows with `StepVerifier` and integration tests against a dedicated Couchbase test collection.

## 2. What Does Reactive Mean in the Couchbase Access Layer?

Instead of calling a method and waiting until a `Customer` result arrives, a reactive operation typically returns a **description of asynchronous work**:

```java
Mono<Customer> customerMono = repository.findById(customerId);
```

At this point, `customerMono` is a publisher. Fetching data and emitting results follow the subscription rules of the publisher and the underlying implementation library. In typical reactive pipelines, Couchbase access begins when there is a subscriber; you should not treat creating a `Mono` variable as proof that the document has already been read.

### 2.1. Two Common Publisher Types

| Type | Maximum elements | Example |
| --- | --- | --- |
| `Mono<Customer>` | 0 or 1 element | Fetch a customer by ID, save a document. |
| `Flux<Customer>` | 0 to many elements | Find all customers in a given status. |
| `Mono<Long>` | 0 or 1 numeric value | Count documents via an appropriate API. |
| `Mono<Boolean>` | 0 or 1 Boolean value | Check existence. |
| `Mono<Void>` | Emits no payload; signals completion/error | Complete a delete command or a step requiring no return value. |

`Mono.empty()` emits no elements and completes normally; `Mono.error(error)` terminates with an error; `Mono.just(customer)` emits exactly one element and then completes. According to Reactive Streams, **`null` is not a valid element to emit via `onNext`**. Therefore, `Mono.empty()` must not be interpreted as "the document exists but a JSON field is null"; it typically represents **no result entity** for the read operation.

### 2.2. Three Signal Groups

```text
Subscriber                     Publisher
   |-- subscribe ----------------->|
   |<--------- onNext(customer) ---|   (0..N elements)
   |<--------- onComplete ---------|   (success)
      or
   |<--------- onError(error) -----|   (failure)
```

A publisher terminates with either **`onComplete` or `onError`**, never both. Cancelling a subscription is also different from success; it may stop consuming results, but it does not guarantee that a server-side task has been rolled back.

### 2.3. How Does Reactive Differ from Synchronous?

| Synchronous/imperative | Reactive |
| --- | --- |
| `Customer findById(...)` or `Optional<Customer>` | `Mono<Customer> findById(...)` |
| `List<Customer> findByStatus(...)` | `Flux<Customer> findByStatus(...)` |
| Result is awaited on the calling thread via a blocking API | Pipeline describes asynchronous work and emits signals to a subscriber |
| `try/catch` around synchronous operations | `onErrorResume`, `onErrorMap`, or handling at the subscriber/controller |
| Can loop with `for` over a `List` after loading | Uses Reactor operators to transform, limit, and combine publishers |

Reactive helps an application manage many in-flight I/O operations without holding one blocked thread per operation in the traditional model. However, Couchbase Server still has to read documents, execute SQL++, use indexes, and transfer data; reactive **does not eliminate database cost**.

## 3. Preparing Dependencies and Configuration

In a Spring Boot application using the reactive stack, the project typically includes the Spring Data Couchbase reactive dependency and WebFlux when reactive HTTP is needed. Starter names and versions must be verified against the application's own **Spring Boot release/BOM**.

**Illustrative** Gradle dependency declaration:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase-reactive")
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Do not add multiple starter sets side by side just to "have all the classes." If the project uses Spring MVC/Servlet or mixes reactive and blocking repositories, determine the actual architecture, how auto-configuration behaves, which dependencies are resolved, and how to avoid blocking reactive processing threads.

Configuration details to verify:

- Cluster endpoints and access credentials; the default bucket used by the application.
- Scope and collection selected by annotations or template/query options.
- Converters, type discriminators, and how JSON fields are stored.
- Couchbase Java SDK version, timeout configuration, and resource lifecycle.
- Secondary indexes required for field-based queries.
- Query scan consistency rules when querying by field right after a write.
- TTL/CAS write rules and transactions if required by business logic.

**Version-specific API note:** The fluent methods of `ReactiveCouchbaseTemplate` and how query options are configured may vary across Spring Data Couchbase releases. The template examples below illustrate intent and common API patterns; before copying them into a project, verify the exact interfaces of the version in use.

## 4. Document Model Used in This Lesson

Suppose an application manages multi-tenant customers in bucket `app`, scope `crm`, collection `customers`. A document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 50
}
```

Couchbase has a separate document ID, such as `customer::tenant-a::C001`. This ID does not need to be an `id` field inside the JSON body.

Java entity:

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    @Field
    private String status;

    @Field
    private String city;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Version
    private Long version;

    protected Customer() {
        // For document mapping.
    }

    // Business constructors, getters/setters omitted.
}
```

Here:

| Java Property | JSON/metadata |
| --- | --- |
| `id` | Couchbase document ID. |
| `tenantId` | JSON `tenant_id`. |
| `customerCode` | JSON `customer_code`. |
| `displayName` | JSON `display_name`. |
| `status` | JSON `status`. |
| `loyaltyPoints` | JSON `loyalty_points`. |
| `version` with `@Version` | Metadata used for optimistic locking/CAS according to Spring Data Couchbase and the configured version. |

With `@Version`, you need to test how the framework maps version/CAS and handles actual conflicts. **Do not assume the Java version field is a business write sequence number** or assume it is stored as a regular JSON field.

## 5. ReactiveCouchbaseRepository: Repository-Style API

A common interface for working with documents is:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByStatus(String status);

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );

    Flux<Customer> findByTenantIdAndCity(
        String tenantId,
        String city
    );
}
```

`ReactiveCouchbaseRepository<Customer, String>` specifies the entity type `Customer` and ID type `String`. It provides inherited reactive operations for CRUD and allows declaring several derived queries.

Typical API usage:

```java
Mono<Customer> byId = repository.findById("customer::tenant-a::C001");

Flux<Customer> active = repository.findByTenantIdAndStatus(
    "tenant-a",
    "ACTIVE"
);

Mono<Long> total = repository.count();

Mono<Boolean> exists =
    repository.existsById("customer::tenant-a::C001");

Mono<Customer> saved = repository.save(customer);

Mono<Void> deleted =
    repository.deleteById("customer::tenant-a::C001");
```

This snippet illustrates using **an injected `repository` instance**, not a standalone Java file. Inherited repository operations should be verified against the exact API of the version in use.

### 5.1. Reactive CRUD and Derived Queries Use Different Access Paths

`findById(id)` typically reads via **key-value** by document ID; `findByTenantIdAndStatus(...)` is typically translated by Spring Data Couchbase into **SQL++** over JSON fields. As a result, they have different index and consistency characteristics:

```text
findById(id)                      -> key-value read by document ID
findByTenantIdAndStatus(...)      -> SQL++ field query via Query Service
```

`findAll()` must also be evaluated based on how the backend executes it; on a large collection it should not be called just to build a UI list, even though the return type is `Flux`.

### 5.2. Derived Queries Still Depend on the Version

A name like `findByTenantIdAndStatus` is simple and easy to understand. For advanced keywords such as `ContainingIgnoreCase`, `Between`, `TopN`, `IsNull`, `deleteBy`, or nested arrays, verify that your Spring Data Couchbase version supports the exact syntax and semantics.

**Specifically:** Spring Data Commons' method-name parser may recognize a keyword even when the Couchbase query creator does not fully implement it. Being reactive does not automatically add keyword support just because the publisher returns `Flux`.

### 5.3. Do Not Use `findById` as a Tenant Check

A customer document ID may contain the tenant code, but relying solely on the ID string format from a request is not enough to enforce authorization. When multi-tenant isolation is required, the service must check permissions and verify the document's tenant after reading, or choose an API with explicit tenant constraints. Never let a `findById(id)` endpoint become a cross-tenant access path.

## 6. Building Reactive Pipelines Properly

A service receives the repository via constructor injection:

```java
package example.crm;

import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class CustomerService {

    private final ReactiveCustomerRepository repository;

    public CustomerService(ReactiveCustomerRepository repository) {
        this.repository = repository;
    }

    public Mono<Customer> getRequired(String id) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new NoSuchElementException("Customer not found: " + id)
            ));
    }

    public Flux<Customer> activeForTenant(String tenantId) {
        return repository.findByTenantIdAndStatus(
            tenantId,
            "ACTIVE"
        );
    }

    public Mono<Customer> save(Customer customer) {
        return repository.save(customer);
    }
}
```

This is the **compose and return** pattern, without subscribing inside the service. The layer receiving the publisher (for example, a Spring WebFlux controller or a task with a managed subscription) is responsible for consuming it.

### 6.1. `map`, `flatMap`, and `then`

Use `map` for a synchronous transformation of an emitted value:

```java
Mono<String> label = repository.findById(id)
    .map(customer -> customer.toString());
```

In this example, `toString()` only illustrates a transformation; in real systems, map to a display DTO to avoid accidentally exposing all fields.

Use `flatMap` when the next step returns another `Mono`:

```java
Mono<Customer> updated = repository.findById(id)
    .switchIfEmpty(Mono.error(
        new NoSuchElementException("Customer not found")
    ))
    .flatMap(customer -> repository.save(customer));
```

The `save` snippet above intentionally omits business field updates; in production code, update the desired properties and control CAS before writing.

Use `then` when you care about operation completion rather than the previous payload:

```java
Mono<Void> done = repository.deleteById(id)
    .then();
```

`then()` does not turn an error into success; errors still propagate down the pipeline unless swallowed by another operator.

### 6.2. Do Not Call `subscribe()` Inside a Service

Anti-pattern:

```java
public void saveAndForget(Customer customer) {
    repository.save(customer).subscribe();
}
```

Problems:

- The service returns `void` before knowing whether the write succeeded or failed.
- Errors can be silently ignored or become hard to correlate with the request.
- You lose control over cancellation flow, timeouts, and transaction context from the caller.
- It becomes difficult to test outcomes and perform intentional retries.

Proper approach:

```java
public Mono<Customer> saveCustomer(Customer customer) {
    return repository.save(customer);
}
```

Let the framework or a job orchestrator with a clear lifecycle manage the subscription.

### 6.3. Avoid `block()` in WebFlux

Anti-pattern:

```java
Customer c = repository.findById(id).block();
```

`block()` blocks the current thread until the publisher terminates; on a WebFlux request-handling path, it defeats non-blocking benefits and can throw an error if executed on an event-loop thread that forbids blocking.

In **controlled tests or boundary integration steps**, blocking may be used carefully, but in end-to-end reactive requests you should pass `Mono`/`Flux` through to the controller or the next caller layer.

## 7. ReactiveCouchbaseTemplate: A More Flexible API Than Repository

`ReactiveCouchbaseTemplate` is Spring Data Couchbase's template-model tool for reactive operations. The `ReactiveCouchbaseOperations` interface (when provided by the version in use) can be used to reduce direct coupling to the implementation.

The template is useful when:

- You do not want to create a separate repository method for many filter combinations.
- You want a **fluent API** for ID operations, criteria-based queries, or changing the return data shape.
- You need to combine query options, mapping, and query expressions more flexibly than a derived query name allows.
- You need clear boundaries between field queries and key-value operations.
- You want to keep complex SQL++ queries inside a testable data access layer.

### 7.1. Two Examples of ID Operations with Template

The fluent API pattern across Spring Data Couchbase versions supports calls similar to the following:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Mono;

public class CustomerTemplateReader {

    private final ReactiveCouchbaseTemplate template;

    public CustomerTemplateReader(ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Mono<Customer> getById(String id) {
        return template.findById(Customer.class).one(id);
    }
}
```

The exact API and signature of `findById(...).one(...)` must be verified against **the project's Spring Data Couchbase version**. The goal of this example is to show that the template still returns a publisher rather than loading data synchronously.

Write operations by ID can be expressed in the same fluent style:

```java
// Illustrative API pattern; check your running release.
Mono<Customer> inserted =
    template.insertById(Customer.class).one(newCustomer);

Mono<Customer> upserted =
    template.upsertById(Customer.class).one(existingCustomer);
```

These two calls are **not synonymous** in data policy:

- **Insert** intends only to create a new document; when the ID already exists, the appropriate API must report a conflict.
- **Upsert** intends to create if absent or update if present; it is unsuitable as a uniqueness mechanism when business rules must prevent overwriting.

When working with sensitive documents, explicitly decide between insert-only, replace/update with CAS, and business preconditions. Do not use upsert carelessly just because the code is shorter.

### 7.2. Querying via Template

A criteria-based property query pattern in versions supporting fluent queries:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Criteria;
import org.springframework.data.couchbase.core.query.Query;
import reactor.core.publisher.Flux;

public class CustomerTemplateSearch {

    private final ReactiveCouchbaseTemplate template;

    public CustomerTemplateSearch(ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Flux<Customer> byStatus(String status) {
        Query query = Query.query(
            Criteria.where("status").is(status)
        );

        return template.findByQuery(Customer.class)
            .matching(query)
            .all();
    }
}
```

This example shows a common API pattern; **verify imports, fluent methods, and property name mapping against your actual Spring Data Couchbase version** before compiling. Some releases have configuration variants or set query options differently.

Using template and repository can express the same `status = ?` intent, but do not assume **the generated SQL++ is identical** in projections, discriminators, index hints, or consistency. Inspect the actual query and integration test results.

## 8. Repository or Template: Choose by Problem

| Scenario | Prefer considering | Reason |
| --- | --- | --- |
| CRUD by document ID | `ReactiveCouchbaseRepository` | Concise API, clear contract. |
| Simple queries on a few fixed fields | Repository derived query | Reduces SQL++/boilerplate. |
| A few stable queries needing `@Query` | Repository with explicit methods | Centralizes the use case contract. |
| Many optional request filters | `ReactiveCouchbaseTemplate`/query builder | Easy to control dynamic predicate structure. |
| By-ID operations with explicit insert/upsert/replace | Template or SDK KV API | Distinguishes mutation semantics and CAS. |
| SQL++ queries with `ANY`, `UNNEST`, projections, aggregates | Template/query API or appropriate `@Query` | Avoids overly long and misleading method names. |
| FTS, SDK-specific queries, or deep diagnostics | Appropriate Couchbase SDK API | Uses the right engine and required options. |
| Multi-document operations needing transactions | Transaction API compatible with SDK/Spring Data | Reactive APIs alone do not provide atomicity. |

You do not have to pick **only one**. A repository can handle standard CRUD, while a dedicated read component uses the template for complex business queries. However, avoid creating two semantically identical query paths that return different results due to mapping, consistency, or tenant scoping.

### 8.1. Do Not Use Template to Bypass Tenant Policy

If the repository already has `findByTenantIdAndStatus`, rewriting it with the template must **retain the tenant condition from the authenticated context**. A query filtering only on `status` can return documents across all tenants. Security must never rely on callers "usually remembering to add the filter."

## 9. Couchbase SQL++ in Reactive Flows

Suppose a repository defines:

```java
Flux<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status
);
```

Illustrative SQL++ logic:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = $status;
```

This represents the **intent**, not the literal query sent by Spring Data Couchbase. The library may add ID/CAS metadata, discriminators, and placeholders depending on the version.

Note the distinction:

| Operation | Typical backend path | Common requirements |
| --- | --- | --- |
| `findById(id)` | Key-value by ID | Correct ID, read permission, KV consistency. |
| `findByTenantIdAndStatus(...)` | SQL++ Query Service | Secondary index, bindings, query scan consistency. |
| Template query by `Criteria` | SQL++ via fluent API | Index, projection/mapping, accurate predicate set. |
| Array lookups and aggregations | SQL++/FTS/appropriate API | Proper index and complex data semantics. |

Reactive access **does not mean every read goes through the same Couchbase API**. A bug where `findById` sees a document while querying by status does not immediately see it can come from **index update lag**, not because Reactor dropped an element.

### 9.1. Illustrative Index

Suppose the application includes a type discriminator condition via `_class`; one index to consider is:

```sql
CREATE INDEX ix_customer_type_tenant_status
ON `app`.`crm`.`customers` (
    `_class`,
    `tenant_id`,
    `status`
);
```

This index is illustrative only: Spring Data may use a different discriminator or a configuration without `_class`. You must capture the actual SQL++, check indexes, data distribution, and `EXPLAIN` before applying it.

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE";
```

Even when the backend returns a `Flux`, the server still has to scan/fetch the documents. Inspect the selected index, number of scanned items, and data transfer volume, rather than measuring only Java subscription time.

## 10. Empty Results and Errors: Designing a Clear Contract

### 10.1. Missing Document Is Empty Completion

For the operation:

```java
Mono<Customer> result = repository.findById(id);
```

If the ID does not exist, the standard behavior is `Mono.empty()` rather than emitting `null`. At the API layer, this can be translated into a domain error or HTTP 404.

```java
import java.util.NoSuchElementException;
import reactor.core.publisher.Mono;

Mono<Customer> required = repository.findById(id)
    .switchIfEmpty(Mono.error(
        new NoSuchElementException("Customer not found")
    ));
```

Do not use `defaultIfEmpty(null)`: Reactive Streams does not allow emitting `null`.

### 10.2. Database Errors Are Not "No Data"

Anti-pattern:

```java
// Dangerous: masks query/index/network failures as an empty list.
Flux<Customer> customers = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .onErrorResume(error -> Flux.empty());
```

This makes the UI show "no customers" even though Couchbase may be timing out or encountering an index error.

Instead, classify errors based on actual recoverability, log/record metrics in a controlled way, and return an appropriate error:

```java
Flux<Customer> customers = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .doOnError(error -> metricsRecorder.recordQueryFailure(error));
```

`metricsRecorder` is **an illustrative object to be implemented by the application**, not a built-in Spring Data Couchbase API. `doOnError` only observes the error; it does not swallow errors or replace a recovery policy.

### 10.3. Retries Are Not Always Safe

For idempotent read queries, retrying can be acceptable when bounded by retry count, duration, and transient error classification. For **writes/deletes**, blind retries can cause duplicate writes, CAS conflicts, or double business processing if the earlier operation already completed on the server while the response was lost.

A safe rule: only retry according to mechanisms allowed by the operation/SDK version, with **idempotency** or conditions confirming final state. Never attach an unbounded `retry()` to every publisher.

## 11. Composing Operations and Handling Concurrency

### 11.1. Do Not Use `map` for Inner Reactive Calls

Avoid writing:

```java
Mono<Mono<Customer>> nested = repository.findById(id)
    .map(customer -> repository.save(customer));
```

The code above creates **a publisher nested inside a publisher**, not a coordinated stream returning the `Mono<Customer>` from save.

Use `flatMap` when the callback returns a publisher:

```java
Mono<Customer> saved = repository.findById(id)
    .flatMap(customer -> repository.save(customer));
```

This example omits business modifications to illustrate the type shape. When updating real data, handle optimistic locking/versioning.

### 11.2. `flatMap` Can Run Multiple Tasks Concurrently

Suppose a stream of IDs needs to fetch multiple documents:

```java
Flux<String> ids = Flux.just(
    "customer::tenant-a::C001",
    "customer::tenant-a::C002",
    "customer::tenant-a::C003"
);

Flux<Customer> customers = ids.flatMap(
    repository::findById,
    4 // Limit the number of concurrently active inner publishers.
);
```

`flatMap` can **change the emission order** compared to the input ID order. If ordering must be preserved, consider `concatMap` or `flatMapSequential` and evaluate the performance trade-off.

The concurrency limit must be derived from Couchbase load, connection limits, application resources, and latency targets. Do not arbitrarily set concurrency to hundreds for a bulk write job assuming reactive will make the server handle load better.

### 11.3. Do Not Write Read-Modify-Save Without Concurrency Control

```java
Mono<Customer> changed = repository.findById(id)
    .flatMap(customer -> {
        // Update business properties here.
        return repository.save(customer);
    });
```

Two requests can read the same document, modify it concurrently, and both save. If you need protection against lost updates, use `@Version`/CAS and handle conflicts according to Spring Data Couchbase/SDK. A sequential reactive pipeline only defines **ordering within that single request's pipeline**; it does not lock the document against other requests.

## 12. Backpressure and Limiting Results

**Backpressure** allows a subscriber to regulate demand for elements, but remember that underlying layers can have their own buffering, network behavior, and execution plans. `Flux` does not guarantee that the Query Service reads only the exact number of documents the subscriber just requested.

Example:

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .take(10);
```

`take(10)` limits the number of elements **emitted to the subscriber** in the pipeline. It **does not prove** that SQL++ has `LIMIT 10` or that the index scanned only 10 documents. If the backend already executed a query returning many records, the application can still incur significant cost before cancelling.

To optimize the database side as well, you should:

1. Define **sufficiently selective filter predicates**.
2. Request **a query-side limit** using an API supported by your version.
3. Use `ORDER BY` with a deterministic tie-breaker key when picking "the first 10 records."
4. Check indexes and `EXPLAIN`.
5. Only then use `Flux` to consume the bounded results appropriately.

### 12.1. `TopN` and `Pageable` on Reactive Repositories

You can try a derived query signature expressing a limit intent:

```java
// Check TopN keyword support in your actual Spring Data Couchbase version.
Flux<Customer> findTop10ByTenantIdAndStatusOrderByCustomerCodeAsc(
    String tenantId,
    String status
);
```

A form accepting `Pageable` can also be evaluated according to the API provided by your version:

```java
// Check Pageable parameter support in reactive repositories.
Flux<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status,
    org.springframework.data.domain.Pageable pageable
);
```

Do not assume `Mono<Page<Customer>>` is a supported reactive derived query return type just like in imperative repositories. In many reactive designs, the total count is fetched by a **separate** count publisher when the application needs a total.

### 12.2. Avoid Unordered Pagination

SQL++ does not guarantee document ordering without `ORDER BY`. For offset pagination, use a sort with a deterministic secondary key; for very large datasets, consider keyset/cursor pagination depending on API capabilities.

Reactive does not create an immutable snapshot between two requests. Documents can be added, deleted, updated, or expire via TTL between page fetches.

## 13. SQL++ Scan Consistency and Freshly Written Data

A common source of confusion:

```text
repository.save(customer)       -> completes successfully
repository.findById(id)         -> can see the document via key-value
repository.findByStatus(...)    -> SQL++/index may not see it immediately
```

Couchbase updates indexes serving field queries through a different processing path than KV. With a query scan consistency that does not wait for the latest mutations, SQL++ results may not yet reflect freshly written changes.

A pipeline:

```java
Mono<Customer> savedThenRead = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

has the order **save completes before reading by ID**. However, if you replace `findById` with `findByStatus`, chaining with `flatMap` **does not force the index to wait for updates**.

When business logic requires read-your-own-write via queries, evaluate an appropriate scan consistency, such as the equivalent of `REQUEST_PLUS` if supported by your SDK/Spring Data version. Stronger consistency can increase wait latency; the choice must be driven by actual requirements, not just to make tests "pass easily."

### 13.1. Distinguish Three Sources of Changing Results

- **Index lag:** the document was written, but SQL++ does not see it yet at the current consistency level.
- **TTL:** the document has expired, so it may no longer exist.
- **Concurrency:** the document was updated/deleted while the pipeline was running.

No Reactor operator fixes all three issues automatically. You must check JSON data, query options, mutation outcomes, and execution timing.

## 14. TTL, CAS, and Transactions in Reactive

### 14.1. TTL/expiration

TTL is a document lifecycle property in Couchbase. An expired customer can cause `findById` or field queries to complete empty even when Java logic has not changed.

When creating/updating documents via template or repository, check how expiration is configured on the entity, bucket/collection, and SDK for your version. Do not assume `save` automatically preserves TTL across every write path; expiration policy must be tested specifically on the mutation path in use.

### 14.2. CAS and Optimistic Locking

Couchbase uses **CAS** to detect whether a document was modified between two points in time. Spring Data Couchbase can map optimistic locking via `@Version` as shown in the example entity.

If two subscribers read the same `Customer` and both perform an update:

```text
A: read version V1
B: read version V1
A: save -> succeeds, version changes
B: save with old version -> may be rejected due to conflict
```

Verify the exact optimistic locking mechanism and exception in your application's version. Do not retry conflicts by resending the stale object endlessly; decide whether business rules allow re-reading and re-applying the change.

### 14.3. Reactive Transactions

A pipeline like `repository.findById(id).flatMap(repository::save)` **does not create a transaction**. Similarly, `zip`, `then`, or `concatMap` are publisher coordination operators; they do not automatically guarantee atomicity across Couchbase mutations.

If business logic requires atomic multi-document changes, use the transaction API supported by **your exact Couchbase SDK and Spring Data Couchbase versions** in a reactive context, within the allowed limits on duration, size, and operations. Do not add `@Transactional` and assume every publisher and DML operation joins the same transaction.

## 15. Designing Non-Blocking WebFlux Controllers

When using Spring WebFlux, a controller can return the publisher directly:

```java
package example.crm;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final ReactiveCustomerRepository repository;

    public CustomerController(ReactiveCustomerRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<Customer>> getById(
            @PathVariable String id) {

        return repository.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

This example only illustrates publisher chaining and HTTP 404. In a real system:

- Enforce tenant authentication/authorization so an arbitrary ID cannot access another tenant's data.
- Do not return the raw entity containing internal fields or CAS/version if the API only needs specific fields.
- Map Couchbase errors to HTTP responses according to policy; do not mask system errors as 404.
- Add appropriate timeouts and load limits, with request ID/trace observability.

The controller does not need `subscribe()` or `block()` to "trigger the query"; WebFlux manages the subscription when writing the response.

## 16. Testing with StepVerifier

Project Reactor provides `StepVerifier` to assert the signals emitted by a publisher. For reactive repositories, tests must not only check a Java object, but also verify **whether the publisher completes or signals an error**.

The example assumes a customer has been seeded with a known ID:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveCustomerRepositoryIT {

    @Autowired
    ReactiveCustomerRepository repository;

    @Test
    void findExistingCustomerEmitsOneAndCompletes() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::C001")
            )
            .assertNext(customer -> assertThat(customer.getId())
                .isEqualTo("customer::tenant-a::C001"))
            .verifyComplete();
    }

    @Test
    void findMissingCustomerCompletesEmpty() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::MISSING")
            )
            .verifyComplete();
    }
}
```

This example is an **integration test skeleton**, not a self-contained test that can run without a test cluster, indexes, seed/cleanup fixtures, and proper Spring Boot configuration. Always use a dedicated test collection; never write to or delete production data.

### 16.1. Testing Errors and Mutation Outcomes

Example verifying a publisher emits an error:

```java
StepVerifier.create(
        Mono.<Customer>error(
            new IllegalStateException("simulated failure")
        )
    )
    .expectError(IllegalStateException.class)
    .verify();
```

This is a **pure** Reactor test illustrating error assertions; it does not prove that Couchbase throws `IllegalStateException` in a specific situation. For real database failures, assert the exception type observed from your SDK/mapper version.

For save/delete, test the document before and after the operation, checking ID and CAS when needed. Never conclude "saved" simply because `Mono<Customer>` was constructed without a subscription or completion result.

### 16.2. Tests After Seeding Data Must Account for Consistency

If a test seeds via key-value and immediately calls a derived SQL++ query, the index may not be updated yet. Use scan consistency or conditional waiting with an appropriate timeout, rather than sleeping for a fixed duration and hoping the query sees the data.

A minimal test suite should cover:

| Case | Assertion |
| --- | --- |
| Existing ID | `Mono` emits one correct entity and completes. |
| Missing ID | `Mono` completes empty as contracted. |
| Query with no matches | `Flux` completes without emitting entities. |
| Query with multiple matches | Exact set of IDs, not relying on order without `Sort`. |
| Query with `Sort`/limit | Correct order and query-side limit verified by SQL++ evidence. |
| `NULL`/`MISSING` field values | Do not confuse JSON field states with an empty publisher. |
| Index/timeout errors | Publisher emits an error rather than turning into an empty list. |
| Concurrent writes | Optimistic locking/CAS handles conflicts per contract. |
| Document TTL | Expiration behavior is explicitly tested. |
| Subscription cancellation | Resources are released per API/SDK; do not infer delete/transaction rollback. |

## 17. Observability and Error Handling in Operations

A reactive system requires observability **on both the Java side and the Couchbase side**:

- Request/trace ID and use case name.
- Duration from subscription to response; distinguish network wait, Query Service time, and mapping time.
- Operation type: KV read/write or SQL++ query.
- Number of emitted documents, result limits, and completion time.
- Timeout rates, index errors, CAS conflicts, retries, and cancellations.
- Scan consistency and query options when diagnostics are needed.
- Application resources: event-loop threads, memory/buffering, and concurrency.
- Query plans and secondary indexes on representative data.

**Avoid logging sensitive data:** Do not print full customer documents, tokens, passwords, or query bind values containing personal information in default logs. Use test fixtures and redaction.

### 17.1. Common Issues

| Symptom | Causes to investigate |
| --- | --- |
| `Mono` does not "run" | No subscription, or the pipeline was not returned/consumed. |
| Endpoint hangs or low throughput | `block()`/blocking work on the event loop; slow database/index. |
| `Flux` returns fewer items than expected | `take`/filter in the pipeline, query `LIMIT`, NULL/MISSING, index lag. |
| `findById` sees the document but `findByStatus` does not | Different KV vs. SQL++ paths, scan consistency, discriminator, or index. |
| `No index` error or query timeout | Missing/wrong secondary index, large scan, timeout. |
| Save/delete fails after read | CAS conflict, expired document, or modified/deleted by another request. |
| Returns empty on database error | `onErrorResume(... -> Flux.empty())` swallowed the error. |
| Returns another tenant's data | Template filter/query missing tenant condition or authorization check. |
| High RAM usage despite `Flux` | Pipeline buffering/collecting too much, slow downstream, or large backend result set. |
| Write executes twice | Multiple subscriptions, `retry`, or incorrect lifecycle dependency handling. |

### 17.2. `collectList()` Negates Streaming Benefits on Large Sets

```java
Mono<java.util.List<Customer>> all = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .collectList();
```

`collectList()` gathers **all elements** of the publisher into a list before emitting `Mono<List<Customer>>`. On large datasets, this can consume as much memory as receiving an unbounded list in a synchronous API.

Use it only when the dataset is clearly bounded/selective; for paginated UIs, enforce limits at the Query Service. Reactive does not automatically mean constant memory usage.

## 18. Practice Scenario: Active Customer List

Requirement:

> An endpoint returns at most 20 ACTIVE customers for the authenticated tenant, ordered by customer code ascending, without blocking threads and without leaking other tenants' data.

### Step 1 — Finalize Filters and Ordering

```text
WHERE tenant_id = authenticatedTenant
  AND status = "ACTIVE"
ORDER BY customer_code ASC
LIMIT 20
```

The tenant must come from the server-side authenticated context. `customer_code` needs valid values and stable ordering rules; if codes can collide, add a unique tie-breaker key.

### Step 2 — Choose the API

If your Spring Data Couchbase version supports the `Top20` derived query and maps it properly, you can test the method:

```java
Flux<Customer> findTop20ByTenantIdAndStatusOrderByCustomerCodeAsc(
    String tenantId,
    String status
);
```

If filters/pagination become dynamic or the keyword is not supported as intended, use the template/query API with verified SQL++/criteria and query limit.

### Step 3 — Check Indexes

A candidate index targeting the tenant/status filter and code sort:

```sql
CREATE INDEX ix_customers_tenant_status_code
ON `app`.`crm`.`customers` (
    `tenant_id`,
    `status`,
    `customer_code`
);
```

If the Spring Data-generated query adds a discriminator, evaluate the index against the actual predicate. Run `EXPLAIN` to confirm the chosen index and appropriate scan/sort/limit behavior. Do not copy an example index without reviewing workload, data types, and Server version.

### Step 4 — Write a Service That Only Composes the Publisher

```java
public Flux<Customer> firstActiveCustomers(String tenantId) {
    return repository
        .findTop20ByTenantIdAndStatusOrderByCustomerCodeAsc(
            tenantId,
            "ACTIVE"
        );
}
```

Do not call `block()`, `subscribe()`, or `collectList()` by default inside the service.

### Step 5 — Test

Create fixtures across two tenants and multiple statuses:

| ID | Tenant | Status | Customer code | Returned? |
| --- | --- | --- | --- | :---: |
| `c01` | tenant-a | ACTIVE | C001 | ✓ |
| `c02` | tenant-a | SUSPENDED | C002 | ✗ |
| `c03` | tenant-b | ACTIVE | C003 | ✗ |
| `c04` | tenant-a | ACTIVE | C004 | ✓ |
| `c05` | tenant-a | ACTIVE | C005 | ✓ |

Verify `Flux` emits only `c01, c04, c05` in code order and then completes. Next, add more than 20 qualifying documents to prove **the limit does not exceed 20** and that the query actually applies the limit on the Couchbase side. Include null/missing data and timestamps/TTLs if business flows can encounter those states.

## 19. Self-Check Exercises

### Exercise A — Repository or Template?

A screen has two fixed filters: `tenantId` and `status`. Which API do you pick first?

**Hint:** Start with `ReactiveCouchbaseRepository` using a simple method if the keywords are supported and indexed appropriately. You do not need the template just because the application is reactive.

### Exercise B — Many Optional Criteria

A reporting screen has user-selected filters for city, point threshold, date range, status list, and sorting. Is creating dozens of long method names a good idea?

**Hint:** Consider `ReactiveCouchbaseTemplate`/query builder to construct predicates cleanly. Ensure tenant constraints, parameter binding, sort whitelisting, and size limits.

### Exercise C — Empty Publisher

`repository.findById(id)` completes without emitting any elements. Can you conclude the document exists with a JSON null `city` field?

**Answer:** No. An empty publisher typically indicates **no result entity**; a null/missing field state is a separate matter.

### Exercise D — `take(10)`

A `Flux` from a SQL++ query returning thousands of documents has `.take(10)` chained on it. Is Couchbase guaranteed to scan only 10 documents?

**Answer:** No. `take` limits elements delivered to the subscriber; you need SQL++ `LIMIT` and a suitable index to reduce server-side work.

### Exercise E — Write Then Query

`save(customer)` completes, `findById` sees the document, but `findByStatus` does not see it yet. Did Reactor lose an event?

**Answer:** Not enough evidence. Check namespace/discriminator and query scan consistency/index updates. The two operations typically use different KV and SQL++ paths.

### Exercise F — Two Requests Updating Concurrently

Two subscribers read the same customer and update points. Why is `flatMap` not enough to prevent lost updates?

**Answer:** `flatMap` orders operations within each pipeline; it does not lock documents across requests. You need CAS/optimistic locking, conflict handling, and a business-defined retry decision.

### Exercise G — Swallowing Errors

Why can `onErrorResume(e -> Flux.empty())` be dangerous in a customer search API?

**Answer:** It turns database errors into an empty result set, causing the system to falsely report "no customers" and hide outages.

### Practical Checklist

| Question | What to verify |
| --- | --- |
| Did you choose the reactive API matching dependencies/version? | Supported repository/template and signatures. |
| Is the entity mapped to the right namespace and JSON fields? | `@Document`, `@Scope`, `@Collection`, `@Field`. |
| Is the query by ID or by field? | KV differs from SQL++/indexes and consistency. |
| Is the publisher subscribed to by the lifecycle-owning layer? | No dropped operations, no arbitrary `subscribe()`. |
| Is `block()` used on WebFlux requests? | Avoid blocking the event loop. |
| Are empty and error handled differently? | Do not turn a database outage into 404/empty list. |
| Do queries enforce tenant filtering on every branch? | Prevent cross-tenant reads. |
| Are `LIMIT`/`ORDER BY` applied server-side? | Do not rely solely on `Flux.take`. |
| Are `collectList`/`buffer` bounded? | Control memory and backpressure. |
| Do indexes and `EXPLAIN` meet requirements? | Avoid oversized scans/sorts. |
| Are uniqueness/CAS constraints enforced on writes? | `save`/upsert does not automatically enforce uniqueness. |
| Do scan consistency/TTL fit read-after-write needs? | Explains why queries may not immediately see writes. |
| Are real transactions used if multi-document atomicity is needed? | Reactor operators do not create transactions. |
| Do `StepVerifier` and real Couchbase tests exist? | Verify results, errors, subscriptions, and concurrency. |

## 20. Summary

**`ReactiveCouchbaseRepository`** fits CRUD and relatively stable queries via a repository interface. **`ReactiveCouchbaseTemplate`** provides more flexible control over queries and mutations, especially when filters are dynamic or a fluent API is needed. Both integrate with **Project Reactor** via `Mono`/`Flux`, while still relying on Couchbase KV/Query Service, document mapping, namespaces, and indexes as the underlying data mechanisms.

True reactive design means **returning publishers instead of subscribing early**, **never blocking the event loop**, distinguishing **empty from error**, managing **concurrency/backpressure**, limiting results in **server-side queries**, and verifying consistency/TTL/CAS/transactions on your running version. Choosing repository or template is not the end goal; the goal is a Couchbase access layer that is **business-correct, observable, efficient, and safe to operate**.
