# Create, Read, Update, and Delete with Reactive Pipelines

In **SPRING_DATA_COUCHBASE**, create, read, update, and delete (CRUD) operations can be expressed using Project Reactor **reactive pipelines**. Rather than blocking for results on each line as in imperative blocking applications, a service composes `Mono` and `Flux` publishers to express execution order, conditional branching, empty-result handling, and error handling.

This lesson belongs to the **Reactive Access** chapter, moving from a complete CRUD example with `ReactiveCouchbaseRepository` to operations requiring finer control via `ReactiveCouchbaseTemplate` or the Couchbase SDK. This knowledge sits within the broader context of the module: document mapping, buckets/scopes/collections, SQL++, indexes, TTL, CAS, transactions, and deciding to use reactive access to serve many concurrent I/O operations without blocking worker threads.

One crucial reminder: **reactive does not mean operations are automatically safe or atomic**. Calling `save` after `findById` does not prevent concurrent overwrites; calling `delete` after an authorization check does not stop the document from changing between steps; and an unsubscribed publisher does not prove a write has executed.

## 1. Learning Objectives

After this lesson, you can:

1. Build a reactive repository and document model for CRUD operations.
2. Return `Mono<Customer>`, `Mono<Void>`, or `Flux<Customer>` instead of blocking threads with `block()`.
3. Distinguish **conditional creation** from **save/upsert**, avoiding overwriting existing documents.
4. Handle missing documents with `switchIfEmpty` without confusing them with I/O errors.
5. Write a **read → authorize → modify → save** pipeline and identify where lost updates can occur.
6. Use `@Version`/CAS and controlled retry policies for concurrent updates.
7. Design delete operations with tenant checks, status checks, and audit requirements, without equating `Mono<Void>` completion with all business guarantees.
8. Distinguish key-value operations by ID from SQL++ field queries and their index requirements.
9. Understand why `flatMap`, `then`, `Mono.when`, and other Reactor operators do not create transactions.
10. Write `StepVerifier` tests for create/read/update/delete, empty cases, errors, and CAS conflicts.

## 2. What Is a Reactive Pipeline in CRUD?

A workflow to update a customer's display name can be modeled as follows:

```mermaid
flowchart TD
    A[Receive authenticated request] --> B[Create Mono from repository.findById]
    B --> C[Subscriber subscribes]
    C --> D[Read document by ID]
    D --> E{Document exists?}
    E -- No --> F[Mono.error: not found]
    E -- Yes --> G{Matching tenant and update allowed?}
    G -- No --> H[Mono.error: access denied or not found]
    G -- Yes --> I[Modify Java property]
    I --> J[repository.save]
    J --> K{Mutation succeeded?}
    K -- Yes --> L[Emit saved entity and complete]
    K -- CAS conflict or other error --> M[onError; classify and handle]
```

This pipeline highlights three layers of responsibility:

- **Business logic:** who may create/edit/delete, and which status transitions are valid.
- **Reactor:** when the next step executes, which publisher emits results, and how errors propagate.
- **Couchbase:** document IDs, mutations, CAS, expiration, indexes, consistency, and transactions.

In reactive CRUD, services typically **return publishers to the caller**. A WebFlux controller or managed job subscribes and awaits completion/error signals; services do not call `subscribe()` in a "fire-and-forget" fashion.

## 3. Preparing a Consistent Entity and Repository

Suppose the application uses bucket `app`, scope `crm`, and collection `customers`. A sample document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 80
}
```

The document ID is `customer::tenant-a::C001`, stored in Couchbase key-value metadata; an `id` field inside the JSON is not required.

Entity used for examples:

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
        // For Spring Data mapper.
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

    public String getTenantId() {
        return tenantId;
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

    // Additional accessors can be added as needed by the application.
}
```

`@Field` maps a Java property to a JSON field, `@Id` represents the document key, and `@Version` participates in optimistic locking/CAS per your **actual Spring Data Couchbase version**. Do not assume `version` is a business version number always stored as a regular JSON field; verify mapping and CAS update behavior in your target environment.

Repository:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

Commonly used inherited operations include `findById`, `existsById`, `save`, `deleteById`, `delete(entity)`, and `count`. Advanced derived query names or specialized return types must be verified against your exact Spring Data Couchbase/Spring Data Commons versions.

## 4. Establishing ID, Tenant, and Status Conventions

Safe CRUD starts with data design, not with `flatMap`.

Suppose the ID convention is:

```text
customer::<tenant-id>::<customer-code>
```

Example:

```text
customer::tenant-a::C001
```

This convention produces deterministic document keys and can support certain creation constraints. However, **never trust a tenant string supplied by a client as authenticated**. The service layer must obtain the tenant from a server-controlled security context, validate the customer code, and authorize before operating.

Example statuses:

| Status | Read | Rename | Hard delete |
| --- | --- | --- | --- |
| `ACTIVE` | Allowed, per tenant permissions | Allowed, per business rules | Usually not deleted directly |
| `ARCHIVED` | Allowed | May be restricted | Requires retention policy |
| `DELETED` (soft delete) | Usually hidden from UI | Usually forbidden | Can be purged after retention |

This is an **illustrative policy**, not a default Couchbase rule. Keep endpoints, repositories/templates, background jobs, and expiration policies aligned.

## 5. Creating: Distinguishing `save` from Insert-Only

Example service creating a document:

```java
import reactor.core.publisher.Mono;

public Mono<Customer> createExample(
        String authenticatedTenant,
        String customerCode,
        String displayName) {

    String id = "customer::"
        + authenticatedTenant + "::" + customerCode;

    Customer customer = new Customer(
        id,
        authenticatedTenant,
        customerCode,
        displayName,
        "ACTIVE"
    );

    return repository.save(customer);
}
```

This snippet **illustrates building a publisher from a new entity**. It is not a sufficiently safe contract for "create only if it does not already exist." The semantics of `save` (insert, replace, upsert, or deciding based on ID/version) must be checked in your actual Spring Data Couchbase version; if an ID collides, never assume `save` always rejects an overwrite.

### 5.1. When Business Rules Require Create-Only

When an email or customer code must be unique, the goal is **insert-if-absent using a deterministic key**:

```text
Build id = customer::<tenant>::<code>
INSERT only when id does not exist
If id already exists -> return conflict error, do not modify existing document
```

You can use an insert-only API supported by your version of `ReactiveCouchbaseTemplate`/Couchbase SDK. A reference fluent API pattern:

```java
// Common API shape example; verify exact signature for your version.
Mono<Customer> created = template
    .insertById(Customer.class)
    .one(customer);
```

`template` is an injected `ReactiveCouchbaseTemplate`; this is **not a standalone Java file**. Verify the exact return type, method name, and CAS/expiration behavior in your running release.

If you need uniqueness on **email** without basing the document ID on email, you need a separate reservation/lock-key strategy or a transaction/constraint on the write path. Calling `existsByEmail(...)` followed by `save(...)` is not atomic: two requests can both observe `false` and then both write.

### 5.2. Subscriptions and the Risk of Creating Twice

```java
Mono<Customer> creation = repository.save(customer);
```

Constructing `creation` typically **does not prove** the document has finished writing. If a cold source is subscribed to multiple times, the operation can be started multiple times:

```java
// Anti-pattern: do not do this inside a service.
creation.subscribe();
return creation; // WebFlux may subscribe a second time.
```

With create-only, the second attempt can trigger an ID conflict; with upsert semantics, it can cause duplicate mutations. The service layer should **return a single publisher** and let the rightful owner manage the subscription; use an idempotency key if clients may retry the endpoint.

### 5.3. Using `Mono.defer` to Defer Input Construction

```java
Mono<Customer> deferredCreation = Mono.defer(() -> {
    Customer newCustomer = createNewCustomerFromCommand(command);
    return repository.save(newCustomer);
});
```

`createNewCustomerFromCommand` is an **illustrative** helper to be implemented by the application. `Mono.defer` runs the supplier per subscription, which is useful when creating entities at subscription time. However, if the helper generates a random ID, **each retry/resubscription may generate a different ID**. Thus `defer` does not replace idempotency; for create APIs, establish deterministic IDs or an idempotency token policy before enabling retries.

## 6. Reading by ID: `Mono<Customer>` and Empty Results

The call:

```java
Mono<Customer> result =
    repository.findById("customer::tenant-a::C001");
```

typically represents 0 or 1 document. If the ID does not exist, the publisher normally completes empty; there is no `onNext(null)`, because Reactive Streams forbids emitting null values.

A service requiring the customer to exist:

```java
import java.util.NoSuchElementException;
import reactor.core.publisher.Mono;

public Mono<Customer> getRequired(String id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("Customer not found")
        ));
}
```

`switchIfEmpty` handles an **empty completion**. If Couchbase times out, lacks permissions, encounters a mapping error, or fails to read the document, the publisher signals `onError`, and `switchIfEmpty` does not turn that error into not-found.

### 6.1. Verifying Tenant Without Leaking Document Existence

In multi-tenant applications, it is better to have a helper that only returns the document after checking authorization:

```java
import java.util.NoSuchElementException;
import reactor.core.publisher.Mono;

private Mono<Customer> readForTenant(
        String authenticatedTenant,
        String documentId) {

    return repository.findById(documentId)
        .filter(customer ->
            authenticatedTenant.equals(customer.getTenantId())
        )
        .switchIfEmpty(Mono.error(
            new NoSuchElementException("Customer not found")
        ));
}
```

This snippet returns the same not-found result whether the ID is missing or belongs to another tenant, avoiding existence leakage through error messages. Depending on security policy, the application may return 403 instead of 404, as long as it is consistent and never returns another tenant's data.

`readForTenant` checks authorization **at read time**; a subsequent write still needs CAS or mutation conditions if data can change concurrently.

### 6.2. Why Can `findById` and Field Queries Return Different Results?

`findById` typically reads via the **key-value API** using the document key. `findByTenantIdAndStatus(...)` typically runs as SQL++ over JSON fields and depends on a secondary index.

```text
findById(documentId)               -> key-value lookup
findByTenantIdAndStatus(...)       -> SQL++ / Query Service / index
```

Right after a save, an ID lookup can see the document while an indexed query does not yet see it at a scan consistency that does not wait for the newest mutations. This is a consistency behavior, not `Mono` dropping an item.

## 7. Reading Multiple Documents: `Flux<Customer>` and Query Limits

Example:

```java
Flux<Customer> activeCustomers =
    repository.findByTenantIdAndStatus(
        "tenant-a",
        "ACTIVE"
    );
```

The publisher can emit 0, 1, or many entities. Ordering is not guaranteed if SQL++ lacks `ORDER BY`. Never assume results emit in ID order or insertion order.

### 7.1. Avoid Unbounded Fetching Followed by `collectList`

```java
// Anti-pattern if a tenant has very many documents.
Mono<java.util.List<Customer>> allActive =
    repository.findByTenantIdAndStatus("tenant-a", "ACTIVE")
        .collectList();
```

`collectList` gathers every element of the `Flux` into an in-memory `List`. With hundreds of thousands of documents, this increases latency, memory usage, and Query Service pressure.

Enforce limits/pagination on the Couchbase side. For methods using `TopN` or a `Pageable` parameter, verify that your Spring Data Couchbase version actually pushes `LIMIT`/`OFFSET` down to the server.

### 7.2. `take(10)` Does Not Automatically Generate SQL++ `LIMIT 10`

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .take(10);
```

`take(10)` limits **items delivered downstream to the subscriber**, not proof that the Query Service scanned or returned only ten rows. If the requirement is "the ten newest customers," you need `ORDER BY` and `LIMIT 10` in the executed query alongside a suitable index.

### 7.3. Illustrative SQL++ with Sort and Limit

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ACTIVE"
ORDER BY c.`customer_code` ASC
LIMIT 20;
```

This SQL++ expresses **intent**, not a promise of verbatim repository generation. Spring Data may add ID/CAS metadata, discriminators, and different projection structures. When using `ReactiveCouchbaseTemplate` or `@Query`, follow the binding syntax and mapping rules of your running version.

## 8. Updating: Read → Modify → Save with `flatMap`

Example service for renaming:

```java
public Mono<Customer> renameForTenant(
        String authenticatedTenant,
        String documentId,
        String newName) {

    if (newName == null || newName.isBlank()) {
        return Mono.error(
            new IllegalArgumentException("displayName is required")
        );
    }

    return readForTenant(authenticatedTenant, documentId)
        .flatMap(customer -> {
            customer.setDisplayName(newName);
            return repository.save(customer);
        });
}
```

`flatMap` is required because the callback returns another `Mono<Customer>` publisher. It sequences the save step after the entity is read. Empty reads or errors propagate through the pipeline without calling `subscribe()` inside the service.

### 8.1. Why Not Use `map`?

```java
// Not what was intended: creates a nested publisher.
Mono<Mono<Customer>> nested = repository.findById(id)
    .map(customer -> repository.save(customer));
```

`map` turns a `Customer` into `Mono<Customer>`, making the outer result `Mono<Mono<Customer>>`. The inner publisher is not subscribed to automatically, so this call is not equivalent to an update.

`flatMap` makes the inner operation's signals and result part of the outer pipeline:

```java
Mono<Customer> updated = repository.findById(id)
    .flatMap(repository::save);
```

This shorthand only illustrates type composition; it **performs no business mutation** and performs no tenant check. In a real application, update the intended fields and enforce authorization as shown in `renameForTenant`.

### 8.2. Avoid Overwriting Fields with Partial DTOs

If a client sends:

```json
{
  "displayName": "Lan Mới"
}
```

do not map that JSON directly into a `Customer` missing `status`, `tenantId`, and `loyaltyPoints` and call `save` as if it were a single-field patch. Depending on the mutation path, this can wipe out fields omitted from the request.

Reading the current entity, updating only permitted properties, and saving with CAS reduces data-loss risk. If you use **sub-document mutations** or custom update queries, verify preconditions, field paths, and SDK API semantics.

## 9. CAS and Optimistic Locking When Two Requests Update Concurrently

Two requests can read the same document at the same time:

```text
Request A: read Customer with CAS V1
Request B: read Customer with CAS V1
Request A: set displayName = "Lan A"; save -> succeeds
Request B: set displayName = "Lan B"; save -> conflict if CAS is enforced
```

With `@Version` properly configured, Spring Data Couchbase can use CAS/optimistic locking to detect that a record changed since it was read. Verify the exact exception type and mechanism on your actual version.

**`flatMap` alone does not prevent race conditions.** It guarantees ordering within a single subscription, not document locking across external requests.

### 9.1. Why Re-Reading and Retrying Requires a Business Decision

Suppose a request **sets a fixed name** to `Lan Anh`. On a CAS conflict, it may be acceptable to re-read the new version and re-apply the **same name assignment**, if business policy allows.

Conversely, if a request **adds 100 points** and the write succeeded while the response timed out, an uncontrolled retry could add points a second time. For increments, payments, or event emission, use idempotency keys, versions/sequences, or an appropriate atomic increment mechanism.

### 9.2. Conditional Retry Example for an Idempotent Operation

```java
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

// Example strictly for an idempotent "set a fixed name" operation.
// Bound and classify retries per business policy.
public Mono<Customer> renameWithLimitedRetry(
        String tenantId,
        String documentId,
        String newName) {

    return Mono.defer(() ->
        renameForTenant(tenantId, documentId, newName)
    ).retryWhen(
        Retry.max(2)
            .filter(error ->
                error instanceof OptimisticLockingFailureException
            )
    );
}
```

`Mono.defer` ensures the read/modify/save pipeline is reconstructed on resubscription. However, this is not mandatory for every case: if permissions, document status, or the customer's name just changed, business rules may require returning a conflict rather than silently overwriting someone else's newer update. Never attach unbounded retries to all writes.

## 10. Deleting Documents: From `deleteById` to Verified Deletes

The shortest path once you have the ID and authorization has already passed:

```java
Mono<Void> completion = repository.deleteById(documentId);
```

`Mono<Void>` signals completion or error without emitting an entity payload. However, **a completion does not necessarily prove the document previously existed**, nor does it report the reason, mutation count, or audit result. Check how your repository/SDK version behaves when the ID is missing.

In a multi-tenant endpoint, calling `deleteById(id)` directly with a client-supplied ID without checking authorization is dangerous.

### 10.1. Read → Authorize → Delete Entity

```java
public Mono<Void> deleteArchivedForTenant(
        String authenticatedTenant,
        String documentId) {

    return readForTenant(authenticatedTenant, documentId)
        .flatMap(customer -> {
            if (!"ARCHIVED".equals(customer.getStatus())) {
                return Mono.error(new IllegalStateException(
                    "Only archived customers may be deleted"
                ));
            }

            return repository.delete(customer);
        });
}
```

This example enforces the business predicate **matching tenant + ARCHIVED status**. However, another request could change the document from `ARCHIVED` to `ACTIVE` between the read and delete steps. For high-risk deletes, verify whether `repository.delete(entity)` enforces CAS via `@Version` in your version; if insufficient, use a Couchbase SDK KV remove with explicit CAS/conditions or an appropriate transaction.

**Do not equate** this snippet with a SQL++ `DELETE ... WHERE tenant_id = ... AND status = ...` statement. The two delete approaches differ in access path, optimistic locking, callbacks, and consistency.

### 10.2. Soft Delete When Recovery Is Needed

For many use cases, changing status is safer:

```java
public Mono<Customer> softDeleteForTenant(
        String authenticatedTenant,
        String documentId) {

    return readForTenant(authenticatedTenant, documentId)
        .flatMap(customer -> {
            if ("DELETED".equals(customer.getStatus())) {
                return Mono.just(customer);
            }

            customer.setStatus("DELETED");
            return repository.save(customer);
        });
}
```

Soft delete requires every business query to exclude deleted documents where appropriate, plus auditing and a retention rule to purge them later. This minimal example does not yet store `deletedAt`/actor metadata or check all status transitions, so extend it to match real policies.

### 10.3. Conditional Deletes Differ from Delete by ID

Methods like `deleteByStatus` or `deleteByTenantIdAndStatus` are common keywords in the Spring Data ecosystem, but **derived delete support and exact operation semantics in Spring Data Couchbase must be verified by version**. For multi-document deletes, use explicit queries/DML or controlled batches of IDs + KV operations. Never test an unverified derived delete directly against a production collection to "try out a keyword."

## 11. `ReactiveCouchbaseTemplate` When More Flexibility Is Needed

Repositories fit standard CRUD and frequently used conditions. `ReactiveCouchbaseTemplate` offers a fluent style and more flexible combinations of queries and mutations.

**Intent** example for reading by ID:

```java
// Reference API shape; verify against your release before using.
Mono<Customer> found =
    template.findById(Customer.class).one(documentId);
```

**Intent** example for insert-only:

```java
// Reference API shape; check signatures and version options.
Mono<Customer> inserted =
    template.insertById(Customer.class).one(newCustomer);
```

**Intent** example for criteria-based search:

```java
// Illustrates fluent query structure; imports/method names may
// differ in your Spring Data Couchbase version.
Query query = Query.query(
    Criteria.where("status").is("ACTIVE")
);

Flux<Customer> rows = template
    .findByQuery(Customer.class)
    .matching(query)
    .all();
```

In the last snippet, `Query` and `Criteria` represent the query types of the corresponding Spring Data Couchbase module; use **the exact package and API of your release**. Do not copy a query builder from Spring Data JPA or MongoDB into Couchbase just because the class is also named `Query`.

Choose the template when you need explicit by-ID creation/deletion policies, dynamic filters, query options, or detailed mapping; however, **the template does not automatically guarantee tenant isolation, CAS, or transactions**. Those guarantees must be designed and tested separately.

## 12. Coordinating Multiple Operations: `then`, `zip`, `when`

### 12.1. `then`: Waiting for Completion

```java
Mono<Void> deleteThenAudit = repository.deleteById(id)
    .then(auditService.recordDeletion(id));
```

`auditService.recordDeletion(id)` is a `Mono<Void>` implemented by the application. `then` ensures the downstream publisher is subscribed to only after the upstream publisher completes normally. If delete signals an error, the audit step is typically skipped in this pipeline.

However, **delete and audit do not automatically form a transaction**: if delete succeeds and audit fails, the data is already deleted. For mandatory audits, design a transaction, outbox, or corresponding durable write mechanism.

### 12.2. `zip` Fits Only When Values from Each Source Are Needed

When combining results from two reads, use `Mono.zip` to receive a pair of values. `Tuple2` belongs to `reactor.util.function`, not `java.util`:

```java
Mono<reactor.util.function.Tuple2<Customer, Customer>> pair =
    Mono.zip(
        repository.findById(firstId),
        repository.findById(secondId)
    );
```

`zip` requires an item from both publishers. If either source completes empty, the combined result can be empty; do not use `zip` to ensure two `Mono<Void>` commands both finish.

### 12.3. `when` Coordinates Completion Without Atomicity

```java
Mono<Void> bothCompleted = Mono.when(
    repository.save(customerA),
    repository.save(customerB)
);
```

`Mono.when` tracks completion signals of publishers without returning entities and without creating a transaction. If one mutation succeeds and the other fails, there is no automatic rollback of the completed mutation.

When sequential mutations are needed:

```java
Mono<Customer> savedB = repository.save(customerA)
    .then(repository.save(customerB));
```

This is still **two separate operations**, not a multi-document transaction. If atomicity is required, use the Couchbase transaction API supported by your SDK/Spring Data version.

## 13. Do Not Place Critical Side Effects Inside `doOn...`

Operators such as `doOnNext`, `doOnError`, `doOnSubscribe`, and `doFinally` are meant for lifecycle observability:

```java
Mono<Customer> tracked = repository.save(customer)
    .doOnSubscribe(s -> logger.debug("subscribed to save"))
    .doOnNext(saved -> logger.debug("save result received"))
    .doOnError(error -> logger.warn("save failed", error))
    .doFinally(signal -> logger.debug("terminal: {}", signal));
```

`logger` is an application-provided logger; avoid logging sensitive data.

Do not use `doOnNext` as a mandatory step to emit an event or update state in another database while assuming transactional safety. Because subscriptions can be cancelled, retried, or emit multiple times, side effects not managed as outcome-bearing operations are hard to verify.

If an audit must occur in the same flow, use `flatMap`/`then` to **compose** the audit publisher while addressing consistency across the two data stores.

## 14. Backpressure, Concurrency, and Batch CRUD

When processing thousands of IDs, you can feed an input `Flux` through `flatMap` to repository calls:

```java
Flux<String> ids = Flux.fromIterable(customerIds);

Flux<Customer> customers = ids.flatMap(
    repository::findById,
    8
);
```

Here `8` caps the number of active inner publishers in Reactor's API. `flatMap` results can arrive **out of input order**. If order must be preserved, use `concatMap` or `flatMapSequential` and evaluate latency/buffering trade-offs.

### 14.1. Batch Mutations Risk Partial Failures

Example:

```java
Flux<Customer> saved = Flux.fromIterable(customersToSave)
    .flatMap(repository::save, 8);
```

Multiple mutations may be in flight concurrently. If one publisher errors and stops the pipeline, **some other mutations may already have completed**, while others are in progress or cancelled. Never report "no documents were saved" just because the overall `Flux` terminated with an error.

A batch job needs:

- Concurrency limits sized to Couchbase capacity.
- Per-item error handling, checkpoints, and retry policy.
- Outcome tracking per document ID.
- Idempotency if the job can be re-run.
- No assumption that concurrent mutations share a single transaction.

### 14.2. `collectList` Does Not Make a Batch Atomic

```java
Mono<java.util.List<Customer>> allSaved =
    saved.collectList();
```

`collectList` only aggregates items emitted to the subscriber. It provides neither rollback nor atomicity for preceding mutations. On very large batches, it can also spike RAM usage.

### 14.3. `concatMap` Preserves Order but Still Needs Error Handling

```java
Flux<Customer> serialSave = Flux.fromIterable(customersToSave)
    .concatMap(repository::save);
```

Inner publishers execute in order, yet if the requirement is "all documents or none saved," `concatMap` is **not enough**. When the third operation fails, the first two may already have committed.

## 15. Errors, Timeouts, and Retries in CRUD

### 15.1. Classifying Empty vs. Error

| Outcome | Example | Handling |
| --- | --- | --- |
| `Mono.empty()` | `findById` finds no ID | Can be mapped to not-found per API contract. |
| `onError` timeout/query/index | I/O or Query Service failure | Report failure or apply controlled retry. |
| `onError` CAS conflict | Entity modified concurrently | Return 409 or re-read per policy. |
| `onError` duplicate ID | Insert-only when ID already exists | Return 409; do not hide conflicts with upsert. |
| `onComplete` of delete | Operation completed per contract | Verify state/audit if needed; do not infer all preconditions. |

Do not write:

```java
// Anti-pattern: converts Couchbase errors into empty results.
return repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

This makes timeouts or authorization failures look like "not found."

### 15.2. Client-Side Timeout Does Not Prove the Write Did Not Happen

```java
import java.time.Duration;

Mono<Customer> timed = repository.save(customer)
    .timeout(Duration.ofSeconds(3));
```

If `timeout` signals an error, the mutation may already have been sent and committed on the server with a delayed response. Before retrying a non-idempotent create/update, check the document ID, CAS, or corresponding job state.

### 15.3. Retries Create New Subscriptions

`retry` and `retryWhen` typically resubscribe upstream when a matching error occurs. With cold sources, this can repeat the I/O operation. Each mutation type needs its own policy:

- Read-only idempotent: transient errors can be retried with backoff and bounds.
- Setting a field to a fixed value: consider CAS and whether overwriting newer changes is acceptable.
- Incrementing points: avoid re-sending the same mutation without knowing prior state.
- Create-only: keep ID/idempotency key stable and distinguish duplicates from transient failures.
- Delete: decide explicitly whether "already absent" counts as success.

Do not attach unbounded `retry()` to every publisher.

## 16. Consistency: Saving Does Not Guarantee Immediate Visibility in Queries

Consider the pipeline:

```java
Mono<Customer> savedThenRead = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

If save completes successfully, the read by ID runs afterward. This establishes clear **ordering** inside the pipeline.

However, switching the second step to a field query:

```java
Flux<Customer> visibleByStatus = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(),
            saved.getStatus()
        )
    );
```

may **not yet see** the new mutation in SQL++ under default scan consistency because secondary indexes update asynchronously.

`flatMapMany` bridges a `Mono` to a `Flux`; it **does not** force the index to update immediately. When read-your-own-write via SQL++ is required, evaluate an appropriate query scan consistency such as the equivalent of `REQUEST_PLUS` when supported by your API version, or read via KV by ID.

### 16.1. Indexes and `EXPLAIN` for Reactive Queries

Illustrative SQL++ logic:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE";
```

A reference index:

```sql
CREATE INDEX ix_customers_tenant_status
ON `app`.`crm`.`customers` (
    `tenant_id`,
    `status`
);
```

If Spring Data Couchbase adds a discriminator like `_class`, factor it into index design based on the actual query. Run `EXPLAIN` to inspect index scans, fetches, filters, and cost; reactive execution does not make an unindexed query cheap.

### 16.2. Do Not Confuse TTL with Index Lag

- **Index lag:** KV write succeeded, but field queries do not see it yet.
- **TTL:** The document expired and is no longer returned.
- **Wrong mapping:** Repository queries the wrong JSON field, collection, or discriminator.
- **Not subscribed:** The operation was never consumed properly in the reactive lifecycle.

All four can present as "no results," yet each has a different root cause and fix.

## 17. TTL, CAS, and Expiration Updates

TTL determines when a document expires in Couchbase. When creating, updating, or upserting via repository/template/SDK, verify **the expiration policy of the specific operation**:

- Does creation use an explicit TTL or the bucket/collection default?
- Does an update preserve the existing expiration?
- On soft delete, should TTL be set to purge after the retention period?
- Could a document under retention hold expire unexpectedly due to TTL?
- If a read finds a document but it expires before the update executes, how should that be handled?

Never assume `save` always preserves TTL or always resets TTL identically across all versions. Test this policy against the actual mutation operation used.

CAS protects **a single document** against concurrent modification/deletion when the operation applies the appropriate version condition. CAS does not create multi-document transactions, and TTL does not automatically honor a `retention_hold` JSON field unless application logic configures expiration accordingly.

## 18. Transactions and Consistency Across Multiple Documents

A business rule might require:

> Move customer A to ARCHIVED and increment the archived customer total in statistics document B.

If implemented as:

```java
Mono<Void> operation = repository.save(customerA)
    .then(statsRepository.save(statsB))
    .then();
```

execution order is defined, yet there is **no all-or-nothing guarantee**. Customer A may be saved while stats B fails.

For multi-document atomicity, use the transaction API supported by your **exact versions** of the Couchbase SDK and Spring Data Couchbase, verifying participating operations, timeouts, transaction context, and retry limits. Do not assume any Spring `@Transactional` annotation wraps every reactive publisher and SDK call the way JPA does.

For workflows that cannot fit inside a single transaction, you may need an outbox, state machine, or compensation flow designed with idempotency and auditing. Reactor only coordinates operations; it does not replace backend consistency protocols.

## 19. WebFlux Controllers: Return the Publisher, Do Not Run It Yourself

A minimal controller:

```java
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

This example only illustrates **the reactive API shape**. Before going to production, route through a service layer enforcing tenant/permission checks, response DTOs, error classification, and protections against leaking other tenants' document IDs. WebFlux manages the subscription when sending the response, so you do not call `subscribe()` or `block()` in the controller.

### 19.1. HTTP Client Cancellation Does Not Roll Back Mutations

If a client disconnects while a POST/PUT/DELETE is in flight, the subscription may be cancelled. However, the mutation already sent to Couchbase **may still complete**. Never treat an HTTP timeout/cancel as proof that the operation did not take place. For critical write endpoints, design idempotency keys and status-lookup APIs.

## 20. `StepVerifier` Testing for CRUD

`StepVerifier` verifies whether a publisher emits an entity, completes empty, or errors. Separate two test tiers:

1. **Pipeline unit tests:** mock repositories to verify ordering, branching, and signal propagation.
2. **Couchbase integration tests:** use a dedicated test bucket/scope/collection to verify JSON mapping, CAS, TTL, SQL++/indexes, and mutation outcomes.

### 20.1. Pure Reactor Tests for Empty and Error Signals

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveCrudSignalsTest {

    @Test
    void emptyMonoCompletesWithoutItem() {
        StepVerifier.create(Mono.<String>empty())
            .verifyComplete();
    }

    @Test
    void errorMonoPropagatesFailure() {
        StepVerifier.create(Mono.<String>error(
                new IllegalStateException("simulated error")
            ))
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

### 20.2. Testing Reading a Real Document

Assuming fixture `customer::tenant-a::C001` exists and the test context is configured:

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
    void findExistingCustomer() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::C001")
            )
            .assertNext(customer -> {
                assertThat(customer.getId())
                    .isEqualTo("customer::tenant-a::C001");
                assertThat(customer.getTenantId())
                    .isEqualTo("tenant-a");
            })
            .verifyComplete();
    }

    @Test
    void missingCustomerCompletesEmpty() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::MISSING")
            )
            .verifyComplete();
    }
}
```

This test is a **skeleton** and will not run without fixtures, an index/cluster, credentials, and test configuration. Never use a production collection.

### 20.3. Testing Create-Only and Duplicate IDs

With a verified insert-only API, tests should:

1. Insert a new document ID and verify the publisher completes successfully.
2. Insert the same ID again and verify the duplicate/conflict error from the actual SDK/Spring Data version.
3. Read by ID to confirm the existing document was not overwritten.
4. Clean up the fixture in the test collection and verify deletion.

Do not simply assert that one `save` succeeded and call that "create-only."

### 20.4. Testing Update/CAS

Read the same document twice at the same version, save copy A, and then attempt to save copy B. When optimistic locking is enabled, verify the conflict behavior. Do not share one mutable Java instance between A and B; read two independent entities or set up separate fixtures.

### 20.5. Testing Deletes and Races

An authorized delete test should verify:

- Matching tenant/status can delete.
- Wrong tenant performs no mutation.
- Disallowed status yields a business error.
- Missing document follows a clear response contract.
- On CAS conflict, the application does not silently delete a concurrently modified document.
- Re-read state via KV after the mutation, and query by field with appropriate consistency.

## 21. Comparison Table of Common CRUD Pipelines

| Intent | Simple pipeline | Risks to verify |
| --- | --- | --- |
| Read by ID | `findById(id)` | Empty vs. error; tenant/TTL. |
| Required read | `findById(id).switchIfEmpty(Mono.error(...))` | Do not turn timeouts into not-found. |
| Create document | `save(newCustomer)` | `save` may not be insert-only. |
| Create only if ID is new | Template/SDK insert-only | ID conflicts, idempotency. |
| Update one field | `findById(id).flatMap(c -> save(updatedC))` | CAS, losing fields from partial DTOs. |
| Delete by ID | `deleteById(id)` | Tenant authorization and unknown prior existence. |
| Conditional delete | `readForTenant(...).flatMap(repo::delete)` | Read/delete race; CAS/retention. |
| Read after write | `save(c).flatMap(saved -> findById(saved.id))` | No transaction; indexed query lags. |
| Save multiple documents | `Flux.fromIterable(...).flatMap(repo::save, n)` | Partial failure, concurrency, retries. |
| Wait for two mutations | `Mono.when(saveA, saveB)` | No atomicity/rollback. |
| Completion only | `operation.then()` | Payload discarded; still check errors/outcomes. |

## 22. Practice Exercises

### Exercise A — Create

A POST endpoint creates a customer with a server-generated ID derived from tenant and customer code. Why are `existsById` followed by `save` insufficient to prevent duplicates?

**Answer:** Two requests can both observe that the ID does not exist before writing. You need an atomic key-value insert-only operation or a uniqueness/idempotency mechanism enforced on the write path.

### Exercise B — Rename

`renameForTenant` reads the document, checks the tenant, updates the name, and saves. Why is CAS/`@Version` needed under concurrent requests?

**Answer:** Two requests can read the same stale document and overwrite each other. CAS detects concurrent changes, though conflict resolution policy depends on business rules.

### Exercise C — `map` or `flatMap`?

```java
Mono<Mono<Customer>> wrong = repository.findById(id)
    .map(repository::save);
```

Why does the code above fail to express the intended update pipeline?

**Answer:** `map` creates a nested publisher. To subscribe to the publisher returned by `save` as the next step in the flow, use `flatMap`.

### Exercise D — Authorized Delete

A DELETE endpoint receives an ID belonging to `tenant-b`, but the request belongs to `tenant-a`. Is calling `repository.deleteById(id)` alone safe?

**Answer:** No. Check tenant authorization and consider races/CAS before mutating. Never trust client-supplied IDs or rely solely on parsing a tenant string out of the ID while skipping authorization.

### Exercise E — Read-After-Write

After `save` completes, `findById` sees the document, yet `findByTenantIdAndStatus` returns empty. Can you conclude the reactive pipeline is broken?

**Answer:** No. Field queries use SQL++/indexes and may not see the fresh write under standard scan consistency. Check namespace, mapping, discriminator, and consistency.

### Exercise F — Batch

`Flux.fromIterable(customers).flatMap(repository::save, 8)` errors after emitting five successful customers. Can you assume zero documents were saved?

**Answer:** No. Several mutations already committed. Batch flows need per-document outcomes, idempotency, partial-failure handling, and transactions if all-or-nothing is truly required within supported limits.

### Exercise G — Timeout

A create command returns a client-side timeout. What can go wrong if you immediately retry creating with a new ID?

**Answer:** If the previous command already committed and only the response was lost, creating with a new ID can produce a duplicate business record. Use deterministic IDs/idempotency tokens and verify final state before retrying.

### Exercise H — Soft Delete and TTL

ARCHIVED customers have a 90-day retention policy, except when `retention_hold = true`. Can you rely solely on a 90-day TTL?

**Answer:** No. TTL does not read JSON hold flags automatically. Write/retention flows must configure expiration and protect held documents per policy, with tests covering exceptions.

### Pre-Production Checklist for Reactive CRUD

| Question | What to verify |
| --- | --- |
| Do services return publishers? | No `subscribe()` fire-and-forget calls. |
| Is `block()` used in WebFlux flows? | Avoid blocking the event loop. |
| Does creation require insert-only? | Do not confuse `save`/upsert with uniqueness. |
| Does the tenant come from a trusted context? | Prevent cross-tenant reads/edits/deletes. |
| What is returned when no document exists? | Separate empty/not-found from database errors. |
| Do updates read the full entity and modify only allowed fields? | Avoid wiping fields via partial DTOs. |
| Is CAS/`@Version` verified in practice? | Handle conflicts before overwriting. |
| Do deletes enforce predicates/retention? | Do not delete wrong statuses or held records. |
| Are field queries indexed? | Verify SQL++/`EXPLAIN` and consistency. |
| Can publishers be re-subscribed or retried? | Ensure idempotency and prevent duplicate mutations. |
| Are query results and batch concurrency bounded? | Prevent overload via `Flux`. |
| Are partial errors distinguished? | Do not report full-batch rollback when one item fails. |
| Are TTL and expiration tested per operation? | Avoid accidental premature expiration or stale retention. |
| Do multi-mutation flows require transactions? | Reactor operators do not provide all-or-nothing atomicity. |
| Are `StepVerifier` and dedicated-collection integration tests present? | Verify signals, mapping, CAS, TTL, and real data. |

## 23. Summary

**Creating, reading, updating, and deleting with reactive pipelines** means expressing Couchbase operations as publishers with clear lifecycles and composing them with `flatMap`, `then`, `switchIfEmpty`, or other appropriate operators. `ReactiveCouchbaseRepository` simplifies standard CRUD; `ReactiveCouchbaseTemplate` or the SDK provides deeper control for insert-only, dynamic queries, and conditional mutations, subject to checking your actual API version.

A reactive CRUD design is safe to operate when it **enforces tenant authorization**, **separates empty from error**, **avoids blocking or arbitrary subscribing**, **distinguishes `save` from insert-only**, **detects CAS conflicts**, **bounds queries and batches**, **never mistakes timeout/cancel for rollback**, and **verifies indexes, TTL, consistency, and transactions** against real Couchbase. Reactor manages ordering and signals; storage guarantees must still be designed and verified in the backend.
