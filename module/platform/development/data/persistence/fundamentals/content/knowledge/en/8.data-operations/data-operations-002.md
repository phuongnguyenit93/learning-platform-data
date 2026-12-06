# Reading by Key and Representing Not Found

A Java application often receives an identifier, such as `orderId` or `customerId`, and needs to retrieve the exact corresponding record. When the record exists, the story is straightforward: read the data, map it to an object, and return it to the business layer. When no result is returned, the decision becomes far more critical: **return `null`, `Optional.empty()`, throw an exception, return HTTP 404, or retry?**

It is essential to distinguish "no matching record found" from "not authorized to view the record," "record was soft-deleted," "reading from a lagging replica," and "database cannot answer." If all of these are collapsed into an empty result, the system can hide operational failures, create duplicate records, or leak information across tenants.

This lesson is part of the **Data Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to design key-based read paths from SQL, repositories, and Java services up to the API, within the context of durable persistence: data models, schemas and indexes, transactions, isolation, concurrency control, security, recovery, and performance.

## 1. Objectives and starting scenario

After this lesson, learners can:

1. Distinguish identity keys, lookup keys, and visibility conditions that restrict record visibility.
2. Write key-based read queries returning **0 or 1 row** backed by properly designed constraints.
3. Represent absence using `Optional<T>` or a meaningful result type rather than conflating it with data-access failures.
4. Use JDBC, JPA/Spring Data, or a repository layer with an explicit return contract.
5. Map read outcomes to HTTP 200, 404, 403, 410, or 5xx according to API policy.
6. Assess how transactions, soft deletes, tenant permissions, caches, and replicas affect the meaning of "not found."
7. Test cases where the record exists, is absent, is hidden by authorization, is deleted, or the database fails.

### Illustrative scenario

Suppose an API serves the request:

```http
GET /api/orders/19b5246b-ccbc-410b-a02f-dcde7a29df97
Authorization: Bearer <access-token>
```

Expected processing path:

```mermaid
flowchart TD
    A["HTTP GET /orders/{id}"] --> B["Authenticate user and tenant"]
    B --> C["Build lookup key<br/>(tenantId, orderId)"]
    C --> D["SELECT by key + visibility policy"]
    D --> E{"Outcome?"}
    E -->|"1 valid row"| F["Additional authorization check / DTO mapping"]
    E -->|"0 rows"| G["Return absence per policy"]
    E -->|"DB error / timeout"| H["Handle operational error, do not fake absence"]
    F --> I["HTTP 200 + data"]
    G --> J["HTTP 404 or appropriate status"]
    H --> K["5xx / retryable notice"]
```

An identifier in a URL does not carry access permission by itself. `orderId` selects the target object; the user's identity and security policy determine whether that object may be disclosed.

## 2. "Reading by key" is a data contract

An **identity key** is a value or tuple of values designed to uniquely identify an entity within a stated scope. An **access/lookup key** is the value or tuple used in search criteria. They may be the same, but not necessarily.

| Key type | Example | Expected result |
| --- | --- | --- |
| Order primary key | `(tenant_id, order_id)` | At most one order |
| Unique business key | `(tenant_id, source_system, external_order_id)` | At most one mapping to an order |
| Foreign key | `(tenant_id, customer_id)` in the orders table | May match multiple orders for one customer |
| Search index | `(tenant_id, status, created_at)` | A list of orders |
| External storage key | `bucket + object_key` | One object or one version, depending on contract |
| Partition key | `tenant_id` or creation date | Locates a data partition; does not guarantee uniqueness |

Naming a method `findOneByStatus` does not make `status` a unique key. Many orders have status `PAID`. If business logic expects at most one row, there must be a corresponding **uniqueness invariant** in the schema or data contract.

### 2.1. Three outcomes to distinguish

For a query expected to return at most one row:

| Matching row count | Meaning | Handling |
| --- | --- | --- |
| **0** | No row *matches the read condition at the current time and visibility scope* | Return an intentional absence value |
| **1** | One row satisfies the key and filters | Read, check permissions, and map data |
| **More than 1** | Uniqueness assumption is false, or a JOIN multiplied rows | Investigate constraint/query; do not silently pick the first row |

A `SELECT ... LIMIT 1` does not prove data is unique; it only truncates the output. If a key tuple must be unique, place a `PRIMARY KEY` or `UNIQUE` constraint in the database and verify the proper scope.

### 2.2. "Not found" always depends on context

This query:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id;
```

and this query:

```sql
SELECT *
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_id = :order_id
  AND deleted_at IS NULL;
```

can return different results. The second query defines "found" as **an order belonging to the authorized tenant that has not been soft-deleted**. Its empty result does not prove that the ID never existed anywhere in the database.

Therefore, repository signatures and API documentation should state the read criteria: tenant scope, visibility status, point in time, version, or physical existence.

## 3. Design schema and keys before writing Java

PostgreSQL example for a multi-tenant system:

```sql
CREATE TABLE customers (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    full_name   TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    tenant_id    UUID NOT NULL,
    order_id     UUID NOT NULL,
    customer_id  UUID NOT NULL,
    status       VARCHAR(24) NOT NULL
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(19, 2) NOT NULL
        CHECK (total_amount >= 0),
    row_version  BIGINT NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at   TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
```

Two key design decisions:

- `PRIMARY KEY (tenant_id, order_id)` guarantees at most one row per key tuple in the table.
- The composite FK `(tenant_id, customer_id)` prevents an order in one tenant from referencing a customer in another tenant.

Query to find an active order:

```sql
SELECT
    order_id, customer_id, status, total_amount,
    row_version, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND deleted_at IS NULL;
```

If no row is returned, that is an absence result **under the active-orders-only read contract**. If callers need to know whether a record was soft-deleted, a separate read path with appropriate authorization is required.

### 3.1. Primary key indexes and actual queries

PostgreSQL normally creates a unique B-tree index for a PK. For `tenant_id = ... AND order_id = ...`, the PK index serves lookups very efficiently. Typically **there is no need to create an identical duplicate index**.

However, "reading by a key" does not mean every query needs a new index:

- A very small table may be scanned sequentially more efficiently.
- Composite indexes depend on column order; filtering on the second column without the first can perform differently.
- `deleted_at IS NULL` and permission filters can affect the access plan.
- Every index adds write cost, storage overhead, WAL volume, and maintenance work.

Use `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment and measure against realistic data. Never use `LIMIT 1` to hide missing uniqueness constraints.

### 3.2. Business keys are not always immutable

Emails, phone numbers, and display names change. If an API looks up a customer by email, the method might be named `findByCurrentEmail` rather than assuming it is an immutable ID.

For IDs from external systems, namespace them:

```sql
CREATE TABLE external_order_ids (
    tenant_id         UUID NOT NULL,
    source_system     VARCHAR(80) NOT NULL,
    external_order_id VARCHAR(160) NOT NULL,
    order_id          UUID NOT NULL,
    PRIMARY KEY (tenant_id, source_system, external_order_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);
```

The key `(tenant_id, source_system, external_order_id)` identifies exactly one mapping. If no mapping exists, that does not necessarily mean the internal order does not exist; the external code may simply not have been registered yet or may still be syncing.

## 4. Representing absence: never conflate it with errors

The persistence layer must expose a **return contract** clear enough that callers do not have to guess what a result means.

| Scenario | Appropriate representation | What not to do |
| --- | --- | --- |
| Valid query, no matching row | `Optional.empty()`, a `NotFound` type, or `null` if strictly defined by the API | Throw "database unavailable" |
| Row exists | `Optional.of(value)`, `Found(value)` | Return payload without checking permissions |
| Broken connection, timeout, SQL error | Exception / dedicated operational error type | Return `Optional.empty()` |
| Multiple rows when key should be unique | Invariant/data or query error | Pick the first row and continue |
| Soft-deleted record | `NotFound` or `Gone` depending on permissions and contract | Expose deletion history to every caller by default |
| User lacks permission | Result from authorization layer, possibly hiding existence | Treat hard-to-guess IDs as authorization |
| Replica has not seen recent write | Result not yet synced with primary per consistency contract | Conclude "never existed" |
| Unparseable stored data | Data/structural or compatibility error | Treat as no record |

### 4.1. Why is `Optional<T>` suited for a simple lookup?

`Optional<OrderSnapshot>` expresses a read that **may or may not yield a value**. The caller is forced to consider the absent case through the type's API.

```java
Optional<OrderSnapshot> result = repository.findActiveById(key);

if (result.isPresent()) {
    OrderSnapshot order = result.get();
    // Process valid order.
} else {
    // No visible order matches key.
}
```

This can be expressed more concisely with `map`, `orElseGet`, or `orElseThrow`, depending on the business layer. `Optional` **does not express why a record is absent**; if you need to distinguish "deleted," "pending publication," or "does not exist," use a richer result type.

Useful conventions in Java:

- Repository `findBy...` methods return `Optional<T>` when at most one row is expected and absence is normal.
- Mandatory-existence `require...` methods can convert `Optional.empty()` into a domain exception.
- Never return `null` from a method declared to return `Optional<T>`; return `Optional.empty()`.
- Never pass `null` into `Optional.of(...)`. If a mapping allows nullable values, handle it explicitly.
- Never use `Optional` to swallow `SQLException` or connection failures.

### 4.2. Distinguishing "no row" from "column with NULL value"

Two very different situations:

```text
SELECT returns 0 rows:
    -> No matching record exists.

SELECT returns 1 row, note = NULL:
    -> Record exists; only the note field has no value.
```

If mapping a row whose `note` is `NULL` produces `Optional.empty()` for the whole entity, the application loses the existence of the record. In JDBC, `ResultSet.next()` determines **whether a row exists**; column getters determine **values inside the row**. With primitive getters, `wasNull()` may be needed to distinguish SQL NULL from a primitive default.

### 4.3. Place "not found" exceptions at the right layer

A repository can treat absence as a normal result:

```java
Optional<OrderSnapshot> findActiveById(OrderKey key);
```

But a use case such as "confirm an order" requires the order to exist, so the service can throw:

```java
OrderSnapshot order = repository.findActiveById(key)
        .orElseThrow(() -> new OrderNotFoundException(key.orderId()));
```

This is a **business exception**, not a database failure. It should be mapped to the API contract response (e.g., 404) at the HTTP boundary rather than caught in a catch-all handler that returns 500 or masks real failures.

## 5. JDBC: reading exactly one row by key

The Java 17 example below reads an active order. `tenantId` must come from an authenticated tenant context; `orderId` is parsed/validated prior to querying. The example does not handle full per-owner authorization on its own.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public final class JdbcOrderReader {
    private final DataSource dataSource;

    public JdbcOrderReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record OrderKey(UUID tenantId, UUID orderId) {
        public OrderKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(orderId, "orderId");
        }
    }

    public record OrderSnapshot(
            UUID orderId,
            UUID customerId,
            String status,
            BigDecimal totalAmount,
            long rowVersion) {}

    public Optional<OrderSnapshot> findActiveById(OrderKey key)
            throws SQLException {

        String sql = """
                SELECT order_id, customer_id, status,
                       total_amount, row_version
                FROM orders
                WHERE tenant_id = ?
                  AND order_id = ?
                  AND deleted_at IS NULL
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setObject(1, key.tenantId());
            statement.setObject(2, key.orderId());

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }

                OrderSnapshot order = new OrderSnapshot(
                        result.getObject("order_id", UUID.class),
                        result.getObject("customer_id", UUID.class),
                        result.getString("status"),
                        result.getBigDecimal("total_amount"),
                        result.getLong("row_version"));

                // The PK guarantees at most one row for this key tuple in the table.
                return Optional.of(order);
            }
        }
    }
}
```

Principles to keep in mind:

- Use `PreparedStatement` instead of string concatenation into SQL to prevent SQL injection and ensure proper type binding.
- Distinguish `!result.next()` (no rows) from failures in `executeQuery()` or `getConnection()`.
- Use `try-with-resources` to close `ResultSet`, `PreparedStatement`, and `Connection`.
- The example PK guarantees 0 or 1 row when querying `orders` directly with all key columns; in a 1-to-N JOIN, you cannot assume the result remains a single row.
- Do not catch `SQLException` and return `Optional.empty()`. Callers must know the data service failed.
- `row_version` is declared `NOT NULL` with a default; for nullable numeric columns, `getLong` needs `wasNull()` to detect NULL.
- This example omits query timeouts and retry policies; production applications should use connection pools, query/transaction timeouts, and monitoring.

### 5.1. When duplicate data is suspected

A lookup by a business code not yet protected by a UNIQUE constraint might return two rows. Treat that as an **invariant violation**, not an excuse to add `LIMIT 1` and pick arbitrarily.

```java
try (ResultSet rs = statement.executeQuery()) {
    if (!rs.next()) {
        return Optional.empty();
    }

    OrderSnapshot first = mapOrder(rs);

    if (rs.next()) {
        throw new IllegalStateException(
                "Expected at most one matching order");
    }

    return Optional.of(first);
}
```

In this snippet, `mapOrder` is an assumed internal mapper method. If a one-to-many JOIN duplicates rows for the same order, fix the query shape and mapping rather than concluding two entities share the same identity.

## 6. Java API: `Optional`, exceptions, and explicit result types

### 6.1. Choosing the design by method intent

| Java signature | Message to caller | When appropriate |
| --- | --- | --- |
| `Optional<Order> findById(Key key)` | Row may be absent | Repositories, optional lookups |
| `Order requireById(Key key)` | Absence is an error for the requested operation | Business flows requiring the entity to exist |
| `List<Order> findByCustomer(Key key)` | 0..N results possible | List queries |
| `LookupResult lookup(Key key)` | Need to distinguish meaningful domain states | Visible / deleted / processing |
| `Order getReference(...)` | Not necessarily fetched or verified to exist yet | ORM proxies/associations, **not an existence check** |

**Do not force a single return type on every operation.** Looking up a single ID differs from listing orders, which differs from requiring an entity to exist for an update.

### 6.2. Result types when multiple states must be distinguished

Java 17 can use a sealed interface:

```java
import java.util.Objects;

public sealed interface DocumentLookup
        permits DocumentLookup.Found,
                DocumentLookup.NotFound,
                DocumentLookup.Pending,
                DocumentLookup.Gone {

    record Found(DocumentSnapshot document) implements DocumentLookup {
        public Found {
            Objects.requireNonNull(document);
        }
    }

    record NotFound() implements DocumentLookup {}

    record Pending() implements DocumentLookup {}

    record Gone() implements DocumentLookup {}
}
```

In this example, `DocumentSnapshot` is a domain data type defined elsewhere. The result type lets callers see whether a document is `PENDING` or deleted. **Do not expose these states automatically to all users:** only reveal `Gone` or `Pending` when the caller is authorized to know the resource exists and its lifecycle state.

A DB error should still travel through a separate error path, such as an infrastructure exception or structured `Failure` type, rather than being folded into `NotFound`. In functional styles using `Either<Error, Option<Value>>`, the idea is likewise to separate **read failure** from **absent read result**.

### 6.3. Why `null` is error-prone

A method `Order findById(...)` returning `null` on absence makes accidental dereferencing easy:

```java
Order order = repository.findById(orderId);
sendInvoice(order.customerId()); // Potential NullPointerException.
```

`Optional<Order>` does not automatically make logic right, but it puts absence into the method signature. In legacy code using `null`, enforce clear rules and convert to `Optional` at the repository boundary to prevent ambiguous representations from spreading.

Do not use `Optional` as a persistent field type on JPA entities just because repositories return `Optional`: entity mapping and API contracts are separate concerns.

## 7. JPA and Spring Data: find, getReference, and "not found"

JPA commonly loads by primary key with `EntityManager.find(...)`:

```java
OrderEntity entity = entityManager.find(OrderEntity.class, orderPk);

if (entity == null) {
    // Not found under identity and configured filter policies.
}
```

With Spring Data JPA:

```java
Optional<OrderEntity> result = repository.findById(orderPk);
```

Both can work for key lookups, provided you understand:

- `find`/`findById` targets identity (PK) and does not automatically apply a "not deleted" business filter unless configured via mapping/filters/queries.
- `getReference(...)` or `getReferenceById(...)` typically obtains a reference/proxy **without necessarily executing a SELECT immediately**. Accessing the proxy later may reveal the entity does not exist; do not use them as an existence test.
- Within the same persistence context, an entity may already reside in the first-level cache; that differs from always reading a fresh snapshot from the database.
- Accessing a lazy association outside a transaction/session can cause a loading error; it does not mean the record does not exist.
- With composite keys, `@EmbeddedId` or `@IdClass` must align consistently with the schema's real PK/FK definitions.

### 7.1. Spring Data repository example with visibility condition

```java
public interface OrderRepository
        extends JpaRepository<OrderEntity, OrderPk> {

    Optional<OrderEntity> findByTenantIdAndOrderIdAndDeletedAtIsNull(
            UUID tenantId,
            UUID orderId);
}
```

This is an **illustrative method name** assuming the entity exposes direct properties `tenantId`, `orderId`, and `deletedAt`. If `tenantId`/`orderId` live inside an `@EmbeddedId`, the property path in a derived query differs (e.g., traversing through `id`). In actual implementation, match your entity mapping or write explicit JPQL/SQL.

In particular, never accept tenant information unconditionally from a request body. The service must derive the authorized tenant from the authenticated session and verify row access rules as required by business policy.

## 8. From repository to HTTP: 404, 403, 410, and 5xx

When an API requests a single resource, states must map consistently with the application's contract.

| Case | Typical HTTP status | Notes |
| --- | --- | --- |
| Order exists and caller is authorized | **200 OK** | Return DTO containing only permitted fields |
| No visible resource for the key | **404 Not Found** | Do not disclose whether another tenant has that ID |
| Caller is authenticated but lacks permission and policy allows disclosure | **403 Forbidden** | Not required to confirm the ID is valid |
| Resource existed, was permanently removed, and disclosure is allowed | **410 Gone** | Use only when the system actually knows this state and the API contract distinguishes it |
| Data is pending processing and caller may know | **200/202** or explicit domain status | Depends on the resource/job contract |
| Database timeout, pool exhausted, or unreachable | **5xx**, often 503 when temporarily unavailable | Never return 404 to mask outages |
| Malformed ID in URL | **400 Bad Request** or equivalent router rule | No need to query the DB when parsing fails |

A `404` response **does not prove** an ID was never issued. It could be a soft-deleted resource, not yet synced to the read store, or hidden by security policy.

### 8.1. Service and controller design

Suppose a service looks up an order within the authorized tenant and enforces additional policies when required:

```java
public OrderView requireVisibleOrder(
        AuthenticatedActor actor,
        UUID orderId) {

    UUID tenantId = actor.authorizedTenantId();

    return orderRepository
            .findActiveById(new OrderKey(tenantId, orderId))
            .filter(order -> authorization.canRead(actor, order))
            .map(orderMapper::toView)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
}
```

The example references application types (`AuthenticatedActor`, `OrderKey`, `OrderView`, etc.). Key principle: **filter authorization before exposing data**. If policy dictates hiding existence, both "no row" and "not permitted" can map to 404 after authentication. For other APIs, 403 is appropriate when callers are allowed to know a resource exists.

Controller example (Spring MVC):

```java
@GetMapping("/api/orders/{id}")
public ResponseEntity<OrderView> getOrder(
        @PathVariable UUID id,
        Authentication authentication) {

    AuthenticatedActor actor =
            authenticatedActorFactory.from(authentication);

    OrderView view = orderService.requireVisibleOrder(actor, id);

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(view);
}
```

These components are architectural illustrations, not a standalone compilable project without defining the referenced types/services. `OrderNotFoundException` needs an exception handler to return 404 consistently; `DataAccessException` or connection failures must not be caught by that handler and turned into 404.

### 8.2. Should you return 200 with `null`?

If an endpoint means "fetch one order," returning `200 OK` with a JSON `null` literal can keep clients from distinguishing a missing resource from a valid payload. Usually 404 is clearer. However, an API designed as a **statused lookup** or batch lookup may return 200 with a structure such as:

```json
{
  "key": "order-42",
  "found": false,
  "value": null
}
```

This structure is appropriate **when the API contract defines it** and clients do not rely on 404 for control flow. Not every interface must use the same representation.

## 9. Key-based reads in multi-tenant systems and security

**Insecure Direct Object Reference (IDOR)** occurs when an API accepts a user-supplied ID and returns a record without verifying authorization for that object.

Unsafe example:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id;
```

If `order_id` can be guessed or leaked via logs, a user in tenant A can probe tenant B's IDs. Random UUIDs make guessing harder, **but do not replace authorization**.

Better scoped query:

```sql
SELECT o.order_id, o.customer_id, o.status
FROM orders AS o
WHERE o.tenant_id = :authorized_tenant_id
  AND o.order_id = :order_id
  AND o.deleted_at IS NULL;
```

Even so, one tenant contains multiple users with different roles: knowing `tenant_id` does not automatically authorize viewing every order in that tenant. Depending on policy, add owner conditions, permission tables, service-layer filters, or DB Row-Level Security (RLS).

### 9.1. 404 or 403 when unauthorized?

Two valid design choices depending on context:

- **Hide existence:** resources outside the caller's permission scope return 404 to avoid confirming an ID is real.
- **Report missing permission:** return 403 when the product permits telling the caller a resource exists without access rights.

What is invalid is reading data before checking permissions and accidentally leaking sensitive details in error messages. Status rules must be consistent and tested.

### 9.2. Never trust client-supplied tenant parameters

```text
GET /api/tenants/{tenantId}/orders/{orderId}
```

Even when `tenantId` is in the route, the server must verify the caller has access to that tenant. SQL filters alone do not guarantee a parameter was authenticated. With RLS, check carefully how connection pooling sets and resets tenant context so context never bleeds across requests.

## 10. Soft deletes, archival, and not-found state

`deleted_at IS NULL` ensures only non-soft-deleted records are read. That is a business decision, not just query tuning.

| Record state | Public read path | Admin/audit read path |
| --- | --- | --- |
| Active | May return 200 if authorized | May return data with history |
| Soft-deleted | Usually 404 | May return deleted status if permitted |
| Archived out of hot DB | Usually 404 or redirected to history API | May query separate archive store |
| Hard-deleted | No record exists | May retain only tombstone or minimal audit per policy |
| Syncing/unpublished | Depends on contract | May return pending state to authorized users |

A soft-deleted row should not be treated as "completely gone from the system." Foreign keys, audits, unique indexes, backups, and old events can still reference it.

In particular, if uniqueness applies only to active records, **restoring** a soft-deleted record can fail because a newer record reused the business key. Handle restoration with a controlled workflow rather than blind recovery.

### 10.1. `404` does not mean it is safe to recreate

A workflow might do:

```text
findById(key) -> not found
insert(key, data) -> create new
```

If the record was hidden by soft deletion, permissions, replica lag, or was just created by another transaction, inferring "does not exist" is wrong. Even with read-before-create, you still need `UNIQUE`/`PRIMARY KEY` constraints and conflict handling. Create APIs need their own identity, idempotency, and state rules; never let a 404 from a filtered query drive the entire lifecycle.

## 11. Consistency: not found as of when?

In a database with transactions and replicas, read results depend on **the observation time** and the read source.

### 11.1. Read after write

Suppose a client creates an order on the primary, then immediately calls GET against a read replica:

```mermaid
sequenceDiagram
    participant Client
    participant Primary
    participant Replica

    Client->>Primary: INSERT order O-17
    Primary-->>Client: COMMIT / success
    Client->>Replica: GET O-17
    Replica-->>Client: Not found (log not yet applied)
    Primary-->>Replica: Replication catches up
    Client->>Replica: GET O-17
    Replica-->>Client: Found
```

This is **replica lag**, not necessarily data loss. If an API needs *read-your-writes*, you can:

- Read from the primary during a post-write window or for queries requiring strong consistency.
- Use session stickiness or commit-position tracking to wait for the replica to catch up, if supported by the platform.
- Return the necessary creation details in the write response and only re-read when appropriate.
- Document the endpoint's consistency model explicitly for clients.

Do not endlessly retry every 404: a resource may truly not exist, and continuous retries create unnecessary load. Retry only when there is **sound reason** to believe the read source is lagging or an asynchronous operation has not completed.

### 11.2. Race between read and update

A read returning "active order exists" does not guarantee the order remains active when a subsequent `UPDATE` runs. Between the two SQL statements, another transaction may delete, cancel, or increment the version.

Conditional update example:

```sql
UPDATE orders
SET status = 'PAID',
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND deleted_at IS NULL
  AND row_version = :expected_version
RETURNING order_id;
```

Zero updated rows can mean:

- The ID does not exist.
- The record was soft-deleted.
- The version changed.
- Additional permission/status conditions no longer hold.

Therefore, `UPDATE ... RETURNING` returning 0 rows **does not automatically mean 404**. Deciding between 409 Conflict and 404 may require a diagnostic read consistent with permission and isolation policies; remember state can keep changing during diagnosis. When invariants must be protected, use transactions, optimistic locking, or `SELECT ... FOR UPDATE` where appropriate.

### 11.3. Isolation and snapshots

- Under PostgreSQL `READ COMMITTED`, consecutive SELECTs inside a transaction can observe different committed states.
- Under `REPEATABLE READ`, a transaction generally sees a stable snapshot per engine rules, though it must still handle update conflicts.
- Under `SERIALIZABLE`, the database may abort a transaction to preserve serializability; the application must retry the whole transaction when safe and appropriate.

Do not rely on higher isolation as a magic way to "make `Optional.empty` stay true forever." Absence is only true within its snapshot and query scope. Database constraints and business protocols protect subsequent creates/updates.

## 12. Caches and "negative caching"

Key lookups are common candidates for caching:

```text
cacheKey = (tenantId, orderId, visibilityPolicyVersion)
value    = OrderSnapshot or absent result with TTL
```

**Negative caching** temporarily stores "not found" results to avoid repeatedly hitting the DB for nonexistent keys. It can help, but carries risks:

- A record was just created while the cache still holds "not found."
- A record waiting for replica sync gets cached as nonexistent for too long.
- Missing tenant in the cache key mixes results across organizations.
- Sharing cached entries for `403` and `404` leaks or misapplies user permissions.
- Mapping a DB outage to "not found" and caching it prolongs the incident after the DB recovers.

Useful rules:

1. Cache only **confirmed contract-level absences**, never infrastructure exceptions as misses.
2. Use short TTLs or invalidation on resource creation/restoration; no single TTL fits all domains.
3. Include proper namespace/tenant and visibility conditions in cache keys; never put secrets in keys/logs.
4. When permissions change frequently, prefer caching internal data and **checking permissions on every response**, or key caches with versioned, bounded policy/actor scopes.
5. Monitor hit/miss rates, stale reads, cache ratios, and latency; better speed is not enough if correctness breaks.

For HTTP, 404 responses can sometimes be cached under protocol rules and headers. For private or mutable data, set appropriate `Cache-Control` headers (e.g., `no-store` when needed); avoid letting CDNs share personal resource responses.

## 13. Distinguishing operational failures from nonexistent results

A SQL query that completes normally with zero rows is fundamentally different from a query that could not execute.

| Situation | Characteristics | Handling |
| --- | --- | --- |
| `ResultSet.next() == false` | Query succeeded, 0 rows | Return absence |
| Connection lost, pool exhausted | No reliable answer from data source | Report infrastructure error, monitor, controlled retry if appropriate |
| Query timeout | No read result per contract | Do not turn into 404 |
| SQL syntax / mapping error | Implementation bug | Fix code/schema; do not blindly retry |
| Corrupt/unparseable record | Data exists but cannot be read validly | Report integrity/compatibility error |
| Multiple rows when uniqueness expected | Broken constraint or query | Invariant violation; reconcile |
| Unauthorized / filtered by RLS | Record not visible in permission scope | Handle per authorization policy; do not infer physical absence |

### 13.1. Safe read retries differ from write retries

In principle, GETs do not create business side effects such as payments, so HTTP/DB retries are generally less hazardous than write retries. However:

- Continuous retries when the DB is overloaded can trigger a *retry storm*.
- Timeouts need a total request budget, not just per-attempt timeouts.
- When an absent read result is valid, **do not retry 404 by default**.
- Retrying across a mutable record can observe state changes between attempts; callers must understand snapshot/consistency semantics.
- If a GET silently causes side effects like recording a billing event, that is a broken API design that must be fixed.

Use backoff and jitter for transient errors, circuit breakers where appropriate, and metrics separating `not_found`, `forbidden`, `timeout`, and `unavailable`.

### 13.2. Controlled logging and observability

Metrics to separate:

- `lookup_found_total` and `lookup_not_found_total` by resource/flow.
- `lookup_error_total` by operational error category.
- p50/p95/p99 latency and read throughput.
- 404 rate by endpoint and appropriately anonymized tenant/source.
- Replica lag, negative-cache hits, and read-after-write events.
- Mapping errors, corrupt data, or duplicate-key detections.

Do not log full customer records or tokens just to investigate 404s. Use trace IDs and non-sensitive technical identifiers with proper log access controls and clear retention policies.

## 14. Performance of key-based reads

A PK read with an index is usually fast, yet real-world performance depends on many factors:

- Do the table and index fit in RAM, or do reads hit disk pages?
- Is the key overly wide or the composite key excessively long?
- Does related data live in other tables, causing the ORM to trigger N+1 queries?
- Does a single request read one record or actually traverse hundreds of associations?
- Is the connection pool contended, or are read transactions held open too long?
- Do replicas/caches offload work at the cost of stale data or SLO violations?
- Is data partitioned by tenant/date, and does the query include conditions allowing partition pruning?

### 14.1. SELECT only the required columns

```sql
-- When only status and version are needed:
SELECT status, row_version
FROM orders
WHERE tenant_id = :tenant_id
  AND order_id = :order_id;
```

Loading full entities with unnecessary blobs or lazy relationships increases I/O, network traffic, and memory usage. DTO projections reduce data transfer while still requiring proper authorization and mapping logic.

### 14.2. Reading multiple keys at once

If an API needs 100 orders, calling the repository 100 times creates excessive round trips. You can batch using `IN`, `ANY`, or a temporary table depending on the tooling; the result is **the set of keys found**.

PostgreSQL example:

```sql
SELECT order_id, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND order_id = ANY(:order_ids);
```

How a UUID array is bound depends on the driver/JDBC; the SQL snippet illustrates the concept. When a caller requests 100 keys and receives 97 rows, report clearly **which 3 keys were not found**, and never assume DB row order matches input order.

When batching across scopes, verify authorization per key or constrain the key set to the permitted context. For very large ID lists, avoid unbounded SQL statements; chunk within engine limits and inspect query plans.

### 14.3. Distinguishing `exists` and `find`

Sometimes the caller only needs to know whether a visible record exists:

```sql
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE tenant_id = :tenant_id
      AND order_id = :order_id
      AND deleted_at IS NULL
);
```

`EXISTS` is suited to checking presence in the **query's snapshot**, but it does not guarantee the record still exists at a subsequent write. Calling `exists` then `insert` does not replace `UNIQUE`, and calling `exists` then `update` does not replace optimistic locking/transactions.

When the caller needs the data, issuing `existsById` followed by `findById` creates an extra round trip and widens the race window. Calling `findById` once and handling `Optional` is preferable in most cases.

## 15. Testing the key-based read contract

A test suite should cover both normal behavior and common failure boundaries.

| Test | Data/condition | Expected outcome |
| --- | --- | --- |
| Record exists | Valid PK, active row | `Found`/`Optional.of` |
| Record absent | Valid PK, does not exist | `NotFound`/`Optional.empty` |
| Malformed ID | URL string fails UUID parse | Input error (usually 400), no DB call |
| Other tenant's record | ID exists only in another tenant | No data leaked; 404 or policy response |
| Same tenant, actor unauthorized | Authz deny | No content returned; status per contract |
| Soft-deleted record | `deleted_at != NULL` | Public read path returns absent |
| Nullable column | Row exists, optional field is NULL | Record returned; optional field properly null |
| Database timeout | Query fails to complete | Infrastructure error, never 404 |
| Multiple rows breaking uniqueness | Corrupt data or row-multiplying JOIN | Error detected, never random selection |
| Replica lag | Newly written, replica behind | Behavior matches consistency contract |
| Stale negative cache | Cached miss, then resource created | Invalidated or expires per contract |
| Read-then-update race | Version changes between steps | Safe conflict/retry per business rules |
| Restored deleted record | Transitioned back to active per policy | Lookup sees new state, cache updated |
| Batch lookup missing some IDs | Mix of existing/missing IDs | Identifies exact missing IDs regardless of SQL order |

Repository tests against a real database or equivalent environment verify unique constraints, FKs, transaction isolation, and `NULL` semantics. Mocks only verify Java logic; **they do not prove** the database behaves as intended.

### 15.1. Testing DB errors separately from not found

Tests should enforce this separation:

```java
// Pseudocode: repository returns a valid absence value.
when(repository.findActiveById(key))
        .thenReturn(Optional.empty());
assertThrows(OrderNotFoundException.class,
        () -> service.requireOrder(actor, key.orderId()));

// Pseudocode: read failure is never converted into NotFound.
when(repository.findActiveById(key))
        .thenThrow(new DataAccessResourceFailureException("DB unavailable"));
assertThrows(DataAccessResourceFailureException.class,
        () -> service.requireOrder(actor, key.orderId()));
```

Exception class names belong to the application/framework and the snippet omits imports, mocks, and setup. The essential check is that **absence follows one branch while infrastructure failures follow another**.

## 16. Case study: looking up an invoice by internal ID and partner code

A Java invoice service offers two lookups:

- `GET /invoices/{invoiceId}`: look up by internal ID.
- `GET /partners/{partnerId}/invoices/{externalInvoiceNo}`: look up by partner-assigned number.

Requirements:

- Two partners can use the same `externalInvoiceNo`.
- Each tenant may read only its own invoices; an employee may be restricted by department.
- Cancelled invoices are retained for audit but excluded from normal public lookup APIs.
- Metadata lives in the database; PDFs may live in object storage.
- Sometimes metadata exists while the PDF file is still being generated.
- The service uses read replicas and caching for hot reads.

### 16.1. Key and state model

```sql
CREATE TABLE invoices (
    tenant_id       UUID NOT NULL,
    invoice_id      UUID NOT NULL,
    department_id   UUID NOT NULL,
    status          TEXT NOT NULL
        CHECK (status IN ('PENDING', 'READY', 'CANCELLED')),
    pdf_object_key  TEXT,
    row_version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, invoice_id)
);

CREATE TABLE partner_invoice_ids (
    tenant_id           UUID NOT NULL,
    partner_id          UUID NOT NULL,
    external_invoice_no TEXT NOT NULL,
    invoice_id          UUID NOT NULL,
    PRIMARY KEY (tenant_id, partner_id, external_invoice_no),
    FOREIGN KEY (tenant_id, invoice_id)
        REFERENCES invoices (tenant_id, invoice_id)
);
```

While the PDF is generating, metadata can be in `PENDING`. This is an **existing record** even though the file content is not ready yet. Therefore, `findInvoiceMetadata` must not return `Optional.empty()` solely because `pdf_object_key` is NULL.

### 16.2. Looking up by external code

```sql
SELECT
    i.invoice_id,
    i.department_id,
    i.status,
    i.pdf_object_key
FROM partner_invoice_ids AS m
JOIN invoices AS i
  ON i.tenant_id = m.tenant_id
 AND i.invoice_id = m.invoice_id
WHERE m.tenant_id = :authorized_tenant_id
  AND m.partner_id = :partner_id
  AND m.external_invoice_no = :external_invoice_no;
```

Outcome branches:

| Query result | Domain meaning | Response direction |
| --- | --- | --- |
| 0 rows | No visible mapping for tenant/partner | 404 per contract |
| `PENDING` row | Invoice exists, PDF not ready yet | Permitted pending/job status |
| `READY` row, caller has department permission | Ready data available | 200 metadata, or download PDF after authz check |
| `CANCELLED` row | Kept for audit | Usually 404 in public API; admins can view history |
| Row exists, caller lacks department permission | Must not disclose | 403/404 per policy |
| DB failure | Status cannot be determined | 5xx, with monitoring and appropriate retry |
| DB says READY, file missing | Cross-DB/object inconsistency | Consistency error + reconciliation; do not call it nonexistent invoice |

### 16.3. Resilient processing path

```mermaid
flowchart TD
    A["Request by internal ID / partner code"] --> B["Authenticate tenant, partner, and actor"]
    B --> C["Look up key in DB"]
    C --> D{"Visible metadata exists?"}
    D -->|No| E["NotFound result per policy"]
    D -->|Yes| F{"Authorized to view?"}
    F -->|No| G["403 or 404 to hide existence"]
    F -->|Yes| H{"Status?"}
    H -->|PENDING| I["Return processing status"]
    H -->|CANCELLED| J["Return Gone/NotFound per policy"]
    H -->|READY| K["Fetch PDF by object key"]
    K --> L{"PDF available?"}
    L -->|Yes| M["Return resource"]
    L -->|No| N["Log consistency error + reconcile"]
```

In this flow, there are **two reads using two different keys**: looking up the invoice by ID/partner code in the DB, and looking up the file by object key in object storage. "File not found" **does not mean** "invoice not found." Separate the causes and know the source of truth for state.

## 17. Common mistakes and how to fix them

**Mistake 1 — Catching all exceptions and returning null.** When the database loses connectivity, the app reports "order not found" and may recreate data. Return absence only when the query succeeds with no matching rows.

**Mistake 2 — Using `LIMIT 1` instead of uniqueness.** Duplicate data remains; callers receive an arbitrary row. Design PK/UNIQUE constraints and assert expected row counts.

**Mistake 3 — Querying by ID alone without tenant.** Risks cross-organization data exposure. Use properly scoped keys and enforce authorization in service/DB.

**Mistake 4 — Calling `exists` before `find` when reading.** Adds extra queries and race windows. Call `find` once and handle absence.

**Mistake 5 — Turning a NULL column into "no entity."** Distinguish missing rows from unset attributes.

**Mistake 6 — Assuming `getReference` verified existence.** ORMs may return an unfetched proxy; failure surfaces later on access.

**Mistake 7 — Reading from a lagging replica and concluding a record was never created.** Read-after-write contracts must specify read source and consistency guarantees.

**Mistake 8 — Caching 404 too long or omitting tenant/policy from keys.** Causes stale misses and authorization leaks. Design TTLs, invalidation, and key namespaces carefully.

**Mistake 9 — Treating 0 affected rows on UPDATE as a definite 404.** It could be a version conflict, soft delete, or changed business predicate. Diagnose per policy and keep transactions sound.

**Mistake 10 — Returning `410 Gone` for every soft-deleted resource.** That status can disclose prior existence; use it only when callers are permitted to know.

**Mistake 11 — Loading full entities/associations when only a few columns are needed.** Increases I/O, N+1 queries, and latency. Use projections where appropriate.

**Mistake 12 — Turning a 404 from a filtered read directly into an INSERT.** The record may be hidden or concurrently inserted. Protect creation with constraints, transactions, and idempotency.

## 18. Exercises and self-check questions

**Exercise 1 — Key-based read with JDBC.** Using the `orders` schema in Section 3, implement `Optional<OrderSnapshot> findActiveById(OrderKey key)`, a `requireActiveOrder` method converting absence into `OrderNotFoundException`, and an HTTP handler returning 404 per contract. Test when `total_amount` or an optional attribute is NULL and when the query throws `SQLException`.

**Exercise 2 — Read-after-write.** Suppose POST creates an order successfully, but an immediate GET via a replica returns 404. Write two solutions: reading from primary for read-your-writes, or tracking commit position to wait for replica catch-up. Compare latency, complexity, and timeout behavior.

**Exercise 3 — Multi-tenant authorization.** An employee in tenant A probes an order ID from tenant B. Write a tenant-scoped query with a department permission check. Decide whether the API returns 403 or 404 and explain existence-disclosure risks.

**Exercise 4 — Negative caching.** Design a cache for looking up newly created documents with a short TTL. Specify the cache key, invalidation policy on create/restore/delete, and how to prevent caching connection errors as NotFound.

### Self-check questions

1. Why does a `SELECT` returning 0 rows not prove an ID never existed?
2. What is the difference between `findById` returning `Optional.empty()` and a DB connection error?
3. When is `Optional<T>` sufficient, and when is a `Found/NotFound/Pending/Gone` result type needed?
4. How does `ResultSet.next() == false` differ from a row where `note = NULL`?
5. Why does an index on `status` not turn `status` into a unique key?
6. Why is `UNIQUE` necessary even if Java calls `exists` before creating?
7. Does `EntityManager.getReference` guarantee the record exists when called?
8. If an API receives `tenantId` in the path, which step determines the actually authorized tenant?
9. Why should unauthorized resources sometimes return 404 instead of 403?
10. Under replica lag, why might a 404 right after POST not indicate lost data?
11. If `UPDATE ... WHERE row_version = ?` affects 0 rows, why is that not enough to conclude 404?
12. What conditions does negative caching need to avoid holding stale misses too long?
13. When batch-reading 100 keys and only 97 rows return, what information should the caller receive?
14. Why should a `PENDING` invoice with metadata but no PDF yet not be treated as nonexistent?
15. Which tests distinguish infrastructure failures from valid absent results?

**Conclusion:** Reading by key looks simple yet carries a crucial contract: **a successful read with zero rows** is a meaningful outcome, distinct from **a data-access failure** and distinct from **lacking permission to view the data**. By designing proper keys and constraints, using `Optional` or explicit result types, enforcing tenant boundaries, understanding snapshots and replicas, and handling HTTP/caching/retries consistently, a Java application can represent absence clearly without hiding errors, causing duplicates, or leaking information.
