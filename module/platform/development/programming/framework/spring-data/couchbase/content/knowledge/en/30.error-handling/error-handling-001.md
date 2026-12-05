# Spring Data Exception Hierarchy and Native Exceptions from the Couchbase SDK

> **Goal:** Understand the exception classes encountered when a Java application uses Spring Data Couchbase and the Couchbase Java SDK; distinguish `DataAccessException` from `CouchbaseException`; understand exception translation, missing documents, duplicate keys, CAS/`@Version`, timeouts with unknown outcomes, and Query Service errors; and design synchronous handling, reactive handling, retries, API error responses, and safe logging.

In the **SPRING_DATA_COUCHBASE** module, the data access layer combines **document mapping**, Repositories, `CouchbaseTemplate`, the Java SDK, and **SQL++** queries. Data resides in a bucket/scope/collection; performance and consistency also involve indexes, TTL, CAS, transactions, and reactive API choices.

A document read or write request can fail at multiple layers: input validation, entity mapping, Spring Data, the Couchbase SDK, the network, the Key/Value Service, or the Query Service. **Not every error means "data not found", and not every timeout means a write operation failed.** Handling decisions depend on the **API layer called**, the **operation type**, and **certainty about side effects**.

## 1. Diagram of Exception Origin and Propagation Layers

```mermaid
flowchart TD
    A["HTTP controller / job / message consumer"] --> B["Application service"]
    B --> C{"Data access path"}
    C --> D["Spring Data Repository / CouchbaseTemplate"]
    C --> E["Direct Couchbase Java SDK"]
    D --> F["Spring Data mapping + exception translation"]
    F --> G["Couchbase Java SDK"]
    E --> G
    G --> H["KV / Query / Index / network"]
    F --> I["DataAccessException or other exception"]
    G --> J["CouchbaseException, ErrorContext"]
    I --> K["Service interprets error semantics"]
    J --> K
    K --> L["API ProblemDetail, retry, audit, metrics"]
```

**Two exception families to remember:**

| Family/class | Source | Java package | Meaning |
| --- | --- | --- | --- |
| `DataAccessException` | Spring | `org.springframework.dao` | Unified data access error interface across technologies |
| `CouchbaseException` | Couchbase Java SDK | `com.couchbase.client.core.error` | Native error from the SDK/cluster, potentially accompanied by `ErrorContext` |
| `OptimisticLockingFailureException` | Spring | `org.springframework.dao` | Version conflict during an operation with `@Version` |
| `DocumentNotFoundException` | Couchbase SDK | `com.couchbase.client.core.error` | KV requested a document key that does not exist |
| `DocumentExistsException` | Couchbase SDK | `com.couchbase.client.core.error` | An insert command targeted a duplicate key |
| `AmbiguousTimeoutException` | Couchbase SDK | `com.couchbase.client.core.error` | Timeout where **it is uncertain whether the mutation succeeded** |

Spring Data provides `CouchbaseExceptionTranslator`, which implements `PersistenceExceptionTranslator` to convert **eligible exceptions** into the `DataAccessException` family. However, **do not assume every SDK exception is always converted into a fixed Spring subclass**. Behavior depends on the call path, the Spring Data/SDK version, and whether the translator recognizes the exception.

### Three layers to keep separate when designing code

1. **Technical errors:** the SDK cannot connect, a document does not exist, an index is not ready, CAS is stale, or a query times out.
2. **Domain errors:** the product is not for sale, out of stock, the cart version is stale, or the user lacks permission to edit. These errors are defined by the **application**; not every domain error corresponds to a database error.
3. **Boundary contracts:** HTTP `404`, `409`, `503`; job retries; dead-letter queues; audits and UI messages. Never return raw stack traces/`ErrorContext` directly to the client.

## 2. Sample Dataset and Entity for Observing Errors

Suppose an e-commerce application manages:

| Component | Illustrative value |
| --- | --- |
| Bucket | `catalog` |
| Scope | `commerce` |
| Collection | `products` |
| Entity | `Product` |
| Repository | `ProductRepository` |

Two documents in the collection:

**ID `product::KB-101`**

```json
{
  "sku": "KB-101",
  "name": "Mechanical keyboard",
  "category": "keyboard",
  "price": 1450000,
  "stock": 12,
  "active": true
}
```

**ID `product::MS-202`**

```json
{
  "sku": "MS-202",
  "name": "Office mouse",
  "category": "mouse",
  "price": 430000,
  "stock": 0,
  "active": false
}
```

The JSON payloads above only show business fields. When saved with Spring Data, the converter may add a discriminator such as `_class`; `@Id` and `@Version` relate to **document metadata** (ID, CAS) and do not necessarily appear as JSON fields `id` and `version`.

Entity definition:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private long version;

    private String sku;
    private String name;
    private String category;
    private Long price;
    private Integer stock;
    private Boolean active;

    public Product() {}

    public String getId() { return id; }
    public long getVersion() { return version; }
    public Long getPrice() { return price; }
    public void setPrice(Long price) { this.price = price; }

    // Add remaining getters/setters according to project conventions.
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}
```

The `catalog` bucket is configured in Spring Data. When calling `findById` or `save`, the Repository uses the declared mapping. The same ID `product::KB-101` in **another collection** is still an independent document: verify you are not targeting the wrong bucket/scope/collection before concluding that data "disappeared".

## 3. Spring's Standard Exception: `DataAccessException`

`DataAccessException` is a Spring **unchecked exception** (`RuntimeException`). Spring Data provides this hierarchy so services do not have to depend completely on every detail of the underlying SDK.

Common groupings:

| Spring exception type | General meaning | How the service layer views it |
| --- | --- | --- |
| `DataAccessException` | Base class for data access exceptions interpreted by Spring | Final catch for translated data access errors |
| `TransientDataAccessException` | Transient failure group in Spring's classification | Consider retrying **only if the operation is safe** |
| `NonTransientDataAccessException` | Failure group not expected to resolve simply by retrying | Check input, schema, configuration, permissions |
| `OptimisticLockingFailureException` | Stale version/CAS in an optimistic locking workflow | Resolve conflict, reload, and retry the entire unit of work if valid |
| `DuplicateKeyException` | Duplicate key in Spring semantics | Map to conflict when appropriate for the current operation |
| `DataAccessResourceFailureException` | Unable to reach the data resource | Check cluster/connectivity; do not always retry immediately |
| `QueryTimeoutException` | Query timed out in Spring's classification | Investigate indexes, load, deadlines, and mutation certainty |

**Important note:** this table describes **Spring exception families that carry application meaning**, **not an immutable one-to-one mapping table from the Couchbase SDK**. For example, do not assert that `DocumentExistsException` **always** becomes `DuplicateKeyException`, or that every SDK timeout **always** becomes `QueryTimeoutException` across every version/call path. Test the actual exception class at the boundary you are using.

### Benefits of exception translation

Suppose a service uses a Spring Data Repository:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.OptimisticLockingFailureException;

public class ProductWriteService {
    private final ProductRepository repository;

    public ProductWriteService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product changePrice(String id, long newPrice) {
        if (newPrice < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }

        Product product = repository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));

        product.setPrice(newPrice);
        try {
            return repository.save(product);
        } catch (OptimisticLockingFailureException ex) {
            throw new ProductVersionConflictException(id, ex);
        } catch (DataAccessException ex) {
            throw new ProductStorageException("Cannot save product", ex);
        }
    }
}
```

`ProductNotFoundException`, `ProductVersionConflictException`, and `ProductStorageException` are **application-defined domain exceptions**, not built-in Spring Data classes. They are covered in detail in a later section.

The pattern above helps the service separate three decisions:

- Missing ID → "not found" business error.
- CAS conflict via `@Version` → stale version error.
- Other data access errors → infrastructure error for higher layers to classify/log.

**Verify the actual exception class:** if an operation goes directly through the SDK or a helper layer that does not apply translation, a `CouchbaseException` may propagate instead of a `DataAccessException`. Do not catch `DataAccessException` and assume it covers every data access path in the application.

## 4. `CouchbaseExceptionTranslator` and Translation Boundaries

Spring Data Couchbase provides:

```java
org.springframework.data.couchbase.core.CouchbaseExceptionTranslator
```

This class implements `org.springframework.dao.support.PersistenceExceptionTranslator` and exposes:

```java
DataAccessException translateExceptionIfPossible(RuntimeException ex)
```

According to the interface contract, the method **may return `null` when an exception should not be translated**. Reason: not every `RuntimeException` thrown in an access path originates from Couchbase; it may come from application logic, input data, or a programming bug.

### Interpreting translation results

```mermaid
flowchart TD
    A["RuntimeException in access path"] --> B{"Appropriate error to translate?"}
    B -->|Yes| C["DataAccessException / subclass"]
    B -->|No| D["Keep original exception or another handling path"]
    C --> E["Service: conflict, infrastructure, domain message"]
    D --> E
    E --> F["HTTP / retry / audit"]
```

Example illustrating how to invoke the translator **to understand the contract**, without needing to implement manual translation in every Repository:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.couchbase.core.CouchbaseExceptionTranslator;

public class TranslationExample {
    private final CouchbaseExceptionTranslator translator =
        new CouchbaseExceptionTranslator();

    public DataAccessException translateIfAppropriate(
            RuntimeException original) {
        return translator.translateExceptionIfPossible(original);
        // May return null: the caller must inspect the result.
    }
}
```

`original` is a runtime exception passed in by the caller; the method may return `null` instead of a `DataAccessException`. This snippet is only for observing the translator contract; **it is not recommended for every service to call it manually when using a Repository that already handles translation**.

### `@Repository` and the direct SDK do not share the same boundary

| Call path | Exception groups typically observed | Warning |
| --- | --- | --- |
| `ProductRepository.findById/save` | `DataAccessException` or domain/mapping exceptions depending on the situation | Translation is integrated into Spring Data, but verify actual behavior per version |
| `CouchbaseTemplate` | Spring Data data-access exceptions and other exceptions depending on the operation | Uses the template's mapping mechanism |
| Direct `Cluster.query(...)` | SDK `CouchbaseException` and subclasses | Does not automatically pass through the Repository translator |
| Direct `collection.get/insert/replace` | SDK `DocumentNotFoundException`, `DocumentExistsException`, timeout, CAS... | KV API has its own contract |
| Reactive Repository/Template | Error signal upon subscribe | Do not treat `Mono.empty()` as an error |
| Reactive SDK | SDK error signal, potentially the raw exception | Not automatically converted to `DataAccessException` |

**Do not lose the root cause:** when wrapping/translating an exception, preserve `cause` so operators can trace the SDK error context. However, at the HTTP API boundary, never expose the full `cause` or exception message—which may contain internal system details—to end users.

### Do not catch every `RuntimeException` and label it a database error

```java
// Design anti-pattern.
try {
    productRepository.save(product);
} catch (RuntimeException ex) {
    throw new ProductStorageException("Database unavailable", ex);
}
```

The snippet above can turn an `IllegalArgumentException`, business calculation error, or programming bug into "database unavailable", producing an incorrect HTTP status and masking the real failure. Only catch exception groups **appropriate for what you intend to handle**, and let unexpected errors be logged at the boundary layer according to policy.

## 5. Native Exceptions from the Couchbase Java SDK

SDK 3.x has the base class:

```java
com.couchbase.client.core.error.CouchbaseException
```

This is an unchecked exception (`RuntimeException`). SDK-specific exceptions typically inherit from this class and may carry an `ErrorContext` for request diagnostics. Besides SDK errors, application code can still encounter validation/mapping errors or other `RuntimeException`s, so not every error during a Java operation can be reduced to `CouchbaseException`.

### Table of common SDK exceptions

| SDK exception | Typical scenario | Application classification |
| --- | --- | --- |
| `DocumentNotFoundException` | `collection.get(id)` for a non-existent ID | Not found; do not blindly retry |
| `DocumentExistsException` | `collection.insert(id, body)` when the ID already exists | Duplicate/conflict; do not automatically switch to upsert |
| `CasMismatchException` | `replace/remove` with a stale CAS | Concurrency conflict |
| `AmbiguousTimeoutException` | Request timed out, but the mutation **may have been applied** | Outcome unknown; requires reconciliation |
| `UnambiguousTimeoutException` | SDK determined the operation did not succeed before timing out | Retry may be considered after analyzing conditions |
| `RequestCanceledException` | SDK canceled the request due to dispatch/retry/cancellation conditions | Inspect ErrorContext; do not retry indefinitely |
| `TemporaryFailureException` | Service or KV returned a temporary error | Signal to investigate availability |
| `ServiceNotAvailableException` | Required service is not yet available | Infrastructure/config; consider failing fast |
| `AuthenticationFailureException` | Invalid credentials/service permissions | Check auth/config/RBAC; do not treat DB 401 as user 401 |
| `CollectionNotFoundException` | Target collection/scope cannot be found | Wrong keyspace or not yet provisioned |
| `ParsingFailureException` | Invalid SQL++ syntax | Fix the query; do not retry the same statement |
| `IndexNotFoundException` | Query relies on an index that was not found | DDL/index/query context; do not create indexes ad hoc from requests |
| `DurabilityAmbiguousException` | Durable write has an uncertain outcome | Reconcile by key/idempotency; avoid blind retries |

Specific names and semantics should be verified against the Couchbase Java SDK version in use. Other errors such as Query planner, decoding, encoding, document locking, or timeouts may require dedicated handling. **Do not treat this table as an exhaustive list.**

### Example using the SDK directly

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.RequestCanceledException;

public class RawProductWriter {
    private final Collection products;

    public RawProductWriter(Cluster cluster) {
        products = cluster.bucket("catalog")
            .scope("commerce")
            .collection("products");
    }

    public void insertOnce(String id, JsonObject body) {
        try {
            products.insert(id, body);
        } catch (DocumentExistsException ex) {
            throw new ProductVersionConflictException(id, ex);
        } catch (AmbiguousTimeoutException ex) {
            throw new WriteOutcomeUnknownException(id, ex);
        } catch (RequestCanceledException ex) {
            throw new ProductStorageException(
                "Product storage request was canceled", ex
            );
        } catch (CouchbaseException ex) {
            throw new ProductStorageException("Product insert failed", ex);
        }
    }
}
```

Here `ProductVersionConflictException` serves as an application conflict group; in a real system you can define a separate `ProductAlreadyExistsException` domain exception to distinguish **duplicate key** from **CAS conflict**. `WriteOutcomeUnknownException` represents a state different from a confirmed failure. **Do not turn an ambiguous timeout into a "not written" error.**

### Why is keeping SDK error types at the infrastructure layer worthwhile?

The SDK provides details that an abstract `DataAccessException` may not fully convey, such as **request lifecycle**, KV/Query service, retry reasons, response state, and certainty about side effects. An SDK-backed adapter can classify errors into domain exceptions **after reading the error properties**, rather than collapsing all SDK exceptions into a single generic error and losing ambiguous timeout semantics.

Business services should not depend on individual SDK subclasses everywhere. It is usually best to isolate SDK logic inside an adapter/gateway, map errors to a small set of application-meaningful types, and handle them consistently in services/controllers.

## 6. "Not Found" Is Different from "Data Access Error"

Suppose we need to read document ID `product::UNKNOWN`.

### Spring Data Repository: `Optional.empty()`

```java
import java.util.Optional;

Optional<Product> found =
    productRepository.findById("product::UNKNOWN");

if (found.isEmpty()) {
    // Document does not exist according to the read result.
    // This is not automatically a DataAccessException.
}
```

`CrudRepository.findById` uses `Optional<Product>` for its synchronous return type. **A missing ID** is normally represented by `Optional.empty()`, rather than necessarily throwing an exception. A service may choose to turn an empty result into a **domain exception**:

```java
Product product = productRepository.findById(id)
    .orElseThrow(() -> new ProductNotFoundException(id));
```

This is an API/domain decision, not an SDK → Spring translation. For a `GET /products/{id}` endpoint, returning `404 Not Found` may be appropriate if the caller is permitted to know that the document does not exist.

### Direct SDK: `DocumentNotFoundException`

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.core.error.CouchbaseException;

public ProductDto loadRaw(
        Collection collection, String id) {
    try {
        var result = collection.get(id);
        var json = result.contentAsObject();
        return new ProductDto(
            json.getString("sku"),
            json.getString("name")
        );
    } catch (DocumentNotFoundException ex) {
        throw new ProductNotFoundException(id);
    } catch (CouchbaseException ex) {
        throw new ProductStorageException("Product read failed", ex);
    }
}
```

`ProductDto` is an application-defined DTO (for example `record ProductDto(String sku, String name)`). In the SDK, `collection.get(id)` requires an existing document; if the ID does not exist, the SDK may throw `DocumentNotFoundException`, unlike Spring Data's `findById`.

**Applicability condition:** "not found" is not proof that the document was never created. It could have been deleted, expired via TTL, read from the **wrong collection**, or a previous write may still have an unknown outcome. Depending on business requirements, additional audit/reconciliation may be needed.

### `SELECT` returning zero rows vs. `QUERY` errors

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "nonexistent-category";
```

The query returns **0 rows** if no document matches. This differs from `ParsingFailureException` when SQL++ syntax is invalid, `IndexNotFoundException` when no suitable index exists, or a timeout when the Query Service does not finish.

| Scenario | "Normal" outcome | Handling |
| --- | --- | --- |
| `repository.findById(id)` finds nothing | `Optional.empty()` | Domain not found or default behavior per contract |
| `collection.get(id)` finds nothing | `DocumentNotFoundException` | Convert to domain not found if appropriate |
| `@Query` by category finds no rows | Empty list | Return empty list; do not turn into 500 |
| Query has parse/index/permission error | Exception/Query failure | Investigate infrastructure/configuration error |
| `DELETE` matches no documents | May have no `RETURNING` rows | Define idempotency contract and mutation count |

### Avoid turning infrastructure errors into "product not found"

```java
// Anti-pattern: swallowing all errors and pretending not found.
try {
    return repository.findById(id);
} catch (RuntimeException ex) {
    return Optional.empty();
}
```

If the cluster times out or credentials are wrong, this snippet causes the UI to show "product does not exist", hiding an operational incident, producing misleading state, and endangering downstream flows. **Only return empty when the data is genuinely absent according to the operation's contract.**

## 7. Duplicate Document Keys and Optimistic Locking Are Two Different Conflicts

### Duplicate key on `insert`

When creating a new document with the SDK:

```java
collection.insert(
    "product::KB-101",
    JsonObject.create().put("sku", "KB-101")
);
```

If the key already exists, the SDK typically throws `DocumentExistsException`. This means the command requested **creation**, but the key is no longer free.

For a `POST /products` API, the application can return `409 Conflict`, unless the product contract supports an idempotency key and treats repeated requests as replays of the same completed operation.

**Do not blindly switch `insert` to `upsert` to "make the error go away"**: upsert can overwrite an existing document, dropping fields, resetting TTL, or overwriting someone else's data. This must be a deliberate business decision.

### CAS and `@Version`

Spring Data Couchbase supports optimistic locking using `@Version` on a `long` field. When an entity is loaded via Repository/Template, the version field receives the current CAS; on `save`, the versioning mechanism detects if another actor modified the document.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Couchbase
    A->>DB: Read Product, CAS=C1
    B->>DB: Read Product, CAS=C1
    A->>DB: save with CAS=C1
    DB-->>A: Success, CAS=C2
    B->>DB: save with CAS=C1
    DB-->>B: Optimistic locking conflict
```

When operating via a suitable Repository/Template, the application may receive:

```java
org.springframework.dao.OptimisticLockingFailureException
```

When using the KV SDK with an explicit CAS (for example `ReplaceOptions.cas(expectedCas)`), the native exception is typically:

```java
com.couchbase.client.core.error.CasMismatchException
```

Both exceptions express **the same business concept**—the record changed since it was read—but belong to **two different APIs**.

### Example of CAS-guarded replace with the SDK

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.json.JsonObject;

public void renameWithCas(
        Collection collection, String id, String name) {

    GetResult current = collection.get(id);
    long expectedCas = current.cas();
    JsonObject body = current.contentAsObject();
    body.put("name", name);

    try {
        collection.replace(
            id,
            body,
            ReplaceOptions.replaceOptions().cas(expectedCas)
        );
    } catch (CasMismatchException ex) {
        throw new ProductVersionConflictException(id, ex);
    }
}
```

This snippet uses the SDK API for a read → modify → write flow. If another actor updates the document between `get` and `replace`, the old CAS will no longer match.

### Handling conflicts properly

There are three options depending on business requirements:

1. **Return conflict** to the client so the user can decide whether to reload the data.
2. **Re-read, re-apply changes, and retry the entire cycle** up to a maximum attempt count, only if the operation can be safely repeated.
3. **Use transactions/business commands** if multiple invariants must hold across multiple documents.

Do not catch `OptimisticLockingFailureException` and immediately call `save` on **the same object with the stale CAS** without reloading/resolving the new state. Likewise, never manually increment `@Version` or assign an arbitrary CAS: CAS is opaque metadata managed by Couchbase.

## 8. Timeouts: Confirmed Failure or Unknown Outcome?

In a distributed system, a request can reach the server and complete a write, while the client loses the connection before receiving the response. The SDK has no way to always know the exact final state of a mutation.

### `UnambiguousTimeoutException`

The SDK has determined that **the request did not complete successfully**. For example, the error occurred before the request could cause side effects, or enough information was available to conclude failure.

This **does not automatically guarantee that retrying is safe at the business level**. You still must check whether the operation is idempotent, whether the user still has permission, deadlines, retry limits, and system load.

### `AmbiguousTimeoutException`

The SDK **cannot be certain whether the operation produced side effects**. This is especially critical for `insert`, `upsert`, `replace`, and workflows like inventory deduction.

```mermaid
sequenceDiagram
    participant App as Application
    participant DB as Couchbase
    App->>DB: INSERT with requested key
    DB->>DB: May have written successfully
    Note over App,DB: Response lost or arrived too late
    DB--xApp: No acknowledgment received
    App->>App: AmbiguousTimeoutException
    Note over App: Must not conclude it was not written
```

An `AmbiguousTimeoutException` must not be turned into **"operation definitely failed"** and blindly retried. When duplicate writes could cause side effects, you need to:

- Use a **stable document key** or **idempotency key** per logical request.
- Re-read state by key and compare request ID/business version when it is safe to do so.
- If still unverified, return an "unknown/pending" status or enqueue for reconciliation.
- Do not deduct inventory/charge payment/emit external events again without confirming whether the earlier operation executed.

### `DurabilityAmbiguousException`

When using Couchbase's durable write mechanisms, `DurabilityAmbiguousException` likewise indicates that **the durability/write outcome was not definitively confirmed**. It must not be treated as a guarantee that "the document was not saved".

**Operational takeaway:** a timeout is a **symptom**, not always the root cause. There may be network congestion, unready connections, an overloaded Query Service, slow indexes, node rebalancing, or GC pressure. Merely raising timeouts without addressing the root cause can worsen queues and load.

## 9. `RequestCanceledException` and Internal SDK Retry Mechanisms

The Couchbase Java SDK has a **RetryStrategy** and automatically retries certain requests when conditions are safe enough. Retry decisions depend on the **request lifecycle stage** and whether the operation is **idempotent**.

In the general lifecycle:

1. **Pre-dispatch:** the request has not yet been sent to an endpoint; some transient errors can be retried without side effects.
2. **Dispatch:** the request is already on the wire; if the connection drops, it is uncertain whether the server received or applied the mutation.
3. **Response arrived:** the SDK received a result from the server to decide success, a specific error, or retry eligibility based on the response.

`RequestCanceledException` can occur when the SDK decides it cannot continue retrying, the system experiences backpressure, the request is canceled before its deadline, or the SDK is shutting down. **It does not imply that all canceled requests definitely had no side effects.**

Example handling in an adapter:

```java
import com.couchbase.client.core.error.RequestCanceledException;

try {
    products.insert(documentId, body);
} catch (RequestCanceledException ex) {
    // Record ErrorContext safely and hand off to reconciliation
    // if the operation may already have been dispatched.
    throw new ProductStorageException(
        "Insert canceled; outcome requires investigation", ex
    );
}
```

Do not write a `while(true)` retry loop in application code when the SDK has already retried multiple times. If retrying at the service layer, define a **shared budget** (total attempts, deadline, backoff, jitter) to avoid amplifying load on an already stressed cluster.

### Idempotency does not mean "harmless to execute any number of times" in every context

| Operation | Property to watch | When retrying |
| --- | --- | --- |
| `GET` by ID | Read-only, does not alter the document | Usually a retry candidate for transient infrastructure errors |
| Read-only `SELECT` | Typically has no side effects | Consider query/index cost and deadline |
| `INSERT` with a stable key | Does not overwrite an existing key | If the first attempt succeeded, the next may return `DocumentExists`; must reconcile |
| `UPSERT` with the same body | May produce a nearly identical final state | Still changes CAS/expiry, callbacks/events, or time-dependent state |
| `UPDATE SET count = count + 1` | **Not idempotent** | Blind retries risk double-incrementing |
| Deduct inventory and create order | Multiple side effects | Requires idempotency/transaction/outbox |
| `DELETE` by ID | Final state is typically "document gone" | Second attempt may receive not found; still verify audit and permissions |

**Rule:** Do not judge idempotency solely from SQL++ syntax. Evaluate the **entire business task**, including TTL, CAS, emitted events, payments, and state external to Couchbase.

## 10. `ErrorContext`: Reading Root Causes Without Leaking Data

Most `CouchbaseException` instances can expose an `ErrorContext` via `context()`. SDK documentation notes that the context **may be `null`**, and fields inside the context can vary by request type and SDK version.

For example, a KV timeout might contain information such as:

```text
requestType: GetRequest
reason: TIMEOUT
service: KV
bucket: catalog
scope: commerce
collection: products
timeoutMs: 2500
retried: 3
retryReasons: [ENDPOINT_NOT_AVAILABLE]
```

This is an **illustrative structure**, not a stable JSON schema for every `ErrorContext`. In production, the context may contain document IDs, endpoints, query paths, or internal data; do not display it verbatim to end users.

### How to retrieve `ErrorContext` in the SDK

```java
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.context.ErrorContext;

public void recordSdkFailure(
        CouchbaseException ex, String operation) {
    ErrorContext context = ex.context();

    // Logging pseudocode: production requires a logger, masking, and trace id.
    String category = ex.getClass().getSimpleName();
    String contextKind =
        context == null ? "none" : context.getClass().getSimpleName();

    System.err.println("operation=" + operation
        + ", exception=" + category
        + ", errorContextType=" + contextKind);
}
```

This pattern intentionally **avoids printing `context.toString()`** because it may contain sensitive data. In a real application, use a centralized logger, correlation/trace IDs, stable error codes, and retention policies; extract only approved fields.

### Investigation checklist using `ErrorContext`

| Question | Signals to look for |
| --- | --- |
| Was it sent to the server? | Request lifecycle/retry reason, ambiguous vs. unambiguous timeout |
| Which service had an issue? | KV, Query, Search, Analytics... |
| Are there connectivity signs? | `ENDPOINT_NOT_AVAILABLE`, `CHANNEL_CLOSED...`, wait times |
| How many times did the SDK retry? | `retried` and `retryReasons` when present |
| Could it be the wrong keyspace? | Bucket/scope/collection identified in context, query context |
| Is it a query/index issue? | Query service and controlled error code/statement logging |
| Is it latency? | Deadline, timeout, total processing time |

**Do not use `ErrorContext` field names as a public API contract.** SDK documentation treats many context details as diagnostic and subject to change. Build monitoring around exception types, stable application error categories, and trace IDs.

## 11. SQL++: Query and Index Errors Differ from KV Document Errors

Spring Data Couchbase supports `@Query` and `CouchbaseTemplate` for querying by JSON fields; the direct SDK offers `Cluster.query(...)`. These queries run through the **Query Service**, which is a different path from KV `collection.get(id)`.

### A valid query

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductQueryRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category AND active = true")
    List<Product> findActiveByCategory(
        @Param("category") String category
    );
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are **Spring Data SpEL expressions** for projection/keyspace and the type discriminator. `$category` is a SQL++ value parameter; direct Java SDK `Cluster.query` **does not resolve SpEL**.

### Query Service error groups

| Issue | Possible signs/SDK exceptions | Handling direction |
| --- | --- | --- |
| Invalid SQL++ syntax | `ParsingFailureException` | Fix the `@Query`/SQL++ statement; do not retry verbatim |
| Missing/unready suitable index | `IndexNotFoundException` or other planner/query error | Correct collection, index, `EXPLAIN` |
| Query context wrong bucket/scope | Query failure, missing keyspace, unexpected 0 rows | Verify `FROM`, `@Scope`, `@Collection` |
| Missing Query/Index permissions | Authentication/authorization failure | Check RBAC; do not return credential details |
| Query too slow | Timeout/cancellation | Indexes, projection, pagination, load limits |
| Incorrect SQL++ parameters | Bind/parse/logic error | Verify `$1`/`$name`, `@Param`, and data types |
| JSON schema differs from entity | Conversion/mapping failure or null fields | Check discriminator, alias, `MISSING/NULL`, and converter |

### Valid SQL++ but missing index

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 1600000;
```

This statement is syntactically valid. If the collection lacks an appropriate index, the Query Service may return a planning/index error or choose a very slow plan if another index permits a broad scan.

A candidate index:

```sql
CREATE INDEX idx_products_category_price
ON `catalog`.`commerce`.`products`(category, price);
```

This is only an **inspection suggestion**, not a universal optimal index for every workload. When running `EXPLAIN`, examine discriminator filters, tenant predicates, `ORDER BY`, entity projections, and actual selectivity.

### Do not catch all Query errors and return empty

A `@Query` returning an empty `List<Product>` is a **valid** business result when no documents match. `IndexNotFoundException`/timeouts do not mean "no products"; converting them into `List.of()` hides incidents and leads to inaccurate reporting.

### Do not concatenate input into the query to "dodge parameter errors"

```java
// Anti-pattern: user input can alter SQL++ syntax.
String sql = "SELECT p.sku FROM `catalog`.`commerce`.`products` AS p "
           + "WHERE p.category = '" + userCategory + "'";
```

```java
// SDK pattern: fixed query, separate parameters.
String sql = """
    SELECT p.sku
    FROM `catalog`.`commerce`.`products` AS p
    WHERE p.category = $category
    """;
JsonObject params = JsonObject.create()
    .put("category", userCategory);

var result = cluster.query(
    sql,
    queryOptions().parameters(params)
);
```

Remember to import `JsonObject` and `queryOptions` when placing this snippet in a Java class. A properly bound query **can still lack a tenant filter** or return too many rows, because parameter binding solves syntax injection, not authorization or performance.

## 12. Entity Mapping Errors Are Not Query Service Errors

Couchbase documents are semi-structured JSON. When Spring Data reads a document, the converter must map the body and metadata into a Java entity. The Query Service can execute SQL++ successfully while **row → entity conversion still fails**.

Example of an incompatible body change:

```json
{
  "sku": "KB-101",
  "price": "unknown",
  "active": true
}
```

In the `Product` entity from section 2, `price` is a `Long`. The JSON string `"unknown"` is not a valid number and may cause a converter/mapping error rather than a SQL++ syntax error. Meanwhile, a `price` of `NULL`/`MISSING` may map to Java `null` depending on configuration; these are distinct situations.

### Classifying three root causes

| Layer | Scenario | What to check |
| --- | --- | --- |
| SQL++ Query Service | Parse/planner/index errors | SQL++ statement, query context, indexes |
| Mapping/Converter | Renamed field, wrong type, incompatible discriminator, missing constructor | `@Field`, `@TypeAlias`, conversion, JSON schema |
| Domain/Validation | Negative price, out of stock, record locked by status | Validators, business invariants |

Do not "fix" a mapping error by catching the exception and returning a `Product` with all `null` fields. That creates an invalid entity and risks overwriting the document if the service subsequently calls `save`.

### `@Id`, `@Version`, and metadata in queries

For a Repository returning full entities via `@Query`:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND sku = $sku")
List<Product> findBySku(@Param("sku") String sku);
```

`#n1ql.selectEntity` generates a projection containing the metadata needed for Spring Data to map ID/CAS. A hand-written SQL++ query like `SELECT p.sku, p.price` may return valid JSON yet **lack the ID/CAS or compatible aliases** to hydrate a full `Product`.

This can be a **query-to-mapper contract error**, not Couchbase "losing the ID". When you only need a few fields for display, use a projection/DTO matching the result shape instead of forcing an incomplete full entity.

### Discriminator mismatch issues

If documents were inserted via the SDK or Workbench without the type discriminator required by `#{#n1ql.filter}`, `@Query` may return empty **without throwing an exception**. Compare:

- What type key/alias do documents saved through Spring Data have?
- Do legacy documents share the same key/alias?
- Does the Repository map to the right scope/collection?
- Does a plain JSON query see the data while a query with `#n1ql.filter` does not?

Do not arbitrarily drop the type filter in a multi-type collection just to "fix empty results"; doing so can cause the mapper to read the wrong entity type.

### Validation exceptions also belong separate

If an entity or DTO is validated with Bean Validation, constraint failures may surface as validation exceptions (such as `jakarta.validation.ConstraintViolationException` in modern Jakarta stacks), not necessarily `DataAccessException` or SDK `CouchbaseException`. Return HTTP `400` for user-correctable input errors and keep them distinct from internal storage errors.

## 13. Designing Domain Exceptions for the Application Layer

A stable API should not expose SDK class names to callers. You can define **a focused set of domain exceptions** with clear purposes:

```java
public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException(String id) {
        super("Product not found");
    }
}

public class ProductVersionConflictException extends RuntimeException {
    public ProductVersionConflictException(
            String id, Throwable cause) {
        super("Product version conflict", cause);
    }
}

public class ProductStorageException extends RuntimeException {
    public ProductStorageException(
            String message, Throwable cause) {
        super(message, cause);
    }
}

public class WriteOutcomeUnknownException extends RuntimeException {
    public WriteOutcomeUnknownException(
            String id, Throwable cause) {
        super("Write outcome cannot be confirmed", cause);
    }
}
```

In a real Java project, these four `public` classes should reside in **their respective files** or become nested classes per convention; the snippet above shows concise contracts so learners can see the differences, **not a single Java file meant to compile verbatim**.

In the sample code, constructors accept `id` to indicate that business context is known where the exception is thrown, yet **do not embed the ID in the public message**. The application can store the ID in a controlled field or write it to masked logs, avoiding sending internal keys with sensitive data to every caller.

### Mapping table from technical errors to domain decisions

| Situation | Lower-layer error/result | Potentially suitable domain decision |
| --- | --- | --- |
| GET by ID has no document | Repository `Optional.empty()` or SDK `DocumentNotFoundException` | `ProductNotFoundException` |
| POST create hits duplicate ID | SDK `DocumentExistsException` or equivalent translated Spring error | `ProductAlreadyExistsException` / conflict |
| Save stale entity | Spring `OptimisticLockingFailureException` | `ProductVersionConflictException` |
| KV replace stale CAS | SDK `CasMismatchException` | `ProductVersionConflictException` |
| Write ambiguous timeout | `AmbiguousTimeoutException` / `DurabilityAmbiguousException` | `WriteOutcomeUnknownException` + reconciliation |
| Query index/cluster unavailable | Appropriate SDK/`DataAccessException` | `ProductStorageException`, may indicate temporary service issue |
| Negative price | Validation/service | `400` input error, do not throw database error |
| No permission to edit product | Authorization | `403` or non-disclosure policy, not an SDK error |

**You do not need a separate class for every SDK exception.** Create domain codes only where they govern API/application behavior, and retain `cause` for technical investigation. The same error may call for different actions depending on context: a duplicate key on `insert` is a conflict, whereas a replayed request with the same idempotency key may return the previously recorded result.

## 14. HTTP Boundary: Turning Errors into Safe Messages

In Spring MVC/Spring WebFlux, the API layer can return **Problem Details** (`ProblemDetail` in Spring Framework 6) or a system-defined response schema. The goal is to return meaningful error codes without exposing stack traces, credentials, Query Service statements, or document bodies.

### Recommended rules for the product API

| Scenario | Typically appropriate HTTP status | Notes |
| --- | --- | --- |
| ID does not exist, caller allowed to know | `404 Not Found` | Do not use for timeouts |
| JSON request invalid type/validation | `400 Bad Request` | Specify valid public fields only |
| Version conflict or duplicate key | `409 Conflict` | Client can reload state |
| Caller lacks permission | `403 Forbidden` | May choose 404 under non-disclosure policies |
| DB/Query Service temporarily unavailable | `503 Service Unavailable` | Use only when the app genuinely concludes unavailability |
| Backend timeout | `503` or `504` depending on gateway/API policy | Do not assert that the mutation failed |
| Programming bug or unexpected converter error | `500 Internal Server Error` | Log internally, minimal response |
| Mutation outcome unknown | Status per API design, possibly `202 Accepted` with reconciliation ID or suitable `503` | Do not return a definitive "failed" when unknown |

**HTTP status must not be chosen solely by exception class.** An SDK `AuthenticationFailureException` usually reflects configured credentials **between the application and Couchbase**, and does not automatically mean the HTTP user needs to log in again. If the DB user is wrong, that is typically a **server configuration** issue and should not be forwarded directly as `401 Unauthorized` to the client.

### `@RestControllerAdvice` example

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.dao.DataAccessException;

@RestControllerAdvice
public class ProductErrorHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ProblemDetail notFound(ProductNotFoundException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Product not found");
        problem.setDetail("The requested product was not found.");
        return problem;
    }

    @ExceptionHandler(ProductVersionConflictException.class)
    public ProblemDetail versionConflict(
            ProductVersionConflictException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setTitle("Product version conflict");
        problem.setDetail("Refresh the product and retry if appropriate.");
        return problem;
    }

    @ExceptionHandler(ProductStorageException.class)
    public ProblemDetail storageProblem(ProductStorageException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        problem.setTitle("Product storage is temporarily unavailable");
        problem.setDetail("Please retry later.");
        return problem;
    }
}
```

This example is only a **minimal handler for three domain errors**; a production application also needs to handle `WriteOutcomeUnknownException`, validation, and unexpected errors per API policy, alongside structured logging/tracing. You cannot assume every `ProductStorageException` is transient; certain configuration/schema errors may call for 500 instead of 503.

### Do not leak internal information

Never return directly:

```java
problem.setDetail(ex.getMessage());  // Not recommended for SDK/DB errors.
```

Exception messages may include bucket, collection, document ID, query statement, endpoint, and infrastructure context. Use **application-controlled public messages**. Include stable error codes such as `PRODUCT_VERSION_CONFLICT` or `STORAGE_UNAVAILABLE` in the response if clients need to distinguish them, and record a trace ID to aid investigation.

## 15. Reactive: Exceptions Are Emitted as Error Signals

When using `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`, results are returned as Reactor `Mono`/`Flux`. Errors raised in the processing stream flow through **onError**, rather than being thrown directly where the publisher is constructed.

### `Mono.empty()` vs. `Mono.error(...)`

```java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {
}
```

When `findById(id)` finds nothing, it typically returns `Mono.empty()`. To turn the absence of a product into a domain error:

```java
public Mono<Product> loadRequired(String id) {
    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ));
}
```

**Do not use `onErrorResume(ex -> Mono.empty())` for all errors.** If the cluster connection fails, turning the error into empty equates infrastructure unavailability with "not found".

### Mapping conflicts in a read-modify-write stream

```java
import reactor.core.publisher.Mono;
import org.springframework.dao.OptimisticLockingFailureException;

public Mono<Product> changePriceReactive(
        String id, long newPrice) {

    if (newPrice < 0) {
        return Mono.error(
            new IllegalArgumentException("Negative price")
        );
    }

    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ))
        .flatMap(product -> {
            product.setPrice(newPrice);
            return reactiveProductRepository.save(product);
        })
        .onErrorMap(
            OptimisticLockingFailureException.class,
            ex -> new ProductVersionConflictException(id, ex)
        );
}
```

`onErrorMap` translates only specific optimistic locking errors; other validation/domain errors remain unchanged. A real system must verify the Spring Data version, CAS configuration, and mapping behavior to confirm the actual exception type emitted by `save`.

### `doOnError` is for observation, not swallowing errors

```java
return reactiveProductRepository.findById(id)
    .doOnError(ex -> logger.warn(
        "productReadFailed errorType={}",
        ex.getClass().getSimpleName()
    ))
    .switchIfEmpty(Mono.error(new ProductNotFoundException(id)));
```

`logger` is the application logger. `doOnError` is an observational side effect; it **does not handle or recover from the error**. If `logger` needs a trace ID, obtain it from the appropriate tracing context; avoid logging raw document IDs or sensitive messages depending on policy.

### Retries in Reactor must be placed carefully

```java
import java.time.Duration;
import org.springframework.dao.TransientDataAccessException;
import reactor.util.retry.Retry;

Mono<Product> readWithLimitedRetry(String id) {
    return reactiveProductRepository.findById(id)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .filter(ex -> ex instanceof TransientDataAccessException)
        )
        .switchIfEmpty(Mono.error(new ProductNotFoundException(id)));
}
```

This example retries only an **idempotent read path** for errors in Spring's transient group. In a project using the reactive SDK directly, errors may be SDK `CouchbaseException` rather than `TransientDataAccessException`; adjust the predicate after verifying real behavior. **Do not copy this retry block indiscriminately onto write paths.**

Do not call `block()` inside a WebFlux pipeline without clear justification and an appropriate scheduler isolation strategy; blocking the event loop can cause stalls, cascading timeouts, and widespread failures.

## 16. Safe Operation-Specific Retry Policies

There is no single rule like "retry every `DataAccessException`" or "retry every `CouchbaseException`". Policies must account for both **operation semantics** and **error certainty**.

### Recommended decision matrix

| Scenario | Retry immediately? | Reasonable action |
| --- | --- | --- |
| `findById` read times out with unclear outcome | Limited retries possible if read is idempotent | Backoff, deadline, observability |
| `DocumentNotFoundException` on get | No | Return not found / check keyspace if unexpected |
| `DocumentExistsException` on insert | Not automatically | Conflict or verify idempotency key |
| `OptimisticLockingFailureException` | Do not retry the same `save` with stale CAS | Re-read and recompute business logic |
| `CasMismatchException` | Do not retry replace with same body and stale CAS | Refresh state / reconcile |
| `AmbiguousTimeoutException` on mutation | **Do not retry blindly** | Verify state by key/idempotency |
| `DurabilityAmbiguousException` | **Do not retry blindly** | Reconcile durability/outcome |
| `ParsingFailureException` | No | Fix query/input |
| `IndexNotFoundException` | Not via infinite retries | Provision/wait for index readiness via deployment process |
| `AuthenticationFailureException` | No | Fix credentials/RBAC/configuration |
| `TemporaryFailureException` | Possible, with limits | Evaluate SDK retries and cluster load |
| `RequestCanceledException` | Depends on cause | Analyze context and idempotency; may fail fast |

### Deadlines and retry budgets

Suppose an HTTP request has a 2-second deadline, the SDK query timeout is 5 seconds, and the application retries 4 times. That configuration is **inconsistent**: the client may give up before the server finishes, while the backend continues generating load.

You should define:

1. An **overall deadline** for a business request.
2. Per-operation KV/Query timeouts aligned with expected latency.
3. Additional retries **on top of internal SDK retries**.
4. Backoff/jitter to avoid synchronized retry storms across pods.
5. Concurrency limits/circuit breakers/bulkheads under load.
6. Idempotency and reconciliation rules for every mutation with side effects.

Do not simply increase timeouts or allow unbounded retries when error rates rise; that can worsen failures through queuing and saturation.

### Do not treat retries as a data synchronization mechanism

A `@Query` filtering by attribute may not immediately see a newly saved document because the Query/Index Service updates asynchronously depending on scan consistency. If the application knows the ID and needs to confirm a fresh write, a **KV read by ID** is usually preferable to endlessly retrying a SQL++ query by category.

When SQL++ must observe newly indexed data, `REQUEST_PLUS` scan consistency can be considered at the cost of higher query latency. `REQUEST_PLUS` does not make a multi-step flow atomic, does not replace CAS, and does not turn an ambiguous mutation into a confirmed success.

## 17. Transactions, TTL, and Durability in Error Handling

### Transaction retries differ from retrying an ordinary method

Couchbase transactions provide control mechanisms for a group of operations spanning multiple documents. However, a transaction retry can **re-execute application logic** across attempts, so never place external side effects (sending email, charging payment, publishing messages) directly inside code that may re-run unless guarded by idempotency/outbox mechanisms.

Depending on the API, a transaction may return specific failures/exceptions and its outcome may not be fully deterministic during network disruptions. **Do not infer that an entire transaction rolled back solely from a network timeout**, especially when the exception is ambiguous.

### TTL expiration is not a connectivity incident

A document with a TTL can be removed upon expiration. Afterward, `findById` may return empty and SDK get may report `DocumentNotFoundException`, even though the document legitimately existed earlier.

In session/ephemeral job workflows, this may be expected behavior. Do not endlessly retry an expired document, and do not recreate it automatically unless governed by an explicit domain policy.

### Durability and write state

Durability levels affect Couchbase's write acknowledgment. Upon receiving `DurabilityAmbiguousException` or `AmbiguousTimeoutException`, a reconciliation mechanism for document state and business records may be required.

For example, when creating an Order/Reservation, derive the document key from a **request idempotency key**. When the outcome is uncertain, check the same key instead of creating a new Order with a different random ID; otherwise, one user request could become two orders.

**Do not promise "exactly once" merely because the SDK has retries or durable writes.** Business-level exactly-once semantics require idempotency, durable state, and careful handling of events outside the DB.

## 18. Operational Observability: Logs, Metrics, and Traces

An exception name alone reveals only a **symptom**. To distinguish connectivity failures, slow queries, missing indexes, or insufficient permissions, observability is needed across layers.

### Data worth recording

| Data | Operational value | Risk/safeguard |
| --- | --- | --- |
| Operation | `kv.get`, `kv.insert`, `repository.save`, `sqlpp.select` | Use static operation names only |
| Exception category | `OptimisticLockingFailureException`, `AmbiguousTimeoutException` | Stack trace not needed in every log |
| Trace/correlation ID | Links HTTP requests, services, SDK, and cluster logs | Never use as a credential |
| Bucket/scope/collection | Spot wrong keyspace | Do not expose automatically to end users |
| Latency and deadline | Spot timeouts, bottlenecks | Use histograms/percentiles |
| Retry count/reasons | Spot unstable connections, overload | Bound label cardinality |
| Query fingerprint | Distinguish query shapes | Do not log raw literals/PII |
| Rows/scanned/mutations | Detect large scans or unexpected scope | Control metric labels |
| Ambiguous outcome count | Track requests needing reconciliation | Requires workflow to drive to resolution |

In Spring Boot applications, Micrometer and OpenTelemetry can record latency, exception counts, service names, and trace IDs. **Do not put raw document IDs, emails, tenant IDs, or SQL++ statements containing sensitive data into metric labels** due to data-leak risks and high cardinality.

### Error-category logging pattern

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;

public class ProductLogExample {
    private static final Logger log =
        LoggerFactory.getLogger(ProductLogExample.class);

    public void logFailure(DataAccessException ex) {
        log.warn("product_operation_failed type={}",
            ex.getClass().getSimpleName());

        // For unexpected errors, log stack/cause in a secured,
        // controlled system; do not return them in HTTP responses.
    }
}
```

WARN-level logging for every failure should be weighed carefully to prevent log storms. When internal retries occur repeatedly, track total retry metrics and sample logs instead of emitting a heavy stack trace per attempt.

### Do not treat exception messages as a contract

Do not write business logic based on:

```java
if (ex.getMessage().contains("not found")) {
    // ...
}
```

Messages can vary by locale, SDK version, server response, request context, and appended details. Rely on **exception classes**, documented error categories/codes, or application-defined domain results. User-facing messages must be generated from stable application error codes.

## 19. Symptom Diagnostic Table

| Symptom | Cause to check first | Verification |
| --- | --- | --- |
| `findById` empty while SDK `get` reports not found | Same situation, different API contract | Check ID, bucket/scope/collection, TTL |
| `insert` fails with duplicate key | Document ID already exists | Idempotency policy, `insert` vs. `upsert` |
| Save throws optimistic locking | CAS changed | Trace read-modify-write flow, stale version |
| SDK `replace` throws `CasMismatch` | Expected CAS differs from current | Reload; do not assign CAS manually |
| Write times out, client unaware of outcome | `AmbiguousTimeout` or ambiguous durable outcome | Reconcile by key/request ID |
| SQL++ query parse fails | Syntax error, alias, unresolved SpEL | Check `@Query` vs. raw SDK SQL++ |
| Valid query throws `IndexNotFound` | Missing/unready index on target collection | `FROM`, query context, `EXPLAIN` |
| Workbench shows data, Repository returns empty | Type discriminator / scan consistency / keyspace | `_class`, `#n1ql.filter`, index |
| JSON result exists, entity mapping fails | Field type/constructor/alias/metadata mismatch | Converter, `@Field`, `@Id`/`@Version` |
| SDK reports auth fail | DB credentials or RBAC | Secrets/config, application account roles |
| Request canceled spikes | SDK unable to retry, backpressure, shutdown | Endpoints, retry reasons, threads/concurrency |
| Timeouts increase after deploy | New query, missing index, mismatched timeout/deadline | p95/p99 latency, `EXPLAIN`, rollout |
| Reactive API continuously returns `Mono.empty()` | Missing document or mapping/filter logic | ID, TTL, type filter; do not assume infra failure |
| Reactive errors turn into 404 | `onErrorResume` swallowing all errors | Switch to `switchIfEmpty` and catch by type |
| Retry created two orders | Non-idempotent mutation or unstable ID | Idempotency key, outbox/reconciliation |
| TTL updates unexpectedly | Preserve expiry / document configuration | Expiration metadata before/after |

### Ordered debugging workflow

1. **Read business intent:** is the operation a GET, insert, update, delete, SQL++ query, or transaction? Does it have side effects?
2. **Identify the API layer:** Repository/Template or raw SDK? Synchronous or reactive? Expecting `Optional/Mono.empty` or an exception?
3. **Identify the actual exception:** class, cause chain, translated `DataAccessException` or raw SDK exception?
4. **Determine side-effect state:** confirmed failure or ambiguous? Are there idempotency keys, CAS, or audits to reconcile?
5. **Verify the data source:** bucket/scope/collection, query context, type discriminator, tenant, and permissions.
6. **Verify infrastructure:** indexes, connectivity, node health, latency, request timeouts, retry reasons.
7. **Classify and respond:** 404/409/503/500, bounded retry or operational intervention, logging/tracing/auditing.

Select a remediation only after identifying the root cause. Increasing timeouts, removing CAS, or replacing `findById` with `@Query` are not default answers for an unclassified error.

## 20. Testing Exception Layers Against API Contracts

### Unit test: Repository does not find ID

Example using JUnit 5 and Mockito without starting Couchbase:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class ProductNotFoundTest {
    @Test
    void missingProductBecomesDomainNotFound() {
        ProductRepository repo = Mockito.mock(ProductRepository.class);
        when(repo.findById("product::UNKNOWN"))
            .thenReturn(Optional.empty());

        assertThrows(
            ProductNotFoundException.class,
            () -> repo.findById("product::UNKNOWN")
                .orElseThrow(() ->
                    new ProductNotFoundException("product::UNKNOWN")
                )
        );
    }
}
```

This test verifies converting `Optional.empty` into a domain exception. Better still is testing the **real service** to verify the full application contract rather than just Java's `Optional.orElseThrow`.

### Unit test: CAS conflict

Mock the Repository so `save` throws `OptimisticLockingFailureException`, then verify the service translates it into `ProductVersionConflictException`. There is no need to spin up a real Couchbase instance just to test a catch branch.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.dao.OptimisticLockingFailureException;

class ProductConflictTest {
    @Test
    void staleVersionIsReportedAsConflict() {
        ProductRepository repo = Mockito.mock(ProductRepository.class);
        Product product = new Product();
        when(repo.findById("product::KB-101"))
            .thenReturn(Optional.of(product));
        when(repo.save(any(Product.class)))
            .thenThrow(new OptimisticLockingFailureException("stale CAS"));

        ProductWriteService service = new ProductWriteService(repo);

        assertThrows(
            ProductVersionConflictException.class,
            () -> service.changePrice("product::KB-101", 1500000L)
        );
    }
}
```

This is a unit test for **error translation code**; it does not prove that the SDK or Spring Data version in use actually throws that class in every scenario. To verify **true CAS behavior**, write an integration test with two entity instances reading the same version.

### Integration tests with real Couchbase or test containers

Scenarios worth verifying:

1. Repository `findById` with a missing ID → `Optional.empty()`/reactive empty.
2. Raw SDK `collection.get` with a missing ID → `DocumentNotFoundException`.
3. Raw SDK `insert` with the same ID twice → `DocumentExistsException`.
4. Two concurrent threads modifying the same `@Version` document → optimistic locking conflict.
5. SDK `replace` with a stale CAS → `CasMismatchException`.
6. SQL++ with syntax error → Query Service error, not empty results.
7. Query on a collection lacking a suitable index → index/planner error matching production.
8. Spring Data entity mapping with wrong field/type → verify conversion and logging.
9. Test `Mono.empty()`, `Mono.error(...)`, and `switchIfEmpty` in reactive flows.
10. Test RBAC permissions using a **least-privilege** application user, not only an admin user.
11. Test timeouts using controlled network fault injection/latency labs and observe ambiguous/unambiguous classes; **never intentionally disrupt production**.
12. Test idempotency workflow: resend the same business request and verify two orders/reservations are not created.
13. Test a document with an expired TTL, then read it by ID and via `@Query`.
14. Test the HTTP error handler to confirm it returns only public messages without leaking endpoints, query strings, or stack traces.

**This is a practice plan, not tests executed while authoring this article.** Testing ambiguous timeouts in particular requires controlled network simulation; there is no way to force every fault injection run to deterministically produce one specific exception.

## 21. Hands-On Exercises and Answers

The exercises below use `Product`, `ProductRepository`, and the SDK paths described in this article. When running examples that write or delete data, use only an **isolated test bucket/collection**, never production data.

### Exercise 1 — Classify three `findById` outcomes

**Prompt:** A service calls `repository.findById(id)`. Outcomes may be a document, `Optional.empty()`, or an exception.

**Answer:**

| Outcome | Interpretation |
| --- | --- |
| `Optional.of(product)` | Successfully read an entity |
| `Optional.empty()` | ID not found per Repository contract, not a database exception |
| `DataAccessException`/other exception | Access/mapping error requiring classification; do not convert to empty |

The application should translate `Optional.empty()` into a domain not-found error when the endpoint requires the ID; infrastructure errors must be preserved for logging/investigation.

### Exercise 2 — What error does the equivalent SDK operation return?

**Prompt:** Use `collection.get("product::UNKNOWN")` instead of the Repository.

**Answer:** The SDK normally throws `DocumentNotFoundException` when the ID does not exist. An adapter can catch this specific exception and convert it to `ProductNotFoundException`. Do not catch all `CouchbaseException` instances and treat them as document not found.

### Exercise 3 — Difference between `DocumentExists` and `CasMismatch`

**Prompt:** Two concurrent requests create the same ID, and two other requests modify the same ID with CAS.

**Answer:**

- `DocumentExistsException`: an `insert` operation expected a non-existent key, but the key had already been created.
- `CasMismatchException`: a `replace/remove` operation supplied a stale CAS that no longer matches the current version.
- Both may map to HTTP `409`, yet **handling differs**: duplicate creation calls for idempotency/conflict handling; stale CAS calls for reloading/resolving concurrent changes.

### Exercise 4 — Handling `OptimisticLockingFailureException`

**Prompt:** Two threads read `Product` with CAS `C1`. A saves first, advancing CAS to `C2`. B calls `repository.save` with the stale object.

**Answer:** For an entity with `@Version` and properly configured optimistic locking, B may receive `OptimisticLockingFailureException`. Do not edit `version` directly to force a save. Either return a conflict or reload the document and retry the **entire** business calculation against the new version, up to a bounded attempt limit.

### Exercise 5 — Mutation state after an ambiguous timeout

**Prompt:** An order-creation request sends `insert`; the server may have written successfully, but the connection drops. The SDK throws `AmbiguousTimeoutException`.

**Answer:** You cannot claim "the Order was not created". You need a **stable idempotency key/document key**, a reconciliation lookup where appropriate, and must not create a new Order under a different ID for the same request. If the final outcome remains unknown, keep a pending/unknown status and inform the caller via an appropriate contract.

### Exercise 6 — Should every transient error be retried?

**Prompt:** The same `TemporaryFailureException` can occur on `GET` or on `UPDATE SET stock = stock - 1`.

**Answer:** For `GET`, bounded retries with backoff and deadlines may be appropriate. For stock deduction, **do not retry blindly** without knowing whether the prior mutation already applied. Evaluate idempotency, CAS/transactions, and error context. The SDK may already have performed partial retries before surfacing the exception.

### Exercise 7 — When a Query returns an empty list

**Prompt:** `@Query` `WHERE category = "printer"` returns `List.of()`. Another request runs a `@Query` with invalid syntax.

**Answer:** An empty list is a valid data result when no documents match. A syntactically invalid query is an execution error, which the SDK may surface as `ParsingFailureException` or Spring Data may translate via its own mechanism. Do not turn parse errors into empty lists.

### Exercise 8 — Workbench sees rows, Repository sees nothing

**Prompt:** Plain SQL++ sees document KB-101, but `ProductRepository` with `#{#n1ql.filter}` returns empty.

**Answer:** Check the **type discriminator** (`_class` or configured type key), legacy data inserted via the SDK, bucket/scope/collection, and scan consistency. This can be a mapping/query semantics issue with no exception thrown at all.

### Exercise 9 — Should Query timeouts be raised by default?

**Prompt:** After a deploy, p99 latency spikes and Query timeouts rise. A colleague proposes increasing the timeout from 2 seconds to 30 seconds for all queries.

**Answer:** First inspect indexes, `EXPLAIN`, query fingerprints, `LIMIT/OFFSET`, fetched document counts, Query Service load, connections, and HTTP deadlines. Raising timeouts globally can cause queues to grow larger. Adjust timeouts only after understanding the workload and ensuring an appropriate latency budget.

### Exercise 10 — Reactive empty vs. error

**Prompt:** A pipeline contains:

```java
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

**Answer:** This code **swallows all errors** (timeouts, mapping, auth) as "document missing". Preserve the error signal and convert only **empty** into domain not found:

```java
return reactiveProductRepository.findById(id)
    .switchIfEmpty(Mono.error(
        new ProductNotFoundException(id)
    ));
```

If recovery is desired for specific cases, use `onErrorResume` scoped to **identified error types** and ensure operational visibility is not lost.

### Exercise 11 — Choosing an HTTP status for backend errors

**Prompt:** SDK throws `AuthenticationFailureException` when the application connects with expired DB credentials.

**Answer:** This is a configuration/permission incident between the application and the DB; **it does not prove the HTTP caller is unauthenticated**. Do not mechanically return `401` to the client. Log internally, return a `5xx` service error per API policy, investigate credentials/RBAC, and never expose secrets.

### Exercise 12 — Diagnosing `RequestCanceledException`

**Prompt:** During a cluster rebalance, the SDK reports `RequestCanceledException` with multiple `retryReasons`.

**Answer:** Inspect the request lifecycle, ErrorContext, endpoints, retry strategy, deadlines, and whether the request may have produced side effects. Do not assume infinite retries. For idempotent reads, bounded retries may be considered; for mutations, assess side effects and idempotency first.

### Exercise 13 — Why isn't CAS a timestamp?

**Prompt:** A developer wants to use `product.version` from `@Version` as an "Nth edit counter" or compare larger/smaller CAS values to decide which record is newer.

**Answer:** CAS is an **opaque** value used for compare-and-swap change detection; it should not be interpreted as a timestamp or edit count. Use dedicated business fields such as `updatedAt`/revision with consistent update rules if you need edit history.

### Exercise 14 — Writing an error-handling contract for a write operation

**Requirement:** Design a service that creates a new product with a fixed document ID, handling duplicate creation, ambiguous timeouts, and other infrastructure errors.

**Reference answer:**

```java
public void createProduct(
        Collection products, String id, JsonObject body) {
    try {
        products.insert(id, body);
    } catch (DocumentExistsException ex) {
        // Conflict or verify whether an earlier request completed
        // via idempotency key; do not overwrite by default.
        throw new ProductVersionConflictException(id, ex);
    } catch (AmbiguousTimeoutException ex) {
        // Do not claim the write did not happen.
        throw new WriteOutcomeUnknownException(id, ex);
    } catch (CouchbaseException ex) {
        throw new ProductStorageException("Create failed", ex);
    }
}
```

This illustrative snippet requires the SDK imports shown in section 5 and can use a dedicated `ProductAlreadyExistsException` domain exception for semantic precision. When an ambiguous outcome occurs, a reconciliation/idempotency workflow is required; **do not merely throw an exception and forget the request**.

### Exercise 15 — Protecting logs and responses

**Prompt:** `@RestControllerAdvice` places the SDK's `ex.getMessage()` into `ProblemDetail.detail` and logs the full `ErrorContext` at INFO level.

**Answer:** SDK messages/contexts may expose infrastructure paths, document IDs, endpoints, or query details. Return a **fixed public message**, log error codes/trace IDs/categories, mask sensitive fields, and tune log levels and retention. Only authorized personnel should have access to detailed stacks/causes.

### Exercise 16 — Reading a TTL-expired document

**Prompt:** A session document was valid yesterday, but `findById` returns empty today.

**Answer:** Check TTL/expiration. This may be correct data behavior rather than a timeout. Do not automatically recreate an expired session simply because the SDK previously read it. If session auditing is needed, persist history by design.

## 22. Self-Check Questions

1. **Which library does `DataAccessException` belong to?** Spring, package `org.springframework.dao`.
2. **Which library does `CouchbaseException` belong to?** Couchbase Java SDK, package `com.couchbase.client.core.error`.
3. **What does `CouchbaseExceptionTranslator` return when no translation applies?** It may return `null`.
4. **Do both Repository and direct SDK always throw the exact same exception classes?** No; translation boundaries and API contracts differ.
5. **Is a missing `findById` result always an exception?** No; synchronous Repository uses `Optional.empty()`, and reactive uses an empty signal.
6. **What does `collection.get` for a missing key typically throw?** `DocumentNotFoundException`.
7. **What does a duplicate-key `insert` typically throw?** `DocumentExistsException`.
8. **Which Couchbase value does `@Version` use?** CAS for optimistic locking.
9. **How does `OptimisticLockingFailureException` differ from `CasMismatchException`?** Same conflict meaning, belonging to Spring and the SDK respectively.
10. **Does `AmbiguousTimeoutException` prove a mutation failed?** No.
11. **What is needed when a write hits an ambiguous timeout?** Reconciliation, stable keys/idempotency, and side-effect verification.
12. **Should a syntactically invalid query be retried?** No; fix the query.
13. **Does `ErrorContext` always exist with the same schema?** No; it can be null and its fields vary.
14. **Does a DB authentication failure mean the HTTP caller is unauthenticated?** No.
15. **Is `Mono.empty()` the same as `Mono.error()`?** No; one represents absence and the other is an error signal.
16. **Why avoid `onErrorResume(... -> Mono.empty())` for all errors?** Because it can disguise DB failures as missing data.
17. **Is retrying `UPDATE count = count + 1` guaranteed safe?** No; it risks double-incrementing.
18. **Does increasing timeouts fix a missing index?** No; analyze the query/index and bottleneck root cause.
19. **Is a converter error after SQL++ execution necessarily a Query Service error?** Not necessarily.
20. **Does `REQUEST_PLUS` replace CAS or transactions?** No.

## 23. Spring Data Couchbase Error-Handling Review Checklist

- [ ] Distinguish **Repository/Template** from **direct SDK**, and verify the exception types returned by each path.
- [ ] Keep **not found results** separate from infrastructure errors; do not convert timeouts into empty lists.
- [ ] Preserve `cause` when converting technical exceptions into domain exceptions.
- [ ] Ensure `@Version`/CAS is checked on all write paths requiring optimistic locking.
- [ ] Never blindly retry mutations on `AmbiguousTimeoutException` or `DurabilityAmbiguousException`.
- [ ] Provide idempotency keys and reconciliation workflows for order/payment/reservation creation.
- [ ] Protect bucket/scope/collection, type discriminators, tenants, and permissions across both KV and SQL++ paths.
- [ ] Do not swallow error signals in Reactive Repository/Template flows.
- [ ] Configure appropriate backoff, retry limits, timeouts, and overall deadlines.
- [ ] Ensure indexes exist on the right collections, and inspect `EXPLAIN` on query timeouts or missing indexes.
- [ ] Ensure logs/traces contain enough diagnostic data without leaking queries/raw documents/credentials in HTTP responses.
- [ ] Unit test domain mapping and integration test SDK/Spring translation on the actual target versions.

## 24. Comprehensive Case Study: "Order Creation Timed Out, Yet the Order Exists"

### Background

An Order-creation endpoint uses Couchbase KV `insert` with a new document ID generated from a random UUID **on every request**. During peak traffic, a request reaches the server and writes successfully, but the response is lost. The Java SDK reports `AmbiguousTimeoutException`.

Previously, the controller caught `RuntimeException` and returned `500` with the message "Order creation failed". The client automatically retried the HTTP request, the application generated **another UUID**, and inserted a second Order. Outcome: **two Orders for one checkout**.

### Root-cause analysis

| Flawed decision | Why it is dangerous |
| --- | --- |
| Treating timeout as "confirmed write failure" | Cannot determine write state after a lost response |
| Retrying a non-idempotent command | Can trigger side effects a second time |
| Generating a new ID on every HTTP retry | No stable key available for reconciliation |
| Logging too little context | Hard to confirm which requests are duplicates |
| Catching only `RuntimeException` | Loses distinction between ambiguous vs. syntax/config/duplicate errors |

### Improvement path

1. The client sends an **idempotency key** for order creation, or the server issues a durable request ID per API contract.
2. The Order document key is derived deterministically from the idempotency key, with user/context validation to prevent cross-user collisions.
3. When `insert` throws `DocumentExistsException`, the service does not blindly treat it as a new failure: it inspects the recorded request for the same idempotency key, payload hash, and domain state.
4. On `AmbiguousTimeoutException`, the service does not create another Order. It transitions to **reconciliation** by key/status record, with deadlines and observability.
5. The system records metrics for ambiguous mutation outcomes and reconciliation duration, alerting on backlogs.
6. If payments or external event publishing are involved, design an outbox/saga or equivalent idempotent mechanism; do not treat a single insert operation as the entire transaction.

**Lesson:** Most losses do not stem from "picking the wrong exception class", but from **equating an unknown state with failure** and applying retries without idempotency. The exception system only provides signals; business workflows must decide how to handle them safely.

## Official References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `PersistenceExceptionTranslator` mechanism and the `DataAccessException` family.
- [Spring Data Couchbase — CouchbaseExceptionTranslator API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseExceptionTranslator.html): `translateExceptionIfPossible` method and possible `null` return.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`, CAS, and `OptimisticLockingFailureException`.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Repositories, `@Query`, and mapping query results.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous/unambiguous timeouts, `RequestCanceledException`, retry strategy, and `ErrorContext`.
- [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): list of KV, Query, timeout, CAS, durability error groups and exceptions.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): `Cluster.query`, query parameters, and Query Service behavior.
- [Spring Framework — Consistent Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html): purpose of the `DataAccessException` hierarchy.
- [Project Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onErrorMap`, `onErrorResume`, `doOnError`, and error signals.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and REST error handling.

**Key takeaway:** With Spring Data Couchbase, **`DataAccessException` is the data access error abstraction layer**; the direct SDK provides **`CouchbaseException` and specific subclasses**. `CouchbaseExceptionTranslator` translates only when appropriate and does not guarantee a one-to-one mapping for every exception. `findById` returning empty differs from `collection.get` throwing `DocumentNotFoundException`; `@Version`/CAS conflicts differ from duplicate keys; Query Service errors differ from mapper errors. Above all, **`AmbiguousTimeoutException` does not prove a write failed**: reconciliation, idempotency, and bounded retries are essential. At the API boundary, return meaningful domain errors, retain the root cause for diagnostics, and never leak internal details to the client.
