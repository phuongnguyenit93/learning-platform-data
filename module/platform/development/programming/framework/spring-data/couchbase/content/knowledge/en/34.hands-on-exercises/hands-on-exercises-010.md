# Building a Reactive WebFlux API Accessing Couchbase

This exercise belongs to the **Hands-on Exercises** chapter of the **SPRING_DATA_COUCHBASE** module. You will build a small order management REST service using **Spring WebFlux + Spring Data Couchbase Reactive**, flowing from the HTTP request to Couchbase and back to the client without switching to blocking calls along the execution path.

Unlike lessons that discuss `Mono`, `Flux`, or repositories in isolation, the outcome here is **an API with a complete data flow**: creating orders, reading by ID, listing by status, confirming orders with optimistic locking (CAS), and deleting orders within demo boundaries—alongside validation, auditing, query indexes, controller tests, and integration tests. It also highlights common pitfalls: KV repositories vs. SQL++ queries, missing indexes/permissions, tenant leakage, calling `block()` on the event loop, retries creating duplicate orders, and ambiguous mutation outcomes after timeouts.

## 1. Final Deliverable

Build endpoints under `/api/orders`:

| HTTP | Endpoint | Function | Reactive Signal |
| --- | --- | --- | --- |
| `POST` | `/api/orders` | Create order in `NEW` status | `Mono<ResponseEntity<OrderResponse>>` |
| `GET` | `/api/orders/{id}` | Read order by key | `Mono<OrderResponse>` |
| `GET` | `/api/orders?status=NEW` | List orders by status | `Flux<OrderResponse>` |
| `PATCH` | `/api/orders/{id}/confirm` | Transition `NEW → CONFIRMED` | `Mono<OrderResponse>` |
| `DELETE` | `/api/orders/{id}` | Delete order within demo scope | `Mono<Void>` |

Sample response from POST:

```json
{
  "id": "order::ca21a8d5-89d4-4b4f-9ec9-564ec365a371",
  "tenantId": "tenant-demo",
  "sku": "BOOK-100",
  "quantity": 2,
  "status": "NEW",
  "cas": 1718108352145190912,
  "createdAt": "2026-11-25T03:00:00Z",
  "updatedAt": "2026-11-25T03:00:00Z",
  "createdBy": "service:demo-webflux",
  "updatedBy": "service:demo-webflux"
}
```

Actual `id`, CAS, and timestamp values **differ on every run**; this is merely a schema sample. CAS is an opaque server token, not a `+1` sequence counter. Creating an order does not automatically publish events or send emails; cross-system integration requires dedicated transactions/outboxes.

### Passing Criteria

- HTTP endpoints accept JSON and return `201/200/204` or appropriate `400/404/409` errors.
- All controller and service methods compose `Mono`/`Flux` without manual `block()`/`subscribe()`.
- Documents are persisted in `shop_test.commerce.orders`.
- Both KV `findById` and SQL++ status queries work.
- Two writers presenting stale CAS cannot silently overwrite each other.
- Auditing metadata is populated through Spring Data reactive mapping.
- Unit/slice tests and at least one real-Couchbase integration test exist.

## 2. Architecture and Request Lifecycle

```mermaid
flowchart TD
    A["HTTP client"] --> B["WebFlux OrderController"]
    B --> C["Validation of Mono body"]
    C --> D["OrderService"]
    D --> E["ReactiveOrderRepository"]
    E --> F["Reactive Couchbase mapping + auditing"]
    F --> G["Couchbase Java SDK async"]
    G --> H["shop_test.commerce.orders"]
    H --> G
    G --> E
    E --> D
    D --> B
    B --> I["Mono/Flux → Reactor Netty response"]
```

When calling `POST /api/orders`:

1. Spring WebFlux reads the request body and deserializes `CreateOrderRequest`.
2. Jakarta Bean Validation validates `sku` and `quantity`.
3. The Controller invokes the service returning `Mono<OrderDocument>`.
4. Upon subscription, the service constructs a new entity and invokes the reactive repository.
5. Spring Data converts the entity to Couchbase JSON, populates auditing fields, and uses `@Version` for CAS management.
6. The SDK performs the mutation asynchronously; the publisher emits the entity or an error.
7. The Controller maps to `OrderResponse` and Spring WebFlux writes the HTTP response.

No thread is held waiting on the database as with `Thread.sleep`/`block()`. **Reactive does not magically make Couchbase faster**: you still need indexes, proper permissions, and efficient queries.

## 3. Version Choices and Tool Preparation

For consistency across snippets, this guide uses:

| Component | Exercise Choice |
| --- | --- |
| Java | JDK 17+ |
| Spring Boot | **3.5.6** — a concrete 3.5.x release for reproducibility |
| Spring WebFlux | Spring Boot 3.5.6 BOM |
| Spring Data Couchbase Reactive | BOM-managed starter, Spring Data Couchbase 5.5.x line |
| Couchbase Java SDK | Managed by Spring Boot BOM / Spring Data |
| Couchbase Server | A release supporting collections and Query Service, e.g., supported Server 7.x |
| Build | Gradle Groovy DSL |
| Testing | JUnit 5, `WebTestClient`, `StepVerifier`, Couchbase Testcontainers |

**Do not treat this table as a permanent compatibility matrix.** On Boot 4.x, test/config APIs, packages, and dependency versions may differ. Before upgrading releases, consult the Spring Boot BOM, Spring Data Couchbase reference, Java SDK–Server compatibility matrix, and re-run integration tests.

Prerequisites:

- JDK and Gradle wrapper compatible with Boot 3.5.
- Docker + Testcontainers **or** a local/test Couchbase cluster.
- Bucket, Scope, Collection, and Query Index provisioned as described below.
- A Couchbase account with KV read/write and SQL++ `SELECT` permissions on the target collection.
- HTTP client such as `curl` or Postman.

## 4. Project Structure

```text
couchbase-webflux-lab/
├── build.gradle
├── settings.gradle
└── src/
    ├── main/
    │   ├── java/com/example/couchbasewebflux/
    │   │   ├── CouchbaseWebfluxApplication.java
    │   │   ├── config/
    │   │   │   └── DemoAuditingConfig.java
    │   │   └── order/
    │   │       ├── OrderStatus.java
    │   │       ├── OrderDocument.java
    │   │       ├── ReactiveOrderRepository.java
    │   │       ├── CreateOrderRequest.java
    │   │       ├── OrderResponse.java
    │   │       ├── OrderService.java
    │   │       └── OrderController.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/com/example/couchbasewebflux/
            ├── order/OrderControllerWebFluxTest.java
            ├── order/OrderServiceTest.java
            └── OrderApiIntegrationTest.java
```

All Java classes reside in subpackages of `com.example.couchbasewebflux` so `@SpringBootApplication` performs default component and repository scanning. Placing entities or repositories outside this root package requires explicit scan configuration rather than assuming repositories are broken.

## 5. Creating `build.gradle`

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.6'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase-reactive'
    implementation 'org.springframework.boot:spring-boot-starter-validation'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'

    // Spring Boot 3.5 typically manages Testcontainers 1.x:
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Create `settings.gradle`:

```groovy
rootProject.name = 'couchbase-webflux-lab'
```

Two starters are critical:

- `spring-boot-starter-webflux` brings in WebFlux, Reactor, and the reactive HTTP server.
- `spring-boot-starter-data-couchbase-reactive` brings in Spring Data Couchbase Reactive and the BOM-aligned SDK.

**Do not** add `spring-boot-starter-web` to this example: when both WebMVC and WebFlux are on the classpath, Boot may default to servlet mode, breaking the intended architecture and tests.

`reactor-test` belongs in `testImplementation`, not runtime dependencies. Boot 3.5 uses Testcontainers 1.x per its BOM; with Testcontainers 2.x, artifact/module coordinates can change and must be aligned together—never copy 2.x imports into a 1.x setup.

## 6. Creating the Keyspace and Query Index in Couchbase

In Couchbase Query Workbench (using a **setup/admin identity** in the test environment), create:

```sql
CREATE SCOPE `shop_test`.`commerce`;

CREATE COLLECTION `shop_test`.`commerce`.`orders`;

CREATE INDEX `ix_orders_tenant_status`
ON `shop_test`.`commerce`.`orders`
    (tenantId, status, `_class`);
```

Bucket `shop_test` must **already exist**, provisioned with KV, Query, and Index Services per cluster configuration. These DDL statements are for **initial setup**; when the scope, collection, or index already exists, check beforehand or use version-appropriate idempotent migrations instead of re-running blindly.

Why is an index needed? `findById(id)` is a KV lookup by document key, whereas `findByTenantIdAndStatus(...)` executes a SQL++ query and requires an index. By default, Spring Data Couchbase may append a `_class` type discriminator to predicates; indexing `tenantId`, `status`, and `_class` is a sensible starting point without replacing production query-plan verification.

**Never create a broad `PRIMARY INDEX` in production just so "every query works."** Observe real queries and design indexes around your workload.

### Least-Privilege Permissions

The application account needs KV read/write on `shop_test.commerce.orders` and `query_select` if running SQL++ finders. The index-creation account should be a **separate migration/setup identity**, not the REST service's runtime account.

| Code Path | Service | Typical Permission Needed |
| --- | --- | --- |
| `repository.findById(id)` | KV | `data_reader` |
| `repository.save(entity)` | KV | `data_writer` and required lookup permissions |
| `repository.findByTenantIdAndStatus` | SQL++ Query | `query_select` |
| `CREATE INDEX` during setup | Query Index | `query_manage_index` |
| `DELETE` via repository | KV | Write/delete permissions per RBAC |

Verify exact roles and scopes against your Couchbase Server version; never give runtime apps Full Admin credentials just to silence Query errors.

## 7. `application.yml` and Environment Variables

```yaml
server:
  port: 8080

spring:
  couchbase:
    connection-string: ${CB_CONN_STR:couchbase://127.0.0.1}
    username: ${CB_USER:orders_app}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET:shop_test}
```

In the YAML above, `${...}` denotes **Spring property placeholders** when saved in a real file; the default `couchbase://127.0.0.1` is strictly for local use. When connecting to Couchbase Capella or TLS-enabled clusters, use `couchbases://...` and configure trust stores per your SDK/Boot version.

Set environment variables before running:

```bash
export CB_CONN_STR="couchbase://127.0.0.1"
export CB_USER="orders_app"
export CB_PASSWORD="replace-with-test-secret"
export CB_BUCKET="shop_test"

./gradlew bootRun
```

These commands are **for learners** running in a shell with a Gradle wrapper; no build is executed during this STEP 4 authoring task. In Windows PowerShell, set `$env:CB_USER = "orders_app"` and similarly for the remaining variables.

Never commit credentials, print passwords in logs, or point this exercise at a production bucket.

## 8. Application Entry Point

```java
package com.example.couchbasewebflux;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CouchbaseWebfluxApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            CouchbaseWebfluxApplication.class, args
        );
    }
}
```

Placing this class in the root package lets Boot scan controllers, services, and repositories in `order` and configuration in `config`. You do not need to extend `AbstractCouchbaseConfiguration` when using Boot's basic auto-configuration; if configuring custom `CouchbaseClientFactory` beans or multiple buckets, verify precedence between custom beans and auto-configuration.

## 9. Defining Order Status

```java
package com.example.couchbasewebflux.order;

public enum OrderStatus {
    NEW,
    CONFIRMED
}
```

We allow only the `NEW` → `CONFIRMED` transition. The aim is not modeling a full order domain, but illustrating a **read–validate–mutate–save** reactive chain with CAS.

## 10. `OrderDocument` Entity and Couchbase Mapping

```java
package com.example.couchbasewebflux.order;

import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String sku;
    private int quantity;
    private OrderStatus status;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    protected OrderDocument() {
        // Spring Data mapping constructor.
    }

    public OrderDocument(
            String id, String tenantId,
            String sku, int quantity) {
        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.quantity = quantity;
        this.status = OrderStatus.NEW;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus value) { status = value; }

    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getUpdatedBy() { return updatedBy; }
}
```

Key points to understand:

- `@Document` marks the Couchbase entity; `@Scope`/`@Collection` select the keyspace **inside the configured bucket**.
- `@Id` holds the key: `order::<UUID>`.
- `@Version Long` uses CAS for optimistic locking. On new entities, `version == null` drives new-state detection; never increment it manually.
- `@CreatedDate`/`@LastModifiedDate` and auditor fields are populated when reactive auditing is enabled and documents pass through the Spring Data entity mapping lifecycle.
- The Java entity carries metadata properties, whereas raw JSON may not contain `id`/`version` as regular fields: ID and CAS are Couchbase metadata. Verify using raw SDK `GET`.
- Use `Instant` for timestamps; actual JSON representation depends on converter/version.

**This is a demo entity**, not a production e-commerce schema. Real systems must enforce domain invariants, currencies, inventory, multi-tenancy, audit history, transactions/outboxes, and schema migrations.

## 11. `ReactiveCouchbaseRepository`

```java
package com.example.couchbasewebflux.order;

import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByTenantIdAndStatus(
        String tenantId, OrderStatus status);
}
```

Built-in methods (via the repository abstraction):

- `Mono<OrderDocument> save(OrderDocument entity)`.
- `Mono<OrderDocument> findById(String id)`.
- `Mono<Boolean> existsById(String id)`.
- `Mono<Void> delete(OrderDocument entity)` / `deleteById(String id)`.
- Derived finder `Flux<OrderDocument> findByTenantIdAndStatus(...)`.

Key-based methods typically use KV; derived queries use SQL++. Never skip indexes or query permissions simply because `findById` works.

## 12. Request DTO and Bean Validation

```java
package com.example.couchbasewebflux.order;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record CreateOrderRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}
```

Valid example:

```json
{"sku":"BOOK-100","quantity":2}
```

Invalid example:

```json
{"sku":"  ","quantity":0}
```

Spring WebFlux supports `@Valid @RequestBody Mono<CreateOrderRequest>`. On validation failure, it responds with HTTP `400 Bad Request` by default (typically via `WebExchangeBindException`); method-level constraints may emit `HandlerMethodValidationException`.

**Never deserialize request bodies directly into `OrderDocument`**: callers could supply `id`, `tenantId`, `createdBy`, or CAS to bypass application policies. DTOs expose only fields the client is allowed to control.

## 13. Response DTO and Separating the Entity from the API

```java
package com.example.couchbasewebflux.order;

import java.time.Instant;

public record OrderResponse(
    String id,
    String tenantId,
    String sku,
    int quantity,
    OrderStatus status,
    Long cas,
    Instant createdAt,
    Instant updatedAt,
    String createdBy,
    String updatedBy
) {
    public static OrderResponse from(OrderDocument doc) {
        return new OrderResponse(
            doc.getId(),
            doc.getTenantId(),
            doc.getSku(),
            doc.getQuantity(),
            doc.getStatus(),
            doc.getVersion(),
            doc.getCreatedAt(),
            doc.getUpdatedAt(),
            doc.getCreatedBy(),
            doc.getUpdatedBy()
        );
    }
}
```

Including `cas` in the response aids inspection in this lab. **In production**, use `ETag`/`If-Match` or a dedicated concurrency token and control which metadata is exposed to clients. Never accept a client-supplied CAS and treat it as a substitute for authorization.

## 14. Enabling Reactive Auditing for the Demo Environment

```java
package com.example.couchbasewebflux.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;
import reactor.core.publisher.Mono;

@Configuration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "demoAuditor"
)
public class DemoAuditingConfig {

    @Bean("demoAuditor")
    ReactiveAuditorAware<String> demoAuditor() {
        return () -> Mono.just("service:demo-webflux");
    }
}
```

A fixed auditor bean is appropriate only for a **single-tenant demo**. It does not mean requests were submitted by an authenticated user. In production, `ReactiveAuditorAware` must read the actor from `ReactiveSecurityContextHolder` or a trusted job context—never trust a public client's `X-Actor` header.

Auditing actor and timestamps are save-time metadata, **not** replacements for authorization or business invariants. Direct SDK calls or SQL++ DML bypass Spring Data auditing callbacks.

## 15. Service Processing Orders with Reactive Chains

This is the core of the exercise. The service keeps a fixed **demo tenant** rather than reading tenant from client-supplied request bodies or headers.

```java
package com.example.couchbasewebflux.order;

import java.util.Objects;
import java.util.UUID;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class OrderService {

    static final String DEMO_TENANT = "tenant-demo";

    private final ReactiveOrderRepository orders;

    public OrderService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    public Mono<OrderDocument> create(CreateOrderRequest input) {
        return Mono.defer(() -> {
            if (input == null ||
                    input.sku() == null ||
                    input.sku().isBlank() ||
                    input.quantity() < 1) {

                return Mono.error(
                    new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Invalid order data"
                    )
                );
            }

            OrderDocument entity = new OrderDocument(
                "order::" + UUID.randomUUID(),
                DEMO_TENANT,
                input.sku().trim(),
                input.quantity()
            );

            return orders.save(entity);
        });
    }

    public Mono<OrderDocument> get(String id) {
        return orders.findById(id)
            .filter(order ->
                DEMO_TENANT.equals(order.getTenantId())
            )
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Order not found"
                )
            ));
    }

    public Flux<OrderDocument> list(OrderStatus status) {
        return orders.findByTenantIdAndStatus(
            DEMO_TENANT, Objects.requireNonNull(status)
        );
    }

    public Mono<OrderDocument> confirm(String id) {
        return get(id)
            .flatMap(current -> {
                if (current.getStatus() != OrderStatus.NEW) {
                    return Mono.error(
                        new ResponseStatusException(
                            HttpStatus.CONFLICT,
                            "Only NEW orders can be confirmed"
                        )
                    );
                }

                current.setStatus(OrderStatus.CONFIRMED);

                return orders.save(current)
                    .onErrorMap(
                        OptimisticLockingFailureException.class,
                        error -> new ResponseStatusException(
                            HttpStatus.CONFLICT,
                            "Order was modified concurrently",
                            error
                        )
                    );
            });
    }

    public Mono<Void> delete(String id) {
        return get(id)
            .flatMap(orders::delete);
    }
}
```

### Reading Every Operator Carefully

- `Mono.defer(...)` generates the UUID/entity only upon subscription. This provides **lazy construction**, though resubscribing/retrying after a timeout can generate a fresh UUID. This demo has not yet implemented idempotent `POST`.
- `orders.findById(id)` emits `Mono<OrderDocument>` when present or `Mono.empty()` when missing.
- `filter(...)` acts as the **service-level tenant guard** for the demo. Multi-tenant apps must authenticate the principal/tenant upfront and enforce isolation across all Query/SDK paths rather than relying on this filter alone.
- `switchIfEmpty(Mono.error(...))` turns missing orders (or those outside the demo tenant) into HTTP `404`.
- `flatMap(...)` chains the read into the subsequent write sequentially rather than executing concurrently like `Mono.zip(read, write)`.
- `onErrorMap(OptimisticLockingFailureException.class, ...)` maps CAS conflicts to HTTP `409` without swallowing other database errors.
- `delete(current)` illustrates deleting after loading and checking tenant; **never assume every version/API executes a CAS-conditional delete**. When strict race protection on deletes is needed, use conditional remove or transactions and test it.

### Never Blindly Retry Optimistic Locks

If A and B confirm concurrently:

1. A and B load the `NEW` order with the same CAS.
2. A saves `CONFIRMED` successfully.
3. B's save with the stale CAS fails, or B reloads and sees `CONFIRMED`.
4. B receives `409 Conflict` in this demo.

Never slap `retry(10)` onto every error: retrying a `create` publisher can create duplicate orders, and retrying a stale save without reloading and re-validating state can violate business transitions. True idempotent APIs need stable command IDs / idempotency keys.

## 16. `OrderController`: Connecting Publishers Without Blocking

```java
package com.example.couchbasewebflux.order;

import java.net.URI;

import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public Mono<ResponseEntity<OrderResponse>> create(
            @Valid @RequestBody Mono<CreateOrderRequest> body) {

        return body
            .flatMap(service::create)
            .map(saved ->
                ResponseEntity.created(
                    URI.create("/api/orders/" + saved.getId())
                ).body(OrderResponse.from(saved))
            );
    }

    @GetMapping("/{id}")
    public Mono<OrderResponse> get(@PathVariable String id) {
        return service.get(id)
            .map(OrderResponse::from);
    }

    @GetMapping
    public Flux<OrderResponse> list(
            @RequestParam OrderStatus status) {

        return service.list(status)
            .map(OrderResponse::from);
    }

    @PatchMapping("/{id}/confirm")
    public Mono<OrderResponse> confirm(
            @PathVariable String id) {

        return service.confirm(id)
            .map(OrderResponse::from);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public Mono<Void> delete(@PathVariable String id) {
        return service.delete(id);
    }
}
```

**No `subscribe()` or `block()` calls.** The framework subscribes to the returned publisher to drive the HTTP response. Publishers may emit error signals; WebFlux translates `ResponseStatusException` into the corresponding HTTP status.

### Empty Request Bodies

`@RequestBody` is required by default; WebFlux returns `400` when the body is missing. With `Mono<CreateOrderRequest>`, `@Valid` triggers validation upon deserialization. Adding method-level parameter constraints can change the exception type; verify `WebExchangeBindException` vs. `HandlerMethodValidationException` for your Spring Framework version.

### Why Not Return Entities Directly?

Response DTOs prevent accidentally leaking internal fields when schema fields or credentials are added later. They also keep the API contract independent of Couchbase internals like `_class` or CAS.

## 17. Running the App and Testing `POST`

After provisioning the bucket/scope/collection/index, permissions, and environment variables above:

```bash
./gradlew bootRun
```

Send a request:

```bash
curl -i -X POST "http://localhost:8080/api/orders" \
  -H "Content-Type: application/json" \
  -d '{"sku":"BOOK-100","quantity":2}'
```

Expected:

- `HTTP/1.1 201 Created`.
- `Location: /api/orders/order::<uuid>` header.
- Body has `status: "NEW"`, `tenantId: "tenant-demo"`.
- `createdBy`/`updatedBy` are `service:demo-webflux` if auditing is active.
- `cas` is non-null. Never assert a hardcoded CAS value.

If the API returns `500` due to connection, index, or permission issues, **never** turn errors into empty responses; consult the troubleshooting section at the end.

## 18. Reading by ID and `404`

Use the ID returned by `POST`:

```bash
curl -i "http://localhost:8080/api/orders/order::ca21a8d5-89d4-4b4f-9ec9-564ec365a371"
```

The UUID in the URL above is **illustrative**; substitute the actual ID returned by your `POST` request. Expect HTTP `200` and the matching entity.

Test a missing key:

```bash
curl -i "http://localhost:8080/api/orders/order::missing-test"
```

Expect HTTP `404`. Because `findById` uses KV, this test does not prove the SQL++ Query Service or indexes are ready.

### Verifying Directly via SDK KV

In test code, after `POST` completes you can call the Java SDK:

```java
var result = sdkCluster.bucket("shop_test")
    .scope("commerce")
    .collection("orders")
    .get(orderId);

var raw = result.contentAsObject();

assertEquals("BOOK-100", raw.getString("sku"));
assertEquals("tenant-demo", raw.getString("tenantId"));
```

This is an **integration test snippet**, not standalone Java; it assumes `sdkCluster` and fixture `orderId`. Purpose: confirm data resides in the **exact target keyspace**, rather than `save` and `findById` both hitting the wrong collection.

## 19. Listing by Status: This Is SQL++, Not KV GET

```bash
curl -i "http://localhost:8080/api/orders?status=NEW"
```

Expect a JSON array of `NEW` orders for the demo tenant. Conceptually, the derived repository query generates SQL++ equivalent to:

```sql
SELECT o.*
FROM `shop_test`.`commerce`.`orders` AS o
WHERE o.tenantId = "tenant-demo"
  AND o.status = "NEW";
```

This SQL++ **illustrates the filter semantics**, not the verbatim statement Spring Data generates. The framework also adds ID/CAS metadata and the type discriminator. If `query_select` or the index is missing, `findById` still succeeds while `GET ?status=NEW` fails.

### Read-After-Write and Index Lag

SQL++ secondary indexes update asynchronously. A `POST` returning `201` does not mean a `SELECT` under default scan consistency sees the document **immediately**. In this lab:

- Verify raw KV `GET` right after `POST`.
- When testing list endpoints, wait for Query Indexes to be `ONLINE` and use suitable consistency (e.g., `REQUEST_PLUS` in Template queries) or bounded polling per contract.
- Never insert a fixed `Thread.sleep(100)` assuming all CI environments behave identically.

### Never Return Unbounded Lists in Production

The demo list endpoint returns all matching rows. Production APIs must enforce pagination, limits, sorting, and tenant filters with bounded results. A `Flux` does not make querying millions of rows "free"; the Query Service still consumes resources.

## 20. `PATCH` Confirm: Read–Validate–Save Chain and CAS

```bash
curl -i -X PATCH \
  "http://localhost:8080/api/orders/order::<real-uuid>/confirm"
```

Replace `<real-uuid>` with the actual UUID. First call expects `HTTP 200`, status `CONFIRMED`, and an updated CAS.

Call a second time:

```bash
curl -i -X PATCH \
  "http://localhost:8080/api/orders/order::<real-uuid>/confirm"
```

Expect `409 Conflict` from the business rule: only `NEW` orders can be confirmed. If two requests run **concurrently** after both load `NEW`, one can hit `409` due to optimistic-lock CAS mismatch—same HTTP status, different cause.

### CAS Is Not a Regular JSON Field

Spring Data Couchbase uses CAS metadata for `@Version`. Never write:

```java
// Wrong: CAS is not a revision counter.
order.setVersion(order.getVersion() + 1);
```

In this example entity, there is no setter for `version`. CAS tokens are assigned by the SDK/server and used by Spring Data when saving existing entities.

### Distinct Response Statuses by Cause

| Scenario | HTTP |
| --- | --- |
| ID missing / outside demo tenant | 404 |
| Already `CONFIRMED`, confirm called again | 409 |
| Stale CAS on save | 409 |
| Invalid create-order request body | 400 |
| Network / Query Service failure | Typically 5xx; inspect root cause |

Never return `404` for every Couchbase error. Missing Query Service permissions or indexes are operational/configuration failures, not "order does not exist."

## 21. `DELETE`: Demo Limitations and TOCTOU Races

```bash
curl -i -X DELETE \
  "http://localhost:8080/api/orders/order::<real-uuid>"
```

Expect `204` if the service finds the order in the demo tenant and deletion completes. Calling again returns `404` because `get(id)` checks existence first.

Note, however, that:

```text
findById -> verify tenant -> delete(entity)
```

is not an atomic cross-step transaction. Another writer can mutate the document between read and delete (**time-of-check to time-of-use**). When conditional deletion is required, use SDK `collection.remove(key, removeOptions().cas(expectedCas))` or transactions, verify authorization/ownership, and check exception mapping for your version. This demo focuses on **reactive chains** rather than treating `delete(entity)` as an absolute authorization/CAS guard.

## 22. Reading with `ReactiveCouchbaseTemplate` Instead of Repository

When you need explicit scope/collection routing or `QueryScanConsistency`, use Template:

```java
package com.example.couchbasewebflux.order;

import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class OrderTemplateLookup {

    private final ReactiveCouchbaseTemplate template;

    public OrderTemplateLookup(
            ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Mono<OrderDocument> getById(String id) {
        return template
            .findById(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .one(id);
    }
}
```

`ReactiveCouchbaseTemplate` also returns publishers; never call `block()` just because Template offers a fluent API. It uses the converters and mapping configured on the Template.

Note: `inScope("commerce")` and `inCollection("orders")` do not switch the bucket on `CouchbaseClientFactory`. Multi-bucket apps must select the matching bucket-level Template/factory and test against raw KV.

## 23. Template SQL++ with `REQUEST_PLUS`

Queries that must immediately read newly written data in integration tests can use `REQUEST_PLUS`:

```java
package com.example.couchbasewebflux.order;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class OrderTemplateQuery {

    private final ReactiveCouchbaseTemplate template;

    public OrderTemplateQuery(
            ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Flux<OrderDocument> list(
            String tenantId, OrderStatus status) {

        Query criteria = Query.query(
            QueryCriteria.where("tenantId").is(tenantId)
                .and("status").is(status.name())
        );

        return template
            .findByQuery(OrderDocument.class)
            .consistentWith(QueryScanConsistency.REQUEST_PLUS)
            .matching(criteria)
            .all();
    }
}
```

This is an **alternative** to repository finders for controlling query consistency. `REQUEST_PLUS` can increase latency; it **does not** fix missing indexes, missing permissions, or wrong keyspaces. In production-like tests, measure p95/p99 query latency and choose scan consistency per use case.

If Template uses different configuration than repositories, test callbacks/auditing and mapping on Template directly—never assume every bean shares identical converters.

## 24. Summary of All Reactive Chains

| API | Operator Chain | Outcome |
| --- | --- | --- |
| Create order | `body.flatMap(service::create).map(toResponse)` | Single response once KV mutation commits. |
| Read by key | `findById.filter(tenant).switchIfEmpty(error).map` | `200` or `404`. |
| List | `findByTenantIdAndStatus.map(toResponse)` | `0..N` `onNext`, then `onComplete`/error. |
| Confirm | `get.flatMap(validate → save).onErrorMap(CAS)` | New state or `409`. |
| Delete | `get.flatMap(delete)` | `Mono<Void>` completion or error. |
| Template query | `findByQuery.consistentWith.matching.all` | SQL++ results at requested index consistency. |

Signal sequence diagram:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as WebFlux
    participant S as OrderService
    participant R as Reactive repository
    participant DB as Couchbase

    C->>W: POST JSON
    W->>W: Validate Mono body
    W->>S: create(request) returns Mono
    W->>R: Subscribe via returned publisher
    R->>DB: KV insert/save
    alt Success
       DB-->>R: Mutation + CAS
       R-->>S: onNext(OrderDocument)
       S-->>W: onNext OrderDocument / onComplete
       W-->>C: 201 Created + JSON
    else Error
       DB-->>R: KV error
       R-->>W: onError(error)
       W-->>C: mapped 4xx/5xx
    end
```

This diagram shows **logical flow**—returning a `Mono` does not mean it executed yet. In WebFlux apps, the framework subscribes to build HTTP responses; in standalone service tests, use `StepVerifier` to subscribe and assert.

## 25. Fast Controller Testing with `@WebFluxTest`

To test HTTP routing, JSON serialization, and validation **without Couchbase**, use a WebFlux test slice with a mocked service.

```java
package com.example.couchbasewebflux.order;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

@WebFluxTest(OrderController.class)
class OrderControllerWebFluxTest {

    @Autowired
    WebTestClient client;

    @MockitoBean
    OrderService service;

    @Test
    void postValidOrderReturns201() {
        OrderDocument saved = new OrderDocument(
            "order::test-1",
            "tenant-demo",
            "BOOK-100",
            2
        );

        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(Mono.just(saved));

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                {"sku":"BOOK-100","quantity":2}
                """)
            .exchange()
            .expectStatus().isCreated()
            .expectHeader()
                .valueEquals("Location", "/api/orders/order::test-1")
            .expectBody()
                .jsonPath("$.id").isEqualTo("order::test-1")
                .jsonPath("$.status").isEqualTo("NEW");

        verify(service).create(any(CreateOrderRequest.class));
    }

    @Test
    void postInvalidOrderReturns400() {
        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                {"sku":" ","quantity":0}
                """)
            .exchange()
            .expectStatus().isBadRequest();

        verifyNoInteractions(service);
    }
}
```

Boot 3.5 uses Spring Test's `@MockitoBean`; Boot's older `@MockBean` is deprecated in newer releases. This is a **slice test**: no repository or Couchbase server runs, so it proves neither auditing nor indexes work.

Note that in mock responses, `createdAt`/`cas` can be `null` because the entity was never persisted. Assert only the HTTP contract. Never mistake a green slice test for proof that the backend persisted a document.

### Additional Test for `GET` / `404`

You can stub:

```java
when(service.get("order::missing"))
    .thenReturn(Mono.error(
        new org.springframework.web.server.ResponseStatusException(
            org.springframework.http.HttpStatus.NOT_FOUND,
            "Order not found"
        )
    ));

client.get()
    .uri("/api/orders/order::missing")
    .exchange()
    .expectStatus().isNotFound();
```

Place this fragment inside the test class above. If endpoints include real security filters, import/test the matching security configuration or test under `@SpringBootTest`; `@WebFluxTest` does not automatically load your entire application security stack.

## 26. Unit Testing `OrderService` with `StepVerifier`

The most important unit test discipline is **never blocking** while verifying publishers and business errors:

```java
package com.example.couchbasewebflux.order;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class OrderServiceTest {

    private final ReactiveOrderRepository repository =
        mock(ReactiveOrderRepository.class);

    private final OrderService service =
        new OrderService(repository);

    @Test
    void createIsLazyAndEmitsOneOrder() {
        when(repository.save(any(OrderDocument.class)))
            .thenAnswer(invocation ->
                Mono.just(invocation.getArgument(0))
            );

        Mono<OrderDocument> publisher =
            service.create(
                new CreateOrderRequest("BOOK-100", 2)
            );

        // Mono.defer: before subscription, repo is not called.
        verifyNoInteractions(repository);

        StepVerifier.create(publisher)
            .assertNext(order -> {
                assertEquals("tenant-demo", order.getTenantId());
                assertEquals(OrderStatus.NEW, order.getStatus());
                assertEquals("BOOK-100", order.getSku());
            })
            .expectComplete()
            .verify(java.time.Duration.ofSeconds(3));

        verify(repository).save(any(OrderDocument.class));
    }

    @Test
    void missingOrderMapsTo404() {
        when(repository.findById("order::missing"))
            .thenReturn(Mono.empty());

        StepVerifier.create(
                service.get("order::missing")
            )
            .expectErrorSatisfies(error -> {
                assertInstanceOf(
                    ResponseStatusException.class, error
                );

                ResponseStatusException responseError =
                    (ResponseStatusException) error;

                assertEquals(
                    HttpStatus.NOT_FOUND,
                    responseError.getStatusCode()
                );
            })
            .verify(java.time.Duration.ofSeconds(3));
    }

    @Test
    void cannotConfirmAlreadyConfirmedOrder() {
        OrderDocument order = new OrderDocument(
            "order::done", "tenant-demo", "BOOK-100", 1
        );
        order.setStatus(OrderStatus.CONFIRMED);

        when(repository.findById("order::done"))
            .thenReturn(Mono.just(order));

        StepVerifier.create(service.confirm("order::done"))
            .expectErrorSatisfies(error -> {
                assertInstanceOf(
                    ResponseStatusException.class, error
                );
                assertEquals(
                    HttpStatus.CONFLICT,
                    ((ResponseStatusException) error)
                        .getStatusCode()
                );
            })
            .verify(java.time.Duration.ofSeconds(3));

        verify(repository, never())
            .save(any(OrderDocument.class));
    }
}
```

These tests **do not touch real Couchbase**. They verify the Reactor chain, state transitions, and failure mapping; they do not prove converters, CAS, Query Indexes, or RBAC. Use the integration tests below to verify database behavior.

### Why Never Call the Service and `assertNotNull(Mono)`?

`service.create(...)` returns a `Mono<OrderDocument>` even without any subscription. Only `StepVerifier.create(...).verify(...)` (or the WebFlux runtime) consumes the publisher and verifies terminal signals.

## 27. Setting Up Integration Tests with Testcontainers

In Spring Boot 3.5, `@ServiceConnection` can automatically create `CouchbaseConnectionDetails` from `CouchbaseContainer`. Skeleton test class (Testcontainers **1.x**, matching Boot 3.5's starter/BOM):

```java
package com.example.couchbasewebflux;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.manager.collection.CollectionSpec;

import java.time.Duration;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.web.reactive.server.WebTestClient;

import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.data.couchbase.bucket-name=shop_test"
)
@AutoConfigureWebTestClient
@Testcontainers
class OrderApiIntegrationTest {

    @Container
    @ServiceConnection
    static CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:7.6.2")
        ).withBucket(new BucketDefinition("shop_test"));

    static Cluster setupCluster;

    @Autowired
    WebTestClient client;

    @BeforeAll
    static void prepareSchema() {
        setupCluster = Cluster.connect(
            couchbase.getConnectionString(),
            couchbase.getUsername(),
            couchbase.getPassword()
        );

        Bucket bucket = setupCluster.bucket("shop_test");
        bucket.waitUntilReady(Duration.ofSeconds(60));

        var manager = bucket.collections();

        // For a fresh test bucket in an isolated container.
        manager.createScope("commerce");
        manager.createCollection(
            CollectionSpec.create("orders", "commerce")
        );

        setupCluster.query("""
            CREATE INDEX ix_orders_tenant_status
            ON `shop_test`.`commerce`.`orders`
                (tenantId, status, `_class`)
            """);
    }

    @AfterAll
    static void stopSetupClient() {
        if (setupCluster != null) {
            setupCluster.disconnect();
        }
    }

    // @Test methods follow below.
}
```

**Read carefully before copying:**

- `couchbase/server:7.6.2` is a real image tag, though CI/production-like tests should use an organization-approved release image pinned by digest when required.
- Static `@Container` launches via the JUnit Testcontainers extension; `@BeforeAll` creates the scope, collection, and index on a **fresh test bucket**.
- `CollectionSpec.create("orders","commerce")` works across multiple SDK 3.x lines; in newer SDKs it may be deprecated in favor of `createCollection(scope, collection)`. Check Javadocs for your resolved version.
- If containers are reused or setup runs multiple times, `createScope`/`createCollection`/`CREATE INDEX` can throw already-exists errors. Use idempotent provisioning or pre-checks in real suites—**never swallow every exception and mark setup PASS**.
- Indexes may take time to become `ONLINE`. Never hardcode a sleep assuming Query Service is ready immediately after `CREATE INDEX`; add a bounded readiness probe before derived-query tests.
- `@ServiceConnection` can override normal credential properties. Testcontainers defaults to setup/admin credentials; **do not treat these tests as proof of least-privilege RBAC**. To test RBAC, create a restricted user and connect with those credentials.

**Never run provisioning or index DDL inside a runtime REST application.** Setup belongs strictly in an authorized test harness or migration pipeline.

## 28. Integration Test: `WebTestClient` `POST` → `GET` → SDK Oracle

Add this method to `OrderApiIntegrationTest` after schema setup:

```java
@Test
void createAndReadUsesExpectedKeyspace() {
    var created = client.post()
        .uri("/api/orders")
        .header("Content-Type", "application/json")
        .bodyValue("""
            {"sku":"BOOK-100","quantity":2}
            """)
        .exchange()
        .expectStatus().isCreated()
        .expectBody(
            com.example.couchbasewebflux.order.OrderResponse.class
        )
        .returnResult()
        .getResponseBody();

    org.junit.jupiter.api.Assertions.assertNotNull(created);

    String id = created.id();

    try {
        client.get()
            .uri("/api/orders/{id}", id)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sku").isEqualTo("BOOK-100")
            .jsonPath("$.status").isEqualTo("NEW");

        var raw = setupCluster.bucket("shop_test")
            .scope("commerce")
            .collection("orders")
            .get(id)
            .contentAsObject();

        org.junit.jupiter.api.Assertions.assertEquals(
            "tenant-demo",
            raw.getString("tenantId")
        );

        org.junit.jupiter.api.Assertions.assertEquals(
            "service:demo-webflux",
            raw.getString("createdBy")
        );

    } finally {
        setupCluster.bucket("shop_test")
            .scope("commerce")
            .collection("orders")
            .remove(id);
    }
}
```

This **method adds onto the integration test class** above. It exercises the HTTP contract with `WebTestClient`, then reads **raw KV from the exact `bucket.scope.collection`** via the SDK to catch cases where repository `save` and `findById` both hit the wrong collection.

### Limitations and Cleanup Precautions

- If `POST` succeeded while the response was lost on timeout, the client does not know the server-generated ID. Production APIs need idempotency keys, test-only key prefixes, or fixture ledgers.
- `finally remove(id)` belongs strictly in a **dedicated test bucket** verified as non-production. Never use it in production.
- In parallel CI tests, isolate by run IDs/owners and cleanup guards rather than deleting keys from untrusted sources.
- Index readiness does not directly affect KV `POST`/`GET`, yet it affects list `GET`.

## 29. Integration Test: `GET` List by Status

After seeding order(s), test the endpoint:

```java
@Test
void listByStatusReturnsOrderFromTest() {
    var created = client.post()
        .uri("/api/orders")
        .header("Content-Type", "application/json")
        .bodyValue("""
            {"sku":"PENCIL-200","quantity":1}
            """)
        .exchange()
        .expectStatus().isCreated()
        .expectBody(
            com.example.couchbasewebflux.order.OrderResponse.class
        )
        .returnResult()
        .getResponseBody();

    org.junit.jupiter.api.Assertions.assertNotNull(created);

    try {
        // Requires Query Index to be ONLINE.
        client.get()
            .uri("/api/orders?status=NEW")
            .exchange()
            .expectStatus().isOk()
            .expectBodyList(
                com.example.couchbasewebflux.order.OrderResponse.class
            )
            .value(rows ->
                org.junit.jupiter.api.Assertions.assertTrue(
                    rows.stream().anyMatch(
                        row -> created.id().equals(row.id())
                    )
                )
            );
    } finally {
        setupCluster.bucket("shop_test")
            .scope("commerce")
            .collection("orders")
            .remove(created.id());
    }
}
```

**Important limitation:** with a derived repository method using default SQL++ scan consistency, this test can flake **immediately after a KV write** due to index lag even when data is intact. To make tests deterministic:

1. Wait until the index is `ONLINE`.
2. Use APIs/query configurations supporting `REQUEST_PLUS` or mutation-state consistency.
3. Or use bounded eventual polling in the integration test with an explicit deadline and error classification.

Never hardcode `Thread.sleep(100)` or weaken the assertion to "the list may be empty" just to keep CI green.

Furthermore, parallel tests can create multiple `NEW` orders under the demo tenant. Therefore assert `anyMatch(id)`—**never assert list size equals 1** unless every test has its own tenant or keyspace.

## 30. Integration Test: Confirm and Real CAS

Seed a new order, read two independent snapshots via the repository, and intentionally save with the stale CAS. Keep the **entire test reactive** without `block()`:

```java
// Method snippet inside @SpringBootTest with seeded key id:
Mono<OrderDocument> staleWrite = Mono.zip(
        repository.findById(id),
        repository.findById(id)
    )
    .flatMap(pair -> {
        OrderDocument first = pair.getT1();
        OrderDocument second = pair.getT2();

        org.junit.jupiter.api.Assertions.assertEquals(
            first.getVersion(), second.getVersion()
        );

        first.setStatus(OrderStatus.CONFIRMED);
        second.setStatus(OrderStatus.CONFIRMED);

        // Save sequentially: second still carries the stale CAS.
        return repository.save(first)
            .then(repository.save(second));
    });

reactor.test.StepVerifier.create(staleWrite)
    .expectErrorMatches(this::isOptimisticLockConflict)
    .verify(java.time.Duration.ofSeconds(10));

reactor.test.StepVerifier.create(repository.findById(id))
    .assertNext(stored ->
        org.junit.jupiter.api.Assertions.assertEquals(
            OrderStatus.CONFIRMED, stored.getStatus()
        )
    )
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

**This is a test-design snippet**, not a complete method: supply `repository`, seeded `id`, cleanup, `Mono` imports, and the `isOptimisticLockConflict` matcher. Both reads inside `Mono.zip` must produce **two independent entity instances** sharing the same CAS; `flatMap` starts saving only once both reads finish, and `.then(...)` sequences the two saves. The key is loading both snapshots **before** the first save.

### Never Assert CAS Increments by 1

Couchbase CAS is opaque. Compare expected stale vs. fresh values rather than computing `version++`. With `@Version Long`, Spring Data may translate CAS mismatch into `OptimisticLockingFailureException` or wrap SDK causes depending on release. Your matcher must recognize optimistic locking specifically rather than matching every exception.

### Testing `PATCH` via `WebTestClient`

Add an HTTP test:

```java
client.patch()
    .uri("/api/orders/{id}/confirm", id)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status").isEqualTo("CONFIRMED");

client.patch()
    .uri("/api/orders/{id}/confirm", id)
    .exchange()
    .expectStatus().isEqualTo(409);
```

This tests domain state transitions—**distinct** from repository-level concurrent stale-CAS conflict tests.

## 31. Testing `ReactiveCouchbaseTemplate` with `StepVerifier`

In a test injecting `ReactiveCouchbaseTemplate template`:

```java
String id = "order::" + java.util.UUID.randomUUID();

OrderDocument sample = new OrderDocument(
    id, "tenant-demo", "NOTE-300", 3
);

reactor.test.StepVerifier.create(
        template.upsertById(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .one(sample)
            .flatMap(saved ->
                template.findById(OrderDocument.class)
                    .inScope("commerce")
                    .inCollection("orders")
                    .one(saved.getId())
            )
    )
    .assertNext(found -> {
        org.junit.jupiter.api.Assertions.assertEquals(
            "NOTE-300", found.getSku()
        );
    })
    .expectComplete()
    .verify(java.time.Duration.ofSeconds(10));
```

Clean up test-only keys after verification. `upsertById` has create-or-replace semantics: never use it in place of `insertById` when duplicate keys must be rejected.

**Never call `assertNotNull(template...one(entity))` and assume the DB mutated.** Constructing a publisher object does nothing until `StepVerifier` subscribes and verifies completion.

## 32. Testing Validation and Operational Failures

| Scenario | How to Test | Expected |
| --- | --- | --- |
| `sku=""`, `quantity=0` | `WebTestClient` `POST` | HTTP `400`; repository never called. |
| `GET` missing key | `WebTestClient` `GET` | HTTP `404`. |
| Confirm already-`CONFIRMED` order | `PATCH` twice | Second call returns `409`. |
| Two writers with stale CAS | `StepVerifier` repository save | Optimistic locking error; final document intact. |
| Missing Query Index | `GET` list when index absent | Classified query error; never turned into `404`. |
| Missing `query_select` | KV-only credential runs finder | Authorization failure, not an empty list. |
| Wrong bucket/scope/collection | Raw SDK oracle | Document missing from target keyspace; test fails. |
| Couchbase unavailable | Integration test / fault injection | Timeout/connection error surfaced, not swallowed. |
| Auditing not enabled | Raw SDK `GET` after `POST` | Created/updated fields missing; test fails if required. |
| Query Index lag | List immediately after `POST` | Needs consistency/polling; never assume data lost. |

In production, use `@RestControllerAdvice` / `ProblemDetail` to standardize error responses and logging; this demo uses `ResponseStatusException` defaults to keep focus on reactive data access. Never log credentials or full request payloads containing sensitive data.

## 33. Security: From Demo Actor to Authenticated Users

In this lab, `DemoAuditingConfig` returns a constant `service:demo-webflux` and `OrderService.DEMO_TENANT` is fixed. That keeps learning reactive flows simple, yet it is **not a secure multi-tenant system**.

In real applications:

1. Integrate Spring Security WebFlux and real authentication (e.g., OAuth2/JWT).
2. Extract actor and tenant from a **verified principal or token with checked signature, issuer, audience, and claims**—never from public request bodies or headers.
3. Pass tenant context per request rather than using a mutable singleton `currentTenant`.
4. Authorize access per tenant and resource.
5. Scope finders/queries by tenant; on KV `get`, validate document `tenantId` before returning or mutating.
6. Use Couchbase RBAC to restrict technical credentials to authorized buckets, scopes, and collections.

Example reactive auditor source:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

@Bean("securityAuditor")
ReactiveAuditorAware<String> securityAuditor() {
    return () -> ReactiveSecurityContextHolder.getContext()
        .flatMap(ctx ->
            Mono.justOrEmpty(ctx.getAuthentication())
        )
        .filter(Authentication::isAuthenticated)
        .filter(auth ->
            !(auth instanceof AnonymousAuthenticationToken)
        )
        .map(Authentication::getName);
}
```

This is a **separate advanced step**: when enabling it, add the Spring Security starter, configure `SecurityWebFilterChain`/JWT validation, and switch `auditorAwareRef` from `demoAuditor` to `securityAuditor`. Adding Spring Security without configuring routes protects endpoints with default security—never mistake an HTTP `401` then for a Couchbase error.

Never register two auditors with the same bean name or trust an unverified principal forwarded through a proxy.

## 34. Why Reactor Context Differs from `ThreadLocal`

A WebFlux request can hop across threads across asynchronous operators. Therefore:

```java
// Anti-pattern — NEVER do this:
public static String currentUserId;
```

A global mutable field lets concurrent requests A and B overwrite each other's actors. `ThreadLocal` also fails to propagate reliably across Reactor subscriber contexts.

Reactor propagates context per subscription:

```java
Mono<String> actor =
    Mono.deferContextual(ctx ->
        Mono.just(ctx.get("actorId"))
    );

reactor.test.StepVerifier.create(
        actor.contextWrite(context ->
            context.put("actorId", "user:alice")
        )
    )
    .expectNext("user:alice")
    .verifyComplete();
```

This is a **Reactor Context unit test**, not authentication. An `actorId` placed in Reactor Context still has security value only when populated from a trusted security boundary.

### Two Concurrent Requests

A solid integration test runs two publishers concurrently with principals A and B, persists two orders with distinct IDs, and asserts `createdBy`/`updatedBy` never cross-contaminate. Never run requests sequentially and assume context propagation holds under high concurrency.

## 35. Never Block the Event Loop: Recognizing Dangerous Mistakes

| Anti-Pattern in Controller/Service | Consequence | Replacement |
| --- | --- | --- |
| `repo.findById(id).block()` | Stalls thread waiting on I/O, violating non-blocking contract | Return `Mono` and compose with `flatMap`/`map`. |
| `repo.save(entity).subscribe()` then return HTTP `200` | Fire-and-forget; errors and commit decouple from response | Return the publisher to WebFlux. |
| `Thread.sleep(1000)` | Blocks event-loop thread | Reactor time operators or dedicated scheduler. |
| `Future.get()`/`join()` on DB results | Blocking | Use reactive SDK / `WebClient`. |
| `Mono.zip(save, read)` for read-after-write | Subscribes both branches in parallel | `save.flatMap(saved -> read(saved.getId()))`. |
| `doOnNext(sendEmail)` inside transaction/retry | Side effect may repeat or fire pre-commit | Transactional outbox. |
| `onErrorResume(e -> Mono.empty())` for all errors | Hides Query/RBAC/CAS/timeouts as "no data" | Classify errors and return proper status codes. |
| Unbounded `retry()` | Repeats conflicts/validation/auth failures and spikes load | Filtered retry with backoff and idempotency. |
| `publishOn(parallel())` to "speed up DB" | Does not make queries/indexes faster | Measure latency; tune queries, indexes, and connections. |
| `findAll().collectList()` on large datasets | Buffers unbounded data in memory | Proper pagination, limits, and streaming. |

### Is Blocking Permitted in Tests?

You may call `block()` on a test setup thread with an explicit timeout to read an oracle, **never** inside a production WebFlux service. Even in unit/integration tests, `StepVerifier` and `WebTestClient` express reactive contracts cleanly.

### When You Must Integrate a Blocking Library

An external library lacking a reactive API can be wrapped with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` when unavoidable, yet that is a **damage-containment measure**—not an excuse to make Couchbase access blocking. Always use the reactive Couchbase repository/SDK for database operations.

## 36. API Retries, Timeouts, and Idempotency

Separate two layers of retries:

- **Transport/SDK retries:** the SDK handles eligible transient failures per its retry strategy and protocol.
- **Application/business retries:** the service decides to reload the entity, re-check business state, and re-attempt the command.

Never apply a blanket `retryWhen(Retry.backoff(...))` to every publisher:

- A `POST` generating `UUID.randomUUID()` inside `Mono.defer` mints a **new ID per subscription**. Retrying after an ambiguous timeout can create **two orders**.
- A `confirm` may commit while the HTTP response drops. A retry sees `CONFIRMED` and returns `409`; that does not prove the first attempt failed.
- An SDK CAS mismatch requires reloading and re-validating domain rules; retrying `save` with the same stale CAS keeps failing.
- Retrying validation, authentication, or authorization failures never recovers and wastes load.

### Extension: Idempotency Key for `POST`

Production APIs can accept an `Idempotency-Key` header:

```text
POST /api/orders
Idempotency-Key: client-request-123
```

Design:

1. Authenticate tenant and caller.
2. Build a deterministic key from **tenant + idempotency key** inside a bounded namespace.
3. Insert-only the order or command-result record with required fields.
4. On duplicate keys, read the prior result; if the payload differs, return conflict per contract.
5. On ambiguous timeouts, reconcile via the deterministic key.
6. Retain idempotency records long enough to cover the entire business retry window.

Never use raw client input directly as a Couchbase key without bounding length and charset; canonicalize and hash to prevent cross-tenant collisions. The initial lab omits this extension, so **do not claim `POST` is exactly-once**.

## 37. CAS, Write Durability, and Consistency Are Independent Axes

| Concept | Question | API / Design |
| --- | --- | --- |
| **CAS** | Did another writer modify the document after I read it? | `@Version Long` / conditional mutations. |
| **Durability** | To what persistence/replica level must mutations be confirmed? | SDK durability options / `@Document` mapping per version. |
| **Query scan consistency** | Have Query Indexes seen the required KV writes yet? | `REQUEST_PLUS`, mutation-state consistency. |
| **Transactions** | Do multiple documents commit or roll back together? | Couchbase Transactions API. |
| **Idempotency** | Does retrying the same command create duplicate records/side effects? | Deterministic IDs + command-result/outbox. |

A `200 OK` from `findById` does not prove secondary indexes caught up. Receiving a CAS does not prove external transactions committed. An auditing callback running does not prove a message broker received the event.

### Choosing Consistency for the List API

Use `REQUEST_PLUS` in the demo Template query when tests need immediate post-create reads, while balancing latency trade-offs in production. Some endpoints tolerate eventual consistency while others demand read-your-writes. Decide per business contract rather than forcing the strongest setting on every query without benchmarking.

## 38. TTL, Soft Deletes, and Document Versions

The demo Order has no TTL because orders generally need long-term retention. To build an expiration extension:

1. Create a dedicated test collection for ephemeral documents.
2. Set expiry via Template/SDK APIs or version-appropriate annotations.
3. Verify the document exists right after insert.
4. Poll KV state with a bounded deadline until the server expires it.
5. Verify `replace`/`upsert` preserve expiry per policy.
6. Never use `StepVerifier.withVirtualTime` expecting to fast-forward Couchbase Server's clock.

**TTL is not a business delete event:** when a document expires server-side, Spring `@LastModifiedBy` does not turn into `"system"`, and no HTTP controller or entity callback executes to write an audit trail.

When deletion history is required, use soft-delete fields or transactional outbox/tombstone events.

## 39. When You Need Transactions and Outboxes

Currently, `confirm` mutates **one** Order document. KV mutations are atomic on a **single document**, and CAS prevents lost updates.

If business requirements expand to:

```text
Confirm order
  + reserve stock document
  + append outbox event
  + update payment status
```

then multiple documents may require a Couchbase transaction. Never call `orders.save(order)` followed by `stock.save(stock)` assuming both are atomic together.

**Transaction + outbox pattern:**

```mermaid
flowchart TD
    A["Confirm order command"] --> B["Validate + authorize"]
    B --> C["Couchbase transaction"]
    C --> D["Update order"]
    C --> E["Update stock"]
    C --> F["Insert outbox event"]
    D --> G["Commit"]
    E --> G
    F --> G
    G --> H["Dispatcher reads pending event"]
    H --> I["Broker ack + mark sent"]
    I --> J["Consumer idempotent by eventId"]
```

Transaction lambdas can retry; never send emails or charge cards inside the lambda. Write a durable outbox event in the same transaction, let a dispatcher deliver at least once, and make consumers deduplicate. On ambiguous commits, reconciliation requires stable `commandId`/`eventId` values.

Spring Data Couchbase offers transaction managers/operators in supported releases, and the Couchbase SDK exposes its own Transactions API. **Never assume an SDK transaction automatically fires Spring `@TransactionalEventListener(AFTER_COMMIT)`.** This is an extension exercise, unnecessary for the single-document core API.

## 40. Observing Reactive Performance and Errors

Useful metrics and logs:

| Signal | What to Watch |
| --- | --- |
| HTTP latency | p50/p95/p99 per endpoint (`POST`/`GET`/list/`PATCH` differ). |
| Couchbase KV latency | Per-key operations, timeouts, CAS conflicts. |
| SQL++ Query latency | Query Service time, index usage, retries/scan consistency. |
| Reactor errors | Unswallowed terminal `onError` signals. |
| Reactor event loop | Blocking calls, thread starvation, queue buildup. |
| Connection errors | DNS, TLS, authentication, bucket/scope routing. |
| Retry attempts | Rate, reasons, idempotency correlation. |
| Auditing | Missing actor/date fields; cross-request context leaks. |

Never log passwords, credentials, or raw sensitive payloads. `orderId`/`requestId` belong in structured logs rather than unbounded-cardinality Prometheus labels.

### Small Check for Blocking in Services

Audit code for `block()`, `subscribe()`, `Thread.sleep()`, and `Future.get()`; you can run BlockHound in compatible test environments or profile threads, without assuming a static text search proves downstream SDK libraries never block. WebFlux plus Couchbase reactive operations form the primary non-blocking path.

## 41. Troubleshooting Runbook When the Lab Fails to Run

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Startup fails on `CB_PASSWORD` | Secret missing | Set environment variable and verify property binding. |
| Cannot create `ReactiveOrderRepository` bean | Wrong starter, package scan, or repo config | Verify reactive starter, root package, and bean graph. |
| `Bucket not found` | Bucket not created or missing RBAC | Provision bucket and scoped RBAC. |
| `CollectionNotFoundException` | Scope/collection missing or wrong routing | Verify keyspace via Query Workbench / SDK. |
| `GET by ID` works, list fails | Missing `query_select` or index | Provision index and verify Query RBAC. |
| List returns empty right after `POST` | Index lag, consistency, or type filter | Check SDK KV `GET`, index `ONLINE`, `REQUEST_PLUS`/polling. |
| `@CreatedBy` is null | Reactive auditing disabled or auditor emits empty | Check config, annotations, and active subscription. |
| `PATCH` misses lost updates | `@Version` omitted/mismapped or direct SDK `upsert` | Run CAS integration test. |
| `POST` returns `201` with null metadata | Mock test did not persist or callbacks skipped | Separate slice tests from real integration tests. |
| Controller blocks event loop | `block()` or blocking SDK inside reactive chain | Use reactive repository / `WebClient`. |
| Retries create duplicate orders | ID regenerated inside `Mono.defer` on retry | Use `Idempotency-Key` / deterministic command ID. |
| `WebTestClient` returns `400` for valid request | DTO, validation, or `Content-Type` mismatch | Inspect JSON, `@Valid`, and headers. |
| `WebTestClient` returns `401` after adding Security | Default security active | Configure WebFlux Security / test auth. |
| Testcontainers starts yet finder fails | Bucket exists, scope/index unprovisioned | Provision schema and wait for index `ONLINE`. |
| CAS test passes on "any error" | Weak test predicate | Assert optimistic-lock cause and final raw JSON. |
| Code fails to compile after Boot major upgrade | API, test packages, or BOM changed | Check version-specific docs and Javadocs. |

### Query Debugging Order

```text
KV GET on exact keyspace works?
  -> Query Service reachable?
  -> RBAC query_select granted?
  -> Index exists and ONLINE?
  -> Type discriminator and field names match?
  -> Scan consistency satisfied?
  -> Tenant filter accurate?
```

Never grant Full Admin to the runtime application just to make errors go away. Adjust strictly the minimal required roles.

## 42. Cleanup and Testing in CI

Testcontainers isolates at the container level when unshared, yet **test methods inside the same container still share collections**.

Rules:

- Use a unique key per test such as `order::it::<UUID>`.
- When running tests in parallel, use test-specific tenant/owner markers and fixture ledgers.
- Clean up strictly keys created by that test inside `shop_test.commerce.orders`.
- Never run `repository.deleteAll()` on a shared collection.
- Never run `DROP COLLECTION`/`DROP INDEX` in `@AfterEach` if other tests share those resources.
- Wait for publishers to finish before cleanup; fire-and-forget `subscribe()` can write after cleanup ran.
- On ambiguous timeouts, deterministic/planned keys allow safe readback and cleanup.
- CI without Docker must report integration tests skipped/failed per policy—never claim database verification happened.

Every CI run should record **JDK, Spring Boot, Spring Data Couchbase, SDK, Server image version, Testcontainers version, index manifest**, and active test profiles—without logging secrets.

## 43. Acceptance Criteria Table

| Criterion | Suggested Points | Evidence |
| --- | ---: | --- |
| Proper build, config, bucket, scope, index | 15 | App starts and SDK oracle reads exact keyspace. |
| Entity, repository, and reactive auditing | 15 | CAS and timestamps/auditor persisted. |
| HTTP endpoints + DTO validation | 20 | `WebTestClient` `201/200/204/400/404/409`. |
| Non-blocking reactive chain | 15 | Service returns `Mono`/`Flux`; subscription/error tested. |
| SQL++ queries / consistency | 10 | Finder runs with index/RBAC and index-lag tests. |
| CAS and domain transitions | 10 | Two-writer concurrency test + final raw state. |
| Slice + integration tests | 10 | `@WebFluxTest`, `StepVerifier`, Testcontainers. |
| Cleanup, logs, security caveats | 5 | No broad deletes; tenant isolation documented. |
| **Total** | **100** | Core API and failure paths backed by evidence. |

Minimum requirements for **completion**:

- Source structured as shown in sections 4–16.
- A manual request suite actually executed against test Couchbase.
- Tests covering `400` validation, `404` missing, and `409` conflict.
- At least one integration test with raw SDK `GET`, not solely mocked repositories.
- Zero blocking calls on HTTP/service paths.
- Zero hardcoded production credentials.

## 44. Extension Exercises

### Exercise A — Idempotent `POST`

Add `Idempotency-Key` and deterministic document IDs. Send the exact same request twice: must not create two distinct orders. Send the same key with a different payload: return conflict per contract. Test ambiguous timeouts via readback.

### Exercise B — Authenticated Multi-Tenant API

Replace `DEMO_TENANT` with a tenant extracted from the authenticated principal; test that user A cannot read or confirm B's order or access unauthorized collections. Never trust a client-supplied `X-Tenant` header.

### Exercise C — Paging and Bounded Queries

Add a paginated/cursor-based list endpoint with an appropriate index and explicit `ORDER BY` when ordering matters. Test large datasets without unbounded `collectList()` or full-bucket scans.

### Exercise D — Audit Actor from Reactor Context

Replace `demoAuditor` with `ReactiveAuditorAware` reading `ReactiveSecurityContextHolder`. Run two publishers concurrently as Alice and Bob; metadata must record each actor separately without leaking across requests.

### Exercise E — TTL

Create an endpoint storing temporary drafts in a dedicated collection with an expiry policy. Verify server-side expiration via deadline-bounded polling. Explain why Reactor virtual time does not expire real Couchbase documents.

### Exercise F — Transaction + Outbox

Extend `confirm` to update the order and inventory plus insert an outbox event in one transaction. Test rollback and dispatcher restarts with stable `eventId`/`commandId` and consumer deduplication. Never publish directly to a broker inside a retryable transaction callback.

## 45. Self-Check Questions

**1. Why does the controller not call `subscribe()`?**

Because WebFlux subscribes to the publisher returned by the controller. Subscribing manually decouples side effects, errors, and completion from the HTTP response and breaks cancellation propagation.

**2. Why might `findById` pass while `findByTenantIdAndStatus` fails?**

`findById` uses KV; the finder uses SQL++ and requires the Query Service, `query_select` permissions, and a suitable index.

**3. Does `Mono.defer` make `POST` idempotent?**

No. It makes construction lazy, yet every resubscription generates a fresh UUID; true idempotency requires a stable command/idempotency key.

**4. Why is `@Version Long` useful?**

It enables Spring Data to use CAS and detect new entities when version is null; stale writers cannot overwrite silently.

**5. If an order is already `CONFIRMED`, what happens on a second `PATCH` confirm?**

The demo returns `409` from its domain rule. In a concurrency race, `409` can also arise from a CAS mismatch.

**6. Is `@CreatedBy` populated when calling SDK `collection.upsert` directly?**

Not automatically. Spring Data auditing callbacks run only along the Spring Data entity-mapping pipeline.

**7. Does `REQUEST_PLUS` fix a missing index?**

No. It controls scan consistency once the Query Service uses an existing index.

**8. Should you return `Mono.empty()` when a query fails with a permission error?**

No. That is an operational/security failure; returning empty hides the error as "no data found."

**9. Why is a test calling only `repository.save` then `repository.findById` insufficient?**

Both operations could hit the wrong collection and still pass. A raw SDK oracle must read from the exact target `bucket.scope.collection`.

**10. Does WebFlux automatically deliver events to a message broker exactly once?**

No. Reactor and HTTP responses share no distributed transaction with a broker. Use outboxes, stable IDs, and idempotent consumers when business rules require reliability.

## 46. Conclusion

You have built a **reactive Spring WebFlux REST API backed by Couchbase**: `POST/GET/GET list/PATCH/DELETE`, a domain entity with `@Version` and auditing, a repository returning `Mono`/`Flux`, a service composing `flatMap`/`map`/`filter`/`switchIfEmpty`/`onErrorMap`, and a controller returning publishers directly to WebFlux.

What matters is not merely that "every method returns `Mono`," but the **semantics of the entire chain**: validated inputs, trusted actor/tenant context, Query Service indexes and permissions, CAS preventing stale saves, properly mapped terminal errors, and integration tests verifying real documents in the right keyspace. Going reactive does not solve consistency, durability, transactions, or retries automatically; each axis must be designed and tested explicitly.

After completing the core API, expand step by step in order—**idempotent `POST` → multi-tenant security → paging/query plans → transactions/outboxes → observability**—to grow cleanly from a lab into an operable production service.

## References

1. [Spring Boot 3.5 — Couchbase Auto-configuration](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html): reactive starter, connection settings, bucket, and repository scanning.
2. [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@WebFluxTest`, `@MockitoBean`, and `WebTestClient`.
3. [Spring Boot 3.5 — Testcontainers](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): `@ServiceConnection` and `CouchbaseConnectionDetails`.
4. [Spring Data Couchbase 5.5 — Repositories](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/repository.html): KV/SQL++ repository semantics, query derivation, indexes, and consistency.
5. [Spring Data Couchbase 5.5 — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/collections.html): scope/collection annotations and fluent Template routing.
6. [Spring Data Couchbase 5.5 — Entity Modeling](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/entity.html): `@Id`, `@Version`/CAS, and auditing metadata.
7. [Spring Data Couchbase 5.5 — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/template.html): `ReactiveCouchbaseTemplate`, `QueryScanConsistency`, and fluent APIs.
8. [Spring Data Couchbase — EnableReactiveCouchbaseAuditing](https://docs.spring.io/spring-data/couchbase/docs/5.5.x/api/org/springframework/data/couchbase/repository/auditing/EnableReactiveCouchbaseAuditing.html): configuring reactive auditing.
9. [Spring Framework — WebFlux @RequestBody](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/requestbody.html): `@Valid @RequestBody Mono<...>` and validation errors.
10. [Spring Framework — WebFlux Validation](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-validation.html): Bean Validation and `400` status handling.
11. [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): Publishers, operators, context, error handling, and backpressure.
12. [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, `TestPublisher`/`PublisherProbe`, and virtual time.
13. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): insert/replace/CAS, expiry, and durability.
14. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): SQL++ queries, indexes, and scan consistency.
15. [Couchbase Java SDK — Scope/Collection Management](https://docs.couchbase.com/java-sdk/current/howtos/managing-collections.html): creating scopes/collections and the SDK manager.
16. [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, and container lifecycle.
17. [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html): query/index design and operational readiness.
18. [Couchbase Java SDK — Compatibility Matrix](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html): supported SDK/Server pairings.
