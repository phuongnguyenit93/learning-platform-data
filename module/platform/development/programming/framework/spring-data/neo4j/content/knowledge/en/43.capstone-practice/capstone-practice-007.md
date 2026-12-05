# Adding Auditing, Optimistic Locking, and Handling Repeated Write Requests

In an ordering application, the same write command can be resent because of client timeouts, dropped network connections, or users clicking a button multiple times. Two operators can also modify the same order almost simultaneously. Relying solely on repository `save()` without safeguards can result in duplicate orders, overwritten updates, or no audit trail showing who changed the data.

This capstone builds an order creation and update flow with three coordinated mechanisms:

- **Auditing** records who created, who modified, and when a node changed.
- **Optimistic locking** uses `@Version` to detect when a record has already been updated by another transaction.
- **Idempotency keys** identify a logical write request so retries of the same request return the previous result instead of creating new data.

Crucially, these three mechanisms solve three distinct problems. Auditing provides a trail, optimistic locking guards concurrent updates, and idempotency handles re-submission of the same command. They must reside in the same transaction as the related graph mutation so data never enters a half-completed state.

## 1. Problem Statement and Completion Criteria

Build an order creation and confirmation API for a commerce graph:

```mermaid
flowchart LR
    C[(Customer)] -->|PLACED_BY| O[(PurchaseOrder)]
    O -->|CONTAINS| P[(Product)]
    O -->|tracked by| A[Audit properties]
    R[(IdempotencyRequest)] -. stores result .-> O
```

Graph components:

- `Customer` is the customer placing the order.
- `PurchaseOrder` is the order node, holding status, total amount, audit metadata, and version.
- `Product` is the product node.
- `CONTAINS` is a relationship with properties `quantity` and `unitPrice`.
- `IdempotencyRequest` stores scope, key, payload hash, and processed result.

The API must satisfy these criteria:

1. When creating an order, `createdAt` and `createdBy` are recorded automatically; `lastModifiedAt` and `lastModifiedBy` follow the configured auditing policy.
2. When updating an order, `lastModifiedAt` and `lastModifiedBy` change; `createdAt` and `createdBy` stay unchanged.
3. `version` increments automatically after every successful update.
4. Of two transactions editing the same version concurrently, at most one succeeds; the other receives an optimistic locking failure.
5. Resending the same idempotency key with the same payload returns the stored result without creating a second order.
6. Reusing a key with a different payload is rejected.
7. If order creation fails mid-transaction, both the order and the idempotency record roll back.
8. Side effects outside Neo4j are emitted via an outbox or separate idempotent mechanism, never sent directly inside a retryable transaction.

## 2. Schema and Constraint Design

Order business keys and idempotency keys must be protected by uniqueness constraints. Do not rely on a `MATCH` before `CREATE` to guarantee uniqueness, because two concurrent transactions can both check and see no existing data.

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;

CREATE CONSTRAINT purchase_order_number_unique IF NOT EXISTS
FOR (o:PurchaseOrder)
REQUIRE o.orderNumber IS UNIQUE;

CREATE CONSTRAINT idempotency_scope_key_unique IF NOT EXISTS
FOR (r:IdempotencyRequest)
REQUIRE (r.scope, r.key) IS UNIQUE;
```

`scope` identifies a tenant or operation/API route; `key` is the value sent by the client in the `Idempotency-Key` header. The composite constraint allows the same key across different scopes while preventing duplicates within one scope. Always write both properties when creating a record because uniqueness constraints do not enforce property existence the way node key constraints do.

Inspect existing data before creating constraints. If two nodes already share the same `orderNumber` or `(scope, key)` pair, constraint creation fails until conflicting data is resolved.

## 3. Entity and Relationship Models

### Customer and Product

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String customerId;
    private String name;

    protected Customer() {
    }

    public Customer(String customerId, String name) {
        this.customerId = customerId;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getCustomerId() { return customerId; }
    public String getName() { return name; }
}
```

```java
import java.math.BigDecimal;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String sku;
    private String name;
    private BigDecimal unitPrice;

    protected Product() {
    }

    public Product(String sku, String name, BigDecimal unitPrice) {
        this.sku = sku;
        this.name = name;
        this.unitPrice = unitPrice;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

### Order Line Relationship Properties

```java
import java.math.BigDecimal;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class OrderLine {

    @RelationshipId
    private Long id;

    private int quantity;
    private BigDecimal unitPrice;

    @TargetNode
    private Product product;

    protected OrderLine() {
    }

    public OrderLine(Product product, int quantity, BigDecimal unitPrice) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.product = product;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

Each `OrderLine` represents a `CONTAINS` relationship; `@RelationshipId` lets SDN recognize the relationship when syncing the aggregate. Do not use the internal relationship ID as a business code.

### PurchaseOrder with Auditing and Optimistic Locking

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    private String orderNumber;
    private String status;
    private BigDecimal total;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    @Relationship(type = "PLACED_BY", direction = Direction.OUTGOING)
    private Customer customer;

    @Relationship(type = "CONTAINS", direction = Direction.OUTGOING)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber, Customer customer,
                         List<OrderLine> lines, BigDecimal total) {
        this.orderNumber = orderNumber;
        this.customer = customer;
        this.lines = new ArrayList<>(lines);
        this.total = total;
        this.status = "CREATED";
    }

    public void confirm() {
        if (!"CREATED".equals(status)) {
            throw new IllegalStateException("Only CREATED orders can be confirmed");
        }
        this.status = "CONFIRMED";
    }

    public void cancel() {
        if (!"CREATED".equals(status)) {
            throw new IllegalStateException("Only CREATED orders can be cancelled");
        }
        this.status = "CANCELLED";
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getOrderNumber() { return orderNumber; }
    public String getStatus() { return status; }
    public BigDecimal getTotal() { return total; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() { return lastModifiedBy; }
}
```

`@Version` must be placed on a `Long` field and must never be incremented manually or assigned from a request. SDN manages this value: version starts at 0 and increments automatically upon successful updates. `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` are Spring Data Commons metadata annotations.

## 4. Enabling Auditing and Resolving the Actor

Auditing works only after being enabled in Spring configuration. If using `@CreatedBy` or `@LastModifiedBy`, provide an `AuditorAware<T>` to resolve the current actor. The app below uses imperative Spring Security; with WebFlux, use `ReactiveAuditorAware` and the reactive security context.

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration(proxyBeanMethods = false)
@EnableNeo4jAuditing(
        auditorAwareRef = "auditorAware",
        modifyOnCreate = true)
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorAware() {
        return () -> Optional.ofNullable(SecurityContextHolder.getContext())
                .map(context -> context.getAuthentication())
                .filter(Authentication::isAuthenticated)
                .filter(authentication -> !(authentication instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName)
                .or(() -> Optional.of("system"));
    }
}
```

In this example, `modifyOnCreate = true` requests writing modification metadata on creation as well; thus `lastModifiedAt` and `lastModifiedBy` initially match the creation values. If you want these fields populated only after the first update, set `modifyOnCreate = false`.

The `system` fallback suits background jobs with a known actor. In systems requiring strict auditing, do not fall back silently for unauthenticated requests; reject the request or pass an explicit service identity. Never take the actor name from the request body because clients can spoof it.

If tracking only creation and modification dates without the actor, you do not need to declare `AuditorAware`.

## 5. Repositories and Transaction Boundaries

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByOrderNumber(String orderNumber);
    long countByOrderNumber(String orderNumber);
}
```

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CustomerRepository extends Neo4jRepository<Customer, Long> {
    Optional<Customer> findByCustomerId(String customerId);
}

public interface ProductRepository extends Neo4jRepository<Product, Long> {
    Optional<Product> findBySku(String sku);
}
```

Place the two repository interfaces in separate Java files when implementing the project.

Order creation, saving the idempotency record, and updating the record state must live in the same Spring transaction. The `Neo4jClient` provided by SDN participates in Spring transaction management, so you can combine Cypher reservation with repository `save()` inside a single `@Transactional` method, provided both use the same SDN/transaction manager configuration.

Never call `subscribe()` or `block()` inside a reactive service. This capstone uses imperative repositories to focus on transactions; if switching to a reactive stack, switch the entire service, transaction manager, and auditor to their reactive counterparts.

## 6. Designing the Idempotency Key

Clients send a stable key per logical write operation:

```http
POST /orders
Idempotency-Key: 7a8e5c12-4c7d-4f8d-a0bb-...
Content-Type: application/json
```

The server processes the key with a scope, such as `tenant-42:POST:/orders`. Do not use a global unscoped key if multiple tenants or endpoints can supply the same value.

### Contract Rules

| Case | Behavior |
|---|---|
| New key + valid payload | Create order and store response result |
| Used key + matching payload hash | Return stored result; do not create a new order |
| Used key + different payload hash | Return `409 Conflict`; client must generate a new key for a different command |
| Same key currently processed by another transaction | Competing transaction waits for unique key resolution; then reads committed result or becomes the creator if the earlier transaction rolled back |
| Order creation transaction fails | Roll back both the idempotency record and the order |

The hash must be computed from a canonicalized payload: sorted keys, normalized numeric/date formats, and only semantically meaningful fields included. Do not hash raw JSON bytes directly if key ordering or formatting can change across retries. Use SHA-256 or another suitable hash algorithm; avoid storing raw payloads containing tokens or sensitive data unnecessarily.

If line item order has business significance, preserve that order in the canonical representation; if order is insignificant, sort by SKU before hashing. The same logical command must always produce the same hash.

### IdempotencyRequest Stored in the Graph

The `IdempotencyRequest` node holds these properties:

| Property | Meaning |
|---|---|
| `scope` | Tenant/operation namespace |
| `key` | Idempotency key from client |
| `payloadHash` | Hash of the canonicalized command |
| `state` | `PROCESSING` or `COMPLETED` |
| `attemptId` | Temporary token identifying which transaction created the reservation |
| `orderNumber` | Business ID of the created result |
| `responseStatus` | HTTP status to replay |
| `createdAt`, `completedAt` | Timestamps when accepted and completed |

The idempotency record does not need to become an aggregate entity if used solely inside the command handler. Operating on it with `Neo4jClient` avoids pulling unnecessary persistence metadata into the order model.

## 7. Reserving Keys with MERGE in the Same Transaction

`MERGE` creates a reservation if none exists and reads the existing reservation if the key already exists. A fresh `attemptId` is generated per transaction invocation. If `attemptId` matches, the current transaction created the record and is authorized to execute the command.

```cypher
MERGE (r:IdempotencyRequest {scope: $scope, key: $key})
ON CREATE SET
    r.payloadHash = $payloadHash,
    r.attemptId = $attemptId,
    r.state = 'PROCESSING',
    r.createdAt = datetime()
RETURN coalesce(r.attemptId = $attemptId, false) AS acquired,
       r.payloadHash AS payloadHash,
       r.state AS state,
       r.orderNumber AS orderNumber,
       r.responseStatus AS responseStatus;
```

The composite constraint from section 2 is mandatory. `MERGE` alone does not guarantee node uniqueness under concurrent transactions. The constraint protects the `(scope, key)` pair and supplies an index to look up reservations. `attemptId` is only a temporary token; upon completing the transaction, remove it from the node.

In the same transaction, after `PurchaseOrderRepository.save()` succeeds, mark the request completed:

```cypher
MATCH (r:IdempotencyRequest {scope: $scope, key: $key})
SET r.state = 'COMPLETED',
    r.orderNumber = $orderNumber,
    r.responseStatus = 201,
    r.completedAt = datetime()
REMOVE r.attemptId;
```

Do not commit a `PROCESSING` reservation in one transaction and create the order in a separate transaction. If the process crashes between the two steps, orphaned reservations remain, requiring leases, timeouts, and recovery protocols. In this capstone, reservation, order, and idempotency outcome either commit together or roll back together.

## 8. Implementing the Idempotent Command Handler

Result and reservation DTOs:

```java
import java.util.List;

public record CreateOrderCommand(
        String customerId,
        List<Item> items) {

    public record Item(String sku, int quantity) {
    }
}

public interface OrderPayloadHasher {
    String sha256(CreateOrderCommand command);
}

public record CreateOrderResult(
        String orderNumber,
        int responseStatus,
        boolean replayed) {
}

public record Reservation(
        boolean acquired,
        String payloadHash,
        String state,
        String orderNumber,
        int responseStatus) {
}
```

In a real project, place `CreateOrderCommand`, `OrderPayloadHasher`, `CreateOrderResult`, and `Reservation` in separate files or group them as nested types per package conventions.

Reservation mapper using explicit Cypher aliases:

```java
private static final String RESERVE_REQUEST_CYPHER = """
        MERGE (r:IdempotencyRequest {scope: $scope, key: $key})
        ON CREATE SET
            r.payloadHash = $payloadHash,
            r.attemptId = $attemptId,
            r.state = 'PROCESSING',
            r.createdAt = datetime()
        RETURN coalesce(r.attemptId = $attemptId, false) AS acquired,
               r.payloadHash AS payloadHash,
               r.state AS state,
               r.orderNumber AS orderNumber,
               r.responseStatus AS responseStatus
        """;

private Reservation reserve(String scope, String key,
                            String payloadHash, String attemptId) {
    return neo4jClient.query(RESERVE_REQUEST_CYPHER)
            .bindAll(Map.of(
                    "scope", scope,
                    "key", key,
                    "payloadHash", payloadHash,
                    "attemptId", attemptId))
            .fetchAs(Reservation.class)
            .mappedBy((typeSystem, record) -> new Reservation(
                    record.get("acquired").asBoolean(),
                    record.get("payloadHash").asString(),
                    record.get("state").asString(),
                    record.get("orderNumber").asString(null),
                    record.get("responseStatus").asInt(0)))
            .one()
            .orElseThrow(() -> new IllegalStateException(
                    "Idempotency reservation returned no record"));
}
```

The reservation completion method uses the same `Neo4jClient` and transaction:

```java
private void completeReservation(String scope, String key, String orderNumber) {
    neo4jClient.query("""
            MATCH (r:IdempotencyRequest {scope: $scope, key: $key})
            SET r.state = 'COMPLETED',
                r.orderNumber = $orderNumber,
                r.responseStatus = 201,
                r.completedAt = datetime()
            REMOVE r.attemptId
            """)
            .bindAll(Map.of(
                    "scope", scope,
                    "key", key,
                    "orderNumber", orderNumber))
            .run();
}
```

Command handler:

```java
import java.util.UUID;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CreateOrderTransaction {

    private final PurchaseOrderRepository orders;
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final Neo4jClient neo4jClient;
    private final OrderPayloadHasher payloadHasher;

    public CreateOrderTransaction(PurchaseOrderRepository orders,
                                  CustomerRepository customers,
                                  ProductRepository products,
                                  Neo4jClient neo4jClient,
                                  OrderPayloadHasher payloadHasher) {
        this.orders = orders;
        this.customers = customers;
        this.products = products;
        this.neo4jClient = neo4jClient;
        this.payloadHasher = payloadHasher;
    }

    @Transactional
    public CreateOrderResult createOnce(String scope, String key,
                                        CreateOrderCommand command) {
        String payloadHash = payloadHasher.sha256(command);
        String attemptId = UUID.randomUUID().toString();

        Reservation reservation = reserve(scope, key, payloadHash, attemptId);

        if (!reservation.acquired()) {
            if (!reservation.payloadHash().equals(payloadHash)) {
                throw new IdempotencyKeyReuseException(key);
            }
            if (!"COMPLETED".equals(reservation.state())) {
                throw new IdempotencyInProgressException(key);
            }
            return new CreateOrderResult(
                    reservation.orderNumber(),
                    reservation.responseStatus(),
                    true);
        }

        Customer customer = customers.findByCustomerId(command.customerId())
                .orElseThrow(() -> new CustomerNotFoundException(command.customerId()));

        List<OrderLine> lines = command.items().stream()
                .map(item -> {
                    Product product = products.findBySku(item.sku())
                            .orElseThrow(() -> new ProductNotFoundException(item.sku()));
                    return new OrderLine(product, item.quantity(), product.getUnitPrice());
                })
                .toList();

        BigDecimal total = lines.stream()
                .map(line -> line.getUnitPrice()
                        .multiply(BigDecimal.valueOf(line.getQuantity())))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        String orderNumber = "PO-" + UUID.randomUUID();

        PurchaseOrder order = new PurchaseOrder(
                orderNumber, customer, lines, total);
        PurchaseOrder saved = orders.save(order);

        completeReservation(scope, key, saved.getOrderNumber());

        return new CreateOrderResult(saved.getOrderNumber(), 201, false);
    }
}
```

This is a service skeleton; domain exceptions and the `OrderPayloadHasher` implementation must be defined for your domain. Unit prices are read from the `Product` node at order creation time—never trust prices or totals sent by the client. The `createOnce` method is the transaction boundary: `reserve`, `orders.save()`, and `completeReservation` must participate in the same Neo4j transaction.

When `acquired=false`, the handler does not write a new order. If the hash matches and the state is completed, it returns the stored response. If the hash differs, it raises a conflict. With this atomic transaction design, `PROCESSING` requests are never committed standalone; that state exists only inside the active transaction. If a committed `PROCESSING` record from an older version is ever encountered, run a reconciliation procedure instead of silently creating the order again.

### Handling Unique Constraint Contention

Constraints are the last line of defense against duplicate keys. Under certain races or other write paths using `CREATE`, a transaction may receive a unique constraint violation. Catch only the specific idempotency constraint error; do not convert every `DataIntegrityViolationException` into a replay response because constraint errors on orders or relationships may represent other domain errors.

A failed transaction must roll back before re-reading the reservation. Place the re-read in an outer facade outside the transaction or in a read service bean with a new transaction. If the record was committed, compare payload hashes and return the result; if no record exists, retry only according to a bounded transient retry policy.

## 9. Updating Orders with Optimistic Locking

The repository loads the entity along with its current version. Clients should send the version they previously read, such as via `If-Match` or an `expectedVersion` field in the command.

```java
@Service
public class UpdateOrderService {

    private final PurchaseOrderRepository orders;

    public UpdateOrderService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public PurchaseOrder confirm(String orderNumber, long expectedVersion) {
        PurchaseOrder order = orders.findByOrderNumber(orderNumber)
                .orElseThrow(() -> new OrderNotFoundException(orderNumber));

        if (!Long.valueOf(expectedVersion).equals(order.getVersion())) {
            throw new StaleOrderVersionException(orderNumber);
        }

        order.confirm();
        return orders.save(order);
    }
}
```

Comparing `expectedVersion` in the service layer fails fast with a conflict if the client already sent a stale version. `@Version` is still required because two transactions can both read the latest version, pass the check, and modify the entity before saving. When the first transaction commits, the version increments; the second transaction saving with the old version receives `OptimisticLockingFailureException`.

Never mutate the `version` field via a setter, and never take a version from the client and assign it onto the entity directly. The client only supplies the expected version to validate the update precondition; SDN manages version persistence.

### Handling Optimistic Locking Failures

Upon receiving `OptimisticLockingFailureException`:

1. Roll back the current transaction.
2. Return `409 Conflict` or `412 Precondition Failed` if the API uses `If-Match`.
3. Let the client reload the fresh version and decide whether to resubmit the command.
4. If the server retries automatically, reload the fresh entity in a new transaction and re-apply the command after re-checking domain invariants.

Never retry with the same stale object that just failed. Doing so reuses the outdated version and repeats the failure or overwrites changed domain state.

## 10. Interaction Between Idempotency and Optimistic Locking

These two mechanisms complement each other:

| Scenario | Idempotency key | `@Version` |
|---|---|---|
| Client resends the same create-order command | Prevents creating a second order and replays response | Cannot replace retry request detection |
| Two users edit the same order from the same version | Does not help if the two commands carry different keys | Detects the stale update |
| Client sends the same key with a changed payload | Detects improper key reuse | Cannot detect this |
| Two different commands update an order concurrently | Each command has its own key | Protects concurrent updates |
| Transaction rolls back before commit | Both idempotency record and order roll back | Version does not increment because update never committed |

If an update endpoint also needs retry protection, apply an idempotency key to the update command while retaining `expectedVersion`. Idempotency replays the outcome of the already-processed command; optimistic locking verifies whether that command was based on a valid version.

## 11. Do Not Let Custom Cypher Bypass Auditing and Versioning

Auditing and optimistic locking are applied by SDN when entities are saved via repositories or templates. If you write direct `Neo4jClient` Cypher to update `PurchaseOrder`, those annotations do not run automatically on that Cypher query.

A custom update must verify the version and update audit metadata explicitly:

```cypher
MATCH (o:PurchaseOrder {orderNumber: $orderNumber})
SET o._versionLock = true
REMOVE o._versionLock
WITH o
WHERE o.version = $expectedVersion
SET o.status = $newStatus,
    o.version = o.version + 1,
    o.lastModifiedAt = datetime(),
    o.lastModifiedBy = $actor
RETURN o.orderNumber AS orderNumber,
       o.version AS version,
       o.lastModifiedAt AS lastModifiedAt;
```

The first two clauses set and remove a temporary property to acquire a write lock on the node before reading `version`. The lock is held until the transaction finishes, forcing competing transactions to wait; the version predicate is evaluated after the lock is acquired. Reserve the `_versionLock` property name strictly for this purpose and never use it in the domain model. This Cypher technique requires careful evaluation and testing on your Neo4j version. If no record is returned, either the order does not exist or the version changed; the query/service must distinguish those cases before returning a response. Never run custom updates on the same entity without bumping `version`, or subsequent repository saves may miss an external write.

Rule for this capstone: use repository `save()` for the `PurchaseOrder` aggregate; use `Neo4jClient` only for the idempotency reservation node. This separation keeps order auditing and versioning inside SDN.

## 12. Testing Auditing

Run integration tests with `@DataNeo4jTest` and Neo4j Testcontainers or Neo4j Test Harness matching the application version. Import `Neo4jAuditingConfiguration` and supply a fixed `AuditorAware<String>` returning `test-user` for deterministic assertions. Imperative test slices typically wrap each test in a transaction that rolls back afterward; for concurrency tests requiring two independent transactions, disable the test transaction on that method with `@Transactional(propagation = Propagation.NOT_SUPPORTED)` and let each service call open its own transaction.

Verify both creation metadata and update metadata. Tests can use a fixed `AuditorAware` for deterministic outcomes:

```java
@Test
void writesAuditMetadataOnCreateAndUpdate() {
    PurchaseOrder created = orders.save(testOrder("PO-100"));

    assertThat(created.getCreatedAt()).isNotNull();
    assertThat(created.getLastModifiedAt()).isNotNull();
    assertThat(created.getCreatedBy()).isEqualTo("test-user");
    assertThat(created.getLastModifiedBy()).isEqualTo("test-user");

    Instant originalCreatedAt = created.getCreatedAt();
    String originalCreatedBy = created.getCreatedBy();

    created.confirm();
    PurchaseOrder updated = orders.save(created);

    assertThat(updated.getCreatedAt()).isEqualTo(originalCreatedAt);
    assertThat(updated.getCreatedBy()).isEqualTo(originalCreatedBy);
    assertThat(updated.getLastModifiedAt()).isAfterOrEqualTo(originalCreatedAt);
    assertThat(updated.getLastModifiedBy()).isEqualTo("test-user");
}
```

The test above assumes auditing is enabled and the test context supplies actor `test-user`. If `modifyOnCreate=false`, `lastModified*` fields may remain unset upon creation; adjust assertions to match your configured policy.

## 13. Testing Optimistic Locking

Load the same order into two separate instances to simulate two users holding the same version:

```java
@Test
void rejectsSecondSaveUsingStaleVersion() {
    PurchaseOrder initial = orders.save(testOrder("PO-200"));

    PurchaseOrder firstCopy = orders.findById(initial.getId()).orElseThrow();
    PurchaseOrder staleCopy = orders.findById(initial.getId()).orElseThrow();

    Long staleVersion = staleCopy.getVersion();

    firstCopy.confirm();
    PurchaseOrder saved = orders.save(firstCopy);

    assertThat(saved.getVersion()).isGreaterThan(staleVersion);

    staleCopy.cancel();
    assertThatThrownBy(() -> orders.save(staleCopy))
            .isInstanceOf(OptimisticLockingFailureException.class);
}
```

For real concurrency testing, execute two independent transactions across two threads or two requests, using a latch so both read the same version before saving. One transaction must commit first; the other must fail with an optimistic locking failure.

Do not place an entire concurrency test inside a single test transaction and treat it as two independent transactions. Give each worker its own transaction boundary and verify the final persisted state after both finish.

## 14. Testing Idempotency and Rollback

### Sending the Same Key Twice

```java
@Test
void replaysTheOriginalResultForTheSameKeyAndPayload() {
    CreateOrderCommand command = validCommand();

    CreateOrderResult first = service.createOnce("tenant-a", "key-300", command);
    CreateOrderResult replay = service.createOnce("tenant-a", "key-300", command);

    assertThat(first.orderNumber()).isEqualTo(replay.orderNumber());
    assertThat(first.responseStatus()).isEqualTo(replay.responseStatus());
    assertThat(first.replayed()).isFalse();
    assertThat(replay.replayed()).isTrue();
    assertThat(orders.countByOrderNumber(first.orderNumber())).isEqualTo(1);
}
```

### Reusing a Key with a Different Payload

```java
@Test
void rejectsReusingTheSameKeyWithDifferentPayload() {
    service.createOnce("tenant-a", "key-301", validCommand());

    assertThatThrownBy(() -> service.createOnce(
            "tenant-a", "key-301", validCommandWithDifferentItems()))
            .isInstanceOf(IdempotencyKeyReuseException.class);
}
```

### Mid-Transaction Failure Must Roll Back Both Parts

Create a test-only hook to throw an exception after saving the order but before transitioning the idempotency record to `COMPLETED`. After the transaction ends, verify that neither a `PurchaseOrder` nor an `IdempotencyRequest` exists for that key. This proves reservation and business mutation truly run within the same transaction.

### Concurrent Requests with the Same Key

Run two threads or two HTTP requests with the same scope, key, and payload. Start both before the first transaction finishes. Verify:

- Only one order is created.
- Both callers ultimately receive the same order number/response.
- No duplicate idempotency records exist.
- No committed `PROCESSING` state exists under the atomic transaction design.

The composite constraint is essential for controlling the race. `MERGE` does not replace uniqueness constraints on nodes when multiple transactions write concurrently.

## 15. Handling Side Effects Outside Neo4j with an Outbox

A Neo4j transaction cannot automatically roll back an email already sent, a message already published, or a payment charged via another service. Never perform such side effects inside a `@Transactional` method that could roll back or be retried.

Instead, inside the same order-creation transaction, create an outbox node:

```cypher
CREATE (:OutboxEvent {
    eventId: $eventId,
    eventType: 'ORDER_CREATED',
    aggregateId: $orderNumber,
    state: 'PENDING',
    createdAt: datetime()
});
```

A background worker polls `PENDING` events, dispatches the message, and marks them completed. Consumers must deduplicate by `eventId`, since the worker may redeliver if the process crashes after publishing but before recording completion. For payment calls, pass a dedicated idempotency key supported by the payment provider.

## 16. Idempotency Record Retention Policy

Idempotency records must be retained longer than the window during which clients, gateways, or jobs may retry. Purging records too early allows stale retries to be treated as brand-new requests and create duplicate data.

Operational policy should specify:

- Retention period for `COMPLETED` records, such as 24 hours or 7 days depending on the API contract.
- Whether to store a full response snapshot or only resource ID and status.
- How to handle expired keys when a client still retries.
- Batch cleanup jobs with logging and metrics.
- Never storing raw request bodies or sensitive payment details inside idempotency records.
- Never deleting `PROCESSING` records via simple TTL if the architecture permits committing that state; explicit leases, owners, and recovery protocols are required.

In this capstone, only `COMPLETED` is committed; `PROCESSING` is transient inside the transaction. If the architecture changes to use a separate reservation transaction, add lease expiry and a recovery workflow before introducing a cleanup job.

## 17. Scenario Matrix and API Responses

| Scenario | Database outcome | Suggested response |
|---|---|---|
| First-time order creation | Order + idempotency record commit together | `201 Created` |
| Retry same key, same payload | Graph unchanged; stored result read | Replay original status/body |
| Same key, different payload | No new order created | `409 Conflict` |
| Two updates on the same version | One update commits; the other rolls back | `409 Conflict` or `412 Precondition Failed` |
| Order does not exist | Graph unchanged | `404 Not Found` |
| Order creation transaction fails | Both order and reservation roll back | `5xx` or appropriate business error; client may retry with same key |
| Business key constraint violated | No duplicate data created | `409 Conflict` when representing a domain conflict |
| Neo4j temporarily unavailable | Transaction rolls back or commit outcome unknown to client | Retry with the same idempotency key; do not generate a new key |

If a client times out after the server commits but before receiving the response, retrying with the same key retrieves the already-committed result. That is the exact scenario idempotency keys solve best.

## 18. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Not enabling `@EnableNeo4jAuditing` | Audit annotations are ignored | Enable auditing in configuration |
| Using `@CreatedBy` without `AuditorAware` | Actor cannot be resolved | Provide `AuditorAware` or remove actor fields |
| Reading actor from request body | Clients can spoof modifier identity | Resolve from authenticated principal or service identity |
| Manually incrementing `@Version` field | Version drift and concurrency errors | Let SDN manage version values |
| Omitting `@Version` when updates need protection | Last write silently overwrites earlier changes | Use `@Version Long` and handle conflicts |
| Retrying stale object after optimistic lock failure | Continues using outdated version | Reload entity in a new transaction and re-check domain rules |
| Using `CREATE` for idempotency records | Retries can create duplicate records/orders | Use `MERGE` backed by a uniqueness constraint |
| Using `MERGE` alone without a constraint | Concurrent requests can create duplicate nodes | Create a unique constraint on `(scope, key)` |
| Saving reservation in a separate transaction | Leaves orphaned `PROCESSING` records | Combine reservation, order, and completion in one transaction |
| Writing orders via custom Cypher expecting automatic auditing | Audit fields are not updated automatically | Use repositories or explicitly update audit/version in Cypher |
| Treating every constraint error as a duplicate request | Masks unrelated data integrity errors | Handle specifically the idempotency constraint |
| Sending emails/messages inside transaction callbacks | Side effects repeat even if DB rolls back | Use a transactional outbox and idempotent consumers |
| Deleting idempotency records too early | Late retries create duplicate data | Align retention with the API retry window |

## 19. Capstone Implementation Plan

1. Create Customer, Product, PurchaseOrder, and OrderLine mappings.
2. Create uniqueness constraints for customer ID, SKU, order number, and `(scope, key)` pair.
3. Enable auditing; resolve the actor from the security principal or service identity.
4. Add `@Version Long` to PurchaseOrder.
5. Write repositories and command DTOs for order creation and updates.
6. Write the payload canonicalizer and SHA-256 hasher.
7. Write the reservation Cypher using `MERGE`, `ON CREATE`, and an attempt token.
8. Combine reservation, repository save, and completion in one `@Transactional` method.
9. Write the update service checking expected version and handling `OptimisticLockingFailureException`.
10. Write integration tests for auditing, stale version, same-key replay, key/payload mismatch, rollback, and concurrent duplicates.
11. Add an outbox if order creation must emit events or invoke external services.
12. Define retention, metrics, and reconciliation procedures for idempotency records.

## 20. Acceptance Criteria

The capstone meets requirements when all of the following are proven by integration tests against Neo4j:

- [ ] Creating a PurchaseOrder records `createdAt`, `createdBy`, and modification metadata per configuration.
- [ ] Updating an order preserves creation metadata and updates last-modified metadata.
- [ ] Version increments after each successful save; clients cannot assign versions manually.
- [ ] Two copies with the same version cannot both overwrite; the stale copy receives an optimistic locking failure.
- [ ] Same idempotency key and payload return the same order number without creating a second order.
- [ ] Same key with a different payload returns a conflict.
- [ ] An error after saving the order but before completion rolls back both the order and the reservation.
- [ ] Two concurrent requests with the same key do not create two orders or two reservations.
- [ ] Custom Cypher never silently bypasses auditing or versioning on PurchaseOrder.
- [ ] Off-database side effects go through an outbox or idempotent downstream APIs.

## Conclusion

Auditing, optimistic locking, and idempotency provide three distinct layers of protection in a graph write flow. Use `@EnableNeo4jAuditing` with `@Created*`/`@LastModified*` to track actor and timestamps; use `@Version Long` to detect stale updates; use constraint-backed idempotency keys to recognize retry requests. For order creation, reservation, graph mutation, and response metadata must commit in the same transaction. When version conflicts arise, reload the entity and verify business rules before retrying; when off-Neo4j side effects are needed, use an outbox. Your integration test suite must verify audit metadata, race conditions, replays, payload mismatches, and rollbacks.

## References

- [Spring Data Neo4j – Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j – Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – FAQ: Auditing configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Cypher Manual – MERGE and concurrent updates](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual – Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Operations Manual – Concurrent data access and write locks](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
