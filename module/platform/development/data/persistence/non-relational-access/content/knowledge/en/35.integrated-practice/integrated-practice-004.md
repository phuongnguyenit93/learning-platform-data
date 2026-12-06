# Reading and Writing Product Documents with MongoDB and Spring Data

A catalog admin portal needs to create products, look them up by SKU, list active items, and update prices without overwriting someone else's changes. This lab implements that flow using Java, Spring Data MongoDB, and MongoDB. Each product is a document; fields commonly accessed together are read and written in the same document.

Within DATA_PERSISTENCE_NON_RELATIONAL_ACCESS, this applies the document model. Choosing MongoDB stems from the product structure and the query patterns required. There is no need to pull Redis, Cassandra, or Neo4j into the same flow just to use multiple stores: additional engines should only be added when dedicated needs arise for caching, partition-keyed distributed writes, or graph relationship traversals.

## 1. Learning Objectives and Lab Scope

After this lesson, you will be able to:

- Map a Java class to a MongoDB document, including ID, monetary values, timestamps, and update versions.
- Implement create, read, update, and delete flows with repositories and use MongoTemplate when specific update conditions are needed.
- Design indexes from real read queries, bound result sizes, and understand pagination costs.
- Prevent lost updates via optimistic locking; distinguish single-document atomicity from multi-document transactions.
- Handle duplicate SKUs, missing documents, version conflicts, and unknown write outcomes on connection errors.

This lab uses Spring MVC with synchronous Spring Data MongoDB. Java snippets use records for DTOs, requiring Java 17 or newer. When setting up the project, pick a supported Spring Boot release and let Boot's dependency management align compatible libraries. Examples belong to the same application; place each public type in its own Java file and add packages and imports per your project.

The business scope is catalog management. The `stock` field illustrates numeric updates; a real ordering system also requires reservation rules, restocking, idempotency, and a separate transaction ledger. Do not treat this example as a complete design for payments or inventory management.

## 2. Starting from Queries and Document Boundaries

Suppose the UI requires four main operations:

| Operation | Primary criteria | Result and requirements |
|---|---|---|
| Create product | SKU does not exist yet | One new document, with version |
| View details | ID or SKU | At most one product |
| List | category and active | Sorted by updatedAt descending, at most 100 items per page |
| Update or delete | ID and previously read version | Report conflict if the document changed |

Sample document in mongosh:

```javascript
{
  _id: ObjectId("65d000000000000000000001"),
  sku: "KB-001",
  name: "Bàn phím cơ",
  category: "accessories",
  price: NumberDecimal("1290000.00"),
  currency: "VND",
  stock: NumberLong(20),
  active: true,
  updatedAt: ISODate("2026-01-01T10:00:00Z"),
  version: NumberLong(0)
}
```

`ObjectId`, `NumberDecimal`, and `ISODate` above are mongosh representations, not raw JSON to send directly in REST APIs. The illustrative version value is not a contract on the initial version number for every mapping style; the application must use the actual version returned by the write operation.

Here, name, price, currency, and status belong to the same product, so they live in one document. Small bounded attributes like color or size can also be embedded. Do not embed price change histories or millions of view records into an unbounded array: documents have size limits and every edit increases update cost.

Shared categories with independent lifecycles can be referenced via `categoryId`. MongoDB provides structural flexibility, yet does not enforce foreign keys like a relational database. The application must still decide how deleting a category affects products.

## 3. Setting Up Dependencies and Connection

Add starters to a Spring Boot project with managed dependency versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-mongodb</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
```

The application uses a database named `catalog`. Configure the connection URI per your Spring Boot version and source it from environment variables or your runtime secret manager. Illustrative URI for an initialized development replica set:

```text
mongodb://localhost:27017/catalog?replicaSet=rs0&retryWrites=true&w=majority
```

The replica set name must match the actual cluster configuration. Adding `replicaSet=rs0` to the URI does not create a replica set. With managed MongoDB services, use the provider-issued URI, enable TLS as required, and grant least-privilege permissions to the app account.

A single-node replica set is useful for practicing protocols and retryable writes, yet provides no fault tolerance like a multi-node cluster. `w=majority` requires write acknowledgments matching cluster topology; configure timeouts properly and observe latency. Timeouts do not prove a write failed.

Spring Data delegates to the MongoDB Java Driver. Inside Spring, let the container manage `MongoClient`, repositories, and `MongoTemplate`; never open and close a `MongoClient` per HTTP request. The client owns the connection pool, so its lifecycle normally matches the application lifecycle.

## 4. Mapping the Product and Protecting Monetary Values

The domain class below uses `@Id` to map `id` to `_id`, `@Version` for optimistic concurrency control, and `@Field` to store `BigDecimal` as BSON `Decimal128`.

```java
import java.math.BigDecimal;
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document("products")
public class Product {
    @Id
    private String id;

    @Version
    private Long version;

    private String sku;
    private String name;
    private String category;

    @Field(targetType = FieldType.DECIMAL128)
    private BigDecimal price;

    private String currency;
    private long stock;
    private boolean active;
    private Instant updatedAt;

    protected Product() {
        // Used by Spring Data when reading documents.
    }

    public Product(String sku, String name, String category,
                   BigDecimal price, String currency, long stock,
                   Instant updatedAt) {
        this.sku = sku;
        this.name = name;
        this.category = category;
        this.price = price;
        this.currency = currency;
        this.stock = stock;
        this.active = true;
        this.updatedAt = updatedAt;
    }

    public void revise(String name, String category, BigDecimal price,
                       String currency, long stock, boolean active,
                       Instant updatedAt) {
        this.name = name;
        this.category = category;
        this.price = price;
        this.currency = currency;
        this.stock = stock;
        this.active = active;
        this.updatedAt = updatedAt;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public String getCurrency() { return currency; }
    public long getStock() { return stock; }
    public boolean isActive() { return active; }
    public Instant getUpdatedAt() { return updatedAt; }
}
```

Never store prices as `double` and convert to `BigDecimal`: binary floating-point error already occurred prior to conversion. For example, construct fixed prices via `new BigDecimal("1290000.00")`. `Decimal128` also has precision and range bounds; DTOs should bound digit counts per business rules.

This lab uses `String` for `id` in Java and lets MongoDB generate IDs on insert. With standard `@Id` mapping, valid ObjectId strings may be converted to BSON `ObjectId`. Do not arbitrarily mix string `_id` and `ObjectId` documents under the same API contract. Align ID types when importing data via external tools or integrating other services.

`@Version` uses `Long` so new objects start with `version=null`. Never manually assign versions to new instances or let clients modify this field directly on entities. After `insert` or `save`, read the returned object for the actual ID and version.

## 5. Input DTOs and Repository

DTOs separate user-submitted fields from system-managed fields. Here, SKUs cannot be changed via product edits; if business rules allow SKU updates, build a dedicated flow still governed by uniqueness constraints.

```java
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
    @NotBlank @Size(max = 64)
    @Pattern(regexp = "[A-Za-z0-9-]+") String sku,
    @NotBlank @Size(max = 200) String name,
    @NotBlank @Size(max = 80) String category,
    @NotNull @DecimalMin("0.00") @Digits(integer = 12, fraction = 2)
    BigDecimal price,
    @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
    @Min(0) long stock
) {}
```

```java
public record UpdateProductRequest(
    @NotNull @Min(0) Long expectedVersion,
    @NotBlank @Size(max = 200) String name,
    @NotBlank @Size(max = 80) String category,
    @NotNull @DecimalMin("0.00") @Digits(integer = 12, fraction = 2)
    BigDecimal price,
    @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
    @Min(0) long stock,
    boolean active
) {}
```

The second DTO uses the same validation and `BigDecimal` imports as the first. The three-uppercase-letter constraint on `currency` only checks format; production systems must validate against supported currencies and per-currency decimal places. Two fraction digits here are a lab convention, not a universal rule for all currencies.

The repository expresses common queries:

```java
import java.util.Optional;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProductRepository extends MongoRepository<Product, String> {
    Optional<Product> findBySku(String sku);

    Slice<Product> findByCategoryAndActive(
        String category, boolean active, Pageable pageable);
}
```

`Slice` indicates whether a next page exists without querying total record counts like `Page`. If the UI needs total counts, accept the extra count cost and evaluate the count query separately. Never return `repository.findAll()` for large catalogs.

## 6. Creating Indexes from Query Contracts

Two additional indexes suffice for the main queries here:

```javascript
use catalog

db.products.createIndex(
  { sku: 1 },
  { unique: true, name: "ux_products_sku" }
)

db.products.createIndex(
  { category: 1, active: 1, updatedAt: -1, _id: -1 },
  { name: "ix_products_category_active_recent" }
)
```

These are explicit deployment commands executed on the lab database before loading data. Do not rely on assumptions that Java annotations always auto-create indexes. In operations, run index creation or updates through monitored migrations with proper permissions; clean up duplicate data before building unique indexes.

The application normalizes SKUs to uppercase before writes and lookups. The unique index on `sku` protects stored values even when two create requests race. Calling `existsBySku()` before insert only helps with early user feedback; it cannot replace a unique constraint because a race window exists between the two commands.

Compound indexes place equality fields first, followed by sort fields. `_id` acts as a tie-breaker when two products share `updatedAt`. Queries filtering only by `active` or sorting the entire catalog may need a different index strategy; never assume this index is optimal for every query mentioning one of its fields.

Every index consumes storage and adds write work. Create indexes only for verified needs. Reordering fields inside an index is a query-design decision, not cosmetic formatting.

## 7. Service Layer: Create, Read, and Versioned Updates

Minimal business exceptions:

```java
public class ProductNotFound extends RuntimeException {}
```

```java
public class ProductVersionConflict extends RuntimeException {}
```

The service normalizes keys, bounds pagination, and centralizes writes:

```java
import java.time.Instant;
import java.util.Locale;
import java.util.Objects;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(CreateProductRequest request) {
        Product product = new Product(
            normalizeSku(request.sku()),
            request.name().strip(),
            normalizeCategory(request.category()),
            request.price(),
            request.currency(),
            request.stock(),
            Instant.now()
        );
        return repository.insert(product);
    }

    public Product get(String id) {
        return repository.findById(id).orElseThrow(ProductNotFound::new);
    }

    public Product getBySku(String sku) {
        return repository.findBySku(normalizeSku(sku))
            .orElseThrow(ProductNotFound::new);
    }

    public Slice<Product> list(String category, int page, int size) {
        if (page < 0 || page > 1000 || size < 1 || size > 100) {
            throw new IllegalArgumentException("INVALID_PAGE");
        }
        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException("INVALID_CATEGORY");
        }
        Sort sort = Sort.by(Sort.Direction.DESC, "updatedAt")
            .and(Sort.by(Sort.Direction.DESC, "id"));
        return repository.findByCategoryAndActive(
            normalizeCategory(category), true,
            PageRequest.of(page, size, sort)
        );
    }

    public Product update(String id, UpdateProductRequest request) {
        Product product = get(id);
        if (!Objects.equals(product.getVersion(), request.expectedVersion())) {
            throw new ProductVersionConflict();
        }
        product.revise(
            request.name().strip(),
            normalizeCategory(request.category()),
            request.price(), request.currency(), request.stock(),
            request.active(), Instant.now()
        );
        return repository.save(product);
    }

    public void delete(String id, long expectedVersion) {
        Product product = get(id);
        if (!Objects.equals(product.getVersion(), expectedVersion)) {
            throw new ProductVersionConflict();
        }
        repository.delete(product);
    }

    private static String normalizeSku(String value) {
        return value.strip().toUpperCase(Locale.ROOT);
    }

    private static String normalizeCategory(String value) {
        return value.strip().toLowerCase(Locale.ROOT);
    }
}
```

`create` uses `insert` to express creation intent explicitly. `save` can either insert a new-looking object or update an existing one; never construct a `Product` directly from client JSON and call `save` blindly. On updates, the service loads the current entity, updates permitted fields, and preserves the read ID, SKU, and version.

DTO validation is triggered at the HTTP boundary via `@Valid` in the next section. If calling the service from jobs, message consumers, or direct tests, enforce equivalent validation at those boundaries; annotations on records do not validate arbitrary Java calls by themselves.

### Why Is @Version Still Needed After Comparing expectedVersion?

Consider two users reading product version `v`:

1. Both A and B send `expectedVersion=v`.
2. Both can pass the in-memory check before either writes.
3. The first `save` succeeds conditionally on current version `v` and increments the version.
4. The second `save` no longer matches the condition; Spring Data throws `OptimisticLockingFailureException`.

The service-level check catches stale requests immediately upon reading. `@Version` protects the window between reading and writing. This is a conditional update on a single document, not a lock held while users keep screens open.

Optimistic locking requires acknowledged writes so the library can detect non-matching updates. Never use unacknowledged write concern in this flow. After a conflict, clients re-read data, let users decide how to merge, and submit the new version; never reload the latest document and silently overwrite it with stale values.

`delete(product)` passes the versioned entity to enforce the version condition. Do not replace it with `deleteById(id)` when the API contract requires concurrency checks: deleting directly by ID ignores the version the user read.

## 8. Exposing the Service via REST API

Response DTOs decouple the API from internal entity structure:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record ProductView(
    String id, String sku, String name, String category,
    BigDecimal price, String currency, long stock, boolean active,
    Long version, Instant updatedAt
) {
    public static ProductView from(Product product) {
        return new ProductView(
            product.getId(), product.getSku(), product.getName(),
            product.getCategory(), product.getPrice(), product.getCurrency(),
            product.getStock(), product.isActive(), product.getVersion(),
            product.getUpdatedAt()
        );
    }
}
```

```java
import java.util.List;

public record ProductSlice(
    List<ProductView> items, int page, int size, boolean hasNext
) {}
```

```java
import java.net.URI;
import jakarta.validation.Valid;
import org.springframework.data.domain.Slice;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<ProductView> create(
            @Valid @RequestBody CreateProductRequest request) {
        Product product = service.create(request);
        return ResponseEntity.created(URI.create("/products/" + product.getId()))
            .body(ProductView.from(product));
    }

    @GetMapping("/{id}")
    public ProductView get(@PathVariable String id) {
        return ProductView.from(service.get(id));
    }

    @GetMapping
    public ProductSlice list(
            @RequestParam String category,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        Slice<Product> result = service.list(category, page, size);
        return new ProductSlice(
            result.getContent().stream().map(ProductView::from).toList(),
            result.getNumber(), result.getSize(), result.hasNext()
        );
    }

    @PutMapping("/{id}")
    public ProductView update(
            @PathVariable String id,
            @Valid @RequestBody UpdateProductRequest request) {
        return ProductView.from(service.update(id, request));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(
            @PathVariable String id, @RequestParam long version) {
        if (version < 0) {
            throw new IllegalArgumentException("INVALID_VERSION");
        }
        service.delete(id, version);
        return ResponseEntity.noContent().build();
    }
}
```

PUT here requires all editable fields in `UpdateProductRequest`. If partial updates are needed, design PATCH distinguishing "omitted field" from "explicit null"; never use primitive defaults like `0` or `false` to guess that a user omitted a field.

Production apps must enforce authorization on create, update, and delete endpoints. Possessing a product ID or version does not prove the caller is allowed to modify it.

## 9. Mapping Errors to Actionable Outcomes

Define stable error codes so clients do not parse raw MongoDB error strings:

```java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductErrorHandler {
    public record ApiError(String code) {}

    @ExceptionHandler(ProductNotFound.class)
    public ResponseEntity<ApiError> missing(ProductNotFound exception) {
        return ResponseEntity.status(404).body(new ApiError("PRODUCT_NOT_FOUND"));
    }

    @ExceptionHandler({ ProductVersionConflict.class,
                        OptimisticLockingFailureException.class })
    public ResponseEntity<ApiError> conflict(Exception exception) {
        return ResponseEntity.status(409).body(new ApiError("PRODUCT_CHANGED"));
    }

    @ExceptionHandler(DuplicateKeyException.class)
    public ResponseEntity<ApiError> duplicate(DuplicateKeyException exception) {
        return ResponseEntity.status(409).body(new ApiError("PRODUCT_KEY_EXISTS"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalid(IllegalArgumentException exception) {
        return ResponseEntity.badRequest().body(new ApiError("INVALID_REQUEST"));
    }
}
```

`@Valid` validation and HTTP parameter binding failures should also return consistent 400 responses via application error handling. The advice above focuses on domain and data errors specific to this lab rather than replacing full HTTP error handling.

Here, `PRODUCT_KEY_EXISTS` usually stems from a duplicate SKU. A generic code is used because `DuplicateKeyException` can come from another unique index if the model grows. If returning `SKU_EXISTS`, only map it after confirming which constraint was violated; never leak raw internal error messages to clients.

| Situation | Handling |
|---|---|
| Duplicate SKU | Return 409; keep existing data untouched |
| Non-existent ID | Return 404 |
| Stale version or concurrent conflict on save/delete | Return 409; instruct caller to re-read before merging |
| Invalid input | Return 400 with clear error code |
| Server selection failure, connection loss, or timeout | Map to an infrastructure service error; record operation type and potential unknown outcome |

Never catch all `Exception`s and return empty lists or 404. An actually empty catalog is different from an unreachable database. On a write timeout, the command may have already applied before the response was lost; never assert with certainty that the product was not created or stock was unchanged.

Driver `retryWrites` covers specific operations and deployment conditions. It does not turn HTTP request retries by clients into the same business operation. Here, unique SKU prevents duplicate documents by SKU, yet retried creates may receive 409; returning the original success response requires an explicit idempotency key and stored result contract.

## 10. Conditional Updates with MongoTemplate

Load-then-save suits admin screens. Business operations like "decrement stock by quantity if sufficient" should combine the condition and mutation in one atomic command.

The snippet below is a method in a dedicated service with `MongoTemplate` injected into `mongoTemplate`. `quantity` must be positive and `expectedVersion` is the version read by the client:

```java
import java.time.Instant;
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

public Product decreaseStock(String id, long quantity, long expectedVersion) {
    if (quantity <= 0 || expectedVersion < 0) {
        throw new IllegalArgumentException("INVALID_STOCK_COMMAND");
    }

    Query query = Query.query(
        Criteria.where("id").is(id)
            .and("version").is(expectedVersion)
            .and("stock").gte(quantity)
    );
    Update update = new Update()
        .inc("stock", -quantity)
        .inc("version", 1L)
        .set("updatedAt", Instant.now());

    Product changed = mongoTemplate.findAndModify(
        query, update,
        FindAndModifyOptions.options().returnNew(true),
        Product.class
    );
    if (changed == null) {
        throw new ProductVersionConflict();
    }
    return changed;
}
```

`MongoTemplate` uses `Product`'s mapping to translate `id` to `_id` and convert ID values properly. The version predicate is written explicitly in `Query`; never assume `@Version` injects optimistic locking predicates into hand-written updates. The method also increments `version` explicitly so previously loaded entities cannot overwrite the new quantity.

A `null` result only means no document satisfied the full predicate. The cause could be missing ID, insufficient stock, or a changed version. The example treats them uniformly as conflict; if distinct error codes are needed, read current state afterward to explain why, keeping in mind that the follow-up read may observe a later concurrent state. Business decisions must still rely on the conditional update already executed.

Stock decrement is not safe for unbounded application retries when the prior outcome is unknown. Application-level retries require deduplication, such as recording command IDs within an appropriate transactional design. Do not add an unbounded command ID array inside the product document as a quick fix.

## 11. Atomicity, Consistency, and Scaling

### Single Document Does Not Require Multi-Document Transactions

Updating a single product document is atomic at the document boundary. `price`, `currency`, and `active` modified in one `save` cannot be observed as partial steps of that operation. However, `findById` followed by `save` is two operations; `@Version` is what catches intervening edits in this lab.

If a business action must both modify a product and create another record atomically together, consider MongoDB transactions on a supporting topology, configure `MongoTransactionManager`, and set clear transaction boundaries. Adding `@Transactional` without transaction infrastructure configuration does not create real MongoDB transactions.

MongoDB transactions also do not span external HTTP calls or other data stores. When publishing events after data changes, design an outbox with retryable publishing and idempotent consumption instead of assuming MongoDB writes and message sends succeed atomically together.

### Read-Your-Writes

Admin flows should immediately return the `ProductView` from the successful write, including the new version. If a subsequent read hits a secondary, it may read a lagging replica. Read preference, read concern, write concern, and sessions must align with read-after-write needs; raising write concern alone does not replace causal guarantees across clients and nodes.

In initial practice, keep reads on primary to reduce moving parts. When optimizing reads from secondaries, define acceptable staleness bounds and failover test procedures first. Never rely on stale reads to replace atomic conditions when updating inventory.

### Pagination and Mutating Data

Indexes assist lookup and sorting, yet offset pagination still skips past earlier items. The `page` limit here is a lab guardrail, not a guarantee that every page is fast. For deep traversal, use a cursor holding the last `updatedAt` and ID, fetching items after that pair in the same sort order.

Because `updatedAt` can change between calls, this cursor does not snapshot the entire catalog: edited products may shift positions, causing duplicates or omissions across a traversal. If consistent report exports are required, design explicit snapshot or watermark workflows. For normal catalog UIs, document the live-data behavior and avoid assuming fixed totals.

### When Data Outgrows a Single Node

Measure latency, connection counts, error rates, document sizes, and index overhead before considering sharding. Choose shard keys based on data distribution and query patterns; a heavily skewed key concentrates load onto one shard.

The unique index on `sku` here targets an unsharded collection. When moving to sharding, revisit unique index restrictions around shard keys and global SKU uniqueness strategies; never assume existing indexes retain every property under arbitrary sharding configurations.

## 12. Hands-On Verification Flow

Execute these steps against an isolated lab database once the application is connected and both indexes exist.

### Step 1: Create a Product

Send `POST /products` with `Content-Type: application/json`:

```json
{
  "sku": "kb-001",
  "name": "Bàn phím cơ",
  "category": "Accessories",
  "price": 1290000.00,
  "currency": "VND",
  "stock": 20
}
```

Expect HTTP 201, a `Location` header, and body containing `id`, `sku="KB-001"`, `category="accessories"`, `active=true`, `version`, and `updatedAt`. Save the returned ID and version. In mongosh, verify `price` is decimal and SKU was normalized:

```javascript
db.products.findOne({ sku: "KB-001" })
db.products.countDocuments({ sku: "KB-001", price: { $type: "decimal" } })
```

This count query checks the single lab product; expected result is 1. Do not infer from HTTP JSON output that BSON stored the intended numeric type.

### Step 2: Prove the Unique Constraint

Resend the create request with the same SKU, then try `"KB-001"`. Expect 409 and still only one document carrying that SKU. When concurrent requests arrive, the unique index serves as the final arbiter.

### Step 3: Read and Update

Send `GET /products/{id}` and `GET /products?category=accessories&page=0&size=20`. For the created ID, send `PUT /products/{id}`:

```json
{
  "expectedVersion": 0,
  "name": "Bàn phím cơ bản mới",
  "category": "accessories",
  "price": 1190000.00,
  "currency": "VND",
  "stock": 18,
  "active": true
}
```

Replace `0` with the actual version you received. Expect 200 and a new version different from the old one. Resend the exact same body with the old `expectedVersion`; expect 409 and the product retaining values from the successful update.

To observe the race window, send two `PUT` requests sharing the same version with different `name` values. Only one request updates the document from that version. Depending on timing, the other fails either at the service check or at optimistic locking on `save`; both return 409.

### Step 4: Inspect the Read Plan

In mongosh:

```javascript
db.products.find({ category: "accessories", active: true })
  .sort({ updatedAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")
```

Inspect `winningPlan`, `totalKeysExamined`, `totalDocsExamined`, and `nReturned`. On representative data, verify the planner uses the intended index and avoids in-memory sorting. A tiny collection may cause the planner to pick a different plan; never draw performance conclusions from one document. Nor expect `totalDocsExamined` to be 0, since the query returns full documents and must fetch fields outside the index.

### Step 5: Versioned Delete

Send `DELETE /products/{id}?version={old-version}`; expect 409 if the product changed. Re-read, delete with the current version; expect 204. A follow-up `GET` on that ID returns 404. If an edit occurs right before deletion, optimistic locking still enforces the version check.

### Step 6: Fault Practice

In the lab environment, disconnect database connectivity and execute one read and one write with configured timeouts. Observe error types and response times. A failed read must not look like an empty list. After a write timeout, restore connectivity and look up by SKU or ID before deciding whether to retry.

This lab does not require injecting faults into shared environments. Use an isolated lab database so you can observe outcomes without disrupting others' data.

## 13. Decisions You Must Be Able to Explain

Completing the lab is more than getting HTTP 200. You must be able to explain:

| Question | Basis for answer |
|---|---|
| Why is a product one document? | Fields are read/written together and embedded data is bounded |
| Why does SKU need both normalization and a unique index? | Normalization standardizes identity rules; the index blocks concurrent write races |
| Why use BigDecimal and Decimal128? | Controls monetary representation from Java through BSON |
| Why return version to clients? | Verifies the previously read state and detects lost updates |
| Why is comparing versions in Java insufficient? | Documents can change between read and write |
| Why use MongoTemplate for stock updates? | Combines business condition and mutation in one command |
| Why cannot timeouts be assumed to mean total failure? | The response may be lost after the server applied the write |
| When are transactions needed? | When an invariant spans multiple documents, after reviewing data boundaries |
| Why do indexes not solve all pagination issues? | Deep offsets and shifting items still carry costs and limits |

The expected outcome is a product flow with clear read/write contracts: normalized keys, proper storage types, matching indexes, and version predicates on every concurrency-sensitive mutation. These choices form a solid base for evolving the catalog while recognizing consistency, failure, and scaling boundaries.