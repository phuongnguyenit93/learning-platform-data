# Do Not Load Full Records: Minimizing Data Directly at the Processing Step

## 1. Why Should You Avoid Loading Full Records?

In the **Processing Minimization** chapter, the **"do not load full records"** principle means: **when a task only needs specific attributes and records, do not load entire database rows or full business objects into the application by default**. Instead, identify the data needed for the purpose, filter records at the source, select only the right columns, and emit only the authorized projection.

For example, an API returning delivery status only needs **order reference, status, and update timestamp**. If the code uses an ORM to read the full `OrderEntity` including customer name, phone number, address, free-text notes, and purchase history, many sensitive fields have entered application memory even if the final JSON returns only three fields. A bug in logging, mapping, caching, debugging, serialization, or a new code path can cause those extra fields to be copied or exposed.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this principle is one step of **purpose-driven classification and minimization**: inventorying assets and fields, applying sensitivity labels, restricting access, collection, and sharing, choosing masking, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle.

> **Core mindset:** No field should be loaded "because the entity already has it" if the use case does not need that field. Reduce **column count, row count, joined relationships, and data granularity** before data crosses unnecessary processing boundaries.

### Learning Outcomes

1. Distinguish **not loading full records**, **hiding fields in UI only**, **masking**, **authorization**, and **source data deletion**.
2. Translate business purposes into required column/row sets with clear rationale and ownership.
3. Use SQL projections, DTOs, interface projections, or aggregate queries to reduce data transferred from database to application.
4. Apply appropriate techniques in Java, Spring Boot, and Spring Data JPA; identify cases where an ORM still over-fetches.
5. Constrain queries by tenant, object permissions, purpose, time range, pagination, and batch size.
6. Assess risks across caches, logs, tracing, events, exports, and derived data even when an API returns few fields.
7. Verify with tests covering SQL, serialized payloads, permissions, record counts, and lifecycle.

## 2. Understanding "Loading Full Records"

A **record** here can be a database row, a NoSQL document, an ORM object, an API result, or an element of a dataset. "Loading" generally refers to **bringing data from storage/source into the memory of a processing component**.

Several common practices are easily misunderstood:

| Practice | What happens | Does it reduce data at the source? |
| --- | --- | --- |
| **SELECT * FROM orders** | Retrieves all columns of selected rows, potentially passing unneeded fields to driver/app. | **No** for columns. |
| **repository.findById(id)** then reading status only | JPA typically loads basic attributes of the queried entity even if code uses only one field. | **Usually no**; check actual SQL. |
| Load entity, map to a three-field DTO | Response has fewer fields, but the full entity reached the application layer. | **No** at the DB → app boundary. |
| Use @JsonIgnore on sensitive fields | May prevent the serializer from putting fields in JSON on some paths. | **Does not** prevent the ORM from loading fields. |
| **SELECT order_ref, status, updated_at** | DB returns only selected columns to the client per the query. | **Yes**, at the query/result-transfer boundary. |
| JPQL constructor projection / DTO query | ORM constructs an object containing selected fields from query results. | **Yes**, if generated SQL is accurate and no extra fetch paths exist. |
| COUNT/GROUP BY in the database | Returns aggregated metrics instead of individual records. | **Can reduce sharply**; still must evaluate small groups/inference. |
| LIMIT 100 or paging | Caps rows returned per call. | **Yes** per batch for rows, **not necessarily** for columns or total job data. |

**Technical scope caveat:** Selecting a column list reduces fields in the **result from DB to application**, which does not mean the database engine avoids reading storage pages containing other columns during query execution. Query optimization, physical storage, DB buffers, and deletion processes are related but distinct concerns.

### A Concrete Example

Hypothetical source record:

~~~json
{
  "order_ref": "ORD-DEMO-0042",
  "tenant_ref": "TENANT-A",
  "customer_ref": "CUSTOMER-021",
  "recipient_name": "Sample Recipient",
  "recipient_phone": "0000000000",
  "delivery_address": "Simulated address",
  "free_text_note": "Simulated note",
  "purchase_history": ["ITEM-A", "ITEM-B"],
  "delivery_status": "IN_TRANSIT",
  "updated_at": "2026-11-30T07:00:00Z"
}
~~~

An order status screen does not need name, phone number, address, notes, or purchase history. The minimal output for that use case could be:

~~~json
{
  "order_ref": "ORD-DEMO-0042",
  "delivery_status": "IN_TRANSIT",
  "updated_at": "2026-11-30T07:00:00Z"
}
~~~

These values are **synthetic data** and do not mandate that every system may only use three fields. If a use case requires the delivery hub name, evaluate and add that exact field to its mapping rather than loading the entire profile by default.

## 3. Security Motivation: Excess Data Creates Extra Exposure Points

Avoiding full record loads often improves latency, RAM, network bandwidth, and API clarity. However, in this module the more important benefit is **reducing the scope of data brought into components that have no need to know it**.

### 3.1. Confidentiality

If a service, trace, heap dump, cache, or operations account is compromised or misused, the amount of data present in the service shapes the blast radius. Loading name, address, and purchase history just to read order status increases the data susceptible to exposure.

### 3.2. Integrity

Entities managed by an ORM can trigger dirty checking, flushing, or relationship updates. Full loading does not inherently corrupt data, but passing a stateful object across many layers increases the chance of unintended edits or accidental updates when code evolves. Read-only projections make explicit that a use case **does not need to modify the full record**. Still, projections **do not replace integrity checks, optimistic locking, and validation**.

### 3.3. Availability

Reading thousands of records and associated relations consumes significant RAM, bandwidth, connections, and time; in worst-case scenarios, this increases bottlenecks or overload risk. Limiting columns/rows, paginating, and aggregating at the source reduces volume, though real results should be measured rather than claiming every projection is always faster.

### 3.4. Accountability and Minimization

When loading only needed data, code makes it easy to inspect **which fields go to which service**. Clear mappings help justify each flow's purpose and detect unreviewed field additions. Yet minimization alone does not prove valid processing authority; **purpose, processing conditions/basis, authorization, and classification labels** must be evaluated accordingly.

## 4. Start from Purpose-to-Field Mapping

Before choosing SQL, state **the task to solve**, **who uses it**, **which fields**, **how many records**, and **how precise the data needs to be**.

### Three Use Cases on the Same Order System

| Data field | UC1: Show order status | UC2: Deliver assigned order | UC3: On-time delivery KPI by province |
| --- | --- | --- | --- |
| order_ref | Needed to identify order. | Needed as order/delivery batch reference. | May be used internally for deduplication; not needed in final output. |
| delivery_status | Needed. | Needed if dispatching by status. | May be needed to compute metric per definition. |
| updated_at | Needed if UI shows update time. | Conditionally needed. | Not inherently needed if reporting period is already known. |
| recipient_name | Not needed. | Conditional per approved delivery workflow. | Not needed. |
| recipient_phone | Not needed. | Only when approved contact method genuinely requires calling. | Not needed. |
| delivery_address | Not needed. | Granularity matching delivery point per workflow. | Usually only province code or normalized region needed. |
| purchase_history | Not needed. | Not needed for standard assumed delivery. | Not needed for on-time KPI. |
| free_text_note | Not needed. | View only if valid delivery instructions with evaluated need. | Not needed. |
| tenant_ref | May be needed in query/permission predicates, not necessarily returned to UI. | Needed to scope partner/boundary in query. | Needed if report is segmented by tenant. |

**Key distinction:** a field may be required in `WHERE`/`JOIN` conditions to **enforce access boundaries**, without needing to appear in `SELECT`/output. For instance, `tenant_ref` must isolate tenants without necessarily exposing tenant codes in responses.

### What a Mapping Should Record at Minimum

- **purpose_id** and description of the target outcome.
- **asset_ref / source** of the data.
- **field_id**, required/conditional/derived/not-needed decision, and rationale.
- **row scope**: tenant, order, assignee, time range.
- **granularity**: full field, region code, masked value, or aggregated figure.
- **actor/recipient** and permission boundaries.
- **classification/impact** expectations and sharing constraints.
- **retention and deletion points** for results, caches, and copies.
- **owner, version, and review triggers** when schemas or purposes change.

**Never treat a Confidential label as a license to load full records.** A tightly protected system can still over-process data relative to the task.

## 5. Three Limits to Apply Immediately in Queries

### 5.1. Columns (Column Scope)

Select only the columns needed for output. Avoid `SELECT *` for mapping convenience. With ORMs, use genuine projections rather than fetching entities and dropping fields in a mapper.

### 5.2. Rows (Row Scope)

Select **only records** belonging to the user/tenant/workgroup and purpose. A three-column response containing all customers' data can still cause severe impact. Constraints by tenant, owner, status, or assigned orders must sit in a trusted layer.

### 5.3. Time and Granularity

Query only the necessary time window, using bounded pagination or batches where needed. If the goal is totals, return aggregates instead of individual rows. Overly granular data or unrestricted small-group filtering can still leak information even without names.

| Requirement | Flawed raw query | Data-reduction approach |
| --- | --- | --- |
| View status of one order. | `SELECT *` for the order. | `SELECT order_ref, status, updated_at`; enforce tenant/order scope. |
| View in-progress orders for staff. | Load all orders then filter in Java. | `WHERE` status, tenant, and assignment; `SELECT` list columns needed. |
| Daily order totals. | Load every `OrderEntity`, stream in memory to count. | `COUNT`/`GROUP BY` in DB per period and proper permissions. |
| Export delivery data. | Send entire customer table to partner. | Select fields and orders belonging to partner; create dedicated export DTO. |
| Run batch on large set. | `findAll()` then process one massive list. | Batch/cursor or process at source with checkpoints and limits. |

## 6. SQL Projection: Pass Only Needed Columns Across the Database Boundary

Suppose the database has an **orders** table containing delivery details and history. Use case UC1 only needs status.

### 6.1. Inappropriate Query

~~~sql
-- Returns fields that do not serve the status screen.
SELECT *
FROM orders
WHERE order_ref = :order_ref;
~~~

Risks include: no tenant isolation, returning too many columns, and schema changes silently expanding returned fields. A mapper picking three fields afterward **does not undo the fact that excess data was transmitted to the application**.

### 6.2. Better-Directed Query

~~~sql
-- Tenant/order parameters must come from verified context.
SELECT
    o.order_ref,
    o.delivery_status,
    o.updated_at
FROM orders AS o
WHERE o.tenant_ref = :authorized_tenant_ref
  AND o.order_ref = :authorized_order_ref;
~~~

The query returns only the columns needed for the screen. However, **a tenant condition does not by itself guarantee object-level authorization**: an employee within the same tenant might not be authorized to read every order. The authorization layer must verify assignment or relevant relationships, or embed that condition into the trusted query.

### 6.3. Restricting by Assigned Staff

~~~sql
-- Illustrative design: staff_order_assignments holds assigned orders.
-- :authenticated_actor_ref must come from verified identity.
SELECT
    o.order_ref,
    o.delivery_status,
    o.updated_at
FROM orders AS o
JOIN staff_order_assignments AS a
  ON a.order_ref = o.order_ref
 AND a.tenant_ref = o.tenant_ref
WHERE o.tenant_ref = :authorized_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND a.staff_ref = :authenticated_actor_ref
  AND a.active = TRUE;
~~~

In real systems, authorization rules depend on business logic: users may hold different roles, receive time-limited delegations, or have access revoked between calls. The JOIN pattern only illustrates source-level filtering, **not a complete authorization mechanism**.

### 6.4. Aggregated Results in the Database

~~~sql
-- Assumes each row is one delivery counted per KPI definition.
SELECT
    province_code,
    delivery_month,
    COUNT(*) AS total_deliveries,
    SUM(CASE WHEN on_time_flag = 1 THEN 1 ELSE 0 END)
      AS on_time_deliveries
FROM delivery_reporting_source
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_month >= :from_month
  AND delivery_month < :to_month_exclusive
GROUP BY province_code, delivery_month;
~~~

There is no need to bring names, phone numbers, or detailed addresses into the application to count by province/month. If one order has multiple events, define the **counting unit** and deduplicate properly. Aggregated reports still require checking inference risk from **small groups, intersecting filters, and auxiliary data**.

## 7. Java and Spring Data JPA: Projections Instead of Full Entities

Spring Data JPA can return **entities, interface projections, DTO/record projections, or custom query results**. To reduce data transferred from the DB, inspect the **actual SQL generated by the ORM**, not just the method's return type.

### 7.1. Anti-Pattern: Read Entity Then Map

~~~java
// Illustrative example: findById returns an entity, potentially loading many columns
// even though the response only uses 3 fields.
OrderEntity order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);

return new OrderStatusDto(
    order.getOrderRef(),
    order.getDeliveryStatus(),
    order.getUpdatedAt()
);
~~~

This code can have valid uses when business logic needs a **managed entity for updates** or checks many attributes. But for a screen reading only three fields, it fails to minimize data at the DB → application boundary if the query fetches all basic columns.

### 7.2. Explicit DTO Constructor Projection

Assumptions:

- Entity named **OrderEntity** belongs to a project-defined package.
- Entity has properties **tenantRef, orderRef, deliveryStatus, updatedAt**.
- **deliveryStatus** in this example is String and **updatedAt** is Instant.
- Service calls the repository **after verifying permission to query the corresponding data**.

~~~java
package com.example.orders;

import java.time.Instant;

public record OrderStatusDto(
    String orderRef,
    String deliveryStatus,
    Instant updatedAt
) {}
~~~

~~~java
package com.example.orders;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {

    @Query("""
        select new com.example.orders.OrderStatusDto(
            o.orderRef,
            o.deliveryStatus,
            o.updatedAt
        )
        from OrderEntity o
        where o.tenantRef = :tenantRef
          and o.orderRef = :orderRef
        """)
    Optional<OrderStatusDto> findStatusForTenant(
        @Param("tenantRef") String tenantRef,
        @Param("orderRef") String orderRef
    );
}
~~~

A JPQL constructor expression produces a **DTO containing the three selected properties** without materializing an entire `OrderEntity` as the result. However, this still depends on mappings and generated SQL; verify it in the real application. Do not copy example field names into projects with different schemas.

### 7.3. Service Authorizing Before Reading

~~~java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderStatusService {

    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    public OrderStatusService(
        OrderRepository orders,
        OrderAccessPolicy accessPolicy
    ) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
    }

    @Transactional(readOnly = true)
    public OrderStatusDto getStatus(
        AuthenticatedActor actor,
        String orderRef
    ) {
        // Policy must verify permission to read the exact object and purpose.
        accessPolicy.requireCanReadStatus(actor, orderRef);

        String tenantRef = actor.authorizedTenantRef();

        return orders.findStatusForTenant(tenantRef, orderRef)
            .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

Types **OrderEntity, AuthenticatedActor, OrderAccessPolicy, OrderNotFoundException** are hypothetical components; this code illustrates **how to combine authorization and projection**, not a standalone buildable project. **@Transactional(readOnly = true)** is mainly an optimization/transaction-behavior hint depending on the provider, **not automatic authorization or data protection**.

### Preventing Authorization Bugs from Split Checks

When checking permission first and querying afterward, assignment status could change between the two steps. Depending on risk level and architecture, enforce authorization predicates within the **same query**, use database policies, versioning, appropriate transactions, or other mechanisms to avoid **time-of-check to time-of-use** discrepancies. Do not assume the service snippet above suffices for all race conditions.

## 8. Interface Projections and ORM Pitfalls

Spring Data JPA also supports interface projections:

~~~java
public interface OrderStatusView {
    String getOrderRef();
    String getDeliveryStatus();
    java.time.Instant getUpdatedAt();
}
~~~

In many simple queries, this style reduces selected **top-level attributes**. However, do not assume all **nested projections** or custom expressions load only a few columns. How Spring Data JPA and the JPA provider execute JOINs/materialization depends on query types and mappings.

### Things to Check When Reviewing Queries

| Technique/feature | Over-fetch risk | How to verify |
| --- | --- | --- |
| **repository.findById** | Basic entity may have all mapped columns loaded. | Observe actual SQL and column count. |
| **DTO constructor projection** | Matches fields in query result, but may add unneeded JOINs. | Inspect SELECT, JOIN, and result size. |
| **Interface projection** | Can optimize simple attributes; nested relations may pull extra data. | Test SQL per method; avoid assumptions. |
| **@EntityGraph** | Used to fetch desired relations; easily pulls overly broad entities/graphs if misused. | Use only when those relations are needed; do not treat EntityGraph as column projection. |
| **Fetch join** | Can load related objects, creating large results or duplicate rows. | Fetch only truly needed relations; check SQL and row counts. |
| **EAGER association** | Can make queries/entity loads touch unintended tables. | Review mappings and provider behavior. |
| **LAZY association** | Avoids some initial loads, but getters/serializers can trigger secondary queries. | Control traversal, DTOs, and test for N+1. |
| **Entity returned directly via REST** | Serializer may read many attributes, leak fields, or trigger lazy loads. | Do not return managed entities directly on sensitive APIs. |

### N+1 and Over-Fetch Are Related but Distinct Problems

**Over-fetch** is fetching more data than the purpose requires. **N+1** is issuing additional queries per element when reading relations, causing performance issues. A fetch join can eliminate N+1 while still **loading too much sensitive data**; a DTO projection can reduce columns while still suffering N+1 if the service calls extra getters/repositories per row.

Solutions should optimize for **the exact business question**: a single query selecting needed fields from relations actually used, bounding rows, avoiding both N+1 and unrelated object graphs. Never fix a performance problem by loading every relation.

## 9. Avoiding Loading Full Record Sets: Paging, Keyset, Batching, and Streaming

Not loading full records also means **not pulling millions of rows at once** just to process a batch or render a single page.

### 9.1. Bounded Paging

~~~sql
-- Illustrative SQL pagination; LIMIT/OFFSET syntax varies by DBMS.
SELECT order_ref, delivery_status, updated_at
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_status = :requested_status
ORDER BY updated_at DESC, order_ref DESC
LIMIT :page_size OFFSET :offset;
~~~

**page_size** must have a server-enforced cap; do not let clients pass huge numbers. Sorting must be deterministic with a tie-breaker; permission filtering must happen **before logical pagination**, rather than fetching 10,000 records and filtering in the app, which yields wrong pages and exposes data in memory.

### 9.2. Keyset/Seek Pagination for Large Sets

For lists with an appropriate sort key, use the last position of the previous page to query the next:

~~~sql
-- :cursor_updated_at and :cursor_order_ref come from the previous page,
-- protected and bound to the same filters/permissions.
SELECT order_ref, delivery_status, updated_at
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_status = :requested_status
  AND (
       updated_at < :cursor_updated_at
       OR (updated_at = :cursor_updated_at
           AND order_ref < :cursor_order_ref)
  )
ORDER BY updated_at DESC, order_ref DESC
LIMIT :page_size;
~~~

Keyset pagination can reduce large-offset overhead and avoid some positional shift issues, but **ordering, unique keys, permissions, mutating data, and cursors** must be designed properly. A cursor is not an access token: it must be validated/re-bound to actor, tenant, and filters, or signed/opaque per architecture.

### 9.3. Streaming and Batching

When processing many rows is genuinely required, use **bounded batches, resource-managed streaming, checkpoints**, or in-database processing where appropriate. Streaming does not equate to reducing **total data read**; it mainly changes how data is held in memory. Streaming `SELECT *` across one million records still sends all those fields through the processing path.

With JPA, streaming may require keeping transactions/connections open while reading; you must **close streams and manage transactions, fetch size, and backpressure** per provider. Do not retain entities indefinitely in the persistence context. If only computing totals, let the DB compute them instead of streaming rows to sum manually.

### 9.4. Scoping Row Counts Appropriately

A history endpoint might only need the **last 30 days**; a delivery batch might only need **incomplete assigned orders**. Constrain by time range/conditions before paginating. Do not impose a hardcoded 30-day rule across all domains; retention/lookback windows must follow approved use cases and policies.

## 10. Aggregating at Source Instead of Loading Records to Compute

A common purpose is KPIs, dashboards, and reports. When only totals, ratios, min/max, or counts are needed, applications typically do not need per-person records.

### Easy Path to Over-Processing

~~~java
// Inappropriate approach when only a count is needed:
// List<OrderEntity> allOrders = orderRepository.findAll();
// long count = allOrders.stream()
//     .filter(o -> o.getTenantRef().equals(tenant))
//     .filter(o -> o.getDeliveryStatus().equals("DELIVERED"))
//     .count();
~~~

The example is commented out to highlight reading too many records and filtering permissions in memory. If a project actually runs this pattern, out-of-scope data has entered the application **before being filtered**.

### Conditional Aggregation Query Approach

~~~sql
SELECT COUNT(*) AS delivered_count
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_status = 'DELIVERED'
  AND updated_at >= :from_utc
  AND updated_at < :to_utc;
~~~

The application receives one number instead of a set of `OrderEntity` objects. Yet statistics still require controlling **tenant scope, small groups, filters, query frequency, duplicate-skew**, and display permissions. Never assume a returned `COUNT` is Public data just because it lacks names.

### Limits of "Push Computation to Database"

SQL functions/predicates still process sensitive data **inside the DB**. The goal here is avoiding **transferring unneeded details out of the DB**, not claiming the data is untouched. DBAs, engines, query audits, and backups still require protection matching classification and policy.

## 11. Read Only When Needed: Avoid Eager Loading and Unpurposed Prefetching

Even when individual queries select the right columns, an application can still **read too early or over-read in the background**:

- A list screen showing only category names prefetches full detailed profiles for every row.
- A login API loads full profile, history, and expanded permission lists when only authentication and minimal info are needed.
- A worker loads 12 months of data across all tenants to build a one-week report for one tenant.
- A mobile app automatically downloads all orders and addresses "for offline use" even if the user opens only one order.
- A GraphQL resolver accesses the entire entity and then filters fields by query selection.

**Prefetching can be valid** when serving an approved use case, provided latency is balanced against **scope, volume, freshness, permissions, temporary storage, and retention**. Never treat "the user might open it later" as a default justification to load many people's sensitive data.

### Separating Summary and Detail

An API can expose:

~~~text
GET /orders/{ref}/status
    -> only authorized status data.

GET /orders/{ref}/delivery-contact
    -> only contact details needed for assigned staff,
       after separate permission and purpose checks.

GET /reports/delivery-performance
    -> aggregated metrics within approved scope.
~~~

This separation gives each route appropriate **purpose, DTO, permissions, cache, and retention**. Avoid routing every use case through a single `getFullCustomerProfile()` method and stripping fields at the end.

## 12. Fields Needed for Filtering Differ from Fields Needed for Output

Minimization does not mean stripping every sensitive field from all computation regardless of purpose. A field may be used **inside the DB to filter/decide**, without leaving the source.

For example, to identify which partner owns an order, the DB may need `carrier_ref`, while the customer payload needs only **order status**. To compute total revenue for a period, the DB needs transaction amounts, while the final output is only the **total sum**, without individual transactions.

| Field | Where used | Must it appear in response? |
| --- | --- | --- |
| tenant_ref | WHERE/JOIN to isolate tenants. | Usually no, unless a valid use case requires it. |
| staff_ref | Predicate checking assigned orders. | Not inherently needed in customer UI. |
| delivery_address | Physical delivery step when authorized. | No for status dashboards or general KPIs. |
| order_amount | Summing/reconciling in approved processing. | No need to return individual rows for summary-only reports. |
| status | Displaying status and filtering lists. | Yes, in status-viewing use cases. |

**Classify source-side processing too**: restrict who may define queries, DB access privileges, and execution methods, even when the returned result has few fields.

## 13. Data Safety During Updates: Is Avoiding Full Record Loads Always Right?

For **read-only** tasks, projections are usually the natural choice. For **update** tasks, optimizing reads may require a different approach.

### 13.1. Changing a Single Status Only

If business rules allow and permissions/invariants can be properly enforced, a conditional `UPDATE` can avoid loading the full object into memory:

~~~sql
-- Assumes optimistic version and policy already verified the operation.
UPDATE orders
SET delivery_status = :new_status,
    version = version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND order_ref = :authorized_order_ref
  AND version = :expected_version;
~~~

After execution, the system must check the affected row count to distinguish **not found, missing permission/condition, or version conflict** in a way that does not leak existence of out-of-scope objects. A direct `UPDATE` does not automatically provide authorization, auditing, validation, or domain events.

### 13.2. When More Data Must Be Loaded

If an update depends on other state, complex business rules, or multi-relation constraints, **reading the necessary data and executing a proper transaction** matters more than cutting column counts at all costs. You may use projections for validation, `SELECT ... FOR UPDATE` when appropriate, or managed entities if lifecycle hooks are needed; each choice requires thorough testing.

**Do not replace controlled domain updates with a "quick" UPDATE statement** solely to eliminate entity loads if doing so bypasses domain invariants, auditing, event publication, or authorization checks. The goal is **not loading excess data**, not omitting data genuinely needed for correctness.

## 14. Do Not Pass Over-Fetched Data into APIs, Logs, Caches, or Messages

Loading full records poses the highest risk when objects propagate through multiple layers:

~~~mermaid
flowchart LR
    A[("Database: full record")] --> B["Service query"]
    B --> C["Purpose-scoped projection"]
    C --> D["Authorization and API DTO"]
    D --> E["Exact-field response"]
    C --> F["Cache holding needed projection only"]
    C --> G["Event with minimal schema"]
    D -. "Necessary metadata" .-> H[("Authorized audit / logs")]
    B -. "Do not pass full entity" .-> I["Prevent over-processing"]
    E --> J["Verified recipient"]
~~~

### 14.1. API / Response

Never return **managed entities** directly as API contracts for sensitive assets. Use use-case-bound DTOs and check whether serializers expose new fields when entities evolve. If using GraphQL, client-requested fields do not authorize client access to all fields; resolvers still need field-level authorization and appropriate depth/complexity limits.

### 14.2. Cache

**Cache only projections**, not rich entities out of convenience. Evaluate keys, tenant, actor scope, TTL, and invalidation. Cache hits must never bypass authorization, especially after permission revocation. TTLs do not prove data has been removed from snapshots/backups.

### 14.3. Events and Queues

If a consumer only needs `order_ref + status`, do not publish an entire `CustomerEntity` or `OrderEntity`. If an event serves multiple consumers, avoid assuming every consumer is allowed all data required by the most sensitive consumer. Split events by purpose/domain and manage schemas, permissions, and retention accordingly.

### 14.4. Logs, Tracing, Exceptions

Never log full entities, request bodies, or result sets when debugging. Hibernate SQL logging, bind parameter logging, APM, and error reporting can inadvertently capture sensitive data. Enforce minimal-metadata logging policies and separate operational access controls.

### 14.5. Exports and Partners

A legitimate delivery partner should still receive **only assigned orders and only fields needed for delivery**. Export DTOs and `WHERE` predicates are two distinct minimization layers; having a Confidential label and TLS does not justify sending excess data.

## 15. Data Map for "Do Not Load Full Records"

To evaluate effectiveness, inspect not just SQL but the **entire data flow**:

~~~mermaid
flowchart TD
    P["Approved purpose + field/row mapping"] --> Q["Query selecting needed columns/rows"]
    S[("Source with sensitive data")] --> Q
    A["Identity + permissions + tenant"] --> Q
    Q --> D["DTO / projection"]
    D --> U["Scoped API/UI"]
    D --> V["Authorized business service"]
    D --> R["Aggregated output if needed"]
    D -. "Only cacheable subset" .-> C[("Application / Redis cache")]
    D -. "Appropriate metadata only" .-> L[("Log / trace / audit")]
    V --> E["Schema-minimal event / export"]
    S -. "Scheduled backup" .-> B[("Source backup")]
    C -. "Persistence if enabled" .-> T[("Cache snapshot")]
    P --> X["Review when purpose/schema/permissions change"]
    X --> Q
~~~

### Questions to Answer at Each Node

1. **Source:** which assets, tables, columns, and labels exist?
2. **Query:** are there `SELECT *`, unbounded queries, or unnecessary relation JOINs?
3. **Projection:** does the mapping include fields merely because the entity has them?
4. **Application memory:** are entities or large record sets held longer than the task requires?
5. **API/export:** are the actor and recipient authorized for both **columns and rows**?
6. **Cache:** which fields do entries contain, what is the TTL, and do keys contain PII?
7. **Log/audit:** are result sets, query bind values, or stack traces recording payloads?
8. **Backup/test:** are real-data copies placed in lower-privilege environments?
9. **Retention/deletion:** are derived copies handled properly when the purpose ends?

Switching from `SELECT *` to a projection **does not fix pre-existing copies**. Plan how existing caches, logs, export files, test data, and backups are handled according to approved schedules and policies.

## 16. Performance Considerations When Reducing Processed Data

Reducing columns/rows typically lowers transferred data and object sizes, yet you should not label every projection as "always faster."

### 16.1. Indexes and Query Plans

If a query still joins many tables or filters on unindexed columns, execution time can remain high. Depending on the DBMS, a **covering index** may let a query read only indexed fields, though you cannot infer this from SQL alone without examining the execution plan. Do not build indexes containing excessive sensitive data just for speed without evaluating storage/backup/permissions.

### 16.2. N+1 and Overly Granular Queries

Replacing one query with hundreds of separate small queries to fetch individual fields can increase load and hold connections longer. Measure **query count, total bytes, latency, allocations, CPU, and permissions**. One properly joined query with an appropriate projection can outperform countless tiny column reads.

### 16.3. Batch Size

Overly large batches spike RAM and magnify blast radius if memory/dumps leak; overly small batches increase round trips. Choose batch sizes per use case, data shape, and system capacity, with server caps and checkpoints. There is no single safe batch size for all workloads.

### 16.4. Cached Results and Permission Changes

Narrow-field cached projections can still contain personal or operational information. Set TTL/invalidation based on freshness needs and permission revocation. Never substitute authorization checks with "the cache only holds three columns."

### 16.5. Metrics to Separate

| Metric | Meaning | Watch out for |
| --- | --- | --- |
| Columns returned/query | Detects `SELECT *` or unintended field growth. | Few columns do not guarantee no secrets. |
| Rows read vs rows returned | Detects overly broad queries or batches. | DB may scan many rows internally even if returning few. |
| Bytes DB → app | Measures data actually crossing the boundary. | Does not automatically reflect all cache/log copies. |
| p95/p99 latency | Checks user experience after changes. | Do not trade off permissions and minimization solely for latency. |
| Object allocations/heap | Measures memory impact. | No need to log object contents to measure. |
| Query/JOIN count | Detects N+1 or unneeded JOINs. | Few queries can still load excessive unneeded data. |
| Sensitive-field leakage findings | Detects out-of-allowlist fields in API/cache/log. | Use fixtures and metadata; do not log real values in metrics. |

## 17. Classification, Masking, and Retention at the Processing Layer

### 17.1. Labels Do Not Automatically Restrict Queries

A table labeled **Confidential** can still have a service account with `SELECT *` permissions reading dozens of out-of-purpose columns. Labels must translate into **permission design, data contracts, queries, DLP, and reviews** at relevant boundaries.

### 17.2. Masking Does Not Replace Projection

If the app `SELECT`s full phone numbers and displays `000****000` in the UI, masking helps at the UI layer, but **the raw numbers were still loaded**. When the use case does not need phone numbers, better reduction is **omitting the column from the query**. When partial data is needed, consider source-side transformation or policy-compliant DTOs while checking re-identification risk and functional correctness.

### 17.3. Retention and Source Deletion

Not loading extra fields **does not delete stored data**. When data reaches end of purpose or requires policy-driven handling, inspect databases, caches, derived tables, events, export files, search indexes, logs, backups, and test environments. Avoid leaving records elsewhere merely because the system originally queried few columns.

### 17.4. Test Data

A query projection can be tested with synthetic data. There is no need to copy entire production tables into staging just to verify a query returns three fields. If tests require sensitive scenarios, use **synthetic fields, synthetic records, synthetic tenants, and canary markers** to verify non-loading/non-propagation.

### 17.5. Aggregate Impact

Three columns selected from **one million people** can carry higher impact than one full record depending on data type. Multiple small projections combined in one service can also reconstruct a comprehensive profile. Evaluate **datasets and permissions at the system level**, rather than treating every small DTO as proof of low risk.

## 18. Testing: Proving Excess Data Is Truly Not Loaded

### 18.1. Testing Generated SQL

With Spring Data JPA, verify actual SQL in test environments using controlled mechanisms (e.g., SQL capture, test query instrumentation, or integration tests asserting SELECT columns). Verify queries use projections and tenant/permission predicates; do not assert only that the JSON has three fields.

**Caution:** enabling SQL logging with bind parameters in production can log sensitive data. Test using synthetic fixtures and manage query/trace data under appropriate permissions and schedules.

### 18.2. Testing Serialized APIs

Use synthetic records populated with many sensitive fields, call the endpoint as an authorized actor, and assert the response contains only the **field allowlist**. Test that forbidden fields do not appear when new fields are added to the entity.

### 18.3. Testing Row and Tenant Authorization

Create two tenants with the **same `order_ref`**, actor A authorized only for tenant A, actor B in tenant B. Ensure A cannot read B through the API, cache, or repository. Within the same tenant, add an **unassigned** order to verify object-level authorization.

### 18.4. Testing Unauthorized Access Paths

Give an actor permission to read status but not contact information. Verify the status endpoint neither loads, caches, nor logs contact details. Do not merely assert the response omits fields: check projections and side effects.

### 18.5. Testing Pagination and Limits

Generate multi-page synthetic datasets; request out-of-bounds `page_size`, wrong-tenant cursors, empty filters, and large lists. The system must cap record counts, enforce permissions, and avoid loading the full set before slicing in memory.

### 18.6. Testing Caches, Logs, and Events

Insert synthetic canary markers into unneeded fields; execute the status-only use case. Verify **cache values, emitted events, logs, traces, and exports** do not contain those markers. In some systems, not every internal buffer is observable; document limitations and verify components within governance scope.

### Boundary Test Matrix

| Boundary/check | Test data | Pass criteria |
| --- | --- | --- |
| **DB → app** | Synthetic entity with 10 fields; screen needs 3. | SQL selects only needed fields; does not materialize full entity. |
| **Authorization** | Same tenant but unassigned object. | No data returned; ID tampering cannot bypass. |
| **Cross-tenant** | Two tenants with identical order codes. | Does not return the other tenant's record. |
| **App → API** | New contact field added to entity. | JSON schema does not automatically expose the new field. |
| **App → cache** | Cache status projection. | Entry does not contain customer profile/notes. |
| **App → event** | Consumer needs ID/status only. | Event schema excludes address or purchase history. |
| **App → log** | Mapper error with synthetic canary strings. | Logs do not dump sensitive values or full entities. |
| **Batch** | 20,000 synthetic records. | No unbounded `findAll`; controlled batches/limits enforced. |
| **Report** | KPI by province/month. | Application receives aggregates, does not load individual profiles. |
| **Permission revoked** | Change permissions between calls. | Subsequent access obeys current permissions by design. |
| **Retention** | Expired synthetic data. | In-scope jobs and copies handled per policy. |
| **Backup/test** | Fixtures with synthetic sensitive markers. | No production snapshot needed for tests; no raw payloads in staging. |

### Illustrative Gherkin

~~~gherkin
Feature: Processing minimization for order status

  Scenario: Read only the fields required for the status view
    Given a stored order contains contact details and purchase history
    And the actor is authorized to see the order status
    When the actor requests the order status
    Then the repository query selects only approved status fields
    And the API returns only order reference, status and update time
    And no unrelated contact fields are stored in the status cache

  Scenario: A summary endpoint must not read another tenant's data
    Given tenant A and tenant B have orders with the same reference
    And the actor belongs to tenant A
    When the actor requests the status
    Then the query is restricted to the authorized tenant and object
    And tenant B data is neither returned nor cached for tenant A

  Scenario: Analytics returns aggregates instead of raw customer records
    Given a reporting purpose needs delivery counts by province and month
    When the reporting job runs
    Then it queries the required aggregate dimensions and measures
    And it does not materialize raw contact details in the application
    And access to small groups follows the approved disclosure policy
~~~

These are **expected acceptance scenarios**, not claims that tests have already been executed on a project. Verify generated SQL and side effects with appropriate tooling during real implementation.

## 19. End-to-End Scenario: Three Ways to Write an Order Status API

**Context:** An e-commerce system holds delivery data and order history. Support staff need to view **the status of assigned orders**. Analysts need on-time delivery rates by province; delivery partners need specific delivery details for their assigned orders.

### Approach A — Load Full Entities, Filter in Java

~~~text
orders = repository.findAll()
authorized = orders.filter(order -> order.tenant == actor.tenant)
                   .filter(order -> assignedToActor(order, actor))
statusDto = authorized.map(order -> fields(order.ref, order.status))
~~~

**Problems:**

- Out-of-scope records entered the application before being filtered.
- Contact, address, and history fields may be loaded despite being unused.
- Large sets consume RAM/latency, risking availability failures.
- Easy to accidentally log/cache full entities.
- Cannot guarantee accurate pagination after filtering.

### Approach B — Load One Entity Then Return DTO

~~~text
order = repository.findById(orderId)
checkAuthorization(order, actor)
return statusDto(order.ref, order.status, order.updatedAt)
~~~

**Improvement over A:** does not load the entire table when `findById` is used properly. **Weakness:** remaining entity columns can still enter memory; checking permissions after loading can bring unauthorized records into the app. In some update use cases, full entities may be needed, but B should not be treated as optimal for all read-only views.

### Approach C — Determine Permissions, Select Exact Rows/Columns, Return Projection

~~~text
actorContext = verifiedIdentityAndPermissions()
query = statusProjectionQuery(
    authorizedTenant,
    authorizedOrderScope,
    requestedOrderRef
)
return query.oneAuthorizedResult()
~~~

**Advantages:** constrains data at the query, matches the use case clearly, easy to contract-test, fewer fields exposed to caches/logs. **Mandatory conditions:** object-level and tenant permissions must be genuine without trusting client-supplied variables; handle race conditions and stale data where needed.

### Comparison Table

| Criterion | A: load full table | B: load one entity | C: scoped query projection |
| --- | --- | --- | --- |
| **Rows entering app** | Potentially very large. | Usually one entity. | Rows matching query scope. |
| **Columns entering app** | Many out-of-purpose columns. | Potentially all entity columns. | Only explicitly selected columns. |
| **Authorization** | Post-load filtering is dangerous. | Checked after receiving entity. | Enforced both before and within query. |
| **Excess log/cache risk** | Higher due to many full objects. | Still possible. | Minimizes data available to log by mistake. |
| **Performance** | High RAM and unbounded query risk. | Depends on mappings and relations. | Often beneficial for read-only use cases; measure. |
| **Fit for update tasks** | Poor. | Can fit when domain invariants require it. | Requires dedicated design for writes. |

**C is still not a complete solution** if mappings are wrong, permissions are missing, derived outputs contain sensitive data, or results are sent to unauthorized recipients.

## 20. When Should You Avoid Being Extreme About "Fetch Only One Field"?

Minimization requires **accuracy and sufficiency**. Some tasks require multiple attributes to remain correct:

- Delivery decisions may need **status conditions, address, and delivery method**, but only inside an approved flow.
- Payment reconciliation may need **amount, transaction type, timestamp, and reference** to prevent miscalculations.
- Incident investigation may require a bounded set of evidence to explain changes; permissions and retention must be separate.
- Business updates with complex invariants may need full entities/relations within a transaction.
- Data transformations may need detailed source reads within a trusted boundary to generate **aggregated or field-stripped outputs**.

Never cut essential fields and leave the system **guessing**, introducing bias, or failing the task. However, **document why each field is needed**, bound the processing scope, and stop excess fields from spreading to other services.

### A Decision Method

For each field/relationship, ask:

1. If we do not load it, will the task still be correct?
2. Can computation/filtering run at the source without bringing the value to the app?
3. Can detailed values be replaced with references, flags, or aggregates?
4. At **which stage**, under which permissions, and for how long does the task need it?
5. Can it be separated into its own use case/endpoint instead of loading it on every request?

This is minimization **by purpose and timing**, not merely optimizing byte counts.

## 21. Common Anti-Patterns

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| `SELECT *` then use three columns. | Excess data enters application. | Select columns in SQL/DTO projection. |
| `findAll()` then filter tenant in Java. | Loads unauthorized data and excess rows. | Filter in query using verified scope. |
| `findById()` then `@JsonIgnore`. | Entity may still load fields even if omitted in JSON. | Use source-level projection for read-only flows. |
| Reuse one full entity across all endpoints. | Every use case inherits fields from others. | Purpose-specific DTOs and contracts. |
| Add `@EntityGraph` to fix every N+1. | Easily over-fetches sensitive object graphs. | Optimize JOIN/projection per actual query. |
| Return entities directly via REST. | Risk of leaking new fields/lazy relations in serializer. | Use explicit DTOs and schema tests. |
| Page after loading everything. | Memory spikes and potential out-of-scope exposure. | Page/limit from trusted queries. |
| Treat cursor as authorization. | Cursor holders may read unauthorized data. | Bind permissions/tenant on every query. |
| Reduce columns without reducing rows. | Can still expose activities of many individuals. | Row scope, time bounds, limits, and aggregates. |
| Compute KPIs by pulling every record. | Over-processing, leak risk, and slowness. | `COUNT`/`GROUP BY` at source on correct counting unit. |
| Use projection yet cache raw entity. | Cache continues holding excess data. | Cache exact projection and scope. |
| Log result sets to check performance. | Logs become a sensitive data store. | Measure rows/bytes/latency via metadata. |
| Service account reads every table. | Minimized APIs cannot offset broad DB grants. | Least privilege at DB and processing boundaries. |
| Downgrade classification because DTO has three fields. | May still hold sensitive data or re-link. | Evaluate payload, volume, recipient, and aggregate impact. |
| Clear cache yet ignore backups/exports. | Stale data persists outside source. | Data map and copy-aware retention/deletion. |
| Write direct `UPDATE` bypassing domain rules. | Corrupts state/audit/authorization. | Use conditional updates preserving invariants. |

## 22. Practical Exercise: Minimizing Processed Data in a Scheduling System

### Context

A multi-tenant scheduling system has an **appointments** table containing:

- `appointment_ref`, `tenant_ref`, `service_type`, `location_code`, `appointment_time`, `status`, `updated_at`;
- `customer_name`, `contact_email`, `contact_phone`, `home_address`;
- `free_text_note`, `support_history`, `identity_document_ref`.

Currently:

1. API **GET /appointments/{ref}/status** calls `findAll()`, filters tenant afterward, and returns only status and time.
2. The appointment list API returns full entities in a large page; the JSON serializer strips fields via annotations.
3. A dashboard **counts appointments per site/week**, but the service loads all `AppointmentEntity` objects and uses Java Streams to `GROUP BY`.
4. On cache miss, the application writes the full `AppointmentEntity` JSON into debug logs.
5. Redis caches the full object keyed solely by `appointment_ref`.
6. Partner service exports include `support_history` even though partners only need assigned appointments.
7. Staging uses a production snapshot to performance-test the status-only screen.

### Requirements

1. Identify **at least eight** risks regarding minimization, authorization, logging, caching, and test data.
2. Build a **purpose-to-field mapping** for three use cases: viewing status, sending reminders via selected channel, and reporting appointment counts per site/week.
3. Design a **status DTO** and a SQL `SELECT` query enforcing exact columns, tenant, and object scope.
4. Explain why using a DTO after `findById` can still load too much data.
5. Write a Spring Data JPA repository using projection for the status use case; explain how to verify the generated SQL.
6. Design stable pagination for an authorized appointment list; when should keyset pagination be considered?
7. Write an aggregate SQL query counting appointments per site/week; define the counting unit and small-group risks.
8. Propose permission separation and cache keys for two tenants sharing the same appointment code, and explain why keys do not replace authorization.
9. Plan lifecycle handling for logs, caches, exports, backups, and test data by purpose and retention.
10. Write at least **eight test cases**, including checks for SQL, serialized payload, cross-tenant, permission revocation, pagination, logs, caches, and newly added entity fields.

### Solution Guidance

For the status screen, only `appointment_ref`, `appointment_time`, `status`, `updated_at` are needed, plus `service_type`/`location_code` if the UI actually uses them. Contact fields belong to conditional reminder flows, not status projections. Site/week reports can use `location_code`, time windows, and counting units in `GROUP BY` without identities/addresses. For low-count groups, evaluate inference risk before publishing results.

Queries should restrict **authenticated tenant, authorized appointments, needed columns, and row counts**. Redis may cache projections if justified, never full entities, and must check permissions after revocation. Debug logs need only namespace, hit/miss state, duration, and correlation ID—never full objects. Test with synthetic fixtures having two tenants with identical `appointment_ref` and fake sensitive values to verify fields are neither loaded nor logged.

### Submission Rubric

| Criterion | Must demonstrate |
| --- | --- |
| **Purpose/field matrix** | Clear which fields serve which use case and why. |
| **SQL/JPA projection** | No `SELECT *`, no full entity materialization on read-only paths. |
| **Row-scope authorization** | Tenant conditions and object permissions are verified. |
| **Performance** | Row counts, pagination, SQL JOINs, transferred data, and memory are bounded. |
| **No secondary copies** | Caches, logs, events, exports, and staging receive no excess fields. |
| **Lifecycle** | Labels, owners, retention, deletion, and review triggers are traceable. |
| **Validation** | Tests check data boundaries, not only JSON responses. |

## 23. Implementation Checklist for "Do Not Load Full Records"

1. **Is the purpose specific?** Does it state output, users, recipients, and actions needing the data?
2. **Is a field mapping defined?** Which fields are required/conditional/derived and which are unneeded?
3. **Are there unbounded `SELECT *` / `findAll` calls?** Can they become projections, aggregates, and paging?
4. **Does DB → app truly receive only needed columns?** Did you inspect ORM-generated SQL rather than just DTOs?
5. **Are rows scoped to authorized boundaries?** Are tenant, object, assignment, and time bound in a trusted layer?
6. **Are permissions separated from cache keys?** Do cache hits still honor authorization?
7. **Do queries have unnecessary JOIN relations?** Can fetch graphs be reduced while also preventing N+1?
8. **Are batches/paging capped server-side?** Are results not sliced after full loading?
9. **Are statistics computed at the source?** Do you avoid reading individual details when only aggregates are needed?
10. **Are entities returned directly?** Do APIs use explicit DTOs/schemas and test entity field additions?
11. **Are events and exports minimized?** Do consumers and partners receive exact purpose-scoped fields/rows?
12. **Do caches store only projections?** Are TTL, invalidation, keys, persistence, and copies evaluated?
13. **Are logs/traces safe?** Do they avoid dumping entities, bind parameters, tokens, or response bodies?
14. **Are derived payloads classified?** Have labels, linkability, and aggregate impact been assessed?
15. **Is update correctness preserved?** Are invariants, authorization, transactions, and audits intact despite minimizing loads?
16. **Are retention and deletion covered?** Are DB, caches, events, exports, backups, tests, and restores accounted for?
17. **Do tests use synthetic data and check true boundaries?** Are SQL, serialized output, row-scope, cache/logs, and permissions tested?
18. **Are effectiveness and change reviews tracked?** Do new fields, queries, purposes, and recipients trigger re-evaluation?

**Do not load full records is a processing-time minimization technique: read only the exact columns, rows, relations, and data windows needed for a specified purpose.** Security benefits materialize when **unneeded data never leaves the source to enter application memory**, thereby reducing opportunities for out-of-scope logging, caching, exporting, or sharing. SQL projections, DTOs, and aggregates must work alongside **object/tenant authorization, classification, derived-data controls, testing, retention, and deletion** to form verifiable lifecycle data protection.
