# Building a Java CRUD Flow with Input Validation and Resource Management

In **Database No SQL**, a CRUD (*Create, Read, Update, Delete*) flow looks deceptively simple:

~~~text
HTTP request -> Java service -> NoSQL database -> HTTP response
~~~

Yet a real-world system must answer far more questions than “did we call `save()`?”:

- Is the input valid in type, size, business bounds, and access permissions?
- When two clients edit a record concurrently, which one is allowed to overwrite?
- If the database times out after committing, does the application know the outcome?
- How are connection pools, cursors, HTTP requests, threads, and memory managed?
- Can a query reading 10 million records exhaust the service's resources?
- How are errors like duplicate keys, validation failures, version conflicts, and backend unavailability returned differently?
- What must unit tests, integration tests, and concurrency tests prove?

This lesson in the **Integrated Practice** chapter of **Database No SQL** builds a product catalog API using **Java 17, Spring Boot, and Spring Data MongoDB**. The example uses **MongoDB** because the document model makes validation, CRUD, atomic updates, and cursors easy to inspect. The core principles apply equally to DynamoDB, Cassandra, Redis, and other NoSQL engines, though statements and consistency semantics must adapt to each engine.

> **Goal:** complete a CRUD flow with a clear data contract, **never trusting incoming input**, never overwriting newer versions with stale data, never opening unbounded resources, and providing tests for common failure modes.

**Scope:** this example builds an **internal catalog service in a learning environment**. The sample API does not implement authentication or authorization; **never expose public endpoints in production** without adding authentication, authorization, tenant scoping, rate limits, and data governance. Illustrative dependency versions represent a known baseline, **not necessarily the latest release**; in production, select supported versions and verify compatibility.

---

## 1. Expected outcomes

After this lesson, learners will be able to:

1. Design a CRUD API separating request/response DTOs from stored documents.
2. Use Bean Validation to enforce types, numeric bounds, and string constraints.
3. Normalize SKUs consistently and enforce uniqueness via `_id`.
4. Create, read, update, and delete documents using `MongoTemplate`.
5. Apply **optimistic concurrency** with `expectedVersion` and database-side atomic conditions.
6. Deduct stock safely when two requests reserve concurrently.
7. Paginate over an indexed key instead of returning an entire collection.
8. Classify HTTP 400, 404, 409, 422, and 503 responses.
9. Understand `MongoClient`, pool, cursor, timeout, and request-budget lifecycles.
10. Write integration tests and handle timeouts, retries, and idempotency.
11. Identify what must be added before taking this code to production.

## 2. Business requirements

Product catalog management:

~~~text
Product
  sku          : String, 2..40 characters, only A-Z 0-9 . _ -
  name         : String, non-blank, max 120 characters
  priceCents   : long, >= 0
  stock        : long, >= 0
  version      : long, incremented on successful mutation
  createdAt    : Instant (UTC)
  updatedAt    : Instant (UTC)
~~~

Rules:

- Each `sku` is a unique identifier.
- Products cannot have negative price or negative stock.
- Metadata updates succeed only when `expectedVersion` matches.
- Stock reservations must be atomic and never allow `stock` below 0.
- Deletes require matching `expectedVersion` to block stale requests.
- List reads must bound the number of records returned.
- Database exceptions must never leak stack traces, URIs with credentials, or sensitive data.

Here `priceCents` is simply an **integer minor unit** for learning purposes; real applications must define currency codes and minor-unit rules per currency. Never assume every currency has exactly two decimal places.

## 3. HTTP CRUD contract

| Method | Path | Meaning | Success | Typical failures |
|---|---|---|---|---|
| POST | `/api/v1/products` | Create | 201 | 400, 409 |
| GET | `/api/v1/products/{sku}` | Read one | 200 | 400, 404 |
| GET | `/api/v1/products?limit=25&after=...` | Paginated read | 200 | 400, 503 |
| PUT | `/api/v1/products/{sku}` | Update name/price | 200 | 400, 404, 409 |
| POST | `/api/v1/products/{sku}/reservations` | Deduct stock | 200 | 400, 404, 409, 422 |
| DELETE | `/api/v1/products/{sku}?expectedVersion=3` | Conditional delete | 204 | 400, 404, 409 |

Because this demo sends `expectedVersion` in the request, a version mismatch returns **409 Conflict**. If switching to `ETag`/`If-Match` headers, a precondition failure typically returns **412 Precondition Failed** and must be specified separately.

## 4. Request architecture

~~~mermaid
flowchart TD
  C["HTTP client"] --> V["Controller + DTO validation"]
  V --> S["ProductService / business rules"]
  S --> T["MongoTemplate / mapping"]
  T --> DB["MongoDB products collection"]
  S --> E["Domain exception"]
  E --> H["Global exception handler"]
  H --> R["HTTP ProblemDetail"]
  DB --> T
  T --> S
  S --> V
  V --> C
~~~

The controller only translates HTTP protocol details. The service owns business rules and concurrency. `MongoTemplate` acts as the NoSQL access adapter—**never expose raw database documents over the API** when DTOs can be used.

## 5. Why use one document for the aggregate?

Each Product keeps `stock`, `priceCents`, and `version` in a single MongoDB document. MongoDB single-document atomic updates enable:

~~~text
WHERE sku = X AND version = V AND stock >= qty
UPDATE stock -= qty, version += 1
```

That is why this example does not split `stock` across multiple documents and force cross-document transactions to protect the invariant. If your domain spans multiple warehouses or orders, design dedicated aggregates, transactions, or ledgers.

## 6. Technologies used in this lesson

| Component | Role |
|---|---|
| Java 17+ | Records, `java.time.Instant`, `Clock` |
| Spring Boot 3.x | HTTP, configuration, lifecycle |
| Spring Web MVC | REST controllers |
| Jakarta Bean Validation | Input constraints |
| Spring Data MongoDB | Mapping and `MongoTemplate` |
| MongoDB | Document storage |
| Spring Boot Actuator | Health/metrics endpoints |
| JUnit 5 / Spring Boot Test | Tests |
| Testcontainers | Integration tests with sandbox MongoDB |
| Maven | Dependency management |

The `pom.xml` below pins **Spring Boot 3.3.5 as a learning baseline**, not claiming it is the newest release or still under active support everywhere. Production deployments must verify vulnerabilities, support windows, and compatibility at deployment time.

## 7. Suggested project structure

~~~text
catalog-api/
  pom.xml
  src/main/java/com/example/catalog/
    CatalogApplication.java
    TimeConfig.java
    Product.java
    CreateProductRequest.java
    UpdateProductRequest.java
    ReserveStockRequest.java
    ProductResponse.java
    ProductPage.java
    ProductService.java
    ProductController.java
    ApiExceptions.java
    ApiExceptionHandler.java
  src/main/resources/
    application.yml
  src/test/java/com/example/catalog/
    ProductServiceIntegrationTest.java
    ProductControllerTest.java
~~~

For readability in a learning exercise, classes sit in the same package. Larger projects can split into `api`, `domain`, `application`, and `infrastructure` packages once contracts stabilize.

## 8. Maven dependencies

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>catalog-api</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-mongodb</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>mongodb</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The Spring Boot BOM aligns compatible dependency versions for the baseline. Changing the Boot version requires re-checking Java, driver, and Testcontainers compatibility.

## 9. Connection configuration

`src/main/resources/application.yml`:

~~~yaml
spring:
  data:
    mongodb:
      uri: "${MONGODB_URI:mongodb://localhost:27017/catalog?maxPoolSize=30&serverSelectionTimeoutMS=3000&connectTimeoutMS=2000}"
      auto-index-creation: false

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

**YAML note:** you cannot reliably declare **two top-level `spring:` keys** in one YAML document. When creating the actual file, merge them like this:

~~~yaml
spring:
  data:
    mongodb:
      uri: "${MONGODB_URI:mongodb://localhost:27017/catalog?maxPoolSize=30&serverSelectionTimeoutMS=3000&connectTimeoutMS=2000}"
      auto-index-creation: false
  lifecycle:
    timeout-per-shutdown-phase: 20s

server:
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
~~~

Use the **second block** as `application.yml`. Real cluster hostnames and URIs must come from a secrets manager or environment configuration—never hardcode usernames or passwords in Git.

## 10. What do connection pool settings mean?

Example MongoDB URI:

~~~text
mongodb://localhost:27017/catalog
  ?maxPoolSize=30
  &serverSelectionTimeoutMS=3000
  &connectTimeoutMS=2000
~~~

Options:

- `maxPoolSize`: caps pooled connections per driver/server semantics.
- `serverSelectionTimeoutMS`: how long to wait for an eligible server.
- `connectTimeoutMS`: timeout for establishing a network connection.
- Other timeouts such as socket/read timeout, acquire wait, and operation deadlines should be configured for your driver version, topology, and SLOs.

**Pool size is not the application's total concurrency limit.** More HTTP threads can queue waiting on the pool, inflating tail latency. Never bump pool sizes into the thousands just to avoid waiting.

## 11. Starting with local MongoDB

For example, if your learning machine has Docker and permits running containers:

~~~bash
docker run --name catalog-mongo \
  -p 127.0.0.1:27017:27017 \
  -d mongo:7.0
~~~

This is a **single instance** for lab use; it lacks a full replica set, TLS/auth, or HA. Never expose this setup to the Internet. Production requires authentication, TLS, network restrictions, backups, and monitoring.

Start the application with Maven:

~~~bash
./mvnw spring-boot:run
~~~

If the project lacks a Maven Wrapper, run `mvn spring-boot:run`. These commands are not executed while authoring this guide; run them in your own lab environment.

## 12. Spring Boot entrypoint

`CatalogApplication.java`:

~~~java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
~~~

`@SpringBootApplication` enables package component scanning. Controllers, services, and configurations under `com.example.catalog` are managed by Spring.

## 13. Injecting `Clock` for testability

`TimeConfig.java`:

~~~java
package com.example.catalog;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfig {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

Avoid scattering `Instant.now()` across hundreds of methods when domain logic tests expirations or timestamps. An injected `Clock` can be swapped for `Clock.fixed(...)` in unit tests.

**`Clock` is not a source version.** In this lesson, the business version is incremented by atomic updates; timestamps serve auditing and display only.

## 14. Mapping the MongoDB document

`Product.java`:

~~~java
package com.example.catalog;

import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "products")
public record Product(
    @Id String sku,
    String name,
    long priceCents,
    long stock,
    long version,
    Instant createdAt,
    Instant updatedAt
) {}
~~~

A record maps to a document like:

~~~json
{
  "_id": "KB-101",
  "name": "Mechanical Keyboard",
  "priceCents": 1500000,
  "stock": 5,
  "version": 1,
  "createdAt": "2026-11-14T08:00:00Z",
  "updatedAt": "2026-11-14T08:00:00Z"
}
~~~

`Instant` values are mapped by the driver to BSON date/time representations via converters; the JSON values above are illustrative.

## 15. `_id` and uniqueness

MongoDB enforces `_id` uniqueness within a collection via its default index. Therefore:

~~~text
POST sku=KB-101 -> insert success
POST sku=KB-101 -> duplicate key conflict
~~~

Never do:

~~~text
if (!exists(sku)) insert(product)
~~~

and assume uniqueness is safe. Two concurrent requests can both observe `exists=false` before inserting. **Unique indexes and atomic inserts** are what enforce uniqueness.

## 16. Separating domain ID from display name

`sku` is a stable identifier, while `name` is a mutable attribute:

~~~text
sku = "KB-101"
name = "Mechanical Keyboard"
```

If a user renames the product, `_id` stays unchanged. Never use display names or unnormalized Unicode names as keys unless the business identity specifically requires it.

SKUs in this lab are restricted to ASCII uppercase so API keys remain unambiguous and URL-safe. Production systems may need an **immutable generated ID** separate from a mutable business SKU; in that case, enforce a separate unique index on SKU.

## 17. DTOs differ from stored documents

Why not accept `Product` directly over HTTP?

- A client could send `version=999`.
- A client could forge `createdAt`.
- A client could submit negative `stock`.
- New internal fields become mass-assignment targets.
- API validation rules differ from persisted storage shape.
- Responses should not expose internal fields by default.

Accept **request records** and return server-defined **response records**.

## 18. Product creation DTO

`CreateProductRequest.java`:

~~~java
package com.example.catalog;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
    @NotBlank
    @Size(min = 2, max = 40)
    @Pattern(regexp = "[A-Z0-9._-]+")
    String sku,

    @NotBlank
    @Size(max = 120)
    String name,

    @NotNull
    @PositiveOrZero
    Long priceCents,

    @NotNull
    @PositiveOrZero
    Long stock
) {}
~~~

Use boxed `Long` for numeric inputs so `@NotNull` catches **missing JSON fields**. With primitive `long`, some mappers default missing fields to `0`, erasing the distinction between “omitted” and “explicitly 0.”

## 19. Metadata update DTO

`UpdateProductRequest.java`:

~~~java
package com.example.catalog;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;

public record UpdateProductRequest(
    @NotBlank
    @Size(max = 120)
    String name,

    @NotNull
    @PositiveOrZero
    Long priceCents,

    @NotNull
    @Positive
    Long expectedVersion
) {}
~~~

Update **intentionally excludes `stock`** in this example. Stock mutates through its own domain command so updating name/price never overwrites a concurrent reservation.

## 20. Stock reservation DTO

`ReserveStockRequest.java`:

~~~java
package com.example.catalog;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

public record ReserveStockRequest(
    @NotNull @Positive Long quantity,
    @NotNull @Positive Long expectedVersion
) {}
~~~

Values with `quantity <= 0` are rejected by validation. Whether sufficient stock remains is verified **atomically at the database**, not solely in Java.

## 21. Response DTO

`ProductResponse.java`:

~~~java
package com.example.catalog;

import java.time.Instant;

public record ProductResponse(
    String sku,
    String name,
    long priceCents,
    long stock,
    long version,
    Instant createdAt,
    Instant updatedAt
) {
    public static ProductResponse from(Product product) {
        return new ProductResponse(
            product.sku(),
            product.name(),
            product.priceCents(),
            product.stock(),
            product.version(),
            product.createdAt(),
            product.updatedAt()
        );
    }
}
~~~

Responses do not let clients write `version` or `createdAt` as commands—they are server-observed values.

## 22. Cursor-paginated list DTO

`ProductPage.java`:

~~~java
package com.example.catalog;

import java.util.List;

public record ProductPage(
    List<ProductResponse> items,
    String nextCursor
) {}
~~~

In this lab, `nextCursor` is simply the last SKU on the page because queries sort by `_id`. In production, use **opaque, versioned, query-bound, signed cursors** to prevent tampering and protect tenant isolation.

## 23. Input validation is more than annotations

Bean Validation checks:

- `@NotBlank`.
- `@Size`.
- `@Pattern`.
- `@Positive` / `@PositiveOrZero`.
- `@NotNull`.

Yet the domain also needs:

- Format validation on path SKUs.
- Commercial upper bounds on `priceCents` if applicable.
- Valid currencies.
- Permission checks to edit the product.
- Tenant ownership checks.
- Verification that `expectedVersion` matches.
- `stock >= quantity` at write time.
- Anti-spam, rate limiting, and max payload size enforcement.

Validation annotations **do not replace authorization, unique indexes, or CAS**.

## 24. Three validation layers

~~~text
HTTP/DTO:
  shape, type, size, required fields

Application/domain:
  business rules, allowed states, authorization

Database:
  unique key, atomic compare-and-set, consistency
~~~

A request whose SKU passes regex validation can still belong to another tenant. A positive quantity can still exceed available stock. A valid-type version can still be stale. Each layer catches a distinct class of errors.

## 25. Normalizing data at the entry boundary

For `name`:

~~~java
String normalizedName = request.name().trim();
~~~

For SKU, this lesson **requires uppercase upfront** instead of silently lowercasing or uppercasing. That prevents clients from assuming `"kb-101"` and `"KB-101"` are distinct identities.

If you choose to canonicalize SKUs via `toUpperCase(Locale.ROOT)`, explicitly define collision and uniqueness semantics across all code paths, including imports, legacy data, and index constraints.

## 26. `@NotBlank` and whitespace

`@NotBlank` rejects empty or whitespace-only strings per validator rules. However, `@Size(max=120)` checks the **raw input string**, not the normalized name.

In production, decide:

- Trim whitespace?
- Collapse consecutive spaces?
- Normalize Unicode?
- Reject control characters?
- Enforce byte limits vs. code-point limits?
- Validate locale-specific formats?

Never disable validation just because users input Unicode—define the domain rules cleanly.

## 27. JSON numbers and `priceCents`

If a client sends:

~~~json
{"priceCents": 19.99}
~~~

while the DTO expects `Long`, HTTP deserialization rejects it or handles it per converter settings. **Never rely on silent rounding.** The API contract should demand integer minor units.

Example:

~~~json
{
  "sku": "KB-101",
  "name": "Mechanical Keyboard",
  "priceCents": 1500000,
  "stock": 5
}
~~~

If products support multiple currencies, use `Money(currency, minorUnits)` or explicit decimals—never apply a one-size-fits-all “cents” assumption across currencies.

## 28. Bounding input size

Defense layers:

- Cap `Content-Length`/body size at ingress.
- Cap server HTTP request size.
- Cap DTO field lengths.
- Cap Jackson nesting depth if needed.
- Respect MongoDB document size limits.
- Enforce rate and concurrency limits.
- Never dump entire request bodies into logs.

A single `@Size(max=120)` is powerless if a client uploads a 100 MiB body filled with extra nested fields that the parser allocates before validation runs.

## 29. NoSQL injection and query construction

Never accept raw queries from clients:

~~~text
POST /search
body: {"filter": {"$where": "..."}}
~~~

and forward them straight to database commands.

For REST CRUD:

- Accept only permitted scalar fields.
- Construct Mongo `Criteria` explicitly in code.
- Never interpolate user input into unchecked server-side JavaScript or regexes.
- Never expose arbitrary query operators or aggregation pipelines.
- Constrain query shapes and allowed sort fields.
- Authorize tenant and record scope.

Parameterization and type-safe builders shrink the injection surface; **authorization** is still required separately.

## 30. Time and version are two separate axes

`createdAt`/`updatedAt` serve auditing and display. `version` governs concurrency.

~~~text
t=10:00 API A reads version 1
t=10:01 API B updates to version 2
t=10:02 API A tries update expectedVersion=1
```

A must be rejected even if `updatedAt` happens to tie at millisecond precision or clocks drift. **Never use client timestamps as optimistic locks** when the database cannot enforce matching ordering.

---

## 31. Domain exceptions

`ApiExceptions.java` can define package-private classes:

~~~java
package com.example.catalog;

class BadRequestException extends RuntimeException {
    BadRequestException(String message) { super(message); }
}

class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String sku) {
        super("Product not found: " + sku);
    }
}

class ProductAlreadyExistsException extends RuntimeException {
    ProductAlreadyExistsException(String sku) {
        super("Product already exists: " + sku);
    }
}

class VersionConflictException extends RuntimeException {
    VersionConflictException() {
        super("Product was modified by another request");
    }
}

class InsufficientStockException extends RuntimeException {
    InsufficientStockException() {
        super("Insufficient stock");
    }
}
~~~

In production, avoid echoing raw user-supplied identifiers in error bodies or logs if they contain PII or if record existence is sensitive.

## 32. Service dependencies and resources

`ProductService.java` starts with:

~~~java
package com.example.catalog;

import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.regex.Pattern;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private static final Pattern SKU =
        Pattern.compile("[A-Z0-9._-]{2,40}");

    private final MongoTemplate mongo;
    private final Clock clock;

    public ProductService(MongoTemplate mongo, Clock clock) {
        this.mongo = mongo;
        this.clock = clock;
    }

    // Methods in the following sections belong inside this class.
}
~~~

The methods below **belong inside `ProductService`**, not as separate duplicate public classes. Spring creates and injects a context-managed `MongoTemplate`; never instantiate a new `MongoClient` per method call.

## 33. Validating SKU from path and query parameters

Method in `ProductService`:

~~~java
private String requireSku(String sku) {
    if (sku == null || !SKU.matcher(sku).matches()) {
        throw new BadRequestException("Invalid SKU");
    }
    return sku;
}
~~~

This rule matches the creation DTO. Because there is no `toUpperCase()`, URLs with lowercase characters are intentionally rejected.

If products are scoped per tenant, `requireSku` validates only syntax, **not authorization**; queries must also filter by `tenantId` from the security context.

## 34. Create: `insert` instead of check-then-insert

Method in `ProductService`:

~~~java
public ProductResponse create(CreateProductRequest request) {
    String sku = requireSku(request.sku());
    String name = request.name().trim();

    Instant now = clock.instant();
    Product product = new Product(
        sku,
        name,
        request.priceCents(),
        request.stock(),
        1L,
        now,
        now
    );

    try {
        return ProductResponse.from(mongo.insert(product));
    } catch (DuplicateKeyException duplicate) {
        throw new ProductAlreadyExistsException(sku);
    }
}
~~~

Values from `request` are assumed to have passed `@Valid` at the HTTP boundary. If the service is also invoked by batch jobs or message consumers, **validate at those boundaries too** or use self-validating domain types rather than relying solely on the controller.

## 35. Why is `insert` right instead of `save` for creation?

`save` typically carries **insert-or-replace/upsert** semantics depending on mapping and ID presence. If a client attempts to create an existing SKU, `save` lacks unique-create protection and can silently overwrite.

`insert` expresses intent: **the record must not exist yet**. Unique `_id` enforces this even under two simultaneous requests.

In production, duplicate-error responses should avoid leaking existence information on endpoints where resource enumeration is disallowed.

## 36. Reading a single document

Method in `ProductService`:

~~~java
public ProductResponse get(String rawSku) {
    String sku = requireSku(rawSku);

    Product product = mongo.findById(sku, Product.class);
    if (product == null) {
        throw new ProductNotFoundException(sku);
    }
    return ProductResponse.from(product);
}
~~~

A point lookup by `_id` uses the built-in index and avoids unbounded scans. Still, reads against a MongoDB cluster obey read preference and read concern—**never assume global linearizable reads** across every failover configuration.

## 37. Read consistency must never be guessed

If writes go to the primary and application reads hit secondaries:

~~~text
PUT returns success
GET from secondary immediately returns older version
```

that behavior matches eventual secondary reads. If your domain needs read-your-writes or strong reads, configure matching read concern, routing, and session contracts and test them against driver semantics.

A local `create -> get` unit test on a single MongoDB node **does not prove** consistent reads on a multi-region or multi-replica deployment.

## 38. Conditional update by version

Method in `ProductService`:

~~~java
public ProductResponse update(
        String rawSku, UpdateProductRequest request) {

    String sku = requireSku(rawSku);

    Query query = Query.query(
        Criteria.where("_id").is(sku)
            .and("version").is(request.expectedVersion())
    );

    Update update = new Update()
        .set("name", request.name().trim())
        .set("priceCents", request.priceCents())
        .set("updatedAt", clock.instant())
        .inc("version", 1L);

    Product changed = mongo.findAndModify(
        query,
        update,
        FindAndModifyOptions.options().returnNew(true),
        Product.class
    );

    if (changed == null) {
        failNotFoundOrConflict(sku);
    }
    return ProductResponse.from(changed);
}
~~~

`findAndModify` checks the query predicate and applies the mutation as **one atomic document operation** per MongoDB semantics. Because the query matches `_id` and `version`, two concurrent writers supplying the same `expectedVersion` cannot both advance the version on the authoritative document.

## 39. Explaining update failures

Helper:

~~~java
private void failNotFoundOrConflict(String sku) {
    if (mongo.findById(sku, Product.class) == null) {
        throw new ProductNotFoundException(sku);
    }
    throw new VersionConflictException();
}
~~~

**Race warning on error classification:** re-reading to distinguish `NOT_FOUND` from `VERSION_CONFLICT` is a **post-failure observation**, not an atomic snapshot at failure time. The document could be deleted or recreated between the two calls; thus HTTP status classification reflects the re-read state, while **update safety** remains guaranteed by the atomic write predicate.

If exact failure classification is mandatory, design a corresponding API, transaction, or version-response protocol.

## 40. Why not update with read → modify → save?

Broken under concurrent writes:

~~~java
Product old = mongo.findById(sku, Product.class);
Product changed = new Product(
    old.sku(), newName, newPrice, old.stock(),
    old.version() + 1, old.createdAt(), clock.instant()
);
mongo.save(changed);
~~~

Two clients both read `version=5`, then each calls `save` and overwrites the other's change unless guarded by optimistic locking. Spring Data MongoDB `@Version` provides optimistic locking when properly configured, whereas **this lesson explicitly uses manual CAS** with `findAndModify`; never mix auto-managed `@Version` with manual `$inc` without verifying semantics.

## 41. Stock reservation must be checked inside the database

Business precondition:

\[
quantity>0,\qquad stock_{\text{before}}\ge quantity
\]

If Java reads `stock`, subtracts, and calls `save`, two buyers can both observe one item left and both succeed. Therefore, reservation uses **one atomic conditional mutation**.

Method in `ProductService`:

~~~java
public ProductResponse reserve(
        String rawSku, ReserveStockRequest request) {

    String sku = requireSku(rawSku);

    Query query = Query.query(
        Criteria.where("_id").is(sku)
            .and("version").is(request.expectedVersion())
            .and("stock").gte(request.quantity())
    );

    Update update = new Update()
        .inc("stock", -request.quantity())
        .inc("version", 1L)
        .set("updatedAt", clock.instant());

    Product changed = mongo.findAndModify(
        query,
        update,
        FindAndModifyOptions.options().returnNew(true),
        Product.class
    );

    if (changed == null) {
        failReservation(sku, request);
    }
    return ProductResponse.from(changed);
}
~~~

`quantity` is a boxed `Long` validated with `@NotNull @Positive` at the controller; unary minus unboxes to `long`. Ensure every caller passes validated DTOs—if message consumers or batch jobs call this directly, add domain-layer validation.

## 42. Classifying reservation failures

Helper in `ProductService`:

~~~java
private void failReservation(
        String sku, ReserveStockRequest request) {

    Product current = mongo.findById(sku, Product.class);
    if (current == null) {
        throw new ProductNotFoundException(sku);
    }
    if (current.version() != request.expectedVersion()) {
        throw new VersionConflictException();
    }
    if (current.stock() < request.quantity()) {
        throw new InsufficientStockException();
    }

    // State changed after the failed atomic condition, or
    // an unexpected observation: do not assume success.
    throw new VersionConflictException();
}
~~~

Re-reading to classify errors is **best-effort diagnostic**; state can still change between the failed condition and the re-read. Oversell prevention relies on `stock >= qty` enforced by MongoDB **inside the update itself**.

## 43. Two requests competing for the last unit

Initial state:

~~~json
{"_id":"KB-101","stock":1,"version":7}
~~~

Two clients send:

~~~text
A: reserve quantity=1 expectedVersion=7
B: reserve quantity=1 expectedVersion=7
~~~

With atomic conditional writes on one source document:

- At most one request matches version 7 and `stock >= 1`.
- Winning request: `stock=0`, `version=8`.
- Losing request fails to match version 7 and returns a conflict.
- Stock never goes negative.

This holds not via Java `synchronized`—the service may span 20 pods—but because the **database is the atomic enforcement point**.

## 44. Reserve is not automatically idempotent on timeouts

Scenario:

~~~text
Client reserve v7 -> MongoDB commits v8
HTTP response lost
Client retries reserve v7
~~~

The retry receives 409 because version is now 8. **A 409 does not prove the first attempt failed.**

For real reservations and payments, introduce a **stable operation ID** and an inbox/ledger updated atomically with stock within a supported boundary, or a reconciliation workflow. This lab uses `expectedVersion` to teach CAS; never deploy it raw as an exactly-once double-charge/reservation guard in production.

## 45. Conditional delete by `expectedVersion`

Method in `ProductService`:

~~~java
public void delete(String rawSku, long expectedVersion) {
    String sku = requireSku(rawSku);
    if (expectedVersion <= 0) {
        throw new BadRequestException(
            "expectedVersion must be positive"
        );
    }

    Query query = Query.query(
        Criteria.where("_id").is(sku)
            .and("version").is(expectedVersion)
    );

    Product removed = mongo.findAndRemove(
        query,
        Product.class
    );

    if (removed == null) {
        failNotFoundOrConflict(sku);
    }
}
~~~

`findAndRemove` guards deletion with the version predicate. If another request modified the record, the stale delete will not wipe the newer state.

**Limitation:** this lesson performs a hard delete; systems with CDC, backfills, or privacy/lifecycle rules typically require tombstones, generations, or outbox records so historical events never resurrect deleted records.

## 46. Is `DELETE` idempotent or not?

HTTP `DELETE` is designed for **idempotent effect**, meaning repeating it causes no additional side effect beyond deletion, even though HTTP status codes may vary.

In the lab API:

~~~text
First DELETE -> 204
Second DELETE -> 404
~~~

This fits HTTP idempotency for **final resource state**, yet it is not a business **idempotency key** for external side effects. If deletion triggers emails, billing events, or background jobs, add explicit deduplication.

## 47. Pitfall when deleting and recreating the same SKU

History:

~~~text
Create SKU K -> version 1
Update K -> version 2
Delete K v2
Recreate K -> version 1
Old update expectedVersion=1 arrives
~~~

The stale update can match the newly created record with the same SKU and version 1. This is **ABA / generation reuse**.

Production options:

- Assign a new immutable entity ID for each lifetime.
- Disallow SKU reuse.
- Include a monotonic `generation`/epoch in the predicate.
- Retain a tombstone whose version increments across lifetimes.
- Bind event identities to aggregate generations.

This lab simplifies lifecycle rules to focus on CRUD; systems with long-lived retries must resolve ABA before production.

## 48. Lists must be bounded

A controller returning:

~~~java
return mongo.findAll(Product.class);
~~~

is dangerous on a collection with tens of millions of documents:

- Massive heap usage.
- Severe GC pressure.
- Oversized HTTP responses.
- Connection and client timeouts.
- Cache eviction storms.
- Full collection scans.
- Easy DoS attack surface.

APIs must cap result counts and constrain query shapes. This lesson restricts `limit` to **1–100**.

## 49. Keyset pagination by SKU

Method in `ProductService`:

~~~java
public ProductPage list(String after, int limit) {
    if (limit < 1 || limit > 100) {
        throw new BadRequestException(
            "limit must be between 1 and 100"
        );
    }

    Query query = new Query();
    if (after != null) {
        query.addCriteria(
            Criteria.where("_id").gt(requireSku(after))
        );
    }

    query.with(Sort.by(Sort.Direction.ASC, "_id"));
    query.limit(limit + 1);

    List<Product> page = mongo.find(query, Product.class);
    boolean hasMore = page.size() > limit;

    List<ProductResponse> items = page.stream()
        .limit(limit)
        .map(ProductResponse::from)
        .toList();

    String nextCursor = hasMore
        ? page.get(limit - 1).sku()
        : null;

    return new ProductPage(items, nextCursor);
}
~~~

Fetching `limit+1` checks whether another page exists. `_id` is indexed and provides stable ordering. This is **keyset pagination**, avoiding expensive deep `skip` offsets.

## 50. Pagination under concurrent mutations

Keyset scan semantics:

~~~text
Page 1: keys <= K100
Page 2: keys > K100
~~~

If a new document is inserted with key `< K100` between page reads, the user **will not see it** during the current traversal. Thus:

- This lab does not promise a collection-wide consistent snapshot.
- Accurate exports/backfills require snapshots plus CDC.
- UI listings typically accept live/eventual pagination contracts.
- Production cursors should bind query filters, sorts, tenant ID, and schema version.
- Raw SKU cursors in a demo can be tampered with; enforce authorization server-side.

## 51. Never use large `skip` offsets casually

Example:

~~~javascript
db.products.find().sort({_id: 1}).skip(2000000).limit(20)
~~~

forces the engine to walk past millions of records before returning 20, while concurrent inserts/deletes shift pages.

Indexed keyset `_id > after` works well for **forward pagination**. If sorting by `price`, index a total order `(price,sku)` and store both tie-breaker fields in the cursor—never replace `skip` with `price > lastPrice` when multiple items share the same price.

## 52. Building the REST controller

`ProductController.java`:

~~~java
package com.example.catalog;

import java.net.URI;

import jakarta.validation.Valid;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/products")
public class ProductController {
    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<ProductResponse> create(
            @Valid @RequestBody CreateProductRequest body) {

        ProductResponse created = service.create(body);

        return ResponseEntity
            .created(URI.create(
                "/api/v1/products/" + created.sku()
            ))
            .body(created);
    }

    @GetMapping("/{sku}")
    public ProductResponse get(@PathVariable String sku) {
        return service.get(sku);
    }

    @GetMapping
    public ProductPage list(
            @RequestParam(required = false) String after,
            @RequestParam(defaultValue = "25") int limit) {
        return service.list(after, limit);
    }

    @PutMapping("/{sku}")
    public ProductResponse update(
            @PathVariable String sku,
            @Valid @RequestBody UpdateProductRequest body) {
        return service.update(sku, body);
    }

    @PostMapping("/{sku}/reservations")
    public ProductResponse reserve(
            @PathVariable String sku,
            @Valid @RequestBody ReserveStockRequest body) {
        return service.reserve(sku, body);
    }

    @DeleteMapping("/{sku}")
    public ResponseEntity<Void> delete(
            @PathVariable String sku,
            @RequestParam long expectedVersion) {
        service.delete(sku, expectedVersion);
        return ResponseEntity.noContent().build();
    }
}
~~~

The controller never touches `MongoTemplate` directly. All routes and payloads flow through the service, which enforces domain rules and CAS. Once authentication is added, derive tenant identity from a **trusted principal/claim**, never from an untrusted request body field.

## 53. HTTP status codes by cause

| Case | HTTP | Meaning |
|---|---|---|
| Product created | `201 Created` | Includes `Location` header |
| Product read/updated | `200 OK` | Returns DTO |
| Delete succeeded | `204 No Content` | Empty body |
| Invalid JSON/field/limit | `400 Bad Request` | Client must fix request |
| SKU not found | `404 Not Found` | Resource absent |
| Duplicate SKU | `409 Conflict` | Key already exists |
| Stale expected version | `409 Conflict` | Re-read before retrying |
| Quantity exceeds stock | `422 Unprocessable Entity` | Business rule violated |
| Backend unavailable | `503 Service Unavailable` | Retry cautiously; reconcile ambiguous writes |
| Unexpected app error | `500 Internal Server Error` | Never leak stack traces |

HTTP status mappings are a **designed API contract**, not universal laws for all NoSQL APIs. Another system might map `422` to `409`; document the contract and align client code accordingly.

## 54. `ProblemDetail` for structured errors

Spring Framework supports `ProblemDetail` for RFC 7807/9457-style error responses depending on configuration and version.

Example:

~~~json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "Product was modified by another request",
  "code": "VERSION_CONFLICT"
}
~~~

Clients can branch on a stable `code` rather than parsing English strings. Never include database stack traces or connection URIs in `detail`.

## 55. Global exception handler

`ApiExceptionHandler.java`:

~~~java
package com.example.catalog;

import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class ApiExceptionHandler {

    private ResponseEntity<ProblemDetail> error(
            HttpStatus status, String code, String message) {

        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, message);
        body.setTitle(status.getReasonPhrase());
        body.setProperty("code", code);
        return ResponseEntity.status(status).body(body);
    }

    @ExceptionHandler({
        BadRequestException.class,
        MethodArgumentNotValidException.class,
        HttpMessageNotReadableException.class
    })
    public ResponseEntity<ProblemDetail> badRequest(Exception ex) {
        return error(
            HttpStatus.BAD_REQUEST, "INVALID_REQUEST",
            "Request parameters or body are invalid"
        );
    }

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound(Exception ex) {
        return error(
            HttpStatus.NOT_FOUND, "NOT_FOUND",
            "Product not found"
        );
    }

    @ExceptionHandler(ProductAlreadyExistsException.class)
    public ResponseEntity<ProblemDetail> duplicate(Exception ex) {
        return error(
            HttpStatus.CONFLICT, "DUPLICATE_PRODUCT",
            "Product already exists"
        );
    }

    @ExceptionHandler(VersionConflictException.class)
    public ResponseEntity<ProblemDetail> version(Exception ex) {
        return error(
            HttpStatus.CONFLICT, "VERSION_CONFLICT",
            "Product version is no longer current"
        );
    }

    @ExceptionHandler(InsufficientStockException.class)
    public ResponseEntity<ProblemDetail> stock(Exception ex) {
        return error(
            HttpStatus.UNPROCESSABLE_ENTITY, "INSUFFICIENT_STOCK",
            "Not enough stock for reservation"
        );
    }

    @ExceptionHandler(DataAccessResourceFailureException.class)
    public ResponseEntity<ProblemDetail> unavailable(Exception ex) {
        return error(
            HttpStatus.SERVICE_UNAVAILABLE, "DATABASE_UNAVAILABLE",
            "Data store is temporarily unavailable"
        );
    }
}
~~~

This handler maps **the explicitly listed exceptions**. In production, add a generic 500 fallback, `DuplicateKeyException` handlers for any other paths, timeout translations, request-binding errors, and correlation ID logging. Never map every `RuntimeException` to 503—an application bug is not database unavailability.

## 56. Boundaries of `@Valid`

When receiving a request:

~~~java
public ProductResponse update(
    @PathVariable String sku,
    @Valid @RequestBody UpdateProductRequest body) {
    return service.update(sku, body);
}
~~~

Spring MVC runs Jakarta Bean Validation on the DTO body. However, it:

- Does not validate requests arriving from Kafka or scheduled jobs.
- Does not replace validating the path `sku`.
- Does not check current database versions.
- Does not enforce tenant authorization.
- Does not validate nested DTOs unless cascaded properly.
- Does not bound database query execution time.

Never mistake `@Valid` for a “complete input shield.”

## 57. Distinguishing 400 errors from 409 errors

Examples:

~~~text
name=""                 -> 400: syntactically/domain-invalid input
expectedVersion=-1      -> 400: invalid precondition value
expectedVersion=4 but DB v5 -> 409: valid input, stale state
SKU exists on create    -> 409: uniqueness conflict
stock=1, quantity=2     -> 422: business capacity
~~~

When a client receives 409, it typically re-reads current state, resolves/merges conflicts, or notifies the user rather than endlessly retrying the stale payload.

## 58. Demo: creating a product with `curl`

~~~bash
curl -i -X POST http://localhost:8080/api/v1/products \
  -H 'Content-Type: application/json' \
  -d '{
    "sku": "KB-101",
    "name": "Mechanical Keyboard",
    "priceCents": 1500000,
    "stock": 5
  }'
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/products/KB-101
Content-Type: application/json

{"sku":"KB-101","name":"Mechanical Keyboard","priceCents":1500000,"stock":5,"version":1,"createdAt":"...","updatedAt":"..."}
~~~

The `...` timestamps are illustrative placeholders, not valid JSON timestamps for parsing; real responses return ISO timestamps serialized by the converter.

## 59. Demo: reading a product

~~~bash
curl -i http://localhost:8080/api/v1/products/KB-101
~~~

A 200 response returns `version=1`. Clients use this version for subsequent updates or deletes when optimistic concurrency is required.

## 60. Demo: pagination

~~~bash
curl -i 'http://localhost:8080/api/v1/products?limit=2'
~~~

Response:

~~~json
{
  "items": [
    {"sku":"KB-101","name":"Mechanical Keyboard","priceCents":1500000,"stock":5,"version":1,"createdAt":"2026-11-14T08:00:00Z","updatedAt":"2026-11-14T08:00:00Z"},
    {"sku":"KB-102","name":"Mouse","priceCents":600000,"stock":10,"version":1,"createdAt":"2026-11-14T08:01:00Z","updatedAt":"2026-11-14T08:01:00Z"}
  ],
  "nextCursor": "KB-102"
}
~~~

`KB-102` assumes at least three products exist in the collection. If only two exist, `nextCursor` is `null`.

## 61. Demo: updating metadata

The client just read version 1:

~~~bash
curl -i -X PUT http://localhost:8080/api/v1/products/KB-101 \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Mechanical Keyboard v2",
    "priceCents": 1400000,
    "expectedVersion": 1
  }'
~~~

If successful, the response carries version 2. Re-sending the exact same request afterward returns 409 because `expectedVersion=1` is stale—**that is state protection working as designed**, not a random MongoDB error.

## 62. Demo: reserving stock

With current version 2 and stock 5:

~~~bash
curl -i -X POST \
  http://localhost:8080/api/v1/products/KB-101/reservations \
  -H 'Content-Type: application/json' \
  -d '{
    "quantity": 2,
    "expectedVersion": 2
  }'
~~~

Success response: `stock=3`, `version=3`. A request reserving 4 with `expectedVersion=3` returns `422` without dropping stock to `-1`.

## 63. Demo: conditional delete

~~~bash
curl -i -X DELETE \
  'http://localhost:8080/api/v1/products/KB-101?expectedVersion=3'
~~~

If the product is still at version 3, the response is 204. If another request already advanced it to version 4, the response is 409. A `GET` after deletion returns 404.

## 64. Demo: validation failures

Cases:

~~~json
{"sku":"kb-101","name":"A","priceCents":100,"stock":5}
~~~

Lowercase SKU: 400.

~~~json
{"sku":"KB-101","name":" ","priceCents":100,"stock":5}
~~~

Blank name: 400.

~~~json
{"sku":"KB-101","name":"A","priceCents":-5,"stock":5}
~~~

Negative price: 400.

~~~json
{"sku":"KB-101","name":"A","priceCents":100}
~~~

Missing `stock`: 400. Boxed `Long` + `@NotNull` ensures an omitted field never silently defaults to stock 0.

---

## 65. Resource lifecycle: resources to manage

A single CRUD request simultaneously touches:

~~~text
HTTP connection
Servlet/request thread
JSON parser and in-memory objects
MongoDB driver connection pool
MongoDB server cursor or operation
Database CPU, disk I/O and page cache
Application heap/GC
Metrics/tracing/log buffers
~~~

Holding any resource too long can collapse the service under queuing and timeouts even if individual operations are functionally correct. Good engineering inspects **resource paths and hold durations** from HTTP down to storage.

## 66. `MongoClient` must be reused

Spring Boot creates and manages the MongoDB driver client within the application context and injects `MongoTemplate` into services.

Never write:

~~~java
public Product find(String sku) {
    MongoClient c = MongoClients.create(uri);
    // find...
    // forget close
}
~~~

inside an HTTP request handler. Each `MongoClient` spawns its own pools, sockets, and background threads, causing heavy overhead and leaks.

Rules:

- Reuse the **singleton Spring-managed `MongoClient`/`MongoTemplate`**.
- Never close the shared bean after each request.
- When a standalone CLI **owns** a client, close it at the end of its scope.
- At application shutdown, let the lifecycle manager close pools.

## 67. Pool size is not a total concurrency limit

A URI:

~~~text
mongodb://localhost:27017/catalog?maxPoolSize=30
~~~

caps pooled connections per driver semantics, yet more than 30 HTTP requests can arrive concurrently and wait on connections.

With 20 application pods × 30 connections per server, candidate connections per server reach ~600 before counting monitoring, extra pools, or topology overhead. That multiplication is a simple planning estimate—**not a guarantee that connections stay strictly at 600**.

Monitor **server connections, client pool checkout wait, app queues, thread counts, and p99**, not `maxPoolSize` alone.

## 68. Timeouts have different meanings

| Timeout | When it triggers | Where to investigate |
|---|---|---|
| Connect | Opening TCP/TLS connection | Endpoint / network |
| Server selection | Selecting an eligible server | Topology / replica failure |
| Pool checkout | Waiting for an available pooled connection | Saturation / pool exhaustion |
| Socket/read | Waiting for network response | Server latency or network |
| Command max time | Server execution budget | Query / scan / locks |
| HTTP client | Client waiting on API | Possible lost ACK |
| Request deadline | Total budget the service may spend | Retry / cancellation budget |

**An HTTP timeout does not prove the mutation failed to commit.** When the outcome is unknown, reconcile using a business operation ID, version, or equivalent mechanism.

## 69. Deadline budgets

An **illustrative** 2,000 ms request budget might allocate:

~~~text
HTTP/network:                   250 ms
Validation + mapping:            50 ms
DB pool wait + operation:      1,400 ms
Serialize/log/response:         100 ms
Contingency:                    200 ms
~~~

These numbers are not universal standards. The point is the **total budget**: you cannot let an SDK run three 2-second retries inside an API with a 2-second overall deadline and expect clean outcomes.

## 70. Pool exhaustion

A failure cascade:

~~~text
1000 servlet threads
30 pooled DB connections
slow query holds connections
-> hundreds of threads wait
-> API p99 grows
-> clients retry
-> even more waiting
~~~

Mitigations:

- Optimize indexes and queries.
- Size pools against DB capacity and pod counts.
- Bound pool acquisition wait timeouts.
- Cap concurrent in-flight DB operations.
- Bound queue capacities.
- Enforce admission control and load shedding.
- Rate-limit by route and tenant.
- Isolate background scans from latency-critical traffic.
- Use circuit breakers with idempotent retry policies.

**Increasing pool size indefinitely cannot speed up a database** whose CPU or disk I/O is already saturated.

## 71. Standalone `MongoCursor` with try-with-resources

A standalone export CLI without a Spring-managed client:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

public class ExportProducts {
    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("MONGODB_URI required");
        }

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase db = client.getDatabase("catalog");

            try (MongoCursor<Document> cursor = db
                    .getCollection("products")
                    .find()
                    .batchSize(200)
                    .iterator()) {

                while (cursor.hasNext()) {
                    Document item = cursor.next();
                    // Handle one item; do not collect all to a list.
                }
            }
        }
    }
}
~~~

`MongoClient` closes only when the **owning CLI process** finishes; `MongoCursor` closes immediately when leaving scope, even on exceptions. Never copy `MongoClients.create()` into controller methods.

## 72. Never load an entire collection into the heap

Avoid:

~~~java
List<Document> all =
    collection.find().into(new ArrayList<>());
~~~

on collections with millions of documents. Risks:

- OutOfMemoryError (OOM).
- Long GC pauses.
- Unbounded HTTP responses.
- Disk I/O and cache pressure.
- Long-lived open MongoDB cursors.
- Request timeouts and retry storms.

Serve API reads with bounded pagination. Run exports/backfills using cursors or key-range scans with bounded batches, durable checkpoints, and rate limits.

## 73. Page size is not a byte limit

Returning 100 documents × 1 MiB each is huge even with `limit=100`. Add:

- Maximum document and field lengths.
- Query projections returning only needed fields.
- Maximum response byte limits where appropriate.
- Bounded array and nested-object depth.
- Compression and CPU budgets.
- Streaming for large exports.
- Rate limiting.
- Memory monitoring.

The demo `Product` has few fields, yet these resource-control habits become vital as models grow.

## 74. Different kinds of leaks

| Resource | Risk |
|---|---|
| MongoDB connection/client | Creating clients per request; pool explosion |
| Mongo cursor | Failing to close on early exit |
| Client session | Failing to end on error/abort |
| Stream subscription | Failing to cancel on shutdown |
| Executor | Threads/tasks never shut down |
| HTTP response stream | Failing to close/cancel |
| In-memory queue | Unbounded waits holding large payloads |
| File export | Unclosed output streams or missing cleanup |

Whoever owns a resource must close it via `try-with-resources` or the corresponding framework lifecycle hook.

## 75. Multi-document transactions and `ClientSession`

When mutating multiple documents atomically within MongoDB's supported topology, transactions and sessions may be warranted. Weigh:

- Replica set / sharded cluster support.
- Transaction timeouts.
- Driver retry and commit ambiguity.
- Cross-document read/write concerns.
- Session lifecycles.
- Lock/concurrency conflicts.
- Extra network round trips.
- Never place external email or payment calls inside the atomic boundary.

**Single-document Product CRUD does not need multi-document transactions.** Introduce transactions only when an invariant spans multiple documents.

## 76. Reactive APIs do not replace resource bounds

Adopting WebFlux and reactive MongoDB drivers reduces blocked threads and supports backpressure, yet it:

- Gives the database no extra CPU or I/O.
- Fixes zero full-collection scans.
- Provides no automatic strong consistency.
- Still requires cancelling subscriptions.
- Still requires bounding in-flight writes.
- Still encounters timeouts and unknown commits.

Never swap programming paradigms instead of fixing the real bottleneck.

## 77. HTTP CRUD must never act as an arbitrary query engine

Never expose an endpoint accepting:

~~~json
{
  "collection": "products",
  "filter": {"$where": "..."},
  "sort": {"someUserField": -1},
  "limit": 999999
}
~~~

and passing it straight to the driver. That creates severe security and resource hazards.

This lesson locks down:

- Target collection.
- Query predicate by SKU.
- Sort by `_id`.
- Maximum page size.
- Projection and response schema.
- Atomic conditions for updates and deletes.

When adding filters later, allowlist fields/operators and enforce index-backed bounds.

## 78. Graceful shutdown

During deploys or scale-downs:

1. Stop admitting new requests.
2. Complete or cancel in-flight operations within deadline.
3. Never blindly retry writes with unknown commit outcomes.
4. Stop background consumers at durable checkpoints.
5. Flush metrics and logs cleanly.
6. Close driver pools on shutdown.
7. Keep readiness and health probes aligned with lifecycle state.

`server.shutdown: graceful` is just one small piece—it **does not automatically provide exactly-once semantics** if a process dies right after MongoDB commits.

## 79. Autoscaling can multiply database pressure

Scaling from 5 pods to 30 pods with `maxPoolSize=30` sharply raises candidate connection ceilings.

Track:

\[
C_{\text{possible}}\approx pods\times poolPerPod
\]

Beyond connection counts, control:

- Request rate and concurrency hitting the DB.
- Hot partitions.
- Replica lag.
- Query p99.
- Storage CPU/I/O.
- Cost.
- SDK retries.
- Application GC.

Never let low API CPU autoscale pods into overwhelming MongoDB.

## 80. Workload prioritization

A policy:

~~~text
Critical: authorization and stock reservation
Normal: point reads and metadata updates
Bounded: catalog list queries
Background: indexing, reports and bulk exports
~~~

Enforce via resource budgets, priority queues, concurrency caps, and monitoring. **Background jobs must have pause/kill switches** so critical traffic stays within SLO.

---

## 81. Logging enough to trace without leaking data

Safe to log:

~~~text
requestId
operation=product.update
skuHash / maskedSku
result=VERSION_CONFLICT
durationMs
attemptCount
dbErrorClass
```

Never log:

- MongoDB URIs containing credentials.
- Tokens or JWTs.
- Full request bodies containing PII.
- Raw stack traces returned to HTTP clients.
- Unbounded error payloads.
- Plaintext secrets.
- Sensitive query strings inside metric labels.

In this demo, SKUs are not personal data; as systems expand across tenants and PII, implement proper log classification and redaction.

## 82. Correlation IDs and tracing

A request flows through:

~~~text
Ingress -> Controller -> Service -> Mongo Driver -> Database
~~~

Propagate `traceId`/`requestId` end to end and measure:

- End-to-end HTTP duration.
- Database command duration.
- Retry counts.
- Pool checkout wait time.
- Server selection failures.
- Query types.
- Conflict rates.

When using OpenTelemetry or Micrometer, keep bodies and secrets out of span attributes and avoid high-cardinality labels.

## 83. Actuator health endpoints need access control

Settings like `management.endpoints.web.exposure.include: "health,info"` expose operational endpoints depending on configuration and dependencies.

Production requires:

- Restricting management endpoints via network and security policies.
- Hiding topology details and credentials from health responses.
- Separating readiness from liveness.
- Avoiding heavy DB probes that overload the database.
- Never relying solely on health checks to prove business correctness.

An aggressive liveness probe that fails during brief DB slowness can kill all pods and trigger a reconnection storm.

## 84. Readiness vs. liveness

**Liveness:** is the process wedged and in need of a restart?

**Readiness:** should the process accept new incoming traffic?

When MongoDB is temporarily unavailable:

- Readiness may transition to `NOT_READY` per policy to shed traffic.
- Liveness should not fail immediately, because restarting pods will not fix a DB outage.
- Clients need backoff to avoid thundering herds.
- Alerts and incidents need specific diagnostics, not just “unhealthy.”

Depending on architecture, avoid continuous DB checks inside the liveness path.

## 85. Metrics to capture

| Metric | Why |
|---|---|
| HTTP p95/p99 by route | User-facing SLO |
| Create/update/delete success rates | Business health |
| Validation error rate | Client bugs or abuse signals |
| Version conflict rate | Contention or stale clients |
| Insufficient stock rate | Business demand behavior |
| MongoDB command latency | Database bottlenecks |
| Pool checkout wait/timeouts | Pool exhaustion |
| Open connections per pod/server | Resource capacity |
| Read/write ops/s | Capacity and cost |
| Cursor/list page size & bytes | Resource abuse |
| GC pauses and heap usage | Memory pressure |
| DB replication lag | Read freshness and failover |
| Retry attempts and unknown writes | Ambiguous outcomes |
| Rate-limit rejections | Admission control |
| Error code counts | Stable incident classification |

Never put raw SKUs or `customerId` values into metric labels when cardinality is high. Put detailed breakdowns into structured logs governed by retention and PII policies.

## 86. Measuring p99 correctly

Never average per-pod p99 values and call the result service-wide p99. Aggregate histogram bucket counts across pods and compute quantiles over the same time window and route.

Measure:

- p50/p95/p99.
- Successful throughput.
- Error and timeout rates.
- Database pool wait time.
- Traffic mix.
- Peak windows.
- Deployment version.

Higher throughput paired with a 20% error rate is not a system improvement.

## 87. Circuit breakers and retries

A circuit breaker stops hammering an unhealthy MongoDB deployment. However:

- Never discard accepted writes with unknown outcomes.
- Never retry non-idempotent mutations endlessly.
- Enforce retry budgets with exponential backoff and jitter.
- Distinguish duplicate keys and version conflicts from transient errors.
- Never fall back from an authoritative write to a stale cache.
- Never report success simply because a circuit is open.

Especially for stock reservations and payments, **retries must pair with operation IDs and reconciliation** to guarantee single business effects.

## 88. Idempotency extension: operation IDs

A production API might accept:

~~~http
Idempotency-Key: reserve-tenantA-KB101-order42
~~~

The server must **bind the key to tenant, operation type, resource, payload fingerprint, and retention**. A ledger records outcomes for retries of the same intent.

If the ledger lives outside the Product document, enforce **atomicity between stock deduction and the operation record** using a transaction or adjust the data model so both share one atomic boundary. Two separate writes are insufficient: crashing between them causes double reservations on retry.

## 89. Storing reservations inside one aggregate

An alternative design:

~~~json
{
  "_id": "KB-101",
  "stock": 10,
  "version": 8,
  "recentOperations": {
    "reserve-42": {"qty": 2, "result": "APPLIED"}
  }
}
~~~

This executes atomically on one document to prevent duplicate effects within a bounded horizon. However, storing unbounded operation IDs in one document inflates size, contention, and risks hitting BSON limits; you must manage retention, pruning, and replay windows explicitly. **This is a design tradeoff to evaluate**, not a trivial “just add a Map.”

## 90. Product metadata vs. inventory ledger

In this demo, stock is a scalar on `Product`. Real commerce systems often need:

- Per-warehouse inventory.
- Reservation expirations.
- Reservation commit/cancel transitions.
- Returns.
- Audit history.
- Inventory adjustments.
- Zero oversell across stores.
- Cross-region consistency.
- Order and payment coordination.

When complexity grows, model a dedicated **Inventory aggregate/ledger** and keep product catalog metadata separate rather than stuffing everything into basic CRUD.

## 91. Avoid calling `save` for every mutation

Spring Data's `save` is convenient for simple CRUD, yet you must understand:

- Create vs. upsert semantics.
- Versioning annotations if enabled.
- Full-document overwrite vs. partial field updates.
- Conditional writes.
- Read-modify-write races.
- Lifecycle callback/mapping side effects.

This lesson uses `insert` for creation and predicate-guarded `findAndModify`/`findAndRemove` for mutations to **make safety boundaries explicit**. `save` is not inherently wrong—it just requires clear understanding of its concurrency semantics.

## 92. Soft deletes and tombstones

A production alternative:

~~~json
{
  "_id": "KB-101",
  "deleted": true,
  "version": 12,
  "deletedAt": "2026-11-14T08:00:00Z"
}
~~~

Advantages:

- Blocks stale historical mutations.
- Provides audit and timestamp markers.
- Supports CDC and event replay.
- Distinguishes deleted records from never-existed records.

Still, you must:

- Filter `deleted=false` on every read query.
- Define unique SKU and recreation policies.
- Manage retention and privacy erasure.
- Keep stale caches and search indexes from serving deleted items.
- Never confuse soft delete with full privacy erasure.

## 93. TTL is not a business-contract delete

If adapting `Product` to a `Session` with `expiresAt`, MongoDB's TTL monitor deletes records asynchronously. API authorization must still verify `expiresAt` on the read path using a trusted clock.

Never equate “document still exists” with “session is still valid.” Also, during copies or backfills, never reset lifetimes using import timestamps unless business rules explicitly allow it.

## 94. Multi-tenant APIs require trusted tenant IDs

Production extension:

~~~text
Authenticated JWT/principal
  -> trusted tenantId
  -> query (_id, tenantId, version)
  -> update/delete only matching tenant
~~~

Never trust a `tenantId` in the request body or an unverified `X-Tenant-Id` header. If two tenants may share the same SKU string, enforce:

- A composite unique index `(tenantId, sku)`, or
- A collision-free encoded `_id`, or
- An immutable generated entity ID plus scoped uniqueness.

Every read, update, delete, list, cursor, and query must include the tenant scope. **Checking permission only in the controller and querying globally by `_id` lacks defense-in-depth** as architectures evolve.

## 95. Cross-tenant cursor tampering

Suppose tenant A's client receives cursor SKU `"KB-101"` and replays it under tenant B. If the endpoint does not enforce tenant B filtering from a trusted context, cross-tenant exposure occurs.

Production cursors should encode or bind:

~~~text
schemaVersion
tenantId
filters
sortKey and tie-breaker
expiry
integrity signature
~~~

Even with signed cursors, **re-verify authorization** on every request.

## 96. Deletion and personal data

A `DELETE` on the source document does not automatically purge:

- Search and read-model projections.
- Caches.
- CDC queues.
- Backups.
- Audit and analytics stores.
- External exports.

User-data deletion requires a dedicated lifecycle workflow with documented retention exceptions and completion verification. This Product CRUD lab is **not a complete privacy-erasure implementation**.

## 97. Swapping database engines: what stays the same?

| Concern | MongoDB | DynamoDB | Cassandra | Redis |
|---|---|---|---|---|
| Create uniqueness | `_id`/unique index | `ConditionExpression` | LWT / partition design | `SET NX` / Lua per key |
| Read | Find by indexed key | `GetItem`/`Query` | Partition + clustering key | `GET`/`HGET` |
| CAS update | `findAndModify` version filter | Conditional `UpdateItem` | LWT `IF` predicate | Lua / transaction pattern |
| Delete | Guarded `findAndRemove` | Conditional `DeleteItem` | Conditional LWT when needed | Lua compare-and-delete |
| Pagination | Indexed keyset/cursor | `LastEvaluatedKey` | Driver paging / partition range | `SCAN` (not snapshot) |
| TTL | Async TTL indexes | Async TTL | TTL / tombstones | Server key expiration |
| Pool/resources | Driver pool / cursor | SDK HTTP clients / capacity | Session / paging | Client pools / `SCAN` |

This comparison is conceptual—it **does not promise identical consistency guarantees** across engines. Each adapter must prove invariants within its real engine's scope, latency, and failure semantics.

## 98. DynamoDB implementation sketch

If `Product` lives in DynamoDB:

~~~text
pk = PRODUCT#KB-101
attributes: name, priceCents, stock, version
~~~

Create uses `attribute_not_exists(pk)`, update uses `ConditionExpression version = :expected`, reserve checks both `stock >= :qty` and version match, and `DeleteItem` checks version. Listing queries generally require a **dedicated access path or index**—never treat full-table `Scan` as equivalent to MongoDB's sorted list.

AWS SDK for Java v2 manages sync/async clients and HTTP pools; close clients cleanly on shutdown. On-demand or provisioned capacity, throttling, and per-partition ceilings impose their own resource budgets.

## 99. Cassandra implementation sketch

A `products` table keyed by SKU:

~~~text
PRIMARY KEY (sku)
~~~

Point reads and updates by partition fit naturally. However, standard writes use timestamp conflict resolution rather than Java `expectedVersion` CAS. When atomic conditional updates are required, use **Lightweight Transactions (LWT)** with matching API and serial-consistency configuration.

Cassandra introduces tombstones, TTL, repair, and compaction behavior; bulk listing and secondary filters require query-specific tables—never translate a MongoDB query directly into `ALLOW FILTERING` on a large table.

## 100. Redis implementation sketch

For cached or small product catalogs, a Hash plus Lua script can execute atomic checks:

~~~text
read current version and stock
if version matches and stock >= quantity:
    decrement stock
    increment version
else:
    return conflict
~~~

Scripts execute atomically within the Redis deployment scope; Redis replication, persistence, and failover provide different durability and consistency guarantees than quorum-based primary databases. If Redis is only a cache, keep the authoritative source in another DB—**never treat a cache lock or stock counter as an authoritative ledger** unless the architecture fully supports it.

---

## 101. Testing must prove the contract, not just HTTP 200

A minimal CRUD test suite:

| Operation | Happy path | Error / concurrency tests |
|---|---|---|
| Create | 201, persisted state | Duplicate SKU, missing fields, invalid types |
| Get | 200, right SKU | Missing, invalid path, tenant mismatch |
| List | Sorted page, `nextCursor` | Negative/oversized limit, invalid cursor |
| Update | Version increments, fields match | Stale version, concurrent writers |
| Reserve | Stock drops, version increments | Quantity > stock, two clients race last unit |
| Delete | 204, subsequent GET 404 | Stale version, second delete, recreate |
| Resources | Client reused, cursor closed | Pool saturation, timeout, cancellation |
| Failures | Graceful degradation | Lost ACK, unknown commit, DB unavailable |

Verify **database state after operations**, not merely HTTP responses. An API can return `200` while writing corrupted state or suffering a silent overwrite right afterward.

## 102. Separating unit, integration, and concurrency tests

- **Unit tests:** validation/normalization, domain decisions, `Clock`, error mapping; no real DB needed.
- **Integration tests:** MongoDB driver, serialization, atomic conditions, indexes, CRUD, and error semantics.
- **Concurrency tests:** multiple threads/clients mutating one SKU, recording invocation and completion outcomes.
- **Fault tests:** timeouts, primary step-down, reconnects, lost ACKs, and process restarts in a matching sandbox topology.
- **Performance/resource tests:** p99, pool wait, memory, cursors, and page sizes under representative load.

Embedded mocks/fakes cannot prove MongoDB failover or transactional behavior.

## 103. Testcontainers: spinning up real MongoDB for integration tests

`ProductServiceIntegrationTest.java`:

~~~java
package com.example.catalog;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class ProductServiceIntegrationTest {

    @Container
    static MongoDBContainer db =
        new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    @DynamicPropertySource
    static void mongoProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.data.mongodb.uri",
            db::getReplicaSetUrl
        );
    }

    @Autowired ProductService service;
    @Autowired MongoTemplate mongo;

    @BeforeEach
    void clean() {
        mongo.dropCollection(Product.class);
    }

    @Test
    void createAndRead() {
        ProductResponse created = service.create(
            new CreateProductRequest(
                "KB-101", "Keyboard", 1000L, 5L)
        );

        assertEquals("KB-101", created.sku());
        assertEquals(1L, created.version());
        assertEquals(5L, service.get("KB-101").stock());
    }
}
~~~

This test uses a Docker sandbox container and dynamic MongoDB URI. `mongo:7.0` and Boot 3.3.5 are **baseline examples**—pick approved image and driver versions. Dropping the collection in `@BeforeEach` is **safe only because the database is an isolated test fixture**; never point this test at a production database.

## 104. Testing duplicate SKU rejection

Inside the same integration test class:

~~~java
@Test
void duplicateSkuIsRejected() {
    service.create(new CreateProductRequest(
        "KB-101", "One", 1000L, 1L
    ));

    assertThrows(
        ProductAlreadyExistsException.class,
        () -> service.create(new CreateProductRequest(
            "KB-101", "Other", 2000L, 2L
        ))
    );

    assertEquals("One", service.get("KB-101").name());
}
~~~

What this proves: duplicate creation does not overwrite existing data. `insert` + unique `_id` enforces this; a standalone application `exists` check is not the final safety line.

## 105. Testing valid updates vs. stale updates

~~~java
@Test
void updateUsesExpectedVersion() {
    service.create(new CreateProductRequest(
        "KB-101", "Original", 1000L, 5L
    ));

    ProductResponse v2 = service.update(
        "KB-101",
        new UpdateProductRequest("New", 2000L, 1L)
    );

    assertEquals(2L, v2.version());
    assertEquals("New", v2.name());

    assertThrows(
        VersionConflictException.class,
        () -> service.update(
            "KB-101",
            new UpdateProductRequest("Old overwrite", 100L, 1L)
        )
    );

    ProductResponse current = service.get("KB-101");
    assertEquals(2L, current.version());
    assertEquals("New", current.name());
}
~~~

If someone accidentally removes `version == expectedVersion` from the service query, this test catches the stale overwrite immediately.

## 106. Testing reservation against negative stock

~~~java
@Test
void reserveCannotOversell() {
    service.create(new CreateProductRequest(
        "KB-101", "One", 1000L, 1L
    ));

    ProductResponse reserved = service.reserve(
        "KB-101",
        new ReserveStockRequest(1L, 1L)
    );

    assertEquals(0L, reserved.stock());
    assertEquals(2L, reserved.version());

    assertThrows(
        InsufficientStockException.class,
        () -> service.reserve(
            "KB-101",
            new ReserveStockRequest(1L, 2L)
        )
    );

    assertEquals(0L, service.get("KB-101").stock());
}
~~~

Insufficient stock is reported only when the current version matches; if the version is stale, the helper prioritizes throwing a version conflict.

## 107. Testing conditional delete by version

~~~java
@Test
void deleteRequiresFreshVersion() {
    service.create(new CreateProductRequest(
        "KB-101", "One", 1000L, 1L
    ));

    service.update(
        "KB-101",
        new UpdateProductRequest("Two", 1000L, 1L)
    );

    assertThrows(
        VersionConflictException.class,
        () -> service.delete("KB-101", 1L)
    );

    service.delete("KB-101", 2L);

    assertThrows(
        ProductNotFoundException.class,
        () -> service.get("KB-101")
    );
}
~~~

This test does not verify tombstones or generations because the demo uses physical deletes; expand it when your API requires soft deletes, CDC, or SKU recreation.

## 108. Testing duplicate-free pagination on an immutable dataset

~~~java
@Test
void paginationIsBoundedAndOrdered() {
    service.create(new CreateProductRequest(
        "KB-101", "A", 10L, 1L
    ));
    service.create(new CreateProductRequest(
        "KB-102", "B", 10L, 1L
    ));
    service.create(new CreateProductRequest(
        "KB-103", "C", 10L, 1L
    ));

    ProductPage first = service.list(null, 2);
    assertEquals(2, first.items().size());
    assertEquals("KB-102", first.nextCursor());

    ProductPage second = service.list(first.nextCursor(), 2);
    assertEquals(1, second.items().size());
    assertEquals("KB-103", second.items().get(0).sku());
    assertNull(second.nextCursor());
}
~~~

The “complete and duplicate-free” property holds here because the dataset is **immutable between pages**. Under concurrent production inserts/deletes, keyset pagination does not provide snapshot isolation.

## 109. Testing page-size limits

~~~java
@Test
void paginationLimitIsValidated() {
    assertThrows(
        BadRequestException.class,
        () -> service.list(null, 0)
    );

    assertThrows(
        BadRequestException.class,
        () -> service.list(null, 101)
    );

    assertThrows(
        BadRequestException.class,
        () -> service.list("bad sku", 10)
    );
}
~~~

For real HTTP endpoints, also test `limit=abc`, empty `after=`, and large payloads. Calling the service directly skips Spring MVC deserialization.

## 110. `MockMvc` for HTTP validation tests

`ProductControllerTest.java`:

~~~java
package com.example.catalog;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(ProductController.class)
class ProductControllerTest {

    @Autowired MockMvc mvc;

    @MockBean ProductService service;

    @Test
    void invalidSkuReturns400() throws Exception {
        mvc.perform(post("/api/v1/products")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "sku": "kb-101",
                      "name": "Keyboard",
                      "priceCents": 100,
                      "stock": 5
                    }
                    """))
            .andExpect(status().isBadRequest());
    }
}
~~~

`@MockBean` follows the Spring Boot 3.3 baseline; newer versions may recommend a replacement annotation. `@WebMvcTest` verifies web binding and validation, **not database atomic conditions**—so MongoDB integration tests remain essential.

## 111. Concurrency test with `CountDownLatch`

Two threads concurrently reserve the last unit (`stock=1`):

~~~java
@Test
void concurrentReservationsHaveSingleWinner()
        throws Exception {

    service.create(new CreateProductRequest(
        "RACE-1", "Only one", 100L, 1L
    ));

    java.util.concurrent.CountDownLatch ready =
        new java.util.concurrent.CountDownLatch(2);
    java.util.concurrent.CountDownLatch go =
        new java.util.concurrent.CountDownLatch(1);

    var pool = java.util.concurrent.Executors
        .newFixedThreadPool(2);

    try {
        java.util.concurrent.Callable<Boolean> reserve = () -> {
            ready.countDown();
            go.await();
            try {
                service.reserve(
                    "RACE-1",
                    new ReserveStockRequest(1L, 1L)
                );
                return true;
            } catch (VersionConflictException ex) {
                return false;
            }
        };

        var a = pool.submit(reserve);
        var b = pool.submit(reserve);

        assertTrue(ready.await(
            5, java.util.concurrent.TimeUnit.SECONDS
        ));
        go.countDown();

        int success = (a.get() ? 1 : 0)
                    + (b.get() ? 1 : 0);

        assertEquals(1, success);
        assertEquals(0L, service.get("RACE-1").stock());
        assertEquals(2L, service.get("RACE-1").version());
    } finally {
        go.countDown();
        pool.shutdownNow();
    }
}
~~~

Assumptions in this test: no external writers, no timeouts/unknown outcomes, and a healthy MongoDB source. In fault tests with ambiguous outcomes, **never assume a timeout means “failed without changing state.”**

## 112. A concurrency test is not a whole-system proof

A passing two-thread test proves correctness for **the tested schedule**, not:

- Every possible interleaving.
- Primary step-downs.
- Cross-region conflicts.
- Network partitions.
- Write durability under acknowledgments.
- Alternate session or read-concern modes.
- Multi-document inventory.
- External payment side effects.

Proving strong consistency under faults requires a **history recorder and consistency checker** aligned with your API and failure model.

## 113. Model-based testing with command sequences

Define a reference model:

~~~text
State: stock, price, name, version, deleted

Create(sku, attrs):
  if absent -> version 1

Update(expectedVersion, attrs):
  if currentVersion matches -> advance

Reserve(expectedVersion, qty):
  if version matches AND stock>=qty -> decrement and advance

Delete(expectedVersion):
  if version matches -> deleted

Get:
  returns current visible state
~~~

Generate random `Create→Update→Reserve→Delete→Retry` sequences and check the SUT via Testcontainers. Remember to model **hard-delete/recreate lifetimes** and **unknown commits** accurately—never assume guarantees the engine does not make.

## 114. Property-based testing of input boundaries

Generate:

- Too-short and too-long SKUs.
- Lowercase and separator characters.
- Unicode in `name`.
- Blank and whitespace-only strings.
- Price 0, huge, and negative.
- Stock 0, huge, and negative.
- Null or missing numeric fields.
- Stale and fresh `expectedVersion`.
- Reserve quantity equal to or exceeding stock.
- Concurrent creates for the same SKU.
- Delete → recreate.
- Boundary cursors.

A handful of static `@Test` cases rarely cover all edge cases; tools like jqwik can generate and shrink counterexamples.

## 115. Testing backend unavailability

When the DB is down or unreachable:

- The app must never hang requests indefinitely.
- Clients receive an appropriate 503/5xx, never stack traces.
- Pool checkout and server selection obey bounds.
- Metrics and alerts expose diagnostic context.
- Retries stay bounded rather than spamming.
- Readiness and load shedding behave per policy.
- Unknown write outcomes reconcile once connectivity returns.

A single `mongo:7.0` container test **does not simulate multi-node failover**—create a dedicated multi-node cluster test for that scenario.

## 116. Testing lost acknowledgments

Scenario using a sandbox fault injector or proxy:

~~~text
Client sends update(expectedVersion=7).
Database applies version=8.
Response packet is dropped.
Client sees timeout.
Client retries.
~~~

Verify:

- Version CAS blocks stale overwrites.
- The client does not falsely assume the first attempt failed.
- Operation IDs (if present) return the prior outcome or reconcile cleanly.
- No duplicate emails or payments fire.
- Retry budgets prevent retry storms.

Never alter production networking to run fault injection without strict change controls.

## 117. Testing pool saturation

Use a load generator with bounded RPS and high concurrency. Observe:

- Pool checkout wait times.
- MongoDB connections.
- HTTP p99.
- Error and timeout rates.
- Heap and GC behavior.
- Database CPU and I/O.
- Client retries.
- Resource cleanup once load stops.

Spawning 100,000 threads inside one JVM to “stress test” mostly stresses the thread scheduler and heap rather than measuring database bottlenecks. Use controlled concurrency and a realistic query mix.

## 118. Testing cursor resource cleanup

In an export script:

1. Open a cursor.
2. Read 100 records.
3. Inject an exception or cancel the job.
4. Confirm `try-with-resources` closes the cursor.
5. Confirm the client/application continues serving cleanly.
6. Inspect server-side cursor/resource metrics if available.

Never call `close()` on the shared Spring singleton client whenever a cursor finishes.

## 119. Testing graceful shutdown

Scenario:

~~~text
1. Start API and send slow operations.
2. Signal graceful shutdown in test deployment.
3. Stop admitting new requests.
4. Observe in-flight completion/cancellation within budget.
5. Check DB pool is closed when process exits.
6. Reconcile ambiguous mutations.
~~~

Do not assert exit code 0 alone—verify that acknowledged mutations persisted per contract and client retries produce no duplicate effects.

## 120. Testing validation before database calls

Clear input errors must fail **before doing DB work** when rules do not depend on database state:

~~~text
name blank -> 400, 0 DB mutations
stock negative -> 400, 0 DB mutations
expectedVersion negative -> 400, 0 DB mutations
limit=1_000_000 -> 400, no unbounded scan
~~~

Conversely, `SKU exists`, `stock sufficient`, and `version current` require database authority to avoid races. Never rely on HTTP validation for those and assume they are safe.

## 121. Testing unauthorized tenant access

When extending for production with Spring Security:

~~~text
Principal tenant=A
Request target SKU owned by tenant=B
```

Assert:

- Never return tenant B's product.
- Never update, delete, or reserve tenant B's product.
- Never leak B via counts, search, or cursors.
- Never leak data in errors or logs.
- Every query includes the trusted tenant predicate.
- Identical SKUs across different tenants remain uniquely scoped.

Checking only that an endpoint returns 404 is insufficient if a DB mutation still executed underneath.

## 122. Proposed CI pipeline

~~~text
Commit:
  compile
  unit tests for DTO/service rules
  MockMvc validation tests

Pull request:
  integration tests with MongoDB sandbox
  duplicate/CAS/delete/pagination
  concurrency test

Nightly:
  more randomized sequences
  load/resource tests
  failure injection on dedicated cluster

Pre-release:
  failover/restore tests
  security tests
  schema migration compatibility
  operational review
~~~

This outlines a **test strategy** for learners. Authoring this Markdown lesson **does not run Maven, Gradle, CI, or QA**; execute tests in your own practice environment.

## 123. Test evidence

When a test fails, capture:

~~~text
testId, requestId, operationId
seed / generated input
SKU (masked where appropriate)
expectedVersion and observedVersion
HTTP status and error code
MongoDB/driver/Boot versions
consistency/read/write concern
topology/fault timeline
client attempt count
elapsed time/p99
```

Never write passwords, tokens, or PII into public logs. For concurrency bugs, a seed alone is insufficient—record **operation invocation and completion histories** to reproduce interleavings.

## 124. Reading a MongoDB query plan

In the lab, verify `_id` index usage in the MongoDB shell with the equivalent query:

~~~javascript
db.products.find({
  _id: { $gt: "KB-100" }
}).sort({ _id: 1 }).limit(25).explain("executionStats")
~~~

Inspect:

- Keys and documents examined.
- Index scan vs. collection scan.
- Sort stage cost.
- Execution statistics.
- Behavior at larger data volumes.

Never extrapolate from an `explain()` on 10 documents that the query will meet p99 on millions of records exceeding RAM cache.

## 125. Checking storage and index constraints

In MongoDB, the `_id` unique index is created automatically. If production adds queries like:

~~~text
GET products?category=X&sort=price
~~~

design an appropriate compound index or denormalized model and account for write/index cost. Never let clients sort arbitrarily on unindexed fields, which triggers collection scans, in-memory sorts, and resource saturation.

## 126. Deployment environment variables

Separate configuration:

~~~text
MONGODB_URI
HTTP_PORT
LOG_LEVEL
REQUEST_TIMEOUT
MAX_PAGE_SIZE
RATE_LIMIT_POLICY
AUTH_CONFIG
```

Because `MONGODB_URI` can hold secrets:

- Manage via a secrets manager.
- Never print in logs or stack traces.
- Never commit to Git.
- Rotate credentials regularly.
- Use least-privilege DB users.
- Never run CRUD APIs with admin credentials.

Override `MONGODB_URI` in the lab to point to a test cluster; never use production URIs in CI.

## 127. Database users need least privilege

A catalog CRUD user never needs to:

- Manage users or roles.
- Administer the whole cluster.
- Drop arbitrary databases.
- Run arbitrary server-side scripts.
- Read unrelated tenant collections.
- Access backup credentials.
- Create production indexes ad hoc at runtime.

With `auto-index-creation: false`, indexes and schemas are managed by an approved migration/admin pipeline separate from runtime service credentials.

## 128. Database schema migrations

MongoDB's flexible schema does not mean schemas do not exist. When adding `category`:

- Update DTO APIs.
- Define defaults and nullability policies.
- Make readers backward-compatible.
- Backfill existing records if needed.
- Build indexes safely.
- Deploy via expand–migrate–contract.
- Preserve optimistic version semantics.
- Test mixed old and new documents.

Never deploy a reader requiring a new field while historical records still lack it without a fallback or migration plan.

## 129. Schema updates and optimistic locking

If a backfill mutates a Product document without updating business versions consistently, the API can overwrite newly migrated fields with stale data.

Design:

- Per-aggregate source version.
- Separate migration version/generation if needed.
- Atomic conditional updates.
- Avoid full-document overwrites when patching fields.
- Auditing and reconciliation.
- Never reset `version` during re-imports.

Distinguish `schemaVersion` from `sourceVersion`: `schemaVersion` does not replace business mutation ordering.

## 130. Resource-aware bulk operations

To import 1 million Products, never fire 1 million unconstrained HTTP POSTs and hold all results in RAM.

Build a dedicated import job:

- Bounded scans/pages.
- Batch-size and byte limits.
- Idempotent/conditional writes.
- Retry budgets, backoff, and jitter.
- Durable checkpoints.
- DLQ / quarantine.
- Rate limits aligned with DB headroom.
- Pause / kill switch.
- Production SLO guardrails.
- Keyset and count reconciliation.
- Cleanup of temporary resources.

Bulk imports/backfills are a **pipeline correctness and workload-isolation problem**, not something `@Async` alone solves.

## 131. Resource leaks in event consumers

If the service consumes CDC or Kafka events to update MongoDB:

- Keep consumer client lifecycles long-lived.
- Close/cancel cleanly on shutdown.
- Commit offsets only after durable sink outcomes.
- Handle duplicates and idempotency.
- Never commit past failed events.
- Bound in-flight concurrency.
- Route poison records to a dead-letter queue.
- Monitor lag and retention.

Never spin up consumers inside HTTP request threads or forget lifecycle cleanup during scale-down.

## 132. Multi-node deployments and version consistency

When running multiple Java pods:

~~~text
Pod A -> MongoDB
Pod B -> MongoDB
Pod C -> MongoDB
~~~

Pods do not share Java `synchronized` locks or in-memory Maps. Thus **uniqueness, CAS, and stock guards** must execute in authoritative MongoDB operations or another transactional protocol.

If adding a cache, serve stale reads only for access patterns permitted by your consistency policy—never approve a reservation from a stale cached version without a source-side guard.

## 133. API design: set bounds before features

When adding features:

~~~text
Search product
Filter by category
Sort by price
Bulk import
Export all
Delete by criteria
```

specify:

- Authorization scope.
- Index/query access pattern.
- Maximum page size and bytes.
- Rate and time budgets.
- Memory and cursor lifecycles.
- Conditional mutation semantics.
- Retry and idempotency contracts.
- Auditing and monitoring.
- Production load impact.

A seemingly “simple” API feature can unleash an expensive full scan without guardrails.

---

## 134. End-to-end practice roadmap

Split the lab into manageable stages:

**Stage 1 — Project setup**

- Install Java 17+, Maven, and Docker (or a MongoDB sandbox).
- Create `pom.xml`, application entrypoint, and `application.yml`.
- Configure local `MONGODB_URI`.
- Start the app and check health endpoints per security policy.
- Ensure no credentials live in source code.

**Stage 2 — CRUD**

- Implement the `Product` document, DTOs, controller, and service.
- Exercise POST, GET, PUT, GET list, and DELETE.
- Inspect MongoDB state using sandbox tools.
- Observe `version`, `createdAt`, and `updatedAt`.

**Stage 3 — Validation**

- Test missing fields, negative stock, and lowercase SKUs.
- Test blank names, oversized SKUs, and `limit=100000`.
- Verify every invalid request returns 400 and never mutates the DB.
- Add ingress byte and rate limits where needed.

**Stage 4 — Concurrency**

- Read `version` via GET.
- Send two PUTs with the same `expectedVersion`.
- Send two reservations competing for the last unit.
- Confirm only one CAS succeeds and stock stays non-negative.
- Test a stale DELETE.

**Stage 5 — Resources and failures**

- Run paginated lists under limits.
- Observe connection pool metrics as RPS climbs.
- Stop the MongoDB sandbox and inspect timeout/503 behavior.
- Test cursor exports with `try-with-resources`.
- Restart the DB and verify final state.

**Stage 6 — CI integration**

- Unit tests.
- `MockMvc` validation tests.
- Testcontainers integration tests.
- Concurrency tests.
- Runbooks and resource dashboards.
- Test cleanup and secrets policies.

## 135. A state timeline to verify against

| Step | Request | Result | MongoDB state |
|---|---|---|---|
| 1 | POST `KB-101` stock 5 | 201 | stock 5, version 1 |
| 2 | GET `KB-101` | 200 | Unchanged |
| 3 | PUT expected 1 | 200 | price/name updated, version 2 |
| 4 | Reserve qty 2 expected 2 | 200 | stock 3, version 3 |
| 5 | Reserve qty 4 expected 3 | 422 | stock 3, version 3 |
| 6 | PUT expected 1 | 409 | Unchanged |
| 7 | DELETE expected 2 | 409 | Unchanged |
| 8 | DELETE expected 3 | 204 | Document deleted |
| 9 | GET `KB-101` | 404 | Unchanged |

This timeline assumes **no concurrent external traffic**. Under concurrent requests, versions advance further and tests must inspect the real execution history.

## 136. Inspecting collection state in the MongoDB shell

In a sandbox environment:

~~~javascript
use catalog;

db.products.findOne({ _id: "KB-101" });

db.products.find(
  { _id: { $gt: "KB-100" } },
  { _id: 1, name: 1, priceCents: 1, stock: 1, version: 1 }
).sort({ _id: 1 }).limit(25);
~~~

These are read commands for the lab. In production, access databases via read-only roles and approved tooling while avoiding printing PII.

## 137. Common startup and runtime errors

| Symptom | Possible cause | Verification step |
|---|---|---|
| Cannot connect | MongoDB stopped, wrong URI, firewall | Check endpoint, DNS, container |
| Server selection timeout | No node matches topology/read preference | Check URI, replica set, nodes |
| Connection refused | Port/bind closed | Check listener, Docker port mapping |
| Authentication failed | Wrong credentials/roles | Check secret, auth database |
| TLS handshake failed | Certificate/CA/hostname mismatch | Check truststore, TLS config |
| Duplicate key | `_id` already exists | GET current record, 409 |
| Validation 400 | Invalid DTO fields | Check body/schema |
| Version conflict 409 | Client sent stale version | Refresh current version |
| Pool timeout | Overload or connections held too long | Check pool wait, p99, DB load |
| Cursor timeout | Slow scan or unconsumed cursor | Check batch size, lifecycle, deadline |
| Slow query | Missing index, scatter, large payload | Run `explain()`, check data size |

Never “fix” connection errors by disabling authentication or TLS on publicly reachable environments.

## 138. Troubleshooting duplicate keys

When creating the same SKU multiple times:

~~~text
POST A -> insert KB-101
POST B -> insert KB-101
```

Expected outcome:

- One insert succeeds.
- The other is rejected by unique `_id`.
- The first record is never replaced.
- The API returns 409 instead of a raw 500 stack trace.

Never catch `DuplicateKeyException` and fall back to overwriting via `save`.

## 139. Troubleshooting stale versions

When an update API returns 409:

1. Determine the current resource version.
2. Check whether the client retried an old command.
3. Re-read state via the proper read-consistency path.
4. Decide how to merge or reapply per business rules.
5. Submit a new request with the fresh `expectedVersion` if business/user approves.
6. Never loop 409 retries indefinitely.

In optimistic concurrency, a 409 under contention is often **correct behavior**, not a production incident.

## 140. Troubleshooting stock conflicts

If Product stock is 3 and a client requests 4:

- The request is domain-rejected.
- Stock and version stay unchanged.
- 422 informs the client that quantity exceeds available stock.
- Never silently reduce quantity from 4 to 3 without user consent.
- Trigger no external side effects.
- Increment an `insufficient_stock` business metric if useful.

If a concurrent update lands between the failed condition and error classification, the response may be 409 instead of 422; **the atomic guard still protects stock**.

## 141. Troubleshooting request timeouts

A timed-out `PUT` may already have committed:

~~~text
Client v5 -> PUT
DB updates v6
response lost
client timeout
~~~

Never deduce “DB did not change” solely from a timeout. Instead:

- GET current version.
- Compare payload/state with the intended mutation if identifiable.
- Use operation IDs and an idempotency ledger for commands needing exactly-once business effects.
- Separate safe retries of idempotent queries from ambiguous writes.
- Inspect authorized traces and DB logs.

Even the `GET` reconciliation read must use an appropriate consistency path; reading a stale secondary can mislead recovery.

## 142. Troubleshooting rising memory usage

An API `/products` accidentally changed to `.findAll()`:

~~~text
RPS modest
heap usage rises
long GC pause
p99 spikes
OOM kill
~~~

Remediation:

- Restore bounded pagination.
- Verify no unbounded `.into(new ArrayList<>())` exists.
- Add projections.
- Measure response bytes, GC, and cursors.
- Enforce max page sizes and load limits.
- Lock query shapes with regression tests.

Never just bump JVM heap from 1 GiB to 16 GiB and keep running full scans.

## 143. Troubleshooting pool wait

If MongoDB command latency is low yet pool checkout wait is high:

- Too many concurrent application requests.
- Pool size too small for latency and concurrency.
- Connections held by slow cursors or transactions.
- Too many pods exceeding downstream server limits.
- Lack of admission control in workload scheduling.

Investigate connection checkout durations, server capacity, and slow operations. Raising pool size slightly helps if the DB still has headroom, but cannot cure a DB pegged at 100% CPU.

## 144. Troubleshooting indexes and pagination

If `GET` list p99 climbs:

- Inspect the query plan for `_id > after`.
- Verify matching index and sort order.
- Check whether page limits were bypassed.
- Inspect payload sizes and network response time.
- Check cursor and driver batch sizes.
- Inspect cache misses and disk I/O.
- Check whether new filters bypass the index.
- Verify sort tie-breakers and query shapes.

**Real indexes** must fit the actual access pattern, not merely “exist on some field.”

## 145. Troubleshooting Unicode input and SKUs

If a SKU contains lowercase letters or Unicode characters:

~~~text
POST sku="bàn-phím-01"
```

The lab API rejects it because the regex permits only ASCII uppercase. That is a **practice convention**, not a claim that MongoDB cannot store Unicode.

In real products, separate:

- Immutable internal ID.
- Display name (Unicode).
- Merchant/vendor SKU.
- Normalized search key.
- URL-encoded resource reference.
- Tenant-scoped uniqueness.

Never blindly `trim` or uppercase all IDs without checking collisions and legacy data.

---

## 146. Exercise A — Missing field

**Prompt:** A client creates a product without sending `stock`. **Question:** Is `0` assumed implicitly?

**Solution guide:** Because the DTO uses boxed `Long stock` and `@NotNull`, the HTTP entrypoint returns 400. If the contract wants a default of 0, define an explicit server default rather than relying on Java primitive defaults.

## 147. Exercise B — Negative price

**Prompt:** `priceCents=-1`. **Question:** Where should this error be caught?

**Solution guide:** Bean Validation on the request DTO plus domain validation on any non-HTTP entrypoints; never pass it to the DB as a valid Product.

## 148. Exercise C — Lowercase SKU

**Prompt:** Client sends `"kb-101"` while the API allows `[A-Z0-9._-]`. **Question:** What happens?

**Solution guide:** 400. Never silently rewrite to `"KB-101"` unless the canonicalization contract permits it and uniqueness/legacy mapping are handled.

## 149. Exercise D — Duplicate key race

**Prompt:** Two clients simultaneously `POST SKU=KB-101` before it exists. **Question:** Is calling `exists()` in Java enough?

**Solution guide:** No. Atomic insert + unique index are required so one succeeds and the other receives 409 without overwriting.

## 150. Exercise E — Stale update

**Prompt:** Target is at `version=8`; client sends `PUT` with `expectedVersion=7`. **Question:** Should it overwrite?

**Solution guide:** No. The atomic predicate fails to match; return 409 and preserve v8.

## 151. Exercise F — Two writers

**Prompt:** Both A and B send `expectedVersion=3`. **Question:** With atomic single-document CAS, can both succeed?

**Solution guide:** Not under this contract; at most one transitions v3→v4, unless lifecycle/generation reuse requires separate handling.

## 152. Exercise G — Last unit in stock

**Prompt:** One item remains; two clients concurrently reserve 1. **Question:** What guarantee holds?

**Solution guide:** The atomic predicate `stock >= qty` combined with the version guard prevents overselling; at most one succeeds without external restocks.

## 153. Exercise H — Insufficient stock

**Prompt:** `stock=3`, reserve `quantity=4` with matching version. **Question:** Outcome?

**Solution guide:** 422 per this API contract, state unchanged. Stock must never drop to `-1`.

## 154. Exercise I — Negative quantity

**Prompt:** Reserve `quantity=-10`. **Question:** What happens if `$inc stock -qty` runs without validation?

**Solution guide:** Subtracting a negative number increases stock illegally; `@Positive` on the DTO and domain guards must block it before hitting the DB.

## 155. Exercise J — Deleting with a stale version

**Prompt:** Product is v5; `DELETE` arrives with `expectedVersion=4`. **Question:** What should happen?

**Solution guide:** Do not delete the record; return 409 after the conditional miss and re-read per policy.

## 156. Exercise K — Second delete

**Prompt:** `DELETE` v5 succeeds, then a second `DELETE` arrives. **Question:** Does returning 404 violate HTTP idempotency?

**Solution guide:** Not necessarily; the final resource state is absent even if status codes differ. External side effects still need explicit deduplication.

## 157. Exercise L — ABA

**Prompt:** Product SKU K v1 is deleted and recreated as v1; a stale update for `expectedVersion=1` arrives. **Question:** What is the risk?

**Solution guide:** The stale update can match the new lifetime. Use immutable entity IDs, generations, or tombstones, or disallow key reuse.

## 158. Exercise M — Bounded cursors

**Prompt:** `/products?limit=1000000`. **Question:** Should the API return 1 million items?

**Solution guide:** Not in this API; reject with 400 (or clamp if specified by contract) and bound response bytes and resource budgets.

## 159. Exercise N — Large `skip`

**Prompt:** Paginating MongoDB to item 2 million via `skip(2000000)`. **Question:** What are the problems?

**Solution guide:** Offset scanning grows slow and concurrent mutations shift pages. Indexed keyset pagination fits forward traversal far better.

## 160. Exercise O — New key before cursor

**Prompt:** After page 1 ends at cursor `K100`, a new key `K050` is inserted. **Question:** Will page 2 `_id > K100` return `K050`?

**Solution guide:** No. Live API pagination is not snapshot isolation; exports/backfills need snapshots + CDC or a different contract.

## 161. Exercise P — SKU as cursor

**Prompt:** A client tampers with `nextCursor` to point to another SKU. **Question:** Is this already an authorization bypass?

**Solution guide:** Not necessarily in a single-tenant public demo, yet production cursors must bind queries/tenants and every request must re-authorize. Never treat cursors as self-authorizing tokens.

## 162. Exercise Q — Item count vs. byte limit

**Prompt:** `limit=100`, and each Product is 1 MiB. **Question:** What risk remains?

**Solution guide:** A ~100 MiB response strains memory, network, and timeouts. Enforce document size limits, projections, and max response byte budgets.

## 163. Exercise R — Pool size

**Prompt:** 20 pods × `maxPoolSize=30` connections per server. **Question:** What is the simple candidate ceiling?

**Solution guide:** Roughly 600 connections per server in this simple calculation, excluding monitoring, extra pools, and topology factors.

## 164. Exercise S — Creating clients per request

**Prompt:** A controller calls `MongoClients.create()` on every GET. **Question:** What goes wrong?

**Solution guide:** Repeatedly spawns pools, connections, and threads and leaks resources; inject the singleton Spring-managed `MongoTemplate`/`MongoClient`.

## 165. Exercise T — Cursor exception

**Prompt:** An export reads 1,000 docs and throws an exception before closing the cursor. **Question:** What pattern prevents leaks?

**Solution guide:** Use `try-with-resources` for the caller-owned cursor (and close the driver client at CLI exit), while never closing the shared singleton inside HTTP requests.

## 166. Exercise U — Timeout after commit

**Prompt:** `PUT` commits v8, the response drops, and the client times out. **Question:** Can the client safely conclude the update failed?

**Solution guide:** No. Reconcile state or operation outcomes and avoid blindly retrying non-idempotent effects.

## 167. Exercise V — Wrong status code

**Prompt:** A handler returns 503 on a unique-key conflict. **Question:** Why is that wrong?

**Solution guide:** A duplicate business key is not backend unavailability; return 409 per contract so clients do not retry endlessly.

## 168. Exercise W — Infinite conflict retries

**Prompt:** A client receives 409 and blindly retries the same `expectedVersion` 100 times. **Question:** Will it succeed?

**Solution guide:** No, once the current version has moved on. Re-read/merge or surface the conflict instead of burning request budgets and DB capacity.

## 169. Exercise X — Database unavailable

**Prompt:** A MongoDB outage triggers server selection timeouts. **Question:** What should the API return?

**Solution guide:** 503/5xx per contract, with metrics and bounded deadlines; never leak credentials/stack traces or fake success. Mutation outcomes may be ambiguous if requests reached the server before responses dropped.

## 170. Exercise Y — Liveness probes during DB slowness

**Prompt:** A liveness probe kills the pod on every single DB timeout. **Question:** What is the risk?

**Solution guide:** Restart loops and reconnection storms that cannot fix a DB outage. Separate readiness from liveness with bounded checks and sensible policies.

## 171. Exercise Z — Rate limits vs. concurrency

**Prompt:** Traffic is rate-limited to 100 req/s, yet each request holds a DB connection for 20 seconds. **Question:** Can the pool still exhaust?

**Solution guide:** Yes. Rate limits do not replace max in-flight concurrency caps, timeouts, and bounded queues.

## 172. Exercise AA — Valid input without authorization

**Prompt:** A SKU passes regex validation yet belongs to another tenant. **Question:** Is validation enough?

**Solution guide:** No. Derive trusted tenant identity from the auth context, scope every query/mutation by tenant, and authorize the action.

## 173. Exercise AB — Dynamic sorting

**Prompt:** `/products?sortBy=<arbitrary field>` goes straight into the Mongo query. **Question:** What breaks?

**Solution guide:** Unindexed sorts, resource exhaustion, and query abuse. Allowlist sort fields, back them with indexes, and bound pages/bytes.

## 174. Exercise AC — Untested failover

**Prompt:** Integration tests pass against a single MongoDB container. **Question:** Does that prove safe primary elections?

**Solution guide:** No. Single-node tests cover API mapping and single-node atomicity. Multi-node fault tests with read/write concerns and history recording are still required.

## 175. Exercise AD — Change stream consumers

**Prompt:** A consumer ACKs an event before writing the target and then crashes. **Question:** Consequence?

**Solution guide:** The event is dropped from the queue without applying the target effect. Checkpoint only after durable sink writes and keep replay idempotent.

## 176. Exercise AE — Duplicate reserve after lost ACK

**Prompt:** `stock=5`; a reserve of 2 commits, ACK drops, and the client fetches the new `expectedVersion` via GET and retries. **Question:** Can another 2 units be deducted?

**Solution guide:** Yes. Version CAS does not replace a stable business operation ID; retrying with a fresh version executes a new operation. Use an idempotency ledger or reconciliation.

## 177. Exercise AF — Recreating SKUs

**Prompt:** SKU S is deleted at v4 and recreated at v1; a stale command with `expectedVersion=1` arrives from the earlier lifetime. **Question:** Solution?

**Solution guide:** Use immutable entity identities, generations, or tombstone version horizons to prevent ABA—never compare versions across unrelated lifetimes.

## 178. Exercise AG — Logging secrets on error

**Prompt:** An error handler returns HTTP 503 containing the raw MongoDB URI with username and password. **Question:** What bug is this?

**Solution guide:** Credential leakage. Return sanitized `ProblemDetail`, stable error codes, and keep privileged logs redacted.

## 179. Exercise AH — TTL authorization

**Prompt:** A session's `expiresAt` has passed, yet MongoDB's TTL monitor has not deleted it yet. **Question:** Should the user still be authorized because the document exists?

**Solution guide:** No; enforce expiration against a trusted clock on read/access paths. Physical TTL cleanup is asynchronous.

## 180. Exercise AI — Snapshots vs. list pagination

**Prompt:** A script uses cursor GET lists to export an actively written collection. **Question:** Is that a consistent backup?

**Solution guide:** No. Keyset scans can miss or skew across concurrent writes; use snapshot + CDC boundaries, native backup APIs, or reconciliation.

## 181. Exercise AJ — Risks of `save`

**Prompt:** A Create endpoint calls `mongo.save()` with a client-supplied `_id`. **Question:** What can happen?

**Solution guide:** It can replace/upsert an existing document instead of failing on duplicate create. Use atomic `insert` + unique constraint or conditional creation.

## 182. Exercise AK — Is HTTP `@Valid` enough?

**Prompt:** A Kafka consumer calls `ProductService.create()` directly with `stock=-1`, bypassing the controller. **Question:** Conclusion?

**Solution guide:** `@RequestBody` validation never ran. Validate at every application entrypoint and use self-validating domain types.

## 183. Exercise AL — Mixing `@Version` and manual `$inc`

**Prompt:** Code enables Spring Data `@Version` while also manually calling `$inc("version", 1)`. **Question:** Is this guaranteed safe?

**Solution guide:** Not by default. Pick one optimistic-locking mechanism and test its update/mapping semantics explicitly instead of mixing them.

## 184. Exercise AM — Product prices and currencies

**Prompt:** `priceCents=100` in two different currencies. **Question:** Do they represent the same economic value?

**Solution guide:** No. Always store explicit currency codes and minor-unit/decimal rules per currency rather than assuming two decimal places everywhere.

## 185. Exercise AN — Product deleted in DB, still in Search

**Prompt:** MongoDB hard-deletes a product while the Search read model still returns it. **Question:** Did source CRUD guarantee system-wide deletion?

**Solution guide:** No. Propagate deletions via CDC/events, tombstones/replays, cache/search invalidations, and lifecycle reconciliation.

## 186. Exercise AO — Updating with blank `name`

**Prompt:** `PUT expectedVersion=2`, `name="   "`. **Question:** Where does the error originate, and does `version` increment?

**Solution guide:** Bean Validation rejects it before hitting the DB, returning 400 with `version` unchanged. Test that zero DB mutations occur.

## 187. Exercise AP — Slow queries exhausting the pool

**Prompt:** Queries take 10 seconds, pool has 30 connections, and 400 requests arrive continuously. **Question:** Is bumping the pool to 400 sure to fix it?

**Solution guide:** No; it often makes the DB worse. Fix slow queries/indexes, cap requests, add backpressure/queues, and size to measured headroom.

## 188. Exercise AQ — Oversized JSON responses

**Prompt:** 100 records/page at 5 MiB each over a slow link. **Question:** Is the page-count limit enough?

**Solution guide:** No. Add byte limits, projections, document size caps, streaming exports, and HTTP deadlines.

## 189. Exercise AR — Stale secondary reads

**Prompt:** Client updates v7→v8, then GET from a secondary returns v7. **Question:** Did MongoDB lose the update?

**Solution guide:** Do not jump to that conclusion; inspect read preference, read concern, and replication lag. Tests must match the configured consistency contract.

## 190. Exercise AS — Source of truth when Redis cache drifts

**Prompt:** Redis cache shows `stock=5`, MongoDB source has `stock=0`; controller allows reserving based on the cache. **Question:** Safe?

**Solution guide:** No. Authoritative atomic guards must run against the source of truth or transactional protocol—never commit business mutations from stale caches.

## 191. Exercise AT — Debugging via `findAll`

**Prompt:** A developer adds an unauthenticated `/debug/all` returning every product. **Question:** Risks?

**Solution guide:** Full scans, OOMs, resource DoS, and data leaks. Use authenticated diagnostics, scoped filters, hard limits, auditing, and dedicated export pipelines.

## 192. Exercise AU — Process killed between commit and HTTP response

**Prompt:** MongoDB commits, then the JVM is killed before sending the HTTP response. **Question:** On restart, does the server automatically know the response was lost?

**Solution guide:** No. Maintain an idempotency/operation ledger or client reconciliation by business key to prevent duplicate side effects.

## 193. Exercise AV — Chaos testing in production

**Prompt:** Someone wants to sever production MongoDB networking to test timeouts. **Question:** Should they do it immediately?

**Solution guide:** Not without approvals and change controls. Start in a representative sandbox with kill switches, observability, and rollback plans; run production chaos only under approved governance.

---

## 194. Practice completion checklist

**Contract and data design**

1. Are Product fields, business invariants, and status codes clearly documented?
2. Does SKU have a unique scope and canonical format?
3. Are request DTOs, stored documents, and response DTOs separated?
4. Are clients prevented from setting `version` or audit metadata on creation?
5. Are boxed `Long` types used to detect missing numeric fields?
6. Are price units and currencies clearly defined?
7. Is behavior specified for blank, null, and missing fields?
8. Are string, body, and document sizes bounded?
9. Are immutable IDs separated from mutable display names?
10. Are delete/recreate identity lifetimes defined?

**Validation and security**

11. Is `@Valid` applied properly on HTTP inputs?
12. Does the service guard non-controller entrypoints?
13. Are path and query SKUs validated?
14. Are negative quantities, prices, and stock rejected before the DB?
15. Are page limits and sort fields constrained?
16. Are safe query builders used instead of raw user operators?
17. Is authentication planned before production?
18. Does tenant identity come from a trusted principal?
19. Are all queries and mutations tenant-scoped where required?
20. Are mass assignment and raw document exposure prevented?
21. Does the runtime use a least-privilege DB account?
22. Are connection URIs, credentials, and TLS protected?
23. Are logs and metrics free of secrets and PII?
24. Are cross-tenant cursors and caches covered by authorization tests?

**CRUD and concurrency**

25. Does Create use atomic unique insert?
26. Does duplicate SKU follow a stable 409 contract?
27. Does GET use an indexed key?
28. Does Update enforce an atomic `expectedVersion` predicate?
29. Does Reserve enforce `stock >= quantity` inside the DB?
30. Do failed conditional writes leave state untouched?
31. Are concurrent reservations proven not to oversell?
32. Does Delete enforce an `expectedVersion` guard?
33. Are stale updates and deletes rejected?
34. Are unguarded read-modify-save cycles avoided for critical mutations?
35. Are automatic `@Version` and manual CAS clearly distinguished?
36. Are `delete→recreate` ABA/generation cases addressed?
37. Is HTTP idempotency distinguished from business idempotency?
38. Are stable operation IDs used for critical side effects?
39. Are unknown commits reconciled after timeouts?
40. Are tombstones/CDC planned if downstream projections exist?

**Resources and load**

41. Are `MongoClient`/`MongoTemplate` reused properly over the app lifecycle?
42. Are caller-opened cursors and sessions closed cleanly?
43. Are per-request client instantiations avoided?
44. Are pool checkout waits and server connections monitored?
45. Are request deadlines aligned with client and DB timeouts?
46. Is in-flight concurrency bounded?
47. Are queues and rate limits tuned to traffic and tenants?
48. Are pagination, cursors, and exports bounded?
49. Are `findAll` and unbounded collection scans avoided?
50. Are response bytes and document sizes capped?
51. Are indexes and projections aligned with query shapes?
52. Are retries bounded with backoff and jitter?
53. Is autoscaling prevented from overwhelming the DB?
54. Are background scans deprioritized from critical traffic?
55. Are graceful shutdown, readiness, and liveness policies defined?
56. Are p95/p99, CPU/I/O, GC, and pool waits observed?
57. Are conflicts, timeouts, and unknown outcomes instrumented?
58. Is there a runbook for saturation and cost spikes?

**Testing and deployment**

59. Do unit tests cover validation and business rules?
60. Do `MockMvc` tests cover HTTP validation?
61. Do integration tests run against real MongoDB or a matching sandbox?
62. Are test DBs isolated from production and real customer data?
63. Are duplicate inserts tested?
64. Are stale CAS and last-unit stock races tested?
65. Are hard deletes and post-delete 404s tested?
66. Are pagination boundaries and deterministic ordering tested?
67. Are invalid paths, malformed JSON, and missing fields tested?
68. Are timeouts and lost ACKs with ambiguous outcomes tested?
69. Are DB unavailability and resource cleanup tested?
70. Are pool saturation and load tested against SLO targets?
71. Is multi-node failover tested if required by the business?
72. Are backward-compatible schema migrations tested?
73. Are indexes managed via migrations instead of ad-hoc auto-creation?
74. Are correlation IDs logged with sanitized `ProblemDetail` responses?
75. Does CI separate fast, integration, and fault tests?
76. Are driver and engine versions recorded on failures?
77. Are deployed resources and version drift monitored?
78. Are backup/restore drills aligned with RPO/RTO?
79. Are auth and tenant privacy requirements reviewed before production?
80. Are deployments gated on correctness, SLO, and security checks?

This is an **application-engineering checklist** for learners implementing the project—not a Markdown Content QA pass. Executing and verifying the test suite happens in your own practice repository.

## 195. Sample API and resource contract

~~~yaml
project:
  name: catalog-crud-lab
  language: Java17
  framework: SpringBoot3
  database: MongoDB
  environment: isolatedLab
  productionReady: false

product:
  id:
    field: sku
    pattern: uppercaseAsciiAndDigitsDotsUnderscoreHyphen
    minLength: 2
    maxLength: 40
    uniqueScope: collection
  name:
    required: true
    maxLength: 120
  priceCents:
    type: integer64
    minimum: 0
    currencySemantics: explicitInRealApplication
  stock:
    type: integer64
    minimum: 0
  version:
    initial: 1
    updateRule: atomicIncrement
  timestamps:
    source: serverClockUTC
    notUsedAsConcurrencyVersion: true

api:
  create:
    method: POST
    path: /api/v1/products
    success: 201
    uniqueConstraint: mongodbId
  get:
    method: GET
    path: /api/v1/products/{sku}
    success: 200
  list:
    method: GET
    path: /api/v1/products
    maxPageSize: 100
    sort: skuAscending
    cursor: lastSkuForLab
    snapshotConsistency: notGuaranteed
  update:
    method: PUT
    path: /api/v1/products/{sku}
    fields:
      - name
      - priceCents
    conditional: expectedVersionMustMatch
    conflictStatus: 409
  reserve:
    method: POST
    path: /api/v1/products/{sku}/reservations
    conditions:
      - expectedVersionMustMatch
      - stockAtLeastQuantity
    invariant: stockNeverNegative
    idempotencyLedger: requiredBeforeProduction
  delete:
    method: DELETE
    path: /api/v1/products/{sku}
    conditional: expectedVersionMustMatch
    behavior: hardDeleteForLab
    tombstoneAndGeneration: requiredForReplaySensitiveSystems

validation:
  rejectMissingRequiredFields: true
  rejectNegativePriceAndStock: true
  rejectNegativeOrZeroReserveQuantity: true
  pathSkuValidated: true
  limitBounded: true
  allowArbitraryDatabaseOperators: false
  authenticationAndAuthorization: addBeforeProduction

resources:
  mongoClient:
    lifecycle: springManagedSingleton
    neverCreatePerRequest: true
  cursor:
    ownedByCallerMustBeClosed: true
    useBoundedBatches: true
  connectionPool:
    maxPoolSize: tunedPerPodAndTopology
    poolCheckoutWait: monitored
  deadlines:
    clientAndDatabaseTimeouts: coordinated
    unknownWriteOutcome: reconciled
  concurrency:
    inflightLimit: requiredBeforeHighTraffic
    boundedQueue: requiredBeforeBulkOperations
  backgroundWork:
    rateLimited: true
    separateFromCriticalRequests: recommended
    pauseSwitch: requiredForLongBackfill

errors:
  invalidInput: 400
  notFound: 404
  duplicateKey: 409
  versionConflict: 409
  insufficientStock: 422
  backendUnavailable: 503
  unexpectedError: 500
  response:
    format: ProblemDetail
    code: stable
    credentialsAndInternalStackTrace: prohibited

tests:
  - beanValidation
  - duplicateInsert
  - getAfterCreate
  - staleUpdateRejected
  - twoWritersSameExpectedVersion
  - stockNeverNegative
  - deleteWithFreshVersion
  - keysetPagination
  - invalidPageLimit
  - cursorClosedOnException
  - poolSaturation
  - lostAckAfterCommit
  - databaseUnavailable
  - tenantIsolationAfterSecurityAdded
  - recoveryAndRestore

deploymentGate:
  functionalCrudCorrectness: required
  concurrentSafety: required
  securityAndTenantAuthorization: required
  boundedResources: required
  latencyAndErrorSlo: required
  backupAndRestore: required
~~~

This YAML template is a **contract specification document**, not a runnable configuration file for Spring Boot, MongoDB, Docker, or Maven. Implement and verify every requirement in your target environment.

## 196. Runbook when the CRUD API overloads the database

~~~text
TRIGGER
  HTTP p99 rises, Mongo pool waits grow,
  command timeout or DB CPU/IO saturation increases.

CONTAIN
  1. Restrict noncritical scans, exports and bulk jobs.
  2. Enforce bounded page sizes and query allowlists.
  3. Throttle retries and clients within business policy.
  4. Preserve critical writes, data integrity and logs.

DIAGNOSE
  5. Check connection pool checkout and active operations.
  6. Identify slow query shapes and missing indexes.
  7. Measure database CPU/IO/cache/replication lag.
  8. Check recent deploy and traffic changes.
  9. Inspect request size, concurrency and GC pauses.

RECOVER
 10. Fix query/index/config or reduce load safely.
 11. Reconcile writes with unknown outcomes.
 12. Confirm no stale overwrite, oversell or data loss.
 13. Observe p95/p99, successful throughput and retries.
 14. Restore background traffic progressively.

PREVENT
 15. Add regression tests and capacity guardrails.
 16. Document the maximum supported load, failover behavior
     and next review threshold.
~~~

Never treat bumping `maxPoolSize` from 30 to 3,000 as an automatic fix: when a database is saturated, allowing more concurrent queries only worsens contention.

## 197. Runbook when CRUD data is corrupted

~~~text
TRIGGER
  Duplicate identity, stale overwrite, negative stock,
  cross-tenant exposure or missing record after mutation.

CONTAIN
  Pause affected write path or cutover; preserve logs.
  Protect business operations from new side effects.
  Do not silently rewrite authoritative records.

INVESTIGATE
  Identify source of truth, key, generation and version.
  Compare request ID/expectedVersion with committed state.
  Check conditional mutation and unique constraints.
  Check timeout/retry/idempotency ledger and driver behavior.
  Check query tenant predicates and authorization.
  Check CDC/search/cache if projections are involved.

REPAIR
  Reconcile from authoritative history/ledger.
  Apply version-aware, approved corrections.
  Rebuild projections and validate deleted records.
  Confirm invariants and privacy constraints.

PREVENT
  Reproduce minimal failing history.
  Add deterministic regression and concurrent/fault tests.
  Review schema, index, query and resource settings.
~~~

During a real data incident, preserve forensic evidence and follow incident-response policies—never improvise repairs with ad-hoc `updateMany` commands in production.

## 198. Conclusion

A Java–NoSQL CRUD flow is far more than **four HTTP methods and a few database calls**. It is an end-to-end contract spanning input validation, durable data invariants, and operational resources.

Key takeaways:

- **DTOs + Bean Validation** protect input shape, types, and ranges, without replacing business validation or authorization.
- **Unique `_id` and atomic `insert`** protect creation under concurrent requests.
- **`expectedVersion` + atomic conditional updates** block stale overwrites across multiple Java pods.
- **Atomic `stock >= quantity`** protects inventory inside the DB instead of reading and saving in Java.
- **Version-guarded deletes** prevent deleting modified state, though production often needs tombstones and generations.
- **Bounded keyset pagination** protects the API from unbounded collection scans without promising snapshot isolation.
- **`MongoClient` pooling and cursor/session lifecycles** matter just as much as query correctness to avoid resource exhaustion.
- **Timeouts never prove a mutation failed to commit**; business commands with side effects need idempotency and reconciliation.
- **`ProblemDetail` and sanitized errors** communicate outcomes clearly without exposing internals.
- **Integration, concurrency, and resource/fault tests** complement unit tests to prove critical invariants.
- **Auth/tenant isolation, RPO/RTO, observability, and rollout gates** are mandatory before moving a learning prototype to production.

> **Correct CRUD is bounded CRUD:** inputs are validated, business invariants are enforced at write time, resources are bounded and cleaned up, failures are reported honestly, and every consistency promise has an explicit scope.

After finishing the lab, trace a request like `reserve(KB-101, quantity=1, expectedVersion=7)` end-to-end from HTTP down to the MongoDB atomic update, and answer: **who authenticates the request, which fields are validated, which predicate blocks overselling, what error returns if the version changed, where is the connection pool managed, and what does the client do if the response drops after commit?** When you can explain that whole journey backed by code and tests, your foundation for building Java NoSQL CRUD flows is solid.
