# Document Not Found, Duplicate Keys, and Version Conflicts in Spring Data Couchbase

> **Goal:** Distinguish **document not found**, **document key already exists**, and **changed CAS/version**; understand how they are represented as empty results or exceptions in Spring Data Couchbase and the Couchbase Java SDK; design create–read–update–delete operations that avoid unintended overwrites; use `@Version`, CAS, bounded retries, and idempotency; and handle timeouts where write outcomes remain unknown.

In the **SPRING_DATA_COUCHBASE** module, the data access layer uses Java entity mapping, Repositories, `CouchbaseTemplate`, and **SQL++** (formerly N1QL) queries. Documents are stored in a **bucket/scope/collection** with **ID, CAS, and expiry/TTL** metadata. When the ID is known, Key/Value (KV) operations are typically appropriate; when filtering by JSON fields, the Query Service and secondary indexes are used. For multi-document workflows, applications must also consider transactions and reactive APIs.

The following three scenarios are easily conflated into a single "database conflict":

1. **Not found:** the caller requests to read/update/delete a document key, but that key does not exist in the target collection.
2. **Duplicate key:** the caller requests to **create** a document with a key, but a document with the same key already exists in that collection.
3. **Version conflict:** the caller read an older version, but another thread modified the document before the caller wrote with CAS.

They have **different behaviors and recovery paths**. For example, a missing document may return `Optional.empty()`; a duplicate key on `insert` is a creation-policy error; a CAS mismatch must be handled by **re-reading and recomputing business logic**, not by removing the CAS check.

## 1. Same Key, Three Different Meanings

Suppose the system has bucket `catalog`, scope `commerce`, and collection `products`. Document:

**ID (metadata):** `product::KB-101`

```json
{
  "_class": "catalog-product",
  "sku": "KB-101",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1450000,
  "stock": 12,
  "active": true,
  "tenantId": "shop-a"
}
```

A second document has ID `product::MS-202`, category `mouse`, stock `0`, and belongs to the same tenant. Meanwhile, `product::UNKNOWN` **does not exist** in this collection. The `_class` field above merely illustrates a type alias that Spring Data may persist; the actual type key depends on the converter.

### Entity definition

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@TypeAlias("catalog-product")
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
    private String tenantId;

    public Product() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public long getVersion() { return version; }
    public Long getPrice() { return price; }
    public void setPrice(Long price) { this.price = price; }
    public Integer getStock() { return stock; }
    public void setStock(Integer stock) { this.stock = stock; }
    public String getTenantId() { return tenantId; }

    // Add getters/setters as needed for the remaining fields.
}
```

Bucket `catalog` is selected in application configuration. `@Scope` and `@Collection` route to `commerce.products`. `@Id` is the Couchbase key, not necessarily an `id` field inside the JSON; `@Version` binds to **CAS** metadata, not a JSON version field that you increment manually.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}
```

### Outcomes of ID-based operations

| Operation | Document absent | Document present | Stale CAS |
| --- | --- | --- | --- |
| `repository.findById(id)` | `Optional.empty()` per Repository contract | Returns `Optional<Product>` | No write, so no CAS conflict |
| SDK `collection.get(id)` | `DocumentNotFoundException` | Returns `GetResult` with body and CAS | No write, so no CAS conflict |
| SDK `collection.insert(id, body)` | Normally creates new | `DocumentExistsException` | Insert does not use an expected CAS from an earlier read |
| SDK `collection.replace(id, body)` | `DocumentNotFoundException` | Replaces body if no CAS specified | `CasMismatchException` when passing a mismatched CAS |
| SDK `collection.remove(id)` | `DocumentNotFoundException` | Removes if no CAS specified | `CasMismatchException` when passing a mismatched CAS |
| `repository.save(entity)` with `@Version` | Depends on new/existing state and mapping | May create/save per Repository contract | `OptimisticLockingFailureException` when stale version is no longer valid |

**Note:** this table illustrates common KV SDK behavior and repository semantics; exceptions observed from Spring Data may have passed through **exception translation**. Do not assume every `DocumentNotFoundException` or `DocumentExistsException` always maps to a fixed Spring class across all versions.

## 2. Verify the Right Keyspace Before Concluding "Not Found"

Document keys are scoped to a **collection**. Two collections `catalog.commerce.products` and `catalog.archive.products` can both hold key `product::KB-101` as **two independent documents**.

```text
catalog
├── commerce
│   └── products
│       └── product::KB-101  (Active Product)
└── archive
    └── products
        └── product::KB-101  (Historical Product)
```

If a Repository binds `@Scope("commerce")` while a piece of SDK code opens `scope("archive")`, they can return different results even with the same ID.

Opening the right collection with the SDK:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

Collection products = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products");
```

Before chasing timeouts, retries, or mapping bugs, verify the **bucket/scope/collection, document key, permissions, and TTL**.

### Documents can "disappear" due to TTL

Documents with expiry/TTL can expire. After expiration, subsequent reads treat them as non-existent. This is **data lifecycle** behavior, not necessarily a network error. Ephemeral jobs, sessions, or expiring carts are often designed this way.

Do not automatically recreate a document from stale data just because it was readable earlier. If history must be retained, design dedicated audit/archival storage.

### What about querying via SQL++?

```sql
SELECT META(p).id AS documentId, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-101";
```

The query returns **0 rows** when no document matches. However, an empty result does not always prove the document key does not exist:

- SQL++ is filtering by `sku`, not performing a key lookup;
- you may be querying the wrong collection or missing query context;
- Spring Data's `@Query` includes `#{#n1ql.filter}` to filter by discriminator;
- secondary indexes may not yet reflect recent writes, depending on scan consistency.

If you already know the exact ID and only need to read one document, KV `findById` or SDK `get` is usually more direct than inferring existence from an attribute query.

## 3. Native SDK Exceptions and Spring Data Exceptions

The Spring Data/Couchbase exception system has two layers:

| Type | Java package | Where it commonly appears |
| --- | --- | --- |
| `DocumentNotFoundException` | `com.couchbase.client.core.error` | SDK `get`, `replace`, `remove` with a non-existent key |
| `DocumentExistsException` | `com.couchbase.client.core.error` | SDK `insert` with an existing key |
| `CasMismatchException` | `com.couchbase.client.core.error` | SDK replace/remove with a stale CAS |
| `CouchbaseException` | `com.couchbase.client.core.error` | Base class for many SDK errors; may contain `ErrorContext` |
| `DataAccessException` | `org.springframework.dao` | Spring's unified data access exception family |
| `OptimisticLockingFailureException` | `org.springframework.dao` | Spring Data detects a version conflict when saving an entity |

Spring Data provides `CouchbaseExceptionTranslator` to translate eligible exceptions into the `DataAccessException` family. **There is no one-to-one guarantee** that SDK `DocumentExistsException` always becomes `DuplicateKeyException` or SDK `DocumentNotFoundException` always becomes the same Spring subclass. When building handling logic, verify the **API path and dependency version**.

Domain exceptions like `ProductNotFoundException` or `ProductAlreadyExistsException` are **application-defined**, not mandatory names from the SDK.

### Decision diagram

```mermaid
flowchart TD
    A["Operation on Product"] --> B{"Intent?"}
    B -->|Read| C["findById / get"]
    B -->|Create new| D["insert or designated create path"]
    B -->|Update existing| E["load → modify → save/replace CAS"]
    C --> F{"Document present?"}
    F -->|No| G["Domain Not Found"]
    F -->|Yes| H["Return Product"]
    D --> I{"Key already exists?"}
    I -->|Yes| J["Duplicate / check idempotency"]
    I -->|No| K["Create succeeded"]
    E --> L{"CAS still matches?"}
    L -->|No| M["Version Conflict / reconcile"]
    L -->|Yes| N["Write succeeded"]
```

This diagram assumes clear requests and responses. When an **ambiguous timeout** occurs, do not jump straight to the success or failure branch; reconcile the write state before deciding.

## 4. Case 1 — Document Does Not Exist

### Spring Data Repository: `Optional.empty()` is not an exception

```java
import java.util.Optional;

Optional<Product> product =
    productRepository.findById("product::UNKNOWN");

if (product.isEmpty()) {
    // No document found according to Repository read result.
}
```

`CrudRepository.findById` returns `Optional<T>`. This contract represents a **normal absent result**; it does not mean Spring Data threw `DocumentNotFoundException` and expects the caller to catch it.

If the use case *requires* the document to exist, the service can turn `Optional.empty()` into a domain error:

```java
public Product requireProduct(String id) {
    return productRepository.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
```

`ProductNotFoundException` is an application-defined class. Absence by itself is not a system failure; it may be `404` on a single-resource endpoint, while list/search APIs typically return `[]`.

### Direct SDK: `DocumentNotFoundException`

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.core.error.DocumentNotFoundException;

public ProductSummary requireFromKv(Collection products, String id) {
    try {
        GetResult result = products.get(id);
        var body = result.contentAsObject();
        return new ProductSummary(
            body.getString("sku"),
            body.getString("name")
        );
    } catch (DocumentNotFoundException ex) {
        throw new ProductNotFoundException(id);
    }
}
```

Assuming the DTO is declared as:

```java
public record ProductSummary(String sku, String name) {}
```

With `collection.get`, the SDK throws `DocumentNotFoundException` if the key does not exist. The SDK snippet above **does not** use the Spring Data converter; the body is read as a `JsonObject` and mapped into a DTO. It also does not automatically enforce tenant authorization when a caller supplies an arbitrary document ID.

### Does calling `exists` before `get` eliminate the error?

No. For example:

```java
boolean exists = products.exists(id).exists();
if (exists) {
    return products.get(id).contentAsObject();
}
```

Between `exists` and `get`, another request can delete the document or change its expiry. Thus, `get` **can still report not found**; this is a *time-of-check to time-of-use (TOCTOU)* race condition. If you just need to fetch the document, **performing a single `get` and handling the outcome** is generally cleaner.

`exists` is useful when you genuinely only need an existence boolean, not as a lock or guarantee about future state.

### `replace` and `remove` on a missing document

```java
products.replace("product::UNKNOWN", newBody);
products.remove("product::UNKNOWN");
```

If the key does not exist, the KV SDK typically throws `DocumentNotFoundException`. This differs from `upsert`, which can create a new document. Therefore, **do not switch `replace` to `upsert` just to avoid not found** when business rules require *updating only an existing document*.

For REST `DELETE /products/{id}`, a system can choose either of two valid contracts:

- **Strict:** document does not exist → return `404` so the caller knows the ID was absent.
- **Idempotent absence:** after verifying permissions and scope, the post-condition "document no longer exists" is considered satisfied, returning `204` even on repeated calls.

Pick a clear contract and apply it consistently. Do not catch all errors and pretend deletion succeeded: `DocumentNotFoundException` is not the same as a timeout or missing permission.

### When an empty `findById` is unexpected

Checklist:

1. Does the ID have the exact prefix/case/encoding? `product::KB-101` differs from `product::kb-101`.
2. Are the bucket/scope/collection correct?
3. Did the document expire via TTL or get deleted by a job?
4. Does the caller have permission to read the keyspace? Permission denials must error, not masquerade as empty.
5. Was the document just created with an `AmbiguousTimeoutException`? If so, reconcile first.
6. Are you confusing KV `findById` with a SQL++ `@Query` using type filters/indexes?

## 5. Case 2 — Duplicate Keys During Creation

In Couchbase KV, `insert(id, body)` means **create only when the key does not exist**:

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.core.error.DocumentExistsException;

JsonObject body = JsonObject.create()
    .put("sku", "KB-101")
    .put("name", "TKL Mechanical Keyboard")
    .put("price", 1450000);

try {
    products.insert("product::KB-101", body);
} catch (DocumentExistsException ex) {
    // Specific to duplicate-key errors on create.
    throw new ProductAlreadyExistsException("product::KB-101", ex);
}
```

Because `product::KB-101` already exists in the sample dataset, the SDK throws `DocumentExistsException`. The SDK does not inspect `sku`, `name`, or other body fields: the **document key within the collection** alone governs uniqueness for `insert`.

### Document keys are unique, but what about the `sku` field?

Document ID `product::KB-101` differs from ID `product::another-key`, even if both bodies contain `"sku": "KB-101"`. Couchbase does not automatically enforce that **every `sku` JSON field value is unique** just because the field shares a name.

If SKUs must be unique, you can:

- Choose a deterministic document key convention derived from the SKU, such as `product::<SKU>`, and rely on `insert` to deduplicate in the **exact keyspace**.
- Use a dedicated lock/lookup document and transactions when uniqueness spans multiple documents.
- Design uniqueness enforcement around Couchbase's capabilities and your workflow, rather than running `SELECT` first and trusting its result.

**Do not use `SELECT ... WHERE sku = ...` followed by `INSERT` as a uniqueness mechanism.** Two requests can both observe no SKU during the read step and then both insert two different keys.

### Why can `exists` followed by `insert` still collide?

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant CB as Couchbase
    A->>CB: exists("product::KB-999")
    CB-->>A: false
    B->>CB: exists("product::KB-999")
    CB-->>B: false
    A->>CB: insert("product::KB-999")
    CB-->>A: Success
    B->>CB: insert("product::KB-999")
    CB-->>B: DocumentExistsException
```

This is the **desired** outcome: `insert` itself is atomic by key, ensuring one request wins and the other receives a conflict. You can use `exists` for UX hints, but you **must still handle the exception on `insert`**.

### `upsert` does not replace a "create only" contract

```java
products.upsert("product::KB-101", body);
```

`upsert` creates a document if absent, or **replaces the body** if the key already exists. It no longer enforces the "do not overwrite existing products" policy.

Comparison:

| Requirement | Appropriate KV SDK op | Behavior when key exists |
| --- | --- | --- |
| Create new without touching existing data | `insert` | `DocumentExistsException` |
| Sync full snapshot by ID | `upsert`, if business rules allow | Replaces body |
| Modify existing document only | `replace`, consider CAS | Writes to existing document |
| Modify a single path in the body | `mutateIn`/sub-document API if appropriate | Does not replace the entire body |
| Read current state by ID | `get` | Returns body/CAS |

If you only want to update the price, replacing the whole document via `upsert` with `{"price": 1500000}` can wipe out `tenantId`, `category`, and the discriminator. That is **data loss from choosing the wrong operation**, not an exception-handling bug.

### Is `repository.save` equivalent to `insert`?

They should not be treated as equivalent. Repository `save` uses entity state/mapping to decide the write path and may involve `@Version`. This API is meant for **persisting entities**, and does not convey create-only semantics as explicitly as KV `insert`.

If business rules mandate "create only if the key does not exist", use a create/insert API with an explicit contract in your Spring Data/`CouchbaseTemplate` version or a mapped KV `insert` adapter, rather than relying on assumptions about `save`.

### A conflict is not necessarily an isolated failure

For resource creation requests carrying an **idempotency key**, the first call may have succeeded while the client lost the response. A retry with the **same key** hits `DocumentExistsException`. You must verify whether the second request shares the **same payload/owner/operation ID** as the first:

- If it is genuinely a replay of an already-processed request → return the recorded result per contract.
- If a different user or different payload reused the key → return conflict.
- If insufficient information exists to verify → do not blindly treat it as success.

Do not let a caller probe the existence of another tenant's keys via detailed conflict messages.

## 6. Case 3 — CAS and Version Conflicts

**CAS (Compare And Swap)** is metadata on a Couchbase document. Every mutation changes the CAS; this value acts as an **opaque version token** to check whether another thread modified the data since the last read.

Do not think of CAS as:

- a business timestamp;
- an edit counter for the document;
- a `Long` you can `++` to predict the next version;
- an authorization key or cryptographic signature.

CAS is a token for **equality checks**, managed by Couchbase Server.

### Example of a two-request conflict

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Couchbase
    A->>C: GET product::KB-101
    C-->>A: price=1450000, CAS=C1
    B->>C: GET product::KB-101
    C-->>B: price=1450000, CAS=C1
    A->>C: REPLACE price=1500000, expected CAS=C1
    C-->>A: Success, CAS=C2
    B->>C: REPLACE price=1300000, expected CAS=C1
    C-->>B: CasMismatchException
```

Without CAS, request B could overwrite A's update with stale document state, causing a **lost update**. With proper CAS, B receives a conflict and must decide: reload, recompute, or return an error for the user to resolve.

### CAS in the Couchbase Java SDK

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.kv.ReplaceOptions;
import com.couchbase.client.core.error.CasMismatchException;

public void changePriceWithCas(
        Collection products, String id, long newPrice) {

    if (newPrice < 0) {
        throw new IllegalArgumentException("Negative price");
    }

    GetResult read = products.get(id);
    long expectedCas = read.cas();
    JsonObject body = read.contentAsObject();
    body.put("price", newPrice);

    try {
        MutationResult saved = products.replace(
            id,
            body,
            ReplaceOptions.replaceOptions().cas(expectedCas)
        );
        // saved.cas() is the new CAS; do not increment expectedCas manually.
    } catch (CasMismatchException ex) {
        throw new ProductVersionConflictException(id, ex);
    }
}
```

This code assumes the service already verified **write permissions** and that the body has the expected schema. If `get` finds no document, the SDK throws `DocumentNotFoundException` **before entering the CAS try/catch block**. If the document is deleted after `get` but before `replace`, the final call may return not found instead of CAS mismatch.

### CAS on removal

`remove` can also carry an expected CAS:

```java
import com.couchbase.client.java.kv.RemoveOptions;

GetResult current = products.get(id);
products.remove(
    id,
    RemoveOptions.removeOptions().cas(current.cas())
);
```

If the document was modified after `get`, removing with the stale CAS throws `CasMismatchException`. If the document was already deleted, you may receive `DocumentNotFoundException`. These two outcomes carry **distinct meanings**:

| Outcome | Interpretation |
| --- | --- |
| Remove succeeded | Deleted the exact version that was read |
| `CasMismatchException` | Document still exists with a newer version; do not delete "at all costs" |
| `DocumentNotFoundException` | By the time remove ran, the key no longer existed |
| `AmbiguousTimeoutException` | Cannot conclude whether the request performed the delete |

### Spring Data `@Version` and optimistic locking

`@Version` on the `Product` entity from section 1 enables **optimistic locking** via CAS. When a Spring Data Repository/Template reads an entity, the `version` field is populated from the document's CAS; on `save`, Spring Data enforces that version.

```java
import org.springframework.dao.OptimisticLockingFailureException;

public Product updatePriceThroughRepository(
        String id, long newPrice) {
    if (newPrice < 0) {
        throw new IllegalArgumentException("Negative price");
    }

    Product product = productRepository.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));

    product.setPrice(newPrice);
    try {
        return productRepository.save(product);
    } catch (OptimisticLockingFailureException ex) {
        throw new ProductVersionConflictException(id, ex);
    }
}
```

This is a Spring Data-managed **read → modify → save** flow. Spring's `OptimisticLockingFailureException` carries similar domain meaning to SDK `CasMismatchException`, though they are **not the same Java class** and depend on proper mapping/optimistic locking configuration.

Never call `product.setVersion(product.getVersion() + 1)`. CAS is an opaque token, **not a counter**. If you need to display sequential version numbers or timestamps, maintain a separate business field with explicit update rules.

### Operations without CAS

SDK `replace(id, body)` without `ReplaceOptions.cas(...)` can overwrite a newer version saved by another thread. That may be acceptable in certain administrative tasks, but **must never be used as an automatic "conflict resolution" shortcut** in normal business operations.

Similarly, `upsert` is a key-based body replacement, not an optimistic-locking read-modify-write.

## 7. What Must a Proper CAS Retry Do?

Merely calling `save` or `replace` again with **the same body and stale expected CAS** does not resolve a conflict. For many use cases, you must **re-read the latest state and re-apply the business intent**.

For example, an *absolute price-setting* operation may safely reload and re-apply the requested price:

```java
import java.time.Duration;
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

public void replacePriceWithBoundedRetry(
        Collection products, String id, long requestedPrice) {

    if (requestedPrice < 0) {
        throw new IllegalArgumentException("Negative price");
    }

    int maxAttempts = 3;
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        GetResult current = products.get(id);  // Read FRESH every attempt.
        JsonObject body = current.contentAsObject();

        // Re-check permissions/business state before writing.
        validateCanChangePrice(body);
        body.put("price", requestedPrice);

        try {
            products.replace(
                id,
                body,
                ReplaceOptions.replaceOptions().cas(current.cas())
            );
            return;
        } catch (CasMismatchException ex) {
            if (attempt == maxAttempts) {
                throw new ProductVersionConflictException(id, ex);
            }
            // Retry with a fresh GET, never reusing the stale CAS.
        }
    }
}
```

`validateCanChangePrice(body)` is an **application-implemented** function that verifies status, tenant, permissions, and invariants before writing; the code illustrates a bounded retry loop. In high-contention environments, consider policy-appropriate **backoff/jitter**, overall deadlines, and conflict metrics. If business rules forbid automatic retries, return `409` immediately on a CAS conflict.

### "Set price" vs. "deduct stock"

For a target price of `1500000`, retrying after reload may make sense if permissions and status still allow it. For inventory:

```text
new stock = current stock - ordered quantity
```

you must re-read the current `stock` and re-check `stock >= quantity` on **every** attempt. Furthermore, if a request may have succeeded while the client missed the response, repeating the deduction risks **double deduction**. Therefore:

- A confirmed CAS conflict can retry the full cycle when business logic allows.
- **An ambiguous timeout is not a CAS conflict**; it requires idempotency reconciliation before retrying.
- When ordering spans multiple documents, evaluate **transactions**, outbox/idempotency, and SDK transaction retry rules.

### Invariants of a CAS retry loop

1. Every attempt reads a **fresh** document and CAS.
2. Every attempt re-validates permissions/tenant and business preconditions.
3. Only retry confirmed **CAS conflict** errors; do not lump every `CouchbaseException` into the loop.
4. Enforce a **maximum attempt count** and **overall deadline**.
5. Do not send emails, charge payments, or publish non-idempotent events inside code that can re-execute.
6. Upon exhaustion, return conflict or an appropriate reconciliation status—**never strip CAS** to force a write through.

## 8. Not Found, Duplicate, and Version Conflicts in REST APIs

A REST API should expose **business** errors, not SDK subclass names:

| Illustrative endpoint | Scenario | Suggested HTTP status | Retry same request as-is? |
| --- | --- | --- | --- |
| `GET /products/{id}` | Document does not exist | `404 Not Found` | No, unless expected to appear later |
| `POST /products` | Document key exists and request differs | `409 Conflict` | No; fix input/ID or resolve duplicate |
| `PUT /products/{id}` | Stale version/CAS | `409 Conflict` or `412 Precondition Failed` with HTTP preconditions | Reload and resolve conflict |
| `PUT /products/{id}` | ID absent under "update-only" contract | `404 Not Found` | Do not silently upsert |
| `DELETE /products/{id}` | Key already deleted | `404` or `204` depending on idempotency contract | Define contract explicitly |
| Any mutation | Ambiguous timeout | Unknown state; API may return `202` with reconciliation ID | **Do not retry blindly** |

`412 Precondition Failed` fits APIs that support `If-Match`/ETag contracts and find that the HTTP precondition no longer matches. **Do not expose raw numeric Couchbase CAS as a guessable timestamp or public ETag**; if using ETags, design an opaque encoding with access control.

When a user is not authorized to know whether a resource exists, an application may return `404` instead of leaking existence via `403`/`409`, depending on authorization policy. Error wrapping never replaces per-document authorization checks.

## 9. Domain Layer: Keep SDK Exceptions Out of Controllers

To keep an API stable even when switching adapters between Repository and SDK, services can use dedicated domain error types:

```java
// Each public class belongs in its own Java file in a real project.
public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException(String id) {
        super("Product not found");
    }
}

public class ProductAlreadyExistsException extends RuntimeException {
    public ProductAlreadyExistsException(
            String id, Throwable cause) {
        super("Product already exists", cause);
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
        super("Write outcome is not confirmed", cause);
    }
}
```

These classes are **not built-in Spring Data classes**. They are grouped here for comparison, **not as a single Java file meant to compile verbatim**. In production systems, add stable error codes and preserve `cause`, while keeping raw document IDs and stack traces out of public HTTP messages.

### SDK adapter classifying each branch explicitly

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.CouchbaseException;

public class ProductKvGateway {
    private final Collection products;

    public ProductKvGateway(Collection products) {
        this.products = products;
    }

    public void create(String id, JsonObject body) {
        try {
            products.insert(id, body);
        } catch (DocumentExistsException ex) {
            throw new ProductAlreadyExistsException(id, ex);
        } catch (AmbiguousTimeoutException ex) {
            throw new WriteOutcomeUnknownException(id, ex);
        } catch (CouchbaseException ex) {
            throw new ProductStorageException("Insert failed", ex);
        }
    }
}
```

**Catch order matters**: catch specific subclasses before `CouchbaseException`. This example does not replace a reconciliation workflow: when throwing `WriteOutcomeUnknownException`, the system must attach a command ID/idempotency key and track the outcome until confirmed.

### Independently testable Spring Data service

```java
import org.springframework.dao.OptimisticLockingFailureException;

public class ProductWriteService {
    private final ProductRepository repository;

    public ProductWriteService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product changePrice(String id, long requestedPrice) {
        if (requestedPrice < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        Product product = repository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
        product.setPrice(requestedPrice);

        try {
            return repository.save(product);
        } catch (OptimisticLockingFailureException ex) {
            throw new ProductVersionConflictException(id, ex);
        }
    }
}
```

This service forms the basis for the unit tests later in this article. It intentionally **does not auto-retry** CAS conflicts. When real requirements demand tenant, catalog-status, or authorization checks, place and re-evaluate those checks inside the service/gateway rather than trusting caller-supplied IDs.

### Do not turn every `RuntimeException` into "not found"

```java
// Incorrect: network, permission, and converter errors all become 404.
try {
    return productRepository.findById(id).orElse(null);
} catch (RuntimeException ex) {
    return null;
}
```

This anti-pattern hinders diagnostics and misleads callers into believing a product does not exist during a cluster outage. Let `DataAccessException`/SDK failures be classified properly or translated into infrastructure domain errors preserving `cause`; **report "not found" only when the operation confirms absence**.

### `@RestControllerAdvice` using `ProblemDetail`

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ProblemDetail missing(ProductNotFoundException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        pd.setTitle("Product not found");
        pd.setDetail("The requested product is unavailable.");
        return pd;
    }

    @ExceptionHandler(ProductAlreadyExistsException.class)
    public ProblemDetail duplicate(ProductAlreadyExistsException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        pd.setTitle("Product already exists");
        pd.setDetail("A product with the requested identifier exists.");
        return pd;
    }

    @ExceptionHandler(ProductVersionConflictException.class)
    public ProblemDetail stale(ProductVersionConflictException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        pd.setTitle("Product version conflict");
        pd.setDetail("Refresh the product before saving changes.");
        return pd;
    }

    @ExceptionHandler(ProductStorageException.class)
    public ProblemDetail storage(ProductStorageException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        pd.setTitle("Storage temporarily unavailable");
        pd.setDetail("Please try again later.");
        return pd;
    }
}
```

This is a minimal handler for well-defined errors, not an absolute rule that **every** `ProductStorageException` is a 503: schema/configuration errors may require 500 and operator intervention. `WriteOutcomeUnknownException` needs its own handler/contract—for example returning an **operation ID** for reconciliation instead of claiming definite failure.

### Why never return `ex.getMessage()`?

SDK messages/`ErrorContext` may contain bucket, scope, collection, document IDs, endpoints, or query text. Such details are for internal diagnosis and must not be sent to HTTP callers. Return **application-controlled error codes and public messages**, keeping a trace ID for operators to locate detailed logs.

## 10. Version Conflicts and `If-Match` in HTTP

Many UIs edit Products using this flow:

1. Client loads the Product along with a version token (ETag/opaque revision).
2. Client edits the price or name.
3. Client sends `PUT/PATCH` with `If-Match` for the observed version.
4. Server checks the precondition and writes only if the version still matches.

If the version no longer matches, the server can return `412 Precondition Failed` (per HTTP conditional request semantics) rather than silently overwriting. If the system uses domain rules instead of `If-Match`, `409 Conflict` is commonly chosen for optimistic locking conflicts.

**Never expose CAS as a "timestamp/number" for clients to increment.** If wrapping CAS as an ETag, represent it as an **opaque token** with clear encoding/decoding, permission checks, resource binding, and lifecycle rules.

### Avoid confusing PUT with an "always create" upsert

HTTP `PUT` can carry create-or-replace semantics depending on API design, but this application may enforce **update existing Product only**. In that case, KV `replace` with CAS or `save` on a loaded entity matches the contract far better than an unconditional `upsert`.

Clients need to distinguish:

- `404`: resource does not exist within permitted scope;
- `409`/`412`: resource may have changed since the client last read it;
- `503`/operation pending: system cannot confirm outcome or is temporarily unavailable.

Do not collapse all three into "Save failed, please try again immediately."

## 11. Ambiguous Timeouts: A Fourth Error Easily Confused with Conflict

Suppose `products.insert("product::KB-900", body)` is sent to the server; the server may have created the document, yet the response is lost. The SDK may throw:

```java
com.couchbase.client.core.error.AmbiguousTimeoutException
```

With durable writes, a similar situation may surface as `DurabilityAmbiguousException`. This is **not** `DocumentExistsException`, **not** `CasMismatchException`, and **does not prove the document was not created**.

```mermaid
sequenceDiagram
    participant Client
    participant App
    participant CB as Couchbase
    Client->>App: POST /products (idempotencyKey=K1)
    App->>CB: INSERT with stable key for K1
    CB->>CB: May have written successfully
    CB--xApp: Lost response
    App-->>Client: Outcome unknown, operation=K1
    Client->>App: Poll status for K1
    App->>CB: GET by key/mutation record
    CB-->>App: Current state
    App-->>Client: Confirm/reconcile per contract
```

### Why do blind retries cause duplicates?

If after a timeout, the client retries creating the Product with **another random ID**, two documents can be created for the same SKU. If the client reuses the same ID, the second call may hit `DocumentExistsException`—requiring reconciliation to tell whether it is the **result of the first attempt** or a key owned by a different request.

A complete idempotency mechanism requires:

- a stable key per **logical action**, not per TCP/HTTP attempt;
- verification of owner/tenant/operation type;
- payload or request fingerprint validation if keys are reused;
- durable state records when multiple steps/side effects exist;
- retention window for idempotency records covering the retry horizon;
- reconciliation workflow when outcomes remain ambiguous.

Calling `exists(id)` and seeing a document is **not enough** to conclude this request created it if IDs could collide or payloads differ. Bind request ID/owner/hash explicitly in your design.

### Ambiguous vs. unambiguous timeouts

| SDK exception | What can be concluded | What must NOT be inferred |
| --- | --- | --- |
| `AmbiguousTimeoutException` | SDK cannot tell whether the mutation caused side effects | "Definitely not written" |
| `UnambiguousTimeoutException` | SDK believes the operation did not complete successfully | "Retrying is always business-safe" |
| `DocumentExistsException` | Insert saw an existing key | "Another request definitely created it" |
| `CasMismatchException` | Supplied CAS no longer matches | "Drop CAS and overwrite without losing data" |

The SDK has an internal retry strategy. Any additional service-layer retries must enforce **overall deadlines, max attempts, backoff/jitter**, and idempotency checks; never run `while(true)` over a mutation with an unknown outcome.

## 12. Reactive Repositories and SDK: Empty Differs from Error

In reactive Spring Data Couchbase, errors are not necessarily thrown synchronously when constructing a publisher; they are emitted as **error signals** upon subscription. This changes where errors are caught/handled, **not the meaning** of not found, duplicates, or CAS conflicts.

### Reactive Repository: `Mono.empty()` for not found

```java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {
}
```

```java
public Mono<Product> requireProductReactive(String id) {
    return reactiveProductRepository.findById(id)
        .switchIfEmpty(
            Mono.error(new ProductNotFoundException(id))
        );
}
```

Here `Mono.empty()` is the valid result when a document is absent; `switchIfEmpty` applies the domain not-found branch only in that case.

**Anti-pattern:**

```java
// Incorrect: connectivity, permission, and converter errors also become not found.
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

`onErrorResume` handles **error signals**, while `switchIfEmpty` handles **publishers that emit no items**. Do not use one in place of the other.

### Reactive Repository: conflicts on save

```java
import reactor.core.publisher.Mono;
import org.springframework.dao.OptimisticLockingFailureException;

public Mono<Product> changePriceReactive(String id, long price) {
    if (price < 0) {
        return Mono.error(
            new IllegalArgumentException("Price must be non-negative")
        );
    }

    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ))
        .flatMap(product -> {
            product.setPrice(price);
            return reactiveProductRepository.save(product);
        })
        .onErrorMap(
            OptimisticLockingFailureException.class,
            ex -> new ProductVersionConflictException(id, ex)
        );
}
```

This code does not automatically retry CAS conflicts. If the version is stale, the error signal is mapped to a domain conflict. Retrying **outside** the full read–modify–save pipeline should only be considered when business rules allow and with bounded attempts.

### Reactive SDK: a different exception source

The SDK provides `ReactiveCollection`:

```java
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.core.error.DocumentNotFoundException;
import reactor.core.publisher.Mono;

public Mono<ProductSummary> readSdkReactive(
        ReactiveCollection products, String id) {

    return products.get(id)
        .map(result -> {
            var json = result.contentAsObject();
            return new ProductSummary(
                json.getString("sku"),
                json.getString("name")
            );
        })
        .onErrorMap(
            DocumentNotFoundException.class,
            ex -> new ProductNotFoundException(id)
        );
}
```

In the reactive SDK, a missing document typically emits **`DocumentNotFoundException`** via the error signal, rather than `Mono.empty()` as in `ReactiveCrudRepository.findById`. If an adapter performs its own exception translation, inspect the final emitted type instead of catching the wrong layer.

### Never use unbounded `retry()` on mutations

```java
// Dangerous if a mutation may already have been applied.
return products.insert(id, body).retry();
```

When a write succeeded with side effects before an ambiguous timeout, retrying can trigger `DocumentExistsException` or duplicate workflow side effects. Rely on SDK retry strategies, idempotency/reconciliation, and retry budgets; never slap `retry()` onto every publisher for "stability".

## 13. SQL++ and `@Query`: Empty Results Do Not Prove a Missing Key

Spring Data Repository `findById` normally uses the KV path; a `@Query` filtering by category or SKU runs through the **Query/Index Service**.

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

// Declared inside ProductRepository.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND sku = $sku")
List<Product> findBySku(@Param("sku") String sku);
```

For a document saved via SDK/Workbench without the type discriminator required by `#{#n1ql.filter}`, this method may return an **empty list**, even when `findById(id)` finds the document. Other causes include wrong keyspace, newly written data not yet visible in the index depending on scan consistency, or a non-matching `sku`.

### Comparing the two access paths

| Question | KV `get/findById` | SQL++ `@Query` |
| --- | --- | --- |
| Document ID known | Direct key lookup | Possible, but usually unnecessary |
| Filter by JSON fields | Not its primary job | Core strength of the Query Service |
| Document not seen | Missing key/TTL/wrong collection/permissions | Could be filters, discriminator, index freshness |
| CAS metadata | `GetResult.cas()` or `@Version` via mapper | Requires compatible projection when returning full entities |
| Index requirement | KV by key needs no secondary index | Attribute queries usually need indexes |
| Consistency | KV read by document key | Depends on Query Service scan consistency |

**Do not "fix" an empty Query by catching not-found exceptions**: a query matching zero rows is a normal result, whereas missing SDK KV `get` throws an exception. Analyze query predicates and index freshness instead.

### `REQUEST_PLUS` does not solve CAS conflicts

A Query Service query running with `NOT_BOUNDED` may not yet see a recently written document. `REQUEST_PLUS` instructs the index to catch up to mutations before the query begins, at the cost of higher latency.

However, two requests reading the same Product and saving with a stale `@Version` can still conflict; **scan consistency does not turn multiple operations into a transaction** and does not replace CAS.

### SQL++ DML does not automatically enforce `@Version`

For example:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.price = 1550000
WHERE p.tenantId = "shop-a"
RETURNING META(p).id AS documentId,
          p.price AS newPrice;
```

This is a conditional SQL++ field update; it **does not automatically use a CAS loaded into a Java entity** or trigger Repository callbacks. If business logic requires optimistic locking against an earlier read, design appropriate versioning/transactions—typically favoring KV `replace` with CAS or `repository.save` on an entity with `@Version`.

Do not use SQL++ `UPDATE` to "bypass" conflicts and accidentally overwrite another writer. If last-write-wins is genuinely intended, document the business policy and its consequences explicitly.

### SQL++ DML without `RETURNING`

An `UPDATE/DELETE` without `RETURNING` may return zero result rows even when mutations occurred. Therefore, **never conclude 0 documents were affected solely from an empty row list**. Inspect query metadata/metrics or design explicit `RETURNING` projections while restricting type/tenant scope upfront.

## 14. Transactions, Multiple Documents, and CAS Limits

CAS protects **a single document** against lost updates when operations supply an expected CAS. Yet a business action may need to atomically:

- deduct Product stock;
- create an Order;
- create a Reservation/Payment intent;
- write an audit record or emit an event.

If one step succeeds and another fails, CAS on Product alone **does not** make the overall workflow atomic. Evaluate **Couchbase transactions**, business state machines, and idempotency mechanisms.

### An ordering scenario

Two requests both want to order 8 units when stock = 12:

```text
Initial: stock = 12
Request A: order 8
Request B: order 8

If both read stock 12 and write stock 4 without CAS,
both may think the order succeeded even though only 4 remain in the document.
```

With CAS, only one write against the old CAS succeeds; the other must re-read stock 4 and conclude **insufficient stock for 8 units**. However, if an Order was already created in another document before the CAS check failed, the workflow still requires rollback/compensation/transactions.

### When transactions retry logic

Transaction APIs may **retry attempts** according to their own rules. Do not place non-idempotent external side effects (sending emails, charging cards, publishing events) inside code that can re-execute without outbox/idempotency protection. Likewise, do not treat a transaction timeout as absolute proof that every operation rolled back.

### TTL/expiry in multi-step workflows

If a Product or Reservation has a TTL, a document can expire mid-workflow. `DocumentNotFoundException` may reflect expiration rather than a wrong ID. When using `replace`/`upsert` or SQL++ DML, check the **preserve-expiry policy** of your API/version so you do not inadvertently reset lifetimes.

**CAS does not protect documents from TTL**, and TTL does not replace version conflict checks.

## 15. Production Error Diagnostic Table

| Symptom | Possibilities to check | Check before fixing |
| --- | --- | --- |
| `findById` returns empty | Key genuinely absent, TTL expired, wrong collection | ID, bucket/scope/collection, expiry |
| SDK `get` throws `DocumentNotFoundException` | Key did not exist at read time | Distinguish missing from auth/timeout errors |
| `replace` reports not found | Document deleted after read or wrong key | Keyspace, race with delete, TTL |
| Second `remove` reports not found | Document already deleted by prior request | Check idempotent DELETE contract |
| `insert` throws `DocumentExistsException` | Key already exists | True duplicate vs. retry after ambiguous success |
| Two records share the same `sku` | Different IDs with duplicate SKU in body | ID convention and domain uniqueness checks |
| `save` throws `OptimisticLockingFailureException` | Entity has stale `@Version` | Read–modify–save cycle; do not edit CAS manually |
| SDK `replace` throws `CasMismatchException` | Expected CAS differs from current | Reload current, recompute business logic |
| SDK `remove` throws CAS mismatch | Document modified after read | Delete newer version or return conflict? |
| Update succeeds but thread A's data overwritten | `replace`/`upsert` skipped CAS | Add optimistic locking and concurrency tests |
| Write timed out, client retry created two Orders | Ambiguous outcome without idempotency | Stable key, audit, reconciliation |
| Query by SKU finds nothing while `get` finds it | Filter, discriminator, index freshness | `#n1ql.filter`, scope, consistency |
| Just saved, SQL++ SELECT does not see it | Index has not caught up to recent write | KV by ID or appropriate scan consistency |
| Missing index, query slow/failing | Secondary index absent/wrong collection | `EXPLAIN` and index/permissions |
| Read fails with SDK authentication error | Application credentials/RBAC issue | Do not map blindly to HTTP 404/401 |
| Reactive API returns empty despite cluster failure | Broad `onErrorResume(... Mono.empty())` | Preserve error signal, use `switchIfEmpty` |
| CAS conflicts spike | High contention on same key, aggressive retries | Contention metrics, concurrency/backoff limits |
| App returns raw exception messages | Exposes keyspace/endpoint/ID from SDK | Public error codes, trace ID, mask context |
| Deleted document reappears | Unconditional upsert, retries/migrations | Audit mutations, create/update policy |
| `@Version` not behaving as expected | Converter/mapping, writes outside Repository | Inspect entity and actual write path |

### First-60-seconds triage workflow

1. **Identify the operation**: `findById`, `insert`, `replace`, `remove`, `save`, or `@Query`.
2. **Identify the API**: Spring Data Repository/`CouchbaseTemplate` or raw Java SDK; synchronous or reactive?
3. **Read the actual exception**: `Optional.empty()` differs from `DocumentNotFoundException`; `CasMismatchException` differs from `DocumentExistsException`.
4. **Check side effects**: read or write? Was there an `AmbiguousTimeoutException`?
5. **Verify scope**: bucket/scope/collection, tenant, document ID, TTL, type discriminator.
6. **Check versioning**: which read supplied expected CAS; are other writers or background jobs active?
7. **Choose the action**: not found, conflict, bounded retry, reconciliation, or infrastructure remediation.

Never start by raising timeouts, dropping CAS, or switching `insert` to `upsert` before understanding the cause. Such workarounds may silence errors while **undermining data correctness**.

## 16. `ErrorContext`, Logging, and Metrics

SDK `CouchbaseException` can carry an `ErrorContext`. This is **diagnostic** information, not a domain contract. Context may be `null`, and its fields vary by request and SDK version.

```java
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.context.ErrorContext;

public void recordFailure(
        CouchbaseException ex, String operation) {
    ErrorContext context = ex.context();
    String contextType =
        context == null ? "none" : context.getClass().getSimpleName();

    // In production: use a logger with trace ID and masking.
    System.err.println("operation=" + operation
        + ", errorType=" + ex.getClass().getSimpleName()
        + ", contextType=" + contextType);
}
```

This sample intentionally avoids printing `context.toString()` because it may contain document IDs, endpoints, SQL++ statements, or internal data. In production systems, use centralized logging/tracing, scrub sensitive fields, and restrict log access.

### Metrics worth monitoring

| Metric/trace field | Meaning |
| --- | --- |
| `kv_get_not_found_total` | Rate of missing keys on reads |
| `kv_insert_duplicate_total` | Are duplicate requests/idempotency retries rising? |
| `cas_conflict_total` | Write contention level on documents |
| `mutation_ambiguous_total` | Writes requiring reconciliation |
| `mutation_reconciliation_pending` | Remaining unresolved ambiguous outcomes |
| `db_operation_latency` | P95/P99 for KV and Query |
| `sdk_retry_total` | How much are the SDK/application retrying? |
| `query_index_errors_total` | Index/query context failures |
| `http_conflict_total` | Conflicts surfaced to clients |

These are **suggested metric names**, not defaults built into every SDK/Spring Boot setup. Avoid placing raw IDs, emails, tenants, or query literals in metric labels due to leak risks and cardinality explosion.

### Minimum details for an incident record

```text
traceId      = <correlation id>
operation    = kv.replace
errorType    = CasMismatchException
keyspace     = catalog/commerce/products
requestState = confirmed conflict
retryCount   = 2
httpOutcome  = 409
```

Never log tokens, credentials, full JSON bodies, or personal identifiers unless authorized. Use `ErrorContext` for **controlled** investigation, never sending raw context to HTTP callers.

### Why never parse exception messages?

```java
// Do not use: message text is unstable diagnostic output.
if (ex.getMessage().contains("already exists")) {
    // ...
}
```

Messages can change across SDK versions, server responses, or locales. Rely on **exception classes**, documented SDK error categories/contracts, or application-defined error enums.

## 17. Testing: Prove Behavior, Not Just Text

To keep an error-handling layer reliable, test both **service-level exception mapping** and **atomicity of KV operations**. Unit tests cannot fully replace concurrency integration tests against Couchbase.

### Unit test: Optional empty to domain not found

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class ProductNotFoundTest {
    @Test
    void missingIdBecomesDomainError() {
        ProductRepository repo =
            Mockito.mock(ProductRepository.class);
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

This test verifies a **Java logic branch**; even better is testing the **actual service** to ensure translation occurs at the application boundary rather than testing Java's `Optional.orElseThrow` directly.

### Unit test: Spring optimistic locking conflict

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.dao.OptimisticLockingFailureException;

class ProductVersionConflictTest {
    @Test
    void staleSaveBecomesDomainConflict() {
        ProductRepository repo =
            Mockito.mock(ProductRepository.class);
        Product product = new Product();
        when(repo.findById("product::KB-101"))
            .thenReturn(Optional.of(product));
        when(repo.save(any(Product.class)))
            .thenThrow(
                new OptimisticLockingFailureException("stale")
            );

        ProductWriteService service = new ProductWriteService(repo);

        assertThrows(
            ProductVersionConflictException.class,
            () -> service.changePrice("product::KB-101", 1550000L)
        );
    }
}
```

`ProductWriteService` in this test is the application service whose `changePrice` method catches Spring's exception and throws a domain conflict; if adopting this in a project, implement that class. This unit test **does not prove** that the real Couchbase/Spring Data version throws that exact class across every call path.

### Integration test: real CAS using two reads

Scenario to run on an isolated test collection:

1. `insert` a test document with a unique key.
2. Call `get` twice, obtaining two `GetResult` instances with the same initial CAS.
3. `replace` from instance A with the initial CAS and confirm success.
4. `replace` from instance B with the stale CAS and assert `CasMismatchException`.
5. Re-read the document and verify A's content **was not overwritten**.
6. Attempt `remove` with the stale CAS and compare behavior.

This test is deterministic when executed sequentially, without relying on two threads racing. When running true parallel concurrency tests, use a barrier to align requests, but **never assert which specific request wins**.

### Integration test: duplicate key

```java
String id = "test::unique-product-001";
JsonObject body = JsonObject.create().put("sku", "TEST-001");

products.insert(id, body);   // First call: must succeed.

assertThrows(
    DocumentExistsException.class,
    () -> products.insert(id, body)
);
```

This snippet assumes a test setup providing `products`, `assertThrows`, and the corresponding imports. Clean up test keys per contract and ensure parallel tests do not share keys.

### Do not "test" ambiguous timeouts by guessing

Network fault injection may yield `AmbiguousTimeoutException`, `RequestCanceledException`, or a successful response depending on timing. There is no guarantee that cutting a connection once will trigger one specific exception class. Test idempotency/reconciliation workflows using **controlled test doubles** for ambiguous branches, and test real network faults in isolated environments.

## 18. Minimum Regression Test Suite for a Product Service

| Test case | Expected outcome |
| --- | --- |
| `findById` with missing key | Empty or domain 404 depending on layer tested |
| SDK `get` with missing key | `DocumentNotFoundException` |
| SDK `replace` with missing key | `DocumentNotFoundException` |
| SDK `remove` with missing key | `DocumentNotFoundException` |
| First `insert` | Creates one new document |
| Repeated `insert` with same key | `DocumentExistsException`, no overwrite |
| `upsert` with same key | Allowed to replace body only if contract permits |
| `replace` with valid CAS | Succeeds, returns new CAS |
| `replace` with stale CAS | `CasMismatchException` |
| `remove` with stale CAS | Conflict or not found depending on concurrent changes |
| `save` Spring entity with stale `@Version` | `OptimisticLockingFailureException` when mapping supports it |
| Bounded CAS retry | Reloads/updates per business rules or ends in conflict |
| Ambiguous timeout on insert | Does not allocate a new key for the same request; triggers reconciliation |
| TTL-expired document | Missing per contract; no infinite retries |
| Document in another scope | Treated independently from identically named key |
| SQL++ missing discriminator | Query may return empty even though KV get sees document |
| Reactive `Mono.empty` | Converted only to domain not found |
| Reactive SDK missing | Handles `DocumentNotFoundException` error signal |
| API conflict | Returns public status/message without exposing SDK context |
| Another tenant attempts edit/delete | Cannot modify data even when knowing the document key |

A complete suite also covers invalid inputs, permissions, batch operations, cancellations, and cluster incidents. These scenarios are **recommended exercises for learners**, not tests executed while authoring this article.

## 19. Hands-On Exercises with Answers

The following exercises assume Product `product::KB-101` starts with `price = 1450000`, `stock = 12`, and belongs to tenant `shop-a`. Write exercises should run **independently on a test collection reset to its initial state**, unless a sequence of steps is explicitly specified.

### Exercise 1 — Repository cannot find document

**Prompt:** `repository.findById("product::UNKNOWN")` returns `Optional.empty()`. Should we catch `DocumentNotFoundException` to return 404?

**Answer:** No SDK exception needs to be caught for this branch. The Repository contract returns `Optional.empty()` when absent. The service uses `orElseThrow(() -> new ProductNotFoundException(id))` if the endpoint requires a specific resource. Never confuse an empty result with a connectivity error.

### Exercise 2 — SDK cannot find document

**Prompt:** `products.get("product::UNKNOWN")` throws `DocumentNotFoundException`.

**Answer:** The SDK adapter can catch this class and translate it into domain not found. If the application uses both Repository and SDK paths, align them at the **domain boundary** rather than forcing identical low-level exceptions.

### Exercise 3 — Two requests collide on a new key

**Prompt:** A and B concurrently run `insert("product::KB-999", body)` for a non-existent key.

**Answer:** One request creates the document; the other receives `DocumentExistsException`. Calling `exists` beforehand is unnecessary for atomicity; `insert` already enforces create-only semantics. Handle duplicate requests per domain/idempotency policy.

### Exercise 4 — Duplicate `sku` field but different document IDs

**Prompt:** `product::KB-101` and `product::random-876` both have `sku = "KB-101"`. Does Couchbase automatically reject the second document?

**Answer:** Not solely because the `sku` body field matches. `insert` enforces uniqueness on the **document key** within the collection. To guarantee SKU uniqueness, derive keys from the SKU or design another domain/lookup/transaction constraint. Querying SKU with `SELECT` and inserting under a random key does not prevent races.

### Exercise 5 — Should `upsert` be used to update price?

**Prompt:** A developer wants to update KB-101's price with `upsert("product::KB-101", {"price": 1500000})`.

**Answer:** Not if other fields must be preserved. `upsert` replaces the document body, risking loss of discriminator, tenant, SKU, stock, and other fields. Use read-modify-write with CAS, or a sub-document/`CouchbaseTemplate` API suited to partial updates.

### Exercise 6 — Identifying stale CAS

**Prompt:** Requests A and B both read CAS `C1`. A replaces successfully and gets CAS `C2`; B replaces with CAS `C1`.

**Answer:** B receives `CasMismatchException` in the SDK, or `OptimisticLockingFailureException` when going through Spring Data `@Version` mapping. B must resolve the conflict and must not manually inject CAS `C2` without re-reading the body and permissions/state.

### Exercise 7 — Recomputing stock after CAS retry

**Prompt:** Initial stock is 12. A sells 8 and saves stock 4. B also wants to sell 8, holds a stale read of stock 12/old CAS, and hits a CAS mismatch.

**Answer:** When B reloads, it sees stock 4; business logic must report **insufficient stock**, not write stock `-4`. CAS prevents lost updates, but inventory validation must still be re-evaluated on every attempt. If B's Order was already created beforehand, transactions/compensation are needed.

### Exercise 8 — Version-checked deletion

**Prompt:** A user loads a Product and clicks delete. Meanwhile, someone else updates its price. Should we use `remove(id)` or `remove(id, cas)`?

**Answer:** If the UI intends to delete **the exact version the user saw**, `remove` with expected CAS makes more sense. A CAS mismatch returns conflict instead of deleting the newer revision. If business rules specify "delete regardless of newer edits", confirm authorization and policy explicitly before using non-CAS removal.

### Exercise 9 — Distinguishing 404 and 409

**Prompt:** An update-by-ID API receives a request where the Product is missing; another request targets an existing Product with a stale CAS.

**Answer:** Missing ID under an update-only contract → typically `404`. Stale CAS → `409`, or `412` when using HTTP conditional `If-Match`. Never return 404 for version conflicts or 409 for all missing documents.

### Exercise 10 — Ambiguous timeout after insert

**Prompt:** The SDK throws `AmbiguousTimeoutException` after sending a Product insert. The client plans to retry with another random ID.

**Answer:** Do not generate a new key immediately. Keep a stable **idempotency key**, inspect mutation state by key/record, verify owner/payload, and allow retry only when guaranteed not to create two resources for one request. If still uncertain, record a reconciliation state.

### Exercise 11 — Missing in SQL++ yet present in KV

**Prompt:** `repository.findById("product::KB-101")` finds the document; `@Query` `WHERE sku = "KB-101"` returns empty.

**Answer:** Check `#n1ql.filter` (discriminator), bucket/scope/collection, JSON field names/`@Field`, indexes, and scan consistency. An empty `@Query` does not prove the document key is missing.

### Exercise 12 — Why does reactive code hide errors?

**Prompt:**

```java
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

**Answer:** All infrastructure, permission, or mapping errors are silently converted to empty. For the missing-document branch, use `switchIfEmpty(Mono.error(new ProductNotFoundException(id)))` on the Repository Publisher; keep `onErrorMap` for specific types like optimistic locking.

### Exercise 13 — Writing a timing-independent CAS test

**Prompt:** Verify two reads observe the same CAS, then one replace succeeds and the second fails.

**Answer:**

```java
GetResult first = products.get(id);
GetResult second = products.get(id);

JsonObject bodyA = first.contentAsObject();
bodyA.put("price", 1500000);
products.replace(
    id, bodyA, ReplaceOptions.replaceOptions().cas(first.cas())
);

JsonObject bodyB = second.contentAsObject();
bodyB.put("price", 1200000);
assertThrows(
    CasMismatchException.class,
    () -> products.replace(
        id, bodyB,
        ReplaceOptions.replaceOptions().cas(second.cas())
    )
);
```

Place this inside a test with `products` and `id` declared and JUnit/SDK imports present. At the end of the test, re-read the Product and assert price **1500000**; that proves no overwrite occurred. Never compare CAS values with `<` or `>`, only equality/mismatch.

### Exercise 14 — Choosing UI conflict handling

**Prompt:** Two admins open a Product page; one updates the price, the other edits the name. The second user hits `OptimisticLockingFailureException`.

**Answer:** Return `409`/`412` with a reload prompt. If the application supports controlled field merging, reload the latest version and decide whether the second user's name edit can be combined with the new price; never force-save the stale object, which would overwrite the price. This is a **domain merge** problem, not just retrying an exception.

### Exercise 15 — Not found caused by TTL

**Prompt:** A 15-minute session document was found at 10:00, but `get` at 10:20 reports not found.

**Answer:** The document likely expired via TTL; this is valid behavior. Do not raise timeouts or retry merely because "it used to exist". Inspect expiry metadata and lifecycle rules if auditing is needed.

### Exercise 16 — Which exception classes to catch?

**Prompt:** A service uses both `ProductRepository.save` and `products.replace(...cas(...))`.

**Answer:** For the Repository, optimistic locking logic primarily catches `OptimisticLockingFailureException` (Spring). For raw SDK, catch `CasMismatchException`. An adapter can translate both into one domain version-conflict error, without assuming the raw SDK automatically goes through Spring Data's translator.

### Exercise 17 — When to retry read–modify–write?

**Prompt:** An absolute price update receives `CasMismatchException`. Can it retry immediately?

**Answer:** Yes, if business rules permit and the implementation performs a **fresh GET, re-checks permissions/state, builds a fresh body, and calls replace with the new CAS**, bounded by retry limits, deadlines, and backoff. Do not apply blindly to `stock - 1` after an ambiguous timeout.

### Exercise 18 — Tenant enforcement on the KV path

**Prompt:** Caller `shop-b` knows `shop-a`'s document ID `product::KB-101` and calls the price-update endpoint. Is CAS alone secure enough?

**Answer:** No. CAS only enforces version concurrency, **not authorization**. The service must verify tenant/permissions on the document at read time and before writing per policy. Do not leak raw keys/CAS of other tenants; apply keyspace isolation or access control as needed.

## 20. Self-Check Questions

1. **What does Repository `findById` return when a key is absent?** Typically `Optional.empty()`.
2. **What does `collection.get(id)` typically throw when a key is absent?** `DocumentNotFoundException`.
3. **What does `insert(id, body)` throw when the key already exists?** `DocumentExistsException`.
4. **What does `replace` with a stale CAS throw?** `CasMismatchException`.
5. **Which Couchbase metadata does `@Version` in Spring Data Couchbase correspond to?** CAS.
6. **Is CAS a count of document edits?** No, it is an opaque token.
7. **What can `replace` without CAS cause?** Lost updates / overwriting another writer's changes.
8. **Does `upsert` keep old fields when the body only contains price?** No; it can replace the entire body.
9. **Does `exists` followed by `insert` prevent races?** No; `insert` must still handle duplicates.
10. **Can two documents with different IDs share the same `sku`?** Yes, unless domain uniqueness is enforced.
11. **Is Repository `save` always equivalent to KV `insert`?** No.
12. **Can a CAS conflict be retried using the exact same old body and stale CAS?** No; reload and recompute business logic.
13. **Is `DocumentExistsException` after a retry guaranteed to come from another request?** No; the earlier attempt may have succeeded.
14. **Does `AmbiguousTimeoutException` prove a write failed?** No.
15. **Is `Mono.empty()` the same as an error signal?** No.
16. **Does a SQL++ query returning zero rows prove the document key is missing?** No.
17. **Does `REQUEST_PLUS` replace CAS?** No; it controls index freshness.
18. **Does CAS make a multi-document transaction atomic?** No.
19. **Can TTL cause not found?** Yes, when the document expires.
20. **Which HTTP status codes are commonly used for version conflicts?** `409`, or `412` with an appropriate `If-Match` contract.
21. **Should raw `ErrorContext` be logged for every request?** No, as it may contain sensitive data.
22. **What is needed to delete the exact version the user viewed?** Removal guarded by CAS/version precondition and authorization checks.

## 21. Comprehensive Case Study: Losing a New Price by "Fixing a Version Error" with Upsert

### Background

An application has two screens editing the same Product concurrently:

- Sales associate A updates `price` from 1,450,000 to 1,550,000.
- Warehouse manager B has an older Product view open and only wants to update `stock` from 12 to 10.

Both read the same snapshot with CAS `C1`. A writes first with CAS and succeeds; the server returns CAS `C2`. B submits its older snapshot with `@Version`/CAS `C1` and hits a conflict.

A developer "fixes" the error by removing `@Version` or calling `upsert(id, bodyB)` with B's body, thinking "we only want to save stock". Because B's body still has `price = 1,450,000`, it **overwrites A's new price**, even though B never intended to touch price.

### Root-cause analysis

| Action | Outcome | Assessment |
| --- | --- | --- |
| A saves with CAS `C1` | Succeeds, price 1,550,000 and new CAS | Correct |
| B saves with CAS `C1` | Version conflict | **Correct**: protects A's change |
| B drops CAS and upserts stale body | Overwrites A's price | **Wrong**: hides a lost update |
| B reloads latest Product, edits only stock | Keeps price 1,550,000, stock becomes 10 | Appropriate once permissions and invariants are verified |

### Fix workflow

1. Keep optimistic locking on all write paths that must prevent lost updates.
2. When B hits a conflict, check whether the stock edit is allowed to **merge** with A's new price.
3. If allowed, reload the Product with its current CAS, apply only the requested `stock` field, and re-check invariants.
4. Save with the new CAS. If another writer modified it again, perform a **bounded** retry or return conflict.
5. Add concurrency tests proving A's updated price is never overwritten.

If Orders/Reservations are also updated, CAS on Product alone is insufficient; evaluate transactions and idempotency across the full workflow.

### What if an ambiguous timeout also occurs?

Suppose B's retry with the new CAS succeeded on the server, but the response was lost. The system **cannot immediately assume** B failed to update stock. Never deduct stock a second time. Reconcile via key/document and command ID or idempotency record to establish the final state.

### Four invariants to protect

1. **Never create duplicate resources** for create commands sharing an idempotency key.
2. **Never overwrite someone else's changes** just because a request holds a stale body.
3. **Never repeat side effects** when a timeout leaves the outcome unknown.
4. **Never bypass access checks** during retries or reconciliation.

## 22. Project Adoption Checklist

- [ ] Verify **bucket/scope/collection and ID** before concluding not found.
- [ ] Distinguish Repository `Optional.empty()` from SDK `DocumentNotFoundException`.
- [ ] Use `insert` for create-only flows, handling `DocumentExistsException` and idempotency.
- [ ] Never convert `insert` to `upsert` to "fix duplicate errors" unless overwrites are explicitly permitted.
- [ ] Never run `exists` and assume the subsequent operation is race-free.
- [ ] Use `@Version`/CAS for updates that must prevent lost updates.
- [ ] Never manually compute CAS or drop CAS just to bypass conflicts.
- [ ] On CAS retries, **reload + re-validate business rules** on every attempt.
- [ ] Separate `AmbiguousTimeoutException` from CAS/duplicate errors; implement reconciliation/idempotency.
- [ ] Enforce authorization/tenant checks on both KV and SQL++ paths, not just type discriminators.
- [ ] Define clear HTTP 404, 409, 412, 503, and unknown-outcome responses.
- [ ] Reactive: distinguish `Mono.empty()` from `Mono.error(...)`; never swallow errors.
- [ ] Enforce retry limits, deadlines, backoff, and conflict/outcome-unknown metrics.
- [ ] Write concurrency tests using two intentionally distinct reads/CAS values.
- [ ] Check expiry/TTL and query consistency when "a previously present document disappears".
- [ ] Log exception classes and trace IDs; never leak raw `ErrorContext` to API clients.

## Official References

- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, and CAS-based optimistic locking.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Repositories, `findById`, `save`, queries, and mapping.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate` and document access operations.
- [Spring Framework — DataAccessException](https://docs.spring.io/spring-framework/reference/data-access/dao.html): Spring's data access exception hierarchy.
- [Couchbase Java SDK — Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `upsert`, `replace`, `remove`, and CAS.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous/unambiguous timeouts, retries, idempotency, and `ErrorContext`.
- [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): `DocumentNotFound`, `DocumentExists`, `CasMismatch`, and native error categories.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): operating on JSON paths without replacing the whole document.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): Query Service, query parameters, indexes, and consistency.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactions and retries in multi-document flows.
- [Project Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `switchIfEmpty`, `onErrorMap`, and separating empty from error signals.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and REST error handling.

**Key takeaway:** In Spring Data Couchbase, **document not found**, **duplicate document key**, and **version/CAS conflict** are three **distinct scenarios in cause and handling**. Repository `findById` typically signals absence with `Optional.empty()`, whereas SDK KV `get` throws `DocumentNotFoundException`; SDK `insert` on a duplicate key throws `DocumentExistsException`; SDK `replace/remove` with a stale CAS throws `CasMismatchException`, while Spring Data `@Version` can raise `OptimisticLockingFailureException`. Never use `upsert` or strip CAS to hide conflicts. When retrying, reload and recompute business rules; when facing an ambiguous timeout, **reconcile rather than assuming the write failed**. Always pair authorization, TTL, index/consistency, transaction, and idempotency checks with the operation's intent.
