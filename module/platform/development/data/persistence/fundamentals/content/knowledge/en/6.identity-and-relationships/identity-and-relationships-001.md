# Record Identity and Access Keys

When a Java application stores customer or order information, the system must answer two very close yet distinct questions: **which record is being referred to** and **which value should be used to locate that record**. Choosing the wrong key can cause the system to create duplicate customers, mistakenly update an order belonging to another tenant, return slow query results as data grows, or lose links when a user changes their email.

This lesson belongs to the **Identity and Relationships** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Within the scope of durable data persistence—from data modeling, schemas, queries, and indexes to transactions, isolation, concurrency control, schema evolution, and security—defining the right keys is the foundation for a Java application to store, link, read, and modify data reliably.

After this lesson, learners should know how to:

1. Distinguish logical identity, business keys, lookup keys, index keys, and the physical location of a record.
2. Choose primary keys, candidate keys, surrogate keys, and composite keys with a clear **uniqueness scope**.
3. Use database constraints to protect uniqueness and referential integrity, even when multiple requests run concurrently.
4. Design indexes around how the application actually searches and sorts data.
5. Connect identities across Java/JPA, SQL, APIs, and other storage systems while preserving access control.
6. Maintain references to the same record when data is renamed, moved, soft-deleted, restored, or undergoes schema changes.

## 1. Where Do Record Identity and Access Keys Differ?

Suppose an application has a customer:

| Attribute | Illustrative Value | Role |
| --- | --- | --- |
| `customer_id` | `f894...` (UUID) | Stable internal identity of the customer |
| `email` | `mai@example.test` | Business attribute, usable for searching |
| `crm_customer_code` | `CRM-01482` | Key issued by the CRM system for reconciliation |
| `tenant_id` | `t-17` (illustrative symbol) | Organizational scope containing the record |
| `display_name` | `Nguyễn Mai` | Display information, should not be an identifying key |
| `page/row location` | Internal location managed by the storage engine | Physical location that can change |
| `access_token` | Secret string issued for an access session | Authentication credential, not a customer ID |

**Logical identity** (*identity*) makes it possible to assert that two reads at different points in time refer to the same business entity. An **access key / lookup key** is a value or set of values used to find data quickly. A record can have one stable identity and multiple lookup keys: by ID, by current email, by CRM code, or by verified phone number.

For example, when a user changes their email, `customer_id` remains unchanged. The lookup index by email must reflect the new email; order history must not shift to another customer merely because the email address changed.

**Important distinction:** the term "access key" in storage system contexts is also sometimes used to mean **a secret key granting access to a service** (such as an API key). In this lesson, a **data access key** primarily means a value used to locate a record. A record's ID must **not** be treated as proof that the caller has permission to view or modify that record.

### Four Layers to Separate

```mermaid
flowchart TD
    A["Business request<br/>View customer's orders"] --> B["Identify identity<br/>(tenant_id, order_id)"]
    B --> C["Choose access path<br/>PK / index / query"]
    C --> D[("Physical storage object<br/>page, row, file, object")]
    D --> E["Verify and return data<br/>per permissions and API contract"]
```

- **Identity:** knowing **which record** must be operated on.
- **Access path:** knowing the **efficient retrieval path** to the record.
- **Physical location:** the storage engine decides which disk page, page cache, or position holds the bytes.
- **Authorization:** the application and/or database decides **who is allowed** to perform the operation.

A perfect primary key still does not prevent data leaks if the API fails to check the caller's tenant and permissions.

## 2. Key Types in a Data Model

| Term | Definition | Example | Notes |
| --- | --- | --- | --- |
| **Superkey** | Set of attributes that uniquely distinguishes a row under the relation's constraints | `(customer_id, email)` when `customer_id` is already unique | May contain redundant attributes |
| **Candidate key** | Minimal superkey; no attribute can be removed while remaining unique | `customer_id` or a stable, unique customer code | There can be multiple candidate keys |
| **Primary key (PK)** | Candidate key chosen to identify rows in a table | `customer_id` or `(tenant_id, customer_id)` | Must be unique and non-NULL |
| **Alternate key** | Candidate key not chosen as the PK | `(tenant_id, loyalty_number)` if stable and always present | Typically protected with `UNIQUE` |
| **Natural/business key** | Attribute carrying meaning from the business domain or an external system | Enterprise-issued order code | May change or be unique only within a scope |
| **Surrogate key** | Technical value generated specifically for identification | UUID, sequence-generated integer | Does not automatically replace business uniqueness constraints |
| **Composite key** | Key consisting of multiple attributes | `(tenant_id, order_id)` | Column order affects index-based access |
| **Foreign key (FK)** | Reference from a row in this table to a referenceable key in another table | `orders.customer_id → customers.customer_id` | Must protect tenant scope and delete/update behavior |
| **External key** | ID issued by an external source | `(partner_id, external_order_id)` | Needs the issuer's namespace |
| **Index/search key** | Attribute used to find/filter/sort via an index | `(tenant_id, created_at)` | May be non-unique and is not identity |
| **Partition/shard key** | Attribute determining where data is partitioned | `tenant_id`, creation date, or ID hash | Serves data distribution, not necessarily identification |

Key types can **overlap in value while differing in responsibility**. For example, `customer_id` is both a PK and indexed for fast access. Conversely, `created_at` is indexed for sorting but cannot be a PK: multiple orders can be created at the same timestamp.

### Candidate Keys and Uniqueness Rules

An attribute is a candidate key only when **business semantics guarantee uniqueness**, not merely because today's dataset happens to contain no duplicates. For instance, emails in a table might currently have no duplicates, yet users can change their email, omit an email, share an email, or an organization might allow email reuse. In that case, email does not meet the requirements of a stable identity.

Conversely, some business codes are clearly defined as immutable, unique, and can always serve as a key. Choosing a key should be based on **long-term rules** and the consequences of change, not purely on a preference for UUIDs or auto-incrementing numbers.

## 3. Criteria for Choosing a Good Identifying Key

An identifying key should be evaluated against these criteria:

1. **Uniqueness:** no two distinct entities share the same key within the defined scope.
2. **Stability:** avoid changing with name, location, email, status, or display logic.
3. **Mandatory presence:** every record must be identified as soon as it is considered to exist; a PK in SQL cannot be NULL.
4. **Scope:** clearly define whether the key is unique system-wide, within a tenant, within a source, or within a period.
5. **Minimality:** do not include unnecessary attributes in the key unless used to accurately express scope.
6. **Referenceability:** easy to use reliably across FKs, APIs, logs, and synchronized data.
7. **Operational impact:** key size, generation order, write frequency, and topology affect indexes, shards, and performance.

Do **not** use **CSV line order**, array position, display sequence numbers, page numbers, or a row's physical address for long-term record identification. Those values can change after re-import, data compaction, deletion, or sorting.

### Global vs. Scoped Identity

Two different stores might both issue the order code `ORD-001`. If the code is unique only **within each store**, the right identity may be:

```text
(store_id, order_number)
(tenant_id, partner_id, external_order_number)
(tenant_id, document_id)
```

Do not assume a string is "globally unique." A name like `external_id` does not clarify who issued it or which scope guarantees uniqueness. Missing a namespace can cause **overwriting or mis-linking data across organizations**.

In a multi-tenant system, a composite key `(tenant_id, entity_id)` is an explicit way to protect data relationships. Even if `entity_id` is a UUID with extremely low collision probability, including `tenant_id` in FKs and queries still expresses ownership boundaries. If using a globally unique UUID as the PK, there must still be another reliable mechanism to enforce tenant boundaries on all links and access checks.

## 4. Natural Keys, Surrogate Keys, and Common ID Types

### 4.1. Comparing Options

| Option | Strengths | Trade-offs |
| --- | --- | --- |
| Sequential integer (sequence/identity) | Compact key, favorable for many indexes and sequential write patterns | May reveal scale or generation order if exposed publicly; distributed ID generation requires design |
| Random UUID | Generated independently across processes; little coordination needed at the issuer | Longer key than integers; randomness can reduce B-tree locality |
| Time-ordered ID | Can be favorable for time-based sorting/writes | Must inspect ID generation method, collision potential, and leaked timing metadata |
| Stable business code | Useful for reconciliation and communicating with external systems | Can be long, subject to rule changes, and unique only within a namespace |
| Composite key of tenant + local ID | Clearly expresses ownership scope and FKs | More columns in JOINs/INDEXes; all read/write paths must stay consistent |

No key type automatically solves security, querying, consistency, or retries on its own. A UUID is a way of generating an ID, **not an authorization mechanism or an idempotency key**. Regardless of ID generation strategy, the database must still use primary key or unique constraints to protect invariants.

### 4.2. Surrogate Keys Do Not Bypass Business Uniqueness

Suppose the customer table uses a UUID `customer_id`. If business rules state that **each tenant can only have one member account per membership number**, the DB still needs a unique constraint on `(tenant_id, membership_number)`. With only a UUID PK, two concurrent requests could create two customers with the same membership number but different UUIDs.

Conversely, do not place `UNIQUE(email)` system-wide if a single user is allowed to have accounts in multiple tenants or if email rules differ. Constraint scope must match the business contract.

### 4.3. Normalizing Keys Before Comparison

Some input keys require normalization:

- Trim whitespace according to contract.
- Normalize Unicode when the issuing system defines equivalence rules.
- Explicitly specify case sensitivity.
- Preserve leading zeros if code `000123` differs from `123`.
- Do not automatically strip hyphens from codes without authorization.

For example, with email addresses, a product might require case-insensitive lookup within a scope, yet **must not blindly apply arbitrary lowercasing or strip dots/plus tags** across every email provider. A wrong normalization policy can merge two distinct addresses. Document the rule and verify it with the data source.

## 5. Key Design in PostgreSQL: An End-to-End Example

Suppose a multi-tenant platform stores customers and orders; CRM customer codes from different partners may collide. The PostgreSQL example below illustrates **keys, FKs, and uniqueness scope**.

```sql
CREATE TABLE customers (
    tenant_id       UUID NOT NULL,
    customer_id     UUID NOT NULL,
    display_name    TEXT NOT NULL,
    email_original  TEXT,
    email_lookup    TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE external_customer_ids (
    tenant_id           UUID NOT NULL,
    source_system       VARCHAR(80) NOT NULL,
    external_customer_id VARCHAR(160) NOT NULL,
    customer_id         UUID NOT NULL,
    PRIMARY KEY (tenant_id, source_system, external_customer_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);

CREATE INDEX ix_external_customer_by_target
    ON external_customer_ids (tenant_id, customer_id);

CREATE TABLE orders (
    tenant_id       UUID NOT NULL,
    order_id        UUID NOT NULL,
    customer_id     UUID NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          VARCHAR(24) NOT NULL,
    row_version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);

CREATE TABLE order_lines (
    tenant_id      UUID NOT NULL,
    order_id       UUID NOT NULL,
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    sku            VARCHAR(80) NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id, line_no),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);
```

These constraints protect the following:

- Within a tenant, a `customer_id` and an `order_id` each uniquely identify one corresponding record.
- An order can only reference a customer **in the same tenant** because the FK includes `tenant_id`.
- A CRM code is resolved by `(tenant_id, source_system, external_customer_id)`.
- Each order line belongs to an order and has a unique line number **within that order**.
- The database enforces uniqueness even when two Java threads execute concurrently.

**Note:** An FK protects existence and relationships between data. It does not prove that an API caller is authorized to read that order. Access queries must still enforce tenant, permission, and business rules.

### 5.1. When to Add UNIQUE Outside the Primary Key?

Suppose the product specifies that each tenant can assign a unique email to an active customer account. If `email_lookup` is already normalized under an approved policy, you might consider:

```sql
-- Only meaningful if the business genuinely requires emails
-- not to duplicate across customers considered active.
CREATE UNIQUE INDEX uq_customer_active_email
ON customers (tenant_id, email_lookup)
WHERE email_lookup IS NOT NULL;
```

This is an **example constraint for all customers that have an email**; the name `active` in the example is only meaningful if the table does not store a separate inactive status. If there is an `is_active` column and you only want uniqueness for active accounts, the index predicate must include that status attribute and the system must handle status changes. Do not copy the index name verbatim and assume an "active" rule is already enforced.

Under standard PostgreSQL semantics, `UNIQUE` allows multiple `NULL` values in the key position because `NULL` values are not considered equal by default. If the business requires blocking multiple `NULL`s, you must add an appropriate constraint, such as `NOT NULL` or a uniqueness mechanism supporting `NULLS NOT DISTINCT` on a compatible version.

If emails can be shared, changed, or are not a reliable identity attribute, drop email uniqueness and find another business identification approach.

### 5.2. Querying by Primary Key

```sql
SELECT tenant_id, order_id, customer_id, status, row_version
FROM orders
WHERE tenant_id = :tenant_id
  AND order_id = :order_id;
```

The primary key `(tenant_id, order_id)` already has a backing index for lookups using that key tuple in PostgreSQL. There is no need to create an identical duplicate index.

If the application sends only `order_id` without the tenant, the database may have to scan more data and, crucially, risks accessing records outside the authorized scope. Design APIs to accept resource identifiers **within an authenticated tenant context**, rather than taking the tenant directly from unverified user input.

## 6. Access Keys, Indexes, and Access Paths

A **primary key** guarantees row uniqueness. An **index** helps the DB locate a set of rows by predicate or order. Many real-world queries do not look up by PK:

- Fetch the 50 most recent orders of a customer.
- Find orders with status `PAID` within a date range.
- Look up a customer by membership number.
- Fetch the line items of an order.
- Find an order by partner external ID.

Not every query predicate has to become a PK. Keep identity stable and design **access paths** to serve important queries.

### 6.1. Index Example for History Queries

```sql
CREATE INDEX ix_orders_customer_recent
ON orders (tenant_id, customer_id, created_at DESC, order_id DESC);
```

Query:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The index helps the DB quickly locate orders for the target tenant and customer, then read them in most-recent order. The trailing `order_id` column provides a **deterministic order when two orders share the same `created_at`**.

However, having an index does not guarantee the DB will always use it. The planner weighs row count, selectivity, statistics, memory, and execution cost. A query returning few rows or hitting a small table may appropriately choose a sequential scan.

### 6.2. Column Order in an Index Key

With the B-tree index `(tenant_id, customer_id, created_at DESC, order_id DESC)`:

- Queries filtering on both `tenant_id` and `customer_id` can leverage the index prefix well.
- Queries filtering only on `customer_id` without tenant may not achieve the same efficiency.
- Queries filtering by `status` without the first two columns require evaluating another access path.
- Ordering equality predicates before range/sort columns according to the access pattern often reduces scanning, but index design must be grounded in the planner and actual workload.

Column ordering in an index affects different queries differently. A multi-tenant system should evaluate **frequency, data distribution, and filter scope** before picking key order. Do not treat "always put the highest-selectivity column first" as an absolute rule for composite indexes.

### 6.3. Keyset Pagination Using Stable Keys

At large data volumes, deep `OFFSET` forces the DB to scan past many rows before returning the next page. When sorting by `created_at DESC, order_id DESC`, keyset pagination can be used:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND (created_at, order_id) < (:cursor_created_at, :cursor_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The first page omits the cursor predicate; subsequent pages take the `(created_at, order_id)` pair from the last row of the previous page. Both fields must have suitable values for consistent comparison and ordering. In the example, both are `NOT NULL` and `order_id` is unique within the tenant.

If data changes between two pagination requests, results can still shift; keyset pagination **does not automatically provide a consistent snapshot across multiple HTTP requests**. For reports requiring fixed data, a logical snapshot, point-in-time cutoff condition, or appropriate transaction/isolation mechanism may be needed.

### 6.4. Lookup Keys Leading to Multiple Rows

An index on `status` or `created_at` can return multiple records. That is a **search key**, not an entity identity. Do not use `status = PAID` as a unique `Map` key in Java if the application must hold multiple orders sharing that status.

Common access patterns:

| Access Type | Predicate Example | Structure to Consider |
| --- | --- | --- |
| Find a single exact entity | `tenant_id + order_id` | PK or UNIQUE |
| Lookup by external code | `tenant_id + source + external_id` | PK/UNIQUE on a mapping table |
| Find a range set | `created_at BETWEEN ...` | Appropriate B-tree/composite index |
| Text search | Name, description, keywords | Full-text index/search engine per workload |
| Time-ordered retrieval | Customer + date + tie-breaker | Composite index matching ORDER BY |
| Large analytical aggregation | Many rows, GROUP BY | Materialized view, warehouse, or query-specific index |

Do not blindly create a separate index for every column: each index increases storage, write cost, WAL, backup size, and maintenance overhead. Focus on important queries, inspect plans, and evaluate trade-offs.

## 7. Safe Queries in Java: Knowing Keys and Tenant Boundaries

A Java 17 example using JDBC. When looking up an order by internal ID, the application needs the authenticated tenant from the security context.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

public final class OrderLookup {
    public record OrderRow(
            UUID tenantId,
            UUID orderId,
            UUID customerId,
            String status,
            long rowVersion) {}

    public Optional<OrderRow> findById(
            Connection connection,
            UUID authorizedTenantId,
            UUID orderId) throws SQLException {

        String sql = """
                SELECT tenant_id, order_id, customer_id, status, row_version
                FROM orders
                WHERE tenant_id = ? AND order_id = ?
                """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, authorizedTenantId);
            statement.setObject(2, orderId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new OrderRow(
                        rs.getObject("tenant_id", UUID.class),
                        rs.getObject("order_id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getString("status"),
                        rs.getLong("row_version")));
            }
        }
    }
}
```

This example demonstrates:

- Using `PreparedStatement` to bind parameters; never concatenating an ID from a URL into a SQL string.
- Combining `tenant_id` with `order_id` to query within the proper scope.
- Returning `Optional.empty()` when no matching row exists.
- Closing `PreparedStatement` and `ResultSet` with `try-with-resources`.
- Accepting `authorizedTenantId` provided by the authentication and authorization layer; having the right tenant in the query **does not replace checking whether the user has permission for that specific order**.

`Connection` is managed by the caller in this example; responsibility for opening/closing connections and managing transactions must be clear in the application architecture.

### 7.1. IDs in Java and Equality

Dedicated ID types can prevent accidentally passing a customer UUID where an order UUID is expected:

```java
import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}

public record TenantOrderKey(UUID tenantId, OrderId orderId) {
    public TenantOrderKey {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(orderId, "orderId");
    }
}
```

A Java `record` compares by component values. Two `TenantOrderKey` instances with the same tenant and `OrderId` represent the same logical key. However, two order DTOs with the same ID and different statuses are still **the same entity at two different points in time**; comparing all fields of a DTO is not an entity identification rule.

If the application uses JPA/Hibernate, distinguish:

- **Java object identity** (`==`): same instance in memory.
- **Domain/entity identity**: same record by PK, even when loaded in two different `EntityManager`s.
- **Value equality** (`equals` of a value object/DTO): equal data components.
- **JPA persistence context**: manages entities by identity within its session/context scope, rather than defining a system-wide rule across all JVMs.

### 7.2. Be Careful with equals/hashCode on JPA Entities

An entity whose ID is assigned by the database **after INSERT** can transition from `id = null` to a newly assigned ID upon persist. If `hashCode()` directly depends on that mutable ID, an entity already inside a `HashSet` may no longer be found. If `equals()` simply compares null IDs, two new unsaved entities may be mistakenly treated as equal.

The right rule depends on the ID generation strategy, ORM proxies, inheritance, and entity lifecycle. Stay consistent across the project; consider assigning UUIDs before persist when appropriate, and avoid putting mutable business attributes into entity equality. Do not use a `record` as a direct replacement for a mutable/proxied JPA entity without verifying ORM support and requirements.

## 8. Foreign Keys Express Relationships, Not Just Faster JOINs

Between customer and order is a **one-to-many** relationship. Between order and order lines is also a **one-to-many** relationship. An FK expresses that a child record must reference a valid parent record.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : owns
    ORDERS ||--|{ ORDER_LINES : contains
    CUSTOMERS ||--o{ EXTERNAL_CUSTOMER_IDS : mapped_by

    CUSTOMERS {
        uuid tenant_id PK
        uuid customer_id PK
        text display_name
    }
    ORDERS {
        uuid tenant_id PK
        uuid order_id PK
        uuid customer_id FK
        bigint row_version
    }
    ORDER_LINES {
        uuid tenant_id PK
        uuid order_id PK
        int line_no PK
        string sku
    }
    EXTERNAL_CUSTOMER_IDS {
        uuid tenant_id PK
        string source_system PK
        string external_customer_id PK
        uuid customer_id FK
    }
```

The diagram illustrates logical relationships; the rule "an order always has at least one order line" **is not enforced solely by an FK from order lines to orders**. If the business requires it, enforce it at order finalization time or via an appropriate constraint/transaction mechanism.

### 8.1. FKs Protect Referential Integrity

```sql
SELECT
    o.order_id,
    o.created_at,
    c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = :tenant_id
  AND o.order_id = :order_id;
```

Joining on the **full key** prevents linking an order of one tenant to a customer with the same local ID in another tenant. This is an important constraint when migrating from a single-tenant to a multi-tenant model.

Defining an FK does not mean the database automatically creates an index on the **referencing** columns in every engine. PostgreSQL does not automatically create an index on child-table FK columns solely because an FK constraint exists; when frequently joining, deleting/updating parent keys, or looking up child rows, consider adding an appropriate index.

### 8.2. Many-to-Many Relationships

Suppose a customer can belong to multiple classification groups and a group contains multiple customers. Use a join table:

```sql
CREATE TABLE customer_groups (
    tenant_id UUID NOT NULL,
    group_id  UUID NOT NULL,
    label     TEXT NOT NULL,
    PRIMARY KEY (tenant_id, group_id)
);

CREATE TABLE customer_group_memberships (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    group_id    UUID NOT NULL,
    joined_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, customer_id, group_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id),
    FOREIGN KEY (tenant_id, group_id)
        REFERENCES customer_groups (tenant_id, group_id)
);
```

A join table with a composite key expresses that **each customer belongs to a group at most once** within the same tenant. If business rules allow a person to join the same group across multiple periods, adjust the model: the **membership** key can include its own ID or start timestamp, along with rules ensuring periods do not overlap.

### 8.3. Be Careful with ON DELETE CASCADE

`ON DELETE CASCADE` can be convenient for auxiliary data allowed to be deleted alongside its parent, but if the relationship involves financial records, audits, or payment history, cascading deletes can violate retention obligations. Choose `RESTRICT`, `NO ACTION`, `SET NULL`, or `CASCADE` based on data lifecycle, FK structure, and business requirements. Do not enable cascade merely to avoid errors when deleting a parent record.

## 9. Unique Constraints and Transactions Under Concurrent Requests

A dangerous pattern:

```java
if (!repository.existsByExternalId(source, externalId)) {
    repository.insertNewCustomer(source, externalId);
}
```

Two requests can both observe `exists == false`, then both insert a row. This is a **check-then-act** bug caused by missing storage-layer constraints.

Common solutions include:

- Place `PRIMARY KEY` or `UNIQUE` on the true business key.
- Execute `INSERT` and handle conflicts via transactions or conditional upserts.
- Define when a conflict means **the same entity** versus **two distinct business commands competing for the same key**.
- Do not catch all database errors and return "already exists": FK, CHECK, connection, or syntax errors have different causes.

Example of registering a mapping for a CRM customer that already has a `customers` record:

```sql
INSERT INTO external_customer_ids (
    tenant_id, source_system, external_customer_id, customer_id
)
VALUES (
    :tenant_id, :source_system, :external_customer_id, :customer_id
)
ON CONFLICT (tenant_id, source_system, external_customer_id)
DO NOTHING;
```

If the insert fails due to conflict, the application **must re-read the existing mapping** and verify that it points to the expected customer. Do not treat `DO NOTHING` as proof that the two requests are equivalent. If the source ID already belongs to another customer, that may indicate conflicting data requiring investigation.

### 9.1. Optimistic Concurrency Control by Identity

Keys locate the exact order; `row_version` determines whether the order has been modified by someone else since it was read:

```sql
UPDATE orders
SET status = :new_status,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND row_version = :expected_version;
```

If 0 rows are updated, distinguish among record not found, missing permissions, or version conflict. For sensitive business logic, decide whether to retry or report a conflict based on state and action; **never silently overwrite** by dropping the version condition.

### 9.2. Identity Does Not Replace Idempotency

A stable `order_id` does not automatically prevent a payment request from executing twice. An idempotency key identifies **the client's retried intent/operation**, whereas `order_id` identifies **the order entity**. Similarly, `event_id` identifies a single message; many different events can modify the same order.

For operations subject to retries, add:

- An idempotency key scoped by client/tenant/request per contract.
- Duplicate event prevention per consumer and message ID.
- Transactions covering both business state and processed-message tracking.
- Version/sequence checks to prevent late events from overwriting newer data.

Clearly separating these keys keeps record history accurate across multiple processing attempts.

## 10. Access Keys Across Other Storage Models

SQL is not the only environment with keys. Key semantics and guarantees change with the storage model.

### 10.1. Key-Value Stores

In a key-value store, the application typically retrieves data using a complete key:

```text
key:   tenant:17:session:6d32...
value: {"userId":"...", "expiresAt":"..."}

key:   tenant:17:cart:customer-42
value: {"items":[...], "version":12}
```

Advantages: direct key lookup, simple model, and often high performance when properly partitioned. However:

- Arbitrary queries against attributes inside the value are not supported by default.
- Keys may be concatenated from multiple components; escaping/encoding rules are needed to avoid ambiguity.
- TTL and eviction suit disposable or reconstructible data, not necessarily mandatory business records.
- Atomic updates, compare-and-set, multi-key transactions, and cross-node consistency **depend on the specific product**.

Do not allow an unescaped delimiter like `:` inside an ID component to cause two distinct identifier tuples to serialize into the same key string.

### 10.2. Object Storage

Object storage typically uses **bucket/container + object key** to locate an object:

```text
bucket: company-documents
key:    tenants/t17/invoices/2026/11/{documentId}/v2.pdf
```

An object key is an access name within a namespace; it is not necessarily an immutable business ID. When paths or versions change, the document may still represent the same entity under `documentId`. A metadata table in a database can map `documentId` to object key, checksum, status, version, and permissions.

Do not assume "renaming an object" is an atomic operation in object storage; many services implement it as copy + delete. Read/write/delete consistency, ETag/conditional write support, versioning, and object listing depend on the provider. When synchronizing metadata and blobs, design intermediate states and reconciliation workflows for cases where one step succeeds and the other fails.

### 10.3. Files and Directories

A path like `/data/customers/42.json` helps locate a file, but it is a **storage locator**. Moving or renaming a directory should not lose the customer's domain identity. If you need lookups by email, date, or relationship, the application must manage additional indexes or pick an appropriate database.

A filename constructed directly from user input also carries path traversal, overwrite, or information-leak risks. Use server-assigned technical names and verify permissions before opening resources.

### 10.4. Partition Keys and Shard Keys

In a distributed database, the shard/partition key determines data placement. You can choose `tenant_id` to colocate a tenant's data, or hash an ID to distribute load. However, grouping by tenant can create a **hot shard** if one tenant is very large; overly aggressive random hashing can make cross-shard JOINs or transactions more expensive.

For system-wide uniqueness, verify the scope within which the engine enforces unique constraints. A local UNIQUE per shard **does not automatically guarantee cluster-wide uniqueness** if the same key can be written to multiple shards. The design needs corresponding ID allocation rules, routing, or global constraint mechanisms.

## 11. Keys and Access Control Are Two Separate Concerns

Knowing `order_id` means knowing **how to point to an order**, not having permission to view it. A classic vulnerability is **IDOR (insecure direct object reference)**: an API takes an ID from the URL, queries by ID, and returns the record without checking ownership.

API example:

```text
GET /api/orders/{orderId}

Unsafe:
    SELECT * FROM orders WHERE order_id = :orderId;

Design approach:
    1. Authenticate the actor and authorized tenant.
    2. Query within tenant scope.
    3. Verify the actor is authorized to read that specific order per business rules.
    4. Return minimal data appropriate to permissions.
```

Additional safeguards:

- Enforce authorization in the application layer and consider DB **row-level security (RLS)** where appropriate; RLS configurations must be tested with actual roles and connection pooling.
- Use tenant-composite FKs to prevent accidental cross-tenant links.
- Do not log tokens, session secrets, private keys, or sensitive personal data thinking they are just "IDs."
- Even with predictable sequential IDs, access control is required; switching to UUIDs does not fix a broken authorization check.
- In public APIs, consider inference risks regarding business volume, creation time, and key privacy, but **never** rely on unpredictability as the sole security control.
- When caching by key, include sufficient tenant/authorization scope in the cache strategy or check permissions before returning data to avoid leaking records through a shared cache.

To reduce data-exposure risk, avoid returning details indicating "the record exists but you lack permission" to arbitrary users if the product contract requires hiding resource existence. Choose HTTP status codes and messages according to a consistent API policy.

## 12. Key Lifecycle: Change, Merge, Delete, and Restore

A record's identity must endure across many operations:

```mermaid
flowchart LR
    A["Create identity"] --> B["Store record & FKs"]
    B --> C["Lookup via multiple access keys"]
    C --> D["Update attributes, keep identity"]
    D --> E["Archive / soft delete"]
    E --> F["Delete per policy / restore"]
    D --> G["Change external code / schema"]
    G --> C
```

### 12.1. When a Lookup Attribute Changes

A customer changes email from `mai@example.test` to `mai.new@example.test`. The application updates the email and corresponding index while keeping `customer_id` intact; FKs from orders remain unchanged.

If email history is needed for reconciliation, create a history table with effective timestamps and appropriate privacy policies. Do not treat every old email as a permanent valid alias: addresses can be reassigned to someone else.

### 12.2. When an External System Code Changes

If a CRM changes `CRM-01482` to `CRM-08219`, determine:

- Will events still arrive with the old code?
- Can the old code be reissued by the CRM to someone else?
- How long and within what scope must the old mapping be retained?
- Is the code change verified from a trusted source?

To avoid losing references, a mapping table with status or effective timestamps can be used. Mapping changes must be audited and protected by transactions; do not directly update PKs across all business tables simply because an external code changed.

### 12.3. When Two Duplicate Records Must Be Merged

Suppose `customer_id=A` and `customer_id=B` are confirmed after reconciliation to be the same customer. Merging data is a **business operation**:

1. Identify the surviving primary record and the supporting evidence.
2. Inspect FKs, payment history, access permissions, and downstream links.
3. Choose how to repoint FKs or keep aliases from the old ID to the primary ID as required.
4. Check uniqueness conflicts on external codes and referenced data.
5. Update indexes, caches, and projections; audit the merge decision.
6. Prevent old imports from recreating the duplicate.

Never auto-merge two people solely based on matching email, name, or phone number; a mistake can expose another person's data.

### 12.4. Soft Delete and Tombstones

When a record is marked with `deleted_at`, its ID may still need to persist in history, audits, or events. If an old message arrives after deletion, an import rule saying "if no active row is found, create a new one" can accidentally resurrect deleted data. A **tombstone**, version, or policy to reject/reconcile stale events may be required.

Distinguish **not reusing IDs** from **retaining personal data indefinitely**. A tombstone should contain only the minimum data needed to prevent recreation, have a retention period, and comply with applicable retention/deletion policies.

### 12.5. Backups and Restores Must Preserve Key Consistency

If you restore the `orders` table to one point in time but the external ID mapping table or `customers` table to another point in time, FKs and mappings can drift out of sync. A backup plan must define consistent recovery points, log replay procedures, external-source reconciliation, and post-recovery unique constraint protection.

**RPO** describes the maximum acceptable data loss; **RTO** describes recovery time. Merely restoring data files without checking relationships and indexes does not prove the system has recovered business integrity.

## 13. Schema Evolution and Key Migration

Keys affect many tables, APIs, events, caches, and integrations. Changing key structure requires a clear roadmap.

For instance, an application initially used `email` as the customer PK, but later needs to allow email changes and multi-tenancy. Migrating to `(tenant_id, customer_id)` can follow these steps:

1. **Define the new key:** assign `customer_id` to each existing customer; normalize and reconcile duplicates/conflicts.
2. **Expand schema:** add columns and constraints, backfill in checkpointed batches; avoid unexpected long table locks.
3. **Add new FKs:** update order, transaction, audit, and mapping tables to reference the new key while preserving tenant scope.
4. **Switch write paths:** update Java services to use the new identity; during transition, define a single source of truth and verify consistency between the two representations.
5. **Switch read paths:** APIs, repositories, caches, and consumers switch to the new key; keep compatibility adapters where needed.
6. **Verify and cut over:** reconcile row counts, uniqueness, orphan records, queries, transactions, backup/restore, and late-arriving events.
7. **Retire legacy parts:** remove old indexes/columns/adapters only after all callers and historical data have transitioned successfully.

In partitioned or very large DBs, creating UNIQUE/FK constraints and updating PKs can carry restrictions or differing maintenance requirements. Check the online migration capabilities of your actual DB version and choose a plan with rollback.

**Note:** expanding a schema and writing two identity sources simultaneously without a synchronization mechanism can introduce dual-write inconsistency. If temporary compatibility is needed, specify the ordering, transaction boundaries, reconciliation rules, and the exact cutover point for the source of truth.

## 14. End-to-End Scenario: Importing Customers from Multiple CRMs

A Java SaaS platform receives customer records from **CRM-A** and **CRM-B**. Both systems can issue the code `C-001`. The platform is multi-tenant; each customer has orders, can change email, and may be re-imported multiple times.

### Proposed Design

| Requirement | Key / Constraint | Purpose |
| --- | --- | --- |
| Internal customer identity | `(tenant_id, customer_id)` as PK | Independent of CRM code or email |
| Lookup customer by CRM | `(tenant_id, source_system, external_customer_id)` as mapping PK | Prevent collisions across sources |
| Find customer by email | Index or UNIQUE per actual policy | Serves lookup, not assumed to be immutable ID |
| Link orders | FK `(tenant_id, customer_id)` | Enforce same-tenant relationship |
| Load recent orders | Index `(tenant_id, customer_id, created_at DESC, order_id DESC)` | Query/pagination matching access pattern |
| Prevent concurrent overwrites | `row_version` and conditional UPDATE | Detect lost updates |
| Prevent duplicate imports | UNIQUE mapping, transaction, and conflict handling | Two parallel requests do not create two mappings for the same key |
| Authorization | Tenant/actor checked in service and DB where appropriate | Knowing an ID is insufficient to read data |

A sensible ingestion flow:

```mermaid
flowchart TD
    A["Receive CRM record"] --> B["Authenticate tenant / source"]
    B --> C["Normalize external key per contract"]
    C --> D{"Mapping exists?"}
    D -->|Yes| E["Retrieve internal customer_id"]
    D -->|No| F["Create customer_id + mapping<br/>in transaction with UNIQUE"]
    F --> E
    E --> G["Check version and valid data"]
    G --> H["Update record / write event"]
    H --> I["Commit and refresh access indexes/projections"]
```

**Race condition to handle:** two threads both receive CRM-A/C-001 and find no mapping. Both must contend through a uniqueness constraint. One thread inserts successfully; the other must detect the conflict, roll back if needed, and read the committed mapping. If the system created an orphan customer record inside a failing transaction, ensure rollback or cleanup; do not use two independent committed operations without compensation.

### Four Illustrative Queries

**Lookup by internal ID:**

```sql
SELECT customer_id, display_name, email_original
FROM customers
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id;
```

**Lookup from external ID:**

```sql
SELECT c.customer_id, c.display_name
FROM external_customer_ids AS m
JOIN customers AS c
  ON c.tenant_id = m.tenant_id
 AND c.customer_id = m.customer_id
WHERE m.tenant_id = :tenant_id
  AND m.source_system = :source_system
  AND m.external_customer_id = :external_id;
```

**List a customer's orders:**

```sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

**Versioned update:**

```sql
UPDATE orders
SET status = :new_status,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND row_version = :expected_version;
```

These queries illustrate clear separation of duties: **PK for identity**, **mapping for external IDs**, **secondary indexes for access patterns**, and **version for concurrency**.

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using email or person name as an immutable PK | Attribute changes break FKs/history | Use stable ID; email is a policy-governed lookup attribute |
| Using row line numbers or storage location as identity | Import/rewrite/compaction changes position | Generate a separate logical key |
| Omitting namespace from external IDs | Two partners with the same code get mis-linked | Use `(tenant, source, external_id)` |
| Skipping business UNIQUE because a UUID PK exists | Two records with different IDs duplicate the same member code | Add properly scoped constraints |
| Trusting `SELECT exists` then `INSERT` to prevent duplicates | Race creates duplicate rows | Unique constraint and conflict handling |
| Using a non-unique index key as entity ID | One status/date matches many records | Use PKs and secondary indexes in their proper roles |
| Omitting `tenant_id` in FKs/JOINs | Can join data across tenants | Scoped FK constraints and queries |
| Treating unpredictable UUIDs as sufficient security | IDOR APIs still leak records | Authentication, authorization, and tenant checks |
| Adding indexes without checking query plans | Increases write cost, WAL, and storage | Measure workload; create only needed indexes |
| Implementing `equals()` over all entity fields | Status changes alter equality semantics | Separate entity identity from value equality |
| Equating `order_id` with an idempotency key | Retried requests can duplicate payments | Design a separate operation key |
| Omitting version on updates | Lost updates or stale events overwrite newer state | Optimistic locking / state transitions |
| Changing keys without updating downstream systems | Caches, events, FKs, and backups drift | Migration with backfill, adapters, reconciliation |

## 16. Practice Exercise and Self-Check Questions

**Exercise:** design persistence for an online learning library. Each tenant has students, courses, and enrollments. One email can belong to two tenants; a student can change their email; a student can enroll in multiple courses; the API needs to list a student's 20 most recent enrollments. Determine:

1. PKs for students, courses, and enrollments; uniqueness scope of each key.
2. FKs protecting enrollments from referencing the wrong tenant.
3. Constraint preventing a student from enrolling in the same course twice **if** business rules allow only one active enrollment; how to change the model if retaking courses is permitted.
4. Secondary index for the most-recent enrollments query, including a tie-breaker column for equal timestamps.
5. How to handle two concurrent enrollment requests, idempotency keys, and versioning if needed.
6. Authorization checks when a user calls the API with another student's enrollment ID.
7. Plan to migrate from email keys to internal IDs without losing history.

### Self-Check Questions

1. How many lookup keys can a record identified by a PK have? Give an example.
2. Why does an indexed column not automatically qualify as a unique identifying key?
3. When is a natural key appropriate as a PK, and when should a surrogate key be chosen?
4. Why must uniqueness scope be defined before applying `UNIQUE`?
5. Do UUIDs replace access control checks? Why or why not?
6. How does a composite FK reduce the risk of cross-tenant references?
7. Why is an `exists` check before `INSERT` insufficient in a multi-request system?
8. Why does an index `(tenant_id, customer_id, created_at)` not guarantee optimization for queries filtering only by `created_at`?
9. When keyset pagination sorts by creation date, why should an ID be added as a tie-breaker?
10. Why can two DTOs with the same ID but different statuses still represent the same entity?
11. If a CRM changes a customer code, which parts of the system must change and which should stay unchanged?
12. With sharded data, why must you check the engine's UNIQUE enforcement scope?
13. When restoring from backup, how do you verify external ID mappings and FKs remain consistent?
14. Why should an object storage key not be assumed to be a permanent business ID?

Proper record identification lets the system know **which data represents the same entity** across multiple reads, writes, and integrations. Access keys and indexes help **locate data in ways that fit queries**, while constraints and transactions preserve consistency under contention or failure. By separating these responsibilities, a Java application can design clear schemas, query efficiently, manage relationships safely, and evolve persistence without losing business history.
