# Return Types: Optional, Lists, and Missing Results

In the **Repository** chapter of **SPRING_DATA_COUCHBASE**, after defining entities and Couchbase access methods, an important question arises: **what should a method return when no document is found?** The repository layer must represent this case accurately so services, APIs, and user interfaces handle it consistently.

Spring Data Couchbase can read a single document by key via the **KV API**, or search for multiple documents by JSON fields via **SQL++**. Consequently, the return type affects not only Java syntax, but also **expected result cardinality**, "not found" semantics, error handling, and pagination capabilities.

This lesson focuses on `Optional<T>`, collection result types such as `List<T>`, `Iterable<T>`, `Page<T>`, and missing-result cases, while connecting them to document key design, bucket/scope/collection, SQL++ indexes, TTL, CAS, and reactive APIs in the data access layer.

## 1. Learning Objectives

After this lesson, you can:

- Use `Optional<Customer>` to represent **presence or absence of a single document** looked up by ID.
- Use `List<Customer>` to represent **0 to many results** from a query.
- Distinguish `Optional.empty()`, `List.of()`, and **execution errors** such as timeouts, missing indexes, or mapping conflicts.
- Recognize when a query method declaring `Optional<T>` may encounter **more than one result**, and why `Optional` does not enforce uniqueness in data.
- Design services/APIs that handle not-found, empty lists, and connection errors differently.
- Understand the reactive repository equivalents: `Mono<T>`, `Flux<T>`, `Mono.empty()`, and `Flux.empty()`.

## 2. First, Determine How Many Results the Query Expects

The return type should be chosen based on **data semantics**, not solely on how a UI screen renders data.

| Application question | Example method | Suitable return type | If no results exist |
| --- | --- | --- | --- |
| What is the document with exact key `customer::tenant-a::C102`? | `findById(id)` | `Optional<Customer>` | `Optional.empty()` |
| Is there exactly one customer for a tenant and customer code pair? | `findByTenantIdAndCustomerCode(...)` | `Optional<Customer>` when data guarantees at most one row | `Optional.empty()` |
| Which ACTIVE customers does tenant A have? | `findByTenantIdAndStatus(...)` | `List<Customer>` | Empty list |
| Fetch a set of documents for selected IDs | `findAllById(ids)` | `Iterable<Customer>` per CRUD contract | Empty Iterable |
| Browse a large list page by page | `findByTenantId(..., Pageable)` | `Page<Customer>` or supported pagination type | Empty page |
| Check whether a document with the key exists | `existsById(id)` | `boolean` | `false` |
| Count documents matching criteria | `countByTenantId(...)` | `long` | `0` |

Remember **three distinct situations**:

1. **Not found, valid operation:** a normal result; return `Optional.empty()`, an empty collection, `false`, or `0`.
2. **Unexpectedly multiple results:** if the application expects at most one document yet the query matches multiple documents, this is a **cardinality** or data-inconsistency issue, and should not silently pick the first row.
3. **Operation could not execute:** connection failure, timeout, missing index, insufficient permissions, or mapping error. This is an **error**, not an empty result.

Never catch all exceptions and return `Optional.empty()`, because doing so turns system failures into a false claim that the document does not exist.

## 3. Example Model: Document Key and JSON Fields

Suppose the application uses:

```text
Bucket:      appdata
Scope:       sales
Collection:  customers
```

First customer document:

```text
Document key: customer::tenant-a::C102
```

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh",
  "status": "ACTIVE"
}
```

Second document:

```text
Document key: customer::tenant-a::C103
```

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C103",
  "displayName": "Minh",
  "status": "INACTIVE"
}
```

Couchbase keeps the **document key** separate from the JSON payload. Spring Data uses `@Id` to map the key. The `customerCode` field is merely business data; it does not automatically become the lookup key for `findById`.

For example, `repository.findById("C102")` does **not** access the document with key `customer::tenant-a::C102`. You must supply the exact key or query by the `customerCode` property.

## 4. Declaring Entity and Repository

### 4.1. The `Customer` Entity

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String customerCode;

    @Field
    private String displayName;

    @Field
    private String status;

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(
            String id,
            String tenantId,
            String customerCode,
            String displayName,
            String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

- `@Document` marks this as a Couchbase entity.
- `@Id String id` holds the **document key**, independent of the `customerCode` value inside the JSON.
- `@Scope` and `@Collection` choose where documents map; the bucket comes from connection configuration.
- `@Version` supports CAS optimistic locking on writes; it **does not decide** whether `findById` returns `Optional` or a list.

Assume the bucket, scope, collection, and permissions are already configured. Adding annotations does not automatically create the keyspace on the server.

### 4.2. Repository Declared by Expected Cardinality

```java
package com.example.customer;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    // Find at most one customer by business identifier:
    Optional<Customer> findByTenantIdAndCustomerCode(
            String tenantId, String customerCode);

    // Return 0..n customers for tenant and status:
    List<Customer> findByTenantIdAndStatus(
            String tenantId, String status);

    // Return 0..n customers for tenant:
    List<Customer> findByTenantId(String tenantId);

    // Count customers belonging to a tenant:
    long countByTenantId(String tenantId);
}
```

Inherited methods like `findById`, `existsById`, and `findAllById` operate by document key. Methods like `findByTenantId...` are **derived queries**, typically executed via SQL++ and requiring appropriate indexes.

Declaring `Optional<Customer> findByTenantIdAndCustomerCode(...)` expresses **an expectation of at most one result at the Java layer**, but does not create a unique index/constraint on those two JSON fields. Uniqueness must be enforced through document key conventions and appropriate business design.

## 5. `Optional<T>`: A Single Document That May Not Exist

### 5.1. `findById` Returns `Optional<Customer>`

```java
String key = "customer::tenant-a::C102";
Optional<Customer> found = repository.findById(key);
```

Two valid cases:

- Key exists and document maps cleanly: `found.isPresent() == true`.
- Key does not exist in the collection selected by the repository: `found.isEmpty() == true`.

`Optional<Customer>` is a **wrapper object**; the Optional result itself should never be `null`. `Optional.empty()` indicates no `Customer` object exists, not a `Customer` whose fields are all `null`.

Safe reading:

```java
Optional<Customer> found =
        repository.findById("customer::tenant-a::C102");

found.ifPresent(customer ->
        System.out.println(customer.getDisplayName()));
```

Or convert into a business-required result:

```java
Customer customer = repository.findById(
        "customer::tenant-a::C102")
    .orElseThrow(() ->
        new CustomerNotFoundException(
            "Customer not found"));
```

In the example above, `CustomerNotFoundException` is an application-defined exception; its implementation appears in the service section.

### 5.2. Do Not Call `get()` Without Checking

Error-prone style:

```java
// May throw NoSuchElementException when the key does not exist:
Customer customer = repository.findById(key).get();
```

Replace with one of these options:

```java
// When not found is normal:
repository.findById(key)
        .ifPresent(this::processCustomer);

// When existence is required:
Customer customer = repository.findById(key)
        .orElseThrow(() -> new CustomerNotFoundException(key));

// When transforming data if present:
Optional<String> displayName = repository.findById(key)
        .map(Customer::getDisplayName);
```

`this::processCustomer` is only illustrative inside a class defining a `processCustomer(Customer)` method. Without such a method, pass a lambda directly as in the previous example.

### 5.3. `orElse` Differs from `orElseGet`

```java
Customer fallback = new Customer(
        key, "tenant-a", "C102", "Unidentified", "UNKNOWN");

// fallback is constructed before orElse runs:
Customer first = repository.findById(key)
        .orElse(fallback);

// Supplier is invoked only when Optional is empty:
Customer second = repository.findById(key)
        .orElseGet(() -> new Customer(
                key, "tenant-a", "C102",
                "Unidentified", "UNKNOWN"));
```

`orElse(...)` evaluates its argument before deciding whether to use it; `orElseGet(...)` invokes the supplier only when no value is present. However, in the data access layer, **do not fabricate a fake customer** when business logic genuinely needs to know the document does not exist. Fallback data may suit display logic, but must be kept distinct from entities actually stored in Couchbase.

### 5.4. `Optional.empty()` Does Not Prove a Customer Exists Nowhere

A `findById(key)` returning an empty Optional means no document was found for **the current key and collection** at the time of the operation. Check further when the result is unexpected:

- Does the key follow the exact prefix and casing rules?
- Is the repository mapped to the right bucket, scope, and collection?
- Was the document deleted or expired via TTL?
- Does the data reside in another collection?

An empty result is an accurate fact within a specific access scope, not a global proof that the customer code was never saved.

## 6. `List<T>`: Queries That May Return 0 to Many Documents

Returning a list represents zero results, one result, and many results uniformly without changing the return type.

```java
List<Customer> active = repository
        .findByTenantIdAndStatus("tenant-a", "ACTIVE");

if (active.isEmpty()) {
    System.out.println("No ACTIVE customers");
} else {
    for (Customer customer : active) {
        System.out.println(customer.getCustomerCode());
    }
}
```

In Spring Data repository contracts, methods declared to return a collection normally return an **empty collection** when no items match, rather than returning `null`. Thus, `isEmpty()` and `size()` are the natural handling style.

| Actual result | Value of `List<Customer>` | Appropriate behavior |
| --- | --- | --- |
| No customer matches criteria | `[]` | Show "No results yet"; API returns `[]` |
| Exactly one customer | `[customerA]` | Iterate one element |
| Three customers | `[customerA, customerB, customerC]` | Iterate three elements; paginate if needed |
| SQL++ timeout/missing index | Exception | Handle system error; **do not** return a fake `[]` |

### Do Not Turn an Empty List into "Tenant Does Not Exist"

For example, `findByTenantIdAndStatus("tenant-a", "INACTIVE")` returning an empty list does not prove tenant A does not exist. It only means no customer matched **both predicates** within the query's scope and consistency.

If an API must return `404` when a **tenant** does not exist, that is a business decision requiring a dedicated tenant verification source, not inferred from the customer list.

### Lists Have No Guaranteed Default Order

`List` preserves the order **of received results**, but SQL++ results without `ORDER BY` are not guaranteed stable. If users expect results ordered by name or creation date, specify sorting explicitly in the query/repository; do not rely on incidental index order.

## 7. `Optional<T>` in Derived Queries: Do Not Ignore Cardinality Constraints

Unlike `findById`, which targets **a single unique key**, a derived query searching by JSON fields can match multiple documents.

Suppose there are two documents:

```text
customer::tenant-a::C102
imported-customer::tenant-a::C102
```

Both contain:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102"
}
```

When calling:

```java
Optional<Customer> result =
        repository.findByTenantIdAndCustomerCode(
                "tenant-a", "C102");
```

a method declared to return **at most one entity** can fail because **multiple rows actually match** (for example, an `IncorrectResultSizeDataAccessException`-family error depending on version/execution path). It should not silently pick an arbitrary document and treat it as unique.

**Do not use `Optional` to enforce uniqueness.** Proper ways to ensure uniqueness typically include:

1. Derive the document key from the `tenantId` and `customerCode` pair, e.g., `customer::tenant-a::C102`.
2. When creation must be unique, use an atomic insert-only operation to reject duplicate keys.
3. If you only need a single document whose key is known, access it via `findById(key)`.
4. If querying by JSON fields is necessary, establish uniqueness controls and handle violations; use `List` when multiple results are valid.

In some query APIs, adding `LIMIT 1` restricts the output to one row. However, that **does not prove uniqueness** and is unsuitable when business rules require detecting duplicate data.

## 8. `Iterable<T>` and Accessing Multiple IDs

CRUD methods such as `findAllById(Iterable<ID>)` may return `Iterable<Customer>` per the interface contract:

```java
List<String> keys = List.of(
        "customer::tenant-a::C101",
        "customer::tenant-a::C102",
        "customer::tenant-a::C999");

Iterable<Customer> found = repository.findAllById(keys);

for (Customer item : found) {
    System.out.println(item.getId());
}
```

If key `C999` does not exist, the entire call does not fail: the returned set normally contains only the documents that were found. Do not assume output order matches the input key order, and do not assume a `null` placeholder element is returned for missing keys.

If you need to preserve request order or report which IDs were missing, map results by `getId()` and reconcile against the input key list. For large counts, evaluate batch and resource limits; `findAllById` is not equivalent to a paginated SQL++ query.

Reconciliation example:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> returnedIds = new HashSet<>();

for (Customer item : repository.findAllById(keys)) {
    returnedIds.add(item.getId());
}

List<String> missingKeys = keys.stream()
        .filter(key -> !returnedIds.contains(key))
        .toList();
```

`missingKeys` identifies which requested keys **were absent from the returned results**. If all keys must exist at a consistent point in time, the application must account for concurrent operations, TTL, and data access policies; a plain reconciliation list does not create a transactional snapshot.

## 9. `Page<T>`: Returning Lists with Pagination Metadata

A repository querying by JSON fields can return a page of data:

```java
package com.example.customer;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerPageRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByTenantIdAndStatus(
            String tenantId, String status, Pageable pageable);
}
```

Usage:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Customer> page = pageRepository
        .findByTenantIdAndStatus(
                "tenant-a",
                "ACTIVE",
                PageRequest.of(
                        0, 20, Sort.by("displayName").ascending()));

List<Customer> content = page.getContent();
boolean empty = page.isEmpty();
long total = page.getTotalElements();
int totalPages = page.getTotalPages();
```

`Page<Customer>` represents **a slice of the result set**, while also providing metadata such as page element count and total elements per the `Page` contract. Obtaining the total record count may require an extra count query depending on the query and implementation; weigh the cost on large collections.

**An empty page** does not necessarily mean the entire dataset is empty: the requested page number may be past the last page. Inspect `page.getNumber()`, `page.getTotalElements()`, and filters. With continuously changing data, the total count and page contents may be computed across steps without a shared snapshot unless an appropriate consistency mechanism is in place.

When you only need to know whether a next page exists, consider `Slice<T>` in methods and Spring Data Couchbase versions that support it; `Slice` generally avoids requiring a total count. Do not declare pagination return types arbitrarily without verifying implementation support.

### Index Serving List Results

An index serving filtering by tenant, status, and sorting by name can be designed as follows:

```sql
CREATE INDEX ix_customers_tenant_status_name
ON `appdata`.`sales`.`customers`(
    tenantId,
    status,
    displayName
);
```

This is an illustrative index for a specific workload. Inspect the generated SQL++ query, entity type discrimination filters, and `EXPLAIN` to verify the optimizer uses the index. `findById` by key does not need this secondary index.

## 10. Not Found Differs from Query or Infrastructure Errors

Repository operations can encounter several distinct cases:

| Situation | Example | Understanding and handling |
| --- | --- | --- |
| Key does not exist | `findById("customer::tenant-a::C999")` | `Optional.empty()` is a valid outcome |
| No record matches filter | `findByTenantIdAndStatus("tenant-a", "PAUSED")` | Empty `List` is a valid outcome |
| Multiple records when query expects one | `findByTenantIdAndCustomerCode(...)` matches 2 documents | Handle cardinality violation; do not mask with `Optional.empty()` |
| SQL++ missing index | Derived query on a collection lacking a suitable index | Exception; inspect indexes, query plan, and permissions |
| Query timeout or interrupted connection | Query Service/KV does not respond in time | Exception; examine timeout, load, and safe retries |
| Insufficient collection permissions | Account lacks read permission | Authorization exception; do not treat as not found |
| Mapping cannot read JSON | Value or structure cannot map to entity | Data/mapping exception; fix schema or converters |
| Document TTL expired | Document existed previously but expired | After expiration, key lookups can return empty |
| Query has not yet seen newly written document | SQL++ index has not caught up | Check scan consistency; cannot conclude key does not exist |

### SQL++ Scan Consistency Affects "No Rows" Cases

Attribute-based queries normally use SQL++ and indexes. Couchbase can update indexes asynchronously relative to KV document writes. Under **`NOT_BOUNDED`** query mode, results may not yet include the latest mutations.

When query results must reflect changes prior to the request, consider **`REQUEST_PLUS`** or mutation-state consistency supported by your SDK/Spring Data version. Changing consistency can increase query latency, so evaluate against business needs.

The following snippet can produce two different observations right after a write:

```java
Customer stored = repository.save(customer);

// KV access by key:
Optional<Customer> direct =
        repository.findById(stored.getId());

// SQL++ query by JSON field:
List<Customer> byTenant =
        repository.findByTenantId(stored.getTenantId());
```

If `direct` has a value while `byTenant` does not yet contain the corresponding item, check indexes and scan consistency before assuming the save failed.

## 11. Mapping Repository Results to Service and HTTP API

The repository layer expresses the existence of **data**; the service/controller layer decides how to answer **business logic and HTTP**.

### 11.1. Service Returning `Optional` and `List` Semantically

```java
package com.example.customer;

import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Optional<Customer> findOne(
            String tenantId, String customerCode) {
        return repository.findById(keyOf(tenantId, customerCode));
    }

    public Customer requireOne(
            String tenantId, String customerCode) {
        String id = keyOf(tenantId, customerCode);
        return repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }

    public List<Customer> findActive(String tenantId) {
        requireToken(tenantId, "tenantId");
        return repository.findByTenantIdAndStatus(
                tenantId, "ACTIVE");
    }

    private static String keyOf(
            String tenantId, String customerCode) {
        requireToken(tenantId, "tenantId");
        requireToken(customerCode, "customerCode");

        return "customer::" + tenantId + "::" + customerCode;
    }

    private static void requireToken(String value, String name) {
        if (value == null || value.isBlank()
                || value.contains("::")) {
            throw new IllegalArgumentException(
                    name + " is invalid");
        }
    }
}
```

Business exception:

```java
package com.example.customer;

public class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException(String id) {
        super("Customer not found for key: " + id);
    }
}
```

In production environments, consider omitting keys containing sensitive data from public responses or logs. In multi-tenant systems, always verify the user's authorization for the requested tenant before calling the repository; a tenant prefix in the key does not provide authorization on its own.

### 11.2. HTTP: Single Resource vs. List Have Different Meanings

A REST API may commonly choose:

| Illustrative endpoint | Scenario | Appropriate response |
| --- | --- | --- |
| `GET /customers/C102` (tenant taken from authenticated context) | Found | `200 OK` with customer JSON |
| `GET /customers/C999` | Does not exist | `404 Not Found` |
| `GET /customers?status=ACTIVE` | Has results | `200 OK` with array of customers |
| `GET /customers?status=ACTIVE` | No results | `200 OK` with `[]` |
| Any endpoint | Data access failure | Appropriate error code, typically `5xx`, not disguised as `404` or `[]` |

These are **common API design policies**, not automatic behavior of Spring Data Couchbase. The repository returns Java types; the controller decides HTTP status, response shape, and logging. You do not necessarily return `404` for an empty list query.

### 11.3. Avoid Swallowing Exceptions

Do not do this:

```java
public Optional<Customer> unsafeFind(String id) {
    try {
        return repository.findById(id);
    } catch (Exception error) {
        return Optional.empty(); // Hides all errors as "not found"!
    }
}
```

With this pattern, timeouts, authentication failures, or mapping errors are reported as "customer does not exist", hindering investigation and potentially causing duplicate data creation upon retries.

Let exceptions flow to a categorized error handler, log appropriate operational context, and retry only errors that are safe to retry.

## 12. Reactive: `Mono<T>` and `Flux<T>` Representing Absence

When choosing reactive APIs to avoid blocking threads in a WebFlux application, Spring Data Couchbase provides `ReactiveCouchbaseRepository`. Cardinality representation changes:

| Synchronous | Reactive | When empty |
| --- | --- | --- |
| `Optional<Customer>` | `Mono<Customer>` | `Mono.empty()` — completes without emitting a value |
| `List<Customer>` | `Flux<Customer>` | `Flux.empty()` — emits no elements |
| `List<Customer>` after collecting | `Mono<List<Customer>>` from `collectList()` | Emits **a single empty list** |
| Query error | Publisher emits `onError` signal | Not `empty()` |

Illustrative repository:

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
            String tenantId, String status);

    Mono<Customer> findByTenantIdAndCustomerCode(
            String tenantId, String customerCode);
}
```

Usage:

```java
Mono<Customer> one = reactiveRepository.findById(
        "customer::tenant-a::C102");

Flux<Customer> active = reactiveRepository
        .findByTenantIdAndStatus("tenant-a", "ACTIVE");

// When there are no results, Mono<List<Customer>>
// still emits an empty list:
Mono<List<Customer>> activeAsList = active.collectList();

// Convert Mono.empty into a business error:
Mono<Customer> required = one.switchIfEmpty(
        Mono.error(new CustomerNotFoundException(
                "customer::tenant-a::C102")));
```

**Distinguishing signals:**

```text
Mono<Customer> with data:
    onNext(customer) → onComplete

Mono<Customer> without data:
    onComplete

Mono<Customer> error:
    onError(exception)

Flux<Customer> without data:
    onComplete

Flux<Customer>.collectList() when empty:
    onNext([]) → onComplete
```

In Reactor, `Mono.empty()` and `Flux.empty()` are valid completing publishers; they are not equivalent to an `onError` signal. Handle errors via appropriate operators such as `onErrorResume` when a clear business policy exists, and avoid `onErrorReturn` with a fake value for all errors.

Avoid calling `block()` inside a reactive request pipeline. KV, SQL++, index, consistency, CAS, and TTL characteristics still apply; reactive changes asynchronous coordination, without making queries automatically faster or automatically consistent.

## 13. Common Design Mistakes

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Calling `repository.findById(id).get()` immediately | `NoSuchElementException` when data is absent | Use `map`, `ifPresent`, or `orElseThrow` appropriately |
| Returning `null` when a list query is empty | Callers must always check for null too | Return an empty collection per contract |
| Catching all exceptions and returning `Optional.empty()` | Masks infrastructure errors as "not found" | Classify exceptions explicitly |
| Using `Optional<Customer>` for a query that can match multiple rows | Unclear cardinality and duplicate data | Use `List` or enforce uniqueness |
| Calling `findById("C102")` when actual key has prefixes | Fails to find the document | Build document keys consistently |
| Assuming `List` has a default sort order | Unstable result ordering | Declare ORDER BY or Sort |
| Calling `findAll()` and filtering millions of documents in Java | Heavy data transfer and memory overhead | SQL++ WHERE + index + pagination |
| SQL++ returns empty right after a write, concluding data was lost | Overlooks index update latency | Check KV and scan consistency |
| Treating `404` as mandatory for every empty list | Confuses collection queries with single resources | Design API to return `[]` clearly |
| Reactive `switchIfEmpty` on `Mono<List<T>>` expecting empty list trigger | `Mono` still emits `[]` | Check `list.isEmpty()` after `collectList()` |
| Seeing `Optional.empty()` later and concluding it never existed | Document may have been deleted or expired via TTL | Check history and expiration |
| Handling `Optional` properly but updating with a stale copy | Does not prevent lost updates | Use `@Version`/CAS on write operations |

## 14. Practice Exercise

In a test Couchbase instance, prepare bucket `appdata`, scope `sales`, and collection `customers` with the following documents:

| Document key | tenantId | customerCode | status |
| --- | --- | --- | --- |
| `customer::tenant-a::C101` | tenant-a | C101 | ACTIVE |
| `customer::tenant-a::C102` | tenant-a | C102 | ACTIVE |
| `customer::tenant-a::C103` | tenant-a | C103 | INACTIVE |
| `customer::tenant-b::C102` | tenant-b | C102 | ACTIVE |

Perform:

1. Call `findById("customer::tenant-a::C102")` and verify `Optional.isPresent()`.
2. Call `findById("customer::tenant-a::C999")`; confirm `Optional.empty()`, then try `orElseThrow` with a business exception.
3. Call `findByTenantIdAndStatus("tenant-a", "ACTIVE")`; verify two customers are returned. Then call with `"PAUSED"` and verify an empty list.
4. Test `findAllById` with three keys, one of which does not exist yet; reconcile returned IDs and missing keys.
5. Test `Page<Customer>` on page 0 with data and a page beyond the end; distinguish `page.isEmpty()` from total result count.
6. Observe the derived query when a SQL++ index is missing or unsuitable, and confirm the error is not converted into an empty list.
7. In a reactive repository, compare `Mono.empty()` with `Flux.empty().collectList()` and the difference between `onComplete` and `onError`.

Extension: create two documents with different keys but the same `tenantId` and `customerCode`, then call a method expecting one result. Observe behavior when the query matches multiple rows, then redesign identification/uniqueness rules to prevent ambiguous data. Use test data only for this practice.

## 15. Self-Check Questions

1. How does `Optional.empty()` differ from `null` and from an exception?
2. Why is `findById` with a document key usually well suited to `Optional<Customer>`?
3. Why does `Optional<Customer> findByTenantIdAndCustomerCode(...)` not guarantee uniqueness of the JSON field pair?
4. Does an empty `List<Customer>` mean the tenant does not exist, or simply that no records matched the criteria?
5. Why can a SQL++ query return empty right after a document was just saved successfully?
6. When using `Page<Customer>`, does an empty page necessarily mean the total number of customers is 0?
7. In Reactor, what is the difference between `Mono.empty()` and `Mono.just(List.of())`?
8. In a REST API, when should you return `404` and when should you return `200` with an empty array?
9. Why should you not catch all Couchbase exceptions and replace them with `Optional.empty()`?

## 16. Key Takeaways

**`Optional<T>` fits when at most one result is expected; `List<T>` and collection types fit when multiple results are possible; `Page<T>` is used when pagination and metadata are needed.** When no document exists, return the empty type matching the method contract rather than conflating it with infrastructure errors or cardinality violations.

In Spring Data Couchbase, `findById` by **document key** has different semantics from derived queries by **JSON fields** via SQL++. Empty results must therefore also be understood in the context of bucket/scope/collection, TTL, indexes, and scan consistency. When moving to reactive, `Mono.empty()`/`Flux.empty()` continue to represent **absence of elements**, while errors must flow through `onError`. These principles keep the repository, service, and API layers clear, consistent, and operable.
